"""`move.sh rebuild` (deploy/home/move.sh): a bad off-site backup never replaces the bot's database, and the
one it does replace is kept whole. Runs the script's own functions on made-up data; no network, no root."""

import gzip
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest

MOVE = Path(__file__).resolve().parents[2] / "deploy" / "home" / "move.sh"
# The script without its last part, which picks the step to run, and with the data folder of our choice.
LOAD = """eval "$(sed -e '/^case "${1:-}" in$/,$d' -e "s|^REPO=.*|REPO=$FAKE_REPO|" "$0")"; """
STUBS = {
    "gh": '#!/bin/sh\ncp -R "$FAKE_BACKUPS" "$4"\n',          # gh repo clone REPO DIR
    "age": '#!/bin/sh\ncp "$6" "$5"\n',                       # age -d -i KEY -o OUT FILE
    # docker compose run ... sh -c SCRIPT: the script itself, on the made-up data folder
    "docker": '#!/bin/bash\nscript=${*: -1}\nexec sh -c "${script//\\/app\\/bot\\/data/$FAKE_REPO/data}"\n',
}


@pytest.fixture
def run(tmp_path):
    for name in ("bin", "home", "backups", "out", "repo/data"):
        (tmp_path / name).mkdir(parents=True)
    for name, text in STUBS.items():
        (tmp_path / "bin" / name).write_text(text)
        (tmp_path / "bin" / name).chmod(0o755)
    (tmp_path / "home" / "key.txt").write_text("AGE-SECRET-KEY-MADE-UP\n")
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}", "HOME": str(tmp_path / "home"),
           "FAKE_REPO": str(tmp_path / "repo"), "FAKE_BACKUPS": str(tmp_path / "backups")}

    def go(script, stdin=b""):
        return subprocess.run(["bash", "-c", LOAD + script, str(MOVE), str(tmp_path / "out")], env=env, input=stdin,
                              capture_output=True, timeout=60)
    return go


def database(path, *statements):
    conn = sqlite3.connect(path)
    for statement in statements:
        conn.execute(statement)
    conn.commit()
    conn.close()
    return path.read_bytes()


def bot_database(path):
    return database(path, "CREATE TABLE wallets (coins)", "INSERT INTO wallets VALUES (250)")


def fetch(run, tmp_path, packed):
    (tmp_path / "backups" / "front_desk-2026-12-20-0400.db.gz.age").write_bytes(packed)
    return run('newest_backup "$1"')


def test_a_whole_backup_arrives_as_it_was(run, tmp_path):
    db = bot_database(tmp_path / "made.db")
    done = fetch(run, tmp_path, gzip.compress(db))
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "out" / "front_desk.db").read_bytes() == db


def test_a_backup_that_is_not_the_bots_database_stops_it(run, tmp_path):
    # SQLite calls both of the first two "ok": an empty file is a valid, empty database.
    for bad in (b"", database(tmp_path / "other.db", "CREATE TABLE notes (x)"), b"not a database"):
        shutil.rmtree(tmp_path / "out")
        (tmp_path / "out").mkdir()
        done = fetch(run, tmp_path, gzip.compress(bad))
        assert done.returncode != 0 and b"STOPPED: the backup is damaged" in done.stderr, (bad[:20], done)


def test_a_cut_off_or_missing_backup_says_so(run, tmp_path):
    done = fetch(run, tmp_path, gzip.compress(bot_database(tmp_path / "made.db"))[:-40])
    assert done.returncode != 0 and b"STOPPED: the backup is damaged" in done.stderr, done
    for path in (tmp_path / "backups").iterdir():
        path.unlink()
    shutil.rmtree(tmp_path / "out" / "backups")
    done = run('newest_backup "$1"')
    assert done.returncode != 0 and b"STOPPED: there is no backup" in done.stderr, done


def test_the_replaced_database_keeps_what_was_only_in_its_wal(run, tmp_path):
    data = tmp_path / "repo" / "data"
    live = sqlite3.connect(tmp_path / "live.db")
    live.execute("PRAGMA journal_mode = WAL")
    live.execute("CREATE TABLE wallets (coins)")
    live.commit()
    live.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    live.execute("INSERT INTO wallets VALUES (999)")
    live.commit()  # still open, so this row is only in the WAL, as after a power cut
    for end in ("", "-wal", "-shm"):
        shutil.copy(f"{tmp_path / 'live.db'}{end}", f"{data / 'front_desk.db'}{end}")
    live.close()

    new = bot_database(tmp_path / "made.db")
    done = run('sh -c "$PUT_DB"', stdin=new)
    assert done.returncode == 0, done.stderr
    assert (data / "front_desk.db").read_bytes() == new
    assert not list(data.glob("front_desk.db-*"))  # the old WAL must never sit next to the new database
    [kept] = [p for p in data.glob("front_desk.db.before-*") if not p.name.endswith(("-wal", "-shm"))]
    conn = sqlite3.connect(kept)
    assert conn.execute("SELECT coins FROM wallets").fetchall() == [(999,)]
    conn.close()
