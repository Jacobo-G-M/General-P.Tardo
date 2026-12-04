"""Right-hand 400px MST defense-plan summary panel (Banani Vista 2 DefensePanel)."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

import pygame

from Presentation.rendering.tower_card import (
    draw_tower_detail_card,
    measure_tower_card_height,
)
from Presentation.theme import Palette, Theme
from Presentation.widgets import (
    ScrollableContainer,
    ToggleSwitch,
    draw_badge,
    draw_panel,
    draw_progress_bar,
)


class MstPanel:
    """Read-only defense planning summary panel backed by ``controller.planning_summary``.

    Replicates Banani's ``DefensePanel`` (``vista2_mst.html``) in pure Pygame 2.x
    without executing any graph algorithms: renders MST KPIs, the greedy scoring
    formula, a scrollable list of ``TowerDetailCard`` items (delegated to
    ``Presentation.rendering.tower_card``), and three map overlay ``ToggleSwitch``
    controls.
    """

    HEADER_HEIGHT: int = 84
    KPI_SECTION_HEIGHT: int = 112
    FOOTER_HEIGHT: int = 104

    def __init__(
        self,
        rect: pygame.Rect,
        *,
        on_select_tower: Optional[Callable[[str], None]] = None,
        on_toggle_change: Optional[Callable[[], None]] = None,
        initial_show_mst: bool = True,
        initial_show_coverage: bool = True,
        initial_show_surveillance: bool = True,
    ) -> None:
        """Initialize the MST summary panel, scroll viewport, and overlay toggles.

        Args:
            rect: Bounding rectangle on screen (standard width 400px).
            on_select_tower: Optional callback invoked with ``tower_id`` on card click.
            on_toggle_change: Optional callback invoked when any toggle changes.
            initial_show_mst: Initial state for 'Mostrar aristas de T_E'.
            initial_show_coverage: Initial state for 'Resaltar corredores cubiertos'.
            initial_show_surveillance: Initial state for 'Mostrar radios de vigilancia R_v'.
        """
        self.rect: pygame.Rect = pygame.Rect(rect)
        self._on_select_tower: Optional[Callable[[str], None]] = on_select_tower
        self._on_toggle_change: Optional[Callable[[], None]] = on_toggle_change

        self.selected_tower_id: Optional[str] = None
        self._card_hitboxes: List[Tuple[str, pygame.Rect]] = []
        self._scroll: ScrollableContainer = ScrollableContainer(
            pygame.Rect(0, 0, 100, 100), scroll_step=28
        )

        self._mst_toggle: ToggleSwitch = ToggleSwitch(
            rect=pygame.Rect(0, 0, 100, 24),
            label="Mostrar aristas de T_E",
            checked=bool(initial_show_mst),
            on_toggle=self._notify_toggle,
        )
        self._surveillance_toggle: ToggleSwitch = ToggleSwitch(
            rect=pygame.Rect(0, 0, 100, 24),
            label="Mostrar radios de vigilancia R_v",
            checked=bool(initial_show_surveillance),
            on_toggle=self._notify_toggle,
        )
        self._coverage_toggle: ToggleSwitch = ToggleSwitch(
            rect=pygame.Rect(0, 0, 100, 24),
            label="Resaltar corredores cubiertos",
            checked=bool(initial_show_coverage),
            on_toggle=self._notify_toggle,
        )
        self._layout_sections()

    # -------------------------------------------------------------------------
    # Public Toggle State Properties
    # -------------------------------------------------------------------------

    @property
    def show_mst(self) -> bool:
        """Return whether MST T_E edges should be highlighted on the map."""
        return self._mst_toggle.checked

    @property
    def show_surveillance(self) -> bool:
        """Return whether translucent surveillance radii R_v should be shown."""
        return self._surveillance_toggle.checked

    @property
    def show_coverage(self) -> bool:
        """Return whether watched maze corridors should be highlighted."""
        return self._coverage_toggle.checked

    def set_selected_tower(self, tower_id: Optional[str]) -> None:
        """Highlight a specific tower card by ID (e.g., when clicked on the map)."""
        self.selected_tower_id = tower_id

    # -------------------------------------------------------------------------
    # Layout & Event Handling
    # -------------------------------------------------------------------------

    def set_rect(self, rect: pygame.Rect) -> None:
        """Update panel bounds on resize and recalculate child widget rects."""
        self.rect = pygame.Rect(rect)
        self._layout_sections()

    def _layout_sections(self) -> None:
        """Compute scroll viewport and footer toggle switch bounding rects."""
        r = self.rect
        pad = 16
        inner_w = max(80, r.width - pad * 2)

        list_top = r.y + self.HEADER_HEIGHT + self.KPI_SECTION_HEIGHT
        footer_top = r.bottom - self.FOOTER_HEIGHT
        list_h = max(60, footer_top - list_top - 8)
        self._scroll.set_rect(pygame.Rect(r.x + pad, list_top, inner_w, list_h))

        ty = footer_top + 12
        for toggle in (self._mst_toggle, self._surveillance_toggle, self._coverage_toggle):
            toggle.rect = pygame.Rect(r.x + pad, ty, inner_w, 24)
            ty += 28

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Process toggle switches, scroll wheel, and tower card clicks."""
        for toggle in (self._mst_toggle, self._surveillance_toggle, self._coverage_toggle):
            if toggle.handle_event(event):
                return True

        if self._scroll.handle_event(event):
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._scroll.rect.collidepoint(event.pos):
                for tower_id, card_rect in self._card_hitboxes:
                    if card_rect.collidepoint(event.pos):
                        self.selected_tower_id = tower_id
                        if self._on_select_tower is not None:
                            self._on_select_tower(tower_id)
                        return True
        return False

    # -------------------------------------------------------------------------
    # Rendering
    # -------------------------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        theme: Theme,
        controller: Optional[Any],
    ) -> None:
        """Render the complete Banani DefensePanel using ``controller.planning_summary``."""
        draw_panel(
            surface,
            self.rect,
            bg_color=Palette.SURFACE,
            border_color=Palette.BORDER,
            radius=theme.layout.RADIUS_LG,
        )

        summary: Dict[str, Any] = controller.planning_summary if controller is not None else {}
        selections: List[Dict[str, Any]] = list(summary.get("selections", []))
        k_max = int(controller.config.k_max_towers) if controller is not None else 0

        if self.selected_tower_id is None and selections:
            self.selected_tower_id = str(selections[0].get("tower_id", ""))

        self._draw_header(surface, theme, k_max)
        self._draw_kpi_strip(surface, theme, summary, selections, k_max)
        self._draw_tower_cards(surface, theme, selections)
        self._draw_footer_toggles(surface, theme)

    def _draw_header(self, surface: pygame.Surface, theme: Theme, k_max: int) -> None:
        """Render panel title, Prim badge, and scoring formula box."""
        r, pad = self.rect, 16
        title = theme.fonts.subheading.render(
            "Propuesta Defensiva (MST T_E)", True, Palette.FOREGROUND
        )
        surface.blit(title, (r.x + pad, r.y + 14))

        badge_text = f"PRIM · K={k_max}" if k_max > 0 else "PRIM"
        b_w = theme.fonts.mono_sm.size(badge_text)[0] + 16
        draw_badge(
            surface, badge_text, (r.right - pad - b_w, r.y + 12), theme.fonts.mono_sm,
            text_color=Palette.EMERALD, bg_color=Palette.EMERALD_SOFT,
            border_color=Palette.EMERALD, pad_x=8, pad_y=3, radius=5,
        )

        formula_rect = pygame.Rect(r.x + pad, r.y + 44, r.width - pad * 2, 28)
        draw_panel(surface, formula_rect, bg_color=Palette.INPUT_BG, border_color=Palette.BORDER, radius=6)
        sigma = theme.fonts.get(12, mono=True, bold=True).render("S", True, Palette.PRIMARY)
        formula = theme.fonts.mono_sm.render(
            "S(p) = C(p) / (1 + D_T(B, p) / D_0)", True, Palette.FOREGROUND
        )
        surface.blit(sigma, (formula_rect.x + 10, formula_rect.centery - sigma.get_height() // 2))
        surface.blit(formula, (formula_rect.x + 26, formula_rect.centery - formula.get_height() // 2))

        sep_y = r.y + self.HEADER_HEIGHT - 1
        pygame.draw.line(surface, Palette.BORDER, (r.x + 1, sep_y), (r.right - 1, sep_y), 1)

    def _draw_kpi_strip(
        self,
        surface: pygame.Surface,
        theme: Theme,
        summary: Dict[str, Any],
        selections: List[Dict[str, Any]],
        k_max: int,
    ) -> None:
        """Render the 3 summary KPI cards and the maze coverage progress bar."""
        r, pad = self.rect, 16
        top_y = r.y + self.HEADER_HEIGHT + 10
        gap, card_h = 8, 62
        card_w = (r.width - pad * 2 - gap * 2) // 3

        mst_walk = float(summary.get("mst_total_walk_time", 0.0))
        cov_ratio = float(summary.get("coverage_ratio", 0.0))
        cov_len = float(summary.get("covered_length", 0.0))
        tot_len = float(summary.get("total_maze_length", 0.0))

        kpi_specs = [
            (f"{len(selections)}/{k_max}", "Torres (K máx)", Palette.FOREGROUND, Palette.BORDER),
            (f"{mst_walk:.1f}s", "Peso T_E (pie)", Palette.EMERALD, Palette.BORDER),
            (f"{cov_ratio * 100.0:.1f}%", f"{cov_len:.0f}m / {tot_len:.0f}m", Palette.FOREGROUND, Palette.EMERALD),
        ]

        x = r.x + pad
        for idx, (val_str, sub_str, val_col, brd_col) in enumerate(kpi_specs):
            w = (r.right - pad - x) if idx == 2 else card_w
            card = pygame.Rect(x, top_y, w, card_h)
            draw_panel(surface, card, bg_color=Palette.INPUT_BG, border_color=brd_col, radius=8)
            v_surf = theme.fonts.get(18, bold=True).render(val_str, True, val_col)
            s_surf = theme.fonts.get(10, mono=True).render(sub_str, True, Palette.MUTED_TEXT)
            surface.blit(v_surf, (card.centerx - v_surf.get_width() // 2, card.y + 10))
            surface.blit(s_surf, (card.centerx - s_surf.get_width() // 2, card.y + 39))
            x += w + gap

        bar_y = top_y + card_h + 10
        draw_progress_bar(
            surface, pygame.Rect(r.x + pad, bar_y, r.width - pad * 2, 7), cov_ratio,
            fill_color=Palette.EMERALD, track_color=Palette.MUTED_BG, border_color=Palette.BORDER, radius=4,
        )
        left_lbl = theme.fonts.mono_sm.render("Cobertura del Laberinto", True, Palette.MUTED_TEXT)
        surface.blit(left_lbl, (r.x + pad, bar_y + 11))

        if selections:
            last_gain = float(selections[-1].get("marginal_coverage_length", 0.0))
            right_lbl = theme.fonts.mono_sm.render(
                f"+{last_gain:.1f}m último pick", True, Palette.EMERALD
            )
            surface.blit(right_lbl, (r.right - pad - right_lbl.get_width(), bar_y + 11))

    def _draw_tower_cards(
        self, surface: pygame.Surface, theme: Theme, selections: List[Dict[str, Any]]
    ) -> None:
        """Render scrollable TowerDetailCard list inside self._scroll.rect."""
        view = self._scroll.rect
        self._card_hitboxes = []

        if not selections:
            empty = theme.fonts.small.render(
                "Sin torres seleccionadas en el plan.", True, Palette.MUTED_TEXT
            )
            surface.blit(empty, empty.get_rect(center=view.center))
            self._scroll.set_content_height(0)
            return

        card_w, card_gap = view.width - 10, 10
        card_heights = [measure_tower_card_height(sel, theme, card_w) for sel in selections]
        self._scroll.set_content_height(
            sum(card_heights) + card_gap * max(0, len(selections) - 1) + 4
        )

        prev_clip = surface.get_clip()
        surface.set_clip(view)
        try:
            y = view.y - self._scroll.scroll_y
            for sel, card_h in zip(selections, card_heights):
                card_rect = pygame.Rect(view.x, y, card_w, card_h)
                tid = str(sel.get("tower_id", ""))
                self._card_hitboxes.append((tid, card_rect))
                if card_rect.bottom >= view.top and card_rect.top <= view.bottom:
                    draw_tower_detail_card(
                        surface, theme, sel, card_rect, is_selected=(tid == self.selected_tower_id)
                    )
                y += card_h + card_gap
        finally:
            surface.set_clip(prev_clip)

        self._scroll.draw_scrollbar(surface)

    def _draw_footer_toggles(self, surface: pygame.Surface, theme: Theme) -> None:
        """Render the bottom 3-switch overlay control strip."""
        r = self.rect
        footer = pygame.Rect(
            r.x + 1, r.bottom - self.FOOTER_HEIGHT, r.width - 2, self.FOOTER_HEIGHT - 1
        )
        pygame.draw.rect(
            surface, Palette.INPUT_BG, footer,
            border_bottom_left_radius=theme.layout.RADIUS_LG,
            border_bottom_right_radius=theme.layout.RADIUS_LG,
        )
        pygame.draw.line(surface, Palette.BORDER, (r.x + 1, footer.top), (r.right - 1, footer.top), 1)
        for toggle in (self._mst_toggle, self._surveillance_toggle, self._coverage_toggle):
            toggle.draw(surface, theme)

    def _notify_toggle(self, _checked: bool) -> None:
        if self._on_toggle_change is not None:
            self._on_toggle_change()
