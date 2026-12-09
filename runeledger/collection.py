"""The user's collection and the keep / bulk decision for each row."""

import csv
from dataclasses import dataclass
from pathlib import Path

from .playrate import PlayRates
from .prices import CatalogCard, Prices, pick_price

DOMAINS = ["Fury", "Calm", "Mind", "Body", "Chaos", "Order"]
GROUPS = ["Legends", "Battlefields", *DOMAINS, "Multi & Colorless", "Runes", "Tokens", "Unmatched"]

# Copies of one card worth keeping for decks; extra playable copies go to bulk.
DECK_COPIES = {"Legend": 1, "Battlefield": 1, "Rune": 12}
DEFAULT_DECK_COPIES = 3


@dataclass(frozen=True)
class OwnedCard:
    row: dict[str, str]  # original CSV row, written back to keep/bulk CSVs
    catalog: CatalogCard | None
    price: float | None
    play_rate: float | None
    note: str

    @property
    def name(self) -> str:
        return self.row["Card Name"]

    @property
    def quantity(self) -> int:
        return int(self.row["Quantity"])

    @property
    def foil(self) -> bool:
        return self.row["Foil"].lower() == "true"

    @property
    def group(self) -> str:
        if self.catalog is None:
            return "Unmatched"
        card_type, domains = self.catalog.card_type, self.catalog.domains
        if card_type in ("Legend", "Battlefield"):
            return card_type + "s"
        if card_type == "Rune":
            return "Runes"
        if "Token" in card_type:
            return "Tokens"
        if len(domains) == 1 and domains[0] in DOMAINS:
            return domains[0]
        return "Multi & Colorless"

    @property
    def deck_copies(self) -> int:
        return DECK_COPIES.get(self.catalog.card_type if self.catalog else "", DEFAULT_DECK_COPIES)


@dataclass(frozen=True)
class Sorted:
    card: OwnedCard
    keep: int
    bulk: int
    reason: str


def read_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        return list(reader.fieldnames or []), list(reader)


def price_collection(rows: list[dict[str, str]], catalog: dict[str, CatalogCard], prices: Prices,
                     factor: float, play_rates: PlayRates | None) -> list[OwnedCard]:
    owned = []
    for row in rows:
        number = row["Variant Number"]
        if number in prices:
            price, note = pick_price(prices[number], row["Foil"].lower() == "true", factor)
        else:
            price, note = None, "no price found"
        play_rate = play_rates.of(row["Card Name"]) if play_rates else None
        owned.append(OwnedCard(row, catalog.get(number), price, play_rate, note))
    return owned


def sort_collection(owned: list[OwnedCard], min_value: float, min_play_rate: float) -> list[Sorted]:
    """Keep every valuable copy and a deck's worth of each playable card; the rest is bulk.

    Rows are visited from most to least valuable, so the deck copies kept are the best ones
    (foils before non-foils, across reprints of the same card).
    """
    kept_for_decks: dict[str, int] = {}
    result = []
    for card in sorted(owned, key=lambda c: -(c.price or 0)):
        already = kept_for_decks.get(card.name, 0)
        if card.price is not None and card.price >= min_value:
            kept_for_decks[card.name] = already + card.quantity
            result.append(Sorted(card, card.quantity, 0, "valuable"))
        elif card.play_rate is not None and card.play_rate >= min_play_rate:
            keep = max(0, min(card.quantity, card.deck_copies - already))
            kept_for_decks[card.name] = already + keep
            result.append(Sorted(card, keep, card.quantity - keep, "playable"))
        else:
            result.append(Sorted(card, 0, card.quantity, "bulk"))
    return result
