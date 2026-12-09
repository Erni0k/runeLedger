"""Sort a Piltover Archive Riftbound collection export into an Excel workbook.

Cards are grouped into Legends, Battlefields, one sheet per domain, multi-domain
and colorless cards, Runes and Tokens. Each sheet is sorted by price, highest
first. Card types, domains and prices come from TCGplayer via tcgcsv.com.
"""

import argparse
import csv
import json
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

TCGCSV = "https://tcgcsv.com/tcgplayer/89"
NBP_USD_RATE = "https://api.nbp.pl/api/exchangerates/rates/a/usd/?format=json"
USER_AGENT = "runeLedger/0.1"

DOMAINS = ["Fury", "Calm", "Mind", "Body", "Chaos", "Order"]
SHEET_ORDER = ["Legends", "Battlefields", *DOMAINS, "Multi & Colorless", "Runes", "Tokens", "Unmatched"]
COLUMNS = ["Card", "Number", "Type", "Domain", "Rarity", "Foil", "Qty", "Price", "Total", "Note"]

HEADER_FONT = Font(bold=True)
VALUABLE_FILL = PatternFill("solid", fgColor="FFF2CC")


@dataclass(frozen=True)
class CatalogCard:
    card_type: str
    domains: tuple[str, ...]
    prices_usd: dict[str, float]  # TCGplayer subtype ("Normal" / "Foil") -> market price


@dataclass(frozen=True)
class OwnedCard:
    number: str
    name: str
    rarity: str
    foil: bool
    quantity: int
    catalog: CatalogCard | None
    price: float | None
    note: str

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
    def total(self) -> float | None:
        return None if self.price is None else self.price * self.quantity


def fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def load_catalog(set_prefixes: set[str]) -> dict[str, CatalogCard]:
    """Map card numbers such as "OGN-011" or "RAD-020a" to their TCGplayer data."""
    groups = {g["abbreviation"]: g["groupId"] for g in fetch_json(f"{TCGCSV}/groups")["results"]}
    catalog: dict[str, CatalogCard] = {}
    for prefix in sorted(set_prefixes & groups.keys()):
        group_id = groups[prefix]
        prices: dict[int, dict[str, float]] = {}
        for row in fetch_json(f"{TCGCSV}/{group_id}/prices")["results"]:
            price = row["marketPrice"] or row["midPrice"] or row["lowPrice"]
            if price:
                prices.setdefault(row["productId"], {})[row["subTypeName"]] = price
        for product in fetch_json(f"{TCGCSV}/{group_id}/products")["results"]:
            data = {field["name"]: field["value"] for field in product["extendedData"]}
            if "Number" not in data:
                continue  # sealed product
            number = data["Number"].split("/")[0].strip()  # "020a/167" -> "020a", "T01 // T02" -> "T01"
            domain = data.get("Domain", "None")
            catalog.setdefault(
                f"{prefix}-{number}",
                CatalogCard(
                    card_type=data.get("Card Type", ""),
                    domains=() if domain == "None" else tuple(domain.split(";")),
                    prices_usd=prices.get(product["productId"], {}),
                ),
            )
    return catalog


def usd_to_pln_rate() -> float:
    return fetch_json(NBP_USD_RATE)["rates"][0]["mid"]


def pick_price(card: CatalogCard, foil: bool, rate: float) -> tuple[float | None, str]:
    wanted = "Foil" if foil else "Normal"
    if wanted in card.prices_usd:
        return round(card.prices_usd[wanted] * rate, 2), ""
    for subtype, price in card.prices_usd.items():
        return round(price * rate, 2), f"no {wanted} price, used {subtype}"
    return None, "no price"


def read_collection(path: Path, catalog: dict[str, CatalogCard], rate: float) -> list[OwnedCard]:
    owned = []
    with path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            number, foil = row["Variant Number"], row["Foil"].lower() == "true"
            card = catalog.get(number)
            price, note = pick_price(card, foil, rate) if card else (None, "not found on TCGplayer")
            owned.append(OwnedCard(number, row["Card Name"], row["Rarity"], foil, int(row["Quantity"]), card, price, note))
    return owned


def write_sheet(sheet, cards: list[OwnedCard], valuable: float) -> None:
    sheet.append(COLUMNS)
    for cell in sheet[1]:
        cell.font = HEADER_FONT
    for card in sorted(cards, key=lambda c: (c.price is None, -(c.price or 0), c.name)):
        domains = " / ".join(card.catalog.domains) or "Colorless" if card.catalog else ""
        card_type = card.catalog.card_type if card.catalog else ""
        sheet.append([card.name, card.number, card_type, domains, card.rarity,
                      "yes" if card.foil else "", card.quantity, card.price, card.total, card.note])
        if card.price is not None and card.price >= valuable:
            for cell in sheet[sheet.max_row]:
                cell.fill = VALUABLE_FILL
    for row in sheet.iter_rows(min_row=2, min_col=8, max_col=9):
        for cell in row:
            cell.number_format = "0.00"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for index, width in enumerate([34, 10, 16, 16, 10, 6, 6, 10, 10, 30], start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width


def write_summary(sheet, groups: dict[str, list[OwnedCard]], currency: str, rate: float) -> None:
    sheet.append(["Group", "Cards", "Unique", f"Value ({currency})"])
    for cell in sheet[1]:
        cell.font = HEADER_FONT
    for name, cards in groups.items():
        sheet.append([name, sum(c.quantity for c in cards), len(cards), sum(c.total or 0 for c in cards)])
    all_cards = [c for cards in groups.values() for c in cards]
    sheet.append(["Total", sum(c.quantity for c in all_cards), len(all_cards), sum(c.total or 0 for c in all_cards)])
    sheet[sheet.max_row][0].font = HEADER_FONT
    for row in sheet.iter_rows(min_row=2, min_col=4, max_col=4):
        row[0].number_format = "0.00"
    sheet.append([])
    sheet.append([f"Prices: TCGplayer market price via tcgcsv.com, {date.today().isoformat()}"])
    if currency == "PLN":
        sheet.append([f"USD -> PLN: {rate} (NBP)"])
    for column, width in zip("ABCD", [20, 8, 8, 14]):
        sheet.column_dimensions[column].width = width


def build_workbook(owned: list[OwnedCard], currency: str, rate: float, valuable: float) -> Workbook:
    groups = {name: [c for c in owned if c.group == name] for name in SHEET_ORDER}
    groups = {name: cards for name, cards in groups.items() if cards}
    workbook = Workbook()
    write_summary(workbook.active, groups, currency, rate)
    workbook.active.title = "Summary"
    for name, cards in groups.items():
        write_sheet(workbook.create_sheet(name), cards, valuable)
    return workbook


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("collection", type=Path, help="CSV exported from Piltover Archive")
    parser.add_argument("-o", "--output", type=Path, help="output .xlsx (default: next to the CSV)")
    parser.add_argument("--currency", choices=["PLN", "USD"], default="PLN")
    parser.add_argument("--valuable", type=float, default=10.0,
                        help="highlight cards worth at least this much each (default: 10)")
    args = parser.parse_args()

    with args.collection.open(encoding="utf-8-sig", newline="") as file:
        prefixes = {row["Set Prefix"] for row in csv.DictReader(file)}
    catalog = load_catalog(prefixes)
    rate = usd_to_pln_rate() if args.currency == "PLN" else 1.0
    owned = read_collection(args.collection, catalog, rate)

    output = args.output or args.collection.with_name(f"{args.collection.stem}-sorted.xlsx")
    build_workbook(owned, args.currency, rate, args.valuable).save(output)
    unmatched = sum(1 for c in owned if c.catalog is None)
    print(f"Saved {output} ({len(owned)} rows, {unmatched} unmatched)")


if __name__ == "__main__":
    main()
