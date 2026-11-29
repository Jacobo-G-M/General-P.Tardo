"""Concrete elevated graph structure G_E for human forces and defenses."""

from collections import deque
from typing import Any, Deque, List, Optional, Set

from Business.Structures.graph import Graph
from Models.elevated_edge import ElevatedEdge
from Models.elevated_vertex import ElevatedVertex


class ElevatedGraph(Graph):
    """Concrete undirected graph representing the human elevated network G_E.

    Extends ``Graph`` with elevated-network invariants and domain queries:
    - Accepts only ``ElevatedVertex`` (including ``Tower``) and
      ``ElevatedEdge`` (including ``Bridge``) instances, guaranteeing strict
      isolation from the maze graph G_M.
    - Enforces the mandatory rule that a scenario has at most one vertex of
      type ``'BASE'``, tracking its immutable identifier in ``_base_id``.
    - Provides BFS connected-component discovery over walk-traversable edges,
      active-tower retrieval, and mode-filtered edge availability queries.
    """

    def __init__(self) -> None:
        """Initialize an empty elevated graph with no base assigned yet."""
        super().__init__()
        self._base_id: Optional[str] = None

    # -------------------------------------------------------------------------
    # Getters and Setters
    # -------------------------------------------------------------------------

    @property
    def base_id(self) -> Optional[str]:
        """Return the identifier of the BASE vertex, or None if not added yet.

        Read-only property: managed automatically by ``add_vertex`` to preserve
        the single-base invariant of G_E.
        """
        return self._base_id

    def _is_active_tower(self, vertex: ElevatedVertex) -> bool:
        """Return True if vertex represents an active defensive Tower.

        Checks both the normalized position type (``'TOWER'``) and runtime
        ``Tower`` subclass identity without failing if ``Models.tower`` has
        not been implemented yet.
        """
        if vertex.pos_type == "TOWER":
            return True
        try:
            from Models.tower import Tower  # noqa: PLC0415

            if isinstance(vertex, Tower):
                return True
        except ImportError:
            try:
                from Models.Graphs.tower import Tower as GraphTower  # noqa: PLC0415

                if isinstance(vertex, GraphTower):
                    return True
            except ImportError:
                pass
        return type(vertex).__name__ == "Tower"

    # =========================================================================
    # Methods
    # =========================================================================

    def add_vertex(self, vertex: ElevatedVertex) -> bool:
        """Register an ElevatedVertex while enforcing the single-BASE rule.

        Overrides ``Graph.add_vertex`` to reject non-elevated vertices and to
        prevent registering more than one vertex of type ``'BASE'``.

        Args:
            vertex: ElevatedVertex (or subclass such as Tower) to insert.

        Returns:
            True if the vertex was inserted; False if a vertex with the same
            ID already exists in this graph.

        Raises:
            TypeError: If vertex is not an instance of ElevatedVertex.
            ValueError: If vertex has pos_type 'BASE' and another distinct
                BASE vertex is already registered in this graph.

        Time Complexity:
            O(1) average.
        """
        if not isinstance(vertex, ElevatedVertex):
            raise TypeError(
                "ElevatedGraph only accepts ElevatedVertex instances."
            )

        v_id = vertex.get_id()
        if v_id in self._vertices_by_id:
            return False

        if vertex.pos_type == "BASE" and self._base_id is not None:
            raise ValueError(
                f"ElevatedGraph already has a BASE vertex ('{self._base_id}'). "
                f"Cannot register a second BASE vertex ('{v_id}')."
            )

        inserted = super().add_vertex(vertex)
        if inserted and vertex.pos_type == "BASE":
            self._base_id = v_id
        return inserted

    def add_edge(self, edge: ElevatedEdge) -> bool:
        """Register an ElevatedEdge (or Bridge) between two existing vertices.

        Overrides ``Graph.add_edge`` to guarantee that only elevated-network
        edges are stored in G_E.

        Args:
            edge: ElevatedEdge (or subclass such as Bridge) to insert.

        Returns:
            True if the edge was inserted; False otherwise.

        Raises:
            TypeError: If edge is not an instance of ElevatedEdge.

        Time Complexity:
            O(1) average.
        """
        if not isinstance(edge, ElevatedEdge):
            raise TypeError(
                "ElevatedGraph only accepts ElevatedEdge instances."
            )
        return super().add_edge(edge)

    def get_base(self) -> ElevatedVertex:
        """Return the unique BASE vertex of this elevated graph.

        Returns:
            The ElevatedVertex whose ``pos_type`` is ``'BASE'``.

        Raises:
            ValueError: If no valid BASE vertex is registered in the graph.

        Time Complexity:
            O(1) average.
        """
        if self._base_id is None or self._base_id not in self._vertices_by_id:
            raise ValueError(
                "No BASE vertex is defined in this ElevatedGraph."
            )
        base_vertex = self._vertices_by_id[self._base_id]
        if (
            not isinstance(base_vertex, ElevatedVertex)
            or base_vertex.pos_type != "BASE"
        ):
            raise ValueError(
                "Registered BASE vertex is no longer marked with pos_type 'BASE'."
            )
        return base_vertex

    def promote_to_tower(self, tower: ElevatedVertex) -> bool:
        """Replace an existing TOWER_CANDIDATE vertex with an active Tower.

        Preserves all incident edges in ``_adjacency_list`` while upgrading
        the vertex object stored in ``_vertices_by_id`` after ``MSTPlanner``
        selects its winning tower positions.

        Args:
            tower: Promoted Tower (or ElevatedVertex with pos_type 'TOWER')
                whose ID matches an existing TOWER_CANDIDATE in this graph.

        Returns:
            True if the candidate was promoted; False if the ID does not exist
            or the existing vertex is not a TOWER_CANDIDATE.

        Raises:
            TypeError: If tower is not an ElevatedVertex or not an active tower.

        Time Complexity:
            O(1) average.
        """
        if not isinstance(tower, ElevatedVertex):
            raise TypeError(
                "Argument 'tower' must be an ElevatedVertex or Tower instance."
            )
        if not self._is_active_tower(tower):
            raise ValueError(
                "Argument 'tower' must have pos_type 'TOWER' or be a Tower instance."
            )

        v_id = tower.get_id()
        existing = self._vertices_by_id.get(v_id)
        if (
            existing is None
            or not isinstance(existing, ElevatedVertex)
            or not existing.is_tower_candidate()
        ):
            return False

        self._vertices_by_id[v_id] = tower
        return True

    def get_connected_component(self, start_id: str) -> List[str]:
        """Find all vertex IDs reachable from start_id on foot using BFS.

        Performs a custom breadth-first search starting at ``start_id`` and
        traversing only edges where ``edge.is_traversable('WALK')`` is True
        (excluding disabled/destroyed bridges and motorcycle-only paths).

        Args:
            start_id: String identifier of the starting vertex.

        Returns:
            Lexicographically sorted list of reachable vertex IDs in the
            connected component (including ``start_id``), or an empty list if
            ``start_id`` does not exist in the graph.

        Raises:
            TypeError: If start_id is not a string.

        Time Complexity:
            O(|V_c| + |E_c| + |V_c| log |V_c|), where |V_c| and |E_c| are the
            vertices and incident edges explored in the reachable component.
        """
        if not isinstance(start_id, str):
            raise TypeError("Argument 'start_id' must be a string.")
        if start_id not in self._vertices_by_id:
            return []

        visited: Set[str] = {start_id}
        queue: Deque[str] = deque([start_id])

        while queue:
            current_id = queue.popleft()
            for neighbor_id, edge in self._adjacency_list[current_id].items():
                if (
                    neighbor_id not in visited
                    and isinstance(edge, ElevatedEdge)
                    and edge.is_traversable("WALK")
                ):
                    visited.add(neighbor_id)
                    queue.append(neighbor_id)

        return sorted(visited)

    def get_active_towers(self) -> List[Any]:
        """Return all active Tower vertices ordered lexicographically by ID.

        Filters ``_vertices_by_id`` for vertices that are active towers
        (instances of ``Tower`` or vertices with ``pos_type == 'TOWER'``).

        Returns:
            List of active tower vertices sorted ascending by vertex ID.

        Time Complexity:
            O(|V| + |T| log |T|), where |T| is the number of active towers.
        """
        active_towers = [
            vertex
            for vertex in self._vertices_by_id.values()
            if isinstance(vertex, ElevatedVertex)
            and self._is_active_tower(vertex)
        ]
        return sorted(active_towers, key=lambda vertex: vertex.get_id())

    def get_available_edges(self, mode: str) -> List[ElevatedEdge]:
        """Return all edges currently traversable in the specified mode.

        Iterates over ``_edges_by_id``, keeps edges for which
        ``edge.is_traversable(mode)`` is True, and returns them sorted
        lexicographically by edge ID.

        Args:
            mode: Ground transport mode ('WALK' or 'MOTO', case-insensitive).

        Returns:
            List of traversable ElevatedEdge instances sorted by edge ID.

        Raises:
            TypeError: If mode is not a string.

        Time Complexity:
            O(|E| + |A| log |A|), where |A| is the number of available edges.
        """
        if not isinstance(mode, str):
            raise TypeError("Argument 'mode' must be a string.")

        available = [
            edge
            for edge in self._edges_by_id.values()
            if isinstance(edge, ElevatedEdge) and edge.is_traversable(mode)
        ]
        return sorted(available, key=lambda edge: edge.get_id())
