import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.course import CourseStatus


class CourseCreate(BaseModel):
    code: str = Field(min_length=2, max_length=20, examples=["INF4057"])
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    level: str | None = Field(default=None, max_length=20, examples=["M1"])
    credits: int = Field(gt=0)
    hours: int = Field(gt=0)
    capacity: int | None = Field(default=None, gt=0)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        v = v.strip().upper()
        if not v.isalnum():
            raise ValueError("Le code doit contenir uniquement des lettres et des chiffres.")
        return v

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("L'intitulé ne peut pas être vide.")
        return v


class CourseUpdate(BaseModel):
    """Modification partielle (PATCH) : tous les champs sont optionnels."""

    code: str | None = Field(default=None, min_length=2, max_length=20)
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    level: str | None = Field(default=None, max_length=20)
    credits: int | None = Field(default=None, gt=0)
    hours: int | None = Field(default=None, gt=0)
    capacity: int | None = Field(default=None, gt=0)
    status: CourseStatus | None = None

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().upper()
        if not v.isalnum():
            raise ValueError("Le code doit contenir uniquement des lettres et des chiffres.")
        return v


class TeacherAssignmentRequest(BaseModel):
    teacher_id: str = Field(min_length=1, max_length=64, examples=["tch-2026-042"])


class CourseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    title: str
    description: str | None
    level: str | None
    credits: int
    hours: int
    capacity: int | None
    status: CourseStatus
    teacher_id: str | None
    created_at: datetime
    updated_at: datetime


class CourseListResponse(BaseModel):
    items: list[CourseResponse]
    total: int
    skip: int
    limit: int


class CourseSummaryResponse(BaseModel):
    """Résumé léger pour les autres microservices (UC7)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    status: CourseStatus
    credits: int
    capacity: int | None
    teacher_id: str | None
    
from typing import Any


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: Any | None = None