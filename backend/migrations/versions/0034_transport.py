"""Transport tables (data-model.md). Boarding marks and safety events can only be added."""

from alembic import op
from helpers import protect, run

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None

TABLES = """
CREATE TABLE transport_settings (
  school_id UUID NOT NULL,
  enabled BOOLEAN DEFAULT 'false' NOT NULL,
  fee_head_id UUID,
  one_way_percent INTEGER DEFAULT '100' NOT NULL,
  warning_days INTEGER DEFAULT '30' NOT NULL,
  provider TEXT,
  key_id TEXT,
  secret BYTEA,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_transport_settings PRIMARY KEY (school_id),
  CONSTRAINT fk_transport_settings_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT ck_transport_settings_one_way CHECK (one_way_percent BETWEEN 1 AND 100),
  CONSTRAINT ck_transport_settings_warning CHECK (warning_days BETWEEN 1 AND 180)
);
CREATE TABLE transport_vehicles (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  registration TEXT NOT NULL,
  seats INTEGER NOT NULL,
  hired BOOLEAN DEFAULT 'false' NOT NULL,
  contractor TEXT,
  off_road BOOLEAN DEFAULT 'false' NOT NULL,
  checks JSONB DEFAULT '[]' NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_transport_vehicles PRIMARY KEY (id),
  CONSTRAINT uq_transport_vehicles_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_vehicle_number UNIQUE (organization_id, school_id, registration),
  CONSTRAINT fk_transport_vehicles_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT ck_transport_vehicles_seats CHECK (seats > 0)
);
CREATE TABLE transport_crew (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  kind TEXT NOT NULL,
  staff_id UUID,
  user_id UUID,
  name TEXT NOT NULL,
  licence_number BYTEA,
  status TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_transport_crew PRIMARY KEY (id),
  CONSTRAINT uq_transport_crew_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT fk_transport_crew_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT fk_transport_crew_organization_id_staff_id FOREIGN KEY(organization_id, staff_id)
    REFERENCES staff (organization_id, id),
  CONSTRAINT fk_transport_crew_organization_id_user_id FOREIGN KEY(organization_id, user_id)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_transport_crew_kind CHECK (kind IN ('driver','attendant')),
  CONSTRAINT ck_transport_crew_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE transport_papers (
  school_id UUID NOT NULL,
  vehicle_id UUID,
  crew_id UUID,
  kind TEXT NOT NULL,
  number TEXT,
  ends_on DATE NOT NULL,
  file_key TEXT,
  media_type TEXT,
  warned_soon BOOLEAN DEFAULT 'false' NOT NULL,
  warned_ended BOOLEAN DEFAULT 'false' NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_transport_papers PRIMARY KEY (id),
  CONSTRAINT fk_transport_papers_organization_id_vehicle_id FOREIGN KEY(organization_id,
    vehicle_id) REFERENCES transport_vehicles (organization_id, id),
  CONSTRAINT fk_transport_papers_organization_id_crew_id FOREIGN KEY(organization_id, crew_id)
    REFERENCES transport_crew (organization_id, id),
  CONSTRAINT ck_transport_papers_one_owner CHECK (num_nonnulls(vehicle_id, crew_id) = 1)
);
CREATE INDEX ix_transport_papers ON transport_papers (organization_id, school_id, ends_on);
CREATE TABLE transport_routes (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  name TEXT NOT NULL,
  vehicle_id UUID,
  driver_id UUID,
  attendant_id UUID,
  status TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_transport_routes PRIMARY KEY (id),
  CONSTRAINT uq_transport_routes_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_route_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_transport_routes_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT fk_transport_routes_organization_id_vehicle_id FOREIGN KEY(organization_id,
    vehicle_id) REFERENCES transport_vehicles (organization_id, id),
  CONSTRAINT fk_transport_routes_organization_id_driver_id FOREIGN KEY(organization_id,
    driver_id) REFERENCES transport_crew (organization_id, id),
  CONSTRAINT fk_transport_routes_organization_id_attendant_id FOREIGN KEY(organization_id,
    attendant_id) REFERENCES transport_crew (organization_id, id),
  CONSTRAINT ck_transport_routes_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE transport_stops (
  route_id UUID NOT NULL,
  position INTEGER NOT NULL,
  name TEXT NOT NULL,
  morning_at TEXT,
  afternoon_at TEXT,
  status TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_transport_stops PRIMARY KEY (id),
  CONSTRAINT uq_transport_stops_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT fk_transport_stops_organization_id_route_id FOREIGN KEY(organization_id, route_id)
    REFERENCES transport_routes (organization_id, id),
  CONSTRAINT ck_transport_stops_status CHECK (status IN ('active','removed'))
);
CREATE INDEX ix_transport_stops ON transport_stops (organization_id, route_id, position);
CREATE TABLE transport_stop_amounts (
  stop_id UUID NOT NULL,
  year_id UUID NOT NULL,
  amount BIGINT NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_transport_stop_amounts PRIMARY KEY (stop_id, year_id),
  CONSTRAINT fk_transport_stop_amounts_organization_id_stop_id FOREIGN KEY(organization_id,
    stop_id) REFERENCES transport_stops (organization_id, id),
  CONSTRAINT fk_transport_stop_amounts_organization_id_year_id FOREIGN KEY(organization_id,
    year_id) REFERENCES academic_years (organization_id, id),
  CONSTRAINT ck_transport_stop_amounts_amount CHECK (amount >= 0)
);
CREATE TABLE transport_allocations (
  school_id UUID NOT NULL,
  student_id UUID NOT NULL,
  route_id UUID NOT NULL,
  board_stop_id UUID,
  leave_stop_id UUID,
  starts_on DATE NOT NULL,
  ends_on DATE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_transport_allocations PRIMARY KEY (id),
  CONSTRAINT fk_transport_allocations_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT fk_transport_allocations_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_transport_allocations_organization_id_route_id FOREIGN KEY(organization_id,
    route_id) REFERENCES transport_routes (organization_id, id),
  CONSTRAINT fk_transport_allocations_organization_id_board_stop_id FOREIGN
    KEY(organization_id, board_stop_id) REFERENCES transport_stops (organization_id, id),
  CONSTRAINT fk_transport_allocations_organization_id_leave_stop_id FOREIGN
    KEY(organization_id, leave_stop_id) REFERENCES transport_stops (organization_id, id),
  CONSTRAINT ck_transport_allocations_a_stop CHECK (num_nonnulls(board_stop_id, leave_stop_id)
    > 0),
  CONSTRAINT ck_transport_allocations_dates CHECK (ends_on IS NULL OR ends_on >= starts_on - 1)
);
CREATE INDEX ix_transport_allocations_route ON transport_allocations (organization_id,
    route_id);
CREATE INDEX ix_transport_allocations_student ON transport_allocations (organization_id,
    student_id);
CREATE TABLE transport_trips (
  route_id UUID NOT NULL,
  "on" DATE NOT NULL,
  direction TEXT NOT NULL,
  vehicle_id UUID,
  driver_id UUID,
  attendant_id UUID,
  reason TEXT,
  closed_at TIMESTAMP WITH TIME ZONE,
  closed_by UUID,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_transport_trips PRIMARY KEY (id),
  CONSTRAINT uq_transport_trips_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_trip UNIQUE (organization_id, route_id, "on", direction),
  CONSTRAINT fk_transport_trips_organization_id_route_id FOREIGN KEY(organization_id, route_id)
    REFERENCES transport_routes (organization_id, id),
  CONSTRAINT fk_transport_trips_organization_id_vehicle_id FOREIGN KEY(organization_id,
    vehicle_id) REFERENCES transport_vehicles (organization_id, id),
  CONSTRAINT fk_transport_trips_organization_id_driver_id FOREIGN KEY(organization_id,
    driver_id) REFERENCES transport_crew (organization_id, id),
  CONSTRAINT fk_transport_trips_organization_id_attendant_id FOREIGN KEY(organization_id,
    attendant_id) REFERENCES transport_crew (organization_id, id),
  CONSTRAINT ck_transport_trips_direction CHECK (direction IN ('morning','afternoon'))
);
CREATE TABLE transport_marks (
  trip_id UUID NOT NULL,
  student_id UUID NOT NULL,
  mark TEXT NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  by UUID NOT NULL,
  reason TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_transport_marks PRIMARY KEY (id),
  CONSTRAINT fk_transport_marks_organization_id_trip_id FOREIGN KEY(organization_id, trip_id)
    REFERENCES transport_trips (organization_id, id),
  CONSTRAINT fk_transport_marks_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_transport_marks_organization_id_by FOREIGN KEY(organization_id, by) REFERENCES
    users (organization_id, id),
  CONSTRAINT ck_transport_marks_mark CHECK (mark IN ('boarded','not_boarded','handed_over'))
);
CREATE INDEX ix_transport_marks ON transport_marks (organization_id, trip_id, id);
CREATE TABLE transport_events (
  school_id UUID NOT NULL,
  campus_id UUID,
  vehicle_id UUID,
  route_id UUID,
  at TIMESTAMP WITH TIME ZONE NOT NULL,
  kind TEXT NOT NULL,
  what TEXT NOT NULL,
  action TEXT NOT NULL,
  told TEXT NOT NULL,
  by UUID NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_transport_events PRIMARY KEY (id),
  CONSTRAINT fk_transport_events_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT fk_transport_events_organization_id_vehicle_id FOREIGN KEY(organization_id,
    vehicle_id) REFERENCES transport_vehicles (organization_id, id),
  CONSTRAINT fk_transport_events_organization_id_route_id FOREIGN KEY(organization_id,
    route_id) REFERENCES transport_routes (organization_id, id),
  CONSTRAINT fk_transport_events_organization_id_by FOREIGN KEY(organization_id, by) REFERENCES
    users (organization_id, id),
  CONSTRAINT ck_transport_events_kind CHECK (kind IN ('breakdown','accident','safety','other'))
);
CREATE INDEX ix_transport_events ON transport_events (organization_id, school_id, id);
CREATE TABLE transport_maintenance (
  vehicle_id UUID NOT NULL,
  "on" DATE NOT NULL,
  kind TEXT NOT NULL,
  what TEXT NOT NULL,
  cost BIGINT NOT NULL,
  next_due_on DATE,
  by UUID NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_transport_maintenance PRIMARY KEY (id),
  CONSTRAINT fk_transport_maintenance_organization_id_vehicle_id FOREIGN KEY(organization_id,
    vehicle_id) REFERENCES transport_vehicles (organization_id, id),
  CONSTRAINT fk_transport_maintenance_organization_id_by FOREIGN KEY(organization_id, by)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_transport_maintenance_kind CHECK (kind IN ('service','repair')),
  CONSTRAINT ck_transport_maintenance_cost CHECK (cost >= 0)
);
CREATE INDEX ix_transport_maintenance ON transport_maintenance (organization_id, vehicle_id);
CREATE TABLE transport_devices (
  vehicle_id UUID NOT NULL,
  device_id TEXT NOT NULL,
  latitude DOUBLE PRECISION,
  longitude DOUBLE PRECISION,
  seen_at TIMESTAMP WITH TIME ZONE,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_transport_devices PRIMARY KEY (vehicle_id),
  CONSTRAINT fk_transport_devices_organization_id_vehicle_id FOREIGN KEY(organization_id,
    vehicle_id) REFERENCES transport_vehicles (organization_id, id)
);
"""


def upgrade() -> None:
    op.execute("ALTER TABLE fee_heads ADD COLUMN managed_by TEXT")
    run(TABLES)
    for table in ("transport_settings", "transport_vehicles", "transport_crew", "transport_papers",
                  "transport_routes", "transport_stops", "transport_stop_amounts",
                  "transport_allocations", "transport_trips", "transport_maintenance"):  # fmt: skip
        protect(table, "SELECT, INSERT, UPDATE")
    protect("transport_devices", "SELECT, INSERT, UPDATE, DELETE")
    protect("transport_marks", "SELECT, INSERT")
    protect("transport_events", "SELECT, INSERT")
