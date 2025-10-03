"""In-memory registry that tracks active agents within the application."""

from __future__ import annotations

import logging
from typing import Dict, Optional, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - for type checking only
    from apps.agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


class AgentRegistry:
    """Singleton registry used for service discovery of agents."""

    _instance: Optional["AgentRegistry"] = None

    def __new__(cls) -> "AgentRegistry":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._agents: Dict[str, "BaseAgent"] = {}
        return cls._instance

    def register_agent(self, agent_id: str, agent_instance: "BaseAgent") -> None:
        """Register an agent instance, raising if the identifier already exists."""

        if agent_id in self._agents:
            logger.error("Agent %s is already registered", agent_id)
            raise ValueError(f"Agent '{agent_id}' is already registered.")

        self._agents[agent_id] = agent_instance
        logger.info("Registered agent %s", agent_id)

    def unregister_agent(self, agent_id: str) -> None:
        """Remove an agent from the registry."""

        if agent_id not in self._agents:
            logger.warning("Attempted to unregister unknown agent %s", agent_id)
            raise KeyError(f"Agent '{agent_id}' is not registered.")

        del self._agents[agent_id]
        logger.info("Unregistered agent %s", agent_id)

    def get_agent(self, agent_id: str) -> Optional["BaseAgent"]:
        """Retrieve a registered agent by its identifier."""

        return self._agents.get(agent_id)

    def list_agents(self) -> Dict[str, "BaseAgent"]:
        """Return a shallow copy of the registered agents mapping."""

        return dict(self._agents)


# Globally accessible registry instance
agent_registry = AgentRegistry()


# Conceptual usage example (not executed):
# async def start_agent(agent: BaseAgent) -> None:
#     await agent.start()
#     agent_registry.register_agent(agent.agent_id, agent)
