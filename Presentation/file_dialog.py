"""Native OS file picker and validated JSON scenario loader bridge for Pygame."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

from Business.Rules.scenario_loader import ScenarioLoader
from Business.Rules.simulation_controller import SimulationController


@dataclass(frozen=True)
class ScenarioLoadResult:
    """Structured outcome returned after selecting and validating a JSON scenario.

    Attributes:
        controller: Assembled SimulationController when loading succeeds, else None.
        file_name: Display basename of the selected file (empty when cancelled).
        file_path: Full user-selected file path (empty when cancelled).
        cancelled: True when the user closed the native picker without selecting a file.
        error_code: Short tactical diagnostic code when validation fails (e.g., 'ERR_GM_004').
        error_message: User-facing Spanish explanation displayed in the UI banner.
        vertex_count: Combined vertex count (|V_E| + |V_M|) on success, else 0.
        edge_count: Combined edge count (|E_E| + |E_M|) on success, else 0.
    """

    controller: Optional[SimulationController] = None
    file_name: str = ""
    file_path: str = ""
    cancelled: bool = False
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    vertex_count: int = 0
    edge_count: int = 0

    @property
    def ok(self) -> bool:
        """Return True if a valid SimulationController was built with no errors."""
        return self.controller is not None and self.error_message is None


class ScenarioFileDialog:
    """Opens the native system file explorer and delegates validation to ScenarioLoader.

    Strictly complies with Section 12 of the specification: no scenario file paths
    are hardcoded in source code; every load receives a dynamic user-chosen path.
    """

    MAX_FILE_SIZE_BYTES: int = 5 * 1024 * 1024  # 5 MB safety limit shown in UI

    def __init__(self, loader: Optional[ScenarioLoader] = None) -> None:
        """Initialize the dialog wrapper with an optional ScenarioLoader instance."""
        self._loader: ScenarioLoader = loader if loader is not None else ScenarioLoader()
        self._last_directory: Optional[Path] = None

    def _resolve_initial_dir(self) -> str:
        """Compute a dynamic starting folder for the native file explorer.

        Prefers the last user-browsed folder during the current session, then
        a sibling ``scenarios/`` folder under the current working directory if
        present, and finally ``Path.cwd()``. Never hardcodes any file path or
        machine-specific absolute directory.
        """
        if self._last_directory is not None and self._last_directory.is_dir():
            return str(self._last_directory)

        cwd = Path.cwd()
        scenarios_dir = cwd / "scenarios"
        if scenarios_dir.is_dir():
            return str(scenarios_dir)
        return str(cwd)

    @staticmethod
    def _prompt_native_json_path(initial_dir: Optional[str] = None) -> str:
        """Display a topmost native OS file picker filtered for JSON files.

        Uses Python's standard library ``tkinter.filedialog`` with a hidden,
        immediately destroyed root window so Pygame stays the sole visible window.

        Args:
            initial_dir: Optional dynamic starting directory shown when the
                explorer opens (the user can still navigate anywhere freely).

        Returns:
            Selected absolute file path as a string, or an empty string if cancelled.
        """
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        try:
            root.withdraw()
            root.attributes("-topmost", True)
            root.update_idletasks()
            dialog_kwargs = {
                "parent": root,
                "title": "Seleccionar Escenario JSON — General P. Tardo",
                "filetypes": [
                    ("Escenarios JSON (*.json)", "*.json"),
                    ("Todos los archivos (*.*)", "*.*"),
                ],
            }
            if initial_dir:
                dialog_kwargs["initialdir"] = initial_dir
            selected = filedialog.askopenfilename(**dialog_kwargs)
            return str(selected) if selected else ""
        finally:
            root.destroy()

    @staticmethod
    def _classify_error(exc: Exception) -> Tuple[str, str]:
        """Map backend loader exceptions to clear tactical codes and Spanish UI messages."""
        raw = str(exc).strip()
        lower = raw.lower()

        if isinstance(exc, FileNotFoundError):
            return (
                "ERR_IO_404",
                "No se encontró el archivo JSON seleccionado en el disco.",
            )
        if isinstance(exc, OSError):
            return (
                "ERR_IO_001",
                f"No se pudo abrir o leer el archivo seleccionado: {raw}",
            )
        if "malformed json" in lower:
            return (
                "ERR_JSON_SYNTAX",
                f"Error de sintaxis JSON: el archivo no tiene un formato válido ({raw}).",
            )
        if "no valid initial path" in lower:
            return (
                "ERR_GM_004",
                "Error de validación en escenario: El grafo del laberinto (G_M) "
                "no tiene camino inicial válido entre ENTRY y EXIT.",
            )
        if "base vertex" in lower:
            return (
                "ERR_GE_001",
                "Error de validación en escenario: El grafo elevado (G_E) debe "
                "definir exactamente un vértice BASE.",
            )
        if "entry" in lower and "exit" in lower:
            return (
                "ERR_GM_002",
                "Error de validación en escenario: El grafo del laberinto (G_M) "
                "debe definir exactamente 1 vértice ENTRY y 1 EXIT distintos.",
            )
        if "parameters" in lower:
            return (
                "ERR_PARAMS_001",
                f"Error en los parámetros de configuración del escenario: {raw}",
            )
        return (
            "ERR_SCHEMA_003",
            f"Error de validación en escenario: {raw}",
        )

    def load_path(self, file_path: str) -> ScenarioLoadResult:
        """Validate and load a dynamic JSON file path via ScenarioLoader.

        Args:
            file_path: Path to a JSON file selected dynamically by the user.

        Returns:
            Structured ``ScenarioLoadResult`` containing either the built
            ``SimulationController`` or a descriptive error code and message.
        """
        if not isinstance(file_path, str) or not file_path.strip():
            return ScenarioLoadResult(cancelled=True)

        path_obj = Path(file_path)
        file_name = path_obj.name

        try:
            if not path_obj.is_file():
                raise FileNotFoundError(file_path)
            if path_obj.stat().st_size > self.MAX_FILE_SIZE_BYTES:
                return ScenarioLoadResult(
                    file_name=file_name,
                    file_path=str(path_obj),
                    error_code="ERR_FILE_SIZE",
                    error_message=(
                        "El archivo seleccionado supera el límite máximo permitido de 5 MB."
                    ),
                )

            controller = self._loader.load_from_json(str(path_obj))
            vertex_count = len(controller.elevated_graph.vertices_by_id) + len(
                controller.maze_graph.vertices_by_id
            )
            edge_count = len(controller.elevated_graph.edges_by_id) + len(
                controller.maze_graph.edges_by_id
            )
            return ScenarioLoadResult(
                controller=controller,
                file_name=file_name,
                file_path=str(path_obj),
                vertex_count=vertex_count,
                edge_count=edge_count,
            )
        except Exception as exc:  # noqa: BLE001 — convert domain/IO errors to UI feedback
            code, message = self._classify_error(exc)
            return ScenarioLoadResult(
                file_name=file_name,
                file_path=str(path_obj),
                error_code=code,
                error_message=message,
            )

    def open_dialog_result(self) -> ScenarioLoadResult:
        """Open the native file explorer and return a full ScenarioLoadResult."""
        try:
            selected_path = self._prompt_native_json_path(
                initial_dir=self._resolve_initial_dir()
            )
        except Exception as exc:  # noqa: BLE001 — guard headless or missing Tk environments
            return ScenarioLoadResult(
                error_code="ERR_DIALOG_001",
                error_message=(
                    f"No fue posible abrir el explorador nativo de archivos: {exc}"
                ),
            )

        if not selected_path:
            return ScenarioLoadResult(cancelled=True)

        self._last_directory = Path(selected_path).parent
        return self.load_path(selected_path)

    def open_and_load(
        self,
    ) -> Tuple[Optional[SimulationController], str, Optional[str]]:
        """Open the native JSON picker and return the shared 3-tuple team contract.

        Returns:
            Tuple ``(controller, file_name, error_message)``. When the user cancels
            selection, returns ``(None, '', None)``.
        """
        result = self.open_dialog_result()
        return (result.controller, result.file_name, result.error_message)


if __name__ == "__main__":
    dialog = ScenarioFileDialog()
    outcome = dialog.open_dialog_result()
    if outcome.cancelled:
        print("[CANCELLED] User closed the file dialog without choosing a scenario.")
    elif outcome.ok:
        print(
            f"[OK] Loaded '{outcome.file_name}' "
            f"(vertices={outcome.vertex_count}, edges={outcome.edge_count}, "
            f"state={outcome.controller.state})."
        )
    else:
        print(f"[{outcome.error_code}] {outcome.error_message}")
