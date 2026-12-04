"""Reusable Pygame 2.x vector drawing primitives, alpha cache, and tactical icons."""

from __future__ import annotations

import math
from typing import Optional, Tuple

import pygame

from Presentation.theme import ColorRGB, Palette
from Presentation.widgets import draw_panel


class AlphaOverlayCache:
    """Reusable per-pixel RGBA surface cache avoiding per-frame allocations."""

    def __init__(self) -> None:
        self._surface: Optional[pygame.Surface] = None
        self._size: Tuple[int, int] = (0, 0)

    def acquire(self, size: Tuple[int, int], *, clear: bool = True) -> pygame.Surface:
        """Return a cached SRCALPHA surface matching size, optionally cleared.

        Args:
            size: Target ``(width, height)`` in pixels.
            clear: If True, fills the surface with fully transparent pixels.

        Returns:
            Reusable ``pygame.Surface`` configured with ``pygame.SRCALPHA``.
        """
        w = max(1, int(size[0]))
        h = max(1, int(size[1]))
        if self._surface is None or self._size != (w, h):
            self._surface = pygame.Surface((w, h), pygame.SRCALPHA)
            self._size = (w, h)
        if clear:
            self._surface.fill((0, 0, 0, 0))
        return self._surface


def draw_centered_pill(
    surface: pygame.Surface,
    text: str,
    center: Tuple[int, int],
    font: pygame.font.Font,
    *,
    text_color: ColorRGB = Palette.FOREGROUND,
    bg_color: ColorRGB = Palette.SURFACE,
    border_color: Optional[ColorRGB] = Palette.BORDER,
    pad_x: int = 6,
    pad_y: int = 2,
    radius: int = 6,
) -> pygame.Rect:
    """Render a compact rounded pill badge centered at ``center``."""
    label_surf = font.render(text, True, text_color)
    w = label_surf.get_width() + pad_x * 2
    h = label_surf.get_height() + pad_y * 2
    rect = pygame.Rect(center[0] - w // 2, center[1] - h // 2, w, h)
    draw_panel(
        surface,
        rect,
        bg_color=bg_color,
        border_color=border_color,
        radius=radius,
    )
    surface.blit(label_surf, (rect.x + pad_x, rect.y + pad_y))
    return rect


def draw_dashed_line(
    surface: pygame.Surface,
    color: Tuple[int, ...],
    start: Tuple[float, float],
    end: Tuple[float, float],
    *,
    width: int = 2,
    dash_len: float = 8.0,
    gap_len: float = 6.0,
    phase: float = 0.0,
) -> None:
    """Draw a dashed line from ``start`` to ``end`` with optional forward phase."""
    x1, y1 = float(start[0]), float(start[1])
    x2, y2 = float(end[0]), float(end[1])
    dx, dy = x2 - x1, y2 - y1
    total_len = math.hypot(dx, dy)
    if total_len <= 1e-3:
        return

    ux, uy = dx / total_len, dy / total_len
    period = max(2.0, float(dash_len) + float(gap_len))
    dist = -((period - (float(phase) % period)) % period)

    while dist < total_len:
        seg_start = max(0.0, dist)
        seg_end = min(total_len, dist + dash_len)
        if seg_end > seg_start + 0.5:
            p_a = (int(round(x1 + ux * seg_start)), int(round(y1 + uy * seg_start)))
            p_b = (int(round(x1 + ux * seg_end)), int(round(y1 + uy * seg_end)))
            pygame.draw.line(surface, color, p_a, p_b, width)
        dist += period


def draw_dashed_circle(
    surface: pygame.Surface,
    color: Tuple[int, ...],
    center: Tuple[int, int],
    radius: int,
    *,
    width: int = 1,
    dash_px: float = 7.0,
    gap_px: float = 6.0,
) -> None:
    """Draw a uniform-density dashed circle using standard Pygame line segments."""
    if radius <= 2:
        return
    circumference = 2.0 * math.pi * float(radius)
    step_px = max(4.0, float(dash_px) + float(gap_px))
    dash_count = max(12, min(140, int(round(circumference / step_px))))
    arc_step = (2.0 * math.pi) / dash_count
    dash_arc = arc_step * (float(dash_px) / step_px)
    cx, cy = float(center[0]), float(center[1])

    for i in range(dash_count):
        a0 = i * arc_step
        a1 = a0 + dash_arc
        p0 = (
            int(round(cx + math.cos(a0) * radius)),
            int(round(cy + math.sin(a0) * radius)),
        )
        p1 = (
            int(round(cx + math.cos(a1) * radius)),
            int(round(cy + math.sin(a1) * radius)),
        )
        pygame.draw.line(surface, color, p0, p1, width)


def draw_arrowhead(
    surface: pygame.Surface,
    color: ColorRGB,
    start: Tuple[float, float],
    tip: Tuple[float, float],
    *,
    size: float = 7.0,
) -> None:
    """Draw a crisp triangular arrowhead at ``tip`` pointing away from ``start``."""
    dx = float(tip[0]) - float(start[0])
    dy = float(tip[1]) - float(start[1])
    length = math.hypot(dx, dy)
    if length <= 1e-3:
        return
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    base_x = float(tip[0]) - ux * size
    base_y = float(tip[1]) - uy * size
    half_w = size * 0.52
    pts = [
        (int(round(tip[0])), int(round(tip[1]))),
        (int(round(base_x + px * half_w)), int(round(base_y + py * half_w))),
        (int(round(base_x - px * half_w)), int(round(base_y - py * half_w))),
    ]
    pygame.draw.polygon(surface, color, pts)


# -----------------------------------------------------------------------------
# Reusable Vector Icons (Font-Independent Across Operating Systems)
# -----------------------------------------------------------------------------


def draw_play_icon(
    surface: pygame.Surface,
    center: Tuple[int, int],
    color: ColorRGB,
    *,
    size: int = 12,
) -> None:
    """Draw a solid right-pointing Play triangle centered at ``center``."""
    cx, cy = center
    half = max(3, size // 2)
    pts = [
        (cx - half + 1, cy - half),
        (cx - half + 1, cy + half),
        (cx + half + 1, cy),
    ]
    pygame.draw.polygon(surface, color, pts)


def draw_pause_icon(
    surface: pygame.Surface,
    center: Tuple[int, int],
    color: ColorRGB,
    *,
    size: int = 12,
) -> None:
    """Draw dual vertical Pause bars centered at ``center``."""
    cx, cy = center
    half = max(3, size // 2)
    bar_w = max(2, size // 3)
    gap = max(2, size // 4)
    pygame.draw.rect(
        surface,
        color,
        pygame.Rect(cx - gap // 2 - bar_w, cy - half, bar_w, half * 2),
        border_radius=1,
    )
    pygame.draw.rect(
        surface,
        color,
        pygame.Rect(cx + gap // 2, cy - half, bar_w, half * 2),
        border_radius=1,
    )


def draw_close_x_icon(
    surface: pygame.Surface,
    center: Tuple[int, int],
    color: ColorRGB,
    *,
    radius: int = 3,
    width: int = 2,
) -> None:
    """Draw a compact diagonal X icon centered at ``center``."""
    cx, cy = center
    pygame.draw.line(surface, color, (cx - radius, cy - radius), (cx + radius, cy + radius), width)
    pygame.draw.line(surface, color, (cx - radius, cy + radius), (cx + radius, cy - radius), width)


def draw_home_icon(
    surface: pygame.Surface,
    center: Tuple[int, int],
    color: ColorRGB,
    *,
    size: int = 7,
) -> None:
    """Draw a crisp tactical Base/HQ house silhouette centered at ``center``."""
    cx, cy = center
    s = max(4, int(size))
    inner = max(2, int(round(s * 0.58)))
    pygame.draw.polygon(
        surface,
        color,
        [
            (cx, cy - s),
            (cx + s, cy),
            (cx + inner, cy),
            (cx + inner, cy + s - 1),
            (cx - inner, cy + s - 1),
            (cx - inner, cy),
            (cx - s, cy),
        ],
    )


def draw_tower_icon(
    surface: pygame.Surface,
    center: Tuple[int, int],
    color: ColorRGB,
    *,
    size: int = 7,
) -> None:
    """Draw a compact defensive tower spire glyph centered at ``center``."""
    cx, cy = center
    s = max(4, int(size))
    pygame.draw.polygon(
        surface,
        color,
        [(cx, cy - s), (cx + s - 1, cy + s - 2), (cx - s + 1, cy + s - 2)],
    )


def draw_wallet_icon(
    surface: pygame.Surface,
    center: Tuple[int, int],
    color: ColorRGB,
    *,
    size: int = 14,
) -> None:
    """Draw a minimalist tactical wallet icon for budget HUD sections."""
    cx, cy = center
    w = max(10, int(size))
    h = max(8, int(round(size * 0.78)))
    body = pygame.Rect(cx - w // 2, cy - h // 2, w, h)
    pygame.draw.rect(surface, color, body, width=2, border_radius=3)
    clasp = pygame.Rect(body.right - 5, body.centery - 2, 4, 4)
    pygame.draw.rect(surface, color, clasp, border_radius=1)


def draw_helicopter_icon(
    surface: pygame.Surface,
    center: Tuple[int, int],
    color: ColorRGB,
    *,
    size: int = 14,
) -> None:
    """Draw a compact side-profile helicopter icon for HUD indicators."""
    cx, cy = center
    half = max(5, size // 2)
    # Top rotor bar + mast.
    pygame.draw.line(surface, color, (cx - half, cy - half + 2), (cx + half, cy - half + 2), 2)
    pygame.draw.line(surface, color, (cx, cy - half + 2), (cx, cy - 2), 2)
    # Cabin + tail boom + skid.
    cabin = pygame.Rect(cx - 4, cy - 2, 9, 6)
    pygame.draw.rect(surface, color, cabin, width=2, border_radius=3)
    pygame.draw.line(surface, color, (cx - 4, cy + 1), (cx - half, cy - 1), 2)
    pygame.draw.line(surface, color, (cx - 4, cy + half - 1), (cx + 5, cy + half - 1), 2)


def draw_json_file_icon(
    surface: pygame.Surface,
    center: Tuple[int, int],
    color: ColorRGB,
    *,
    size: int = 12,
) -> None:
    """Draw a compact document icon with folded corner for JSON buttons/pills."""
    cx, cy = center
    w = max(8, int(round(size * 0.85)))
    h = max(10, int(size))
    rect = pygame.Rect(cx - w // 2, cy - h // 2, w, h)
    fold = max(3, w // 3)
    pts = [
        (rect.left, rect.top),
        (rect.right - fold, rect.top),
        (rect.right, rect.top + fold),
        (rect.right, rect.bottom),
        (rect.left, rect.bottom),
    ]
    pygame.draw.polygon(surface, color, pts, 2)
    pygame.draw.line(
        surface,
        color,
        (rect.left + 3, rect.centery + 1),
        (rect.right - 3, rect.centery + 1),
        1,
    )
    pygame.draw.line(
        surface,
        color,
        (rect.left + 3, rect.centery + 4),
        (rect.right - 4, rect.centery + 4),
        1,
    )
