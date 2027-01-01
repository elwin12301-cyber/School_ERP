"""Every operation leaves an event, hides secrets and stops at closed places (FR-031, SC-006)."""

from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from erp.modules.payments import routes_staff
from erp.modules.portal import routes_access, routes_family
from tests.factories import KEY, NEW_PASSWORD, portal_bodies
from tests.isolation.test_all_operations import all_operations
from tests.payment_api import Paying

ROUTERS = (routes_access, routes_family, routes_staff)
FILES = {"downloadChildReportCard", "downloadChildReceipt"}
# Letters are used without signing in, and have their own test here. Asking the provider leaves an
# event only if it changes something: test_online_payments.
APART = {"checkPortalLetter", "usePortalLetter", "checkPayment"}


def changing(app):
    """Everything of feature 007 that changes something, and the downloads."""
    own = {route.operation_id for m in ROUTERS for route in m.router.routes}
    own |= {"saveResultRelease", "decideLeaveRequest"} | FILES
    for name, method, path in all_operations(app):
        if name in own - APART and (method != "GET" or name in FILES):
            yield name, method, path


def prepared(world, name=""):
    """A school in which every operation has something to work on."""
    org = world.org()
    child = org.portal(org.exams(org.fees(org.attendance(org.student(org.academics())))))
    family = org.guardian(child, link=True, name="Second Parent")
    if name == "giveSectionPortalAccess":  # somebody in the section has no access yet
        org.student(child.setup, "Another Child")
    with tenant_transaction(org.id) as db:
        db.execute(text("UPDATE leave_requests SET asked_by = :id"), {"id": family.id})
        if name == "giveSectionPortalAccess":  # a private note leaves the decision to a person
            db.execute(text("UPDATE student_restricted_details SET contact_note = NULL"))
        if name == "saveResultRelease":  # only results that wait can be changed
            db.execute(text("UPDATE result_releases SET release_at = now() + interval '1 day'"))
    child.ids |= {"school_id": child.setup.school_id, "section_id": child.setup.section_id}
    return org, child, org.person("organization_administrator"), family


def test_every_change_and_download_leaves_an_event(app, world):
    checked = []
    for name, method, path in changing(app):
        org, child, owner, family = prepared(world, name)
        who = family if path.startswith("/family") else owner
        if name == "readPortalNotice":  # the family has read the first one
            url = f"/schools/{child.setup.school_id}/portal-notice"
            new = owner.browser.put(url, json=portal_bodies(child)["savePortalNotice"])
            assert new.status_code < 300, new.text
        before = len(org.events())
        body = body_for(child, name)
        answer = who.browser.request(method, path.format(**child.ids), json=body, headers=KEY)
        assert answer.status_code < 300, (name, answer.text)
        mine = [e for e in org.events()[before:] if e.actor_user_id == who.id]
        assert mine and all(e.school_id == child.setup.school_id for e in mine), (name, answer.text)
        checked.append(name)
    assert len(checked) == 16, checked


def body_for(child, name):
    school = str(child.setup.school_id)
    if name == "decideLeaveRequest":
        return {"version": 1, "accept": True, "reason": "Asked for late"}
    if name == "createPortalLetters":
        return {"guardian_ids": [str(child.guardian)], "school_id": school}
    if name == "readPortalNotice":
        return {"number": 2, "school_id": school}
    return portal_bodies(child).get(name)


def test_a_suspended_school_changes_nothing(app, world):
    org, child, owner, family = prepared(world)
    place = f"/platform/organizations/{org.id}/schools/{child.setup.school_id}/suspend"
    platform = world.platform_admin().browser
    assert platform.post(place, json={"reason": "unpaid"}).status_code < 300
    before = len(org.events())
    # Access can always be taken away, and a family can always read on.
    for name, method, path in changing(app):
        if name in FILES | {"endPortalAccess", "readPortalNotice"}:
            continue
        who = family if path.startswith("/family") else owner
        body = body_for(child, name)
        answer = who.browser.request(method, path.format(**child.ids), json=body, headers=KEY)
        assert answer.status_code == 409, (name, answer.text)
        assert answer.json()["code"] in ("school_suspended", "payment_off"), name
    assert len(org.events()) == before
    url = f"/students/{child.student}/guardians/{child.guardian}/portal-access/end"
    answer = owner.browser.post(url, json={"version": 1})
    assert answer.status_code == 200, answer.text


def test_no_secret_is_stored_shown_or_logged(world, caplog):
    """The keys of the provider and codes of letters appear nowhere in plain text (SC-005)."""
    org = world.org()
    school = Paying(org).open()
    school.connect(key_secret="a-second-secret")
    kid = school.owner.kids["Anu A"]
    (letter,) = school.office.letters(school.office.give(kid))
    wrong = {"code": letter["code"], "phone_digits": "0000"}
    assert org.browser().post("/portal-letters/check", json=wrong).status_code == 400
    used = {**wrong, "phone_digits": "3210", "password": NEW_PASSWORD}
    assert org.browser().post("/portal-letters/use", json=used).status_code < 300
    school.paid()
    secrets = ("secret of the key", "a-second-secret", school.message_secret, letter["code"])
    secrets += (letter["code"].replace("-", ""), NEW_PASSWORD)
    with tenant_transaction(org.id) as db:
        tables = db.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        ).all()
        for table in tables:
            try:
                with db.begin_nested():
                    rows = db.execute(text(f'SELECT CAST(t AS text) FROM "{table}" t')).all()
            except Exception:  # noqa: S112  not for the application
                continue
            stored = str(rows)
            assert not [s for s in secrets if s in stored], table
    shown = str(school.setup()) + str(school.owner.get("/audit-events?limit=100"))
    assert not [s for s in secrets if s in shown + caplog.text]
    actions = [e.action for e in org.events()]
    for action in ("portal_letter.failed", "payment_account.connected", "payment.confirmed"):
        assert action in actions
