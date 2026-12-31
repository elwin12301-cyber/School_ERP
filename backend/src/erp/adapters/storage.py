"""File storage. Keys start with the organization, and reads check it."""

import os
from pathlib import Path
from uuid import UUID, uuid7

from erp.core.errors import AppError, not_found
from erp.core.settings import get_settings


def save(organization_id: UUID, kind: str, extension: str, data: bytes) -> str:
    key = f"{organization_id}/{kind}/{uuid7()}.{extension}"
    path = get_settings().upload_dir / key
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    partial.write_bytes(data)
    os.replace(partial, path)
    return key


def _path(organization_id: UUID, key: str) -> Path:
    root = get_settings().upload_dir.resolve()
    path = (root / key).resolve()
    if not path.is_relative_to(root / str(organization_id)) or not path.is_file():
        raise not_found()
    return path


def read(organization_id: UUID, key: str) -> bytes:
    return _path(organization_id, key).read_bytes()


def delete(organization_id: UUID, key: str) -> None:
    """Deleting a file that is already gone succeeds, so that a repeated job does too."""
    try:
        _path(organization_id, key).unlink(missing_ok=True)
    except AppError:
        return
