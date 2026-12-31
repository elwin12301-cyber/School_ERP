"""Faster accounts: a covering index, and the index of a school's days without the organization.

PostgreSQL treats the organization and the school as unrelated. With an index on both, it expected
about one entry per school and chose it to check every payment, reading all entries of the school.

Revision ID: 0016
Revises: 0015
"""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

INCLUDED = ["organization_id", "id", "kind", "amount", "due_on", "charge_id", "reverses_id"]


def upgrade() -> None:
    op.drop_index("ix_fee_entries_day", "fee_entries")
    op.create_index("ix_fee_entries_day", "fee_entries", ["school_id", "on"])
    op.create_index(
        "ix_fee_entries_account",
        "fee_entries",
        ["school_id", "student_id"],
        postgresql_include=INCLUDED,
    )


def downgrade() -> None:
    op.drop_index("ix_fee_entries_account", "fee_entries")
    op.drop_index("ix_fee_entries_day", "fee_entries")
    op.create_index("ix_fee_entries_day", "fee_entries", ["organization_id", "school_id", "on"])
