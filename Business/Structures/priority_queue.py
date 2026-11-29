"""Custom binary Min-Heap priority queue built from scratch without heapq."""

import math
from typing import Any, List, Tuple, Union

TieBreaker = Union[str, int, float, Tuple[Any, ...]]


class PriorityQueue:
    """Binary Min-Heap priority queue implemented from scratch using a list.

    Each entry is stored as a 3-tuple ``(priority, tie_breaker, item)`` and
    ordered strictly by ``(priority, tie_breaker)`` in ascending order:
    smaller numeric priorities are dequeued first, and equal priorities are
    resolved deterministically via ``tie_breaker`` (strings for lexicographical
    ID order, integers, or composite tuples such as ``(event_rank, event_id)``).

    Used across the simulation by:
    - ``MSTPlanner`` (Prim's algorithm for the defense MST).
    - ``PathFinder`` (Dijkstra's shortest-path algorithm in G_E and G_M).
    - ``EventQueue`` (chronological scheduling of simulation events).
    """

    def __init__(self) -> None:
        """Initialize an empty binary Min-Heap."""
        self._heap: List[Tuple[float, TieBreaker, Any]] = []

    # -------------------------------------------------------------------------
    # Getters and Setters
    # -------------------------------------------------------------------------

    @property
    def heap(self) -> List[Tuple[float, TieBreaker, Any]]:
        """Return a shallow copy of the underlying heap array.

        Read-only property: direct external mutation is disallowed so the
        binary Min-Heap invariant is only managed through ``push`` and ``pop``.
        """
        return list(self._heap)

    # =========================================================================
    # Methods
    # =========================================================================

    def push(self, priority: float, tie_breaker: TieBreaker, item: Any) -> None:
        """Insert an item into the Min-Heap with a priority and tie-breaker.

        Args:
            priority: Finite numeric priority (smaller values dequeue first).
            tie_breaker: Deterministic comparable key used when priorities are
                equal. Accepts ``str`` (lexicographical tie-breaking), ``int``,
                finite ``float``, or a ``tuple`` of those types, provided all
                entries in the same queue remain mutually comparable.
            item: Arbitrary payload object associated with the entry.

        Raises:
            TypeError: If priority is not numeric (or is bool), if tie_breaker
                is not a supported comparable key, or if tie_breaker cannot be
                compared with existing tie-breakers in the queue.
            ValueError: If priority or a float inside tie_breaker is NaN or
                infinite.

        Time Complexity:
            O(log n), where n is the number of elements currently in the heap.
        """
        if isinstance(priority, bool) or not isinstance(priority, (int, float)):
            raise TypeError(
                "Argument 'priority' must be a numeric value (int or float)."
            )
        numeric_priority = float(priority)
        if not math.isfinite(numeric_priority):
            raise ValueError("Argument 'priority' must be a finite number.")

        self._validate_tie_breaker(tie_breaker)

        self._heap.append((numeric_priority, tie_breaker, item))
        self._sift_up(len(self._heap) - 1)

    def pop(self) -> Any:
        """Remove and return the item with the smallest (priority, tie_breaker).

        Returns:
            The payload ``item`` of the minimum-priority entry.

        Raises:
            IndexError: If the priority queue is empty.

        Time Complexity:
            O(log n), where n is the number of elements currently in the heap.
        """
        if self.is_empty():
            raise IndexError("Cannot pop from an empty PriorityQueue.")

        min_item = self._heap[0][2]
        last_entry = self._heap.pop()
        if self._heap:
            self._heap[0] = last_entry
            self._sift_down(0)
        return min_item

    def is_empty(self) -> bool:
        """Return True if the priority queue contains no elements.

        Time Complexity:
            O(1)
        """
        return len(self._heap) == 0

    def size(self) -> int:
        """Return the current number of elements in the priority queue.

        Time Complexity:
            O(1)
        """
        return len(self._heap)

    def peek(self) -> Any:
        """Return the minimum-priority item without removing it from the heap.

        Auxiliary helper provided for components such as ``EventQueue`` that
        need to inspect the next scheduled element in O(1) time.

        Returns:
            The payload ``item`` currently at the root of the Min-Heap.

        Raises:
            IndexError: If the priority queue is empty.

        Time Complexity:
            O(1)
        """
        if self.is_empty():
            raise IndexError("Cannot peek into an empty PriorityQueue.")
        return self._heap[0][2]

    # -------------------------------------------------------------------------
    # Internal Min-Heap Helpers
    # -------------------------------------------------------------------------

    def _validate_tie_breaker(self, tie_breaker: TieBreaker) -> None:
        """Validate tie_breaker type, finiteness, and compatibility with heap.

        Ensures all entries currently in the heap share the same comparable
        key structure (e.g., all strings, all numbers, or all matching tuples)
        so comparisons never raise TypeError mid-heapify.

        Time Complexity:
            O(1) for scalar keys (or O(k) for tuples of length k).
        """
        new_schema = self._extract_tie_breaker_schema(tie_breaker)
        if self._heap:
            existing_schema = self._extract_tie_breaker_schema(self._heap[0][1])
            if new_schema != existing_schema:
                raise TypeError(
                    "Incompatible 'tie_breaker' type for this PriorityQueue: "
                    f"expected structure {existing_schema}, got {new_schema}."
                )

    def _extract_tie_breaker_schema(self, value: Any) -> Any:
        """Validate a tie-breaker component and return its comparable schema."""
        if isinstance(value, bool):
            raise TypeError(
                "Argument 'tie_breaker' cannot be a boolean value."
            )
        if isinstance(value, str):
            return "str"
        if isinstance(value, (int, float)):
            if not math.isfinite(float(value)):
                raise ValueError(
                    "Numeric values in 'tie_breaker' must be finite."
                )
            return "num"
        if isinstance(value, tuple):
            return tuple(
                self._extract_tie_breaker_schema(elem) for elem in value
            )
        raise TypeError(
            "Argument 'tie_breaker' must be a str, int, finite float, "
            "or a tuple of those types."
        )

    def _has_higher_priority(self, first_idx: int, second_idx: int) -> bool:
        """Compare two heap positions strictly by (priority, tie_breaker).

        Comparing only the first two tuple elements prevents Python from ever
        attempting to compare arbitrary payload ``item`` objects if both
        priority and tie_breaker happen to be equal.

        Time Complexity:
            O(1)
        """
        first_key = (self._heap[first_idx][0], self._heap[first_idx][1])
        second_key = (self._heap[second_idx][0], self._heap[second_idx][1])
        return first_key < second_key

    def _sift_up(self, index: int) -> None:
        """Restore the Min-Heap invariant upward starting from index.

        Time Complexity:
            O(log n)
        """
        while index > 0:
            parent_idx = (index - 1) // 2
            if self._has_higher_priority(index, parent_idx):
                self._heap[index], self._heap[parent_idx] = (
                    self._heap[parent_idx],
                    self._heap[index],
                )
                index = parent_idx
            else:
                break

    def _sift_down(self, index: int) -> None:
        """Restore the Min-Heap invariant downward starting from index.

        Time Complexity:
            O(log n)
        """
        heap_size = len(self._heap)
        while True:
            left_idx = 2 * index + 1
            right_idx = 2 * index + 2
            smallest_idx = index

            if left_idx < heap_size and self._has_higher_priority(
                left_idx, smallest_idx
            ):
                smallest_idx = left_idx
            if right_idx < heap_size and self._has_higher_priority(
                right_idx, smallest_idx
            ):
                smallest_idx = right_idx

            if smallest_idx != index:
                self._heap[index], self._heap[smallest_idx] = (
                    self._heap[smallest_idx],
                    self._heap[index],
                )
                index = smallest_idx
            else:
                break
