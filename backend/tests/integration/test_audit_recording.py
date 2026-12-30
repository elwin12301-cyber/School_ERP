"""The audit history is permanent and free of secrets (FR-033 to FR-035)."""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from erp.core.settings import get_settings
from erp.core.tenancy import tenant_transaction
from erp.modules.audit.public import FIELDS, SYSTEM, Event, record
from tests.factories import PASSWORD


@pytest.mark.parametrize("role", ["app", "platform"])
@pytest.mark.parametrize(
    "statement", ["UPDATE audit_events SET action='x'", "DELETE FROM audit_events"]
)
def test_application_roles_cannot_change_events(world, role, statement):
    org = world.org()
    with (
        pytest.raises(DBAPIError, match="permission denied"),
        tenant_transaction(org.id, role) as db,
    ):
        db.execute(text(statement))


def test_even_the_table_owner_is_stopped(world):
    engine = create_engine(get_settings().database_url("owner"))
    with pytest.raises(DBAPIError, match="cannot be changed"), engine.begin() as connection:
        connection.execute(text("DELETE FROM audit_events"))
    engine.dispose()


def test_unlisted_fields_are_dropped(world):
    org = world.org()
    with tenant_transaction(org.id) as db:
        record(db, SYSTEM, Event("user.created", new={"username": "a", "password": "secret"}))
    assert org.events("user.created")[-1].new_values == {"username": "a"}
    names = {f for fields in FIELDS.values() for f in fields}
    assert not {n for n in names if any(w in n for w in ("password", "token", "secret", "code"))}


def test_a_rolled_back_change_leaves_no_event(world):
    org = world.org()
    with pytest.raises(ZeroDivisionError), tenant_transaction(org.id) as db:
        record(db, SYSTEM, Event("user.created"))
        raise ZeroDivisionError
    assert org.events() == []


def test_a_refused_request_is_still_recorded(world):
    org = world.org()
    teacher = org.person("teacher", 0)
    assert teacher.browser.get("/users").status_code == 403
    event = org.events("access.denied")[-1]
    assert (event.result, event.actor_user_id) == ("denied", teacher.id)
    assert event.new_values["permission"] == "user.view"


def test_passwords_never_reach_the_history(world):
    org = world.org()
    person = org.person("teacher", 0)
    browser = org.browser()
    browser.post("/auth/sign-in", json={"identifier": person.username, "password": PASSWORD})
    browser.post("/auth/sign-in", json={"identifier": person.username, "password": "wrong-pass"})
    everything = str(org.events())
    assert PASSWORD not in everything and "wrong-pass" not in everything
