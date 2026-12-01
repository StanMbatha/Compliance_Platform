# Each repository gets one import line here, same pattern as
# app/models/__init__.py.

from app.repositories.department_repository import department_repository  # noqa: F401
from app.repositories.employee_repository import employee_repository  # noqa: F401
from app.repositories.user_repository import user_repository  # noqa: F401
from app.repositories.compliance_category_repository import compliance_category_repository  # noqa: F401
from app.repositories.compliance_record_repository import compliance_record_repository  # noqa: F401
from app.repositories.audit_log_repository import audit_log_repository  # noqa: F401