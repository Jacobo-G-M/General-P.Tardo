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
        self._step_events: List[str] = []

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

    @property
    def step_events(self) -> List[str]:
        """Return a copy of explanatory events produced during the latest update."""
        return list(self._step_events)

    def get_current_position(self, graph: Any) -> Tuple[float, float]:
        """Compute the 2D spatial position (x, y) of this ground transport.

        Interpolates linearly along the active edge when in transit, or returns
        the coordinates of the current/halted vertex when stationary.

        Args:
            graph: ElevatedGraph instance providing get_vertex(vertex_id).

        Returns:
            Tuple (x, y) representing current horizontal position on the shared plane.
        """
        if graph is None or not callable(getattr(graph, "get_vertex", None)):
            raise TypeError("graph must provide a callable get_vertex(vertex_id) method.")

        if self._status == "HALTED" and self._halted_vertex_id is not None:
            halted_v = graph.get_vertex(self._halted_vertex_id)
            if halted_v is not None:
                hx, hy = halted_v.get_coords()
                return (float(hx), float(hy))

        if (
            self._current_edge is not None
            and 0 <= self._current_index < len(self._route_vertices) - 1
        ):
            u_vertex = graph.get_vertex(self._route_vertices[self._current_index])
            v_vertex = graph.get_vertex(self._route_vertices[self._current_index + 1])
            if u_vertex is not None and v_vertex is not None:
                x1, y1 = u_vertex.get_coords()
                x2, y2 = v_vertex.get_coords()
                travel_time = float(self._current_edge.get_travel_time(self._mode))
                ratio = (
                    min(1.0, max(0.0, self._edge_progress / travel_time))
                    if travel_time > 0.0
                    else 0.0
                )
                return (
                    float(x1) + (float(x2) - float(x1)) * ratio,
                    float(y1) + (float(y2) - float(y1)) * ratio,
                )

        fallback_id = (
            self._route_vertices[min(self._current_index, len(self._route_vertices) - 1)]
            if self._route_vertices
            else self._origin_id
        )
        vertex = graph.get_vertex(fallback_id)
        if vertex is None:
            raise ValueError(f"Vertex '{fallback_id}' not found in elevated graph.")
        vx, vy = vertex.get_coords()
        return (float(vx), float(vy))

    def update(self, dt: float, graph: Any, pf: Any) -> None:
        """Advance ground movement by dt logical seconds along the elevated graph.

        Enforces project domain rules:
        - Returns immediately if status is 'COMPLETED', 'HALTED', or 'CANCELLED'.
        - An already-started bridge crossing is allowed to finish even if the bridge
          collapsed concurrently.
        - Completing a bridge crossing in 'MOTO' mode calls
          edge.register_moto_crossing() and sets bridge_collapsed_flag if it collapsed.
        - Before entering each upcoming edge, checks next_edge.is_traversable(mode);
          if blocked, recalculates from the current vertex or halts there.
        - On arrival at the final destination, releases tower reservations (if Tower),
          places soldiers via add_soldier, updates their state to 'STATIONED' (Tower)
          or 'IDLE_AT_BASE', and marks the operation 'COMPLETED'.

        Args:
            dt: Elapsed logical time in seconds (must be finite and >= 0).
            graph: ElevatedGraph instance containing vertices, edges, and bridges.
            pf: PathFinder instance used for dynamic route recalculation.

        Raises:
            ValueError: If dt is not a finite non-negative number or destination is missing.
        """
        if (
            isinstance(dt, bool)
            or not isinstance(dt, (int, float))
            or not math.isfinite(dt)
            or dt < 0.0
        ):
            raise ValueError("dt must be a finite non-negative number.")

        self._step_events = []
        if self._status in ("COMPLETED", "HALTED", "CANCELLED") or dt == 0.0:
            return

        self._bridge_collapsed_flag = False
        remaining_dt: float = float(dt)

        while remaining_dt > 0.0 and self._status == "IN_TRANSIT":
            # If not currently traversing an edge, attempt to enter the next segment.
            if self._current_edge is None:
                if (
                    not self._route_vertices
                    or self._current_index >= len(self._route_vertices) - 1
                ):
                    break

                u_id: str = self._route_vertices[self._current_index]
                v_id: str = self._route_vertices[self._current_index + 1]
                next_edge: Optional[Any] = graph.get_edge(u_id, v_id)

                if next_edge is None or not next_edge.is_traversable(self._mode):
                    # Bridge or road ahead is unavailable: recalculate before entering.
                    old_route = list(self._route_vertices)
                    if not self.recalculate_from_next_vertex(graph, pf):
                        self.halt_at_vertex(u_id)
                        self._step_events.append(
                            f"Ground transport '{self._operation_id}' ({self._mode}) "
                            f"halted at vertex '{u_id}': edge ({u_id} <-> {v_id}) is "
                            f"unavailable and no alternative route to '{self._destination_id}' exists."
                        )
                        return
                    self._step_events.append(
                        f"Ground transport '{self._operation_id}' ({self._mode}) "
                        f"recalculated route at '{u_id}' due to blocked edge ({u_id} <-> {v_id}): "
                        f"{old_route} -> {self._route_vertices}."
                    )
                    continue

                self._current_edge = next_edge
                self._edge_progress = 0.0

            # Progress along the active edge (crossings already started always finish).
            travel_time: float = float(self._current_edge.get_travel_time(self._mode))
            time_needed: float = max(0.0, travel_time - self._edge_progress)

            if remaining_dt < time_needed:
                self._edge_progress += remaining_dt
                remaining_dt = 0.0
            else:
                remaining_dt -= time_needed
                finished_edge: Any = self._current_edge

                # Motorcycle wear applies only once a bridge crossing finishes.
                if self._mode == "MOTO" and hasattr(finished_edge, "register_moto_crossing"):
                    edge_id_str = (
                        finished_edge.get_id()
                        if hasattr(finished_edge, "get_id")
                        else str(getattr(finished_edge, "id", "bridge"))
                    )
                    collapsed: bool = bool(finished_edge.register_moto_crossing())
                    curr_res = getattr(finished_edge, "current_resistance", 0)
                    max_res = getattr(finished_edge, "max_resistance", 0)
                    if collapsed:
                        self._bridge_collapsed_flag = True
                        rebuild_t = getattr(finished_edge, "rebuild_time", 0.0)
                        self._step_events.append(
                            f"Bridge '{edge_id_str}' collapsed (resistance 0/{max_res}) "
                            f"after motorcycle '{self._operation_id}' finished crossing. "
                            f"Reconstruction started ({rebuild_t:.1f}s)."
                        )
                    else:
                        self._step_events.append(
                            f"Bridge '{edge_id_str}' wore down to {curr_res}/{max_res} "
                            f"after motorcycle '{self._operation_id}' crossed."
                        )

                self._current_index += 1
                self._current_edge = None
                self._edge_progress = 0.0

                reached_vertex_id: str = self._route_vertices[self._current_index]
                for soldier in self._passengers:
                    if hasattr(soldier, "set_current_vertex_id"):
                        soldier.set_current_vertex_id(reached_vertex_id)
                    else:
                        soldier.current_vertex_id = reached_vertex_id

                if self._current_index >= len(self._route_vertices) - 1:
                    break

        # If the step ended right at an intermediate vertex, verify next segment availability.
        if (
            self._status == "IN_TRANSIT"
            and self._current_edge is None
            and 0 <= self._current_index < len(self._route_vertices) - 1
        ):
            u_id = self._route_vertices[self._current_index]
            v_id = self._route_vertices[self._current_index + 1]
            next_edge = graph.get_edge(u_id, v_id)
            if next_edge is None or not next_edge.is_traversable(self._mode):
                old_route = list(self._route_vertices)
                if not self.recalculate_from_next_vertex(graph, pf):
                    self.halt_at_vertex(u_id)
                    self._step_events.append(
                        f"Ground transport '{self._operation_id}' ({self._mode}) "
                        f"halted at vertex '{u_id}': edge ({u_id} <-> {v_id}) is "
                        f"unavailable and no alternative route to '{self._destination_id}' exists."
                    )
                    return
                self._step_events.append(
                    f"Ground transport '{self._operation_id}' ({self._mode}) "
                    f"recalculated route at '{u_id}' due to blocked edge ({u_id} <-> {v_id}): "
                    f"{old_route} -> {self._route_vertices}."
                )

        # Complete delivery if the operation reached the final vertex of its route.
        if (
            self._status == "IN_TRANSIT"
            and self._current_edge is None
            and (
                not self._route_vertices
                or self._current_index >= len(self._route_vertices) - 1
            )
        ):
            dest_vertex: Optional[Any] = graph.get_vertex(self._destination_id)
            if dest_vertex is None:
                raise ValueError(
                    f"Destination vertex '{self._destination_id}' does not exist in graph."
                )

            is_tower: bool = hasattr(dest_vertex, "release_reservation") or hasattr(
                dest_vertex, "release_slots"
            )
            if is_tower:
                if hasattr(dest_vertex, "release_reservation"):
                    dest_vertex.release_reservation(len(self._passengers))
                else:
                    dest_vertex.release_slots(len(self._passengers))

            arrived_ids: List[str] = []
            for soldier in self._passengers:
                sid = (
                    soldier.get_id()
                    if hasattr(soldier, "get_id")
                    else str(getattr(soldier, "id", "soldier"))
                )
                arrived_ids.append(sid)
                if is_tower and hasattr(soldier, "mark_arrived_at_tower"):
                    soldier.mark_arrived_at_tower(self._destination_id)
                else:
                    final_soldier_state: str = "STATIONED" if is_tower else "IDLE_AT_BASE"
                    if hasattr(soldier, "set_current_vertex_id"):
                        soldier.set_current_vertex_id(self._destination_id)
                    else:
                        soldier.current_vertex_id = self._destination_id

                    if hasattr(soldier, "set_state"):
                        soldier.set_state(final_soldier_state)
                    else:
                        soldier.state = final_soldier_state

                dest_vertex.add_soldier(soldier)

            self._status = "COMPLETED"
            role_label = "tower" if is_tower else "position"
            self._step_events.append(
                f"Ground transport '{self._operation_id}' ({self._mode}) delivered "
                f"{arrived_ids} to {role_label} '{self._destination_id}'."
            )

    def recalculate_from_next_vertex(self, graph: Any, pf: Any) -> bool:
        """Recalculate the remaining ground route from the next valid vertex.

        If the transport is currently stationed at a vertex (current_edge is None),
        recalculates from that vertex. If it is mid-crossing on an edge, recalculates
        from the destination vertex of the current edge without interrupting the
        active crossing.

        Args:
            graph: ElevatedGraph instance with current edge availability.
            pf: PathFinder instance providing dijkstra_elevated(...).

        Returns:
            True if a valid finite-cost alternative route was found and applied;
            False otherwise.

        Raises:
            ValueError: If graph or pf is None.
        """
        if graph is None or pf is None:
            raise ValueError("graph and pf cannot be None.")

        if not self._route_vertices:
            return False

        if self._current_edge is None:
            pivot_index: int = self._current_index
        else:
            pivot_index = self._current_index + 1

        if pivot_index < 0 or pivot_index >= len(self._route_vertices):
            return False

        from_v_id: str = self._route_vertices[pivot_index]
        new_path, cost = pf.dijkstra_elevated(
            graph,
            from_v_id,
            self._destination_id,
            self._mode,
        )

        if (
            not new_path
            or isinstance(cost, bool)
            or not isinstance(cost, (int, float))
            or not math.isfinite(cost)
        ):
            return False

        # Preserve prefix up to pivot_index so an active crossing is never interrupted.
        self._route_vertices = self._route_vertices[:pivot_index] + list(new_path)
        return True

    def halt_at_vertex(self, vertex_id: str) -> None:
        """Halt the ground transport at a vertex when no alternative route exists.

        Sets status to 'HALTED', clears active edge progress, stores vertex_id as
        the resume point, and updates passenger positions while keeping them in a
        non-attacking transit state.

        Args:
            vertex_id: Non-empty identifier of the vertex where soldiers wait.

        Raises:
            ValueError: If vertex_id is not a non-empty string.
        """
        if not isinstance(vertex_id, str) or not vertex_id.strip():
            raise ValueError("vertex_id must be a non-empty string.")

        self._status = "HALTED"
        self._current_edge = None
        self._edge_progress = 0.0
        self._halted_vertex_id = vertex_id

        for soldier in self._passengers:
            if hasattr(soldier, "set_current_vertex_id"):
                soldier.set_current_vertex_id(vertex_id)
            else:
                soldier.current_vertex_id = vertex_id

            # Soldiers waiting during a halted transit must not attack.
            if hasattr(soldier, "set_state"):
                soldier.set_state("IN_TRANSIT")
            else:
                soldier.state = "IN_TRANSIT"

    def resume_if_connected(self, graph: Any, pf: Any) -> bool:
        """Retry pathfinding for a halted transport after connectivity changes.

        If the operation is in 'HALTED' status, queries pf.dijkstra_elevated from
        the halted vertex to destination_id. When a valid finite-cost path exists,
        updates route_vertices, resets traversal cursors, clears halted_vertex_id,
        restores status to 'IN_TRANSIT', and returns True.

        Args:
            graph: ElevatedGraph instance reflecting updated bridge availability.
            pf: PathFinder instance providing dijkstra_elevated(...).

        Returns:
            True if the transport resumed movement; False if not halted or still disconnected.

        Raises:
            ValueError: If graph or pf is None.
        """
        if graph is None or pf is None:
            raise ValueError("graph and pf cannot be None.")

        if self._status != "HALTED":
            return False

        resume_vertex_id: Optional[str] = self._halted_vertex_id
        if resume_vertex_id is None and 0 <= self._current_index < len(self._route_vertices):
            resume_vertex_id = self._route_vertices[self._current_index]
        if resume_vertex_id is None:
            return False

        new_path, cost = pf.dijkstra_elevated(
            graph,
            resume_vertex_id,
            self._destination_id,
            self._mode,
        )

        if (
            not new_path
            or isinstance(cost, bool)
            or not isinstance(cost, (int, float))
            or not math.isfinite(cost)
        ):
            return False

        self._route_vertices = list(new_path)
        self._current_index = 0
        self._current_edge = None
        self._edge_progress = 0.0
        self._halted_vertex_id = None
        self._status = "IN_TRANSIT"
        return True
