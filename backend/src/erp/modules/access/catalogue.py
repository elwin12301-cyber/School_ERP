"""Permission codes and standard roles. See contracts/permissions.md."""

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
        ),
    ),
    "principal": ("Principal", ("school.view", "user.view")),
    "teacher": ("Teacher", ("school.view",)),
    "accountant": ("Accountant", ("school.view",)),
    "transport_staff": ("Transport staff", ("school.view",)),
    "librarian": ("Librarian", ("school.view",)),
    "other_staff": ("Other staff", ("school.view",)),
}
