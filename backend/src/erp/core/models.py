"""Imports every table so that migrations and checks see the complete schema."""

from erp.core import jobs
from erp.core.database import Base
from erp.modules.access import models as access
from erp.modules.audit import models as audit
from erp.modules.identity import models as identity
from erp.modules.organizations import models as organizations

__all__ = ["access", "audit", "identity", "jobs", "metadata", "organizations"]

metadata = Base.metadata
