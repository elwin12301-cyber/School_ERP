"""The database itself must refuse access across customers (FR-007, FR-008)."""

from uuid import uuid7

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from erp.core.settings import get_settings
from erp.core.tenancy import open_session, tenant_transaction


@pytest.fixture(scope="module")
def catalogue():
    engine = create_engine(get_settings().database_url("owner"))
    with engine.connect() as connection:
        yield connection
    engine.dispose()


def tenant_tables(connection) -> list[str]:
    return list(
        connection.execute(
            text(
                "SELECT table_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND column_name = 'organization_id'"
            )
        ).scalars()
    )


def test_every_tenant_table_forces_row_security(catalogue):
    tables = [*tenant_tables(catalogue), "organizations"]
    assert len(tables) >= 16
    for table in tables:
        enabled, forced, policies = catalogue.execute(
            text(
                "SELECT relrowsecurity, relforcerowsecurity,"
                " (SELECT count(*) FROM pg_policy WHERE polrelid = c.oid)"
                " FROM pg_class c WHERE oid = to_regclass(:t)"
            ),
            {"t": table},
        ).one()
        assert enabled and forced and policies, table


def test_no_table_lacks_an_organization_unless_listed(catalogue):
    tables = set(
        catalogue.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname='public'")
        ).scalars()
    )
    # Adding a table here is a deliberate statement that it holds no customer data.
    assert tables - set(tenant_tables(catalogue)) == {
        "organizations",
        "permissions",
        "alembic_version",
    }


def test_foreign_keys_between_tenant_tables_include_the_organization(catalogue):
    tenant = set(tenant_tables(catalogue))
    keys = catalogue.execute(
        text(
            "SELECT c.conname, c.conrelid::regclass::text, c.confrelid::regclass::text,"
            " (SELECT array_agg(a.attname::text) FROM pg_attribute a"
            "  WHERE a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey))"
            " FROM pg_constraint c WHERE c.contype = 'f'"
        )
    ).all()
    assert keys
    for name, source, target, columns in keys:
        if source in tenant and target in tenant:
            assert "organization_id" in columns, name


def test_application_roles_own_nothing_and_cannot_bypass(catalogue):
    rows = catalogue.execute(
        text(
            "SELECT rolname, rolsuper, rolbypassrls,"
            " (SELECT count(*) FROM pg_class WHERE relowner = r.oid)"
            " FROM pg_roles r WHERE rolname IN ('erp_app','erp_platform')"
        )
    ).all()
    assert len(rows) == 2
    for row in rows:
        assert tuple(row)[1:] == (False, False, 0)


def test_only_listed_tables_are_open_to_the_platform_role(catalogue):
    """A new school-data table must never be granted to platform administration (FR-010)."""
    granted = set(
        catalogue.execute(
            text(
                "SELECT table_name FROM information_schema.column_privileges"
                " WHERE grantee = 'erp_platform' AND table_schema = 'public'"
            )
        ).scalars()
    )
    assert granted == {
        "audit_events",
        "campuses",
        "jobs",
        "organizations",
        "permissions",
        "recovery_codes",
        "role_assignments",
        "role_permissions",
        "roles",
        "schools",
        "sessions",
        "totp_credentials",
        "users",
    }


def test_rows_cannot_be_written_for_another_organization(world):
    a, b = world.org(), world.org()
    with pytest.raises(DBAPIError, match="row-level security"), tenant_transaction(a.id) as db:
        db.execute(
            text(
                "INSERT INTO schools (id, organization_id, name, status)"
                " VALUES (:i, :o, 'x', 'active')"
            ),
            {"i": uuid7(), "o": b.id},
        )


def test_references_cannot_cross_organizations(world):
    """Foreign key checks ignore row security, so the key itself must include the organization."""
    a, b = world.org(), world.org()
    with pytest.raises(DBAPIError, match="foreign key"), tenant_transaction(a.id) as db:
        db.execute(
            text(
                "INSERT INTO campuses (id, organization_id, school_id, name, status)"
                " VALUES (:i, :o, :s, 'x', 'active')"
            ),
            {"i": uuid7(), "o": a.id, "s": b.schools[0].id},
        )


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE organizations SET status = 'active'",
        "UPDATE organizations SET slug = 'other'",
        "INSERT INTO organizations (id) VALUES (gen_random_uuid())",
        "DELETE FROM users",
        "TRUNCATE audit_events",
    ],
)
def test_the_application_role_lacks_dangerous_privileges(world, statement):
    a = world.org()
    with pytest.raises(DBAPIError, match="permission denied"), tenant_transaction(a.id) as db:
        db.execute(text(statement))


def test_the_application_role_cannot_lift_a_school_suspension(world):
    a = world.org()
    with tenant_transaction(a.id, "platform") as db:
        db.execute(text("UPDATE schools SET status = 'suspended'"))
    with pytest.raises(DBAPIError, match="only the platform"), tenant_transaction(a.id) as db:
        db.execute(text("UPDATE schools SET status = 'active'"))


def test_no_rows_without_an_organization(world):
    world.org()
    with open_session() as db:
        for table in ("organizations", "schools", "users", "sessions", "audit_events", "jobs"):
            assert db.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 0
