from orchestrator.domain.events import Event, EventType
from orchestrator.events.bus import EventBus


def make_event() -> Event:
    return Event(EventType.RUN_UPDATED, "r1", {"status": "running"})


def test_subscribers_receive_published_events() -> None:
    bus = EventBus()
    received: list[Event] = []
    bus.subscribe(received.append)
    bus.publish(make_event())
    assert received == [make_event()]


def test_unsubscribe_stops_delivery() -> None:
    bus = EventBus()
    received: list[Event] = []
    unsubscribe = bus.subscribe(received.append)
    unsubscribe()
    unsubscribe()  # idempotent
    bus.publish(make_event())
    assert received == []


def test_failing_subscriber_does_not_block_others() -> None:
    bus = EventBus()
    received: list[Event] = []

    def broken(_: Event) -> None:
        raise RuntimeError("boom")

    bus.subscribe(broken)
    bus.subscribe(received.append)
    bus.publish(make_event())
    assert len(received) == 1
