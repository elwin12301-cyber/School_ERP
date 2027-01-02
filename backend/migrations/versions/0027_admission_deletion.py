"""Reasons of applicants who were not admitted can be emptied, and nothing else (research R9)."""

from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None

# The columns that may be emptied, and the value that empty means for each table.
EMPTIED = {
    "decisions": (
        ("reason", "over_seats_reason"),
        "NEW.reason IS NULL AND NEW.over_seats_reason IS NULL",
    ),
    "check_overrides": (("reason",), "NEW.reason = ''"),
}


def upgrade() -> None:
    for table, (columns, empty) in EMPTIED.items():
        op.execute(f"GRANT UPDATE ({', '.join(columns)}) ON {table} TO erp_app")
        op.execute(
            f"CREATE TRIGGER {table}_only_emptied BEFORE UPDATE ON {table} FOR EACH ROW"
            f" WHEN (NOT ({empty})) EXECUTE FUNCTION refuse_change()"
        )


def downgrade() -> None:
    for table, (columns, _) in EMPTIED.items():
        op.execute(f"DROP TRIGGER {table}_only_emptied ON {table}")
        op.execute(f"REVOKE UPDATE ({', '.join(columns)}) ON {table} FROM erp_app")
