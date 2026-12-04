"""Full-window MST defense planning review screen (Banani Vista 2)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional, Tuple

import pygame

from Presentation.map_renderer import TacticalMapRenderer
from Presentation.panels.mst_panel import MstPanel
from Presentation.rendering.draw_helpers import (
    draw_json_file_icon,
    draw_play_icon,
)
from Presentation.screens.base_screen import BaseScreen
from Presentation.theme import Palette
from Presentation.viewport import Viewport2D
from Presentation.widgets import Button, draw_panel

if TYPE_CHECKING:
    from Presentation.app import SimulationApp


class MstScreen(BaseScreen):
    """Pre-combat planning screen composing Viewport2D, TacticalMapRenderer, and MstPanel.

    Faithfully translates Banani's ``PlanificacionDefensaMST`` (``vista2_mst.html``)
    into a pure composition screen:
      - 58px top planning header with loaded scenario pill, planning phase badge,
        and the primary CTA button to transition to the live Dashboard.
      - Center-left interactive shared-plane map (``Viewport2D`` +
        ``TacticalMapRenderer`` in ``planning_mode=True``).
      - Right 400px ``MstPanel`` displaying read-only ``planning_summary`` metrics,
        selected tower cards, and three overlay toggle switches.
      - Bottom keyboard-shortcut and command-consensus status strip.
    """

    FOOTER_HEIGHT: int = 30

    def __init__(self, app: "SimulationApp") -> None:
        """Initialize the MST planning screen and compose its child components."""
        super().__init__(app)

        self._header_rect: pygame.Rect = pygame.Rect(0, 0, 100, 58)
        self._map_rect: pygame.Rect = pygame.Rect(0, 0, 100, 100)
        self._panel_rect: pygame.Rect = pygame.Rect(0, 0, 400, 100)
        self._footer_rect: pygame.Rect = pygame.Rect(0, 0, 100, self.FOOTER_HEIGHT)

        self._show_grid: bool = True
        self._selected_entity: Optional[Tuple[str, str]] = None
        self._fitted_controller_id: Optional[int] = None

        self._confirm_btn: Button = Button(
            rect=pygame.Rect(0, 0, 286, 38),
            label="   Confirmar e Iniciar Enfrentamiento",
            on_click=self._on_confirm_and_start,
            variant="emerald",
            active=True,
            font_size=13,
            radius=8,
        )

        self._recompute_layout(*self.app.window_size)
        self.viewport: Viewport2D = Viewport2D(self._map_rect)
        self.map_renderer: TacticalMapRenderer = TacticalMapRenderer()
        self.mst_panel: MstPanel = MstPanel(
            rect=self._panel_rect,
            on_select_tower=self._on_tower_card_selected,
        )

    # -------------------------------------------------------------------------
    # BaseScreen Lifecycle
    # -------------------------------------------------------------------------

    def on_enter(self) -> None:
        """Keep simulation paused during planning review and frame both graphs."""
        self.app.set_paused(True)
        ctrl = self.app.controller
        if ctrl is not None and ctrl.state == "PLANNING":
            ctrl.initialize_defense_plan()
        self._ensure_fitted(ctrl)

    def on_exit(self) -> None:
        """Clean hook called right before switching to another screen."""

    def on_resize(self, width: int, height: int) -> None:
        """Recompute header, map, panel, and footer geometry on window resize."""
        self._recompute_layout(width, height)
        self.viewport.set_rect(self._map_rect)
        self.mst_panel.set_rect(self._panel_rect)
        self._fitted_controller_id = None
        self._ensure_fitted(self.app.controller)

    def handle_event(self, event: pygame.event.Event) -> None:
        """Route keyboard shortcuts, CTA button, MstPanel, and map interactions."""
        ctrl = self.app.controller

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                if ctrl is not None:
                    self._on_confirm_and_start()
                return
            if event.key == pygame.K_g:
                self._show_grid = not self._show_grid
                return

        if self._confirm_btn.handle_event(event):
            return

        if self.mst_panel.handle_event(event):
            return

        if self.viewport.handle_event(event):
            return

        if (
            ctrl is not None
            and event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self._map_rect.collidepoint(event.pos)
        ):
            picked = self.viewport.pick_entity(
                event.pos, ctrl.elevated_graph, ctrl.maze_graph
            )
            self._selected_entity = picked
            if picked is not None and picked[0] == "elevated_vertex":
                active_ids = {t.get_id() for t in ctrl.elevated_graph.get_active_towers()}
                if picked[1] in active_ids:
                    self.mst_panel.set_selected_tower(picked[1])

    def update(self, dt: float) -> None:
        """Keep viewport synced to controller and advance map UI animations."""
        ctrl = self.app.controller
        self._ensure_fitted(ctrl)
        self.map_renderer.update(dt, controller=ctrl)

    def draw(self, surface: pygame.Surface) -> None:
        """Render the complete Banani Vista 2 MST planning workspace."""
        theme = self.app.theme
        ctrl = self.app.controller
        surface.fill(Palette.BACKGROUND)

        self._draw_header(surface, ctrl)

        self.map_renderer.draw(
            surface,
            self.viewport,
            theme,
            ctrl,
            show_mst=self.mst_panel.show_mst,
            show_coverage=self.mst_panel.show_coverage,
            show_surveillance=self.mst_panel.show_surveillance,
            show_ranges=False,
            show_grid=self._show_grid,
            planning_mode=True,
            selected_entity=self._selected_entity,
        )

        self.mst_panel.draw(surface, theme, ctrl)
        self._draw_footer(surface, ctrl)

    # -------------------------------------------------------------------------
    # Layout & Component Synchronization Helpers
    # -------------------------------------------------------------------------

    def _recompute_layout(self, width: int, height: int) -> None:
        """Compute responsive Banani Vista 2 regions for the current window size."""
        layout = self.app.theme.layout
        pad = layout.PAD_MD  # 16px
        header_h = layout.MST_HEADER_HEIGHT  # 58px
        panel_w = layout.MST_PANEL_WIDTH  # 400px

        self._header_rect = pygame.Rect(0, 0, width, header_h)
        self._footer_rect = pygame.Rect(
            pad, height - self.FOOTER_HEIGHT - 4, width - pad * 2, self.FOOTER_HEIGHT
        )

        body_top = header_h + pad
        body_h = max(240, self._footer_rect.top - body_top - 8)
        self._panel_rect = pygame.Rect(width - pad - panel_w, body_top, panel_w, body_h)
        self._map_rect = pygame.Rect(
            pad, body_top, max(280, self._panel_rect.left - pad * 2), body_h
        )

        btn_w = 290
        self._confirm_btn.rect = pygame.Rect(
            width - pad - btn_w, (header_h - 38) // 2, btn_w, 38
        )

    def _ensure_fitted(self, ctrl: Optional[Any]) -> None:
        """Auto-fit Viewport2D once per loaded controller and sync initial selection."""
        if ctrl is None:
            self._fitted_controller_id = None
            return
        if self._fitted_controller_id == id(ctrl):
            return
        self._fitted_controller_id = id(ctrl)
        self.viewport.fit_graphs(ctrl.elevated_graph, ctrl.maze_graph, padding=64)

        selections = ctrl.planning_summary.get("selections", [])
        if selections:
            first_tid = str(selections[0].get("tower_id", ""))
            self.mst_panel.set_selected_tower(first_tid)
            self._selected_entity = ("elevated_vertex", first_tid)

    def _on_tower_card_selected(self, tower_id: str) -> None:
        """Highlight the corresponding tower node on the map when a card is clicked."""
        self._selected_entity = ("elevated_vertex", tower_id)

    def _on_confirm_and_start(self) -> None:
        """Transition from pre-combat MST inspection to the live tactical Dashboard."""
        if self.app.controller is None:
            self.app.switch_view("welcome")
            return
        self.app.switch_view("dashboard")

    # -------------------------------------------------------------------------
    # Header & Footer Rendering (Banani Vista 2)
    # -------------------------------------------------------------------------

    def _draw_header(self, surface: pygame.Surface, ctrl: Optional[Any]) -> None:
        """Render the 58px top planning bar with file pill, phase badge, and CTA."""
        theme = self.app.theme
        hdr = self._header_rect
        pygame.draw.rect(surface, Palette.SURFACE, hdr)
        pygame.draw.line(
            surface, Palette.BORDER, (hdr.left, hdr.bottom - 1), (hdr.right, hdr.bottom - 1), 1
        )

        x = 20
        cy = hdr.centery

        # 1. Loaded scenario JSON pill.
        scen_name = self.app.scenario_name or "sin_escenario.json"
        name_surf = theme.fonts.get(12, mono=True, bold=True).render(
            scen_name, True, Palette.FOREGROUND
        )
        status_str = "válido" if ctrl is not None else "pendiente"
        status_col = Palette.EMERALD if ctrl is not None else Palette.AMBER
        status_surf = theme.fonts.mono_sm.render(f"· {status_str}", True, status_col)

        file_w = 26 + name_surf.get_width() + 8 + status_surf.get_width() + 14
        file_pill = pygame.Rect(x, cy - 15, file_w, 30)
        draw_panel(
            surface, file_pill, bg_color=Palette.INPUT_BG, border_color=Palette.BORDER, radius=6
        )
        draw_json_file_icon(surface, (file_pill.x + 14, cy), Palette.PRIMARY, size=12)
        surface.blit(name_surf, (file_pill.x + 26, cy - name_surf.get_height() // 2))
        surface.blit(
            status_surf,
            (file_pill.x + 26 + name_surf.get_width() + 8, cy - status_surf.get_height() // 2),
        )
        x = file_pill.right + 12

        # 2. Planning phase status badge (amber).
        now_s = float(ctrl.logical_clock) if ctrl is not None else 0.0
        max_s = float(ctrl.config.max_simulation_time) if ctrl is not None else 300.0
        phase_txt = f"FASE DE PLANIFICACIÓN (PAUSA · {now_s:.2f}s / {max_s:.1f}s)"
        phase_surf = theme.fonts.get(11, mono=True, bold=True).render(
            phase_txt, True, Palette.AMBER
        )
        phase_pill = pygame.Rect(x, cy - 15, phase_surf.get_width() + 30, 30)
        draw_panel(
            surface, phase_pill, bg_color=Palette.AMBER_SOFT, border_color=Palette.AMBER, radius=6
        )
        pygame.draw.circle(surface, Palette.AMBER, (phase_pill.x + 12, cy), 4)
        surface.blit(phase_surf, (phase_pill.x + 22, cy - phase_surf.get_height() // 2))

        # 3. Advisory hint (shown when horizontal space permits).
        hint_txt = "Revisa T_E antes de desplegar — sin retorno tras iniciar"
        hint_surf = theme.fonts.mono_sm.render(hint_txt, True, Palette.MUTED_TEXT)
        hint_x = self._confirm_btn.rect.left - hint_surf.get_width() - 18
        if hint_x > phase_pill.right + 16:
            surface.blit(hint_surf, (hint_x, cy - hint_surf.get_height() // 2))

        # 4. Primary emerald CTA button with vector Play glyph.
        self._confirm_btn.enabled = ctrl is not None
        self._confirm_btn.draw(surface, theme)
        icon_col = Palette.PRIMARY_FG if ctrl is not None else Palette.SUBTLE_TEXT
        draw_play_icon(
            surface,
            (self._confirm_btn.rect.x + 18, self._confirm_btn.rect.centery),
            icon_col,
            size=10,
        )

    def _draw_footer(self, surface: pygame.Surface, ctrl: Optional[Any]) -> None:
        """Render the bottom keyboard shortcut guide and commander consensus line."""
        theme = self.app.theme
        ftr = self._footer_rect

        left_txt = (
            "ESPACIO: confirmar · G: alternar grilla · "
            "Rueda/Clic der.: zoom/paneo · 0: centrar"
        )
        left_surf = theme.fonts.mono_sm.render(left_txt, True, Palette.MUTED_TEXT)
        surface.blit(left_surf, (ftr.x + 4, ftr.centery - left_surf.get_height() // 2))

        if ctrl is not None:
            sel_n = len(ctrl.planning_summary.get("selections", []))
            k_max = int(ctrl.config.k_max_towers)
            right_txt = (
                f"Floyd § Warshall § Kruskal — consenso de comandantes: "
                f"APROBADO {sel_n}/{k_max}"
            )
        else:
            right_txt = "Floyd § Warshall § Kruskal — esperando escenario JSON"
        right_surf = theme.fonts.mono_sm.render(right_txt, True, Palette.MUTED_TEXT)
        surface.blit(
            right_surf,
            (ftr.right - right_surf.get_width() - 4, ftr.centery - right_surf.get_height() // 2),
        )
