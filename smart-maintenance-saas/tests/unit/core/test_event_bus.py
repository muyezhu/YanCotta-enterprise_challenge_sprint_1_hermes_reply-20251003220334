import pytest

from core.events.event_bus import EventBus


@pytest.mark.asyncio
async def test_subscribe_and_publish_invokes_handlers():
    bus = EventBus()
    received = []

    async def handler(data):
        received.append(data)

    await bus.subscribe("test.event", handler)
    await bus.publish("test.event", {"value": 1})

    assert received == [{"value": 1}]


@pytest.mark.asyncio
async def test_multiple_handlers_receive_event():
    bus = EventBus()
    order = []

    async def handler_one(data):
        order.append(("one", data))

    async def handler_two(data):
        order.append(("two", data))

    await bus.subscribe("test.event", handler_one)
    await bus.subscribe("test.event", handler_two)

    await bus.publish("test.event", 5)

    assert ("one", 5) in order
    assert ("two", 5) in order


@pytest.mark.asyncio
async def test_unsubscribe_removes_handler():
    bus = EventBus()
    received = []

    async def handler(data):
        received.append(data)

    await bus.subscribe("test.event", handler)
    removed = await bus.unsubscribe("test.event", handler)
    await bus.publish("test.event", "payload")

    assert removed is True
    assert received == []


@pytest.mark.asyncio
async def test_publish_handles_handler_exceptions():
    bus = EventBus()
    processed = []

    async def failing_handler(data):
        raise RuntimeError("boom")

    async def succeeding_handler(data):
        processed.append(data)

    await bus.subscribe("test.event", failing_handler)
    await bus.subscribe("test.event", succeeding_handler)

    await bus.publish("test.event", {"ok": True})

    assert processed == [{"ok": True}]
