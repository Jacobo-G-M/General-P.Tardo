"""Undirected maze graph (G_M) structure for the enemy convoy."""

from __future__ import annotations

import math
from typing import Any, List, Optional

from Business.Structures.graph import Graph
from Models.Graphs.maze_vertex import MazeVertex


class MazeGraph(Graph):
    """Represents the undirected maze graph (G_M) traversed by the enemy convoy.

    Extends ``Graph`` by tracking a single optional entry vertex (``_entry_id``)
    and a single optional exit vertex (``_exit_id``), enforcing that at most one
    entry and one exit exist and that they refer to distinct vertices.
    """

    def __init__(self) -> None:
        """Initialize an empty MazeGraph without entry or exit vertices.

        Time Complexity:
            O(1).
        """
        super().__init__()
        self._entry_id: Optional[str] = None
        self._exit_id: Optional[str] = None

    @property
    def entry_id(self) -> Optional[str]:
        """Return the identifier of the registered entry vertex, if any.

        Returns:
            The entry vertex ID, or ``None`` if no entry vertex has been added.

        Time Complexity:
            O(1).
        """
        return self._entry_id

    @property
    def exit_id(self) -> Optional[str]:
        """Return the identifier of the registered exit vertex, if any.

        Returns:
            The exit vertex ID, or ``None`` if no exit vertex has been added.

        Time Complexity:
            O(1).
        """
        return self._exit_id

    def add_vertex(self, vertex: MazeVertex) -> None:
        """Add a MazeVertex to the maze and register entry/exit identifiers.

        Enforces that the vertex is a ``MazeVertex`` instance, that at most one
        ``'ENTRY'`` vertex and one ``'EXIT'`` vertex exist in the graph, and
        that entry and exit vertices have distinct identifiers.

        Args:
            vertex: The ``MazeVertex`` instance to add to the graph.

        Raises:
            TypeError: If ``vertex`` is not an instance of ``MazeVertex``.
            ValueError: If adding ``vertex`` would create a duplicate entry or
                exit vertex, or if the entry and exit identifiers would match.

        Time Complexity:
            O(1) average time.
        """
        if not isinstance(vertex, MazeVertex):
            raise TypeError("MazeGraph only accepts MazeVertex instances.")

        vertex_id = vertex.get_id()
        is_entry = vertex.is_entry()
        is_exit = vertex.is_exit()

        if is_entry and is_exit:
            raise ValueError(
                f"Vertex '{vertex_id}' cannot be both an ENTRY and an EXIT vertex."
            )

        if is_entry:
            if self._entry_id is not None:
                raise ValueError(
                    f"MazeGraph already has an entry vertex ('{self._entry_id}')."
                )
            if self._exit_id is not None and vertex_id == self._exit_id:
                raise ValueError(
                    f"Entry vertex '{vertex_id}' must be distinct from the exit vertex."
                )

        if is_exit:
            if self._exit_id is not None:
                raise ValueError(
                    f"MazeGraph already has an exit vertex ('{self._exit_id}')."
                )
            if self._entry_id is not None and vertex_id == self._entry_id:
                raise ValueError(
                    f"Exit vertex '{vertex_id}' must be distinct from the entry vertex."
                )

        super().add_vertex(vertex)

        if is_entry:
            self._entry_id = vertex_id
        elif is_exit:
            self._exit_id = vertex_id

    def get_entry(self) -> MazeVertex:
        """Return the registered entry vertex of the maze.

        Returns:
            The ``MazeVertex`` configured as the maze entry point.

        Raises:
            ValueError: If no entry vertex has been registered in the maze or
                if the registered entry vertex cannot be retrieved.
            TypeError: If the stored entry vertex is not a ``MazeVertex``.

        Time Complexity:
            O(1) average time.
        """
        if self._entry_id is None:
            raise ValueError("MazeGraph does not have an entry vertex configured.")

        vertex = self.get_vertex(self._entry_id)
        if vertex is None:
            raise ValueError(
                f"Entry vertex '{self._entry_id}' was not found in MazeGraph."
            )
        if not isinstance(vertex, MazeVertex):
            raise TypeError(
                f"Entry vertex '{self._entry_id}' is not a MazeVertex instance."
            )
        return vertex

    def get_exit(self) -> MazeVertex:
        """Return the registered exit vertex of the maze.

        Returns:
            The ``MazeVertex`` configured as the maze exit point.

        Raises:
            ValueError: If no exit vertex has been registered in the maze or
                if the registered exit vertex cannot be retrieved.
            TypeError: If the stored exit vertex is not a ``MazeVertex``.

        Time Complexity:
            O(1) average time.
        """
        if self._exit_id is None:
            raise ValueError("MazeGraph does not have an exit vertex configured.")

        vertex = self.get_vertex(self._exit_id)
        if vertex is None:
            raise ValueError(
                f"Exit vertex '{self._exit_id}' was not found in MazeGraph."
            )
        if not isinstance(vertex, MazeVertex):
            raise TypeError(
                f"Exit vertex '{self._exit_id}' is not a MazeVertex instance."
            )
        return vertex

    def validate_initial_connectivity(self, path_finder: Any) -> bool:
        """Validate that entry and exit exist, are distinct, and are connected.

        Verifies that both ``_entry_id`` and ``_exit_id`` are registered and
        present in the graph, that they refer to distinct vertices, and that
        ``path_finder.dijkstra_maze(self, self._entry_id, self._exit_id, None)``
        finds a valid path (non-empty route with a finite non-negative cost).

        Args:
            path_finder: Path-finding service providing a callable
                ``dijkstra_maze(maze, start_id, goal_id, forbidden_first_step)``
                method returning a ``(path, cost)`` tuple.

        Returns:
            ``True`` if a valid path exists between the entry and exit vertices,
            ``False`` otherwise.

        Raises:
            TypeError: If ``path_finder`` does not provide a callable
                ``dijkstra_maze`` method.

        Time Complexity:
            O((|V| + |E|) log |V|), dominated by Dijkstra's algorithm in
            ``path_finder.dijkstra_maze``.
        """
        dijkstra_maze = getattr(path_finder, "dijkstra_maze", None)
        if not callable(dijkstra_maze):
            raise TypeError(
                "path_finder must provide a callable dijkstra_maze method."
            )

        if self._entry_id is None or self._exit_id is None:
            return False
        if self._entry_id == self._exit_id:
            return False

        try:
            entry_vertex = self.get_vertex(self._entry_id)
            exit_vertex = self.get_vertex(self._exit_id)
        except KeyError:
            return False

        if entry_vertex is None or exit_vertex is None:
            return False

        result = dijkstra_maze(self, self._entry_id, self._exit_id, None)
        if result is None or not isinstance(result, tuple) or len(result) != 2:
            return False

        path, total_cost = result
        if not path:
            return False
        if isinstance(total_cost, bool) or not isinstance(total_cost, (int, float)):
            return False
        return math.isfinite(total_cost) and total_cost >= 0.0

    def update_all_corridor_weights(
        self,
        towers: List[Any],
        calc: Any,
        alpha: float,
        beta: float,
    ) -> None:
        """Recalculate the dynamic weights of all corridors in the maze graph.

        Iterates through every corridor stored in ``_edges_by_id`` and delegates
        its weight update to ``calc.compute_corridor_weight(corridor, self,
        towers, alpha, beta)``.

        Args:
            towers: List of tower objects used to evaluate fire coverage over
                each corridor.
            calc: Danger calculator providing a callable
                ``compute_corridor_weight(corridor, maze, towers, alpha, beta)``
                method.
            alpha: Non-negative finite danger weighting factor.
            beta: Non-negative finite elevation range bonus factor.

        Raises:
            TypeError: If ``towers`` is not a ``list``, if ``calc`` does not
                provide a callable ``compute_corridor_weight`` method, or if
                ``alpha`` or ``beta`` is not a real number.
            ValueError: If ``alpha`` or ``beta`` is not finite or is strictly
                less than zero.

        Time Complexity:
            O(|E| * T_calc), where |E| is the number of corridors in
            ``_edges_by_id`` and T_calc is the cost of
            ``calc.compute_corridor_weight`` per corridor.
        """
        if not isinstance(towers, list):
            raise TypeError("towers must be a list.")

        compute_weight = getattr(calc, "compute_corridor_weight", None)
        if not callable(compute_weight):
            raise TypeError(
                "calc must provide a callable compute_corridor_weight method."
            )

        if isinstance(alpha, bool) or not isinstance(alpha, (int, float)):
            raise TypeError("alpha must be a real number.")
        if not math.isfinite(alpha) or alpha < 0.0:
            raise ValueError("alpha must be a finite number greater than or equal to 0.")

        if isinstance(beta, bool) or not isinstance(beta, (int, float)):
            raise TypeError("beta must be a real number.")
        if not math.isfinite(beta) or beta < 0.0:
            raise ValueError("beta must be a finite number greater than or equal to 0.")

        alpha_value = float(alpha)
        beta_value = float(beta)
        for corridor in self._edges_by_id.values():
            compute_weight(corridor, self, towers, alpha_value, beta_value)
