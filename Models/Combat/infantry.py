"""Infantry soldier subclass for the human defense forces."""

from __future__ import annotations

from typing import Any, Final, List

from Models.Combat.soldier import Soldier


class Infantry(Soldier):
    """Short-range, fast-firing infantry soldier unit.

    Fixed domain statistics:
        - ``cost = 100``
        - ``damage = 10.0``
        - ``base_range = 5.0``
        - ``attack_frequency = 1.0`` attacks/second

    Targeting policy:
        Selects the single alive enemy in range with the lowest ``current_hp``,
        breaking ties by smallest lexicographical ``id``.
    """

    COST: Final[int] = 100
    DAMAGE: Final[float] = 10.0
    BASE_RANGE: Final[float] = 5.0
    ATTACK_FREQUENCY: Final[float] = 1.0

    def __init__(
        self,
        soldier_id: str,
        current_vertex_id: str,
        state: str = "IDLE_AT_BASE",
    ) -> None:
        """Initialize an Infantry soldier with fixed project statistics.

        Args:
            soldier_id: Unique, non-empty string identifier for the soldier.
            current_vertex_id: Non-empty string identifier of the soldier's
                current vertex in G_E.
            state: Initial operational state (defaults to ``'IDLE_AT_BASE'``).

        Raises:
            TypeError: If ``soldier_id``, ``current_vertex_id``, or ``state``
                is not a ``str``.
            ValueError: If identifiers are empty/whitespace or ``state`` is
                not a valid soldier state.

        Time Complexity:
            O(1).
        """
        super().__init__(
            soldier_id=soldier_id,
            cost=self.COST,
            damage=self.DAMAGE,
            base_range=self.BASE_RANGE,
            attack_frequency=self.ATTACK_FREQUENCY,
            current_vertex_id=current_vertex_id,
            state=state,
        )

    def select_targets(self, enemies_in_range: List[Any]) -> List[Any]:
        """Select the weakest alive enemy in range, breaking ties by ID.

        Filters ``enemies_in_range`` to alive units (``enemy.is_alive()``) and
        selects the single unit with minimum ``(enemy.current_hp, enemy.id)``.

        Args:
            enemies_in_range: List of enemy unit instances within effective
                firing range.

        Returns:
            Single-element list containing the chosen alive target, or an empty
            list if no alive enemies are in range.

        Raises:
            TypeError: If ``enemies_in_range`` is not a ``list``.

        Time Complexity:
            O(N), where N = len(enemies_in_range).

        Space Complexity:
            O(1) auxiliary space.
        """
        if not isinstance(enemies_in_range, list):
            raise TypeError("enemies_in_range must be a list.")

        target = min(
            (enemy for enemy in enemies_in_range if enemy.is_alive()),
            key=lambda enemy: (enemy.current_hp, enemy.id),
            default=None,
        )
        return [target] if target is not None else []
