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
from Presentation.rendering.pixel_assets import PixelUnitSpriteRenderer
from Presentation.theme import Palette, Theme
from Presentation.viewport import Viewport2D
from Presentation.widgets import draw_badge, draw_panel, draw_progress_bar

_DEFAULT_UNIT_SPRITES: Optional[PixelUnitSpriteRenderer] = None


def _resolve_unit_sprites(
    unit_sprites: Optional[PixelUnitSpriteRenderer],
) -> PixelUnitSpriteRenderer:
    """Return provided pixel unit sprite renderer or a shared lazy fallback."""
    global _DEFAULT_UNIT_SPRITES
    if unit_sprites is not None:
        return unit_sprites
    if _DEFAULT_UNIT_SPRITES is None:
        _DEFAULT_UNIT_SPRITES = PixelUnitSpriteRenderer()
    return _DEFAULT_UNIT_SPRITES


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


def _convoy_motion_dir(
    controller: Any,
    viewport: Viewport2D,
) -> Optional[Tuple[float, float]]:
    """Return unit screen-space forward direction vector for the enemy convoy."""
    convoy = controller.convoy
    maze = controller.maze_graph
    src_id = convoy.current_vertex_id
    dst_id = convoy.target_vertex_id
    if dst_id is None:
        route, _ = controller.get_convoy_route_info()
        if len(route) >= 2:
            src_id, dst_id = route[0], route[1]
    if not src_id or not dst_id:
        return None
    u_v = maze.get_vertex(src_id)
    v_v = maze.get_vertex(dst_id)
    if u_v is None or v_v is None:
        return None
    x1, y1 = viewport.world_to_screen_float(*u_v.get_coords())
    x2, y2 = viewport.world_to_screen_float(*v_v.get_coords())
    length = math.hypot(x2 - x1, y2 - y1)
    if length <= 1e-6:
        return None
    return ((x2 - x1) / length, (y2 - y1) / length)


def _dominant_enemy_type(alive_units: list) -> str:
    """Return heaviest alive unit type ('TANK' > 'TRUCK' > 'ROBOT_SOLDIER')."""
    types = {str(getattr(u, "unit_type", "")).upper() for u in alive_units}
    if "TANK" in types:
        return "TANK"
    if "TRUCK" in types:
        return "TRUCK"
    return "ROBOT_SOLDIER"


def draw_convoy_entity(
    surface: pygame.Surface,
    viewport: Viewport2D,
    theme: Theme,
    controller: Any,
    overlay_cache: AlphaOverlayCache,
    anim_time: float,
    unit_sprites: Optional[PixelUnitSpriteRenderer] = None,
) -> None:
    """Render the pixel-art enemy convoy formation, threat pulse, count pill, and HP bar."""
    convoy = controller.convoy
    alive_units = convoy.get_alive_units()
    total_units = len(convoy.units)
    if total_units == 0 or not alive_units:
        return

    sprites = _resolve_unit_sprites(unit_sprites)
    sx, sy = viewport.world_to_screen(*convoy.get_current_position(controller.maze_graph))
    rect = viewport.rect
    overlay = overlay_cache.acquire(rect.size, clear=True)
    pulse = 0.5 + 0.5 * math.sin(anim_time * 5.0)
    pygame.draw.circle(
        overlay,
        (239, 68, 68, int(36 + 32 * pulse)),
        (sx - rect.x, sy - rect.y),
        int(round(19 + 4 * pulse)),
    )
    surface.blit(overlay, rect.topleft)

    motion_dir = _convoy_motion_dir(controller, viewport)
    facing_left = bool(motion_dir is not None and motion_dir[0] < -0.15)
    lead_type = _dominant_enemy_type(alive_units)

    sprites.draw_convoy(
        surface,
        (sx, sy),
        lead_unit_type=lead_type,
        alive_count=len(alive_units),
        facing_left=facing_left,
        trail_dir=motion_dir,
        anim_time=anim_time,
    )

    cur_hp = sum(float(u.current_hp) for u in alive_units)
    max_hp = sum(float(u.max_hp) for u in convoy.units)
    hp_ratio = cur_hp / max_hp if max_hp > 0.0 else 0.0

    badge = draw_centered_pill(
        surface, f"CONVOY {len(alive_units)}/{total_units}", (sx, sy - 31),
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
    unit_sprites: Optional[PixelUnitSpriteRenderer] = None,
) -> None:
    """Render active GroundTransport pixel sprites (WALK, MOTO trail, and HALTED)."""
    sprites = _resolve_unit_sprites(unit_sprites)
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
        motion_dir = _ground_motion_dir(transport, elevated, viewport)
        facing_left = bool(motion_dir is not None and motion_dir[0] < -0.15)

        if transport.status == "HALTED":
            effects.draw_halted_alert_ring(overlay, local_pos)
            has_overlay = True
            if transport.mode == "MOTO":
                sprites.draw_moto(
                    surface, (sx, sy), facing_left=facing_left,
                    anim_time=effects.anim_time, halted=True,
                )
            else:
                sprites.draw_walking_soldier(
                    surface, (sx, sy), facing_left=facing_left,
                    anim_time=effects.anim_time, halted=True,
                )
            sprites.draw_halted_sign(surface, (sx, sy), anim_time=effects.anim_time)
            draw_centered_pill(
                surface, f"DETENIDO · {transport.operation_id}", (sx, sy - 26),
                theme.fonts.get(10, mono=True, bold=True),
                text_color=Palette.PRIMARY_FG, bg_color=Palette.AMBER,
                border_color=Palette.FOREGROUND, pad_x=6, pad_y=2, radius=5,
            )
        elif transport.mode == "MOTO":
            if motion_dir is not None:
                effects.draw_moto_trail(overlay, local_pos, motion_dir)
                has_overlay = True
            sprites.draw_moto(
                surface, (sx, sy), facing_left=facing_left,
                anim_time=effects.anim_time, halted=False,
            )
            draw_centered_pill(
                surface, f"{transport.operation_id} · moto ({pax})", (sx, sy - 24),
                theme.fonts.mono_sm, text_color=Palette.AMBER,
                bg_color=Palette.SURFACE, border_color=Palette.AMBER, radius=5,
            )
        else:
            sprites.draw_walking_soldier(
                surface, (sx, sy), facing_left=facing_left,
                anim_time=effects.anim_time, halted=False,
            )
            draw_centered_pill(
                surface, f"{transport.operation_id} · a pie", (sx, sy - 24),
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
    unit_sprites: Optional[PixelUnitSpriteRenderer] = None,
) -> None:
    """Render airborne pixel HelicopterTransport gunships with spinning rotors."""
    sprites = _resolve_unit_sprites(unit_sprites)
    elevated = controller.elevated_graph
    rect = viewport.rect
    overlay = overlay_cache.acquire(rect.size, clear=True)
    has_overlay = False

    for transport in controller.active_transports:
        if not isinstance(transport, HelicopterTransport):
            continue

        sx, sy = viewport.world_to_screen(*transport.current_coords)
        target_id = transport.current_target_id or transport.destination_id
        target_v = elevated.get_vertex(target_id) if target_id else None
        facing_left = False

        if target_v is not None:
            tx, ty = viewport.world_to_screen(*target_v.get_coords())
            facing_left = tx < sx - 4
            # Crisp pixel violet flight beacons toward current target.
            dx, dy = float(tx - sx), float(ty - sy)
            dist = math.hypot(dx, dy)
            if dist >= 10.0:
                ux, uy = dx / dist, dy / dist
                step = 14.0
                phase = (effects.anim_time * 42.0) % step
                d = phase
                while d < dist - 6.0:
                    bx = (int(round(sx + ux * d)) // 2) * 2
                    by = (int(round(sy + uy * d)) // 2) * 2
                    pygame.draw.rect(surface, (7, 11, 10), pygame.Rect(bx - 1, by - 1, 6, 6))
                    pygame.draw.rect(surface, Palette.VIOLET, pygame.Rect(bx, by, 4, 4))
                    d += step
            # Pixel landing target brackets around destination vertex.
            for sx_s, sy_s in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                cx, cy = tx + sx_s * 14, ty + sy_s * 14
                pygame.draw.line(surface, Palette.VIOLET, (cx, cy), (cx - sx_s * 5, cy), 2)
                pygame.draw.line(surface, Palette.VIOLET, (cx, cy), (cx, cy - sy_s * 5), 2)

        pygame.draw.circle(overlay, (167, 139, 250, 44), (sx - rect.x, sy - rect.y), 18)
        has_overlay = True
        sprites.draw_helicopter(
            surface, (sx, sy), facing_left=facing_left, anim_time=effects.anim_time
        )

        draw_badge(
            surface, f"x{len(transport.passengers)}", (sx + 15, sy - 10),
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
            surface, label, (sx, sy - 30), theme.fonts.get(10, mono=True, bold=True),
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
