"""Uses the fee API as one person, on top of the student records helper."""

import secrets
from typing import Any

from tests.student_api import Records, day


class Fees(Records):
    """A school with tuition in two instalments of Rs 1,000 each. The first is overdue."""

    def as_person(self, person: Any) -> Fees:
        other = Fees(self.org, person)
        for name in ("year_", "item", "a", "kids", "tuition", "parts"):
            setattr(other, name, getattr(self, name))
        return other

    def school(self, *names: str, charge: bool = True) -> Fees:
        self.year_, self.item, self.a = self.ready("A")
        self.kids = {n: self.add(n, section_id=self.a["id"]) for n in names}
        self.tuition = self.head("Tuition")
        self.plan({self.tuition["id"]: (100_000, 100_000)})
        if charge:
            self.charge()
        return self

    def head(self, name: str, applies_to: str = "everyone") -> Any:
        body = {"name": name, "applies_to": applies_to}
        return self.call("POST", f"/schools/{self.school_id}/fee-heads", body, 201)

    @property
    def plan_url(self) -> str:
        return f"/academic-years/{self.year_['id']}/fee-plan"

    def plan(self, amounts: dict[str, tuple[int, ...]], dues: tuple[int, ...] = (-20, 60)) -> Any:
        """Set instalments once, then the amounts of the class: head to amount by instalment."""
        found = self.get(self.plan_url)
        if not found["instalments"]:
            parts = [{"name": f"Part {i + 1}", "due_on": day(d)} for i, d in enumerate(dues)]
            body = {"version": found["version"], "instalments": parts}
            found = self.call("PUT", f"{self.plan_url}/instalments", body)
        self.parts = found["instalments"]
        rows = [
            {"fee_head_id": h, "instalment_id": p["id"], "amount": a}
            for h, values in amounts.items()
            for p, a in zip(self.parts, values, strict=True)
            if a
        ]
        body = {"version": found["version"], "amounts": rows}
        return self.call("PUT", f"{self.plan_url}/classes/{self.item['id']}", body)

    def charge(self, status: int = 200, **extra: Any) -> Any:
        body = {"year_id": self.year_["id"], "class_id": self.item["id"], **extra}
        return self.call("POST", f"/campuses/{self.campuses[0]}/fee-charges", body, status)

    def keyed(self, path: str, body: Any, status: int = 201, key: str | None = None) -> Any:
        headers = {"Idempotency-Key": key or secrets.token_hex(12)}
        answer = self.browser.post(path, json=body, headers=headers)
        assert answer.status_code == status, (path, answer.status_code, answer.text)
        return answer.json()

    def id(self, name: str) -> str:
        return self.kids[name]["id"]

    def account(self, name: str) -> Any:
        return self.get(f"/students/{self.id(name)}/fees")

    def numbers(self, name: str) -> tuple[int, int, int]:
        """Balance, overdue and advance."""
        found = self.account(name)
        return found["balance"], found["overdue"], found["advance"]

    def pay(
        self, name: str, amount: int, method: str = "cash", status: int = 201,
        key: str | None = None, seen: int | None = None, **extra: Any,
    ) -> Any:  # fmt: skip
        balance = self.account(name)["balance"] if seen is None else seen
        one = {"student_id": self.id(name), "amount": amount, "balance_seen": balance, **extra}
        body = {"payments": [one], "method": method, "received_on": day()}
        if method != "cash":
            body["reference"] = "REF 1"
        found = self.keyed("/fee-payments", body, status, key)
        return found[0] if status == 201 else found

    def entry(self, name: str, kind: str) -> Any:
        """The newest entry of a kind that still has effect."""
        rows = self.account(name)["entries"]
        return next(e for e in rows if e["kind"] == kind and not e["reversed"])

    def ask(self, name: str, status: int = 201, **body: Any) -> Any:
        return self.keyed(
            f"/students/{self.id(name)}/fee-requests", {"reason": "A good reason", **body}, status
        )

    def decide(
        self, request: Any, approve: bool = True, status: int = 200, note: Any = None
    ) -> Any:
        body = {"version": request["version"], "approve": approve, "note": note}
        return self.call("POST", f"/fee-requests/{request['id']}/decision", body, status)

    def kind(self, name: str = "Scholarship") -> str:
        url = f"/schools/{self.school_id}/concession-kinds"
        return self.call("POST", url, {"name": name}, 201)["id"]
