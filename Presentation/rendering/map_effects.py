"""Pure-UI tactical micro-animations layer for combat, routes, bridges, and units."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Dict, List, Optional, Tuple

import pygame

from Models.bridge import Bridge
from Presentation.rendering.draw_helpers import AlphaOverlayCache
from Presentation.theme import Palette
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

        step = 18.0
        phase = (self._anim_time * 36.0) % step

        for idx in range(len(points) - 1):
            p1, p2 = points[idx], points[idx + 1]
            dx, dy = float(p2[0] - p1[0]), float(p2[1] - p1[1])
            seg_len = math.hypot(dx, dy)
            if seg_len < 6.0:
                continue
            ux, uy = dx / seg_len, dy / seg_len
            nx, ny = -uy, ux

            # Crisp animated pixel red chevrons (>>) marching along the road center.
            d = phase
            while d < seg_len - 4.0:
                cx = p1[0] + ux * d
                cy = p1[1] + uy * d
                for bx_f, by_f, col in (
                    (cx + ux * 2.0, cy + uy * 2.0, (255, 198, 178)),
                    (cx, cy, Palette.DANGER),
                    (cx - ux * 2.0 + nx * 3.0, cy - uy * 2.0 + ny * 3.0, Palette.DANGER),
                    (cx - ux * 2.0 - nx * 3.0, cy - uy * 2.0 - ny * 3.0, Palette.DANGER),
                ):
                    bx = (int(round(bx_f)) // 2) * 2
                    by = (int(round(by_f)) // 2) * 2
                    pygame.draw.rect(surface, (6, 11, 10), pygame.Rect(bx - 1, by - 1, 4, 4))
                    pygame.draw.rect(surface, col, pygame.Rect(bx, by, 2, 2))
                d += step

    def draw_collapsed_bridge_pulse(
        self,
        surface: pygame.Surface,
        overlay: pygame.Surface,
        viewport_rect: pygame.Rect,
        p1: Tuple[int, int],
        p2: Tuple[int, int],
    ) -> None:
        """Render pulsing crimson glow halo on the alpha overlay for a collapsed bridge."""
        del surface
        pulse = 0.5 + 0.5 * math.sin(self._anim_time * 6.5)
        lp1 = (p1[0] - viewport_rect.x, p1[1] - viewport_rect.y)
        lp2 = (p2[0] - viewport_rect.x, p2[1] - viewport_rect.y)
        pygame.draw.line(
            overlay,
            (239, 68, 68, int(28 + 42 * pulse)),
            lp1,
            lp2,
            12,
        )

    def draw_halted_alert_ring(
        self,
        overlay: pygame.Surface,
        local_center: Tuple[int, int],
    ) -> None:
        """Render pulsing pixel-art amber corner alert brackets for HALTED units."""
        pulse = (self._anim_time * 1.5) % 1.0
        r = int(round(14 + 10 * pulse)) // 2 * 2
        alpha = max(35, int(round(220 * (1.0 - pulse))))
        lx, ly = (local_center[0] // 2) * 2, (local_center[1] // 2) * 2

        pygame.draw.rect(
            overlay, (255, 178, 36, 42), pygame.Rect(lx - 14, ly - 12, 28, 24)
        )
        col = (255, 178, 36, alpha)
        arm = 6
        for sx_s, sy_s in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            cx = lx + sx_s * r
            cy = ly + sy_s * r
            pygame.draw.rect(
                overlay, col, pygame.Rect(min(cx, cx - sx_s * arm), cy - 1, arm, 2)
            )
            pygame.draw.rect(
                overlay, col, pygame.Rect(cx - 1, min(cy, cy - sy_s * arm), 2, arm)
            )

    @staticmethod
    def draw_moto_trail(
        overlay: pygame.Surface,
        local_center: Tuple[int, int],
        motion_dir: Tuple[float, float],
    ) -> None:
        """Render crisp fading pixel dust/exhaust squares behind a moving motorcycle."""
        lx, ly = local_center
        ux, uy = motion_dir
        for dist_px, alpha_v, sz in ((10, 180, 4), (17, 125, 4), (24, 70, 2)):
            tx = (int(round(lx - ux * dist_px)) // 2) * 2
            ty = (int(round(ly - uy * dist_px)) // 2) * 2
            pygame.draw.rect(
                overlay, (255, 196, 88, alpha_v), pygame.Rect(tx - sz // 2, ty - sz // 2, sz, sz)
            )

    @staticmethod
    def _draw_pixel_beam(
        overlay: pygame.Surface,
        start: Tuple[int, int],
        end: Tuple[int, int],
        color_rgba: Tuple[int, int, int, int],
        core_rgba: Optional[Tuple[int, int, int, int]] = None,
        *,
        step: int = 4,
        block: int = 4,
    ) -> None:
        """Rasterize a crisp stepped pixel-art projectile beam between two points."""
        dx = float(end[0] - start[0])
        dy = float(end[1] - start[1])
        dist = math.hypot(dx, dy)
        if dist < 2.0:
            return
        steps = max(2, int(round(dist / max(2, step))))
        half = block // 2
        for i in range(steps + 1):
            t = i / steps
            bx = (int(round(start[0] + dx * t)) // 2) * 2
            by = (int(round(start[1] + dy * t)) // 2) * 2
            pygame.draw.rect(overlay, color_rgba, pygame.Rect(bx - half, by - half, block, block))
            if core_rgba is not None:
                pygame.draw.rect(overlay, core_rgba, pygame.Rect(bx - 1, by - 1, 2, 2))

    def draw_combat_effects(
        self,
        surface: pygame.Surface,
        viewport: Viewport2D,
        overlay_cache: AlphaOverlayCache,
    ) -> None:
        """Render all active pixel-art tower tracers, arcing shells, and AoE fireballs."""
        if not self._active_effects:
            return

        rect = viewport.rect
        overlay = overlay_cache.acquire(rect.size, clear=True)

        for eff in self._active_effects:
            progress = max(0.0, min(1.0, eff.elapsed / max(1e-6, eff.duration)))
            fade = 1.0 - progress

            p1 = viewport.world_to_screen(*eff.origin_world)
            p2 = viewport.world_to_screen(*eff.target_world)
            lp1 = (p1[0] - rect.x, p1[1] - rect.y - 8)
            lp2 = (p2[0] - rect.x, p2[1] - rect.y)

            if eff.kind == "ARTILLERY":
                proj_t = min(1.0, progress / 0.36)
                dist = math.hypot(lp2[0] - lp1[0], lp2[1] - lp1[1])
                arc_h = min(46.0, max(16.0, dist * 0.24))

                if progress < 0.42:
                    gx = lp1[0] + (lp2[0] - lp1[0]) * proj_t
                    gy = lp1[1] + (lp2[1] - lp1[1]) * proj_t
                    py_arc = gy - math.sin(proj_t * math.pi) * arc_h
                    # Ground shadow + 3 trailing pixel smoke puffs along arc.
                    pygame.draw.rect(
                        overlay, (6, 11, 10, 120),
                        pygame.Rect((int(gx) // 2) * 2 - 2, (int(gy) // 2) * 2, 6, 4),
                    )
                    for k in (1, 2, 3):
                        tk = max(0.0, proj_t - k * 0.08)
                        sx_p = (int(round(lp1[0] + (lp2[0] - lp1[0]) * tk)) // 2) * 2
                        sy_p = (int(round(lp1[1] + (lp2[1] - lp1[1]) * tk - math.sin(tk * math.pi) * arc_h)) // 2) * 2
                        pygame.draw.rect(
                            overlay, (255, 178, 36, max(40, 190 - k * 45)),
                            pygame.Rect(sx_p - 2, sy_p - 2, 4, 4),
                        )
                    # Crisp pixel mortar shell core.
                    sx_i, sy_i = (int(round(gx)) // 2) * 2, (int(round(py_arc)) // 2) * 2
                    pygame.draw.rect(overlay, (6, 11, 10, 255), pygame.Rect(sx_i - 4, sy_i - 4, 8, 8))
                    pygame.draw.rect(overlay, (255, 178, 36, 255), pygame.Rect(sx_i - 2, sy_i - 2, 6, 6))
                    pygame.draw.rect(overlay, (255, 250, 224, 255), pygame.Rect(sx_i, sy_i, 2, 2))

                if progress >= 0.28:
                    aoe_t = (progress - 0.28) / 0.72
                    aoe_fade = max(0.0, 1.0 - aoe_t)
                    aoe_r = max(8.0, 10.0 + 30.0 * aoe_t)
                    cx, cy = (lp2[0] // 2) * 2, (lp2[1] // 2) * 2

                    # Stepped 12-point pixel-art shockwave fireball ring.
                    pts_n = 12
                    for i in range(pts_n):
                        ang = (2.0 * math.pi * i) / pts_n + aoe_t * 0.35
                        bx = (int(round(cx + math.cos(ang) * aoe_r)) // 2) * 2
                        by = (int(round(cy + math.sin(ang) * aoe_r)) // 2) * 2
                        col = (239, 68, 68, int(230 * aoe_fade)) if (i % 2 == 0) else (255, 178, 36, int(220 * aoe_fade))
                        pygame.draw.rect(overlay, col, pygame.Rect(bx - 3, by - 3, 6, 6))
                    # Bright inner pixel blast cross.
                    core_s = max(4, int(round(14 * aoe_fade)) // 2 * 2)
                    pygame.draw.rect(
                        overlay, (255, 178, 36, int(190 * aoe_fade)),
                        pygame.Rect(cx - core_s // 2, cy - core_s // 2, core_s, core_s),
                    )
                    if aoe_t < 0.55:
                        inner = max(2, core_s // 2)
                        pygame.draw.rect(
                            overlay, (255, 250, 224, int(240 * (1.0 - aoe_t / 0.55))),
                            pygame.Rect(cx - inner // 2, cy - inner // 2, inner, inner),
                        )
            elif eff.kind == "SNIPER":
                self._draw_pixel_beam(
                    overlay,
                    lp1,
                    lp2,
                    (34, 211, 238, int(220 * fade)),
                    (237, 242, 236, int(255 * fade)),
                    step=4,
                    block=4,
                )
                cx, cy = (lp2[0] // 2) * 2, (lp2[1] // 2) * 2
                sp = max(4, int(round(10 * fade)) // 2 * 2)
                for dx_b, dy_b in ((0, 0), (-sp, 0), (sp, 0), (0, -sp), (0, sp)):
                    pygame.draw.rect(
                        overlay, (34, 211, 238, int(220 * fade)),
                        pygame.Rect(cx + dx_b - 2, cy + dy_b - 2, 4, 4),
                    )
                pygame.draw.rect(
                    overlay, (255, 255, 255, int(240 * fade)), pygame.Rect(cx - 2, cy - 2, 4, 4)
                )
            else:
                self._draw_pixel_beam(
                    overlay,
                    lp1,
                    lp2,
                    (200, 240, 74, int(225 * fade)),
                    (237, 242, 236, int(210 * fade)),
                    step=6,
                    block=4,
                )
                cx, cy = (lp2[0] // 2) * 2, (lp2[1] // 2) * 2
                sp = max(2, int(round(6 * fade)) // 2 * 2)
                for dx_b, dy_b in ((-sp, -sp), (sp, -sp), (-sp, sp), (sp, sp)):
                    pygame.draw.rect(
                        overlay, (200, 240, 74, int(220 * fade)),
                        pygame.Rect(cx + dx_b - 1, cy + dy_b - 1, 4, 4),
                    )
                pygame.draw.rect(
                    overlay, (255, 255, 255, int(230 * fade)), pygame.Rect(cx - 2, cy - 2, 4, 4)
                )

        surface.blit(overlay, rect.topleft)
