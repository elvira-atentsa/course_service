import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.course import Course, utcnow


class CoursePerformance(Base):
    __tablename__ = "course_performances"
    __table_args__ = (
        # Clé composite pour l'idempotence des événements (UC6)
        UniqueConstraint("course_id", "student_id", name="uq_course_student"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    course_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    score_indicator: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    status_label: Mapped[str | None] = mapped_column(String(30), nullable=True)
    last_synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    course: Mapped[Course] = relationship(back_populates="performances")

    def sync_indicator(
        self,
        score_indicator: Decimal | None,
        status_label: str | None,
        synced_at: datetime,
    ) -> None:
        self.score_indicator = score_indicator
        self.status_label = status_label
        self.last_synced_at = synced_at