"""Main Pygame window orchestrator, screen router, and decoupled logical clock."""

from __future__ import annotations

import importlib
from typing import Any, Dict, Optional, Tuple

import pygame

from Business.Rules.simulation_controller import SimulationController
from Presentation.screens.base_screen import BaseScreen, PlaceholderViewScreen
from Presentation.theme import LayoutMetrics, Theme


class SimulationApp:
    """Top-level Presentation coordinator independent of domain algorithms.

    Manages the Pygame display lifecycle, dynamic screen resolution, playback
    controls, and a fixed-timestep logical clock accumulator so simulation
    progression is strictly decoupled from rendering FPS.
    """

    VALID_VIEWS: Tuple[str, ...] = ("welcome", "mst", "dashboard", "inspector", "result")
    VALID_SPEEDS: Tuple[float, ...] = (0.5, 1.0, 2.0, 4.0)
    FIXED_LOGICAL_DT: float = 0.05
    MAX_FRAME_DT: float = 0.1

    def __init__(
        self,
        width: int = LayoutMetrics.DEFAULT_WIDTH,
        height: int = LayoutMetrics.DEFAULT_HEIGHT,
        initial_view: str = "welcome",
        dev_shortcuts: bool = False,
    ) -> None:
        if initial_view not in self.VALID_VIEWS:
            raise ValueError(
                f"Invalid initial_view '{initial_view}'. Expected one of {self.VALID_VIEWS}."
            )

        self.theme: Theme = Theme()
        self.window_size: Tuple[int, int] = (
            max(self.theme.layout.MIN_WIDTH, int(width)),
            max(self.theme.layout.MIN_HEIGHT, int(height)),
        )
        self.dev_shortcuts: bool = bool(dev_shortcuts)

        # Shared domain reference & playback state (never mutates graph internals directly).
        self.controller: Optional[SimulationController] = None
        self.scenario_name: str = ""
        self.paused: bool = True
        self.speed_multiplier: float = 1.0
        self._logical_accumulator: float = 0.0

        self._running: bool = False
        self._surface: Optional[pygame.Surface] = None
        self._clock: Optional[pygame.time.Clock] = None
        self._current_view_name: str = initial_view
        self._current_screen: Optional[BaseScreen] = None
        self._screen_cache: Dict[str, BaseScreen] = {}

    @property
    def current_view_name(self) -> str:
        """Return the identifier of the currently active UI view."""
        return self._current_view_name

    def load_controller(
        self,
        controller: SimulationController,
        scenario_name: str,
        auto_initialize_plan: bool = True,
    ) -> None:
        """Attach a newly loaded SimulationController and reset UI playback state.

        Args:
            controller: Validated SimulationController built by ScenarioLoader.
            scenario_name: Display basename of the user-selected JSON file.
            auto_initialize_plan: If True and controller is in 'PLANNING', runs
                initialize_defense_plan() while keeping the logical clock paused at 0.0s.
        """
        self.controller = controller
        self.scenario_name = scenario_name
        self.paused = True
        self.speed_multiplier = 1.0
        self._logical_accumulator = 0.0

        if auto_initialize_plan and self.controller.state == "PLANNING":
            self.controller.initialize_defense_plan()

        # Clear cached screens bound to any previous scenario controller.
        self._screen_cache.clear()

    def toggle_pause(self) -> None:
        """Toggle logical simulation playback pause state."""
        if self.controller is None or self.controller.state != "RUNNING":
            self.paused = True
            return
        self.paused = not self.paused

    def set_paused(self, paused: bool) -> None:
        """Explicitly pause or resume logical simulation stepping."""
        self.paused = bool(paused)

    def set_speed(self, multiplier: float) -> None:
        """Set simulation speed multiplier (0.5x, 1x, 2x, or 4x)."""
        if multiplier not in self.VALID_SPEEDS:
            raise ValueError(
                f"Unsupported speed multiplier {multiplier}. Expected one of {self.VALID_SPEEDS}."
            )
        self.speed_multiplier = float(multiplier)

    def advance_simulation(self, frame_dt: float) -> None:
        """Step the domain controller in deterministic fixed logical slices.

        Keeps logical seconds completely independent of variable rendering FPS.
        Automatically freezes playback and shows the final result view upon
        reaching VICTORY_ELIMINATION, DEFEAT, or VICTORY_RESISTANCE.
        """
        if self.controller is None or self.paused or self.controller.state != "RUNNING":
            return

        clamped_dt = min(max(0.0, float(frame_dt)), self.MAX_FRAME_DT)
        self._logical_accumulator += clamped_dt * self.speed_multiplier

        while self._logical_accumulator >= self.FIXED_LOGICAL_DT:
            self._logical_accumulator -= self.FIXED_LOGICAL_DT
            state = self.controller.step(self.FIXED_LOGICAL_DT)
            if state != "RUNNING":
                self.paused = True
                self._logical_accumulator = 0.0
                self.switch_view("result")
                break

    def _try_instantiate_screen(
        self,
        module_path: str,
        class_name: str,
        **kwargs: Any,
    ) -> Optional[BaseScreen]:
        """Dynamically import and instantiate a screen if already implemented."""
        try:
            module = importlib.import_module(module_path)
            screen_cls = getattr(module, class_name, None)
            if screen_cls is None:
                return None
            return screen_cls(self, **kwargs)
        except ModuleNotFoundError:
            return None

    def _build_screen(self, view_name: str) -> BaseScreen:
        """Resolve a real screen implementation or return a dev placeholder."""
        if view_name == "welcome":
            screen = self._try_instantiate_screen(
                "Presentation.screens.welcome_screen", "WelcomeScreen"
            )
            if screen is not None:
                return screen
        elif view_name == "mst":
            screen = self._try_instantiate_screen(
                "Presentation.screens.mst_screen", "MstScreen"
            )
            if screen is not None:
                return screen
            screen = self._try_instantiate_screen(
                "Presentation.screens.simulation_screen",
                "SimulationScreen",
                initial_mode="mst",
            )
            if screen is not None:
                return screen
        elif view_name == "dashboard":
            screen = self._try_instantiate_screen(
                "Presentation.screens.simulation_screen",
                "SimulationScreen",
                initial_tab="transport",
            )
            if screen is not None:
                return screen
        elif view_name == "inspector":
            screen = self._try_instantiate_screen(
                "Presentation.screens.simulation_screen",
                "SimulationScreen",
                initial_tab="inspector",
            )
            if screen is not None:
                return screen
        elif view_name == "result":
            screen = self._try_instantiate_screen(
                "Presentation.screens.simulation_screen",
                "SimulationScreen",
                show_result=True,
            )
            if screen is not None:
                return screen

        return PlaceholderViewScreen(self, view_name)

    def switch_view(self, view_name: str) -> None:
        """Transition cleanly to another registered screen view."""
        if view_name not in self.VALID_VIEWS:
            raise ValueError(
                f"Invalid view '{view_name}'. Expected one of {self.VALID_VIEWS}."
            )

        if self._current_screen is not None:
            self._current_screen.on_exit()

        self._current_view_name = view_name
        if view_name not in self._screen_cache:
            self._screen_cache[view_name] = self._build_screen(view_name)

        self._current_screen = self._screen_cache[view_name]
        self._current_screen.on_resize(*self.window_size)
        self._current_screen.on_enter()

    def request_quit(self) -> None:
        """Signal the main application loop to terminate cleanly."""
        self._running = False

    def _handle_global_event(self, event: pygame.event.Event) -> bool:
        """Handle window quit, resize, and optional developer view hotkeys."""
        if event.type == pygame.QUIT:
            self._running = False
            return True

        if event.type == pygame.VIDEORESIZE:
            new_w = max(self.theme.layout.MIN_WIDTH, event.w)
            new_h = max(self.theme.layout.MIN_HEIGHT, event.h)
            self.window_size = (new_w, new_h)
            self._surface = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
            if self._current_screen is not None:
                self._current_screen.on_resize(new_w, new_h)
            return True

        if self.dev_shortcuts and event.type == pygame.KEYDOWN:
            hotkey_map = {
                pygame.K_F1: "welcome",
                pygame.K_F2: "mst",
                pygame.K_F3: "dashboard",
                pygame.K_F4: "inspector",
                pygame.K_F5: "result",
            }
            if event.key in hotkey_map:
                self.switch_view(hotkey_map[event.key])
                return True
        return False

    def initialize_display(self) -> pygame.Surface:
        """Initialize Pygame modules and create the main resizable display surface."""
        if not pygame.get_init():
            pygame.init()
        pygame.display.set_caption(
            "La Derrota del Dictador General P. Tardo — Simulador de Defensa"
        )
        self._surface = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
        self._clock = pygame.time.Clock()
        self.switch_view(self._current_view_name)
        return self._surface

    def run_single_frame(self, frame_dt: float) -> None:
        """Execute one input, logical-clock, UI update, and render cycle.

        Exposed separately to support deterministic headless verification tests.
        """
        for event in pygame.event.get():
            if not self._handle_global_event(event) and self._current_screen is not None:
                self._current_screen.handle_event(event)

        self.advance_simulation(frame_dt)

        if self._current_screen is not None:
            self._current_screen.update(frame_dt)
            if self._surface is not None:
                self._current_screen.draw(self._surface)

        if self._surface is not None:
            pygame.display.flip()

    def run(self) -> None:
        """Start and run the main Pygame presentation loop until closed."""
        self.initialize_display()
        self._running = True
        assert self._clock is not None

        try:
            while self._running:
                frame_dt = self._clock.tick(self.theme.layout.TARGET_FPS) / 1000.0
                self.run_single_frame(frame_dt)
        finally:
            pygame.quit()
