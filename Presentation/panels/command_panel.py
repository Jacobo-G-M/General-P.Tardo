"""Right-hand tactical command and algorithmic inspector panel (Banani Vista 3 & 4)."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence, Tuple

import pygame

from Models.bridge import Bridge
from Models.Graphs.corridor import Corridor
from Models.Graphs.tower import Tower
from Presentation.theme import ColorRGB, Palette, Theme, danger_to_color
from Presentation.widgets import (
    Button,
    ScrollableContainer,
    TabBar,
    draw_badge,
    draw_panel,
    draw_progress_bar,
    draw_wrapped_text,
)

if TYPE_CHECKING:
    from Business.Rules.simulation_controller import SimulationController
    from Presentation.app import SimulationApp


class CommandPanel:
    """Right-side 440px tactical panel hosting Recruit, Transport, and Inspector tabs.

    Faithfully translates Banani's ``CommandSidePanel`` (``vista3_dashboard.html``)
    and ``InspectorPanel`` (``vista4_inspector.html``) into native 2D Pygame while
    delegating 100% of route calculations, purchases, and atomic validations to
    ``SimulationController`` and read-only domain entity methods.
    """

    TAB_ITEMS: Tuple[Tuple[str, str], ...] = (
        ("recruit", "Reclutar"),
        ("transport", "Transporte"),
        ("inspector", "Inspector"),
    )

    MODE_ITEMS: Tuple[Tuple[str, str], ...] = (
        ("WALK", "A Pie (1)"),
        ("MOTO", "Moto (1-2)"),
        ("HELICOPTER", "Helicóptero (1-4)"),
    )

    SOLDIER_CATALOG: Tuple[Tuple[str, str, int, str, str], ...] = (
        (
            "INFANTRY",
            "Infantería",
            100,
            "Daño 10",
            "DPS base 10.0",
        ),
        (
            "SNIPER",
            "Francotirador",
            300,
            "Daño 50",
            "DPS base 25.0",
        ),
        (
            "ARTILLERY",
            "Artillero",
            500,
            "Daño 100",
            "DPS base 20.0",
        ),
    )

    SOLDIER_LABELS_ES: Dict[str, str] = {
        "INFANTRY": "Infantería",
        "SNIPER": "Francotirador",
        "ARTILLERY": "Artillero AoE",
    }

    ENEMY_LABELS_ES: Dict[str, str] = {
        "TANK": "Tanque",
        "TRUCK": "Camión",
        "ROBOT_SOLDIER": "Soldado Robot",
    }

    POS_TYPE_LABELS_ES: Dict[str, str] = {
        "BASE": "Base",
        "TOWER": "Torre",
        "TOWER_CANDIDATE": "Candidato",
        "HELIPAD": "Helipuerto",
        "TRANSIT": "Tránsito",
    }

    def __init__(
        self,
        rect: pygame.Rect,
        app: "SimulationApp",
        initial_tab: str = "transport",
    ) -> None:
        """Initialize the command panel and its internal tab controls.

        Args:
            rect: Bounding rectangle on the main surface (standard width 440px).
            app: Shared SimulationApp orchestrator holding Theme and Controller.
            initial_tab: Starting active tab ('recruit', 'transport', or 'inspector').
        """
        valid_tabs = {key for key, _ in self.TAB_ITEMS}
        if initial_tab not in valid_tabs:
            raise ValueError(
                f"Invalid initial_tab '{initial_tab}'. Expected one of {sorted(valid_tabs)}."
            )

        self.rect: pygame.Rect = pygame.Rect(rect)
        self.app: "SimulationApp" = app

        self.tab_bar: TabBar = TabBar(
            rect=self._compute_tab_rect(self.rect),
            items=self.TAB_ITEMS,
            selected_key=initial_tab,
            on_change=self._on_tab_changed,
            font_size=12,
        )
        self.mode_bar: TabBar = TabBar(
            rect=pygame.Rect(0, 0, 100, 32),
            items=self.MODE_ITEMS,
            selected_key="MOTO",
            on_change=self._on_mode_changed,
            mono=True,
            font_size=11,
        )

        # Recruitment buttons (rebuilt/positioned dynamically during layout).
        self._buy_buttons: Dict[str, Button] = {
            spec_key: Button(
                rect=pygame.Rect(0, 0, 82, 26),
                label="+ Comprar",
                on_click=lambda sp=spec_key: self._handle_buy_soldier(sp),
                variant="secondary",
                mono=True,
                font_size=11,
                radius=6,
            )
            for spec_key, _, _, _, _ in self.SOLDIER_CATALOG
        }

        self._deploy_button: Button = Button(
            rect=pygame.Rect(0, 0, 100, 38),
            label="Autorizar Despliegue",
            on_click=self._handle_authorize_deployment,
            variant="primary",
            font_size=13,
            radius=8,
        )
        self._goto_transport_btn: Button = Button(
            rect=pygame.Rect(0, 0, 150, 26),
            label="Ir a Transporte →",
            on_click=lambda: self.set_active_tab("transport"),
            variant="emerald",
            mono=True,
            font_size=11,
            radius=6,
        )

        # Transport state.
        self._bound_controller_id: Optional[int] = None
        self._selected_origin_id: Optional[str] = None
        self._selected_dest_id: Optional[str] = None
        self._selected_soldier_ids: List[str] = []

        self._origin_prev_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._origin_next_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._origin_box_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._dest_prev_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._dest_next_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._dest_box_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._select_all_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._clear_sel_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._soldier_checkbox_rects: List[Tuple[str, pygame.Rect]] = []

        self._soldiers_scroll: ScrollableContainer = ScrollableContainer(
            pygame.Rect(0, 0, 100, 64),
            scroll_step=26,
        )
        self._recruit_roster_scroll: ScrollableContainer = ScrollableContainer(
            pygame.Rect(0, 0, 100, 120),
            scroll_step=26,
        )

        # Inspector state.
        self._selected_entity: Optional[Tuple[str, str]] = None
        self._user_cleared_entity: bool = False
        self._inspector_group: str = "TOWER"
        self._entity_clear_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._entity_prev_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._entity_next_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._inspector_group_rects: List[Tuple[str, pygame.Rect]] = []
        self._convoy_scroll: ScrollableContainer = ScrollableContainer(
            pygame.Rect(0, 0, 100, 150),
            scroll_step=28,
        )

        # Transient user feedback banner (validation warnings or confirmations).
        self._feedback_message: Optional[str] = None
        self._feedback_is_error: bool = False
        self._feedback_timer: float = 0.0

    # -------------------------------------------------------------------------
    # Public API & Cross-Teammate Contracts
    # -------------------------------------------------------------------------

    @property
    def active_tab(self) -> str:
        """Return the key of the currently selected tab ('recruit', 'transport', 'inspector')."""
        return self.tab_bar.selected_key

    @property
    def selected_entity(self) -> Optional[Tuple[str, str]]:
        """Return the currently inspected entity tuple (kind, entity_id), or None."""
        return self._selected_entity

    def set_active_tab(self, tab_key: str) -> None:
        """Programmatically switch the active tab."""
        valid_tabs = {key for key, _ in self.TAB_ITEMS}
        if tab_key not in valid_tabs:
            raise ValueError(
                f"Invalid tab_key '{tab_key}'. Expected one of {sorted(valid_tabs)}."
            )
        self.tab_bar.selected_key = tab_key
        self._on_tab_changed(tab_key)

    def set_rect(self, rect: pygame.Rect) -> None:
        """Update panel bounding geometry on window resize."""
        self.rect = pygame.Rect(rect)
        self.tab_bar.set_rect(self._compute_tab_rect(self.rect))

    def set_selected_entity(self, entity: Optional[Tuple[str, str]]) -> None:
        """Select a map or quick-bar entity for inspection and open the Inspector tab.

        Args:
            entity: Optional ``(kind, entity_id)`` tuple such as ``('TOWER', 'TC_ALPHA')``,
                ``('BRIDGE', 'BR_ALPHA')``, or ``('CORRIDOR', 'C_UP_1')``, or ``None``
                to clear the active selection.
        """
        if entity is None:
            self._selected_entity = None
            self._user_cleared_entity = True
            return

        kind_raw, entity_id = entity
        norm_kind = str(kind_raw).strip().upper()
        norm_id = str(entity_id).strip()
        if not norm_id:
            self._selected_entity = None
            return

        self._user_cleared_entity = False
        self._selected_entity = (norm_kind, norm_id)
        if norm_kind in ("TOWER", "ELEVATED_VERTEX", "VERTEX", "BASE"):
            self._inspector_group = "TOWER"
        elif norm_kind in ("BRIDGE", "ELEVATED_EDGE", "EDGE"):
            self._inspector_group = "BRIDGE"
        elif norm_kind in ("CORRIDOR", "MAZE_EDGE"):
            self._inspector_group = "CORRIDOR"

        if self.tab_bar.selected_key != "inspector":
            self.tab_bar.selected_key = "inspector"

    def get_route_preview(
        self,
    ) -> Tuple[Optional[List[str]], Optional[Tuple[str, str]]]:
        """Return the currently previewed ground path or air endpoints for MapRenderer.

        Uses exclusively read-only controller methods (never runs pathfinding in UI).

        Returns:
            Tuple ``(ground_path, air_endpoints)``:
            - ``ground_path``: Ordered list of G_E vertex IDs when previewing a valid
              'WALK' or 'MOTO' route in the Transport tab, else ``None``.
            - ``air_endpoints``: ``(src_id, dst_id)`` when previewing a valid
              'HELICOPTER' direct flight in the Transport tab, else ``None``.
        """
        ctrl = self.app.controller
        if ctrl is None or self.tab_bar.selected_key != "transport":
            return (None, None)

        self._sync_controller_state(ctrl)
        src_id = self._selected_origin_id
        dst_id = self._selected_dest_id
        if not src_id or not dst_id or src_id == dst_id:
            return (None, None)

        mode = self.mode_bar.selected_key
        if mode == "HELICOPTER":
            dist, duration, _ = ctrl.preview_air_flight(src_id, dst_id)
            if math.isfinite(dist) and math.isfinite(duration):
                return (None, (src_id, dst_id))
            return (None, None)

        path, total_time = ctrl.preview_ground_route(src_id, dst_id, mode)
        if len(path) >= 2 and math.isfinite(total_time):
            return (list(path), None)
        return (None, None)

    # -------------------------------------------------------------------------
    # Lifecycle: Events, Update, Draw
    # -------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Dispatch input events to the TabBar and the currently active tab."""
        if self.tab_bar.handle_event(event) is not None:
            return True

        tab = self.tab_bar.selected_key
        if tab == "recruit":
            return self._handle_recruit_event(event)
        if tab == "transport":
            return self._handle_transport_event(event)
        if tab == "inspector":
            return self._handle_inspector_event(event)
        return False

    def update(self, dt: float) -> None:
        """Advance transient UI feedback timers and sync button enabled states."""
        if self._feedback_timer > 0.0:
            self._feedback_timer = max(0.0, self._feedback_timer - float(dt))
            if self._feedback_timer <= 0.0:
                self._feedback_message = None

        ctrl = self.app.controller
        self._sync_controller_state(ctrl)
        self._refresh_button_states(ctrl)

    def draw(self, surface: pygame.Surface, theme: Theme) -> None:
        """Render the outer Banani command shell, TabBar, and active tab contents."""
        ctrl = self.app.controller
        self._sync_controller_state(ctrl)
        self._refresh_button_states(ctrl)

        is_inspector = self.tab_bar.selected_key == "inspector"
        outer_border = Palette.PRIMARY if is_inspector else Palette.BORDER
        draw_panel(
            surface,
            self.rect,
            bg_color=Palette.SURFACE,
            border_color=outer_border,
            radius=theme.layout.RADIUS_LG,
        )

        self.tab_bar.set_rect(self._compute_tab_rect(self.rect))
        self.tab_bar.draw(surface, theme)

        body_rect = self._compute_body_rect(self.rect)
        pygame.draw.line(
            surface,
            Palette.BORDER,
            (self.rect.x + 1, body_rect.y - 1),
            (self.rect.right - 1, body_rect.y - 1),
            1,
        )
        inner_surface_rect = pygame.Rect(
            self.rect.x + 1,
            body_rect.y,
            self.rect.width - 2,
            self.rect.bottom - body_rect.y - 1,
        )
        pygame.draw.rect(
            surface,
            Palette.INPUT_BG,
            inner_surface_rect,
            border_bottom_left_radius=theme.layout.RADIUS_LG - 1,
            border_bottom_right_radius=theme.layout.RADIUS_LG - 1,
        )

        if ctrl is None:
            self._draw_no_scenario_placeholder(surface, theme, body_rect)
            return

        prev_clip = surface.get_clip()
        surface.set_clip(inner_surface_rect)
        try:
            if self.tab_bar.selected_key == "recruit":
                self._draw_recruit_tab(surface, theme, ctrl, body_rect)
            elif self.tab_bar.selected_key == "transport":
                self._draw_transport_tab(surface, theme, ctrl, body_rect)
            else:
                self._draw_inspector_tab(surface, theme, ctrl, body_rect)
        finally:
            surface.set_clip(prev_clip)

    # -------------------------------------------------------------------------
    # State Synchronization & Action Handlers
    # -------------------------------------------------------------------------

    def _on_tab_changed(self, tab_key: str) -> None:
        """Reset transient hitboxes when switching tabs."""
        del tab_key
        self._soldier_checkbox_rects = []
        self._inspector_group_rects = []

    def _on_mode_changed(self, mode_key: str) -> None:
        """Clear stale error banners when the player switches transport mode."""
        del mode_key
        if self._feedback_is_error:
            self._feedback_message = None
            self._feedback_timer = 0.0

    def _set_feedback(self, message: str, *, is_error: bool, duration: float = 4.5) -> None:
        """Show a concise Spanish feedback message at the bottom of the panel."""
        self._feedback_message = message
        self._feedback_is_error = is_error
        self._feedback_timer = duration

    def _sync_controller_state(self, ctrl: Optional["SimulationController"]) -> None:
        """Keep selected origin, destination, soldiers, and inspected entity valid."""
        if ctrl is None:
            self._bound_controller_id = None
            self._selected_origin_id = None
            self._selected_dest_id = None
            self._selected_soldier_ids.clear()
            return

        ctrl_id = id(ctrl)
        if ctrl_id != self._bound_controller_id:
            self._bound_controller_id = ctrl_id
            self._selected_origin_id = None
            self._selected_dest_id = None
            self._selected_soldier_ids.clear()
            self._selected_entity = None
            self._user_cleared_entity = False

        origins = self._get_origin_candidates(ctrl)
        if origins and self._selected_origin_id not in origins:
            self._selected_origin_id = origins[0]

        destinations = self._get_destination_candidates(ctrl, self._selected_origin_id)
        if destinations and self._selected_dest_id not in destinations:
            self._selected_dest_id = destinations[0]
        elif not destinations:
            self._selected_dest_id = None

        # Prune any selected soldier IDs no longer stationed at the chosen origin.
        available_ids = {
            self._soldier_id(s)
            for s in self._get_available_soldiers_at(ctrl, self._selected_origin_id)
        }
        self._selected_soldier_ids = [
            sid for sid in self._selected_soldier_ids if sid in available_ids
        ]

        # Default inspector selection to the first active tower unless manually cleared.
        if self._selected_entity is None and not self._user_cleared_entity:
            towers = ctrl.elevated_graph.get_active_towers()
            if towers:
                self._selected_entity = ("TOWER", towers[0].get_id())
                self._inspector_group = "TOWER"

    def _refresh_button_states(self, ctrl: Optional["SimulationController"]) -> None:
        """Enable or disable recruitment and deployment buttons from controller state."""
        can_buy_state = ctrl is not None and ctrl.state in ("PLANNING", "RUNNING")
        for spec_key, _, cost, _, _ in self.SOLDIER_CATALOG:
            btn = self._buy_buttons[spec_key]
            btn.enabled = bool(can_buy_state and ctrl is not None and ctrl.budget.can_afford(cost))

        self._deploy_button.enabled = ctrl is not None and ctrl.state in ("PLANNING", "RUNNING")

    def _handle_buy_soldier(self, specialty: str) -> None:
        """Invoke controller.buy_soldier and surface clear Spanish feedback."""
        ctrl = self.app.controller
        if ctrl is None:
            self._set_feedback("Carga un escenario JSON antes de reclutar.", is_error=True)
            return

        cost_map = {key: cost for key, _, cost, _, _ in self.SOLDIER_CATALOG}
        label_map = {key: lbl for key, lbl, _, _, _ in self.SOLDIER_CATALOG}
        cost = cost_map.get(specialty, 0)
        label_es = label_map.get(specialty, specialty)

        if ctrl.state not in ("PLANNING", "RUNNING"):
            self._set_feedback(
                "No se pueden reclutar unidades: la simulación ya terminó.",
                is_error=True,
            )
            return

        if not ctrl.budget.can_afford(cost):
            self._set_feedback(
                f"Presupuesto insuficiente para {label_es} (${cost}).",
                is_error=True,
            )
            return

        soldier = ctrl.buy_soldier(specialty)
        if soldier is None:
            self._set_feedback("No fue posible completar el reclutamiento.", is_error=True)
            return

        sid = self._soldier_id(soldier)
        base_id = ctrl.elevated_graph.base_id or "BASE"
        if self._selected_origin_id == base_id and not self._selected_soldier_ids:
            self._selected_soldier_ids.append(sid)

        self._set_feedback(
            f"Reclutado: {label_es} '{sid}' en {base_id} (-${cost}).",
            is_error=False,
            duration=3.5,
        )

    def _handle_authorize_deployment(self) -> None:
        """Delegate deployment authorization to SimulationController with atomic feedback."""
        ctrl = self.app.controller
        if ctrl is None:
            self._set_feedback("Carga un escenario JSON válido primero.", is_error=True)
            return

        src_id = self._selected_origin_id or ""
        dst_id = self._selected_dest_id or ""
        soldier_ids = list(self._selected_soldier_ids)
        mode = self.mode_bar.selected_key

        if mode == "HELICOPTER":
            authorized = ctrl.request_air_move(soldier_ids, src_id, dst_id)
        else:
            authorized = ctrl.request_ground_move(soldier_ids, dst_id, mode)

        if authorized:
            count = len(soldier_ids)
            self._selected_soldier_ids.clear()
            pause_note = " (ESPACIO: iniciar)" if self.app.paused else ""
            self._set_feedback(
                f"Despliegue OK: {count} u. {src_id} → {dst_id}{pause_note}",
                is_error=False,
            )
            return

        reason = self._diagnose_failed_deployment(ctrl, soldier_ids, src_id, dst_id, mode)
        self._set_feedback(reason, is_error=True, duration=5.5)

    @staticmethod
    def _diagnose_failed_deployment(
        ctrl: "SimulationController",
        soldier_ids: Sequence[str],
        src_id: str,
        dst_id: str,
        mode: str,
    ) -> str:
        """Produce a read-only Spanish explanation when atomic move validation returns False."""
        if ctrl.state == "PLANNING":
            return "Despliegue rechazado: confirma primero el plan defensivo."
        if ctrl.state != "RUNNING":
            return "Despliegue rechazado: la simulación ya finalizó."
        if not soldier_ids:
            return "Selecciona al menos 1 soldado disponible en el origen."
        if not src_id or not dst_id or src_id == dst_id:
            return "Selecciona un destino distinto al origen."

        count = len(soldier_ids)
        if mode == "WALK" and count != 1:
            return f"El modo 'A Pie' admite solo 1 soldado ({count} elegidos)."
        if mode == "MOTO" and count not in (1, 2):
            return f"El modo 'Moto' admite 1 o 2 soldados ({count} elegidos)."

        if mode == "HELICOPTER":
            if count > 4:
                return f"El Helicóptero admite máx. 4 soldados ({count} elegidos)."
            if ctrl.helicopter_uses_remaining <= 0:
                return "Sin usos de helicóptero restantes."
            if not ctrl.budget.can_afford(ctrl.config.helicopter_cost):
                return (
                    f"Saldo insuficiente para vuelo "
                    f"(${ctrl.config.helicopter_cost} requeridos)."
                )
            return "No se pudo autorizar el vuelo aéreo."

        dst_vertex = ctrl.elevated_graph.get_vertex(dst_id)
        if dst_vertex is not None and hasattr(dst_vertex, "can_accept"):
            if not dst_vertex.can_accept(count):
                free = dst_vertex.get_free_capacity()
                return (
                    f"'{dst_id}' solo dispone de {free} cupo(s) libre(s) "
                    f"para {count} soldado(s)."
                )

        path, cost = ctrl.preview_ground_route(src_id, dst_id, mode)
        if len(path) < 2 or not math.isfinite(cost):
            mode_es = "a pie" if mode == "WALK" else "en moto"
            return (
                f"Sin ruta disponible {mode_es} entre '{src_id}' y '{dst_id}'."
            )

        return "Despliegue rechazado: verifica las unidades seleccionadas."

    # -------------------------------------------------------------------------
    # Tab Event Handlers
    # -------------------------------------------------------------------------

    @staticmethod
    def _handle_scroll_wheel(
        container: ScrollableContainer,
        event: pygame.event.Event,
    ) -> bool:
        """Scroll a ScrollableContainer using event.pos when present or mouse.get_pos()."""
        target_pos = getattr(event, "pos", None) or pygame.mouse.get_pos()
        if not container.rect.collidepoint(target_pos):
            return False

        if event.type == pygame.MOUSEWHEEL:
            container.scroll_y -= event.y * container.scroll_step
            container._clamp()
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button in (4, 5):
            delta = -container.scroll_step if event.button == 4 else container.scroll_step
            container.scroll_y += delta
            container._clamp()
            return True
        return False

    def _handle_recruit_event(self, event: pygame.event.Event) -> bool:
        """Process clicks and wheel scrolling in the Recruit tab."""
        for btn in self._buy_buttons.values():
            if btn.handle_event(event):
                return True
        if self._goto_transport_btn.handle_event(event):
            return True
        if self._handle_scroll_wheel(self._recruit_roster_scroll, event):
            return True
        return False

    def _handle_transport_event(self, event: pygame.event.Event) -> bool:
        """Process recruitment buttons, origin/destination steppers, checkboxes, and deploy."""
        ctrl = self.app.controller
        if ctrl is None:
            return False

        body_rect = self._compute_body_rect(self.rect)
        if body_rect.height >= 430:
            for btn in self._buy_buttons.values():
                if btn.handle_event(event):
                    return True

        if self.mode_bar.handle_event(event) is not None:
            return True

        if self._deploy_button.handle_event(event):
            return True

        if self._handle_scroll_wheel(self._soldiers_scroll, event):
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self._origin_prev_rect.collidepoint(pos):
                self._cycle_origin(ctrl, -1)
                return True
            if self._origin_next_rect.collidepoint(pos) or self._origin_box_rect.collidepoint(pos):
                self._cycle_origin(ctrl, 1)
                return True
            if self._dest_prev_rect.collidepoint(pos):
                self._cycle_destination(ctrl, -1)
                return True
            if self._dest_next_rect.collidepoint(pos) or self._dest_box_rect.collidepoint(pos):
                self._cycle_destination(ctrl, 1)
                return True
            if self._select_all_rect.collidepoint(pos):
                self._select_up_to_mode_capacity(ctrl)
                return True
            if self._clear_sel_rect.collidepoint(pos):
                self._selected_soldier_ids.clear()
                return True

            for sid, cb_rect in self._soldier_checkbox_rects:
                if cb_rect.collidepoint(pos):
                    if sid in self._selected_soldier_ids:
                        self._selected_soldier_ids.remove(sid)
                    else:
                        self._selected_soldier_ids.append(sid)
                    return True
        return False

    def _handle_inspector_event(self, event: pygame.event.Event) -> bool:
        """Process quick entity selectors, clear button, and convoy unit scrolling."""
        ctrl = self.app.controller
        if ctrl is None:
            return False

        if self._handle_scroll_wheel(self._convoy_scroll, event):
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self._entity_clear_rect.collidepoint(pos):
                self.set_selected_entity(None)
                return True

            for grp_key, grp_rect in self._inspector_group_rects:
                if grp_rect.collidepoint(pos):
                    self._inspector_group = grp_key
                    items = self._get_entities_for_group(ctrl, grp_key)
                    if items:
                        self.set_selected_entity(items[0])
                    return True

            if self._entity_prev_rect.collidepoint(pos):
                self._cycle_inspected_entity(ctrl, -1)
                return True
            if self._entity_next_rect.collidepoint(pos):
                self._cycle_inspected_entity(ctrl, 1)
                return True
        return False

    # -------------------------------------------------------------------------
    # Tab 1: Recruit ("Reclutar")
    # -------------------------------------------------------------------------

    def _draw_recruit_tab(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: "SimulationController",
        body_rect: pygame.Rect,
    ) -> None:
        """Render spacious soldier recruitment cards, budget telemetry, and garrison list."""
        cursor_y = body_rect.y
        sec_lbl = theme.fonts.get(11, mono=True, bold=True).render(
            "RECLUTAR EN BASE OPERATIVA",
            True,
            Palette.MUTED_TEXT,
        )
        surface.blit(sec_lbl, (body_rect.x, cursor_y))
        cursor_y += 20

        # Draw 3 detailed recruitment cards.
        for spec_key, name_es, cost, stats_line, detail_line in self.SOLDIER_CATALOG:
            card = pygame.Rect(body_rect.x, cursor_y, body_rect.width, 58)
            draw_panel(
                surface,
                card,
                bg_color=Palette.SURFACE,
                border_color=Palette.BORDER,
                radius=8,
            )
            icon_box = pygame.Rect(card.x + 10, card.centery - 16, 32, 32)
            draw_panel(
                surface,
                icon_box,
                bg_color=Palette.MUTED_BG,
                border_color=Palette.BORDER_STRONG,
                radius=6,
            )
            self._draw_soldier_icon(surface, icon_box.center, spec_key, Palette.FOREGROUND)

            btn = self._buy_buttons[spec_key]
            btn.rect = pygame.Rect(card.right - 92, card.centery - 14, 82, 28)
            btn.draw(surface, theme)

            text_x = icon_box.right + 10
            name_surf = theme.fonts.get(13, bold=True).render(name_es, True, Palette.FOREGROUND)
            cost_surf = theme.fonts.get(12, mono=True, bold=True).render(
                f"${cost}",
                True,
                Palette.EMERALD if ctrl.budget.can_afford(cost) else Palette.DANGER,
            )
            surface.blit(name_surf, (text_x, card.y + 7))
            surface.blit(cost_surf, (text_x + name_surf.get_width() + 7, card.y + 8))

            st_surf = theme.fonts.mono_sm.render(stats_line, True, Palette.MUTED_TEXT)
            surface.blit(st_surf, (text_x, card.y + 25))

            dt_surf = theme.fonts.get(10).render(detail_line, True, Palette.SUBTLE_TEXT)
            surface.blit(dt_surf, (text_x, card.y + 40))

            cursor_y += card.height + 7

        # Budget & Garrison summary card.
        cursor_y += 4
        avail = ctrl.budget.get_available_budget()
        reserved = ctrl.budget.reserved_budget
        kpi_rect = pygame.Rect(body_rect.x, cursor_y, body_rect.width, 46)
        draw_panel(
            surface,
            kpi_rect,
            bg_color=Palette.SURFACE,
            border_color=Palette.BORDER,
            radius=8,
        )
        b1 = theme.fonts.get(12, mono=True, bold=True).render(
            f"Disponible: ${avail:,}",
            True,
            Palette.EMERALD,
        )
        b2 = theme.fonts.mono_sm.render(
            f"Reservado: ${reserved:,} · Soldados totales: {len(ctrl.soldiers_by_id)}",
            True,
            Palette.MUTED_TEXT,
        )
        surface.blit(b1, (kpi_rect.x + 12, kpi_rect.y + 7))
        surface.blit(b2, (kpi_rect.x + 12, kpi_rect.y + 25))

        self._goto_transport_btn.rect = pygame.Rect(
            kpi_rect.right - 142,
            kpi_rect.centery - 13,
            132,
            26,
        )
        self._goto_transport_btn.draw(surface, theme)
        cursor_y += kpi_rect.height + 10

        # Stationed troops roster.
        roster_hdr = theme.fonts.get(11, mono=True, bold=True).render(
            "DOTACIÓN ACTUAL",
            True,
            Palette.MUTED_TEXT,
        )
        surface.blit(roster_hdr, (body_rect.x, cursor_y))
        cursor_y += 18

        feedback_reserve = 34 if self._feedback_message else 0
        roster_h = max(48, body_rect.bottom - cursor_y - feedback_reserve)
        roster_vp = pygame.Rect(body_rect.x, cursor_y, body_rect.width, roster_h)
        self._recruit_roster_scroll.set_rect(roster_vp)

        all_soldiers = list(ctrl.soldiers_by_id.values())
        row_h = 28
        gap = 4
        total_h = max(0, len(all_soldiers) * row_h + max(0, len(all_soldiers) - 1) * gap)
        self._recruit_roster_scroll.set_content_height(total_h)

        if not all_soldiers:
            empty = theme.fonts.small.render(
                "Aún no has comprado soldados en la base.",
                True,
                Palette.SUBTLE_TEXT,
            )
            surface.blit(empty, empty.get_rect(center=roster_vp.center))
        else:
            prev_clip = surface.get_clip()
            surface.set_clip(roster_vp)
            try:
                for idx, soldier in enumerate(all_soldiers):
                    ry = roster_vp.y + idx * (row_h + gap) - self._recruit_roster_scroll.scroll_y
                    if ry + row_h < roster_vp.top or ry > roster_vp.bottom:
                        continue
                    rrect = pygame.Rect(roster_vp.x, ry, roster_vp.width - 8, row_h)
                    draw_panel(
                        surface,
                        rrect,
                        bg_color=Palette.SURFACE,
                        border_color=Palette.BORDER,
                        radius=6,
                    )
                    sid = self._soldier_id(soldier)
                    spec = soldier.get_specialty() if hasattr(soldier, "get_specialty") else ""
                    spec_es = self.SOLDIER_LABELS_ES.get(spec, spec)
                    loc = soldier.get_current_vertex_id()
                    state = soldier.get_state()
                    if state == "IN_TRANSIT" or not loc:
                        loc_text = "En tránsito"
                    elif state == "STATIONED":
                        loc_text = f"{loc} (En torre)"
                    else:
                        loc_text = f"{loc} (En espera)"
                    st_col = (
                        Palette.EMERALD
                        if state == "STATIONED"
                        else (Palette.AMBER if state == "IN_TRANSIT" else Palette.CYAN)
                    )
                    lbl = theme.fonts.mono_sm.render(
                        f"{sid} · {spec_es}",
                        True,
                        Palette.FOREGROUND,
                    )
                    loc_s = theme.fonts.mono_sm.render(loc_text, True, st_col)
                    surface.blit(lbl, (rrect.x + 10, rrect.centery - lbl.get_height() // 2))
                    surface.blit(
                        loc_s,
                        (rrect.right - loc_s.get_width() - 10, rrect.centery - loc_s.get_height() // 2),
                    )
            finally:
                surface.set_clip(prev_clip)
            self._recruit_roster_scroll.draw_scrollbar(surface)

        if self._feedback_message:
            fb_rect = pygame.Rect(body_rect.x, body_rect.bottom - 28, body_rect.width, 28)
            self._draw_feedback_banner(surface, theme, fb_rect)

    # -------------------------------------------------------------------------
    # Tab 2: Transport ("Transporte" — Banani Vista 3)
    # -------------------------------------------------------------------------

    def _draw_transport_tab(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: "SimulationController",
        body_rect: pygame.Rect,
    ) -> None:
        """Render Banani Vista 3 quick-recruitment block + tactical transport form."""
        cursor_y = body_rect.y
        show_quick_recruit = body_rect.height >= 430

        # A. Top compact recruitment block (matches vista3_dashboard.html lines 1880-2078).
        if show_quick_recruit:
            hdr = theme.fonts.get(11, mono=True, bold=True).render(
                "RECLUTAR EN BASE",
                True,
                Palette.MUTED_TEXT,
            )
            surface.blit(hdr, (body_rect.x, cursor_y))
            cursor_y += 17

            for spec_key, name_es, cost, stats_line, _ in self.SOLDIER_CATALOG:
                card = pygame.Rect(body_rect.x, cursor_y, body_rect.width, 39)
                draw_panel(
                    surface,
                    card,
                    bg_color=Palette.INPUT_BG,
                    border_color=Palette.BORDER,
                    radius=7,
                )
                icon_box = pygame.Rect(card.x + 8, card.centery - 13, 26, 26)
                draw_panel(
                    surface,
                    icon_box,
                    bg_color=Palette.MUTED_BG,
                    border_color=Palette.BORDER_STRONG,
                    radius=5,
                )
                self._draw_soldier_icon(surface, icon_box.center, spec_key, Palette.FOREGROUND)

                btn = self._buy_buttons[spec_key]
                btn.rect = pygame.Rect(card.right - 84, card.centery - 12, 76, 24)
                btn.draw(surface, theme)

                tx = icon_box.right + 8
                nm_surf = theme.fonts.get(12, bold=True).render(name_es, True, Palette.FOREGROUND)
                cs_surf = theme.fonts.get(11, mono=True, bold=True).render(
                    f"${cost}",
                    True,
                    Palette.EMERALD if ctrl.budget.can_afford(cost) else Palette.SUBTLE_TEXT,
                )
                surface.blit(nm_surf, (tx, card.y + 4))
                surface.blit(cs_surf, (tx + nm_surf.get_width() + 6, card.y + 5))

                st_surf = theme.fonts.mono_sm.render(stats_line, True, Palette.MUTED_TEXT)
                surface.blit(st_surf, (tx, card.y + 20))
                cursor_y += card.height + 5

            cursor_y += 4
            pygame.draw.line(
                surface,
                Palette.BORDER,
                (body_rect.x, cursor_y),
                (body_rect.right, cursor_y),
                1,
            )
            cursor_y += 8

        # B. ORDENAR TRANSPORTE section.
        tr_hdr = theme.fonts.get(11, mono=True, bold=True).render(
            "ORDENAR TRANSPORTE",
            True,
            Palette.PRIMARY,
        )
        surface.blit(tr_hdr, (body_rect.x, cursor_y))

        # Quick Select-Max / Clear links next to header.
        clr_lbl = theme.fonts.mono_sm.render("Limpiar", True, Palette.MUTED_TEXT)
        sel_lbl = theme.fonts.mono_sm.render("Sel. cupo", True, Palette.CYAN)
        self._clear_sel_rect = pygame.Rect(
            body_rect.right - clr_lbl.get_width() - 4,
            cursor_y,
            clr_lbl.get_width() + 4,
            16,
        )
        self._select_all_rect = pygame.Rect(
            self._clear_sel_rect.x - sel_lbl.get_width() - 12,
            cursor_y,
            sel_lbl.get_width() + 4,
            16,
        )
        surface.blit(sel_lbl, (self._select_all_rect.x, cursor_y))
        surface.blit(clr_lbl, (self._clear_sel_rect.x, cursor_y))
        cursor_y += 18

        # 1. Origin selector row.
        src_id = self._selected_origin_id or "BASE"
        avail_soldiers = self._get_available_soldiers_at(ctrl, src_id)
        avail_word = "disponible" if len(avail_soldiers) == 1 else "disponibles"
        origin_value = f"{src_id} ({len(avail_soldiers)} {avail_word})"
        (
            self._origin_box_rect,
            self._origin_prev_rect,
            self._origin_next_rect,
        ) = self._draw_stepper_selector(
            surface,
            theme,
            pygame.Rect(body_rect.x, cursor_y, body_rect.width, 32),
            "Origen",
            origin_value,
        )
        cursor_y += 37

        # Reserve bottom heights for Mode + Destino + Feedback + Deploy button.
        feedback_h = 26 if self._feedback_message else 0
        bottom_fixed_h = (
            32  # mode_bar
            + 6
            + 32  # destino
            + (feedback_h + 6 if feedback_h else 0)
            + 10
            + 38  # deploy button
        )
        checklist_h = max(46, body_rect.bottom - cursor_y - bottom_fixed_h - 6)
        checklist_vp = pygame.Rect(body_rect.x, cursor_y, body_rect.width, checklist_h)
        self._soldiers_scroll.set_rect(checklist_vp)

        # 2. Checkboxes grid (2 columns) for stationed soldiers at src_id.
        self._soldier_checkbox_rects = []
        if not avail_soldiers:
            self._soldiers_scroll.set_content_height(0)
            draw_panel(
                surface,
                checklist_vp,
                bg_color=Palette.SURFACE,
                border_color=Palette.BORDER,
                radius=6,
            )
            empty_txt = theme.fonts.mono_sm.render(
                f"Sin soldados disponibles en '{src_id}' (recluta o cambia origen).",
                True,
                Palette.SUBTLE_TEXT,
            )
            surface.blit(empty_txt, empty_txt.get_rect(center=checklist_vp.center))
        else:
            cols = 2
            col_gap = 6
            row_gap = 5
            chip_h = 27
            usable_w = checklist_vp.width - (8 if len(avail_soldiers) > 4 else 0)
            chip_w = (usable_w - col_gap) // cols
            rows = (len(avail_soldiers) + cols - 1) // cols
            content_h = rows * chip_h + max(0, rows - 1) * row_gap
            self._soldiers_scroll.set_content_height(content_h)

            prev_clip = surface.get_clip()
            surface.set_clip(checklist_vp)
            try:
                for idx, soldier in enumerate(avail_soldiers):
                    sid = self._soldier_id(soldier)
                    r_idx = idx // cols
                    c_idx = idx % cols
                    cx = checklist_vp.x + c_idx * (chip_w + col_gap)
                    cy = checklist_vp.y + r_idx * (chip_h + row_gap) - self._soldiers_scroll.scroll_y
                    chip_rect = pygame.Rect(cx, cy, chip_w, chip_h)

                    if chip_rect.bottom >= checklist_vp.top and chip_rect.top <= checklist_vp.bottom:
                        checked = sid in self._selected_soldier_ids
                        bg = Palette.EMERALD_SOFT if checked else Palette.SURFACE
                        border = Palette.PRIMARY if checked else Palette.BORDER
                        fg = Palette.FOREGROUND if checked else Palette.MUTED_TEXT
                        draw_panel(surface, chip_rect, bg_color=bg, border_color=border, radius=6)

                        box = pygame.Rect(chip_rect.x + 7, chip_rect.centery - 7, 14, 14)
                        draw_panel(
                            surface,
                            box,
                            bg_color=Palette.PRIMARY if checked else Palette.INPUT_BG,
                            border_color=Palette.PRIMARY if checked else Palette.BORDER_STRONG,
                            radius=3,
                        )
                        if checked:
                            cx_b, cy_b = box.center
                            pygame.draw.lines(
                                surface,
                                Palette.PRIMARY_FG,
                                False,
                                [(cx_b - 4, cy_b), (cx_b - 1, cy_b + 3), (cx_b + 4, cy_b - 3)],
                                2,
                            )

                        lbl = theme.fonts.mono_sm.render(sid, True, fg)
                        surface.blit(lbl, (box.right + 6, chip_rect.centery - lbl.get_height() // 2))
                        self._soldier_checkbox_rects.append((sid, chip_rect))
            finally:
                surface.set_clip(prev_clip)
            self._soldiers_scroll.draw_scrollbar(surface)

        cursor_y = checklist_vp.bottom + 6

        # 3. Segmented Transport Mode selector ('WALK', 'MOTO', 'HELICOPTER').
        self.mode_bar.set_rect(pygame.Rect(body_rect.x, cursor_y, body_rect.width, 32))
        self.mode_bar.draw(surface, theme)
        cursor_y += 38

        # 4. Destination selector row showing tower.get_free_capacity().
        dst_label = self._format_destination_label(ctrl, self._selected_dest_id)
        (
            self._dest_box_rect,
            self._dest_prev_rect,
            self._dest_next_rect,
        ) = self._draw_stepper_selector(
            surface,
            theme,
            pygame.Rect(body_rect.x, cursor_y, body_rect.width, 32),
            "Destino",
            dst_label,
        )
        cursor_y += 38

        # 5. Optional validation / confirmation toast.
        if self._feedback_message:
            fb_rect = pygame.Rect(body_rect.x, cursor_y, body_rect.width, 26)
            self._draw_feedback_banner(surface, theme, fb_rect)
            cursor_y += 32

        # 6. Primary CTA "Autorizar Despliegue".
        self._deploy_button.rect = pygame.Rect(
            body_rect.x,
            body_rect.bottom - 38,
            body_rect.width,
            38,
        )
        self._deploy_button.draw(surface, theme)

    # -------------------------------------------------------------------------
    # Tab 3: Inspector ("Inspector" — Banani Vista 4)
    # -------------------------------------------------------------------------

    def _draw_inspector_tab(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: "SimulationController",
        body_rect: pygame.Rect,
    ) -> None:
        """Render quick-select bar, selected entity card, and General P. Tardo convoy card."""
        cursor_y = body_rect.y

        # 1. Quick entity selector strip (Torres | Puentes | Corredores + < >).
        cursor_y = self._draw_inspector_quick_bar(surface, theme, ctrl, body_rect.x, cursor_y, body_rect.width)
        cursor_y += 7

        # 2. Selected entity card (Tower, ElevatedVertex, Bridge, ElevatedEdge, or Corridor).
        entity_card_h = self._draw_selected_entity_card(
            surface,
            theme,
            ctrl,
            body_rect.x,
            cursor_y,
            body_rect.width,
            max_allowed_h=max(125, body_rect.height - 215),
        )
        cursor_y += entity_card_h + 8

        # 3. "Formación General P. Tardo" card filling the remaining height.
        convoy_card_rect = pygame.Rect(
            body_rect.x,
            cursor_y,
            body_rect.width,
            max(130, body_rect.bottom - cursor_y),
        )
        self._draw_convoy_formation_card(surface, theme, ctrl, convoy_card_rect)

    def _draw_inspector_quick_bar(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: "SimulationController",
        x: int,
        y: int,
        width: int,
    ) -> int:
        """Draw quick-filter buttons to inspect Towers, Bridges, or Corridors without map clicks."""
        self._inspector_group_rects = []
        groups = (
            ("TOWER", "Torres"),
            ("BRIDGE", "Puentes"),
            ("CORRIDOR", "Corredores"),
        )
        gap = 5
        arrow_w = 26
        grp_w = (width - arrow_w * 2 - gap * 4) // len(groups)
        cx = x
        for grp_key, grp_lbl in groups:
            grect = pygame.Rect(cx, y, grp_w, 24)
            active = self._inspector_group == grp_key
            bg = Palette.EMERALD_SOFT if active else Palette.SURFACE
            border = Palette.PRIMARY if active else Palette.BORDER
            fg = Palette.PRIMARY if active else Palette.MUTED_TEXT
            draw_panel(surface, grect, bg_color=bg, border_color=border, radius=5)
            txt = theme.fonts.get(11, mono=True, bold=active).render(grp_lbl, True, fg)
            surface.blit(txt, txt.get_rect(center=grect.center))
            self._inspector_group_rects.append((grp_key, grect))
            cx += grp_w + gap

        self._entity_prev_rect = pygame.Rect(cx, y, arrow_w, 24)
        self._entity_next_rect = pygame.Rect(cx + arrow_w + gap, y, arrow_w, 24)
        for rect_btn, sym in ((self._entity_prev_rect, "‹"), (self._entity_next_rect, "›")):
            draw_panel(
                surface,
                rect_btn,
                bg_color=Palette.SURFACE,
                border_color=Palette.BORDER_STRONG,
                radius=5,
            )
            s = theme.fonts.get(14, mono=True, bold=True).render(sym, True, Palette.FOREGROUND)
            surface.blit(s, s.get_rect(center=rect_btn.center))

        return y + 24

    def _draw_selected_entity_card(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: "SimulationController",
        x: int,
        y: int,
        width: int,
        max_allowed_h: int,
    ) -> int:
        """Render detailed card for the currently selected Tower, Bridge, or Corridor."""
        resolved_kind, entity_obj = self._resolve_selected_entity(ctrl, self._selected_entity)

        if entity_obj is None:
            self._entity_clear_rect = pygame.Rect(0, 0, 0, 0)
            card = pygame.Rect(x, y, width, 64)
            draw_panel(
                surface,
                card,
                bg_color=Palette.SURFACE,
                border_color=Palette.BORDER,
                radius=8,
            )
            hint = (
                "Haz clic sobre una torre, puente o corredor en el mapa 2D "
                "o usa los botones superiores para inspeccionar sus métricas."
            )
            draw_wrapped_text(
                surface,
                hint,
                card.inflate(-20, -14),
                theme.fonts.small,
                color=Palette.MUTED_TEXT,
            )
            return card.height

        # Case A: Active Tower.
        if resolved_kind == "TOWER" and isinstance(entity_obj, Tower):
            stationed = entity_obj.stationed_soldiers
            max_visible_soldiers = max(1, (max_allowed_h - 86) // 34)
            shown_soldiers = stationed[:max_visible_soldiers]
            rows_h = len(shown_soldiers) * 32 + max(0, len(shown_soldiers) - 1) * 4
            if not shown_soldiers:
                rows_h = 22
            card_h = 86 + rows_h
            card = pygame.Rect(x, y, width, card_h)
            draw_panel(
                surface,
                card,
                bg_color=Palette.SURFACE,
                border_color=Palette.EMERALD,
                radius=8,
            )

            draw_badge(
                surface,
                f"TORRE ACTIVA · {entity_obj.get_id()}",
                (card.x + 10, card.y + 9),
                theme.fonts.get(10, mono=True, bold=True),
                text_color=Palette.PRIMARY_FG,
                bg_color=Palette.EMERALD,
                border_color=Palette.EMERALD,
                pad_x=7,
                pad_y=2,
                radius=4,
            )
            self._draw_clear_entity_button(surface, theme, card)

            z_val = entity_obj.get_height()
            rv_val = entity_obj.surveillance_radius
            meta = theme.fonts.mono_sm.render(
                f"Radio Vigilancia = {rv_val:.1f}m",
                True,
                Palette.MUTED_TEXT,
            )
            surface.blit(meta, (card.x + 10, card.y + 32))

            occ = len(stationed)
            max_cap = entity_obj.max_capacity
            res = entity_obj.reserved_slots
            free = entity_obj.get_free_capacity()
            occ_lbl = theme.fonts.mono_sm.render(
                f"Ocupación: {occ} / {max_cap} · {res} reservado(s)",
                True,
                Palette.MUTED_TEXT,
            )
            free_word = "libre" if free == 1 else "libres"
            free_col = Palette.EMERALD if free > 0 else Palette.AMBER
            free_lbl = theme.fonts.get(11, mono=True, bold=True).render(
                f"({free} {free_word})",
                True,
                free_col,
            )
            surface.blit(occ_lbl, (card.x + 10, card.y + 49))
            surface.blit(free_lbl, (card.right - free_lbl.get_width() - 10, card.y + 49))

            # Dual occupancy + reservation bar.
            bar_rect = pygame.Rect(card.x + 10, card.y + 66, card.width - 20, 6)
            pygame.draw.rect(surface, Palette.MUTED_BG, bar_rect, border_radius=3)
            occ_w = int(round(bar_rect.width * (occ / float(max_cap)))) if max_cap > 0 else 0
            res_w = int(round(bar_rect.width * (res / float(max_cap)))) if max_cap > 0 else 0
            if occ_w > 0:
                pygame.draw.rect(
                    surface,
                    Palette.EMERALD,
                    pygame.Rect(bar_rect.x, bar_rect.y, occ_w, bar_rect.height),
                    border_radius=3,
                )
            if res_w > 0:
                pygame.draw.rect(
                    surface,
                    Palette.AMBER,
                    pygame.Rect(
                        bar_rect.x + occ_w,
                        bar_rect.y,
                        min(res_w, bar_rect.width - occ_w),
                        bar_rect.height,
                    ),
                    border_radius=3,
                )

            sy = card.y + 77
            if not shown_soldiers:
                empty_s = theme.fonts.mono_sm.render(
                    "Sin soldados estacionados actualmente.",
                    True,
                    Palette.SUBTLE_TEXT,
                )
                surface.blit(empty_s, (card.x + 10, sy + 2))
                sy += 22
            else:
                for soldier in shown_soldiers:
                    srow = pygame.Rect(card.x + 10, sy, card.width - 20, 32)
                    draw_panel(
                        surface,
                        srow,
                        bg_color=Palette.INPUT_BG,
                        border_color=Palette.BORDER,
                        radius=6,
                    )
                    sid = self._soldier_id(soldier)
                    spec = soldier.get_specialty()
                    spec_es = self.SOLDIER_LABELS_ES.get(spec, spec)
                    eff_r = soldier.get_effective_range(ctrl.config.beta, z_val)
                    dps = soldier.get_dps()

                    t1 = theme.fonts.get(11, bold=True).render(
                        f"{sid} · {spec_es}",
                        True,
                        Palette.FOREGROUND,
                    )
                    t2 = theme.fonts.get(10, mono=True).render(
                        f"DPS {dps:.1f} · Alcance {eff_r:.1f}m",
                        True,
                        Palette.MUTED_TEXT,
                    )
                    surface.blit(t1, (srow.x + 8, srow.y + 2))
                    surface.blit(t2, (srow.x + 8, srow.y + 16))

                    ready = soldier.can_attack(ctrl.logical_clock)
                    if ready:
                        st_txt = "● Listo"
                        st_col = Palette.EMERALD
                    else:
                        period = 1.0 / soldier.attack_frequency
                        elapsed = ctrl.logical_clock - (soldier.last_attack_time or 0.0)
                        rem = max(0.0, period - elapsed)
                        st_txt = f"● Recarga {rem:.1f}s"
                        st_col = Palette.AMBER
                    st_surf = theme.fonts.get(10, mono=True, bold=True).render(st_txt, True, st_col)
                    surface.blit(
                        st_surf,
                        (srow.right - st_surf.get_width() - 8, srow.centery - st_surf.get_height() // 2),
                    )
                    sy += 36

            return card.height

        # Case B: Bridge (with structural resistance & rebuild_timer).
        if resolved_kind == "BRIDGE" and isinstance(entity_obj, Bridge):
            card = pygame.Rect(x, y, width, 108)
            collapsed = not entity_obj.enabled or entity_obj.under_reconstruction
            accent = Palette.DANGER if collapsed else Palette.CYAN
            draw_panel(surface, card, bg_color=Palette.SURFACE, border_color=accent, radius=8)

            badge_txt = (
                f"PUENTE COLAPSADO · {entity_obj.get_id()}"
                if collapsed
                else f"PUENTE ACTIVO · {entity_obj.get_id()}"
            )
            draw_badge(
                surface,
                badge_txt,
                (card.x + 10, card.y + 9),
                theme.fonts.get(10, mono=True, bold=True),
                text_color=Palette.PRIMARY_FG,
                bg_color=accent,
                border_color=accent,
                pad_x=7,
                pad_y=2,
                radius=4,
            )
            self._draw_clear_entity_button(surface, theme, card)

            walk_s = f"{entity_obj.walk_time:.1f}s" if entity_obj.walk_time is not None else "N/A"
            moto_s = f"{entity_obj.moto_time:.1f}s" if entity_obj.moto_time is not None else "N/A"
            ep_txt = theme.fonts.mono_sm.render(
                f"Pie: {walk_s} · Moto: {moto_s}",
                True,
                Palette.MUTED_TEXT,
            )
            surface.blit(ep_txt, (card.x + 10, card.y + 33))

            cur_r = entity_obj.current_resistance
            max_r = entity_obj.max_resistance
            if entity_obj.under_reconstruction:
                res_line = (
                    f"Resistencia: {cur_r}/{max_r} · "
                    f"Reconstruyendo: {entity_obj.rebuild_timer:.1f}s / {entity_obj.rebuild_time:.1f}s"
                )
                ratio = 1.0 - (entity_obj.rebuild_timer / max(0.01, entity_obj.rebuild_time))
                bar_col = Palette.AMBER
            else:
                res_line = f"Resistencia: {cur_r}/{max_r}"
                ratio = cur_r / float(max(1, max_r))
                bar_col = Palette.CYAN if ratio > 0.5 else Palette.AMBER

            r_surf = theme.fonts.mono_sm.render(res_line, True, Palette.FOREGROUND)
            surface.blit(r_surf, (card.x + 10, card.y + 54))
            draw_progress_bar(
                surface,
                pygame.Rect(card.x + 10, card.y + 78, card.width - 20, 8),
                ratio,
                fill_color=bar_col,
                track_color=Palette.MUTED_BG,
                border_color=Palette.BORDER,
            )
            return card.height

        # Case C: Maze Corridor (t(e), P(e), w(e)).
        if resolved_kind == "CORRIDOR" and isinstance(entity_obj, Corridor):
            card = pygame.Rect(x, y, width, 102)
            draw_panel(
                surface,
                card,
                bg_color=Palette.SURFACE,
                border_color=Palette.CYAN,
                radius=8,
            )
            hdr = theme.fonts.get(11, mono=True, bold=True).render(
                f"Corredor {entity_obj.get_id()}",
                True,
                Palette.CYAN,
            )
            surface.blit(hdr, (card.x + 10, card.y + 10))
            self._draw_clear_entity_button(surface, theme, card)

            base_t = entity_obj.get_base_time()
            danger = entity_obj.current_danger
            weight = entity_obj.current_weight
            m1 = theme.fonts.mono_sm.render(
                f"Tiempo base: {base_t:.1f}s · Peligro: {danger:.1f} · Peso: {weight:.1f}",
                True,
                Palette.FOREGROUND,
            )
            m2 = theme.fonts.get(10, mono=True).render(
                f"Longitud: {entity_obj.length:.1f}m · Velocidad: {entity_obj.speed:.1f}m/s",
                True,
                Palette.MUTED_TEXT,
            )
            surface.blit(m1, (card.x + 10, card.y + 33))
            surface.blit(m2, (card.x + 10, card.y + 52))

            max_p = max(
                (
                    c.current_danger
                    for c in ctrl.maze_graph.edges_by_id.values()
                    if hasattr(c, "current_danger")
                ),
                default=0.0,
            )
            norm_p = (danger / max_p) if max_p > 0.0 else 0.0
            draw_progress_bar(
                surface,
                pygame.Rect(card.x + 10, card.y + 74, card.width - 20, 8),
                norm_p if danger > 0.0 else 0.06,
                fill_color=danger_to_color(norm_p),
                track_color=Palette.MUTED_BG,
                border_color=Palette.BORDER,
            )
            return card.height

        # Case D: Generic ElevatedVertex / ElevatedEdge / MazeVertex fallback.
        card = pygame.Rect(x, y, width, 82)
        draw_panel(surface, card, bg_color=Palette.SURFACE, border_color=Palette.BORDER_STRONG, radius=8)
        obj_id = entity_obj.get_id() if hasattr(entity_obj, "get_id") else str(entity_obj)
        draw_badge(
            surface,
            f"{resolved_kind} · {obj_id}",
            (card.x + 10, card.y + 9),
            theme.fonts.get(10, mono=True, bold=True),
            text_color=Palette.CYAN,
            bg_color=Palette.CYAN_SOFT,
            border_color=Palette.CYAN,
            pad_x=7,
            pad_y=2,
            radius=4,
        )
        self._draw_clear_entity_button(surface, theme, card)

        if hasattr(entity_obj, "get_coords"):
            px, py = entity_obj.get_coords()
            sold_n = len(getattr(entity_obj, "stationed_soldiers", []))
            info = f"Posición: ({px:.1f}, {py:.1f}) · Tropas: {sold_n}"
        elif hasattr(entity_obj, "u_id"):
            walk_s = f"{entity_obj.walk_time:.1f}s" if getattr(entity_obj, "walk_time", None) else "N/A"
            moto_s = f"{entity_obj.moto_time:.1f}s" if getattr(entity_obj, "moto_time", None) else "N/A"
            info = f"Pie: {walk_s} · Moto: {moto_s}"
        else:
            info = f"Entidad '{obj_id}' seleccionada."
        surface.blit(theme.fonts.mono_sm.render(info, True, Palette.MUTED_TEXT), (card.x + 10, card.y + 42))
        return card.height

    def _draw_clear_entity_button(
        self,
        surface: pygame.Surface,
        theme: Theme,
        card: pygame.Rect,
    ) -> None:
        """Draw the top-right [✕] button inside the selected entity card."""
        self._entity_clear_rect = pygame.Rect(card.right - 30, card.y + 8, 20, 20)
        draw_panel(
            surface,
            self._entity_clear_rect,
            bg_color=Palette.INPUT_BG,
            border_color=Palette.BORDER,
            radius=4,
        )
        cx_x, cy_x = self._entity_clear_rect.center
        pygame.draw.line(surface, Palette.MUTED_TEXT, (cx_x - 4, cy_x - 4), (cx_x + 4, cy_x + 4), 2)
        pygame.draw.line(surface, Palette.MUTED_TEXT, (cx_x + 4, cy_x - 4), (cx_x - 4, cy_x + 4), 2)

    def _draw_convoy_formation_card(
        self,
        surface: pygame.Surface,
        theme: Theme,
        ctrl: "SimulationController",
        card: pygame.Rect,
    ) -> None:
        """Render 'Formación General P. Tardo' route chips, dynamic weight, and unit HP list."""
        draw_panel(
            surface,
            card,
            bg_color=Palette.SURFACE,
            border_color=Palette.DANGER,
            radius=8,
        )

        convoy = ctrl.convoy
        icon_box = pygame.Rect(card.x + 10, card.y + 9, 26, 26)
        draw_panel(surface, icon_box, bg_color=Palette.DANGER, border_color=None, radius=6)
        self._draw_siren_icon(surface, icon_box.center, Palette.FOREGROUND)

        title = theme.fonts.get(12, bold=True).render(
            "Formación General P. Tardo",
            True,
            Palette.FOREGROUND,
        )
        surface.blit(title, (icon_box.right + 8, card.y + 8))

        alive_n = len(convoy.get_alive_units())
        seg_text = f"({alive_n}/{len(convoy.units)} vivas)"
        seg_surf = theme.fonts.mono_sm.render(seg_text, True, Palette.MUTED_TEXT)
        surface.blit(seg_surf, (icon_box.right + 8, card.y + 23))

        # Scrollable list of individual machines in convoy.units.
        units_vp = pygame.Rect(
            card.x + 10,
            card.y + 44,
            card.width - 20,
            max(42, card.bottom - (card.y + 44) - 8),
        )
        self._convoy_scroll.set_rect(units_vp)

        units = convoy.units
        row_h = 42
        gap = 5
        total_h = max(0, len(units) * row_h + max(0, len(units) - 1) * gap)
        self._convoy_scroll.set_content_height(total_h)

        prev_clip = surface.get_clip()
        surface.set_clip(units_vp)
        try:
            for idx, unit in enumerate(units):
                ry = units_vp.y + idx * (row_h + gap) - self._convoy_scroll.scroll_y
                if ry + row_h < units_vp.top or ry > units_vp.bottom:
                    continue

                urect = pygame.Rect(units_vp.x, ry, units_vp.width - 8, row_h)
                alive = unit.is_alive()
                draw_panel(
                    surface,
                    urect,
                    bg_color=Palette.INPUT_BG if alive else Palette.MUTED_BG,
                    border_color=Palette.BORDER,
                    radius=6,
                )

                u_icon = pygame.Rect(urect.x + 7, urect.centery - 12, 24, 24)
                draw_panel(
                    surface,
                    u_icon,
                    bg_color=Palette.DANGER_SOFT if alive else Palette.SURFACE,
                    border_color=Palette.DANGER if alive else Palette.BORDER,
                    radius=5,
                )
                self._draw_unit_glyph(
                    surface,
                    u_icon.center,
                    alive=alive,
                    color=Palette.DANGER if alive else Palette.SUBTLE_TEXT,
                )

                tx = u_icon.right + 8
                type_es = self.ENEMY_LABELS_ES.get(unit.unit_type, unit.unit_type)
                status_label = f"{unit.id} · {type_es}" if alive else f"{unit.id} · Destruido"
                name_col = Palette.FOREGROUND if alive else Palette.SUBTLE_TEXT
                u_name = theme.fonts.get(11, bold=True).render(status_label, True, name_col)
                surface.blit(u_name, (tx, urect.y + 4))

                rew_text = (
                    f"Recompensa ${unit.reward}"
                    if alive
                    else ("Recompensa cobrada" if unit.reward_claimed else "Destruido")
                )
                rew_surf = theme.fonts.get(10, mono=True).render(
                    rew_text,
                    True,
                    Palette.MUTED_TEXT if alive else Palette.SUBTLE_TEXT,
                )
                surface.blit(rew_surf, (urect.right - rew_surf.get_width() - 8, urect.y + 5))

                hp_lbl = theme.fonts.get(10, mono=True).render(
                    f"{unit.current_hp:.0f} / {unit.max_hp:.0f} HP",
                    True,
                    Palette.MUTED_TEXT if alive else Palette.SUBTLE_TEXT,
                )
                hp_lbl_x = urect.right - hp_lbl.get_width() - 8
                surface.blit(hp_lbl, (hp_lbl_x, urect.y + 22))

                bar_w = max(40, hp_lbl_x - tx - 8)
                hp_ratio = (unit.current_hp / unit.max_hp) if unit.max_hp > 0 else 0.0
                hp_color = (
                    Palette.EMERALD
                    if hp_ratio >= 0.99
                    else (Palette.DANGER if alive else Palette.SUBTLE_TEXT)
                )
                draw_progress_bar(
                    surface,
                    pygame.Rect(tx, urect.y + 26, bar_w, 6),
                    hp_ratio,
                    fill_color=hp_color,
                    track_color=Palette.SURFACE,
                    border_color=Palette.BORDER,
                    radius=3,
                )
        finally:
            surface.set_clip(prev_clip)

        self._convoy_scroll.draw_scrollbar(surface)

    # -------------------------------------------------------------------------
    # Domain Read-Only Queries & Cycling Helpers
    # -------------------------------------------------------------------------

    @staticmethod
    def _soldier_id(soldier: Any) -> str:
        if hasattr(soldier, "get_id"):
            return str(soldier.get_id())
        return str(getattr(soldier, "id", "soldier"))

    @staticmethod
    def _get_available_soldiers_at(
        ctrl: "SimulationController",
        vertex_id: Optional[str],
    ) -> List[Any]:
        """Return soldiers currently stationed (not IN_TRANSIT) at vertex_id."""
        if not vertex_id:
            return []
        vertex = ctrl.elevated_graph.get_vertex(vertex_id)
        if vertex is None or not hasattr(vertex, "stationed_soldiers"):
            return []
        result: List[Any] = []
        for soldier in vertex.stationed_soldiers:
            state = soldier.get_state() if hasattr(soldier, "get_state") else getattr(soldier, "state", "")
            if state != "IN_TRANSIT":
                result.append(soldier)
        return result

    def _get_origin_candidates(self, ctrl: "SimulationController") -> List[str]:
        """Return BASE first, followed by vertices with stationed soldiers, then other G_E vertices."""
        base_id = ctrl.elevated_graph.base_id
        with_soldiers: List[str] = []
        others: List[str] = []
        for vid in sorted(ctrl.elevated_graph.vertices_by_id.keys()):
            if vid == base_id:
                continue
            if self._get_available_soldiers_at(ctrl, vid):
                with_soldiers.append(vid)
            else:
                others.append(vid)
        ordered: List[str] = []
        if base_id is not None:
            ordered.append(base_id)
        ordered.extend(with_soldiers)
        ordered.extend(others)
        return ordered

    @staticmethod
    def _get_destination_candidates(
        ctrl: "SimulationController",
        origin_id: Optional[str],
    ) -> List[str]:
        """Return active Towers first, then remaining G_E vertices excluding origin_id."""
        tower_ids = [
            t.get_id()
            for t in ctrl.elevated_graph.get_active_towers()
            if t.get_id() != origin_id
        ]
        tower_set = set(tower_ids)
        other_ids = [
            vid
            for vid in sorted(ctrl.elevated_graph.vertices_by_id.keys())
            if vid != origin_id and vid not in tower_set
        ]
        return tower_ids + other_ids

    def _format_destination_label(
        self,
        ctrl: "SimulationController",
        dest_id: Optional[str],
    ) -> str:
        """Format destination vertex with free tower capacity or position role."""
        if not dest_id:
            return "Sin destino"
        vertex = ctrl.elevated_graph.get_vertex(dest_id)
        if vertex is None:
            return dest_id
        if hasattr(vertex, "get_free_capacity"):
            free = vertex.get_free_capacity()
            word = "libre" if free == 1 else "libres"
            return f"{dest_id} ({free} {word})"
        pos_type = getattr(vertex, "pos_type", "TRANSIT")
        role_es = self.POS_TYPE_LABELS_ES.get(pos_type, pos_type)
        return f"{dest_id} ({role_es})"

    def _cycle_origin(self, ctrl: "SimulationController", step: int) -> None:
        candidates = self._get_origin_candidates(ctrl)
        if not candidates:
            return
        curr_idx = (
            candidates.index(self._selected_origin_id)
            if self._selected_origin_id in candidates
            else 0
        )
        self._selected_origin_id = candidates[(curr_idx + step) % len(candidates)]
        self._selected_soldier_ids.clear()
        self._soldiers_scroll.scroll_y = 0
        dests = self._get_destination_candidates(ctrl, self._selected_origin_id)
        if dests and self._selected_dest_id not in dests:
            self._selected_dest_id = dests[0]

    def _cycle_destination(self, ctrl: "SimulationController", step: int) -> None:
        candidates = self._get_destination_candidates(ctrl, self._selected_origin_id)
        if not candidates:
            return
        curr_idx = (
            candidates.index(self._selected_dest_id)
            if self._selected_dest_id in candidates
            else 0
        )
        self._selected_dest_id = candidates[(curr_idx + step) % len(candidates)]

    def _select_up_to_mode_capacity(self, ctrl: "SimulationController") -> None:
        """Select available soldiers at origin up to the active transport mode's limit."""
        avail = self._get_available_soldiers_at(ctrl, self._selected_origin_id)
        mode = self.mode_bar.selected_key
        limit = 1 if mode == "WALK" else (2 if mode == "MOTO" else 4)
        self._selected_soldier_ids = [self._soldier_id(s) for s in avail[:limit]]

    @staticmethod
    def _get_entities_for_group(
        ctrl: "SimulationController",
        group_key: str,
    ) -> List[Tuple[str, str]]:
        """Return ordered (kind, id) tuples for quick cycling in the Inspector tab."""
        if group_key == "TOWER":
            towers = [("TOWER", t.get_id()) for t in ctrl.elevated_graph.get_active_towers()]
            if towers:
                return towers
            return [("ELEVATED_VERTEX", vid) for vid in sorted(ctrl.elevated_graph.vertices_by_id)]
        if group_key == "BRIDGE":
            bridges = [
                ("BRIDGE", eid)
                for eid, edge in sorted(ctrl.elevated_graph.edges_by_id.items())
                if isinstance(edge, Bridge)
            ]
            if bridges:
                return bridges
            return [("ELEVATED_EDGE", eid) for eid in sorted(ctrl.elevated_graph.edges_by_id)]
        return [("CORRIDOR", cid) for cid in sorted(ctrl.maze_graph.edges_by_id.keys())]

    def _cycle_inspected_entity(self, ctrl: "SimulationController", step: int) -> None:
        items = self._get_entities_for_group(ctrl, self._inspector_group)
        if not items:
            return
        ids = [eid for _, eid in items]
        curr_id = self._selected_entity[1] if self._selected_entity else None
        idx = (ids.index(curr_id) + step) % len(items) if curr_id in ids else 0
        self.set_selected_entity(items[idx])

    @staticmethod
    def _resolve_selected_entity(
        ctrl: "SimulationController",
        entity: Optional[Tuple[str, str]],
    ) -> Tuple[str, Optional[Any]]:
        """Resolve an arbitrary (kind, entity_id) selection tuple to its domain object."""
        if entity is None:
            return ("NONE", None)
        kind, eid = entity

        if kind in ("TOWER", "ELEVATED_VERTEX", "VERTEX", "BASE"):
            v = ctrl.elevated_graph.get_vertex(eid)
            if v is not None:
                return ("TOWER" if isinstance(v, Tower) else "ELEVATED_VERTEX", v)
        if kind in ("BRIDGE", "ELEVATED_EDGE", "EDGE"):
            edge = ctrl.elevated_graph.edges_by_id.get(eid)
            if edge is not None:
                return ("BRIDGE" if isinstance(edge, Bridge) else "ELEVATED_EDGE", edge)
        if kind in ("CORRIDOR", "MAZE_EDGE"):
            corr = ctrl.maze_graph.edges_by_id.get(eid)
            if corr is not None:
                return ("CORRIDOR", corr)
        if kind == "MAZE_VERTEX":
            mv = ctrl.maze_graph.get_vertex(eid)
            if mv is not None:
                return ("MAZE_VERTEX", mv)

        # Fallback O(1) lookup by ID if caller passed a generic kind tag.
        if eid in ctrl.elevated_graph.vertices_by_id:
            v = ctrl.elevated_graph.vertices_by_id[eid]
            return ("TOWER" if isinstance(v, Tower) else "ELEVATED_VERTEX", v)
        if eid in ctrl.elevated_graph.edges_by_id:
            edge = ctrl.elevated_graph.edges_by_id[eid]
            return ("BRIDGE" if isinstance(edge, Bridge) else "ELEVATED_EDGE", edge)
        if eid in ctrl.maze_graph.edges_by_id:
            return ("CORRIDOR", ctrl.maze_graph.edges_by_id[eid])
        if eid in ctrl.maze_graph.vertices_by_id:
            return ("MAZE_VERTEX", ctrl.maze_graph.vertices_by_id[eid])
        return (kind, None)

    # -------------------------------------------------------------------------
    # Shared UI Sub-Renderers & Vector Icons
    # -------------------------------------------------------------------------

    @staticmethod
    def _compute_tab_rect(panel_rect: pygame.Rect) -> pygame.Rect:
        return pygame.Rect(panel_rect.x + 12, panel_rect.y + 10, panel_rect.width - 24, 34)

    @staticmethod
    def _compute_body_rect(panel_rect: pygame.Rect) -> pygame.Rect:
        top = panel_rect.y + 52
        return pygame.Rect(
            panel_rect.x + 14,
            top,
            panel_rect.width - 28,
            max(100, panel_rect.bottom - top - 12),
        )

    @staticmethod
    def _draw_stepper_selector(
        surface: pygame.Surface,
        theme: Theme,
        rect: pygame.Rect,
        field_label: str,
        value_label: str,
    ) -> Tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
        """Render a Banani selector field with left/right stepper buttons."""
        draw_panel(surface, rect, bg_color=Palette.SURFACE, border_color=Palette.BORDER, radius=7)
        lbl = theme.fonts.small.render(field_label, True, Palette.MUTED_TEXT)
        surface.blit(lbl, (rect.x + 10, rect.centery - lbl.get_height() // 2))

        prev_rect = pygame.Rect(rect.right - 52, rect.centery - 11, 20, 22)
        next_rect = pygame.Rect(rect.right - 28, rect.centery - 11, 20, 22)
        for btn_r, sym in ((prev_rect, "‹"), (next_rect, "›")):
            draw_panel(surface, btn_r, bg_color=Palette.SURFACE_ALT, border_color=Palette.BORDER_STRONG, radius=4)
            s = theme.fonts.get(13, mono=True, bold=True).render(sym, True, Palette.FOREGROUND)
            surface.blit(s, s.get_rect(center=btn_r.center))

        val_surf = theme.fonts.get(12, bold=True).render(value_label, True, Palette.FOREGROUND)
        val_x = max(rect.x + lbl.get_width() + 18, prev_rect.x - val_surf.get_width() - 8)
        surface.blit(val_surf, (val_x, rect.centery - val_surf.get_height() // 2))

        clickable_label = pygame.Rect(rect.x, rect.y, prev_rect.x - rect.x - 2, rect.height)
        return (clickable_label, prev_rect, next_rect)

    def _draw_feedback_banner(
        self,
        surface: pygame.Surface,
        theme: Theme,
        rect: pygame.Rect,
    ) -> None:
        """Render the transient validation error or confirmation strip."""
        if not self._feedback_message:
            return
        bg = Palette.DANGER_SOFT if self._feedback_is_error else Palette.EMERALD_SOFT
        border = Palette.DANGER if self._feedback_is_error else Palette.EMERALD
        fg = Palette.DANGER if self._feedback_is_error else Palette.EMERALD
        draw_panel(surface, rect, bg_color=bg, border_color=border, radius=6)
        txt = theme.fonts.get(11, mono=True).render(self._feedback_message, True, fg)
        clip_prev = surface.get_clip()
        surface.set_clip(rect.inflate(-8, -2))
        try:
            surface.blit(txt, (rect.x + 8, rect.centery - txt.get_height() // 2))
        finally:
            surface.set_clip(clip_prev)

    @staticmethod
    def _draw_no_scenario_placeholder(
        surface: pygame.Surface,
        theme: Theme,
        body_rect: pygame.Rect,
    ) -> None:
        msg = "Carga un escenario JSON para habilitar reclutamiento, transporte e inspección."
        draw_wrapped_text(
            surface,
            msg,
            pygame.Rect(body_rect.x + 12, body_rect.centery - 24, body_rect.width - 24, 60),
            theme.fonts.body,
            color=Palette.MUTED_TEXT,
        )

    @staticmethod
    def _draw_soldier_icon(
        surface: pygame.Surface,
        center: Tuple[int, int],
        specialty: str,
        color: ColorRGB,
    ) -> None:
        cx, cy = center
        if specialty == "INFANTRY":
            pygame.draw.circle(surface, color, (cx, cy - 3), 3, 2)
            pygame.draw.arc(surface, color, pygame.Rect(cx - 6, cy + 1, 12, 9), 0, math.pi, 2)
        elif specialty == "SNIPER":
            pygame.draw.circle(surface, color, (cx, cy), 6, 2)
            pygame.draw.line(surface, color, (cx - 8, cy), (cx - 4, cy), 2)
            pygame.draw.line(surface, color, (cx + 4, cy), (cx + 8, cy), 2)
            pygame.draw.line(surface, color, (cx, cy - 8), (cx, cy - 4), 2)
            pygame.draw.line(surface, color, (cx, cy + 4), (cx, cy + 8), 2)
        else:  # ARTILLERY
            pygame.draw.circle(surface, color, (cx - 1, cy + 2), 5, 2)
            pygame.draw.line(surface, color, (cx + 2, cy - 2), (cx + 6, cy - 6), 2)

    @staticmethod
    def _draw_siren_icon(
        surface: pygame.Surface,
        center: Tuple[int, int],
        color: ColorRGB,
    ) -> None:
        cx, cy = center
        pygame.draw.rect(surface, color, pygame.Rect(cx - 5, cy - 2, 10, 6), width=2, border_radius=2)
        pygame.draw.line(surface, color, (cx - 7, cy + 5), (cx + 7, cy + 5), 2)
        pygame.draw.line(surface, color, (cx, cy - 7), (cx, cy - 4), 2)

    @staticmethod
    def _draw_unit_glyph(
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        alive: bool,
        color: ColorRGB,
    ) -> None:
        cx, cy = center
        if alive:
            pygame.draw.rect(surface, color, pygame.Rect(cx - 6, cy - 4, 12, 6), width=2, border_radius=2)
            pygame.draw.circle(surface, color, (cx - 3, cy + 4), 2, 1)
            pygame.draw.circle(surface, color, (cx + 3, cy + 4), 2, 1)
        else:
            pygame.draw.line(surface, color, (cx - 4, cy - 4), (cx + 4, cy + 4), 2)
            pygame.draw.line(surface, color, (cx + 4, cy - 4), (cx - 4, cy + 4), 2)


if __name__ == "__main__":
    import sys
    from Presentation.app import SimulationApp
    from Presentation.file_dialog import ScenarioFileDialog
    from Presentation.widgets import draw_tactical_grid

    dialog = ScenarioFileDialog()
    load_res = (
        dialog.load_path(sys.argv[1])
        if len(sys.argv) > 1
        else dialog.open_dialog_result()
    )
    if not load_res.ok or load_res.controller is None:
        print(load_res.error_message or "[PREVIEW] Escenario no seleccionado.")
        raise SystemExit(0)

    preview_app = SimulationApp()
    preview_app.load_controller(
        load_res.controller,
        load_res.file_name,
        auto_initialize_plan=True,
    )
    preview_app.set_paused(False)

    pygame.init()
    win_size = preview_app.window_size
    display = pygame.display.set_mode(win_size, pygame.RESIZABLE)
    pygame.display.set_caption("Preview CommandPanel — Reclutar | Transporte | Inspector")
    clock = pygame.time.Clock()
    panel = CommandPanel(
        pygame.Rect(
            win_size[0] - preview_app.theme.layout.RIGHT_PANEL_WIDTH - 16,
            80,
            preview_app.theme.layout.RIGHT_PANEL_WIDTH,
            win_size[1] - 80 - 191,
        ),
        preview_app,
    )

    running = True
    try:
        while running:
            frame_dt = clock.tick(60) / 1000.0
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type == pygame.VIDEORESIZE:
                    win_size = (
                        max(preview_app.theme.layout.MIN_WIDTH, ev.w),
                        max(preview_app.theme.layout.MIN_HEIGHT, ev.h),
                    )
                    display = pygame.display.set_mode(win_size, pygame.RESIZABLE)
                    panel.set_rect(
                        pygame.Rect(
                            win_size[0] - preview_app.theme.layout.RIGHT_PANEL_WIDTH - 16,
                            80,
                            preview_app.theme.layout.RIGHT_PANEL_WIDTH,
                            win_size[1] - 80 - 191,
                        )
                    )
                else:
                    panel.handle_event(ev)

            preview_app.advance_simulation(frame_dt)
            panel.update(frame_dt)
            draw_tactical_grid(display, pygame.Rect(0, 0, *win_size))
            panel.draw(display, preview_app.theme)
            pygame.display.flip()
    finally:
        pygame.quit()
