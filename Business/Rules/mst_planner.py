"""Defense planning algorithms: Prim's MST and greedy tower placement."""

from collections import deque
import copy
import inspect
import math
from typing import Any, Deque, Dict, List, Optional, Set, Tuple

from Business.Structures.elevated_graph import ElevatedGraph
from Business.Structures.priority_queue import PriorityQueue
from Models.elevated_edge import ElevatedEdge
from Models.elevated_vertex import ElevatedVertex


class MSTPlanner:
    """Stateless planning service for initial defensive tower distribution.

    Implements the three mandatory pre-combat planning stages without external
    graph libraries:
    1. ``build_mst``: Builds the Minimum Spanning Tree T_E over the connected
       component of G_E containing the base using Prim's algorithm with our
       custom binary Min-Heap ``PriorityQueue`` and ``walk_time`` as weight,
       leaving the original G_E completely unmodified.
    2. ``compute_tree_distances``: Computes exact accumulated walking times
       D_T(B, p) from the base B to every vertex p along T_E using BFS.
    3. ``select_optimal_towers``: Greedily selects up to K tower candidates
       maximizing S(p) = C(p) / (1 + D_T(B, p) / D_0), breaking ties by
       smaller D_T(B, p) and finally by lexicographical vertex ID.
    """

    _FLOAT_TOL: float = 1e-12

    def __init__(self) -> None:
        """Initialize the stateless MSTPlanner service."""

    # -------------------------------------------------------------------------
    # Internal Validation and Integration Helpers
    # -------------------------------------------------------------------------

    def _validate_graph_and_base(
        self, graph: ElevatedGraph, base_id: str, graph_arg_name: str
    ) -> ElevatedVertex:
        """Validate ElevatedGraph type and verify that base_id exists in it."""
        if not isinstance(graph, ElevatedGraph):
            raise TypeError(
                f"Argument '{graph_arg_name}' must be an instance of "
                "ElevatedGraph."
            )
        if not isinstance(base_id, str):
            raise TypeError("Argument 'base_id' must be a string.")
        if not base_id.strip():
            raise ValueError("Argument 'base_id' must be a non-empty string.")

        base_vertex = graph.get_vertex(base_id)
        if base_vertex is None or not isinstance(base_vertex, ElevatedVertex):
            raise ValueError(
                f"Base vertex '{base_id}' does not exist in '{graph_arg_name}'."
            )
        return base_vertex

    def _extract_corridors(self, maze: Any) -> List[Any]:
        """Extract all corridor objects from a MazeGraph-like object."""
        if maze is None:
            raise TypeError("Argument 'maze' cannot be None.")
        if hasattr(maze, "edges_by_id"):
            return list(maze.edges_by_id.values())
        if hasattr(maze, "_edges_by_id"):
            return list(maze._edges_by_id.values())
        raise TypeError(
            "Argument 'maze' must expose corridors via 'edges_by_id'."
        )

    def _extract_corridor_id(self, corridor: Any) -> str:
        """Extract the string identifier of a corridor edge."""
        get_id = getattr(corridor, "get_id", None)
        if callable(get_id):
            c_id = get_id()
        elif hasattr(corridor, "id"):
            c_id = corridor.id
        elif hasattr(corridor, "_id"):
            c_id = corridor._id
        else:
            raise TypeError(
                "Corridor must expose an ID via 'get_id()', 'id', or '_id'."
            )
        if not isinstance(c_id, str) or not c_id.strip():
            raise ValueError("Corridor ID must be a non-empty string.")
        return c_id

    def _extract_corridor_length(self, corridor: Any) -> float:
        """Extract and validate the positive finite length of a corridor."""
        get_length = getattr(corridor, "get_length", None)
        if callable(get_length):
            raw_length = get_length()
        elif hasattr(corridor, "length"):
            raw_length = corridor.length
        elif hasattr(corridor, "_length"):
            raw_length = corridor._length
        else:
            raise TypeError(
                "Corridor must expose its length via 'get_length()', "
                "'length', or '_length'."
            )

        if isinstance(raw_length, bool) or not isinstance(
            raw_length, (int, float)
        ):
            raise TypeError("Corridor length must be a numeric value.")
        length = float(raw_length)
        if not math.isfinite(length) or length <= 0.0:
            raise ValueError("Corridor length must be a finite positive number.")
        return length

    def _extract_corridor_midpoint(
        self, corridor: Any, maze: Any
    ) -> Tuple[float, float]:
        """Retrieve and validate the 2D midpoint (x, y) of a corridor."""
        get_midpoint = getattr(corridor, "get_midpoint", None)
        if not callable(get_midpoint):
            raise TypeError(
                "Corridor must implement 'get_midpoint(maze)' returning (x, y)."
            )
        midpoint = get_midpoint(maze)
        if (
            not isinstance(midpoint, tuple)
            or len(midpoint) != 2
            or isinstance(midpoint[0], bool)
            or isinstance(midpoint[1], bool)
            or not isinstance(midpoint[0], (int, float))
            or not isinstance(midpoint[1], (int, float))
        ):
            raise TypeError(
                "Corridor 'get_midpoint(maze)' must return a 2-tuple of numbers."
            )
        mx, my = float(midpoint[0]), float(midpoint[1])
        if not (math.isfinite(mx) and math.isfinite(my)):
            raise ValueError("Corridor midpoint coordinates must be finite.")
        return (mx, my)

    def _build_tower_from_candidate(self, candidate: ElevatedVertex) -> Any:
        """Instantiate a Tower from Models.tower using a winning candidate.

        Inspects ``Tower.__init__`` dynamically so slight parameter naming
        differences across teammates (e.g., whether ``pos_type`` or
        ``max_capacity`` are accepted) work cleanly. If ``Models.tower`` has
        not been implemented yet, falls back to returning a promoted
        ``ElevatedVertex`` copy with ``pos_type='TOWER'`` without mutating
        the original candidate.
        """
        v_id = candidate.get_id()
        x, y = candidate.get_coords()
        z = candidate.get_height()
        r_v = candidate.surveillance_radius

        try:
            from Models.tower import Tower  # noqa: PLC0415
        except ImportError:
            try:
                from Models.Graphs.tower import Tower  # noqa: PLC0415
            except ImportError:
                return ElevatedVertex(
                    vertex_id=v_id,
                    x=x,
                    y=y,
                    z=z,
                    pos_type="TOWER",
                    surveillance_radius=r_v,
                )

        if Tower.__init__ is object.__init__:
            return ElevatedVertex(
                vertex_id=v_id,
                x=x,
                y=y,
                z=z,
                pos_type="TOWER",
                surveillance_radius=r_v,
            )

        sig = inspect.signature(Tower.__init__)
        params = [
            p
            for name, p in sig.parameters.items()
            if name != "self"
            and p.kind
            not in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            )
        ]
        param_names = {p.name for p in params}
        has_var_kwargs = any(
            p.kind == inspect.Parameter.VAR_KEYWORD
            for p in sig.parameters.values()
        )

        available_values: Dict[str, Any] = {
            "vertex_id": v_id,
            "id": v_id,
            "tower_id": v_id,
            "x": x,
            "y": y,
            "z": z,
            "height": z,
            "pos_type": "TOWER",
            "surveillance_radius": r_v,
            "max_capacity": 3,
        }

        kwargs: Dict[str, Any] = {}
        for p in params:
            if p.name in available_values:
                kwargs[p.name] = available_values[p.name]
            elif p.default is inspect.Parameter.empty:
                raise TypeError(
                    f"Cannot construct Tower: unsupported required parameter "
                    f"'{p.name}'."
                )

        if has_var_kwargs and not param_names:
            return Tower(
                vertex_id=v_id,
                x=x,
                y=y,
                z=z,
                pos_type="TOWER",
                surveillance_radius=r_v,
            )

        return Tower(**kwargs)

    # =========================================================================
    # Methods
    # =========================================================================

    def build_mst(
        self, graph: ElevatedGraph, base_id: str
    ) -> ElevatedGraph:
        """Build the Minimum Spanning Tree T_E from base_id using Prim's algorithm.

        Constructs a NEW ``ElevatedGraph`` containing every vertex in the
        walk-traversable connected component of ``base_id`` and the minimum
        total ``walk_time`` spanning edges, without modifying or removing any
        edges from the original ``graph``.

        Deterministic tie-breaking: When two candidate cut edges have equal
        ``walk_time``, our custom ``PriorityQueue`` resolves ties strictly by
        the lexicographical tuple ``(target_vertex_id, edge_id, source_id)``.

        Args:
            graph: Original elevated network G_E (left unmodified).
            base_id: Identifier of the starting BASE vertex in G_E.

        Returns:
            A new ``ElevatedGraph`` representing the minimum spanning tree T_E
            for the connected component containing ``base_id``.

        Raises:
            TypeError: If graph is not an ElevatedGraph or base_id is not str.
            ValueError: If base_id is empty or not found in graph.

        Time Complexity:
            O((|V_c| + |E_c|) log |V_c|), where |V_c| and |E_c| are the number
            of vertices and walk-traversable edges in the connected component
            of ``base_id`` (using our custom binary Min-Heap ``PriorityQueue``).
        """
        base_vertex = self._validate_graph_and_base(graph, base_id, "graph")

        def _snapshot_vertex(vertex: ElevatedVertex) -> ElevatedVertex:
            cloned = copy.copy(vertex)
            cloned._stationed_soldiers = list(vertex.stationed_soldiers)
            return cloned

        mst = ElevatedGraph()
        mst.add_vertex(_snapshot_vertex(base_vertex))

        visited: Set[str] = {base_id}
        pq = PriorityQueue()

        def _push_cut_edges(from_id: str) -> None:
            for edge in graph.get_incident_edges(from_id):
                if isinstance(edge, ElevatedEdge) and edge.is_traversable(
                    "WALK"
                ):
                    neighbor_id = edge.get_other_vertex(from_id)
                    if neighbor_id not in visited:
                        weight = edge.get_travel_time("WALK")
                        tie_breaker = (neighbor_id, edge.get_id(), from_id)
                        pq.push(weight, tie_breaker, (from_id, neighbor_id, edge))

        _push_cut_edges(base_id)

        while not pq.is_empty():
            _, target_id, edge = pq.pop()
            if target_id in visited:
                continue

            target_vertex = graph.get_vertex(target_id)
            if target_vertex is None or not isinstance(
                target_vertex, ElevatedVertex
            ):
                continue

            visited.add(target_id)
            mst.add_vertex(_snapshot_vertex(target_vertex))
            mst.add_edge(copy.copy(edge))
            _push_cut_edges(target_id)

        return mst

    def compute_tree_distances(
        self, mst: ElevatedGraph, base_id: str
    ) -> Dict[str, float]:
        """Compute accumulated walk_time distances D_T(B, p) along the MST.

        Performs a custom BFS traversal over ``mst`` starting at ``base_id``
        and sums ``walk_time`` along the unique tree path to each reachable
        vertex.

        Args:
            mst: Minimum spanning tree T_E (an ElevatedGraph).
            base_id: Identifier of the root/base vertex B inside ``mst``.

        Returns:
            Dictionary mapping each reachable ``vertex_id`` to its accumulated
            walking time ``D_T(base_id, vertex_id)`` in seconds.

        Raises:
            TypeError: If mst is not an ElevatedGraph or base_id is not str.
            ValueError: If base_id is empty or not found in mst.

        Time Complexity:
            O(|V_T| + |E_T|) = O(|V_T|), since T_E is a tree with |V_T| - 1
            edges.
        """
        self._validate_graph_and_base(mst, base_id, "mst")

        distances: Dict[str, float] = {base_id: 0.0}
        queue: Deque[str] = deque([base_id])

        while queue:
            current_id = queue.popleft()
            current_dist = distances[current_id]

            for edge in mst.get_incident_edges(current_id):
                if isinstance(edge, ElevatedEdge) and edge.is_traversable(
                    "WALK"
                ):
                    neighbor_id = edge.get_other_vertex(current_id)
                    if neighbor_id not in distances:
                        distances[neighbor_id] = (
                            current_dist + edge.get_travel_time("WALK")
                        )
                        queue.append(neighbor_id)

        return distances

    def select_optimal_towers(
        self,
        mst: ElevatedGraph,
        maze: Any,
        k_max: int,
        d0: float,
    ) -> List[Any]:
        """Greedily select up to k_max optimal tower positions from T_E.

        Implements the mandatory defensive planning algorithm:
        1. Only considers vertices in ``mst`` reachable from the base that
           satisfy ``is_tower_candidate()``.
        2. A corridor ``e`` of ``maze`` is watched by candidate ``p`` if the
           2D horizontal Euclidean distance from ``p`` to
           ``e.get_midpoint(maze)`` is ``<= p.surveillance_radius``.
        3. In each iteration, scores each remaining candidate as:
           ``S(p) = C(p) / (1.0 + (D_T(B, p) / d0))``, where ``C(p)`` is the
           total length of still-uncovered corridors watched by ``p``.
        4. Picks the candidate with maximum ``S(p) > 0``; breaks ties by
           smaller ``D_T(B, p)``, then by lexicographically smaller vertex ID.
        5. Marks its watched corridors as covered and repeats until ``k_max``
           towers are selected or no remaining candidate adds new coverage.

        Args:
            mst: Minimum spanning tree T_E containing the BASE vertex.
            maze: MazeGraph G_M exposing corridors via ``edges_by_id``.
            k_max: Strictly positive maximum number of towers to select.
            d0: Strictly positive finite reference time D_0 in seconds.

        Returns:
            List of ``Tower`` instances (from ``Models.tower``, or promoted
            ``ElevatedVertex`` fallback if ``Models.tower`` is not implemented
            yet) in the exact order selected.

        Raises:
            TypeError: If arguments have invalid types.
            ValueError: If mst has no BASE, k_max <= 0, or d0 <= 0 / non-finite.

        Time Complexity:
            O(|C| * |E_M| + k_max * |C| * |E_M|), where |C| is the number of
            tower candidates in T_E and |E_M| is the number of maze corridors.
        """
        if not isinstance(mst, ElevatedGraph):
            raise TypeError("Argument 'mst' must be an instance of ElevatedGraph.")
        if isinstance(k_max, bool) or not isinstance(k_max, int):
            raise TypeError("Argument 'k_max' must be an integer.")
        if k_max <= 0:
            raise ValueError("Argument 'k_max' must be a positive integer (> 0).")
        if isinstance(d0, bool) or not isinstance(d0, (int, float)):
            raise TypeError("Argument 'd0' must be a numeric value (int or float).")
        d0_value = float(d0)
        if not math.isfinite(d0_value) or d0_value <= 0.0:
            raise ValueError("Argument 'd0' must be a strictly positive finite number.")

        base_id = mst.get_base().get_id()
        tree_distances = self.compute_tree_distances(mst, base_id)

        # Filter eligible tower candidates present in the base component of T_E.
        remaining_candidates: Dict[str, ElevatedVertex] = {
            v_id: vertex
            for v_id, vertex in mst.vertices_by_id.items()
            if v_id in tree_distances
            and isinstance(vertex, ElevatedVertex)
            and vertex.is_tower_candidate()
        }

        corridors = self._extract_corridors(maze)
        if not remaining_candidates or not corridors:
            return []

        # Precompute corridor lengths and midpoints once.
        corridor_lengths: Dict[str, float] = {}
        corridor_midpoints: Dict[str, Tuple[float, float]] = {}
        for corridor in corridors:
            c_id = self._extract_corridor_id(corridor)
            corridor_lengths[c_id] = self._extract_corridor_length(corridor)
            corridor_midpoints[c_id] = self._extract_corridor_midpoint(
                corridor, maze
            )

        # Precompute which corridors each candidate watches horizontally.
        watched_by_candidate: Dict[str, Set[str]] = {}
        for cand_id, candidate in remaining_candidates.items():
            cx, cy = candidate.get_coords()
            r_v = candidate.surveillance_radius
            watched: Set[str] = set()
            for c_id, (mx, my) in corridor_midpoints.items():
                if math.hypot(cx - mx, cy - my) <= r_v + self._FLOAT_TOL:
                    watched.add(c_id)
            watched_by_candidate[cand_id] = watched

        uncovered_corridors: Set[str] = set(corridor_lengths.keys())
        selected_towers: List[Any] = []

        while (
            len(selected_towers) < k_max
            and uncovered_corridors
            and remaining_candidates
        ):
            best_id: Optional[str] = None
            best_score: float = 0.0
            best_dist: float = float("inf")

            for cand_id in sorted(remaining_candidates.keys()):
                newly_covered = (
                    watched_by_candidate[cand_id] & uncovered_corridors
                )
                if not newly_covered:
                    continue

                covered_length = sum(
                    corridor_lengths[c_id] for c_id in newly_covered
                )
                if covered_length <= 0.0:
                    continue

                dist_on_tree = tree_distances[cand_id]
                score = covered_length / (1.0 + (dist_on_tree / d0_value))

                if best_id is None:
                    best_id = cand_id
                    best_score = score
                    best_dist = dist_on_tree
                    continue

                scores_tied = math.isclose(
                    score,
                    best_score,
                    rel_tol=self._FLOAT_TOL,
                    abs_tol=self._FLOAT_TOL,
                )
                if not scores_tied and score > best_score:
                    best_id = cand_id
                    best_score = score
                    best_dist = dist_on_tree
                elif scores_tied:
                    dists_tied = math.isclose(
                        dist_on_tree,
                        best_dist,
                        rel_tol=self._FLOAT_TOL,
                        abs_tol=self._FLOAT_TOL,
                    )
                    if (not dists_tied and dist_on_tree < best_dist) or (
                        dists_tied and cand_id < best_id
                    ):
                        best_id = cand_id
                        best_score = score
                        best_dist = dist_on_tree

            if best_id is None:
                break

            winner = remaining_candidates.pop(best_id)
            uncovered_corridors -= watched_by_candidate[best_id]
            selected_towers.append(self._build_tower_from_candidate(winner))

        return selected_towers

    def plan_defense_details(
        self,
        mst: ElevatedGraph,
        maze: Any,
        k_max: int,
        d0: float,
    ) -> Dict[str, Any]:
        """Execute greedy tower selection and return both towers and UI explanation metrics.

        Provides the Presentation layer with exact per-iteration values (C(p),
        D_T(B, p), S(p), newly covered corridors, total watched corridors, and
        overall maze coverage percentage) without embedding any graph algorithm
        in the UI layer.

        Args:
            mst: Minimum spanning tree T_E containing the BASE vertex.
            maze: MazeGraph G_M exposing corridors via ``edges_by_id``.
            k_max: Strictly positive maximum number of towers to select.
            d0: Strictly positive finite reference time D_0 in seconds.

        Returns:
            Dictionary containing ``selected_towers``, ``mst_total_walk_time``,
            ``tree_distances``, ``selections``, ``covered_corridor_ids``,
            ``uncovered_corridor_ids``, ``covered_length``, ``total_maze_length``,
            and ``coverage_ratio``.
        """
        if not isinstance(mst, ElevatedGraph):
            raise TypeError("Argument 'mst' must be an instance of ElevatedGraph.")
        if isinstance(k_max, bool) or not isinstance(k_max, int) or k_max <= 0:
            raise ValueError("Argument 'k_max' must be a positive integer (> 0).")
        if isinstance(d0, bool) or not isinstance(d0, (int, float)):
            raise TypeError("Argument 'd0' must be a numeric value (int or float).")
        d0_value = float(d0)
        if not math.isfinite(d0_value) or d0_value <= 0.0:
            raise ValueError("Argument 'd0' must be a strictly positive finite number.")

        base_id = mst.get_base().get_id()
        tree_distances = self.compute_tree_distances(mst, base_id)
        mst_total_walk_time = sum(
            float(edge.get_travel_time("WALK"))
            for edge in mst.edges_by_id.values()
            if isinstance(edge, ElevatedEdge) and edge.is_traversable("WALK")
        )

        remaining_candidates: Dict[str, ElevatedVertex] = {
            v_id: vertex
            for v_id, vertex in mst.vertices_by_id.items()
            if v_id in tree_distances
            and isinstance(vertex, ElevatedVertex)
            and vertex.is_tower_candidate()
        }

        corridors = self._extract_corridors(maze)
        corridor_lengths: Dict[str, float] = {}
        corridor_midpoints: Dict[str, Tuple[float, float]] = {}
        for corridor in corridors:
            c_id = self._extract_corridor_id(corridor)
            corridor_lengths[c_id] = self._extract_corridor_length(corridor)
            corridor_midpoints[c_id] = self._extract_corridor_midpoint(corridor, maze)

        total_maze_length = sum(corridor_lengths.values())
        watched_by_candidate: Dict[str, Set[str]] = {}
        for cand_id, candidate in remaining_candidates.items():
            cx, cy = candidate.get_coords()
            r_v = candidate.surveillance_radius
            watched: Set[str] = set()
            for c_id, (mx, my) in corridor_midpoints.items():
                if math.hypot(cx - mx, cy - my) <= r_v + self._FLOAT_TOL:
                    watched.add(c_id)
            watched_by_candidate[cand_id] = watched

        uncovered_corridors: Set[str] = set(corridor_lengths.keys())
        selected_towers: List[Any] = []
        selections: List[Dict[str, Any]] = []
        iteration: int = 0

        while (
            len(selected_towers) < k_max
            and uncovered_corridors
            and remaining_candidates
        ):
            best_id: Optional[str] = None
            best_score: float = 0.0
            best_dist: float = float("inf")
            best_new_length: float = 0.0
            best_newly_covered: Set[str] = set()

            for cand_id in sorted(remaining_candidates.keys()):
                newly_covered = watched_by_candidate[cand_id] & uncovered_corridors
                if not newly_covered:
                    continue

                covered_length = sum(corridor_lengths[c_id] for c_id in newly_covered)
                if covered_length <= 0.0:
                    continue

                dist_on_tree = tree_distances[cand_id]
                score = covered_length / (1.0 + (dist_on_tree / d0_value))

                if best_id is None:
                    best_id = cand_id
                    best_score = score
                    best_dist = dist_on_tree
                    best_new_length = covered_length
                    best_newly_covered = set(newly_covered)
                    continue

                scores_tied = math.isclose(
                    score,
                    best_score,
                    rel_tol=self._FLOAT_TOL,
                    abs_tol=self._FLOAT_TOL,
                )
                if not scores_tied and score > best_score:
                    best_id = cand_id
                    best_score = score
                    best_dist = dist_on_tree
                    best_new_length = covered_length
                    best_newly_covered = set(newly_covered)
                elif scores_tied:
                    dists_tied = math.isclose(
                        dist_on_tree,
                        best_dist,
                        rel_tol=self._FLOAT_TOL,
                        abs_tol=self._FLOAT_TOL,
                    )
                    if (not dists_tied and dist_on_tree < best_dist) or (
                        dists_tied and cand_id < best_id
                    ):
                        best_id = cand_id
                        best_score = score
                        best_dist = dist_on_tree
                        best_new_length = covered_length
                        best_newly_covered = set(newly_covered)

            if best_id is None:
                break

            iteration += 1
            winner = remaining_candidates.pop(best_id)
            uncovered_corridors -= watched_by_candidate[best_id]
            promoted_tower = self._build_tower_from_candidate(winner)
            selected_towers.append(promoted_tower)
            selections.append(
                {
                    "iteration": iteration,
                    "tower_id": best_id,
                    "newly_covered_corridors": sorted(best_newly_covered),
                    "all_watched_corridors": sorted(watched_by_candidate[best_id]),
                    "marginal_coverage_length": best_new_length,
                    "tree_distance": best_dist,
                    "score": best_score,
                    "surveillance_radius": winner.surveillance_radius,
                    "height": winner.get_height(),
                }
            )

        covered_ids = sorted(set(corridor_lengths.keys()) - uncovered_corridors)
        uncovered_ids = sorted(uncovered_corridors)
        covered_total_length = sum(corridor_lengths[c_id] for c_id in covered_ids)
        coverage_ratio = (
            covered_total_length / total_maze_length if total_maze_length > 0.0 else 0.0
        )

        return {
            "selected_towers": selected_towers,
            "mst_vertex_count": len(mst.vertices_by_id),
            "mst_edge_count": len(mst.edges_by_id),
            "mst_total_walk_time": mst_total_walk_time,
            "tree_distances": dict(tree_distances),
            "selections": selections,
            "covered_corridor_ids": covered_ids,
            "uncovered_corridor_ids": uncovered_ids,
            "covered_length": covered_total_length,
            "total_maze_length": total_maze_length,
            "coverage_ratio": coverage_ratio,
        }
