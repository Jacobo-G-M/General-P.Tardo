"""Bottom explanatory event log panel with category filter chips (Banani Vista 3 & 4)."""

from __future__ import annotations

import ast
from dataclasses import dataclass
import re
from typing import TYPE_CHECKING, Dict, List, Optional, Sequence, Tuple

import pygame

from Presentation.theme import ColorRGB, Palette, Theme
from Presentation.widgets import (
    ScrollableContainer,
    draw_badge,
    draw_panel,
    draw_wrapped_text,
)

if TYPE_CHECKING:
    from Business.Rules.simulation_controller import SimulationController


@dataclass(frozen=True)
class LogEntryView:
    """Immutable presentation record for one formatted entry from controller.action_log."""

    raw_index: int
    timestamp_label: str
    filter_category: str
    badge_label: str
    badge_fg: ColorRGB
    badge_bg: ColorRGB
    badge_border: ColorRGB
    message_es: str


class ExplanatoryLogPanel:
    """Bottom 175px explanatory log panel displaying structural and algorithmic events.

    Implements Banani's ``OpsLogPanel`` (Section 13 mandatory requirement) using
    ``ScrollableContainer`` and ``draw_wrapped_text`` to present ``controller.action_log``
    entries with semantic category badges, Spanish explanations of WHAT happened and
    WHY routes or structures changed, interactive filter chips, and automatic bottom
    scrolling when new events arrive.
    """

    FILTER_ITEMS: Tuple[Tuple[str, str], ...] = (
        ("all", "Todo"),
        ("planning", "Planificación"),
        ("bridges_routes", "Puentes y Rutas"),
        ("convoy", "Convoy"),
        ("combat", "Combate"),
    )

    _TIMESTAMP_RE: re.Pattern[str] = re.compile(r"^(\[t=[0-9]+(?:\.[0-9]+)?s\])\s*(.*)$")

    _MST_RE: re.Pattern[str] = re.compile(
        r"^Built reference MST T_E from base '([^']+)' \(walk weight=([0-9.]+)s\)\. "
        r"Selected (\d+)/(\d+) tower\(s\): (\[.*?\]) \(corridor coverage=([0-9.]+)%\)\.$"
    )
    _TOWER_SEL_RE: re.Pattern[str] = re.compile(
        r"^Tower #(\d+) '([^']+)' chosen with score S=([0-9.]+) "
        r"\(new coverage C=([0-9.]+), tree distance D_T=([0-9.]+)s, watched=(\[.*?\])\)\.$"
    )
    _PURCHASE_RE: re.Pattern[str] = re.compile(
        r"^Purchased ([A-Z_]+) '([^']+)' for (\d+) credits at base '([^']+)'\.$"
    )
    _GROUND_START_RE: re.Pattern[str] = re.compile(
        r"^Started ground transport '([^']+)' \(([A-Z]+)\) for (\[.*?\]) "
        r"from '([^']+)' to '([^']+)' via (\[.*?\]) \(ETA=([0-9.]+)s\)\.$"
    )
    _GROUND_DELIVER_RE: re.Pattern[str] = re.compile(
        r"^Ground transport '([^']+)' \(([A-Z]+)\) delivered (\[.*?\]) "
        r"to (tower|position) '([^']+)'\.$"
    )
    _GROUND_RECALC_COLLAPSE_RE: re.Pattern[str] = re.compile(
        r"^Ground transport '([^']+)' recalculated route due to bridge collapse: "
        r"(\[.*?\]) -> (\[.*?\])\.$"
    )
    _GROUND_RECALC_BLOCKED_RE: re.Pattern[str] = re.compile(
        r"^Ground transport '([^']+)' \(([A-Z]+)\) recalculated route at '([^']+)' "
        r"due to blocked edge \(([^)]+)\): (\[.*?\]) -> (\[.*?\])\.$"
    )
    _GROUND_HALT_SHORT_RE: re.Pattern[str] = re.compile(
        r"^Ground transport '([^']+)' halted at '([^']+)': "
        r"no traversable route to '([^']+)'\.$"
    )
    _GROUND_HALT_STEP_RE: re.Pattern[str] = re.compile(
        r"^Ground transport '([^']+)' \(([A-Z]+)\) halted at vertex '([^']+)': "
        r"edge \(([^)]+)\) is unavailable and no alternative route to '([^']+)' exists\.$"
    )
    _GROUND_RESUME_RE: re.Pattern[str] = re.compile(
        r"^Ground transport '([^']+)' resumed from '([^']+)' via restored route (\[.*?\])\.$"
    )
    _BRIDGE_WEAR_RE: re.Pattern[str] = re.compile(
        r"^Bridge '([^']+)' wore down to (\d+)/(\d+) after motorcycle '([^']+)' crossed\.$"
    )
    _BRIDGE_COLLAPSE_RE: re.Pattern[str] = re.compile(
        r"^Bridge '([^']+)' collapsed \(resistance 0/(\d+)\) after motorcycle '([^']+)' "
        r"finished crossing\. Reconstruction started \(([0-9.]+)s\)\.$"
    )
    _BRIDGE_REBUILT_RE: re.Pattern[str] = re.compile(
        r"^Bridge '([^']+)' completed reconstruction \(resistance restored to "
        r"([^)]+)\) and is enabled again\.$"
    )
    _BRIDGE_EVENT_RE: re.Pattern[str] = re.compile(
        r"^(BRIDGE_COLLAPSED|BRIDGE_REBUILT) on '([^']+)'\.$"
    )
    _CONNECTIVITY_RE: re.Pattern[str] = re.compile(
        r"^Connectivity update processed: resumed=(\d+), recalculated=(\d+)\.$"
    )
    _HELI_AUTH_RE: re.Pattern[str] = re.compile(
        r"^Authorized helicopter flight '([^']+)' for (\[.*?\]) from '([^']+)' "
        r"to '([^']+)' \(duration=([0-9.]+)s, cost=(\d+), uses_left=(\d+)\)\.$"
    )
    _HELI_DROP_RE: re.Pattern[str] = re.compile(
        r"^Helicopter '([^']+)' disembarked (\[.*?\]) at (tower|position) '([^']+)'\.$"
    )
    _HELI_REROUTE_RE: re.Pattern[str] = re.compile(
        r"^Helicopter '([^']+)' rerouting (\d+) surplus soldier\(s\) (\[.*?\]) "
        r"to nearest available tower '([^']+)' \(distance=([0-9.]+), reserved=(\d+)\)\.$"
    )
    _HELI_NO_CAP_RE: re.Pattern[str] = re.compile(
        r"^Helicopter '([^']+)' found no active towers with free capacity "
        r"for surplus (\[.*?\]); returning to base '([^']+)'\.$"
    )
    _HELI_RETURNED_RE: re.Pattern[str] = re.compile(
        r"^Helicopter '([^']+)' returned surplus soldiers (\[.*?\]) to base '([^']+)'\.$"
    )
    _CONVOY_INIT_RE: re.Pattern[str] = re.compile(
        r"^Convoy selected initial maze route (\[.*?\]) \(dynamic weight w=([0-9.]+)\)\.$"
    )
    _CONVOY_RECALC_RE: re.Pattern[str] = re.compile(
        r"^Convoy recalculated route at intersection '([^']+)' due to corridor "
        r"danger/anti-backtracking: new route (\[.*?\]) \(dynamic weight w=([0-9.]+)\)\.$"
    )
    _COMBAT_KILL_RE: re.Pattern[str] = re.compile(
        r"^Tower '([^']+)' eliminated enemy unit\(s\) and earned (\d+) credits\.$"
    )
    _SIM_END_RE: re.Pattern[str] = re.compile(r"^Simulation ended: ([A-Z_]+)\.$")

    SPECIALTY_LABELS_ES: Dict[str, str] = {
        "INFANTRY": "Infantería",
        "SNIPER": "Francotirador",
        "ARTILLERY": "Artillero",
    }
    MODE_LABELS_ES: Dict[str, str] = {
        "WALK": "a pie",
        "MOTO": "moto",
    }
    OUTCOME_LABELS_ES: Dict[str, str] = {
        "VICTORY_ELIMINATION": "VICTORIA POR ELIMINACIÓN (convoy neutralizado)",
        "VICTORY_RESISTANCE": "VICTORIA POR RESISTENCIA (300.0s cumplidos)",
        "DEFEAT": "DERROTA (el convoy alcanzó la salida)",
    }

    def __init__(self, rect: pygame.Rect, initial_filter: str = "all") -> None:
        """Initialize the explanatory log panel inside the given rectangle.

        Args:
            rect: Bounding rectangle on the main window surface (typically 175px tall).
            initial_filter: Initial active filter key ('all', 'planning',
                'bridges_routes', 'convoy', or 'combat').
        """
        valid_keys = {key for key, _ in self.FILTER_ITEMS}
        if initial_filter not in valid_keys:
            raise ValueError(
                f"Invalid initial_filter '{initial_filter}'. Expected one of {sorted(valid_keys)}."
            )

        self.rect: pygame.Rect = pygame.Rect(rect)
        self.selected_filter: str = initial_filter
        self.scroll_container: ScrollableContainer = ScrollableContainer(
            self._compute_viewport_rect(self.rect),
            scroll_step=30,
        )

        self._chip_rects: List[Tuple[str, str, pygame.Rect]] = []
        self._hovered_chip_key: Optional[str] = None
        self._jump_bottom_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._jump_bottom_hovered: bool = False

        self._bound_controller_id: Optional[int] = None
        self._parsed_entries: List[LogEntryView] = []
        self._filtered_cache: List[LogEntryView] = []
        self._filter_dirty: bool = True

        self._user_scrolled_up: bool = False
        self._pending_scroll_to_bottom: bool = True

    # -------------------------------------------------------------------------
    # Public Geometry & Filter API
    # -------------------------------------------------------------------------

    @property
    def entries(self) -> List[LogEntryView]:
        """Return a shallow copy of all parsed explanatory log entries."""
        return list(self._parsed_entries)

    @property
    def visible_entries(self) -> List[LogEntryView]:
        """Return the list of log entries matching the currently active filter."""
        self._ensure_filtered_cache()
        return list(self._filtered_cache)

    def set_rect(self, rect: pygame.Rect) -> None:
        """Resize the panel container and recalculate its scrollable viewport."""
        was_at_bottom = self._is_at_bottom()
        self.rect = pygame.Rect(rect)
        self.scroll_container.set_rect(self._compute_viewport_rect(self.rect))
        if was_at_bottom or not self._user_scrolled_up:
            self._pending_scroll_to_bottom = True

    def set_filter(self, filter_key: str) -> None:
        """Activate a category filter chip and snap the viewport to its latest events."""
        valid_keys = {key for key, _ in self.FILTER_ITEMS}
        if filter_key not in valid_keys:
            raise ValueError(
                f"Unknown filter_key '{filter_key}'. Expected one of {sorted(valid_keys)}."
            )
        if filter_key != self.selected_filter:
            self.selected_filter = filter_key
            self._filter_dirty = True
            self._user_scrolled_up = False
            self._pending_scroll_to_bottom = True

    def sync_from_controller(self, controller: Optional["SimulationController"]) -> None:
        """Incrementally synchronize and parse new entries from controller.action_log.

        Processes only newly appended strings in O(delta) time per frame and schedules
        an automatic scroll to the bottom whenever new entries arrive (unless the user
        manually scrolled upward to inspect historical events).
        """
        if controller is None:
            if self._bound_controller_id is not None or self._parsed_entries:
                self._bound_controller_id = None
                self._parsed_entries.clear()
                self._filtered_cache.clear()
                self._filter_dirty = True
                self.scroll_container.set_content_height(0)
            return

        ctrl_id = id(controller)
        raw_log: Sequence[str] = controller.action_log

        # Detect controller replacement or log reset (e.g., new JSON scenario loaded).
        if ctrl_id != self._bound_controller_id or len(raw_log) < len(self._parsed_entries):
            self._bound_controller_id = ctrl_id
            self._parsed_entries.clear()
            self._filter_dirty = True
            self._user_scrolled_up = False
            self._pending_scroll_to_bottom = True

        prev_count = len(self._parsed_entries)
        new_count = len(raw_log)
        if new_count > prev_count:
            for idx in range(prev_count, new_count):
                self._parsed_entries.append(self._parse_raw_entry(idx, raw_log[idx]))
            self._filter_dirty = True
            if not self._user_scrolled_up:
                self._pending_scroll_to_bottom = True

    # -------------------------------------------------------------------------
    # Event Handling & Lifecycle
    # -------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Process filter chip clicks, jump-to-bottom button, and mouse wheel scrolling."""
        if event.type == pygame.MOUSEMOTION:
            self._hovered_chip_key = None
            for key, _, chip_rect in self._chip_rects:
                if chip_rect.collidepoint(event.pos):
                    self._hovered_chip_key = key
                    break
            self._jump_bottom_hovered = (
                self._user_scrolled_up and self._jump_bottom_rect.collidepoint(event.pos)
            )
            return False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if not self.rect.collidepoint(event.pos):
                return False

            if self._user_scrolled_up and self._jump_bottom_rect.collidepoint(event.pos):
                self._user_scrolled_up = False
                self._pending_scroll_to_bottom = True
                self.scroll_container.scroll_to_bottom()
                return True

            for key, _, chip_rect in self._chip_rects:
                if chip_rect.collidepoint(event.pos):
                    self.set_filter(key)
                    return True

        # Handle vertical wheel scrolling inside the log panel.
        if event.type == pygame.MOUSEWHEEL:
            mouse_pos = pygame.mouse.get_pos()
            if self.rect.collidepoint(mouse_pos):
                self.scroll_container.scroll_y -= event.y * self.scroll_container.scroll_step
                self.scroll_container._clamp()
                self._user_scrolled_up = not self._is_at_bottom()
                return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button in (4, 5):
            if self.rect.collidepoint(event.pos):
                delta = (
                    -self.scroll_container.scroll_step
                    if event.button == 4
                    else self.scroll_container.scroll_step
                )
                self.scroll_container.scroll_y += delta
                self.scroll_container._clamp()
                self._user_scrolled_up = not self._is_at_bottom()
                return True

        return False

    def update(
        self,
        dt: float,
        controller: Optional["SimulationController"] = None,
    ) -> None:
        """Synchronize log entries if a controller is supplied during frame update."""
        del dt
        if controller is not None:
            self.sync_from_controller(controller)

    # -------------------------------------------------------------------------
    # Rendering
    # -------------------------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        theme: Theme,
        controller: Optional["SimulationController"] = None,
    ) -> None:
        """Render the Banani OpsLogPanel header, filter chips, and scrollable rows."""
        if controller is not None:
            self.sync_from_controller(controller)

        self._ensure_filtered_cache()

        # 1. Outer panel shell (175px tall, rounded-xl).
        draw_panel(
            surface,
            self.rect,
            bg_color=Palette.SURFACE,
            border_color=Palette.BORDER,
            radius=theme.layout.RADIUS_LG,
        )

        # 2. Header row: title + counter on the left, 5 filter chips on the right.
        pad_x = 16
        header_y = self.rect.y + 11
        title_font = theme.fonts.get(13, bold=True)
        title_surf = title_font.render(
            "Bitácora Explicativa de Operaciones y Estructuras",
            True,
            Palette.FOREGROUND,
        )
        surface.blit(title_surf, (self.rect.x + pad_x, header_y + 2))

        count_text = f"{len(self._filtered_cache)}/{len(self._parsed_entries)}"
        draw_badge(
            surface,
            count_text,
            (self.rect.x + pad_x + title_surf.get_width() + 8, header_y + 1),
            theme.fonts.mono_sm,
            text_color=Palette.MUTED_TEXT,
            bg_color=Palette.INPUT_BG,
            border_color=Palette.BORDER,
            pad_x=6,
            pad_y=2,
            radius=8,
        )

        self._draw_filter_chips(surface, theme, header_y)

        # 3. Scrollable entries viewport.
        viewport = self._compute_viewport_rect(self.rect)
        self.scroll_container.set_rect(viewport)

        if not self._filtered_cache:
            self.scroll_container.set_content_height(0)
            empty_msg = (
                "Carga un escenario JSON para visualizar la bitácora algorítmica."
                if self._bound_controller_id is None
                else "Sin eventos registrados en esta categoría todavía."
            )
            empty_surf = theme.fonts.small.render(empty_msg, True, Palette.SUBTLE_TEXT)
            surface.blit(empty_surf, empty_surf.get_rect(center=viewport.center))
            return

        # Measure dynamic row heights so multi-line explanations never clip or overlap.
        badge_font = theme.fonts.get(10, mono=True, bold=True)
        msg_font = theme.fonts.small
        row_gap = 6
        row_pad_x = 10
        row_pad_y = 6
        line_spacing = 3

        usable_row_w = max(180, viewport.width - 10)
        row_layouts: List[Tuple[LogEntryView, int, int, int]] = []
        total_height = 0

        for idx, entry in enumerate(self._filtered_cache):
            badge_w = badge_font.size(entry.badge_label)[0] + 14
            text_offset_x = row_pad_x + badge_w + 10
            text_max_w = max(100, usable_row_w - text_offset_x - row_pad_x)

            line_count = self._count_wrapped_lines(entry.message_es, text_max_w, msg_font)
            text_h = line_count * msg_font.get_height() + max(0, line_count - 1) * line_spacing
            row_h = max(28, text_h + row_pad_y * 2)

            row_layouts.append((entry, total_height, row_h, text_offset_x))
            total_height += row_h
            if idx < len(self._filtered_cache) - 1:
                total_height += row_gap

        self.scroll_container.set_content_height(total_height)
        if self._pending_scroll_to_bottom:
            self.scroll_container.scroll_to_bottom()
            self._pending_scroll_to_bottom = False

        # Render only visible rows inside the clipped scroll viewport.
        prev_clip = surface.get_clip()
        surface.set_clip(viewport)
        try:
            scroll_y = self.scroll_container.scroll_y
            for entry, rel_y, row_h, text_offset_x in row_layouts:
                draw_y = viewport.y + rel_y - scroll_y
                if draw_y + row_h < viewport.top or draw_y > viewport.bottom:
                    continue

                row_rect = pygame.Rect(viewport.x, draw_y, usable_row_w, row_h)
                draw_panel(
                    surface,
                    row_rect,
                    bg_color=Palette.INPUT_BG,
                    border_color=Palette.BORDER,
                    radius=6,
                )

                # Semantic category pill badge (without technical [t=...] prefix).
                draw_badge(
                    surface,
                    entry.badge_label,
                    (row_rect.x + row_pad_x, row_rect.y + row_pad_y),
                    badge_font,
                    text_color=entry.badge_fg,
                    bg_color=entry.badge_bg,
                    border_color=entry.badge_border,
                    pad_x=6,
                    pad_y=2,
                    radius=4,
                )

                # Explanatory Spanish text (wrapped across 1+ lines as needed).
                text_rect = pygame.Rect(
                    row_rect.x + text_offset_x,
                    row_rect.y + row_pad_y,
                    max(80, row_rect.width - text_offset_x - row_pad_x),
                    row_h - row_pad_y * 2 + 4,
                )
                draw_wrapped_text(
                    surface,
                    entry.message_es,
                    text_rect,
                    msg_font,
                    color=Palette.FOREGROUND,
                    line_spacing=line_spacing,
                )
        finally:
            surface.set_clip(prev_clip)

        self.scroll_container.draw_scrollbar(surface)

        # Optional floating indicator when the user manually scrolled up to read history.
        if self._user_scrolled_up and not self._is_at_bottom():
            pill_font = theme.fonts.get(10, mono=True, bold=True)
            pill_lbl = "↓ Ir a recientes"
            pw = pill_font.size(pill_lbl)[0] + 16
            ph = 22
            self._jump_bottom_rect = pygame.Rect(
                viewport.right - pw - 12,
                viewport.bottom - ph - 4,
                pw,
                ph,
            )
            bg = Palette.PRIMARY_HOVER if self._jump_bottom_hovered else Palette.PRIMARY
            draw_panel(
                surface,
                self._jump_bottom_rect,
                bg_color=bg,
                border_color=Palette.PRIMARY,
                radius=11,
            )
            txt = pill_font.render(pill_lbl, True, Palette.PRIMARY_FG)
            surface.blit(txt, txt.get_rect(center=self._jump_bottom_rect.center))
        else:
            self._jump_bottom_rect = pygame.Rect(0, 0, 0, 0)

    # -------------------------------------------------------------------------
    # Internal Layout & Formatting Helpers (Zero Domain Logic)
    # -------------------------------------------------------------------------

    @staticmethod
    def _compute_viewport_rect(panel_rect: pygame.Rect) -> pygame.Rect:
        """Calculate the inner scrollable log area below the header strip."""
        top_offset = 42
        pad_x = 16
        pad_bottom = 10
        return pygame.Rect(
            panel_rect.x + pad_x,
            panel_rect.y + top_offset,
            max(120, panel_rect.width - pad_x * 2),
            max(40, panel_rect.height - top_offset - pad_bottom),
        )

    def _is_at_bottom(self) -> bool:
        """Return True if the scroll container is currently at or near the bottom."""
        max_scroll = max(0, self.scroll_container.content_height - self.scroll_container.rect.height)
        return self.scroll_container.scroll_y >= max_scroll - 4

    def _ensure_filtered_cache(self) -> None:
        """Rebuild the filtered entry list only when entries or active filter changed."""
        if not self._filter_dirty:
            return
        if self.selected_filter == "all":
            self._filtered_cache = list(self._parsed_entries)
        else:
            self._filtered_cache = [
                entry
                for entry in self._parsed_entries
                if entry.filter_category == self.selected_filter
            ]
        self._filter_dirty = False

    def _draw_filter_chips(
        self,
        surface: pygame.Surface,
        theme: Theme,
        header_y: int,
    ) -> None:
        """Render the 5 rounded filter pills aligned to the right edge of the header."""
        self._chip_rects = []
        chip_gap = 6
        chip_pad_x = 10
        chip_h = 23

        # Measure right-to-left or precompute total width so chips align cleanly at right-16.
        measured: List[Tuple[str, str, pygame.Surface, int]] = []
        for key, label in self.FILTER_ITEMS:
            is_selected = key == self.selected_filter
            font = theme.fonts.get(11, mono=True, bold=is_selected)
            fg = (
                Palette.BACKGROUND
                if is_selected
                else (
                    Palette.FOREGROUND
                    if key == self._hovered_chip_key
                    else Palette.MUTED_TEXT
                )
            )
            surf = font.render(label, True, fg)
            measured.append((key, label, surf, surf.get_width() + chip_pad_x * 2))

        total_w = sum(item[3] for item in measured) + chip_gap * (len(measured) - 1)
        cursor_x = self.rect.right - 16 - total_w

        for key, label, surf, width in measured:
            chip_rect = pygame.Rect(cursor_x, header_y, width, chip_h)
            is_selected = key == self.selected_filter
            is_hovered = key == self._hovered_chip_key

            if is_selected:
                bg = Palette.FOREGROUND
                border = Palette.FOREGROUND
            elif is_hovered:
                bg = Palette.SURFACE_ALT
                border = Palette.BORDER_STRONG
            else:
                bg = Palette.SURFACE
                border = Palette.BORDER

            draw_panel(surface, chip_rect, bg_color=bg, border_color=border, radius=12)
            surface.blit(surf, surf.get_rect(center=chip_rect.center))
            self._chip_rects.append((key, label, chip_rect))
            cursor_x += width + chip_gap

    @staticmethod
    def _count_wrapped_lines(
        text: str,
        max_width: int,
        font: pygame.font.Font,
    ) -> int:
        """Count wrapped lines using the exact word-wrapping rule of draw_wrapped_text."""
        if not text:
            return 1
        words = text.split(" ")
        lines = 0
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip() if current else word
            if font.size(candidate)[0] <= max_width or not current:
                current = candidate
            else:
                lines += 1
                current = word
        if current:
            lines += 1
        return max(1, lines)

    @staticmethod
    def _format_list_literal(raw_list_str: str, arrow_join: bool = False) -> str:
        """Convert a Python list literal string like \"['A', 'B']\" into a clean label."""
        try:
            parsed = ast.literal_eval(raw_list_str)
            if isinstance(parsed, list):
                items = [str(item) for item in parsed]
                if not items:
                    return "ninguno"
                return " → ".join(items) if arrow_join else ", ".join(items)
        except (ValueError, SyntaxError):
            pass
        return raw_list_str

    @classmethod
    def _parse_raw_entry(cls, index: int, raw_line: str) -> LogEntryView:
        """Classify and translate a controller.action_log string into Spanish UI copy."""
        stripped = raw_line.strip()
        ts_match = cls._TIMESTAMP_RE.match(stripped)
        if ts_match is not None:
            timestamp_label = ts_match.group(1)
            body = ts_match.group(2).strip()
        else:
            timestamp_label = "[t=0.00s]"
            body = stripped

        category, badge, fg, bg, border, msg_es = cls._classify_and_translate(body)
        return LogEntryView(
            raw_index=index,
            timestamp_label=timestamp_label,
            filter_category=category,
            badge_label=badge,
            badge_fg=fg,
            badge_bg=bg,
            badge_border=border,
            message_es=msg_es,
        )

    @classmethod
    def _classify_and_translate(
        cls,
        body: str,
    ) -> Tuple[str, str, ColorRGB, ColorRGB, ColorRGB, str]:
        """Map an English backend log message to (filter_key, badge, colors..., spanish_msg)."""
        # 1. Defense planning & tower activation.
        match = cls._MST_RE.match(body)
        if match is not None:
            base_id, _mst_w, sel_n, k_max, towers_raw, cov_pct = match.groups()
            towers_fmt = cls._format_list_literal(towers_raw)
            return (
                "planning",
                "PLANIFICACIÓN",
                Palette.EMERALD,
                Palette.EMERALD_SOFT,
                Palette.EMERALD,
                f"Plan defensivo inicial desde '{base_id}': {sel_n}/{k_max} torres "
                f"activadas ({towers_fmt}) con {cov_pct}% de cobertura.",
            )

        match = cls._TOWER_SEL_RE.match(body)
        if match is not None:
            iteration, tower_id, _score, _cov_len, _tree_dist, watched_raw = match.groups()
            watched_fmt = cls._format_list_literal(watched_raw)
            return (
                "planning",
                "TORRE ACTIVA",
                Palette.EMERALD,
                Palette.EMERALD_SOFT,
                Palette.EMERALD,
                f"Torre #{iteration} '{tower_id}' habilitada para cubrir los corredores: {watched_fmt}.",
            )

        # 2. Bridges & connectivity events.
        match = cls._BRIDGE_COLLAPSE_RE.match(body)
        if match is not None:
            bridge_id, max_res, op_id, rebuild_s = match.groups()
            return (
                "bridges_routes",
                "PUENTE",
                Palette.CYAN,
                Palette.CYAN_SOFT,
                Palette.CYAN,
                f"Puente '{bridge_id}' colapsó (0/{max_res}) tras cruce de '{op_id}'. "
                f"Inicia reconstrucción ({rebuild_s}s).",
            )

        match = cls._BRIDGE_WEAR_RE.match(body)
        if match is not None:
            bridge_id, curr_res, max_res, op_id = match.groups()
            return (
                "bridges_routes",
                "PUENTE",
                Palette.CYAN,
                Palette.CYAN_SOFT,
                Palette.CYAN,
                f"Puente '{bridge_id}' redujo su resistencia a {curr_res}/{max_res} "
                f"tras el cruce de '{op_id}'.",
            )

        match = cls._BRIDGE_REBUILT_RE.match(body)
        if match is not None:
            bridge_id, restored_res = match.groups()
            return (
                "bridges_routes",
                "PUENTE",
                Palette.CYAN,
                Palette.CYAN_SOFT,
                Palette.CYAN,
                f"Puente '{bridge_id}' completó su reconstrucción ({restored_res}) "
                f"y vuelve a estar disponible.",
            )

        match = cls._BRIDGE_EVENT_RE.match(body)
        if match is not None:
            ev_type, bridge_id = match.groups()
            action_es = "colapsó" if ev_type == "BRIDGE_COLLAPSED" else "fue reconstruido"
            return (
                "bridges_routes",
                "PUENTE",
                Palette.CYAN,
                Palette.CYAN_SOFT,
                Palette.CYAN,
                f"Puente '{bridge_id}' {action_es}; actualizando rutas terrestres.",
            )

        match = cls._CONNECTIVITY_RE.match(body)
        if match is not None:
            resumed, recalculated = match.groups()
            return (
                "bridges_routes",
                "CONECTIVIDAD",
                Palette.CYAN,
                Palette.CYAN_SOFT,
                Palette.CYAN,
                f"Rutas actualizadas: {resumed} transporte(s) reanudado(s) y "
                f"{recalculated} ruta(s) desviada(s).",
            )

        # 3. Ground & air human routes.
        match = cls._GROUND_RECALC_BLOCKED_RE.match(body)
        if match is not None:
            op_id, mode, vertex_id, _edge_desc, _old_r, _new_r = match.groups()
            mode_es = cls.MODE_LABELS_ES.get(mode, mode.lower())
            return (
                "bridges_routes",
                "RUTA HUMANA",
                Palette.PRIMARY,
                Palette.EMERALD_SOFT,
                Palette.PRIMARY,
                f"Transporte '{op_id}' ({mode_es}) tomó ruta alterna desde '{vertex_id}' por paso cerrado.",
            )

        match = cls._GROUND_RECALC_COLLAPSE_RE.match(body)
        if match is not None:
            op_id, _old_r, _new_r = match.groups()
            return (
                "bridges_routes",
                "RUTA HUMANA",
                Palette.PRIMARY,
                Palette.EMERALD_SOFT,
                Palette.PRIMARY,
                f"Transporte '{op_id}' recalculó su trayecto por caída de puente.",
            )

        match = cls._GROUND_HALT_STEP_RE.match(body)
        if match is not None:
            op_id, mode, vertex_id, _edge_desc, dst_id = match.groups()
            mode_es = cls.MODE_LABELS_ES.get(mode, mode.lower())
            return (
                "bridges_routes",
                "RUTA HUMANA",
                Palette.AMBER,
                Palette.AMBER_SOFT,
                Palette.AMBER,
                f"Transporte '{op_id}' ({mode_es}) en espera en '{vertex_id}' sin paso hacia '{dst_id}'.",
            )

        match = cls._GROUND_HALT_SHORT_RE.match(body)
        if match is not None:
            op_id, vertex_id, dst_id = match.groups()
            return (
                "bridges_routes",
                "RUTA HUMANA",
                Palette.AMBER,
                Palette.AMBER_SOFT,
                Palette.AMBER,
                f"Transporte '{op_id}' detenido en '{vertex_id}' esperando reconstrucción hacia '{dst_id}'.",
            )

        match = cls._GROUND_RESUME_RE.match(body)
        if match is not None:
            op_id, vertex_id, _route_raw = match.groups()
            return (
                "bridges_routes",
                "RUTA HUMANA",
                Palette.PRIMARY,
                Palette.EMERALD_SOFT,
                Palette.PRIMARY,
                f"Transporte '{op_id}' reanudó avance desde '{vertex_id}' tras rehabilitarse el puente.",
            )

        match = cls._GROUND_START_RE.match(body)
        if match is not None:
            op_id, mode, soldiers_raw, src_id, dst_id, _route_raw, _eta = match.groups()
            mode_es = cls.MODE_LABELS_ES.get(mode, mode.lower())
            soldiers_fmt = cls._format_list_literal(soldiers_raw)
            return (
                "bridges_routes",
                "RUTA HUMANA",
                Palette.PRIMARY,
                Palette.EMERALD_SOFT,
                Palette.PRIMARY,
                f"Despliegue terrestre '{op_id}' ({mode_es}) iniciado para [{soldiers_fmt}] "
                f"de '{src_id}' a '{dst_id}'.",
            )

        match = cls._GROUND_DELIVER_RE.match(body)
        if match is not None:
            op_id, mode, soldiers_raw, role, dst_id = match.groups()
            mode_es = cls.MODE_LABELS_ES.get(mode, mode.lower())
            soldiers_fmt = cls._format_list_literal(soldiers_raw)
            role_es = "torre" if role == "tower" else "posición"
            return (
                "bridges_routes",
                "RUTA HUMANA",
                Palette.PRIMARY,
                Palette.EMERALD_SOFT,
                Palette.PRIMARY,
                f"Transporte '{op_id}' ({mode_es}) entregó [{soldiers_fmt}] en {role_es} '{dst_id}'.",
            )

        match = cls._HELI_AUTH_RE.match(body)
        if match is not None:
            op_id, soldiers_raw, src_id, dst_id, _dur, cost, _uses_left = match.groups()
            soldiers_fmt = cls._format_list_literal(soldiers_raw)
            return (
                "bridges_routes",
                "AÉREO",
                Palette.VIOLET,
                Palette.VIOLET_SOFT,
                Palette.VIOLET,
                f"Vuelo aéreo '{op_id}' iniciado para [{soldiers_fmt}] de '{src_id}' "
                f"a '{dst_id}' (-${cost}).",
            )

        match = cls._HELI_DROP_RE.match(body)
        if match is not None:
            op_id, soldiers_raw, role, dst_id = match.groups()
            soldiers_fmt = cls._format_list_literal(soldiers_raw)
            role_es = "torre" if role == "tower" else "posición"
            return (
                "bridges_routes",
                "AÉREO",
                Palette.VIOLET,
                Palette.VIOLET_SOFT,
                Palette.VIOLET,
                f"Helicóptero '{op_id}' desembarcó [{soldiers_fmt}] en {role_es} '{dst_id}'.",
            )

        match = cls._HELI_REROUTE_RE.match(body)
        if match is not None:
            op_id, count, soldiers_raw, next_tower, _dist, _reserved = match.groups()
            soldiers_fmt = cls._format_list_literal(soldiers_raw)
            return (
                "bridges_routes",
                "AÉREO",
                Palette.VIOLET,
                Palette.VIOLET_SOFT,
                Palette.VIOLET,
                f"Helicóptero '{op_id}' redirige {count} unidad(es) [{soldiers_fmt}] "
                f"sin cupo hacia la torre '{next_tower}'.",
            )

        match = cls._HELI_NO_CAP_RE.match(body)
        if match is not None:
            op_id, soldiers_raw, base_id = match.groups()
            soldiers_fmt = cls._format_list_literal(soldiers_raw)
            return (
                "bridges_routes",
                "AÉREO",
                Palette.VIOLET,
                Palette.VIOLET_SOFT,
                Palette.VIOLET,
                f"Helicóptero '{op_id}' sin torres con cupo libre; retorna [{soldiers_fmt}] "
                f"a '{base_id}'.",
            )

        match = cls._HELI_RETURNED_RE.match(body)
        if match is not None:
            op_id, soldiers_raw, base_id = match.groups()
            soldiers_fmt = cls._format_list_literal(soldiers_raw)
            return (
                "bridges_routes",
                "AÉREO",
                Palette.VIOLET,
                Palette.VIOLET_SOFT,
                Palette.VIOLET,
                f"Helicóptero '{op_id}' retornó [{soldiers_fmt}] a '{base_id}'.",
            )

        # 4. Enemy convoy route selection & reactive recalculation.
        match = cls._CONVOY_INIT_RE.match(body)
        if match is not None:
            return (
                "convoy",
                "CONVOY",
                Palette.DANGER,
                Palette.DANGER_SOFT,
                Palette.DANGER,
                "Convoy enemigo inició avance por el laberinto hacia la salida.",
            )

        match = cls._CONVOY_RECALC_RE.match(body)
        if match is not None:
            vertex_id, _route_raw, _weight = match.groups()
            return (
                "convoy",
                "CONVOY",
                Palette.DANGER,
                Palette.DANGER_SOFT,
                Palette.DANGER,
                f"Convoy enemigo cambió de corredor en '{vertex_id}' para evadir fuego defensivo.",
            )

        # 5. Recruitment, combat eliminations, and simulation termination.
        match = cls._PURCHASE_RE.match(body)
        if match is not None:
            spec, soldier_id, cost, base_id = match.groups()
            spec_es = cls.SPECIALTY_LABELS_ES.get(spec, spec)
            return (
                "combat",
                "RECLUTAMIENTO",
                Palette.AMBER,
                Palette.AMBER_SOFT,
                Palette.AMBER,
                f"Reclutado {spec_es} '{soldier_id}' por ${cost} en base '{base_id}'.",
            )

        match = cls._COMBAT_KILL_RE.match(body)
        if match is not None:
            tower_id, reward = match.groups()
            return (
                "combat",
                "COMBATE",
                Palette.AMBER,
                Palette.AMBER_SOFT,
                Palette.AMBER,
                f"Torre '{tower_id}' neutralizó unidad(es) enemiga(s) y acreditó +${reward} al presupuesto.",
            )

        match = cls._SIM_END_RE.match(body)
        if match is not None:
            state_key = match.group(1)
            outcome_es = cls.OUTCOME_LABELS_ES.get(state_key, state_key)
            is_defeat = state_key == "DEFEAT"
            fg = Palette.DANGER if is_defeat else Palette.EMERALD
            bg = Palette.DANGER_SOFT if is_defeat else Palette.EMERALD_SOFT
            return (
                "combat",
                "RESULTADO",
                fg,
                bg,
                fg,
                f"Simulación finalizada: {outcome_es}.",
            )

        # 6. Fallback classification for custom JSON scenario events.
        lower = body.lower()
        if "mst" in lower or "score s=" in lower or "planning" in lower:
            return (
                "planning",
                "PLANIFICACIÓN",
                Palette.EMERALD,
                Palette.EMERALD_SOFT,
                Palette.EMERALD,
                body,
            )
        if "convoy" in lower or "corridor" in lower or "corredor" in lower:
            return (
                "convoy",
                "CONVOY",
                Palette.DANGER,
                Palette.DANGER_SOFT,
                Palette.DANGER,
                body,
            )
        if any(
            kw in lower
            for kw in ("bridge", "puente", "transport", "helicopter", "route", "ruta")
        ):
            return (
                "bridges_routes",
                "PUENTE",
                Palette.CYAN,
                Palette.CYAN_SOFT,
                Palette.CYAN,
                body,
            )
        return (
            "combat",
            "COMBATE",
            Palette.AMBER,
            Palette.AMBER_SOFT,
            Palette.AMBER,
            body,
        )


if __name__ == "__main__":
    import sys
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

    ctrl = load_res.controller
    ctrl.initialize_defense_plan()

    pygame.init()
    ui_theme = Theme()
    win_size = (ui_theme.layout.DEFAULT_WIDTH, ui_theme.layout.DEFAULT_HEIGHT)
    display = pygame.display.set_mode(win_size, pygame.RESIZABLE)
    pygame.display.set_caption(
        "Preview Bitácora Explicativa — [ESPACIO] Avanzar 5s | Rueda ratón: Scroll"
    )
    clock = pygame.time.Clock()
    panel = ExplanatoryLogPanel(
        pygame.Rect(
            16,
            win_size[1] - ui_theme.layout.LOG_PANEL_HEIGHT - 16,
            win_size[0] - 32,
            ui_theme.layout.LOG_PANEL_HEIGHT,
        )
    )

    running = True
    try:
        while running:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type == pygame.VIDEORESIZE:
                    win_size = (
                        max(ui_theme.layout.MIN_WIDTH, ev.w),
                        max(ui_theme.layout.MIN_HEIGHT, ev.h),
                    )
                    display = pygame.display.set_mode(win_size, pygame.RESIZABLE)
                    panel.set_rect(
                        pygame.Rect(
                            16,
                            win_size[1] - ui_theme.layout.LOG_PANEL_HEIGHT - 16,
                            win_size[0] - 32,
                            ui_theme.layout.LOG_PANEL_HEIGHT,
                        )
                    )
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_SPACE:
                    for _ in range(100):
                        if ctrl.state != "RUNNING":
                            break
                        ctrl.step(0.05)
                else:
                    panel.handle_event(ev)

            draw_tactical_grid(display, pygame.Rect(0, 0, *win_size))
            panel.draw(display, ui_theme, ctrl)
            pygame.display.flip()
            clock.tick(60)
    finally:
        pygame.quit()
