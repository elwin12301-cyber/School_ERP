"""Shared migration steps. Every table with organization_id must go through protect()."""

from alembic import op

CURRENT = "nullif(current_setting('app.organization_id', true), '')::uuid"


def run(sql: str) -> None:
    for statement in sql.split(";\n"):
        if statement.strip():
            op.execute(statement)


def protect(table: str, app: str, platform: str = "", column: str = "organization_id") -> None:
    """Force row-level security and grant only the listed privileges."""
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY organization ON {table} "
        f"USING ({column} = {CURRENT}) WITH CHECK ({column} = {CURRENT})"
    )
    op.execute(f"GRANT {app} ON {table} TO erp_app")
    if platform:
        op.execute(f"GRANT {platform} ON {table} TO erp_platform")
