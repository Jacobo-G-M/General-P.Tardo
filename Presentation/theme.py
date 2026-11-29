"""Centralized Banani AI visual design tokens, color palette, and font cache."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import pygame

ColorRGB = Tuple[int, int, int]
ColorRGBA = Tuple[int, int, int, int]


@dataclass(frozen=True)
class Palette:
    """Exact tactical obsidian/emerald/lime color palette extracted from Banani views."""

    # Base surfaces & borders
    BACKGROUND: ColorRGB = (7, 11, 10)          # #070b0a
    CANVAS_BG: ColorRGB = (6, 17, 13)           # #06110d
    SURFACE: ColorRGB = (13, 20, 18)            # #0d1412
    SURFACE_ALT: ColorRGB = (19, 30, 27)        # #131e1b
    INPUT_BG: ColorRGB = (15, 24, 21)           # #0f1815
    MUTED_BG: ColorRGB = (18, 28, 25)           # #121c19
    BORDER: ColorRGB = (30, 46, 40)             # #1e2e28
    BORDER_STRONG: ColorRGB = (34, 66, 58)      # #22423a
    GRID_LINE: ColorRGB = (22, 36, 31)          # Subtle tactical grid

    # Typography
    FOREGROUND: ColorRGB = (237, 242, 236)      # #edf2ec
    MUTED_TEXT: ColorRGB = (139, 160, 150)      # #8ba096
    SUBTLE_TEXT: ColorRGB = (91, 111, 102)      # #5b6f66
    SLATE: ColorRGB = (148, 163, 184)           # #94a3b8

    # Primary & semantic accents
    PRIMARY: ColorRGB = (200, 240, 74)          # #c8f04a (acid tactical lime)
    PRIMARY_HOVER: ColorRGB = (214, 247, 106)   # Lighter lime hover
    PRIMARY_FG: ColorRGB = (11, 18, 6)          # #0b1206

    EMERALD: ColorRGB = (16, 185, 129)          # #10b981 (MST T_E & safe states)
    EMERALD_SOFT: ColorRGB = (11, 38, 32)       # #0b2620
    CYAN: ColorRGB = (34, 211, 238)             # #22d3ee (Elevated graph G_E)
    CYAN_SOFT: ColorRGB = (12, 41, 48)
    TEAL: ColorRGB = (94, 234, 212)             # #5eead4
    AMBER: ColorRGB = (255, 178, 36)            # #ffb224 (Warnings / medium danger)
    AMBER_SOFT: ColorRGB = (46, 34, 12)
    DANGER: ColorRGB = (239, 68, 68)            # #ef4444 (Convoy / high danger / collapsed)
    DANGER_SOFT: ColorRGB = (42, 18, 20)        # #2a1214
    VIOLET: ColorRGB = (167, 139, 250)          # #a78bfa (Helicopter flights)
    VIOLET_SOFT: ColorRGB = (35, 25, 58)

    # Translucent overlay fills (RGBA)
    MODAL_BACKDROP: ColorRGBA = (7, 11, 10, 195)
    SURVEILLANCE_FILL: ColorRGBA = (16, 185, 129, 32)
    RANGE_FILL: ColorRGBA = (34, 211, 238, 28)
    DANGER_GLOW: ColorRGBA = (239, 68, 68, 45)


@dataclass(frozen=True)
class LayoutMetrics:
    """Standardized window sizes, panel widths, spacing, and border radii."""

    DEFAULT_WIDTH: int = 1440
    DEFAULT_HEIGHT: int = 860
    MIN_WIDTH: int = 1280
    MIN_HEIGHT: int = 720
    TARGET_FPS: int = 60

    # Shared dashboard geometry (matches Banani desktop layout)
    TOP_BAR_HEIGHT: int = 64
    MST_HEADER_HEIGHT: int = 58
    RIGHT_PANEL_WIDTH: int = 440
    MST_PANEL_WIDTH: int = 400
    LOG_PANEL_HEIGHT: int = 175

    # Spacing & corner radii
    PAD_XS: int = 6
    PAD_SM: int = 10
    PAD_MD: int = 16
    PAD_LG: int = 24
    RADIUS_SM: int = 4
    RADIUS_MD: int = 8
    RADIUS_LG: int = 12


def lerp_color(start: ColorRGB, end: ColorRGB, t: float) -> ColorRGB:
    """Linearly interpolate between two RGB colors for t clamped to [0.0, 1.0]."""
    clamped = max(0.0, min(1.0, float(t)))
    return (
        int(round(start[0] + (end[0] - start[0]) * clamped)),
        int(round(start[1] + (end[1] - start[1]) * clamped)),
        int(round(start[2] + (end[2] - start[2]) * clamped)),
    )


def danger_to_color(normalized_danger: float) -> ColorRGB:
    """Map normalized corridor danger in [0.0, 1.0] to Emerald -> Amber -> Red."""
    ratio = max(0.0, min(1.0, float(normalized_danger)))
    if ratio <= 0.5:
        return lerp_color(Palette.EMERALD, Palette.AMBER, ratio * 2.0)
    return lerp_color(Palette.AMBER, Palette.DANGER, (ratio - 0.5) * 2.0)


class FontRegistry:
    """Lazy-initialized cache of Pygame sans-serif and monospace fonts."""

    SANS_CANDIDATES: str = "segoeui,arial,helvetica,dejavusans"
    MONO_CANDIDATES: str = "consolas,cascadiamono,couriernew,dejavusansmono"

    def __init__(self) -> None:
        self._cache: Dict[Tuple[str, int, bool], pygame.font.Font] = {}

    def get(self, size: int, *, mono: bool = False, bold: bool = False) -> pygame.font.Font:
        """Retrieve or create a cached Pygame font matching the requested style.

        Args:
            size: Font pixel size (clamped to >= 8).
            mono: If True, returns a monospace font for clocks, IDs, and metrics.
            bold: If True, renders in bold weight.

        Returns:
            Cached ``pygame.font.Font`` instance.
        """
        if not pygame.font.get_init():
            pygame.font.init()

        clamped_size = max(8, int(size))
        family = "mono" if mono else "sans"
        key = (family, clamped_size, bool(bold))
        if key not in self._cache:
            candidates = self.MONO_CANDIDATES if mono else self.SANS_CANDIDATES
            self._cache[key] = pygame.font.SysFont(candidates, clamped_size, bold=bold)
        return self._cache[key]

    @property
    def title(self) -> pygame.font.Font:
        """Large hero title font (30px bold sans)."""
        return self.get(30, bold=True)

    @property
    def heading(self) -> pygame.font.Font:
        """Panel and modal heading font (18px bold sans)."""
        return self.get(18, bold=True)

    @property
    def subheading(self) -> pygame.font.Font:
        """Card header font (15px bold sans)."""
        return self.get(15, bold=True)

    @property
    def body(self) -> pygame.font.Font:
        """Standard body copy font (14px sans)."""
        return self.get(14)

    @property
    def small(self) -> pygame.font.Font:
        """Compact label font (12px sans)."""
        return self.get(12)

    @property
    def mono_lg(self) -> pygame.font.Font:
        """Prominent numeric KPI font (16px bold monospace)."""
        return self.get(16, mono=True, bold=True)

    @property
    def mono(self) -> pygame.font.Font:
        """Standard monospace font for timestamps, weights, and IDs (13px)."""
        return self.get(13, mono=True)

    @property
    def mono_sm(self) -> pygame.font.Font:
        """Compact monospace font for map labels and pills (11px)."""
        return self.get(11, mono=True)


class Theme:
    """Aggregated theme container passed to screens, panels, and widgets."""

    def __init__(self) -> None:
        self.colors: Palette = Palette()
        self.layout: LayoutMetrics = LayoutMetrics()
        self.fonts: FontRegistry = FontRegistry()
