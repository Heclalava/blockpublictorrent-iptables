#!/usr/bin/env python3
"""Generate current BitTorrent tracker and website blocklists."""

import ipaddress
import os
import re
import sys
import tempfile
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent

SOURCES = {
    "sakib_trackers": (
        "https://raw.githubusercontent.com/sakib-m/Pi-hole-Torrent-Blocklist/main/all-torrent-trackers.txt",
        "domains",
    ),
    "ngosang_trackers": (
        "https://raw.githubusercontent.com/ngosang/trackerslist/master/trackers_all.txt",
        "urls",
    ),
    "sakib_websites": (
        "https://raw.githubusercontent.com/sakib-m/Pi-hole-Torrent-Blocklist/main/all-torrent-websites.txt",
        "domains",
    ),
}

DOMAIN_RE = re.compile(
    r"(?=.{1,253}$)"
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)"
    r"(?:\.(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?))+"
)

MINIMUMS = {
    "sakib_trackers": 450,
    "ngosang_trackers": 50,
    "sakib_websites": 3000,
}


def fetch(url):
    request = urllib.request.Request(
        url, headers={"User-Agent": "blockpublictorrent-list-generator"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"Unexpected HTTP status {response.status}: {url}")
        return response.read().decode("utf-8", errors="strict").splitlines()


def hostname(value):
    value = value.strip().rstrip(".")
    if not value:
        return None

    try:
        value = value.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return None

    if not DOMAIN_RE.fullmatch(value):
        return None

    try:
        ipaddress.ip_address(value)
        return None
    except ValueError:
        pass

    if value in {"localhost", "localhost.localdomain"}:
        return None

    if value.endswith((".local", ".localhost", ".invalid", ".test", ".example")):
        return None

    return value


def extract(line, kind):
    line = line.strip()
    if not line or line.startswith(("#", "!", ";")):
        return None

    if kind == "urls" or "://" in line:
        try:
            host = urlsplit(line).hostname
        except ValueError:
            return None
    else:
        fields = line.split()
        host = fields[-1] if fields else None

    return hostname(host) if host else None


def load_source(name, url, kind):
    lines = fetch(url)
    valid = set()
    rejected = 0

    for line in lines:
        if not line.strip() or line.lstrip().startswith(("#", "!", ";")):
            continue
        domain = extract(line, kind)
        if domain:
            valid.add(domain)
        else:
            rejected += 1

    minimum = MINIMUMS[name]
    if len(valid) < minimum:
        raise RuntimeError(
            f"{name}: only {len(valid)} valid domains; minimum is {minimum}"
        )

    print(f"{name}: {len(valid)} unique domains; {rejected} rejected entries")
    return valid


def build_blocklists(trackers, websites):
    blocked_domains = trackers | websites
    tracker_text = "".join(domain + "\n" for domain in sorted(trackers))
    hosts_text = "".join(
        "0.0.0.0 " + domain + "\n"
        for domain in sorted(blocked_domains)
    )
    return tracker_text, hosts_text


def atomic_write_pair(outputs):
    staged = {}

    try:
        for path, content in outputs.items():
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", newline="\n",
                dir=path.parent, delete=False
            ) as handle:
                temporary = Path(handle.name)
                handle.write(content)

            mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
            os.chmod(temporary, mode)
            staged[path] = temporary

        for path, temporary in staged.items():
            temporary.replace(path)
    finally:
        for temporary in staged.values():
            if temporary.exists():
                temporary.unlink()


def main():
    loaded = {}
    for name, (url, kind) in SOURCES.items():
        loaded[name] = load_source(name, url, kind)

    trackers = loaded["sakib_trackers"] | loaded["ngosang_trackers"]
    websites = loaded["sakib_websites"]

    if len(trackers) < 450 or len(websites) < 3000:
        raise RuntimeError("Combined list validation failed")

    tracker_text, hosts_text = build_blocklists(trackers, websites)

    atomic_write_pair({
        ROOT / "trackers": tracker_text,
        ROOT / "hostsTrackers": hosts_text,
    })

    print()
    print(f"Generated trackers: {len(trackers)}")
    print(f"Generated hosts entries: {len(trackers | websites)}")
    print("Updated trackers and hostsTrackers successfully.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
