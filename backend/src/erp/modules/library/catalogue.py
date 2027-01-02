"""Settings, titles, copies, labels, import and stock checks (stories 1 and 5)."""

import base64
import binascii
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from erp.adapters import spreadsheet
from erp.core import clock
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.fees import public as fees
from erp.modules.library import reach
from erp.modules.library import schemas as s
from erp.modules.library.models import Copy, Settings, StockCheck, StockSeen, Title

COLUMNS = ("number", "name", "authors", "subject", "language", "isbn", "publisher", "price")
REQUIRED = ("number", "name", "authors", "subject", "language")
MAX_ROWS = 5000


def _settings(row: Settings) -> dict[str, Any]:
    names = ("enabled", "fee_head_id", "students", "staff", "skip_holidays", "hold_days", "version")
    return {n: getattr(row, n) for n in names}


def _school_wide(ctx: Context, school_id: UUID) -> Settings:
    if school_id not in ctx.grants.hierarchy.school_names or not ctx.grants.holds_in_school(
        reach.MANAGE, school_id
    ):
        raise not_found()
    access.require(ctx.grants, reach.MANAGE, access.school(school_id))
    return reach.settings(ctx, school_id)


def get_settings(ctx: Context, school_id: UUID) -> dict[str, Any]:
    return _settings(_school_wide(ctx, school_id))


def save_settings(ctx: Context, school_id: UUID, body: s.LibrarySettingsBody) -> dict[str, Any]:
    from erp.modules.library import lending

    row = _school_wide(ctx, school_id)
    reach.open_school(ctx, school_id)
    if row.version != body.version:
        raise conflict("changed")
    if body.fee_head_id != row.fee_head_id:
        fees.library.use_head(ctx, school_id, body.fee_head_id)
    first = row.version == 0
    row.enabled, row.fee_head_id = body.enabled, body.fee_head_id
    row.students, row.staff = body.students.model_dump(), body.staff.model_dump()
    row.skip_holidays, row.hold_days = body.skip_holidays, body.hold_days
    if first:
        row.version = 1
        ctx.db.add(row)
        lending.plan_day(ctx.db, ctx.organization.time_zone, school_id, clock.now())
    else:
        row.version += 1
    ctx.db.flush()
    reach.record(
        ctx, "library_settings.updated", school_id, enabled=row.enabled, students=row.students,
        staff=row.staff,
    )  # fmt: skip
    return _settings(row)


# Titles and copies


def _search_text(values: Any) -> str:
    parts = (values.name, values.authors, values.subject, values.language, values.isbn or "")
    return " ".join(parts).lower()


def _titles(ctx: Context, rows: list[Title], campuses: list[UUID]) -> list[dict[str, Any]]:
    query = (
        select(Copy.title_id, Copy.state, func.count())
        .where(Copy.title_id.in_([t.id for t in rows]), Copy.campus_id.in_(campuses))
        .group_by(Copy.title_id, Copy.state)
    )
    counts: dict[UUID, dict[str, int]] = {}
    for title_id, state, n in ctx.db.execute(query):
        counts.setdefault(title_id, {})[state] = int(n)
    names = ("id", "name", "authors", "subject", "language", "isbn", "publisher", "version")
    return [
        {
            **{n: getattr(row, n) for n in names},
            "copies": sum(v for k, v in counts.get(row.id, {}).items() if k != "withdrawn"),
            "free": counts.get(row.id, {}).get("available", 0),
        }
        for row in rows
    ]


def find_titles(ctx: Context, school_id: UUID, text: str | None) -> list[Title]:
    query = select(Title).where(Title.school_id == school_id)
    if text and text.strip():
        words = text.strip().lower()
        numbered = select(Copy.title_id).where(
            Copy.school_id == school_id, func.lower(Copy.number) == words
        )
        query = query.where(
            Title.search_text.contains(words, autoescape=True) | Title.id.in_(numbered)
        )
    return list(ctx.db.scalars(query.order_by(Title.search_text, Title.id).limit(100)))


def titles(ctx: Context, school_id: UUID, q: str | None) -> dict[str, Any]:
    campuses = reach.school(ctx, school_id, reach.VIEW)
    return {"items": _titles(ctx, find_titles(ctx, school_id, q), campuses)}


def _title(ctx: Context, title_id: UUID, code: str, *, change: bool = False) -> Title:
    query = select(Title).where(Title.id == title_id)
    if change:
        query = query.with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    reach.school(ctx, row.school_id, code, change=change)
    return row


def add_title(ctx: Context, school_id: UUID, body: s.LibraryTitleSave) -> dict[str, Any]:
    campuses = reach.school(ctx, school_id, reach.MANAGE, change=True)
    row = Title(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        search_text=_search_text(body),
        version=1,
        **body.model_dump(exclude={"version"}),
    )
    ctx.db.add(row)
    ctx.db.flush()
    reach.record(ctx, "library_title.saved", school_id, name=row.name)
    return _titles(ctx, [row], campuses)[0]


def save_title(ctx: Context, title_id: UUID, body: s.LibraryTitleSave) -> dict[str, Any]:
    row = _title(ctx, title_id, reach.MANAGE, change=True)
    if row.version != body.version:
        raise conflict("changed")
    for name, value in body.model_dump(exclude={"version"}).items():
        setattr(row, name, value)
    row.search_text = _search_text(body)
    row.version += 1
    ctx.db.flush()
    reach.record(ctx, "library_title.saved", row.school_id, name=row.name)
    return _titles(ctx, [row], reach.campuses(ctx, row.school_id, reach.MANAGE))[0]


def copy_shown(row: Copy) -> dict[str, Any]:
    names = ("id", "campus_id", "number", "state", "price", "reason", "version")
    return {n: getattr(row, n) for n in names}


def _detail(ctx: Context, row: Title, campuses: list[UUID]) -> dict[str, Any]:
    query = select(Copy).where(Copy.title_id == row.id, Copy.campus_id.in_(campuses))
    return {
        "title": _titles(ctx, [row], campuses)[0],
        "items": [copy_shown(c) for c in ctx.db.scalars(query.order_by(Copy.number))],
    }


def title(ctx: Context, title_id: UUID) -> dict[str, Any]:
    row = _title(ctx, title_id, reach.VIEW)
    return _detail(ctx, row, reach.campuses(ctx, row.school_id, reach.VIEW))


def _numbers(ctx: Context, school_id: UUID) -> set[str]:
    query = select(Copy.number).where(Copy.school_id == school_id)
    return {n.lower() for n in ctx.db.scalars(query)}


def _new_copy(ctx: Context, row: Title, campus_id: UUID, number: str, price: int | None) -> None:
    ctx.db.add(
        Copy(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=row.school_id,
            campus_id=campus_id,
            title_id=row.id,
            number=number,
            state="available",
            price=price,
        )
    )


def add_copies(ctx: Context, title_id: UUID, body: s.LibraryCopyAdd) -> dict[str, Any]:
    row = _title(ctx, title_id, reach.MANAGE, change=True)
    campuses = reach.campuses(ctx, row.school_id, reach.MANAGE)
    if body.campus_id not in campuses:
        raise invalid("campus_id", "unknown")
    if bool(body.numbers) == bool(body.count):
        raise invalid("numbers", "numbers_or_count")
    taken = _numbers(ctx, row.school_id)
    numbers = list(body.numbers)
    if body.count:
        next_ = len(taken)
        while len(numbers) < body.count:
            next_ += 1
            if f"b{next_:06d}" not in taken:
                numbers.append(f"B{next_:06d}")
    for number in numbers:
        if number.lower() in taken:
            raise invalid("numbers", "taken")
        taken.add(number.lower())
        _new_copy(ctx, row, body.campus_id, number, body.price)
    try:
        ctx.db.flush()
    except IntegrityError:
        raise conflict("changed") from None
    reach.record(
        ctx, "library_copies.added", row.school_id, body.campus_id, name=row.name,
        copies=len(numbers),
    )  # fmt: skip
    return _detail(ctx, row, campuses)


def find_copy(ctx: Context, copy_id: UUID, code: str) -> Copy:
    query = select(Copy).where(Copy.id == copy_id).with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    reach.campus(ctx, row.campus_id, code, change=True)
    return row


def change_copy(ctx: Context, copy_id: UUID, body: s.LibraryCopyChange) -> dict[str, Any]:
    from erp.modules.library import lending

    row = find_copy(ctx, copy_id, reach.MANAGE)
    if row.version != body.version:
        raise conflict("changed")
    allowed = {
        "withdraw": ("available", "damaged", "lost"),
        "restore": ("withdrawn", "damaged"),
        "found": ("lost",),
    }
    if row.state not in allowed[body.action]:
        raise conflict("not_available")
    if body.action == "withdraw":
        row.state, row.reason = "withdrawn", body.reason
        row.version += 1
    else:
        row.reason = None
        lending.shelve(ctx, row)
    ctx.db.flush()
    reach.record(
        ctx, "library_copy.changed", row.school_id, row.campus_id, number=row.number,
        state=row.state, reason=body.reason,
    )  # fmt: skip
    return copy_shown(row)


def labels(ctx: Context, title_id: UUID) -> dict[str, Any]:
    row = _title(ctx, title_id, reach.MANAGE)
    query = select(Copy.number).where(
        Copy.title_id == row.id,
        Copy.campus_id.in_(reach.campuses(ctx, row.school_id, reach.MANAGE)),
        Copy.state != "withdrawn",
    )
    found = ctx.db.scalars(query.order_by(Copy.number))
    return {"items": [{"number": n, "title": row.name} for n in found]}


# Import


def _decoded(data: str) -> bytes:
    try:
        return base64.b64decode(data, validate=True)
    except binascii.Error, ValueError:
        raise invalid("file_base64", "invalid") from None


def _cell(value: Any) -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return "" if value is None else str(value).strip()


def import_books(ctx: Context, campus_id: UUID, body: s.LibraryImport) -> dict[str, Any]:
    """Checked and saved by the same code. Nothing is saved if any row has a fault (R7)."""
    school_id = reach.campus(ctx, campus_id, reach.MANAGE, change=True)
    academics.lock(ctx, school_id)
    rows = spreadsheet.read(_decoded(body.file_base64), MAX_ROWS)
    if not rows:
        raise spreadsheet.refused("no_rows")
    headings = [_cell(v).lower() for v in rows[0][1]]
    if any(name not in headings for name in REQUIRED):
        raise spreadsheet.refused("wrong_headings")
    at = {name: headings.index(name) for name in COLUMNS if name in headings}
    taken = _numbers(ctx, school_id)
    faults: list[dict[str, Any]] = []
    good: list[tuple[dict[str, str], int | None]] = []

    def fault(row: int, column: str, code: str) -> None:
        faults.append({"row": row, "column": column, "code": code})

    for number, cells in rows[1:]:
        values = {n: _cell(cells[i]) if i < len(cells) else "" for n, i in at.items()}
        before = len(faults)
        for name in REQUIRED:
            if not values[name]:
                fault(number, name, "required")
        for name, value in values.items():
            if len(value) > (30 if name == "number" else 200):
                fault(number, name, "too_long")
        code = values["number"].lower()
        if code in taken:
            fault(number, "number", "taken")
        taken.add(code)
        price = None
        if values.get("price"):
            try:
                price = round(float(values["price"]) * 100)
            except ValueError, OverflowError:
                fault(number, "price", "invalid")
            if price is not None and not 0 <= price <= 100_000_000:
                fault(number, "price", "invalid")
        if len(faults) == before:
            good.append((values, price))

    known = {
        (t.name.lower(), t.authors.lower(), t.language.lower()): t
        for t in ctx.db.scalars(select(Title).where(Title.school_id == school_id))
    }
    added = 0
    new: list[tuple[Title, dict[str, str], int | None]] = []
    for values, price in good:
        key = (values["name"].lower(), values["authors"].lower(), values["language"].lower())
        row = known.get(key)
        if row is None:
            row = Title(
                id=uuid7(),
                organization_id=ctx.organization.id,
                school_id=school_id,
                name=values["name"],
                authors=values["authors"],
                subject=values["subject"],
                language=values["language"],
                isbn=values.get("isbn") or None,
                publisher=values.get("publisher") or None,
                version=1,
            )
            row.search_text = _search_text(row)
            known[key] = row
            added += 1
            if body.save and not faults:
                ctx.db.add(row)
        new.append((row, values, price))
    saved = body.save and not faults
    if saved:
        ctx.db.flush()
        for row, values, price in new:
            _new_copy(ctx, row, campus_id, values["number"], price)
        ctx.db.flush()
        reach.record(
            ctx, "library_books.imported", school_id, campus_id, titles=added, copies=len(new)
        )
    return {"saved": saved, "titles": added, "copies": len(good), "faults": faults[:200]}


# Stock checks


def _check(ctx: Context, row: StockCheck) -> dict[str, Any]:
    seen = ctx.db.scalar(
        select(func.count()).select_from(StockSeen).where(StockSeen.check_id == row.id)
    )
    missing = [UUID(i) for i in row.missing]
    query = select(Copy).where(Copy.id.in_(missing)).order_by(Copy.number)
    return {
        "id": row.id,
        "campus_id": row.campus_id,
        "started_on": row.started_on,
        "closed": row.closed_by is not None,
        "expected": row.expected,
        "seen": seen,
        "missing": [copy_shown(c) for c in ctx.db.scalars(query)],
        "approved": row.approved,
        "version": row.version,
    }


def checks(ctx: Context, campus_id: UUID) -> dict[str, Any]:
    school_id = ctx.grants.hierarchy.campus_schools.get(campus_id)
    code = reach.MANAGE
    if school_id and not ctx.grants.allows(code, access.campus(school_id, campus_id)):
        code = reach.APPROVE
    reach.campus(ctx, campus_id, code)
    query = select(StockCheck).where(StockCheck.campus_id == campus_id)
    rows = ctx.db.scalars(query.order_by(StockCheck.id.desc()).limit(20))
    return {"items": [_check(ctx, r) for r in rows]}


def start_check(ctx: Context, campus_id: UUID) -> dict[str, Any]:
    school_id = reach.campus(ctx, campus_id, reach.MANAGE, change=True)
    today: date = academics.today(ctx)
    row = StockCheck(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        campus_id=campus_id,
        started_on=today,
        missing=[],
        expected=0,
        approved=False,
        version=1,
    )
    ctx.db.add(row)
    try:
        ctx.db.flush()
    except IntegrityError:
        raise conflict("check_open") from None
    reach.record(ctx, "library_stock.started", school_id, campus_id)
    return _check(ctx, row)


def _found_check(ctx: Context, check_id: UUID, code: str) -> StockCheck:
    query = select(StockCheck).where(StockCheck.id == check_id).with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    reach.campus(ctx, row.campus_id, code, change=True)
    return row


def scan(ctx: Context, check_id: UUID, body: s.LibraryScan) -> dict[str, Any]:
    check = _found_check(ctx, check_id, reach.MANAGE)
    if check.closed_by is not None:
        raise conflict("status_conflict")
    query = select(Copy).where(
        Copy.school_id == check.school_id, func.lower(Copy.number) == body.number.lower()
    )
    copy = ctx.db.scalars(query).one_or_none()
    if copy is None:
        raise invalid("number", "unknown")
    name = ctx.db.scalar(select(Title.name).where(Title.id == copy.title_id))
    note = None
    if copy.campus_id != check.campus_id:
        note = "other_campus"
    else:
        if ctx.db.get(StockSeen, (check.id, copy.id)) is None:
            ctx.db.add(
                StockSeen(organization_id=ctx.organization.id, check_id=check.id, copy_id=copy.id)
            )
            ctx.db.flush()
        if copy.state in ("on_loan", "lost", "withdrawn"):
            note = copy.state
    return {"number": copy.number, "title": name, "note": note}


def _on_shelf(ctx: Context, campus_id: UUID) -> list[Copy]:
    query = select(Copy).where(Copy.campus_id == campus_id, Copy.state.in_(("available", "held")))
    return list(ctx.db.scalars(query.with_for_update()))


def close_check(ctx: Context, check_id: UUID, body: s.LibraryCheckAction) -> dict[str, Any]:
    check = _found_check(ctx, check_id, reach.MANAGE)
    if check.version != body.version:
        raise conflict("changed")
    if check.closed_by is not None:
        raise conflict("status_conflict")
    shelf = _on_shelf(ctx, check.campus_id)
    query = select(StockSeen.copy_id).where(StockSeen.check_id == check.id)
    seen = set(ctx.db.scalars(query))
    check.expected = len(shelf)
    check.missing = [str(c.id) for c in shelf if c.id not in seen]
    check.closed_by = ctx.user.id
    check.version += 1
    ctx.db.flush()
    reach.record(
        ctx, "library_stock.closed", check.school_id, check.campus_id, missing=len(check.missing)
    )
    return _check(ctx, check)


def write_off(ctx: Context, check_id: UUID, body: s.LibraryDecision) -> dict[str, Any]:
    """A second person agrees that what was not seen is lost."""
    check = _found_check(ctx, check_id, reach.APPROVE)
    if check.version != body.version:
        raise conflict("changed")
    if check.closed_by is None or check.approved or not check.missing:
        raise conflict("status_conflict")
    if check.closed_by == ctx.user.id:
        raise conflict("own_request")
    if body.approve:
        missing = [UUID(i) for i in check.missing]
        query = select(Copy).where(Copy.id.in_(missing), Copy.state == "available")
        for copy in ctx.db.scalars(query.with_for_update()):
            copy.state, copy.reason = "lost", "Not found in the stock check"
            copy.version += 1
        check.approved = True
    else:
        check.missing = []
    check.version += 1
    ctx.db.flush()
    reach.record(
        ctx, "library_stock.decided", check.school_id, check.campus_id, approved=body.approve
    )
    return _check(ctx, check)
