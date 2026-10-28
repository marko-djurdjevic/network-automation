# Cisco ISE – bulk Network Device Group update

Sets one Network Device Group (NDG) on many Cisco ISE network devices through
the ERS REST API.

Used in production to set a new `CX_ACCESS` NDG on ~2,100 network devices,
instead of opening every device in the GUI.

## Features

- **Dry-run by default.** Nothing changes until you add `--apply`.
- **Changes only the target hierarchy.** Location, Device Type and the other
  groups stay as they are, and their order in the list doesn't matter.
- **Protected values.** For example, `--protect YES` never overwrites devices
  someone set to YES by hand.
- **Safe to re-run.** Devices that already have the target value are skipped.
- **Backup and restore.** The full device JSON is saved before every change,
  and `--restore NAME` puts it back.
- **Report.** A text report lists every device, the action taken and a summary.
- **Handles an ERS quirk.** See *Known issue* below.

## Requirements

- Cisco ISE 3.x with ERS enabled:
  *Administration → System → Settings → API Settings → API Service Settings →
  ERS (Read/Write)*, CSRF check disabled for ERS
- A local admin user in the **ERS Admin** group
- Python 3.9+ and `pip install -r requirements.txt`

## Usage

```bash
export ISE_URL=https://ise-pan.example.com
export ISE_USER=api_user
export ISE_PASS='********'
```

Windows PowerShell:

```powershell
$env:ISE_URL = "https://ise-pan.example.com"
$env:ISE_USER = "api_user"
$env:ISE_PASS = '********'
```

```bash
# 1. dry-run on a few test devices
python ise_ndg_bulk.py --target "CX_ACCESS#CX_ACCESS#NO" --names test.txt -v

# 2. apply to one device, verify in the GUI and test device login
python ise_ndg_bulk.py --target "CX_ACCESS#CX_ACCESS#NO" --only SW-LAB-01 --apply

# 3. dry-run on all devices, then apply (never overwrite YES)
python ise_ndg_bulk.py --target "CX_ACCESS#CX_ACCESS#NO" --protect YES
python ise_ndg_bulk.py --target "CX_ACCESS#CX_ACCESS#NO" --protect YES --apply

# set YES only on selected devices
python ise_ndg_bulk.py --target "CX_ACCESS#CX_ACCESS#YES" --names yes.txt --apply

# any other hierarchy works the same way
python ise_ndg_bulk.py --target "Location#All Locations#Lab" --only R1,R2 --apply

# roll back one device
python ise_ndg_bulk.py --restore SW-LAB-01
```

| Option | Meaning |
|---|---|
| `--target` | Full NDG value, `Root#Root#Value`. Check the format in a CSV export. |
| `--protect` | Comma-separated values that are never overwritten |
| `--force` | Overwrite protected values too |
| `--apply` | Make the changes (otherwise dry-run) |
| `--only` / `--names` | Limit to device names, given inline or from a file |
| `--limit N` | Change at most N devices in this run |
| `--restore NAME` | Restore a device from `backup/NAME.json` |
| `-v` | Also print skipped devices |

## How it works

1. `GET /ers/config/networkdevice` reads the device list, paginated 100 per page.
2. `GET /ers/config/networkdevice/{id}` reads each full device.
3. The script replaces only the entries of the target hierarchy in
   `NetworkDeviceGroupList`.
4. `PUT` sends the **full** object back. An ERS PUT replaces the whole
   resource, so a partial body would wipe IPs and shared secrets.

## Known issue: `previousSharedSecretExpiry`

On some devices the PUT fails with:

```
400 Validation Error - Illegal values: [previousSharedSecretExpiry Expects the use of seconds ...]
```

ISE returns the TACACS secret-rotation fields `previousSharedSecret` and
`previousSharedSecretExpiry` on GET, but rejects its own values on PUT. When
the script sees this error, it removes those two fields and retries once. The
active shared secret is not touched.

In production this affected 376 of ~2,100 devices.

## Safety notes

- `backup/` contains device shared secrets. It is git-ignored, and you should
  delete it when you're done.
- Test on one device first, and confirm that RADIUS/TACACS login still works.
- Disable the API user or rotate its password after a bulk change.
