"""
Base Agent Framework for Smart Maintenance SaaS.

This module provides the foundational abstract base class for all specialized agents
in the system. It defines the common interface, lifecycle management, and event
handling capabilities that all agents must implement.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List
from dataclasses import dataclass, field
from datetime import datetime
from core.events.event_bus import EventBus
from core.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class AgentCapability:
    """
    Represents a specific capability of an agent.
    """
    name: str
    description: str
    input_types: List[str] = field(default_factory=list)
    output_types: List[str] = field(default_factory=list)


class BaseAgent(ABC):
    """
    An abstract base class for all agents in the system.
    """

    def __init__(self, agent_id: str, event_bus: EventBus):
        """
        Initializes the BaseAgent.

        Args:
            agent_id (str): A unique identifier for this agent.
            event_bus (EventBus): The system's event bus for communication.
                                    The type hint is a string to avoid circular imports.
        """
        self.agent_id = agent_id
        self.event_bus = event_bus
        self.capabilities: List[AgentCapability] = []
        self.status: str = "initializing"
        logger.info(f"Agent {self.agent_id} initialized.")

    @abstractmethod
    async def process(self, data: Any) -> Any:
        """Main processing logic for the agent. To be implemented by subclasses."""
        pass

    async def start(self):
        """Starts the agent, registers capabilities, and sets status to running."""
        logger.info(f"Agent {self.agent_id} starting...")
        await self.register_capabilities()
        self.status = "running"
        logger.info(f"Agent {self.agent_id} started and is now {self.status}.")

    async def stop(self):
        """Stops the agent and sets status to stopped."""
        logger.info(f"Agent {self.agent_id} stopping...")
        self.status = "stopped"
        logger.info(f"Agent {self.agent_id} is now {self.status}.")

    async def register_capabilities(self):
        """Placeholder method for subclasses to register their specific capabilities."""
        pass

    async def handle_event(self, event_type: str, data: Any):
        """
        Generic event handler. Subclasses can override this.

        Args:
            event_type (str): Event name
            data (Any): The data to pass to each handler subscribed to the event
        """
        logger.info(f"Agent {self.agent_id} received event '{event_type}' with data: {str(data)[:150]}...")

    async def get_health(self) -> Dict[str, Any]:
        """Returns the current health status of the agent."""
        return {
            "agent_id": self.agent_id,
            "status": self.status,
            "timestamp": datetime.utcnow().isoformat(),
            "capabilities": [cap.name for cap in self.capabilities]
        }

    async def _publish_event(self, event_type: str, data: Any):
        """
        Helper method to publish an event via the event bus.

        Args:
            event_type (str): Event name
            data (Any): The data to pass to each handler subscribed to the event
        """
        if self.event_bus:
            # The actual publish call on the event bus is async
            await self.event_bus.publish(event_type, data)
            logger.info(f"Agent {self.agent_id} publishing event '{event_type}'.")
        else:
            logger.warning(f"Agent {self.agent_id}: Event bus not available.")