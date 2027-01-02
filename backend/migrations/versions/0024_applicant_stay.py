"""A student may apply again after leaving. Only a stay comes from at most one application."""

from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("uq_applications_student", "applications")
    op.create_unique_constraint(
        "uq_applications_stay", "applications", ["organization_id", "admission_id"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_applications_stay", "applications")
    op.create_unique_constraint(
        "uq_applications_student", "applications", ["organization_id", "student_id"]
    )
