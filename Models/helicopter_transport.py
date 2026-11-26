"""Air transport operation using helicopters on the elevated graph."""

from __future__ import annotations

import math
from typing import Any, List, Optional, Tuple

from Models.transport_operation import TransportOperation


class HelicopterTransport(TransportOperation):
    """Represents a helicopter flight capable of carrying up to 4 soldiers.

    Handles direct flights between elevated graph positions, surplus redistribution
    across available towers, and returning unplaced soldiers to the base under a
    single authorized use.
    """

    def __init__(
        self,
        operation_id: str,
        passengers: List[Any],
        origin_id: str,
        destination_id: str,
        speed: float,
        fixed_cost: int,
        max_uses: int,
        remaining_uses: int,
        current_coords: Tuple[float, float],
        max_capacity: int = 4,
        current_target_id: Optional[str] = None,
        flight_time_remaining: float = 0.0,
        reserved_slots_at_target: int = 0,
        status: str = "IN_TRANSIT",
    ) -> None:
        """Initialize a helicopter transport operation with validated parameters.

        Args:
            operation_id: Unique string identifier for this operation.
            passengers: Soldiers boarding the helicopter (1 to max_capacity).
            origin_id: Pickup vertex ID in the elevated graph.
            destination_id: Initial target vertex ID in the elevated graph.
            speed: Constant flight speed (units per second, must be > 0).
            fixed_cost: Fixed monetary cost to authorize the flight (>= 0).
            max_uses: Maximum configurable number of helicopter uses (> 0).
            remaining_uses: Number of helicopter uses still available (>= 0).
            current_coords: Current (x, y) position of the helicopter.
            max_capacity: Maximum passengers per flight (defaults to 4).
            current_target_id: Vertex ID of the current flight leg destination.
            flight_time_remaining: Seconds remaining on the current flight leg.
            reserved_slots_at_target: Tower slots reserved for the current arrival.
            status: Initial lifecycle status (defaults to 'IN_TRANSIT').
        """
        super().__init__(
            operation_id=operation_id,
            passengers=passengers,
            origin_id=origin_id,
            destination_id=destination_id,
            status=status,
        )
        self.speed = speed
        self.fixed_cost = fixed_cost
        self.max_uses = max_uses
        self.remaining_uses = remaining_uses
        self.max_capacity = max_capacity
        self.current_coords = current_coords
        self.current_target_id = (
            current_target_id if current_target_id is not None else destination_id
        )
        self.flight_time_remaining = flight_time_remaining
        self.reserved_slots_at_target = reserved_slots_at_target

    @property
    def speed(self) -> float:
        """Return the constant flight speed of the helicopter."""
        return self._speed

    @speed.setter
    def speed(self, value: float) -> None:
        """Set the constant flight speed (must be finite and > 0)."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("speed must be a numeric value.")
        if not math.isfinite(value) or value <= 0.0:
            raise ValueError("speed must be a finite positive number.")
        self._speed = float(value)

    @property
    def fixed_cost(self) -> int:
        """Return the fixed monetary cost of authorizing a helicopter flight."""
        return self._fixed_cost

    @fixed_cost.setter
    def fixed_cost(self, value: int) -> None:
        """Set the fixed flight cost (must be a non-negative integer)."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("fixed_cost must be a non-negative integer.")
        self._fixed_cost = value

    @property
    def max_uses(self) -> int:
        """Return the maximum number of helicopter uses allowed."""
        return self._max_uses

    @max_uses.setter
    def max_uses(self, value: int) -> None:
        """Set the maximum number of helicopter uses (must be > 0)."""
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError("max_uses must be a positive integer.")
        self._max_uses = value

    @property
    def remaining_uses(self) -> int:
        """Return the number of helicopter uses still available."""
        return self._remaining_uses

    @remaining_uses.setter
    def remaining_uses(self, value: int) -> None:
        """Set the remaining helicopter uses (must be between 0 and max_uses)."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("remaining_uses must be a non-negative integer.")
        if hasattr(self, "_max_uses") and value > self._max_uses:
            raise ValueError("remaining_uses cannot exceed max_uses.")
        self._remaining_uses = value

    @property
    def max_capacity(self) -> int:
        """Return the maximum number of soldiers the helicopter can carry."""
        return self._max_capacity

    @max_capacity.setter
    def max_capacity(self, value: int) -> None:
        """Set the maximum passenger capacity (must be a positive integer)."""
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError("max_capacity must be a positive integer.")
        self._max_capacity = value

    @property
    def current_coords(self) -> Tuple[float, float]:
        """Return the current (x, y) coordinates of the helicopter."""
        return self._current_coords

    @current_coords.setter
    def current_coords(self, value: Tuple[float, float]) -> None:
        """Set the current (x, y) coordinates after verifying finite numeric values."""
        if not isinstance(value, (tuple, list)) or len(value) != 2:
            raise ValueError("current_coords must be a 2-tuple of finite numbers (x, y).")
        x, y = value
        if (
            isinstance(x, bool)
            or isinstance(y, bool)
            or not isinstance(x, (int, float))
            or not isinstance(y, (int, float))
            or not math.isfinite(x)
            or not math.isfinite(y)
        ):
            raise ValueError("current_coords values must be finite numbers.")
        self._current_coords = (float(x), float(y))

    @property
    def current_target_id(self) -> Optional[str]:
        """Return the vertex ID targeted by the current flight leg."""
        return self._current_target_id

    @current_target_id.setter
    def current_target_id(self, value: Optional[str]) -> None:
        """Set the vertex ID targeted by the current flight leg."""
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError("current_target_id must be a non-empty string or None.")
        self._current_target_id = value

    @property
    def flight_time_remaining(self) -> float:
        """Return the remaining seconds on the current flight leg."""
        return self._flight_time_remaining

    @flight_time_remaining.setter
    def flight_time_remaining(self, value: float) -> None:
        """Set the remaining seconds on the current flight leg."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("flight_time_remaining must be a numeric value.")
        if not math.isfinite(value) or value < 0.0:
            raise ValueError("flight_time_remaining must be a finite non-negative number.")
        self._flight_time_remaining = float(value)

    @property
    def reserved_slots_at_target(self) -> int:
        """Return the number of tower slots currently reserved for this flight leg."""
        return self._reserved_slots_at_target

    @reserved_slots_at_target.setter
    def reserved_slots_at_target(self, value: int) -> None:
        """Set the number of tower slots reserved for this flight leg."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("reserved_slots_at_target must be a non-negative integer.")
        self._reserved_slots_at_target = value
