"""Prices from Cardmarket's public price guide (trend, in EUR).

Cardmarket's catalog has names and expansions but no card numbers, so each collection row is
matched by name within the Cardmarket expansion that shares the most card names with its set.
When one expansion holds several printings of a name (standard and alternate art), a standard
row takes the cheapest and any other variant the most expensive.
"""

import re

from .http import get_json
from .playrate import normalize_name
from .prices import CatalogCard, Prices

PRODUCTS = "https://downloads.s3.cardmarket.com/productCatalog/productList/products_singles_22.json"
PRICE_GUIDE = "https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_22.json"


def load_cardmarket(rows: list[dict[str, str]], catalog: dict[str, CatalogCard]) -> Prices:
    guide = {g["idProduct"]: g for g in get_json(PRICE_GUIDE)["priceGuides"]}
    printings: dict[tuple[int, str], list[dict[str, float]]] = {}
    for product in get_json(PRODUCTS)["products"]:
        if prices := _trend_prices(guide.get(product["idProduct"], {})):
            printings.setdefault((product["idExpansion"], normalize_name(product["name"])), []).append(prices)

    expansion_of = _match_expansions(catalog, printings)
    result: Prices = {}
    for row in rows:
        expansion = expansion_of.get(row["Set Prefix"])
        for name in _names(row, catalog.get(row["Variant Number"])):
            if candidates := printings.get((expansion, name)):
                choose = min if row["Variant Type"] == "Standard" else max
                result[row["Variant Number"]] = choose(candidates, key=lambda p: max(p.values()))
                break
    return result


def _names(row: dict[str, str], card: CatalogCard | None) -> list[str]:
    """The collection's own name first, then TCGplayer's for the same card number.

    TCGplayer fixes typos in the export ("Stagazer" -> "Stargazer") and names double-sided
    tokens "Recruit (271) // Buff", of which Cardmarket uses the front: "Recruit".
    """
    names = [row["Card Name"]]
    if card:
        names += [card.name, re.sub(r"\s*\(.*?\)", "", card.name.split(" // ")[0])]
    return [normalize_name(name) for name in names]


def _trend_prices(guide: dict) -> dict[str, float]:
    prices = {"Normal": guide.get("trend") or guide.get("avg30"), "Foil": guide.get("trend-foil") or guide.get("avg30-foil")}
    return {subtype: price for subtype, price in prices.items() if price}


def _match_expansions(catalog: dict[str, CatalogCard], printings: dict[tuple[int, str], list]) -> dict[str, int]:
    """Set prefix ("OGN") -> the Cardmarket expansion id sharing the most card names with that set."""
    set_names: dict[str, set[str]] = {}
    for number, card in catalog.items():
        set_names.setdefault(number.split("-")[0], set()).add(normalize_name(card.name))
    expansion_names: dict[int, set[str]] = {}
    for expansion, name in printings:
        expansion_names.setdefault(expansion, set()).add(name)
    return {
        prefix: max(expansion_names, key=lambda e: len(expansion_names[e] & names))
        for prefix, names in set_names.items()
    }
