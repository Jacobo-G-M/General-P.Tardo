"""Artillery soldier subclass for the human defense forces."""

from __future__ import annotations

from typing import Any, Final, List

from Models.Combat.soldier import Soldier


class Artillery(Soldier):
    """Area-of-effect, high-damage artillery soldier unit.

    Fixed domain statistics:
        - ``cost = 500``
        - ``damage = 100.0``
        - ``base_range = 15.0``
        - ``attack_frequency = 0.2`` attacks/second

    Targeting policy:
        Strikes ALL alive enemy units currently within effective range,
        returned in ascending lexicographical order of their ``id`` for
        deterministic processing.
    """

    COST: Final[int] = 500
    DAMAGE: Final[float] = 100.0
    BASE_RANGE: Final[float] = 15.0
    ATTACK_FREQUENCY: Final[float] = 0.2

    def __init__(
        self,
        soldier_id: str,
        current_vertex_id: str,
        state: str = "IDLE_AT_BASE",
    ) -> None:
        """Initialize an Artillery soldier with fixed project statistics.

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
        """Select all alive enemies in range, sorted lexicographically by ID.

        Filters ``enemies_in_range`` to units where ``enemy.is_alive()`` is
        ``True`` and sorts them in ascending lexicographical order of
        ``enemy.id``.

        Args:
            enemies_in_range: List of enemy unit instances within effective
                firing range.

        Returns:
            New list containing every alive enemy in range ordered by ``id``
            (empty list if no alive enemies are in range).

        Raises:
            TypeError: If ``enemies_in_range`` is not a ``list``.

        Time Complexity:
            O(N + K log K), where N = len(enemies_in_range) and K <= N is the
            number of alive enemies (O(N log N) worst case).

        Space Complexity:
            O(K) for the returned list of alive targets.
        """
        if not isinstance(enemies_in_range, list):
            raise TypeError("enemies_in_range must be a list.")

        alive_enemies = [enemy for enemy in enemies_in_range if enemy.is_alive()]
        alive_enemies.sort(key=lambda enemy: enemy.id)
        return alive_enemies
