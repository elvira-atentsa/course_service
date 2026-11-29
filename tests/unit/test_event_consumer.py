from app.integrations.event_consumer import PerformanceEventConsumer


class StubService:
    def __init__(self):
        self.received = []

    def sync_from_event(self, event):
        self.received.append(event)
        return object()


VALID = {
    "event_type": "grade.recorded",
    "course_id": "8f14e45f-ea71-4a2b-9d12-3c8a1f90b112",
    "student_id": "stu-1",
    "score_indicator": 15.5,
    "status_label": "EN_COURS",
    "occurred_at": "2026-11-28T16:30:00Z",
}


def test_valid_event_is_processed():
    svc = StubService()
    assert PerformanceEventConsumer(svc).handle_event(VALID) is True
    assert len(svc.received) == 1


def test_invalid_events_are_discarded_without_exception():
    svc = StubService()
    consumer = PerformanceEventConsumer(svc)
    assert consumer.handle_event({**VALID, "event_type": "autre"}) is False
    assert consumer.handle_event({**VALID, "score_indicator": 99}) is False
    assert consumer.handle_event({"n": "importe quoi"}) is False
    assert svc.received == []
    
from app.core.exceptions import InvalidEventException


class RejectingService:
    def sync_from_event(self, event):
        raise InvalidEventException("Cours inexistant")


def test_rejected_event_returns_false_without_exception():
    assert PerformanceEventConsumer(RejectingService()).handle_event(VALID) is False