"""Abstract base graph data structure built from scratch for G_E and G_M."""

from abc import ABC
from typing import Dict, List, Optional

from Models.edge import Edge
from Models.vertex import Vertex


class Graph(ABC):
    """Abstract undirected simple graph implemented from scratch.

    Stores vertices, edges, and adjacency relationships using three
    synchronized dictionaries:
    - ``_vertices_by_id`` for O(1) vertex lookup by ID.
    - ``_edges_by_id`` for O(1) edge lookup and duplicate-ID prevention.
    - ``_adjacency_list`` mapping each vertex ID to a dictionary of
      ``{neighbor_id: Edge}`` for O(1) edge lookup between any pair of
      vertices and O(deg(v)) neighborhood iteration.

    Concrete subclasses (ElevatedGraph and MazeGraph) extend this class
    with domain-specific invariants and queries.
    """

    def __new__(cls, *args: object, **kwargs: object) -> "Graph":
        """Prevent direct instantiation of the abstract Graph base class."""
        if cls is Graph:
            raise TypeError(
                "Cannot instantiate abstract class 'Graph' directly. "
                "Use a concrete subclass such as ElevatedGraph or MazeGraph."
            )
        return super().__new__(cls)

    def __init__(self) -> None:
        """Initialize an empty undirected graph structure."""
        self._vertices_by_id: Dict[str, Vertex] = {}
        self._edges_by_id: Dict[str, Edge] = {}
        self._adjacency_list: Dict[str, Dict[str, Edge]] = {}

    # -------------------------------------------------------------------------
    # Getters and Setters
    # -------------------------------------------------------------------------

    @property
    def vertices_by_id(self) -> Dict[str, Vertex]:
        """Return a shallow copy of the vertex dictionary to protect invariants.

        Read-only property: vertices must be registered via ``add_vertex`` to
        keep ``_vertices_by_id`` and ``_adjacency_list`` synchronized.
        """
        return dict(self._vertices_by_id)

    @property
    def edges_by_id(self) -> Dict[str, Edge]:
        """Return a shallow copy of the edge dictionary to protect invariants.

        Read-only property: edges must be registered via ``add_edge`` to keep
        ``_edges_by_id`` and both directions of ``_adjacency_list`` in sync.
        """
        return dict(self._edges_by_id)

    @property
    def adjacency_list(self) -> Dict[str, Dict[str, Edge]]:
        """Return a shallow copy of the adjacency structure per vertex.

        Read-only property: mutations must go through ``add_vertex`` and
        ``add_edge`` so undirected symmetry is never broken.
        """
        return {
            v_id: dict(neighbors)
            for v_id, neighbors in self._adjacency_list.items()
        }

    # =========================================================================
    # Methods
    # =========================================================================

    def add_vertex(self, vertex: Vertex) -> bool:
        """Register a vertex in the graph if its ID is not already present.

        Args:
            vertex: Concrete Vertex instance to add.

        Returns:
            True if the vertex was inserted and its adjacency entry initialized;
            False if a vertex with the same ID already exists.

        Raises:
            TypeError: If vertex is not an instance of Vertex.

        Time Complexity:
            O(1) average.
        """
        if not isinstance(vertex, Vertex):
            raise TypeError("Argument 'vertex' must be an instance of Vertex.")

        v_id = vertex.get_id()
        if v_id in self._vertices_by_id:
            return False

        self._vertices_by_id[v_id] = vertex
        self._adjacency_list[v_id] = {}
        return True

    def add_edge(self, edge: Edge) -> bool:
        """Register an undirected edge between two existing vertices.

        Validates that:
        1. No edge with the same ID is already registered.
        2. Both endpoints ``u_id`` and ``v_id`` exist in ``_vertices_by_id``.
        3. Endpoints are distinct and no edge already connects that pair.

        If all checks pass, the edge is stored in ``_edges_by_id`` and
        symmetrically in ``_adjacency_list[u_id][v_id]`` and
        ``_adjacency_list[v_id][u_id]``.

        Args:
            edge: Concrete Edge instance to add.

        Returns:
            True if the edge was inserted; False otherwise (leaving graph
            state unchanged).

        Raises:
            TypeError: If edge is not an instance of Edge.

        Time Complexity:
            O(1) average.
        """
        if not isinstance(edge, Edge):
            raise TypeError("Argument 'edge' must be an instance of Edge.")

        edge_id = edge.get_id()
        u_id, v_id = edge.get_endpoints()

        if edge_id in self._edges_by_id:
            return False
        if u_id == v_id:
            return False
        if u_id not in self._vertices_by_id or v_id not in self._vertices_by_id:
            return False
        if v_id in self._adjacency_list[u_id] or u_id in self._adjacency_list[v_id]:
            return False

        self._edges_by_id[edge_id] = edge
        self._adjacency_list[u_id][v_id] = edge
        self._adjacency_list[v_id][u_id] = edge
        return True

    def get_vertex(self, v_id: str) -> Optional[Vertex]:
        """Retrieve a vertex by its unique identifier.

        Args:
            v_id: String identifier of the target vertex.

        Returns:
            The matching Vertex instance, or None if not found.

        Raises:
            TypeError: If v_id is not a string.

        Time Complexity:
            O(1) average.
        """
        if not isinstance(v_id, str):
            raise TypeError("Argument 'v_id' must be a string.")
        return self._vertices_by_id.get(v_id)

    def get_edge(self, u_id: str, v_id: str) -> Optional[Edge]:
        """Retrieve the undirected edge connecting vertices u_id and v_id.

        Args:
            u_id: String identifier of the first vertex.
            v_id: String identifier of the second vertex.

        Returns:
            The Edge connecting u_id and v_id, or None if no connection exists.

        Raises:
            TypeError: If u_id or v_id is not a string.

        Time Complexity:
            O(1) average.
        """
        if not isinstance(u_id, str) or not isinstance(v_id, str):
            raise TypeError("Arguments 'u_id' and 'v_id' must be strings.")

        neighbors = self._adjacency_list.get(u_id)
        if neighbors is None:
            return None
        return neighbors.get(v_id)

    def get_neighbors(self, v_id: str) -> List[Vertex]:
        """Return adjacent vertices of v_id ordered lexicographically by ID.

        Args:
            v_id: String identifier of the source vertex.

        Returns:
            List of adjacent Vertex objects sorted by vertex ID, or an empty
            list if v_id does not exist in the graph.

        Raises:
            TypeError: If v_id is not a string.

        Time Complexity:
            O(deg(v) log deg(v)) due to lexicographical sorting of neighbor IDs.
        """
        if not isinstance(v_id, str):
            raise TypeError("Argument 'v_id' must be a string.")

        neighbors = self._adjacency_list.get(v_id)
        if neighbors is None:
            return []
        return [
            self._vertices_by_id[neighbor_id]
            for neighbor_id in sorted(neighbors.keys())
        ]

    def get_incident_edges(self, v_id: str) -> List[Edge]:
        """Return all edges incident to v_id ordered by opposite neighbor ID.

        Args:
            v_id: String identifier of the source vertex.

        Returns:
            List of incident Edge objects ordered lexicographically by neighbor
            ID for deterministic traversal, or an empty list if v_id does not
            exist in the graph.

        Raises:
            TypeError: If v_id is not a string.

        Time Complexity:
            O(deg(v) log deg(v)) due to sorting neighbor IDs for determinism.
        """
        if not isinstance(v_id, str):
            raise TypeError("Argument 'v_id' must be a string.")

        neighbors = self._adjacency_list.get(v_id)
        if neighbors is None:
            return []
        return [
            neighbors[neighbor_id]
            for neighbor_id in sorted(neighbors.keys())
        ]
