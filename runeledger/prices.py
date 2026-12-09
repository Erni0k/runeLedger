"""Card data and prices from TCGplayer via tcgcsv.com, exchange rates from NBP."""

import re
from dataclasses import dataclass

from .http import get_json

TCGCSV = "https://tcgcsv.com/tcgplayer/89"
NBP_RATE = "https://api.nbp.pl/api/exchangerates/rates/a/{code}/?format=json"

# Card number ("OGN-011") -> {"Normal": price, "Foil": price} in the source's currency.
Prices = dict[str, dict[str, float]]


@dataclass(frozen=True)
class CatalogCard:
    name: str
    card_type: str
    domains: tuple[str, ...]


def load_tcgplayer(set_prefixes: set[str]) -> tuple[dict[str, CatalogCard], Prices]:
    """Card type and domains for every card number in the given sets, plus TCGplayer market prices in USD."""
    groups = {g["abbreviation"]: g["groupId"] for g in get_json(f"{TCGCSV}/groups")["results"]}
    catalog: dict[str, CatalogCard] = {}
    prices: Prices = {}
    for prefix in sorted(set_prefixes & groups.keys()):
        group_id = groups[prefix]
        product_prices: dict[int, dict[str, float]] = {}
        for row in get_json(f"{TCGCSV}/{group_id}/prices")["results"]:
            if price := row["marketPrice"] or row["midPrice"] or row["lowPrice"]:
                product_prices.setdefault(row["productId"], {})[row["subTypeName"]] = price
        for product in get_json(f"{TCGCSV}/{group_id}/products")["results"]:
            data = {field["name"]: field["value"] for field in product["extendedData"]}
            if "Number" not in data:
                continue  # sealed product
            number = f"{prefix}-{data['Number'].split('/')[0].strip()}"  # "020a/167" -> "020a", "T01 // T02" -> "T01"
            if number in catalog:
                continue
            domain = data.get("Domain", "None")
            catalog[number] = CatalogCard(
                name=re.sub(r"\s*\(.*\)$", "", product["name"]),  # drop "(Alternate Art)" and the like
                card_type=data.get("Card Type", ""),
                domains=() if domain == "None" else tuple(domain.split(";")),
            )
            prices[number] = product_prices.get(product["productId"], {})
    return catalog, prices


def pln_per(currency: str) -> float:
    return 1.0 if currency == "PLN" else get_json(NBP_RATE.format(code=currency.lower()))["rates"][0]["mid"]


def pick_price(prices: dict[str, float], foil: bool, factor: float) -> tuple[float | None, str]:
    wanted = "Foil" if foil else "Normal"
    if wanted in prices:
        return round(prices[wanted] * factor, 2), ""
    for subtype, price in prices.items():
        return round(price * factor, 2), f"no {wanted} price, used {subtype}"
    return None, "no price"
