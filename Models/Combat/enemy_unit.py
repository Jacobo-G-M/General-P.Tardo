"""Enemy unit entity for the General P. Tardo convoy."""

from __future__ import annotations

import math
from types import MappingProxyType
from typing import Final, Mapping, Tuple


class EnemyUnit:
    """Represents a single enemy machine within the dictator's convoy.

    Supported unit types and fixed domain statistics:
        - ``'TANK'``: ``max_hp = 200.0``, ``reward = 150``
        - ``'TRUCK'``: ``max_hp = 100.0``, ``reward = 100``
        - ``'ROBOT_SOLDIER'``: ``max_hp = 50.0``, ``reward = 50``

    Once destroyed, an enemy unit no longer takes damage and yields its
    destruction reward at most once.
    """

    UNIT_SPECS: Final[Mapping[str, Tuple[float, int]]] = MappingProxyType(
        {
            "TANK": (200.0, 150),
            "TRUCK": (100.0, 100),
            "ROBOT_SOLDIER": (50.0, 50),
        }
    )

    def __init__(self, unit_id: str, unit_type: str) -> None:
        """Initialize an EnemyUnit with validated ID and official type stats.

        Args:
            unit_id: Unique, non-empty immutable string identifier for the unit.
            unit_type: Unit category; must be one of ``'TANK'``, ``'TRUCK'``,
                or ``'ROBOT_SOLDIER'``.

        Raises:
            TypeError: If ``unit_id`` or ``unit_type`` is not a ``str``.
            ValueError: If ``unit_id`` is empty/whitespace or ``unit_type`` is
                not a supported enemy unit type.

        Time Complexity:
            O(1).
        """
        if not isinstance(unit_id, str):
            raise TypeError("unit_id must be a string.")
        if not unit_id.strip():
            raise ValueError("unit_id must be a non-empty string.")

        if not isinstance(unit_type, str):
            raise TypeError("unit_type must be a string.")
        if unit_type not in self.UNIT_SPECS:
            allowed = ", ".join(sorted(self.UNIT_SPECS))
            raise ValueError(
                f"Invalid unit_type '{unit_type}'. Must be one of: {allowed}."
            )

        max_hp, reward = self.UNIT_SPECS[unit_type]
        self._id: str = unit_id
        self._unit_type: str = unit_type
        self._max_hp: float = max_hp
        self._current_hp: float = max_hp
        self._reward: int = reward
        self._alive: bool = True
        self._reward_claimed: bool = False

    @property
    def id(self) -> str:
        """Return the unit's unique immutable string identifier.

        Time Complexity:
            O(1).
        """
        return self._id

    @property
    def unit_type(self) -> str:
        """Return the unit type ('TANK', 'TRUCK', or 'ROBOT_SOLDIER').

        Time Complexity:
            O(1).
        """
        return self._unit_type

    @property
    def max_hp(self) -> float:
        """Return the unit's maximum hit points.

        Time Complexity:
            O(1).
        """
        return self._max_hp

    @property
    def current_hp(self) -> float:
        """Return the unit's remaining hit points (clamped at 0.0).

        Time Complexity:
            O(1).
        """
        return self._current_hp

    @property
    def reward(self) -> int:
        """Return the monetary reward granted upon destroying this unit.

        Time Complexity:
            O(1).
        """
        return self._reward

    @property
    def alive(self) -> bool:
        """Return whether the unit is currently alive.

        Time Complexity:
            O(1).
        """
        return self._alive

    @property
    def reward_claimed(self) -> bool:
        """Return whether this unit's destruction reward has already been claimed.

        Time Complexity:
            O(1).
        """
        return self._reward_claimed

    def take_damage(self, amount: float) -> bool:
        """Apply incoming damage to this enemy unit.

        If the unit is already dead or ``amount <= 0``, leaves the unit
        unchanged and returns ``False``. Otherwise subtracts ``amount`` from
        ``_current_hp`` (clamped to ``0.0``); if ``_current_hp`` reaches
        ``0.0``, marks ``_alive = False`` and returns ``True``.

        Args:
            amount: Finite real damage amount. Non-positive values are ignored.

        Returns:
            ``True`` if this hit killed the unit, ``False`` otherwise (survived,
            was already dead, or ``amount <= 0``).

        Raises:
            TypeError: If ``amount`` is not a real number (booleans rejected).
            ValueError: If ``amount`` is not finite (NaN or infinity).

        Time Complexity:
            O(1).
        """
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            raise TypeError("amount must be a real number.")
        if not math.isfinite(amount):
            raise ValueError("amount must be a finite real number.")

        if not self._alive or amount <= 0.0:
            return False

        self._current_hp = max(0.0, self._current_hp - float(amount))
        if self._current_hp <= 0.0:
            self._alive = False
            return True
        return False

    def is_alive(self) -> bool:
        """Return whether this enemy unit is still alive.

        Returns:
            ``True`` if the unit has not been destroyed, ``False`` otherwise.

        Time Complexity:
            O(1).
        """
        return self._alive

    def claim_reward(self) -> int:
        """Claim the destruction reward for this unit at most once.

        Enforces the domain rule that a destroyed machine yields its monetary
        reward exactly once: if the unit is dead (``not _alive``) and the
        reward has not yet been claimed (``not _reward_claimed``), marks
        ``_reward_claimed = True`` and returns ``_reward``; otherwise returns
        ``0``.

        Returns:
            The unit's integer reward on the first claim after destruction, or
            ``0`` if the unit is still alive or already claimed.

        Time Complexity:
            O(1).
        """
        if not self._alive and not self._reward_claimed:
            self._reward_claimed = True
            return self._reward
        return 0
