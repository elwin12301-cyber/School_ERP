"""Settings, vehicles, crew, papers, maintenance, safety events and vehicle places.

See specs/011-transport/contracts/openapi.yaml.
"""

from uuid import UUID

from fastapi import Response, UploadFile

from erp.core.paging import Cursor
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.students.public import download
from erp.modules.transport import fleet, tracking
from erp.modules.transport import schemas as s

router = secure_router("Transport")
BASE = "/transport/schools/{school_id}"


@router.get(
    BASE + "/settings",
    operation_id="getTransportSettings",
    openapi_extra=allow("transport.manage"),
    response_model=s.TransportSettings,
)
def get_transport_settings(ctx: Ctx, school_id: UUID) -> object:
    """Settings."""
    return fleet.get_settings(ctx, school_id)


@router.put(
    BASE + "/settings",
    operation_id="saveTransportSettings",
    openapi_extra=allow("transport.manage"),
    response_model=s.TransportSettings,
)
def save_transport_settings(ctx: Ctx, school_id: UUID, body: s.TransportSettingsSave) -> object:
    """Turn on, fee head, tracking account."""
    return fleet.save_settings(ctx, school_id, body)


@router.get(
    BASE + "/vehicles",
    operation_id="listVehicles",
    openapi_extra=allow("transport.view"),
    response_model=s.VehicleList,
)
def list_vehicles(ctx: Ctx, school_id: UUID) -> object:
    """Vehicles."""
    return fleet.vehicles(ctx, school_id)


@router.post(
    BASE + "/vehicles",
    operation_id="addVehicle",
    openapi_extra=allow("transport.manage"),
    response_model=s.Vehicle,
    status_code=201,
)
def add_vehicle(ctx: Ctx, school_id: UUID, body: s.VehicleWrite) -> object:
    """Add a vehicle."""
    return fleet.save_vehicle(ctx, school_id, None, body)


@router.put(
    "/transport/vehicles/{vehicle_id}",
    operation_id="changeVehicle",
    openapi_extra=allow("transport.manage"),
    response_model=s.Vehicle,
)
def change_vehicle(ctx: Ctx, vehicle_id: UUID, body: s.VehicleWrite) -> object:
    """Change a vehicle."""
    return fleet.save_vehicle(ctx, None, vehicle_id, body)


@router.get(
    BASE + "/crew",
    operation_id="listCrew",
    openapi_extra=allow("transport.view"),
    response_model=s.CrewList,
)
def list_crew(ctx: Ctx, school_id: UUID) -> object:
    """Drivers and attendants."""
    return fleet.crew_list(ctx, school_id)


@router.get(
    BASE + "/crew-choices",
    operation_id="listCrewChoices",
    openapi_extra=allow("transport.manage"),
    response_model=s.CrewChoices,
)
def list_crew_choices(ctx: Ctx, school_id: UUID) -> object:
    """Staff and accounts to choose from."""
    return fleet.crew_choices(ctx, school_id)


@router.post(
    BASE + "/crew",
    operation_id="addCrew",
    openapi_extra=allow("transport.manage"),
    response_model=s.Crew,
    status_code=201,
)
def add_crew(ctx: Ctx, school_id: UUID, body: s.CrewWrite) -> object:
    """Add a driver or attendant."""
    return fleet.save_crew(ctx, school_id, None, body)


@router.put(
    "/transport/crew/{crew_id}",
    operation_id="changeCrew",
    openapi_extra=allow("transport.manage"),
    response_model=s.Crew,
)
def change_crew(ctx: Ctx, crew_id: UUID, body: s.CrewWrite) -> object:
    """Change a driver or attendant."""
    return fleet.save_crew(ctx, None, crew_id, body)


@router.post(
    "/transport/crew/{crew_id}/licence",
    operation_id="showLicence",
    openapi_extra=allow("transport.manage"),
    response_model=s.Licence,
)
def show_licence(ctx: Ctx, crew_id: UUID) -> object:
    """The licence number."""
    return fleet.licence(ctx, crew_id)


@router.get(
    BASE + "/papers",
    operation_id="listPapers",
    openapi_extra=allow("transport.view"),
    response_model=s.PaperList,
)
def list_papers(ctx: Ctx, school_id: UUID, due: bool = False) -> object:
    """Papers, or only those falling due."""
    return fleet.papers(ctx, school_id, due)


@router.post(
    BASE + "/papers",
    operation_id="addPaper",
    openapi_extra=allow("transport.manage"),
    response_model=s.Paper,
    status_code=201,
)
def add_paper(ctx: Ctx, school_id: UUID, body: s.PaperWrite) -> object:
    """Record a paper."""
    return fleet.add_paper(ctx, school_id, body)


@router.put(
    "/transport/papers/{paper_id}/file",
    operation_id="attachPaperFile",
    openapi_extra=allow("transport.manage", large=True),
    response_model=s.Paper,
)
def attach_paper_file(ctx: Ctx, paper_id: UUID, file: UploadFile) -> object:
    """Attach the scan."""
    return fleet.attach(ctx, paper_id, file.file.read(fleet.MAX_BYTES + 1))


@router.get(
    "/transport/papers/{paper_id}/file",
    operation_id="downloadPaperFile",
    openapi_extra=allow("transport.manage"),
    response_class=Response,
    responses={200: {"content": {"application/octet-stream": {}}}},
)
def download_paper_file(ctx: Ctx, paper_id: UUID) -> Response:
    """Download the scan."""
    return download(*fleet.download(ctx, paper_id))


@router.get(
    BASE + "/events",
    operation_id="listSafetyEvents",
    openapi_extra=allow("transport.view"),
    response_model=s.SafetyEventList,
)
def list_safety_events(ctx: Ctx, school_id: UUID, cursor: Cursor = None) -> object:
    """Breakdowns and safety events."""
    return fleet.events(ctx, school_id, cursor)


@router.post(
    BASE + "/events",
    operation_id="addSafetyEvent",
    openapi_extra=allow("transport.manage"),
    response_model=s.SafetyEvent,
    status_code=201,
)
def add_safety_event(ctx: Ctx, school_id: UUID, body: s.SafetyEventWrite) -> object:
    """Record what happened."""
    return fleet.add_event(ctx, school_id, body)


@router.get(
    "/transport/vehicles/{vehicle_id}/maintenance",
    operation_id="listMaintenance",
    openapi_extra=allow("transport.view"),
    response_model=s.MaintenanceList,
)
def list_maintenance(ctx: Ctx, vehicle_id: UUID) -> object:
    """Work on a vehicle."""
    return fleet.maintenance(ctx, vehicle_id)


@router.post(
    "/transport/vehicles/{vehicle_id}/maintenance",
    operation_id="addMaintenance",
    openapi_extra=allow("transport.manage"),
    response_model=s.Maintenance,
    status_code=201,
)
def add_maintenance(ctx: Ctx, vehicle_id: UUID, body: s.MaintenanceWrite) -> object:
    """Record a service or repair."""
    return fleet.add_maintenance(ctx, vehicle_id, body)


@router.put(
    "/transport/vehicles/{vehicle_id}/device",
    operation_id="saveDevice",
    openapi_extra=allow("transport.manage"),
    response_model=s.Position,
)
def save_device(ctx: Ctx, vehicle_id: UUID, body: s.DeviceSave) -> object:
    """Connect a tracking device."""
    return tracking.save_device(ctx, vehicle_id, body)


@router.get(
    BASE + "/positions",
    operation_id="listPositions",
    openapi_extra=allow("transport.location"),
    response_model=s.PositionList,
)
def list_positions(ctx: Ctx, school_id: UUID) -> object:
    """Where the vehicles were last seen."""
    return tracking.positions(ctx, school_id)
