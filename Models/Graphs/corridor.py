"""Corridor edge entity for the enemy convoy maze graph (G_M)."""

from __future__ import annotations

import math

from Models.edge import Edge


class Corridor(Edge):
    """Represents an undirected corridor in the maze graph (G_M).

    A corridor connects two distinct maze vertices, has strictly positive
    length and convoy traversal speed, starts enabled (and is never destroyed),
    and tracks both its current danger score and dynamic traversal weight.
    """

    def __init__(
        self,
        edge_id: str,
        u_id: str,
        v_id: str,
        length: float,
        speed: float,
    ) -> None:
        """Initialize a Corridor with validated endpoints, length, and speed.

        Corridors always start enabled (``enabled=True``), with initial danger
        equal to ``0.0`` and initial dynamic weight equal to ``get_base_time()``.

        Args:
            edge_id: Unique, non-empty string identifier for the corridor.
            u_id: Non-empty string identifier of the first endpoint vertex.
            v_id: Non-empty string identifier of the second endpoint vertex.
            length: Strictly positive finite physical length of the corridor.
            speed: Strictly positive finite base traversal speed along the
                corridor.

        Raises:
            TypeError: If any identifier is not a ``str``, or if ``length`` or
                ``speed`` is not a real number.
            ValueError: If any identifier is empty/whitespace, if ``u_id`` and
                ``v_id`` are identical, or if ``length`` or ``speed`` is not
                finite or not strictly greater than zero.

        Time Complexity:
            O(1).
        """
        for param_name, value in (
            ("edge_id", edge_id),
            ("u_id", u_id),
            ("v_id", v_id),
        ):
            if not isinstance(value, str):
                raise TypeError(f"{param_name} must be a string.")
            if not value.strip():
                raise ValueError(f"{param_name} must be a non-empty string.")

        if u_id == v_id:
            raise ValueError("u_id and v_id must be distinct vertex identifiers.")

        if isinstance(length, bool) or not isinstance(length, (int, float)):
            raise TypeError("length must be a real number.")
        if not math.isfinite(length) or length <= 0.0:
            raise ValueError("length must be a finite number strictly greater than 0.")

        if isinstance(speed, bool) or not isinstance(speed, (int, float)):
            raise TypeError("speed must be a real number.")
        if not math.isfinite(speed) or speed <= 0.0:
            raise ValueError("speed must be a finite number strictly greater than 0.")

        super().__init__(edge_id, u_id, v_id, True)
        self._length: float = float(length)
        self._speed: float = float(speed)
        self._current_danger: float = 0.0
        self._current_weight: float = self.get_base_time()

    @property
    def length(self) -> float:
        """Return the physical length of the corridor.

        Returns:
            Strictly positive corridor length.

        Time Complexity:
            O(1).
        """
        return self._length

    @property
    def speed(self) -> float:
        """Return the base traversal speed along the corridor.

        Returns:
            Strictly positive traversal speed.

        Time Complexity:
            O(1).
        """
        return self._speed

    @property
    def current_danger(self) -> float:
        """Return the current danger score P(e) assigned to the corridor.

        Returns:
            Non-negative danger score.

        Time Complexity:
            O(1).
        """
        return self._current_danger

    @current_danger.setter
    def current_danger(self, value: float) -> None:
        """Set the current danger score P(e) of the corridor.

        Updating ``current_danger`` directly does not recalculate
        ``current_weight`` because the dynamic weight depends on the
        simulation risk parameter ``alpha``.

        Args:
            value: Non-negative finite danger score.

        Raises:
            TypeError: If ``value`` is not a real number.
            ValueError: If ``value`` is not finite or is negative.

        Time Complexity:
            O(1).
        """
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("current_danger must be a real number.")
        if not math.isfinite(value) or value < 0.0:
            raise ValueError(
                "current_danger must be a finite number greater than or equal to 0."
            )
        self._current_danger = float(value)

    @property
    def current_weight(self) -> float:
        """Return the current dynamic traversal weight w(e) of the corridor.

        Returns:
            Current dynamic weight of the corridor.

        Time Complexity:
            O(1).
        """
        return self._current_weight

    def get_base_time(self) -> float:
        """Compute the base traversal time of the corridor: t(e) = length / speed.

        Returns:
            Base traversal time without danger penalty.

        Time Complexity:
            O(1).
        """
        return self._length / self._speed
