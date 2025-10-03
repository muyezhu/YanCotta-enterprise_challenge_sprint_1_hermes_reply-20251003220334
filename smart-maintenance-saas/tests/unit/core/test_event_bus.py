"""
Unit tests for the EventBus class.

These tests verify the functionality of the EventBus including:
- Publishing and subscribing to events
- Handling multiple handlers for the same event
- Error handling and resilience
- Unsubscribe functionality
- Statistics tracking
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import logging

from core.events.event_bus import EventBus


@pytest.fixture
async def event_bus():
    """Create a fresh EventBus instance for each test."""
    bus = EventBus()
    yield bus
    # Cleanup after test
    await bus.clear_all()


@pytest.fixture
def sample_data():
    """Sample data for testing."""
    return {
        "machine_id": "M123",
        "temperature": 75.5,
        "pressure": 101.3
    }


class TestEventBusSubscribePublish:
    """Test basic subscribe and publish functionality."""
    
    @pytest.mark.asyncio
    async def test_subscribe_and_publish_single_handler(self, event_bus, sample_data):
        """Test subscribing a single handler and publishing an event."""
        # Create a mock async handler
        handler = AsyncMock()
        
        # Subscribe to an event
        await event_bus.subscribe("test.event", handler)
        
        # Publish the event
        await event_bus.publish("test.event", sample_data)
        
        # Verify handler was called with correct data
        handler.assert_called_once_with(sample_data)
    
    @pytest.mark.asyncio
    async def test_multiple_handlers_same_event(self, event_bus, sample_data):
        """Test multiple handlers subscribed to the same event."""
        # Create multiple mock handlers
        handler1 = AsyncMock()
        handler2 = AsyncMock()
        handler3 = AsyncMock()
        
        # Subscribe all handlers to the same event
        await event_bus.subscribe("test.event", handler1)
        await event_bus.subscribe("test.event", handler2)
        await event_bus.subscribe("test.event", handler3)
        
        # Publish the event
        await event_bus.publish("test.event", sample_data)
        
        # Verify all handlers were called
        handler1.assert_called_once_with(sample_data)
        handler2.assert_called_once_with(sample_data)
        handler3.assert_called_once_with(sample_data)
    
    @pytest.mark.asyncio
    async def test_sync_handler(self, event_bus, sample_data):
        """Test that synchronous handlers work correctly."""
        # Create a mock sync handler
        handler = MagicMock()
        
        # Subscribe the sync handler
        await event_bus.subscribe("test.event", handler)
        
        # Publish the event
        await event_bus.publish("test.event", sample_data)
        
        # Small delay to ensure sync handler completes
        await asyncio.sleep(0.1)
        
        # Verify handler was called
        handler.assert_called_once_with(sample_data)
    
    @pytest.mark.asyncio
    async def test_no_subscribers(self, event_bus, sample_data):
        """Test publishing to an event with no subscribers."""
        # This should not raise an error
        await event_bus.publish("no.subscribers", sample_data)
        
        # Verify stats show the event was published
        stats = await event_bus.get_stats()
        assert stats["total_events_published"] == 1
    
    @pytest.mark.asyncio
    async def test_duplicate_subscription_prevention(self, event_bus):
        """Test that duplicate subscriptions are prevented."""
        handler = AsyncMock()
        
        # Subscribe the same handler twice
        await event_bus.subscribe("test.event", handler)
        await event_bus.subscribe("test.event", handler)
        
        # Publish an event
        await event_bus.publish("test.event", {"test": "data"})
        
        # Handler should only be called once
        handler.assert_called_once()


class TestEventBusUnsubscribe:
    """Test unsubscribe functionality."""
    
    @pytest.mark.asyncio
    async def test_unsubscribe_handler(self, event_bus, sample_data):
        """Test unsubscribing a handler."""
        handler = AsyncMock()
        
        # Subscribe and then unsubscribe
        await event_bus.subscribe("test.event", handler)
        result = await event_bus.unsubscribe("test.event", handler)
        
        assert result is True
        
        # Publish event - handler should not be called
        await event_bus.publish("test.event", sample_data)
        handler.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_unsubscribe_nonexistent_handler(self, event_bus):
        """Test unsubscribing a handler that was never subscribed."""
        handler = AsyncMock()
        
        result = await event_bus.unsubscribe("test.event", handler)
        assert result is False
    
    @pytest.mark.asyncio
    async def test_unsubscribe_one_of_multiple(self, event_bus, sample_data):
        """Test unsubscribing one handler when multiple are subscribed."""
        handler1 = AsyncMock()
        handler2 = AsyncMock()
        
        # Subscribe both handlers
        await event_bus.subscribe("test.event", handler1)
        await event_bus.subscribe("test.event", handler2)
        
        # Unsubscribe only handler1
        await event_bus.unsubscribe("test.event", handler1)
        
        # Publish event
        await event_bus.publish("test.event", sample_data)
        
        # Only handler2 should be called
        handler1.assert_not_called()
        handler2.assert_called_once_with(sample_data)


class TestEventBusErrorHandling:
    """Test error handling in the EventBus."""
    
    @pytest.mark.asyncio
    async def test_handler_exception_does_not_affect_others(self, event_bus, sample_data):
        """Test that an exception in one handler doesn't prevent others from running."""
        # Create handlers where one raises an exception
        good_handler1 = AsyncMock()
        bad_handler = AsyncMock(side_effect=Exception("Handler error"))
        good_handler2 = AsyncMock()
        
        # Subscribe all handlers
        await event_bus.subscribe("test.event", good_handler1)
        await event_bus.subscribe("test.event", bad_handler)
        await event_bus.subscribe("test.event", good_handler2)
        
        # Publish event
        await event_bus.publish("test.event", sample_data)
        
        # Good handlers should still be called
        good_handler1.assert_called_once_with(sample_data)
        good_handler2.assert_called_once_with(sample_data)
        bad_handler.assert_called_once_with(sample_data)
        
        # Check stats for error count
        stats = await event_bus.get_stats()
        assert stats["total_handler_errors"] == 1
    
    @pytest.mark.asyncio
    async def test_handler_exception_logging(self, event_bus, sample_data, caplog):
        """Test that handler exceptions are properly logged."""
        error_msg = "Test handler error"
        
        async def failing_handler(data):
            raise ValueError(error_msg)
        
        # Subscribe the failing handler
        await event_bus.subscribe("test.event", failing_handler)
        
        # Publish event
        with caplog.at_level(logging.ERROR):
            await event_bus.publish("test.event", sample_data)
        
        # Check that error was logged
        assert error_msg in caplog.text
        assert "failing_handler" in caplog.text
        assert "test.event" in caplog.text
    
    @pytest.mark.asyncio
    async def test_multiple_handler_exceptions(self, event_bus):
        """Test handling multiple handler exceptions."""
        # Create multiple failing handlers
        handler1 = AsyncMock(side_effect=ValueError("Error 1"))
        handler2 = AsyncMock(side_effect=RuntimeError("Error 2"))
        handler3 = AsyncMock()  # This one succeeds
        
        # Subscribe all handlers
        await event_bus.subscribe("test.event", handler1)
        await event_bus.subscribe("test.event", handler2)
        await event_bus.subscribe("test.event", handler3)
        
        # Publish event
        await event_bus.publish("test.event", {"test": "data"})
        
        # All handlers should be called
        assert handler1.called
        assert handler2.called
        assert handler3.called
        
        # Check error stats
        stats = await event_bus.get_stats()
        assert stats["total_handler_errors"] == 2
        assert stats["total_handlers_called"] == 3


class TestEventBusStatistics:
    """Test statistics tracking functionality."""
    
    @pytest.mark.asyncio
    async def test_get_stats(self, event_bus):
        """Test getting event bus statistics."""
        # Subscribe some handlers
        handler1 = AsyncMock()
        handler2 = AsyncMock()
        
        await event_bus.subscribe("event.type1", handler1)
        await event_bus.subscribe("event.type1", handler2)
        await event_bus.subscribe("event.type2", handler1)
        
        # Publish some events
        await event_bus.publish("event.type1", {"data": 1})
        await event_bus.publish("event.type2", {"data": 2})
        
        # Get stats
        stats = await event_bus.get_stats()
        
        assert stats["total_events_published"] == 2
        assert stats["total_handlers_called"] == 3  # 2 for type1, 1 for type2
        assert stats["total_event_types"] == 2
        assert "event.type1" in stats["event_types"]
        assert "event.type2" in stats["event_types"]
        assert stats["handlers_per_event"]["event.type1"] == 2
        assert stats["handlers_per_event"]["event.type2"] == 1
    
    @pytest.mark.asyncio
    async def test_get_handler_count(self, event_bus):
        """Test getting handler counts."""
        handler1 = AsyncMock()
        handler2 = AsyncMock()
        
        await event_bus.subscribe("event.type1", handler1)
        await event_bus.subscribe("event.type1", handler2)
        await event_bus.subscribe("event.type2", handler1)
        
        # Test specific event type count
        count1 = await event_bus.get_handler_count("event.type1")
        assert count1 == 2
        
        count2 = await event_bus.get_handler_count("event.type2")
        assert count2 == 1
        
        # Test total count
        total = await event_bus.get_handler_count()
        assert total == 3


class TestEventBusClearing:
    """Test clearing functionality."""
    
    @pytest.mark.asyncio
    async def test_clear_event_type(self, event_bus):
        """Test clearing all handlers for a specific event type."""
        handler1 = AsyncMock()
        handler2 = AsyncMock()
        
        await event_bus.subscribe("event.type1", handler1)
        await event_bus.subscribe("event.type1", handler2)
        await event_bus.subscribe("event.type2", handler1)
        
        # Clear type1 handlers
        removed = await event_bus.clear_event_type("event.type1")
        assert removed == 2
        
        # Verify type1 handlers are gone
        await event_bus.publish("event.type1", {"test": "data"})
        handler1.assert_not_called()
        handler2.assert_not_called()
        
        # Verify type2 handler still works
        await event_bus.publish("event.type2", {"test": "data"})
        handler1.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_clear_all(self, event_bus):
        """Test clearing all event subscriptions."""
        handler1 = AsyncMock()
        handler2 = AsyncMock()
        
        await event_bus.subscribe("event.type1", handler1)
        await event_bus.subscribe("event.type2", handler2)
        
        # Clear all
        removed = await event_bus.clear_all()
        assert removed == 2
        
        # Verify no handlers remain
        await event_bus.publish("event.type1", {"test": "data"})
        await event_bus.publish("event.type2", {"test": "data"})
        
        handler1.assert_not_called()
        handler2.assert_not_called()


class TestEventBusConcurrency:
    """Test concurrent operations on the EventBus."""
    
    @pytest.mark.asyncio
    async def test_concurrent_publish(self, event_bus):
        """Test publishing events concurrently."""
        handler = AsyncMock()
        await event_bus.subscribe("test.event", handler)
        
        # Publish multiple events concurrently
        tasks = [
            event_bus.publish("test.event", {"id": i})
            for i in range(10)
        ]
        await asyncio.gather(*tasks)
        
        # Handler should be called 10 times
        assert handler.call_count == 10
    
    @pytest.mark.asyncio
    async def test_concurrent_subscribe(self, event_bus):
        """Test subscribing handlers concurrently."""
        handlers = [AsyncMock() for _ in range(10)]
        
        # Subscribe handlers concurrently
        tasks = [
            event_bus.subscribe("test.event", handler)
            for handler in handlers
        ]
        await asyncio.gather(*tasks)
        
        # Publish an event
        await event_bus.publish("test.event", {"test": "data"})
        
        # All handlers should be called
        for handler in handlers:
            handler.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_handler_execution_is_concurrent(self, event_bus):
        """Test that handlers for a single event execute concurrently."""
        execution_order = []
        
        async def slow_handler1(data):
            execution_order.append("handler1_start")
            await asyncio.sleep(0.1)
            execution_order.append("handler1_end")
        
        async def slow_handler2(data):
            execution_order.append("handler2_start")
            await asyncio.sleep(0.05)
            execution_order.append("handler2_end")
        
        await event_bus.subscribe("test.event", slow_handler1)
        await event_bus.subscribe("test.event", slow_handler2)
        
        # Publish event
        await event_bus.publish("test.event", {})
        
        # If handlers run concurrently, handler2 should finish before handler1
        assert execution_order == [
            "handler1_start",
            "handler2_start",
            "handler2_end",
            "handler1_end"
        ]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])