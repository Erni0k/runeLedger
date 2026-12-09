"""Excel overview plus keep / bulk CSVs."""

import csv
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .collection import GROUPS, Sorted

COLUMNS = ["Card", "Number", "Type", "Domain", "Rarity", "Foil", "Qty", "Price", "Total", "Play %", "Keep", "Bulk", "Reason", "Note"]
WIDTHS = [34, 10, 16, 16, 10, 6, 6, 9, 9, 8, 6, 6, 10, 30]
EXTRA_CSV_COLUMNS = ["Group", "Price", "Play %", "Reason"]

HEADER_FONT = Font(bold=True)
KEEP_FILL = PatternFill("solid", fgColor="E2EFDA")


def write_csvs(cards: list[Sorted], source_columns: list[str], keep_path: Path, bulk_path: Path) -> None:
    """Same columns as the Piltover Archive export, with Quantity split between the two files."""
    for path, quantity_of in ((keep_path, lambda s: s.keep), (bulk_path, lambda s: s.bulk)):
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=source_columns + EXTRA_CSV_COLUMNS)
            writer.writeheader()
            for s in _by_group_and_price(cards):
                if quantity_of(s):
                    writer.writerow({**s.card.row, "Quantity": quantity_of(s), "Group": s.card.group,
                                     "Price": s.card.price, "Play %": _percent(s.card.play_rate), "Reason": s.reason})


def write_workbook(cards: list[Sorted], path: Path, currency: str, sources: list[str]) -> None:
    groups = {name: [s for s in cards if s.card.group == name] for name in GROUPS}
    groups = {name: members for name, members in groups.items() if members}
    workbook = Workbook()
    _write_summary(workbook.active, groups, currency, sources)
    for name, members in groups.items():
        _write_group(workbook.create_sheet(name), members)
    workbook.save(path)


def _write_summary(sheet, groups: dict[str, list[Sorted]], currency: str, sources: list[str]) -> None:
    sheet.title = "Summary"
    _header(sheet, ["Group", "Cards", "Keep", "Bulk", f"Keep value ({currency})", f"Bulk value ({currency})"])
    for name, members in [*groups.items(), ("Total", [s for m in groups.values() for s in m])]:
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
    for index, width in enumerate([20, 8, 8, 8, 16, 16], start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width


def _write_group(sheet, members: list[Sorted]) -> None:
    _header(sheet, COLUMNS)
    for s in _by_group_and_price(members):
        card = s.card
        sheet.append([
            card.name, card.row["Variant Number"],
            card.catalog.card_type if card.catalog else "",
            " / ".join(card.catalog.domains) or "Colorless" if card.catalog else "",
            card.row["Rarity"], "yes" if card.foil else "", card.quantity,
            card.price, None if card.price is None else round(card.price * card.quantity, 2),
            _percent(card.play_rate), s.keep, s.bulk, s.reason, card.note,
        ])
        if s.keep:
            for cell in sheet[sheet.max_row]:
                cell.fill = KEEP_FILL
    for row in sheet.iter_rows(min_row=2, min_col=8, max_col=9):
        for cell in row:
            cell.number_format = "0.00"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for index, width in enumerate(WIDTHS, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width


def _header(sheet, columns: list[str]) -> None:
    sheet.append(columns)
    for cell in sheet[1]:
        cell.font = HEADER_FONT


def _by_group_and_price(cards: list[Sorted]) -> list[Sorted]:
    return sorted(cards, key=lambda s: (GROUPS.index(s.card.group), s.card.price is None, -(s.card.price or 0), s.card.name))


def _percent(rate: float | None) -> float | None:
    return None if rate is None else round(rate * 100, 1)
