"""
app/models/audit_log.py

AuditLog is the accountability backbone from Phase 3 / Phase 15:
every meaningful change in the system (who changed what, on which
record, from what old value to what new value, and when) gets one row
here. This table is append-only by convention — the application layer
(Phase 15) will never expose an "edit" or "delete" action for audit
rows, only "create" and "read".

We're only defining the shape here in Phase 6. The actual logic that
WRITES to this table on every change happens in Phase 15.
"""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import String, DateTime, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.user import User


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    # Who made the change. Nullable so system-generated events (e.g. an
    # automated import in Phase 14) can still be logged without a human
    # user attached.
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    user: Mapped["User | None"] = relationship()

    # What kind of entity changed, e.g. "Employee", "ComplianceRecord".
    # Stored as plain text rather than a foreign key, on purpose — an
    # audit row has to remain readable even if the referenced entity
    # (and its table) is later restructured or the specific row is
    # gone. The audit trail must outlive the data it describes.
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)

    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)

    # "create" | "update" | "delete_attempt" | "deactivate", etc. —
    # kept as free text rather than an Enum since Phase 15 may need to
    # add new action types without a schema migration.
    action: Mapped[str] = mapped_column(String(50), nullable=False)

    field_changed: Mapped[str | None] = mapped_column(String(100), nullable=True)
    old_value: Mapped[str | None] = mapped_column(String(500), nullable=True)
    new_value: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # SAST timestamp per Phase 15's explicit requirement. We store UTC
    # here (consistent with every other model) and convert to SAST
    # only at display time in the UI — storing local time directly
    # would break comparisons/sorting across a daylight-saving change
    # or if the app is ever used outside South Africa.
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    def __repr__(self) -> str:
        return (
            f"<AuditLog id={self.id} entity={self.entity_type}:{self.entity_id} "
            f"action={self.action!r}>"
        )