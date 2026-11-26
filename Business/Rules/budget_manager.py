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

    def get_available_budget(self) -> int:
        """Return the unreserved monetary balance currently available for new operations.

        Returns:
            Available funds computed as total_budget - reserved_budget.
        """
        return self._total_budget - self._reserved_budget

    def can_afford(self, amount: int) -> bool:
        """Check whether the available budget can cover a non-negative expense.

        Prevents any operation that would produce a negative available balance.

        Args:
            amount: Monetary amount to check (must be a non-negative integer).

        Returns:
            True if available budget is greater than or equal to amount; False otherwise.

        Raises:
            ValueError: If amount is not a non-negative integer.
        """
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            raise ValueError("amount must be a non-negative integer.")
        return self.get_available_budget() >= amount

    def reserve_funds(self, amount: int) -> bool:
        """Reserve funds from the available balance for a pending operation.

        Args:
            amount: Monetary amount to reserve (must be a non-negative integer).

        Returns:
            True if the funds were reserved; False without modifying state if insufficient.

        Raises:
            ValueError: If amount is not a non-negative integer.
        """
        if not self.can_afford(amount):
            return False
        self._reserved_budget += amount
        return True

    def commit_expense(self, amount: int, from_reserved: bool = False) -> bool:
        """Deduct a confirmed expense from either reserved or available funds.

        Args:
            amount: Monetary amount to spend (must be a non-negative integer).
            from_reserved: If True, deducts from both reserved_budget and total_budget;
                if False, deducts from unreserved available funds in total_budget.

        Returns:
            True if the expense succeeded; False without modifying balances otherwise.

        Raises:
            ValueError: If amount is not a non-negative integer.
        """
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            raise ValueError("amount must be a non-negative integer.")

        if from_reserved:
            if self._reserved_budget >= amount and self._total_budget >= amount:
                self._reserved_budget -= amount
                self._total_budget -= amount
                return True
            return False

        if self.can_afford(amount):
            self._total_budget -= amount
            return True
        return False

    def add_reward(self, amount: int) -> None:
        """Add a combat reward from a destroyed enemy machine to total_budget.

        Args:
            amount: Non-negative reward value to credit.

        Raises:
            ValueError: If amount is not a non-negative integer.
        """
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            raise ValueError("amount must be a non-negative integer.")
        self._total_budget += amount