"""Corridor edge entity for the enemy convoy maze graph (G_M)."""

from __future__ import annotations

import math
from typing import Any, Tuple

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

    def get_midpoint(self, maze: Any) -> Tuple[float, float]:
        """Compute the 2D midpoint between the corridor's endpoint vertices.

        Retrieves the endpoint vertices ``_u_id`` and ``_v_id`` from
        ``maze.get_vertex(...)`` and computes ``((x1 + x2) / 2.0, (y1 + y2) / 2.0)``.

        Args:
            maze: Maze graph object providing a ``get_vertex(vertex_id)``
                method that returns a ``Vertex`` instance (or ``None`` if absent).

        Returns:
            A ``(mx, my)`` tuple representing the corridor's 2D midpoint.

        Raises:
            TypeError: If ``maze`` does not provide a callable ``get_vertex``
                method.
            KeyError: If either endpoint vertex ``_u_id`` or ``_v_id`` is not
                found in ``maze``.

        Time Complexity:
            O(1) average time, assuming O(1) lookup in ``maze.get_vertex``.
        """
        get_vertex = getattr(maze, "get_vertex", None)
        if not callable(get_vertex):
            raise TypeError(
                "maze must provide a callable get_vertex(vertex_id) method."
            )

        u_vertex = get_vertex(self._u_id)
        if u_vertex is None:
            raise KeyError(f"Endpoint vertex '{self._u_id}' not found in maze.")

        v_vertex = get_vertex(self._v_id)
        if v_vertex is None:
            raise KeyError(f"Endpoint vertex '{self._v_id}' not found in maze.")

        x1, y1 = u_vertex.get_coords()
        x2, y2 = v_vertex.get_coords()
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    def recalculate_weight(
        self,
        alpha: float,
        avg_damage_rate: float,
    ) -> float:
        """Recalculate the corridor's potential danger P(e) and dynamic weight w(e).

        Applies the domain formulas:
            - ``base_time = t(e) = length / speed``
            - ``P(e) = avg_damage_rate * base_time``
            - ``w(e) = base_time + alpha * P(e)``

        Args:
            alpha: Non-negative finite danger weighting factor.
            avg_damage_rate: Non-negative finite average damage per second
                received while traversing this corridor.

        Returns:
            Updated dynamic traversal weight ``w(e)``.

        Raises:
            TypeError: If ``alpha`` or ``avg_damage_rate`` is not a real number.
            ValueError: If ``alpha`` or ``avg_damage_rate`` is not finite or is
                strictly less than zero.

        Time Complexity:
            O(1).
        """
        if isinstance(alpha, bool) or not isinstance(alpha, (int, float)):
            raise TypeError("alpha must be a real number.")
        if not math.isfinite(alpha) or alpha < 0.0:
            raise ValueError("alpha must be a finite number greater than or equal to 0.")

        if isinstance(avg_damage_rate, bool) or not isinstance(
            avg_damage_rate, (int, float)
        ):
            raise TypeError("avg_damage_rate must be a real number.")
        if not math.isfinite(avg_damage_rate) or avg_damage_rate < 0.0:
            raise ValueError(
                "avg_damage_rate must be a finite number greater than or equal to 0."
            )

        base_time = self.get_base_time()
        self._current_danger = float(avg_damage_rate) * base_time
        self._current_weight = base_time + float(alpha) * self._current_danger
        return self._current_weight
