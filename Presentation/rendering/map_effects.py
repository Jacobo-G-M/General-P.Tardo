"""Pure-UI tactical micro-animations layer for combat, routes, bridges, and units."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Dict, List, Optional, Tuple

import pygame

from Models.bridge import Bridge
from Presentation.rendering.draw_helpers import (
    AlphaOverlayCache,
    draw_arrowhead,
    draw_dashed_line,
)
from Presentation.theme import Palette, lerp_color
from Presentation.viewport import Viewport2D


@dataclass
class _CombatEffect:
    """Ephemeral visual-only projectile, laser tracer, or AoE shockwave."""

    kind: str  # "INFANTRY", "SNIPER", or "ARTILLERY"
    origin_world: Tuple[float, float]
    target_world: Tuple[float, float]
    elapsed: float
    duration: float


class TacticalEffectsLayer:
    """Encapsulates all pure-UI tactical micro-animations driven by ``update(dt)``.

    Monitors read-only domain timestamps and boolean flags (never mutating any
    Model or Business state) to trigger and render ephemeral visual feedback:
      1. Tower combat tracers (Infantry/Sniper laser + hit flash, Artillery
         projectile + expanding AoE shockwave ring).
      2. Marching-dashes animation for the enemy convoy's reactive route.
      3. Collapsed bridge pulse & emerald restore flash upon reconstruction.
      4. Motorcycle motion trail & pulsing amber alert ring for HALTED units.
      5. Continuous rotor rotation phase for airborne helicopters.
    """

    TRACER_DURATION_INFANTRY: float = 0.20
    TRACER_DURATION_SNIPER: float = 0.22
    TRACER_DURATION_ARTILLERY: float = 0.34
    BRIDGE_RESTORE_FLASH_DURATION: float = 0.60

    def __init__(self) -> None:
        """Initialize UI animation clock and read-only domain change trackers."""
        self._anim_time: float = 0.0
        self._bound_controller_id: Optional[int] = None
        self._last_attack_by_soldier: Dict[str, Optional[float]] = {}
        self._bridge_prev_enabled: Dict[str, bool] = {}
        self._bridge_restore_flash: Dict[str, float] = {}
        self._active_effects: List[_CombatEffect] = []

    @property
    def anim_time(self) -> float:
        """Return accumulated UI animation time in seconds."""
        return self._anim_time

    @property
    def active_effects(self) -> List[_CombatEffect]:
        """Return a shallow copy of currently playing combat visual effects."""
        return list(self._active_effects)

    def reset(self) -> None:
        """Clear all ephemeral effects and reset controller transition trackers."""
        self._bound_controller_id = None
        self._last_attack_by_soldier.clear()
        self._bridge_prev_enabled.clear()
        self._bridge_restore_flash.clear()
        self._active_effects.clear()

    def update(self, dt: float, controller: Optional[Any] = None) -> None:
        """Advance independent UI animation timers and decay ephemeral effects.

        Args:
            dt: Frame delta time in seconds (>= 0).
            controller: Optional SimulationController to poll for new attacks
                and bridge restorations.
        """
        delta = max(0.0, float(dt)) if math.isfinite(dt) else 0.0
        self._anim_time += delta

        remaining: List[_CombatEffect] = []
        for eff in self._active_effects:
            eff.elapsed += delta
            if eff.elapsed < eff.duration:
                remaining.append(eff)
        self._active_effects = remaining

        expired_bridges: List[str] = []
        for bid, rem in self._bridge_restore_flash.items():
            next_rem = rem - delta
            if next_rem <= 0.0:
                expired_bridges.append(bid)
            else:
                self._bridge_restore_flash[bid] = next_rem
        for bid in expired_bridges:
            self._bridge_restore_flash.pop(bid, None)

        if controller is not None:
            self.sync_from_controller(controller)

    def sync_from_controller(self, controller: Any) -> None:
        """Poll read-only soldier attack timestamps and bridge enabled flags."""
        ctrl_id = id(controller)
        is_first_bind = self._bound_controller_id != ctrl_id
        if is_first_bind:
            self.reset()
            self._bound_controller_id = ctrl_id

        elevated = controller.elevated_graph
        maze = controller.maze_graph
        convoy = controller.convoy

        # 1. Detect newly executed attacks from stationed tower soldiers.
        convoy_coords: Optional[Tuple[float, float]] = None
        for tower in elevated.get_active_towers():
            tower_coords = tower.get_coords()
            for soldier in tower.get_active_soldiers():
                sid = soldier.get_id()
                lat = soldier.last_attack_time
                prev_lat = self._last_attack_by_soldier.get(sid)

                if not is_first_bind and lat is not None and lat != prev_lat:
                    if convoy_coords is None:
                        convoy_coords = convoy.get_current_position(maze)
                    specialty = soldier.get_specialty()
                    if specialty == "ARTILLERY":
                        duration = self.TRACER_DURATION_ARTILLERY
                    elif specialty == "SNIPER":
                        duration = self.TRACER_DURATION_SNIPER
                    else:
                        duration = self.TRACER_DURATION_INFANTRY
                    self._active_effects.append(
                        _CombatEffect(
                            kind=specialty,
                            origin_world=(float(tower_coords[0]), float(tower_coords[1])),
                            target_world=(float(convoy_coords[0]), float(convoy_coords[1])),
                            elapsed=0.0,
                            duration=duration,
                        )
                    )
                self._last_attack_by_soldier[sid] = lat

        # 2. Detect bridge connectivity restoration (False -> True).
        for edge in elevated.edges_by_id.values():
            if not isinstance(edge, Bridge):
                continue
            bid = edge.get_id()
            enabled_now = bool(edge.enabled)
            was_enabled = self._bridge_prev_enabled.get(bid)
            if not is_first_bind and was_enabled is False and enabled_now:
                self._bridge_restore_flash[bid] = self.BRIDGE_RESTORE_FLASH_DURATION
            self._bridge_prev_enabled[bid] = enabled_now

    def get_bridge_restore_ratio(self, bridge_id: str) -> float:
        """Return remaining emerald flash intensity in [0.0, 1.0] for bridge_id."""
        rem = self._bridge_restore_flash.get(bridge_id, 0.0)
        if rem <= 0.0:
            return 0.0
        return max(0.0, min(1.0, rem / self.BRIDGE_RESTORE_FLASH_DURATION))

    def get_rotor_angle(self) -> float:
        """Return continuous helicopter rotor rotation angle in radians."""
        return self._anim_time * 15.0

    # -------------------------------------------------------------------------
    # Micro-Animation Drawing Methods
    # -------------------------------------------------------------------------

    def draw_convoy_marching_route(
        self,
        surface: pygame.Surface,
        viewport: Viewport2D,
        controller: Any,
    ) -> None:
        """Draw the convoy's active reactive route with animated marching dashes."""
        convoy = controller.convoy
        if convoy.is_defeated():
            return

        route, _ = controller.get_convoy_route_info()
        if len(route) < 2:
            return

        maze = controller.maze_graph
        points: List[Tuple[int, int]] = []
        if convoy.current_corridor is not None and convoy.target_vertex_id == route[1]:
            cx, cy = convoy.get_current_position(maze)
            points.append(viewport.world_to_screen(cx, cy))
            vertex_slice = route[1:]
        else:
            vertex_slice = route

        for vid in vertex_slice:
            vertex = maze.get_vertex(vid)
            if vertex is not None:
                points.append(viewport.world_to_screen(*vertex.get_coords()))

        if len(points) < 2:
            return

        dash_len = 10.0
        gap_len = 7.0
        phase = (self._anim_time * 38.0) % (dash_len + gap_len)

        for idx in range(len(points) - 1):
            p1, p2 = points[idx], points[idx + 1]
            draw_dashed_line(
                surface,
                Palette.DANGER,
                p1,
                p2,
                width=3,
                dash_len=dash_len,
                gap_len=gap_len,
                phase=phase,
            )
            seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            if seg_len >= 34.0:
                tip = (
                    p1[0] + (p2[0] - p1[0]) * 0.62,
                    p1[1] + (p2[1] - p1[1]) * 0.62,
                )
                draw_arrowhead(surface, Palette.DANGER, p1, tip, size=6.5)

    def draw_collapsed_bridge_pulse(
        self,
        surface: pygame.Surface,
        overlay: pygame.Surface,
        viewport_rect: pygame.Rect,
        p1: Tuple[int, int],
        p2: Tuple[int, int],
    ) -> None:
        """Render pulsing red danger halo and animated dashed edge for a collapsed bridge."""
        pulse = 0.5 + 0.5 * math.sin(self._anim_time * 6.5)
        pulse_color = lerp_color((165, 36, 36), Palette.DANGER, pulse)
        lp1 = (p1[0] - viewport_rect.x, p1[1] - viewport_rect.y)
        lp2 = (p2[0] - viewport_rect.x, p2[1] - viewport_rect.y)
        pygame.draw.line(
            overlay,
            (239, 68, 68, int(35 + 55 * pulse)),
            lp1,
            lp2,
            9,
        )
        draw_dashed_line(
            surface,
            pulse_color,
            p1,
            p2,
            width=3,
            dash_len=8.0,
            gap_len=6.0,
            phase=(self._anim_time * 18.0) % 14.0,
        )

    def draw_halted_alert_ring(
        self,
        overlay: pygame.Surface,
        local_center: Tuple[int, int],
    ) -> None:
        """Render an expanding translucent amber alert ring for HALTED units."""
        pulse = (self._anim_time * 1.4) % 1.0
        ring_r = int(round(12 + 16 * pulse))
        alpha = max(20, int(round(200 * (1.0 - pulse))))
        pygame.draw.circle(overlay, (255, 178, 36, alpha), local_center, ring_r, 2)
        pygame.draw.circle(overlay, (255, 178, 36, 45), local_center, 13)

    @staticmethod
    def draw_moto_trail(
        overlay: pygame.Surface,
        local_center: Tuple[int, int],
        motion_dir: Tuple[float, float],
    ) -> None:
        """Render a short fading amber speed trail behind a moving motorcycle."""
        lx, ly = local_center
        ux, uy = motion_dir
        for dist_px, alpha_v, rad in ((9, 150, 4), (17, 95, 3), (24, 50, 2)):
            tx = int(round(lx - ux * dist_px))
            ty = int(round(ly - uy * dist_px))
            pygame.draw.circle(overlay, (255, 178, 36, alpha_v), (tx, ty), rad)

    def draw_combat_effects(
        self,
        surface: pygame.Surface,
        viewport: Viewport2D,
        overlay_cache: AlphaOverlayCache,
    ) -> None:
        """Render all active tower tracers, impact flashes, and Artillery AoE rings."""
        if not self._active_effects:
            return

        rect = viewport.rect
        overlay = overlay_cache.acquire(rect.size, clear=True)

        for eff in self._active_effects:
            progress = max(0.0, min(1.0, eff.elapsed / max(1e-6, eff.duration)))
            fade = 1.0 - progress

            p1 = viewport.world_to_screen(*eff.origin_world)
            p2 = viewport.world_to_screen(*eff.target_world)
            lp1 = (p1[0] - rect.x, p1[1] - rect.y)
            lp2 = (p2[0] - rect.x, p2[1] - rect.y)

            if eff.kind == "ARTILLERY":
                proj_t = min(1.0, progress / 0.35)
                if progress < 0.45:
                    px = int(round(lp1[0] + (lp2[0] - lp1[0]) * proj_t))
                    py = int(round(lp1[1] + (lp2[1] - lp1[1]) * proj_t))
                    pygame.draw.line(
                        overlay,
                        (255, 178, 36, int(190 * (1.0 - progress / 0.45))),
                        lp1,
                        (px, py),
                        3,
                    )
                    pygame.draw.circle(overlay, (255, 240, 200, 230), (px, py), 4)

                if progress >= 0.25:
                    aoe_t = (progress - 0.25) / 0.75
                    aoe_fade = 1.0 - aoe_t
                    aoe_radius = max(8, int(round(10 + 34 * aoe_t)))
                    pygame.draw.circle(
                        overlay,
                        (255, 178, 36, int(70 * aoe_fade)),
                        lp2,
                        aoe_radius,
                    )
                    pygame.draw.circle(
                        overlay,
                        (239, 68, 68, int(220 * aoe_fade)),
                        lp2,
                        aoe_radius,
                        3,
                    )
                    pygame.draw.circle(
                        overlay,
                        (255, 224, 130, int(180 * aoe_fade)),
                        lp2,
                        max(4, int(round(aoe_radius * 0.55))),
                        2,
                    )
            elif eff.kind == "SNIPER":
                pygame.draw.line(
                    overlay,
                    (34, 211, 238, int(220 * fade)),
                    lp1,
                    lp2,
                    4,
                )
                pygame.draw.line(
                    overlay,
                    (237, 242, 236, int(255 * fade)),
                    lp1,
                    lp2,
                    2,
                )
                flash_r = max(3, int(round(11 * fade)))
                pygame.draw.circle(overlay, (34, 211, 238, int(190 * fade)), lp2, flash_r)
                pygame.draw.circle(
                    overlay,
                    (255, 255, 255, int(230 * fade)),
                    lp2,
                    max(2, flash_r // 2),
                )
            else:
                pygame.draw.line(
                    overlay,
                    (200, 240, 74, int(230 * fade)),
                    lp1,
                    lp2,
                    3,
                )
                pygame.draw.line(
                    overlay,
                    (237, 242, 236, int(200 * fade)),
                    lp1,
                    lp2,
                    1,
                )
                flash_r = max(2, int(round(8 * fade)))
                pygame.draw.circle(overlay, (200, 240, 74, int(210 * fade)), lp2, flash_r)

        surface.blit(overlay, rect.topleft)
