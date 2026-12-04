"""Layered 2D tactical map renderer orchestrating pixel-art graphs, units, and effects."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Sequence, Set, Tuple

import pygame

from Models.bridge import Bridge
from Presentation.rendering.draw_helpers import (
    AlphaOverlayCache,
    draw_centered_pill,
    draw_close_x_icon,
    draw_dashed_circle,
)
from Presentation.rendering.map_effects import TacticalEffectsLayer
from Presentation.rendering.map_entities import (
    draw_convoy_entity,
    draw_dashboard_hud_overlays,
    draw_ground_transports,
    draw_helicopter_transports,
    draw_planning_hud_overlays,
)
from Presentation.rendering.pixel_assets import (
    PixelNodeSpriteRenderer,
    PixelTowerSpriteRenderer,
    PixelUnitSpriteRenderer,
)
from Presentation.rendering.pixel_roads import PixelWorldMapRenderer
from Presentation.theme import Palette, Theme, lerp_color
from Presentation.viewport import Viewport2D
from Presentation.widgets import draw_panel, draw_progress_bar


class TacticalMapRenderer:
    """Layered 2D pixel-art renderer for G_M, G_E, T_E, dynamic units, and overlays.

    Orchestrates seven strictly ordered layers while delegating cached pixel
    terrain/roads/bridges to ``PixelWorldMapRenderer``, cached animated sprites
    to ``Presentation.rendering.pixel_assets``, micro-animations to
    ``TacticalEffectsLayer``, and dynamic units/HUD overlays to
    ``Presentation.rendering.map_entities``. Contains zero graph algorithms or
    domain mutations.
    """

    def __init__(self) -> None:
        """Initialize shared alpha overlay cache, pixel sprite atlases, and FX layer."""
        self._overlay_cache: AlphaOverlayCache = AlphaOverlayCache()
        self.effects: TacticalEffectsLayer = TacticalEffectsLayer()
        self._pixel_world: PixelWorldMapRenderer = PixelWorldMapRenderer()
        self._pixel_nodes: PixelNodeSpriteRenderer = PixelNodeSpriteRenderer()
        self._pixel_towers: PixelTowerSpriteRenderer = PixelTowerSpriteRenderer()
        self._pixel_units: PixelUnitSpriteRenderer = PixelUnitSpriteRenderer()

    def reset_animations(self) -> None:
        """Clear all ephemeral combat and bridge visual effects."""
        self.effects.reset()

    def update(self, dt: float, controller: Optional[Any] = None) -> None:
        """Advance pure-UI animation timers and poll read-only visual triggers."""
        self.effects.update(dt, controller=controller)

    def pick_entity(
        self,
        screen_pos: Tuple[int, int],
        controller: Optional[Any],
        viewport: Optional[Viewport2D],
    ) -> Optional[Tuple[str, str]]:
        """Delegate screen-space entity hit-testing to Viewport2D."""
        if controller is None or viewport is None:
            return None
        return viewport.pick_entity(
            screen_pos, controller.elevated_graph, controller.maze_graph
        )

    def draw(
        self,
        surface: pygame.Surface,
        viewport: Viewport2D,
        theme: Theme,
        controller: Optional[Any],
        *,
        show_mst: bool = False,
        show_coverage: bool = False,
        show_ranges: bool = False,
        show_surveillance: Optional[bool] = None,
        show_grid: bool = True,
        planning_mode: bool = False,
        selected_entity: Optional[Tuple[str, str]] = None,
        preview_route: Optional[Sequence[str]] = None,
        preview_air: Optional[Tuple[str, str]] = None,
        ground_preview: Optional[Sequence[str]] = None,
        air_preview: Optional[Tuple[str, str]] = None,
    ) -> None:
        """Render the complete multi-layer pixel-art tactical map clipped to viewport.rect."""
        rect = viewport.rect
        if rect.width <= 0 or rect.height <= 0:
            return

        effective_route = preview_route if preview_route is not None else ground_preview
        effective_air = preview_air if preview_air is not None else air_preview
        effective_surv = show_coverage if show_surveillance is None else bool(show_surveillance)

        prev_clip = surface.get_clip()
        surface.set_clip(rect)
        try:
            # Layer 0: Seamless pixel-art dark tactical terrain & subtle grid.
            self._pixel_world.draw_backdrop(
                surface,
                rect,
                show_grid=show_grid,
                pan_offset=viewport.pan_offset,
            )

            if controller is None:
                msg = theme.fonts.body.render(
                    "Sin escenario cargado — selecciona un archivo JSON.",
                    True, Palette.MUTED_TEXT,
                )
                surface.blit(msg, msg.get_rect(center=rect.center))
                return

            self.effects.sync_from_controller(controller)

            # Layer 1: Translucent spatial radii (R_v surveillance & R_ef ranges).
            overlay = self._overlay_cache.acquire(rect.size, clear=True)
            if effective_surv:
                self._draw_surveillance_radii(overlay, viewport, controller, selected_entity)
            self._draw_weapon_ranges(
                overlay, surface, viewport, theme, controller,
                show_all=show_ranges, selected_entity=selected_entity,
            )
            surface.blit(overlay, rect.topleft)

            # Layer 2: Maze graph G_M (pixel armored roads colored by danger + portals).
            self._draw_maze_layer(
                surface, viewport, theme, controller,
                show_coverage=show_coverage, planning_mode=planning_mode,
                selected_entity=selected_entity,
            )

            # Layer 3: Animated marching pixel chevrons for reactive convoy route.
            if not planning_mode:
                self.effects.draw_convoy_marching_route(surface, viewport, controller)

            # Layer 4: Elevated graph G_E, MST T_E, dynamic pixel bridges & previews.
            mst_edge_pills, bridge_cards = self._draw_elevated_edges_layer(
                surface, viewport, theme, controller,
                show_mst=show_mst, planning_mode=planning_mode,
                selected_entity=selected_entity,
            )
            if effective_route:
                self._draw_route_preview(surface, viewport, controller.elevated_graph, effective_route)
            if effective_air:
                self._draw_air_preview(surface, viewport, controller.elevated_graph, effective_air)
            self._draw_elevated_edge_labels(
                surface, theme,
                mst_edge_pills=mst_edge_pills,
                bridge_cards=bridge_cards,
                planning_mode=planning_mode,
                show_mst=show_mst,
            )
            self._draw_elevated_vertices_layer(
                surface, viewport, theme, controller,
                planning_mode=planning_mode, selected_entity=selected_entity,
            )

            # Layer 5: Dynamic pixel-art entities and combat micro-animations.
            if not planning_mode:
                draw_convoy_entity(
                    surface, viewport, theme, controller,
                    self._overlay_cache, self.effects.anim_time,
                    unit_sprites=self._pixel_units,
                )
                draw_ground_transports(
                    surface, viewport, theme, controller,
                    self._overlay_cache, self.effects,
                    unit_sprites=self._pixel_units,
                )
                draw_helicopter_transports(
                    surface, viewport, theme, controller,
                    self._overlay_cache, self.effects,
                    unit_sprites=self._pixel_units,
                )
                self.effects.draw_combat_effects(surface, viewport, self._overlay_cache)

            # Layer 6: Banani corner HUD badges and tactical legend.
            if planning_mode:
                draw_planning_hud_overlays(surface, viewport, theme, controller)
            else:
                draw_dashboard_hud_overlays(surface, viewport, theme, controller)
        finally:
            surface.set_clip(prev_clip)

        pygame.draw.rect(
            surface, Palette.BORDER, rect, width=1, border_radius=theme.layout.RADIUS_LG
        )

    # -------------------------------------------------------------------------
    # Layer 1: Spatial Radii (R_v Surveillance & R_ef Weapon Ranges)
    # -------------------------------------------------------------------------

    def _draw_surveillance_radii(
        self,
        overlay: pygame.Surface,
        viewport: Viewport2D,
        controller: Any,
        selected_entity: Optional[Tuple[str, str]],
    ) -> None:
        """Render translucent emerald R_v surveillance circles for active towers."""
        rect = viewport.rect
        for tower in controller.elevated_graph.get_active_towers():
            radius_px = viewport.world_radius_to_pixels(
                float(getattr(tower, "surveillance_radius", 0.0))
            )
            if radius_px <= 1:
                continue
            sx, sy = viewport.world_to_screen(*tower.get_coords())
            local_center = (sx - rect.x, sy - rect.y)
            is_sel = self._is_selected(
                selected_entity, {"ELEVATED_VERTEX", "TOWER", "VERTEX"}, tower.get_id()
            )
            fill = (200, 240, 74, 28) if is_sel else Palette.SURVEILLANCE_FILL
            stroke = Palette.PRIMARY if is_sel else Palette.EMERALD
            pygame.draw.circle(overlay, fill, local_center, radius_px)
            draw_dashed_circle(
                overlay, (*stroke, 140 if is_sel else 115), local_center,
                radius_px, width=2 if is_sel else 1, dash_px=8.0, gap_px=6.0,
            )

    def _draw_weapon_ranges(
        self,
        overlay: pygame.Surface,
        surface: pygame.Surface,
        viewport: Viewport2D,
        theme: Theme,
        controller: Any,
        *,
        show_all: bool,
        selected_entity: Optional[Tuple[str, str]],
    ) -> None:
        """Render effective weapon ranges R_ef computed by Soldier.get_effective_range."""
        rect = viewport.rect
        beta = float(controller.config.beta)

        for tower in controller.elevated_graph.get_active_towers():
            is_sel = self._is_selected(
                selected_entity, {"ELEVATED_VERTEX", "TOWER", "VERTEX"}, tower.get_id()
            )
            if not show_all and not is_sel:
                continue

            soldiers = tower.get_active_soldiers()
            sx, sy = viewport.world_to_screen(*tower.get_coords())
            local_center = (sx - rect.x, sy - rect.y)

            if not soldiers:
                if is_sel:
                    rv_px = viewport.world_radius_to_pixels(
                        float(getattr(tower, "surveillance_radius", 0.0))
                    )
                    if rv_px > 1:
                        draw_dashed_circle(
                            overlay, (*Palette.PRIMARY, 110), local_center, rv_px, width=1
                        )
                continue

            tower_z = float(tower.get_height())
            ranges_by_px: Dict[int, Tuple[float, str]] = {}
            for soldier in soldiers:
                r_ef = float(soldier.get_effective_range(beta, tower_z))
                r_px = viewport.world_radius_to_pixels(r_ef)
                if r_px > 1:
                    ranges_by_px[r_px] = (r_ef, soldier.get_specialty())

            for r_px in sorted(ranges_by_px.keys(), reverse=True):
                r_ef, spec = ranges_by_px[r_px]
                if spec == "ARTILLERY":
                    ring_rgb, fill_rgba = Palette.AMBER, (255, 178, 36, 22)
                elif spec == "SNIPER":
                    ring_rgb, fill_rgba = Palette.PRIMARY, (200, 240, 74, 20)
                else:
                    ring_rgb, fill_rgba = Palette.CYAN, Palette.RANGE_FILL

                pygame.draw.circle(overlay, fill_rgba, local_center, r_px)
                draw_dashed_circle(
                    overlay, (*ring_rgb, 175 if is_sel else 120), local_center,
                    r_px, width=2 if is_sel else 1, dash_px=7.0, gap_px=5.0,
                )
                if is_sel:
                    lx = sx + int(round(r_px * 0.68))
                    ly = sy - int(round(r_px * 0.68))
                    if rect.collidepoint(lx, ly):
                        draw_centered_pill(
                            surface, f"R_ef={r_ef:.1f}", (lx, ly), theme.fonts.mono_sm,
                            text_color=ring_rgb, bg_color=Palette.SURFACE,
                            border_color=ring_rgb, pad_x=5, pad_y=1, radius=5,
                        )

    # -------------------------------------------------------------------------
    # Layer 2: Maze Graph G_M (Pixel Armored Corridors & Maze Portals)
    # -------------------------------------------------------------------------

    def _draw_maze_layer(
        self,
        surface: pygame.Surface,
        viewport: Viewport2D,
        theme: Theme,
        controller: Any,
        *,
        show_coverage: bool,
        planning_mode: bool,
        selected_entity: Optional[Tuple[str, str]],
    ) -> None:
        """Render G_M pixel armored convoy roads and entry/exit/junction tiles."""
        maze = controller.maze_graph
        covered_ids: Set[str] = set(controller.planning_summary.get("covered_corridor_ids", []))

        # Pass 1: Draw all armored pixel corridor road strips.
        corridor_labels = []
        for corridor in maze.edges_by_id.values():
            cid = corridor.get_id()
            u_id, v_id = corridor.get_endpoints()
            u_v, v_v = maze.get_vertex(u_id), maze.get_vertex(v_id)
            if u_v is None or v_v is None:
                continue

            p1 = viewport.world_to_screen(*u_v.get_coords())
            p2 = viewport.world_to_screen(*v_v.get_coords())
            is_cov = cid in covered_ids
            is_sel = self._is_selected(selected_entity, {"CORRIDOR", "MAZE_EDGE"}, cid)

            self._pixel_world.draw_corridor(
                surface,
                p1,
                p2,
                danger_norm=self._normalize_danger(corridor),
                planning_mode=planning_mode,
                show_coverage=show_coverage,
                is_covered=is_cov,
                is_selected=is_sel,
            )
            corridor_labels.append((corridor, p1, p2, is_cov, is_sel))

        # Pass 2: Draw pixel roundabouts and ENTRY/EXIT bunker gates seamlessly over joins.
        for vertex in maze.vertices_by_id.values():
            vid = vertex.get_id()
            sx, sy = viewport.world_to_screen(*vertex.get_coords())
            is_sel = self._is_selected(selected_entity, {"MAZE_VERTEX"}, vid)

            if vertex.is_entry():
                self._pixel_nodes.draw_maze_entry(
                    surface, (sx, sy), anim_time=self.effects.anim_time, selected=is_sel
                )
                draw_centered_pill(
                    surface, "< ENTRY", (sx, sy + 24), theme.fonts.get(11, mono=True, bold=True),
                    text_color=Palette.FOREGROUND, bg_color=Palette.SURFACE,
                    border_color=Palette.PRIMARY if is_sel else Palette.BORDER_STRONG,
                    pad_x=7, pad_y=3, radius=5,
                )
            elif vertex.is_exit():
                self._pixel_nodes.draw_maze_exit(
                    surface, (sx, sy), anim_time=self.effects.anim_time, selected=is_sel
                )
                draw_centered_pill(
                    surface, "EXIT >", (sx, sy + 24), theme.fonts.get(11, mono=True, bold=True),
                    text_color=Palette.FOREGROUND, bg_color=Palette.DANGER,
                    border_color=Palette.PRIMARY if is_sel else Palette.DANGER,
                    pad_x=7, pad_y=3, radius=5,
                )
            else:
                self._pixel_nodes.draw_maze_junction(surface, (sx, sy), selected=is_sel)
                if is_sel or planning_mode:
                    lbl = theme.fonts.mono_sm.render(vid, True, Palette.MUTED_TEXT)
                    surface.blit(lbl, (sx - lbl.get_width() // 2, sy + 15))

        # Pass 3: Draw corridor midpoint weight/length pills and coverage markers on top.
        for corridor, p1, p2, is_cov, is_sel in corridor_labels:
            cid = corridor.get_id()
            mid_x, mid_y = (p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2
            if show_coverage and is_cov:
                pygame.draw.rect(surface, (7, 11, 10), pygame.Rect(mid_x - 4, mid_y - 4, 8, 8))
                pygame.draw.rect(surface, Palette.AMBER, pygame.Rect(mid_x - 3, mid_y - 3, 6, 6))

            if planning_mode:
                if is_sel:
                    lbl = f"{cid} · {corridor.length:.0f}m"
                    draw_centered_pill(
                        surface, lbl, (mid_x, mid_y + 18), theme.fonts.mono_sm,
                        text_color=Palette.PRIMARY, bg_color=Palette.SURFACE,
                        border_color=Palette.PRIMARY, radius=6,
                    )
                else:
                    p_brd = Palette.EMERALD if (show_coverage and is_cov) else Palette.BORDER
                    p_txt = Palette.FOREGROUND if (show_coverage and is_cov) else Palette.MUTED_TEXT
                    draw_centered_pill(
                        surface, f"{corridor.length:.0f}m", (mid_x, mid_y + 17),
                        theme.fonts.get(10, mono=True), text_color=p_txt,
                        bg_color=Palette.SURFACE, border_color=p_brd,
                        pad_x=5, pad_y=1, radius=6,
                    )
            else:
                lbl = f"w={corridor.current_weight:.1f}"
                p_brd = Palette.PRIMARY if is_sel else (58, 74, 68)
                p_txt = Palette.PRIMARY if is_sel else Palette.FOREGROUND
                draw_centered_pill(
                    surface, lbl, (mid_x, mid_y + 17), theme.fonts.mono_sm,
                    text_color=p_txt, bg_color=Palette.SURFACE,
                    border_color=p_brd, pad_x=5, pad_y=2, radius=7,
                )

    # -------------------------------------------------------------------------
    # Layer 4: Elevated Graph G_E, MST T_E, Dynamic Pixel Bridges & Previews
    # -------------------------------------------------------------------------

    def _draw_elevated_edges_layer(
        self,
        surface: pygame.Surface,
        viewport: Viewport2D,
        theme: Theme,
        controller: Any,
        *,
        show_mst: bool,
        planning_mode: bool,
        selected_entity: Optional[Tuple[str, str]],
    ) -> Tuple[list, list]:
        """Render G_E pixel catwalks, MST skyways, and bridges; return deferred labels."""
        del theme
        elevated = controller.elevated_graph
        mst_ids: Set[str] = (
            set(controller.mst_tree.edges_by_id.keys()) if controller.mst_tree is not None else set()
        )
        rect = viewport.rect
        overlay = self._overlay_cache.acquire(rect.size, clear=True)
        has_overlay = False

        regular_edges = [e for e in elevated.edges_by_id.values() if not isinstance(e, Bridge)]
        bridge_edges = [e for e in elevated.edges_by_id.values() if isinstance(e, Bridge)]

        # Regular elevated paths (catwalks / MST energy walkways / moto ramps).
        mst_edge_pills = []
        for edge in regular_edges:
            u_id, v_id = edge.get_endpoints()
            u_v, v_v = elevated.get_vertex(u_id), elevated.get_vertex(v_id)
            if u_v is None or v_v is None:
                continue
            p1, p2 = viewport.world_to_screen(*u_v.get_coords()), viewport.world_to_screen(*v_v.get_coords())
            in_mst = edge.get_id() in mst_ids

            if show_mst and in_mst:
                style = "MST"
                if edge.walk_time is not None:
                    mid = ((p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2)
                    mst_edge_pills.append((mid, f"{edge.walk_time:.1f}s"))
            elif planning_mode and show_mst:
                style = "DIM"
            elif edge.walk_time is None:
                style = "MOTO_ONLY"
            else:
                style = "NORMAL"

            self._pixel_world.draw_elevated_path(surface, p1, p2, style=style)

        # Dynamic bridges (pixel truss bridges with abutments, cracks, or broken stumps).
        bridge_cards = []
        for bridge in bridge_edges:
            bid = bridge.get_id()
            u_id, v_id = bridge.get_endpoints()
            u_v, v_v = elevated.get_vertex(u_id), elevated.get_vertex(v_id)
            if u_v is None or v_v is None:
                continue
            p1, p2 = viewport.world_to_screen(*u_v.get_coords()), viewport.world_to_screen(*v_v.get_coords())
            mid = ((p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2)
            in_mst = bid in mst_ids
            is_sel = self._is_selected(selected_entity, {"BRIDGE", "ELEVATED_EDGE", "EDGE"}, bid)

            restore_ratio = self.effects.get_bridge_restore_ratio(bid)
            rebuild_progress = 0.0
            if not bridge.enabled:
                rem = max(0.0, float(bridge.rebuild_timer))
                rebuild_progress = max(
                    0.0, min(1.0, 1.0 - (rem / max(1e-6, float(bridge.rebuild_time))))
                )
                self.effects.draw_collapsed_bridge_pulse(surface, overlay, rect, p1, p2)
                has_overlay = True
            elif restore_ratio > 0.0:
                pygame.draw.line(
                    overlay, (16, 185, 129, int(170 * restore_ratio)),
                    (p1[0] - rect.x, p1[1] - rect.y), (p2[0] - rect.x, p2[1] - rect.y), 14,
                )
                has_overlay = True

            self._pixel_world.draw_bridge(
                surface,
                p1,
                p2,
                enabled=bool(bridge.enabled),
                current_resistance=int(bridge.current_resistance),
                max_resistance=int(bridge.max_resistance),
                in_mst=in_mst,
                show_mst=show_mst,
                is_selected=is_sel,
                restored=restore_ratio > 0.0,
                anim_time=self.effects.anim_time,
                rebuild_progress=rebuild_progress,
            )
            bridge_cards.append((bridge, mid, in_mst, is_sel, restore_ratio > 0.0))

        if has_overlay:
            surface.blit(overlay, rect.topleft)

        return mst_edge_pills, bridge_cards

    def _draw_elevated_edge_labels(
        self,
        surface: pygame.Surface,
        theme: Theme,
        *,
        mst_edge_pills: list,
        bridge_cards: list,
        planning_mode: bool,
        show_mst: bool,
    ) -> None:
        """Draw MST edge time pills and bridge badges cleanly above route previews."""
        for mid, txt in mst_edge_pills:
            draw_centered_pill(
                surface, txt, mid,
                theme.fonts.get(11, mono=True, bold=True),
                text_color=Palette.PRIMARY_FG if planning_mode else Palette.EMERALD,
                bg_color=Palette.EMERALD if planning_mode else Palette.SURFACE,
                border_color=Palette.EMERALD, radius=8,
            )

        for bridge, mid, in_mst, is_sel, restored in bridge_cards:
            if not bridge.enabled:
                self._draw_collapsed_bridge_card(surface, theme, bridge, mid, is_sel=is_sel)
            elif planning_mode and show_mst and in_mst and bridge.walk_time is not None:
                bid = bridge.get_id()
                b_lbl = f"{bridge.walk_time:.1f}s · {bid}" if is_sel else f"{bridge.walk_time:.1f}s"
                draw_centered_pill(
                    surface, b_lbl, mid,
                    theme.fonts.get(11, mono=True, bold=True),
                    text_color=Palette.PRIMARY_FG, bg_color=Palette.EMERALD,
                    border_color=Palette.PRIMARY if is_sel else Palette.EMERALD, radius=8,
                )
            else:
                self._draw_bridge_badge(
                    surface, theme, bridge, mid, is_sel=is_sel, restored=restored
                )

    def _draw_bridge_badge(
        self,
        surface: pygame.Surface,
        theme: Theme,
        bridge: Bridge,
        center: Tuple[int, int],
        *,
        is_sel: bool,
        restored: bool,
    ) -> None:
        """Draw Banani bridge midpoint pill with resistance pips and bridge ID."""
        cur, mx = int(bridge.current_resistance), int(bridge.max_resistance)
        accent = Palette.EMERALD if restored else (Palette.AMBER if cur == 1 else Palette.CYAN)
        text_surf = theme.fonts.mono_sm.render(f"{cur}/{mx} {bridge.get_id()}", True, accent)
        dots = min(mx, 4)
        dots_w = dots * 8 + 4
        w = dots_w + text_surf.get_width() + 12
        h = max(18, text_surf.get_height() + 6)
        box = pygame.Rect(center[0] - w // 2, center[1] - h // 2, w, h)

        draw_panel(
            surface, box,
            bg_color=Palette.EMERALD_SOFT if restored else Palette.SURFACE,
            border_color=Palette.PRIMARY if is_sel else accent, radius=5,
        )
        dx = box.x + 9
        for idx in range(dots):
            pygame.draw.circle(surface, accent if idx < cur else Palette.MUTED_TEXT, (dx, box.centery), 3, 0 if idx < cur else 1)
            dx += 8
        surface.blit(text_surf, (box.x + 6 + dots_w, box.centery - text_surf.get_height() // 2))

    def _draw_collapsed_bridge_card(
        self,
        surface: pygame.Surface,
        theme: Theme,
        bridge: Bridge,
        center: Tuple[int, int],
        *,
        is_sel: bool,
    ) -> None:
        """Draw Banani collapsed bridge card with live reconstruction bar."""
        remaining = max(0.0, float(bridge.rebuild_timer))
        progress = max(0.0, min(1.0, 1.0 - (remaining / max(1e-6, float(bridge.rebuild_time)))))
        label = theme.fonts.get(10, mono=True, bold=True).render(
            f"COLAPSADO {remaining:.1f}s", True, Palette.DANGER
        )
        w = max(116, label.get_width() + 26)
        box = pygame.Rect(center[0] - w // 2, center[1] - 15, w, 30)
        draw_panel(
            surface, box, bg_color=Palette.DANGER_SOFT,
            border_color=Palette.PRIMARY if is_sel else Palette.DANGER,
            border_width=2 if is_sel else 1, radius=6,
        )
        draw_close_x_icon(surface, (box.x + 9, box.y + 9), Palette.DANGER)
        surface.blit(label, (box.x + 17, box.y + 3))
        draw_progress_bar(
            surface, pygame.Rect(box.x + 7, box.bottom - 9, box.width - 14, 5), progress,
            fill_color=lerp_color(Palette.DANGER, Palette.AMBER, progress),
            track_color=Palette.BACKGROUND, border_color=(110, 38, 42), radius=2,
        )

    def _draw_route_preview(
        self, surface: pygame.Surface, viewport: Viewport2D, elevated: Any, route: Sequence[str]
    ) -> None:
        """Draw animated lime pixel chevron preview of a pending Dijkstra ground route."""
        pts = [
            viewport.world_to_screen(*v.get_coords())
            for vid in route if (v := elevated.get_vertex(vid)) is not None
        ]
        self._pixel_world.draw_pixel_route_preview(
            surface, pts, anim_time=self.effects.anim_time
        )

    def _draw_air_preview(
        self, surface: pygame.Surface, viewport: Viewport2D, elevated: Any, air: Tuple[str, str]
    ) -> None:
        """Draw animated violet pixel flight beacon preview for a pending helicopter flight."""
        src_v, dst_v = elevated.get_vertex(air[0]), elevated.get_vertex(air[1])
        if src_v is None or dst_v is None:
            return
        p1, p2 = viewport.world_to_screen(*src_v.get_coords()), viewport.world_to_screen(*dst_v.get_coords())
        self._pixel_world.draw_pixel_air_preview(
            surface, p1, p2, anim_time=self.effects.anim_time
        )

    def _draw_selection_brackets(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        radius: int,
    ) -> None:
        """Draw crisp pulsing pixel-art acid-lime selection corner brackets."""
        pulse = int(round(2.0 * math.sin(self.effects.anim_time * 5.5)))
        r = radius + pulse
        sx, sy = center
        arm = 7
        for dx_s, dy_s in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            cx = sx + dx_s * r
            cy = sy + dy_s * r
            pygame.draw.line(surface, Palette.PRIMARY, (cx, cy), (cx - dx_s * arm, cy), 2)
            pygame.draw.line(surface, Palette.PRIMARY, (cx, cy), (cx, cy - dy_s * arm), 2)

    def _draw_elevated_vertices_layer(
        self,
        surface: pygame.Surface,
        viewport: Viewport2D,
        theme: Theme,
        controller: Any,
        *,
        planning_mode: bool,
        selected_entity: Optional[Tuple[str, str]],
    ) -> None:
        """Render pixel-art BASE HQ, Towers, Helipads, Transit hubs, and Candidates."""
        elevated = controller.elevated_graph
        active_towers = {t.get_id() for t in elevated.get_active_towers()}

        # Compute convoy screen position once so armed pixel turrets track it smoothly.
        convoy_screen: Optional[Tuple[int, int]] = None
        if not planning_mode and controller.convoy.get_alive_units():
            cx_w, cy_w = controller.convoy.get_current_position(controller.maze_graph)
            convoy_screen = viewport.world_to_screen(cx_w, cy_w)

        active_shots = self.effects.active_effects

        for vertex in elevated.vertices_by_id.values():
            vid = vertex.get_id()
            sx, sy = viewport.world_to_screen(*vertex.get_coords())
            pos_type = vertex.pos_type
            is_sel = self._is_selected(
                selected_entity, {"ELEVATED_VERTEX", "TOWER", "BASE", "VERTEX"}, vid
            )

            if pos_type == "BASE":
                if is_sel:
                    self._draw_selection_brackets(surface, (sx, sy - 2), radius=24)
                self._pixel_nodes.draw_base(
                    surface, (sx, sy), anim_time=self.effects.anim_time, selected=is_sel
                )
                cnt = len(vertex.stationed_soldiers)
                draw_centered_pill(
                    surface, "BASE" if (planning_mode and cnt == 0) else f"BASE · {cnt} sold.",
                    (sx, sy - 31), theme.fonts.get(11, mono=True, bold=True),
                    text_color=Palette.CYAN, bg_color=Palette.SURFACE,
                    border_color=Palette.PRIMARY if is_sel else Palette.CYAN, pad_x=7, pad_y=3,
                )
            elif vid in active_towers or pos_type == "TOWER":
                if is_sel:
                    self._draw_selection_brackets(surface, (sx, sy - 3), radius=22)

                stationed_list = list(vertex.stationed_soldiers)
                stationed = len(stationed_list)
                max_cap = int(getattr(vertex, "max_capacity", 3))
                reserved = int(getattr(vertex, "reserved_slots", 0))

                vx_w, vy_w = vertex.get_coords()
                is_firing = any(
                    eff.elapsed < 0.14
                    and abs(eff.origin_world[0] - vx_w) < 1e-4
                    and abs(eff.origin_world[1] - vy_w) < 1e-4
                    for eff in active_shots
                )
                self._pixel_towers.draw_tower(
                    surface,
                    (sx, sy),
                    anim_time=self.effects.anim_time,
                    stationed_soldiers=stationed_list,
                    reserved_slots=reserved,
                    planning_mode=planning_mode,
                    selected=is_sel,
                    target_screen_pos=convoy_screen,
                    is_firing=is_firing,
                )

                if not planning_mode:
                    px0 = sx - (max_cap * 9 - 3) // 2
                    for idx in range(max_cap):
                        col = (
                            Palette.PRIMARY if idx < stationed
                            else (Palette.AMBER if idx < stationed + reserved else Palette.BORDER_STRONG)
                        )
                        pygame.draw.rect(surface, col, pygame.Rect(px0 + idx * 9, sy + 16, 6, 4), border_radius=1)

                if planning_mode:
                    lbl = vid
                    p_bg = Palette.SURFACE_ALT if is_sel else Palette.EMERALD
                    p_fg = Palette.PRIMARY if is_sel else Palette.PRIMARY_FG
                    p_brd = Palette.PRIMARY if is_sel else Palette.FOREGROUND
                else:
                    lbl = f"{vid} · {stationed}/{max_cap}" + (f" · {reserved} res." if reserved > 0 else "")
                    p_bg = Palette.SURFACE_ALT
                    p_fg = Palette.PRIMARY if (stationed > 0 or is_sel) else Palette.EMERALD
                    p_brd = p_fg

                draw_centered_pill(
                    surface, lbl, (sx, sy - 31), theme.fonts.get(11, mono=True, bold=True),
                    text_color=p_fg, bg_color=p_bg, border_color=p_brd, pad_x=7, pad_y=3,
                )
            elif pos_type == "HELIPAD":
                if is_sel:
                    self._draw_selection_brackets(surface, (sx, sy), radius=20)
                self._pixel_nodes.draw_helipad(
                    surface, (sx, sy), anim_time=self.effects.anim_time, selected=is_sel
                )
                draw_centered_pill(
                    surface, vid, (sx, sy + 24), theme.fonts.mono_sm,
                    text_color=Palette.VIOLET if is_sel else Palette.MUTED_TEXT,
                    bg_color=Palette.SURFACE,
                    border_color=Palette.PRIMARY if is_sel else Palette.BORDER,
                    pad_x=5, pad_y=1, radius=4,
                )
            elif pos_type == "TOWER_CANDIDATE":
                if is_sel:
                    self._draw_selection_brackets(surface, (sx, sy), radius=18)
                self._pixel_nodes.draw_tower_candidate(surface, (sx, sy), selected=is_sel)
                draw_centered_pill(
                    surface, vid, (sx, sy - 22), theme.fonts.mono_sm,
                    text_color=Palette.PRIMARY if is_sel else Palette.MUTED_TEXT,
                    bg_color=Palette.SURFACE,
                    border_color=Palette.PRIMARY if is_sel else Palette.BORDER,
                    pad_x=5, pad_y=1, radius=4,
                )
            else:
                if is_sel:
                    self._draw_selection_brackets(surface, (sx, sy), radius=16)
                self._pixel_nodes.draw_transit(
                    surface, (sx, sy), anim_time=self.effects.anim_time, selected=is_sel
                )
                draw_centered_pill(
                    surface, vid, (sx, sy + 20), theme.fonts.mono_sm,
                    text_color=Palette.CYAN if is_sel else Palette.MUTED_TEXT,
                    bg_color=Palette.SURFACE,
                    border_color=Palette.PRIMARY if is_sel else Palette.BORDER,
                    pad_x=5, pad_y=1, radius=4,
                )

    @staticmethod
    def _normalize_danger(corridor: Any) -> float:
        """Map corridor.current_danger smoothly into [0.0, 1.0] for danger_to_color."""
        danger = max(0.0, float(getattr(corridor, "current_danger", 0.0)))
        return 0.0 if danger <= 1e-6 else max(0.0, min(1.0, 1.0 - math.exp(-danger / 35.0)))

    @staticmethod
    def _is_selected(
        selected_entity: Optional[Tuple[str, str]],
        accepted_kinds: Set[str],
        entity_id: str,
    ) -> bool:
        """Return True if selected_entity matches any accepted kind and entity_id."""
        if selected_entity is None or len(selected_entity) != 2:
            return False
        return str(selected_entity[0]).strip().upper() in accepted_kinds and str(selected_entity[1]) == entity_id
