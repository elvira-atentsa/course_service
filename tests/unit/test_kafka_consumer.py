import json

from app.integrations.kafka_consumer import KafkaEventRunner

TOPIC = "grading.events"


class FakeMsg:
    def __init__(self, value=b"{}", error=None):
        self._value, self._error = value, error

    def value(self):
        return self._value

    def error(self):
        return self._error


class FakeConsumer:
    def __init__(self, messages=()):
        self.queue = list(messages)
        self.commits = []
        self.subscribed = None
        self.closed = False
        self.on_empty = None

    def subscribe(self, topics):
        self.subscribed = topics

    def poll(self, timeout):
        if self.queue:
            return self.queue.pop(0)
        if self.on_empty:
            self.on_empty()
        return None

    def commit(self, message=None, asynchronous=True):
        self.commits.append(message)

    def close(self):
        self.closed = True


def make_runner(messages, handler, dlt=None, **kw):
    consumer = FakeConsumer(messages)
    runner = KafkaEventRunner(
        consumer, handler, TOPIC, dlt_publisher=dlt, retry_delay=0, **kw
    )
    return runner, consumer

def test_valid_message_is_handled_then_committed():
    received = []
    msg = FakeMsg(json.dumps({"a": 1}).encode())
    runner, consumer = make_runner([msg], lambda raw: received.append(raw) or True)
    runner.poll_once()
    assert received == [{"a": 1}]
    assert consumer.commits == [msg]


def test_invalid_json_is_skipped_but_committed():
    received = []
    msg = FakeMsg(b"pas du json")
    runner, consumer = make_runner([msg], received.append)
    runner.poll_once()
    assert received == []
    assert consumer.commits == [msg]


def test_empty_poll_does_nothing():
    runner, consumer = make_runner([], lambda raw: True)
    runner.poll_once()
    assert consumer.commits == []


def test_kafka_error_message_is_not_handled_nor_committed():
    received = []
    runner, consumer = make_runner([FakeMsg(error="broker down")], received.append)
    runner.poll_once()
    assert received == [] and consumer.commits == []


def test_transient_failure_is_retried():
    calls = {"n": 0}

    def flaky(raw):
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("base indisponible")
        return True

    msg = FakeMsg(b'{"a": 1}')
    runner, consumer = make_runner([msg], flaky)
    runner.poll_once()
    assert calls["n"] == 3
    assert consumer.commits == [msg]


def test_permanent_failure_gives_up_after_max_attempts():
    calls = {"n": 0}

    def always_fails(raw):
        calls["n"] += 1
        raise RuntimeError("boom")

    msg = FakeMsg(b'{"a": 1}')
    runner, consumer = make_runner([msg], always_fails, max_attempts=3)
    runner.poll_once()
    assert calls["n"] == 3
    assert consumer.commits == [msg]


def test_run_forever_subscribes_and_closes_on_stop():
    runner, consumer = make_runner([], lambda raw: True)
    consumer.on_empty = runner.stop
    runner.run_forever()
    assert consumer.subscribed == [TOPIC]
    assert consumer.closed is True
    
def test_permanent_failure_goes_to_dead_letter():
    sent = []
    msg = FakeMsg(b'{"a": 1}')
    msg.key = lambda: b"k"

    def always_fails(raw):
        raise RuntimeError("base indisponible")

    runner, consumer = make_runner(
        [msg], always_fails, dlt=lambda k, v, r: sent.append((k, v, r)), max_attempts=2
    )
    runner.poll_once()
    assert len(sent) == 1
    assert sent[0][1] == b'{"a": 1}'
    assert "base indisponible" in sent[0][2]
    assert consumer.commits == [msg]


def test_invalid_json_goes_to_dead_letter():
    sent = []
    msg = FakeMsg(b"pas du json")
    msg.key = lambda: None
    runner, consumer = make_runner(
        [msg], lambda raw: True, dlt=lambda k, v, r: sent.append(r)
    )
    runner.poll_once()
    assert sent == ["JSON illisible"]
    assert consumer.commits == [msg]


def test_dead_letter_failure_does_not_block_commit():
    msg = FakeMsg(b"pas du json")
    msg.key = lambda: None

    def broken_dlt(k, v, r):
        raise RuntimeError("broker down")

    runner, consumer = make_runner([msg], lambda raw: True, dlt=broken_dlt)
    runner.poll_once()
    assert consumer.commits == [msg]