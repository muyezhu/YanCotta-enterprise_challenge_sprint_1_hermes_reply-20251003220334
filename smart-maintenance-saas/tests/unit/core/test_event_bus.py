import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock

from core.events.event_bus import EventBus

# Mark all tests in this file as asyncio
pytestmark = pytest.mark.asyncio


@pytest.fixture
def event_bus():
    """Provides a clean EventBus instance for each test."""
    return EventBus()


async def test_subscribe_and_publish_single_handler(event_bus: EventBus):
    """
    Tests that a single handler can subscribe and is called upon publishing.
    """
    # Create a mock async handler
    mock_handler = AsyncMock()
    event_type = "test_event"
    event_data = {"key": "value"}

    # Subscribe the handler
    await event_bus.subscribe(event_type, mock_handler)

    # Publish the event
    await event_bus.publish(event_type, event_data)

    # Assert that the handler was called exactly once with the correct data
    mock_handler.assert_awaited_once_with(event_data)


async def test_publish_to_multiple_handlers(event_bus: EventBus):
    """
    Tests that all subscribed handlers for an event are called.
    """
    handler1 = AsyncMock()
    handler2 = AsyncMock()
    event_type = "multi_handler_event"
    event_data = {"payload": 123}

    await event_bus.subscribe(event_type, handler1)
    await event_bus.subscribe(event_type, handler2)

    await event_bus.publish(event_type, event_data)

    handler1.assert_awaited_once_with(event_data)
    handler2.assert_awaited_once_with(event_data)


async def test_unsubscribe_handler(event_bus: EventBus):
    """
    Tests that a handler can be successfully unsubscribed.
    """
    mock_handler = AsyncMock()
    event_type = "unsub_event"
    event_data = {"status": "active"}

    await event_bus.subscribe(event_type, mock_handler)
    await event_bus.unsubscribe(event_type, mock_handler)

    await event_bus.publish(event_type, event_data)

    # Assert that the handler was not called after unsubscribing
    mock_handler.assert_not_awaited()


async def test_unsubscribe_nonexistent_handler_raises_error(event_bus: EventBus):
    """
    Tests that attempting to unsubscribe a handler that was never subscribed raises a ValueError.
    """
    mock_handler = AsyncMock()
    event_type = "some_event"
    
    # Subscribe one handler to make sure the event type exists
    await event_bus.subscribe(event_type, AsyncMock())

    # Attempt to unsubscribe a different, non-subscribed handler
    with pytest.raises(ValueError):
        await event_bus.unsubscribe(event_type, mock_handler)


async def test_publish_handles_handler_exceptions_gracefully(event_bus: EventBus, caplog):
    """
    Tests that the EventBus continues to call other handlers even if one fails.
    """
    failing_handler = AsyncMock(side_effect=Exception("Something went wrong!"))
    successful_handler = AsyncMock()
    
    event_type = "error_event"
    event_data = {"id": 42}

    await event_bus.subscribe(event_type, failing_handler)
    await event_bus.subscribe(event_type, successful_handler)

    # The logger should capture the error
    # Mock the logger to check its output
    # caplog.set_level(logging.ERROR)

    await event_bus.publish(event_type, event_data)

    # Assert that the failing handler was called
    failing_handler.assert_awaited_once_with(event_data)
    
    # Assert that the successful handler was also called
    successful_handler.assert_awaited_once_with(event_data)
    
    # Check that an error was logged
    assert "Error in event handler" in caplog.text
    assert "Something went wrong!" in caplog.text


async def test_publish_with_no_subscribers(event_bus: EventBus):
    """
    Tests that publishing an event with no subscribers does not raise an error.
    """
    try:
        await event_bus.publish("no_one_is_listening", {"data": "silent"})
    except Exception as e:
        pytest.fail(f"Publishing with no subscribers raised an exception: {e}")


async def test_unsubscribe_cleans_up_event_type(event_bus: EventBus):
    """
    Tests that the event type key is removed from subscriptions when the last handler is removed.
    """
    handler = AsyncMock()
    event_type = "cleanup_event"

    await event_bus.subscribe(event_type, handler)
    assert event_type in event_bus.subscriptions

    await event_bus.unsubscribe(event_type, handler)
    assert event_type not in event_bus.subscriptions