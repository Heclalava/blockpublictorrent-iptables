#!/usr/bin/env python3
"""Safely maintain the blockpublictorrent section of /etc/hosts."""

import argparse
import os
import re
import tempfile
from pathlib import Path

BEGIN = "# BEGIN BLOCKPUBLICTORRENT"
END = "# END BLOCKPUBLICTORRENT"
DOMAIN = re.compile(
    r"(?=.{1,253}$)"
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)"
    r"(?:\.(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?))+"
)


def parse_blocklist(text):
    entries = []
    for line in text.splitlines():
        fields = line.split()
        if len(fields) != 2 or fields[0] != "0.0.0.0":
            raise ValueError(f"Invalid hosts blocklist entry: {line!r}")
        domain = fields[1].lower().rstrip(".")
        if not DOMAIN.fullmatch(domain):
            raise ValueError(f"Invalid domain in hosts blocklist: {fields[1]!r}")
        entries.append(f"0.0.0.0 {domain}")

    if len(set(entries)) < 3000:
        raise ValueError("Hosts blocklist contains fewer than 3000 unique entries")

    return sorted(set(entries))


def parse_legacy_blocklist(text):
    """Return exact legacy hosts entries without trusting their domain fields."""
    entries = set()
    for line in text.splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[0] == "0.0.0.0":
            entries.add(line)
    return entries


def update_hosts(hosts_text, blocklist_text, legacy_text=None):
    entries = parse_blocklist(blocklist_text)
    lines = hosts_text.splitlines()

    begin_count = lines.count(BEGIN)
    end_count = lines.count(END)
    if begin_count != end_count or begin_count > 1:
        raise ValueError("Malformed or duplicated managed hosts markers")

    if begin_count:
        start = lines.index(BEGIN)
        finish = lines.index(END)
        if finish < start:
            raise ValueError("Managed hosts markers are out of order")
        lines = lines[:start] + lines[finish + 1:]
    elif legacy_text is not None:
        # Remove only exact entries from the previous generated blocklist.
        legacy_entries = parse_legacy_blocklist(legacy_text)
        lines = [line for line in lines if line.rstrip("\r\n") not in legacy_entries]

    while lines and not lines[-1].strip():
        lines.pop()

    if lines:
        lines.append("")
    lines.extend([BEGIN, *entries, END])
    return "\n".join(lines) + "\n"


def atomic_write(path, content):
    path = Path(path)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        if path.exists():
            os.chmod(temporary, path.stat().st_mode & 0o777)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("hosts_file", type=Path)
    parser.add_argument("new_blocklist", type=Path)
    parser.add_argument("legacy_blocklist", type=Path, nargs="?")
    args = parser.parse_args()

    legacy = None
    if args.legacy_blocklist and args.legacy_blocklist.is_file():
        legacy = args.legacy_blocklist.read_text(encoding="utf-8")

    updated = update_hosts(
        args.hosts_file.read_text(encoding="utf-8"),
        args.new_blocklist.read_text(encoding="utf-8"),
        legacy,
    )
    atomic_write(args.hosts_file, updated)


if __name__ == "__main__":
    main()
