"""Keep / bulk lists: Excel files to read and CSVs to re-import into Piltover Archive."""

import csv
from collections.abc import Callable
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


def write_lists(cards: list[Sorted], keep_path: Path, bulk_path: Path) -> None:
    for path, title, quantity in ((keep_path, "Keep", KEEP), (bulk_path, "Bulk", BULK)):
        workbook = Workbook()
        workbook.active.title = title
        _write_list(workbook.active, cards, quantity)
        workbook.save(path)


def _write_list(sheet, cards: list[Sorted], quantity: Quantity) -> None:
    """Cards grouped Legends, Battlefields, domains, ...; most valuable first, a line where each group starts."""
    header(sheet, LIST_COLUMNS)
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

    money_format(sheet, LIST_COLUMNS, ("Price", "Total"))
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    set_widths(sheet, LIST_WIDTHS)


def header(sheet, columns: list[str]) -> None:
    sheet.append(columns)
    for cell in sheet[sheet.max_row]:
        cell.font = HEADER_FONT


def money_format(sheet, columns: list[str], money_columns: tuple[str, ...]) -> None:
    for name in money_columns:
        column = columns.index(name) + 1
        for (cell,) in sheet.iter_rows(min_row=2, min_col=column, max_col=column):
            cell.number_format = "0.00"


def set_widths(sheet, widths: list[int]) -> None:
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width


def _ordered(cards: list[Sorted]) -> list[Sorted]:
    return sorted(cards, key=lambda s: (GROUPS.index(s.card.group), s.card.price is None, -(s.card.price or 0), s.card.name))
