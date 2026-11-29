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
        self._step_events: List[str] = []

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

    @property
    def step_events(self) -> List[str]:
        """Return a copy of explanatory events produced during the latest update."""
        return list(self._step_events)

    def authorize_flight(self, budget: Any, origin: Any) -> bool:
        """Validate and authorize a helicopter flight atomically.

        Checks all project preconditions before altering any state:
        1. remaining_uses > 0.
        2. 1 <= len(passengers) <= max_capacity (4 soldiers max).
        3. All passengers are unique, present at origin, and not in transit.
        4. budget.can_afford(fixed_cost) is True.

        On success, commits fixed_cost in budget and decrements remaining_uses by 1
        (the single use consumed for the entire operation, including redistribution
        and return legs). On failure, leaves all state untouched and returns False.

        Args:
            budget: BudgetManager instance handling available funds.
            origin: ElevatedVertex or Tower instance where soldiers are picked up.

        Returns:
            True if the flight was authorized; False otherwise.
        """
        if budget is None or origin is None:
            return False

        if self._remaining_uses <= 0:
            return False

        if not (1 <= len(self._passengers) <= self._max_capacity):
            return False

        # Ensure all passenger references are distinct.
        if len({id(soldier) for soldier in self._passengers}) != len(self._passengers):
            return False

        origin_id: Optional[str] = origin.get_id() if hasattr(origin, "get_id") else None
        if hasattr(origin, "get_soldiers"):
            origin_soldiers: Optional[List[Any]] = list(origin.get_soldiers())
        elif hasattr(origin, "stationed_soldiers"):
            origin_soldiers = list(origin.stationed_soldiers)
        elif hasattr(origin, "_stationed_soldiers"):
            origin_soldiers = list(origin._stationed_soldiers)
        elif hasattr(origin, "get_active_soldiers"):
            origin_soldiers = list(origin.get_active_soldiers())
        else:
            origin_soldiers = None

        for soldier in self._passengers:
            soldier_state: Optional[str] = (
                soldier.get_state()
                if hasattr(soldier, "get_state")
                else getattr(soldier, "state", None)
            )
            if soldier_state == "IN_TRANSIT":
                return False

            if origin_soldiers is not None and soldier not in origin_soldiers:
                return False

            soldier_vertex_id: Optional[str] = (
                soldier.get_current_vertex_id()
                if hasattr(soldier, "get_current_vertex_id")
                else getattr(soldier, "current_vertex_id", None)
            )
            if (
                origin_id is not None
                and soldier_vertex_id is not None
                and soldier_vertex_id != origin_id
            ):
                return False

        if not budget.can_afford(self._fixed_cost):
            return False

        if not budget.commit_expense(self._fixed_cost, from_reserved=False):
            return False

        self._remaining_uses -= 1
        return True

    def deliver_and_redistribute(self, graph: Any) -> None:
        """Disembark passengers at the current target and redistribute any surplus.

        Follows project air-transport rules:
        1. Releases any reservation associated with this arrival if the target is a
           Tower and disembarks as many soldiers as current free capacity allows
           (marking them 'STATIONED'). Non-tower destinations receive all passengers
           marked 'IDLE_AT_BASE'.
        2. If surplus passengers remain, searches active towers in
           graph.get_active_towers() with free capacity > 0, sorted by Euclidean
           distance from current_coords and lexicographic tower ID as tie-breaker.
        3. Reserves min(surplus, free_cap) slots at the chosen tower, schedules the
           next flight leg (duration = distance / speed) without consuming extra uses,
           and sets status = 'REDISTRIBUTING'.
        4. If no tower has capacity, calls return_surplus_to_base(graph).
        5. If no passengers remain on board, sets status = 'COMPLETED'.

        Args:
            graph: ElevatedGraph instance containing vertices, towers, and base.

        Raises:
            ValueError: If graph is None or the current target vertex does not exist.
        """
        if graph is None:
            raise ValueError("graph cannot be None.")

        target_id: str = (
            self._current_target_id
            if self._current_target_id is not None
            else self._destination_id
        )
        target_vertex: Optional[Any] = graph.get_vertex(target_id)
        if target_vertex is None:
            raise ValueError(f"Target vertex '{target_id}' does not exist in graph.")

        is_tower: bool = hasattr(target_vertex, "get_free_capacity") and (
            hasattr(target_vertex, "release_reservation")
            or hasattr(target_vertex, "release_slots")
        )

        if is_tower:
            if self._reserved_slots_at_target > 0:
                if hasattr(target_vertex, "release_reservation"):
                    target_vertex.release_reservation(self._reserved_slots_at_target)
                else:
                    target_vertex.release_slots(self._reserved_slots_at_target)
                self._reserved_slots_at_target = 0

            free_cap: int = max(0, int(target_vertex.get_free_capacity()))
            drop_count: int = min(len(self._passengers), free_cap)
            disembarking: List[Any] = self._passengers[:drop_count]
            self._passengers = self._passengers[drop_count:]

            dropped_ids: List[str] = []
            for soldier in disembarking:
                sid = (
                    soldier.get_id()
                    if hasattr(soldier, "get_id")
                    else str(getattr(soldier, "id", "soldier"))
                )
                dropped_ids.append(sid)
                if hasattr(soldier, "mark_arrived_at_tower"):
                    soldier.mark_arrived_at_tower(target_id)
                else:
                    if hasattr(soldier, "set_current_vertex_id"):
                        soldier.set_current_vertex_id(target_id)
                    else:
                        soldier.current_vertex_id = target_id

                    if hasattr(soldier, "set_state"):
                        soldier.set_state("STATIONED")
                    else:
                        soldier.state = "STATIONED"

                target_vertex.add_soldier(soldier)

            if dropped_ids:
                self._step_events.append(
                    f"Helicopter '{self._operation_id}' disembarked {dropped_ids} "
                    f"at tower '{target_id}'."
                )
        else:
            dropped_ids = []
            for soldier in self._passengers:
                sid = (
                    soldier.get_id()
                    if hasattr(soldier, "get_id")
                    else str(getattr(soldier, "id", "soldier"))
                )
                dropped_ids.append(sid)
                if hasattr(soldier, "set_current_vertex_id"):
                    soldier.set_current_vertex_id(target_id)
                else:
                    soldier.current_vertex_id = target_id

                if hasattr(soldier, "set_state"):
                    soldier.set_state("IDLE_AT_BASE")
                else:
                    soldier.state = "IDLE_AT_BASE"

                target_vertex.add_soldier(soldier)
            self._passengers = []
            if dropped_ids:
                self._step_events.append(
                    f"Helicopter '{self._operation_id}' disembarked {dropped_ids} "
                    f"at position '{target_id}'."
                )

        if not self._passengers:
            self._flight_time_remaining = 0.0
            self._status = "COMPLETED"
            return

        # Find other active towers with available capacity, ordered by (distance, id).
        cx, cy = self._current_coords
        candidates: List[Tuple[float, str, Any]] = []
        for tower in graph.get_active_towers():
            tower_id: str = tower.get_id()
            if tower_id == target_id:
                continue
            if int(tower.get_free_capacity()) > 0:
                tx, ty = tower.get_coords()
                dist: float = math.hypot(tx - cx, ty - cy)
                candidates.append((dist, tower_id, tower))

        surplus_ids = [
            s.get_id() if hasattr(s, "get_id") else str(getattr(s, "id", "soldier"))
            for s in self._passengers
        ]
        if not candidates:
            self.return_surplus_to_base(graph)
            self._step_events.append(
                f"Helicopter '{self._operation_id}' found no active towers with free "
                f"capacity for surplus {surplus_ids}; returning to base "
                f"'{self._current_target_id}'."
            )
            return

        candidates.sort(key=lambda item: (item[0], item[1]))
        next_dist, next_tower_id, next_tower = candidates[0]

        slots_to_reserve: int = min(
            len(self._passengers),
            int(next_tower.get_free_capacity()),
        )
        next_tower.reserve_slots(slots_to_reserve)
        self._reserved_slots_at_target = slots_to_reserve
        self._current_target_id = next_tower_id
        self._flight_time_remaining = next_dist / self._speed
        self._status = "REDISTRIBUTING"
        self._step_events.append(
            f"Helicopter '{self._operation_id}' rerouting {len(surplus_ids)} surplus "
            f"soldier(s) {surplus_ids} to nearest available tower '{next_tower_id}' "
            f"(distance={next_dist:.2f}, reserved={slots_to_reserve})."
        )

    def return_surplus_to_base(self, graph: Any) -> None:
        """Schedule a return flight leg to the base for unplaced surplus soldiers.

        Computes flight duration as Euclidean distance from current_coords to the
        base divided by speed and sets status = 'RETURNING' without consuming any
        additional helicopter uses.

        Args:
            graph: ElevatedGraph instance providing get_base().

        Raises:
            ValueError: If graph is None or has no base vertex.
        """
        if graph is None:
            raise ValueError("graph cannot be None.")

        base_vertex: Optional[Any] = graph.get_base()
        if base_vertex is None:
            raise ValueError("Elevated graph does not define a base vertex.")

        bx, by = base_vertex.get_coords()
        cx, cy = self._current_coords
        distance: float = math.hypot(bx - cx, by - cy)

        self._current_target_id = base_vertex.get_id()
        self._flight_time_remaining = distance / self._speed
        self._reserved_slots_at_target = 0
        self._status = "RETURNING"

    def update(self, dt: float, graph: Any, pf: Any) -> None:
        """Advance helicopter flight by dt logical seconds.

        Linearly interpolates current_coords toward the current target according
        to speed * dt and decreases flight_time_remaining. Upon arrival
        (flight_time_remaining <= 0), snaps coordinates to the target:
        - If status == 'RETURNING', disembarks remaining passengers at the base
          with state 'IDLE_AT_BASE' and marks the operation 'COMPLETED'.
        - Otherwise ('IN_TRANSIT' or 'REDISTRIBUTING'), invokes
          deliver_and_redistribute(graph).

        Args:
            dt: Elapsed logical time in seconds (must be finite and >= 0).
            graph: ElevatedGraph instance containing target coordinates and vertices.
            pf: Unused PathFinder parameter (kept for TransportOperation signature).

        Raises:
            ValueError: If dt is invalid, graph is None, or target vertex is missing.
        """
        if (
            isinstance(dt, bool)
            or not isinstance(dt, (int, float))
            or not math.isfinite(dt)
            or dt < 0.0
        ):
            raise ValueError("dt must be a finite non-negative number.")

        self._step_events = []
        if self._status in ("COMPLETED", "CANCELLED") or dt == 0.0:
            return

        if graph is None:
            raise ValueError("graph cannot be None.")

        target_id: str = (
            self._current_target_id
            if self._current_target_id is not None
            else self._destination_id
        )
        target_vertex: Optional[Any] = graph.get_vertex(target_id)
        if target_vertex is None:
            raise ValueError(f"Target vertex '{target_id}' does not exist in graph.")

        tx, ty = target_vertex.get_coords()
        cx, cy = self._current_coords
        elapsed: float = float(dt)

        if elapsed < self._flight_time_remaining:
            dx: float = tx - cx
            dy: float = ty - cy
            distance: float = math.hypot(dx, dy)
            if distance > 0.0:
                step_distance: float = min(distance, self._speed * elapsed)
                ratio: float = step_distance / distance
                self._current_coords = (cx + dx * ratio, cy + dy * ratio)
            self._flight_time_remaining = max(0.0, self._flight_time_remaining - elapsed)
            return

        # Reached the current flight leg target.
        self._current_coords = (float(tx), float(ty))
        self._flight_time_remaining = 0.0

        if self._status == "RETURNING":
            returned_ids: List[str] = []
            for soldier in self._passengers:
                sid = (
                    soldier.get_id()
                    if hasattr(soldier, "get_id")
                    else str(getattr(soldier, "id", "soldier"))
                )
                returned_ids.append(sid)
                if hasattr(soldier, "set_current_vertex_id"):
                    soldier.set_current_vertex_id(target_id)
                else:
                    soldier.current_vertex_id = target_id

                if hasattr(soldier, "set_state"):
                    soldier.set_state("IDLE_AT_BASE")
                else:
                    soldier.state = "IDLE_AT_BASE"

                target_vertex.add_soldier(soldier)

            self._passengers = []
            self._status = "COMPLETED"
            self._step_events.append(
                f"Helicopter '{self._operation_id}' returned surplus soldiers "
                f"{returned_ids} to base '{target_id}'."
            )
        else:
            self.deliver_and_redistribute(graph)
