"""Makes the tables of applicant money agree with the models, as `alembic check` asks."""

from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None

TEXT = {
    "applicant_money": ("kind", "method", "reference", "number"),
    "applicant_refunds": ("method", "reason", "status", "note"),
}
RECORDED_BY = "fk_applicant_money_organization_id_recorded_by"


def _retype(kind: str) -> None:
    for table, columns in TEXT.items():
        changes = ", ".join(f"ALTER COLUMN {column} TYPE {kind}" for column in columns)
        op.execute(f"ALTER TABLE {table} {changes}")


def upgrade() -> None:
    _retype("TEXT")
    op.execute(
        f"ALTER TABLE applicant_money ADD CONSTRAINT {RECORDED_BY}"
        " FOREIGN KEY (organization_id, recorded_by) REFERENCES users (organization_id, id)"
    )


def downgrade() -> None:
    op.execute(f"ALTER TABLE applicant_money DROP CONSTRAINT {RECORDED_BY}")
    _retype("VARCHAR")
