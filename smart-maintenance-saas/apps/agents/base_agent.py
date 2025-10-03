"""
Base Agent Framework for Smart Maintenance SaaS.

This module provides the foundational abstract base class for all specialized agents
in the system. It defines the common interface, lifecycle management, and event
handling capabilities that all agents must implement.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
import logging

from core.events.event_bus import EventBus

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class AgentCapability:
    """
    Represents a capability that an agent can perform.
    
    Attributes:
        name: The name of the capability (e.g., "data_validation")
        description: Human-readable description of what the capability does
        input_types: List of expected input data types this capability accepts
        output_types: List of data types this capability produces
    """
    name: str
    description: str
    input_types: List[str] = field(default_factory=list)
    output_types: List[str] = field(default_factory=list)


class BaseAgent(ABC):
    """
    Abstract base class for all agents in the Smart Maintenance system.
    
    This class provides:
    - Common initialization and lifecycle management
    - Event bus integration for inter-agent communication
    - Capability registration and discovery
    - Health monitoring
    
    Subclasses must implement the `process` method to define their specific
    processing logic.
    """
    
    def __init__(self, agent_id: str, event_bus: EventBus):
        """
        Initialize a new agent instance.
        
        Args:
            agent_id: Unique identifier for this agent instance
            event_bus: EventBus instance for publishing and subscribing to events
        """
        self.agent_id = agent_id
        self.event_bus = event_bus
        self.capabilities: List[AgentCapability] = []
        self.status: str = "initializing"  # Options: initializing, running, stopped, error
        logger.info(f"Agent {self.agent_id} initialized with status: {self.status}")
    
    @abstractmethod
    async def process(self, data: Any) -> Any:
        """
        Main processing logic for the agent.
        
        This method must be implemented by all subclasses to define their
        specific data processing behavior.
        
        Args:
            data: Input data to be processed by the agent
            
        Returns:
            Processed result data
        """
        pass
    
    async def start(self):
        """
        Start the agent and prepare it for operation.
        
        This method:
        1. Registers the agent's capabilities
        2. Sets the status to "running"
        3. Can be extended by subclasses to subscribe to specific events
        """
        logger.info(f"Agent {self.agent_id} starting...")
        try:
            await self.register_capabilities()
            self.status = "running"
            logger.info(f"Agent {self.agent_id} started successfully. Status: {self.status}")
            
            # Publish agent status update event
            await self._publish_event(
                "agent.status.update",
                {
                    "agent_id": self.agent_id,
                    "status": self.status,
                    "message": f"Agent {self.agent_id} has started",
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
        except Exception as e:
            self.status = "error"
            logger.error(f"Agent {self.agent_id} failed to start: {str(e)}")
            raise
    
    async def stop(self):
        """
        Stop the agent and clean up resources.
        
        This method:
        1. Sets the status to "stopped"
        2. Can be extended by subclasses to unsubscribe from events or perform cleanup
        """
        logger.info(f"Agent {self.agent_id} stopping...")
        self.status = "stopped"
        logger.info(f"Agent {self.agent_id} stopped. Status: {self.status}")
        
        # Publish agent status update event
        await self._publish_event(
            "agent.status.update",
            {
                "agent_id": self.agent_id,
                "status": self.status,
                "message": f"Agent {self.agent_id} has stopped",
                "timestamp": datetime.utcnow().isoformat()
            }
        )
    
    async def register_capabilities(self):
        """
        Register the agent's specific capabilities.
        
        This method should be overridden by subclasses to populate
        the self.capabilities list with their specific capabilities.
        
        Example:
            self.capabilities.append(
                AgentCapability(
                    name="data_validation",
                    description="Validates incoming sensor data",
                    input_types=["SensorData"],
                    output_types=["ValidatedData", "ValidationError"]
                )
            )
        """
        # Default implementation - subclasses should override
        logger.debug(f"Agent {self.agent_id} registering capabilities...")
        pass
    
    async def handle_event(self, event_type: str, data: Any):
        """
        Handle incoming events from the event bus.
        
        This is the default event handler that can be overridden by subclasses
        to implement specific event handling logic.
        
        Args:
            event_type: The type of event received
            data: The event data payload
        """
        logger.debug(
            f"Agent {self.agent_id} received event '{event_type}' "
            f"with data: {str(data)[:100]}..."
        )
        
        # Default behavior: process the data if the agent is running
        if self.status == "running":
            try:
                # Subclasses can override this to handle specific event types differently
                result = await self.process(data)
                logger.debug(f"Agent {self.agent_id} processed event '{event_type}' successfully")
                return result
            except Exception as e:
                logger.error(
                    f"Agent {self.agent_id} error processing event '{event_type}': {str(e)}"
                )
                raise
        else:
            logger.warning(
                f"Agent {self.agent_id} received event '{event_type}' "
                f"but is not running (status: {self.status})"
            )
    
    async def get_health(self) -> Dict[str, Any]:
        """
        Get the current health status of the agent.
        
        Returns:
            Dictionary containing agent health information including:
            - agent_id: The unique identifier of the agent
            - status: Current operational status
            - timestamp: ISO format timestamp of the health check
            - capabilities_count: Number of registered capabilities
        """
        return {
            "agent_id": self.agent_id,
            "status": self.status,
            "timestamp": datetime.utcnow().isoformat(),
            "capabilities_count": len(self.capabilities),
            "capabilities": [
                {
                    "name": cap.name,
                    "description": cap.description
                }
                for cap in self.capabilities
            ]
        }
    
    async def _publish_event(self, event_type: str, data: Any):
        """
        Helper method to publish an event via the event bus.
        
        Args:
            event_type: The type of event to publish
            data: The event data to publish
        """
        if self.event_bus:
            await self.event_bus.publish(event_type, data)
            logger.debug(f"Agent {self.agent_id} published event '{event_type}'")
        else:
            logger.warning(
                f"Agent {self.agent_id}: Event bus not available to publish event '{event_type}'"
            )