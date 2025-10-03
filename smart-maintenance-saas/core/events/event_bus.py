"""Event bus utilities for intra-application communication."""

from __future__ import annotations

import asyncio
import inspect
import logging
from typing import Any, Callable, Dict, List

logger = logging.getLogger(__name__)

EventHandler = Callable[[Any], Any]


class EventBus:
    """A lightweight publish/subscribe implementation used by agents.

    The bus executes handlers concurrently using :func:`asyncio.gather`. This
    keeps event handling responsive, but callers should be aware that handlers
    are not executed in a deterministic order. Sequential execution would make
    debugging simpler at the cost of throughput; we opt for concurrency here to
    maximise responsiveness while still isolating handler failures.
    """

    def __init__(self) -> None:
        self._subscribers: Dict[str, List[EventHandler]] = {}
        self._lock = asyncio.Lock()

    async def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """Subscribe a handler to a specific event type."""

        async with self._lock:
            handlers = self._subscribers.setdefault(event_type, [])
            if handler not in handlers:
                handlers.append(handler)
                logger.info("Handler %s subscribed to event '%s'", handler, event_type)

    async def unsubscribe(self, event_type: str, handler: EventHandler) -> bool:
        """Unsubscribe a handler from a specific event type."""

        async with self._lock:
            handlers = self._subscribers.get(event_type)
            if handlers and handler in handlers:
                handlers.remove(handler)
                if not handlers:
                    self._subscribers.pop(event_type, None)
                logger.info("Handler %s unsubscribed from event '%s'", handler, event_type)
                return True
        return False

    async def publish(self, event_type: str, data: Any = None) -> None:
        """Publish an event to all subscribed handlers."""

        async with self._lock:
            handlers = list(self._subscribers.get(event_type, []))

        if not handlers:
            logger.debug("No subscribers for event '%s'", event_type)
            return

        tasks = [
            asyncio.create_task(self._invoke_handler(handler, event_type, data))
            for handler in handlers
        ]

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
            logger.debug(
                "Published event '%s' to %d handlers", event_type, len(tasks)
            )

    async def _invoke_handler(
        self, handler: EventHandler, event_type: str, data: Any
    ) -> None:
        """Call a handler and ensure failures are logged with context."""

        try:
            if inspect.iscoroutinefunction(handler):
                await handler(data)
            else:
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, lambda: handler(data))
        except Exception as exc:  # pragma: no cover - log message validated in tests
            logger.error(
                "Error handling event '%s' with handler %r and data %r: %s",
                event_type,
                handler,
                data,
                exc,
                exc_info=True,
            )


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
