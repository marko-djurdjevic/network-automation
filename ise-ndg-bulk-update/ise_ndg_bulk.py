#!/usr/bin/env python3
"""
Bulk-set a Network Device Group (NDG) on Cisco ISE network devices via the ERS API.

Example: put every device into CX_ACCESS#CX_ACCESS#NO, except devices that
were manually set to YES.

Features
- Dry-run by default; nothing changes without --apply
- Order of groups in NetworkDeviceGroupList does not matter
- Only the target NDG hierarchy is touched; all other groups are preserved
- Protected values (--protect) are never overwritten unless --force is used
- Full JSON backup of every device before it is changed, plus --restore
- Text report of every device and a summary
- Automatic retry for the ERS "previousSharedSecretExpiry" validation error

Usage
  export ISE_URL=https://ise-pan.example.com ISE_USER=api_user ISE_PASS='...'
  python ise_ndg_bulk.py --target "CX_ACCESS#CX_ACCESS#NO" --protect YES          # dry-run
  python ise_ndg_bulk.py --target "CX_ACCESS#CX_ACCESS#NO" --protect YES --apply  # all devices
  python ise_ndg_bulk.py --target "CX_ACCESS#CX_ACCESS#YES" --names yes.txt --apply
  python ise_ndg_bulk.py --restore DEVICE_NAME
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ------------------------------------------------------------------ settings
ISE_URL = os.environ.get("ISE_URL", "https://ise-pan.example.com")
ISE_USER = os.environ.get("ISE_USER", "api_user")
ISE_PASS = os.environ.get("ISE_PASS")
VERIFY_TLS = os.environ.get("ISE_CA_BUNDLE") or False  # path to CA bundle, or False

PAGE_SIZE = 100
SLEEP_BETWEEN_PUT = 0.2      # be gentle with the PAN
BACKUP_DIR = "backup"
PREV_KEYS = ("previousSharedSecret", "previousSharedSecretExpiry")
# ---------------------------------------------------------------------------


def session():
    if not ISE_PASS:
        sys.exit("Set the ISE_PASS environment variable.")
    s = requests.Session()
    s.auth = (ISE_USER, ISE_PASS)
    s.verify = VERIFY_TLS
    s.headers.update({"Accept": "application/json",
                      "Content-Type": "application/json"})
    return s


def list_devices(s):
    """Yield {name, id} for every network device (paginated)."""
    page = 1
    while True:
        r = s.get(f"{ISE_URL}/ers/config/networkdevice",
                  params={"size": PAGE_SIZE, "page": page}, timeout=30)
        r.raise_for_status()
        res = r.json()["SearchResult"]
        yield from res.get("resources", [])
        if "nextPage" not in res:
            break
        page += 1


def get_device(s, dev_id):
    r = s.get(f"{ISE_URL}/ers/config/networkdevice/{dev_id}", timeout=30)
    r.raise_for_status()
    return r.json()


def put_device(s, nd):
    """ERS PUT replaces the whole object, so always send the full device."""
    nd = dict(nd)
    nd.pop("link", None)
    return s.put(f"{ISE_URL}/ers/config/networkdevice/{nd['id']}",
                 data=json.dumps({"NetworkDevice": nd}), timeout=30)


def strip_prev_secret(obj):
    """Recursively remove previousSharedSecret* fields.
    ERS returns them on GET but may reject them on PUT."""
    removed = 0
    if isinstance(obj, dict):
        for k in PREV_KEYS:
            if k in obj:
                obj.pop(k)
                removed += 1
        for v in obj.values():
            removed += strip_prev_secret(v)
    elif isinstance(obj, list):
        for v in obj:
            removed += strip_prev_secret(v)
    return removed


def err_text(resp):
    try:
        msgs = resp.json()["ERSResponse"]["messages"]
        txt = " | ".join(m.get("title", "") for m in msgs)
    except (ValueError, KeyError, TypeError, AttributeError):
        txt = resp.text
    return " ".join(txt.split())[:300]


def secrets_look_ok(nd):
    """Skip devices whose RADIUS secret is not returned by GET,
    otherwise the PUT could overwrite it."""
    auth = nd.get("authenticationSettings")
    if auth and auth.get("networkProtocol") == "RADIUS":
        sec = auth.get("radiusSharedSecret", "")
        if not sec or set(sec) == {"*"}:
            return False
    return True


def decide(groups, target, protect, force):
    """Return (action, current_value, new_group_list or None)."""
    root = target.split("#", 1)[0]

    def in_hierarchy(g):
        return g.split("#", 1)[0] == root

    current = [g for g in groups if in_hierarchy(g)]
    cur_str = ";".join(current) or "(none)"

    if current == [target]:
        return "skip-already-set", cur_str, None
    cur_values = {g.rsplit("#", 1)[-1].upper() for g in current}
    if not force and cur_values & protect:
        return "skip-protected", cur_str, None

    new_groups = [g for g in groups if not in_hierarchy(g)] + [target]
    return ("add" if not current else "change"), cur_str, new_groups


def run(args):
    s = session()
    os.makedirs(BACKUP_DIR, exist_ok=True)
    report_path = f"report_{datetime.now():%Y%m%d_%H%M%S}.txt"
    protect = {p.strip().upper() for p in (args.protect or "").split(",") if p.strip()}

    wanted = set()
    if args.only:
        wanted.update(n.strip() for n in args.only.split(",") if n.strip())
    if args.names:
        with open(args.names, encoding="utf-8-sig") as nf:
            wanted.update(line.strip() for line in nf if line.strip())
    if wanted:
        print(f"Filtering on {len(wanted)} device(s)\n")

    stats, seen, to_change = {}, set(), 0
    mode = "APPLY" if args.apply else "DRY-RUN"

    with open(report_path, "w", encoding="utf-8") as rf:
        def w(name, cur, action, result):
            rf.write(f"{name:<45} {cur:<30} {action:<20} {result}\n")
            rf.flush()

        rf.write(f"ISE NDG bulk update - {datetime.now():%Y-%m-%d %H:%M:%S} - {mode}\n")
        rf.write(f"target: {args.target}   protected: {', '.join(sorted(protect)) or '-'}\n\n")
        w("DEVICE", "CURRENT", "ACTION", "RESULT")
        rf.write("-" * 110 + "\n")

        for d in list_devices(s):
            if wanted and d["name"] not in wanted:
                continue
            seen.add(d["name"])

            try:
                body = get_device(s, d["id"])
            except requests.HTTPError as e:
                w(d["name"], "", "get-failed", str(e))
                stats["get-failed"] = stats.get("get-failed", 0) + 1
                continue

            nd = body["NetworkDevice"]
            action, cur, new_groups = decide(nd.get("NetworkDeviceGroupList", []),
                                             args.target, protect, args.force)
            result = ""
            if new_groups is not None:
                if args.limit and to_change >= args.limit:
                    action = "skip-limit"
                else:
                    to_change += 1
                    if not secrets_look_ok(nd):
                        action, result = "skip-secret-masked", "secret not returned by GET"
                    elif args.apply:
                        with open(os.path.join(BACKUP_DIR, f"{nd['name']}.json"), "w") as bf:
                            json.dump(body, bf, indent=2)
                        nd["NetworkDeviceGroupList"] = new_groups
                        p = put_device(s, nd)
                        result = "OK"
                        if (not p.ok and p.status_code == 400
                                and "previousSharedSecretExpiry" in p.text
                                and strip_prev_secret(nd)):
                            p = put_device(s, nd)
                            result = "OK (retry without previousSharedSecret)"
                        if not p.ok:
                            result = f"FAIL {p.status_code}: {err_text(p)}"
                        time.sleep(SLEEP_BETWEEN_PUT)
                    else:
                        result = "dry-run"

            if new_groups is not None or args.verbose:
                print(f"[{mode}] {nd['name']:<40} {cur:<30} -> {action} {result}")

            w(nd["name"], cur, action, result)
            key = "FAILED" if result.startswith("FAIL") else action
            stats[key] = stats.get(key, 0) + 1

        missing = wanted - seen
        rf.write("-" * 110 + "\nSUMMARY\n")
        rf.writelines(f"  {k:<22} {v}\n" for k, v in sorted(stats.items()))
        if missing:
            rf.write(f"\nNot found in ISE: {', '.join(sorted(missing))}\n")

    if missing:
        print(f"\nWARNING: not found in ISE: {', '.join(sorted(missing))}")
    print("\nSummary:")
    for k, v in sorted(stats.items()):
        print(f"  {k:<22} {v}")
    print(f"\nReport: {report_path}")
    if not args.apply:
        print("This was a DRY-RUN. Add --apply to make changes.")


def restore(name):
    s = session()
    with open(os.path.join(BACKUP_DIR, f"{name}.json")) as f:
        nd = json.load(f)["NetworkDevice"]
    p = put_device(s, nd)
    print("OK" if p.ok else f"FAIL {p.status_code}: {err_text(p)}")


def main():
    ap = argparse.ArgumentParser(description="Bulk-set an NDG on Cisco ISE network devices (ERS API)")
    ap.add_argument("--target", help='full NDG value, e.g. "CX_ACCESS#CX_ACCESS#NO"')
    ap.add_argument("--protect", help="comma-separated values never overwritten, e.g. YES")
    ap.add_argument("--force", action="store_true", help="overwrite protected values too")
    ap.add_argument("--apply", action="store_true", help="make changes (default is dry-run)")
    ap.add_argument("--only", help="device name(s), comma-separated")
    ap.add_argument("--names", help="text file with device names, one per line")
    ap.add_argument("--limit", type=int, help="max number of devices to change")
    ap.add_argument("--restore", metavar="NAME", help="restore a device from backup/NAME.json")
    ap.add_argument("-v", "--verbose", action="store_true", help="also print skipped devices")
    args = ap.parse_args()

    if args.restore:
        restore(args.restore)
        return
    if not args.target or args.target.count("#") < 2:
        ap.error('--target is required, format "Root#Root#Value"')
    run(args)


if __name__ == "__main__":
    main()
