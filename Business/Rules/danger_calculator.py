"""Danger calculation service for labyrinth corridors."""

from __future__ import annotations

import math
from typing import Any, List, Tuple


class DangerCalculator:
    """Stateless service that computes damage rates, corridor danger, and dynamic edge weights.

    This class holds no instance attributes because all calculations depend solely
    on the current state of the towers, soldiers, corridors, and scenario parameters.
    """

    def __init__(self) -> None:
        """Initialize the stateless DangerCalculator service."""
        pass

    def compute_point_damage_rate(
        self,
        q: Tuple[float, float],
        towers: List[Any],
        beta: float,
    ) -> float:
        """Compute the estimated damage rate D(q) at a 2D point from active tower soldiers.

        For each tower, calculates the horizontal Euclidean distance from the tower
        coordinates to point q. Every active soldier whose effective range
        R_ef = R_base * (1 + beta * z) reaches q contributes its DPS (d_s * f_s)
        once, including artillery units per project specification.

        Args:
            q: Target 2D coordinates (x, y) on the shared plane.
            towers: List of active Tower instances in the elevated graph.
            beta: Non-negative scenario coefficient scaling range by tower height.

        Returns:
            Total estimated damage per second D(q) at point q.

        Raises:
            ValueError: If q does not contain two finite numbers or beta is invalid.
        """
        if not isinstance(q, (tuple, list)) or len(q) != 2:
            raise ValueError("Point q must be a 2-element sequence of finite coordinates (x, y).")
        qx, qy = q
        if (
            isinstance(qx, bool)
            or isinstance(qy, bool)
            or not isinstance(qx, (int, float))
            or not isinstance(qy, (int, float))
            or not math.isfinite(qx)
            or not math.isfinite(qy)
        ):
            raise ValueError("Point q coordinates must be finite numbers.")
        if isinstance(beta, bool) or not isinstance(beta, (int, float)) or not math.isfinite(beta) or beta < 0.0:
            raise ValueError("beta must be a finite non-negative number.")

        total_damage_rate: float = 0.0

        for tower in towers:
            tx, ty = tower.get_coords()
            distance: float = math.hypot(tx - qx, ty - qy)
            tower_height: float = tower.get_height()

            for soldier in tower.get_active_soldiers():
                effective_range: float = soldier.get_effective_range(beta, tower_height)
                if distance <= effective_range:
                    total_damage_rate += float(soldier.get_dps())

        return total_damage_rate

    def compute_corridor_danger(
        self,
        corridor: Any,
        maze: Any,
        towers: List[Any],
        beta: float,
    ) -> float:
        """Compute the potential danger P(e) across a labyrinth corridor.

        Evaluates the damage rate at three sample points along the corridor:
        the start vertex u, the midpoint, and the end vertex v. The average
        damage rate is then multiplied by the corridor's base traversal time t(e).

        Args:
            corridor: Corridor edge instance from the maze graph.
            maze: MazeGraph instance used to resolve endpoint vertex coordinates.
            towers: List of active Tower instances in the elevated graph.
            beta: Non-negative scenario coefficient scaling range by tower height.

        Returns:
            Estimated potential damage P(e) = ((D(u) + D(mid) + D(v)) / 3) * t(e).

        Raises:
            ValueError: If corridor or maze is None, endpoints cannot be found,
                or the corridor base time is not a finite positive number.
        """
        if corridor is None or maze is None:
            raise ValueError("corridor and maze cannot be None.")

        u_id, v_id = corridor.get_endpoints()
        vertex_u = maze.get_vertex(u_id)
        vertex_v = maze.get_vertex(v_id)
        if vertex_u is None or vertex_v is None:
            raise ValueError(
                f"Corridor endpoints '{u_id}' and '{v_id}' must exist in the maze graph."
            )

        u_coords: Tuple[float, float] = vertex_u.get_coords()
        mid_coords: Tuple[float, float] = corridor.get_midpoint(maze)
        v_coords: Tuple[float, float] = vertex_v.get_coords()

        d_u: float = self.compute_point_damage_rate(u_coords, towers, beta)
        d_mid: float = self.compute_point_damage_rate(mid_coords, towers, beta)
        d_v: float = self.compute_point_damage_rate(v_coords, towers, beta)

        avg_rate: float = (d_u + d_mid + d_v) / 3.0

        base_time: float = corridor.get_base_time()
        if (
            isinstance(base_time, bool)
            or not isinstance(base_time, (int, float))
            or not math.isfinite(base_time)
            or base_time <= 0.0
        ):
            raise ValueError("Corridor base time must be a finite positive number.")

        return avg_rate * float(base_time)

    def compute_corridor_weight(
        self,
        corridor: Any,
        maze: Any,
        towers: List[Any],
        alpha: float,
        beta: float,
    ) -> float:
        """Compute and update the dynamic routing weight w(e) for a labyrinth corridor.

        Computes potential danger P(e), derives the average damage rate safely
        (guarding against division by zero), and delegates weight storage/calculation
        w(e) = t(e) + alpha * P(e) to corridor.recalculate_weight(alpha, avg_rate).

        Args:
            corridor: Corridor edge instance whose weight will be updated.
            maze: MazeGraph instance used to resolve corridor endpoints.
            towers: List of active Tower instances in the elevated graph.
            alpha: Non-negative penalty coefficient converting danger into time.
            beta: Non-negative scenario coefficient scaling range by tower height.

        Returns:
            Updated dynamic weight w(e) of the corridor.

        Raises:
            ValueError: If alpha is not a finite non-negative number, or if
                corridor/maze/beta validation fails.
        """
        if (
            isinstance(alpha, bool)
            or not isinstance(alpha, (int, float))
            or not math.isfinite(alpha)
            or alpha < 0.0
        ):
            raise ValueError("alpha must be a finite non-negative number.")

        p_e: float = self.compute_corridor_danger(corridor, maze, towers, beta)
        base_time: float = float(corridor.get_base_time())
        avg_rate: float = p_e / base_time if base_time > 0.0 else 0.0

        weight: float = corridor.recalculate_weight(float(alpha), avg_rate)
        return float(weight)
