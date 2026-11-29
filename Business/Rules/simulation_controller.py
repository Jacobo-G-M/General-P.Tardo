"""Main domain facade orchestrating the strategic corridor defense simulation."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from Business.Rules.budget_manager import BudgetManager
from Business.Rules.danger_calculator import DangerCalculator
from Business.Structures.event_queue import EventQueue
from Models.ground_transport import GroundTransport
from Models.helicopter_transport import HelicopterTransport
from Models.scenario_config import ScenarioConfig
from Models.transport_operation import TransportOperation


class SimulationController:
    """Pure-domain simulation facade independent of any graphical interface (no Pygame).

    Coordinates both graphs (elevated and maze), defense planning, soldier purchases,
    ground and air transports, combat resolution, timed events, and termination rules.
    """

    VALID_STATES: Tuple[str, ...] = (
        "PLANNING",
        "RUNNING",
        "VICTORY_ELIMINATION",
        "DEFEAT",
        "VICTORY_RESISTANCE",
    )

    def __init__(
        self,
        elevated_graph: Any,
        maze_graph: Any,
        convoy: Any,
        budget: BudgetManager,
        event_queue: EventQueue,
        config: ScenarioConfig,
        mst_planner: Optional[Any] = None,
        path_finder: Optional[Any] = None,
        danger_calculator: Optional[DangerCalculator] = None,
    ) -> None:
        """Initialize the simulation controller with all domain subsystems.

        Args:
            elevated_graph: ElevatedGraph instance (G_E) for human forces.
            maze_graph: MazeGraph instance (G_M) for the enemy convoy.
            convoy: Enemy Convoy instance.
            budget: BudgetManager handling funds and rewards.
            event_queue: EventQueue backed by the custom PriorityQueue.
            config: ScenarioConfig holding validated scenario parameters.
            mst_planner: Optional MSTPlanner instance for defense tower planning.
            path_finder: Optional PathFinder instance for shortest-path queries.
            danger_calculator: Optional DangerCalculator service (created if omitted).
        """
        self.logical_clock = 0.0
        self.state = "PLANNING"
        self.elevated_graph = elevated_graph
        self.maze_graph = maze_graph
        self.mst_tree = None
        self.convoy = convoy
        self.budget = budget
        self.active_transports = []
        self.event_queue = event_queue
        self.config = config
        self.mst_planner = mst_planner
        self.path_finder = path_finder
        self.danger_calculator = (
            danger_calculator if danger_calculator is not None else DangerCalculator()
        )
        self.soldiers_by_id = {}
        self.helicopter_uses_remaining = config.helicopter_max_uses
        self.action_log = []
        self.soldier_counter = 0
        self.transport_counter = 0
        self._planning_summary: Dict[str, Any] = {}
        self._last_logged_convoy_path: List[str] = []

    @property
    def logical_clock(self) -> float:
        """Return the current logical simulation clock in seconds."""
        return self._logical_clock

    @logical_clock.setter
    def logical_clock(self, value: float) -> None:
        """Set the logical simulation clock (must be finite and >= 0.0)."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("logical_clock must be a numeric value.")
        if not math.isfinite(value) or value < 0.0:
            raise ValueError("logical_clock must be a finite non-negative number.")
        self._logical_clock = float(value)

    @property
    def state(self) -> str:
        """Return the current simulation lifecycle state."""
        return self._state

    @state.setter
    def state(self, value: str) -> None:
        """Set the current simulation lifecycle state."""
        if value not in self.VALID_STATES:
            raise ValueError(
                f"Invalid simulation state '{value}'. Must be one of {self.VALID_STATES}."
            )
        self._state = value

    @property
    def elevated_graph(self) -> Any:
        """Return the elevated graph (G_E) used by human forces."""
        return self._elevated_graph

    @elevated_graph.setter
    def elevated_graph(self, value: Any) -> None:
        """Set the elevated graph (G_E)."""
        if value is None:
            raise ValueError("elevated_graph cannot be None.")
        self._elevated_graph = value

    @property
    def maze_graph(self) -> Any:
        """Return the maze graph (G_M) traversed by the enemy convoy."""
        return self._maze_graph

    @maze_graph.setter
    def maze_graph(self, value: Any) -> None:
        """Set the maze graph (G_M)."""
        if value is None:
            raise ValueError("maze_graph cannot be None.")
        self._maze_graph = value

    @property
    def mst_tree(self) -> Optional[Any]:
        """Return the reference Minimum Spanning Tree (T_E) built during planning."""
        return self._mst_tree

    @mst_tree.setter
    def mst_tree(self, value: Optional[Any]) -> None:
        """Set the reference Minimum Spanning Tree (T_E)."""
        self._mst_tree = value

    @property
    def convoy(self) -> Any:
        """Return the enemy convoy instance."""
        return self._convoy

    @convoy.setter
    def convoy(self, value: Any) -> None:
        """Set the enemy convoy instance."""
        if value is None:
            raise ValueError("convoy cannot be None.")
        self._convoy = value

    @property
    def budget(self) -> BudgetManager:
        """Return the BudgetManager instance."""
        return self._budget

    @budget.setter
    def budget(self, value: BudgetManager) -> None:
        """Set the BudgetManager instance."""
        if not isinstance(value, BudgetManager):
            raise TypeError("budget must be a BudgetManager instance.")
        self._budget = value

    @property
    def active_transports(self) -> List[TransportOperation]:
        """Return the list of currently active ground and air transport operations."""
        return self._active_transports

    @active_transports.setter
    def active_transports(self, value: List[TransportOperation]) -> None:
        """Set the list of active transport operations."""
        if not isinstance(value, list):
            raise TypeError("active_transports must be a list.")
        self._active_transports = list(value)

    @property
    def event_queue(self) -> EventQueue:
        """Return the EventQueue managing scheduled simulation events."""
        return self._event_queue

    @event_queue.setter
    def event_queue(self, value: EventQueue) -> None:
        """Set the EventQueue instance."""
        if not isinstance(value, EventQueue):
            raise TypeError("event_queue must be an EventQueue instance.")
        self._event_queue = value

    @property
    def config(self) -> ScenarioConfig:
        """Return the ScenarioConfig instance."""
        return self._config

    @config.setter
    def config(self, value: ScenarioConfig) -> None:
        """Set the ScenarioConfig instance."""
        if not isinstance(value, ScenarioConfig):
            raise TypeError("config must be a ScenarioConfig instance.")
        self._config = value

    @property
    def mst_planner(self) -> Optional[Any]:
        """Return the MSTPlanner instance used for defense planning."""
        return self._mst_planner

    @mst_planner.setter
    def mst_planner(self, value: Optional[Any]) -> None:
        """Set the MSTPlanner instance."""
        self._mst_planner = value

    @property
    def path_finder(self) -> Optional[Any]:
        """Return the PathFinder instance used for shortest-path queries."""
        return self._path_finder

    @path_finder.setter
    def path_finder(self, value: Optional[Any]) -> None:
        """Set the PathFinder instance."""
        self._path_finder = value

    @property
    def danger_calculator(self) -> DangerCalculator:
        """Return the DangerCalculator service instance."""
        return self._danger_calculator

    @danger_calculator.setter
    def danger_calculator(self, value: DangerCalculator) -> None:
        """Set the DangerCalculator service instance."""
        if not isinstance(value, DangerCalculator):
            raise TypeError("danger_calculator must be a DangerCalculator instance.")
        self._danger_calculator = value

    @property
    def soldiers_by_id(self) -> Dict[str, Any]:
        """Return the dictionary mapping soldier IDs to Soldier instances."""
        return self._soldiers_by_id

    @soldiers_by_id.setter
    def soldiers_by_id(self, value: Dict[str, Any]) -> None:
        """Set the dictionary of soldiers indexed by ID."""
        if not isinstance(value, dict):
            raise TypeError("soldiers_by_id must be a dictionary.")
        self._soldiers_by_id = dict(value)

    @property
    def helicopter_uses_remaining(self) -> int:
        """Return the number of helicopter flight uses still available."""
        return self._helicopter_uses_remaining

    @helicopter_uses_remaining.setter
    def helicopter_uses_remaining(self, value: int) -> None:
        """Set the remaining helicopter flight uses (must be >= 0)."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("helicopter_uses_remaining must be a non-negative integer.")
        self._helicopter_uses_remaining = value

    @property
    def action_log(self) -> List[str]:
        """Return the chronological log of simulation actions for the UI."""
        return self._action_log

    @action_log.setter
    def action_log(self, value: List[str]) -> None:
        """Set the action log list."""
        if not isinstance(value, list):
            raise TypeError("action_log must be a list of strings.")
        self._action_log = list(value)

    @property
    def soldier_counter(self) -> int:
        """Return the sequential counter used to generate unique soldier IDs."""
        return self._soldier_counter

    @soldier_counter.setter
    def soldier_counter(self, value: int) -> None:
        """Set the sequential soldier ID counter (must be >= 0)."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("soldier_counter must be a non-negative integer.")
        self._soldier_counter = value

    @property
    def transport_counter(self) -> int:
        """Return the sequential counter used to generate unique transport IDs."""
        return self._transport_counter

    @transport_counter.setter
    def transport_counter(self, value: int) -> None:
        """Set the sequential transport ID counter (must be >= 0)."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("transport_counter must be a non-negative integer.")
        self._transport_counter = value

    @property
    def planning_summary(self) -> Dict[str, Any]:
        """Return a copy of the defense planning summary computed via MSTPlanner."""
        return dict(self._planning_summary)

    def _update_maze_weights(self) -> None:
        """Recalculate all maze corridor weights using active towers."""
        active_towers = self._elevated_graph.get_active_towers()
        if hasattr(self._maze_graph, "update_all_corridor_weights"):
            self._maze_graph.update_all_corridor_weights(
                active_towers,
                self._danger_calculator,
                self._config.alpha,
                self._config.beta,
            )
        elif hasattr(self._maze_graph, "update_all_edge_weights"):
            self._maze_graph.update_all_edge_weights(
                active_towers,
                self._danger_calculator,
                self._config.alpha,
                self._config.beta,
            )

    def _resolve_exit_id(self) -> str:
        """Retrieve the exit vertex ID from MazeGraph across method conventions."""
        if hasattr(self._maze_graph, "exit_id") and isinstance(
            self._maze_graph.exit_id, str
        ):
            return self._maze_graph.exit_id
        if callable(getattr(self._maze_graph, "get_exit", None)):
            return self._maze_graph.get_exit().get_id()
        if callable(getattr(self._maze_graph, "get_exit_id", None)):
            return self._maze_graph.get_exit_id()
        raise AttributeError("MazeGraph does not expose exit_id or get_exit().")

    def _collect_elevated_edges(self) -> List[Any]:
        """Retrieve all edges registered in ElevatedGraph."""
        if hasattr(self._elevated_graph, "edges_by_id") and isinstance(
            self._elevated_graph.edges_by_id, dict
        ):
            return list(self._elevated_graph.edges_by_id.values())
        if hasattr(self._elevated_graph, "get_all_edges"):
            return list(self._elevated_graph.get_all_edges())
        if hasattr(self._elevated_graph, "edges") and isinstance(
            self._elevated_graph.edges, dict
        ):
            return list(self._elevated_graph.edges.values())
        if hasattr(self._elevated_graph, "_edges_by_id") and isinstance(
            self._elevated_graph._edges_by_id, dict
        ):
            return list(self._elevated_graph._edges_by_id.values())
        return []

    def preview_ground_route(
        self,
        src_id: str,
        dst_id: str,
        mode: str,
    ) -> Tuple[List[str], float]:
        """Return a read-only shortest ground route preview (path, total_time)."""
        if self._path_finder is None:
            return ([], float("inf"))
        return self._path_finder.dijkstra_elevated(
            self._elevated_graph, src_id, dst_id, mode
        )

    def preview_air_flight(
        self,
        src_id: str,
        dst_id: str,
    ) -> Tuple[float, float, int]:
        """Return a read-only helicopter preview (distance, duration, fixed_cost)."""
        src_v = self._elevated_graph.get_vertex(src_id)
        dst_v = self._elevated_graph.get_vertex(dst_id)
        if src_v is None or dst_v is None or src_id == dst_id:
            return (float("inf"), float("inf"), self._config.helicopter_cost)
        sx, sy = src_v.get_coords()
        dx, dy = dst_v.get_coords()
        dist = math.hypot(dx - sx, dy - sy)
        duration = dist / self._config.helicopter_speed
        return (dist, duration, self._config.helicopter_cost)

    def get_convoy_route_info(self) -> Tuple[List[str], float]:
        """Return the convoy's current planned path and cumulative dynamic weight."""
        exit_id = self._resolve_exit_id()
        planned = list(getattr(self._convoy, "planned_path", []))
        if not planned and self._path_finder is not None:
            curr_id = self._convoy.current_vertex_id
            prev_id = getattr(self._convoy, "previous_vertex_id", None)
            path, weight = self._path_finder.dijkstra_maze(
                self._maze_graph, curr_id, exit_id, prev_id
            )
            return (list(path), float(weight))

        total_weight = 0.0
        for idx in range(len(planned) - 1):
            corridor = self._maze_graph.get_edge(planned[idx], planned[idx + 1])
            if corridor is not None:
                total_weight += float(corridor.current_weight)
        return (planned, total_weight)

    def initialize_defense_plan(self) -> None:
        """Build the reference MST, select optimal towers, promote them, and start RUNNING.

        Towers are fixed once planning concludes and cannot be created or relocated
        after combat begins.

        Raises:
            RuntimeError: If the simulation is not in 'PLANNING' state.
            ValueError: If mst_planner or the elevated graph base vertex is missing.
        """
        if self._state != "PLANNING":
            raise RuntimeError(
                "Defense plan can only be initialized while in 'PLANNING' state."
            )
        if self._mst_planner is None:
            raise ValueError("mst_planner must be set before initializing the defense plan.")

        base_vertex: Optional[Any] = self._elevated_graph.get_base()
        if base_vertex is None:
            raise ValueError("Elevated graph does not define a base vertex.")

        base_id: str = base_vertex.get_id()
        self._mst_tree = self._mst_planner.build_mst(self._elevated_graph, base_id)
        if hasattr(self._mst_planner, "plan_defense_details"):
            details = self._mst_planner.plan_defense_details(
                self._mst_tree,
                self._maze_graph,
                self._config.k_max_towers,
                self._config.d0_reference_time,
            )
            selected_towers: List[Any] = list(details.pop("selected_towers", []))
            self._planning_summary = details
        else:
            selected_towers = self._mst_planner.select_optimal_towers(
                self._mst_tree,
                self._maze_graph,
                self._config.k_max_towers,
                self._config.d0_reference_time,
            )
            self._planning_summary = {}

        # Promote winning candidate vertices to Tower instances without altering graph edges.
        promoted_ids: List[str] = []
        for tower in selected_towers:
            tower_id: str = tower.get_id()
            if hasattr(self._elevated_graph, "promote_to_tower"):
                self._elevated_graph.promote_to_tower(tower)
            elif hasattr(self._elevated_graph, "replace_vertex"):
                self._elevated_graph.replace_vertex(tower)
            elif hasattr(self._elevated_graph, "_vertices_by_id") and isinstance(
                self._elevated_graph._vertices_by_id, dict
            ):
                self._elevated_graph._vertices_by_id[tower_id] = tower
            else:
                self._elevated_graph.add_vertex(tower)
            promoted_ids.append(tower_id)

        self._update_maze_weights()

        self._state = "RUNNING"
        mst_w = self._planning_summary.get("mst_total_walk_time", 0.0)
        cov_pct = self._planning_summary.get("coverage_ratio", 0.0) * 100.0
        self._action_log.append(
            f"[t={self._logical_clock:.2f}s] Built reference MST T_E from base "
            f"'{base_id}' (walk weight={mst_w:.2f}s). Selected {len(promoted_ids)}/"
            f"{self._config.k_max_towers} tower(s): {promoted_ids} "
            f"(corridor coverage={cov_pct:.1f}%)."
        )
        for sel in self._planning_summary.get("selections", []):
            self._action_log.append(
                f"[t={self._logical_clock:.2f}s] Tower #{sel['iteration']} "
                f"'{sel['tower_id']}' chosen with score S={sel['score']:.2f} "
                f"(new coverage C={sel['marginal_coverage_length']:.1f}, "
                f"tree distance D_T={sel['tree_distance']:.1f}s, "
                f"watched={sel['newly_covered_corridors']})."
            )

    def buy_soldier(self, specialty: str) -> Optional[Any]:
        """Purchase a soldier of the requested specialty and place them at the base.

        Official costs: INFANTRY=100, SNIPER=300, ARTILLERY=500.
        If funds are insufficient or simulation has ended, returns None without
        modifying state.

        Args:
            specialty: Soldier specialty ('INFANTRY', 'SNIPER', or 'ARTILLERY').

        Returns:
            The newly created Soldier instance, or None if the purchase could not proceed.

        Raises:
            ValueError: If specialty is not a recognized soldier type or base is missing.
        """
        if not isinstance(specialty, str):
            raise ValueError("specialty must be a string ('INFANTRY', 'SNIPER', or 'ARTILLERY').")

        normalized: str = specialty.strip().upper()
        specialty_costs: Dict[str, int] = {
            "INFANTRY": 100,
            "SNIPER": 300,
            "ARTILLERY": 500,
        }
        if normalized not in specialty_costs:
            raise ValueError(
                f"Unknown soldier specialty '{specialty}'. "
                f"Expected one of {tuple(specialty_costs.keys())}."
            )

        if self._state not in ("PLANNING", "RUNNING"):
            return None

        cost: int = specialty_costs[normalized]
        if not self._budget.can_afford(cost):
            return None

        base_vertex: Optional[Any] = self._elevated_graph.get_base()
        if base_vertex is None:
            raise ValueError("Elevated graph does not define a base vertex.")

        # Import concrete soldier subclasses dynamically from Member 2's models.
        if normalized == "INFANTRY":
            from Models.Combat.infantry import Infantry as soldier_cls
        elif normalized == "SNIPER":
            from Models.Combat.sniper import Sniper as soldier_cls
        else:
            from Models.Combat.artillery import Artillery as soldier_cls

        if not self._budget.commit_expense(cost, from_reserved=False):
            return None

        self._soldier_counter += 1
        soldier_id: str = f"{normalized.lower()}_{self._soldier_counter}"
        base_id: str = base_vertex.get_id()

        soldier: Any = soldier_cls(
            soldier_id=soldier_id,
            current_vertex_id=base_id,
            state="IDLE_AT_BASE",
        )

        base_vertex.add_soldier(soldier)
        self._soldiers_by_id[soldier_id] = soldier
        self._action_log.append(
            f"[t={self._logical_clock:.2f}s] Purchased {normalized} '{soldier_id}' "
            f"for {cost} credits at base '{base_id}'."
        )
        return soldier

    def request_ground_move(
        self,
        soldier_ids: List[str],
        dst_id: str,
        mode: str,
    ) -> bool:
        """Atomically validate and launch a ground transport ('WALK' or 'MOTO').

        Validates all preconditions before changing any state:
        1. Simulation is 'RUNNING' and path_finder is available.
        2. 'WALK' carries exactly 1 soldier; 'MOTO' carries 1 or 2 unique soldiers.
        3. All soldiers exist, are not in transit, and share the same origin vertex.
        4. Origin and destination vertices exist in elevated_graph and differ.
        5. If destination is a Tower, dst.can_accept(len(soldier_ids)) is True.
        6. A finite-cost route exists via path_finder.dijkstra_elevated(..., mode).

        Args:
            soldier_ids: List of unique soldier IDs to move.
            dst_id: Target vertex ID in the elevated graph.
            mode: Ground mode ('WALK' or 'MOTO').

        Returns:
            True if the movement was authorized and started; False otherwise.
        """
        if self._state != "RUNNING" or self._path_finder is None:
            return False

        if mode not in GroundTransport.VALID_MODES:
            return False

        if not isinstance(soldier_ids, list) or len(set(soldier_ids)) != len(soldier_ids):
            return False

        if mode == "WALK" and len(soldier_ids) != 1:
            return False
        if mode == "MOTO" and len(soldier_ids) not in (1, 2):
            return False

        if not isinstance(dst_id, str) or not dst_id.strip():
            return False

        soldiers: List[Any] = []
        src_id: Optional[str] = None
        for sid in soldier_ids:
            soldier = self._soldiers_by_id.get(sid)
            if soldier is None:
                return False

            soldier_state: Optional[str] = (
                soldier.get_state()
                if hasattr(soldier, "get_state")
                else getattr(soldier, "state", None)
            )
            if soldier_state == "IN_TRANSIT":
                return False

            soldier_vid: Optional[str] = (
                soldier.get_current_vertex_id()
                if hasattr(soldier, "get_current_vertex_id")
                else getattr(soldier, "current_vertex_id", None)
            )
            if not isinstance(soldier_vid, str) or not soldier_vid.strip():
                return False

            if src_id is None:
                src_id = soldier_vid
            elif soldier_vid != src_id:
                return False

            soldiers.append(soldier)

        if src_id is None or src_id == dst_id:
            return False

        src_vertex: Optional[Any] = self._elevated_graph.get_vertex(src_id)
        dst_vertex: Optional[Any] = self._elevated_graph.get_vertex(dst_id)
        if src_vertex is None or dst_vertex is None:
            return False

        is_dst_tower: bool = hasattr(dst_vertex, "can_accept")
        if is_dst_tower and not dst_vertex.can_accept(len(soldiers)):
            return False

        path, cost = self._path_finder.dijkstra_elevated(
            self._elevated_graph,
            src_id,
            dst_id,
            mode,
        )
        if (
            not path
            or len(path) < 2
            or isinstance(cost, bool)
            or not isinstance(cost, (int, float))
            or not math.isfinite(cost)
        ):
            return False

        # All checks passed: commit reservations and state transitions.
        if is_dst_tower and hasattr(dst_vertex, "reserve_slots"):
            dst_vertex.reserve_slots(len(soldiers))

        for sid, soldier in zip(soldier_ids, soldiers):
            src_vertex.remove_soldier(sid)
            if hasattr(soldier, "set_state"):
                soldier.set_state("IN_TRANSIT")
            else:
                soldier.state = "IN_TRANSIT"

        self._transport_counter += 1
        op_id: str = f"ground_{self._transport_counter}"
        operation = GroundTransport(
            operation_id=op_id,
            passengers=soldiers,
            origin_id=src_id,
            destination_id=dst_id,
            mode=mode,
            route_vertices=list(path),
        )
        self._active_transports.append(operation)

        # Recalculate maze danger weights immediately if soldiers left an active tower.
        if hasattr(src_vertex, "get_active_soldiers"):
            self._update_maze_weights()

        self._action_log.append(
            f"[t={self._logical_clock:.2f}s] Started ground transport '{op_id}' "
            f"({mode}) for {soldier_ids} from '{src_id}' to '{dst_id}' "
            f"via {path} (ETA={cost:.2f}s)."
        )
        return True

    def request_air_move(
        self,
        soldier_ids: List[str],
        src_id: str,
        dst_id: str,
    ) -> bool:
        """Atomically validate and launch a helicopter transport operation.

        Validates:
        1. Simulation is 'RUNNING', 1 <= len(soldier_ids) <= 4 unique soldiers,
           src_id and dst_id exist in elevated_graph and differ, uses remaining > 0.
        2. All soldiers exist, are located at src_id, and are not in transit.
        3. HelicopterTransport.authorize_flight(budget, origin) succeeds.
        4. If dst is a Tower, reserves min(len(soldier_ids), dst.get_free_capacity())
           slots; surplus passengers are redistributed automatically on arrival.

        Args:
            soldier_ids: List of 1 to 4 unique soldier IDs to transport by air.
            src_id: Pickup vertex ID in the elevated graph.
            dst_id: Initial destination vertex ID in the elevated graph.

        Returns:
            True if the flight was authorized and started; False otherwise.
        """
        if self._state != "RUNNING" or self._helicopter_uses_remaining <= 0:
            return False

        if (
            not isinstance(soldier_ids, list)
            or not (1 <= len(soldier_ids) <= 4)
            or len(set(soldier_ids)) != len(soldier_ids)
        ):
            return False

        if (
            not isinstance(src_id, str)
            or not src_id.strip()
            or not isinstance(dst_id, str)
            or not dst_id.strip()
            or src_id == dst_id
        ):
            return False

        src_vertex: Optional[Any] = self._elevated_graph.get_vertex(src_id)
        dst_vertex: Optional[Any] = self._elevated_graph.get_vertex(dst_id)
        if src_vertex is None or dst_vertex is None:
            return False

        soldiers: List[Any] = []
        for sid in soldier_ids:
            soldier = self._soldiers_by_id.get(sid)
            if soldier is None:
                return False

            soldier_state: Optional[str] = (
                soldier.get_state()
                if hasattr(soldier, "get_state")
                else getattr(soldier, "state", None)
            )
            if soldier_state == "IN_TRANSIT":
                return False

            soldier_vid: Optional[str] = (
                soldier.get_current_vertex_id()
                if hasattr(soldier, "get_current_vertex_id")
                else getattr(soldier, "current_vertex_id", None)
            )
            if soldier_vid != src_id:
                return False

            soldiers.append(soldier)

        sx, sy = src_vertex.get_coords()
        dx, dy = dst_vertex.get_coords()
        flight_duration: float = math.hypot(dx - sx, dy - sy) / self._config.helicopter_speed

        op_id: str = f"heli_{self._transport_counter + 1}"
        helicopter = HelicopterTransport(
            operation_id=op_id,
            passengers=soldiers,
            origin_id=src_id,
            destination_id=dst_id,
            speed=self._config.helicopter_speed,
            fixed_cost=self._config.helicopter_cost,
            max_uses=max(1, self._config.helicopter_max_uses),
            remaining_uses=self._helicopter_uses_remaining,
            current_coords=(float(sx), float(sy)),
            max_capacity=4,
            current_target_id=dst_id,
            flight_time_remaining=flight_duration,
            reserved_slots_at_target=0,
        )

        if not helicopter.authorize_flight(self._budget, src_vertex):
            return False

        self._transport_counter += 1
        self._helicopter_uses_remaining = helicopter.remaining_uses

        # Reserve only up to current free capacity; surplus redistributes on arrival.
        if hasattr(dst_vertex, "get_free_capacity") and hasattr(dst_vertex, "reserve_slots"):
            free_cap: int = max(0, int(dst_vertex.get_free_capacity()))
            slots_to_reserve: int = min(len(soldiers), free_cap)
            if slots_to_reserve > 0:
                dst_vertex.reserve_slots(slots_to_reserve)
                helicopter.reserved_slots_at_target = slots_to_reserve

        for sid, soldier in zip(soldier_ids, soldiers):
            src_vertex.remove_soldier(sid)
            if hasattr(soldier, "set_state"):
                soldier.set_state("IN_TRANSIT")
            else:
                soldier.state = "IN_TRANSIT"

        self._active_transports.append(helicopter)

        if hasattr(src_vertex, "get_active_soldiers"):
            self._update_maze_weights()

        self._action_log.append(
            f"[t={self._logical_clock:.2f}s] Authorized helicopter flight '{op_id}' "
            f"for {soldier_ids} from '{src_id}' to '{dst_id}' "
            f"(duration={flight_duration:.2f}s, cost={self._config.helicopter_cost}, "
            f"uses_left={self._helicopter_uses_remaining})."
        )
        return True

    def resolve_combat_tick(self) -> None:
        """Resolve all tower soldier attacks against alive enemy units within range.

        Processes active towers in deterministic lexicographic ID order. Each
        stationed soldier whose effective range reaches the convoy's current
        horizontal position executes its attack, crediting any earned rewards to
        the budget manager.
        """
        alive_enemies: List[Any] = self._convoy.get_alive_units()
        if not alive_enemies:
            return

        convoy_pos: Tuple[float, float] = self._convoy.get_current_position(self._maze_graph)
        cx, cy = convoy_pos

        active_towers: List[Any] = sorted(
            self._elevated_graph.get_active_towers(),
            key=lambda tower: tower.get_id(),
        )

        for tower in active_towers:
            tx, ty = tower.get_coords()
            distance: float = math.hypot(tx - cx, ty - cy)
            tower_height: float = float(tower.get_height())

            for soldier in tower.get_active_soldiers():
                current_alive: List[Any] = self._convoy.get_alive_units()
                if not current_alive:
                    return

                effective_range: float = float(
                    soldier.get_effective_range(self._config.beta, tower_height)
                )
                if distance <= effective_range:
                    reward: int = int(
                        soldier.execute_attack(current_alive, self._logical_clock)
                    )
                    if reward > 0:
                        self._budget.add_reward(reward)
                        self._action_log.append(
                            f"[t={self._logical_clock:.2f}s] Tower '{tower.get_id()}' "
                            f"eliminated enemy unit(s) and earned {reward} credits."
                        )

    def on_connectivity_changed(self) -> None:
        """React to a bridge collapse or reconstruction across active ground transports.

        - Attempts to resume every 'HALTED' GroundTransport via resume_if_connected.
        - Checks every 'IN_TRANSIT' GroundTransport for disrupted upcoming edges and
          triggers recalculate_from_next_vertex (halting immediately if stopped at a
          vertex with no alternative path).
        """
        resumed_count: int = 0
        recalculated_count: int = 0

        for transport in self._active_transports:
            if not isinstance(transport, GroundTransport):
                continue

            if transport.status == "HALTED":
                halted_at = transport.halted_vertex_id
                if transport.resume_if_connected(self._elevated_graph, self._path_finder):
                    resumed_count += 1
                    self._action_log.append(
                        f"[t={self._logical_clock:.2f}s] Ground transport "
                        f"'{transport.operation_id}' resumed from '{halted_at}' "
                        f"via restored route {transport.route_vertices}."
                    )
            elif transport.status == "IN_TRANSIT":
                route: List[str] = list(transport.route_vertices)
                start_idx: int = (
                    transport.current_index
                    if transport.current_edge is None
                    else transport.current_index + 1
                )

                future_blocked: bool = False
                for idx in range(start_idx, len(route) - 1):
                    edge = self._elevated_graph.get_edge(route[idx], route[idx + 1])
                    if edge is None or not edge.is_traversable(transport.mode):
                        future_blocked = True
                        break

                if future_blocked:
                    if transport.recalculate_from_next_vertex(
                        self._elevated_graph, self._path_finder
                    ):
                        recalculated_count += 1
                        self._action_log.append(
                            f"[t={self._logical_clock:.2f}s] Ground transport "
                            f"'{transport.operation_id}' recalculated route due to "
                            f"bridge collapse: {route} -> {transport.route_vertices}."
                        )
                    elif transport.current_edge is None and 0 <= transport.current_index < len(route):
                        halt_v = route[transport.current_index]
                        transport.halt_at_vertex(halt_v)
                        self._action_log.append(
                            f"[t={self._logical_clock:.2f}s] Ground transport "
                            f"'{transport.operation_id}' halted at '{halt_v}': "
                            f"no traversable route to '{transport.destination_id}'."
                        )

        self._action_log.append(
            f"[t={self._logical_clock:.2f}s] Connectivity update processed: "
            f"resumed={resumed_count}, recalculated={recalculated_count}."
        )

    def check_termination_conditions(self) -> str:
        """Evaluate end-of-simulation conditions in strict official precedence order.

        Precedence on temporal ties:
        1. All enemy units destroyed -> 'VICTORY_ELIMINATION'.
        2. At least one alive enemy machine reached the exit -> 'DEFEAT'.
        3. Logical clock >= max_simulation_time (300.0s) -> 'VICTORY_RESISTANCE'.
        4. Otherwise -> 'RUNNING'.

        Returns:
            Current or newly determined simulation state string.
        """
        if self._convoy.is_defeated():
            self._state = "VICTORY_ELIMINATION"
            self._action_log.append(
                f"[t={self._logical_clock:.2f}s] Simulation ended: VICTORY_ELIMINATION."
            )
            return "VICTORY_ELIMINATION"

        exit_id: str = self._resolve_exit_id()
        if self._convoy.has_reached_exit(exit_id):
            self._state = "DEFEAT"
            self._action_log.append(
                f"[t={self._logical_clock:.2f}s] Simulation ended: DEFEAT."
            )
            return "DEFEAT"

        if self._logical_clock >= self._config.max_simulation_time:
            self._state = "VICTORY_RESISTANCE"
            self._action_log.append(
                f"[t={self._logical_clock:.2f}s] Simulation ended: VICTORY_RESISTANCE."
            )
            return "VICTORY_RESISTANCE"

        return "RUNNING"

    def step(self, dt: float) -> str:
        """Advance the logical simulation clock by dt seconds and coordinate all subsystems.

        Execution order per tick:
        1. Return immediately if state != 'RUNNING'.
        2. Advance logical_clock += dt.
        3. Advance reconstruction timers on all bridges in elevated_graph.
        4. Pop and execute all due events from event_queue.
        5. Update all active transports, detecting bridge collapses and cleaning up
           completed operations.
        6. If connectivity changed (collapse or rebuild), call on_connectivity_changed().
        7. Recompute maze corridor weights with DangerCalculator and advance the convoy.
        8. Enforce official tie precedence: resolve_combat_tick() first, then
           return check_termination_conditions().

        Args:
            dt: Positive finite logical time increment in seconds.

        Returns:
            Current simulation state after executing this step.

        Raises:
            ValueError: If dt is not a finite positive number.
        """
        if (
            isinstance(dt, bool)
            or not isinstance(dt, (int, float))
            or not math.isfinite(dt)
            or dt <= 0.0
        ):
            raise ValueError("dt must be a finite positive number.")

        if self._state != "RUNNING":
            return self._state

        elapsed: float = float(dt)
        self._logical_clock += elapsed
        connectivity_changed: bool = False

        # Advance bridge reconstruction timers across the elevated graph.
        elevated_edges = self._collect_elevated_edges()
        for edge in elevated_edges:
            if hasattr(edge, "update_reconstruction"):
                if bool(edge.update_reconstruction(elapsed)):
                    connectivity_changed = True
                    edge_id_str = (
                        edge.get_id()
                        if hasattr(edge, "get_id")
                        else str(getattr(edge, "id", "bridge"))
                    )
                    max_res = getattr(edge, "max_resistance", "?")
                    self._action_log.append(
                        f"[t={self._logical_clock:.2f}s] Bridge '{edge_id_str}' "
                        f"completed reconstruction (resistance restored to {max_res}/{max_res}) "
                        f"and is enabled again."
                    )

        # Process due scheduled events in chronological order.
        due_events = self._event_queue.pop_due_events(self._logical_clock)
        for event in due_events:
            event.execute(self)

        # Update active ground and air transports and detect bridge collapses.
        remaining_transports: List[TransportOperation] = []
        for transport in self._active_transports:
            transport.update(elapsed, self._elevated_graph, self._path_finder)
            for msg in getattr(transport, "step_events", []):
                self._action_log.append(f"[t={self._logical_clock:.2f}s] {msg}")
            if isinstance(transport, GroundTransport) and transport.bridge_collapsed_flag:
                connectivity_changed = True
            if transport.status not in ("COMPLETED", "CANCELLED"):
                remaining_transports.append(transport)
        self._active_transports = remaining_transports

        if connectivity_changed:
            self.on_connectivity_changed()

        # Recalculate corridor danger weights and advance the enemy convoy.
        self._update_maze_weights()
        prev_convoy_vertex = self._convoy.current_vertex_id
        self._convoy.advance(elapsed, self._maze_graph, self._path_finder)
        current_planned = list(getattr(self._convoy, "planned_path", []))
        if current_planned and current_planned != self._last_logged_convoy_path:
            _, route_weight = self.get_convoy_route_info()
            if not self._last_logged_convoy_path:
                self._action_log.append(
                    f"[t={self._logical_clock:.2f}s] Convoy selected initial maze route "
                    f"{current_planned} (dynamic weight w={route_weight:.2f})."
                )
            elif (
                len(self._last_logged_convoy_path) >= 2
                and current_planned != self._last_logged_convoy_path[1:]
            ):
                self._action_log.append(
                    f"[t={self._logical_clock:.2f}s] Convoy recalculated route at "
                    f"intersection '{prev_convoy_vertex}' due to corridor danger/anti-backtracking: "
                    f"new route {current_planned} (dynamic weight w={route_weight:.2f})."
                )
            self._last_logged_convoy_path = current_planned

        # Official precedence: resolve combat first, then check termination conditions.
        self.resolve_combat_tick()
        return self.check_termination_conditions()
