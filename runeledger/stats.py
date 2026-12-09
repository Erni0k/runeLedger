"""Collection statistics workbook."""

from collections.abc import Callable
from datetime import date
from pathlib import Path

from openpyxl import Workbook

from .collection import GROUPS, Sorted
from .history import Change, Snapshot
from .report import HEADER_FONT, header, money_format, set_widths

RARITIES = ["Common", "Uncommon", "Rare", "Epic", "Showcase"]
TOP = 20


def write_stats(cards: list[Sorted], path: Path, currency: str, sources: list[str],
                previous: Snapshot | None, current: Snapshot, changes: list[Change]) -> None:
    workbook = Workbook()
    workbook.active.title = "Overview"
    _overview(workbook.active, cards, currency, sources)
    _changes(workbook.create_sheet("Changes"), previous, current, changes)
    _breakdown(workbook.create_sheet("Groups"), cards, "Group", lambda s: s.card.group, GROUPS, currency)
    _breakdown(workbook.create_sheet("Sets"), cards, "Set", lambda s: s.card.row["Set"], [], currency)
    _breakdown(workbook.create_sheet("Rarities"), cards, "Rarity", lambda s: s.card.row["Rarity"], RARITIES, currency)
    _most_valuable(workbook.create_sheet("Most valuable"), cards, currency)
    if any(s.card.play_rate is not None for s in cards):
        _most_played(workbook.create_sheet("Most played"), cards)
    workbook.save(path)


def _value(cards: list[Sorted], quantity: Callable[[Sorted], int]) -> float:
    return round(sum(quantity(s) * (s.card.price or 0) for s in cards), 2)


def _overview(sheet, cards: list[Sorted], currency: str, sources: list[str]) -> None:
    rows = [
        ("Cards", sum(s.card.quantity for s in cards)),
        ("Unique cards", len({s.card.name for s in cards})),
        ("Foil cards", sum(s.card.quantity for s in cards if s.card.foil)),
        (f"Collection value ({currency})", _value(cards, lambda s: s.card.quantity)),
        ("Keep cards", sum(s.keep for s in cards)),
        (f"Keep value ({currency})", _value(cards, lambda s: s.keep)),
        ("Bulk cards", sum(s.bulk for s in cards)),
        (f"Bulk value ({currency})", _value(cards, lambda s: s.bulk)),
        ("Kept as valuable", sum(s.keep for s in cards if s.reason == "valuable")),
        ("Kept as playable", sum(s.keep for s in cards if s.reason == "playable")),
        ("Without card data", sum(s.card.quantity for s in cards if s.card.catalog is None)),
        ("Without price", sum(s.card.quantity for s in cards if s.card.price is None)),
    ]
    for label, value in rows:
        sheet.append([label, value])
        sheet[sheet.max_row][0].font = HEADER_FONT
    sheet.append([])
    sheet.append([f"Generated {date.today().isoformat()}"])
    for source in sources:
        sheet.append([source])
    set_widths(sheet, [28, 12])


def _changes(sheet, previous: Snapshot | None, current: Snapshot, changes: list[Change]) -> None:
    """Cards that moved between keep and bulk, or appeared or disappeared, since the previous run."""
    if previous is None:
        sheet.append(["No earlier run yet. Changes show up from the next run on a later day."])
        set_widths(sheet, [60])
        return
    sheet.append([f"Compared with the run from {previous.day}: {len(changes)} changes"])
    sheet[1][0].font = HEADER_FONT
    if (previous.currency, previous.price_source) != (current.currency, current.price_source):
        sheet.append([f"Note: the previous run used {previous.price_source} in {previous.currency}, "
                      "so prices are not directly comparable."])
    sheet.append([])
    columns = ["Change", "Card", "Number", "Foil", "Keep before", "Keep now", "Price before", "Price now",
               "Play % before", "Play % now", "Reason before", "Reason now"]
    header(sheet, columns)
    first_row = sheet.max_row + 1
    percent = lambda rate: None if rate is None else round(rate * 100, 1)
    for c in changes:
        sheet.append([c.change, c.name, c.number, "yes" if c.foil else "", c.keep_before, c.keep_now,
                      c.price_before, c.price_now, percent(c.play_before), percent(c.play_now),
                      c.reason_before, c.reason_now])
    for row in sheet.iter_rows(min_row=first_row, min_col=7, max_col=8):
        for cell in row:
            cell.number_format = "0.00"
    set_widths(sheet, [10, 34, 10, 6, 11, 9, 12, 10, 13, 11, 13, 11])


def _breakdown(sheet, cards: list[Sorted], label: str, key: Callable[[Sorted], str],
               order: list[str], currency: str) -> None:
    """One row per key (group, set, rarity), in the given order, then any other keys alphabetically."""
    columns = [label, "Cards", "Unique", "Keep", "Bulk", f"Value ({currency})", f"Keep value ({currency})", f"Bulk value ({currency})"]
    header(sheet, columns)
    keys = sorted({key(s) for s in cards}, key=lambda k: (order.index(k) if k in order else len(order), k))
    for name, members in [*((k, [s for s in cards if key(s) == k]) for k in keys), ("Total", cards)]:
        sheet.append([
            name,
            sum(s.card.quantity for s in members),
            len({s.card.name for s in members}),
            sum(s.keep for s in members),
            sum(s.bulk for s in members),
            _value(members, lambda s: s.card.quantity),
            _value(members, lambda s: s.keep),
            _value(members, lambda s: s.bulk),
        ])
    sheet[sheet.max_row][0].font = HEADER_FONT
    money_format(sheet, columns, tuple(columns[5:]))
    set_widths(sheet, [20, 8, 8, 8, 8, 13, 17, 17])


def _most_valuable(sheet, cards: list[Sorted], currency: str) -> None:
    columns = ["Card", "Number", "Group", "Foil", "Qty", f"Price ({currency})", f"Total ({currency})", "Kept"]
    header(sheet, columns)
    priced = sorted((s for s in cards if s.card.price is not None), key=lambda s: -s.card.price)
    for s in priced[:TOP]:
        sheet.append([s.card.name, s.card.row["Variant Number"], s.card.group, "yes" if s.card.foil else "",
                      s.card.quantity, s.card.price, round(s.card.price * s.card.quantity, 2), s.keep])
    money_format(sheet, columns, tuple(columns[5:7]))
    set_widths(sheet, [34, 10, 18, 6, 6, 12, 12, 6])


def _most_played(sheet, cards: list[Sorted]) -> None:
    """Owned cards by share of tournament decks; foil and non-foil rows of one card are merged."""
    by_name: dict[str, list[Sorted]] = {}
    for s in cards:
        by_name.setdefault(s.card.name, []).append(s)
    columns = ["Card", "Group", "Play %", "Owned", "Kept"]
    header(sheet, columns)
    ranked = sorted(by_name.values(), key=lambda rows: -(rows[0].card.play_rate or 0))
    for rows in ranked[:TOP]:
        card = rows[0].card
        sheet.append([card.name, card.group, round((card.play_rate or 0) * 100, 1),
                      sum(s.card.quantity for s in rows), sum(s.keep for s in rows)])
    set_widths(sheet, [34, 18, 8, 7, 6])
