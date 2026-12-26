"""Tests for deploy/home/check_copy.py: it must never call an incomplete copy of the VPS complete."""

import hashlib
import importlib.util
import io
import tarfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "home" / "check_copy.py"
spec = importlib.util.spec_from_file_location("check_copy", SCRIPT)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

WORLD = "./srv/monkey/MonkeySMP-Server/server/world/level.dat"
ENV = "./srv/front-desk/repo/server/.env"
LOG = "./var/log/syslog"
VOLUME = "./var/lib/docker/volumes/kuma/_data/kuma.db"


def make(tmp_path, listed, minecraft, system):
    """`listed` is what the VPS had; the other two are what the archives hold."""
    (tmp_path / "SHA256SUMS").write_bytes(b"".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\0".encode() for name, data in listed.items()))
    for archive, files in (("minecraft.tar.gz", minecraft), ("system.tar.gz", system)):
        with tarfile.open(tmp_path / archive, "w:gz") as tar:
            for name, data in files.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
    return tmp_path


def run(folder, *flags):
    return C.main([*flags, str(folder)])


def test_a_whole_copy_passes(tmp_path, capsys):
    files = {ENV: b"a", "./srv/odd name \xe9/new\nline": b"b"}
    assert run(make(tmp_path, {WORLD: b"w", **files}, {WORLD: b"w"}, files), "--strict") == 0
    out = capsys.readouterr().out
    assert "3 files on the VPS, 3 of them in the copy" in out
    assert "Minecraft world: yes" in out
    assert "Spotify login: NOT FOUND" in out


@pytest.mark.parametrize("name", [ENV, WORLD, VOLUME])
def test_a_file_that_did_not_arrive_fails(tmp_path, capsys, name):
    assert run(make(tmp_path, {name: b"x", "./etc/hosts": b"h"}, {}, {"./etc/hosts": b"h"})) == 1
    assert "MISSING from the copy: 1" in capsys.readouterr().out


def test_a_changed_file_is_reported_and_fails_only_when_everything_was_stopped(tmp_path, capsys):
    folder = make(tmp_path, {WORLD: b"old"}, {WORLD: b"new"}, {})
    assert run(folder) == 0
    assert "Written to while it was being copied: 1" in capsys.readouterr().out
    assert run(folder, "--strict") == 1


def test_the_system_s_own_churn_never_fails_but_docker_volumes_count(tmp_path):
    assert run(make(tmp_path, {LOG: b"1", "./etc/hosts": b"h"}, {}, {"./etc/hosts": b"h"}), "--strict") == 0
    assert run(make(tmp_path, {VOLUME: b"1"}, {}, {VOLUME: b"2"}), "--strict") == 1


def test_a_rotated_log_may_go_away_only_while_things_run(tmp_path):
    log = "./srv/monkey/MonkeySMP-Server/server/logs/latest.log"
    folder = make(tmp_path, {log: b"1"}, {}, {})
    assert run(folder) == 0
    assert run(folder, "--strict") == 1


def test_a_second_name_for_a_file_counts(tmp_path):
    folder = make(tmp_path, {ENV: b"a", "./srv/link": b"a"}, {}, {})
    with tarfile.open(folder / "system.tar.gz", "w:gz") as tar:
        info = tarfile.TarInfo(ENV)
        info.size = 1
        tar.addfile(info, io.BytesIO(b"a"))
        link = tarfile.TarInfo("./srv/link")
        link.type, link.linkname = tarfile.LNKTYPE, ENV
        tar.addfile(link)
    assert run(folder, "--strict") == 0


def test_a_cut_off_archive_or_an_empty_list_fails(tmp_path, capsys):
    big = {ENV: bytes(range(256)) * 4000}
    folder = make(tmp_path, big, {}, big)
    whole = (folder / "system.tar.gz").read_bytes()
    (folder / "system.tar.gz").write_bytes(whole[: len(whole) // 2])
    assert run(folder) == 1
    assert "can't be read" in capsys.readouterr().out
    assert run(make(tmp_path, {}, {}, {})) == 1
