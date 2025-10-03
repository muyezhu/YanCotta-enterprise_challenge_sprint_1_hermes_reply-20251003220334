"""Pydantic models describing the event payloads used across the platform."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class SensorDataReceivedEvent(BaseModel):
    """Event emitted when raw sensor data arrives in the system."""

    raw_data: Dict[str, Any]
    source_topic: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    correlation_id: Optional[str] = None


class DataProcessedEvent(BaseModel):
    """Event representing the output from sensor data processing pipelines."""

    processed_data: Any  # Expected to be a SensorReading model.
    original_event_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    correlation_id: Optional[str] = None


class AnomalyDetectedEvent(BaseModel):
    """Event raised when an anomaly is detected in processed sensor data."""

    anomaly_details: Any  # Expected to be an AnomalyAlert model.
    triggering_data: Any  # Expected to be a SensorReading model.
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    correlation_id: Optional[str] = None


class AgentStatusUpdateEvent(BaseModel):
    """Event used by agents to broadcast their current status."""

    agent_id: str
    status: str
    message: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    correlation_id: Optional[str] = None
