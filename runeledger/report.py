"""Keep / bulk CSVs for re-importing into Piltover Archive, plus a readable Excel workbook."""

import csv
from collections.abc import Callable
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Border, Font, Side
from openpyxl.utils import get_column_letter

from .collection import GROUPS, Sorted

LIST_COLUMNS = ["Group", "Card", "Number", "Type", "Domain", "Rarity", "Foil", "Qty", "Price", "Total", "Play %", "Reason", "Note"]
LIST_WIDTHS = [18, 34, 10, 16, 16, 10, 6, 6, 9, 9, 8, 10, 30]

HEADER_FONT = Font(bold=True)
GROUP_BORDER = Border(top=Side(style="medium"))

Quantity = Callable[[Sorted], int]
KEEP: Quantity = lambda s: s.keep
BULK: Quantity = lambda s: s.bulk


def write_csvs(cards: list[Sorted], source_columns: list[str], keep_path: Path, bulk_path: Path) -> None:
    """Exactly the Piltover Archive export format, with Quantity split between the two files."""
    for path, quantity in ((keep_path, KEEP), (bulk_path, BULK)):
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=source_columns)
            writer.writeheader()
            for s in _ordered(cards):
                if quantity(s):
                    writer.writerow({**s.card.row, "Quantity": quantity(s)})


def write_workbooks(cards: list[Sorted], keep_path: Path, bulk_path: Path, currency: str, sources: list[str]) -> None:
    """One workbook per list, each opening on its cards with the collection summary as a second sheet."""
    for path, title, quantity in ((keep_path, "Keep", KEEP), (bulk_path, "Bulk", BULK)):
        workbook = Workbook()
        workbook.active.title = title
        _write_list(workbook.active, cards, quantity)
        _write_summary(workbook.create_sheet("Summary"), cards, currency, sources)
        workbook.save(path)


def _write_summary(sheet, cards: list[Sorted], currency: str, sources: list[str]) -> None:
    _header(sheet, ["Group", "Cards", "Keep", "Bulk", f"Keep value ({currency})", f"Bulk value ({currency})"])
    groups = [(g, [s for s in cards if s.card.group == g]) for g in GROUPS]
    for name, members in [*(g for g in groups if g[1]), ("Total", cards)]:
        sheet.append([
            name,
            sum(s.card.quantity for s in members),
            sum(s.keep for s in members),
            sum(s.bulk for s in members),
            round(sum(s.keep * (s.card.price or 0) for s in members), 2),
            round(sum(s.bulk * (s.card.price or 0) for s in members), 2),
        ])
    sheet[sheet.max_row][0].font = HEADER_FONT
    sheet.append([])
    sheet.append([f"Generated {date.today().isoformat()}"])
    for source in sources:
        sheet.append([source])
    _widths(sheet, [20, 8, 8, 8, 16, 16])


def _write_list(sheet, cards: list[Sorted], quantity: Quantity) -> None:
    """Cards grouped Legends, Battlefields, domains, ...; most valuable first, a line where each group starts."""
    _header(sheet, LIST_COLUMNS)
    previous_group = None
    for s in _ordered(cards):
        if not (qty := quantity(s)):
            continue
        card = s.card
        sheet.append([
            card.group, card.name, card.row["Variant Number"],
            card.catalog.card_type if card.catalog else "",
            " / ".join(card.catalog.domains) or "Colorless" if card.catalog else "",
            card.row["Rarity"], "yes" if card.foil else "", qty,
            card.price, None if card.price is None else round(card.price * qty, 2),
            None if card.play_rate is None else round(card.play_rate * 100, 1),
            s.reason, card.note,
        ])
        if previous_group not in (None, card.group):
            for cell in sheet[sheet.max_row]:
                cell.border = GROUP_BORDER
        previous_group = card.group

    for name in ("Price", "Total"):
        column = LIST_COLUMNS.index(name) + 1
        for (cell,) in sheet.iter_rows(min_row=2, min_col=column, max_col=column):
            cell.number_format = "0.00"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    _widths(sheet, LIST_WIDTHS)


def _header(sheet, columns: list[str]) -> None:
    sheet.append(columns)
    for cell in sheet[1]:
        cell.font = HEADER_FONT


def _widths(sheet, widths: list[int]) -> None:
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width


def _ordered(cards: list[Sorted]) -> list[Sorted]:
    return sorted(cards, key=lambda s: (GROUPS.index(s.card.group), s.card.price is None, -(s.card.price or 0), s.card.name))
