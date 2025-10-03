"""
Agent Registry for Smart Maintenance SaaS.

This module provides a centralized registry for agent discovery and management.
It implements a singleton pattern to ensure a single registry instance across
the application, allowing agents to register themselves and other components
to discover available agents.
"""

import asyncio
import logging
from typing import Dict, Optional, TYPE_CHECKING
from threading import Lock

# Avoid circular imports
if TYPE_CHECKING:
    from apps.agents.base_agent import BaseAgent

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AgentRegistryError(Exception):
    """Base exception for agent registry errors."""
    pass


class AgentAlreadyRegisteredError(AgentRegistryError):
    """Raised when attempting to register an agent with an ID that already exists."""
    pass


class AgentNotFoundError(AgentRegistryError):
    """Raised when attempting to access an agent that doesn't exist in the registry."""
    pass


class AgentRegistry:
    """
    Singleton registry for managing and discovering agents in the system.
    
    This registry provides:
    - Agent registration and unregistration
    - Agent lookup by ID
    - Listing all registered agents
    - Thread-safe operations
    
    The registry uses a singleton pattern to ensure there's only one
    instance throughout the application lifecycle.
    """
    
    _instance = None
    _lock = Lock()
    
    def __new__(cls):
        """
        Implement singleton pattern to ensure only one registry instance exists.
        """
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        """
        Initialize the agent registry with an empty agents dictionary.
        
        This method ensures initialization only happens once, even if
        the constructor is called multiple times (singleton pattern).
        """
        if self._initialized:
            return
        
        self._agents: Dict[str, 'BaseAgent'] = {}
        self._async_lock = asyncio.Lock()
        self._initialized = True
        logger.info("AgentRegistry initialized")
    
    async def register_agent(self, agent_id: str, agent_instance: 'BaseAgent') -> None:
        """
        Register an agent in the registry.
        
        Args:
            agent_id: Unique identifier for the agent
            agent_instance: The agent instance to register
            
        Raises:
            AgentAlreadyRegisteredError: If an agent with the same ID already exists
            ValueError: If agent_id or agent_instance is None/empty
        """
        if not agent_id:
            raise ValueError("agent_id cannot be empty")
        
        if agent_instance is None:
            raise ValueError("agent_instance cannot be None")
        
        async with self._async_lock:
            if agent_id in self._agents:
                raise AgentAlreadyRegisteredError(
                    f"Agent with ID '{agent_id}' is already registered"
                )
            
            self._agents[agent_id] = agent_instance
            logger.info(f"Agent '{agent_id}' registered successfully")
            
            # Log agent capabilities if available
            if hasattr(agent_instance, 'capabilities') and agent_instance.capabilities:
                capabilities_str = ", ".join(
                    [cap.name for cap in agent_instance.capabilities]
                )
                logger.debug(f"Agent '{agent_id}' capabilities: {capabilities_str}")
    
    async def unregister_agent(self, agent_id: str) -> None:
        """
        Unregister an agent from the registry.
        
        Args:
            agent_id: The ID of the agent to unregister
            
        Raises:
            AgentNotFoundError: If the agent is not found in the registry
        """
        if not agent_id:
            raise ValueError("agent_id cannot be empty")
        
        async with self._async_lock:
            if agent_id not in self._agents:
                raise AgentNotFoundError(
                    f"Agent with ID '{agent_id}' not found in registry"
                )
            
            del self._agents[agent_id]
            logger.info(f"Agent '{agent_id}' unregistered successfully")
    
    async def get_agent(self, agent_id: str) -> Optional['BaseAgent']:
        """
        Retrieve an agent instance by its ID.
        
        Args:
            agent_id: The ID of the agent to retrieve
            
        Returns:
            The agent instance if found, None otherwise
        """
        if not agent_id:
            return None
        
        async with self._async_lock:
            agent = self._agents.get(agent_id)
            if agent:
                logger.debug(f"Retrieved agent '{agent_id}' from registry")
            else:
                logger.debug(f"Agent '{agent_id}' not found in registry")
            return agent
    
    async def list_agents(self) -> Dict[str, 'BaseAgent']:
        """
        Get a dictionary of all registered agents.
        
        Returns:
            Dictionary mapping agent IDs to agent instances
            
        Note:
            Returns a copy of the internal dictionary to prevent
            external modifications.
        """
        async with self._async_lock:
            agents_copy = self._agents.copy()
            logger.debug(f"Listed {len(agents_copy)} registered agents")
            return agents_copy
    
    async def list_agent_ids(self) -> list[str]:
        """
        Get a list of all registered agent IDs.
        
        Returns:
            List of agent IDs currently registered
        """
        async with self._async_lock:
            ids = list(self._agents.keys())
            logger.debug(f"Listed {len(ids)} agent IDs")
            return ids
    
    async def get_agents_by_capability(self, capability_name: str) -> Dict[str, 'BaseAgent']:
        """
        Find all agents that have a specific capability.
        
        Args:
            capability_name: The name of the capability to search for
            
        Returns:
            Dictionary of agents that have the specified capability
        """
        matching_agents = {}
        
        async with self._async_lock:
            for agent_id, agent in self._agents.items():
                if hasattr(agent, 'capabilities'):
                    for capability in agent.capabilities:
                        if capability.name == capability_name:
                            matching_agents[agent_id] = agent
                            break
        
        logger.debug(
            f"Found {len(matching_agents)} agents with capability '{capability_name}'"
        )
        return matching_agents
    
    async def clear(self) -> None:
        """
        Clear all agents from the registry.
        
        This method should be used with caution, typically only
        during testing or system shutdown.
        """
        async with self._async_lock:
            count = len(self._agents)
            self._agents.clear()
            logger.warning(f"Cleared {count} agents from registry")
    
    async def get_registry_status(self) -> Dict[str, any]:
        """
        Get the current status of the registry.
        
        Returns:
            Dictionary containing registry statistics and status
        """
        async with self._async_lock:
            agent_statuses = {}
            for agent_id, agent in self._agents.items():
                if hasattr(agent, 'status'):
                    agent_statuses[agent_id] = agent.status
                else:
                    agent_statuses[agent_id] = 'unknown'
            
            return {
                "total_agents": len(self._agents),
                "agent_ids": list(self._agents.keys()),
                "agent_statuses": agent_statuses
            }


# Create singleton instance
agent_registry = AgentRegistry()


# Example usage demonstrating how agents register themselves
async def example_agent_registration():
    """
    Example showing how an agent would register itself with the registry.
    
    This would typically be called in the agent's start() method.
    """
    from apps.agents.base_agent import BaseAgent, AgentCapability
    from core.events.event_bus import EventBus
    
    # Create a concrete agent implementation for demonstration
    class DataProcessingAgent(BaseAgent):
        async def process(self, data):
            return f"Processed: {data}"
        
        async def register_capabilities(self):
            self.capabilities.append(
                AgentCapability(
                    name="data_processing",
                    description="Processes sensor data",
                    input_types=["SensorData"],
                    output_types=["ProcessedData"]
                )
            )
    
    # Create event bus and agent
    event_bus = EventBus()
    agent = DataProcessingAgent("data_processor_001", event_bus)
    
    # Modified start method that includes registration
    async def start_with_registration(self):
        """Extended start method that registers the agent."""
        # Call the parent start method
        await BaseAgent.start(self)
        
        # Register with the global registry
        try:
            await agent_registry.register_agent(self.agent_id, self)
            logger.info(f"Agent {self.agent_id} registered with global registry")
        except AgentAlreadyRegisteredError:
            logger.warning(f"Agent {self.agent_id} was already registered")
    
    # Monkey-patch the start method for this example
    agent.start = lambda: start_with_registration(agent)
    
    # Start the agent (which will register it)
    await agent.start()
    
    # Verify registration
    registered_agent = await agent_registry.get_agent("data_processor_001")
    print(f"Agent registered: {registered_agent is not None}")
    
    # List all agents
    all_agents = await agent_registry.list_agents()
    print(f"Total registered agents: {len(all_agents)}")
    
    # Find agents by capability
    data_processors = await agent_registry.get_agents_by_capability("data_processing")
    print(f"Agents with data_processing capability: {len(data_processors)}")
    
    # Unregister the agent
    await agent_registry.unregister_agent("data_processor_001")


if __name__ == "__main__":
    # Run the example
    asyncio.run(example_agent_registration())