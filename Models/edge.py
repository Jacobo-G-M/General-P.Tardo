"""Abstract base class for undirected graph edges in G_E and G_M."""

from abc import ABC
from typing import Tuple


class Edge(ABC):
    """Abstract base representation of an undirected edge in G_E or G_M.

    Every edge connects two distinct vertices identified by immutable string
    IDs and preserves its identity throughout the simulation. Its availability
    can change dynamically via the enabled flag (e.g., when a Bridge collapses
    and is later reconstructed), without removing the edge from the graph.
    """

    def __new__(cls, *args: object, **kwargs: object) -> "Edge":
        """Prevent direct instantiation of the abstract Edge base class."""
        if cls is Edge:
            raise TypeError(
                "Cannot instantiate abstract class 'Edge' directly. "
                "Use a concrete subclass such as ElevatedEdge, Bridge, or Corridor."
            )
        return super().__new__(cls)

    def __init__(
        self,
        edge_id: str,
        u_id: str,
        v_id: str,
        enabled: bool = True,
    ) -> None:
        """Initialize an undirected edge connecting two distinct vertices.

        Args:
            edge_id: Unique, non-empty immutable string identifier for the edge.
            u_id: Non-empty string identifier of the first endpoint vertex.
            v_id: Non-empty string identifier of the second endpoint vertex.
            enabled: Initial availability state of the edge. Defaults to True.

        Raises:
            TypeError: If any ID is not a string or enabled is not a boolean.
            ValueError: If any ID is empty/whitespace or u_id equals v_id.
        """
        validated_id = self._validate_identifier(edge_id, "edge_id")
        validated_u = self._validate_identifier(u_id, "u_id")
        validated_v = self._validate_identifier(v_id, "v_id")

        if validated_u == validated_v:
            raise ValueError(
                "Self-loops are not allowed: 'u_id' and 'v_id' must be different."
            )

        self._id: str = validated_id
        self._u_id: str = validated_u
        self._v_id: str = validated_v
        self._enabled: bool = self._validate_enabled(enabled)

    # -------------------------------------------------------------------------
    # Getters and Setters
    # -------------------------------------------------------------------------

    @property
    def id(self) -> str:
        """Return the immutable unique identifier of the edge."""
        return self._id

    @property
    def u_id(self) -> str:
        """Return the immutable identifier of the first endpoint vertex."""
        return self._u_id

    @property
    def v_id(self) -> str:
        """Return the immutable identifier of the second endpoint vertex."""
        return self._v_id

    @property
    def enabled(self) -> bool:
        """Return whether the edge is currently enabled."""
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool) -> None:
        """Update the enabled status after validating it is a boolean."""
        self._enabled = self._validate_enabled(value)

    def _validate_identifier(self, value: str, field_name: str) -> str:
        """Validate that an identifier is a non-empty string.

        Args:
            value: Candidate identifier value.
            field_name: Parameter name used in error messages.

        Returns:
            The validated string identifier.

        Raises:
            TypeError: If value is not a string.
            ValueError: If value is empty or contains only whitespace.
        """
        if not isinstance(value, str):
            raise TypeError(f"Identifier '{field_name}' must be a string.")
        if not value.strip():
            raise ValueError(
                f"Identifier '{field_name}' must be a non-empty string."
            )
        return value

    def _validate_enabled(self, value: bool) -> bool:
        """Validate that the enabled flag is a strict boolean.

        Args:
            value: Candidate boolean state.

        Returns:
            The validated boolean value.

        Raises:
            TypeError: If value is not a bool.
        """
        if not isinstance(value, bool):
            raise TypeError("Attribute 'enabled' must be a boolean value.")
        return value

    # =========================================================================
    # Methods
    # =========================================================================

    def get_id(self) -> str:
        """Return the immutable unique identifier of this edge.

        Time Complexity:
            O(1)
        """
        return self._id

    def get_endpoints(self) -> Tuple[str, str]:
        """Return both endpoint vertex IDs connected by this undirected edge.

        Time Complexity:
            O(1)
        """
        return (self._u_id, self._v_id)

    def get_other_vertex(self, v_id: str) -> str:
        """Return the opposite endpoint vertex ID given one endpoint ID.

        Args:
            v_id: Identifier of one of the endpoints of this edge.

        Returns:
            The identifier of the opposite endpoint vertex.

        Raises:
            TypeError: If v_id is not a string.
            ValueError: If v_id does not match either endpoint of this edge.

        Time Complexity:
            O(1)
        """
        if not isinstance(v_id, str):
            raise TypeError("Argument 'v_id' must be a string.")
        if v_id == self._u_id:
            return self._v_id
        if v_id == self._v_id:
            return self._u_id
        raise ValueError(
            f"Vertex '{v_id}' is not an endpoint of edge '{self._id}' "
            f"({self._u_id}, {self._v_id})."
        )

    def is_enabled(self) -> bool:
        """Return True if this edge is enabled for searches and traversal.

        Time Complexity:
            O(1)
        """
        return self._enabled
