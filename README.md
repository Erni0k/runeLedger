# runeLedger

Splits a Riftbound card collection exported from Piltover Archive (CSV) into cards to keep and bulk.

A card goes to **keep** if it is:

- **valuable**: worth at least `--min-value` (default 2 PLN). Every copy is kept.
- **playable**: in at least `--min-play-rate` percent of tournament decks from the last `--days` days (default 3% and 60 days). A deck's worth of copies is kept (3, or 1 for legends and battlefields, 12 for runes), the most valuable copies first. Extra copies go to bulk.

Everything else goes to **bulk**.

## Output

Next to the CSV (or in `-o folder`) you get:

- `<name>-keep.xlsx` and `<name>-bulk.xlsx`: **for reading**. Cards are grouped in the order Legends, Battlefields, Fury, Calm, Mind, Body, Chaos, Order, Multi & Colorless, Runes, Tokens. Each group is sorted from the most valuable card down, with a thick line between groups. Every card shows its type, domain, price, play rate and the reason for the decision, and the header filter can show a single group.
- `<name>-stats.xlsx`: collection statistics, with these sheets:
  - **Overview**: number of cards, unique cards and foils; value of the whole collection and of the keep and bulk parts; how many cards were kept as valuable and how many as playable; data sources
  - **Changes**: cards that moved since the previous run: **to keep** or **to bulk** (with price, play rate and reason before and now), plus **new** and **removed** cards. The same moves are printed in the console.
  - **Groups**, **Sets**, **Rarities**: card counts, keep/bulk and value by group, set and rarity
  - **Most valuable**: the 20 most valuable cards
  - **Most played**: the 20 owned cards most played in tournaments (only with a TopDeck.gg key)
- `<name>-piltover-import\keep.csv` and `bulk.csv`: **only for importing into Piltover Archive**. They have exactly the same format as the export, with only the quantity changed. In Excel with a Polish (or other comma-decimal) locale they open as a single column, because Excel expects semicolons there while Piltover uses commas.

## Data sources

- Card type and domain: TCGplayer via [tcgcsv.com](https://tcgcsv.com), matched by card number.
- Prices: **Cardmarket** by default, using the trend from its public price guide, in EUR, separately for foil and non-foil. Cardmarket does not list card numbers, so each card is matched by name within the Cardmarket expansion that shares the most card names with its set. When several printings share a name (e.g. standard and alternate art), a Standard variant takes the cheapest and any other variant the most expensive. With `--prices tcgplayer` prices come from TCGplayer instead (US market, in USD). Prices are converted at the NBP (National Bank of Poland) average exchange rate.
- Play rates: decklists from completed tournaments. Data provided by [TopDeck.gg](https://topdeck.gg).

Play rates need a free TopDeck.gg API key, which you can generate at <https://topdeck.gg/developers>. Without a key the script splits cards by price only. Copy `.env.example` to `.env` and put your key in it:

```
TOPDECK_API_KEY=your-key
```

`.env` is listed in `.gitignore`, so the key never reaches the repo. You can also set the `TOPDECK_API_KEY` environment variable instead of using the file. Downloaded play rates are cached per day in `.cache/`, so later runs on the same day don't call the API again.

## History

Each run saves a snapshot of every card's decision in `.history/` (one file per day, ignored by git). A run compares itself with the latest snapshot from an earlier day, so running the script several times on one day always compares against the same baseline. The first run has nothing to compare with yet.

## Installation

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Usage

```powershell
.venv\Scripts\python -m runeledger "C:\path\to\piltover-collection.csv"
```

Options:

- `-o folder`: where to write the results
- `--prices tcgplayer`: prices from TCGplayer instead of Cardmarket
- `--currency EUR` or `--currency USD`: output currency (`--min-value` is then in that currency too)
- `--min-value 5`: value threshold per card
- `--min-play-rate 5`: play rate threshold, in percent
- `--days 30`: how many recent days of tournaments to use
- `--min-players 16`: only count tournaments with at least this many players (default: all, including small local events)
