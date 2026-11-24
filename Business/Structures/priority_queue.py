"""Custom binary Min-Heap priority queue built from scratch without heapq."""

import math
from typing import Any, List, Tuple


class PriorityQueue:
    """Binary Min-Heap priority queue implemented from scratch using a list.

    Each entry is stored as a 3-tuple ``(priority, tie_breaker, item)`` and
    ordered strictly by ``(priority, tie_breaker)`` in ascending order:
    smaller numeric priorities are dequeued first, and equal priorities are
    resolved deterministically via lexicographical comparison of
    ``tie_breaker``.

    Used across the simulation by:
    - ``MSTPlanner`` (Prim's algorithm for the defense MST).
    - ``PathFinder`` (Dijkstra's shortest-path algorithm in G_E and G_M).
    - ``EventQueue`` (chronological scheduling of simulation events).
    """

    def __init__(self) -> None:
        """Initialize an empty binary Min-Heap."""
        self._heap: List[Tuple[float, str, Any]] = []

    # -------------------------------------------------------------------------
    # Getters and Setters
    # -------------------------------------------------------------------------

    @property
    def heap(self) -> List[Tuple[float, str, Any]]:
        """Return a shallow copy of the underlying heap array.

        Read-only property: direct external mutation is disallowed so the
        binary Min-Heap invariant is only managed through ``push`` and ``pop``.
        """
        return list(self._heap)

    # =========================================================================
    # Methods
    # =========================================================================

    def push(self, priority: float, tie_breaker: str, item: Any) -> None:
        """Insert an item into the Min-Heap with a priority and tie-breaker.

        Args:
            priority: Finite numeric priority (smaller values dequeue first).
            tie_breaker: String key used for deterministic lexicographical
                tie-breaking when priorities are equal.
            item: Arbitrary payload object associated with the entry.

        Raises:
            TypeError: If priority is not numeric (or is bool) or tie_breaker
                is not a string.
            ValueError: If priority is NaN or infinite.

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
        if not isinstance(tie_breaker, str):
            raise TypeError("Argument 'tie_breaker' must be a string.")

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
