"""Chronological event queue backed by the custom PriorityQueue structure."""

from __future__ import annotations

from typing import Any, Optional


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
