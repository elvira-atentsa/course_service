import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class PerformanceItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    student_id: str
    score_indicator: Decimal | None
    status_label: str | None
    last_synced_at: datetime


class CoursePerformanceListResponse(BaseModel):
    course_id: uuid.UUID
    items: list[PerformanceItem]

from typing import Literal

from pydantic import Field


class PerformanceEvent(BaseModel):
    event_type: Literal["grade.recorded", "performance.updated"]
    course_id: uuid.UUID
    student_id: str = Field(min_length=1, max_length=64)
    score_indicator: Decimal | None = Field(default=None, ge=0, le=20)
    status_label: str | None = Field(default=None, max_length=30)
    occurred_at: datetime