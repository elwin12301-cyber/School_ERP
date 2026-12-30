import sys
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine

from erp.core.models import metadata
from erp.core.settings import get_settings

sys.path.insert(0, str(Path(__file__).parent))

engine = create_engine(get_settings().database_url("owner"))
with engine.connect() as connection:
    context.configure(
        connection=connection, target_metadata=metadata, transaction_per_migration=True
    )
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
