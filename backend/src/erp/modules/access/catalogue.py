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
)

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
        ),
    ),
    "principal": (
        "Principal",
        ("school.view", "user.view", "academic.view", "teaching.view", "teaching.assign"),
    ),
    "teacher": ("Teacher", ("school.view", "academic.view")),
    "accountant": ("Accountant", ("school.view", "academic.view")),
    "transport_staff": ("Transport staff", ("school.view", "academic.view")),
    "librarian": ("Librarian", ("school.view", "academic.view")),
    "other_staff": ("Other staff", ("school.view", "academic.view")),
}
