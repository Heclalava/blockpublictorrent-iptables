Forked this from mrlongshen/blockpublictorrent-iptables in order to better maintain the trackers blacklists. I use this on some of my VPN servers to block clients from using torrents and getting DMCA complaints against the servers. 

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

Tracker domains are resolved on the VPS to unique, globally routable IPv4 addresses. These addresses populate the dedicated `BLOCKPUBLICTORRENT` chain, hooked into `INPUT`, `FORWARD`, and `OUTPUT`. Unresolved domains and non-global addresses are skipped. The update aborts if fewer than 75% of tracker domains resolve or fewer than 50 unique IPv4 addresses are obtained, leaving the firewall unchanged. The script saves the live IPv4 ruleset to `/etc/iptables/rules.v4`. IPv6 rules are not modified.

## Hosts file

Website entries are maintained between `# BEGIN BLOCKPUBLICTORRENT` and `# END BLOCKPUBLICTORRENT` in `/etc/hosts`. Other entries, including VPS hostname mappings, are preserved. On first migration, exact entries from `/root/hostsTrackers` are removed if that legacy file exists. Subsequent runs replace only the marked section.


## Automated blocklist updates

GitHub Actions regenerates the lists daily at 03:17 UTC. You can also start the workflow manually from the repository's Actions tab.

Upstream sources:
- Sakib-M Pi-hole Torrent Blocklist: tracker and torrent website domains.
- ngosang/trackerslist: tracker URLs converted to hostnames.

Generated files:
- `trackers`: unique, sorted tracker hostnames.
- `hostsTrackers`: unique, sorted torrent website domains mapped to `0.0.0.0`.

Lists are regenerated from current upstream data; removed entries are not retained indefinitely. The workflow tests the generator before committing changed lists.

Workflow: `.github/workflows/update-lists.yml`
Generator: `scripts/update_lists.py`

Hosts helper: `scripts/manage_hosts.py`
Tracker resolver: `scripts/resolve_trackers.py`
