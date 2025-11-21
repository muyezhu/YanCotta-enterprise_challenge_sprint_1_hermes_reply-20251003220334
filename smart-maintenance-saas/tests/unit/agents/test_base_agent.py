import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from apps.agents.base_agent import BaseAgent, AgentCapability
# from core.events.event_bus import EventBus # Mocked

# Mark all tests in this file as asyncio
pytestmark = pytest.mark.asyncio

# A concrete implementation of BaseAgent for testing purposes
class MyTestAgent(BaseAgent):
    """A concrete agent for testing the abstract BaseAgent."""
    async def process(self, data: any) -> any:
        """Mock process implementation."""
        # This method is required by the abstract class, but for many tests,
        # we'll mock it directly to see if it was called.
        pass

    async def register_capabilities(self):
        """Register a test capability."""
        self.capabilities.append(
            AgentCapability(name="test_capability", description="A capability for testing.")
        )


@pytest.fixture
def mock_event_bus():
    """Provides a mock EventBus instance."""
    return AsyncMock()


@pytest.fixture
def test_agent(mock_event_bus):
    """Provides an instance of MyTestAgent for testing."""
    return MyTestAgent(agent_id="test_agent_001", event_bus=mock_event_bus)


async def test_agent_initialization(test_agent: MyTestAgent, mock_event_bus: AsyncMock):
    """
    Tests that the agent is initialized with the correct default values.
    """
    assert test_agent.agent_id == "test_agent_001"
    assert test_agent.event_bus is mock_event_bus
    assert test_agent.status == "initializing"
    assert test_agent.capabilities == []


async def test_start_agent(mock_event_bus: AsyncMock):
    """
    Tests the start() method of the agent.
    It should change the status to "running" and call register_capabilities.
    """
    # Create an instance of the agent to be tested.
    agent = MyTestAgent(agent_id="test_agent_001", event_bus=mock_event_bus)

    # Directly mock the `register_capabilities` method on the instance.
    # This is a more direct approach than using patch and avoids its complexities.
    agent.register_capabilities = AsyncMock()

    # Pre-condition check
    assert agent.status == "initializing"

    # Execute the method under test
    await agent.start()

    # Assert that the mocked method was called exactly once.
    agent.register_capabilities.assert_awaited_once()

    # Assert that the agent's status was correctly updated.
    assert agent.status == "running"


async def test_stop_agent(test_agent: MyTestAgent):
    """
    Tests the stop() method of the agent.
    It should change the status to "stopped".
    """
    # First, start the agent to have a status to change from
    test_agent.status = "running"
    
    await test_agent.stop()
    
    assert test_agent.status == "stopped"


async def test_get_health(test_agent: MyTestAgent):
    """
    Tests the get_health() method.
    """
    # Set a status and register capabilities for a more complete test
    test_agent.status = "running"
    await test_agent.register_capabilities()

    health_status = await test_agent.get_health()

    assert health_status["agent_id"] == "test_agent_001"
    assert health_status["status"] == "running"
    assert "timestamp" in health_status
    assert health_status["capabilities"] == ["test_capability"]


async def test_handle_event_logs_event(test_agent: MyTestAgent, caplog):
    """
    Tests the default handle_event() method logs the event.
    The default behavior is just to log, not to call process().
    """
    event_type = "some_event_type"
    event_data = {"info": "some data"}

    # Mock the agent's process method to ensure it's NOT called by default
    test_agent.process = AsyncMock()

    await test_agent.handle_event(event_type, event_data)

    # Check that the event was logged
    assert f"Agent {test_agent.agent_id} received event '{event_type}'" in caplog.text
    
    # Check that process() was NOT called
    test_agent.process.assert_not_awaited()


class ProcessingTestAgent(BaseAgent):
    """
    A test agent whose handle_event specifically calls process.
    """
    async def process(self, data: any) -> any:
        pass # Will be mocked

    async def handle_event(self, event_type: str, data: any):
        """Override to call process."""
        await super().handle_event(event_type, data)
        await self.process(data)


async def test_handle_event_can_call_process(mock_event_bus):
    """
    Tests that a subclass can override handle_event to call the process method.
    """
    agent = ProcessingTestAgent("processing_agent", mock_event_bus)
    agent.process = AsyncMock() # Mock the process method to check if it's called

    event_type = "process_this_event"
    event_data = {"action": "execute"}

    await agent.handle_event(event_type, event_data)

    agent.process.assert_awaited_once_with(event_data)