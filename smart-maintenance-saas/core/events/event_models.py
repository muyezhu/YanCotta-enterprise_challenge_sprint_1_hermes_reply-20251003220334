import uuid
from datetime import datetime
from typing import Optional, Any, Dict, Literal
from pydantic import BaseModel, Field

# =============================================================================
# Placeholder Models
# These represent data structures that will be more fully defined elsewhere.
# =============================================================================

# Represents a structured sensor reading after initial processing.
SensorReading: Any = Dict[str, Any] 

# Represents a detailed anomaly alert.
AnomalyAlert: Any = Dict[str, Any]

# =============================================================================
# Base Event Model
# =============================================================================

class BaseEvent(BaseModel):
    """
    A base model for all events, providing common fields for tracking and correlation.
    
    Attributes:
        event_id: A unique identifier for each specific event instance.
        timestamp: The UTC timestamp of when the event was created.
        correlation_id: An optional ID to group related events in a single workflow.
        source: The name of the component that generated the event.
    """
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique identifier for this event instance.")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Timestamp of when the event was created.")
    correlation_id: Optional[str] = Field(None, description="ID to correlate events across a workflow or transaction.")
    source: Optional[str] = Field(None, description="The component or agent that generated the event.")


# =============================================================================
# Specific Event Models
# =============================================================================

class SensorDataReceivedEvent(BaseEvent):
    """
    Event triggered when raw data is received from a sensor or IoT device.
    """
    event_name: Literal["event.sensor.data.received"] = "event.sensor.data.received"
    raw_data: Dict[str, Any] = Field(..., description="The raw, unprocessed data payload from the sensor.")
    source_topic: Optional[str] = Field(None, description="The MQTT topic or source queue the data came from.")


class DataProcessedEvent(BaseEvent):
    """
    Event triggered after sensor data has been successfully processed and structured.
    """
    event_name: Literal["event.data.processed"] = "event.data.processed"
    processed_data: SensorReading = Field(..., description="The structured data after processing.")
    original_event_id: Optional[str] = Field(None, description="The ID of the original SensorDataReceivedEvent.")


class AnomalyDetectedEvent(BaseEvent):
    """
    Event triggered when an anomaly is detected in the processed data.
    """
    event_name: Literal["event.anomaly.detected"] = "event.anomaly.detected"
    anomaly_details: AnomalyAlert = Field(..., description="A detailed object describing the anomaly.")
    triggering_data: SensorReading = Field(..., description="The sensor reading that triggered the anomaly detection.")


class AgentStatusUpdateEvent(BaseEvent):
    """
    Event used by agents to broadcast their status changes.
    """
    event_name: Literal["event.agent.status.update"] = "event.agent.status.update"
    agent_id: str = Field(..., description="The unique ID of the agent.")
    status: str = Field(..., description="The new status of the agent (e.g., 'running', 'stopped', 'error').")
    message: Optional[str] = Field(None, description="An optional message providing more context about the status change.")