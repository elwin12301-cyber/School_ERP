"""Stories 1, 2 and 5: what leaves the system, preferences, quiet hours, failures and alerts."""

import smtplib
from datetime import timedelta
from zoneinfo import ZoneInfo

from erp.adapters import email
from erp.adapters.messaging import invented
from erp.core import clock
from tests.comm_api import Comm, due, turned_on

KID = "Kavya Kumar"


def ways(admin, sent):
    (row,) = admin.reached(sent)
    return {d["way"]: (d["status"], d["reason"]) for d in row["deliveries"]}


def failing(monkeypatch, error):
    calls = []

    def send(*args, **kwargs):
        calls.append(args)
        raise error

    monkeypatch.setattr(email, "send", send)
    return calls


def test_a_refusal_is_tried_three_times(world, monkeypatch):
    org, admin = turned_on(world)
    calls = failing(monkeypatch, smtplib.SMTPRecipientsRefused({}))
    sent = admin.send(admin.a)
    due(org, "comm_deliver")
    due(org, "comm_deliver")
    due(org, "comm_deliver")
    assert len(calls) == 3
    assert ways(admin, sent)["email"] == ("failed", "refused")


def test_what_may_have_gone_is_not_sent_again(world, monkeypatch):
    org, admin = turned_on(world)
    calls = failing(monkeypatch, TimeoutError())
    sent = admin.send(admin.a)
    due(org, "comm_deliver")
    assert len(calls) == 1
    assert ways(admin, sent)["email"] == ("unknown", "no_answer")


def test_the_same_job_twice_sends_once(world, mailbox):
    org, admin = turned_on(world)
    sent = admin.send(admin.a)
    (row,) = admin.reached(sent)
    from sqlalchemy import select

    from erp.core import jobs
    from erp.core.tenancy import tenant_transaction
    from erp.modules.communication.models import Delivery

    with tenant_transaction(org.id) as db:
        found = db.scalars(select(Delivery.id)).one()
        jobs.enqueue(db, "comm_deliver", {"delivery_id": str(found)}, "again")
    world.work()
    assert sum(m.template == "written" for m in mailbox) == 1
    assert row["name"]


def test_stopping_email_keeps_the_portal_and_not_alerts(world, mailbox):
    _org, admin = turned_on(world)
    family = admin.family(admin.kids[KID])
    family.call("PUT", "/family/preferences", {"way": "email", "allowed": False})
    sent = admin.send(admin.a)
    assert ways(admin, sent)["email"] == ("not_possible", "stopped")
    assert len(family.get("/family/circulars")["items"]) == 1
    alert = admin.send(admin.a, kind="alert")
    assert ways(admin, alert)["email"] == ("sent", None)


def test_an_alert_needs_a_confirmation_and_lists_the_unreached(world):
    _org, admin = turned_on(world, email=None)
    row = admin.write(admin.a, kind="alert")
    sent = admin.act(row, "send")
    world.work()
    (unreached,) = admin.reached(sent, "?unreached=true")
    assert unreached["phone"] and unreached["unreached"] is True


def test_quiet_hours_hold_ordinary_messages_only(world, mailbox):
    org, admin = turned_on(world)
    now = clock.now().astimezone(ZoneInfo("Asia/Kolkata"))
    admin.turn_on(
        quiet_from=(now - timedelta(hours=1)).strftime("%H:%M"),
        quiet_to=(now + timedelta(hours=1)).strftime("%H:%M"),
    )
    admin.send(admin.a)
    assert not [m for m in mailbox if m.template == "written"]
    admin.send(admin.a, kind="alert")
    assert len([m for m in mailbox if m.template == "written"]) == 1
    due(org, "comm_deliver")
    assert len([m for m in mailbox if m.template == "written"]) == 2


def set_up_sms(admin, limit=100, phone="98765 11111"):
    url = f"{admin.base}/ways/sms"
    body = {"version": 0, "provider": "invented", "key_id": "school", "secret": "invented-key",
            "monthly_limit": limit, "on": False}  # fmt: skip
    saved = admin.call("PUT", url, body)
    admin.call("PUT", url, {**body, "version": saved["version"], "on": True}, 409)
    tested = admin.call("POST", f"{url}/test", {"phone": phone})
    on = {**body, "secret": None, "version": tested["version"], "on": True}
    return admin.call("PUT", url, on) if tested["tested"] else tested


def test_a_phone_way_needs_an_account_a_test_and_agreement(world):
    _org, admin = turned_on(world)
    assert set_up_sms(admin)["on"] is True
    invented.SENT.clear()
    sent = admin.send(admin.a)
    assert ways(admin, sent)["sms"] == ("not_possible", "not_agreed")
    family = admin.family(admin.kids[KID])
    family.call("PUT", "/family/preferences", {"way": "sms", "allowed": True})
    sent = admin.send(admin.a)
    assert ways(admin, sent)["sms"] == ("sent", None)
    assert invented.SENT[-1][2].startswith("School 0: Sports day.")
    listed = admin.get(f"{admin.base}/ways")["items"][0]
    assert listed["sent_this_month"] == 1 and "secret" not in listed


def test_the_monthly_limit_holds(world):
    _org, admin = turned_on(world)
    set_up_sms(admin, limit=0)
    family = admin.family(admin.kids[KID])
    family.call("PUT", "/family/preferences", {"way": "sms", "allowed": True})
    assert ways(admin, admin.send(admin.a))["sms"] == ("failed", "limit")


def test_a_failed_test_leaves_the_way_off(world):
    _org, admin = turned_on(world)
    found = set_up_sms(admin, phone="98765 00000")
    assert found["tested"] is False and found["on"] is False


def test_teachers_cannot_set_up(world):
    org, admin = turned_on(world)
    Comm(org, org.person("teacher", 0)).get(f"{admin.base}/settings", 403)


def test_an_alert_after_a_while_asks_who_you_are_again(world, time):
    _org, admin = turned_on(world)
    row = admin.write(admin.a, kind="alert")
    time.forward(minutes=11)
    assert admin.act(row, "send", 403)["code"] == "reauthentication_required"
