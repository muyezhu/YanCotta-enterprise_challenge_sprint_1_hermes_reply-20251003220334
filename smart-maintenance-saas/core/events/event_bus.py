"""
Event Bus for inter-agent communication in Smart Maintenance SaaS.

This module provides a simple, in-memory event bus for asynchronous communication
between different components and agents in the system. Events are published by
type and can be subscribed to by multiple handlers.
"""

import asyncio
import inspect
import logging
import traceback
from typing import Any, Callable, Dict, List, Union, Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Type alias for event handlers
EventHandler = Callable[[Any], Any]


class EventBus:
    """
    A simple in-memory event bus for asynchronous inter-agent communication.
    
    This implementation supports:
    - Subscribing handlers to specific event types
    - Publishing events to all subscribed handlers
    - Concurrent handler execution with asyncio.gather
    - Comprehensive error handling and logging
    - Thread-safe operations with asyncio locks
    
    Future enhancements will include Redis/Kafka integration.
    
    Concurrency Strategy:
    - Handlers for a single event are executed concurrently using asyncio.gather
    - This maximizes throughput for independent handlers
    - Exceptions in one handler don't affect others
    - Trade-off: Order of handler execution is not guaranteed
    """
    
    def __init__(self):
        """Initialize the EventBus with an empty subscribers dictionary."""
        self._subscribers: Dict[str, List[EventHandler]] = {}
        self._lock = asyncio.Lock()
        self._stats = {
            "total_events_published": 0,
            "total_handlers_called": 0,
            "total_handler_errors": 0
        }
    
    async def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """
        Subscribe a handler to a specific event type.
        
        Args:
            event_type: The type of event to subscribe to (string identifier)
            handler: Callable that will be invoked when the event is published
        """
        async with self._lock:
            if event_type not in self._subscribers:
                self._subscribers[event_type] = []
            
            # Avoid duplicate subscriptions
            if handler not in self._subscribers[event_type]:
                self._subscribers[event_type].append(handler)
                logger.info(f"Handler subscribed to event type: {event_type}")
    
    async def unsubscribe(self, event_type: str, handler: EventHandler) -> bool:
        """
        Unsubscribe a handler from a specific event type.
        
        Args:
            event_type: The type of event to unsubscribe from
            handler: The handler to remove from subscribers
            
        Returns:
            bool: True if handler was removed, False otherwise
        """
        async with self._lock:
            if event_type in self._subscribers and handler in self._subscribers[event_type]:
                self._subscribers[event_type].remove(handler)
                logger.info(f"Handler unsubscribed from event type: {event_type}")
                return True
            return False
    
    async def publish(self, event_type: str, data: Any = None) -> None:
        """
        Publish an event to all subscribed handlers.
        
        Handlers are executed concurrently using asyncio.gather. If any handler
        raises an exception, it is logged but does not prevent other handlers
        from executing.
        
        Args:
            event_type: The type of event being published
            data: The event data to be passed to handlers
        """
        # Count the event as published even if no subscribers
        self._stats["total_events_published"] += 1
        
        if event_type not in self._subscribers:
            logger.debug(f"No subscribers found for event type: {event_type}")
            return
        
        # Get handlers while holding the lock, then release for execution
        handlers = []
        async with self._lock:
            handlers = self._subscribers[event_type].copy()
        
        if not handlers:
            logger.debug(f"No active handlers for event type: {event_type}")
            return
        
        # Create tasks for all handlers with proper error tracking
        tasks = []
        handler_names = []
        for handler in handlers:
            task = asyncio.create_task(self._call_handler(handler, event_type, data))
            tasks.append(task)
            handler_names.append(getattr(handler, '__name__', str(handler)))
        
        # Wait for all handlers to complete, capturing exceptions
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Update statistics for handlers called
        self._stats["total_handlers_called"] += len(tasks)
        
        # Log results summary
        successful = sum(1 for r in results if not isinstance(r, Exception))
        failed = len(results) - successful
        
        if failed > 0:
            self._stats["total_handler_errors"] += failed
            logger.warning(
                f"Event '{event_type}' published to {len(tasks)} handlers: "
                f"{successful} successful, {failed} failed"
            )
            # Log individual failures
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(
                        f"Handler '{handler_names[i]}' failed for event '{event_type}': "
                        f"{str(result)}"
                    )
        else:
            logger.debug(f"Event '{event_type}' successfully published to {len(tasks)} handlers")
    
    async def _call_handler(self, handler: EventHandler, event_type: str, data: Any) -> None:
        """
        Call a handler with the given data, handling async and sync functions appropriately.
        
        This method ensures robust error handling with comprehensive logging including
        event type, data preview, and full traceback for debugging.
        
        Args:
            handler: The handler function to call
            event_type: The type of event being handled (for logging)
            data: The data to pass to the handler
        """
        handler_name = getattr(handler, '__name__', str(handler))
        
        try:
            if inspect.iscoroutinefunction(handler):
                # Handler is async, await it
                await handler(data)
            else:
                # Handler is sync, run in thread pool to avoid blocking
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, lambda: handler(data))
        except Exception as e:
            # Create a data preview for logging (truncate if too long)
            data_preview = str(data)[:200] if data else "None"
            if len(str(data)) > 200:
                data_preview += "... (truncated)"
            
            # Log comprehensive error information
            logger.error(
                f"Error in event handler '{handler_name}' for event '{event_type}':\n"
                f"  Handler: {handler_name}\n"
                f"  Event Type: {event_type}\n"
                f"  Data Preview: {data_preview}\n"
                f"  Error: {str(e)}\n"
                f"  Traceback:\n{traceback.format_exc()}"
            )
            
            # Re-raise the exception so gather() can capture it
            raise
    
    async def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the event bus usage.
        
        Returns:
            Dictionary containing event bus statistics
        """
        async with self._lock:
            return {
                **self._stats,
                "total_event_types": len(self._subscribers),
                "event_types": list(self._subscribers.keys()),
                "handlers_per_event": {
                    event_type: len(handlers)
                    for event_type, handlers in self._subscribers.items()
                }
            }
    
    async def clear_event_type(self, event_type: str) -> int:
        """
        Clear all handlers for a specific event type.
        
        Args:
            event_type: The event type to clear handlers for
            
        Returns:
            Number of handlers that were removed
        """
        async with self._lock:
            if event_type in self._subscribers:
                count = len(self._subscribers[event_type])
                del self._subscribers[event_type]
                logger.info(f"Cleared {count} handlers for event type: {event_type}")
                return count
            return 0
    
    async def clear_all(self) -> int:
        """
        Clear all event subscriptions.
        
        Returns:
            Total number of handlers that were removed
        """
        async with self._lock:
            total = sum(len(handlers) for handlers in self._subscribers.values())
            self._subscribers.clear()
            logger.warning(f"Cleared all {total} event handlers from event bus")
            return total
    
    async def get_handler_count(self, event_type: Optional[str] = None) -> int:
        """
        Get the count of handlers for a specific event type or all events.
        
        Args:
            event_type: Optional event type to get count for. If None, returns total.
            
        Returns:
            Number of handlers
        """
        async with self._lock:
            if event_type:
                return len(self._subscribers.get(event_type, []))
            else:
                return sum(len(handlers) for handlers in self._subscribers.values())


# Singleton instance for application-wide use
event_bus = EventBus()


# Example usage
async def example_usage():
    """Example demonstrating how to use the EventBus."""
    # Example handler functions
    async def async_handler(data):
        print(f"Async handler received: {data}")
    
    def sync_handler(data):
        print(f"Sync handler received: {data}")
    
    # Subscribe handlers to events
    await event_bus.subscribe("maintenance.alert", async_handler)
    await event_bus.subscribe("maintenance.alert", sync_handler)
    await event_bus.subscribe("sensor.data", sync_handler)
    
    # Publish events
    await event_bus.publish("maintenance.alert", {"machine_id": "M123", "severity": "high"})
    await event_bus.publish("sensor.data", {"machine_id": "M123", "temperature": 85.6})
    
    # Unsubscribe a handler
    await event_bus.unsubscribe("maintenance.alert", sync_handler)


if __name__ == "__main__":
    # Run the example
    asyncio.run(example_usage())
