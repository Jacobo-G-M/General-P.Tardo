"""Abstract base Soldier entity for the human defense forces."""

from __future__ import annotations

from abc import ABC, abstractmethod
import math
from typing import Any, Final, List, Optional


class Soldier(ABC):
    """Abstract base class representing a human defense soldier.

    Encapsulates combat statistics, operational state (at base, in transit, or
    stationed), current vertex location, attack cooldown tracking, and
    elevation-adjusted effective range calculation.
    """

    VALID_STATES: Final[frozenset[str]] = frozenset(
        {"IDLE_AT_BASE", "IN_TRANSIT", "STATIONED"}
    )
    _COOLDOWN_TOLERANCE: Final[float] = 1e-9

    def __init__(
        self,
        soldier_id: str,
        cost: int,
        damage: float,
        base_range: float,
        attack_frequency: float,
        current_vertex_id: str,
        state: str = "IDLE_AT_BASE",
        cooldown_timer: float = 0.0,
        last_attack_time: Optional[float] = None,
    ) -> None:
        """Initialize a Soldier with validated statistics and initial state.

        Args:
            soldier_id: Unique, non-empty string identifier for the soldier.
            cost: Strictly positive integer recruitment cost.
            damage: Strictly positive finite damage dealt per attack.
            base_range: Strictly positive finite base firing range.
            attack_frequency: Strictly positive finite attack rate (attacks/s).
            current_vertex_id: Non-empty string identifier of the soldier's
                current vertex in G_E.
            state: Initial operational state; must be one of
                ``'IDLE_AT_BASE'``, ``'IN_TRANSIT'``, or ``'STATIONED'``.
            cooldown_timer: Non-negative finite remaining cooldown in seconds
                (defaults to ``0.0``).
            last_attack_time: Optional non-negative finite timestamp of the
                most recent attack (defaults to ``None``).

        Raises:
            TypeError: If any argument has an incompatible type (booleans are
                rejected for numeric fields).
            ValueError: If string identifiers are empty, if ``state`` is
                invalid, or if numeric arguments violate positivity,
                non-negativity, or finiteness constraints.

        Time Complexity:
            O(1).
        """
        if not isinstance(soldier_id, str):
            raise TypeError("soldier_id must be a string.")
        if not soldier_id.strip():
            raise ValueError("soldier_id must be a non-empty string.")

        if isinstance(cost, bool) or not isinstance(cost, int):
            raise TypeError("cost must be an integer.")
        if cost <= 0:
            raise ValueError("cost must be strictly greater than 0.")

        for param_name, value in (
            ("damage", damage),
            ("base_range", base_range),
            ("attack_frequency", attack_frequency),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{param_name} must be a real number.")
            if not math.isfinite(value) or value <= 0.0:
                raise ValueError(
                    f"{param_name} must be a finite number strictly greater than 0."
                )

        if isinstance(cooldown_timer, bool) or not isinstance(
            cooldown_timer, (int, float)
        ):
            raise TypeError("cooldown_timer must be a real number.")
        if not math.isfinite(cooldown_timer) or cooldown_timer < 0.0:
            raise ValueError(
                "cooldown_timer must be a finite number greater than or equal to 0."
            )

        if last_attack_time is not None:
            if isinstance(last_attack_time, bool) or not isinstance(
                last_attack_time, (int, float)
            ):
                raise TypeError("last_attack_time must be a real number or None.")
            if not math.isfinite(last_attack_time) or last_attack_time < 0.0:
                raise ValueError(
                    "last_attack_time must be a finite number greater than or equal to 0."
                )

        self._id: str = soldier_id
        self._cost: int = cost
        self._damage: float = float(damage)
        self._base_range: float = float(base_range)
        self._attack_frequency: float = float(attack_frequency)
        self._cooldown_timer: float = float(cooldown_timer)
        self._last_attack_time: Optional[float] = (
            float(last_attack_time) if last_attack_time is not None else None
        )
        # Validate and assign mutable operational attributes through setters.
        self._state: str = "IDLE_AT_BASE"
        self.state = state
        self._current_vertex_id: Optional[str] = None
        if not isinstance(current_vertex_id, str):
            raise TypeError("current_vertex_id must be a string.")
        if not current_vertex_id.strip():
            raise ValueError("current_vertex_id must be a non-empty string.")
        self.current_vertex_id = current_vertex_id

    @property
    def id(self) -> str:
        """Return the soldier's unique immutable string identifier.

        Time Complexity:
            O(1).
        """
        return self._id

    @property
    def cost(self) -> int:
        """Return the soldier's recruitment cost.

        Time Complexity:
            O(1).
        """
        return self._cost

    @property
    def damage(self) -> float:
        """Return the soldier's damage per attack.

        Time Complexity:
            O(1).
        """
        return self._damage

    @property
    def base_range(self) -> float:
        """Return the soldier's base firing range without elevation bonus.

        Time Complexity:
            O(1).
        """
        return self._base_range

    @property
    def attack_frequency(self) -> float:
        """Return the soldier's attack frequency in attacks per second.

        Time Complexity:
            O(1).
        """
        return self._attack_frequency

    @property
    def cooldown_timer(self) -> float:
        """Return the remaining cooldown time in seconds before the next attack.

        Time Complexity:
            O(1).
        """
        return self._cooldown_timer

    @property
    def state(self) -> str:
        """Return the soldier's current operational state.

        Time Complexity:
            O(1).
        """
        return self._state

    @state.setter
    def state(self, value: str) -> None:
        """Update the soldier's operational state after validating it.

        Args:
            value: One of ``'IDLE_AT_BASE'``, ``'IN_TRANSIT'``, or ``'STATIONED'``.

        Raises:
            TypeError: If ``value`` is not a ``str``.
            ValueError: If ``value`` is not a recognized soldier state.

        Time Complexity:
            O(1).
        """
        if not isinstance(value, str):
            raise TypeError("state must be a string.")
        if value not in self.VALID_STATES:
            allowed = ", ".join(sorted(self.VALID_STATES))
            raise ValueError(
                f"Invalid soldier state '{value}'. Must be one of: {allowed}."
            )
        self._state = value

    @property
    def current_vertex_id(self) -> Optional[str]:
        """Return the vertex ID where the soldier is located, or None in transit.

        Time Complexity:
            O(1).
        """
        return self._current_vertex_id

    @current_vertex_id.setter
    def current_vertex_id(self, value: Optional[str]) -> None:
        """Update the soldier's current vertex identifier after validating it.

        Args:
            value: Non-empty string identifier of a vertex in G_E, or None when
                removed from a vertex during active transit.

        Raises:
            TypeError: If ``value`` is neither ``None`` nor a ``str``.
            ValueError: If ``value`` is an empty or whitespace string.

        Time Complexity:
            O(1).
        """
        if value is None:
            self._current_vertex_id = None
            return
        if not isinstance(value, str):
            raise TypeError("current_vertex_id must be a string or None.")
        if not value.strip():
            raise ValueError("current_vertex_id must be a non-empty string.")
        self._current_vertex_id = value

    def get_id(self) -> str:
        """Return the soldier's unique immutable string identifier."""
        return self._id

    def get_specialty(self) -> str:
        """Return the uppercase specialty name (e.g., 'INFANTRY', 'SNIPER', 'ARTILLERY')."""
        return type(self).__name__.upper()

    def get_state(self) -> str:
        """Return the soldier's current operational state."""
        return self._state

    def set_state(self, value: str) -> None:
        """Update the soldier's operational state."""
        self.state = value

    def get_current_vertex_id(self) -> Optional[str]:
        """Return the current vertex ID, or None while in transit."""
        return self._current_vertex_id

    def set_current_vertex_id(self, value: Optional[str]) -> None:
        """Update the current vertex ID (or None while in transit)."""
        self.current_vertex_id = value

    @property
    def last_attack_time(self) -> Optional[float]:
        """Return the timestamp of the soldier's last attack, or ``None``.

        Time Complexity:
            O(1).
        """
        return self._last_attack_time

    def get_effective_range(self, beta: float, z: float) -> float:
        """Compute the elevation-adjusted effective firing range of the soldier.

        Applies the domain formula ``R_ef = R_base * (1.0 + beta * z)``.

        Args:
            beta: Non-negative finite elevation range bonus coefficient.
            z: Non-negative finite tower elevation coordinate.

        Returns:
            Effective firing range ``R_ef``.

        Raises:
            TypeError: If ``beta`` or ``z`` is not a real number.
            ValueError: If ``beta`` or ``z`` is not finite or is strictly less
                than zero.

        Time Complexity:
            O(1).
        """
        if isinstance(beta, bool) or not isinstance(beta, (int, float)):
            raise TypeError("beta must be a real number.")
        if not math.isfinite(beta) or beta < 0.0:
            raise ValueError("beta must be a finite number greater than or equal to 0.")

        if isinstance(z, bool) or not isinstance(z, (int, float)):
            raise TypeError("z must be a real number.")
        if not math.isfinite(z) or z < 0.0:
            raise ValueError("z must be a finite number greater than or equal to 0.")

        return self._base_range * (1.0 + float(beta) * float(z))

    def get_dps(self) -> float:
        """Compute the soldier's average damage per second: d_s * f_s.

        Returns:
            Damage rate (damage multiplied by attack frequency), used in
            corridor danger calculations.

        Time Complexity:
            O(1).
        """
        return self._damage * self._attack_frequency

    def can_attack(self, current_time: float) -> bool:
        """Return whether the soldier is eligible to attack at ``current_time``.

        A soldier may attack only when stationed at a tower
        (``_state == 'STATIONED'``; soldiers in base or in transit cannot
        attack) and its reload period ``1.0 / _attack_frequency`` has elapsed
        since ``_last_attack_time`` (with a ``1e-9`` floating-point tolerance).

        Args:
            current_time: Non-negative finite current simulation timestamp in
                seconds.

        Returns:
            ``True`` if the soldier is stationed and ready to fire at
            ``current_time``, ``False`` otherwise.

        Raises:
            TypeError: If ``current_time`` is not a real number.
            ValueError: If ``current_time`` is not finite or is negative.

        Time Complexity:
            O(1).
        """
        if isinstance(current_time, bool) or not isinstance(
            current_time, (int, float)
        ):
            raise TypeError("current_time must be a real number.")
        if not math.isfinite(current_time) or current_time < 0.0:
            raise ValueError(
                "current_time must be a finite number greater than or equal to 0."
            )

        if self._state != "STATIONED":
            return False

        if self._last_attack_time is None:
            return True

        now = float(current_time)
        if now < self._last_attack_time:
            return False

        reload_period = 1.0 / self._attack_frequency
        return (now - self._last_attack_time) >= reload_period - self._COOLDOWN_TOLERANCE

    def mark_arrived_at_tower(self, vertex_id: str) -> None:
        """Transition the soldier to ``'STATIONED'`` at the given tower vertex.

        Updates ``_current_vertex_id``, sets ``_state`` to ``'STATIONED'``,
        and clears cooldown state (``_cooldown_timer = 0.0`` and
        ``_last_attack_time = None``) so the soldier can fire on the next
        combat tick.

        Args:
            vertex_id: Non-empty string identifier of the destination tower
                vertex in G_E.

        Raises:
            TypeError: If ``vertex_id`` is not a ``str``.
            ValueError: If ``vertex_id`` is empty or whitespace.

        Time Complexity:
            O(1).
        """
        # Validate and assign vertex_id first to preserve atomicity on failure.
        self.current_vertex_id = vertex_id
        self._state = "STATIONED"
        self._cooldown_timer = 0.0
        self._last_attack_time = None

    @abstractmethod
    def select_targets(self, enemies_in_range: List[Any]) -> List[Any]:
        """Select enemy targets to strike from the units currently within range.

        Concrete subclasses implement their domain-specific targeting policy:
        ``Infantry`` and ``Sniper`` select the single alive unit with the
        lowest ``current_hp`` (breaking ties by smallest lexicographical ID),
        whereas ``Artillery`` selects all alive units within range.

        Args:
            enemies_in_range: List of enemy unit instances located within this
                soldier's effective firing range.

        Returns:
            List of selected alive enemy units to receive damage.
        """

    def execute_attack(
        self,
        enemies_in_range: List[Any],
        current_time: float,
    ) -> int:
        """Execute an attack against eligible targets in range at ``current_time``.

        Follows the combat protocol:
            1. If ``not self.can_attack(current_time)``, returns ``0``.
            2. Selects targets via ``self.select_targets(enemies_in_range)``.
            3. If no alive targets are selected, returns ``0`` without firing
               or consuming reload cooldown.
            4. Deals ``_damage`` to each alive target via ``enemy.take_damage``;
               whenever a target dies, accumulates ``enemy.claim_reward()``.
            5. Records ``_last_attack_time = current_time`` and returns the
               total integer reward earned.

        Args:
            enemies_in_range: List of enemy units currently within effective
                firing range.
            current_time: Non-negative finite simulation timestamp in seconds.

        Returns:
            Total integer reward earned from enemy units destroyed by this
            attack (``0`` if no attack occurred or no enemy was destroyed).

        Raises:
            TypeError: If ``enemies_in_range`` is not a ``list`` or if
                ``current_time`` is not a real number.
            ValueError: If ``current_time`` is negative or not finite.
            AttributeError: If a selected target does not expose ``is_alive``.

        Time Complexity:
            O(T_select + |K|), where T_select is the cost of
            ``select_targets(enemies_in_range)`` (typically O(N) for N units in
            range) and |K| <= N is the number of selected targets.
        """
        if not isinstance(enemies_in_range, list):
            raise TypeError("enemies_in_range must be a list.")

        if not self.can_attack(current_time):
            return 0

        targets = self.select_targets(enemies_in_range)
        if not targets:
            return 0

        alive_targets = [
            enemy for enemy in targets if self._is_enemy_alive(enemy)
        ]
        if not alive_targets:
            return 0

        total_reward: int = 0
        for enemy in alive_targets:
            # Guard against duplicate target references so dead units are never hit again.
            if not self._is_enemy_alive(enemy):
                continue
            enemy.take_damage(self._damage)
            if not self._is_enemy_alive(enemy):
                total_reward += int(enemy.claim_reward())

        self._last_attack_time = float(current_time)
        return total_reward

    @staticmethod
    def _is_enemy_alive(enemy: Any) -> bool:
        """Check whether an enemy unit is currently alive.

        Time Complexity:
            O(1).
        """
        is_alive_attr = getattr(enemy, "is_alive", None)
        if callable(is_alive_attr):
            return bool(is_alive_attr())
        if hasattr(enemy, "is_alive"):
            return bool(enemy.is_alive)
        raise AttributeError(
            "Enemy object must expose a callable 'is_alive()' or 'is_alive' attribute."
        )
