"""Organizations, users, sessions, roles, audit and jobs."""

from alembic import op
from helpers import protect, run

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

PLATFORM_ID = "00000000-0000-7000-8000-000000000001"


def upgrade() -> None:
    run("""
CREATE TABLE organizations (
  id uuid CONSTRAINT pk_organizations PRIMARY KEY,
  kind text NOT NULL CONSTRAINT ck_organizations_kind CHECK (kind IN ('customer','platform')),
  slug text NOT NULL CONSTRAINT uq_organizations_slug UNIQUE,
  name text NOT NULL,
  status text NOT NULL CONSTRAINT ck_organizations_status CHECK (status IN ('active','suspended')),
  status_reason text,
  logo_file_key text,
  default_language text NOT NULL,
  time_zone text NOT NULL,
  google_enabled boolean NOT NULL,
  google_domains text[] NOT NULL,
  idle_minutes integer NOT NULL,
  max_session_minutes integer NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_organizations_platform_active CHECK (status = 'active' OR kind = 'customer'),
  CONSTRAINT ck_organizations_reason CHECK (status = 'active' OR status_reason IS NOT NULL),
  CONSTRAINT ck_organizations_idle CHECK (idle_minutes BETWEEN 5 AND 60),
  CONSTRAINT ck_organizations_max_session CHECK (max_session_minutes BETWEEN 30 AND 720)
);
CREATE UNIQUE INDEX uq_organizations_one_platform ON organizations (kind) WHERE kind = 'platform';
CREATE TABLE schools (
  id uuid CONSTRAINT pk_schools PRIMARY KEY,
  organization_id uuid NOT NULL
    CONSTRAINT fk_schools_organization_id REFERENCES organizations (id),
  name text NOT NULL,
  status text NOT NULL
    CONSTRAINT ck_schools_status CHECK (status IN ('active','suspended','inactive')),
  status_reason text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_schools_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_schools_organization_id_name UNIQUE (organization_id, name)
);
CREATE TABLE campuses (
  id uuid CONSTRAINT pk_campuses PRIMARY KEY,
  organization_id uuid NOT NULL,
  school_id uuid NOT NULL,
  name text NOT NULL,
  location text,
  status text NOT NULL CONSTRAINT ck_campuses_status CHECK (status IN ('active','inactive')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_campuses_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_campuses_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_campuses_organization_id_school_id_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_campuses_organization_id_school_id
    FOREIGN KEY (organization_id, school_id) REFERENCES schools (organization_id, id)
);
CREATE TABLE users (
  id uuid CONSTRAINT pk_users PRIMARY KEY,
  organization_id uuid NOT NULL CONSTRAINT fk_users_organization_id REFERENCES organizations (id),
  full_name text NOT NULL,
  username text NOT NULL CONSTRAINT ck_users_username CHECK (position('@' in username) = 0),
  email text,
  email_verified_at timestamptz,
  status text NOT NULL
    CONSTRAINT ck_users_status CHECK (status IN ('invited','active','inactive')),
  language text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_users_organization_id_id UNIQUE (organization_id, id)
);
CREATE UNIQUE INDEX uq_users_username ON users (organization_id, lower(username));
CREATE UNIQUE INDEX uq_users_email ON users (organization_id, lower(email));
CREATE TABLE sessions (
  id uuid CONSTRAINT pk_sessions PRIMARY KEY,
  organization_id uuid NOT NULL,
  user_id uuid NOT NULL,
  token_hash bytea NOT NULL CONSTRAINT uq_sessions_token_hash UNIQUE,
  stage text NOT NULL
    CONSTRAINT ck_sessions_stage CHECK (stage IN ('mfa_required','setup_required','full')),
  method text NOT NULL,
  created_at timestamptz NOT NULL,
  last_seen_at timestamptz NOT NULL,
  reauthenticated_at timestamptz,
  expires_at timestamptz NOT NULL,
  ended_at timestamptz,
  end_reason text,
  ip_address text NOT NULL,
  device_label text NOT NULL,
  CONSTRAINT fk_sessions_organization_id_user_id
    FOREIGN KEY (organization_id, user_id) REFERENCES users (organization_id, id)
);
CREATE INDEX ix_sessions_user ON sessions (organization_id, user_id);
CREATE TABLE permissions (
  code text CONSTRAINT pk_permissions PRIMARY KEY,
  description text NOT NULL,
  is_admin boolean NOT NULL,
  highest_scope text NOT NULL,
  organization_only boolean NOT NULL
);
CREATE TABLE roles (
  id uuid CONSTRAINT pk_roles PRIMARY KEY,
  organization_id uuid NOT NULL CONSTRAINT fk_roles_organization_id REFERENCES organizations (id),
  name text NOT NULL,
  description text NOT NULL,
  standard_key text,
  status text NOT NULL CONSTRAINT ck_roles_status CHECK (status IN ('active','inactive')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_roles_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_roles_organization_id_name UNIQUE (organization_id, name),
  CONSTRAINT uq_roles_organization_id_standard_key UNIQUE (organization_id, standard_key)
);
CREATE TABLE role_permissions (
  organization_id uuid NOT NULL,
  role_id uuid NOT NULL,
  permission_code text NOT NULL
    CONSTRAINT fk_role_permissions_permission_code REFERENCES permissions (code),
  CONSTRAINT pk_role_permissions PRIMARY KEY (organization_id, role_id, permission_code),
  CONSTRAINT fk_role_permissions_organization_id_role_id
    FOREIGN KEY (organization_id, role_id) REFERENCES roles (organization_id, id)
);
CREATE TABLE role_assignments (
  id uuid CONSTRAINT pk_role_assignments PRIMARY KEY,
  organization_id uuid NOT NULL,
  user_id uuid NOT NULL,
  role_id uuid NOT NULL,
  scope_type text NOT NULL,
  school_id uuid,
  campus_id uuid,
  assigned_by uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_role_assignments_scope CHECK (
    (scope_type = 'organization' AND school_id IS NULL AND campus_id IS NULL)
    OR (scope_type = 'school' AND school_id IS NOT NULL AND campus_id IS NULL)
    OR (scope_type = 'campus' AND school_id IS NOT NULL AND campus_id IS NOT NULL)),
  CONSTRAINT uq_role_assignments_grant
    UNIQUE NULLS NOT DISTINCT (organization_id, user_id, role_id, school_id, campus_id),
  CONSTRAINT fk_role_assignments_organization_id_user_id
    FOREIGN KEY (organization_id, user_id) REFERENCES users (organization_id, id),
  CONSTRAINT fk_role_assignments_organization_id_role_id
    FOREIGN KEY (organization_id, role_id) REFERENCES roles (organization_id, id),
  CONSTRAINT fk_role_assignments_organization_id_school_id
    FOREIGN KEY (organization_id, school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT fk_role_assignments_organization_id_school_id_campus_id
    FOREIGN KEY (organization_id, school_id, campus_id)
    REFERENCES campuses (organization_id, school_id, id)
);
CREATE INDEX ix_role_assignments_user ON role_assignments (organization_id, user_id);
CREATE TABLE audit_events (
  id uuid CONSTRAINT pk_audit_events PRIMARY KEY,
  organization_id uuid NOT NULL
    CONSTRAINT fk_audit_events_organization_id REFERENCES organizations (id),
  occurred_at timestamptz NOT NULL,
  actor_type text NOT NULL CONSTRAINT ck_audit_events_actor_type
    CHECK (actor_type IN ('user','platform','system','anonymous')),
  actor_user_id uuid,
  actor_label text NOT NULL,
  action text NOT NULL,
  target_type text,
  target_id uuid,
  school_id uuid,
  campus_id uuid,
  result text NOT NULL
    CONSTRAINT ck_audit_events_result CHECK (result IN ('success','denied','failed')),
  old_values jsonb,
  new_values jsonb,
  ip_address text,
  request_id text
);
CREATE INDEX ix_audit_events_time ON audit_events (organization_id, occurred_at, id);
CREATE INDEX ix_audit_events_actor ON audit_events (organization_id, actor_user_id, occurred_at);
CREATE INDEX ix_audit_events_action ON audit_events (organization_id, action, occurred_at);
CREATE INDEX ix_audit_events_target ON audit_events (organization_id, target_id, occurred_at);
CREATE TABLE jobs (
  id uuid CONSTRAINT pk_jobs PRIMARY KEY,
  organization_id uuid NOT NULL CONSTRAINT fk_jobs_organization_id REFERENCES organizations (id),
  kind text NOT NULL,
  payload jsonb NOT NULL,
  status text NOT NULL
    CONSTRAINT ck_jobs_status CHECK (status IN ('queued','running','done','failed')),
  attempts integer NOT NULL,
  run_after timestamptz NOT NULL DEFAULT now(),
  locked_at timestamptz,
  last_error text,
  idempotency_key text,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_jobs_organization_id_idempotency_key UNIQUE (organization_id, idempotency_key)
);
CREATE INDEX ix_jobs_ready ON jobs (run_after) WHERE status IN ('queued','running')
""")

    # The application may change settings but has no privilege on status, slug or kind.
    protect("organizations", "SELECT", "SELECT, INSERT, UPDATE", column="id")
    run("""
GRANT UPDATE (name, logo_file_key, default_language, time_zone, google_enabled, google_domains,
  idle_minutes, max_session_minutes, updated_at) ON organizations TO erp_app;
CREATE POLICY platform ON organizations TO erp_platform USING (true) WITH CHECK (true)
""")
    # The grant above also permits SELECT ... FOR UPDATE, used to guard the last administrator.
    protect("schools", "SELECT, INSERT, UPDATE", "SELECT, INSERT, UPDATE")
    protect("campuses", "SELECT, INSERT, UPDATE", "SELECT, INSERT")
    protect("users", "SELECT, INSERT, UPDATE", "SELECT, INSERT")
    protect(
        "sessions",
        "SELECT, INSERT, UPDATE, DELETE",
        "SELECT (id, organization_id, user_id, ended_at), UPDATE (ended_at, end_reason)",
    )
    protect("roles", "SELECT, INSERT, UPDATE", "SELECT, INSERT")
    protect("role_permissions", "SELECT, INSERT, DELETE", "SELECT, INSERT")
    protect("role_assignments", "SELECT, INSERT, DELETE", "SELECT, INSERT")
    protect("audit_events", "SELECT, INSERT", "SELECT, INSERT")
    protect("jobs", "SELECT, INSERT, UPDATE, DELETE", "SELECT, INSERT")
    op.execute("GRANT SELECT ON permissions TO erp_app, erp_platform")

    op.execute("""
CREATE FUNCTION refuse_audit_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'audit events cannot be changed';
END $$""")
    op.execute("""
CREATE TRIGGER audit_events_permanent BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_events
FOR EACH STATEMENT EXECUTE FUNCTION refuse_audit_change()""")
    op.execute("""
CREATE FUNCTION guard_school_suspension() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF current_user = 'erp_app' AND OLD.status IS DISTINCT FROM NEW.status
     AND 'suspended' IN (OLD.status, NEW.status) THEN
    RAISE EXCEPTION 'only the platform can suspend or reactivate a school';
  END IF;
  RETURN NEW;
END $$""")
    op.execute("""
CREATE TRIGGER schools_suspension BEFORE UPDATE ON schools
FOR EACH ROW EXECUTE FUNCTION guard_school_suspension()""")

    # Three lookups are needed before the organization is known. They run as erp_owner, which these
    # policies let read (or, for jobs, claim) rows. They return identifiers and status only.
    run("""
CREATE POLICY lookup ON organizations FOR SELECT TO erp_owner USING (true);
CREATE POLICY lookup ON sessions FOR SELECT TO erp_owner USING (true);
CREATE POLICY lookup ON jobs TO erp_owner USING (true) WITH CHECK (true)
""")
    op.execute("""
CREATE FUNCTION organization_by_slug(wanted text) RETURNS TABLE (organization_id uuid, status text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
  SELECT id, status FROM public.organizations WHERE slug = wanted
$$""")
    op.execute("""
CREATE FUNCTION organization_by_session(wanted bytea) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
  SELECT organization_id FROM public.sessions WHERE token_hash = wanted
$$""")
    op.execute("""
CREATE FUNCTION claim_next_job(OUT job_id uuid, OUT job_organization uuid)
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
  UPDATE public.jobs SET status = 'running', attempts = attempts + 1, locked_at = now()
  WHERE id = (
    SELECT id FROM public.jobs
    WHERE (status = 'queued' AND run_after <= now())
       OR (status = 'running' AND locked_at < now() - interval '5 minutes')
    ORDER BY run_after FOR UPDATE SKIP LOCKED LIMIT 1)
  RETURNING id, organization_id
$$""")
    run("""
REVOKE ALL ON FUNCTION
  organization_by_slug(text), organization_by_session(bytea), claim_next_job() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION
  organization_by_slug(text), organization_by_session(bytea), claim_next_job() TO erp_app
""")

    op.execute(f"SELECT set_config('app.organization_id', '{PLATFORM_ID}', true)")
    op.execute(f"""
INSERT INTO organizations (id, kind, slug, name, status, default_language, time_zone,
  google_enabled, google_domains, idle_minutes, max_session_minutes)
VALUES ('{PLATFORM_ID}', 'platform', 'admin', 'Platform administration', 'active', 'en',
  'Asia/Kolkata', false, '{{}}', 60, 720)""")
