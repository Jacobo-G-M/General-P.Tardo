"""Welcome and validated JSON scenario loader screen (Banani Vista 1)."""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import TYPE_CHECKING, List, Optional, Tuple

import pygame

from Presentation.file_dialog import ScenarioFileDialog, ScenarioLoadResult
from Presentation.screens.base_screen import BaseScreen
from Presentation.theme import Palette
from Presentation.widgets import draw_panel, draw_wrapped_text

if TYPE_CHECKING:
    from Presentation.app import SimulationApp


class WelcomeScreen(BaseScreen):
    """Initial command-center screen for selecting and validating a JSON scenario.

    Faithfully translates ``banani_views/vista1_inicio.html`` into native 2D Pygame:
    - Cached tactical obsidian background with radial glows, dual coordinate grid,
      decorative vector graph topology, and corner telemetry coordinates.
    - Top command header bar and university phase badge.
    - Centered 860px terminal-framed hero card with primary CTA button wired to
      ``ScenarioFileDialog``, three system capability pills, a dismissible red
      validation banner for malformed/invalid JSON files, and a status footer.
    """

    SAMPLE_DEV_ERROR: Tuple[str, str] = (
        "ERR_GM_004",
        "Error de validación en escenario: El grafo del laberinto (G_M) "
        "no tiene camino inicial válido entre ENTRY y EXIT.",
    )

    def __init__(
        self,
        app: "SimulationApp",
        file_dialog: Optional[ScenarioFileDialog] = None,
    ) -> None:
        super().__init__(app)
        self._file_dialog: ScenarioFileDialog = (
            file_dialog if file_dialog is not None else ScenarioFileDialog()
        )
        self._error_code: Optional[str] = None
        self._error_message: Optional[str] = None
        self._last_file_name: str = ""
        self._last_vertex_count: int = 0
        self._last_edge_count: int = 0

        self._bg_cache: Optional[pygame.Surface] = None
        self._bg_cache_size: Tuple[int, int] = (0, 0)

        self._cta_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._dismiss_error_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._cta_hovered: bool = False
        self._dismiss_hovered: bool = False
        self._elapsed_seconds: float = 0.0

    # -------------------------------------------------------------------------
    # Lifecycle & Public Helpers
    # -------------------------------------------------------------------------

    def on_enter(self) -> None:
        """Refresh footer metadata if a scenario was already loaded in the app."""
        ctrl = self.app.controller
        if ctrl is not None:
            self._last_file_name = self.app.scenario_name
            self._last_vertex_count = len(ctrl.elevated_graph.vertices_by_id) + len(
                ctrl.maze_graph.vertices_by_id
            )
            self._last_edge_count = len(ctrl.elevated_graph.edges_by_id) + len(
                ctrl.maze_graph.edges_by_id
            )

    def on_resize(self, width: int, height: int) -> None:
        """Invalidate cached background surface so it redraws at the new size."""
        self._bg_cache = None
        self._bg_cache_size = (0, 0)

    def set_validation_error(self, error_code: str, error_message: str) -> None:
        """Display the dismissible red validation banner with a diagnostic code."""
        self._error_code = error_code
        self._error_message = error_message

    def clear_validation_error(self) -> None:
        """Hide the red validation banner."""
        self._error_code = None
        self._error_message = None
        self._dismiss_hovered = False

    def trigger_scenario_load(self) -> ScenarioLoadResult:
        """Open the native JSON file picker, validate, and navigate to MST on success."""
        result = self._file_dialog.open_dialog_result()
        if result.cancelled:
            return result

        if result.file_name:
            self._last_file_name = result.file_name

        if result.ok and result.controller is not None:
            self.clear_validation_error()
            self._last_vertex_count = result.vertex_count
            self._last_edge_count = result.edge_count
            self.app.load_controller(
                controller=result.controller,
                scenario_name=result.file_name,
                auto_initialize_plan=True,
            )
            self.app.switch_view("mst")
            return result

        self.set_validation_error(
            result.error_code or "ERR_SCHEMA_003",
            result.error_message
            or "Error de validación en escenario: el archivo JSON no cumple el esquema.",
        )
        return result

    # -------------------------------------------------------------------------
    # Event & Update Handling
    # -------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle mouse interactions for the CTA button and dismissible error banner."""
        if event.type == pygame.MOUSEMOTION:
            self._cta_hovered = self._cta_rect.collidepoint(event.pos)
            self._dismiss_hovered = bool(
                self._error_message and self._dismiss_error_rect.collidepoint(event.pos)
            )
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._cta_rect.collidepoint(event.pos):
                self.trigger_scenario_load()
            elif self._error_message and self._dismiss_error_rect.collidepoint(event.pos):
                self.clear_validation_error()
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.trigger_scenario_load()
            elif event.key == pygame.K_ESCAPE and self._error_message:
                self.clear_validation_error()
            elif event.key == pygame.K_e and self.app.dev_shortcuts:
                # Dev-mode helper to visually preview the Banani ValidationBanner.
                if self._error_message:
                    self.clear_validation_error()
                else:
                    self.set_validation_error(*self.SAMPLE_DEV_ERROR)

    def update(self, dt: float) -> None:
        """Advance subtle ambient indicator phase."""
        self._elapsed_seconds += max(0.0, float(dt))

    # -------------------------------------------------------------------------
    # Cached Tactical Background (from Banani TacticalBackground.jsx)
    # -------------------------------------------------------------------------

    def _ensure_background(self, width: int, height: int) -> pygame.Surface:
        """Build and cache the obsidian tactical background with vector graph overlay."""
        if self._bg_cache is not None and self._bg_cache_size == (width, height):
            return self._bg_cache

        bg = pygame.Surface((width, height))
        bg.fill(Palette.BACKGROUND)

        # 1. Smooth radial glows (top-center lime and bottom-center teal).
        glow_layer = pygame.Surface((width, height), pygame.SRCALPHA)
        for step in range(18, 0, -1):
            frac = step / 18.0
            rx = int(width * 0.44 * frac)
            ry = int(height * 0.30 * frac)
            ell = pygame.Rect(0, 0, rx * 2, ry * 2)
            ell.center = (width // 2, int(height * 0.38))
            pygame.draw.ellipse(glow_layer, (*Palette.PRIMARY, 2), ell)

        for step in range(14, 0, -1):
            frac = step / 14.0
            rx = int(width * 0.48 * frac)
            ry = int(height * 0.30 * frac)
            ell = pygame.Rect(0, 0, rx * 2, ry * 2)
            ell.center = (width // 2, height)
            pygame.draw.ellipse(glow_layer, (*Palette.TEAL, 2), ell)

        # Subtle top fade strip matching Banani's 220px top ambient wash.
        top_wash_h = min(220, height // 3)
        for y in range(0, top_wash_h, 3):
            alpha = int(12 * (1.0 - y / float(max(1, top_wash_h))))
            if alpha > 0:
                pygame.draw.rect(glow_layer, (*Palette.PRIMARY, alpha), (0, y, width, 3))
        bg.blit(glow_layer, (0, 0))

        # 2. Dual tactical grid (24px fine grid + 120px major grid).
        grid_layer = pygame.Surface((width, height), pygame.SRCALPHA)
        minor_color = (120, 180, 150, 13)
        major_color = (120, 180, 150, 24)
        for x in range(0, width, 24):
            color = major_color if x % 120 == 0 else minor_color
            pygame.draw.line(grid_layer, color, (x, 0), (x, height), 1)
        for y in range(0, height, 24):
            color = major_color if y % 120 == 0 else minor_color
            pygame.draw.line(grid_layer, color, (0, y), (width, y), 1)
        bg.blit(grid_layer, (0, 0))

        # 3. Decorative background graph topology scaled from Banani's 1440x860 SVG.
        sx = width / 1440.0
        sy = height / 860.0

        def pt(x: float, y: float) -> Tuple[int, int]:
            return (int(round(x * sx)), int(round(y * sy)))

        net_layer = pygame.Surface((width, height), pygame.SRCALPHA)
        main_chain = [
            pt(0, 620),
            pt(240, 520),
            pt(430, 560),
            pt(640, 380),
            pt(880, 420),
            pt(1100, 300),
            pt(1440, 360),
        ]
        for idx in range(len(main_chain) - 1):
            self._draw_dashed_line(
                net_layer,
                (42, 74, 63, 130),
                main_chain[idx],
                main_chain[idx + 1],
                dash_len=5,
                gap_len=7,
            )

        branches = [
            (pt(120, 0), pt(240, 520), 85),
            (pt(240, 520), pt(180, 860), 85),
            (pt(640, 380), pt(560, 860), 85),
            (pt(880, 420), pt(980, 860), 85),
            (pt(1100, 300), pt(1150, 0), 85),
            (pt(0, 220), pt(430, 560), 65),
            (pt(430, 560), pt(520, 860), 65),
            (pt(1440, 620), pt(1100, 300), 95),
        ]
        for start, end, alpha in branches:
            pygame.draw.line(net_layer, (42, 74, 63, alpha), start, end, 1)

        nodes = [
            (pt(240, 520), 7, Palette.PRIMARY, 3),
            (pt(430, 560), 5, Palette.TEAL, 2),
            (pt(640, 380), 7, Palette.PRIMARY, 3),
            (pt(880, 420), 6, Palette.TEAL, 2),
            (pt(1100, 300), 7, Palette.PRIMARY, 3),
        ]
        for center, outer_r, dot_color, inner_r in nodes:
            pygame.draw.circle(net_layer, (*Palette.SURFACE, 210), center, outer_r)
            pygame.draw.circle(net_layer, (62, 107, 92, 180), center, outer_r, 1)
            pygame.draw.circle(net_layer, (*dot_color, 215), center, inner_r)

        bg.blit(net_layer, (0, 0))
        self._bg_cache = bg
        self._bg_cache_size = (width, height)
        return bg

    @staticmethod
    def _draw_dashed_line(
        surface: pygame.Surface,
        color: Tuple[int, int, int, int],
        start: Tuple[int, int],
        end: Tuple[int, int],
        dash_len: int = 5,
        gap_len: int = 6,
    ) -> None:
        """Draw a clean 2D dashed line segment on an RGBA surface."""
        dx = end[0] - start[0]
        dy = end[1] - start[1]
        length = math.hypot(dx, dy)
        if length <= 1e-6:
            return
        step = dash_len + gap_len
        ux, uy = dx / length, dy / length
        dist = 0.0
        while dist < length:
            seg_end = min(length, dist + dash_len)
            p1 = (int(start[0] + ux * dist), int(start[1] + uy * dist))
            p2 = (int(start[0] + ux * seg_end), int(start[1] + uy * seg_end))
            pygame.draw.line(surface, color, p1, p2, 1)
            dist += step

    # -------------------------------------------------------------------------
    # Crisp Vector Icon Helpers (pure Pygame 2D)
    # -------------------------------------------------------------------------

    @staticmethod
    def _draw_shield_icon(surface: pygame.Surface, center: Tuple[int, int], color: Tuple[int, int, int]) -> None:
        cx, cy = center
        points = [
            (cx, cy - 8),
            (cx + 7, cy - 5),
            (cx + 6, cy + 2),
            (cx, cy + 8),
            (cx - 6, cy + 2),
            (cx - 7, cy - 5),
        ]
        pygame.draw.polygon(surface, color, points, width=2)

    @staticmethod
    def _draw_folder_icon(surface: pygame.Surface, center: Tuple[int, int], color: Tuple[int, int, int]) -> None:
        cx, cy = center
        body = pygame.Rect(cx - 9, cy - 4, 18, 12)
        pygame.draw.rect(surface, color, body, width=2, border_radius=2)
        tab = [(cx - 9, cy - 4), (cx - 9, cy - 7), (cx - 2, cy - 7), (cx, cy - 4)]
        pygame.draw.lines(surface, color, False, tab, 2)

    @staticmethod
    def _draw_lock_icon(surface: pygame.Surface, center: Tuple[int, int], color: Tuple[int, int, int]) -> None:
        cx, cy = center
        pygame.draw.rect(surface, color, pygame.Rect(cx - 5, cy - 1, 10, 7), width=1, border_radius=2)
        pygame.draw.arc(surface, color, pygame.Rect(cx - 3, cy - 6, 6, 8), 0.0, math.pi, 1)

    @staticmethod
    def _draw_crosshair_icon(surface: pygame.Surface, center: Tuple[int, int], color: Tuple[int, int, int]) -> None:
        cx, cy = center
        pygame.draw.circle(surface, color, (cx, cy), 5, 1)
        pygame.draw.line(surface, color, (cx - 7, cy), (cx - 3, cy), 1)
        pygame.draw.line(surface, color, (cx + 3, cy), (cx + 7, cy), 1)
        pygame.draw.line(surface, color, (cx, cy - 7), (cx, cy - 3), 1)
        pygame.draw.line(surface, color, (cx, cy + 3), (cx, cy + 7), 1)

    @staticmethod
    def _draw_radio_icon(surface: pygame.Surface, center: Tuple[int, int], color: Tuple[int, int, int]) -> None:
        cx, cy = center
        pygame.draw.circle(surface, color, (cx, cy - 2), 2)
        pygame.draw.line(surface, color, (cx, cy), (cx - 4, cy + 6), 1)
        pygame.draw.line(surface, color, (cx, cy), (cx + 4, cy + 6), 1)
        pygame.draw.line(surface, color, (cx - 2, cy + 4), (cx + 2, cy + 4), 1)
        pygame.draw.arc(surface, color, pygame.Rect(cx - 6, cy - 6, 12, 8), 0.3, 2.8, 1)

    @staticmethod
    def _draw_capability_icon(
        surface: pygame.Surface, center: Tuple[int, int], kind: str, color: Tuple[int, int, int]
    ) -> None:
        cx, cy = center
        if kind == "network":
            pygame.draw.rect(surface, color, pygame.Rect(cx - 3, cy - 7, 6, 5), width=2, border_radius=1)
            pygame.draw.rect(surface, color, pygame.Rect(cx - 8, cy + 2, 5, 5), width=2, border_radius=1)
            pygame.draw.rect(surface, color, pygame.Rect(cx + 3, cy + 2, 5, 5), width=2, border_radius=1)
            pygame.draw.line(surface, color, (cx, cy - 2), (cx, cy), 2)
            pygame.draw.line(surface, color, (cx - 5, cy), (cx + 5, cy), 2)
            pygame.draw.line(surface, color, (cx - 5, cy), (cx - 5, cy + 2), 2)
            pygame.draw.line(surface, color, (cx + 5, cy), (cx + 5, cy + 2), 2)
        elif kind == "route":
            pygame.draw.circle(surface, color, (cx - 5, cy - 4), 3, 2)
            pygame.draw.circle(surface, color, (cx + 5, cy + 5), 3, 2)
            pygame.draw.lines(
                surface,
                color,
                False,
                [(cx - 2, cy - 4), (cx + 5, cy - 4), (cx + 5, cy), (cx - 5, cy), (cx - 5, cy + 5), (cx + 2, cy + 5)],
                2,
            )
        else:  # "air"
            pygame.draw.polygon(
                surface,
                color,
                [(cx, cy - 7), (cx + 7, cy + 4), (cx + 1, cy + 2), (cx, cy + 7), (cx - 1, cy + 2), (cx - 7, cy + 4)],
                width=2,
            )

    @staticmethod
    def _draw_alert_icon(surface: pygame.Surface, center: Tuple[int, int], color: Tuple[int, int, int]) -> None:
        cx, cy = center
        pts = [(cx, cy - 7), (cx + 8, cy + 6), (cx - 8, cy + 6)]
        pygame.draw.polygon(surface, color, pts, width=2)
        pygame.draw.line(surface, color, (cx, cy - 2), (cx, cy + 2), 2)
        pygame.draw.circle(surface, color, (cx, cy + 4), 1)

    @staticmethod
    def _draw_check_icon(surface: pygame.Surface, center: Tuple[int, int], color: Tuple[int, int, int]) -> None:
        cx, cy = center
        pygame.draw.circle(surface, color, (cx, cy), 6, 1)
        pygame.draw.lines(surface, color, False, [(cx - 3, cy), (cx - 1, cy + 2), (cx + 3, cy - 2)], 2)

    # -------------------------------------------------------------------------
    # Main Render Method
    # -------------------------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        """Render the complete Banani Vista 1 command-center layout."""
        theme = self.app.theme
        width, height = surface.get_size()
        compact_h = height < 790

        # 1. Cached tactical background + corner coordinates.
        surface.blit(self._ensure_background(width, height), (0, 0))
        self._draw_corner_telemetry(surface, width, height)

        # 2. Top Command Bar (CommandTopBar.jsx).
        self._draw_top_bar(surface, width)

        # 3. Centered Phase Badge ("FASE 01 · PROYECTO ESTRUCTURAS DE DATOS").
        pill_y = 66 if compact_h else 82
        pill_bottom = self._draw_phase_pill(surface, width, pill_y)

        # 4. Centered Hero Card (860px wide, adaptive when window narrows).
        card_w = min(860, width - 80)
        card_x = (width - card_w) // 2
        card_y = pill_bottom + (14 if compact_h else 22)
        card_bottom = self._draw_hero_card(surface, card_x, card_y, card_w, compact_h)

        # 5. Bottom Tactical Footer Strip.
        footer_y = min(height - 26, card_bottom + (14 if compact_h else 20))
        self._draw_bottom_telemetry(surface, width, footer_y)

    def _draw_corner_telemetry(self, surface: pygame.Surface, width: int, height: int) -> None:
        font = self.app.theme.fonts.mono_sm
        coord_color = (63, 90, 81)  # #3f5a51 from Banani
        now_zulu = datetime.now(timezone.utc).strftime("ZULU %H:%M:%S")
        tl = font.render("+04.120 / -75.210", True, coord_color)
        tr = font.render("SEC-07 // GE·GM", True, coord_color)
        bl = font.render("LAT 05.068 · LON -75.517", True, coord_color)
        br = font.render(now_zulu, True, coord_color)
        surface.blit(tl, (36, 74))
        surface.blit(tr, (width - tr.get_width() - 36, 74))
        surface.blit(bl, (36, height - 30))
        surface.blit(br, (width - br.get_width() - 36, height - 30))

    def _draw_top_bar(self, surface: pygame.Surface, width: int) -> None:
        fonts = self.app.theme.fonts
        pad_x = 40
        top_y = 22

        # Left shield square + command title.
        icon_box = pygame.Rect(pad_x, top_y, 36, 36)
        draw_panel(surface, icon_box, bg_color=Palette.PRIMARY, border_color=None, radius=6)
        self._draw_shield_icon(surface, icon_box.center, Palette.PRIMARY_FG)

        t1 = fonts.get(14, bold=True).render("COMANDO CENTRAL // OP. TARDO", True, Palette.FOREGROUND)
        t2 = fonts.mono_sm.render("GE-04 · GM-09 · ENLACE ACTIVO", True, Palette.MUTED_TEXT)
        surface.blit(t1, (icon_box.right + 12, top_y + 1))
        surface.blit(t2, (icon_box.right + 12, top_y + 20))

        # Right status pills ("MODO SIMULACIÓN" & "MANIZALES · CO").
        city_txt = fonts.mono_sm.render("MANIZALES · CO", True, Palette.FOREGROUND)
        city_pill = pygame.Rect(0, top_y + 4, city_txt.get_width() + 42, 28)
        city_pill.right = width - pad_x
        draw_panel(surface, city_pill, bg_color=Palette.SURFACE, border_color=Palette.BORDER, radius=14)
        self._draw_radio_icon(surface, (city_pill.x + 16, city_pill.centery), Palette.PRIMARY)
        surface.blit(city_txt, (city_pill.x + 30, city_pill.centery - city_txt.get_height() // 2))

        mode_txt = fonts.mono_sm.render("MODO SIMULACIÓN", True, Palette.MUTED_TEXT)
        mode_pill = pygame.Rect(0, top_y + 4, mode_txt.get_width() + 36, 28)
        mode_pill.right = city_pill.left - 12
        draw_panel(surface, mode_pill, bg_color=Palette.SURFACE, border_color=Palette.BORDER, radius=14)
        pulse = 4 if int(self._elapsed_seconds * 2.0) % 2 == 0 else 3
        pygame.draw.circle(surface, Palette.PRIMARY, (mode_pill.x + 15, mode_pill.centery), pulse)
        surface.blit(mode_txt, (mode_pill.x + 26, mode_pill.centery - mode_txt.get_height() // 2))

    def _draw_phase_pill(self, surface: pygame.Surface, width: int, y: int) -> int:
        fonts = self.app.theme.fonts
        tag_font = fonts.get(11, mono=True, bold=True)
        txt_font = fonts.mono_sm

        tag_surf = tag_font.render("FASE 01", True, Palette.PRIMARY_FG)
        text_surf = txt_font.render(
            "PROYECTO ESTRUCTURAS DE DATOS • UNIVERSIDAD DE CALDAS",
            True,
            Palette.MUTED_TEXT,
        )
        tag_w = tag_surf.get_width() + 20
        total_w = 8 + tag_w + 12 + text_surf.get_width() + 22
        pill_rect = pygame.Rect((width - total_w) // 2, y, total_w, 30)

        draw_panel(
            surface,
            pill_rect,
            bg_color=Palette.SURFACE,
            border_color=Palette.BORDER_STRONG,
            radius=15,
        )
        inner_tag = pygame.Rect(pill_rect.x + 5, pill_rect.y + 4, tag_w, 22)
        draw_panel(surface, inner_tag, bg_color=Palette.PRIMARY, border_color=None, radius=11)
        surface.blit(tag_surf, tag_surf.get_rect(center=inner_tag.center))
        surface.blit(
            text_surf,
            (inner_tag.right + 12, pill_rect.centery - text_surf.get_height() // 2),
        )
        pygame.draw.circle(surface, Palette.AMBER, (pill_rect.right - 12, pill_rect.centery), 3)
        return pill_rect.bottom

    def _draw_hero_card(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        card_w: int,
        compact_h: bool,
    ) -> int:
        fonts = self.app.theme.fonts
        has_error = bool(self._error_message)

        # Compute exact card height from real measured font line heights so nothing clips.
        header_h = 38
        footer_h = 38
        title_size = 40 if compact_h else 48
        title_font = fonts.get(title_size, bold=True)
        eyebrow_font = fonts.get(11, mono=True, bold=True)
        sub_font = fonts.get(14)

        t_line1 = title_font.render("La Derrota del Dictador", True, Palette.FOREGROUND)
        t_line2 = title_font.render("General P. Tardo", True, Palette.PRIMARY)
        eyebrow = eyebrow_font.render("OPERACIÓN CONJUNTA G_E × G_M", True, Palette.TEAL)
        hint = fonts.mono_sm.render(
            "Abre el explorador de archivos nativo — sin rutas predefinidas · .json · máx 5 MB",
            True,
            Palette.MUTED_TEXT,
        )
        div_label = fonts.mono_sm.render("CAPACIDADES DEL SISTEMA", True, Palette.MUTED_TEXT)

        inner_pad_top = 16 if compact_h else 26
        inner_pad_bottom = 16 if compact_h else 20
        gap_before_cta = 12 if compact_h else 20
        gap_before_div = 14 if compact_h else 22
        pill_h = 56 if compact_h else 58
        banner_h = 66 if compact_h else 70
        banner_block_h = (12 + banner_h) if has_error else 0

        body_h = (
            inner_pad_top
            + eyebrow.get_height() + 8
            + (t_line1.get_height() - 4) + t_line2.get_height() + 8
            + 40                         # 2-line subtitle
            + gap_before_cta
            + 48                         # CTA button
            + 8 + hint.get_height()
            + gap_before_div
            + div_label.get_height() + 12
            + pill_h
            + banner_block_h
            + inner_pad_bottom
        )
        card_h = header_h + body_h + footer_h
        card = pygame.Rect(x, y, card_w, card_h)

        # Main card shell.
        draw_panel(
            surface,
            card,
            bg_color=Palette.SURFACE,
            border_color=Palette.BORDER,
            radius=12,
        )

        # -- 4A. Terminal Header Bar --
        header_rect = pygame.Rect(card.x + 1, card.y + 1, card.width - 2, header_h)
        pygame.draw.rect(
            surface,
            Palette.SURFACE_ALT,
            header_rect,
            border_top_left_radius=11,
            border_top_right_radius=11,
        )
        pygame.draw.line(
            surface,
            Palette.BORDER,
            (card.x, card.y + header_h),
            (card.right, card.y + header_h),
            1,
        )

        dot_y = header_rect.centery
        for idx, color in enumerate((Palette.DANGER, Palette.AMBER, Palette.PRIMARY)):
            pygame.draw.circle(surface, color, (card.x + 26 + idx * 16, dot_y), 4)

        hdr_center = fonts.mono_sm.render(
            "CENTRO DE MANDO — CANAL SEGURO // 256-BIT", True, Palette.MUTED_TEXT
        )
        surface.blit(hdr_center, hdr_center.get_rect(center=header_rect.center))

        cls_surf = fonts.mono_sm.render("CLASIFICADO", True, Palette.MUTED_TEXT)
        cls_x = card.right - 24 - cls_surf.get_width()
        surface.blit(cls_surf, (cls_x, dot_y - cls_surf.get_height() // 2))
        self._draw_lock_icon(surface, (cls_x - 14, dot_y), Palette.MUTED_TEXT)

        # -- 4B. Hero Content --
        cursor_y = card.y + header_h + inner_pad_top
        cx = card.centerx

        eyebrow_rect = eyebrow.get_rect(centerx=cx, top=cursor_y)
        surface.blit(eyebrow, eyebrow_rect)
        self._draw_crosshair_icon(surface, (eyebrow_rect.left - 16, eyebrow_rect.centery), Palette.TEAL)
        self._draw_crosshair_icon(surface, (eyebrow_rect.right + 16, eyebrow_rect.centery), Palette.TEAL)
        cursor_y = eyebrow_rect.bottom + 8

        surface.blit(t_line1, t_line1.get_rect(centerx=cx, top=cursor_y))
        cursor_y += t_line1.get_height() - 4
        surface.blit(t_line2, t_line2.get_rect(centerx=cx, top=cursor_y))
        cursor_y += t_line2.get_height() + 8

        # Centered 2-line subtitle.
        sub_l1 = sub_font.render(
            "Sistema de simulación táctica sobre grafos acoplados (G_E y G_M)",
            True,
            Palette.MUTED_TEXT,
        )
        sub_l2 = sub_font.render(
            "— Comandantes General Floyd, Coronel Warshall y Mayor Kruskal",
            True,
            Palette.MUTED_TEXT,
        )
        surface.blit(sub_l1, sub_l1.get_rect(centerx=cx, top=cursor_y))
        surface.blit(sub_l2, sub_l2.get_rect(centerx=cx, top=cursor_y + 20))
        cursor_y += 40 + gap_before_cta

        # Primary CTA Button ("Seleccionar Escenario JSON").
        cta_w = 340
        cta_h = 48
        self._cta_rect = pygame.Rect(cx - cta_w // 2, cursor_y, cta_w, cta_h)
        cta_bg = Palette.PRIMARY_HOVER if self._cta_hovered else Palette.PRIMARY
        draw_panel(surface, self._cta_rect, bg_color=cta_bg, border_color=Palette.PRIMARY, radius=8)
        cta_label = fonts.get(15, bold=True).render(
            "Seleccionar Escenario JSON", True, Palette.PRIMARY_FG
        )
        content_w = 24 + 10 + cta_label.get_width()
        start_x = self._cta_rect.centerx - content_w // 2
        self._draw_folder_icon(surface, (start_x + 12, self._cta_rect.centery), Palette.PRIMARY_FG)
        surface.blit(
            cta_label,
            (start_x + 32, self._cta_rect.centery - cta_label.get_height() // 2),
        )
        cursor_y = self._cta_rect.bottom + 8

        surface.blit(hint, hint.get_rect(centerx=cx, top=cursor_y))
        cursor_y += hint.get_height() + gap_before_div

        # Divider: CAPACIDADES DEL SISTEMA.
        inner_left = card.x + 36
        inner_right = card.right - 36
        div_rect = div_label.get_rect(centerx=cx, top=cursor_y)
        surface.blit(div_label, div_rect)
        pygame.draw.line(surface, Palette.BORDER, (inner_left, div_rect.centery), (div_rect.left - 14, div_rect.centery), 1)
        pygame.draw.line(surface, Palette.BORDER, (div_rect.right + 14, div_rect.centery), (inner_right, div_rect.centery), 1)
        cursor_y = div_rect.bottom + 12

        # 3 Capability Feature Pills.
        capabilities = [
            ("network", "Árbol de Expansión Mínima", "MST · RED G_E · PRIM ÓPTIMO"),
            ("route", "Rutas Reactivas y Peligro", "DIJKSTRA · RE-CÁLCULO EN VIVO"),
            ("air", "Puentes y Transporte Aéreo", "DINÁMICOS · HELICÓPTEROS"),
        ]
        gap = 12
        pill_w = (inner_right - inner_left - gap * 2) // 3
        px = inner_left
        for kind, cap_title, cap_sub in capabilities:
            p_rect = pygame.Rect(px, cursor_y, pill_w, pill_h)
            draw_panel(surface, p_rect, bg_color=Palette.SURFACE_ALT, border_color=Palette.BORDER, radius=8)
            ibox = pygame.Rect(p_rect.x + 12, p_rect.centery - 16, 32, 32)
            draw_panel(surface, ibox, bg_color=Palette.MUTED_BG, border_color=Palette.BORDER_STRONG, radius=6)
            self._draw_capability_icon(surface, ibox.center, kind, Palette.PRIMARY)

            ct = fonts.get(12, bold=True).render(cap_title, True, Palette.FOREGROUND)
            cs = fonts.get(10, mono=True).render(cap_sub, True, Palette.MUTED_TEXT)
            surface.blit(ct, (ibox.right + 10, p_rect.y + 11))
            surface.blit(cs, (ibox.right + 10, p_rect.y + 31))
            px += pill_w + gap

        cursor_y += pill_h

        # -- 4C. Dismissible Validation Banner (shown only on error or dev toggle) --
        if has_error and self._error_message:
            cursor_y += 12
            banner_rect = pygame.Rect(inner_left, cursor_y, inner_right - inner_left, banner_h)
            draw_panel(
                surface,
                banner_rect,
                bg_color=Palette.DANGER_SOFT,
                border_color=(140, 42, 46),
                radius=8,
            )
            alert_box = pygame.Rect(banner_rect.x + 14, banner_rect.centery - 16, 32, 32)
            draw_panel(surface, alert_box, bg_color=Palette.DANGER, border_color=None, radius=6)
            self._draw_alert_icon(surface, alert_box.center, Palette.FOREGROUND)

            tag = fonts.get(11, mono=True, bold=True).render("VALIDACIÓN · JSON", True, Palette.DANGER)
            code = fonts.mono_sm.render(self._error_code or "ERR_SCHEMA", True, (215, 110, 110))
            surface.blit(tag, (alert_box.right + 12, banner_rect.y + 10))
            surface.blit(code, (alert_box.right + 12 + tag.get_width() + 10, banner_rect.y + 10))

            self._dismiss_error_rect = pygame.Rect(
                banner_rect.right - 38, banner_rect.centery - 13, 26, 26
            )
            dismiss_bg = Palette.DANGER if self._dismiss_hovered else Palette.DANGER_SOFT
            dismiss_fg = Palette.FOREGROUND if self._dismiss_hovered else Palette.DANGER
            draw_panel(
                surface,
                self._dismiss_error_rect,
                bg_color=dismiss_bg,
                border_color=(150, 50, 54),
                radius=6,
            )
            x_surf = fonts.get(13, bold=True).render("×", True, dismiss_fg)
            surface.blit(x_surf, x_surf.get_rect(center=self._dismiss_error_rect.center))

            msg_rect = pygame.Rect(
                alert_box.right + 12,
                banner_rect.y + 27,
                self._dismiss_error_rect.left - alert_box.right - 22,
                banner_h - 32,
            )
            draw_wrapped_text(
                surface,
                self._error_message,
                msg_rect,
                fonts.get(12),
                color=Palette.FOREGROUND,
                line_spacing=2,
                max_lines=2,
            )
        else:
            self._dismiss_error_rect = pygame.Rect(0, 0, 0, 0)

        # -- 4D. Card Footer Strip --
        footer_rect = pygame.Rect(card.x + 1, card.bottom - footer_h, card.width - 2, footer_h - 1)
        pygame.draw.rect(
            surface,
            Palette.INPUT_BG,
            footer_rect,
            border_bottom_left_radius=11,
            border_bottom_right_radius=11,
        )
        pygame.draw.line(
            surface,
            Palette.BORDER,
            (card.x, card.bottom - footer_h),
            (card.right, card.bottom - footer_h),
            1,
        )

        file_label = self._last_file_name if self._last_file_name else "Sin escenario cargado"
        stats_label = (
            f"Nodos: {self._last_vertex_count} · Aristas: {self._last_edge_count}"
            if self._last_vertex_count > 0
            else "Esquema requerido: G_E + G_M + Convoy"
        )
        f_left = fonts.mono_sm.render(f"JSON: {file_label}   |   {stats_label}", True, Palette.MUTED_TEXT)
        surface.blit(f_left, (card.x + 24, footer_rect.centery - f_left.get_height() // 2))

        f_right = fonts.mono_sm.render("Validador de esquema activo", True, Palette.MUTED_TEXT)
        fr_x = card.right - 24 - f_right.get_width()
        surface.blit(f_right, (fr_x, footer_rect.centery - f_right.get_height() // 2))
        self._draw_check_icon(surface, (fr_x - 14, footer_rect.centery), Palette.TEAL)

        return card.bottom

    def _draw_bottom_telemetry(self, surface: pygame.Surface, width: int, y: int) -> None:
        fonts = self.app.theme.fonts
        p1 = fonts.mono_sm.render("3 COMANDANTES EN LÍNEA", True, Palette.MUTED_TEXT)
        p2 = fonts.mono_sm.render("TURNO 00 · EN ESPERA DE ESCENARIO", True, Palette.MUTED_TEXT)
        p3 = fonts.mono_sm.render("SISTEMAS NOMINALES", True, Palette.PRIMARY)

        gap = 26
        total_w = p1.get_width() + p2.get_width() + p3.get_width() + gap * 2 + 12
        x = (width - total_w) // 2
        cy = y + p1.get_height() // 2

        surface.blit(p1, (x, y))
        x += p1.get_width() + gap // 2
        pygame.draw.circle(surface, Palette.BORDER_STRONG, (x, cy), 2)
        x += gap // 2

        surface.blit(p2, (x, y))
        x += p2.get_width() + gap // 2
        pygame.draw.circle(surface, Palette.BORDER_STRONG, (x, cy), 2)
        x += gap // 2

        pygame.draw.circle(surface, Palette.PRIMARY, (x + 3, cy), 3)
        surface.blit(p3, (x + 12, y))


if __name__ == "__main__":
    from Presentation.app import SimulationApp

    preview_app = SimulationApp(initial_view="welcome", dev_shortcuts=True)
    preview_app.run()
