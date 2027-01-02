"""Communication tables (data-model.md). A sent circular and a message cannot change."""

from alembic import op
from helpers import protect, run

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None

TABLES = """
CREATE TABLE comm_settings (
  school_id UUID NOT NULL,
  enabled BOOLEAN DEFAULT 'false' NOT NULL,
  email_on BOOLEAN DEFAULT 'true' NOT NULL,
  quiet_from TEXT,
  quiet_to TEXT,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_comm_settings PRIMARY KEY (school_id),
  CONSTRAINT fk_comm_settings_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id)
);
CREATE TABLE comm_accounts (
  school_id UUID NOT NULL,
  way TEXT NOT NULL,
  provider TEXT NOT NULL,
  key_id TEXT NOT NULL,
  secret BYTEA NOT NULL,
  monthly_limit INTEGER NOT NULL,
  tested_at TIMESTAMP WITH TIME ZONE,
  "on" BOOLEAN DEFAULT 'false' NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_comm_accounts PRIMARY KEY (school_id, way),
  CONSTRAINT fk_comm_accounts_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_comm_accounts_way CHECK (way IN ('sms','whatsapp')),
  CONSTRAINT ck_comm_accounts_limit CHECK (monthly_limit >= 0)
);
CREATE TABLE comm_rules (
  school_id UUID NOT NULL,
  event TEXT NOT NULL,
  "on" BOOLEAN NOT NULL,
  send_at TEXT,
  text TEXT,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_comm_rules PRIMARY KEY (school_id, event),
  CONSTRAINT fk_comm_rules_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id)
);
CREATE TABLE circulars (
  school_id UUID NOT NULL,
  campus_id UUID,
  kind TEXT NOT NULL,
  event TEXT,
  event_key TEXT,
  audience JSONB NOT NULL,
  answer_wanted BOOLEAN DEFAULT 'false' NOT NULL,
  file_key TEXT,
  media_type TEXT,
  send_at TIMESTAMP WITH TIME ZONE,
  status TEXT DEFAULT 'draft' NOT NULL,
  written_by UUID,
  approved_by UUID,
  sent_at TIMESTAMP WITH TIME ZONE,
  withdrawn_by UUID,
  reason TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_circulars PRIMARY KEY (id),
  CONSTRAINT uq_circulars_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_circulars_event UNIQUE (organization_id, event_key),
  CONSTRAINT fk_circulars_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_circulars_kind CHECK (kind IN ('circular','alert','automatic')),
  CONSTRAINT ck_circulars_status CHECK (status IN ('draft','waiting','sending','sent','withdrawn')),
  CONSTRAINT ck_circulars_second_person CHECK (approved_by <> written_by)
);
CREATE INDEX ix_circulars_school ON circulars (organization_id, school_id, id);
CREATE TABLE circular_texts (
  circular_id UUID NOT NULL,
  language TEXT NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_circular_texts PRIMARY KEY (circular_id, language),
  CONSTRAINT fk_circular_texts_organization_id_circular_id FOREIGN KEY(organization_id,
    circular_id) REFERENCES circulars (organization_id, id)
);
CREATE TABLE comm_recipients (
  portal BOOLEAN DEFAULT 'false' NOT NULL,
  circular_id UUID NOT NULL,
  guardian_id UUID,
  user_id UUID,
  application_id UUID,
  student_ids JSONB DEFAULT '[]'::jsonb NOT NULL,
  seen_at TIMESTAMP WITH TIME ZONE,
  answer BOOLEAN,
  answered_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_comm_recipients PRIMARY KEY (id),
  CONSTRAINT uq_comm_recipients_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_comm_recipients_guardian UNIQUE (circular_id, guardian_id),
  CONSTRAINT uq_comm_recipients_user UNIQUE (circular_id, user_id),
  CONSTRAINT uq_comm_recipients_applicant UNIQUE (circular_id, application_id),
  CONSTRAINT fk_comm_recipients_organization_id_circular_id FOREIGN KEY(organization_id,
    circular_id) REFERENCES circulars (organization_id, id),
  CONSTRAINT ck_comm_recipients_one_person CHECK (num_nonnulls(guardian_id, user_id,
    application_id) = 1)
);
CREATE INDEX ix_comm_recipients_guardian ON comm_recipients (organization_id, guardian_id);
CREATE INDEX ix_comm_recipients_user ON comm_recipients (organization_id, user_id);
CREATE TABLE comm_deliveries (
  recipient_id UUID NOT NULL,
  way TEXT NOT NULL,
  status TEXT DEFAULT 'waiting' NOT NULL,
  reason TEXT,
  tries INTEGER DEFAULT '0' NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_comm_deliveries PRIMARY KEY (id),
  CONSTRAINT uq_comm_deliveries UNIQUE (recipient_id, way),
  CONSTRAINT fk_comm_deliveries_organization_id_recipient_id FOREIGN KEY(organization_id,
    recipient_id) REFERENCES comm_recipients (organization_id, id),
  CONSTRAINT ck_comm_deliveries_way CHECK (way IN ('email','sms','whatsapp')),
  CONSTRAINT ck_comm_deliveries_status CHECK (status IN
    ('waiting','sending','sent','delivered','failed','unknown','not_possible'))
);
CREATE TABLE comm_preferences (
  guardian_id UUID,
  user_id UUID,
  way TEXT NOT NULL,
  allowed BOOLEAN NOT NULL,
  agreed_at TIMESTAMP WITH TIME ZONE NOT NULL,
  set_by UUID NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_comm_preferences PRIMARY KEY (id),
  CONSTRAINT uq_comm_pref_guardian UNIQUE (organization_id, guardian_id, way),
  CONSTRAINT uq_comm_pref_user UNIQUE (organization_id, user_id, way),
  CONSTRAINT ck_comm_preferences_one_person CHECK (num_nonnulls(guardian_id, user_id) = 1),
  CONSTRAINT ck_comm_preferences_way CHECK (way IN ('email','sms','whatsapp'))
);
CREATE TABLE comm_threads (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  student_id UUID NOT NULL,
  guardian_id UUID NOT NULL,
  guardian_user_id UUID NOT NULL,
  teacher_id UUID NOT NULL,
  last_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  mailed_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_comm_threads PRIMARY KEY (id),
  CONSTRAINT uq_comm_threads_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_comm_threads UNIQUE (student_id, guardian_id, teacher_id),
  CONSTRAINT fk_comm_threads_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_comm_threads_organization_id_student_id FOREIGN KEY(organization_id, student_id)
    REFERENCES students (organization_id, id),
  CONSTRAINT fk_comm_threads_organization_id_guardian_id FOREIGN KEY(organization_id,
    guardian_id) REFERENCES guardians (organization_id, id),
  CONSTRAINT fk_comm_threads_organization_id_guardian_user_id FOREIGN KEY(organization_id,
    guardian_user_id) REFERENCES users (organization_id, id),
  CONSTRAINT fk_comm_threads_organization_id_teacher_id FOREIGN KEY(organization_id, teacher_id)
    REFERENCES users (organization_id, id)
);
CREATE TABLE comm_thread_messages (
  thread_id UUID NOT NULL,
  by UUID NOT NULL,
  body TEXT NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  seen_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_comm_thread_messages PRIMARY KEY (id),
  CONSTRAINT fk_comm_thread_messages_organization_id_thread_id FOREIGN KEY(organization_id,
    thread_id) REFERENCES comm_threads (organization_id, id),
  CONSTRAINT fk_comm_thread_messages_organization_id_by FOREIGN KEY(organization_id, by)
    REFERENCES users (organization_id, id)
);
CREATE INDEX ix_comm_thread_messages ON comm_thread_messages (organization_id, thread_id, id);
CREATE TABLE comm_thread_openings (
  thread_id UUID NOT NULL,
  by UUID NOT NULL,
  reason TEXT NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_comm_thread_openings PRIMARY KEY (id),
  CONSTRAINT fk_comm_thread_openings_organization_id_thread_id FOREIGN KEY(organization_id,
    thread_id) REFERENCES comm_threads (organization_id, id),
  CONSTRAINT fk_comm_thread_openings_organization_id_by FOREIGN KEY(organization_id, by)
    REFERENCES users (organization_id, id)
);
"""

# The words and the audience of a circular are fixed once it starts to go out (FR-004).
LOCKS = """
CREATE FUNCTION comm_circular_locked() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.status NOT IN ('draft','waiting') AND (
    NEW.audience IS DISTINCT FROM OLD.audience OR NEW.kind <> OLD.kind
    OR NEW.file_key IS DISTINCT FROM OLD.file_key OR NEW.answer_wanted <> OLD.answer_wanted
    OR NEW.status IN ('draft','waiting')
  ) THEN
    RAISE EXCEPTION 'a sent circular cannot change' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$
"""
TEXT_LOCK = """
CREATE FUNCTION comm_text_locked() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  found text;
BEGIN
  SELECT status INTO found FROM circulars
    WHERE id = coalesce(NEW.circular_id, OLD.circular_id);
  IF found NOT IN ('draft','waiting') THEN
    RAISE EXCEPTION 'a sent circular cannot change' USING ERRCODE = 'check_violation';
  END IF;
  RETURN coalesce(NEW, OLD);
END $$
"""


def upgrade() -> None:
    run(TABLES)
    op.execute(LOCKS)
    op.execute(TEXT_LOCK)
    op.execute(
        "CREATE TRIGGER comm_circular_locked BEFORE UPDATE ON circulars"
        " FOR EACH ROW EXECUTE FUNCTION comm_circular_locked()"
    )
    op.execute(
        "CREATE TRIGGER comm_text_locked BEFORE INSERT OR UPDATE OR DELETE ON circular_texts"
        " FOR EACH ROW EXECUTE FUNCTION comm_text_locked()"
    )
    for table in ("comm_settings", "comm_accounts", "comm_rules", "circulars", "comm_recipients",
                  "comm_deliveries", "comm_preferences", "comm_threads"):  # fmt: skip
        protect(table, "SELECT, INSERT, UPDATE")
    protect("circular_texts", "SELECT, INSERT, UPDATE, DELETE")
    protect("comm_thread_messages", "SELECT, INSERT")
    # The one thing that may be set later on a message: that the other side saw it.
    op.execute("GRANT UPDATE (seen_at) ON comm_thread_messages TO erp_app")
    protect("comm_thread_openings", "SELECT, INSERT")
