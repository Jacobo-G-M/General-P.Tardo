"""Abstract base class for graph vertices in the shared 2D coordinate plane."""

from abc import ABC
import math
from typing import Tuple


class Vertex(ABC):
    """Abstract base representation of a spatial vertex in G_E or G_M.

    Every vertex owns an immutable string identifier and finite 2D coordinates
    (x, y) in the shared simulation plane. Concrete graph layers (ElevatedVertex
    and MazeVertex) extend this class with domain-specific attributes and rules.
    """

    def __new__(cls, *args: object, **kwargs: object) -> "Vertex":
        """Prevent direct instantiation of the abstract Vertex base class."""
        if cls is Vertex:
            raise TypeError(
                "Cannot instantiate abstract class 'Vertex' directly. "
                "Use a concrete subclass such as ElevatedVertex or MazeVertex."
            )
        return super().__new__(cls)

    def __init__(self, vertex_id: str, x: float, y: float) -> None:
        """Initialize a vertex with an immutable ID and finite 2D coordinates.

        Args:
            vertex_id: Unique, non-empty string identifier for the vertex.
            x: Finite horizontal coordinate on the 2D plane.
            y: Finite vertical coordinate on the 2D plane.

        Raises:
            TypeError: If vertex_id is not a string or coordinates are not numbers.
            ValueError: If vertex_id is empty/whitespace or coordinates are not finite.
        """
        if not isinstance(vertex_id, str):
            raise TypeError("Vertex ID must be a string.")
        if not vertex_id.strip():
            raise ValueError("Vertex ID must be a non-empty string.")

        self._id: str = vertex_id
        self._x: float = self._validate_coordinate(x, "x")
        self._y: float = self._validate_coordinate(y, "y")

    # -------------------------------------------------------------------------
    # Getters and Setters
    # -------------------------------------------------------------------------

    @property
    def id(self) -> str:
        """Return the immutable unique identifier of the vertex."""
        return self._id

    @property
    def x(self) -> float:
        """Return the x-coordinate of the vertex."""
        return self._x

    @x.setter
    def x(self, value: float) -> None:
        """Update the x-coordinate after validating it is a finite number."""
        self._x = self._validate_coordinate(value, "x")

    @property
    def y(self) -> float:
        """Return the y-coordinate of the vertex."""
        return self._y

    @y.setter
    def y(self, value: float) -> None:
        """Update the y-coordinate after validating it is a finite number."""
        self._y = self._validate_coordinate(value, "y")

    def _validate_coordinate(self, value: float, axis_name: str) -> float:
        """Validate that a coordinate is a real finite number.

        Args:
            value: Candidate coordinate value.
            axis_name: Axis label ('x' or 'y') for error messages.

        Returns:
            The validated coordinate converted to float.

        Raises:
            TypeError: If value is a boolean or not an int/float.
            ValueError: If value is NaN or infinite.
        """
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(
                f"Coordinate '{axis_name}' must be a numeric value (int or float)."
            )
        coord = float(value)
        if not math.isfinite(coord):
            raise ValueError(f"Coordinate '{axis_name}' must be a finite number.")
        return coord

    # =========================================================================
    # Methods
    # =========================================================================

    def get_id(self) -> str:
        """Return the unique immutable identifier of this vertex.

        Time Complexity:
            O(1)
        """
        return self._id

    def get_coords(self) -> Tuple[float, float]:
        """Return the 2D spatial coordinates (x, y) of this vertex.

        Time Complexity:
            O(1)
        """
        return (self._x, self._y)

    def distance_to(self, other: "Vertex") -> float:
        """Compute the 2D horizontal Euclidean distance to another vertex.

        Uses math.hypot for numerical stability across the shared 2D plane.

        Args:
            other: Target Vertex instance to measure distance to.

        Returns:
            Non-negative Euclidean distance between this vertex and other.

        Raises:
            TypeError: If other is not an instance of Vertex.

        Time Complexity:
            O(1)
        """
        if not isinstance(other, Vertex):
            raise TypeError("Argument 'other' must be an instance of Vertex.")
        return math.hypot(self._x - other._x, self._y - other._y)
