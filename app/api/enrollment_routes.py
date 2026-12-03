from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.session import get_db

router = APIRouter(tags=["Enrollment Integration"])

# Compteur en mémoire de secours si la colonne de capacité n'existe pas dans la table courses
_SEAT_RESERVATIONS: dict[str, int] = {}


def _fetch_course_row(db: Session, course_id: UUID):
    # Adapte le nom de table/colonnes si différent dans course_db
    row = db.execute(
        text("SELECT * FROM courses WHERE id = :cid"),
        {"cid": str(course_id)},
    ).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Cours introuvable")
    return dict(row)


@router.get("/api/courses/{course_id}/availability")
def get_course_availability(
    course_id: UUID,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
):
    row = _fetch_course_row(db, course_id)
    title = row.get("title") or row.get("name") or str(course_id)
    max_cap = int(
        row.get("max_capacity")
        or row.get("capacity")
        or row.get("max_students")
        or 50
    )
    enrolled = int(
        row.get("enrolled_count")
        if row.get("enrolled_count") is not None
        else _SEAT_RESERVATIONS.get(str(course_id), 0)
    )
    available = max(0, max_cap - enrolled)
    return {
        "course_id": str(course_id),
        "title": title,
        "max_capacity": max_cap,
        "enrolled_count": enrolled,
        "available_seats": available,
        "is_configured": True,
    }


@router.post("/api/courses/{course_id}/reserve-seat")
def reserve_course_seat(
    course_id: UUID,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
):
    row = _fetch_course_row(db, course_id)
    max_cap = int(
        row.get("max_capacity")
        or row.get("capacity")
        or row.get("max_students")
        or 50
    )
    key = str(course_id)
    current = int(
        row.get("enrolled_count")
        if row.get("enrolled_count") is not None
        else _SEAT_RESERVATIONS.get(key, 0)
    )
    if current >= max_cap:
        raise HTTPException(status_code=409, detail="Aucune place disponible")
    current += 1
    _SEAT_RESERVATIONS[key] = current
    return {"status": "reserved", "course_id": key, "enrolled_count": current}


@router.post("/api/courses/{course_id}/release-seat")
def release_course_seat(
    course_id: UUID,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
):
    _fetch_course_row(db, course_id)
    key = str(course_id)
    current = max(0, _SEAT_RESERVATIONS.get(key, 0) - 1)
    _SEAT_RESERVATIONS[key] = current
    return {"status": "released", "course_id": key, "enrolled_count": current}
