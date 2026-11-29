import argparse
import json
from datetime import datetime, timezone

from confluent_kafka import Producer

p = argparse.ArgumentParser()
p.add_argument("course_id")
p.add_argument("student_id")
p.add_argument("score", type=float)
p.add_argument("--status", default="EN_COURS")
p.add_argument("--bootstrap", default="localhost:9092")
p.add_argument("--topic", default="grading.events")
a = p.parse_args()

event = {
    "event_type": "grade.recorded",
    "course_id": a.course_id,
    "student_id": a.student_id,
    "score_indicator": a.score,
    "status_label": a.status,
    "occurred_at": datetime.now(timezone.utc).isoformat(),
}

producer = Producer({"bootstrap.servers": a.bootstrap})
producer.produce(
    a.topic,
    key=f"{a.course_id}:{a.student_id}",  # même clé = même partition = ordre préservé
    value=json.dumps(event).encode(),
)
remaining = producer.flush(10)
print("Événement envoyé." if remaining == 0 else "Échec : broker injoignable.")