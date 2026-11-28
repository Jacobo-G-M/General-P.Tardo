"""Concrete bridge class with dynamic durability and reconstruction in G_E."""

import math
from typing import Optional

from Models.elevated_edge import ElevatedEdge


class Bridge(ElevatedEdge):
    """Dynamic bridge connection within the human elevated network G_E.

    Extends ``ElevatedEdge`` with structural resistance and timed
    reconstruction:
    - Each motorcycle that finishes crossing reduces ``_current_resistance``
      by 1 regardless of carrying 1 or 2 soldiers.
    - Walking soldiers do not wear down bridge resistance.
    - When ``_current_resistance`` reaches 0, the bridge collapses
      (``_enabled = False``), stops participating in new route searches, keeps
      all structural data intact, and begins timed reconstruction.
    - Once ``_rebuild_timer`` reaches 0, the bridge restores
      ``_current_resistance = _max_resistance`` and becomes enabled again.
    """

    _TIMER_EPSILON: float = 1e-9

    def __init__(
        self,
        edge_id: str,
        u_id: str,
        v_id: str,
        walk_time: Optional[float],
        moto_time: Optional[float],
        max_resistance: int,
        rebuild_time: float,
        rebuild_workers_needed: int = 1,
        enabled: bool = True,
    ) -> None:
        """Initialize a bridge with resistance and reconstruction parameters.

        Args:
            edge_id: Unique, non-empty immutable string identifier.
            u_id: Non-empty string identifier of the first endpoint vertex.
            v_id: Non-empty string identifier of the second endpoint vertex.
            walk_time: Positive finite travel time on foot in seconds, or None.
            moto_time: Positive finite travel time by motorcycle in seconds,
                or None.
            max_resistance: Strictly positive integer resistance (> 0).
            rebuild_time: Strictly positive finite reconstruction duration in
                seconds (> 0).
            rebuild_workers_needed: Strictly positive integer number of workers
                required to rebuild the bridge (> 0). Defaults to 1.
            enabled: Initial availability state of the bridge. Defaults to True.

        Raises:
            TypeError: If any argument has an invalid type.
            ValueError: If any numeric parameter is non-finite or <= 0, or if
                inherited ElevatedEdge/Edge invariants are violated.
        """
        super().__init__(
            edge_id,
            u_id,
            v_id,
            walk_time=walk_time,
            moto_time=moto_time,
            enabled=enabled,
        )

        self._max_resistance: int = self._validate_positive_int(
            max_resistance, "max_resistance"
        )
        self._current_resistance: int = self._max_resistance
        self._rebuild_time: float = self._validate_positive_float(
            rebuild_time, "rebuild_time"
        )
        self._rebuild_workers_needed: int = self._validate_positive_int(
            rebuild_workers_needed, "rebuild_workers_needed"
        )
        self._under_reconstruction: bool = False
        self._rebuild_timer: float = 0.0

    # -------------------------------------------------------------------------
    # Getters and Setters
    # -------------------------------------------------------------------------

    @property
    def max_resistance(self) -> int:
        """Return the maximum integer resistance of the bridge."""
        return self._max_resistance

    @max_resistance.setter
    def max_resistance(self, value: int) -> None:
        """Update max_resistance (> 0) and clamp current_resistance if needed."""
        validated = self._validate_positive_int(value, "max_resistance")
        self._max_resistance = validated
        if self._current_resistance > validated:
            self._current_resistance = validated

    @property
    def current_resistance(self) -> int:
        """Return the current remaining resistance of the bridge.

        Read-only property: transitions are managed via
        ``register_moto_crossing``, ``destroy``, and ``update_reconstruction``
        to preserve consistency with ``enabled`` and ``under_reconstruction``.
        """
        return self._current_resistance

    @property
    def rebuild_time(self) -> float:
        """Return the configured reconstruction duration in seconds."""
        return self._rebuild_time

    @rebuild_time.setter
    def rebuild_time(self, value: float) -> None:
        """Update the reconstruction duration after validating finite > 0."""
        self._rebuild_time = self._validate_positive_float(
            value, "rebuild_time"
        )

    @property
    def rebuild_workers_needed(self) -> int:
        """Return the number of workers required for bridge reconstruction."""
        return self._rebuild_workers_needed

    @rebuild_workers_needed.setter
    def rebuild_workers_needed(self, value: int) -> None:
        """Update rebuild_workers_needed after validating strict int > 0."""
        self._rebuild_workers_needed = self._validate_positive_int(
            value, "rebuild_workers_needed"
        )

    @property
    def under_reconstruction(self) -> bool:
        """Return True if the bridge is currently being reconstructed.

        Read-only property: managed via ``start_reconstruction`` and
        ``update_reconstruction``.
        """
        return self._under_reconstruction

    @property
    def rebuild_timer(self) -> float:
        """Return remaining reconstruction time in seconds.

        Read-only property: managed via ``start_reconstruction`` and
        ``update_reconstruction``.
        """
        return self._rebuild_timer

    def _validate_positive_int(self, value: int, field_name: str) -> int:
        """Validate that an attribute is a strict integer greater than zero."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(
                f"Attribute '{field_name}' must be an integer value."
            )
        if value <= 0:
            raise ValueError(
                f"Attribute '{field_name}' must be a positive integer (> 0)."
            )
        return value

    def _validate_positive_float(self, value: float, field_name: str) -> float:
        """Validate that an attribute is a finite number greater than zero."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(
                f"Attribute '{field_name}' must be a numeric value "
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

    def _validate_non_negative_dt(self, dt: float) -> float:
        """Validate that a simulation time step dt is finite and >= 0."""
        if isinstance(dt, bool) or not isinstance(dt, (int, float)):
            raise TypeError(
                "Argument 'dt' must be a numeric value (int or float)."
            )
        delta = float(dt)
        if not math.isfinite(delta):
            raise ValueError("Argument 'dt' must be a finite number.")
        if delta < 0.0:
            raise ValueError("Argument 'dt' must be non-negative (>= 0).")
        return delta

    # =========================================================================
    # Methods
    # =========================================================================

    def register_moto_crossing(self) -> bool:
        """Register one completed motorcycle crossing across this bridge.

        Decrements ``_current_resistance`` by 1 regardless of how many soldiers
        (1 or 2) rode the motorcycle. If resistance reaches 0, collapses the
        bridge by invoking ``destroy()`` and returns True.

        If the bridge was already destroyed (e.g., when a second motorcycle
        that started crossing before collapse finishes afterward), resistance
        is kept at 0, ongoing reconstruction progress is preserved, and False
        is returned.

        Returns:
            True if this crossing caused the bridge to collapse; False
            otherwise.

        Time Complexity:
            O(1)
        """
        if not self._enabled or self._current_resistance <= 0:
            return False

        self._current_resistance -= 1
        if self._current_resistance <= 0:
            self.destroy()
            return True
        return False

    def destroy(self) -> None:
        """Collapse the bridge, disabling new crossings while retaining data.

        Sets ``_current_resistance`` to 0, disables the edge (``_enabled =
        False``) so it is excluded from subsequent path searches, preserves
        all structural attributes (endpoints, ID, travel times, resistance
        configuration), and triggers reconstruction via
        ``start_reconstruction()``.

        Time Complexity:
            O(1)
        """
        self._current_resistance = 0
        self._enabled = False
        self.start_reconstruction()

    def start_reconstruction(self) -> None:
        """Begin or restart the timed reconstruction process for this bridge.

        Ensures the edge remains disabled during repair, activates
        ``_under_reconstruction``, and resets ``_rebuild_timer`` to
        ``_rebuild_time`` seconds.

        Time Complexity:
            O(1)
        """
        self._enabled = False
        self._under_reconstruction = True
        self._rebuild_timer = self._rebuild_time

    def update_reconstruction(self, dt: float) -> bool:
        """Advance bridge reconstruction by dt logical seconds.

        Decrements ``_rebuild_timer`` by ``dt`` while ``_under_reconstruction``
        is True. When the timer reaches 0 (within floating-point tolerance),
        restores ``_current_resistance`` to ``_max_resistance``, re-enables
        the bridge (``_enabled = True``), clears reconstruction state, and
        returns True to notify the simulation that connectivity was restored.

        Args:
            dt: Non-negative finite elapsed simulation time in seconds.

        Returns:
            True if reconstruction finished during this step and the bridge
            is enabled again; False if it is still rebuilding or was not under
            reconstruction.

        Raises:
            TypeError: If dt is a boolean or not numeric.
            ValueError: If dt is negative, NaN, or infinite.

        Time Complexity:
            O(1)
        """
        delta = self._validate_non_negative_dt(dt)
        if not self._under_reconstruction:
            return False

        self._rebuild_timer -= delta
        if self._rebuild_timer <= self._TIMER_EPSILON:
            self._current_resistance = self._max_resistance
            self._enabled = True
            self._under_reconstruction = False
            self._rebuild_timer = 0.0
            return True
        return False
