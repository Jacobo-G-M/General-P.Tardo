"""Budget management for soldier purchases, helicopter flights, and combat rewards."""

from __future__ import annotations


class BudgetManager:
    """Manages total, reserved, and available funds without allowing negative balances.

    Attributes:
        _total_budget: Total accumulated monetary balance (>= 0).
        _reserved_budget: Portion of total_budget currently reserved (0 <= reserved <= total).
    """

    def __init__(self, initial_budget: int, reserved_budget: int = 0) -> None:
        """Initialize the budget manager with non-negative total and reserved balances.

        Args:
            initial_budget: Starting total budget defined by the scenario (>= 0).
            reserved_budget: Initial reserved budget (defaults to 0).
        """
        self._reserved_budget: int = 0
        self.total_budget = initial_budget
        self.reserved_budget = reserved_budget

    @property
    def total_budget(self) -> int:
        """Return the total monetary budget (available + reserved)."""
        return self._total_budget

    @total_budget.setter
    def total_budget(self, value: int) -> None:
        """Set the total monetary budget (must be >= 0 and >= reserved_budget)."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("total_budget must be a non-negative integer.")
        if value < self._reserved_budget:
            raise ValueError("total_budget cannot be smaller than reserved_budget.")
        self._total_budget = value

    @property
    def reserved_budget(self) -> int:
        """Return the amount of budget currently reserved for pending operations."""
        return self._reserved_budget

    @reserved_budget.setter
    def reserved_budget(self, value: int) -> None:
        """Set the reserved budget (must be between 0 and total_budget)."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("reserved_budget must be a non-negative integer.")
        if hasattr(self, "_total_budget") and value > self._total_budget:
            raise ValueError("reserved_budget cannot exceed total_budget.")
        self._reserved_budget = value
