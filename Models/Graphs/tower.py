"""Tower vertex entity for the elevated defense graph (G_E)."""

from __future__ import annotations

import math
from typing import Any, Final

from Models.elevated_vertex import ElevatedVertex


class Tower(ElevatedVertex):
    """Represents a defensive tower in the elevated graph (G_E).

    A tower is a specialized ``ElevatedVertex`` with fixed position type
    ``'TOWER'`` and a maximum soldier capacity of 3 (accounting for both
    currently stationed soldiers and confirmed incoming slot reservations).
    """

    DEFAULT_MAX_CAPACITY: Final[int] = 3

    def __init__(
        self,
        vertex_id: str,
        x: float,
        y: float,
        z: float,
        surveillance_radius: float = 0.0,
    ) -> None:
        """Initialize a Tower with fixed type ``'TOWER'`` and capacity 3.

        Args:
            vertex_id: Unique, non-empty string identifier for the tower.
            x: Finite horizontal coordinate of the tower.
            y: Finite vertical coordinate of the tower.
            z: Non-negative finite elevation coordinate of the tower.
            surveillance_radius: Non-negative finite surveillance radius of the
                tower (defaults to ``0.0``).

        Raises:
            TypeError: If ``vertex_id`` is not a ``str``, or if ``x``, ``y``,
                ``z``, or ``surveillance_radius`` is not a real number.
            ValueError: If ``vertex_id`` is empty/whitespace, if any coordinate
                or radius is not finite, or if ``z`` or ``surveillance_radius``
                is negative.

        Time Complexity:
            O(1).
        """
        if not isinstance(vertex_id, str):
            raise TypeError("vertex_id must be a string.")
        if not vertex_id.strip():
            raise ValueError("vertex_id must be a non-empty string.")

        for coord_name, value in (("x", x), ("y", y)):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{coord_name} coordinate must be a real number.")
            if not math.isfinite(value):
                raise ValueError(f"{coord_name} coordinate must be finite.")

        if isinstance(z, bool) or not isinstance(z, (int, float)):
            raise TypeError("z coordinate must be a real number.")
        if not math.isfinite(z) or z < 0.0:
            raise ValueError(
                "z coordinate must be a finite number greater than or equal to 0."
            )

        if isinstance(surveillance_radius, bool) or not isinstance(
            surveillance_radius, (int, float)
        ):
            raise TypeError("surveillance_radius must be a real number.")
        if not math.isfinite(surveillance_radius) or surveillance_radius < 0.0:
            raise ValueError(
                "surveillance_radius must be a finite number greater than or equal to 0."
            )

        super().__init__(
            vertex_id,
            float(x),
            float(y),
            float(z),
            "TOWER",
            float(surveillance_radius),
        )
        self._pos_type: str = "TOWER"
        self._max_capacity: int = self.DEFAULT_MAX_CAPACITY
        self._reserved_slots: int = 0

    @property
    def max_capacity(self) -> int:
        """Return the maximum number of soldiers the tower can hold.

        Returns:
            Maximum capacity (always 3 by domain rule).

        Time Complexity:
            O(1).
        """
        return self._max_capacity

    @property
    def reserved_slots(self) -> int:
        """Return the number of currently confirmed incoming slot reservations.

        Returns:
            Non-negative count of reserved slots.

        Time Complexity:
            O(1).
        """
        return self._reserved_slots

    def add_soldier(self, soldier: Any) -> bool:
        """Station a soldier in the tower without exceeding ``_max_capacity``.

        Rejects the addition if the tower already holds ``_max_capacity``
        stationed soldiers; otherwise delegates to
        ``ElevatedVertex.add_soldier(soldier)``.

        Args:
            soldier: Soldier instance to station in this tower.

        Returns:
            ``True`` if the soldier was successfully added; ``False`` if the
            tower is already at maximum capacity or the soldier is already
            stationed here.

        Raises:
            ValueError: If ``soldier`` is ``None``.

        Time Complexity:
            O(1), since ``len(_stationed_soldiers)`` is bounded by
            ``_max_capacity`` (3).
        """
        if soldier is None:
            raise ValueError("soldier cannot be None.")
        if len(self._stationed_soldiers) >= self._max_capacity:
            return False
        return super().add_soldier(soldier)

    def get_free_capacity(self) -> int:
        """Return the remaining unreserved capacity available in the tower.

        Computes ``max(0, _max_capacity - len(_stationed_soldiers) - _reserved_slots)``.

        Returns:
            Number of free slots available for new placements or reservations
            (always non-negative).

        Time Complexity:
            O(1).
        """
        return max(
            0,
            self._max_capacity - len(self._stationed_soldiers) - self._reserved_slots,
        )

    def can_accept(self, count: int) -> bool:
        """Check whether the tower has enough free capacity for ``count`` soldiers.

        Evaluates ``self.get_free_capacity() >= count``, accounting for both
        currently stationed soldiers and confirmed incoming slot reservations.

        Args:
            count: Strictly positive integer number of soldiers to check.

        Returns:
            ``True`` if at least ``count`` unreserved slots are available,
            ``False`` otherwise.

        Raises:
            TypeError: If ``count`` is not an ``int`` (booleans are rejected).
            ValueError: If ``count`` is less than or equal to zero.

        Time Complexity:
            O(1).
        """
        if isinstance(count, bool) or not isinstance(count, int):
            raise TypeError("count must be an integer.")
        if count <= 0:
            raise ValueError("count must be strictly greater than 0.")
        return self.get_free_capacity() >= count

    def reserve_slots(self, count: int) -> bool:
        """Reserve ``count`` incoming soldier slots if sufficient capacity exists.

        Checks availability via ``self.can_accept(count)``. If enough free
        capacity exists, increments ``_reserved_slots`` by ``count`` and returns
        ``True``; otherwise leaves state unchanged and returns ``False``.

        Args:
            count: Strictly positive integer number of slots to reserve.

        Returns:
            ``True`` if the reservation succeeded, ``False`` if free capacity
            was insufficient.

        Raises:
            TypeError: If ``count`` is not an ``int`` (booleans are rejected).
            ValueError: If ``count`` is less than or equal to zero.

        Time Complexity:
            O(1).
        """
        if not self.can_accept(count):
            return False
        self._reserved_slots += count
        return True

    def release_reservation(self, count: int) -> None:
        """Release up to ``count`` reserved soldier slots in the tower.

        Decreases ``_reserved_slots`` by ``count`` while clamping the result so
        that ``_reserved_slots`` never drops below ``0``.

        Args:
            count: Non-negative integer number of reserved slots to release.

        Raises:
            TypeError: If ``count`` is not an ``int`` (booleans are rejected).
            ValueError: If ``count`` is strictly less than zero.

        Time Complexity:
            O(1).
        """
        if isinstance(count, bool) or not isinstance(count, int):
            raise TypeError("count must be an integer.")
        if count < 0:
            raise ValueError("count must be greater than or equal to 0.")
        self._reserved_slots = max(0, self._reserved_slots - count)
