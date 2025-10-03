"""
Unit tests for the BaseAgent class.

These tests verify the functionality of the BaseAgent abstract class including:
- Agent lifecycle management (start, stop)
- Capability registration
- Event handling
- Health monitoring
- Status management
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch, call
from datetime import datetime

from apps.agents.base_agent import BaseAgent, AgentCapability
from core.events.event_bus import EventBus


class MyTestAgent(BaseAgent):
    """Concrete implementation of BaseAgent for testing."""
    
    def __init__(self, agent_id: str, event_bus: EventBus):
        super().__init__(agent_id, event_bus)
        self.process_called = False
        self.process_data = None
        self.process_result = "processed"
    
    async def process(self, data):
        """Test implementation of process method."""
        self.process_called = True
        self.process_data = data
        return self.process_result
    
    async def register_capabilities(self):
        """Register test capabilities."""
        self.capabilities.append(
            AgentCapability(
                name="test_capability",
                description="A test capability",
                input_types=["TestData"],
                output_types=["ProcessedData"]
            )
        )
        self.capabilities.append(
            AgentCapability(
                name="another_capability",
                description="Another test capability",
                input_types=["RawData"],
                output_types=["CleanData", "ErrorReport"]
            )
        )


@pytest.fixture
async def event_bus():
    """Create a mock EventBus for testing."""
    bus = AsyncMock(spec=EventBus)
    bus.publish = AsyncMock()
    bus.subscribe = AsyncMock()
    return bus


@pytest.fixture
async def test_agent(event_bus):
    """Create a test agent instance."""
    agent = MyTestAgent("test_agent_001", event_bus)
    return agent


class TestBaseAgentInitialization:
    """Test agent initialization."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, event_bus):
        """Test that agent initializes with correct attributes."""
        agent = MyTestAgent("test_agent_123", event_bus)
        
        assert agent.agent_id == "test_agent_123"
        assert agent.event_bus == event_bus
        assert agent.status == "initializing"
        assert agent.capabilities == []
    
    @pytest.mark.asyncio
    async def test_abstract_methods_must_be_implemented(self, event_bus):
        """Test that BaseAgent cannot be instantiated directly."""
        with pytest.raises(TypeError):
            # This should fail because process() is abstract
            BaseAgent("invalid", event_bus)


class TestAgentLifecycle:
    """Test agent lifecycle methods."""
    
    @pytest.mark.asyncio
    async def test_agent_start(self, test_agent, event_bus):
        """Test agent start method."""
        # Start the agent
        await test_agent.start()
        
        # Check status changed to running
        assert test_agent.status == "running"
        
        # Check capabilities were registered
        assert len(test_agent.capabilities) == 2
        assert test_agent.capabilities[0].name == "test_capability"
        
        # Check status update event was published
        event_bus.publish.assert_called()
        call_args = event_bus.publish.call_args
        assert call_args[0][0] == "agent.status.update"
        event_data = call_args[0][1]
        assert event_data["agent_id"] == "test_agent_001"
        assert event_data["status"] == "running"
    
    @pytest.mark.asyncio
    async def test_agent_stop(self, test_agent, event_bus):
        """Test agent stop method."""
        # Start then stop the agent
        await test_agent.start()
        await test_agent.stop()
        
        # Check status changed to stopped
        assert test_agent.status == "stopped"
        
        # Check stop event was published
        calls = event_bus.publish.call_args_list
        last_call = calls[-1]
        assert last_call[0][0] == "agent.status.update"
        event_data = last_call[0][1]
        assert event_data["agent_id"] == "test_agent_001"
        assert event_data["status"] == "stopped"
    
    @pytest.mark.asyncio
    async def test_agent_start_error_handling(self, event_bus):
        """Test agent start handles errors gracefully."""
        
        class FailingAgent(BaseAgent):
            async def process(self, data):
                return data
            
            async def register_capabilities(self):
                raise ValueError("Registration failed")
        
        agent = FailingAgent("failing_agent", event_bus)
        
        # Start should raise the error
        with pytest.raises(ValueError, match="Registration failed"):
            await agent.start()
        
        # Status should be error
        assert agent.status == "error"


class TestCapabilityRegistration:
    """Test capability registration."""
    
    @pytest.mark.asyncio
    async def test_register_capabilities(self, test_agent):
        """Test that capabilities are registered correctly."""
        # Initially no capabilities
        assert len(test_agent.capabilities) == 0
        
        # Register capabilities
        await test_agent.register_capabilities()
        
        # Check capabilities were added
        assert len(test_agent.capabilities) == 2
        
        # Check first capability
        cap1 = test_agent.capabilities[0]
        assert cap1.name == "test_capability"
        assert cap1.description == "A test capability"
        assert cap1.input_types == ["TestData"]
        assert cap1.output_types == ["ProcessedData"]
        
        # Check second capability
        cap2 = test_agent.capabilities[1]
        assert cap2.name == "another_capability"
        assert cap2.input_types == ["RawData"]
        assert cap2.output_types == ["CleanData", "ErrorReport"]
    
    @pytest.mark.asyncio
    async def test_empty_capabilities_by_default(self, event_bus):
        """Test that base implementation has no capabilities by default."""
        
        class MinimalAgent(BaseAgent):
            async def process(self, data):
                return data
        
        agent = MinimalAgent("minimal", event_bus)
        await agent.register_capabilities()
        
        assert len(agent.capabilities) == 0


class TestEventHandling:
    """Test event handling functionality."""
    
    @pytest.mark.asyncio
    async def test_handle_event_when_running(self, test_agent):
        """Test handling events when agent is running."""
        # Start the agent
        await test_agent.start()
        
        # Handle an event
        test_data = {"sensor": "temp", "value": 25.5}
        result = await test_agent.handle_event("sensor.data", test_data)
        
        # Check process was called
        assert test_agent.process_called
        assert test_agent.process_data == test_data
        assert result == "processed"
    
    @pytest.mark.asyncio
    async def test_handle_event_when_not_running(self, test_agent):
        """Test handling events when agent is not running."""
        # Agent is in initializing state
        assert test_agent.status == "initializing"
        
        # Try to handle an event
        test_data = {"sensor": "temp", "value": 25.5}
        result = await test_agent.handle_event("sensor.data", test_data)
        
        # Process should not be called
        assert not test_agent.process_called
        assert result is None
    
    @pytest.mark.asyncio
    async def test_handle_event_error_propagation(self, event_bus):
        """Test that errors in process method are propagated."""
        
        class ErrorAgent(BaseAgent):
            async def process(self, data):
                raise ValueError("Processing error")
        
        agent = ErrorAgent("error_agent", event_bus)
        await agent.start()
        
        # Handle event should raise the error
        with pytest.raises(ValueError, match="Processing error"):
            await agent.handle_event("test.event", {"data": "test"})
    
    @pytest.mark.asyncio
    async def test_handle_event_with_custom_logic(self, event_bus):
        """Test that agents can override handle_event for custom logic."""
        
        class CustomEventAgent(BaseAgent):
            def __init__(self, agent_id, event_bus):
                super().__init__(agent_id, event_bus)
                self.events_received = []
            
            async def process(self, data):
                return f"processed: {data}"
            
            async def handle_event(self, event_type, data):
                """Custom event handling logic."""
                self.events_received.append((event_type, data))
                
                # Only process certain event types
                if event_type.startswith("important."):
                    return await self.process(data)
                else:
                    return "ignored"
        
        agent = CustomEventAgent("custom_agent", event_bus)
        await agent.start()
        
        # Test important event
        result1 = await agent.handle_event("important.data", {"value": 1})
        assert result1 == "processed: {'value': 1}"
        
        # Test non-important event
        result2 = await agent.handle_event("regular.data", {"value": 2})
        assert result2 == "ignored"
        
        # Check both events were recorded
        assert len(agent.events_received) == 2


class TestHealthMonitoring:
    """Test health monitoring functionality."""
    
    @pytest.mark.asyncio
    async def test_get_health_basic(self, test_agent):
        """Test basic health status retrieval."""
        # Get health before starting
        health = await test_agent.get_health()
        
        assert health["agent_id"] == "test_agent_001"
        assert health["status"] == "initializing"
        assert "timestamp" in health
        assert health["capabilities_count"] == 0
        assert health["capabilities"] == []
    
    @pytest.mark.asyncio
    async def test_get_health_after_start(self, test_agent):
        """Test health status after agent starts."""
        # Start the agent
        await test_agent.start()
        
        # Get health
        health = await test_agent.get_health()
        
        assert health["agent_id"] == "test_agent_001"
        assert health["status"] == "running"
        assert health["capabilities_count"] == 2
        assert len(health["capabilities"]) == 2
        
        # Check capability info
        cap_names = [cap["name"] for cap in health["capabilities"]]
        assert "test_capability" in cap_names
        assert "another_capability" in cap_names
    
    @pytest.mark.asyncio
    async def test_get_health_timestamp_format(self, test_agent):
        """Test that health timestamp is in ISO format."""
        health = await test_agent.get_health()
        
        # Try to parse the timestamp
        timestamp_str = health["timestamp"]
        timestamp = datetime.fromisoformat(timestamp_str)
        
        # Should be recent (within last minute)
        now = datetime.utcnow()
        time_diff = (now - timestamp).total_seconds()
        assert time_diff < 60


class TestEventPublishing:
    """Test event publishing functionality."""
    
    @pytest.mark.asyncio
    async def test_publish_event_with_bus(self, test_agent, event_bus):
        """Test publishing events through the event bus."""
        # Publish an event
        await test_agent._publish_event("test.event", {"data": "value"})
        
        # Check event bus publish was called
        event_bus.publish.assert_called_once_with("test.event", {"data": "value"})
    
    @pytest.mark.asyncio
    async def test_publish_event_without_bus(self):
        """Test publishing events when event bus is None."""
        # Create agent without event bus
        agent = MyTestAgent("test_agent", None)
        
        # This should not raise an error
        await agent._publish_event("test.event", {"data": "value"})
        
        # Agent should still work
        assert agent.status == "initializing"


class TestAgentCapabilityDataclass:
    """Test the AgentCapability dataclass."""
    
    def test_capability_creation_minimal(self):
        """Test creating a capability with minimal fields."""
        cap = AgentCapability(
            name="basic_capability",
            description="A basic capability"
        )
        
        assert cap.name == "basic_capability"
        assert cap.description == "A basic capability"
        assert cap.input_types == []
        assert cap.output_types == []
    
    def test_capability_creation_full(self):
        """Test creating a capability with all fields."""
        cap = AgentCapability(
            name="full_capability",
            description="A full capability",
            input_types=["TypeA", "TypeB"],
            output_types=["TypeC", "TypeD", "TypeE"]
        )
        
        assert cap.name == "full_capability"
        assert cap.description == "A full capability"
        assert cap.input_types == ["TypeA", "TypeB"]
        assert cap.output_types == ["TypeC", "TypeD", "TypeE"]
    
    def test_capability_equality(self):
        """Test capability equality comparison."""
        cap1 = AgentCapability(
            name="test",
            description="Test capability"
        )
        cap2 = AgentCapability(
            name="test",
            description="Test capability"
        )
        cap3 = AgentCapability(
            name="different",
            description="Different capability"
        )
        
        assert cap1 == cap2
        assert cap1 != cap3


class TestIntegrationWithEventBus:
    """Integration tests with real EventBus."""
    
    @pytest.mark.asyncio
    async def test_agent_with_real_event_bus(self):
        """Test agent with a real EventBus instance."""
        from core.events.event_bus import EventBus
        
        # Create real event bus
        real_bus = EventBus()
        
        # Create agent
        agent = MyTestAgent("integration_agent", real_bus)
        
        # Set up event handler
        events_received = []
        
        async def event_handler(data):
            events_received.append(data)
        
        # Subscribe to agent status updates
        await real_bus.subscribe("agent.status.update", event_handler)
        
        # Start the agent
        await agent.start()
        
        # Check that status update was published and received
        await asyncio.sleep(0.1)  # Give time for async operations
        
        assert len(events_received) == 1
        assert events_received[0]["agent_id"] == "integration_agent"
        assert events_received[0]["status"] == "running"
        
        # Stop the agent
        await agent.stop()
        
        await asyncio.sleep(0.1)  # Give time for async operations
        
        assert len(events_received) == 2
        assert events_received[1]["status"] == "stopped"
        
        # Cleanup
        await real_bus.clear_all()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])