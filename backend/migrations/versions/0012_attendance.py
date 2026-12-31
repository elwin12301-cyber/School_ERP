"""School days, registers, marks, leave and contact results."""

from helpers import protect, run

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

TABLES = """
CREATE TABLE attendance_settings (
  school_id UUID NOT NULL,
  edit_days INTEGER NOT NULL,
  low_percentage INTEGER,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_attendance_settings PRIMARY KEY (school_id),
  CONSTRAINT fk_attendance_settings_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT ck_attendance_settings_edit_days CHECK (edit_days BETWEEN 0 AND 7),
  CONSTRAINT ck_attendance_settings_low_percentage CHECK (low_percentage BETWEEN 1 AND 100)
);
CREATE TABLE school_day_years (
  year_id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_school_day_years PRIMARY KEY (year_id),
  CONSTRAINT fk_school_day_years_organization_id_year_id FOREIGN KEY(organization_id,
    year_id) REFERENCES academic_years (organization_id, id)
);
CREATE TABLE weekly_days_off (
  year_id UUID NOT NULL,
  weekday INTEGER NOT NULL,
  weeks INTEGER[] NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_weekly_days_off PRIMARY KEY (year_id, weekday),
  CONSTRAINT fk_weekly_days_off_organization_id_year_id FOREIGN KEY(organization_id,
    year_id) REFERENCES academic_years (organization_id, id),
  CONSTRAINT ck_weekly_days_off_weekday CHECK (weekday BETWEEN 1 AND 7)
);
CREATE TABLE calendar_days (
  school_id UUID NOT NULL,
  year_id UUID NOT NULL,
  kind TEXT NOT NULL,
  name TEXT NOT NULL,
  starts_on DATE NOT NULL,
  ends_on DATE NOT NULL,
  campus_id UUID,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_calendar_days PRIMARY KEY (id),
  CONSTRAINT uq_calendar_days_organization_id_school_id_id UNIQUE (organization_id,
    school_id, id),
  CONSTRAINT fk_calendar_days_year FOREIGN KEY(organization_id, school_id, year_id)
    REFERENCES academic_years (organization_id, school_id, id),
  CONSTRAINT fk_calendar_days_campus FOREIGN KEY(organization_id, school_id, campus_id)
    REFERENCES campuses (organization_id, school_id, id),
  CONSTRAINT ck_calendar_days_kind CHECK (kind IN ('holiday','working_day')),
  CONSTRAINT ck_calendar_days_dates CHECK (ends_on >= starts_on)
);
CREATE TABLE calendar_day_classes (
  calendar_day_id UUID NOT NULL,
  class_id UUID NOT NULL,
  school_id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_calendar_day_classes PRIMARY KEY (calendar_day_id, class_id),
  CONSTRAINT fk_calendar_day_classes_day FOREIGN KEY(organization_id, school_id,
    calendar_day_id) REFERENCES calendar_days (organization_id, school_id, id),
  CONSTRAINT fk_calendar_day_classes_class FOREIGN KEY(organization_id, school_id, class_id)
    REFERENCES classes (organization_id, school_id, id)
);
CREATE TABLE registers (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  year_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  section_id UUID NOT NULL,
  "on" DATE NOT NULL,
  marked_by UUID NOT NULL,
  marked_at TIMESTAMP WITH TIME ZONE NOT NULL,
  marked_later BOOLEAN NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_registers PRIMARY KEY (id),
  CONSTRAINT uq_registers_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_registers_day UNIQUE (organization_id, section_id, "on"),
  CONSTRAINT fk_registers_year FOREIGN KEY(organization_id, school_id, year_id) REFERENCES
    academic_years (organization_id, school_id, id),
  CONSTRAINT fk_registers_section FOREIGN KEY(organization_id, year_class_id, section_id)
    REFERENCES sections (organization_id, year_class_id, id),
  CONSTRAINT fk_registers_organization_id_marked_by FOREIGN KEY(organization_id, marked_by)
    REFERENCES users (organization_id, id)
);
CREATE INDEX ix_registers_campus ON registers (organization_id, campus_id, "on");
CREATE INDEX ix_registers_year ON registers (organization_id, year_id);
CREATE TABLE marks (
  register_id UUID NOT NULL,
  student_id UUID NOT NULL,
  status TEXT NOT NULL,
  arrived_at TEXT,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_marks PRIMARY KEY (register_id, student_id),
  CONSTRAINT fk_marks_organization_id_register_id FOREIGN KEY(organization_id, register_id)
    REFERENCES registers (organization_id, id),
  CONSTRAINT fk_marks_organization_id_student_id FOREIGN KEY(organization_id, student_id)
    REFERENCES students (organization_id, id),
  CONSTRAINT ck_marks_status CHECK (status IN ('present','absent','late','half_day','leave')),
  CONSTRAINT ck_marks_arrived_at CHECK (arrived_at IS NULL OR status = 'late')
);
CREATE INDEX ix_marks_student ON marks (organization_id, student_id);
CREATE TABLE mark_changes (
  register_id UUID NOT NULL,
  student_id UUID NOT NULL,
  before TEXT,
  after TEXT NOT NULL,
  reason TEXT,
  changed_by UUID NOT NULL,
  changed_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_mark_changes PRIMARY KEY (id),
  CONSTRAINT fk_mark_changes_organization_id_register_id FOREIGN KEY(organization_id,
    register_id) REFERENCES registers (organization_id, id),
  CONSTRAINT fk_mark_changes_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_mark_changes_organization_id_changed_by FOREIGN KEY(organization_id,
    changed_by) REFERENCES users (organization_id, id)
);
CREATE INDEX ix_mark_changes_register ON mark_changes (organization_id, register_id);
CREATE TABLE absence_contacts (
  register_id UUID NOT NULL,
  student_id UUID NOT NULL,
  result TEXT NOT NULL,
  kind TEXT,
  note TEXT,
  recorded_by UUID NOT NULL,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_absence_contacts PRIMARY KEY (id),
  CONSTRAINT fk_absence_contacts_organization_id_register_id FOREIGN KEY(organization_id,
    register_id) REFERENCES registers (organization_id, id),
  CONSTRAINT fk_absence_contacts_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_absence_contacts_organization_id_recorded_by FOREIGN KEY(organization_id,
    recorded_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_absence_contacts_result CHECK (result IN
    ('reached','not_reached','wrong_number')),
  CONSTRAINT ck_absence_contacts_kind CHECK (kind IN
    ('illness','family','travel','religious','other'))
);
CREATE INDEX ix_absence_contacts_register ON absence_contacts (organization_id, register_id);
CREATE TABLE leaves (
  student_id UUID NOT NULL,
  school_id UUID NOT NULL,
  first_day DATE NOT NULL,
  last_day DATE NOT NULL,
  kind TEXT NOT NULL,
  asked_by TEXT NOT NULL,
  note TEXT,
  status TEXT NOT NULL,
  recorded_by UUID NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_leaves PRIMARY KEY (id),
  CONSTRAINT fk_leaves_organization_id_student_id FOREIGN KEY(organization_id, student_id)
    REFERENCES students (organization_id, id),
  CONSTRAINT fk_leaves_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_leaves_organization_id_recorded_by FOREIGN KEY(organization_id, recorded_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_leaves_dates CHECK (last_day >= first_day),
  CONSTRAINT ck_leaves_kind CHECK (kind IN ('illness','family','travel','religious','other')),
  CONSTRAINT ck_leaves_status CHECK (status IN ('active','cancelled'))
);
CREATE INDEX ix_leaves_student ON leaves (organization_id, student_id);
"""

RULES = """
ALTER TABLE leaves ADD CONSTRAINT ex_leaves_dates EXCLUDE USING gist
  (organization_id WITH =, student_id WITH =, daterange(first_day, last_day, '[]') WITH &&)
  WHERE (status = 'active');
"""


def upgrade() -> None:
    run(TABLES)
    run(RULES)
    for table in (
        "attendance_settings",
        "school_day_years",
        "weekly_days_off",
        "calendar_days",
        "calendar_day_classes",
        "registers",
        "marks",
        "leaves",
    ):
        protect(table, "SELECT, INSERT, UPDATE, DELETE")
    # History is only added to.
    protect("mark_changes", "SELECT, INSERT")
    protect("absence_contacts", "SELECT, INSERT")
