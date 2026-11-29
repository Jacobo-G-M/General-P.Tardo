"""Enemy convoy entity representing General P. Tardo's compact formation."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Final, List, Optional, Set, Tuple

from Models.Combat.enemy_unit import EnemyUnit

if TYPE_CHECKING:
    from Models.Graphs.corridor import Corridor


class Convoy:
    """Represents the enemy convoy moving in compact formation through G_M.

    All alive machines in the convoy share the same position and route. At
    intersections the convoy recalculates its route toward the maze exit using
    dynamic corridor weights and the anti-backtracking rule, and it never
    reverses direction midway through a corridor.
    """

    _TIME_TOLERANCE: Final[float] = 1e-12

    def __init__(
        self,
        units: List[EnemyUnit],
        current_vertex_id: str,
    ) -> None:
        """Initialize a Convoy at its starting maze vertex.

        Args:
            units: List of ``EnemyUnit`` instances composing the convoy (each
                with a unique string identifier).
            current_vertex_id: Non-empty string identifier of the convoy's
                starting vertex in G_M (typically the maze entry vertex).

        Raises:
            TypeError: If ``units`` is not a ``list``, if any element in
                ``units`` is not an ``EnemyUnit``, or if ``current_vertex_id``
                is not a ``str``.
            ValueError: If ``current_vertex_id`` is empty/whitespace or if
                duplicate unit IDs are present in ``units``.

        Time Complexity:
            O(N), where N = len(units).
        """
        if not isinstance(units, list):
            raise TypeError("units must be a list of EnemyUnit instances.")

        seen_ids: Set[str] = set()
        for unit in units:
            if not isinstance(unit, EnemyUnit):
                raise TypeError("All elements in units must be EnemyUnit instances.")
            if unit.id in seen_ids:
                raise ValueError(f"Duplicate EnemyUnit id '{unit.id}' in convoy.")
            seen_ids.add(unit.id)

        if not isinstance(current_vertex_id, str):
            raise TypeError("current_vertex_id must be a string.")
        if not current_vertex_id.strip():
            raise ValueError("current_vertex_id must be a non-empty string.")

        self._units: List[EnemyUnit] = list(units)
        self._current_vertex_id: str = current_vertex_id
        self._previous_vertex_id: Optional[str] = None
        self._target_vertex_id: Optional[str] = None
        self._current_corridor: Optional[Corridor] = None
        self._progress_time: float = 0.0
        self._planned_path: List[str] = []

    @property
    def units(self) -> List[EnemyUnit]:
        """Return a shallow copy of all enemy units belonging to the convoy.

        Time Complexity:
            O(N), where N = len(_units).
        """
        return list(self._units)

    @property
    def current_vertex_id(self) -> str:
        """Return the ID of the vertex currently occupied or last departed.

        Time Complexity:
            O(1).
        """
        return self._current_vertex_id

    @property
    def previous_vertex_id(self) -> Optional[str]:
        """Return the ID of the immediately preceding vertex visited, or ``None``.

        Time Complexity:
            O(1).
        """
        return self._previous_vertex_id

    @property
    def target_vertex_id(self) -> Optional[str]:
        """Return the destination vertex ID of the current corridor traversal.

        Time Complexity:
            O(1).
        """
        return self._target_vertex_id

    @property
    def current_corridor(self) -> Optional[Corridor]:
        """Return the corridor currently being traversed, or ``None`` at a vertex.

        Time Complexity:
            O(1).
        """
        return self._current_corridor

    @property
    def progress_time(self) -> float:
        """Return elapsed traversal time (seconds) along the current corridor.

        Time Complexity:
            O(1).
        """
        return self._progress_time

    @property
    def planned_path(self) -> List[str]:
        """Return a shallow copy of the convoy's currently planned vertex path.

        Time Complexity:
            O(P), where P = len(_planned_path).
        """
        return list(self._planned_path)

    def get_alive_units(self) -> List[EnemyUnit]:
        """Return all enemy units in the convoy that are still alive.

        Returns:
            New list containing every ``EnemyUnit`` in ``_units`` whose
            ``is_alive()`` returns ``True``.

        Time Complexity:
            O(N), where N = len(_units).

        Space Complexity:
            O(K), where K <= N is the number of alive units.
        """
        return [unit for unit in self._units if unit.is_alive()]

    def is_defeated(self) -> bool:
        """Return whether every enemy unit in the convoy has been destroyed.

        Returns:
            ``True`` if no alive units remain (``len(self.get_alive_units()) == 0``),
            ``False`` otherwise.

        Time Complexity:
            O(N), where N = len(_units).
        """
        return len(self.get_alive_units()) == 0

    def has_reached_exit(self, exit_id: str) -> bool:
        """Return whether the convoy has reached the maze exit with survivors.

        Returns ``True`` if and only if at least one unit is alive
        (``not self.is_defeated()``), the convoy is not midway through a
        corridor (``self._current_corridor is None``), and
        ``self._current_vertex_id == exit_id``.

        Args:
            exit_id: Non-empty string identifier of the maze exit vertex.

        Returns:
            ``True`` if the convoy successfully reached ``exit_id`` alive,
            ``False`` otherwise.

        Raises:
            TypeError: If ``exit_id`` is not a ``str``.
            ValueError: If ``exit_id`` is empty or whitespace.

        Time Complexity:
            O(1) when mid-corridor or not at ``exit_id``; O(N) worst case when
            checking alive units at the exit, where N = len(_units).
        """
        if not isinstance(exit_id, str):
            raise TypeError("exit_id must be a string.")
        if not exit_id.strip():
            raise ValueError("exit_id must be a non-empty string.")

        return (
            self._current_corridor is None
            and self._current_vertex_id == exit_id
            and not self.is_defeated()
        )

    def get_current_position(self, maze: Any) -> Tuple[float, float]:
        """Compute the convoy's current 2D spatial position in the maze.

        If the convoy is stationed at a vertex (``_current_corridor is None`` or
        ``_target_vertex_id is None``), returns the ``(x, y)`` coordinates of
        ``maze.get_vertex(_current_vertex_id)``. Otherwise, linearly
        interpolates between ``_current_vertex_id`` and ``_target_vertex_id``
        using ``ratio = min(1.0, _progress_time / _current_corridor.get_base_time())``.

        Args:
            maze: Maze graph object providing a callable
                ``get_vertex(vertex_id)`` method returning a ``Vertex`` with
                ``get_coords()``.

        Returns:
            A ``(x, y)`` tuple of floats representing the convoy's position.

        Raises:
            TypeError: If ``maze`` does not provide a callable ``get_vertex``
                method.
            KeyError: If ``_current_vertex_id`` or ``_target_vertex_id`` is not
                found in ``maze``.
            ValueError: If the active corridor reports a non-positive base
                traversal time.

        Time Complexity:
            O(1) average time.
        """
        get_vertex = getattr(maze, "get_vertex", None)
        if not callable(get_vertex):
            raise TypeError(
                "maze must provide a callable get_vertex(vertex_id) method."
            )

        start_vertex = get_vertex(self._current_vertex_id)
        if start_vertex is None:
            raise KeyError(
                f"Current vertex '{self._current_vertex_id}' not found in maze."
            )

        x1, y1 = start_vertex.get_coords()
        if self._current_corridor is None or self._target_vertex_id is None:
            return (float(x1), float(y1))

        target_vertex = get_vertex(self._target_vertex_id)
        if target_vertex is None:
            raise KeyError(
                f"Target vertex '{self._target_vertex_id}' not found in maze."
            )

        base_time = self._current_corridor.get_base_time()
        if base_time <= 0.0:
            raise ValueError("Corridor base time must be strictly greater than 0.")

        ratio = min(1.0, max(0.0, self._progress_time / base_time))
        x2, y2 = target_vertex.get_coords()
        x = float(x1) + (float(x2) - float(x1)) * ratio
        y = float(y1) + (float(y2) - float(y1)) * ratio
        return (x, y)

    def choose_next_corridor(self, maze: Any, pf: Any) -> Optional[Any]:
        """Recalculate the optimal route to the exit and enter the next corridor.

        Uses ``pf.dijkstra_maze`` with ``_previous_vertex_id`` to apply the
        anti-backtracking rule at the current vertex, stores the resulting
        ``_planned_path``, and initializes traversal along the corridor from
        ``_current_vertex_id`` to ``path[1]``.

        Args:
            maze: Maze graph object providing callable ``get_exit()`` and
                ``get_edge(u_id, v_id)`` methods.
            pf: PathFinder service providing a callable ``dijkstra_maze``
                method.

        Returns:
            The selected ``Corridor`` to traverse next, or ``None`` if the
            convoy is already at the exit or no valid path to the exit exists.

        Raises:
            TypeError: If ``maze`` lacks callable ``get_exit``/``get_edge`` or
                ``pf`` lacks callable ``dijkstra_maze``.
            KeyError: If the planned transition edge does not exist in ``maze``.

        Time Complexity:
            O((|V| + |E|) log |V|), dominated by ``pf.dijkstra_maze``.
        """
        for method_name in ("get_exit", "get_edge"):
            if not callable(getattr(maze, method_name, None)):
                raise TypeError(
                    f"maze must provide a callable {method_name} method."
                )

        if not callable(getattr(pf, "dijkstra_maze", None)):
            raise TypeError("pf must provide a callable dijkstra_maze method.")

        exit_id = maze.get_exit().get_id()
        if self._current_vertex_id == exit_id:
            return None

        path, cost = pf.dijkstra_maze(
            maze,
            self._current_vertex_id,
            exit_id,
            self._previous_vertex_id,
        )
        self._planned_path = list(path)
        if len(self._planned_path) < 2 or not math.isfinite(cost):
            self._target_vertex_id = None
            self._current_corridor = None
            self._progress_time = 0.0
            return None

        next_vertex_id = self._planned_path[1]
        corridor = maze.get_edge(self._current_vertex_id, next_vertex_id)
        if corridor is None:
            raise KeyError(
                f"Corridor between '{self._current_vertex_id}' and "
                f"'{next_vertex_id}' not found in maze."
            )

        self._target_vertex_id = next_vertex_id
        self._current_corridor = corridor
        self._progress_time = 0.0
        return corridor

    def advance(self, dt: float, maze: Any, pf: Any) -> None:
        """Advance the convoy along the maze by ``dt`` seconds.

        Enforces the reactive navigation rules:
            - Does nothing if the convoy is defeated, ``dt <= 0``, or it has
              already reached the maze exit.
            - Never reverses or changes direction while midway through a
              corridor.
            - Recalculates the next corridor via ``choose_next_corridor`` only
              at vertices/intersections when ``_current_corridor is None``.
            - Stops immediately upon reaching the exit vertex.

        Args:
            dt: Finite elapsed simulation time in seconds (non-positive values
                are ignored).
            maze: Maze graph object providing callable ``get_exit()`` and
                ``get_edge(u_id, v_id)`` methods.
            pf: PathFinder service providing a callable ``dijkstra_maze``
                method.

        Raises:
            TypeError: If ``dt`` is not a real number (booleans rejected), if
                ``maze`` lacks callable ``get_exit``/``get_edge``, or if ``pf``
                lacks callable ``dijkstra_maze``.
            ValueError: If ``dt`` is not finite, if an active corridor has
                non-positive base traversal time, or if an active corridor is
                missing ``_target_vertex_id``.

        Time Complexity:
            O(1) if the convoy remains on its current corridor during ``dt``;
            O(K * (|V| + |E|) log |V|) if the convoy enters or crosses K
            intersections during ``dt``.
        """
        if isinstance(dt, bool) or not isinstance(dt, (int, float)):
            raise TypeError("dt must be a real number.")
        if not math.isfinite(dt):
            raise ValueError("dt must be a finite real number.")

        for method_name in ("get_exit", "get_edge"):
            if not callable(getattr(maze, method_name, None)):
                raise TypeError(
                    f"maze must provide a callable {method_name} method."
                )

        if not callable(getattr(pf, "dijkstra_maze", None)):
            raise TypeError("pf must provide a callable dijkstra_maze method.")

        if dt <= 0.0 or self.is_defeated():
            return

        exit_id = maze.get_exit().get_id()
        if self.has_reached_exit(exit_id):
            return

        remaining_dt = float(dt)
        while remaining_dt > self._TIME_TOLERANCE:
            if self._current_corridor is None:
                chosen = self.choose_next_corridor(maze, pf)
                if chosen is None or self._current_corridor is None:
                    break

            if self._target_vertex_id is None:
                raise ValueError(
                    "Convoy has an active corridor without a target_vertex_id."
                )

            base_time = self._current_corridor.get_base_time()
            if base_time <= 0.0 or not math.isfinite(base_time):
                raise ValueError(
                    "Corridor base time must be a finite number strictly greater than 0."
                )

            time_left = max(0.0, base_time - self._progress_time)

            # Never change direction mid-corridor if time is insufficient to reach target.
            if remaining_dt + self._TIME_TOLERANCE < time_left:
                self._progress_time += remaining_dt
                break

            remaining_dt = max(0.0, remaining_dt - time_left)
            self._previous_vertex_id = self._current_vertex_id
            self._current_vertex_id = self._target_vertex_id
            self._target_vertex_id = None
            self._current_corridor = None
            self._progress_time = 0.0

            if self._current_vertex_id == exit_id:
                break
