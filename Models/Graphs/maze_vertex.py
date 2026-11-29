"""Maze vertex entity for the enemy convoy maze graph (G_M)."""

from __future__ import annotations

import math
from typing import Final

from Models.vertex import Vertex


class MazeVertex(Vertex):
    """Represents a vertex in the undirected maze graph (G_M).

    Each maze vertex has a unique immutable string identifier, 2D spatial
    coordinates inherited from ``Vertex``, and a classification indicating
    whether it is an entry point, an exit point, or an internal intersection.
    """

    VALID_VERTEX_TYPES: Final[frozenset[str]] = frozenset(
        {"ENTRY", "EXIT", "INTERSECTION"}
    )

    def __init__(
        self,
        vertex_id: str,
        x: float,
        y: float,
        vertex_type: str,
    ) -> None:
        """Initialize a MazeVertex with validated coordinates and type.

        Args:
            vertex_id: Unique, non-empty string identifier for the vertex.
            x: Finite horizontal coordinate of the vertex.
            y: Finite vertical coordinate of the vertex.
            vertex_type: Vertex classification; must be one of
                ``'ENTRY'``, ``'EXIT'``, or ``'INTERSECTION'``.

        Raises:
            TypeError: If ``vertex_id`` or ``vertex_type`` is not a ``str``,
                or if ``x`` or ``y`` is not a real number.
            ValueError: If ``vertex_id`` is empty/whitespace, if ``x`` or ``y``
                is not finite, or if ``vertex_type`` is not a valid type.

        Time Complexity:
            O(1).
        """
        if not isinstance(vertex_id, str):
            raise TypeError("vertex_id must be a string.")
        if not vertex_id.strip():
            raise ValueError("vertex_id must be a non-empty string.")
        if isinstance(x, bool) or not isinstance(x, (int, float)):
            raise TypeError("x coordinate must be a real number.")
        if not math.isfinite(x):
            raise ValueError("x coordinate must be finite.")
        if isinstance(y, bool) or not isinstance(y, (int, float)):
            raise TypeError("y coordinate must be a real number.")
        if not math.isfinite(y):
            raise ValueError("y coordinate must be finite.")
        if not isinstance(vertex_type, str):
            raise TypeError("vertex_type must be a string.")
        if vertex_type not in self.VALID_VERTEX_TYPES:
            allowed = ", ".join(sorted(self.VALID_VERTEX_TYPES))
            raise ValueError(
                f"Invalid vertex_type '{vertex_type}'. Must be one of: {allowed}."
            )

        super().__init__(vertex_id, float(x), float(y))
        self._vertex_type: str = vertex_type

    @property
    def vertex_type(self) -> str:
        """Return the maze vertex classification.

        Returns:
            One of ``'ENTRY'``, ``'EXIT'``, or ``'INTERSECTION'``.

        Time Complexity:
            O(1).
        """
        return self._vertex_type

    def is_entry(self) -> bool:
        """Return whether this vertex is a maze entry point.

        Returns:
            ``True`` if ``_vertex_type == 'ENTRY'``, ``False`` otherwise.

        Time Complexity:
            O(1).
        """
        return self._vertex_type == "ENTRY"

    def is_exit(self) -> bool:
        """Return whether this vertex is a maze exit point.

        Returns:
            ``True`` if ``_vertex_type == 'EXIT'``, ``False`` otherwise.

        Time Complexity:
            O(1).
        """
        return self._vertex_type == "EXIT"
