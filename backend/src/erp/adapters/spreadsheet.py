"""Reads and writes .xlsx files. The only file that uses openpyxl (research R10)."""

import io
import zipfile
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from typing import Any

import openpyxl
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.xml import DEFUSEDXML

from erp.core.errors import AppError

MAX_BYTES = 10 * 1024 * 1024
MAX_UNPACKED = 50 * 1024 * 1024
MAX_COLUMNS = 60

if not DEFUSEDXML:
    raise RuntimeError("defusedxml is required to read uploaded files safely")


def refused(reason: str) -> AppError:
    return AppError(422, "file_refused", fields={"file": reason})


def check(data: bytes) -> None:
    """Quick checks before a file is stored: the size, and that it is an .xlsx file."""
    if len(data) > MAX_BYTES:
        raise refused("too_large")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            unpacked = sum(i.file_size for i in archive.infolist())
    except zipfile.BadZipFile:
        raise refused("not_a_spreadsheet") from None
    if "xl/workbook.xml" not in names or any("vbaProject" in n for n in names):
        raise refused("not_a_spreadsheet")
    if unpacked > MAX_UNPACKED:
        raise refused("too_large")


def read(data: bytes, max_rows: int) -> list[tuple[int, list[Any]]]:
    """Rows of the first sheet that are not empty, with their numbers. Formulas are refused."""
    check(data)
    rows: list[tuple[int, list[Any]]] = []
    try:
        book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, keep_links=False)
        for number, cells in enumerate(book.worksheets[0].iter_rows(max_col=MAX_COLUMNS), 1):
            values = []
            for cell in cells:
                if cell.data_type == "f":
                    raise refused("formulas")
                if cell.data_type == "e":
                    raise refused("unreadable")
                values.append(cell.value)
            if any(v not in (None, "") for v in values):
                rows.append((number, values))
            if len(rows) > max_rows + 1:  # and the headings
                raise refused("too_many_rows")
    except AppError:
        raise
    except Exception:  # the library raises many kinds of errors for damaged files
        raise refused("unreadable") from None
    return rows


def _cell(sheet: Any, value: Any, *, bold: bool = False) -> Any:
    cell = WriteOnlyCell(sheet, value=value if not isinstance(value, str) else None)
    if isinstance(value, str):
        # Always text, so that a name starting with "=" is never run as a formula.
        cell.value = value
        cell.data_type = "s"
    if isinstance(value, date | datetime):
        cell.number_format = "yyyy-mm-dd"
    if bold:
        cell.font = Font(bold=True)
    return cell


def write(
    title: str,
    headings: Sequence[str],
    rows: Iterable[Sequence[Any]],
    notes: tuple[str, Iterable[Sequence[Any]]] | None = None,
) -> bytes:
    book = openpyxl.Workbook(write_only=True)
    pages: list[tuple[str, Sequence[str], Iterable[Sequence[Any]]]] = [(title, headings, rows)]
    if notes:
        pages.append((notes[0], (), notes[1]))
    for name, first, lines in pages:
        sheet = book.create_sheet(name)
        for i in range(1, max(len(first), 4) + 1):
            sheet.column_dimensions[get_column_letter(i)].width = 22
        if first:
            sheet.freeze_panes = "A2"
            sheet.append([_cell(sheet, h, bold=True) for h in first])
        for line in lines:
            sheet.append([_cell(sheet, v) for v in line])
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()
