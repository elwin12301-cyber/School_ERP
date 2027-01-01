"""A report card as a PDF file, with the same content as the page (feature 007, research R5)."""

from datetime import date, datetime
from typing import Any

from erp.adapters import pdf
from erp.adapters.pdf import text
from erp.core.errors import messages


def _day(value: date | datetime | str) -> str:
    found = date.fromisoformat(value[:10]) if isinstance(value, str) else value
    return f"{found.day} {found:%b %Y}"


def _facts(rows: list[tuple[str, Any]]) -> str:
    shown = "".join(
        f"<tr><th>{text(name)}</th><td>{text(value)}</td></tr>"
        for name, value in rows
        if value not in (None, "")
    )
    return f'<table class="facts">{shown}</table>' if shown else ""


def _number(hundredths: int | None) -> str:
    return "–" if hundredths is None else f"{hundredths / 100:g}"


def _percent(value: float | None) -> str:
    return "–" if value is None else f"{value:g}%"


def make(content: dict[str, Any], issued_at: datetime, revised: bool) -> bytes:
    say, shown, c = messages("en", "files"), content["card"], content
    subjects = c["subjects"]
    exams = list(dict.fromkeys(e["exam_name"] for x in subjects for e in x["exams"]))

    def part(p: dict[str, Any], named: bool) -> str:
        prefix = f"{text(p['name'])} " if named else ""
        if p["state"] == "mark":
            return f"{prefix}{_number(p['obtained'])} / {_number(p['maximum'])}"
        return prefix + text(say.get(f"card_{p['state']}", "–"))

    heads = [say["card_subject"]]
    heads += [*exams, say["card_percent"]] if shown["marks"] else []
    heads += [say["card_grade"]] if shown["grades"] else []
    rows = []
    for x in subjects:
        notes = [say["card_not_counted"]] if not x["counted"] else []
        notes += [say["card_failed"]] if x["counted"] and x["passed"] is False else []
        small = "".join(f'<br><span class="small">{text(n)}</span>' for n in notes)
        cells = [text(x["name"]) + small]
        if shown["marks"]:
            own = {e["exam_name"]: e["parts"] for e in x["exams"]}
            cells += [
                "<br>".join(part(p, len(own[e]) > 1) for p in own[e]) if e in own else "–"
                for e in exams
            ]
            cells.append(_percent(x["percent"]))
        if shown["grades"]:
            cells.append(text(x["grade"] or "–"))
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    table = (
        "<table><thead><tr>"
        + "".join(f"<th>{text(h)}</th>" for h in heads)
        + f"</tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )
    days = c["attendance"]
    attended = (
        say["card_days"].format(
            attended=f"{days['attended']:g}", held=days["held"], percent=_percent(days["percent"])
        )
        if days
        else None
    )
    overall = _facts(
        [
            (say["card_total"], _percent(c["percent"]) if shown["marks"] else None),
            (say["card_total_grade"], c["grade"]),
            (
                say["card_result"],
                None
                if c["passed"] is None
                else say["card_passed" if c["passed"] else "card_failed"],
            ),
            (say["card_rank"], c["rank"]),
            (say["card_attendance"].format(date=_day(days["until"])) if days else "", attended),
        ]
    )
    campus = f"<p>{text(c['campus_name'])}</p>" if c["campus_name"] != c["school_name"] else ""
    period = ", ".join(dict.fromkeys([c["period_name"], c["year_name"]]))
    class_ = " ".join(x for x in (c["class_name"], c["section_name"]) if x)
    body = f"""
<div class="head"><h1>{text(c["school_name"])}</h1>{campus}
<p><strong>{text(say["card_title"])}</strong>, {text(period)}</p></div>
{f'<p class="warn">{text(say["card_revised"].format(date=_day(issued_at)))}</p>' if revised else ""}
{
        _facts(
            [
                (say["name"], c["full_name"]),
                (say["admission_number"], c["admission_number"]),
                (say["class"], class_),
                (say["roll_number"], c["roll_number"]),
            ]
        )
    }
{table}{overall}"""
    if c["left_out"]:
        names = ", ".join(c["left_out"])
        body += f'<p class="small">{text(say["card_left_out"].format(names=names))}</p>'
    if c["areas"]:
        graded = [(a["name"], a["grade"] or "–") for a in c["areas"]]
        body += f"<h2>{text(say['card_areas'])}</h2>{_facts(graded)}"
    if c["remark"]:
        body += f"<h2>{text(say['card_remark'])}</h2><p>{text(c['remark'])}</p>"
    issued = say["card_issued"].format(date=_day(issued_at), school=c["school_name"])
    body += f'<p class="small">{text(issued)}</p>'
    return pdf.make(f"{c['full_name']}, {period}", body)
