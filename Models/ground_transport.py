"""Ground transport operation (on foot or by motorcycle) on the elevated graph."""

from __future__ import annotations

import math
from typing import Any, List, Optional, Tuple

from Models.transport_operation import TransportOperation


class GroundTransport(TransportOperation):
    """Represents a ground movement operation ('WALK' or 'MOTO') along the elevated graph.

    Rules enforced by attributes:
        - 'WALK' mode carries exactly 1 soldier.
        - 'MOTO' mode carries 1 or 2 soldiers.
    """

    VALID_MODES: Tuple[str, ...] = ("WALK", "MOTO")

    def __init__(
        self,
        operation_id: str,
        passengers: List[Any],
        origin_id: str,
        destination_id: str,
        mode: str,
        route_vertices: List[str],
        current_edge: Optional[Any] = None,
        edge_progress: float = 0.0,
        status: str = "IN_TRANSIT",
    ) -> None:
        """Initialize a ground transport operation with capacity validation.

        Args:
            operation_id: Unique string identifier for this operation.
            passengers: Soldiers traveling (1 for 'WALK'; 1 or 2 for 'MOTO').
            origin_id: Starting vertex ID in the elevated graph.
            destination_id: Target vertex ID in the elevated graph.
            mode: Ground transport mode ('WALK' or 'MOTO').
            route_vertices: Ordered list of vertex IDs defining the planned route.
            current_edge: ElevatedEdge or Bridge currently being traversed, if any.
            edge_progress: Elapsed travel time on current_edge in seconds.
            status: Initial lifecycle status (defaults to 'IN_TRANSIT').
        """
        super().__init__(
            operation_id=operation_id,
            passengers=passengers,
            origin_id=origin_id,
            destination_id=destination_id,
            status=status,
        )
        self.mode = mode
        self._validate_passenger_capacity()
        self.route_vertices = route_vertices
        self.current_edge = current_edge
        self.edge_progress = edge_progress
        self.current_index = 0
        self.halted_vertex_id = None
        self.bridge_collapsed_flag = False

    def _validate_passenger_capacity(self) -> None:
        """Verify that passenger count matches the active ground transport mode."""
        count = len(self._passengers)
        if self._mode == "WALK" and count != 1:
            raise ValueError("WALK mode requires exactly 1 soldier.")
        if self._mode == "MOTO" and count not in (1, 2):
            raise ValueError("MOTO mode requires 1 or 2 soldiers.")

    @property
    def mode(self) -> str:
        """Return the ground travel mode ('WALK' or 'MOTO')."""
        return self._mode

    @mode.setter
    def mode(self, value: str) -> None:
        """Set the ground travel mode after validating it."""
        if value not in self.VALID_MODES:
            raise ValueError(
                f"Invalid ground mode '{value}'. Must be one of {self.VALID_MODES}."
            )
        self._mode = value

    @property
    def route_vertices(self) -> List[str]:
        """Return the ordered list of vertex IDs along the planned route."""
        return self._route_vertices

    @route_vertices.setter
    def route_vertices(self, value: List[str]) -> None:
        """Set the ordered list of route vertex IDs."""
        if not isinstance(value, list) or not all(
            isinstance(v, str) and v.strip() for v in value
        ):
            raise ValueError("route_vertices must be a list of non-empty string IDs.")
        self._route_vertices = list(value)

    @property
    def current_edge(self) -> Optional[Any]:
        """Return the elevated edge or bridge currently being traversed."""
        return self._current_edge

    @current_edge.setter
    def current_edge(self, value: Optional[Any]) -> None:
        """Set the edge currently being traversed (or None if at a vertex)."""
        self._current_edge = value

    @property
    def edge_progress(self) -> float:
        """Return the elapsed travel time on the current edge in seconds."""
        return self._edge_progress

    @edge_progress.setter
    def edge_progress(self, value: float) -> None:
        """Set the elapsed travel time on the current edge."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("edge_progress must be a numeric value.")
        if not math.isfinite(value) or value < 0.0:
            raise ValueError("edge_progress must be a finite non-negative number.")
        self._edge_progress = float(value)

    @property
    def current_index(self) -> int:
        """Return the current vertex index within route_vertices."""
        return self._current_index

    @current_index.setter
    def current_index(self, value: int) -> None:
        """Set the current vertex index within route_vertices."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("current_index must be a non-negative integer.")
        self._current_index = value

    @property
    def halted_vertex_id(self) -> Optional[str]:
        """Return the vertex ID where the transport halted due to disconnection."""
        return self._halted_vertex_id

    @halted_vertex_id.setter
    def halted_vertex_id(self, value: Optional[str]) -> None:
        """Set the vertex ID where the transport is halted (or None if not halted)."""
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError("halted_vertex_id must be a non-empty string or None.")
        self._halted_vertex_id = value

    @property
    def bridge_collapsed_flag(self) -> bool:
        """Return whether a bridge collapsed during the most recent crossing step."""
        return self._bridge_collapsed_flag

    @bridge_collapsed_flag.setter
    def bridge_collapsed_flag(self, value: bool) -> None:
        """Set the flag indicating whether a bridge collapsed on this transport."""
        if not isinstance(value, bool):
            raise TypeError("bridge_collapsed_flag must be a boolean.")
        self._bridge_collapsed_flag = value
