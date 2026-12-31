#!/usr/bin/env python3
"""Resolve tracker hostnames to unique IPv4 addresses."""

import argparse
import ipaddress
import math
import socket
import sys
from pathlib import Path


def resolve_trackers(domains, resolver=socket.getaddrinfo,
                     min_resolved_ratio=0.75, min_unique_addresses=50):
    addresses = set()
    resolved = 0
    failed = []

    for domain in domains:
        try:
            results = resolver(domain, None, socket.AF_INET, socket.SOCK_STREAM)
            found = set()
            for item in results:
                address = ipaddress.IPv4Address(item[4][0])
                if address.is_global:
                    found.add(str(address))
        except socket.gaierror:
            found = set()

        if found:
            resolved += 1
            addresses.update(found)
        else:
            failed.append(domain)

    minimum = math.ceil(len(domains) * min_resolved_ratio)
    if resolved < minimum:
        raise ValueError(
            f"Only {resolved}/{len(domains)} domains resolved; "
            f"minimum is {minimum}"
        )
    if len(addresses) < min_unique_addresses:
        raise ValueError(
            f"Only {len(addresses)} unique IPv4 addresses resolved; "
            f"minimum is {min_unique_addresses}"
        )

    return sorted(addresses), failed, resolved


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    domains = args.input.read_text(encoding="utf-8").splitlines()
    addresses, failed, resolved = resolve_trackers(domains)

    args.output.write_text("\n".join(addresses) + "\n", encoding="utf-8")
    print(
        f"Resolved {resolved}/{len(domains)} domains "
        f"to {len(addresses)} unique IPv4 addresses."
    )
    if failed:
        print(f"Skipped {len(failed)} unresolved domains:", file=sys.stderr)
        for domain in failed:
            print(f"  {domain}", file=sys.stderr)


if __name__ == "__main__":
    main()
