from fastapi import FastAPI, HTTPException

app = FastAPI(title="Faux référentiel des enseignants (démo)")

TEACHERS = {
    "tch-001": "Dr. Mballa",
    "tch-002": "Pr. Nkoulou",
    "tch-2026-042": "Dr. Fotso",
}


@app.get("/api/v1/teachers/{teacher_id}")
def get_teacher(teacher_id: str):
    if teacher_id not in TEACHERS:
        raise HTTPException(status_code=404, detail="Enseignant introuvable")
    return {"teacher_id": teacher_id, "name": TEACHERS[teacher_id]}