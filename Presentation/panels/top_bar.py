"""Top 64px tactical HUD bar (Banani Vista 3 KpiClockBar) for playback and KPIs."""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable, List, Optional, Tuple

import pygame

from Presentation.rendering.draw_helpers import (
    draw_helicopter_icon,
    draw_json_file_icon,
    draw_pause_icon,
    draw_play_icon,
    draw_wallet_icon,
)
from Presentation.theme import Palette, Theme
from Presentation.widgets import Button, draw_panel, draw_progress_bar

if TYPE_CHECKING:
    from Presentation.app import SimulationApp


class TopHudBar:
    """Reusable 64px top HUD bar displaying clock, speed, budget, helicopter, and overlays.

    Translates Banani's ``KpiClockBar`` (``vista3_dashboard.html``) into native
    Pygame 2.x controls. Reads all metrics directly from ``app.controller``
    without implementing any domain logic, and supports both callback-driven
    toggles and direct attribute synchronization with ``SimulationScreen``.
    """

    def __init__(
        self,
        rect: pygame.Rect,
        app: "SimulationApp",
        *,
        on_toggle_mst: Optional[Callable[[], None]] = None,
        on_toggle_coverage: Optional[Callable[[], None]] = None,
        on_toggle_ranges: Optional[Callable[[], None]] = None,
        on_load_json: Optional[Callable[[], None]] = None,
    ) -> None:
        """Initialize the top HUD bar and its interactive controls.

        Args:
            rect: Bounding rectangle on the display surface (standard height 64px).
            app: Shared SimulationApp orchestrator providing controller & playback API.
            on_toggle_mst: Optional callback invoked when 'MST T_E' is clicked.
            on_toggle_coverage: Optional callback invoked when 'Cobertura' is clicked.
            on_toggle_ranges: Optional callback invoked when 'Alcances' is clicked.
            on_load_json: Optional callback invoked when 'Cargar JSON' is clicked.
        """
        self.rect: pygame.Rect = pygame.Rect(rect)
        self.app: "SimulationApp" = app

        self._on_toggle_mst: Optional[Callable[[], None]] = on_toggle_mst
        self._on_toggle_coverage: Optional[Callable[[], None]] = on_toggle_coverage
        self._on_toggle_ranges: Optional[Callable[[], None]] = on_toggle_ranges
        self._on_load_json: Optional[Callable[[], None]] = on_load_json

        # Exposed overlay states synchronized automatically with SimulationScreen.
        self.show_mst: bool = False
        self.show_coverage: bool = False
        self.show_ranges: bool = False

        # Playback controls.
        self._play_btn: Button = Button(
            rect=pygame.Rect(0, 0, 36, 36),
            label="",
            on_click=self.app.toggle_pause,
            variant="primary",
            radius=8,
        )
        self._speed_buttons: List[Tuple[float, Button]] = [
            (
                speed,
                Button(
                    rect=pygame.Rect(0, 0, 36, 26),
                    label=f"{speed:g}x",
                    on_click=lambda s=speed: self.app.set_speed(s),
                    variant="secondary",
                    mono=True,
                    font_size=11,
                    radius=5,
                ),
            )
            for speed in self.app.VALID_SPEEDS
        ]

        # Right-side overlay toggle & JSON loader buttons.
        self._mst_btn: Button = Button(
            rect=pygame.Rect(0, 0, 122, 26),
            label="Rutas mín. (T_E)",
            on_click=self._handle_toggle_mst,
            variant="emerald",
            active=self.show_mst,
            mono=True,
            font_size=11,
            radius=5,
        )
        self._coverage_btn: Button = Button(
            rect=pygame.Rect(0, 0, 78, 26),
            label="Cobertura",
            on_click=self._handle_toggle_coverage,
            variant="emerald",
            active=self.show_coverage,
            mono=True,
            font_size=11,
            radius=5,
        )
        self._ranges_btn: Button = Button(
            rect=pygame.Rect(0, 0, 72, 26),
            label="Alcances",
            on_click=self._handle_toggle_ranges,
            variant="emerald",
            active=self.show_ranges,
            mono=True,
            font_size=11,
            radius=5,
        )
        self._load_btn: Button = Button(
            rect=pygame.Rect(0, 0, 108, 28),
            label="   Cargar JSON",
            on_click=self._handle_load_json,
            variant="ghost",
            mono=True,
            font_size=11,
            radius=6,
        )

        # Cached layout rects updated on init and set_rect().
        self._clock_area: pygame.Rect = pygame.Rect(0, 0, 140, 40)
        self._left_cluster_right: int = 0
        self._right_cluster_left: int = 0
        self._layout_controls()

    # -------------------------------------------------------------------------
    # Layout & Event Handling
    # -------------------------------------------------------------------------

    def set_rect(self, rect: pygame.Rect) -> None:
        """Update HUD bar geometry and recalculate responsive button positions."""
        self.rect = pygame.Rect(rect)
        self._layout_controls()

    def _layout_controls(self) -> None:
        """Position playback buttons on the left and overlay/JSON buttons on the right."""
        bar = self.rect
        cy = bar.centery

        # Left playback block: Play/Pause + Clock + Speed multipliers.
        self._play_btn.rect = pygame.Rect(bar.x + 12, cy - 18, 36, 36)
        clock_w = 148 if bar.width >= 1360 else 128
        self._clock_area = pygame.Rect(self._play_btn.rect.right + 10, bar.y + 11, clock_w, 42)

        sx = self._clock_area.right + 10
        for _, btn in self._speed_buttons:
            btn.rect = pygame.Rect(sx, cy - 13, 36, 26)
            sx += 40
        self._left_cluster_right = sx + 6

        # Right button cluster anchored to bar.right.
        rx = bar.right - 12
        self._load_btn.rect = pygame.Rect(rx - 108, cy - 14, 108, 28)
        rx = self._load_btn.rect.left - 6
        self._ranges_btn.rect = pygame.Rect(rx - 72, cy - 13, 72, 26)
        rx = self._ranges_btn.rect.left - 6
        self._coverage_btn.rect = pygame.Rect(rx - 78, cy - 13, 78, 26)
        rx = self._coverage_btn.rect.left - 6
        self._mst_btn.rect = pygame.Rect(rx - 122, cy - 13, 122, 26)
        self._right_cluster_left = self._mst_btn.rect.left - 10

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Process clicks and hover states across all HUD buttons.

        Args:
            event: Incoming Pygame event.

        Returns:
            True if any HUD control handled the event; False otherwise.
        """
        if self._play_btn.handle_event(event):
            return True
        for _, btn in self._speed_buttons:
            if btn.handle_event(event):
                return True
        for btn in (self._mst_btn, self._coverage_btn, self._ranges_btn, self._load_btn):
            if btn.handle_event(event):
                return True
        return False

    # -------------------------------------------------------------------------
    # Rendering
    # -------------------------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        theme: Theme,
        show_mst: Optional[bool] = None,
        show_coverage: Optional[bool] = None,
        show_ranges: Optional[bool] = None,
    ) -> None:
        """Render the complete Banani top HUD bar onto surface.

        Args:
            surface: Target Pygame display surface.
            theme: Shared Theme instance providing Palette, LayoutMetrics, and fonts.
            show_mst: Optional external override for the 'MST T_E' toggle visual state.
            show_coverage: Optional external override for the 'Cobertura' toggle state.
            show_ranges: Optional external override for the 'Alcances' toggle state.
        """
        if show_mst is not None:
            self.show_mst = bool(show_mst)
        if show_coverage is not None:
            self.show_coverage = bool(show_coverage)
        if show_ranges is not None:
            self.show_ranges = bool(show_ranges)

        bar = self.rect
        ctrl = self.app.controller
        draw_panel(
            surface,
            bar,
            bg_color=Palette.SURFACE,
            border_color=Palette.BORDER,
            radius=theme.layout.RADIUS_LG,
        )

        # 1. Play / Pause button with vector glyph.
        is_running = ctrl is not None and ctrl.state == "RUNNING"
        self._play_btn.enabled = is_running
        self._play_btn.draw(surface, theme)
        glyph_col = Palette.PRIMARY_FG if is_running else Palette.SUBTLE_TEXT
        if self.app.paused or not is_running:
            draw_play_icon(surface, self._play_btn.rect.center, glyph_col, size=12)
        else:
            draw_pause_icon(surface, self._play_btn.rect.center, glyph_col, size=12)

        # 2. Logical simulation clock & progress bar.
        now_s = float(ctrl.logical_clock) if ctrl is not None else 0.0
        max_s = float(ctrl.config.max_simulation_time) if ctrl is not None else 300.0
        ratio = min(1.0, now_s / max_s) if max_s > 0.0 else 0.0
        pct = int(round(ratio * 100.0))

        clk_surf = theme.fonts.get(12, mono=True, bold=True).render(
            f"{now_s:.1f}s / {max_s:.1f}s", True, Palette.FOREGROUND
        )
        pct_surf = theme.fonts.mono_sm.render(f"{pct}%", True, Palette.MUTED_TEXT)
        surface.blit(clk_surf, (self._clock_area.x, self._clock_area.y + 3))
        surface.blit(
            pct_surf,
            (self._clock_area.right - pct_surf.get_width(), self._clock_area.y + 4),
        )
        draw_progress_bar(
            surface,
            pygame.Rect(self._clock_area.x, self._clock_area.y + 25, self._clock_area.width, 6),
            ratio,
            fill_color=Palette.PRIMARY,
            track_color=Palette.MUTED_BG,
            border_color=Palette.BORDER,
            radius=2,
        )

        # 3. Speed multiplier buttons (0.5x | 1x | 2x | 4x).
        for speed, btn in self._speed_buttons:
            is_selected = abs(self.app.speed_multiplier - speed) < 1e-6
            btn.variant = "primary" if is_selected else "secondary"
            btn.active = is_selected
            btn.draw(surface, theme)

        # Vertical divider after playback block.
        kx = self._left_cluster_right
        self._draw_divider(surface, kx)
        kx += 12

        # 4. Domain KPIs (Budget, Helicopter uses, Convoy status).
        if ctrl is not None:
            kx = self._draw_budget_kpi(surface, theme, ctrl, kx)
            self._draw_divider(surface, kx)
            kx += 12
            kx = self._draw_helicopter_kpi(surface, theme, ctrl, kx)
            self._draw_divider(surface, kx)
            kx += 12
            avail_convoy_w = self._right_cluster_left - kx
            if avail_convoy_w >= 120:
                self._draw_convoy_pill(surface, theme, ctrl, kx, avail_convoy_w)
        else:
            no_scen = theme.fonts.mono_sm.render(
                "Sin escenario activo", True, Palette.MUTED_TEXT
            )
            surface.blit(no_scen, (kx, bar.centery - no_scen.get_height() // 2))

        # 5. Right-side overlay toggle pills & Load JSON button.
        self._sync_overlay_button(self._mst_btn, self.show_mst)
        self._sync_overlay_button(self._coverage_btn, self.show_coverage)
        self._sync_overlay_button(self._ranges_btn, self.show_ranges)
        for btn in (self._mst_btn, self._coverage_btn, self._ranges_btn, self._load_btn):
            btn.draw(surface, theme)

        # Crisp vector JSON icon inside the left side of the Load JSON button.
        draw_json_file_icon(
            surface,
            (self._load_btn.rect.x + 14, self._load_btn.rect.centery),
            Palette.PRIMARY,
            size=12,
        )

    # -------------------------------------------------------------------------
    # Internal KPI Renderers & Toggle Handlers
    # -------------------------------------------------------------------------

    def _draw_divider(self, surface: pygame.Surface, x: int) -> None:
        """Draw a subtle vertical separator line inside the top HUD bar."""
        pygame.draw.line(
            surface, Palette.BORDER, (x, self.rect.y + 12), (x, self.rect.bottom - 12), 1
        )

    def _draw_budget_kpi(
        self, surface: pygame.Surface, theme: Theme, ctrl: object, start_x: int
    ) -> int:
        """Draw wallet icon plus available and reserved credits; return next X."""
        bar = self.rect
        draw_wallet_icon(surface, (start_x + 8, bar.centery), Palette.EMERALD, size=14)
        tx = start_x + 22
        avail = int(ctrl.budget.get_available_budget())  # type: ignore[attr-defined]
        reserved = int(ctrl.budget.reserved_budget)  # type: ignore[attr-defined]
        line1 = theme.fonts.get(12, mono=True, bold=True).render(
            f"Disponible: ${avail:,}", True, Palette.EMERALD
        )
        line2 = theme.fonts.mono_sm.render(
            f"Reservado: ${reserved:,}", True, Palette.AMBER
        )
        surface.blit(line1, (tx, bar.y + 13))
        surface.blit(line2, (tx, bar.y + 32))
        return tx + max(line1.get_width(), line2.get_width()) + 12

    def _draw_helicopter_kpi(
        self, surface: pygame.Surface, theme: Theme, ctrl: object, start_x: int
    ) -> int:
        """Draw helicopter icon and remaining/max air uses; return next X."""
        bar = self.rect
        rem = int(ctrl.helicopter_uses_remaining)  # type: ignore[attr-defined]
        max_u = int(ctrl.config.helicopter_max_uses)  # type: ignore[attr-defined]
        icon_col = Palette.VIOLET if rem > 0 else Palette.SUBTLE_TEXT
        draw_helicopter_icon(surface, (start_x + 9, bar.centery), icon_col, size=14)
        tx = start_x + 24
        line1 = theme.fonts.mono_sm.render("Helicóptero:", True, Palette.MUTED_TEXT)
        line2 = theme.fonts.get(12, mono=True, bold=True).render(
            f"{rem} / {max_u} usos",
            True,
            Palette.FOREGROUND if rem > 0 else Palette.SUBTLE_TEXT,
        )
        surface.blit(line1, (tx, bar.y + 13))
        surface.blit(line2, (tx, bar.y + 30))
        return tx + max(line1.get_width(), line2.get_width()) + 12

    def _draw_convoy_pill(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: object,
        start_x: int,
        max_width: int,
    ) -> None:
        """Draw Banani semantic status pill summarizing alive enemy convoy units and HP."""
        convoy = ctrl.convoy  # type: ignore[attr-defined]
        alive_units = convoy.get_alive_units()
        total_units = len(convoy.units)
        total_hp = int(round(sum(float(u.current_hp) for u in alive_units)))
        state = str(ctrl.state)  # type: ignore[attr-defined]

        if state == "VICTORY_ELIMINATION" or not alive_units:
            dot_col, bg_col, brd_col = Palette.EMERALD, Palette.EMERALD_SOFT, Palette.EMERALD
            full_text = f"Convoy eliminado (0/{total_units})"
            short_text = f"Convoy: 0/{total_units}"
        elif state == "DEFEAT":
            dot_col, bg_col, brd_col = Palette.DANGER, Palette.DANGER_SOFT, Palette.DANGER
            full_text = f"Convoy escapó ({len(alive_units)}/{total_units})"
            short_text = f"Escapó {len(alive_units)}/{total_units}"
        elif state == "VICTORY_RESISTANCE":
            dot_col, bg_col, brd_col = Palette.PRIMARY, Palette.EMERALD_SOFT, Palette.PRIMARY
            full_text = f"Resistencia lograda · {len(alive_units)}/{total_units}"
            short_text = f"Resistencia · {len(alive_units)}/{total_units}"
        else:
            dot_col, bg_col, brd_col = Palette.DANGER, Palette.DANGER_SOFT, Palette.DANGER
            full_text = f"Convoy vivo: {len(alive_units)}/{total_units} · HP Total: {total_hp}"
            short_text = f"Convoy: {len(alive_units)}/{total_units} · HP {total_hp}"

        font = theme.fonts.mono_sm
        text = full_text if font.size(full_text)[0] + 34 <= max_width else short_text
        label_surf = font.render(text, True, Palette.FOREGROUND)
        pill_w = min(max_width, label_surf.get_width() + 30)
        pill_h = 30
        pill = pygame.Rect(start_x, self.rect.centery - pill_h // 2, pill_w, pill_h)

        draw_panel(surface, pill, bg_color=bg_col, border_color=brd_col, radius=8)
        pygame.draw.circle(surface, dot_col, (pill.x + 12, pill.centery), 4)
        surface.blit(
            label_surf,
            (pill.x + 22, pill.centery - label_surf.get_height() // 2),
        )

    @staticmethod
    def _sync_overlay_button(button: Button, is_on: bool) -> None:
        """Apply Banani soft-emerald (ON) vs subtle ghost (OFF) overlay pill styling."""
        button.active = False
        button.variant = "emerald" if is_on else "ghost"

    def _handle_toggle_mst(self) -> None:
        self.show_mst = not self.show_mst
        if self._on_toggle_mst is not None:
            self._on_toggle_mst()

    def _handle_toggle_coverage(self) -> None:
        self.show_coverage = not self.show_coverage
        if self._on_toggle_coverage is not None:
            self._on_toggle_coverage()

    def _handle_toggle_ranges(self) -> None:
        self.show_ranges = not self.show_ranges
        if self._on_toggle_ranges is not None:
            self._on_toggle_ranges()

    def _handle_load_json(self) -> None:
        if self._on_load_json is not None:
            self._on_load_json()
        else:
            self.app.switch_view("welcome")
