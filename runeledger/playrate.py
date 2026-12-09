"""How often each card appears in recent tournament decklists, from the TopDeck.gg API.

Only per-card deck counts are kept and cached; player names are never requested.
"""

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .http import post_json

TOPDECK_TOURNAMENTS = "https://topdeck.gg/api/v2/tournaments"


def normalize_name(name: str) -> str:
    """'Miss Fortune, Buccaneer' and 'Miss Fortune - Buccaneer' both become 'missfortunebuccaneer'."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


@dataclass(frozen=True)
class PlayRates:
    decks: int
    deck_counts: dict[str, int]  # normalized card name -> number of decks containing it

    def of(self, card_name: str) -> float:
        return self.deck_counts.get(normalize_name(card_name), 0) / self.decks if self.decks else 0.0


def load_play_rates(api_key: str, days: int, min_players: int, cache_dir: Path) -> PlayRates:
    cache = cache_dir / f"playrates-{date.today().isoformat()}-{days}d-{min_players}p.json"
    if cache.exists():
        data = json.loads(cache.read_text(encoding="utf-8"))
        return PlayRates(data["decks"], data["deck_counts"])

    tournaments = post_json(
        TOPDECK_TOURNAMENTS,
        {"game": "Riftbound", "format": "Constructed", "last": days,
         "participantMin": min_players, "columns": ["decklist"]},
        headers={"Authorization": api_key},
    )
    decks, deck_counts = 0, {}
    for tournament in tournaments:
        for standing in tournament["standings"]:
            cards = _deck_cards(standing.get("deckObj") or {})
            if cards:
                decks += 1
                for name in cards:
                    deck_counts[name] = deck_counts.get(name, 0) + 1

    cache_dir.mkdir(exist_ok=True)
    cache.write_text(json.dumps({"decks": decks, "deck_counts": deck_counts}), encoding="utf-8")
    return PlayRates(decks, deck_counts)


def _deck_cards(deck_obj: dict) -> set[str]:
    """Card names from every section (Legend, Mainboard, Sideboard, ...) of a structured decklist."""
    return {
        normalize_name(name)
        for section, cards in deck_obj.items()
        if section != "metadata"
        for name in cards
    }
