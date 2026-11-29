"""Application entry point for 'La derrota del dictador General P. Tardo'."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional, Sequence

from Business.Rules.scenario_loader import ScenarioLoader
from Presentation.app import SimulationApp
from Presentation.theme import LayoutMetrics


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    """Parse optional CLI arguments for normal launch or per-view UI previews."""
    parser = argparse.ArgumentParser(
        description=(
            "Strategic corridor defense simulator (G_E & G_M) — Pygame 2D Presentation."
        )
    )
    parser.add_argument(
        "--view",
        choices=SimulationApp.VALID_VIEWS,
        default="welcome",
        help="Initial view to display (defaults to 'welcome').",
    )
    parser.add_argument(
        "--scenario",
        type=str,
        default=None,
        help=(
            "Optional JSON scenario path passed via CLI for quick UI development. "
            "Standard mode keeps no hardcoded paths and opens the native file dialog."
        ),
    )
    parser.add_argument(
        "--width",
        type=int,
        default=LayoutMetrics.DEFAULT_WIDTH,
        help="Initial window width in pixels.",
    )
    parser.add_argument(
        "--height",
        type=int,
        default=LayoutMetrics.DEFAULT_HEIGHT,
        help="Initial window height in pixels.",
    )
    parser.add_argument(
        "--dev",
        action="store_true",
        help="Enable F1-F5 keyboard shortcuts to switch directly between views.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Initialize SimulationApp, optionally load a CLI-supplied JSON, and run."""
    args = parse_args(argv)
    app = SimulationApp(
        width=args.width,
        height=args.height,
        initial_view=args.view,
        dev_shortcuts=bool(args.dev or args.view != "welcome"),
    )

    if args.scenario:
        scenario_path = Path(args.scenario)
        loader = ScenarioLoader()
        controller = loader.load_from_json(str(scenario_path))
        app.load_controller(
            controller=controller,
            scenario_name=scenario_path.name,
            auto_initialize_plan=True,
        )

    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
