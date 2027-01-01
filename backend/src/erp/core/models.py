"""Imports every table so that migrations and checks see the complete schema."""

from erp.core import jobs
from erp.core.database import Base
from erp.modules.academics import models as academics
from erp.modules.access import models as access
from erp.modules.attendance import models as attendance
from erp.modules.audit import models as audit
from erp.modules.exams import models as exams
from erp.modules.fees import models as fees
from erp.modules.identity import models as identity
from erp.modules.organizations import models as organizations
from erp.modules.students import models as students

__all__ = [
    "academics",
    "access",
    "attendance",
    "audit",
    "exams",
    "fees",
    "identity",
    "jobs",
    "metadata",
    "organizations",
    "students",
]

metadata = Base.metadata
