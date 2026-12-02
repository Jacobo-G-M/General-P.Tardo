"""End-of-simulation result overlay modal (Banani Vista 5)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import pygame

from Business.Rules.simulation_controller import SimulationController
from Presentation.theme import ColorRGB, Palette, Theme, lerp_color
from Presentation.widgets import draw_panel, draw_wrapped_text


@dataclass(frozen=True)
class OutcomeVisualSpec:
    """Visual styling and copy metadata for one official termination condition."""

    state_key: str
    title: str
    subtitle: str
    compact_subtitle: str
    accent: ColorRGB
    icon_fg: ColorRGB
    icon_kind: str


class ResultOverlay:
    """Centered modal overlay rendered over the frozen simulation map at game end.

    Implements Banani's ``vista5_resultado.html`` design in native 2D Pygame and
    dynamically adapts to all three official termination states (Section 11):
    - ``VICTORY_ELIMINATION`` (emerald accent, trophy icon)
    - ``VICTORY_RESISTANCE`` (cyan accent, timer icon)
    - ``DEFEAT`` (red accent, alert triangle icon)

    Displays six real-time mission metrics computed strictly from read-only
    domain properties of ``SimulationController``, two compact reference cards
    showing the remaining two possible outcomes, and two action buttons.
    """

    OUTCOME_SPECS: Dict[str, OutcomeVisualSpec] = {
        "VICTORY_ELIMINATION": OutcomeVisualSpec(
            state_key="VICTORY_ELIMINATION",
            title="VICTORIA POR ELIMINACIÓN",
            subtitle=(
                "Todas las máquinas autónomas del General P. Tardo fueron "
                "neutralizadas antes de alcanzar la salida."
            ),
            compact_subtitle="Todas las máquinas enemigas fueron destruidas.",
            accent=Palette.EMERALD,
            icon_fg=Palette.FOREGROUND,
            icon_kind="trophy",
        ),
        "VICTORY_RESISTANCE": OutcomeVisualSpec(
            state_key="VICTORY_RESISTANCE",
            title="VICTORIA POR RESISTENCIA (300.0s)",
            subtitle=(
                "El corredor estratégico resistió los 300 segundos reglamentarios "
                "sin infiltración enemiga en la salida."
            ),
            compact_subtitle="El corredor resistió 300s sin infiltración.",
            accent=Palette.CYAN,
            icon_fg=Palette.PRIMARY_FG,
            icon_kind="timer",
        ),
        "DEFEAT": OutcomeVisualSpec(
            state_key="DEFEAT",
            title="DERROTA — CORREDOR VULNERADO",
            subtitle=(
                "Al menos una máquina enemiga viva del General P. Tardo logró "
                "alcanzar el vértice de salida del laberinto."
            ),
            compact_subtitle="Una máquina viva alcanzó la salida.",
            accent=Palette.DANGER,
            icon_fg=Palette.FOREGROUND,
            icon_kind="alert",
        ),
    }

    OUTCOME_ORDER: Tuple[str, ...] = (
        "VICTORY_ELIMINATION",
        "VICTORY_RESISTANCE",
        "DEFEAT",
    )

    def __init__(
        self,
        rect: pygame.Rect,
        on_inspect: Optional[Callable[[], None]] = None,
        on_load_new: Optional[Callable[[], None]] = None,
    ) -> None:
        self.rect: pygame.Rect = pygame.Rect(rect)
        self.on_inspect: Optional[Callable[[], None]] = on_inspect
        self.on_load_new: Optional[Callable[[], None]] = on_load_new

        self._inspect_btn_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._load_btn_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._inspect_hovered: bool = False
        self._load_hovered: bool = False

    def set_rect(self, rect: pygame.Rect) -> None:
        """Resize the full-screen overlay bounding rectangle."""
        self.rect = pygame.Rect(rect)

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Process hover/click events for the two modal action buttons.

        Returns True whenever an event is consumed by the modal overlay so
        background map clicks are blocked while the modal is open.
        """
        if event.type == pygame.MOUSEMOTION:
            self._inspect_hovered = self._inspect_btn_rect.collidepoint(event.pos)
            self._load_hovered = self._load_btn_rect.collidepoint(event.pos)
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._inspect_btn_rect.collidepoint(event.pos):
                if self.on_inspect is not None:
                    self.on_inspect()
                return True
            if self._load_btn_rect.collidepoint(event.pos):
                if self.on_load_new is not None:
                    self.on_load_new()
                return True
            return True

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE and self.on_inspect is not None:
                self.on_inspect()
                return True
            if event.key == pygame.K_RETURN and self.on_load_new is not None:
                self.on_load_new()
                return True
        return False

    # -------------------------------------------------------------------------
    # Domain Metric Extraction (Read-Only, Zero Business Logic)
    # -------------------------------------------------------------------------

    @staticmethod
    def _extract_metrics(
        controller: SimulationController,
        effective_state: str,
    ) -> List[Tuple[str, str, ColorRGB]]:
        """Read the six summary metrics directly from SimulationController."""
        clock_val = f"{controller.logical_clock:.2f}s / {controller.config.max_simulation_time:.1f}s"

        all_units = controller.convoy.units
        total_enemies = len(all_units)
        destroyed = sum(1 for unit in all_units if not unit.is_alive())
        pct = int(round((destroyed / total_enemies) * 100.0)) if total_enemies > 0 else 0
        enemies_val = f"{destroyed} / {total_enemies} ({pct}%)"
        enemies_color = (
            Palette.EMERALD
            if destroyed == total_enemies and total_enemies > 0
            else (Palette.DANGER if effective_state == "DEFEAT" else Palette.FOREGROUND)
        )

        rewards = sum(unit.reward for unit in all_units if unit.reward_claimed)
        budget_val = f"${controller.budget.get_available_budget():,} (+${rewards:,})"

        soldiers_count = len(controller.soldiers_by_id)
        soldiers_val = (
            f"{soldiers_count} unidad" if soldiers_count == 1 else f"{soldiers_count} unidades"
        )

        collapsed_count = sum(
            1 for entry in controller.action_log if "collapsed (" in entry.lower()
        )
        rebuilt_count = sum(
            1 for entry in controller.action_log if "completed reconstruction" in entry.lower()
        )
        bridges_val = f"{collapsed_count} / {rebuilt_count}"

        cov_pct = float(controller.planning_summary.get("coverage_ratio", 0.0)) * 100.0
        cov_val = f"{cov_pct:.1f}%"

        return [
            (clock_val, "Tiempo Lógico Final", Palette.FOREGROUND),
            (enemies_val, "Máquinas Destruidas", enemies_color),
            (budget_val, "Presupuesto / Recompensas", Palette.FOREGROUND),
            (soldiers_val, "Soldados Desplegados", Palette.FOREGROUND),
            (bridges_val, "Puentes Colaps. / Reconstr.", Palette.FOREGROUND),
            (cov_val, "Cobertura Inicial MST", Palette.FOREGROUND),
        ]

    # -------------------------------------------------------------------------
    # Crisp 2D Vector Icons (matching Banani Icon.jsx glyphs)
    # -------------------------------------------------------------------------

    @staticmethod
    def _draw_outcome_icon(
        surface: pygame.Surface,
        center: Tuple[int, int],
        kind: str,
        color: ColorRGB,
        scale: float = 1.0,
    ) -> None:
        cx, cy = center
        s = float(scale)

        def p(dx: float, dy: float) -> Tuple[int, int]:
            return (int(round(cx + dx * s)), int(round(cy + dy * s)))

        width = max(1, int(round(2 * s)))
        if kind == "trophy":
            cup = [p(-6, -8), p(6, -8), p(5, 0), p(0, 3), p(-5, 0)]
            pygame.draw.polygon(surface, color, cup, width=width)
            pygame.draw.line(surface, color, p(0, 3), p(0, 8), width)
            pygame.draw.line(surface, color, p(-5, 8), p(5, 8), width)
            pygame.draw.lines(surface, color, False, [p(-6, -6), p(-9, -6), p(-9, -2), p(-5, -1)], width)
            pygame.draw.lines(surface, color, False, [p(6, -6), p(9, -6), p(9, -2), p(5, -1)], width)
        elif kind == "timer":
            pygame.draw.circle(surface, color, p(0, 2), max(4, int(round(7 * s))), width)
            pygame.draw.line(surface, color, p(-3, -8), p(3, -8), width)
            pygame.draw.line(surface, color, p(0, -8), p(0, -5), width)
            pygame.draw.line(surface, color, p(0, 2), p(3.5, -1.5), width)
        else:  # "alert"
            tri = [p(0, -8), p(9, 7), p(-9, 7)]
            pygame.draw.polygon(surface, color, tri, width=width)
            pygame.draw.line(surface, color, p(0, -2), p(0, 2.5), width)
            pygame.draw.circle(surface, color, p(0, 5), max(1, int(round(1.2 * s))))

    @staticmethod
    def _draw_map_icon(surface: pygame.Surface, center: Tuple[int, int], color: ColorRGB) -> None:
        cx, cy = center
        pts = [
            (cx - 8, cy - 5),
            (cx - 3, cy - 7),
            (cx + 3, cy - 5),
            (cx + 8, cy - 7),
            (cx + 8, cy + 5),
            (cx + 3, cy + 7),
            (cx - 3, cy + 5),
            (cx - 8, cy + 7),
        ]
        pygame.draw.polygon(surface, color, pts, width=2)
        pygame.draw.line(surface, color, (cx - 3, cy - 7), (cx - 3, cy + 5), 1)
        pygame.draw.line(surface, color, (cx + 3, cy - 5), (cx + 3, cy + 7), 1)

    @staticmethod
    def _draw_folder_icon(surface: pygame.Surface, center: Tuple[int, int], color: ColorRGB) -> None:
        cx, cy = center
        pygame.draw.rect(surface, color, pygame.Rect(cx - 8, cy - 3, 16, 10), width=2, border_radius=2)
        pygame.draw.lines(
            surface,
            color,
            False,
            [(cx - 8, cy - 3), (cx - 8, cy - 6), (cx - 2, cy - 6), (cx, cy - 3)],
            2,
        )

    # -------------------------------------------------------------------------
    # Main Render Method
    # -------------------------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        theme: Theme,
        controller: SimulationController,
        scenario_name: str = "",
        state_override: Optional[str] = None,
    ) -> None:
        """Render the dimmed backdrop and centered Banani result modal card."""
        fonts = theme.fonts

        # 1. Dimmed full-window backdrop.
        backdrop = pygame.Surface((self.rect.width, self.rect.height), pygame.SRCALPHA)
        backdrop.fill(Palette.MODAL_BACKDROP)
        surface.blit(backdrop, self.rect.topleft)

        # Resolve outcome spec (defaults cleanly to VICTORY_ELIMINATION if previewed mid-run).
        raw_state = state_override if state_override is not None else controller.state
        effective_state = raw_state if raw_state in self.OUTCOME_SPECS else "VICTORY_ELIMINATION"
        spec = self.OUTCOME_SPECS[effective_state]

        # 2. Compute exact centered modal dimensions (680px wide like Banani).
        modal_w = min(680, self.rect.width - 48)
        header_h = 194
        body_pad_x = 32
        metrics_grid_h = 62 * 2 + 10
        alt_cards_h = 58
        buttons_h = 44
        body_h = 20 + metrics_grid_h + 14 + alt_cards_h + 20 + buttons_h + 22
        modal_h = header_h + body_h

        modal = pygame.Rect(
            self.rect.centerx - modal_w // 2,
            self.rect.centery - modal_h // 2,
            modal_w,
            modal_h,
        )

        # Modal card container.
        draw_panel(
            surface,
            modal,
            bg_color=Palette.SURFACE,
            border_color=Palette.BORDER_STRONG,
            radius=12,
        )

        # -- A. Tinted Outcome Header --
        header_bg = lerp_color(Palette.SURFACE, spec.accent, 0.14)
        header_border = lerp_color(Palette.SURFACE, spec.accent, 0.35)
        header_rect = pygame.Rect(modal.x + 1, modal.y + 1, modal.width - 2, header_h)
        pygame.draw.rect(
            surface,
            header_bg,
            header_rect,
            border_top_left_radius=11,
            border_top_right_radius=11,
        )
        pygame.draw.line(
            surface,
            header_border,
            (modal.x, modal.y + header_h),
            (modal.right, modal.y + header_h),
            1,
        )

        icon_box = pygame.Rect(modal.centerx - 24, modal.y + 22, 48, 48)
        draw_panel(surface, icon_box, bg_color=spec.accent, border_color=None, radius=12)
        self._draw_outcome_icon(surface, icon_box.center, spec.icon_kind, spec.icon_fg, scale=1.05)

        kicker_text = f"FIN DE SIMULACIÓN · t={controller.logical_clock:.2f}s"
        if scenario_name:
            kicker_text += f" · {scenario_name}"
        kicker = fonts.get(11, mono=True, bold=True).render(kicker_text, True, spec.accent)
        surface.blit(kicker, kicker.get_rect(centerx=modal.centerx, top=icon_box.bottom + 12))

        title_font = fonts.get(26 if len(spec.title) > 28 else 28, bold=True)
        title_surf = title_font.render(spec.title, True, Palette.FOREGROUND)
        surface.blit(title_surf, title_surf.get_rect(centerx=modal.centerx, top=icon_box.bottom + 30))

        sub_box = pygame.Rect(modal.centerx - 260, icon_box.bottom + 68, 520, 44)
        self._draw_centered_wrapped(surface, spec.subtitle, sub_box, fonts.get(13), Palette.MUTED_TEXT)

        # -- B. 3 x 2 Metrics Grid --
        inner_x = modal.x + body_pad_x
        inner_w = modal.width - body_pad_x * 2
        cursor_y = modal.y + header_h + 20

        metrics = self._extract_metrics(controller, effective_state)
        gap = 10
        cell_w = (inner_w - gap * 2) // 3
        cell_h = 62

        for idx, (val_text, label_text, val_color) in enumerate(metrics):
            row = idx // 3
            col = idx % 3
            cx_rect = pygame.Rect(
                inner_x + col * (cell_w + gap),
                cursor_y + row * (cell_h + gap),
                cell_w,
                cell_h,
            )
            draw_panel(
                surface,
                cx_rect,
                bg_color=Palette.INPUT_BG,
                border_color=Palette.BORDER,
                radius=8,
            )
            val_surf = fonts.get(15, bold=True).render(val_text, True, val_color)
            lbl_surf = fonts.get(11).render(label_text, True, Palette.MUTED_TEXT)
            surface.blit(val_surf, val_surf.get_rect(centerx=cx_rect.centerx, top=cx_rect.y + 12))
            surface.blit(lbl_surf, lbl_surf.get_rect(centerx=cx_rect.centerx, top=cx_rect.y + 37))

        cursor_y += metrics_grid_h + 14

        # -- C. Dynamic Reference Row: The Other 2 Official Outcomes --
        other_states = [s for s in self.OUTCOME_ORDER if s != effective_state]
        alt_w = (inner_w - gap) // 2
        for idx, other_key in enumerate(other_states):
            alt_spec = self.OUTCOME_SPECS[other_key]
            alt_rect = pygame.Rect(
                inner_x + idx * (alt_w + gap),
                cursor_y,
                alt_w,
                alt_cards_h,
            )
            alt_bg = lerp_color(Palette.SURFACE, alt_spec.accent, 0.07)
            alt_border = lerp_color(Palette.SURFACE, alt_spec.accent, 0.34)
            draw_panel(surface, alt_rect, bg_color=alt_bg, border_color=alt_border, radius=8)

            self._draw_outcome_icon(
                surface,
                (alt_rect.x + 22, alt_rect.centery),
                alt_spec.icon_kind,
                alt_spec.accent,
                scale=0.72,
            )
            at_surf = fonts.get(11, bold=True).render(alt_spec.title, True, Palette.FOREGROUND)
            as_surf = fonts.get(11).render(alt_spec.compact_subtitle, True, Palette.MUTED_TEXT)
            surface.blit(at_surf, (alt_rect.x + 42, alt_rect.y + 13))
            surface.blit(as_surf, (alt_rect.x + 42, alt_rect.y + 32))

        cursor_y += alt_cards_h + 20

        # -- D. Two Bottom Action Buttons --
        btn_w = (inner_w - gap) // 2
        self._inspect_btn_rect = pygame.Rect(inner_x, cursor_y, btn_w, buttons_h)
        self._load_btn_rect = pygame.Rect(inner_x + btn_w + gap, cursor_y, btn_w, buttons_h)

        insp_bg = Palette.SURFACE_ALT if self._inspect_hovered else Palette.SURFACE
        insp_border = Palette.BORDER_STRONG if self._inspect_hovered else Palette.BORDER
        insp_fg = Palette.FOREGROUND if self._inspect_hovered else Palette.MUTED_TEXT
        draw_panel(
            surface,
            self._inspect_btn_rect,
            bg_color=insp_bg,
            border_color=insp_border,
            radius=8,
        )
        insp_lbl = fonts.get(13, bold=True).render(
            "Inspeccionar Mapa Final y Bitácora", True, insp_fg
        )
        insp_total_w = 20 + 8 + insp_lbl.get_width()
        insp_sx = self._inspect_btn_rect.centerx - insp_total_w // 2
        self._draw_map_icon(surface, (insp_sx + 9, self._inspect_btn_rect.centery), insp_fg)
        surface.blit(
            insp_lbl,
            (insp_sx + 26, self._inspect_btn_rect.centery - insp_lbl.get_height() // 2),
        )

        load_bg = Palette.PRIMARY_HOVER if self._load_hovered else Palette.PRIMARY
        draw_panel(
            surface,
            self._load_btn_rect,
            bg_color=load_bg,
            border_color=Palette.PRIMARY,
            radius=8,
        )
        load_lbl = fonts.get(13, bold=True).render(
            "Cargar Nuevo Escenario JSON", True, Palette.PRIMARY_FG
        )
        load_total_w = 20 + 8 + load_lbl.get_width()
        load_sx = self._load_btn_rect.centerx - load_total_w // 2
        self._draw_folder_icon(surface, (load_sx + 9, self._load_btn_rect.centery), Palette.PRIMARY_FG)
        surface.blit(
            load_lbl,
            (load_sx + 26, self._load_btn_rect.centery - load_lbl.get_height() // 2),
        )

    @staticmethod
    def _draw_centered_wrapped(
        surface: pygame.Surface,
        text: str,
        rect: pygame.Rect,
        font: pygame.font.Font,
        color: ColorRGB,
    ) -> None:
        """Render centered multi-line text inside rect."""
        words = text.split(" ")
        lines: List[str] = []
        current = ""
        for word in words:
            cand = f"{current} {word}".strip() if current else word
            if font.size(cand)[0] <= rect.width or not current:
                current = cand
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)

        y = rect.y
        for line in lines[:2]:
            surf = font.render(line, True, color)
            surface.blit(surf, surf.get_rect(centerx=rect.centerx, top=y))
            y += font.get_height() + 3


if __name__ == "__main__":
    import sys
    from Presentation.file_dialog import ScenarioFileDialog
    from Presentation.widgets import draw_tactical_grid

    file_dialog = ScenarioFileDialog()
    if len(sys.argv) > 1:
        load_res = file_dialog.load_path(sys.argv[1])
    else:
        load_res = file_dialog.open_dialog_result()

    if not load_res.ok or load_res.controller is None:
        print(load_res.error_message or "[PREVIEW] No scenario selected.")
        raise SystemExit(0)

    controller = load_res.controller
    controller.initialize_defense_plan()
    scenario_label = load_res.file_name
    preview_state = "VICTORY_ELIMINATION"

    pygame.init()
    theme = Theme()
    win_size = (theme.layout.DEFAULT_WIDTH, theme.layout.DEFAULT_HEIGHT)
    screen = pygame.display.set_mode(win_size, pygame.RESIZABLE)
    pygame.display.set_caption(
        "Vista 5 Preview — Teclas [1] Eliminación · [2] Resistencia · [3] Derrota"
    )
    clock = pygame.time.Clock()

    running = True

    def _on_inspect() -> None:
        print("[PREVIEW] Clicked 'Inspeccionar Mapa Final y Bitácora'.")

    def _on_load_new() -> None:
        global controller, scenario_label
        res = file_dialog.open_dialog_result()
        if res.ok and res.controller is not None:
            controller = res.controller
            controller.initialize_defense_plan()
            scenario_label = res.file_name
            print(f"[PREVIEW] Loaded new scenario '{scenario_label}'.")

    overlay = ResultOverlay(
        rect=pygame.Rect(0, 0, *win_size),
        on_inspect=_on_inspect,
        on_load_new=_on_load_new,
    )

    try:
        while running:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type == pygame.VIDEORESIZE:
                    win_size = (
                        max(theme.layout.MIN_WIDTH, ev.w),
                        max(theme.layout.MIN_HEIGHT, ev.h),
                    )
                    screen = pygame.display.set_mode(win_size, pygame.RESIZABLE)
                    overlay.set_rect(pygame.Rect(0, 0, *win_size))
                elif ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_1:
                        preview_state = "VICTORY_ELIMINATION"
                    elif ev.key == pygame.K_2:
                        preview_state = "VICTORY_RESISTANCE"
                    elif ev.key == pygame.K_3:
                        preview_state = "DEFEAT"
                    else:
                        overlay.handle_event(ev)
                else:
                    overlay.handle_event(ev)

            draw_tactical_grid(screen, pygame.Rect(0, 0, *win_size))
            overlay.draw(
                screen,
                theme,
                controller,
                scenario_name=scenario_label,
                state_override=preview_state,
            )
            hint = theme.fonts.mono_sm.render(
                "MODO PREVIEW VISTA 5: [1] Victoria Eliminación  |  [2] Victoria Resistencia  |  [3] Derrota",
                True,
                Palette.PRIMARY,
            )
            screen.blit(hint, hint.get_rect(centerx=win_size[0] // 2, bottom=win_size[1] - 14))
            pygame.display.flip()
            clock.tick(60)
    finally:
        pygame.quit()
