"""Lets the worker refresh the planner's statistics after a large import (feature 003, R16).

Until PostgreSQL does so by itself, it plans searches as if the tables were still empty, and the
first search after loading a school could take minutes.
"""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "GRANT MAINTAIN ON students, guardians, guardian_links, admissions, admission_numbers,"
        " enrolments TO erp_app"
    )
