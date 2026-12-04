"""Dynamic tactical unit renderers and canvas corner HUD overlays."""

from __future__ import annotations

import math
from typing import Any, Optional, Tuple

import pygame

from Models.bridge import Bridge
from Models.ground_transport import GroundTransport
from Models.helicopter_transport import HelicopterTransport
from Presentation.rendering.draw_helpers import (
    AlphaOverlayCache,
    draw_centered_pill,
    draw_dashed_line,
)
from Presentation.rendering.map_effects import TacticalEffectsLayer
from Presentation.theme import Palette, Theme
from Presentation.viewport import Viewport2D
from Presentation.widgets import draw_badge, draw_panel, draw_progress_bar


def _ground_motion_dir(
    transport: GroundTransport,
    elevated_graph: Any,
    viewport: Viewport2D,
) -> Optional[Tuple[float, float]]:
    """Return unit screen-space direction vector along a ground transport's active edge."""
    route = transport.route_vertices
    idx = transport.current_index
    if transport.current_edge is None or not (0 <= idx < len(route) - 1):
        return None
    u_v = elevated_graph.get_vertex(route[idx])
    v_v = elevated_graph.get_vertex(route[idx + 1])
    if u_v is None or v_v is None:
        return None
    x1, y1 = viewport.world_to_screen_float(*u_v.get_coords())
    x2, y2 = viewport.world_to_screen_float(*v_v.get_coords())
    length = math.hypot(x2 - x1, y2 - y1)
    if length <= 1e-6:
        return None
    return ((x2 - x1) / length, (y2 - y1) / length)


def draw_convoy_entity(
    surface: pygame.Surface,
    viewport: Viewport2D,
    theme: Theme,
    controller: Any,
    overlay_cache: AlphaOverlayCache,
    anim_time: float,
) -> None:
    """Render the enemy convoy marker, threat pulse, alive count pill, and HP bar."""
    convoy = controller.convoy
    alive_units = convoy.get_alive_units()
    total_units = len(convoy.units)
    if total_units == 0 or not alive_units:
        return

    sx, sy = viewport.world_to_screen(*convoy.get_current_position(controller.maze_graph))
    rect = viewport.rect
    overlay = overlay_cache.acquire(rect.size, clear=True)
    pulse = 0.5 + 0.5 * math.sin(anim_time * 5.0)
    pygame.draw.circle(
        overlay,
        (239, 68, 68, int(40 + 35 * pulse)),
        (sx - rect.x, sy - rect.y),
        int(round(16 + 4 * pulse)),
    )
    surface.blit(overlay, rect.topleft)

    diamond = [(sx, sy - 10), (sx + 10, sy), (sx, sy + 10), (sx - 10, sy)]
    pygame.draw.polygon(surface, Palette.DANGER, diamond)
    pygame.draw.polygon(surface, Palette.FOREGROUND, diamond, 2)
    pygame.draw.circle(surface, Palette.FOREGROUND, (sx, sy), 3)

    cur_hp = sum(float(u.current_hp) for u in alive_units)
    max_hp = sum(float(u.max_hp) for u in convoy.units)
    hp_ratio = cur_hp / max_hp if max_hp > 0.0 else 0.0

    badge = draw_centered_pill(
        surface, f"CONVOY {len(alive_units)}/{total_units}", (sx, sy - 27),
        theme.fonts.get(11, mono=True, bold=True),
        text_color=Palette.FOREGROUND, bg_color=Palette.DANGER,
        border_color=Palette.FOREGROUND, pad_x=7, pad_y=2, radius=5,
    )
    draw_progress_bar(
        surface,
        pygame.Rect(badge.x, badge.bottom + 3, badge.width, 5),
        hp_ratio,
        fill_color=Palette.DANGER if hp_ratio < 0.5 else Palette.AMBER,
        track_color=Palette.SURFACE, border_color=Palette.BORDER, radius=2,
    )


def draw_ground_transports(
    surface: pygame.Surface,
    viewport: Viewport2D,
    theme: Theme,
    controller: Any,
    overlay_cache: AlphaOverlayCache,
    effects: TacticalEffectsLayer,
) -> None:
    """Render active GroundTransport units (WALK, MOTO trail, and HALTED pulse)."""
    elevated = controller.elevated_graph
    rect = viewport.rect
    overlay = overlay_cache.acquire(rect.size, clear=True)
    has_overlay = False

    for transport in controller.active_transports:
        if not isinstance(transport, GroundTransport):
            continue

        sx, sy = viewport.world_to_screen(*transport.get_current_position(elevated))
        local_pos = (sx - rect.x, sy - rect.y)
        pax = len(transport.passengers)

        if transport.status == "HALTED":
            effects.draw_halted_alert_ring(overlay, local_pos)
            has_overlay = True
            pygame.draw.circle(surface, Palette.AMBER, (sx, sy), 8)
            pygame.draw.circle(surface, Palette.PRIMARY_FG, (sx, sy), 8, 2)
            pygame.draw.rect(surface, Palette.PRIMARY_FG, pygame.Rect(sx - 3, sy - 3, 2, 6))
            pygame.draw.rect(surface, Palette.PRIMARY_FG, pygame.Rect(sx + 1, sy - 3, 2, 6))
            draw_centered_pill(
                surface, f"DETENIDO · {transport.operation_id}", (sx, sy - 24),
                theme.fonts.get(10, mono=True, bold=True),
                text_color=Palette.PRIMARY_FG, bg_color=Palette.AMBER,
                border_color=Palette.FOREGROUND, pad_x=6, pad_y=2, radius=5,
            )
        elif transport.mode == "MOTO":
            motion_dir = _ground_motion_dir(transport, elevated, viewport)
            if motion_dir is not None:
                effects.draw_moto_trail(overlay, local_pos, motion_dir)
                has_overlay = True
            pts = [(sx, sy - 8), (sx + 9, sy), (sx, sy + 8), (sx - 9, sy)]
            pygame.draw.polygon(surface, Palette.AMBER, pts)
            pygame.draw.polygon(surface, Palette.SURFACE, pts, 2)
            draw_centered_pill(
                surface, f"{transport.operation_id} · moto ({pax})", (sx, sy - 22),
                theme.fonts.mono_sm, text_color=Palette.AMBER,
                bg_color=Palette.SURFACE, border_color=Palette.AMBER, radius=5,
            )
        else:
            pygame.draw.circle(surface, Palette.TEAL, (sx, sy), 7)
            pygame.draw.circle(surface, Palette.SURFACE, (sx, sy), 7, 2)
            draw_centered_pill(
                surface, f"{transport.operation_id} · a pie", (sx, sy - 21),
                theme.fonts.mono_sm, text_color=Palette.TEAL,
                bg_color=Palette.SURFACE, border_color=Palette.BORDER_STRONG, radius=5,
            )

    if has_overlay:
        surface.blit(overlay, rect.topleft)


def draw_helicopter_transports(
    surface: pygame.Surface,
    viewport: Viewport2D,
    theme: Theme,
    controller: Any,
    overlay_cache: AlphaOverlayCache,
    effects: TacticalEffectsLayer,
) -> None:
    """Render airborne HelicopterTransport flights with spinning rotors and badges."""
    elevated = controller.elevated_graph
    rect = viewport.rect
    overlay = overlay_cache.acquire(rect.size, clear=True)
    has_overlay = False
    blade_angle = effects.get_rotor_angle()

    for transport in controller.active_transports:
        if not isinstance(transport, HelicopterTransport):
            continue

        sx, sy = viewport.world_to_screen(*transport.current_coords)
        target_id = transport.current_target_id or transport.destination_id
        target_v = elevated.get_vertex(target_id) if target_id else None

        if target_v is not None:
            tx, ty = viewport.world_to_screen(*target_v.get_coords())
            draw_dashed_line(
                surface, Palette.VIOLET, (sx, sy), (tx, ty),
                width=2, dash_len=7.0, gap_len=6.0,
                phase=(effects.anim_time * 42.0) % 13.0,
            )
            pygame.draw.circle(surface, Palette.VIOLET, (tx, ty), 12, 1)

        pygame.draw.circle(overlay, (167, 139, 250, 48), (sx - rect.x, sy - rect.y), 15)
        has_overlay = True
        pygame.draw.circle(surface, Palette.VIOLET, (sx, sy), 9)
        pygame.draw.circle(surface, Palette.FOREGROUND, (sx, sy), 9, 1)

        for offset in (0.0, math.pi * 0.5):
            ca, sa = math.cos(blade_angle + offset) * 14.0, math.sin(blade_angle + offset) * 14.0
            pygame.draw.line(
                surface, Palette.FOREGROUND,
                (int(round(sx - ca)), int(round(sy - sa))),
                (int(round(sx + ca)), int(round(sy + sa))), 2,
            )

        draw_badge(
            surface, f"x{len(transport.passengers)}", (sx + 11, sy - 8),
            theme.fonts.get(10, mono=True, bold=True),
            text_color=Palette.PRIMARY_FG, bg_color=Palette.VIOLET,
            border_color=Palette.FOREGROUND, pad_x=4, pad_y=1, radius=4,
        )

        if transport.status == "REDISTRIBUTING":
            label = f"HELI · Redistribuyendo -> {target_id}"
            bg, fg, brd = Palette.AMBER, Palette.PRIMARY_FG, Palette.FOREGROUND
        elif transport.status == "RETURNING":
            label = "HELI · Retornando a Base"
            bg, fg, brd = Palette.VIOLET_SOFT, Palette.VIOLET, Palette.VIOLET
        else:
            label = f"HELI -> {target_id}"
            bg, fg, brd = Palette.VIOLET, Palette.PRIMARY_FG, Palette.FOREGROUND

        draw_centered_pill(
            surface, label, (sx, sy - 27), theme.fonts.get(10, mono=True, bold=True),
            text_color=fg, bg_color=bg, border_color=brd, pad_x=7, pad_y=2, radius=5,
        )

    if has_overlay:
        surface.blit(overlay, rect.topleft)


def draw_planning_hud_overlays(
    surface: pygame.Surface,
    viewport: Viewport2D,
    theme: Theme,
    controller: Any,
) -> None:
    """Render Banani Vista 2 corner status pills, dot legend, and coverage footer."""
    rect = viewport.rect
    font_sm = theme.fonts.mono_sm

    b1 = draw_badge(
        surface, "PLANO COMPARTIDO · G_M + G_E", (rect.x + 14, rect.y + 12), font_sm,
        text_color=Palette.FOREGROUND, bg_color=Palette.SURFACE,
        border_color=Palette.BORDER, pad_x=8, pad_y=4, radius=5,
    )
    draw_badge(
        surface, f"T_E BLOQUEADO · t={controller.logical_clock:.2f}s",
        (b1.right + 8, rect.y + 12), font_sm, text_color=Palette.EMERALD,
        bg_color=Palette.EMERALD_SOFT, border_color=Palette.EMERALD,
        pad_x=8, pad_y=4, radius=5,
    )

    lx, ly = rect.right - 14, rect.y + 20
    for color, label in reversed(
        [(Palette.SLATE, "G_M"), (Palette.EMERALD, "T_E"), (Palette.AMBER, "Vigilado")]
    ):
        txt = font_sm.render(label, True, Palette.MUTED_TEXT)
        lx -= txt.get_width()
        surface.blit(txt, (lx, ly - txt.get_height() // 2))
        lx -= 11
        pygame.draw.circle(surface, color, (lx + 3, ly), 4)
        lx -= 12

    scale_lbl = font_sm.render(
        f"ZOOM {int(round(viewport.zoom * 100.0))}% · RETÍCULA 28px", True, Palette.MUTED_TEXT
    )
    surface.blit(scale_lbl, (rect.x + 16, rect.bottom - 24))

    summary = controller.planning_summary
    cov_lbl = font_sm.render(
        f"{float(summary.get('covered_length', 0.0)):.0f}m / "
        f"{float(summary.get('total_maze_length', 0.0)):.0f}m cubiertos",
        True, Palette.MUTED_TEXT,
    )
    surface.blit(cov_lbl, (rect.right - cov_lbl.get_width() - 16, rect.bottom - 24))


def draw_dashboard_hud_overlays(
    surface: pygame.Surface,
    viewport: Viewport2D,
    theme: Theme,
    controller: Any,
) -> None:
    """Render Banani Vista 3 tactical legend, live bridge rebuild pill, and zoom hint."""
    rect = viewport.rect
    font_sm = theme.fonts.mono_sm

    legend = pygame.Rect(rect.x + 12, rect.bottom - 56, 256, 44)
    draw_panel(surface, legend, bg_color=Palette.SURFACE, border_color=Palette.BORDER, radius=8)

    x, y1 = legend.x + 10, legend.y + 12
    for col, txt in ((Palette.EMERALD, "Peligro bajo"), (Palette.AMBER, "medio"), (Palette.DANGER, "alto")):
        pygame.draw.line(surface, col, (x, y1), (x + 10, y1), 3)
        surf = font_sm.render(txt, True, Palette.MUTED_TEXT)
        surface.blit(surf, (x + 14, y1 - surf.get_height() // 2))
        x += 24 + surf.get_width()

    x, y2 = legend.x + 10, legend.y + 30
    pygame.draw.line(surface, Palette.CYAN, (x, y2), (x + 12, y2), 2)
    t_ge = font_sm.render("Vía G_E", True, Palette.MUTED_TEXT)
    surface.blit(t_ge, (x + 16, y2 - t_ge.get_height() // 2))
    x += 30 + t_ge.get_width()
    draw_dashed_line(surface, Palette.DANGER, (x, y2), (x + 16, y2), width=2, dash_len=4.0, gap_len=3.0)
    t_cv = font_sm.render("Ruta convoy", True, Palette.MUTED_TEXT)
    surface.blit(t_cv, (x + 20, y2 - t_cv.get_height() // 2))

    rebuilding = sorted(
        (e for e in controller.elevated_graph.edges_by_id.values() if isinstance(e, Bridge) and not e.enabled),
        key=lambda b: (b.rebuild_timer, b.get_id()),
    )
    if rebuilding:
        first_b = rebuilding[0]
        ticker = f"Reconstruyendo {first_b.get_id()}: {first_b.rebuild_timer:.1f}s"
        if len(rebuilding) > 1:
            ticker += f" (+{len(rebuilding) - 1})"
        t_surf = font_sm.render(ticker, True, Palette.AMBER)
        pill = pygame.Rect(
            rect.right - t_surf.get_width() - 30, rect.bottom - t_surf.get_height() - 22,
            t_surf.get_width() + 18, t_surf.get_height() + 10,
        )
        draw_panel(surface, pill, bg_color=Palette.SURFACE, border_color=Palette.DANGER, radius=6)
        surface.blit(t_surf, (pill.x + 9, pill.y + 5))

    if abs(viewport.zoom - 1.0) > 1e-3 or viewport.pan_offset != (0.0, 0.0):
        hint = f"Zoom {int(round(viewport.zoom * 100))}% · [0] Centrar"
        h_surf = font_sm.render(hint, True, Palette.MUTED_TEXT)
        draw_badge(
            surface, hint, (rect.right - h_surf.get_width() - 28, rect.y + 12), font_sm,
            text_color=Palette.MUTED_TEXT, bg_color=Palette.SURFACE,
            border_color=Palette.BORDER, pad_x=8, pad_y=3, radius=5,
        )
