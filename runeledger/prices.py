"""Card types, domains and prices from TCGplayer via tcgcsv.com."""

from dataclasses import dataclass

from .http import get_json

TCGCSV = "https://tcgcsv.com/tcgplayer/89"
NBP_USD_RATE = "https://api.nbp.pl/api/exchangerates/rates/a/usd/?format=json"


@dataclass(frozen=True)
class CatalogCard:
    card_type: str
    domains: tuple[str, ...]
    prices_usd: dict[str, float]  # TCGplayer subtype ("Normal" / "Foil") -> market price


def load_catalog(set_prefixes: set[str]) -> dict[str, CatalogCard]:
    """Map card numbers such as "OGN-011" or "RAD-020a" to their TCGplayer data."""
    groups = {g["abbreviation"]: g["groupId"] for g in get_json(f"{TCGCSV}/groups")["results"]}
    catalog: dict[str, CatalogCard] = {}
    for prefix in sorted(set_prefixes & groups.keys()):
        group_id = groups[prefix]
        prices: dict[int, dict[str, float]] = {}
        for row in get_json(f"{TCGCSV}/{group_id}/prices")["results"]:
            price = row["marketPrice"] or row["midPrice"] or row["lowPrice"]
            if price:
                prices.setdefault(row["productId"], {})[row["subTypeName"]] = price
        for product in get_json(f"{TCGCSV}/{group_id}/products")["results"]:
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
    return get_json(NBP_USD_RATE)["rates"][0]["mid"]


def pick_price(card: CatalogCard, foil: bool, rate: float) -> tuple[float | None, str]:
    wanted = "Foil" if foil else "Normal"
    if wanted in card.prices_usd:
        return round(card.prices_usd[wanted] * rate, 2), ""
    for subtype, price in card.prices_usd.items():
        return round(price * rate, 2), f"no {wanted} price, used {subtype}"
    return None, "no price"
