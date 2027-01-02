"""Conversations between guardians and teachers. See contracts/openapi.yaml."""

from uuid import UUID

from erp.core.paging import Cursor
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.communication import schemas as s
from erp.modules.communication import threads

router = secure_router("Conversations")
family_router = secure_router("Family")
CHILD = "/family/children/{student_id}"


@family_router.get(
    CHILD + "/teachers",
    operation_id="listChildTeachers",
    openapi_extra=allow("guardian"),
    response_model=s.Teachers,
)
def list_child_teachers(ctx: Ctx, student_id: UUID) -> object:
    """Teachers of my child."""
    return threads.teachers(ctx, student_id)


@family_router.get(
    CHILD + "/threads",
    operation_id="listChildThreads",
    openapi_extra=allow("guardian"),
    response_model=s.Threads,
)
def list_child_threads(ctx: Ctx, student_id: UUID) -> object:
    """My conversations."""
    return threads.child_threads(ctx, student_id)


@family_router.post(
    CHILD + "/threads",
    operation_id="startFamilyThread",
    openapi_extra=allow("guardian"),
    response_model=s.Conversation,
)
def start_family_thread(ctx: Ctx, student_id: UUID, body: s.FamilyStart) -> object:
    """Write to a teacher."""
    return threads.start_family(ctx, student_id, body.teacher_id, body.body)


@family_router.get(
    "/family/threads/{thread_id}",
    operation_id="getFamilyThread",
    openapi_extra=allow("guardian"),
    response_model=s.Conversation,
)
def get_family_thread(ctx: Ctx, thread_id: UUID) -> object:
    """One conversation."""
    return threads.family_thread(ctx, thread_id)


@family_router.post(
    "/family/threads/{thread_id}/messages",
    operation_id="writeFamilyMessage",
    openapi_extra=allow("guardian"),
    response_model=s.Conversation,
)
def write_family_message(ctx: Ctx, thread_id: UUID, body: s.MessageWrite) -> object:
    """Reply."""
    return threads.reply_family(ctx, thread_id, body.body)


@router.get(
    "/me/threads",
    operation_id="listMyThreads",
    openapi_extra=allow("session"),
    response_model=s.Threads,
)
def list_my_threads(ctx: Ctx) -> object:
    """My conversations with guardians."""
    return threads.my_threads(ctx)


@router.get(
    "/me/thread-contacts",
    operation_id="listThreadContacts",
    openapi_extra=allow("session"),
    response_model=s.Contacts,
)
def list_thread_contacts(ctx: Ctx) -> object:
    """Guardians of my students."""
    return threads.contacts(ctx)


@router.post(
    "/me/threads",
    operation_id="startTeacherThread",
    openapi_extra=allow("session"),
    response_model=s.Conversation,
)
def start_teacher_thread(ctx: Ctx, body: s.StaffStart) -> object:
    """Write to a guardian."""
    return threads.start_teacher(ctx, body.guardian_id, body.student_id, body.body)


@router.get(
    "/me/threads/{thread_id}",
    operation_id="getMyThread",
    openapi_extra=allow("session"),
    response_model=s.Conversation,
)
def get_my_thread(ctx: Ctx, thread_id: UUID) -> object:
    """One conversation."""
    return threads.my_thread(ctx, thread_id)


@router.post(
    "/me/threads/{thread_id}/messages",
    operation_id="writeTeacherMessage",
    openapi_extra=allow("session"),
    response_model=s.Conversation,
)
def write_teacher_message(ctx: Ctx, thread_id: UUID, body: s.MessageWrite) -> object:
    """Reply."""
    return threads.reply_teacher(ctx, thread_id, body.body)


@router.get(
    "/comm/schools/{school_id}/threads",
    operation_id="listSchoolThreads",
    openapi_extra=allow("message.oversee"),
    response_model=s.OverseenPage,
)
def list_school_threads(ctx: Ctx, school_id: UUID, cursor: Cursor = None) -> object:
    """Who talks with whom."""
    return threads.overseen(ctx, school_id, cursor)


@router.post(
    "/comm/threads/{thread_id}/open",
    operation_id="openThread",
    openapi_extra=allow("message.oversee"),
    response_model=s.Conversation,
)
def open_thread(ctx: Ctx, thread_id: UUID, body: s.Open) -> object:
    """Read with a reason."""
    return threads.open_thread(ctx, thread_id, body.reason)
