"""Guardian accounts, access to children, leave requests and release of results (feature 007).

An account is for staff or for a guardian, and never changes from one to the other. A role refers to
the kind of the account as well, so a guardian can never receive one.
"""

from alembic import op
from helpers import protect, run

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None

CHANGES = """
ALTER TABLE users ADD COLUMN kind TEXT DEFAULT 'staff' NOT NULL;
ALTER TABLE users ADD CONSTRAINT ck_users_kind CHECK (kind IN ('staff','guardian'));
ALTER TABLE users ADD CONSTRAINT uq_users_organization_id_id_kind
  UNIQUE (organization_id, id, kind);
ALTER TABLE role_assignments ADD COLUMN user_kind TEXT DEFAULT 'staff' NOT NULL;
ALTER TABLE role_assignments ADD CONSTRAINT ck_role_assignments_user_kind
  CHECK (user_kind = 'staff');
ALTER TABLE role_assignments DROP CONSTRAINT fk_role_assignments_organization_id_user_id;
ALTER TABLE role_assignments ADD CONSTRAINT fk_role_assignments_user
  FOREIGN KEY (organization_id, user_id, user_kind) REFERENCES users (organization_id, id, kind);
ALTER TABLE user_tokens ADD COLUMN wrong_tries INTEGER DEFAULT '0' NOT NULL;
ALTER TABLE user_tokens DROP CONSTRAINT ck_user_tokens_purpose;
ALTER TABLE user_tokens ADD CONSTRAINT ck_user_tokens_purpose CHECK (purpose IN
  ('invitation','password_reset','email_verification','guardian_letter'));
ALTER TABLE leaves ADD CONSTRAINT uq_leaves_organization_id_id UNIQUE (organization_id, id)
"""

# Used again by migration 0020.
REFUSE_CHANGE = """
CREATE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'this value never changes' USING ERRCODE = 'check_violation';
END $$
"""

TABLES = """
CREATE TABLE portal_access (
  guardian_id UUID NOT NULL,
  student_id UUID NOT NULL,
  user_id UUID NOT NULL,
  user_kind TEXT DEFAULT 'guardian' NOT NULL,
  fees BOOLEAN NOT NULL,
  status TEXT NOT NULL,
  given_by UUID NOT NULL,
  given_at TIMESTAMP WITH TIME ZONE NOT NULL,
  ended_at TIMESTAMP WITH TIME ZONE,
  version INTEGER DEFAULT '1' NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_portal_access PRIMARY KEY (id),
  CONSTRAINT uq_portal_access UNIQUE (organization_id, guardian_id, student_id),
  CONSTRAINT fk_portal_access_organization_id_student_id FOREIGN KEY(organization_id, student_id)
    REFERENCES students (organization_id, id) ON DELETE CASCADE,
  CONSTRAINT fk_portal_access_organization_id_guardian_id FOREIGN KEY(organization_id,
    guardian_id) REFERENCES guardians (organization_id, id) ON DELETE CASCADE,
  CONSTRAINT fk_portal_access_user FOREIGN KEY(organization_id, user_id, user_kind) REFERENCES
    users (organization_id, id, kind),
  CONSTRAINT fk_portal_access_organization_id_given_by FOREIGN KEY(organization_id, given_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_portal_access_user_kind CHECK (user_kind = 'guardian'),
  CONSTRAINT ck_portal_access_status CHECK (status IN ('active','withdrawn')),
  CONSTRAINT ck_portal_access_ended CHECK ((status = 'withdrawn') = (ended_at IS NOT NULL)),
  CONSTRAINT ex_portal_access_account EXCLUDE USING gist (organization_id WITH =, guardian_id WITH
    =, user_id WITH <>),
  CONSTRAINT ex_portal_access_guardian EXCLUDE USING gist (organization_id WITH =, user_id WITH =,
    guardian_id WITH <>)
);
CREATE INDEX ix_portal_access_student ON portal_access (organization_id, student_id);
CREATE INDEX ix_portal_access_user ON portal_access (organization_id, user_id);
CREATE TABLE portal_notices (
  school_id UUID NOT NULL,
  number INTEGER NOT NULL,
  text TEXT NOT NULL,
  written_by UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_portal_notices PRIMARY KEY (id),
  CONSTRAINT uq_portal_notices_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_portal_notices_number UNIQUE (organization_id, school_id, number),
  CONSTRAINT fk_portal_notices_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_portal_notices_organization_id_written_by FOREIGN KEY(organization_id, written_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_portal_notices_number CHECK (number >= 1)
);
CREATE TABLE portal_notice_readings (
  notice_id UUID NOT NULL,
  user_id UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_portal_notice_readings PRIMARY KEY (notice_id, user_id),
  CONSTRAINT fk_portal_notice_readings_organization_id_notice_id FOREIGN KEY(organization_id,
    notice_id) REFERENCES portal_notices (organization_id, id),
  CONSTRAINT fk_portal_notice_readings_organization_id_user_id FOREIGN KEY(organization_id,
    user_id) REFERENCES users (organization_id, id)
);
CREATE TABLE leave_requests (
  student_id UUID NOT NULL,
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  first_day DATE NOT NULL,
  last_day DATE NOT NULL,
  kind TEXT NOT NULL,
  note TEXT,
  status TEXT NOT NULL,
  asked_by UUID NOT NULL,
  decided_by UUID,
  decided_at TIMESTAMP WITH TIME ZONE,
  answer TEXT,
  leave_id UUID,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_leave_requests PRIMARY KEY (id),
  CONSTRAINT fk_leave_requests_organization_id_student_id FOREIGN KEY(organization_id, student_id)
    REFERENCES students (organization_id, id),
  CONSTRAINT fk_leave_requests_campus FOREIGN KEY(organization_id, school_id, campus_id)
    REFERENCES campuses (organization_id, school_id, id),
  CONSTRAINT fk_leave_requests_organization_id_asked_by FOREIGN KEY(organization_id, asked_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT fk_leave_requests_organization_id_decided_by FOREIGN KEY(organization_id, decided_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT fk_leave_requests_organization_id_leave_id FOREIGN KEY(organization_id, leave_id)
    REFERENCES leaves (organization_id, id),
  CONSTRAINT ck_leave_requests_dates CHECK (last_day >= first_day AND last_day - first_day < 366),
  CONSTRAINT ck_leave_requests_kind CHECK (kind IN
    ('illness','family','travel','religious','other')),
  CONSTRAINT ck_leave_requests_status CHECK (status IN
    ('waiting','accepted','refused','withdrawn')),
  CONSTRAINT ck_leave_requests_decided CHECK ((status IN ('accepted','refused')) = (decided_by IS
    NOT NULL)),
  CONSTRAINT ck_leave_requests_leave CHECK ((status = 'accepted') = (leave_id IS NOT NULL)),
  CONSTRAINT ck_leave_requests_answer CHECK (status <> 'refused' OR answer IS NOT NULL)
);
CREATE INDEX ix_leave_requests_campus ON leave_requests (organization_id, campus_id, status);
CREATE INDEX ix_leave_requests_student ON leave_requests (organization_id, student_id);
CREATE TABLE result_releases (
  publication_id UUID NOT NULL,
  release_at TIMESTAMP WITH TIME ZONE,
  set_by UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_result_releases PRIMARY KEY (publication_id),
  CONSTRAINT fk_result_releases_organization_id_publication_id FOREIGN KEY(organization_id,
    publication_id) REFERENCES publications (organization_id, id),
  CONSTRAINT fk_result_releases_organization_id_set_by FOREIGN KEY(organization_id, set_by)
    REFERENCES users (organization_id, id)
);
"""


def upgrade() -> None:
    run(CHANGES)
    op.execute(REFUSE_CHANGE)
    op.execute(
        "CREATE TRIGGER users_kind BEFORE UPDATE ON users FOR EACH ROW"
        " WHEN (OLD.kind IS DISTINCT FROM NEW.kind) EXECUTE FUNCTION refuse_change()"
    )
    run(TABLES)
    protect("portal_access", "SELECT, INSERT, UPDATE")
    protect("portal_notices", "SELECT, INSERT")
    protect("portal_notice_readings", "SELECT, INSERT")
    protect("leave_requests", "SELECT, INSERT, UPDATE")
    protect("result_releases", "SELECT, INSERT, UPDATE")
