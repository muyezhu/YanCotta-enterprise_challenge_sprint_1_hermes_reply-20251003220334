"""
Standard Event Models for Smart Maintenance SaaS.

This module defines Pydantic models for common events that flow through the EventBus.
These models ensure type safety, validation, and clear contracts for event data
exchange between different components and agents.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field, validator
from enum import Enum


class EventSeverity(str, Enum):
    """Severity levels for events and anomalies."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AgentStatus(str, Enum):
    """Possible status values for agents."""
    INITIALIZING = "initializing"
    RUNNING = "running"
    STOPPED = "stopped"
    ERROR = "error"
    MAINTENANCE = "maintenance"


class BaseEvent(BaseModel):
    """
    Base class for all events in the system.
    
    All events should inherit from this class to ensure consistent
    structure and tracking capabilities.
    """
    event_id: Optional[str] = Field(default=None, description="Unique event identifier")
    correlation_id: Optional[str] = Field(
        default=None,
        description="ID to track related events across workflows"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="UTC timestamp when the event was created"
    )
    source: Optional[str] = Field(
        default=None,
        description="Identifier of the component/agent that generated the event"
    )
    
    class Config:
        """Pydantic configuration."""
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        use_enum_values = True
        extra = "allow"  # Allow additional fields for extensibility


class SensorReading(BaseModel):
    """
    Model representing a sensor reading.
    
    This is a placeholder that will be fully defined in the data models module.
    """
    machine_id: str
    sensor_type: str
    value: Union[float, int, str]
    unit: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AnomalyAlert(BaseModel):
    """
    Model representing an anomaly alert.
    
    This is a placeholder that will be fully defined in the data models module.
    """
    anomaly_id: str
    anomaly_type: str
    severity: EventSeverity
    confidence_score: float = Field(ge=0.0, le=1.0)
    description: str
    recommended_action: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SensorDataReceivedEvent(BaseEvent):
    """
    Event published when new sensor data is received from a data source.
    
    This event typically triggers data validation and processing workflows.
    """
    raw_data: Dict[str, Any] = Field(
        description="Raw sensor data as received from the source"
    )
    source_topic: Optional[str] = Field(
        default=None,
        description="Message queue topic or channel the data was received from"
    )
    data_format: Optional[str] = Field(
        default=None,
        description="Format of the raw data (e.g., 'json', 'csv', 'binary')"
    )
    machine_id: Optional[str] = Field(
        default=None,
        description="ID of the machine that generated the data"
    )
    
    @validator('raw_data')
    def validate_raw_data(cls, v):
        """Ensure raw_data is not empty."""
        if not v:
            raise ValueError("raw_data cannot be empty")
        return v


class DataProcessedEvent(BaseEvent):
    """
    Event published after sensor data has been processed and validated.
    
    This event indicates that raw data has been successfully transformed
    into a structured format ready for analysis or storage.
    """
    processed_data: SensorReading = Field(
        description="Processed and validated sensor reading"
    )
    original_event_id: Optional[str] = Field(
        default=None,
        description="ID of the SensorDataReceivedEvent that triggered this processing"
    )
    processing_duration_ms: Optional[float] = Field(
        default=None,
        description="Time taken to process the data in milliseconds"
    )
    validation_passed: bool = Field(
        default=True,
        description="Whether the data passed validation checks"
    )
    validation_errors: List[str] = Field(
        default_factory=list,
        description="List of validation errors if any"
    )


class AnomalyDetectedEvent(BaseEvent):
    """
    Event published when an anomaly is detected in sensor data or system behavior.
    
    This event typically triggers alert notifications and maintenance workflows.
    """
    anomaly_details: AnomalyAlert = Field(
        description="Detailed information about the detected anomaly"
    )
    triggering_data: SensorReading = Field(
        description="The sensor reading that triggered the anomaly detection"
    )
    historical_context: Optional[List[SensorReading]] = Field(
        default=None,
        description="Recent historical readings for context"
    )
    related_anomalies: Optional[List[str]] = Field(
        default=None,
        description="IDs of potentially related anomalies"
    )
    auto_resolved: bool = Field(
        default=False,
        description="Whether the anomaly was automatically resolved"
    )


class AgentStatusUpdateEvent(BaseEvent):
    """
    Event published when an agent's status changes.
    
    This event helps track agent lifecycle and health across the system.
    """
    agent_id: str = Field(
        description="Unique identifier of the agent"
    )
    status: AgentStatus = Field(
        description="Current status of the agent"
    )
    previous_status: Optional[AgentStatus] = Field(
        default=None,
        description="Previous status before the change"
    )
    message: Optional[str] = Field(
        default=None,
        description="Human-readable message about the status change"
    )
    error_details: Optional[str] = Field(
        default=None,
        description="Error details if status is ERROR"
    )
    capabilities_count: Optional[int] = Field(
        default=None,
        description="Number of capabilities the agent has registered"
    )
    
    @validator('error_details')
    def validate_error_details(cls, v, values):
        """Ensure error_details is provided when status is ERROR."""
        if values.get('status') == AgentStatus.ERROR and not v:
            raise ValueError("error_details must be provided when status is ERROR")
        return v


class WorkflowStartedEvent(BaseEvent):
    """
    Event published when a workflow begins execution.
    """
    workflow_id: str = Field(description="Unique workflow instance ID")
    workflow_type: str = Field(description="Type of workflow being executed")
    input_data: Dict[str, Any] = Field(
        default_factory=dict,
        description="Input parameters for the workflow"
    )
    triggered_by: Optional[str] = Field(
        default=None,
        description="What triggered this workflow (event, schedule, manual)"
    )


class WorkflowCompletedEvent(BaseEvent):
    """
    Event published when a workflow completes execution.
    """
    workflow_id: str = Field(description="Unique workflow instance ID")
    workflow_type: str = Field(description="Type of workflow that was executed")
    success: bool = Field(description="Whether the workflow completed successfully")
    output_data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Output data from the workflow"
    )
    error_message: Optional[str] = Field(
        default=None,
        description="Error message if workflow failed"
    )
    execution_time_ms: Optional[float] = Field(
        default=None,
        description="Total execution time in milliseconds"
    )


class MaintenanceScheduledEvent(BaseEvent):
    """
    Event published when maintenance is scheduled for a machine.
    """
    machine_id: str = Field(description="ID of the machine requiring maintenance")
    maintenance_type: str = Field(
        description="Type of maintenance (preventive, corrective, predictive)"
    )
    scheduled_date: datetime = Field(description="When maintenance is scheduled")
    priority: EventSeverity = Field(description="Priority level of the maintenance")
    estimated_duration_hours: Optional[float] = Field(
        default=None,
        description="Estimated duration of maintenance in hours"
    )
    reason: str = Field(description="Reason for scheduling maintenance")
    assigned_technician: Optional[str] = Field(
        default=None,
        description="ID or name of assigned technician"
    )


class SystemHealthEvent(BaseEvent):
    """
    Event published periodically with system health metrics.
    """
    component: str = Field(description="System component reporting health")
    health_status: str = Field(description="Overall health status")
    metrics: Dict[str, Union[float, int, str]] = Field(
        default_factory=dict,
        description="Health metrics (CPU, memory, queue depth, etc.)"
    )
    alerts: List[str] = Field(
        default_factory=list,
        description="Active health alerts if any"
    )


# Event type mappings for easy reference
EVENT_TYPE_MAPPING = {
    "sensor.data.received": SensorDataReceivedEvent,
    "data.processed": DataProcessedEvent,
    "anomaly.detected": AnomalyDetectedEvent,
    "agent.status.update": AgentStatusUpdateEvent,
    "workflow.started": WorkflowStartedEvent,
    "workflow.completed": WorkflowCompletedEvent,
    "maintenance.scheduled": MaintenanceScheduledEvent,
    "system.health": SystemHealthEvent,
}


# Example factory function for creating events
def create_event(event_type: str, **kwargs) -> BaseEvent:
    """
    Factory function to create event instances by type.
    
    Args:
        event_type: The type of event to create
        **kwargs: Event-specific parameters
        
    Returns:
        Instance of the appropriate event class
        
    Raises:
        ValueError: If event_type is not recognized
    """
    event_class = EVENT_TYPE_MAPPING.get(event_type)
    if not event_class:
        raise ValueError(f"Unknown event type: {event_type}")
    
    return event_class(**kwargs)


# Example usage
if __name__ == "__main__":
    # Create a sensor data received event
    sensor_event = SensorDataReceivedEvent(
        raw_data={"temperature": 75.5, "pressure": 101.3},
        source_topic="sensors/machine-001",
        machine_id="machine-001"
    )
    print(f"Sensor Event: {sensor_event.json(indent=2)}")
    
    # Create an agent status update event
    agent_event = AgentStatusUpdateEvent(
        agent_id="data_processor_001",
        status=AgentStatus.RUNNING,
        message="Agent started successfully",
        capabilities_count=3
    )
    print(f"\nAgent Event: {agent_event.json(indent=2)}")
    
    # Create an anomaly detected event
    anomaly = AnomalyAlert(
        anomaly_id="ANM-001",
        anomaly_type="temperature_spike",
        severity=EventSeverity.HIGH,
        confidence_score=0.95,
        description="Unusual temperature spike detected"
    )
    
    sensor_reading = SensorReading(
        machine_id="machine-001",
        sensor_type="temperature",
        value=105.5,
        unit="celsius"
    )
    
    anomaly_event = AnomalyDetectedEvent(
        anomaly_details=anomaly,
        triggering_data=sensor_reading
    )
    print(f"\nAnomaly Event: {anomaly_event.json(indent=2)}")