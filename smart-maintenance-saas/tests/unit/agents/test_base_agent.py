import pytest
from unittest.mock import AsyncMock

from apps.agents.base_agent import AgentCapability, BaseAgent


class MyTestAgent(BaseAgent):
    async def process(self, data):
        self.last_processed = data
        return data

    async def register_capabilities(self) -> None:
        await super().register_capabilities()
        self.capabilities.append(
            AgentCapability(name="test", description="A test capability")
        )


@pytest.mark.asyncio
async def test_start_registers_capabilities_and_sets_status(monkeypatch):
    event_bus = AsyncMock()
    agent = MyTestAgent("agent-1", event_bus)
    register_mock = AsyncMock()
    monkeypatch.setattr(agent, "register_capabilities", register_mock)

    await agent.start()

    assert agent.status == "running"
    register_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_stop_sets_status():
    agent = MyTestAgent("agent-2", AsyncMock())

    await agent.start()
    await agent.stop()

    assert agent.status == "stopped"


@pytest.mark.asyncio
async def test_get_health_returns_status():
    agent = MyTestAgent("agent-3", AsyncMock())

    health = await agent.get_health()

    assert health["agent_id"] == "agent-3"
    assert health["status"] == "initializing"
    assert "timestamp" in health


@pytest.mark.asyncio
async def test_handle_event_invokes_process(monkeypatch):
    agent = MyTestAgent("agent-4", AsyncMock())
    process_mock = AsyncMock()
    monkeypatch.setattr(agent, "process", process_mock)

    await agent.handle_event("test-event", {"value": 42})

    process_mock.assert_awaited_once_with({"value": 42})
