"""Base classes and shared definitions for Smart Maintenance SaaS agents."""

from __future__ import annotations

from datetime import datetime
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List

from core.events.event_bus import EventBus

logger = logging.getLogger(__name__)


@dataclass
class AgentCapability:
    """Describes a capability that can be provided by an agent."""

    name: str
    description: str
    input_types: List[str] = field(default_factory=list)
    output_types: List[str] = field(default_factory=list)


class BaseAgent(ABC):
    """Abstract base class that defines the contract for all agents."""

    def __init__(self, agent_id: str, event_bus: EventBus) -> None:
        """Initialise the agent with a unique identifier and event bus instance."""

        self.agent_id = agent_id
        self.event_bus = event_bus
        self.capabilities: List[AgentCapability] = []
        self.status: str = "initializing"
        logger.info("Agent %s initialised with status '%s'", self.agent_id, self.status)

    @abstractmethod
    async def process(self, data: Any) -> Any:
        """Process incoming data and return the result."""

    async def start(self) -> None:
        """Start the agent lifecycle and register its capabilities."""

        logger.info("Starting agent %s", self.agent_id)
        self.status = "running"
        await self.register_capabilities()
        logger.info("Agent %s is now %s", self.agent_id, self.status)

    async def stop(self) -> None:
        """Stop the agent lifecycle."""

        logger.info("Stopping agent %s", self.agent_id)
        self.status = "stopped"
        logger.info("Agent %s is now %s", self.agent_id, self.status)

    async def register_capabilities(self) -> None:
        """Populate :attr:`capabilities` with the agent's capabilities."""

        # Subclasses should append :class:`AgentCapability` instances here.
        return None

    async def handle_event(self, event_type: str, data: Any) -> Any:
        """Handle an incoming event by delegating to :meth:`process`.

        Sub-classes can override this method for specialised handling, but by
        default the event payload is passed directly to :meth:`process`.
        """

        logger.debug(
            "Agent %s received event '%s' with data %r",
            self.agent_id,
            event_type,
            data,
        )
        return await self.process(data)

    async def get_health(self) -> Dict[str, Any]:
        """Return a dictionary with the agent's health information."""

        return {
            "agent_id": self.agent_id,
            "status": self.status,
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def _publish_event(self, event_type: str, data: Any) -> None:
        """Publish an event using the configured :class:`EventBus`."""

        if not self.event_bus:
            logger.warning("Agent %s attempted to publish without an event bus", self.agent_id)
            return

        await self.event_bus.publish(event_type, data)
