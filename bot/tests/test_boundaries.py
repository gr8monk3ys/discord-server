"""Money and data rules that are checked from the source text."""

import hashlib
import json
import re
from pathlib import Path

import db as dbmod

BOT = Path(__file__).resolve().parents[1]

COIN_WRITE = re.compile(r"(?:INTO|UPDATE|DELETE\s+FROM)\s+ledger\b|UPDATE\s+wallets\s+SET[^\"']*\bbalance\b"
                        r"|INTO\s+wallets\b|DELETE\s+FROM\s+wallets\b", re.IGNORECASE)

# One hash per shipped migration, in order. A new migration appends its hash; a line never changes.
SHIPPED = [
    "d34d88ddfd8eac02",
    "845ab3f23cbaeafa",
    "e619393829eaa382",
    "25158b5e0b8156ee",
    "ac7ae9fd2dad44fe",
    "02f42aadd0c2561b",
    "9c40b1119a7b8f56",
    "2fcd7c83e10b46e8",
    "3e57425c9895a880",
    "dbfc7aeaf9b3ef5e",
    "e8d2e716d8387483",
    "e108618bad9c1fa3",
    "1435607209426687",
    "778d9b2c0510c017",
    "e89d2787216ac89a",
    "45ef584182075ea1",
    "f2e4c5444a43136e",
    "06cc9e8506cf5e43",
    "6182436b5721a02f",
    "36ee891f5e6ea5a5",
    "990a42875d0dc8d6",
    "c343efd5656403c8",
    "6c112d267aecafa1",
    "a40c54aadbf5b647",
    "a3c0b0294dc5a8df",
    "c364b2ec2bac92ca",
    "632bd5cc506185af",
    "a4fbadad35bf2ec2",
    "58ca7f19a632a4c1",
]


def test_only_economy_moves_coins():
    offenders = [str(path.relative_to(BOT)) for path in BOT.rglob("*.py")
                 if path.relative_to(BOT).parts[0] not in ("tests", "data")
                 and path.relative_to(BOT).as_posix() not in ("economy.py", "db.py")
                 and COIN_WRITE.search(path.read_text(encoding="utf-8"))]
    assert not offenders, f"coins move only through bot/economy.py (use its *_tx functions): {offenders}"


def test_shipped_migrations_are_unchanged():
    hashes = [hashlib.sha256(json.dumps(m).encode()).hexdigest()[:16] for m in dbmod.MIGRATIONS]
    assert hashes[:len(SHIPPED)] == SHIPPED, "a shipped migration was edited: restore it and add a new MIGRATIONS entry"
    assert len(hashes) == len(SHIPPED), f"append the new migration's hash to SHIPPED: {hashes[len(SHIPPED):]}"
