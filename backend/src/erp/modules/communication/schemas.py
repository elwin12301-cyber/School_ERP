"""Request and response shapes. See specs/010-communication/contracts/openapi.yaml."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from erp.core.schemas import Input, Language, Output, Reason

Version = Annotated[int, Field(ge=0)]
Clock = Annotated[str, StringConstraints(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Said = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Way = Literal["email", "sms", "whatsapp"]
PhoneWay = Literal["sms", "whatsapp"]
Event = Literal[
    "absence",
    "result",
    "fee_due",
    "fee_overdue",
    "leave",
    "admission",
    "missed_bus",
    "book_due",
    "book_overdue",
    "book_ready",
]
Kind = Literal["circular", "alert", "automatic"]
Status = Literal["draft", "waiting", "sending", "sent", "withdrawn"]


class MessagingSettings(Output):
    school_id: UUID
    enabled: bool
    email_on: bool
    quiet_from: str | None
    quiet_to: str | None
    version: int


class MessagingSave(Input):
    version: Version
    enabled: bool | None = None
    email_on: bool | None = None
    quiet_from: Clock | None = None
    quiet_to: Clock | None = None


class PhoneAccount(Output):
    way: PhoneWay
    provider: str | None
    key_id: str | None
    monthly_limit: int | None
    sent_this_month: int
    tested: bool
    on: bool
    version: int


class Ways(Output):
    items: list[PhoneAccount]
    providers: list[str]


class WaySave(Input):
    version: Version
    provider: Annotated[str, StringConstraints(min_length=1, max_length=50)]
    key_id: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    secret: Annotated[str, StringConstraints(min_length=1, max_length=500)] | None = None
    monthly_limit: Annotated[int, Field(ge=0, le=1_000_000)]
    on: bool


class WayTest(Input):
    phone: Annotated[str, StringConstraints(strip_whitespace=True, min_length=6, max_length=20)]


class Rule(Output):
    event: Event
    on: bool
    send_at: str | None
    text: str | None
    version: int


class Rules(Output):
    items: list[Rule]


class RuleSave(Input):
    version: Version
    on: bool
    send_at: Clock | None = None
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class Audience(Input):
    to: Literal["school", "campus", "classes", "sections", "students", "staff", "routes"]
    ids: Annotated[list[UUID], Field(max_length=500)] = []
    staff_too: bool = False


class CircularText(Input):
    language: Language
    title: Title
    body: Body


Texts = Annotated[list[CircularText], Field(min_length=1, max_length=11)]


class CircularWrite(Input):
    kind: Literal["circular", "alert"]
    audience: Audience
    texts: Texts
    answer_wanted: bool = False
    send_at: datetime | None = None


class CircularChange(Input):
    version: Version
    audience: Audience | None = None
    texts: Texts | None = None
    answer_wanted: bool | None = None
    send_at: datetime | None = None


class TextOut(Output):
    language: str
    title: str
    body: str


class AudienceOut(Output):
    to: str
    ids: list[UUID]
    staff_too: bool


class Circular(Output):
    id: UUID
    kind: Kind
    audience: AudienceOut
    texts: list[TextOut]
    answer_wanted: bool
    has_file: bool
    send_at: datetime | None
    status: Status
    needs_approval: bool
    written_by: str
    approved_by: str | None
    sent_at: datetime | None
    reason: str | None
    version: int


class CircularPage(Output):
    items: list[Circular]
    next_cursor: str | None


class Count(Output):
    people: int
    portal: int
    email: int
    unreached: int


class VersionOnly(Input):
    version: Version


class Withdraw(Input):
    version: Version
    reason: Reason


class Delivery(Output):
    way: Way
    status: Literal["waiting", "sending", "sent", "delivered", "failed", "unknown", "not_possible"]
    reason: str | None


class Reached(Output):
    recipient_id: UUID
    name: str
    phone: str | None
    seen: bool
    answer: bool | None
    unreached: bool
    deliveries: list[Delivery]


class ReachedPage(Output):
    items: list[Reached]
    next_cursor: str | None


class News(Output):
    id: UUID
    kind: Kind
    title: str
    body: str
    at: datetime
    from_school: str
    has_file: bool
    answer_wanted: bool
    answer: bool | None
    seen: bool


class NewsPage(Output):
    items: list[News]
    next_cursor: str | None


class Answer(Input):
    answer: bool


class Preference(Input):
    way: Way
    allowed: bool


class PreferenceOut(Output):
    way: Way
    allowed: bool


class Preferences(Output):
    items: list[PreferenceOut]


class Teacher(Output):
    user_id: UUID
    name: str
    teaches: str


class Teachers(Output):
    items: list[Teacher]


class Contact(Output):
    guardian_id: UUID
    student_id: UUID
    guardian_name: str
    student_name: str
    relationship: str


class Contacts(Output):
    items: list[Contact]


class Thread(Output):
    id: UUID
    student_name: str
    with_name: str
    last_at: datetime
    unread: int


class Threads(Output):
    items: list[Thread]


class Message(Output):
    id: UUID
    mine: bool
    from_name: str
    body: str
    at: datetime
    seen: bool


class Conversation(Output):
    thread: Thread
    messages: list[Message]
    may_write: bool


class MessageWrite(Input):
    body: Said


class FamilyStart(Input):
    teacher_id: UUID
    body: Said


class StaffStart(Input):
    guardian_id: UUID
    student_id: UUID
    body: Said


class Overseen(Output):
    id: UUID
    student_name: str
    guardian_name: str
    teacher_name: str
    last_at: datetime
    messages: int


class OverseenPage(Output):
    items: list[Overseen]
    next_cursor: str | None


class Open(Input):
    reason: Reason
