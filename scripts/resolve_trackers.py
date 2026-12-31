#!/usr/bin/env python3
"""Resolve tracker domains directly; exclude CDN and shared IPv4 addresses."""

import argparse
import ipaddress
import math
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

CLOUDFLARE = tuple(map(ipaddress.ip_network, (
    "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22",
    "103.31.4.0/22", "141.101.64.0/18", "108.162.192.0/18",
    "190.93.240.0/20", "188.114.96.0/20", "197.234.240.0/22",
    "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/12",
    "172.64.0.0/13", "131.0.72.0/22",
)))


def resolve_domain(domain):
    result = subprocess.run(
        ["host", "-4", "-W", "2", domain, "1.1.1.1"],
        capture_output=True, text=True, timeout=5,
    )
    return re.findall(r"has address (\d+\.\d+\.\d+\.\d+)",
                      result.stdout)


def resolve_trackers(domains, resolver=resolve_domain,
                     min_resolved_ratio=0.70, min_unique_addresses=50):
    owners = defaultdict(set)
    failed = []
    resolved = 0

    for domain in domains:
        try:
            values = resolver(domain)
            global_addresses = {
                ipaddress.IPv4Address(value) for value in values
            }
        except (OSError, subprocess.SubprocessError, ValueError):
            global_addresses = set()

        global_addresses = {ip for ip in global_addresses if ip.is_global}
        if not global_addresses:
            failed.append(domain)
            continue

        resolved += 1

        for address in global_addresses:
            if not any(address in network for network in CLOUDFLARE):
                owners[str(address)].add(domain)

    minimum = math.ceil(len(domains) * min_resolved_ratio)
    if resolved < minimum:
        raise ValueError(
            f"Only {resolved}/{len(domains)} domains resolved; minimum is {minimum}"
        )

    addresses = sorted(ip for ip, names in owners.items() if len(names) == 1)
    if len(addresses) < min_unique_addresses:
        raise ValueError(
            f"Only {len(addresses)} exclusive non-Cloudflare IPv4 addresses; "
            f"minimum is {min_unique_addresses}"
        )

    return addresses, failed, resolved


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    domains = args.input.read_text(encoding="utf-8").splitlines()
    addresses, failed, resolved = resolve_trackers(domains)
    args.output.write_text("\n".join(addresses) + "\n", encoding="utf-8")
    print(f"Resolved {resolved}/{len(domains)} domains; "
          f"wrote {len(addresses)} exclusive non-Cloudflare IPv4 addresses.")
    if failed:
        print(f"Skipped {len(failed)} unresolved domains:", file=sys.stderr)
        for domain in failed:
            print(f"  {domain}", file=sys.stderr)


if __name__ == "__main__":
    main()
