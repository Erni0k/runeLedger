"""Split a Piltover Archive Riftbound collection export into cards to keep and bulk."""

import argparse
import csv
import os
from pathlib import Path

from .collection import read_collection, sort_collection
from .playrate import load_play_rates
from .prices import load_catalog, usd_to_pln_rate
from .report import write_csvs, write_lists
from .stats import write_stats

REPO_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = REPO_DIR / ".cache"
ENV_FILE = REPO_DIR / ".env"


def load_env_file(path: Path) -> None:
    """Read KEY=value lines into the environment; variables already set win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.strip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def main() -> None:
    parser = argparse.ArgumentParser(prog="runeledger", description=__doc__)
    parser.add_argument("collection", type=Path, help="CSV exported from Piltover Archive")
    parser.add_argument("-o", "--output-dir", type=Path, help="where to write results (default: next to the CSV)")
    parser.add_argument("--currency", choices=["PLN", "USD"], default="PLN")
    parser.add_argument("--min-value", type=float, default=2.0,
                        help="keep every copy worth at least this much (default: 2)")
    parser.add_argument("--min-play-rate", type=float, default=3.0,
                        help="keep a deck's worth of cards in at least this %% of decks (default: 3)")
    parser.add_argument("--days", type=int, default=60, help="tournament window for play rates (default: 60)")
    parser.add_argument("--min-players", type=int, default=1,
                        help="only count tournaments with at least this many players (default: all)")
    args = parser.parse_args()
    load_env_file(ENV_FILE)

    with args.collection.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        source_columns = list(reader.fieldnames or [])
        prefixes = {row["Set Prefix"] for row in reader}

    sources = ["Prices: TCGplayer market price via tcgcsv.com"]
    rate = 1.0
    if args.currency == "PLN":
        rate = usd_to_pln_rate()
        sources.append(f"USD -> PLN: {rate} (NBP)")

    play_rates = None
    if api_key := os.environ.get("TOPDECK_API_KEY"):
        play_rates = load_play_rates(api_key, args.days, args.min_players, CACHE_DIR)
        sources.append(f"Play rates: {play_rates.decks} decklists from the last {args.days} days "
                       f"(tournaments with {args.min_players}+ players). "
                       "Data provided by TopDeck.gg (https://topdeck.gg)")
    else:
        sources.append("Play rates: not used (TOPDECK_API_KEY is not set), split by price only")
        print(f"TOPDECK_API_KEY is not set (in {ENV_FILE} or the environment): splitting by price only.")

    owned = read_collection(args.collection, load_catalog(prefixes), rate, play_rates)
    cards = sort_collection(owned, args.min_value, args.min_play_rate / 100)

    output_dir = args.output_dir or args.collection.parent
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = args.collection.stem
    import_dir = output_dir / f"{stem}-piltover-import"
    import_dir.mkdir(exist_ok=True)
    write_lists(cards, output_dir / f"{stem}-keep.xlsx", output_dir / f"{stem}-bulk.xlsx")
    write_stats(cards, output_dir / f"{stem}-stats.xlsx", args.currency, sources)
    write_csvs(cards, source_columns, import_dir / "keep.csv", import_dir / "bulk.csv")

    keep, bulk = sum(s.keep for s in cards), sum(s.bulk for s in cards)
    unmatched = sum(1 for s in cards if s.card.catalog is None)
    print(f"Keep {keep} cards, bulk {bulk} cards, {unmatched} unmatched rows -> {output_dir}")
    for source in sources[1:]:
        print(source)


if __name__ == "__main__":
    main()
