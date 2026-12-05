"""Abstract screen contract and development placeholder view for Pygame screens."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, List, Tuple

import pygame

from Presentation.theme import Palette
from Presentation.widgets import (
    Button,
    draw_badge,
    draw_panel,
    draw_tactical_grid,
    draw_wrapped_text,
)

if TYPE_CHECKING:
    from Presentation.app import SimulationApp


class BaseScreen(ABC):
    """Abstract lifecycle interface implemented by every full-window screen."""

    def __init__(self, app: "SimulationApp") -> None:
        self.app: "SimulationApp" = app

    def on_enter(self) -> None:
        """Called when this screen becomes the active view."""

    def on_exit(self) -> None:
        """Called right before switching away from this screen."""

    def on_resize(self, width: int, height: int) -> None:
        """Called whenever the Pygame window is resized."""

    @abstractmethod
    def handle_event(self, event: pygame.event.Event) -> None:
        """Process a single Pygame input event."""

    @abstractmethod
    def update(self, dt: float) -> None:
        """Update non-domain UI animations or timers by frame delta dt (seconds)."""

    @abstractmethod
    def draw(self, surface: pygame.Surface) -> None:
        """Render this screen onto the active Pygame window surface."""


class PlaceholderViewScreen(BaseScreen):
    """Dark-tactical workspace placeholder shown before a teammate's view is built.

    Allows all 3 team members to run ``python main.py --view <name>`` from day one,
    inspect live backend telemetry, and switch between views without ImportErrors.
    """

    VIEW_METADATA: dict[str, Tuple[str, str, str]] = {
        "welcome": (
            "Vista 1 — Pantalla de Inicio y Carga JSON",
            "Integrante 1 (Presentation/screens/welcome_screen.py)",
            "Especificación UI — Vista 1 (Inicio y carga JSON)",
        ),
        "mst": (
            "Vista 2 — Propuesta Defensiva e Inspección MST (T_E)",
            "Integrante 2 (Presentation/panels/mst_panel.py)",
            "Especificación UI — Vista 2 (Planificación MST)",
        ),
        "dashboard": (
            "Vista 3 — Dashboard Táctico (Mapa 2D + Mando + Bitácora)",
            "Integrantes 2 y 3 (Presentation/screens/simulation_screen.py)",
            "Especificación UI — Vista 3 (Dashboard táctico)",
        ),
        "inspector": (
            "Vista 4 — Inspector Algorítmico y Estado del Convoy",
            "Integrante 3 (Presentation/panels/command_panel.py)",
            "Especificación UI — Vista 4 (Inspector algorítmico)",
        ),
        "result": (
            "Vista 5 — Modal de Resultado Final (Victoria / Derrota)",
            "Integrante 1 (Presentation/panels/result_overlay.py)",
            "Especificación UI — Vista 5 (Modal de resultados)",
        ),
    }

    def __init__(self, app: "SimulationApp", view_name: str) -> None:
        super().__init__(app)
        self.view_name: str = view_name
        self._nav_buttons: List[Button] = []
        self._rebuild_buttons()

    def on_resize(self, width: int, height: int) -> None:
        self._rebuild_buttons()

    def _rebuild_buttons(self) -> None:
        width, height = self.app.window_size
        card_w = min(760, width - 80)
        card_x = (width - card_w) // 2
        btn_y = height // 2 + 125

        views = [
            ("welcome", "1. Inicio"),
            ("mst", "2. MST T_E"),
            ("dashboard", "3. Dashboard"),
            ("inspector", "4. Inspector"),
            ("result", "5. Resultado"),
        ]
        gap = 8
        btn_w = (card_w - 48 - gap * (len(views) - 1)) // len(views)
        self._nav_buttons = []
        x = card_x + 24
        for key, label in views:
            is_current = key == self.view_name
            self._nav_buttons.append(
                Button(
                    rect=pygame.Rect(x, btn_y, btn_w, 38),
                    label=label,
                    on_click=lambda target=key: self.app.switch_view(target),
                    variant="primary" if is_current else "secondary",
                    active=is_current,
                    font_size=12,
                )
            )
            x += btn_w + gap

    def handle_event(self, event: pygame.event.Event) -> None:
        for button in self._nav_buttons:
            button.handle_event(event)

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        width, height = surface.get_size()
        draw_tactical_grid(surface, pygame.Rect(0, 0, width, height))

        card_w = min(760, width - 80)
        card_h = 370
        card = pygame.Rect((width - card_w) // 2, (height - card_h) // 2, card_w, card_h)
        draw_panel(
            surface,
            card,
            bg_color=Palette.SURFACE,
            border_color=Palette.BORDER_STRONG,
            radius=theme.layout.RADIUS_LG,
        )

        title, owner, blueprint = self.VIEW_METADATA.get(
            self.view_name, (f"Vista '{self.view_name}'", "Sin asignar", "N/A")
        )
        draw_badge(
            surface,
            "NÚCLEO COMPARTIDO ACTIVO · VISTA PENDIENTE DE IMPLEMENTACIÓN",
            (card.x + 24, card.y + 24),
            theme.fonts.mono_sm,
            text_color=Palette.PRIMARY,
            bg_color=Palette.EMERALD_SOFT,
            border_color=Palette.EMERALD,
        )

        title_surf = theme.fonts.heading.render(title, True, Palette.FOREGROUND)
        surface.blit(title_surf, (card.x + 24, card.y + 62))

        info_box = pygame.Rect(card.x + 24, card.y + 104, card.width - 48, 152)
        draw_panel(surface, info_box, bg_color=Palette.SURFACE_ALT, border_color=Palette.BORDER, radius=8)

        ctrl = self.app.controller
        if ctrl is not None:
            towers = len(ctrl.elevated_graph.get_active_towers())
            cov = ctrl.planning_summary.get("coverage_ratio", 0.0) * 100.0
            scenario_line = (
                f"Escenario cargado: {self.app.scenario_name} | "
                f"Estado: {ctrl.state} | Reloj: {ctrl.logical_clock:.2f}s | "
                f"Torres: {towers} | Cobertura MST: {cov:.1f}% | "
                f"Presupuesto: ${ctrl.budget.get_available_budget()}"
            )
        else:
            scenario_line = (
                "Sin escenario cargado todavía. Puedes pasar "
                "--scenario scenarios/corridor_alpha_basic.json por consola "
                "o seleccionarlo desde Vista 1."
            )

        body_lines = [
            f"Responsable y archivo destino: {owner}",
            f"Referencia de vista: {blueprint}",
            scenario_line,
            "Cuando crees la clase real de esta vista, SimulationApp la cargará automáticamente.",
        ]
        y = info_box.y + 14
        for idx, line in enumerate(body_lines):
            color = Palette.CYAN if idx == 2 and ctrl is not None else Palette.MUTED_TEXT
            if idx == 0:
                color = Palette.FOREGROUND
            y = draw_wrapped_text(
                surface,
                line,
                pygame.Rect(info_box.x + 14, y, info_box.width - 28, 44),
                theme.fonts.mono if idx in (1, 2) else theme.fonts.small,
                color=color,
                line_spacing=3,
            )
            y += 6

        nav_label = theme.fonts.mono_sm.render(
            "NAVEGACIÓN RÁPIDA DE DESARROLLO (O TECLAS F1 - F5 EN MODO --dev):",
            True,
            Palette.SUBTLE_TEXT,
        )
        surface.blit(nav_label, (card.x + 24, card.y + 276))

        for button in self._nav_buttons:
            button.draw(surface, theme)
