"""Main tactical dashboard, inspector, and result screen (Banani Vistas 3, 4 & 5)."""

from __future__ import annotations

import importlib
import inspect
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

import pygame

from Models.bridge import Bridge
from Presentation.panels.command_panel import CommandPanel
from Presentation.panels.event_log_panel import ExplanatoryLogPanel
from Presentation.screens.base_screen import BaseScreen
from Presentation.theme import ColorRGB, Palette, Theme
from Presentation.widgets import (
    Button,
    draw_badge,
    draw_panel,
    draw_progress_bar,
    draw_tactical_grid,
    draw_wrapped_text,
)

if TYPE_CHECKING:
    from Business.Rules.simulation_controller import SimulationController
    from Presentation.app import SimulationApp

# -----------------------------------------------------------------------------
# Safe Optional Imports for Parallel Team Branches (Teammates 1 & 2)
# -----------------------------------------------------------------------------

try:
    from Presentation.panels.result_overlay import ResultOverlay
except ImportError:
    ResultOverlay = None  # type: ignore[assignment,misc]

try:
    from Presentation.file_dialog import ScenarioFileDialog
except ImportError:
    ScenarioFileDialog = None  # type: ignore[assignment,misc]


def _import_optional_symbol(module_candidates: Tuple[str, ...], class_name: str) -> Optional[Any]:
    """Attempt to import a teammate class across candidate module paths safely."""
    for mod_path in module_candidates:
        try:
            mod = importlib.import_module(mod_path)
            cls = getattr(mod, class_name, None)
            if cls is not None:
                return cls
        except ImportError:
            continue
    return None


TopHudBar = _import_optional_symbol(
    ("Presentation.panels.top_bar", "Presentation.top_bar"),
    "TopHudBar",
)
Viewport2D = _import_optional_symbol(
    ("Presentation.viewport", "Presentation.panels.viewport"),
    "Viewport2D",
)
TacticalMapRenderer = _import_optional_symbol(
    ("Presentation.map_renderer", "Presentation.panels.map_renderer"),
    "TacticalMapRenderer",
)


class SimulationScreen(BaseScreen):
    """Assembles TopHudBar, Viewport2D + TacticalMapRenderer, CommandPanel, and LogPanel.

    Matches the exact constructor contract expected by ``SimulationApp._build_screen``:
    ``SimulationScreen(app, initial_tab="transport", show_result=False, initial_mode="dashboard")``
    and gracefully renders clean Banani reserve blocks whenever Teammate 1 or Teammate 2
    modules are not yet merged into the current Git branch.
    """

    def __init__(
        self,
        app: "SimulationApp",
        initial_tab: str = "transport",
        show_result: bool = False,
        initial_mode: str = "dashboard",
    ) -> None:
        """Initialize the tactical simulation screen and its four layout regions.

        Args:
            app: Top-level SimulationApp instance.
            initial_tab: Initial tab selected in CommandPanel ('recruit', 'transport', 'inspector').
            show_result: If True, opens the end-of-simulation ResultOverlay on enter.
            initial_mode: Screen mode ('dashboard' or fallback 'mst').
        """
        super().__init__(app)
        self.initial_tab: str = initial_tab
        self.initial_mode: str = initial_mode
        self._initial_show_result: bool = bool(show_result)
        self._result_modal_open: bool = bool(show_result)
        self._auto_opened_result_ctrl_id: Optional[int] = None

        # Computed layout rectangles (updated in _recompute_layout / on_resize).
        self.top_bar_rect: pygame.Rect = pygame.Rect(0, 0, 100, 64)
        self.map_rect: pygame.Rect = pygame.Rect(0, 0, 100, 100)
        self.command_rect: pygame.Rect = pygame.Rect(0, 0, 440, 100)
        self.log_rect: pygame.Rect = pygame.Rect(0, 0, 100, 175)
        self.full_rect: pygame.Rect = pygame.Rect(0, 0, *self.app.window_size)
        self._recompute_layout(*self.app.window_size)

        # Core panels owned by Teammate 3.
        self.command_panel: CommandPanel = CommandPanel(
            rect=self.command_rect,
            app=self.app,
            initial_tab=initial_tab,
        )
        self.log_panel: ExplanatoryLogPanel = ExplanatoryLogPanel(rect=self.log_rect)

        # Shared map overlay toggle states (used by TopHudBar / TacticalMapRenderer).
        self.show_mst_overlay: bool = False
        self.show_coverage_overlay: bool = False
        self.show_ranges_overlay: bool = False

        # Optional Teammate 1 components.
        self._file_dialog: Optional[Any] = (
            ScenarioFileDialog() if ScenarioFileDialog is not None else None
        )
        self.result_overlay: Optional[Any] = (
            ResultOverlay(
                rect=self.full_rect,
                on_inspect=self._on_inspect_final_map,
                on_load_new=self._on_load_new_scenario,
            )
            if ResultOverlay is not None
            else None
        )

        # Optional Teammate 2 components (instantiated defensively if available).
        self.top_bar: Optional[Any] = self._instantiate_top_bar()
        self.viewport: Optional[Any] = self._instantiate_viewport()
        self.map_renderer: Optional[Any] = self._instantiate_map_renderer()
        self._fitted_controller_id: Optional[int] = None

        # Interactive fallback controls when Teammate 2 modules are not yet merged.
        self._fb_play_btn: Button = Button(
            rect=pygame.Rect(0, 0, 36, 36),
            label="",
            on_click=self.app.toggle_pause,
            variant="primary",
            mono=True,
            font_size=14,
            radius=8,
        )
        self._fb_speed_btns: List[Tuple[float, Button]] = [
            (
                spd,
                Button(
                    rect=pygame.Rect(0, 0, 38, 26),
                    label=f"{spd:g}x",
                    on_click=lambda s=spd: self.app.set_speed(s),
                    variant="secondary",
                    mono=True,
                    font_size=11,
                    radius=5,
                ),
            )
            for spd in self.app.VALID_SPEEDS
        ]
        self._fb_load_btn: Button = Button(
            rect=pygame.Rect(0, 0, 108, 28),
            label="Cargar JSON",
            on_click=self._on_load_new_scenario,
            variant="ghost",
            mono=True,
            font_size=11,
            radius=6,
        )
        self._fb_mst_btn: Button = Button(
            rect=pygame.Rect(0, 0, 74, 26),
            label="MST T_E",
            on_click=self._toggle_mst_overlay,
            variant="emerald",
            active=True,
            mono=True,
            font_size=11,
            radius=5,
        )
        self._fb_cov_btn: Button = Button(
            rect=pygame.Rect(0, 0, 82, 26),
            label="Cobertura",
            on_click=self._toggle_coverage_overlay,
            variant="emerald",
            active=True,
            mono=True,
            font_size=11,
            radius=5,
        )
        self._fb_rng_btn: Button = Button(
            rect=pygame.Rect(0, 0, 76, 26),
            label="Alcances",
            on_click=self._toggle_ranges_overlay,
            variant="emerald",
            active=True,
            mono=True,
            font_size=11,
            radius=5,
        )
        self._fb_result_btn: Button = Button(
            rect=pygame.Rect(0, 0, 96, 26),
            label="Ver Resultado",
            on_click=self._reopen_result_modal,
            variant="emerald",
            mono=True,
            font_size=11,
            radius=5,
        )
        self._fb_entity_chips: List[Tuple[Tuple[str, str], pygame.Rect]] = []
        self._fb_res_inspect_btn: Button = Button(
            rect=pygame.Rect(0, 0, 220, 38),
            label="Inspeccionar Mapa Final",
            on_click=self._on_inspect_final_map,
            variant="secondary",
            font_size=12,
        )
        self._fb_res_load_btn: Button = Button(
            rect=pygame.Rect(0, 0, 220, 38),
            label="Cargar Nuevo Escenario JSON",
            on_click=self._on_load_new_scenario,
            variant="primary",
            font_size=12,
        )

    # -------------------------------------------------------------------------
    # BaseScreen Lifecycle
    # -------------------------------------------------------------------------

    def on_enter(self) -> None:
        """Synchronize tabs, log state, viewport framing, and result modal visibility."""
        if self._initial_show_result:
            self._result_modal_open = True

        ctrl = self.app.controller
        self.log_panel.sync_from_controller(ctrl)
        self._ensure_viewport_fitted(ctrl)

    def on_resize(self, width: int, height: int) -> None:
        """Recompute all four dashboard panel rectangles when the window resizes."""
        self._recompute_layout(width, height)
        self.command_panel.set_rect(self.command_rect)
        self.log_panel.set_rect(self.log_rect)

        if self.result_overlay is not None and hasattr(self.result_overlay, "set_rect"):
            self.result_overlay.set_rect(self.full_rect)
        if self.top_bar is not None:
            self._update_component_rect(self.top_bar, self.top_bar_rect)
        if self.viewport is not None:
            self._update_component_rect(self.viewport, self.map_rect)
            self._fitted_controller_id = None
            self._ensure_viewport_fitted(self.app.controller)
        if self.map_renderer is not None:
            self._update_component_rect(self.map_renderer, self.map_rect)

    def handle_event(self, event: pygame.event.Event) -> None:
        """Route input events to ResultOverlay (when open) or active dashboard panels."""
        ctrl = self.app.controller

        # 1. Modal ResultOverlay captures all input while open.
        if self._result_modal_open and ctrl is not None:
            if self.result_overlay is not None:
                if self.result_overlay.handle_event(event):
                    return
            else:
                if self._fb_res_inspect_btn.handle_event(event):
                    return
                if self._fb_res_load_btn.handle_event(event):
                    return
                if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION):
                    return

        # 2. Convenience keyboard shortcuts (Space = Play/Pause, 1-4 = speeds).
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
                self.app.toggle_pause()
                return
            speed_keys = {
                pygame.K_1: 0.5,
                pygame.K_2: 1.0,
                pygame.K_3: 2.0,
                pygame.K_4: 4.0,
            }
            if event.key in speed_keys and not self.app.dev_shortcuts:
                self.app.set_speed(speed_keys[event.key])
                return

        # 3. Top HUD Bar (real Teammate 2 component or fallback reserve).
        if self.top_bar is not None:
            if self._call_flexible(self.top_bar, "handle_event", event=event, controller=ctrl):
                return
        elif self._handle_fallback_top_bar_event(event):
            return

        # 4. Right CommandPanel & Bottom ExplanatoryLogPanel.
        if self.command_panel.handle_event(event):
            return
        if self.log_panel.handle_event(event):
            return

        # 5. Center-Left Viewport2D & TacticalMapRenderer (or fallback reserve chips).
        if self.map_renderer is not None or self.viewport is not None:
            self._handle_real_map_event(event, ctrl)
        else:
            self._handle_fallback_map_event(event)

    def update(self, dt: float) -> None:
        """Update child panels and detect terminal simulation states."""
        ctrl = self.app.controller
        self._ensure_viewport_fitted(ctrl)

        if (
            ctrl is not None
            and ctrl.state not in ("PLANNING", "RUNNING")
            and self._auto_opened_result_ctrl_id != id(ctrl)
        ):
            self._auto_opened_result_ctrl_id = id(ctrl)
            self._result_modal_open = True

        self.command_panel.update(dt)
        self.log_panel.update(dt, ctrl)
        if self.top_bar is not None and hasattr(self.top_bar, "update"):
            self._call_flexible(self.top_bar, "update", dt=dt, controller=ctrl)
        if self.map_renderer is not None and hasattr(self.map_renderer, "update"):
            self._call_flexible(self.map_renderer, "update", dt=dt, controller=ctrl)

    def draw(self, surface: pygame.Surface) -> None:
        """Render the complete 4-panel tactical dashboard and optional ResultOverlay."""
        theme = self.app.theme
        ctrl = self.app.controller
        surface.fill(Palette.BACKGROUND)

        # 1. Top HUD Bar (64px).
        if self.top_bar is not None:
            self._draw_real_top_bar(surface, theme, ctrl)
        else:
            self._draw_fallback_top_bar(surface, theme, ctrl)

        # 2. Center-Left Tactical Map Canvas (Viewport2D + TacticalMapRenderer).
        if self.map_renderer is not None and self.viewport is not None:
            self._draw_real_map(surface, theme, ctrl)
        else:
            self._draw_fallback_map_canvas(surface, theme, ctrl)

        # 3. Right Command Panel (440px).
        self.command_panel.draw(surface, theme)

        # 4. Bottom Explanatory Log Panel (175px).
        self.log_panel.draw(surface, theme, ctrl)

        # 5. End-of-Simulation ResultOverlay Modal (when triggered or previewed).
        if self._result_modal_open and ctrl is not None:
            if self.result_overlay is not None:
                self.result_overlay.draw(
                    surface,
                    theme,
                    ctrl,
                    scenario_name=self.app.scenario_name,
                )
            else:
                self._draw_fallback_result_modal(surface, theme, ctrl)

    # -------------------------------------------------------------------------
    # Layout Computation & Teammate Component Adapters
    # -------------------------------------------------------------------------

    def _recompute_layout(self, width: int, height: int) -> None:
        """Compute responsive Banani dashboard rectangles for (width, height)."""
        layout = self.app.theme.layout
        margin = layout.PAD_MD  # 16px outer padding
        gap = 12

        self.full_rect = pygame.Rect(0, 0, width, height)
        self.top_bar_rect = pygame.Rect(
            margin,
            margin,
            width - margin * 2,
            layout.TOP_BAR_HEIGHT,
        )
        self.log_rect = pygame.Rect(
            margin,
            height - margin - layout.LOG_PANEL_HEIGHT,
            width - margin * 2,
            layout.LOG_PANEL_HEIGHT,
        )

        mid_y = self.top_bar_rect.bottom + gap
        mid_h = max(180, self.log_rect.top - mid_y - gap)
        cmd_w = layout.RIGHT_PANEL_WIDTH

        self.command_rect = pygame.Rect(
            width - margin - cmd_w,
            mid_y,
            cmd_w,
            mid_h,
        )
        self.map_rect = pygame.Rect(
            margin,
            mid_y,
            max(260, self.command_rect.left - margin - gap),
            mid_h,
        )

    def _instantiate_top_bar(self) -> Optional[Any]:
        if TopHudBar is None:
            return None
        try:
            sig = inspect.signature(TopHudBar)
            kwargs: Dict[str, Any] = {}
            for name in sig.parameters:
                if name == "rect":
                    kwargs["rect"] = self.top_bar_rect
                elif name == "app":
                    kwargs["app"] = self.app
                elif name in ("on_load_json", "on_load_scenario", "on_load_new"):
                    kwargs[name] = self._on_load_new_scenario
            return TopHudBar(**kwargs) if kwargs else TopHudBar(self.top_bar_rect, self.app)
        except Exception:  # noqa: BLE001
            return None

    def _instantiate_viewport(self) -> Optional[Any]:
        if Viewport2D is None:
            return None
        try:
            return Viewport2D(self.map_rect)
        except Exception:  # noqa: BLE001
            return None

    def _instantiate_map_renderer(self) -> Optional[Any]:
        if TacticalMapRenderer is None or self.viewport is None:
            return None
        try:
            sig = inspect.signature(TacticalMapRenderer)
            params = list(sig.parameters.keys())
            if not params:
                return TacticalMapRenderer()
            kwargs: Dict[str, Any] = {}
            for name in params:
                if name == "viewport":
                    kwargs["viewport"] = self.viewport
                elif name == "rect":
                    kwargs["rect"] = self.map_rect
                elif name == "app":
                    kwargs["app"] = self.app
                elif name == "on_select_entity":
                    kwargs["on_select_entity"] = self.command_panel.set_selected_entity
            return TacticalMapRenderer(**kwargs)
        except Exception:  # noqa: BLE001
            return None

    def _ensure_viewport_fitted(self, ctrl: Optional["SimulationController"]) -> None:
        """Auto-fit Viewport2D to G_E and G_M coordinates once per loaded controller."""
        if ctrl is None or self.viewport is None:
            return
        if self._fitted_controller_id == id(ctrl):
            return
        self._fitted_controller_id = id(ctrl)

        for method_name in ("fit_to_graphs", "fit_graphs", "fit_controller", "fit_world"):
            fn = getattr(self.viewport, method_name, None)
            if callable(fn):
                try:
                    sig = inspect.signature(fn)
                    if len(sig.parameters) >= 2:
                        fn(ctrl.elevated_graph, ctrl.maze_graph)
                    elif len(sig.parameters) == 1:
                        fn(ctrl)
                    else:
                        fn()
                    return
                except Exception:  # noqa: BLE001
                    continue

    @staticmethod
    def _update_component_rect(component: Any, rect: pygame.Rect) -> None:
        if hasattr(component, "set_rect") and callable(component.set_rect):
            component.set_rect(rect)
        elif hasattr(component, "rect"):
            component.rect = pygame.Rect(rect)

    def _call_flexible(
        self,
        obj: Any,
        method_name: str,
        **candidates: Any,
    ) -> Any:
        """Invoke a teammate method passing only the keyword/positional args it accepts."""
        fn = getattr(obj, method_name, None)
        if not callable(fn):
            return None
        sig = inspect.signature(fn)
        params = list(sig.parameters.values())
        if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params):
            return fn(**candidates)

        call_kwargs: Dict[str, Any] = {}
        for p in params:
            if p.name in candidates:
                call_kwargs[p.name] = candidates[p.name]
        return fn(**call_kwargs)

    def _handle_real_map_event(
        self,
        event: pygame.event.Event,
        ctrl: Optional["SimulationController"],
    ) -> None:
        if self.viewport is not None and hasattr(self.viewport, "handle_event"):
            self._call_flexible(self.viewport, "handle_event", event=event)

        if self.map_renderer is not None:
            if hasattr(self.map_renderer, "handle_event"):
                res = self._call_flexible(
                    self.map_renderer,
                    "handle_event",
                    event=event,
                    controller=ctrl,
                    viewport=self.viewport,
                    on_select_entity=self.command_panel.set_selected_entity,
                )
                if isinstance(res, tuple) and len(res) == 2:
                    self.command_panel.set_selected_entity(res)
                    return

            if (
                ctrl is not None
                and event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and self.map_rect.collidepoint(event.pos)
            ):
                for pick_name in ("pick_entity", "pick_entity_at", "get_entity_at"):
                    picker = getattr(self.map_renderer, pick_name, None)
                    if callable(picker):
                        picked = self._call_flexible(
                            self.map_renderer,
                            pick_name,
                            pos=event.pos,
                            screen_pos=event.pos,
                            controller=ctrl,
                            viewport=self.viewport,
                        )
                        if picked is not None:
                            self.command_panel.set_selected_entity(picked)
                        break

    def _draw_real_top_bar(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: Optional["SimulationController"],
    ) -> None:
        self._call_flexible(
            self.top_bar,
            "draw",
            surface=surface,
            theme=theme,
            controller=ctrl,
            app=self.app,
        )
        # Sync overlay toggles if TopHudBar exposes them as attributes.
        for attr, local_attr in (
            ("show_mst", "show_mst_overlay"),
            ("show_mst_overlay", "show_mst_overlay"),
            ("show_coverage", "show_coverage_overlay"),
            ("show_coverage_overlay", "show_coverage_overlay"),
            ("show_ranges", "show_ranges_overlay"),
            ("show_ranges_overlay", "show_ranges_overlay"),
        ):
            if hasattr(self.top_bar, attr):
                setattr(self, local_attr, bool(getattr(self.top_bar, attr)))

    def _draw_real_map(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: Optional["SimulationController"],
    ) -> None:
        ground_preview, air_preview = self.command_panel.get_route_preview()
        selected_entity = self.command_panel.selected_entity

        for attr, val in (
            ("route_preview", (ground_preview, air_preview)),
            ("ground_preview", ground_preview),
            ("air_preview", air_preview),
            ("selected_entity", selected_entity),
            ("show_mst", self.show_mst_overlay),
            ("show_coverage", self.show_coverage_overlay),
            ("show_ranges", self.show_ranges_overlay),
        ):
            if hasattr(self.map_renderer, attr):
                try:
                    setattr(self.map_renderer, attr, val)
                except AttributeError:
                    pass

        self._call_flexible(
            self.map_renderer,
            "draw",
            surface=surface,
            theme=theme,
            controller=ctrl,
            viewport=self.viewport,
            rect=self.map_rect,
            ground_preview=ground_preview,
            air_preview=air_preview,
            route_preview=(ground_preview, air_preview),
            selected_entity=selected_entity,
            show_mst=self.show_mst_overlay,
            show_coverage=self.show_coverage_overlay,
            show_ranges=self.show_ranges_overlay,
        )

    # -------------------------------------------------------------------------
    # Callbacks for ResultOverlay, ScenarioFileDialog & Overlay Toggles
    # -------------------------------------------------------------------------

    def _on_inspect_final_map(self) -> None:
        """Close the ResultOverlay modal and focus the Inspector tab on the final state."""
        self._result_modal_open = False
        self.command_panel.set_active_tab("inspector")

    def _reopen_result_modal(self) -> None:
        """Reopen the ResultOverlay modal when simulation has concluded."""
        if self.app.controller is not None:
            self._result_modal_open = True

    def _on_load_new_scenario(self) -> None:
        """Open native JSON file picker via ScenarioFileDialog and load new controller."""
        if self._file_dialog is None:
            self.app.switch_view("welcome")
            return

        res = self._file_dialog.open_dialog_result()
        if res.cancelled:
            return
        if res.ok and res.controller is not None:
            self._result_modal_open = False
            self._auto_opened_result_ctrl_id = None
            self._fitted_controller_id = None
            self.app.load_controller(
                controller=res.controller,
                scenario_name=res.file_name,
                auto_initialize_plan=True,
            )
            target_view = "mst" if TopHudBar is not None else "dashboard"
            self.app.switch_view(target_view)

    def _toggle_mst_overlay(self) -> None:
        self.show_mst_overlay = not self.show_mst_overlay
        self._fb_mst_btn.active = self.show_mst_overlay

    def _toggle_coverage_overlay(self) -> None:
        self.show_coverage_overlay = not self.show_coverage_overlay
        self._fb_cov_btn.active = self.show_coverage_overlay

    def _toggle_ranges_overlay(self) -> None:
        self.show_ranges_overlay = not self.show_ranges_overlay
        self._fb_rng_btn.active = self.show_ranges_overlay

    # -------------------------------------------------------------------------
    # Clean Banani Reserve Blocks (Pre-Merge Independent Testing)
    # -------------------------------------------------------------------------

    def _handle_fallback_top_bar_event(self, event: pygame.event.Event) -> bool:
        if self._fb_play_btn.handle_event(event):
            return True
        for _, spd_btn in self._fb_speed_btns:
            if spd_btn.handle_event(event):
                return True
        for btn in (
            self._fb_mst_btn,
            self._fb_cov_btn,
            self._fb_rng_btn,
            self._fb_load_btn,
        ):
            if btn.handle_event(event):
                return True
        if (
            self.app.controller is not None
            and self.app.controller.state not in ("PLANNING", "RUNNING")
            and not self._result_modal_open
            and self._fb_result_btn.handle_event(event)
        ):
            return True
        return False

    def _draw_fallback_top_bar(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: Optional["SimulationController"],
    ) -> None:
        """Render a clean Banani KpiClockBar reserve when TopHudBar is not yet merged."""
        bar = self.top_bar_rect
        draw_panel(
            surface,
            bar,
            bg_color=Palette.SURFACE,
            border_color=Palette.BORDER,
            radius=theme.layout.RADIUS_LG,
        )

        # Play / Pause button with native 2D vector Play/Pause glyph.
        self._fb_play_btn.label = ""
        self._fb_play_btn.enabled = ctrl is not None and ctrl.state == "RUNNING"
        self._fb_play_btn.rect = pygame.Rect(bar.x + 14, bar.centery - 18, 36, 36)
        self._fb_play_btn.draw(surface, theme)
        px, py = self._fb_play_btn.rect.center
        glyph_col = Palette.PRIMARY_FG if self._fb_play_btn.enabled else Palette.SUBTLE_TEXT
        if self.app.paused:
            pygame.draw.polygon(
                surface,
                glyph_col,
                [(px - 4, py - 6), (px - 4, py + 6), (px + 6, py)],
            )
        else:
            pygame.draw.rect(surface, glyph_col, pygame.Rect(px - 5, py - 6, 4, 12), border_radius=1)
            pygame.draw.rect(surface, glyph_col, pygame.Rect(px + 2, py - 6, 4, 12), border_radius=1)

        # Clock & progress bar.
        clk_x = self._fb_play_btn.rect.right + 12
        clk_w = 148
        now_s = ctrl.logical_clock if ctrl is not None else 0.0
        max_s = ctrl.config.max_simulation_time if ctrl is not None else 300.0
        ratio = min(1.0, now_s / max_s) if max_s > 0 else 0.0
        pct = int(round(ratio * 100.0))

        clk_txt = theme.fonts.get(12, mono=True, bold=True).render(
            f"{now_s:.1f}s / {max_s:.1f}s",
            True,
            Palette.FOREGROUND,
        )
        pct_txt = theme.fonts.mono_sm.render(f"{pct}%", True, Palette.MUTED_TEXT)
        surface.blit(clk_txt, (clk_x, bar.y + 14))
        surface.blit(pct_txt, (clk_x + clk_w - pct_txt.get_width(), bar.y + 15))
        draw_progress_bar(
            surface,
            pygame.Rect(clk_x, bar.y + 36, clk_w, 7),
            ratio,
            fill_color=Palette.PRIMARY,
            track_color=Palette.MUTED_BG,
            border_color=Palette.BORDER,
            radius=4,
        )

        # Speed buttons (0.5x, 1x, 2x, 4x).
        sx = clk_x + clk_w + 12
        for spd, sbtn in self._fb_speed_btns:
            is_act = abs(self.app.speed_multiplier - spd) < 1e-6
            sbtn.variant = "primary" if is_act else "secondary"
            sbtn.active = is_act
            sbtn.rect = pygame.Rect(sx, bar.centery - 13, 38, 26)
            sbtn.draw(surface, theme)
            sx += 42

        pygame.draw.line(surface, Palette.BORDER, (sx + 6, bar.y + 12), (sx + 6, bar.bottom - 12), 1)
        kx = sx + 16

        if ctrl is not None:
            avail = ctrl.budget.get_available_budget()
            res = ctrl.budget.reserved_budget
            w1 = theme.fonts.get(12, mono=True, bold=True).render(
                f"Disponible: ${avail:,}",
                True,
                Palette.EMERALD,
            )
            w2 = theme.fonts.mono_sm.render(f"Reservado: ${res:,}", True, Palette.AMBER)
            surface.blit(w1, (kx, bar.y + 13))
            surface.blit(w2, (kx, bar.y + 32))
            kx += max(w1.get_width(), w2.get_width()) + 16

            pygame.draw.line(surface, Palette.BORDER, (kx, bar.y + 12), (kx, bar.bottom - 12), 1)
            kx += 14

            h1 = theme.fonts.mono_sm.render("Helicóptero:", True, Palette.VIOLET)
            h2 = theme.fonts.get(12, mono=True, bold=True).render(
                f"{ctrl.helicopter_uses_remaining} / {ctrl.config.helicopter_max_uses} usos",
                True,
                Palette.FOREGROUND,
            )
            surface.blit(h1, (kx, bar.y + 13))
            surface.blit(h2, (kx, bar.y + 30))
            kx += max(h1.get_width(), h2.get_width()) + 16

            alive_u = ctrl.convoy.get_alive_units()
            tot_hp = int(round(sum(u.current_hp for u in alive_u)))
            conv_pill = f"● Convoy vivo: {len(alive_u)}/{len(ctrl.convoy.units)} · HP: {tot_hp}"
            draw_badge(
                surface,
                conv_pill,
                (kx, bar.centery - 13),
                theme.fonts.mono_sm,
                text_color=Palette.FOREGROUND,
                bg_color=Palette.DANGER_SOFT,
                border_color=Palette.DANGER,
                pad_x=10,
                pad_y=5,
                radius=7,
            )

        # Right-edge overlay toggles & Cargar JSON button.
        rx = bar.right - 14
        self._fb_load_btn.rect = pygame.Rect(rx - 102, bar.centery - 14, 102, 28)
        self._fb_load_btn.draw(surface, theme)
        rx = self._fb_load_btn.rect.x - 6

        for btn, bw in (
            (self._fb_rng_btn, 74),
            (self._fb_cov_btn, 80),
            (self._fb_mst_btn, 72),
        ):
            if rx - bw > kx + 200:
                btn.rect = pygame.Rect(rx - bw, bar.centery - 13, bw, 26)
                btn.draw(surface, theme)
                rx = btn.rect.x - 5
            else:
                btn.rect = pygame.Rect(0, 0, 0, 0)

        if ctrl is not None and ctrl.state not in ("PLANNING", "RUNNING") and not self._result_modal_open:
            if rx - 106 > kx + 180:
                self._fb_result_btn.rect = pygame.Rect(rx - 106, bar.centery - 13, 106, 26)
                self._fb_result_btn.draw(surface, theme)

    def _handle_fallback_map_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for entity_pair, chip_rect in self._fb_entity_chips:
                if chip_rect.collidepoint(event.pos):
                    self.command_panel.set_selected_entity(entity_pair)
                    return

    def _draw_fallback_map_canvas(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: Optional["SimulationController"],
    ) -> None:
        """Render a clean Banani reserve frame for Viewport2D + TacticalMapRenderer."""
        self._fb_entity_chips = []
        canvas = self.map_rect
        prev_clip = surface.get_clip()
        surface.set_clip(canvas)
        try:
            draw_tactical_grid(surface, canvas, spacing=26)
        finally:
            surface.set_clip(prev_clip)

        pygame.draw.rect(
            surface,
            Palette.BORDER,
            canvas,
            width=1,
            border_radius=theme.layout.RADIUS_LG,
        )

        card = pygame.Rect(canvas.x + 20, canvas.y + 20, canvas.width - 40, canvas.height - 40)
        draw_panel(
            surface,
            card,
            bg_color=Palette.SURFACE,
            border_color=Palette.BORDER_STRONG,
            radius=10,
        )

        badge_title = (
            "MODO RESPALDO MST (INTEGRANTE 2 PENDIENTE DE MERGE)"
            if self.initial_mode == "mst"
            else "LIENZO TÁCTICO 2D EN RESERVA · VIEWPORT2D + MAPRENDERER (INTEGRANTE 2)"
        )
        draw_badge(
            surface,
            badge_title,
            (card.x + 18, card.y + 16),
            theme.fonts.mono_sm,
            text_color=Palette.PRIMARY,
            bg_color=Palette.EMERALD_SOFT,
            border_color=Palette.EMERALD,
        )

        hdr = theme.fonts.heading.render(
            "Telemetría en Vivo y Puente de Contratos con Paneles (Integrante 3)",
            True,
            Palette.FOREGROUND,
        )
        surface.blit(hdr, (card.x + 18, card.y + 48))

        if ctrl is None:
            msg = (
                "Sin escenario activo. Haz clic en 'Cargar JSON' arriba a la derecha "
                "o pasa --scenario scenarios/corridor_alpha_basic.json por consola."
            )
            draw_wrapped_text(
                surface,
                msg,
                pygame.Rect(card.x + 18, card.y + 84, card.width - 36, 60),
                theme.fonts.body,
                color=Palette.MUTED_TEXT,
            )
            return

        # 1. Live Route Preview Contract verification box.
        g_preview, air_preview = self.command_panel.get_route_preview()
        box1 = pygame.Rect(card.x + 18, card.y + 80, card.width - 36, 56)
        draw_panel(surface, box1, bg_color=Palette.INPUT_BG, border_color=Palette.BORDER, radius=8)
        b1_lbl = theme.fonts.get(11, mono=True, bold=True).render(
            "CONTRATO CommandPanel.get_route_preview() → TacticalMapRenderer:",
            True,
            Palette.CYAN,
        )
        surface.blit(b1_lbl, (box1.x + 12, box1.y + 8))
        if g_preview is not None:
            prev_str = f"Ruta terrestre resaltada: {' → '.join(g_preview)}"
            prev_col = Palette.EMERALD
        elif air_preview is not None:
            prev_str = f"Vector aéreo resaltado: {air_preview[0]} → {air_preview[1]} (vuelo directo)"
            prev_col = Palette.VIOLET
        else:
            prev_str = "Sin previsualización activa (pestaña actual no es Transporte o ruta inválida)."
            prev_col = Palette.MUTED_TEXT
        surface.blit(theme.fonts.mono_sm.render(prev_str, True, prev_col), (box1.x + 12, box1.y + 30))

        # 2. Live Active Transports & Convoy Position telemetry.
        box2 = pygame.Rect(card.x + 18, box1.bottom + 10, card.width - 36, 78)
        draw_panel(surface, box2, bg_color=Palette.INPUT_BG, border_color=Palette.BORDER, radius=8)
        conv = ctrl.convoy
        c_pos = conv.get_current_position(ctrl.maze_graph)
        c_line = (
            f"Estado: {ctrl.state}  |  Escenario: {self.app.scenario_name or 'CLI'}  |  "
            f"Convoy pos=({c_pos[0]:.1f}, {c_pos[1]:.1f}) en '{conv.current_vertex_id}'"
        )
        surface.blit(theme.fonts.mono_sm.render(c_line, True, Palette.FOREGROUND), (box2.x + 12, box2.y + 10))

        if ctrl.active_transports:
            ops_desc = ", ".join(
                f"{op.operation_id}({op.status}→{op.destination_id})"
                for op in ctrl.active_transports[:4]
            )
            t_line = f"Transportes en curso ({len(ctrl.active_transports)}): {ops_desc}"
            t_col = Palette.PRIMARY
        else:
            t_line = "Transportes en curso: 0 (recluta tropas, autoriza despliegue y pulsa ESPACIO)."
            t_col = Palette.MUTED_TEXT
        surface.blit(theme.fonts.mono_sm.render(t_line, True, t_col), (box2.x + 12, box2.y + 32))

        insp_txt = (
            f"Entidad inspeccionada activa: {self.command_panel.selected_entity[0]} · "
            f"{self.command_panel.selected_entity[1]}"
            if self.command_panel.selected_entity
            else "Entidad inspeccionada activa: Ninguna"
        )
        surface.blit(theme.fonts.mono_sm.render(insp_txt, True, Palette.AMBER), (box2.x + 12, box2.y + 53))

        # 3. Interactive Entity Click Simulator (simulates clicking nodes/edges on the 2D map).
        pick_y = box2.bottom + 14
        if pick_y + 50 < card.bottom:
            pick_lbl = theme.fonts.get(11, mono=True, bold=True).render(
                "SIMULADOR DE CLIC EN MAPA → CommandPanel.set_selected_entity(...):",
                True,
                Palette.MUTED_TEXT,
            )
            surface.blit(pick_lbl, (card.x + 18, pick_y))
            pick_y += 22

            entities: List[Tuple[str, str, ColorRGB]] = []
            for tw in ctrl.elevated_graph.get_active_towers():
                entities.append(("TOWER", tw.get_id(), Palette.EMERALD))
            for eid, edge in sorted(ctrl.elevated_graph.edges_by_id.items()):
                if isinstance(edge, Bridge):
                    entities.append(("BRIDGE", eid, Palette.CYAN))
            for cid in sorted(ctrl.maze_graph.edges_by_id.keys()):
                entities.append(("CORRIDOR", cid, Palette.DANGER))

            cx = card.x + 18
            cy = pick_y
            chip_font = theme.fonts.mono_sm
            for kind, eid, accent in entities:
                if cy + 26 > card.bottom - 10:
                    break
                label = f"{kind}: {eid}"
                cw = chip_font.size(label)[0] + 18
                if cx + cw > card.right - 18:
                    cx = card.x + 18
                    cy += 30
                    if cy + 26 > card.bottom - 10:
                        break
                crect = pygame.Rect(cx, cy, cw, 24)
                is_sel = self.command_panel.selected_entity == (kind, eid)
                draw_panel(
                    surface,
                    crect,
                    bg_color=Palette.SURFACE_ALT if is_sel else Palette.INPUT_BG,
                    border_color=Palette.PRIMARY if is_sel else accent,
                    radius=6,
                )
                ts = chip_font.render(label, True, Palette.PRIMARY if is_sel else Palette.FOREGROUND)
                surface.blit(ts, ts.get_rect(center=crect.center))
                self._fb_entity_chips.append(((kind, eid), crect))
                cx += cw + 8

    def _draw_fallback_result_modal(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: "SimulationController",
    ) -> None:
        """Render a minimal fallback result modal only if ResultOverlay is absent."""
        backdrop = pygame.Surface((self.full_rect.width, self.full_rect.height), pygame.SRCALPHA)
        backdrop.fill(Palette.MODAL_BACKDROP)
        surface.blit(backdrop, (0, 0))

        modal = pygame.Rect(self.full_rect.centerx - 260, self.full_rect.centery - 110, 520, 220)
        draw_panel(surface, modal, bg_color=Palette.SURFACE, border_color=Palette.PRIMARY, radius=12)
        title = theme.fonts.heading.render(
            f"Resultado de Simulación: {ctrl.state}",
            True,
            Palette.FOREGROUND,
        )
        surface.blit(title, title.get_rect(centerx=modal.centerx, top=modal.y + 28))

        sub = theme.fonts.mono.render(
            f"Tiempo final: {ctrl.logical_clock:.2f}s · Presupuesto: ${ctrl.budget.get_available_budget()}",
            True,
            Palette.MUTED_TEXT,
        )
        surface.blit(sub, sub.get_rect(centerx=modal.centerx, top=modal.y + 72))

        self._fb_res_inspect_btn.rect = pygame.Rect(modal.x + 28, modal.bottom - 58, 220, 38)
        self._fb_res_load_btn.rect = pygame.Rect(modal.right - 248, modal.bottom - 58, 220, 38)
        self._fb_res_inspect_btn.draw(surface, theme)
        self._fb_res_load_btn.draw(surface, theme)
