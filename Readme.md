Forked this from mrlongshen/blockpublictorrent-iptables in order to better maintain the trackers blacklists. I use this on some of my VPN servers to block clients from using torrents and getting DMCA complaints against the servers. 

## Requirements

- Debian-based Linux server with IPv4 support.
- Root privileges.
- Internet access for downloading blocklists and resolving tracker domains.
- Required packages: `curl`, `python3`, `bind9-host`, `iptables`, and `iptables-persistent`.

Install dependencies on Debian as root:

```bash
apt-get update && apt-get install -y curl python3 bind9-host iptables iptables-persistent
```

The standard Debian `coreutils` package provides additional utilities used by the script.

## Installation

```bash
wget https://github.com/Heclalava/blockpublictorrent-iptables/raw/main/bt.sh
chmod +x bt.sh
bash bt.sh
```

## Daily updates

Add a root crontab entry manually, for example:

```cron
0 5 * * * /bin/bash /root/bt.sh
```

Each run performs the full update: IPv4 firewall rules, `/etc/trackers`, and the managed `/etc/hosts` block. The installer does not modify the root crontab.

## Firewall

Tracker domains are queried directly against `1.1.1.1` on the VPS, bypassing local `/etc/hosts` overrides. Only globally routable IPv4 addresses outside Cloudflare's published IPv4 ranges are considered. An address returned by more than one tracker hostname is excluded; the remaining exclusive addresses populate the dedicated `BLOCKPUBLICTORRENT` chain, hooked into `INPUT`, `FORWARD`, and `OUTPUT`. The update aborts if fewer than 70% of tracker domains resolve or fewer than 50 exclusive non-Cloudflare IPv4 addresses remain, leaving the firewall unchanged. The script saves the live IPv4 ruleset to `/etc/iptables/rules.v4`. IPv6 rules are not modified. Shared-IP detection only compares the listed tracker hostnames and cannot establish that an address has no unrelated services.

## Hosts file

Tracker and torrent website domains are maintained as `0.0.0.0` entries between `# BEGIN BLOCKPUBLICTORRENT` and `# END BLOCKPUBLICTORRENT` in `/etc/hosts`. Other entries, including VPS hostname mappings, are preserved. On first migration, exact entries from `/root/hostsTrackers` are removed if that legacy file exists. Subsequent runs replace only the marked section. Applications using custom DNS or DNS-over-HTTPS may bypass `/etc/hosts`; the firewall IP rules provide additional coverage where safe exclusive addresses are available.


## Automated blocklist updates

GitHub Actions regenerates the lists daily at 03:17 UTC. You can also start the workflow manually from the repository's Actions tab.

Upstream sources:
- Sakib-M Pi-hole Torrent Blocklist: tracker and torrent website domains.
- ngosang/trackerslist: tracker URLs converted to hostnames.

Generated files:
- `trackers`: unique, sorted tracker hostnames.
- `hostsTrackers`: unique, sorted tracker and torrent website domains mapped to `0.0.0.0`.

Lists are regenerated from current upstream data; removed entries are not retained indefinitely. The workflow tests the generator before committing changed lists.

Workflow: `.github/workflows/update-lists.yml`
Generator: `scripts/update_lists.py`

Hosts helper: `scripts/manage_hosts.py`
Tracker resolver: `scripts/resolve_trackers.py`
