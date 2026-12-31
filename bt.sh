#!/bin/bash
set -Eeuo pipefail

REPO="https://raw.githubusercontent.com/Heclalava/blockpublictorrent-iptables/main"
CHAIN="BLOCKPUBLICTORRENT"
WORK="$(mktemp -d)"
TRACKERS="$WORK/trackers"
HOSTS="$WORK/hostsTrackers"
HELPER="$WORK/manage_hosts.py"
RESOLVER="$WORK/resolve_trackers.py"
ADDRESSES="$WORK/tracker-addresses"
RULES="$WORK/firewall.rules"
SAVE="$WORK/rules.v4"
TRACKERS_TMP="/etc/.trackers.$$"
RULES_TMP="/etc/iptables/.rules.v4.$$"

cleanup() {
    rm -rf "$WORK"
    rm -f "$TRACKERS_TMP" "$RULES_TMP"
}
trap cleanup EXIT

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

[[ $EUID -eq 0 ]] || fail "Run this script as root."

for cmd in curl python3 iptables iptables-restore iptables-save install mv; do
    command -v "$cmd" >/dev/null 2>&1 || fail "Required command missing: $cmd"
done

[[ -d /etc/iptables ]] || fail "/etc/iptables does not exist."

echo "Downloading current blocklists ..."
curl -fsSLo "$TRACKERS" "$REPO/trackers" || fail "Tracker download failed."
curl -fsSLo "$HOSTS" "$REPO/hostsTrackers" || fail "Website blocklist download failed."
curl -fsSLo "$HELPER" "$REPO/scripts/manage_hosts.py" || fail "Hosts helper download failed."
curl -fsSLo "$RESOLVER" "$REPO/scripts/resolve_trackers.py" || fail "Tracker resolver download failed."

python3 - "$TRACKERS" "$HOSTS" "$HELPER" <<'PY'
import importlib.util
import re
import sys
from pathlib import Path

trackers, hosts, helper = map(Path, sys.argv[1:])
spec = importlib.util.spec_from_file_location("manage_hosts", helper)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

lines = trackers.read_text(encoding="utf-8").splitlines()
domain = re.compile(
    r"(?=.{1,253}$)"
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)"
    r"(?:\.(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?))+"
)
if len(lines) < 450 or len(lines) != len(set(lines)):
    raise SystemExit("Invalid tracker list size or duplicate entries")
if any(not domain.fullmatch(line) for line in lines):
    raise SystemExit("Tracker list contains an invalid hostname")

module.parse_blocklist(hosts.read_text(encoding="utf-8"))
print(f"Validated {len(lines)} trackers and website entries.")
PY

echo "Resolving tracker domains to IPv4 addresses ..."
python3 "$RESOLVER" "$TRACKERS" "$ADDRESSES" ||
    fail "Tracker DNS resolution failed; firewall was not changed."

echo "Preparing IPv4 firewall update ..."

{
    echo '*filter'
    echo "-F $CHAIN"
    while IFS= read -r address; do
        [[ -n "$address" ]] || continue
        printf -- '-A %s -d %s -j DROP\n' "$CHAIN" "$address"
    done < "$ADDRESSES"
    echo COMMIT
} > "$RULES"

# Create the dedicated chain if this is the first installation.
if ! iptables -w -nL "$CHAIN" >/dev/null 2>&1; then
    iptables -w -N "$CHAIN" || fail "Could not create firewall chain."
fi

# Replace only this chain's rules in one restore transaction.
iptables-restore --wait --noflush < "$RULES" ||
    fail "Could not update the dedicated firewall chain."

# Install missing hooks. Existing unrelated rules are untouched.
for parent in INPUT FORWARD OUTPUT; do
    if ! iptables -w -C "$parent" -j "$CHAIN" 2>/dev/null; then
        iptables -w -I "$parent" 1 -j "$CHAIN" ||
            fail "Could not install the $parent hook."
    fi
done

echo "Saving IPv4 firewall rules ..."
iptables-save > "$SAVE" || fail "Could not export IPv4 firewall rules."
install -m 0600 "$SAVE" "$RULES_TMP"
mv -f "$RULES_TMP" /etc/iptables/rules.v4

echo "Updating /etc/trackers ..."
install -m 0644 "$TRACKERS" "$TRACKERS_TMP"
mv -f "$TRACKERS_TMP" /etc/trackers

echo "Updating managed hosts entries ..."
LEGACY=""
[[ -f /root/hostsTrackers ]] && LEGACY="/root/hostsTrackers"

if [[ -n "$LEGACY" ]]; then
    python3 "$HELPER" /etc/hosts "$HOSTS" "$LEGACY" ||
        fail "Hosts file update failed."
else
    python3 "$HELPER" /etc/hosts "$HOSTS" ||
        fail "Hosts file update failed."
fi

# Retire only the known legacy generated cron script.
if [[ -f /etc/cron.daily/denypublic ]] &&
   grep -Fq 'L=$(/usr/bin/sort /etc/trackers | /usr/bin/uniq)' /etc/cron.daily/denypublic; then
    rm -f /etc/cron.daily/denypublic
fi

echo "Torrent blocklists and IPv4 firewall rules updated successfully."
