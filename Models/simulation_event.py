"""Scheduled simulation event model."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional


class SimulationEvent:
    """Represents a timed event scheduled to execute on the simulation controller.

    Attributes:
        _event_id: Unique string identifier for this event (used as tie-breaker).
        _timestamp: Logical clock time in seconds when the event triggers.
        _event_type: Event type label (e.g., 'BRIDGE_REBUILT', 'COMBAT_TICK', 'LOG').
        _target_id: Identifier of the domain entity associated with this event.
        _payload: Optional dictionary carrying extra metadata for event execution.
    """

    def __init__(
        self,
        event_id: str,
        timestamp: float,
        event_type: str,
        target_id: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize a simulation event with validated attributes.

        Args:
            event_id: Unique identifier of the event.
            timestamp: Scheduled logical time in seconds (>= 0.0).
            event_type: Category/type of action to dispatch.
            target_id: Identifier of the target entity affected by the event.
            payload: Optional extra parameters for event handling.
        """
        self.event_id = event_id
        self.timestamp = timestamp
        self.event_type = event_type
        self.target_id = target_id
        self.payload = payload if payload is not None else {}

    @property
    def event_id(self) -> str:
        """Return the unique identifier of this simulation event."""
        return self._event_id

    @event_id.setter
    def event_id(self, value: str) -> None:
        """Set the unique identifier of this simulation event."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError("event_id must be a non-empty string.")
        self._event_id = value

    @property
    def timestamp(self) -> float:
        """Return the scheduled logical timestamp in seconds."""
        return self._timestamp

    @timestamp.setter
    def timestamp(self, value: float) -> None:
        """Set the scheduled logical timestamp (must be finite and >= 0.0)."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("timestamp must be a numeric value.")
        if not math.isfinite(value) or value < 0.0:
            raise ValueError("timestamp must be a finite non-negative number.")
        self._timestamp = float(value)

    @property
    def event_type(self) -> str:
        """Return the event type string."""
        return self._event_type

    @event_type.setter
    def event_type(self, value: str) -> None:
        """Set the event type string."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError("event_type must be a non-empty string.")
        self._event_type = value

    @property
    def target_id(self) -> str:
        """Return the target entity identifier associated with this event."""
        return self._target_id

    @target_id.setter
    def target_id(self, value: str) -> None:
        """Set the target entity identifier."""
        if not isinstance(value, str):
            raise TypeError("target_id must be a string.")
        self._target_id = value

    @property
    def payload(self) -> Dict[str, Any]:
        """Return the optional dictionary of extra event data."""
        return self._payload

    @payload.setter
    def payload(self, value: Dict[str, Any]) -> None:
        """Set the payload dictionary."""
        if not isinstance(value, dict):
            raise TypeError("payload must be a dictionary.")
        self._payload = dict(value)
