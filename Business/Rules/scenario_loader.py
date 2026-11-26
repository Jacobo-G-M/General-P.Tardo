"""JSON scenario validator and factory for building a SimulationController."""

from __future__ import annotations


class ScenarioLoader:
    """Stateless factory that validates user-selected JSON files and constructs scenarios.

    Hardcoded input file paths are strictly forbidden by project requirements.
    This class holds no instance attributes because every load operation receives
    its file path or data dictionary explicitly as a method argument.
    """

    def __init__(self) -> None:
        """Initialize the stateless ScenarioLoader factory."""
        pass
