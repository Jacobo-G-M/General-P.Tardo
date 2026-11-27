"""Scenario configuration parameters model."""

from __future__ import annotations

import math


class ScenarioConfig:
    """Stores configurable scenario parameters for planning, combat, and transport.

    Range and finiteness validation of all parameters is performed centrally by
    validate_parameters(), while property setters enforce numeric types.

    Attributes:
        _alpha: Coefficient converting estimated danger into time penalty (>= 0).
        _beta: Tower height multiplier for effective soldier range (>= 0).
        _k_max_towers: Maximum number of towers selectable in defense planning (> 0).
        _d0_reference_time: Reference time D0 for tower scoring (> 0).
        _max_simulation_time: Simulation time limit in seconds (default 300.0, > 0).
        _initial_budget: Starting monetary budget (>= 0).
        _helicopter_speed: Constant helicopter flight speed (> 0).
        _helicopter_cost: Fixed monetary cost per helicopter flight (>= 0).
        _helicopter_max_uses: Maximum number of helicopter flights allowed (>= 0).
    """

    def __init__(
        self,
        alpha: float,
        beta: float,
        k_max_towers: int,
        d0_reference_time: float,
        initial_budget: int,
        helicopter_speed: float,
        helicopter_cost: int,
        helicopter_max_uses: int,
        max_simulation_time: float = 300.0,
    ) -> None:
        """Initialize the scenario configuration with all domain parameters."""
        self.alpha = alpha
        self.beta = beta
        self.k_max_towers = k_max_towers
        self.d0_reference_time = d0_reference_time
        self.max_simulation_time = max_simulation_time
        self.initial_budget = initial_budget
        self.helicopter_speed = helicopter_speed
        self.helicopter_cost = helicopter_cost
        self.helicopter_max_uses = helicopter_max_uses

    @property
    def alpha(self) -> float:
        """Return the danger-to-time penalty coefficient alpha."""
        return self._alpha

    @alpha.setter
    def alpha(self, value: float) -> None:
        """Set the danger-to-time penalty coefficient alpha."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("alpha must be a numeric value.")
        self._alpha = float(value)

    @property
    def beta(self) -> float:
        """Return the tower height range bonus coefficient beta."""
        return self._beta

    @beta.setter
    def beta(self, value: float) -> None:
        """Set the tower height range bonus coefficient beta."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("beta must be a numeric value.")
        self._beta = float(value)

    @property
    def k_max_towers(self) -> int:
        """Return the maximum number of towers K allowed during planning."""
        return self._k_max_towers

    @k_max_towers.setter
    def k_max_towers(self, value: int) -> None:
        """Set the maximum number of towers K."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError("k_max_towers must be an integer.")
        self._k_max_towers = value

    @property
    def d0_reference_time(self) -> float:
        """Return the positive reference time D0 used for tower scoring."""
        return self._d0_reference_time

    @d0_reference_time.setter
    def d0_reference_time(self, value: float) -> None:
        """Set the reference time D0."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("d0_reference_time must be a numeric value.")
        self._d0_reference_time = float(value)

    @property
    def max_simulation_time(self) -> float:
        """Return the maximum logical simulation duration in seconds."""
        return self._max_simulation_time

    @max_simulation_time.setter
    def max_simulation_time(self, value: float) -> None:
        """Set the maximum logical simulation duration in seconds."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("max_simulation_time must be a numeric value.")
        self._max_simulation_time = float(value)

    @property
    def initial_budget(self) -> int:
        """Return the initial monetary budget for the scenario."""
        return self._initial_budget

    @initial_budget.setter
    def initial_budget(self, value: int) -> None:
        """Set the initial monetary budget."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError("initial_budget must be an integer.")
        self._initial_budget = value

    @property
    def helicopter_speed(self) -> float:
        """Return the constant flight speed of helicopters."""
        return self._helicopter_speed

    @helicopter_speed.setter
    def helicopter_speed(self, value: float) -> None:
        """Set the constant flight speed of helicopters."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("helicopter_speed must be a numeric value.")
        self._helicopter_speed = float(value)

    @property
    def helicopter_cost(self) -> int:
        """Return the fixed monetary cost per helicopter flight."""
        return self._helicopter_cost

    @helicopter_cost.setter
    def helicopter_cost(self, value: int) -> None:
        """Set the fixed monetary cost per helicopter flight."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError("helicopter_cost must be an integer.")
        self._helicopter_cost = value

    @property
    def helicopter_max_uses(self) -> int:
        """Return the maximum number of helicopter uses allowed in the scenario."""
        return self._helicopter_max_uses

    @helicopter_max_uses.setter
    def helicopter_max_uses(self, value: int) -> None:
        """Set the maximum number of helicopter uses allowed."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError("helicopter_max_uses must be an integer.")
        self._helicopter_max_uses = value

    def validate_parameters(self) -> bool:
        """Validate all scenario configuration parameters against project constraints.

        Checks finiteness and domain bounds for every parameter:
        - alpha >= 0, beta >= 0
        - k_max_towers > 0, d0_reference_time > 0, max_simulation_time > 0
        - initial_budget >= 0
        - helicopter_speed > 0, helicopter_cost >= 0, helicopter_max_uses >= 0

        Returns:
            True if all parameters are finite and satisfy project constraints;
            False otherwise.
        """
        float_fields = (
            self._alpha,
            self._beta,
            self._d0_reference_time,
            self._max_simulation_time,
            self._helicopter_speed,
        )
        if not all(
            isinstance(val, (int, float))
            and not isinstance(val, bool)
            and math.isfinite(val)
            for val in float_fields
        ):
            return False

        int_fields = (
            self._k_max_towers,
            self._initial_budget,
            self._helicopter_cost,
            self._helicopter_max_uses,
        )
        if not all(
            isinstance(val, int) and not isinstance(val, bool) for val in int_fields
        ):
            return False

        return (
            self._alpha >= 0.0
            and self._beta >= 0.0
            and self._k_max_towers > 0
            and self._d0_reference_time > 0.0
            and self._max_simulation_time > 0.0
            and self._initial_budget >= 0
            and self._helicopter_speed > 0.0
            and self._helicopter_cost >= 0
            and self._helicopter_max_uses >= 0
        )
