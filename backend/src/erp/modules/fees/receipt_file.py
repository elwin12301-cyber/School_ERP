"""A receipt as a PDF file (feature 007, research R5)."""

from typing import Any

from erp.adapters import pdf
from erp.adapters.pdf import text
from erp.core.errors import messages


def rupees(paise: int) -> str:
    """Grouped as in India: 1,25,000.50"""
    whole, rest = divmod(abs(paise), 100)
    head, tail = str(whole)[:-3], str(whole)[-3:]
    groups: list[str] = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    sign = "-" if paise < 0 else ""
    return f"{sign}₹{','.join([*groups, tail])}.{rest:02}"


def make(c: dict[str, Any], *, cancelled: bool) -> bytes:
    say, on = messages("en", "files"), c["received_on"]
    class_ = " ".join(x for x in (c["class_name"], c["section_name"]) if x)
    facts = [
        (say["name"], c["full_name"]),
        (say["admission_number"], c["admission_number"]),
        (say["class"], class_),
        (say["receipt_on"], f"{on.day} {on:%b %Y}"),
        (say["receipt_method"], say.get(f"method_{c['method']}", "")),
    ]
    shown = "".join(f"<tr><th>{text(k)}</th><td>{text(v)}</td></tr>" for k, v in facts if v)
    lines = [
        (", ".join(x for x in (line["fee_head"], line["instalment"]) if x), line["amount"])
        for line in c["lines"]
    ]
    lines += [(say["receipt_advance"], c["advance"])] if c["advance"] else []
    rows = "".join(
        f'<tr><td>{text(name)}</td><td class="end">{rupees(amount)}</td></tr>'
        for name, amount in lines
    )
    number = say["receipt_number"].format(number=c["number"])
    warning = f'<p class="warn">{text(say["receipt_cancelled"])}</p>' if cancelled else ""
    by = say["receipt_by"].format(name=c["collected_by"])
    body = f"""
<div class="head"><h1>{text(c["school_name"])}</h1><p><strong>{text(number)}</strong></p></div>
{warning}<table class="facts">{shown}</table>
<table><thead><tr><th>{text(say["receipt_for"])}</th>
<th class="end">{text(say["receipt_amount"])}</th></tr></thead><tbody>{rows}
<tr><td><strong>{text(say["receipt_total"])}</strong></td>
<td class="end"><strong>{rupees(c["amount"])}</strong></td></tr>
<tr><td>{text(say["receipt_left"])}</td><td class="end">{rupees(c["balance_after"])}</td></tr>
</tbody></table><p>{text(c["amount_in_words"])}</p><p class="small">{text(by)}</p>"""
    return pdf.make(number, body)
