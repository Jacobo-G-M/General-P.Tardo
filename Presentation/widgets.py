"""Reusable Banani-styled Pygame UI primitives for screens and panels."""

from __future__ import annotations

from typing import Callable, List, Optional, Sequence, Tuple

import pygame

from Presentation.theme import ColorRGB, Palette, Theme


def draw_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bg_color: ColorRGB = Palette.SURFACE,
    border_color: Optional[ColorRGB] = Palette.BORDER,
    border_width: int = 1,
    radius: int = 8,
) -> pygame.Rect:
    """Draw a rounded rectangular card or panel container."""
    pygame.draw.rect(surface, bg_color, rect, border_radius=radius)
    if border_color is not None and border_width > 0:
        pygame.draw.rect(
            surface, border_color, rect, width=border_width, border_radius=radius
        )
    return rect


def draw_tactical_grid(
    surface: pygame.Surface,
    rect: pygame.Rect,
    spacing: int = 28,
    bg_color: ColorRGB = Palette.CANVAS_BG,
    line_color: ColorRGB = Palette.GRID_LINE,
) -> None:
    """Fill a region with a subtle tactical coordinate grid backdrop."""
    pygame.draw.rect(surface, bg_color, rect)
    step = max(8, int(spacing))
    for x in range(rect.left + step, rect.right, step):
        pygame.draw.line(surface, line_color, (x, rect.top), (x, rect.bottom), 1)
    for y in range(rect.top + step, rect.bottom, step):
        pygame.draw.line(surface, line_color, (rect.left, y), (rect.right, y), 1)


def draw_badge(
    surface: pygame.Surface,
    text: str,
    pos: Tuple[int, int],
    font: pygame.font.Font,
    text_color: ColorRGB = Palette.FOREGROUND,
    bg_color: ColorRGB = Palette.SURFACE_ALT,
    border_color: Optional[ColorRGB] = Palette.BORDER_STRONG,
    pad_x: int = 8,
    pad_y: int = 4,
    radius: int = 6,
) -> pygame.Rect:
    """Render a compact pill badge at (x, y) and return its bounding rectangle."""
    label_surf = font.render(text, True, text_color)
    rect = pygame.Rect(
        pos[0],
        pos[1],
        label_surf.get_width() + pad_x * 2,
        label_surf.get_height() + pad_y * 2,
    )
    draw_panel(surface, rect, bg_color=bg_color, border_color=border_color, radius=radius)
    surface.blit(label_surf, (rect.x + pad_x, rect.y + pad_y))
    return rect


def draw_progress_bar(
    surface: pygame.Surface,
    rect: pygame.Rect,
    ratio: float,
    fill_color: ColorRGB = Palette.EMERALD,
    track_color: ColorRGB = Palette.MUTED_BG,
    border_color: Optional[ColorRGB] = Palette.BORDER,
    radius: int = 4,
) -> None:
    """Render a horizontal progress or HP bar clamped to [0.0, 1.0]."""
    clamped = max(0.0, min(1.0, float(ratio)))
    pygame.draw.rect(surface, track_color, rect, border_radius=radius)
    fill_width = int(round(rect.width * clamped))
    if fill_width > 0:
        fill_rect = pygame.Rect(rect.x, rect.y, fill_width, rect.height)
        pygame.draw.rect(surface, fill_color, fill_rect, border_radius=radius)
    if border_color is not None:
        pygame.draw.rect(surface, border_color, rect, width=1, border_radius=radius)


def draw_wrapped_text(
    surface: pygame.Surface,
    text: str,
    rect: pygame.Rect,
    font: pygame.font.Font,
    color: ColorRGB = Palette.FOREGROUND,
    line_spacing: int = 4,
    max_lines: Optional[int] = None,
) -> int:
    """Render word-wrapped text inside rect and return the final baseline Y."""
    words = text.split(" ")
    lines: List[str] = []
    current = ""

    for word in words:
        candidate = f"{current} {word}".strip() if current else word
        if font.size(candidate)[0] <= rect.width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)

    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
        if lines:
            lines[-1] = lines[-1].rstrip() + "..."

    y = rect.y
    line_height = font.get_height() + line_spacing
    for line in lines:
        if y + font.get_height() > rect.bottom + 2:
            break
        rendered = font.render(line, True, color)
        surface.blit(rendered, (rect.x, y))
        y += line_height
    return y


class Button:
    """Interactive rounded Pygame button supporting Banani semantic variants."""

    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        on_click: Optional[Callable[[], None]] = None,
        variant: str = "secondary",
        enabled: bool = True,
        active: bool = False,
        mono: bool = False,
        font_size: int = 13,
        radius: int = 8,
    ) -> None:
        self.rect: pygame.Rect = pygame.Rect(rect)
        self.label: str = label
        self.on_click: Optional[Callable[[], None]] = on_click
        self.variant: str = variant
        self.enabled: bool = enabled
        self.active: bool = active
        self.mono: bool = mono
        self.font_size: int = font_size
        self.radius: int = radius
        self._hovered: bool = False

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Process mouse hover and click events; returns True when triggered."""
        if not self.enabled:
            self._hovered = False
            return False

        if event.type == pygame.MOUSEMOTION:
            self._hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                if self.on_click is not None:
                    self.on_click()
                return True
        return False

    def _resolve_style(self) -> Tuple[ColorRGB, ColorRGB, ColorRGB]:
        """Return (bg_color, border_color, text_color) for current variant & state."""
        if not self.enabled:
            return (Palette.MUTED_BG, Palette.BORDER, Palette.SUBTLE_TEXT)

        if self.variant == "primary":
            bg = Palette.PRIMARY_HOVER if self._hovered else Palette.PRIMARY
            return (bg, Palette.PRIMARY, Palette.PRIMARY_FG)
        if self.variant == "emerald":
            bg = Palette.EMERALD if (self._hovered or self.active) else Palette.EMERALD_SOFT
            fg = Palette.PRIMARY_FG if (self._hovered or self.active) else Palette.EMERALD
            return (bg, Palette.EMERALD, fg)
        if self.variant == "danger":
            bg = Palette.DANGER if self._hovered else Palette.DANGER_SOFT
            fg = Palette.FOREGROUND if self._hovered else Palette.DANGER
            return (bg, Palette.DANGER, fg)
        if self.variant == "ghost":
            bg = Palette.SURFACE_ALT if (self._hovered or self.active) else Palette.SURFACE
            border = Palette.BORDER_STRONG if (self._hovered or self.active) else Palette.BORDER
            fg = Palette.PRIMARY if self.active else Palette.FOREGROUND
            return (bg, border, fg)

        # Default "secondary" variant
        if self.active:
            return (Palette.EMERALD_SOFT, Palette.PRIMARY, Palette.PRIMARY)
        bg = Palette.BORDER if self._hovered else Palette.SURFACE_ALT
        border = Palette.BORDER_STRONG if self._hovered else Palette.BORDER
        return (bg, border, Palette.FOREGROUND)

    def draw(self, surface: pygame.Surface, theme: Theme) -> None:
        """Draw the button using Theme fonts and Banani semantic colors."""
        bg, border, fg = self._resolve_style()
        draw_panel(
            surface,
            self.rect,
            bg_color=bg,
            border_color=border,
            border_width=1,
            radius=self.radius,
        )
        font = theme.fonts.get(
            self.font_size, mono=self.mono, bold=(self.variant == "primary" or self.active)
        )
        text_surf = font.render(self.label, True, fg)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)


class TabBar:
    """Horizontal segmented control or tab bar (e.g., Reclutar | Transporte | Inspector)."""

    def __init__(
        self,
        rect: pygame.Rect,
        items: Sequence[Tuple[str, str]],
        selected_key: Optional[str] = None,
        on_change: Optional[Callable[[str], None]] = None,
        mono: bool = False,
        font_size: int = 12,
    ) -> None:
        self.rect: pygame.Rect = pygame.Rect(rect)
        self.items: List[Tuple[str, str]] = list(items)
        self.selected_key: str = (
            selected_key if selected_key is not None else (self.items[0][0] if self.items else "")
        )
        self.on_change: Optional[Callable[[str], None]] = on_change
        self.mono: bool = mono
        self.font_size: int = font_size
        self._item_rects: List[Tuple[str, str, pygame.Rect]] = []
        self._rebuild_rects()

    def set_rect(self, rect: pygame.Rect) -> None:
        """Update container geometry and recalculate segment hitboxes."""
        self.rect = pygame.Rect(rect)
        self._rebuild_rects()

    def _rebuild_rects(self) -> None:
        self._item_rects = []
        count = len(self.items)
        if count == 0:
            return
        inner = self.rect.inflate(-6, -6)
        gap = 4
        seg_w = max(24, (inner.width - gap * (count - 1)) // count)
        x = inner.x
        for idx, (key, label) in enumerate(self.items):
            width = inner.right - x if idx == count - 1 else seg_w
            self._item_rects.append((key, label, pygame.Rect(x, inner.y, width, inner.height)))
            x += width + gap

    def handle_event(self, event: pygame.event.Event) -> Optional[str]:
        """Handle mouse click on tabs; returns newly selected key if changed."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for key, _, seg_rect in self._item_rects:
                if seg_rect.collidepoint(event.pos):
                    if key != self.selected_key:
                        self.selected_key = key
                        if self.on_change is not None:
                            self.on_change(key)
                        return key
        return None

    def draw(self, surface: pygame.Surface, theme: Theme) -> None:
        """Render the segmented tab strip."""
        draw_panel(
            surface,
            self.rect,
            bg_color=Palette.INPUT_BG,
            border_color=Palette.BORDER,
            radius=8,
        )
        mouse_pos = pygame.mouse.get_pos()
        for key, label, seg_rect in self._item_rects:
            is_selected = key == self.selected_key
            is_hovered = seg_rect.collidepoint(mouse_pos)
            if is_selected:
                bg = Palette.EMERALD_SOFT
                border: Optional[ColorRGB] = Palette.PRIMARY
                fg = Palette.PRIMARY
            elif is_hovered:
                bg = Palette.SURFACE_ALT
                border = Palette.BORDER
                fg = Palette.FOREGROUND
            else:
                bg = Palette.INPUT_BG
                border = None
                fg = Palette.MUTED_TEXT

            draw_panel(surface, seg_rect, bg_color=bg, border_color=border, radius=6)
            font = theme.fonts.get(self.font_size, mono=self.mono, bold=is_selected)
            txt = font.render(label, True, fg)
            surface.blit(txt, txt.get_rect(center=seg_rect.center))


class ToggleSwitch:
    """Pill toggle switch matching Banani MST overlay controls."""

    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        checked: bool = True,
        on_toggle: Optional[Callable[[bool], None]] = None,
    ) -> None:
        self.rect: pygame.Rect = pygame.Rect(rect)
        self.label: str = label
        self.checked: bool = checked
        self.on_toggle: Optional[Callable[[bool], None]] = on_toggle

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Toggle switch state on click inside row rect."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.checked = not self.checked
                if self.on_toggle is not None:
                    self.on_toggle(self.checked)
                return True
        return False

    def draw(self, surface: pygame.Surface, theme: Theme) -> None:
        """Render label on the left and animated-style pill switch on the right."""
        txt = theme.fonts.small.render(
            self.label, True, Palette.FOREGROUND if self.checked else Palette.MUTED_TEXT
        )
        surface.blit(txt, (self.rect.x, self.rect.centery - txt.get_height() // 2))

        track_w, track_h = 34, 18
        track = pygame.Rect(
            self.rect.right - track_w,
            self.rect.centery - track_h // 2,
            track_w,
            track_h,
        )
        track_bg = Palette.EMERALD if self.checked else Palette.SURFACE_ALT
        track_border = Palette.EMERALD if self.checked else Palette.BORDER_STRONG
        draw_panel(surface, track, bg_color=track_bg, border_color=track_border, radius=9)

        knob_r = 6
        knob_x = track.right - knob_r - 3 if self.checked else track.left + knob_r + 3
        knob_color = Palette.PRIMARY_FG if self.checked else Palette.MUTED_TEXT
        pygame.draw.circle(surface, knob_color, (knob_x, track.centery), knob_r)


class ScrollableContainer:
    """Clipped vertical scrolling viewport for logs, checklists, and inspector lists."""

    def __init__(self, rect: pygame.Rect, scroll_step: int = 28) -> None:
        self.rect: pygame.Rect = pygame.Rect(rect)
        self.scroll_step: int = max(8, int(scroll_step))
        self.scroll_y: int = 0
        self.content_height: int = 0

    def set_rect(self, rect: pygame.Rect) -> None:
        """Resize container and clamp scroll offset."""
        self.rect = pygame.Rect(rect)
        self._clamp()

    def set_content_height(self, height: int) -> None:
        """Update total scrollable content height and clamp current scroll offset."""
        self.content_height = max(0, int(height))
        self._clamp()

    def scroll_to_bottom(self) -> None:
        """Snap scroll offset to the latest entries at the bottom."""
        self.scroll_y = max(0, self.content_height - self.rect.height)

    def _clamp(self) -> None:
        max_scroll = max(0, self.content_height - self.rect.height)
        self.scroll_y = max(0, min(self.scroll_y, max_scroll))

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Scroll vertically when mouse wheel events happen inside the viewport."""
        mouse_pos = pygame.mouse.get_pos()
        if not self.rect.collidepoint(mouse_pos):
            return False

        if event.type == pygame.MOUSEWHEEL:
            self.scroll_y -= event.y * self.scroll_step
            self._clamp()
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button in (4, 5):
            delta = -self.scroll_step if event.button == 4 else self.scroll_step
            self.scroll_y += delta
            self._clamp()
            return True
        return False

    def draw_scrollbar(self, surface: pygame.Surface) -> None:
        """Draw a slim right-edge scrollbar when content exceeds visible height."""
        if self.content_height <= self.rect.height or self.rect.height <= 0:
            return
        bar_w = 5
        track = pygame.Rect(self.rect.right - bar_w - 2, self.rect.top + 4, bar_w, self.rect.height - 8)
        pygame.draw.rect(surface, Palette.MUTED_BG, track, border_radius=3)

        visible_ratio = self.rect.height / float(self.content_height)
        thumb_h = max(24, int(track.height * visible_ratio))
        max_scroll = max(1, self.content_height - self.rect.height)
        thumb_y = track.top + int((track.height - thumb_h) * (self.scroll_y / float(max_scroll)))
        thumb = pygame.Rect(track.x, thumb_y, bar_w, thumb_h)
        pygame.draw.rect(surface, Palette.BORDER_STRONG, thumb, border_radius=3)
