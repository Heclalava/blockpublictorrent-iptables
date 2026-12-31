Forked this from mrlongshen/blockpublictorrent-iptables in order to better maintain the trackers blacklists. I use this on some of my VPN servers to block clients from using torrents and getting DMCA complaints against the servers. 

Install

```wget https://github.com/Heclalava/blockpublictorrent-iptables/raw/main/bt.sh && chmod +x bt.sh && bash bt.sh```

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
