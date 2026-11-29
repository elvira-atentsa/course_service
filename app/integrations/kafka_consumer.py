import json
import logging
import threading
import time
from collections.abc import Callable

from app.core.config import settings

logger = logging.getLogger("course_service")


class KafkaEventRunner:
    """Boucle de lecture Kafka. Le client est injecté : un faux client suffit
    pour les tests, sans broker."""

    def __init__(
        self,
        consumer,
        handler: Callable[[dict], bool],
        topic: str,
        dlt_publisher: Callable[[bytes | None, bytes, str], None] | None = None,
        poll_timeout: float = 1.0,
        max_attempts: int = 3,
        retry_delay: float = 1.0,
    ):
        self.consumer = consumer
        self.handler = handler
        self.topic = topic
        self.dlt_publisher = dlt_publisher
        self.poll_timeout = poll_timeout
        self.max_attempts = max_attempts
        self.retry_delay = retry_delay
        self._stop = threading.Event()
        
    def stop(self) -> None:
        self._stop.set()

    def run_forever(self) -> None:
        self.consumer.subscribe([self.topic])
        logger.info("Consommateur Kafka démarré (topic %s)", self.topic)
        try:
            while not self._stop.is_set():
                self.poll_once()
        finally:
            self.consumer.close()
            logger.info("Consommateur Kafka arrêté")

    def poll_once(self) -> None:
        msg = self.consumer.poll(self.poll_timeout)
        if msg is None:
            return
        if msg.error():
            logger.warning("Erreur Kafka : %s", msg.error())
            return

        try:
            raw = json.loads(msg.value())
        except (ValueError, TypeError):
            logger.warning("Message illisible envoyé en dead-letter")
            self._send_to_dlt(msg, "JSON illisible")
            self._commit(msg)
            return

        last_error = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                self.handler(raw)
                last_error = None
                break
            except Exception as exc:
                last_error = exc
                logger.exception(
                    "Échec du traitement (tentative %d/%d)", attempt, self.max_attempts
                )
                if attempt < self.max_attempts:
                    time.sleep(self.retry_delay)

        if last_error is not None:
            self._send_to_dlt(msg, f"{type(last_error).__name__}: {last_error}")
        # Offset validé APRÈS traitement (ou après mise en dead-letter)
        self._commit(msg)

    def _send_to_dlt(self, msg, reason: str) -> None:
        if self.dlt_publisher is None:
            return
        try:
            self.dlt_publisher(msg.key(), msg.value(), reason)
        except Exception:
            logger.exception("Échec de publication en dead-letter")

    def _commit(self, msg) -> None:
        self.consumer.commit(message=msg, asynchronous=False)


def process_raw_event(raw: dict) -> bool:
    """Traite un événement avec une session de base dédiée."""
    # Imports locaux : évite de charger toute l'application à l'import du module
    from app.database.session import SessionLocal
    from app.integrations.event_consumer import PerformanceEventConsumer
    from app.repositories.implementations.course_repository import CourseRepository
    from app.repositories.implementations.performance_repository import (
        PerformanceRepository,
    )
    from app.services.performance_service import CoursePerformanceService

    db = SessionLocal()
    try:
        service = CoursePerformanceService(CourseRepository(db), PerformanceRepository(db))
        return PerformanceEventConsumer(service).handle_event(raw)
    finally:
        db.close()


def start_kafka_consumer() -> tuple[KafkaEventRunner, threading.Thread]:
    from confluent_kafka import Consumer, Producer

    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": settings.kafka_group_id,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    producer = Producer({"bootstrap.servers": settings.kafka_bootstrap_servers})

    def publish_to_dlt(key, value, reason):
        producer.produce(
            settings.kafka_dlt_topic,
            key=key,
            value=value,
            headers=[("error", reason.encode()[:500])],
        )
        producer.flush(5)

    runner = KafkaEventRunner(
        consumer, process_raw_event, settings.kafka_topic, dlt_publisher=publish_to_dlt
    )
    thread = threading.Thread(target=runner.run_forever, name="kafka-consumer", daemon=True)
    thread.start()
    return runner, thread