"""Database engines and the shared table base."""

from datetime import datetime
from functools import lru_cache
from typing import Any, Literal
from uuid import UUID, uuid7

from sqlalchemy import DateTime, Engine, ForeignKeyConstraint, MetaData, Text, create_engine, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from erp.core.settings import get_settings

Role = Literal["app", "platform"]


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )
    type_annotation_map = {
        str: Text,
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB,
    }


class Identified:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)


class Tenant:
    organization_id: Mapped[UUID]


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


def tenant_fk(column: str, table: str) -> ForeignKeyConstraint:
    """A reference that includes the organization, so it cannot point at another customer."""
    return ForeignKeyConstraint(
        ["organization_id", column], [f"{table}.organization_id", f"{table}.id"]
    )


@lru_cache
def engine(role: Role) -> Engine:
    settings = get_settings()
    return create_engine(
        settings.database_url(role),
        pool_size=settings.db_pool_size if role == "app" else 3,
        # Spare connections for refusals, which are recorded in a transaction of their own.
        max_overflow=5 if role == "app" else 2,
        pool_pre_ping=True,
        hide_parameters=True,
    )
