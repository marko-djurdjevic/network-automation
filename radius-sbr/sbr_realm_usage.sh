#!/bin/bash
# =====================================================================
# sbr_realm_usage.sh
# Realm usage on an SBR server, based on the daily log files.
#
# For each realm it counts:
#   - accept responses
#   - reject responses
#   - distinct users with a successful login (accept)
#
# Usage:
#   ./sbr_realm_usage.sh          -> last DEFAULT_DAYS daily logs (30 by default)
#   ./sbr_realm_usage.sh 60       -> last 60 daily logs
#
# Configuration file lookup order (the first one found is used):
#   1. $SBR_CFG                          (environment variable)
#   2. <script directory>/sbr_realm_usage.cfg
#   3. /etc/sbr/sbr_realm_usage.cfg
# If no config file exists, the built-in defaults are used.
# See sbr_realm_usage.cfg.example.
#
# Output: $OUTDIR/sbr_realm_usage_<server>_<N>d_<date>.txt
#
# NOTE: a realm whose partner does NOT respond is not visible in this
# report (SBR does not write the user name to the log in that case).
# Use sbr_peers.sh (tcpdump based) for that.
# =====================================================================

PATH=/usr/sbin:/usr/bin:/sbin:/bin

# --- built-in defaults (the config file may override them) ---
LOGDIR=/opt/JNPRsbr/radius
OUTDIR=/root
DEFAULT_DAYS=30

# --- load the config file ---
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
for CFG in "${SBR_CFG:-}" "$SCRIPT_DIR/sbr_realm_usage.cfg" /etc/sbr/sbr_realm_usage.cfg; do
    if [ -n "$CFG" ] && [ -r "$CFG" ]; then
        # shellcheck disable=SC1090
        . "$CFG"
        CFG_USED=$CFG
        break
    fi
done

DAYS=${1:-$DEFAULT_DAYS}
case "$DAYS" in
    ''|*[!0-9]*) echo "Number of days must be an integer, got: $DAYS"; exit 1 ;;
esac

OUT=$OUTDIR/sbr_realm_usage_$(hostname -s)_${DAYS}d_$(date +%F).txt

[ -d "$OUTDIR" ] || { echo "Output directory $OUTDIR does not exist"; exit 1; }
cd "$LOGDIR" || { echo "Log directory $LOGDIR does not exist"; exit 1; }

# Daily logs are named YYYYMMDD.log
FILES=$(ls -t [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].log 2>/dev/null | head -n "$DAYS")
if [ -z "$FILES" ]; then
    echo "No daily logs found in $LOGDIR"
    exit 1
fi

NFILES=$(echo "$FILES" | wc -l)
FIRST=$(echo "$FILES" | tail -1)
LAST=$(echo "$FILES" | head -1)

{
    echo "Server:  $(hostname -s)"
    echo "Period:  $FIRST - $LAST  ($NFILES daily logs)"
    echo "Created: $(date '+%F %T')"
    echo "Config:  ${CFG_USED:-(built-in defaults)}"
    echo
    printf "%-22s %10s %10s %10s\n" "REALM" "ACCEPT" "REJECT" "USERS"
    printf "%-22s %10s %10s %10s\n" "-----" "------" "------" "-----"

    for f in $FILES; do
        LC_ALL=C grep -a -h -o "Sent proxy [a-z]* response for user [^ ]*" "$f"
    done | awk '
    {
        split($7, u, "@")
        r = (u[2] == "" ? "(no_realm)" : tolower(u[2]))
        realms[r] = 1
        if ($3 == "accept") { acc[r]++; seen[r "|" u[1]] = 1 }
        if ($3 == "reject") { rej[r]++ }
    }
    END {
        for (k in seen) { split(k, p, "|"); users[p[1]]++ }
        for (r in realms)
            printf "%-22s %10d %10d %10d\n", r, acc[r]+0, rej[r]+0, users[r]+0 | "sort -k4 -nr"
        close("sort -k4 -nr")
    }'
} > "$OUT"

cat "$OUT"
echo
echo "Saved to: $OUT"
