"""Main domain facade orchestrating the strategic corridor defense simulation."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from Business.Rules.budget_manager import BudgetManager
from Business.Rules.danger_calculator import DangerCalculator
from Business.Structures.event_queue import EventQueue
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
