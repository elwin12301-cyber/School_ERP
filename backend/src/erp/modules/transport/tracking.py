"""Where the vehicles were last seen (story 7, research R8). For staff only.

A place is asked for when somebody opens the screen, and only the latest one is kept.
"""

from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.adapters.tracking import base, providers
from erp.core import clock
from erp.core.request_context import Context
from erp.modules.identity import public as identity
from erp.modules.transport import reach
from erp.modules.transport import schemas as s
from erp.modules.transport.models import Device, Settings, Vehicle

LOCATION = "transport.location"
OLD_AFTER = timedelta(minutes=5)


def _account(settings: Settings) -> tuple[base.Provider, base.Account] | None:
    provider = providers.available().get(settings.provider or "")
    if provider is None or not settings.key_id or settings.secret is None:
        return None
    secret = identity.cipher().decrypt(settings.secret).decode()
    return provider, base.Account(settings.key_id, secret)


def _position(vehicle: Vehicle, device: Device | None) -> dict[str, Any]:
    seen_at = device.seen_at if device else None
    return {
        "vehicle_id": vehicle.id,
        "registration": vehicle.registration,
        "device_id": device.device_id if device else None,
        "latitude": device.latitude if device else None,
        "longitude": device.longitude if device else None,
        "seen_at": seen_at,
        "old": seen_at is None or clock.now() - seen_at > OLD_AFTER,
    }


def positions(ctx: Context, school_id: UUID) -> dict[str, Any]:
    places = reach.school(ctx, school_id, LOCATION)
    account = _account(reach.settings(ctx, school_id))
    query = (
        select(Vehicle, Device)
        .outerjoin(Device, Device.vehicle_id == Vehicle.id)
        .where(Vehicle.school_id == school_id, Vehicle.campus_id.in_(places))
        .order_by(Vehicle.registration)
    )
    items = []
    for vehicle, device in ctx.db.execute(query).all():
        if device and account:
            provider, key = account
            try:
                found = provider.position(key, device.device_id)
            except TimeoutError, ConnectionError:
                found = None  # the last known place stays, and shows as old in time
            if found:
                device.latitude, device.longitude = found.latitude, found.longitude
                device.seen_at = found.seen_at
        items.append(_position(vehicle, device))
    ctx.db.flush()
    return {"items": items}


def save_device(ctx: Context, vehicle_id: UUID, body: s.DeviceSave) -> dict[str, Any]:
    vehicle = reach.vehicle(ctx, vehicle_id, lock=True)
    device = ctx.db.get(Device, vehicle_id)
    if body.device_id is None:
        if device:
            ctx.db.delete(device)
        device = None
    elif device is None:
        device = Device(
            organization_id=ctx.organization.id, vehicle_id=vehicle_id, device_id=body.device_id
        )
        ctx.db.add(device)
    elif device.device_id != body.device_id:
        # Another device: what the old one reported says nothing about this one.
        device.device_id = body.device_id
        device.latitude = device.longitude = device.seen_at = None
    ctx.db.flush()
    reach.record(
        ctx,
        "transport_device.saved",
        vehicle.school_id,
        vehicle.campus_id,
        registration=vehicle.registration,
    )
    return _position(vehicle, device)
