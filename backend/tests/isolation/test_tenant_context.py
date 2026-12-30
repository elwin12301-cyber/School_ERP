"""An organization must never remain on a pooled connection (FR-007, FR-009)."""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from erp.core.settings import get_settings
from erp.core.tenancy import current_organization, organization_context, set_organization


@pytest.fixture
def one_connection():
    engine = create_engine(get_settings().database_url("app"), pool_size=1, max_overflow=0)
    yield engine
    engine.dispose()


def visible(db) -> set:
    return set(db.execute(text("SELECT organization_id FROM schools")).scalars())


def test_context_ends_with_the_transaction(world, one_connection):
    a, b = world.org(), world.org()
    for org in (a, b, a):
        with Session(one_connection) as db, db.begin():
            assert visible(db) == set()
            set_organization(db, org.id)
            assert visible(db) == {org.id}


def test_context_ends_after_an_error_and_after_rollback(world, one_connection):
    a = world.org()
    with pytest.raises(ZeroDivisionError), Session(one_connection) as db, db.begin():
        set_organization(db, a.id)
        raise ZeroDivisionError
    with Session(one_connection) as db:
        assert visible(db) == set()
        db.rollback()
        set_organization(db, a.id)
        db.rollback()
        assert visible(db) == set()
        with pytest.raises(RuntimeError):
            current_organization(db)


def test_temporary_context_returns_to_the_first(world, one_connection):
    a, b = world.org(), world.org()
    with Session(one_connection) as db, db.begin():
        set_organization(db, a.id)
        with organization_context(db, b.id):
            assert visible(db) == {b.id}
        assert visible(db) == {a.id}
