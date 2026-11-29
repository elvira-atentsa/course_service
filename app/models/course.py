import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, Enum, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CourseStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("credits > 0", name="ck_course_credits_positive"),
        CheckConstraint("hours > 0", name="ck_course_hours_positive"),
        CheckConstraint(
            "capacity IS NULL OR capacity > 0", name="ck_course_capacity_positive"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    level: Mapped[str | None] = mapped_column(String(20), index=True, nullable=True)
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    hours: Mapped[int] = mapped_column(Integer, nullable=False)
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[CourseStatus] = mapped_column(
        Enum(CourseStatus, name="course_status"),
        nullable=False,
        default=CourseStatus.ACTIVE,
    )
    teacher_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    performances: Mapped[list["CoursePerformance"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )

    # --- Comportements du domaine (cf. diagramme de classes 4.1) ---

    def assign_teacher(self, teacher_id: str) -> None:
        """Met à jour l'affectation locale. La validation du teacher_id
        (appel au référentiel) est faite par la couche service."""
        self.teacher_id = teacher_id

    def update_details(
        self,
        title: str | None = None,
        description: str | None = None,
        level: str | None = None,
        credits: int | None = None,
        hours: int | None = None,
        capacity: int | None = None,
    ) -> None:
        """Modification partielle : seuls les champs fournis changent."""
        if title is not None:
            self.title = title
        if description is not None:
            self.description = description
        if level is not None:
            self.level = level
        if credits is not None:
            self.credits = credits
        if hours is not None:
            self.hours = hours
        if capacity is not None:
            self.capacity = capacity

    def activate(self) -> None:
        self.status = CourseStatus.ACTIVE

    def deactivate(self) -> None:
        self.status = CourseStatus.INACTIVE