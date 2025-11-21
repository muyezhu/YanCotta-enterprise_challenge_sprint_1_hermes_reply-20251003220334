"""
Event Bus for inter-agent communication in Smart Maintenance SaaS.

This module provides a simple, singleton, in-memory event bus for asynchronous communication
between different components and agents in the system. Events are published by
type and can be subscribed to by multiple handlers.
"""

import asyncio
import traceback
from collections import defaultdict
from typing import Callable, Any, DefaultDict, List, Coroutine
from core.logging_config import get_logger

logger = get_logger(__name__)

class EventBus:
    """
    An asynchronous event bus for decoupled communication between components.
    """

    def __init__(self):
        """Initializes the EventBus and its subscription dictionary."""
        self.subscriptions: DefaultDict[str, List[Callable[..., Coroutine[Any, Any, Any]]]] = defaultdict(list)
        logger.info("EventBus initialized.")

    async def subscribe(self, event_type: str, handler: Callable[..., Coroutine[Any, Any, Any]]):
        """
        Subscribes a handler to a specific event type.
        """
        if not asyncio.iscoroutinefunction(handler):
            logger.warning(f"Handler for '{event_type}' is not a coroutine function.")
        
        self.subscriptions[event_type].append(handler)
        logger.info(f"Handler '{getattr(handler, '__name__', 'unknown')}' subscribed to event '{event_type}'.")

    async def unsubscribe(self, event_type: str, handler: Callable[..., Coroutine[Any, Any, Any]]):
        """
        Unsubscribes a handler from a specific event type.
        """
        if event_type in self.subscriptions:
            try:
                self.subscriptions[event_type].remove(handler)
                logger.info(f"Handler '{getattr(handler, '__name__', 'unknown')}' unsubscribed from event '{event_type}'.")
                if not self.subscriptions[event_type]:
                    del self.subscriptions[event_type]
            except ValueError:
                logger.warning(f"Handler '{getattr(handler, '__name__', 'unknown')}' not found for event '{event_type}'.")
                # Re-raise the error so callers can handle it, as expected by tests.
                raise
        else:
            # To be consistent, if the event_type doesn't exist, it's impossible for the handler to be subscribed.
            raise ValueError(f"Handler not found for event type {event_type}")

    async def publish(self, event_type: str, data: Any = None):
        """
        Publishes an event to all subscribed handlers concurrently.
        """
        if event_type in self.subscriptions:
            handlers = self.subscriptions[event_type]
            logger.info(f"Publishing event '{event_type}' to {len(handlers)} handler(s).")
            
            tasks = [self._safe_execute(handler, data, event_type) for handler in handlers]
            await asyncio.gather(*tasks)
        else:
            logger.debug(f"No subscribers for event '{event_type}'.")

    async def _safe_execute(self, handler: Callable, data: Any, event_type: str):
        """
        Safely executes a single event handler, catching and logging any exceptions.
        """
        try:
            await handler(data)
        except Exception:
            handler_name = getattr(handler, '__name__', 'unknown')
            err_msg = traceback.format_exc()
            logger.error(
                f"Error in event handler '{handler_name}' for event '{event_type}'.\n"
                f"Data: {str(data)[:200]}\n"
                f"Traceback: {err_msg}"
            )

# Create a globally accessible singleton instance of the EventBus.
event_bus = EventBus()