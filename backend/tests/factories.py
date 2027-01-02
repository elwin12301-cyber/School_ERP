"""Builds customers, schools, campuses, users and signed-in browsers."""

import secrets
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid7
from zoneinfo import ZoneInfo

import pyotp
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update

from erp.core import clock, jobs
from erp.core.tenancy import set_organization, tenant_transaction
from erp.modules.academics import models as a
from erp.modules.access import public as access
from erp.modules.access.models import Role, RolePermission
from erp.modules.admissions import models as am
from erp.modules.attendance import models as at
from erp.modules.communication import models as cm
from erp.modules.exams import models as ex
from erp.modules.fees import models as fe
from erp.modules.hr import models as hm
from erp.modules.identity import accounts, cleanup, mail, mfa, passwords, sessions
from erp.modules.identity.models import Session, TotpCredential, User
from erp.modules.library import models as lm
from erp.modules.organizations import public as organizations
from erp.modules.organizations.models import Campus, School
from erp.modules.payments import models as pa
from erp.modules.portal import models as po
from erp.modules.students import import_jobs
from erp.modules.students import models as st
from erp.modules.transport import models as tm

INDIA = ZoneInfo("Asia/Kolkata")  # the date of the invented schools
PASSWORD = "Correct-Horse-7-Battery"
NEW_PASSWORD = "Different-Horse-8-Battery"
_hash = passwords.hasher.hash(PASSWORD)
HANDLERS = (cleanup, mail, import_jobs)  # imported so that their jobs are registered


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
class Academics:
    school_id: UUID
    campus_id: UUID
    year_id: UUID
    term_id: UUID
    board_id: UUID
    class_id: UUID
    class_name: str
    subject_id: UUID
    class_subject_id: UUID
    combination_id: UUID
    section_id: UUID
    assignment_id: UUID  # the class teacher
    teacher: Person
    first: date
    last: date


@dataclass
class Records:
    """One student with everything that can belong to them."""

    setup: Academics
    ids: dict[str, UUID]

    def __getattr__(self, name: str) -> UUID:
        return self.ids[f"{name}_id"]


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

    def academics(
        self, school: int = 0, campus: int = 0, *, status: str = "current", start: int = 0
    ) -> Academics:
        """A small, complete academic setup, saved without using the API.

        The year surrounds today, so assignments have effect. `start` moves it by whole years.
        """
        place = self.schools[school]
        first = clock.now().date() + timedelta(days=366 * start - 180)
        last = first + timedelta(days=360)
        teacher = self.person("teacher", school, campus, name="Tara Teacher")
        common = {"organization_id": self.id}
        inside = {**common, "school_id": place.id}
        label = secrets.token_hex(3)
        with tenant_transaction(self.id) as db:

            def add(row: Any) -> Any:
                db.add(row)
                db.flush()
                return row.id

            year = a.AcademicYear(
                **inside, name=f"Year {label}", starts_on=first, ends_on=last, status=status
            )
            year_id = add(year)
            term = {"starts_on": first, "ends_on": first + timedelta(days=200)}
            term_id = add(a.Term(**common, year_id=year_id, name="Term 1", **term))
            board_id = add(a.SchoolBoard(**inside, name=f"Board {label}"))
            class_name = f"Class {label}"
            class_id = add(a.SchoolClass(**inside, board_id=board_id, name=class_name, position=1))
            subject_id = add(a.Subject(**inside, name=f"Subject {label}", code=label))
            names = {"class_name": class_name, "board_name": f"Board {label}", "position": 1}
            year_class_id = add(a.YearClass(**inside, year_id=year_id, class_id=class_id, **names))
            taught = {"subject_name": f"Subject {label}", "subject_code": label}
            class_subject_id = add(
                a.ClassSubject(
                    **inside,
                    year_class_id=year_class_id,
                    subject_id=subject_id,
                    requirement="compulsory",
                    **taught,
                )
            )
            within = {**common, "year_class_id": year_class_id}
            combination_id = add(a.Combination(**within, name="Combination"))
            db.add(
                a.CombinationSubject(
                    **within, combination_id=combination_id, class_subject_id=class_subject_id
                )
            )
            section_id = add(
                a.Section(
                    **inside,
                    year_class_id=year_class_id,
                    campus_id=place.campuses[campus],
                    name="A",
                )
            )
            assignment_id = add(
                a.TeacherAssignment(
                    **within, section_id=section_id, user_id=teacher.id, starts_on=first
                )
            )
        return Academics(
            school_id=place.id,
            campus_id=place.campuses[campus],
            year_id=year_id,
            term_id=term_id,
            board_id=board_id,
            class_id=class_id,
            class_name=class_name,
            subject_id=subject_id,
            class_subject_id=class_subject_id,
            combination_id=combination_id,
            section_id=section_id,
            assignment_id=assignment_id,
            teacher=teacher,
            first=first,
            last=last,
        )

    def student(self, setup: Academics, name: str = "Private Child", **extra: Any) -> Records:
        """An invented student in the section of `setup`, saved without using the API."""
        common = {"organization_id": self.id}
        inside = {**common, "school_id": setup.school_id}
        label, by = secrets.token_hex(4), setup.teacher.id
        phone = f"+9198{secrets.randbelow(10**8):08}"
        ids: dict[str, UUID] = {}
        with tenant_transaction(self.id) as db:

            def add(key: str, row: Any) -> UUID:
                db.add(row)
                db.flush()
                if key:
                    ids[f"{key}_id"] = row.id
                return row.id if key else None

            values = {"born_on": date(2015, 6, 21), "gender": "female", "address": "1 Hill Road"}
            named = {"full_name": name, "search_name": name.casefold()}
            student = add("student", st.Student(**common, **named, **{**values, **extra}))
            kin = {"full_name": f"Parent {label}", "search_name": f"parent {label}"}
            guardian = add("guardian", st.Guardian(**common, **kin, phone=phone))
            person = {**common, "student_id": student}
            linked = {"guardian_id": guardian, "relationship": "mother"}
            add("link", st.GuardianLink(**person, **linked, is_main=True, is_emergency=False))
            add("house", st.House(**inside, name=f"House {label}"))
            add("", st.AdmissionNumber(**inside, key=label))
            stay = {"campus_id": setup.campus_id, "number": label, "number_key": label}
            admission = add(
                "admission", st.Admission(**person, **stay, school_id=setup.school_id,
                                          joined_on=setup.first, house_id=ids["house_id"]),
            )  # fmt: skip
            add("", st.RestrictedDetails(**person, contact_note="Private note", pen="PEN123"))
            year_class = db.get_one(a.Section, setup.section_id).year_class_id
            placed = {"section_id": setup.section_id, "year_class_id": year_class}
            dates = {"starts_on": setup.first, "ends_on": setup.last}
            add(
                "enrolment",
                st.Enrolment(**person, **placed, **dates, admission_id=admission,
                             school_id=setup.school_id, year_id=setup.year_id),
            )  # fmt: skip
            document = {"name": "Birth certificate", "file_key": f"{self.id}/document/none.pdf"}
            kind = {"media_type": "application/pdf", "size": 5, "added_by": by}
            add("document", st.StudentDocument(**person, **document, **kind,
                                               admission_id=admission))  # fmt: skip
            add("purpose", st.ConsentPurpose(**inside, name=f"Photos {label}", description="x"))
            loaded = {"campus_id": setup.campus_id, "year_id": setup.year_id, "started_by": by}
            result = {"problems": [], "left_out": [], "shared": []}
            add("import", st.StudentImport(**inside, **loaded, file_name="a.xlsx",
                                           status="ready", result=result))  # fmt: skip
        return Records(setup, ids)

    def attendance(self, child: Records) -> Records:
        """A marked day with an absence, leave and a holiday for an existing student."""
        setup, by = child.setup, child.setup.teacher.id
        common = {"organization_id": self.id}
        inside = {**common, "school_id": setup.school_id, "year_id": setup.year_id}
        with tenant_transaction(self.id) as db:
            section = db.get_one(a.Section, setup.section_id)
            place = {
                "campus_id": setup.campus_id,
                "section_id": section.id,
                "year_class_id": section.year_class_id,
            }
            register = at.Register(
                **inside,
                **place,
                on=setup.first,
                marked_by=by,
                marked_at=clock.now(),
                marked_later=False,
            )
            days = {"first_day": setup.first + timedelta(days=5)}
            days["last_day"] = days["first_day"] + timedelta(days=1)
            leave = at.Leave(
                **common,
                **days,
                student_id=child.student,
                school_id=setup.school_id,
                kind="family",
                asked_by="Private Parent",
                recorded_by=by,
            )
            off = setup.first + timedelta(days=3)
            holiday = at.CalendarDay(
                **inside, kind="holiday", name="Festival", starts_on=off, ends_on=off
            )
            db.add_all([register, leave, holiday])
            db.flush()
            mark = {"register_id": register.id, "student_id": child.student}
            db.add(at.Mark(**common, **mark, status="absent"))
            child.ids |= {"register_id": register.id, "leave_id": leave.id, "day_id": holiday.id}
        return child

    def fees(self, child: Records) -> Records:
        """A fee plan, and an account with a charge, a cheque, its receipt and a request."""
        setup, by = child.setup, child.setup.teacher.id
        common = {"organization_id": self.id}
        inside = {**common, "school_id": setup.school_id}
        year = {**inside, "year_id": setup.year_id}
        person = {**inside, "student_id": child.student}
        label, today = secrets.token_hex(4), clock.now().date()
        with tenant_transaction(self.id) as db:

            def add(row: Any) -> UUID:
                db.add(row)
                db.flush()
                return getattr(row, "id", None)  # type: ignore[return-value]

            head = add(fe.FeeHead(**inside, name=f"Private fee {label}", applies_to="everyone"))
            part = add(fe.FeeInstalment(**year, name="Term 1", due_on=setup.first))
            if db.get(fe.FeePlan, setup.year_id) is None:
                add(fe.FeePlan(**common, year_id=setup.year_id))
            priced = {"fee_head_id": head, "instalment_id": part, "class_id": setup.class_id}
            add(fe.FeeAmount(**year, **priced, amount=123_400))
            kind = add(fe.ConcessionKind(**inside, name=f"Kind {label}"))
            entry = {**person, "campus_id": setup.campus_id, "on": today, "recorded_by": by}
            charge = add(
                fe.FeeEntry(
                    **entry, **priced, year_id=setup.year_id, kind="charge", amount=123_400,
                    due_on=setup.first,
                )
            )  # fmt: skip
            money = {"method": "cheque", "reference": "Private cheque", "received_on": today}
            payment = add(
                fe.FeeEntry(**entry, **money, kind="payment", amount=-50_000, collector_id=by)
            )
            used = {"payment_id": payment, "charge_id": charge, "amount": 50_000}
            add(fe.FeeAllocation(**person, **used, recorded_by=by))
            content = {
                "school_name": "School", "full_name": "Private Child", "admission_number": "1",
                "class_name": None, "section_name": None, "lines": [], "advance": 0,
                "amount": 50_000, "balance_after": 73_400, "collected_by": "X",
            }  # fmt: skip
            position = db.scalar(text("SELECT count(*) + 1 FROM receipts WHERE school_id = :s"),
                                 {"s": setup.school_id})  # fmt: skip
            receipt = add(
                fe.Receipt(
                    **person, payment_id=payment, batch_id=uuid7(), position=position,
                    number=f"{position:06}", content=content, recorded_by=by,
                )
            )  # fmt: skip
            if db.get(fe.FeeSettings, setup.school_id) is None:
                add(fe.FeeSettings(**inside, receipt_prefix="", next_receipt=1000))
            request = add(
                fe.FeeRequest(
                    **person, campus_id=setup.campus_id, kind="reversal", entry_id=payment,
                    details={"worth": 50_000}, reason="Private reason", asked_by=by,
                )
            )  # fmt: skip
        child.ids |= {
            "fee_head_id": head,
            "instalment_id": part,
            "concession_kind_id": kind,
            "charge_id": charge,
            "entry_id": payment,
            "receipt_id": receipt,
            "fee_request_id": request,
        }
        return child

    def exams(self, child: Records) -> Records:
        """A plan, a submitted sheet with a mark, a published card and a waiting correction."""
        setup, by = child.setup, child.setup.teacher.id
        common = {"organization_id": self.id}
        inside = {**common, "school_id": setup.school_id}
        label, now = secrets.token_hex(4), clock.now()
        with tenant_transaction(self.id) as db:

            def add(row: Any) -> UUID:
                db.add(row)
                db.flush()
                return getattr(row, "id", None)  # type: ignore[return-value]

            year_class = db.get_one(a.Section, setup.section_id).year_class_id
            of_class = {**common, "year_class_id": year_class}
            scales = {}
            for kind in ("scholastic", "co_scholastic"):
                scale = add(ex.GradingScale(**inside, name=f"Scale {label}", kind=kind))
                scales[kind] = scale
                for position, (grade, start) in enumerate((("A", 50), ("B", 0))):
                    band = {"scale_id": scale, "position": position, "grade": grade}
                    add(ex.GradeBand(**inside, **band, from_percent=start))
            area = add(ex.CoScholasticArea(**inside, name=f"Area {label}"))
            dates = {"starts_on": setup.first, "ends_on": setup.first + timedelta(days=9)}
            exam = add(
                ex.Exam(
                    **inside, **dates, year_id=setup.year_id, term_id=setup.term_id,
                    name=f"Exam {label}", position=1,
                )
            )  # fmt: skip
            if db.get(ex.AssessmentPlan, year_class) is None:
                add(
                    ex.AssessmentPlan(
                        **inside, year_class_id=year_class, year_id=setup.year_id,
                        scale_id=scales["scholastic"], area_scale_id=scales["co_scholastic"],
                        pass_percent=3300, decimals=0,
                    )
                )  # fmt: skip
                subject = {"class_subject_id": setup.class_subject_id, "position": 0}
                add(ex.PlanSubject(**of_class, **subject, counted=True))
            weighed = {"exam_id": exam, "weight": 10000, "year_id": setup.year_id}
            add(ex.PlanExam(**of_class, **weighed))
            add(ex.PlanArea(**of_class, school_id=setup.school_id, area_id=area, position=0))
            marked = {**common, "exam_id": exam, "class_subject_id": setup.class_subject_id}
            part = add(
                ex.ExamPart(
                    **marked, year_class_id=year_class, name="Theory", maximum=10000, position=0
                )
            )
            add(ex.ExamPapers(**of_class, exam_id=exam))
            times = {"on": setup.first, "starts_at": "09:00", "ends_at": "10:00"}
            add(ex.ExamPaper(**marked, **times, year_class_id=year_class))
            sheet = add(
                ex.MarkSheet(
                    **marked, year_class_id=year_class, section_id=setup.section_id,
                    status="submitted", submitted_by=by, submitted_at=now,
                )
            )  # fmt: skip
            person = {"student_id": child.student}
            value = {"state": "mark", "value": 4500, "entered_by": by, "entered_at": now}
            add(ex.ExamMark(**marked, **person, **value, exam_part_id=part, mark_sheet_id=sheet))
            add(
                ex.MarkChange(
                    **common, **person, mark_sheet_id=sheet, part="Theory", action="entered",
                    new="45", by=by, at=now,
                )
            )  # fmt: skip
            period = {"kind": "exam", "period_id": exam}
            assessment = add(
                ex.StudentAssessment(**of_class, **person, **period, remark="Private remark")
            )
            graded = {"assessment_id": assessment, "area_id": area, "grade": "A"}
            add(ex.AreaGrade(**inside, **graded))
            subject = str(setup.class_subject_id)
            found = {"id": str(part), "name": "Theory", "maximum": 10000, "pass_mark": None}
            kept = {
                "kind": "exam", "pass_percent": 3300, "decimals": 0, "ranks": False,
                "bands": [{"grade": "A", "from_percent": 50}, {"grade": "B", "from_percent": 0}],
                "subjects": [{"id": subject, "name": "Subject", "counted": True}],
                "exams": [{"id": str(exam), "name": "Exam", "weight": 10000,
                           "subjects": {subject: [found]}}],
                "areas": [{"id": str(area), "name": "Area"}], "area_grades": ["A", "B"],
                "card": dict.fromkeys(
                    ("marks", "grades", "attendance", "areas", "remarks", "ranks"), True
                ),
                "scale_ids": [],
                "students": {str(child.student): {"takes": [subject], "applies": [str(exam)]}},
            }  # fmt: skip
            publication = add(
                ex.Publication(
                    **inside, **period, campus_id=setup.campus_id, year_id=setup.year_id,
                    year_class_id=year_class, section_id=setup.section_id, exam_id=exam,
                    period_name="Exam", exam_ids=[exam], scale_ids=list(scales.values()),
                    rules=kept, published_by=by,
                )
            )  # fmt: skip
            content = {
                "school_name": "School", "campus_name": "Campus", "year_name": "Year",
                "period_name": "Exam", "full_name": "Private Child", "admission_number": "1",
                "class_name": "Class", "section_name": "A", "roll_number": None,
                "subjects": [], "percent": 45, "grade": "B", "passed": True, "rank": None,
                "attendance": None, "remark": "Private remark", "left_out": [],
                "areas": [{"area_id": str(area), "name": "Area", "grade": "A"}],
            }  # fmt: skip
            card = add(
                ex.ReportCard(
                    **common, **person, **period, publication_id=publication, revision=1,
                    content=content,
                )
            )  # fmt: skip
            correction = add(
                ex.ResultCorrection(
                    **inside, **person, campus_id=setup.campus_id, report_card_id=card,
                    kind="remark", target=f"remark:exam:{exam}", what="Remark",
                    old="Private remark", new="Better", reason="Private reason", asked_by=by,
                    details={"kind": "exam", "period_id": str(exam)},
                )
            )  # fmt: skip
            if db.get(ex.ExamSettings, setup.school_id) is None:
                options = {"ranks": False, "areas_required": False, "remarks_required": False}
                add(ex.ExamSettings(**inside, **options, card=kept["card"]))
        child.ids |= {
            "exam_id": exam,
            "grading_scale_id": scales["scholastic"],
            "area_id": area,
            "class_subject_id": setup.class_subject_id,
            "part_id": part,
            "sheet_id": sheet,
            "publication_id": publication,
            "report_card_id": card,
            "correction_id": correction,
        }
        return child

    def guardian(
        self, child: Records, *, fees: bool = True, link: bool = False, name: str | None = None
    ) -> Person:
        """A guardian who uses the portal and has read the notice. `link` adds a second one."""
        common, by = {"organization_id": self.id}, child.setup.teacher.id
        username, full_name = f"family{secrets.token_hex(5)}", name or "Private Parent"
        with tenant_transaction(self.id) as db:
            guardian = child.guardian
            if link:
                named = {"full_name": full_name, "search_name": full_name.casefold()}
                row = st.Guardian(**common, **named, phone="+919000012345")
                db.add(row)
                db.flush()
                guardian = row.id
                pair = {"student_id": child.student, "guardian_id": guardian}
                kind = {"relationship": "father", "is_main": False, "is_emergency": False}
                db.add(st.GuardianLink(**common, **pair, **kind))
            user = accounts.create(db, full_name, username, None, kind="guardian")
            user.status = "active"
            passwords.save(db, user, PASSWORD)
            passwords.get(db, user.id).hash = _hash
            shown = self._notice(db, child.setup.school_id, by)
            db.add_all(
                [
                    po.PortalAccess(
                        **common, student_id=child.student, guardian_id=guardian, user_id=user.id,
                        fees=fees, given_by=by, given_at=clock.now(),
                    ),
                    po.NoticeReading(**common, notice_id=shown, user_id=user.id),
                ]
            )  # fmt: skip
            token = sessions.create(
                db, user.id, organizations.current(db), stage="full", method="password",
                ip="testclient", user_agent="Firefox Android",
            )  # fmt: skip
        browser = self.browser()
        browser.cookies.set("session", token)
        return Person(user.id, username, None, browser, token)

    def _notice(self, db: Any, school_id: UUID, by: UUID) -> UUID:
        query = select(po.PortalNotice.id).where(po.PortalNotice.school_id == school_id)
        found = db.scalars(query).first()
        if found is None:
            row = po.PortalNotice(
                organization_id=self.id, school_id=school_id, number=1, written_by=by,
                text="Private notice of the school about the details of children.",
            )  # fmt: skip
            db.add(row)
            db.flush()
            found = row.id
        return found

    def portal(self, child: Records) -> Records:
        """Access, a request for leave, and an online payment that was settled."""
        family = self.guardian(child)
        setup, by, now = child.setup, child.setup.teacher.id, clock.now()
        common = {"organization_id": self.id}
        inside = {**common, "school_id": setup.school_id}
        label = secrets.token_hex(6)
        with tenant_transaction(self.id) as db:

            def add(row: Any) -> UUID:
                db.add(row)
                db.flush()
                return getattr(row, "id", None)  # type: ignore[return-value]

            days = {"first_day": setup.first, "last_day": setup.first}
            person = {**inside, "student_id": child.student}
            leave = add(
                at.LeaveRequest(
                    **person, **days, campus_id=setup.campus_id, kind="family",
                    note="Private note", asked_by=family.id,
                )
            )  # fmt: skip
            hidden = mfa.cipher().encrypt(b"secret")
            account = add(
                pa.PaymentAccount(
                    **inside, provider="invented", key_id=f"key_{label}", test=True,
                    key_secret=hidden, message_secret=hidden, status="working", checked_at=now,
                )
            )  # fmt: skip
            terms = {"online": True, "part_payments": False}
            add(pa.PaymentSettings(**inside, **terms, lowest_amount=None))
            linked = {"account_id": account}
            attempt = add(
                pa.PaymentAttempt(
                    **person, **linked, user_id=family.id, amount=100, lines={"dues": []},
                    status="confirmed", order_id=f"order_{label}", started_at=now,
                    expires_at=now + timedelta(days=3),
                )
            )  # fmt: skip
            entry = {**person, "campus_id": setup.campus_id, "on": now.date()}
            money = {"kind": "payment", "method": "online", "amount": -100, "from_provider": True}
            paid = add(fe.FeeEntry(**entry, **money, reference=f"pay_{label}", paid_at=now))
            online = add(
                pa.OnlinePayment(
                    **person, **linked, attempt_id=attempt, provider_payment_id=f"pay_{label}",
                    entry_id=paid, amount=100, way="upi", paid_at=now, confirmed_at=now,
                )
            )  # fmt: skip
            settlement = add(
                pa.Settlement(
                    **inside, **linked, provider_settlement_id=f"setl_{label}", payments=100,
                    bank_reference="Private bank", settled_on=now.date(), refunds=0, charges=2,
                    tax=0, amount=98,
                )
            )  # fmt: skip
            add(
                pa.SettlementLine(
                    **common, settlement_id=settlement, kind="payment", amount=100, charge=2,
                    tax=0, provider_number=f"pay_{label}", online_payment_id=online,
                )
            )  # fmt: skip
            problem = add(
                pa.PaymentProblem(
                    **inside, **linked, kind="unknown_line", provider_number="Private line",
                    amount=5, found_at=now,
                )
            )  # fmt: skip
            add(
                pa.ProviderMessage(
                    **common, **linked, event_id=label, kind="order.paid", order_id="Private"
                )
            )
            add(ex.ResultRelease(**common, publication_id=child.publication, set_by=by))
        child.ids |= {
            "leave_request_id": leave,
            "account_id": account,
            "attempt_id": attempt,
            "online_entry_id": paid,
            "online_payment_id": online,
            "settlement_id": settlement,
            "problem_id": problem,
            "user_id": family.id,
        }
        return child

    def comm(self, child: Records) -> Records:
        """One of everything of communication about the child, saved without using the API."""
        common = {"organization_id": self.id}
        school, teacher = child.setup.school_id, child.setup.teacher.id
        guardian, student = child.ids["guardian_id"], child.ids["student_id"]
        with tenant_transaction(self.id) as db:
            if db.get(cm.Settings, school) is None:
                db.add(cm.Settings(**common, school_id=school, enabled=True))
                db.add(cm.Rule(**common, school_id=school, event="result", on=False))
                db.add(cm.Account(**common, school_id=school, way="sms", provider="invented",
                                  key_id="k", secret=b"x", monthly_limit=1))  # fmt: skip
                db.flush()
            circular = cm.Circular(**common, school_id=school, campus_id=child.setup.campus_id,
                                   kind="circular", audience={"to": "sections", "ids": []},
                                   written_by=teacher, file_key="private")  # fmt: skip
            db.add(circular)
            db.flush()
            db.add(cm.CircularText(**common, circular_id=circular.id, language="en",
                                   title="Private notice", body="Private words"))  # fmt: skip
            db.flush()
            circular.status, circular.sent_at = "sent", clock.now()
            recipient = cm.Recipient(**common, circular_id=circular.id, guardian_id=guardian,
                                     student_ids=[str(student)], portal=True)  # fmt: skip
            db.add(recipient)
            db.flush()
            db.add(cm.Delivery(**common, recipient_id=recipient.id, way="email", status="sent"))
            db.add(cm.Preference(**common, guardian_id=guardian, way="sms", allowed=True,
                                 agreed_at=clock.now(), set_by=teacher))  # fmt: skip
            thread = cm.Thread(**common, school_id=school, campus_id=child.setup.campus_id,
                               student_id=student, guardian_id=guardian, guardian_user_id=teacher,
                               teacher_id=teacher)  # fmt: skip
            db.add(thread)
            db.flush()
            db.add(cm.ThreadMessage(**common, thread_id=thread.id, by=teacher, body="Private"))
            db.add(cm.ThreadOpening(**common, thread_id=thread.id, by=teacher, reason="Private"))
            child.ids |= {"circular_id": circular.id, "thread_id": thread.id}
        return child

    def transport(self, child: Records) -> Records:
        """Transport turned on, with one of everything, and the child on a route."""
        setup, by = child.setup, child.setup.teacher.id
        common = {"organization_id": self.id}
        inside = {**common, "school_id": setup.school_id}
        placed = {**inside, "campus_id": setup.campus_id}
        with tenant_transaction(self.id) as db:

            def add(row: Any) -> UUID:
                db.add(row)
                db.flush()
                return getattr(row, "id", None)  # type: ignore[return-value]

            if db.get(tm.Settings, setup.school_id) is None:
                add(tm.Settings(**inside, enabled=True))
            label = secrets.token_hex(4)
            vehicle = add(tm.Vehicle(**placed, registration=f"Private {label}", seats=30))
            crew = add(tm.Crew(**placed, kind="driver", name="Private Driver", user_id=by))
            paper = add(tm.Paper(**inside, crew_id=crew, kind="Licence", ends_on=setup.first,
                                 file_key="private.pdf", media_type="application/pdf"))  # fmt: skip
            route = add(tm.Route(**placed, name=f"Private route {label}", vehicle_id=vehicle,
                                 driver_id=crew))  # fmt: skip
            stop = add(tm.Stop(**common, route_id=route, position=1, name="Private stop"))
            add(tm.StopAmount(**common, stop_id=stop, year_id=setup.year_id, amount=100))
            allocation = add(
                tm.Allocation(**inside, student_id=child.student, route_id=route,
                              board_stop_id=stop, starts_on=setup.first)
            )  # fmt: skip
            trip = add(tm.Trip(**common, route_id=route, on=setup.first, direction="morning",
                               vehicle_id=vehicle, driver_id=crew))  # fmt: skip
            add(tm.Mark(**common, trip_id=trip, student_id=child.student, mark="boarded", by=by))
            add(tm.SafetyEvent(**placed, at=clock.now(), kind="other", what="Private",
                               action="Private", told="Private", by=by))  # fmt: skip
            add(tm.Maintenance(**common, vehicle_id=vehicle, on=setup.first, kind="service",
                               what="Private", cost=1, by=by))  # fmt: skip
            add(tm.Device(**common, vehicle_id=vehicle, device_id="Private"))
        child.ids |= {
            "vehicle_id": vehicle,
            "crew_id": crew,
            "paper_id": paper,
            "route_id": route,
            "stop_id": stop,
            "allocation_id": allocation,
            "trip_id": trip,
        }
        return child

    def staff_record(self, person: Person, campus: int = 0) -> UUID:
        """A member of staff who signs in, as staff records know them."""
        place = self.schools[0]
        with tenant_transaction(self.id) as db:
            row = hm.Staff(
                organization_id=self.id, school_id=place.id, campus_id=place.campuses[campus],
                user_id=person.id, employee_number=f"E-{secrets.token_hex(3)}",
                full_name="Meena Teacher", search_name="meena teacher", born_on=date(1980, 1, 1),
                gender="female", phone="98400 00000", teaching=True, designation="Teacher",
                employment_type="permanent", joined_on=date(2020, 1, 1),
            )  # fmt: skip
            db.add(row)
            db.flush()
            return row.id

    def library(self, child: Records) -> Records:
        """The library turned on, with one of everything, and a book with the child."""
        setup, by = child.setup, child.setup.teacher.id
        inside = {"organization_id": self.id, "school_id": setup.school_id}
        placed = {**inside, "campus_id": setup.campus_id}
        with tenant_transaction(self.id) as db:

            def add(row: Any) -> UUID:
                db.add(row)
                db.flush()
                return getattr(row, "id", None)  # type: ignore[return-value]

            if db.get(lm.Settings, setup.school_id) is None:
                rule = {"books": 2, "days": 14, "renewals": 1, "fine_per_day": 100}
                add(lm.Settings(**inside, enabled=True, students=rule, staff=rule))
            label = secrets.token_hex(4)
            title = add(
                lm.Title(
                    **inside, name="Private book", authors="Private", subject="Private",
                    language="English", search_text="private book",
                )
            )  # fmt: skip
            copy = add(lm.Copy(**placed, title_id=title, number=f"P{label}", state="on_loan"))
            loan = add(
                lm.Loan(
                    **placed, copy_id=copy, student_id=child.student, lent_on=setup.first,
                    due_on=setup.first,
                )
            )  # fmt: skip
            reservation = add(
                lm.Reservation(
                    **placed, title_id=title, student_id=child.student, asked_on=setup.first
                )
            )  # fmt: skip
            charge = add(lm.Charge(**placed, loan_id=loan, kind="late", amount=100, on=setup.first))
            check = add(lm.StockCheck(**placed, started_on=setup.first, missing=[]))
            item = add(
                lm.Digital(
                    **inside, name="Private item", subject="Private", file_key="private.pdf",
                    media_type="application/pdf", staff=True, families=True, confirmed_by=by,
                )
            )  # fmt: skip
        child.ids |= {
            "title_id": title,
            "copy_id": copy,
            "loan_id": loan,
            "reservation_id": reservation,
            "charge_id": charge,
            "check_id": check,
            "item_id": item,
        }
        return child

    def hr(self, child: Records) -> Records:
        """Staff turned on, with a person who has a correction waiting and a document."""
        setup, by = child.setup, child.setup.teacher.id
        inside = {"organization_id": self.id, "school_id": setup.school_id}
        with tenant_transaction(self.id) as db:

            def add(row: Any) -> UUID:
                db.add(row)
                db.flush()
                return getattr(row, "id", None)  # type: ignore[return-value]

            add(hm.StaffSettings(**inside, enabled=True))
            staff = add(
                hm.Staff(
                    **inside, campus_id=setup.campus_id, user_id=by, employee_number="EMP-9001",
                    full_name="Private Worker", search_name="private worker",
                    born_on=date(1980, 1, 1), gender="female", phone="98400 00000", teaching=True,
                    designation="Teacher", employment_type="permanent", joined_on=date(2020, 1, 1),
                )
            )  # fmt: skip
            theirs = {"organization_id": self.id, "staff_id": staff}
            correction = add(hm.StaffCorrection(**theirs, text="Private correction"))
            kind = add(
                hm.LeaveType(
                    **inside, name="Private leave", days_per_year=12, carry_over=0, half_days=True,
                    paid=True, active=True,
                )
            )  # fmt: skip
            leave = add(
                hm.StaffLeave(
                    **inside, staff_id=staff, type_id=kind, first_day=setup.first,
                    last_day=setup.first, half=False, days=100, asked_by=by,
                )
            )  # fmt: skip
            letter = add(
                hm.Letter(
                    **inside, staff_id=staff, kind="experience", number="EMP-L0001",
                    content={}, by=by,
                )
            )  # fmt: skip
            document = add(
                hm.StaffDocument(
                    **theirs, kind="other", file_key=f"{self.id}/staff/none.pdf",
                    media_type="application/pdf", size=1, added_by=by,
                )
            )  # fmt: skip
        with tenant_transaction(self.id) as db:
            change = hm.StaffDayChange(
                **inside, id=uuid7(), staff_id=staff, on=setup.first, new="absent",
                reason="Private reason", asked_by=by,
            )  # fmt: skip
            db.add(change)
            db.flush()
        with tenant_transaction(self.id) as db:
            theirs = {"organization_id": self.id, "staff_id": staff}
            advance = hm.Advance(
                **theirs, id=uuid7(), amount=1000, monthly=100, given_on=setup.first,
                reason="Private advance",
            )  # fmt: skip
            month = hm.PayrollMonth(
                **inside, id=uuid7(), month=setup.first.replace(day=1), prepared_by=by
            )
            db.add_all([advance, month])
            db.flush()
            slip = hm.Slip(
                **theirs, id=uuid7(), month_id=month.id, days_paid=100, days_unpaid=0,
                lines=[], gross=100, deductions=0, net=100, employer=0,
            )  # fmt: skip
            db.add(slip)
            db.flush()
        child.ids |= {
            "advance_id": advance.id,
            "month_id": month.id,
            "slip_id": slip.id,
            "staff_id": staff,
            "change_id": change.id,
            "correction_id": correction,
            "letter_id": letter,
            "staff_leave_id": leave,
            "staff_document_id": document,
        }
        return child

    def admissions(self, child: Records) -> Records:
        """A round with a young class and a senior class, and an application that used each part."""
        setup, by, now = child.setup, child.setup.teacher.id, clock.now()
        common = {"organization_id": self.id}
        inside = {**common, "school_id": setup.school_id}
        label = secrets.token_hex(6)
        with tenant_transaction(self.id) as db:

            def add(row: Any) -> UUID:
                db.add(row)
                db.flush()
                return getattr(row, "id", None)  # type: ignore[return-value]

            add(am.AdmissionSettings(**inside, enabled=True, enquiry_form=True))
            notice = add(
                am.AdmissionNotice(**inside, number=1, text="Private notice", written_by=by)
            )
            round_ = add(
                am.AdmissionRound(
                    **inside, campus_id=setup.campus_id, year_id=setup.year_id,
                    name=f"Round {label}", opens_on=setup.first, closes_on=setup.last,
                    status="open",
                )
            )  # fmt: skip
            board = setup.board_id
            senior = add(a.SchoolClass(**inside, board_id=board, name=f"XI {label}", position=11))
            classes = {**inside, "round_id": round_, "seats": 2, "young_confirmed_by": by}
            young = add(am.RoundClass(**classes, class_id=setup.class_id, young=True))
            old = add(am.RoundClass(**classes, class_id=senior, young=False, steps_on=True))
            application = add(
                am.Application(
                    **inside, campus_id=setup.campus_id, round_class_id=old,
                    number=f"ADM-{label}", full_name="Private Applicant",
                    search_name="private applicant", born_on=setup.first, gender="female",
                    notice_id=notice, consented_at=now, source="family",
                )
            )  # fmt: skip
            mine = {**common, "application_id": application}
            guardian = add(
                am.ApplicantGuardian(
                    **mine, position=0, full_name="Private Parent", relationship="mother",
                    phone="+919876500000", is_main=True,
                )
            )  # fmt: skip
            document = add(
                am.ApplicantDocument(
                    **mine, kind="birth_certificate", file_key="private", size=1,
                    media_type="application/pdf",
                )
            )  # fmt: skip
            asked = add(am.DocumentRequest(**mine, kind="address_proof", asked_by=by))
            add(am.CheckOverride(**mine, check_name="age", reason="Private reason", by=by))
            add(am.Decision(**mine, kind="waiting", position=1, by=by))
            add(am.Draw(**common, round_class_id=young, participants=[f"ADM-{label}"], by=by))
            step = add(
                am.SelectionStep(
                    **common, round_class_id=old, kind="interview", on=setup.first,
                    starts_at="10:00", place="Office", places=5,
                )
            )  # fmt: skip
            add(am.StepPlace(**mine, step_id=step))
            enquiry = add(
                am.Enquiry(
                    **inside, contact_name="Private Caller", phone="+919876500001",
                    source="phone",
                )
            )  # fmt: skip
            add(am.ApplicantSession(**mine, token_hash=label.encode(), last_used_at=now))
            money = add(
                fe.ApplicantMoney(
                    **inside, campus_id=setup.campus_id, application_id=application,
                    kind="application", amount=100, method="cash", on=now.date(),
                    collector_id=by, recorded_by=by, position=900, number=f"R-{label}",
                    content={"full_name": "Private Applicant"},
                )
            )  # fmt: skip
            refund = add(
                fe.ApplicantRefund(
                    **inside, money_id=money, amount=100, method="cash",
                    reason="Private reason", status="waiting", asked_by=by,
                )
            )  # fmt: skip
            add(am.PublicRequest(**common, kind="application", ip="private", at=now))
        child.ids |= {
            "notice_id": notice,
            "round_id": round_,
            "young_class_id": young,
            "senior_class_id": old,
            "round_class_id": old,
            "application_id": application,
            "applicant_guardian_id": guardian,
            "applicant_document_id": document,
            "document_request_id": asked,
            "step_id": step,
            "enquiry_id": enquiry,
            "money_id": money,
            "refund_id": refund,
        }
        return child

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


def academic_bodies(own: Academics, teacher: Person) -> dict[str, Any]:
    """A valid body for every academic operation that takes one, using the caller's own items."""
    dates = {"name": "Taken over", "starts_on": "2050-01-01", "ends_on": "2050-12-31"}
    many = [str(own.class_id)]
    return {
        "createAcademicYear": dates,
        "updateAcademicYear": {"version": 1, "name": "Taken over"},
        "makeYearCurrent": {"version": 1, "closes_year_id": None},
        "reopenAcademicYear": {"reason": "taking over"},
        "copyAcademicYear": {**dates, "include": []},
        "createBoard": {"name": "Taken over"},
        "updateBoard": {"version": 1, "name": "Taken over"},
        "createClasses": {"names": ["Taken over"], "board_id": str(own.board_id)},
        "orderClasses": {"class_ids": many},
        "updateClass": {"version": 1, "name": "Taken over"},
        "createSubjects": {"subjects": [{"name": "Taken over"}]},
        "updateSubject": {"version": 1, "name": "Taken over"},
        "setClassSubjects": {"version": 1, "subjects": []},
        "copyClassSubjects": {"class_ids": many},
        "createCombination": {"name": "X", "class_subject_ids": [str(own.class_subject_id)]},
        "updateCombination": {"version": 1, "name": "Taken over"},
        "createSections": {
            "class_id": str(own.class_id),
            "campus_id": str(own.campus_id),
            "sections": [{"name": "Z"}],
        },
        "updateSection": {"version": 1, "name": "Taken over"},
        "assignTeacher": {
            "user_id": str(teacher.id),
            "starts_on": str(own.first),
            "class_subject_id": str(own.class_subject_id),
        },
        "endTeacherAssignment": {"last_day": str(own.first)},
    }


def student_bodies(own: Records) -> dict[str, Any]:
    """A valid body for every student operation that takes one, using the caller's own items."""
    v = {"version": 1}
    guardian = {"full_name": "Taken Over", "phone": "9876543210"}
    later = str(own.setup.last + timedelta(days=30))
    today = str(clock.now().date())
    return {
        "checkDuplicates": {"full_name": "X Y", "born_on": "2015-01-01"},
        "createStudent": {
            "full_name": "Taken Over",
            "born_on": "2015-01-01",
            "gender": "male",
            "joined_on": today,
            "campus_id": str(own.setup.campus_id),
            "guardians": [{"relationship": "father", "guardian": guardian}],
        },
        "updateStudent": {**v, "mother_tongue": "Taken over"},
        "setRestrictedDetails": {**v, "contact_note": "Taken over"},
        "addGuardian": {"relationship": "father", "guardian": guardian},
        "updateGuardian": {**v, "full_name": "Taken Over"},
        "updateGuardianLink": {**v, "relationship": "father"},
        "updateAdmission": {**v, "house_id": None},
        "recordLeaving": {**v, "last_day": today, "reason": "other"},
        "cancelLeaving": {**v, "reason": "taking over"},
        "setTransferCertificate": {**v, "number": "1", "issued_on": today},
        "readmitStudent": {"campus_id": str(own.setup.campus_id), "joined_on": later},
        "transferStudent": {
            **v,
            "last_day": today,
            "joined_on": later,
            "campus_id": str(own.setup.campus_id),
        },
        "enrolStudents": {"student_ids": [str(own.student)], "starts_on": today},
        "moveStudent": {**v, "section_id": str(own.setup.section_id), "starts_on": today},
        "updatePlace": {**v, "roll_number": 7},
        "giveRollNumbers": {"order": "name"},
        "setChoices": {"version": 0, "class_subject_ids": []},
        "promoteStudents": {
            "to_year_id": str(own.setup.year_id),
            "decisions": [{"student_id": str(own.student), "decision": "repeat"}],
        },
        "confirmImport": {**v, "separate": []},
        "recordConsent": {
            "guardian_id": str(own.guardian),
            "state": "received",
            "on": today,
            "method": "paper",
        },
        "createConsentPurpose": {"name": "Taken over", "description": "x"},
        "updateConsentPurpose": {**v, "name": "Taken over"},
        "updateStudentSettings": {"version": 0, "pen": True},
        "createHouse": {"name": "Taken over"},
        "updateHouse": {**v, "name": "Taken over"},
        "shareOutHouses": {},
    }


def attendance_bodies(own: Records) -> dict[str, Any]:
    """A valid body for every attendance operation that takes one, using the caller's own items."""
    v, first = {"version": 1}, own.setup.first
    late = [str(first + timedelta(days=n)) for n in (10, 11)]
    marks = [{"student_id": str(own.student), "status": "present"}]
    day = {"name": "Taken over", "starts_on": late[0], "ends_on": late[0]}
    leave = {"first_day": late[0], "last_day": late[1], "kind": "travel", "asked_by": "X"}
    return {
        "saveRegister": {**v, "marks": marks, "reason": "taking over"},
        "recordAbsenceContact": {"student_id": str(own.student), "result": "reached"},
        "recordLeave": leave,
        "updateLeave": {**v, "asked_by": "Taken over"},
        "cancelLeave": v,
        "updateAttendanceSettings": {"version": 0, "edit_days": 7},
        "setWeeklyDaysOff": {"version": 0, "weekly_off": [{"weekday": 7, "weeks": []}]},
        "addCalendarDay": {**day, "kind": "holiday"},
        "updateCalendarDay": {**v, "name": "Taken over"},
    }


def fee_bodies(own: Records) -> dict[str, Any]:
    """A valid body for every fee operation that takes one, using the caller's own items."""
    v, today, year = (
        {"version": 1},
        str(clock.now().astimezone(INDIA).date()),
        str(own.setup.year_id),
    )
    head = {"fee_head_id": str(own.fee_head)}
    single = {**head, "year_id": year, "amount": 100, "due_on": today, "reason": "taking over"}
    student = {"student_id": str(own.student), "amount": 100, "balance_seen": 73_400}
    amount = {**head, "instalment_id": str(own.instalment), "amount": 1}
    return {
        "updateFeeSettings": {**v, "cheque_return_charge": 1},
        "createFeeHead": {"name": "Taken over", "applies_to": "optional"},
        "updateFeeHead": {**v, "name": "Taken over"},
        "setInstalments": {**v, "instalments": [{"name": "X", "due_on": today}]},
        "setClassPlan": {**v, "amounts": [amount]},
        "copyFeePlan": {"to_year_id": year, "increase_percent": 1, "round_to": 100},
        "createConcessionKind": {"name": "Taken over"},
        "updateConcessionKind": {**v, "name": "Taken over"},
        "applyFeePlan": {"year_id": year, "class_id": str(own.setup.class_id)},
        "setOptionalFees": {"year_id": year, "fee_head_ids": []},
        "addSingleCharge": single,
        "collectFees": {"payments": [student], "method": "cash", "received_on": today},
        "useAdvance": {"amount": 1},
        "recordChequeResult": {"result": "cleared", "on": today},
        "askFeeRequest": {"kind": "refund", "amount": 1, "method": "cash", "reason": "taking over"},
        "decideFeeRequest": {**v, "approve": True},
        "addFollowUp": {"result": "reached"},
        "closeOwnFeeDay": {"on": today, "counted_cash": 0, "expected_cash": 0},
    }


def admission_bodies(own: Records) -> dict[str, Any]:
    """Valid bodies for every admission operation with an identifier."""
    setup = own.setup
    dates = {"opens_on": str(setup.first), "closes_on": str(setup.last)}
    application = {
        "round_class_id": str(own.ids["senior_class_id"]),
        "full_name": "Taken Over",
        "born_on": str(setup.first - timedelta(days=5000)),
        "gender": "female",
        "guardians": [{"name": "X", "relationship": "father", "phone": "9876500000"}],
        "notice_number": 1,
    }
    return {
        "sendApplication": {**application, "is_parent": True},
        "enterApplication": {**application, "source": "office"},
        "decideApplications": {
            "application_ids": [str(own.ids["application_id"])],
            "kind": "offer",
            "last_day": str(setup.last),
            "reason": "taking over",
        },
        "recordOfferAnswer": {"accept": True},
        "answerOffer": {"accept": True},
        "orderWaitingList": {
            "application_ids": [str(own.ids["application_id"])],
            "reason": "taking over",
        },
        "holdDraw": {"reason": "taking over"},
        "addEnquiry": {"contact_name": "X", "phone": "9876500000", "source": "phone"},
        "sendEnquiry": {"contact_name": "X", "phone": "9876500000", "notice_number": 1},
        "updateEnquiry": {"version": 1, "status": "closed", "reason": "taking over"},
        "saveStep": {
            "version": 0,
            "kind": "test",
            "on": str(setup.first),
            "starts_at": "10:00",
            "place": "Hall",
            "places": 1,
        },
        "givePlaces": {"application_ids": [str(own.ids["application_id"])]},
        "saveResult": {"version": 1, "absent": True},
        "admitApplicant": {"version": 1, "joined_on": str(setup.first)},
        "takeApplicantFee": {"kind": "application", "expected": 100, "method": "cash"},
        "askApplicantRefund": {"amount": 100, "method": "cash", "reason": "taking over"},
        "decideApplicantRefund": {"version": 1, "approve": True},
        "updateApplication": {"version": 1, "checked": True},
        "overrideCheck": {"check": "age", "reason": "taking over"},
        "requestDocument": {"kind": "photograph"},
        "saveAdmissionSettings": {"version": 1, "offer_days": 3},
        "saveAdmissionNotice": {"number": 1, "text": "Taken over by somebody else."},
        "createAdmissionRound": {
            "campus_id": str(setup.campus_id),
            "year_id": str(setup.year_id),
            "name": "Taken over",
            **dates,
        },
        "updateAdmissionRound": {"version": 1, "name": "Taken over"},
        "saveRoundClass": {
            "version": 0,
            "class_id": str(setup.class_id),
            "seats": 1,
            "young": False,
        },
    }


def admission_files() -> dict[str, Any]:
    pdf = ("file.pdf", b"%PDF-1.4 invented", "application/pdf")
    return {"addApplicantDocument": {"data": {"kind": "photograph"}, "files": {"file": pdf}}}


def hr_bodies(own: Records) -> dict[str, Any]:
    """Valid bodies for every staff operation with an identifier."""
    return {
        "saveStaffSettings": {"version": 0, "enabled": True},
        "addStaff": {
            "campus_id": str(own.setup.campus_id),
            "full_name": "Taken Over",
            "born_on": "1980-01-01",
            "gender": "male",
            "phone": "98400 00000",
            "teaching": False,
            "designation": "Taken over",
            "employment_type": "permanent",
            "joined_on": "2020-01-01",
        },
        "updateStaff": {"version": 1, "designation": "Taken over"},
        "answerCorrection": {"accept": True},
        "saveLeaving": {"version": 1},
        "makeLetter": {"kind": "experience"},
        "saveLeaveType": {
            "version": 0,
            "name": "Taken over",
            "days_per_year": 1,
            "carry_over": 0,
            "half_days": False,
            "paid": True,
            "active": True,
        },
        "adjustBalance": {"type_id": str(uuid7()), "days": 100, "reason": "taking over"},
        "decideLeave": {"version": 1, "decision": "approve"},
        "withdrawLeave": {"version": 1},
        "saveStaffDay": {
            "entries": [{"staff_id": str(uuid7()), "status": "present", "version": 0}]
        },
        "closeStaffMonth": {"confirm_missing": True},
        "askDayChange": {"on": str(own.setup.first), "status": "absent", "reason": "taking over"},
        "decideDayChange": {"approve": True},
        "saveSalaryPart": {
            "version": 0,
            "name": "Taken over",
            "kind": "earning",
            "wage": True,
            "active": True,
        },
        "addRates": {"kind": "professional_tax", "from_day": "2027-04-01", "values": {"slabs": []}},
        "setSalary": {"from_day": "2027-01-01", "lines": [{"part_id": str(uuid7()), "amount": 1}]},
        "saveStaffIdentity": {"version": 0, "pan": "TAKEN0000A"},
        "addAdvance": {
            "amount": 1000,
            "monthly": 100,
            "given_on": "2027-01-01",
            "reason": "taking over",
        },
        "updateAdvance": {"version": 1, "closed": True, "reason": "taking over"},
        "preparePayroll": {"month": "2027-01"},
        "savePayrollInput": {"income_tax": 1},
        "approvePayroll": {"version": 1},
        "markPayrollPaid": {"version": 1, "paid_on": "2027-01-01", "method": "cash"},
    }


def hr_ids(path: str, record: Records) -> dict[str, UUID]:
    """Names of identifiers that staff share with students, for staff operations."""
    if "/hr/" not in path and "/me/staff" not in path:
        return {}
    return {
        "month": "2027-01",
        "document_id": record.ids["staff_document_id"],
        "leave_id": record.ids["staff_leave_id"],
    }


def hr_files() -> dict[str, Any]:
    pdf = ("file.pdf", b"%PDF-1.4 invented", "application/pdf")
    return {"addStaffDocument": {"data": {"kind": "other"}, "files": {"file": pdf}}}


def portal_bodies(child: Records) -> dict[str, Any]:
    """Valid bodies for every portal and payment operation with an identifier."""
    day = str(clock.now().date())
    account = {"provider": "invented", "key_id": "inv_test_key", "key_secret": "secret"}
    return {
        "savePortalNotice": {"number": 1, "text": "Taken over by somebody else."},
        "giveSectionPortalAccess": {"fees": True},
        "savePortalAccess": {"version": 1, "fees": False, "note_seen": True},
        "endPortalAccess": {"version": 1},
        "askChildLeave": {"first_day": day, "last_day": day, "kind": "family"},
        "startPayment": {"due_ids": [str(child.charge)], "expected": 73_400},
        "decideLeaveRequest": {"version": 1, "accept": True},
        "saveResultRelease": {"version": 1, "release_at": None},
        "savePaymentAccount": {"version": 1, **account, "message_secret": "secret"},
        "savePaymentSettings": {"version": 1, "online": False},
        "closePaymentProblem": {"version": 1, "note": "Taken over"},
        "receiveProviderMessage": {"event": "order.paid"},
    }


def exam_bodies(own: Records) -> dict[str, Any]:
    """A valid body for every exam operation that takes one, using the caller's own items."""
    v, ids = {"version": 1}, {k: str(i) for k, i in own.ids.items()}
    first, year = str(own.setup.first), str(own.setup.year_id)
    period = {"kind": "exam", "period_id": ids["exam_id"]}
    band = {"grade": "A", "from_percent": 0, "description": None}
    subject = {"class_subject_id": ids["class_subject_id"]}
    parts = [{"name": "Theory", "maximum": 100}]
    exam = {"exam_id": ids["exam_id"], "weight": 100, "subjects": [{**subject, "parts": parts}]}
    times = {"on": first, "starts_at": "09:00", "ends_at": "10:00"}
    student = {"student_id": ids["student_id"], "version": 0}
    return {
        "updateExamSettings": {**v, "ranks": True},
        "createGradingScale": {"name": "Taken over", "kind": "scholastic", "bands": [band]},
        "updateGradingScale": {**v, "name": "Taken over"},
        "createCoScholasticArea": {"name": "Taken over"},
        "updateCoScholasticArea": {**v, "name": "Taken over"},
        "createExam": {"name": "Taken over", "starts_on": first, "ends_on": first},
        "updateExam": {**v, "name": "Taken over"},
        "saveAssessmentPlan": {
            **v,
            "scale_id": ids["grading_scale_id"],
            "pass_percent": 33,
            "decimals": 0,
            "subjects": [{**subject, "counted": True}],
            "exams": [exam],
        },
        "copyAssessmentPlan": {"to_year_id": year, "to_class_ids": [str(own.setup.class_id)]},
        "saveExamPapers": {**v, "papers": [{**subject, **times}]},
        "saveMarks": {"students": [{**student, "marks": []}]},
        "submitMarkSheet": v,
        "returnMarkSheet": {**v, "note": "taking over"},
        "addExtraExamStudent": {
            "student_id": ids["student_id"],
            "section_id": str(own.setup.section_id),
            "reason": "taking over",
        },
        "saveAssessments": {**period, "students": [{**student, "remark": "Taken over"}]},
        "publishResults": {**period, "digest": "x"},
        "askCorrection": {"kind": "remark", "remark": "Taken over", "reason": "taking over"},
        "decideCorrection": {**v, "approve": True},
    }


def exam_query(operation: str, ids: dict[str, Any]) -> str:
    """The part of an address that an exam operation cannot do without."""
    if operation == "getExamProgress":
        return f"?exam_id={ids['exam_id']}"
    if operation in (
        "getAssessments",
        "previewResults",
        "getResultSheet",
        "downloadResultSheet",
        "listReportCards",
    ):
        return f"?kind=exam&period_id={ids['exam_id']}"
    return ""


KEY = {"Idempotency-Key": "an-identifier-for-tests"}


def attendance_query(operation: str, own: Academics) -> str:
    """The part of an address that an operation cannot do without."""
    if operation in ("getMonthRegister", "downloadMonthRegister"):
        return f"?month={own.first:%Y-%m}"
    if operation in ("getStudentAttendance", "listLowAttendance"):
        return f"?year_id={own.year_id}"
    if operation in ("getFeeReport", "downloadFeeReport"):
        return f"?from={own.first}&to={own.first}&group=day"
    if operation == "listFeeMismatches":
        return f"?year_id={own.year_id}"
    return f"?to_year_id={own.year_id}" if operation == "getPromotionPlan" else ""


def student_files(own: Records) -> dict[str, Any]:
    """The form of every student operation that takes a file."""
    file = {"file": ("a.pdf", b"%PDF-1.4 harmless", "application/pdf")}
    return {
        "setStudentPhoto": {"files": file},
        "addDocument": {"files": file, "data": {"name": "Taken over"}},
        "startImport": {"files": file, "data": {"year_id": str(own.setup.year_id)}},
    }


def academic_ids(own: Academics) -> dict[str, Any]:
    names = ("school", "campus", "year", "board", "class", "subject", "combination", "section")
    return {f"{n}_id": getattr(own, f"{n}_id") for n in names}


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


__all__ = [
    "KEY",
    "NEW_PASSWORD",
    "PASSWORD",
    "World",
    "academic_bodies",
    "academic_ids",
    "admission_bodies",
    "admission_files",
    "attendance_bodies",
    "attendance_query",
    "code",
    "exam_bodies",
    "exam_query",
    "fee_bodies",
    "onboarding",
    "set_organization",
    "student_bodies",
    "student_files",
]


def comm_bodies(child: Records) -> dict[str, Any]:
    """A valid request for each operation of communication that takes one."""
    version = {"version": 1}
    preference = {"way": "email", "allowed": False}
    texts = [{"language": "en", "title": "x", "body": "x"}]
    way = {"version": 0, "provider": "invented", "key_id": "k", "secret": "s",
           "monthly_limit": 1, "on": False}  # fmt: skip
    return {
        "saveMessagingSettings": {"version": 0, "enabled": True},
        "saveMessagingWay": way,
        "testMessagingWay": {"phone": "98765 11111"},
        "saveNoticeRule": {"version": 0, "on": True},
        "writeCircular": {"kind": "circular", "audience": {"to": "school"}, "texts": texts},
        "countCircularAudience": {"to": "school"},
        "changeCircular": version,
        "sendCircular": version,
        "approveCircular": version,
        "withdrawCircular": {**version, "reason": "taking over"},
        "answerMyCircular": {"answer": True},
        "answerFamilyCircular": {"answer": True},
        "saveMyPreferences": preference,
        "saveFamilyPreferences": preference,
        "saveGuardianPreferences": preference,
        "startFamilyThread": {"teacher_id": str(child.setup.teacher.id), "body": "x"},
        "writeFamilyMessage": {"body": "x"},
        "writeTeacherMessage": {"body": "x"},
        "startTeacherThread": {
            "guardian_id": str(child.ids["guardian_id"]),
            "student_id": str(child.ids["student_id"]),
            "body": "x",
        },
        "openThread": {"reason": "taking over"},
    }


def transport_bodies(child: Records) -> dict[str, Any]:
    """A valid request for each operation of transport that takes one."""
    campus, day = str(child.setup.campus_id), child.setup.first.isoformat()
    route = str(child.ids.get("route_id", uuid7()))
    stop = str(child.ids.get("stop_id", uuid7()))
    student = str(child.student)
    vehicle = {"campus_id": campus, "registration": "x", "seats": 10, "hired": False,
               "contractor": None, "off_road": False, "checks": [], "version": 1}  # fmt: skip
    crew = {"campus_id": campus, "kind": "driver", "staff_id": None, "full_name": "x",
            "user_id": None, "licence_number": None, "status": "active", "version": 1}  # fmt: skip
    bus = {"campus_id": campus, "name": "x", "vehicle_id": None, "driver_id": None,
           "attendant_id": None, "status": "active", "version": 1}  # fmt: skip
    return {
        "saveTransportSettings": {"enabled": True, "one_way_percent": 100, "warning_days": 30,
                                  "version": 0},
        "addVehicle": vehicle,
        "changeVehicle": vehicle,
        "addCrew": crew,
        "changeCrew": crew,
        "addPaper": {"vehicle_id": str(uuid7()), "kind": "x", "ends_on": day},
        "addTransportRoute": bus,
        "changeTransportRoute": bus,
        "saveStops": {"stops": [], "version": 1},
        "allocate": {"student_id": student, "route_id": route, "board_stop_id": stop,
                     "starts_on": day},
        "endAllocation": {"ends_on": day, "version": 1},
        "saveStopAmounts": {"items": [{"stop_id": stop, "amount": 1}]},
        "chargeTransport": {"student_ids": [student]},
        "openTrip": {"route_id": route, "on": day, "direction": "morning"},
        "changeTrip": {"reason": "taking over", "version": 1},
        "markTrip": {"student_id": student, "mark": "boarded"},
        "closeTrip": {"version": 1},
        "addSafetyEvent": {"at": f"{day}T08:00:00Z", "kind": "other", "what": "x",
                           "action": "x", "told": "x"},
        "addMaintenance": {"on": day, "kind": "service", "what": "x", "cost": 1},
        "saveDevice": {"device_id": "x"},
    }  # fmt: skip


def transport_files() -> dict[str, Any]:
    return {"attachPaperFile": {"files": {"file": ("a.pdf", b"%PDF-1.4 invented")}}}


def transport_query(operation: str, year_id: Any) -> str:
    return f"?year_id={year_id}" if operation == "getStopAmounts" else ""


def comm_files() -> dict[str, Any]:
    return {"attachCircularFile": {"files": {"file": ("a.pdf", b"%PDF-1.4 invented")}}}


def library_bodies(child: Records) -> dict[str, Any]:
    """A valid request for each operation of the library that takes one."""
    campus, day = str(child.setup.campus_id), child.setup.first.isoformat()
    student = str(child.student)
    title = str(child.ids.get("title_id", uuid7()))
    rule = {"books": 2, "days": 14, "renewals": 1, "fine_per_day": 100}
    named = {"name": "x", "authors": "x", "subject": "x", "language": "x", "version": 1}
    return {
        "saveLibrarySettings": {"enabled": True, "students": rule, "staff": rule,
                                "skip_holidays": True, "hold_days": 3, "version": 0},
        "addLibraryTitle": named,
        "saveLibraryTitle": named,
        "addLibraryCopies": {"campus_id": campus, "numbers": ["X1"]},
        "changeLibraryCopy": {"action": "withdraw", "reason": "taking over", "version": 1},
        "importLibraryBooks": {"file_name": "a.xlsx", "file_base64": "eA==", "save": True},
        "getLibraryCard": {"student_id": student},
        "lendLibraryCopy": {"number": "X1", "student_id": student},
        "returnLibraryCopy": {"number": "X1"},
        "renewLibraryLoan": {"version": 1},
        "correctLibraryLoan": {"due_on": day, "reason": "taking over", "version": 1},
        "reportLibraryProblem": {"kind": "lost", "amount": 1, "reason": "taking over",
                                 "version": 1},
        "actOnLibraryCharge": {"action": "waive", "reason": "taking over", "version": 1},
        "decideLibraryCharge": {"approve": True, "version": 1},
        "reserveLibraryTitle": {"title_id": title, "student_id": student},
        "scanLibraryStock": {"number": "X1"},
        "closeLibraryStockCheck": {"action": "close", "version": 1},
        "writeOffLibraryStock": {"approve": True, "version": 1},
        "addLibraryDigital": {"name": "x", "subject": "x", "link": "https://example.org/x",
                              "staff": True, "families": False, "may_share": True},
        "reserveForChild": {"title_id": title},
    }  # fmt: skip


def library_query(operation: str, on: Any) -> str:
    return {
        "getLibraryReport": f"?from={on}&to={on}",
        "findLibraryBorrowers": "?q=Private",
    }.get(operation, "")
