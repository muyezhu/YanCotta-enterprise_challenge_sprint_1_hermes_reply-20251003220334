"""
Agent Registry for Smart Maintenance SaaS.

This module provides a centralized registry for agent discovery and management.
It implements a singleton pattern to ensure a single registry instance across
the application, allowing agents to register themselves and other components
to discover available agents.
"""

from core.logging_config import get_logger
from typing import Dict, Optional
from apps.agents.base_agent import BaseAgent

logger = get_logger(__name__)

class AgentRegistry:
    """
    A singleton registry for managing agent instances in the application.

    This class provides a central point for service discovery, allowing different
    parts of the system to look up and interact with agents by their unique IDs.

    Usage:
        registry = AgentRegistry()
        registry.register_agent("my_agent_id", my_agent_instance)
        agent = registry.get_agent("my_agent_id")
    """
    _instance = None
    _agents: Dict[str, BaseAgent] = {}

    def __new__(cls):
        """
        Ensures that only one instance of the AgentRegistry is created.
        """
        if cls._instance is None:
            logger.info("Creating AgentRegistry singleton instance.")
            cls._instance = super(AgentRegistry, cls).__new__(cls)
            cls._instance._agents = {}
        return cls._instance

    def register_agent(self, agent_id: str, agent_instance: BaseAgent):
        """
        Registers an agent instance with the registry.

        Args:
            agent_id (str): The unique identifier for the agent.
            agent_instance (BaseAgent): The instance of the agent to register.

        Raises:
            ValueError: If an agent with the same ID is already registered.

        Example (conceptual, inside an agent's start method):
            from core.agent_registry import AgentRegistry

            async def start(self):
                ...
                registry = AgentRegistry()
                registry.register_agent(self.agent_id, self)
                self.status = "running"
                ...
        """
        if agent_id in self._agents:
            logger.error(f"Registration failed: Agent with ID '{agent_id}' already exists.")
            raise ValueError(f"Agent with ID '{agent_id}' is already registered.")
        
        self._agents[agent_id] = agent_instance
        logger.info(f"Agent '{agent_id}' registered successfully.")

    def unregister_agent(self, agent_id: str):
        """
        Removes an agent from the registry.

        Args:
            agent_id (str): The unique identifier of the agent to unregister.

        Raises:
            KeyError: If no agent with the given ID is found.
        """
        if agent_id not in self._agents:
            logger.warning(f"Unregistration failed: Agent with ID '{agent_id}' not found.")
            raise KeyError(f"Agent with ID '{agent_id}' not found.")
        
        del self._agents[agent_id]
        logger.info(f"Agent '{agent_id}' unregistered successfully.")

    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        """
        Retrieves an agent instance by its ID.

        Args:
            agent_id (str): The ID of the agent to retrieve.

        Returns:
            Optional[BaseAgent]: The agent instance if found, otherwise None.
        """
        agent = self._agents.get(agent_id)
        if not agent:
            logger.debug(f"Agent with ID '{agent_id}' not found in registry.")
        return agent

    def list_agents(self) -> Dict[str, BaseAgent]:
        """
        Returns a dictionary of all registered agents.

        Returns:
            Dict[str, BaseAgent]: A dictionary mapping agent IDs to agent instances.
        """
        return self._agents.copy()

# A globally accessible instance
agent_registry = AgentRegistry()