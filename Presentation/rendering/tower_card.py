"""Reusable Banani TowerDetailCard renderer for defense planning summaries."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import pygame

from Presentation.theme import Palette, Theme
from Presentation.widgets import draw_badge, draw_panel


def _count_chip_rows(chips: List[str], font: pygame.font.Font, max_width: int) -> int:
    """Count wrapped rows required to fit watched-corridor chip badges."""
    rows = 1
    cur_w = 0
    for cid in chips:
        chip_w = font.size(cid)[0] + 14
        if cur_w > 0 and cur_w + 6 + chip_w > max_width:
            rows += 1
            cur_w = chip_w
        else:
            cur_w = chip_w if cur_w == 0 else cur_w + 6 + chip_w
    return rows


def _draw_metric_pair(
    surface: pygame.Surface,
    theme: Theme,
    x: int,
    y: int,
    width: int,
    label: str,
    value: str,
    value_color: Tuple[int, int, int],
) -> None:
    """Draw a left-aligned label and right-aligned monospace metric value."""
    l_surf = theme.fonts.mono_sm.render(label, True, Palette.MUTED_TEXT)
    v_surf = theme.fonts.mono_sm.render(value, True, value_color)
    surface.blit(l_surf, (x, y))
    surface.blit(v_surf, (x + width - v_surf.get_width(), y))


def measure_tower_card_height(
    selection: Dict[str, Any], theme: Theme, card_width: int
) -> int:
    """Compute exact pixel height of a TowerDetailCard including wrapped chips.

    Args:
        selection: One entry from ``controller.planning_summary["selections"]``.
        theme: Shared Banani Theme instance providing fonts.
        card_width: Card width in pixels.

    Returns:
        Required height in pixels.
    """
    chips = list(
        selection.get("newly_covered_corridors")
        or selection.get("all_watched_corridors")
        or []
    )
    if not chips:
        return 94
    rows = _count_chip_rows(chips, theme.fonts.mono_sm, max(60, card_width - 24))
    return 92 + rows * 23


def draw_tower_detail_card(
    surface: pygame.Surface,
    theme: Theme,
    selection: Dict[str, Any],
    card_rect: pygame.Rect,
    *,
    is_selected: bool = False,
) -> None:
    """Render one Banani TowerDetailCard (rank, S(p), z, R_v, C(p), D_T, and chips).

    Args:
        surface: Target Pygame surface.
        theme: Shared Banani Theme instance.
        selection: Read-only tower selection dict from ``planning_summary``.
        card_rect: Bounding rectangle for this card.
        is_selected: If True, highlights card border and rank badge in acid lime.
    """
    draw_panel(
        surface,
        card_rect,
        bg_color=Palette.INPUT_BG,
        border_color=Palette.PRIMARY if is_selected else Palette.BORDER,
        border_width=1,
        radius=8,
    )

    pad_x = 12
    iteration = int(selection.get("iteration", 0))
    tower_id = str(selection.get("tower_id", "TOWER"))
    score = float(selection.get("score", 0.0))
    height_z = float(selection.get("height", 0.0))
    radius_rv = float(selection.get("surveillance_radius", 0.0))
    marginal_c = float(selection.get("marginal_coverage_length", 0.0))
    tree_dist = float(selection.get("tree_distance", 0.0))

    # Top row: #rank badge, tower ID, and emerald score S(p) with crosshair glyph.
    rank_badge = draw_badge(
        surface,
        f"#{iteration}",
        (card_rect.x + pad_x, card_rect.y + 10),
        theme.fonts.get(11, mono=True, bold=True),
        text_color=Palette.PRIMARY_FG if is_selected else Palette.FOREGROUND,
        bg_color=Palette.PRIMARY if is_selected else Palette.MUTED_BG,
        border_color=None,
        pad_x=6,
        pad_y=2,
        radius=4,
    )
    tid_surf = theme.fonts.get(14, mono=False, bold=True).render(
        tower_id, True, Palette.FOREGROUND
    )
    surface.blit(
        tid_surf,
        (rank_badge.right + 8, rank_badge.centery - tid_surf.get_height() // 2),
    )

    score_surf = theme.fonts.get(12, mono=True, bold=True).render(
        f"S={score:.2f}", True, Palette.EMERALD
    )
    sx = card_rect.right - pad_x - score_surf.get_width()
    sy = rank_badge.centery - score_surf.get_height() // 2
    surface.blit(score_surf, (sx, sy))

    cx, cy = sx - 10, rank_badge.centery
    pygame.draw.circle(surface, Palette.EMERALD, (cx, cy), 4, 1)
    pygame.draw.line(surface, Palette.EMERALD, (cx - 6, cy), (cx + 6, cy), 1)
    pygame.draw.line(surface, Palette.EMERALD, (cx, cy - 6), (cx, cy + 6), 1)

    # 2x2 metrics grid: Altura z | Radio R_v / C(p) nuevo | D_T(B,p).
    col_gap = 18
    col_w = (card_rect.width - pad_x * 2 - col_gap) // 2
    left_x = card_rect.x + pad_x
    right_x = left_x + col_w + col_gap
    row1_y = card_rect.y + 40
    row2_y = card_rect.y + 59

    # Subtle vertical hairline separating left and right metric columns.
    div_x = left_x + col_w + col_gap // 2
    pygame.draw.line(surface, Palette.BORDER, (div_x, row1_y + 1), (div_x, row2_y + 13), 1)

    _draw_metric_pair(surface, theme, left_x, row1_y, col_w, "Altura z", f"z={height_z:.1f}m", Palette.FOREGROUND)
    _draw_metric_pair(surface, theme, right_x, row1_y, col_w, "Radio R_v", f"R_v={radius_rv:.1f}m", Palette.FOREGROUND)
    _draw_metric_pair(surface, theme, left_x, row2_y, col_w, "C(p) nuevo", f"{marginal_c:.1f}m", Palette.TEAL)
    _draw_metric_pair(surface, theme, right_x, row2_y, col_w, "D_T(B,p)", f"{tree_dist:.1f}s", Palette.FOREGROUND)

    # Wrapped emerald corridor chips.
    chips = list(
        selection.get("newly_covered_corridors")
        or selection.get("all_watched_corridors")
        or []
    )
    if chips:
        chip_x = left_x
        chip_y = card_rect.y + 82
        max_x = card_rect.right - pad_x
        for cid in chips:
            chip_w = theme.fonts.mono_sm.size(cid)[0] + 14
            if chip_x > left_x and chip_x + chip_w > max_x:
                chip_x = left_x
                chip_y += 23
            pill = draw_badge(
                surface,
                cid,
                (chip_x, chip_y),
                theme.fonts.mono_sm,
                text_color=Palette.EMERALD,
                bg_color=Palette.EMERALD_SOFT,
                border_color=Palette.EMERALD,
                pad_x=7,
                pad_y=2,
                radius=4,
            )
            chip_x = pill.right + 6
