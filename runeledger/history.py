"""Snapshots of each run, to report cards that moved between keep and bulk since the last one.

One snapshot per day is kept in the history folder; a run compares itself with the latest
snapshot from an earlier day, so several runs on one day all compare with the same baseline.
"""

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .collection import Sorted


@dataclass(frozen=True)
class Snapshot:
    day: str
    currency: str
    price_source: str
    cards: dict[str, dict]  # "OGN-011 foil" -> name, keep, bulk, price, play_rate, reason


@dataclass(frozen=True)
class Change:
    name: str
    number: str
    foil: bool
    change: str  # "to keep", "to bulk", "new", "removed"
    keep_before: int
    keep_now: int
    price_before: float | None
    price_now: float | None
    play_before: float | None
    play_now: float | None
    reason_before: str
    reason_now: str


def snapshot_of(cards: list[Sorted], currency: str, price_source: str) -> Snapshot:
    entries: dict[str, dict] = {}
    for s in cards:
        entry = entries.setdefault(_key(s), {"name": s.card.name, "keep": 0, "bulk": 0, "price": s.card.price,
                                             "play_rate": s.card.play_rate, "reason": s.reason})
        entry["keep"] += s.keep
        entry["bulk"] += s.bulk
    return Snapshot(date.today().isoformat(), currency, price_source, entries)


def load_previous(history_dir: Path, today: str) -> Snapshot | None:
    earlier = sorted(p for p in history_dir.glob("*.json") if p.stem < today)
    if not earlier:
        return None
    return Snapshot(**json.loads(earlier[-1].read_text(encoding="utf-8")))


def save(snapshot: Snapshot, history_dir: Path) -> None:
    history_dir.mkdir(exist_ok=True)
    path = history_dir / f"{snapshot.day}.json"
    path.write_text(json.dumps(snapshot.__dict__, ensure_ascii=False, indent=1), encoding="utf-8")


def compare(previous: Snapshot, current: Snapshot) -> list[Change]:
    changes = []
    for key in sorted(previous.cards.keys() | current.cards.keys()):
        before, now = previous.cards.get(key), current.cards.get(key)
        if before and now and before["keep"] == now["keep"]:
            continue
        if before is None:
            kind = "new"
        elif now is None:
            kind = "removed"
        else:
            kind = "to keep" if now["keep"] > before["keep"] else "to bulk"
        number, _, foil = key.partition(" ")
        changes.append(Change(
            name=(now or before)["name"], number=number, foil=foil == "foil", change=kind,
            keep_before=before["keep"] if before else 0, keep_now=now["keep"] if now else 0,
            price_before=before["price"] if before else None, price_now=now["price"] if now else None,
            play_before=before["play_rate"] if before else None, play_now=now["play_rate"] if now else None,
            reason_before=before["reason"] if before else "", reason_now=now["reason"] if now else "",
        ))
    order = ["to keep", "to bulk", "new", "removed"]
    return sorted(changes, key=lambda c: (order.index(c.change), c.name))


def _key(s: Sorted) -> str:
    return f"{s.card.row['Variant Number']} {'foil' if s.card.foil else 'normal'}"
