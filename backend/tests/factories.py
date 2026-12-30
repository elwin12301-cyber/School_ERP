"""Builds customers, schools, campuses, users and signed-in browsers."""

import secrets
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid7

import pyotp
from fastapi.testclient import TestClient
from sqlalchemy import text, update

from erp.core import clock, jobs
from erp.core.tenancy import set_organization, tenant_transaction
from erp.modules.access import public as access
from erp.modules.access.models import Role, RolePermission
from erp.modules.identity import accounts, cleanup, mail, mfa, passwords, sessions
from erp.modules.identity.models import Session, TotpCredential, User
from erp.modules.organizations import public as organizations
from erp.modules.organizations.models import Campus, School

PASSWORD = "Correct-Horse-7-Battery"
NEW_PASSWORD = "Different-Horse-8-Battery"
_hash = passwords.hasher.hash(PASSWORD)
HANDLERS = (cleanup, mail)  # imported so that their jobs are registered


@dataclass
class Message:
    to: str
    template: str
    slug: str
    values: dict[str, str]

    @property
    def token(self) -> str:
        return self.values["link"].split("token=")[1]


class Mailbox(list[Message]):
    def last(self, template: str, to: str | None = None) -> Message:
        return [m for m in self if m.template == template and to in (None, m.to)][-1]

    def count(self, template: str) -> int:  # type: ignore[override]
        return sum(m.template == template for m in self)


class Browser(TestClient):
    """A browser at one organization's address."""

    def __init__(self, app: Any, slug: str) -> None:
        self.host = f"{slug}.erp.test"
        super().__init__(
            app,
            base_url=f"http://{self.host}/api/v1",
            headers={"Origin": f"http://{self.host}", "User-Agent": "Firefox Windows"},
            follow_redirects=False,
        )


@dataclass
class Person:
    id: UUID
    username: str
    email: str | None
    browser: Browser
    token: str


@dataclass
class Place:
    id: UUID
    campuses: list[UUID]


@dataclass
class Org:
    world: World
    id: UUID
    slug: str
    schools: list[Place]
    people: list[Person] = field(default_factory=list)

    def browser(self) -> Browser:
        return self.world.browser(self.slug)

    def role(self, key: str) -> UUID:
        with tenant_transaction(self.id) as db:
            return access.role_by_key(db, key).id

    def custom_role(self, *codes: str) -> UUID:
        with tenant_transaction(self.id) as db:
            role = Role(
                id=uuid7(), organization_id=self.id, name=secrets.token_hex(6), description=""
            )
            db.add(role)
            db.flush()
            for code in codes:
                db.add(
                    RolePermission(organization_id=self.id, role_id=role.id, permission_code=code)
                )
            return role.id

    def person(
        self,
        role: str | UUID | None = None,
        school: int | None = None,
        campus: int | None = None,
        *,
        email: bool | str = True,
        mfa_on: bool | None = None,
        status: str = "active",
        password: bool = True,
        name: str = "Asha Example",
    ) -> Person:
        """An existing user who is already signed in. Administrators have MFA unless told not to."""
        username = f"user{secrets.token_hex(5)}"
        address = email if isinstance(email, str) else f"{username}@example.com" if email else None
        with tenant_transaction(self.id) as db:
            user = accounts.create(db, name, username, address)
            user.status = status
            user.email_verified_at = clock.now() if address else None
            if password:
                passwords.save(db, user, PASSWORD)
                passwords.get(db, user.id).hash = _hash
            if role:
                role_id = access.role_by_key(db, role).id if isinstance(role, str) else role
                info = access.roles(db, [role_id])[role_id]
                access.assign(db, user.id, info, self.scope(school, campus), None)
            grants = access.load_grants(db, user.id)
            if mfa_on or (mfa_on is None and grants.administrative):
                self._enable_mfa(db, user)
            token = sessions.create(
                db,
                user.id,
                organizations.current(db),
                stage="full",
                method="password",
                ip="testclient",
                user_agent="Firefox Windows",
            )
        browser = self.browser()
        browser.cookies.set("session", token)
        person = Person(user.id, username, address, browser, token)
        self.people.append(person)
        return person

    def _enable_mfa(self, db: Any, user: User) -> None:
        db.add(
            TotpCredential(
                organization_id=self.id,
                user_id=user.id,
                encrypted_secret=mfa.cipher().encrypt(b"JBSWY3DPEHPK3PXP"),
                confirmed_at=clock.now(),
            )
        )
        db.flush()

    def scope(self, school: int | None, campus: int | None) -> access.Scope:
        if school is None:
            return access.ORGANIZATION
        place = self.schools[school]
        if campus is None:
            return access.school(place.id)
        return access.campus(place.id, place.campuses[campus])

    def scope_json(
        self, role: UUID, school: int | None = None, campus: int | None = None
    ) -> dict[str, Any]:
        scope = self.scope(school, campus)
        body = {"role_id": str(role), "scope_type": scope.type}
        if scope.school_id:
            body["school_id"] = str(scope.school_id)
        if scope.campus_id:
            body["campus_id"] = str(scope.campus_id)
        return body

    def events(self, action: str | None = None) -> list[Any]:
        with tenant_transaction(self.id) as db:
            rows = db.execute(text("SELECT * FROM audit_events ORDER BY occurred_at, id")).all()
        return [r for r in rows if action in (None, r.action)]

    def stale(self, person: Person) -> None:
        """Make the last identity confirmation too old to count."""
        with tenant_transaction(self.id) as db:
            db.execute(
                update(Session).where(Session.user_id == person.id).values(reauthenticated_at=None)
            )


def code(secret: str = "JBSWY3DPEHPK3PXP", steps: int = 0) -> str:
    return pyotp.TOTP(secret).at(int(clock.now().timestamp()) + 30 * steps)


class World:
    def __init__(self, app: Any, mailbox: Mailbox) -> None:
        self.app = app
        self.mailbox = mailbox
        self.browsers: list[Browser] = []

    def browser(self, slug: str) -> Browser:
        browser = Browser(self.app, slug)
        self.browsers.append(browser)
        return browser

    def close(self) -> None:
        for browser in self.browsers:
            browser.close()

    def slug(self) -> str:
        return f"t{secrets.token_hex(6)}"

    def org(self, schools: int = 2, campuses: int = 2) -> Org:
        """Created directly, using the platform's own database role."""
        slug, organization_id = self.slug(), uuid7()
        with tenant_transaction(organization_id, "platform") as db:
            organizations.create_customer(
                db, organization_id, slug, f"Trust {slug}", "en", "Asia/Kolkata"
            )
            access.create_standard_roles(db)
            places = []
            for s in range(schools):
                school = School(id=uuid7(), organization_id=organization_id, name=f"School {s}")
                db.add(school)
                db.flush()
                ids = []
                for c in range(campuses):
                    campus = Campus(
                        id=uuid7(),
                        organization_id=organization_id,
                        school_id=school.id,
                        name=f"Campus {c}",
                    )
                    db.add(campus)
                    ids.append(campus.id)
                places.append(Place(school.id, ids))
        return Org(self, organization_id, slug, places)

    def platform(self) -> Org:
        return Org(self, organizations.PLATFORM_ID, organizations.PLATFORM_SLUG, [])

    def platform_admin(self) -> Person:
        return self.platform().person("platform_administrator")

    def work(self) -> int:
        """Run waiting background jobs, as the worker would."""
        done = 0
        while jobs.run_next():
            done += 1
        return done


def onboarding(slug: str, **changes: Any) -> dict[str, Any]:
    body = {
        "name": "Example Trust",
        "slug": slug,
        "school_name": "Example School",
        "campus_name": "Main Campus",
        "administrator": {
            "full_name": "First Admin",
            "username": "first.admin",
            "email": f"admin@{slug}.example.com",
        },
    }
    return {**body, **changes}


__all__ = ["NEW_PASSWORD", "PASSWORD", "World", "code", "onboarding", "set_organization"]
