
import pytest
from unittest.mock import AsyncMock
from core.agent_registry import AgentRegistry
from apps.agents.base_agent import BaseAgent



@pytest.fixture
def mock_agent():
    """Helper function to create a mock base agent for use in registery """
    class MyTestAgent(BaseAgent):
        pass
    return MyTestAgent(agent_id="test_agent_001", event_bus=AsyncMock())

def register_agent(agent_id):
    """Helper function to register agents"""
    agent_registry = AgentRegistry()
    agent_registry.register_agent(agent_id, mock_agent)
    return agent_registry


def test_agent_registry_register_agent():
    """Tests the agent registery correctly adds the agent and is visible"""
    agent_id = "test_agent_001"
    agent_registry = register_agent(agent_id)
    assert agent_id in agent_registry.list_agents()


def test_agent_registry_register_same_agent():
    """Tests the agent registery correctly throws an exception when two agents exist with the same id"""
    agent_id = "test_agent_101"
    agent_registry = register_agent(agent_id)

    with pytest.raises(Exception):
        agent_registry.register_agent(agent_id, mock_agent)


def test_agent_unregister():
    """Tests the agent registry correctly unregisters agents"""
    agent_id = "test_agent_002"
    agent_registry = register_agent(agent_id)
    agent_registry.unregister_agent(agent_id)
    assert agent_id not in agent_registry.list_agents()

def test_agent_unregister_non_exists():
    """Tests the agent registry correctly throws an exception when an agent does not exist and is trying to be unregistered"""
    agent_registry = register_agent("50")

    with pytest.raises(Exception):
        agent_registry.unregister_agent("non-exists")
    

def test_agent_get_agent_exists():
    """Tests the agent registry correctly gets the right agent"""
    agent_id = "501"
    agent_registry = register_agent(agent_id)
    gotten_agent = agent_registry.get_agent(agent_id)
    assert gotten_agent is not None



def test_agent_get_agent_non_exists():
    """Tests agent registry returns none when get agent is called"""
    agent_registry = register_agent("example-agent-1")
    assert agent_registry.get_agent("non-exists-get") is None

def test_list_agents_full():
    """Tests agent registry returns a list of all agents"""
    agent_registry = register_agent("example-agent-1-2")
    assert len(agent_registry.list_agents()) > 0
