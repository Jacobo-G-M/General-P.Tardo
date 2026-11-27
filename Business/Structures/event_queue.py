"""Chronological event queue backed by the custom PriorityQueue structure."""

from __future__ import annotations

import math
from typing import Any, List, Optional

from Models.simulation_event import SimulationEvent


class EventQueue:
    """Manages scheduled SimulationEvent instances ordered by timestamp.

    Uses the team's custom PriorityQueue implementation from
    Business/Structures/priority_queue.py (never Python's heapq).

    Attributes:
        _pq: Custom PriorityQueue instance storing scheduled events.
    """

    def __init__(self, pq: Optional[Any] = None) -> None:
        """Initialize the event queue with a custom PriorityQueue instance.

        Args:
            pq: Optional pre-built PriorityQueue instance. If omitted, attempts to
                instantiate PriorityQueue from Business.Structures.priority_queue.
        """
        if pq is None:
            try:
                from Business.Structures.priority_queue import PriorityQueue

                pq = PriorityQueue()
            except ImportError as exc:
                raise ImportError(
                    "PriorityQueue is not yet available in "
                    "Business.Structures.priority_queue. Provide a pq instance "
                    "or implement PriorityQueue first."
                ) from exc
        self.pq = pq

    @property
    def pq(self) -> Any:
        """Return the underlying custom PriorityQueue instance."""
        return self._pq

    @pq.setter
    def pq(self, value: Any) -> None:
        """Set the underlying custom PriorityQueue instance."""
        if value is None:
            raise ValueError("pq cannot be None.")
        self._pq = value

    def schedule(self, event: SimulationEvent) -> None:
        """Schedule a simulation event ordered by timestamp and event ID tie-breaker.

        Inserts the event into the custom PriorityQueue using
        priority = event.get_timestamp() and tie_breaker = event.get_id().

        Args:
            event: SimulationEvent instance to enqueue.

        Raises:
            TypeError: If event is not a SimulationEvent instance.
        """
        if not isinstance(event, SimulationEvent):
            raise TypeError("event must be a SimulationEvent instance.")

        self._pq.push(event.get_timestamp(), event.get_id(), event)

    def pop_due_events(self, current_time: float) -> List[SimulationEvent]:
        """Extract and return all events whose timestamp <= current_time in chronological order.

        Args:
            current_time: Current logical clock time in seconds (finite and >= 0.0).

        Returns:
            List of due SimulationEvent instances ordered by (timestamp, event_id).

        Raises:
            ValueError: If current_time is not a finite non-negative number.
        """
        if (
            isinstance(current_time, bool)
            or not isinstance(current_time, (int, float))
            or not math.isfinite(current_time)
            or current_time < 0.0
        ):
            raise ValueError("current_time must be a finite non-negative number.")

        due_events: List[SimulationEvent] = []
        limit_time: float = float(current_time)

        while not self._pq.is_empty():
            next_time: Optional[float] = self.peek_next_time()
            if next_time is None or next_time > limit_time:
                break

            popped: Any = self._pq.pop()
            event: SimulationEvent = popped[-1] if isinstance(popped, tuple) else popped
            due_events.append(event)

        return due_events

    def peek_next_time(self) -> Optional[float]:
        """Return the timestamp of the next scheduled event without removing it.

        Returns:
            The earliest scheduled event timestamp as a float, or None if the queue is empty.
        """
        if self._pq.is_empty():
            return None

        top: Any = self._pq.peek()
        if top is None:
            return None

        if hasattr(top, "get_timestamp"):
            return float(top.get_timestamp())
        if isinstance(top, tuple) and len(top) >= 1:
            return float(top[0])

        raise TypeError("Unexpected element type returned by PriorityQueue.peek().")
