"""Concrete vertex class representing positions in the elevated graph G_E."""

import math
from typing import Any, FrozenSet, List, Optional

from Models.vertex import Vertex


class ElevatedVertex(Vertex):
    """Concrete spatial position within the human elevated network G_E.

    Extends ``Vertex`` with elevated-network invariants and state:
    - Coordinates ``(x, y)`` must be strictly positive finite numbers (> 0).
    - Height ``z`` (>= 0) scales effective attack range for soldiers stationed
      in towers via ``R_ef = R_base * (1 + beta * z)``.
    - Position type classifies each node as ``BASE``, ``TOWER_CANDIDATE``,
      ``TRANSIT``, ``HELIPAD``, or promoted ``TOWER``.
    - Surveillance radius ``R_v`` (>= 0) defines horizontal corridor coverage
      during defensive tower planning (independent of soldier weapon range).
    - Stationed soldiers track human units currently located at this vertex.
    """

    VALID_POS_TYPES: FrozenSet[str] = frozenset(
        {"BASE", "TOWER_CANDIDATE", "TRANSIT", "HELIPAD", "TOWER"}
    )

    def __init__(
        self,
        vertex_id: str,
        x: float,
        y: float,
        z: float = 0.0,
        pos_type: str = "TRANSIT",
        surveillance_radius: float = 0.0,
    ) -> None:
        """Initialize an elevated graph vertex with validated attributes.

        Args:
            vertex_id: Unique, non-empty immutable string identifier.
            x: Strictly positive finite horizontal coordinate (> 0).
            y: Strictly positive finite vertical coordinate (> 0).
            z: Non-negative finite elevation height (>= 0). Defaults to 0.0.
            pos_type: Position role ('BASE', 'TOWER_CANDIDATE', 'TRANSIT',
                'HELIPAD', or 'TOWER'). Case-insensitive; stored in uppercase.
            surveillance_radius: Non-negative finite surveillance radius R_v
                used during tower selection. Defaults to 0.0.

        Raises:
            TypeError: If any argument has an invalid type.
            ValueError: If coordinates are not > 0, z or surveillance_radius
                are negative/non-finite, or pos_type is not recognized.
        """
        super().__init__(vertex_id, x, y)
        self._z: float = self._validate_non_negative_float(z, "z")
        self._pos_type: str = self._validate_pos_type(pos_type)
        self._surveillance_radius: float = self._validate_non_negative_float(
            surveillance_radius, "surveillance_radius"
        )
        self._stationed_soldiers: List[Any] = []

    # -------------------------------------------------------------------------
    # Getters and Setters
    # -------------------------------------------------------------------------

    @property
    def z(self) -> float:
        """Return the elevation height z (>= 0) of this vertex."""
        return self._z

    @z.setter
    def z(self, value: float) -> None:
        """Update elevation height z after validating it is finite and >= 0."""
        self._z = self._validate_non_negative_float(value, "z")

    @property
    def pos_type(self) -> str:
        """Return the normalized uppercase position type of this vertex."""
        return self._pos_type

    @pos_type.setter
    def pos_type(self, value: str) -> None:
        """Update position type after validating against VALID_POS_TYPES."""
        self._pos_type = self._validate_pos_type(value)

    @property
    def surveillance_radius(self) -> float:
        """Return the horizontal surveillance radius R_v (>= 0)."""
        return self._surveillance_radius

    @surveillance_radius.setter
    def surveillance_radius(self, value: float) -> None:
        """Update surveillance radius R_v after validating finite and >= 0."""
        self._surveillance_radius = self._validate_non_negative_float(
            value, "surveillance_radius"
        )

    @property
    def stationed_soldiers(self) -> List[Any]:
        """Return a shallow copy of the soldiers currently stationed here.

        Read-only property: use ``add_soldier`` and ``remove_soldier`` to
        maintain duplicate prevention and soldier location consistency.
        """
        return list(self._stationed_soldiers)

    def _validate_coordinate(self, value: float, axis_name: str) -> float:
        """Validate that an elevated vertex coordinate is finite and > 0.

        Overrides ``Vertex._validate_coordinate`` to enforce the mandatory G_E
        rule requiring strictly positive finite coordinates on both creation
        and property updates.

        Args:
            value: Candidate coordinate value.
            axis_name: Axis label ('x' or 'y') for error messages.

        Returns:
            The validated strictly positive float coordinate.

        Raises:
            TypeError: If value is not numeric or is a boolean.
            ValueError: If value is not finite or <= 0.
        """
        coord = super()._validate_coordinate(value, axis_name)
        if coord <= 0.0:
            raise ValueError(
                f"ElevatedVertex coordinate '{axis_name}' must be strictly "
                "positive (> 0)."
            )
        return coord

    def _validate_non_negative_float(self, value: float, field_name: str) -> float:
        """Validate that a numeric attribute is finite and non-negative (>= 0)."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(
                f"Attribute '{field_name}' must be a numeric value (int or float)."
            )
        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            raise ValueError(
                f"Attribute '{field_name}' must be a finite number."
            )
        if numeric_value < 0.0:
            raise ValueError(
                f"Attribute '{field_name}' must be non-negative (>= 0)."
            )
        return numeric_value

    def _validate_pos_type(self, value: str) -> str:
        """Validate and normalize a G_E position type string."""
        if not isinstance(value, str):
            raise TypeError("Attribute 'pos_type' must be a string.")
        normalized = value.strip().upper()
        if normalized not in self.VALID_POS_TYPES:
            allowed = ", ".join(sorted(self.VALID_POS_TYPES))
            raise ValueError(
                f"Invalid pos_type '{value}'. Allowed values: {allowed}."
            )
        return normalized

    def _extract_soldier_id(self, soldier: Any) -> str:
        """Extract and validate the string identifier of a soldier object."""
        if soldier is None:
            raise TypeError("Argument 'soldier' cannot be None.")

        get_id_method = getattr(soldier, "get_id", None)
        if callable(get_id_method):
            soldier_id = get_id_method()
        elif hasattr(soldier, "id"):
            soldier_id = soldier.id
        elif hasattr(soldier, "_id"):
            soldier_id = soldier._id
        else:
            raise TypeError(
                "Argument 'soldier' must expose a soldier ID via "
                "'get_id()', 'id', or '_id'."
            )

        if not isinstance(soldier_id, str) or not soldier_id.strip():
            raise ValueError("Soldier ID must be a non-empty string.")
        return soldier_id

    def _get_soldier_vertex_id(self, soldier: Any) -> Optional[str]:
        """Read a soldier's current vertex ID if exposed by the object."""
        get_vertex_method = getattr(soldier, "get_current_vertex_id", None)
        if callable(get_vertex_method):
            return get_vertex_method()
        if hasattr(soldier, "current_vertex_id"):
            return soldier.current_vertex_id
        if hasattr(soldier, "_current_vertex_id"):
            return soldier._current_vertex_id
        return None

    def _set_soldier_vertex_id(
        self, soldier: Any, vertex_id: Optional[str]
    ) -> None:
        """Update a soldier's current vertex location if supported."""
        set_vertex_method = getattr(soldier, "set_current_vertex_id", None)
        if callable(set_vertex_method):
            set_vertex_method(vertex_id)
            return
        if hasattr(soldier, "current_vertex_id"):
            try:
                soldier.current_vertex_id = vertex_id
                return
            except AttributeError:
                pass
        if hasattr(soldier, "_current_vertex_id"):
            soldier._current_vertex_id = vertex_id

    # =========================================================================
    # Methods
    # =========================================================================

    def get_height(self) -> float:
        """Return the elevation height z of this vertex.

        Time Complexity:
            O(1)
        """
        return self._z

    def is_tower_candidate(self) -> bool:
        """Return True if this vertex is eligible as a tower candidate.

        Time Complexity:
            O(1)
        """
        return self._pos_type == "TOWER_CANDIDATE"

    def add_soldier(self, soldier: Any) -> bool:
        """Station a soldier at this vertex if not already present by ID.

        Prevents duplicate registration of the same soldier ID and updates the
        soldier's ``current_vertex_id`` to this vertex's ID when applicable.

        Args:
            soldier: Soldier instance to station at this vertex.

        Returns:
            True if the soldier was added; False if a soldier with the same ID
            is already stationed at this vertex.

        Raises:
            TypeError: If soldier is None or does not expose an identifier.
            ValueError: If the soldier's ID is not a non-empty string.

        Time Complexity:
            O(k), where k is the number of soldiers currently stationed here.
        """
        soldier_id = self._extract_soldier_id(soldier)
        for existing in self._stationed_soldiers:
            if self._extract_soldier_id(existing) == soldier_id:
                return False

        self._stationed_soldiers.append(soldier)
        self._set_soldier_vertex_id(soldier, self._id)
        return True

    def remove_soldier(self, soldier_id: str) -> Optional[Any]:
        """Remove and return the stationed soldier matching soldier_id.

        If the removed soldier's ``current_vertex_id`` still points to this
        vertex, it is cleared to ``None`` to uphold the consistency invariant
        that no unit occupies a position once removed for transit.

        Args:
            soldier_id: String identifier of the soldier to remove.

        Returns:
            The removed Soldier object, or None if no soldier with soldier_id
            is stationed at this vertex.

        Raises:
            TypeError: If soldier_id is not a string.

        Time Complexity:
            O(k), where k is the number of soldiers currently stationed here.
        """
        if not isinstance(soldier_id, str):
            raise TypeError("Argument 'soldier_id' must be a string.")

        for idx, existing in enumerate(self._stationed_soldiers):
            if self._extract_soldier_id(existing) == soldier_id:
                removed = self._stationed_soldiers.pop(idx)
                if self._get_soldier_vertex_id(removed) == self._id:
                    self._set_soldier_vertex_id(removed, None)
                return removed
        return None
