"""JSON scenario validator and factory for building a SimulationController."""

from __future__ import annotations

import json
import math
from typing import Any, Dict, FrozenSet, List, Set, Tuple

from Business.Rules.budget_manager import BudgetManager
from Business.Rules.danger_calculator import DangerCalculator
from Business.Rules.simulation_controller import SimulationController
from Business.Structures.event_queue import EventQueue
from Models.scenario_config import ScenarioConfig


class ScenarioLoader:
    """Stateless factory that validates user-selected JSON files and constructs scenarios.

    Hardcoded input file paths are strictly forbidden by project requirements.
    This class holds no instance attributes because every load operation receives
    its file path or data dictionary explicitly as a method argument.
    """

    def __init__(self) -> None:
        """Initialize the stateless ScenarioLoader factory."""
        pass

    def validate_with_reason(self, data: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate a scenario JSON dictionary and return (is_valid, error_reason).

        Args:
            data: Dictionary parsed from a scenario JSON file.

        Returns:
            Tuple ``(True, '')`` when valid, or ``(False, reason)`` describing
            the exact validation rule that failed.
        """
        if not isinstance(data, dict):
            return (False, "Root JSON element must be an object/dictionary.")

        required_sections = ("parameters", "elevated_graph", "maze_graph", "convoy")
        for section in required_sections:
            if section not in data or not isinstance(data[section], dict):
                return (
                    False,
                    f"Missing or invalid required top-level section '{section}'.",
                )

        # 1. Validate scenario parameters via ScenarioConfig.
        params: Dict[str, Any] = data["parameters"]
        try:
            config = ScenarioConfig(
                alpha=params["alpha"],
                beta=params["beta"],
                k_max_towers=params["k_max_towers"],
                d0_reference_time=params["d0_reference_time"],
                initial_budget=params["initial_budget"],
                helicopter_speed=params["helicopter_speed"],
                helicopter_cost=params["helicopter_cost"],
                helicopter_max_uses=params["helicopter_max_uses"],
                max_simulation_time=params.get("max_simulation_time", 300.0),
            )
        except (KeyError, TypeError, ValueError) as exc:
            return (False, f"Invalid scenario parameters: {exc}")

        if not config.validate_parameters():
            return (
                False,
                "Scenario parameters violate domain constraints (alpha/beta >= 0, "
                "k_max_towers > 0, d0 > 0, helicopter_speed > 0, non-negative budget/costs).",
            )

        # 2. Validate elevated graph (G_E).
        elevated: Dict[str, Any] = data["elevated_graph"]
        ge_vertices = elevated.get("vertices")
        ge_edges = elevated.get("edges")
        if (
            not isinstance(ge_vertices, list)
            or not ge_vertices
            or not isinstance(ge_edges, list)
        ):
            return (
                False,
                "elevated_graph must define a non-empty 'vertices' list and an 'edges' list.",
            )

        valid_ge_types = ("BASE", "TOWER_CANDIDATE", "CANDIDATE", "TRANSIT", "HELIPAD")
        ge_vertex_ids: Set[str] = set()
        base_count: int = 0

        for vertex in ge_vertices:
            if not isinstance(vertex, dict):
                return (False, "Every vertex in elevated_graph must be an object.")
            vid = vertex.get("id")
            if not isinstance(vid, str) or not vid.strip() or vid in ge_vertex_ids:
                return (
                    False,
                    f"Duplicate or invalid elevated_graph vertex ID '{vid}'.",
                )

            x = vertex.get("x")
            y = vertex.get("y")
            z = vertex.get("z", 0.0)
            pos_type = vertex.get("pos_type")
            surv_radius = vertex.get("surveillance_radius", 0.0)

            if (
                isinstance(x, bool)
                or not isinstance(x, (int, float))
                or not math.isfinite(x)
                or x <= 0.0
                or isinstance(y, bool)
                or not isinstance(y, (int, float))
                or not math.isfinite(y)
                or y <= 0.0
                or isinstance(z, bool)
                or not isinstance(z, (int, float))
                or not math.isfinite(z)
                or z < 0.0
                or isinstance(surv_radius, bool)
                or not isinstance(surv_radius, (int, float))
                or not math.isfinite(surv_radius)
                or surv_radius < 0.0
            ):
                return (
                    False,
                    f"Elevated vertex '{vid}' has invalid coordinates or radius "
                    "(x > 0, y > 0, z >= 0, surveillance_radius >= 0 required).",
                )

            if pos_type not in valid_ge_types:
                return (
                    False,
                    f"Elevated vertex '{vid}' has unsupported pos_type '{pos_type}'.",
                )
            if pos_type in ("TOWER_CANDIDATE", "CANDIDATE") and surv_radius <= 0.0:
                return (
                    False,
                    f"Tower candidate '{vid}' must define surveillance_radius > 0.",
                )
            if pos_type == "BASE":
                base_count += 1

            ge_vertex_ids.add(vid)

        if base_count != 1:
            return (
                False,
                f"elevated_graph must define exactly 1 BASE vertex (found {base_count}).",
            )

        ge_edge_ids: Set[str] = set()
        ge_pairs: Set[FrozenSet[str]] = set()
        for edge in ge_edges:
            if not isinstance(edge, dict):
                return (False, "Every edge in elevated_graph must be an object.")
            eid = edge.get("id")
            u = edge.get("u")
            v = edge.get("v")
            if (
                not isinstance(eid, str)
                or not eid.strip()
                or eid in ge_edge_ids
                or u not in ge_vertex_ids
                or v not in ge_vertex_ids
                or u == v
            ):
                return (
                    False,
                    f"Invalid or self-loop elevated_graph edge '{eid}' ({u} <-> {v}).",
                )
            pair = frozenset((u, v))
            if pair in ge_pairs:
                return (
                    False,
                    f"Duplicate undirected connection between '{u}' and '{v}' in elevated_graph.",
                )
            ge_pairs.add(pair)

            walk_time = edge.get("walk_time")
            moto_time = edge.get("moto_time")
            if walk_time is None and moto_time is None:
                return (
                    False,
                    f"Elevated edge '{eid}' must allow at least WALK or MOTO.",
                )
            if walk_time is not None and (
                isinstance(walk_time, bool)
                or not isinstance(walk_time, (int, float))
                or not math.isfinite(walk_time)
                or walk_time <= 0.0
            ):
                return (
                    False,
                    f"Elevated edge '{eid}' has invalid walk_time '{walk_time}'.",
                )
            if moto_time is not None and (
                isinstance(moto_time, bool)
                or not isinstance(moto_time, (int, float))
                or not math.isfinite(moto_time)
                or moto_time <= 0.0
            ):
                return (
                    False,
                    f"Elevated edge '{eid}' has invalid moto_time '{moto_time}'.",
                )

            is_bridge = edge.get("is_bridge", False)
            if not isinstance(is_bridge, bool):
                return (False, f"Edge '{eid}' attribute 'is_bridge' must be boolean.")
            if is_bridge:
                max_res = edge.get("max_resistance")
                curr_res = edge.get("current_resistance", max_res)
                rebuild_time = edge.get("rebuild_time")
                rebuild_workers = edge.get(
                    "rebuild_workers", edge.get("rebuild_workers_needed", 1)
                )

                if (
                    isinstance(max_res, bool)
                    or not isinstance(max_res, int)
                    or max_res <= 0
                    or isinstance(curr_res, bool)
                    or not isinstance(curr_res, int)
                    or curr_res <= 0
                    or curr_res > max_res
                    or isinstance(rebuild_time, bool)
                    or not isinstance(rebuild_time, (int, float))
                    or not math.isfinite(rebuild_time)
                    or rebuild_time <= 0.0
                    or isinstance(rebuild_workers, bool)
                    or not isinstance(rebuild_workers, int)
                    or rebuild_workers <= 0
                ):
                    return (
                        False,
                        f"Bridge '{eid}' has invalid resistance, rebuild_time, or rebuild_workers.",
                    )

            ge_edge_ids.add(eid)

        # 3. Validate maze graph (G_M).
        maze: Dict[str, Any] = data["maze_graph"]
        gm_vertices = maze.get("vertices")
        gm_corridors = maze.get("corridors", maze.get("edges"))
        if (
            not isinstance(gm_vertices, list)
            or not gm_vertices
            or not isinstance(gm_corridors, list)
            or not gm_corridors
        ):
            return (
                False,
                "maze_graph must define non-empty 'vertices' and 'corridors' lists.",
            )

        valid_gm_types = ("ENTRY", "EXIT", "INTERSECTION", "NORMAL")
        gm_vertex_ids: Set[str] = set()
        entry_ids: List[str] = []
        exit_ids: List[str] = []

        for vertex in gm_vertices:
            if not isinstance(vertex, dict):
                return (False, "Every vertex in maze_graph must be an object.")
            vid = vertex.get("id")
            if not isinstance(vid, str) or not vid.strip() or vid in gm_vertex_ids:
                return (False, f"Duplicate or invalid maze_graph vertex ID '{vid}'.")

            x = vertex.get("x")
            y = vertex.get("y")
            v_type = vertex.get("vertex_type")
            if (
                isinstance(x, bool)
                or not isinstance(x, (int, float))
                or not math.isfinite(x)
                or isinstance(y, bool)
                or not isinstance(y, (int, float))
                or not math.isfinite(y)
                or v_type not in valid_gm_types
            ):
                return (
                    False,
                    f"Maze vertex '{vid}' has invalid coordinates or vertex_type '{v_type}'.",
                )

            if v_type == "ENTRY":
                entry_ids.append(vid)
            elif v_type == "EXIT":
                exit_ids.append(vid)

            gm_vertex_ids.add(vid)

        if len(entry_ids) != 1 or len(exit_ids) != 1 or entry_ids[0] == exit_ids[0]:
            return (
                False,
                "maze_graph must define exactly 1 ENTRY and 1 distinct EXIT vertex.",
            )

        gm_corridor_ids: Set[str] = set()
        gm_pairs: Set[FrozenSet[str]] = set()
        for corridor in gm_corridors:
            if not isinstance(corridor, dict):
                return (False, "Every corridor in maze_graph must be an object.")
            cid = corridor.get("id")
            u = corridor.get("u")
            v = corridor.get("v")
            length = corridor.get("length")
            speed = corridor.get("speed")

            if (
                not isinstance(cid, str)
                or not cid.strip()
                or cid in gm_corridor_ids
                or u not in gm_vertex_ids
                or v not in gm_vertex_ids
                or u == v
                or isinstance(length, bool)
                or not isinstance(length, (int, float))
                or not math.isfinite(length)
                or length <= 0.0
                or isinstance(speed, bool)
                or not isinstance(speed, (int, float))
                or not math.isfinite(speed)
                or speed <= 0.0
            ):
                return (
                    False,
                    f"Corridor '{cid}' has invalid endpoints, length, or speed.",
                )

            pair = frozenset((u, v))
            if pair in gm_pairs:
                return (
                    False,
                    f"Duplicate undirected corridor between '{u}' and '{v}' in maze_graph.",
                )
            gm_pairs.add(pair)
            gm_corridor_ids.add(cid)

        # 4. Validate enemy convoy composition.
        convoy: Dict[str, Any] = data["convoy"]
        tanks = convoy.get("tanks")
        trucks = convoy.get("trucks")
        robots = convoy.get("robot_soldiers")

        if (
            isinstance(tanks, bool)
            or not isinstance(tanks, int)
            or tanks < 0
            or isinstance(trucks, bool)
            or not isinstance(trucks, int)
            or trucks < 0
            or isinstance(robots, bool)
            or not isinstance(robots, int)
            or robots < 0
            or (tanks + trucks + robots) < 1
        ):
            return (
                False,
                "convoy must specify non-negative integer counts for tanks, trucks, "
                "and robot_soldiers with at least 1 enemy unit in total.",
            )

        return (True, "")

    def validate_schema(self, data: Dict[str, Any]) -> bool:
        """Atomically validate a parsed scenario JSON dictionary against project rules.

        Args:
            data: Dictionary parsed from a scenario JSON file.

        Returns:
            True if the entire schema is valid; False otherwise.
        """
        is_valid, _ = self.validate_with_reason(data)
        return is_valid

    def load_from_json(self, file_path: str) -> SimulationController:
        """Load, validate, and assemble a complete SimulationController from a JSON file.

        Args:
            file_path: Dynamic path to a user-selected JSON scenario file.

        Returns:
            Fully configured SimulationController ready for defense planning.

        Raises:
            ValueError: If file_path is invalid, JSON syntax or schema validation
                fails, or the maze graph has no initial path from entry to exit.
            FileNotFoundError: If file_path does not exist.
        """
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError("file_path must be a non-empty string.")

        try:
            with open(file_path, "r", encoding="utf-8") as handle:
                data: Dict[str, Any] = json.load(handle)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON file '{file_path}': {exc}") from exc

        is_valid, reason = self.validate_with_reason(data)
        if not is_valid:
            raise ValueError(
                f"Scenario JSON '{file_path}' failed schema validation: {reason}"
            )

        # Import domain classes built by Members 1 and 2 dynamically during instantiation.
        from Business.Rules.mst_planner import MSTPlanner
        from Business.Rules.path_finder import PathFinder
        from Business.Structures.elevated_graph import ElevatedGraph
        from Business.Structures.maze_graph import MazeGraph
        from Models.bridge import Bridge
        from Models.Combat.convoy import Convoy
        from Models.Combat.enemy_unit import EnemyUnit
        from Models.elevated_edge import ElevatedEdge
        from Models.elevated_vertex import ElevatedVertex
        from Models.Graphs.corridor import Corridor
        from Models.Graphs.maze_vertex import MazeVertex

        # 1. Build ScenarioConfig.
        params: Dict[str, Any] = data["parameters"]
        config = ScenarioConfig(
            alpha=params["alpha"],
            beta=params["beta"],
            k_max_towers=params["k_max_towers"],
            d0_reference_time=params["d0_reference_time"],
            initial_budget=params["initial_budget"],
            helicopter_speed=params["helicopter_speed"],
            helicopter_cost=params["helicopter_cost"],
            helicopter_max_uses=params["helicopter_max_uses"],
            max_simulation_time=params.get("max_simulation_time", 300.0),
        )

        # 2. Build ElevatedGraph (G_E).
        elevated_data: Dict[str, Any] = data["elevated_graph"]
        elevated_graph = ElevatedGraph()

        for v in elevated_data["vertices"]:
            raw_pos_type: str = v["pos_type"]
            norm_pos_type: str = (
                "TOWER_CANDIDATE" if raw_pos_type == "CANDIDATE" else raw_pos_type
            )
            elevated_graph.add_vertex(
                ElevatedVertex(
                    vertex_id=v["id"],
                    x=float(v["x"]),
                    y=float(v["y"]),
                    z=float(v.get("z", 0.0)),
                    pos_type=norm_pos_type,
                    surveillance_radius=float(v.get("surveillance_radius", 0.0)),
                )
            )

        for e in elevated_data["edges"]:
            if e.get("is_bridge", False):
                workers = int(
                    e.get("rebuild_workers", e.get("rebuild_workers_needed", 1))
                )
                max_res = int(e["max_resistance"])
                curr_res = int(e.get("current_resistance", max_res))
                bridge_obj = Bridge(
                    edge_id=e["id"],
                    u_id=e["u"],
                    v_id=e["v"],
                    walk_time=float(e["walk_time"]) if e.get("walk_time") is not None else None,
                    moto_time=float(e["moto_time"]) if e.get("moto_time") is not None else None,
                    max_resistance=max_res,
                    rebuild_time=float(e["rebuild_time"]),
                    rebuild_workers_needed=workers,
                )
                if curr_res < max_res:
                    bridge_obj._current_resistance = curr_res
                edge_obj: Any = bridge_obj
            else:
                edge_obj = ElevatedEdge(
                    edge_id=e["id"],
                    u_id=e["u"],
                    v_id=e["v"],
                    walk_time=float(e["walk_time"]) if e.get("walk_time") is not None else None,
                    moto_time=float(e["moto_time"]) if e.get("moto_time") is not None else None,
                )
            elevated_graph.add_edge(edge_obj)

        # 3. Build MazeGraph (G_M).
        maze_data: Dict[str, Any] = data["maze_graph"]
        entry_id: str = next(
            v["id"] for v in maze_data["vertices"] if v["vertex_type"] == "ENTRY"
        )
        exit_id: str = next(
            v["id"] for v in maze_data["vertices"] if v["vertex_type"] == "EXIT"
        )
        maze_graph = MazeGraph()

        for v in maze_data["vertices"]:
            raw_v_type: str = v["vertex_type"]
            norm_v_type: str = (
                "INTERSECTION" if raw_v_type == "NORMAL" else raw_v_type
            )
            maze_graph.add_vertex(
                MazeVertex(
                    vertex_id=v["id"],
                    x=float(v["x"]),
                    y=float(v["y"]),
                    vertex_type=norm_v_type,
                )
            )

        corridors_list = maze_data.get("corridors", maze_data.get("edges", []))
        for c in corridors_list:
            maze_graph.add_edge(
                Corridor(
                    edge_id=c["id"],
                    u_id=c["u"],
                    v_id=c["v"],
                    length=float(c["length"]),
                    speed=float(c["speed"]),
                )
            )

        # 4. Verify initial connectivity between maze entry and exit via PathFinder.
        path_finder = PathFinder()
        if not maze_graph.validate_initial_connectivity(path_finder):
            raise ValueError(
                f"Maze graph in '{file_path}' has no valid initial path from "
                f"entry '{entry_id}' to exit '{exit_id}'."
            )

        # 5. Build Convoy with official EnemyUnit stats (Tank=200/150, Truck=100/100, Robot=50/50).
        convoy_data: Dict[str, Any] = data["convoy"]
        enemy_units: List[Any] = []
        unit_specs = (
            ("TANK", "tank", int(convoy_data["tanks"])),
            ("TRUCK", "truck", int(convoy_data["trucks"])),
            ("ROBOT_SOLDIER", "robot", int(convoy_data["robot_soldiers"])),
        )
        for unit_type, prefix, count in unit_specs:
            for index in range(1, count + 1):
                enemy_units.append(
                    EnemyUnit(
                        unit_id=f"{prefix}_{index}",
                        unit_type=unit_type,
                    )
                )

        convoy = Convoy(units=enemy_units, current_vertex_id=entry_id)

        # 6. Assemble BudgetManager, EventQueue, MSTPlanner, and SimulationController.
        budget = BudgetManager(initial_budget=config.initial_budget)
        event_queue = EventQueue()
        mst_planner = MSTPlanner()

        return SimulationController(
            elevated_graph=elevated_graph,
            maze_graph=maze_graph,
            convoy=convoy,
            budget=budget,
            event_queue=event_queue,
            config=config,
            mst_planner=mst_planner,
            path_finder=path_finder,
            danger_calculator=DangerCalculator(),
        )
