"""Abstract base class for soldier transport operations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, List, Tuple


class TransportOperation(ABC):
    """Abstract base class representing a ground or air transport operation.

    Attributes:
        _operation_id: Unique string identifier for this transport operation.
        _passengers: List of Soldier instances traveling in this operation.
        _origin_id: Identifier of the origin vertex in the elevated graph.
        _destination_id: Identifier of the destination vertex in the elevated graph.
        _status: Current lifecycle state of the transport operation.
    """

    VALID_STATUSES: Tuple[str, ...] = (
        "IN_TRANSIT",
        "HALTED",
        "REDISTRIBUTING",
        "RETURNING",
        "COMPLETED",
        "CANCELLED",
    )

    def __init__(
        self,
        operation_id: str,
        passengers: List[Any],
        origin_id: str,
        destination_id: str,
        status: str = "IN_TRANSIT",
    ) -> None:
        """Initialize a transport operation with validated protected attributes.

        Args:
            operation_id: Unique identifier for the operation.
            passengers: Non-empty list of soldiers assigned to the transport.
            origin_id: Origin vertex ID in the elevated graph.
            destination_id: Destination vertex ID in the elevated graph.
            status: Initial operation status (defaults to 'IN_TRANSIT').
        """
        self.operation_id = operation_id
        self.passengers = passengers
        self.origin_id = origin_id
        self.destination_id = destination_id
        self.status = status

    @property
    def operation_id(self) -> str:
        """Return the unique identifier of this transport operation."""
        return self._operation_id

    @operation_id.setter
    def operation_id(self, value: str) -> None:
        """Set the unique identifier of this transport operation."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError("operation_id must be a non-empty string.")
        self._operation_id = value

    @property
    def passengers(self) -> List[Any]:
        """Return the list of soldiers currently on board this transport."""
        return self._passengers

    @passengers.setter
    def passengers(self, value: List[Any]) -> None:
        """Set the list of soldiers assigned to this transport."""
        if not isinstance(value, list):
            raise TypeError("passengers must be a list of Soldier instances.")
        self._passengers = list(value)

    @property
    def origin_id(self) -> str:
        """Return the origin vertex identifier."""
        return self._origin_id

    @origin_id.setter
    def origin_id(self, value: str) -> None:
        """Set the origin vertex identifier."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError("origin_id must be a non-empty string.")
        self._origin_id = value

    @property
    def destination_id(self) -> str:
        """Return the destination vertex identifier."""
        return self._destination_id

    @destination_id.setter
    def destination_id(self, value: str) -> None:
        """Set the destination vertex identifier."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError("destination_id must be a non-empty string.")
        self._destination_id = value

    @property
    def status(self) -> str:
        """Return the current status of the transport operation."""
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        """Set the current status after checking it is a valid lifecycle state."""
        if value not in self.VALID_STATUSES:
            raise ValueError(
                f"Invalid transport status '{value}'. Must be one of {self.VALID_STATUSES}."
            )
        self._status = value

    @abstractmethod
    def update(self, dt: float, graph: Any, pf: Any) -> None:
        """Advance this transport operation by dt logical seconds.

        Subclasses must implement how passengers move across the elevated graph,
        react to connectivity changes, and complete delivery at their destination.

        Args:
            dt: Elapsed logical simulation time in seconds.
            graph: ElevatedGraph instance representing human movement infrastructure.
            pf: PathFinder instance used when route recalculation is required.
        """
        pass
