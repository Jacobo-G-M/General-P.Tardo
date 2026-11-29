"""Shortest-path algorithms for the elevated (G_E) and maze (G_M) graphs."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Set, Tuple

from Business.Structures.priority_queue import PriorityQueue


class PathFinder:
    """Provides custom Dijkstra shortest-path algorithms over G_E and G_M.

    All priority-queue operations rely strictly on the project's own
    ``PriorityQueue`` implementation (no external graph libraries or ``heapq``).
    """

    def dijkstra_elevated(
        self,
        graph: Any,
        src_id: str,
        dst_id: str,
        mode: str,
    ) -> Tuple[List[str], float]:
        """Find the minimum-travel-time path between two vertices in G_E.

        Uses Dijkstra's algorithm backed by ``PriorityQueue`` with deterministic
        lexicographical vertex-ID tie-breaking. Only edges for which
        ``edge.is_traversable(mode)`` returns ``True`` are traversed, weighted
        by ``edge.get_travel_time(mode)``.

        Args:
            graph: Elevated graph object providing callable ``get_vertex``,
                ``get_neighbors``, and ``get_edge`` methods.
            src_id: String identifier of the source vertex.
            dst_id: String identifier of the destination vertex.
            mode: Non-empty transport mode identifier passed to
                ``edge.is_traversable(mode)`` and ``edge.get_travel_time(mode)``.

        Returns:
            A ``(path, total_time)`` tuple where ``path`` is the ordered list of
            vertex IDs from ``src_id`` to ``dst_id`` and ``total_time`` is the
            minimum cumulative travel time. Returns ``([], float('inf'))`` if
            either vertex does not exist in ``graph`` or no valid path exists.

        Raises:
            TypeError: If ``graph`` does not provide the required callable graph
                methods, or if ``src_id``, ``dst_id``, or ``mode`` is not a ``str``.
            ValueError: If ``mode`` is empty/whitespace, or if a traversable
                edge reports a non-finite or negative travel time.

        Time Complexity:
            O((|V| + |E|) log |V|), where |V| is the number of reachable
            vertices and |E| is the number of inspected incident edges, using
            a binary-heap ``PriorityQueue`` with lazy deletion.

        Space Complexity:
            O(|V| + |E|) in the worst case for distance/predecessor maps,
            visited set, and queued heap entries.
        """
        for method_name in ("get_vertex", "get_neighbors", "get_edge"):
            if not callable(getattr(graph, method_name, None)):
                raise TypeError(
                    f"graph must provide a callable {method_name} method."
                )

        if not isinstance(src_id, str):
            raise TypeError("src_id must be a string.")
        if not isinstance(dst_id, str):
            raise TypeError("dst_id must be a string.")
        if not isinstance(mode, str):
            raise TypeError("mode must be a string.")
        if not mode.strip():
            raise ValueError("mode must be a non-empty string.")

        if not self._vertex_exists(graph, src_id) or not self._vertex_exists(
            graph, dst_id
        ):
            return ([], float("inf"))

        if src_id == dst_id:
            return ([src_id], 0.0)

        distances: Dict[str, float] = {src_id: 0.0}
        previous: Dict[str, str] = {}
        visited: Set[str] = set()

        pq = PriorityQueue()
        pq.push(0.0, src_id, src_id)

        while not pq.is_empty():
            current_id = pq.pop()
            if current_id in visited:
                continue

            visited.add(current_id)
            current_dist = distances[current_id]

            if current_id == dst_id:
                break

            for neighbor in graph.get_neighbors(current_id):
                neighbor_id = neighbor.get_id()
                if neighbor_id in visited:
                    continue

                edge = graph.get_edge(current_id, neighbor_id)
                if edge is None or not edge.is_traversable(mode):
                    continue

                travel_time = edge.get_travel_time(mode)
                if isinstance(travel_time, bool) or not isinstance(
                    travel_time, (int, float)
                ):
                    raise TypeError("Edge travel time must be a real number.")
                if not math.isfinite(travel_time) or travel_time < 0.0:
                    raise ValueError(
                        "Edge travel time must be a non-negative finite number."
                    )

                candidate_dist = current_dist + float(travel_time)
                best_dist = distances.get(neighbor_id, math.inf)

                if candidate_dist < best_dist:
                    distances[neighbor_id] = candidate_dist
                    previous[neighbor_id] = current_id
                    pq.push(candidate_dist, neighbor_id, neighbor_id)
                elif (
                    candidate_dist == best_dist
                    and neighbor_id in previous
                    and current_id < previous[neighbor_id]
                ):
                    previous[neighbor_id] = current_id

        if dst_id not in distances or not math.isfinite(distances[dst_id]):
            return ([], float("inf"))

        path = self._reconstruct_path(src_id, dst_id, previous)
        if not path:
            return ([], float("inf"))

        return (path, distances[dst_id])

    def dijkstra_maze(
        self,
        maze: Any,
        src_id: str,
        dst_id: str,
        prev_vertex_id: Optional[str] = None,
    ) -> Tuple[List[str], float]:
        """Find the minimum dynamic-weight path in G_M with anti-backtracking.

        Computes the shortest path from ``src_id`` to ``dst_id`` weighted by
        each corridor's ``current_weight`` using ``PriorityQueue`` with
        deterministic lexicographical vertex-ID tie-breaking.

        Anti-backtracking rule:
            If ``prev_vertex_id`` is not ``None`` and the optimal route begins
            by stepping directly back to ``prev_vertex_id``
            (``path[1] == prev_vertex_id``), a second Dijkstra search is
            executed forbidding only the initial transition
            ``(src_id -> prev_vertex_id)`` (later steps may still visit
            ``prev_vertex_id`` if needed). If an alternative finite-cost route
            exists, it is returned; otherwise, the original route allowing
            backtracking is returned.

        Args:
            maze: Maze graph object providing callable ``get_vertex``,
                ``get_neighbors``, and ``get_edge`` methods.
            src_id: String identifier of the current/source maze vertex.
            dst_id: String identifier of the target/destination maze vertex.
            prev_vertex_id: Optional identifier of the immediately preceding
                vertex visited by the convoy, used to enforce anti-backtracking.

        Returns:
            A ``(path, total_weight)`` tuple containing the ordered vertex IDs
            from ``src_id`` to ``dst_id`` and the cumulative corridor weight,
            or ``([], float('inf'))`` if either vertex does not exist or no
            path exists.

        Raises:
            TypeError: If ``maze`` lacks the required callable graph methods,
                if ``src_id`` or ``dst_id`` is not a ``str``, if
                ``prev_vertex_id`` is neither ``None`` nor a ``str``, or if a
                corridor's ``current_weight`` is not a real number.
            ValueError: If any inspected corridor reports a negative or
                non-finite ``current_weight``.

        Time Complexity:
            O((|V| + |E|) log |V|), executing at most two Dijkstra passes
            (the unrestricted pass plus at most one anti-backtracking pass)
            backed by a binary-heap ``PriorityQueue`` with lazy deletion.

        Space Complexity:
            O(|V| + |E|) in the worst case for distance/predecessor maps,
            visited set, and queued heap entries.
        """
        for method_name in ("get_vertex", "get_neighbors", "get_edge"):
            if not callable(getattr(maze, method_name, None)):
                raise TypeError(
                    f"maze must provide a callable {method_name} method."
                )

        if not isinstance(src_id, str):
            raise TypeError("src_id must be a string.")
        if not isinstance(dst_id, str):
            raise TypeError("dst_id must be a string.")
        if prev_vertex_id is not None and not isinstance(prev_vertex_id, str):
            raise TypeError("prev_vertex_id must be a string or None.")

        if not self._vertex_exists(maze, src_id) or not self._vertex_exists(
            maze, dst_id
        ):
            return ([], float("inf"))

        if src_id == dst_id:
            return ([src_id], 0.0)

        optimal_path, optimal_cost = self._run_dijkstra_maze(
            maze, src_id, dst_id, forbidden_first_neighbor=None
        )
        if not optimal_path or not math.isfinite(optimal_cost):
            return ([], float("inf"))

        if (
            prev_vertex_id is not None
            and len(optimal_path) >= 2
            and optimal_path[1] == prev_vertex_id
        ):
            alt_path, alt_cost = self._run_dijkstra_maze(
                maze, src_id, dst_id, forbidden_first_neighbor=prev_vertex_id
            )
            if alt_path and math.isfinite(alt_cost):
                return (alt_path, alt_cost)

        return (optimal_path, optimal_cost)

    def _run_dijkstra_maze(
        self,
        maze: Any,
        src_id: str,
        dst_id: str,
        forbidden_first_neighbor: Optional[str],
    ) -> Tuple[List[str], float]:
        """Run a single Dijkstra pass on G_M optionally forbidding one first step.

        Args:
            maze: Validated maze graph object.
            src_id: Existing source vertex identifier.
            dst_id: Existing destination vertex identifier.
            forbidden_first_neighbor: Optional vertex ID forbidden solely as
                the immediate first transition out of ``src_id``.

        Returns:
            A ``(path, total_weight)`` tuple, or ``([], float('inf'))`` if no
            valid path exists under the constraint.

        Raises:
            TypeError: If a corridor's ``current_weight`` is not a real number.
            ValueError: If a corridor's ``current_weight`` is negative or not
                finite.

        Time Complexity:
            O((|V| + |E|) log |V|).
        """
        distances: Dict[str, float] = {src_id: 0.0}
        previous: Dict[str, str] = {}
        visited: Set[str] = set()

        pq = PriorityQueue()
        pq.push(0.0, src_id, src_id)

        while not pq.is_empty():
            current_id = pq.pop()
            if current_id in visited:
                continue

            visited.add(current_id)
            current_dist = distances[current_id]

            if current_id == dst_id:
                break

            for neighbor in maze.get_neighbors(current_id):
                neighbor_id = neighbor.get_id()
                if neighbor_id in visited:
                    continue

                # Prohibit only the direct first move (src_id -> forbidden_first_neighbor).
                if (
                    forbidden_first_neighbor is not None
                    and current_id == src_id
                    and neighbor_id == forbidden_first_neighbor
                ):
                    continue

                corridor = maze.get_edge(current_id, neighbor_id)
                if corridor is None:
                    continue

                weight = corridor.current_weight
                if isinstance(weight, bool) or not isinstance(weight, (int, float)):
                    raise TypeError("Corridor current_weight must be a real number.")
                if not math.isfinite(weight) or weight < 0.0:
                    raise ValueError(
                        "Corridor current_weight must be a non-negative finite number."
                    )

                candidate_dist = current_dist + float(weight)
                best_dist = distances.get(neighbor_id, math.inf)

                if candidate_dist < best_dist:
                    distances[neighbor_id] = candidate_dist
                    previous[neighbor_id] = current_id
                    pq.push(candidate_dist, neighbor_id, neighbor_id)
                elif (
                    candidate_dist == best_dist
                    and neighbor_id in previous
                    and current_id < previous[neighbor_id]
                ):
                    previous[neighbor_id] = current_id

        if dst_id not in distances or not math.isfinite(distances[dst_id]):
            return ([], float("inf"))

        path = self._reconstruct_path(src_id, dst_id, previous)
        if not path:
            return ([], float("inf"))

        return (path, distances[dst_id])

    @staticmethod
    def _reconstruct_path(
        src_id: str,
        dst_id: str,
        previous: Dict[str, str],
    ) -> List[str]:
        """Reconstruct a vertex-ID path from ``src_id`` to ``dst_id``.

        Args:
            src_id: Start vertex identifier.
            dst_id: End vertex identifier.
            previous: Mapping from each reached vertex to its predecessor ID.

        Returns:
            Ordered list of vertex IDs starting at ``src_id`` and ending at
            ``dst_id``, or an empty list if ``src_id`` cannot be reached back.

        Time Complexity:
            O(|V|) in the worst case.
        """
        path: List[str] = []
        cursor: Optional[str] = dst_id
        while cursor is not None:
            path.append(cursor)
            if cursor == src_id:
                break
            cursor = previous.get(cursor)
        path.reverse()

        if not path or path[0] != src_id:
            return []
        return path

    @staticmethod
    def _vertex_exists(graph: Any, vertex_id: str) -> bool:
        """Check safely whether a vertex identifier exists in the graph.

        Args:
            graph: Graph object exposing ``get_vertex(vertex_id)``.
            vertex_id: Vertex identifier to look up.

        Returns:
            ``True`` if ``get_vertex(vertex_id)`` returns a non-``None`` vertex,
            ``False`` if it returns ``None`` or raises ``KeyError``.

        Time Complexity:
            O(1) average time.
        """
        try:
            return graph.get_vertex(vertex_id) is not None
        except KeyError:
            return False
