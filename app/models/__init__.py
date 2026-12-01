# This file's job is to import every model so that Base.metadata
# knows about all of them before init_db() (or Alembic) runs.
# Each new model we add gets one import line here.
from app.models.department import Department  # noqa: F401
from app.models.employee import Employee  # noqa: F401
from app.models.user import User, UserRole  # noqa: F401
from app.models.compliance_category import ComplianceCategory  # noqa: F401
from app.models.compliance_record import ComplianceRecord  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401