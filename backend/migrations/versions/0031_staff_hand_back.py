"""What a person who leaves has to give back."""

from helpers import run

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run("ALTER TABLE staff ADD COLUMN hand_back TEXT")
