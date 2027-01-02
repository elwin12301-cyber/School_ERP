"""Imports every table so that migrations and checks see the complete schema."""

from erp.core import jobs
from erp.core.database import Base
from erp.modules.academics import models as academics
from erp.modules.access import models as access
from erp.modules.admissions import models as admissions
from erp.modules.attendance import models as attendance
from erp.modules.audit import models as audit
from erp.modules.communication import models as communication
from erp.modules.exams import models as exams
from erp.modules.fees import models as fees
from erp.modules.hr import models as hr
from erp.modules.identity import models as identity
from erp.modules.library import models as library
from erp.modules.organizations import models as organizations
from erp.modules.payments import models as payments
from erp.modules.portal import models as portal
from erp.modules.students import models as students
from erp.modules.transport import models as transport

__all__ = [
    "academics",
    "access",
    "admissions",
    "attendance",
    "audit",
    "communication",
    "exams",
    "fees",
    "hr",
    "identity",
    "jobs",
    "library",
    "metadata",
    "organizations",
    "payments",
    "portal",
    "students",
    "transport",
]

metadata = Base.metadata
