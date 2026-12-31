"""Permission codes and standard roles. See contracts/permissions.md of each feature."""

ORGANIZATION_ADMINISTRATOR = "organization_administrator"
PLATFORM_ADMINISTRATOR = "platform_administrator"

CUSTOMER_PERMISSIONS = (
    "organization.view",
    "organization.update",
    "school.view",
    "school.manage",
    "campus.manage",
    "user.view",
    "user.invite",
    "user.manage",
    "user.reset_access",
    "role.view",
    "role.manage",
    "role.assign",
    "audit.view",
    "academic.view",
    "academic.manage",
    "academic.reopen",
    "section.manage",
    "teaching.view",
    "teaching.assign",
    "student.view",
    "student.view_all",
    "student.view_personal",
    "student.view_contacts",
    "student.view_restricted",
    "student.manage",
    "student.enrol",
    "student.import",
    "student.export",
    "student.settings",
)

STUDENT_PERMISSIONS = tuple(c for c in CUSTOMER_PERMISSIONS if c.startswith("student."))

STANDARD_ROLES: dict[str, tuple[str, tuple[str, ...]]] = {
    ORGANIZATION_ADMINISTRATOR: ("Organization administrator", CUSTOMER_PERMISSIONS),
    "school_administrator": (
        "School administrator",
        (
            "school.view",
            "campus.manage",
            "user.view",
            "user.invite",
            "user.manage",
            "user.reset_access",
            "role.view",
            "role.assign",
            "audit.view",
            "academic.view",
            "academic.manage",
            "section.manage",
            "teaching.view",
            "teaching.assign",
            *STUDENT_PERMISSIONS,
        ),
    ),
    "principal": (
        "Principal",
        (
            "school.view",
            "user.view",
            "academic.view",
            "teaching.view",
            "teaching.assign",
            "student.view",
            "student.view_all",
            "student.view_personal",
            "student.view_contacts",
            "student.view_restricted",
        ),
    ),
    "teacher": ("Teacher", ("school.view", "academic.view", "student.view")),
    "accountant": (
        "Accountant",
        (
            "school.view",
            "academic.view",
            "student.view",
            "student.view_all",
            "student.view_contacts",
        ),
    ),
    "transport_staff": ("Transport staff", ("school.view", "academic.view")),
    "librarian": ("Librarian", ("school.view", "academic.view")),
    "other_staff": ("Other staff", ("school.view", "academic.view")),
}
