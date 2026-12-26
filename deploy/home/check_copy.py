"""Is a copy of the VPS complete? Used by move.sh; needs only the standard library.

    python3 check_copy.py [--strict] DIR

DIR holds minecraft.tar.gz, system.tar.gz and SHA256SUMS: every file on the VPS with its checksum, listed
just before the copy. A file that is on the list but in neither archive makes the copy incomplete. A file
whose contents differ was written to while the copy ran: it is reported, and with --strict (everything on
the VPS was stopped) it fails too, except where the system itself never stops writing (/var, /tmp).
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import sys
import tarfile
from pathlib import Path

ARCHIVES = ("minecraft.tar.gz", "system.tar.gz")
# Files the system writes and deletes all the time, even with everything stopped; Docker's volumes are data.
NEVER_STILL = ("./var/", "./tmp/")
DATA = ("./var/lib/docker/volumes/", "./var/www/")
# Elsewhere, a file may go away between the list and the copy only when it is one of these.
COMES_AND_GOES = ("*/logs/*", "*.tmp", "*-wal", "*-shm", "*-journal")
# What this copy is for, so the person running it can see each one is there.
WANTED = {
    "Discord bot settings": "./srv/front-desk/repo/server/.env",
    "Discord bot database": "./srv/front-desk/repo/bot/data/front_desk.db",
    "Minecraft world": "./srv/monkey/MonkeySMP-Server/server/*/level.dat",
    "Minecraft settings": "./srv/monkey/MonkeySMP-Server/server/server.properties",
    "Minecraft backup password": "./etc/monkey-backup.env",
    "Spotify listening log": "./srv/spotifyforge/data/listening_history.jsonl",
    "Spotify login": "./srv/spotifyforge/login/*",
}
CHUNK = 1024 * 1024
SHOW = 15


def read_list(path: Path) -> dict[str, str]:
    """`sha256sum -z` output: "<64 hex>  <path>", NUL-terminated, no escaping."""
    sums = {}
    for line in path.read_bytes().decode("utf-8", "surrogateescape").split("\0"):
        if line:
            sums[line[66:]] = line[:64]
    return sums


def read_archive(path: Path) -> dict[str, str]:
    """Checksum of every file in the archive. A cut-off archive raises."""
    sums = {}
    with tarfile.open(path, "r|gz", errorlevel=2) as tar:
        for member in tar:
            if member.islnk():  # a second name for a file already in this archive
                sums[member.name] = sums.get(member.linkname, "")
            elif member.isreg():
                digest = hashlib.sha256()
                data = tar.extractfile(member)
                while block := data.read(CHUNK):
                    digest.update(block)
                sums[member.name] = digest.hexdigest()
    return sums


def restless(path: str) -> bool:
    return path.startswith(NEVER_STILL) and not path.startswith(DATA)


def compare(listed: dict[str, str], copied: dict[str, str], strict: bool) -> tuple[list[str], list[str]]:
    """(missing, changed)"""
    fleeting = () if strict else COMES_AND_GOES
    missing = [p for p in listed if p not in copied and not restless(p)
               and not any(fnmatch.fnmatchcase(p, pat) for pat in fleeting)]
    changed = [p for p in listed if p in copied and copied[p] != listed[p] and not restless(p)]
    return missing, changed


def show(title: str, paths: list[str]) -> None:
    if paths:
        print(f"{title}: {len(paths)}")
        for p in sorted(paths)[:SHOW]:
            print("  " + p[1:].encode("utf-8", "replace").decode())
        if len(paths) > SHOW:
            print(f"  and {len(paths) - SHOW} more")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("dir", type=Path)
    parser.add_argument("--strict", action="store_true", help="fail when a file outside /var differs")
    args = parser.parse_args(argv)
    try:
        listed = read_list(args.dir / "SHA256SUMS")
        copied = {}
        for name in ARCHIVES:
            copied.update(read_archive(args.dir / name))
    except (OSError, EOFError, tarfile.TarError) as e:
        print(f"The copy can't be read: {e}")
        return 1
    if not listed:
        print("The list of files is empty.")
        return 1
    missing, changed = compare(listed, copied, args.strict)
    print(f"{len(listed)} files on the VPS, {len(listed) - len(missing)} of them in the copy")
    for what, pattern in WANTED.items():
        found = fnmatch.filter(copied, pattern)
        print(f"  {what}: {'yes' if found else 'NOT FOUND on the VPS'}")
    show("MISSING from the copy", missing)
    show("Written to while it was being copied", changed)
    return 1 if missing or (args.strict and changed) else 0


if __name__ == "__main__":
    sys.exit(main())
