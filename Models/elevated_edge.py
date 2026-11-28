"""Concrete edge class representing paths and bridges in the elevated graph G_E."""

import math
from typing import FrozenSet, Optional

from Models.edge import Edge


class ElevatedEdge(Edge):
    """Concrete undirected connection within the human elevated network G_E.

    Extends ``Edge`` with mode-specific positive travel times for human units:
    - ``_walk_time``: Positive travel time in seconds on foot (``'WALK'``), or
      ``None`` if walking is not allowed on this connection.
    - ``_moto_time``: Positive travel time in seconds by motorcycle
      (``'MOTO'``), or ``None`` if motorcycles are not allowed.

    At least one travel mode must be configured with a strictly positive finite
    duration. ``Bridge`` extends this class with dynamic resistance and
    reconstruction behavior.
    """

    VALID_MODES: FrozenSet[str] = frozenset({"WALK", "MOTO"})

    def __init__(
        self,
        edge_id: str,
        u_id: str,
        v_id: str,
        walk_time: Optional[float] = None,
        moto_time: Optional[float] = None,
        enabled: bool = True,
    ) -> None:
        """Initialize an elevated graph edge with validated travel times.

        Args:
            edge_id: Unique, non-empty immutable string identifier.
            u_id: Non-empty string identifier of the first endpoint vertex.
            v_id: Non-empty string identifier of the second endpoint vertex.
            walk_time: Positive finite travel time in seconds on foot, or None
                if walking is disallowed.
            moto_time: Positive finite travel time in seconds by motorcycle, or
                None if motorcycles are disallowed.
            enabled: Initial availability state of the edge. Defaults to True.

        Raises:
            TypeError: If any argument has an invalid type.
            ValueError: If IDs are invalid, endpoints match, a provided time is
                non-finite or <= 0, or both walk_time and moto_time are None.
        """
        super().__init__(edge_id, u_id, v_id, enabled=enabled)

        validated_walk = self._validate_optional_positive_time(
            walk_time, "walk_time"
        )
        validated_moto = self._validate_optional_positive_time(
            moto_time, "moto_time"
        )

        if validated_walk is None and validated_moto is None:
            raise ValueError(
                "At least one travel mode ('walk_time' or 'moto_time') "
                "must be defined with a positive value."
            )

        self._walk_time: Optional[float] = validated_walk
        self._moto_time: Optional[float] = validated_moto

    # -------------------------------------------------------------------------
    # Getters and Setters
    # -------------------------------------------------------------------------

    @property
    def walk_time(self) -> Optional[float]:
        """Return the travel time on foot in seconds, or None if disallowed."""
        return self._walk_time

    @walk_time.setter
    def walk_time(self, value: Optional[float]) -> None:
        """Update walk_time while keeping at least one travel mode defined."""
        validated = self._validate_optional_positive_time(value, "walk_time")
        if validated is None and self._moto_time is None:
            raise ValueError(
                "Cannot disable 'walk_time' when 'moto_time' is also None: "
                "at least one travel mode must remain defined."
            )
        self._walk_time = validated

    @property
    def moto_time(self) -> Optional[float]:
        """Return the travel time by motorcycle in seconds, or None if disallowed."""
        return self._moto_time

    @moto_time.setter
    def moto_time(self, value: Optional[float]) -> None:
        """Update moto_time while keeping at least one travel mode defined."""
        validated = self._validate_optional_positive_time(value, "moto_time")
        if validated is None and self._walk_time is None:
            raise ValueError(
                "Cannot disable 'moto_time' when 'walk_time' is also None: "
                "at least one travel mode must remain defined."
            )
        self._moto_time = validated

    def _validate_optional_positive_time(
        self, value: Optional[float], field_name: str
    ) -> Optional[float]:
        """Validate that an optional travel time is None or a finite float > 0.

        Args:
            value: Candidate travel time or None.
            field_name: Attribute name used in error messages.

        Returns:
            None if value is None, otherwise the validated positive float.

        Raises:
            TypeError: If value is a boolean or neither None nor numeric.
            ValueError: If value is NaN, infinite, or <= 0.
        """
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(
                f"Attribute '{field_name}' must be None or a numeric value "
                "(int or float)."
            )
        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            raise ValueError(
                f"Attribute '{field_name}' must be a finite number."
            )
        if numeric_value <= 0.0:
            raise ValueError(
                f"Attribute '{field_name}' must be strictly positive (> 0)."
            )
        return numeric_value

    def _normalize_mode(self, mode: str) -> str:
        """Validate that mode is a string and return its uppercase form."""
        if not isinstance(mode, str):
            raise TypeError("Argument 'mode' must be a string.")
        return mode.strip().upper()

    # =========================================================================
    # Methods
    # =========================================================================

    def is_traversable(self, mode: str) -> bool:
        """Return True only if this edge is enabled and supports the given mode.

        Checks both structural availability (``self._enabled``) and whether the
        requested transport mode (``'WALK'`` or ``'MOTO'``, case-insensitive)
        has a positive travel time configured.

        Args:
            mode: Requested ground transport mode ('WALK' or 'MOTO').

        Returns:
            True if the edge is enabled and allows traversal in ``mode``;
            False otherwise (including unrecognized mode names).

        Raises:
            TypeError: If mode is not a string.

        Time Complexity:
            O(1)
        """
        normalized_mode = self._normalize_mode(mode)
        if not self._enabled:
            return False
        if normalized_mode == "WALK":
            return self._walk_time is not None and self._walk_time > 0.0
        if normalized_mode == "MOTO":
            return self._moto_time is not None and self._moto_time > 0.0
        return False

    def get_travel_time(self, mode: str) -> float:
        """Return the travel time in seconds for the requested transport mode.

        Preserves access to the configured travel time even when the edge is
        temporarily disabled (e.g., so units already crossing a collapsed
        bridge can finish their ongoing traversal and structural data remains
        intact for inspection and reconstruction).

        Args:
            mode: Requested ground transport mode ('WALK' or 'MOTO').

        Returns:
            Strictly positive travel time in seconds for ``mode``.

        Raises:
            TypeError: If mode is not a string.
            ValueError: If mode is invalid or not permitted on this edge.

        Time Complexity:
            O(1)
        """
        normalized_mode = self._normalize_mode(mode)
        if normalized_mode == "WALK":
            if self._walk_time is None:
                raise ValueError(
                    f"Transport mode 'WALK' is not allowed on edge '{self._id}'."
                )
            return self._walk_time
        if normalized_mode == "MOTO":
            if self._moto_time is None:
                raise ValueError(
                    f"Transport mode 'MOTO' is not allowed on edge '{self._id}'."
                )
            return self._moto_time

        allowed = ", ".join(sorted(self.VALID_MODES))
        raise ValueError(
            f"Invalid transport mode '{mode}'. Allowed modes: {allowed}."
        )
