"""Cached procedural pixel-art terrain, corridors, elevated walkways, and bridges.

Every road, catwalk, and bridge segment is drawn on a native 1x pixel grid
(matching ``PixelTowerSpriteRenderer.SCALE = 2``), nearest-neighbor rotated at
1x to preserve crisp retro pixel staircases on diagonals, scaled 2x, and cached
in a bounded LRU dictionary. While the camera is stationary, rendering each
graph edge costs a single ``Surface.blit`` call per frame.
"""

from __future__ import annotations

from collections import OrderedDict
import math
from typing import Dict, Optional, Sequence, Tuple

import pygame

from Presentation.theme import ColorRGB, Palette, danger_to_color, lerp_color

ColorRGBA = Tuple[int, int, int, int]


def _darken(color: ColorRGB, factor: float) -> ColorRGB:
    """Return ``color`` scaled toward black by ``factor`` in [0, 1]."""
    f = max(0.0, min(1.0, float(factor)))
    return (
        int(round(color[0] * f)),
        int(round(color[1] * f)),
        int(round(color[2] * f)),
    )


def _lighten(color: ColorRGB, amount: float) -> ColorRGB:
    """Blend ``color`` toward crisp off-white highlight by ``amount`` in [0, 1]."""
    return lerp_color(color, Palette.FOREGROUND, amount)


class PixelWorldMapRenderer:
    """Cached pixel-art renderer for terrain backdrop, G_M roads, and G_E links.

    Maintains:
      - Two seamless 112x112 tiled pixel terrain backdrops (with / without
        subtle 28px tactical grid crosshairs).
      - Bounded LRU cache of pre-baked, 2x-scaled diagonal road, catwalk, and
        bridge surfaces (both intact and broken-stump collapsed states).
    """

    PIXEL_SCALE: int = 2
    TILE_LOGICAL: int = 56  # 56 * 2 = 112px = 4x4 grid cells of 28px
    MAX_SEGMENT_CACHE: int = 320

    def __init__(self) -> None:
        self._terrain_tiles: Dict[bool, pygame.Surface] = {}
        self._segment_cache: "OrderedDict[Tuple, pygame.Surface]" = OrderedDict()

    # -------------------------------------------------------------------------
    # Layer 0: Seamless Pixel-Art Tactical Terrain Backdrop
    # -------------------------------------------------------------------------

    def _get_terrain_tile(self, show_grid: bool) -> pygame.Surface:
        """Bake and cache a seamless 112x112 dark-tactical pixel terrain tile."""
        cached = self._terrain_tiles.get(bool(show_grid))
        if cached is not None:
            return cached

        n = self.TILE_LOGICAL
        raw = pygame.Surface((n, n))
        base = (7, 18, 14)
        moss_a = (9, 21, 16)
        moss_b = (10, 24, 18)
        soil_dark = (6, 15, 11)
        pebble = (15, 32, 26)
        tuft = (16, 40, 31)
        grid_line = (12, 24, 20)
        grid_tick = (20, 42, 35)

        raw.fill(base)

        # Smooth, organic low-contrast pixel terrain patches (keeps roads/units dominant).
        for y in range(n):
            for x in range(n):
                h = ((x * 73856093) ^ (y * 19349663) ^ ((x + y) * 83492791)) & 255
                wave = (
                    math.sin(x * 2.0 * math.pi / n * 2.0 + 0.4)
                    * math.cos(y * 2.0 * math.pi / n * 2.0 - 0.3)
                    + 0.45 * math.sin((x + y) * 2.0 * math.pi / n)
                )
                if wave > 0.38:
                    raw.set_at((x, y), moss_a if (h & 3) else moss_b)
                elif wave < -0.52 and (h & 3) == 0:
                    raw.set_at((x, y), soil_dark)
                elif h == 17 or h == 113:
                    raw.set_at((x, y), pebble)

        # Sparse 3-pixel grass sprigs & tiny rocks in deterministic spots.
        for gx, gy in ((6, 9), (21, 5), (38, 12), (49, 24), (11, 34), (29, 44), (44, 49), (16, 51)):
            raw.set_at((gx % n, gy % n), tuft)
            raw.set_at(((gx + 1) % n, (gy + 1) % n), tuft)
            raw.set_at(((gx + 2) % n, gy % n), moss_b)

        for rx, ry in ((14, 18), (33, 27), (47, 8), (5, 45), (39, 39)):
            raw.set_at((rx % n, ry % n), pebble)
            raw.set_at(((rx + 1) % n, ry % n), soil_dark)

        # Optional crisp tactical 28px grid (14 logical pixels) with + corner ticks.
        if show_grid:
            step = 14  # 14 * 2 = 28 screen px
            for i in range(0, n, step):
                for j in range(n):
                    if j % 2 == 0:
                        raw.set_at((i, j), grid_line)
                        raw.set_at((j, i), grid_line)
            for gy in range(0, n, step):
                for gx in range(0, n, step):
                    raw.set_at((gx, gy), grid_tick)
                    raw.set_at(((gx + 1) % n, gy), grid_tick)
                    raw.set_at(((gx - 1) % n, gy), grid_tick)
                    raw.set_at((gx, (gy + 1) % n), grid_tick)
                    raw.set_at((gx, (gy - 1) % n), grid_tick)

        tile = pygame.transform.scale(
            raw, (n * self.PIXEL_SCALE, n * self.PIXEL_SCALE)
        )
        self._terrain_tiles[bool(show_grid)] = tile
        return tile

    def draw_backdrop(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        *,
        show_grid: bool = True,
        pan_offset: Tuple[float, float] = (0.0, 0.0),
    ) -> None:
        """Tile the pixel-art tactical terrain seamlessly across ``rect``."""
        tile = self._get_terrain_tile(show_grid)
        tw, th = tile.get_size()
        ox = int(round(pan_offset[0])) % tw
        oy = int(round(pan_offset[1])) % th

        start_x = rect.x + ox - tw
        start_y = rect.y + oy - th
        for y in range(start_y, rect.bottom, th):
            for x in range(start_x, rect.right, tw):
                surface.blit(tile, (x, y))

    # -------------------------------------------------------------------------
    # Bounded LRU Cache Helper for 1x-Rotated -> 2x-Scaled Pixel Segments
    # -------------------------------------------------------------------------

    def _cache_get(self, key: Tuple) -> Optional[pygame.Surface]:
        surf = self._segment_cache.get(key)
        if surf is not None:
            self._segment_cache.move_to_end(key)
        return surf

    def _cache_put(self, key: Tuple, surf: pygame.Surface) -> pygame.Surface:
        self._segment_cache[key] = surf
        self._segment_cache.move_to_end(key)
        while len(self._segment_cache) > self.MAX_SEGMENT_CACHE:
            self._segment_cache.popitem(last=False)
        return surf

    @classmethod
    def _rotate_and_scale(
        cls,
        raw_1x: pygame.Surface,
        dx: int,
        dy: int,
        *,
        outline_color: Optional[ColorRGBA] = (6, 11, 10, 255),
        glow_color: Optional[ColorRGBA] = None,
    ) -> pygame.Surface:
        """Rotate a 1x pixel strip, apply solid 1px cartoon pixel outline, and scale 2x."""
        angle_deg = -math.degrees(math.atan2(dy, dx))
        snapped = round(angle_deg / 90.0) * 90.0
        if abs(angle_deg - snapped) < 0.75:
            angle_deg = snapped
        rot = pygame.transform.rotate(raw_1x, angle_deg)

        if outline_color is not None:
            pad = 2 if glow_color is not None else 1
            framed = pygame.Surface(
                (rot.get_width() + pad * 2, rot.get_height() + pad * 2),
                pygame.SRCALPHA,
            )
            mask = pygame.mask.from_surface(rot)
            if glow_color is not None:
                glow_surf = mask.to_surface(setcolor=glow_color, unsetcolor=(0, 0, 0, 0))
                for ox, oy in (
                    (-2, 0), (2, 0), (0, -2), (0, 2),
                    (-1, -1), (1, -1), (-1, 1), (1, 1),
                ):
                    framed.blit(glow_surf, (pad + ox, pad + oy))
            out_surf = mask.to_surface(setcolor=outline_color, unsetcolor=(0, 0, 0, 0))
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                framed.blit(out_surf, (pad + ox, pad + oy))
            framed.blit(rot, (pad, pad))
            rot = framed

        return pygame.transform.scale(
            rot, (rot.get_width() * cls.PIXEL_SCALE, rot.get_height() * cls.PIXEL_SCALE)
        )

    @staticmethod
    def _quantize_delta(p1: Tuple[int, int], p2: Tuple[int, int]) -> Tuple[int, int]:
        """Quantize segment delta to 2px steps so cached surfaces stay crisp & compact."""
        dx = int(round((p2[0] - p1[0]) / 2.0)) * 2
        dy = int(round((p2[1] - p1[1]) / 2.0)) * 2
        return (dx, dy)

    # -------------------------------------------------------------------------
    # Layer 2: Maze Graph G_M Armored Pixel Roads (Corridors)
    # -------------------------------------------------------------------------

    def draw_corridor(
        self,
        surface: pygame.Surface,
        p1: Tuple[int, int],
        p2: Tuple[int, int],
        *,
        danger_norm: float,
        planning_mode: bool,
        show_coverage: bool,
        is_covered: bool,
        is_selected: bool,
    ) -> None:
        """Draw a stylized pixel-art armored convoy road between ``p1`` and ``p2``."""
        dx, dy = self._quantize_delta(p1, p2)
        dist_px = math.hypot(dx, dy)
        if dist_px < 4.0:
            return

        # Quantize danger into 12 smooth visual tiers for high cache hit rate.
        danger_bucket = 0 if planning_mode else max(0, min(11, int(round(danger_norm * 11.0))))
        key = (
            "CORR",
            dx,
            dy,
            danger_bucket,
            bool(planning_mode),
            bool(show_coverage and is_covered),
            bool(is_selected),
        )
        sprite = self._cache_get(key)
        if sprite is None:
            sprite = self._bake_corridor_sprite(
                dx,
                dy,
                danger_bucket=danger_bucket,
                planning_mode=planning_mode,
                highlight_coverage=bool(show_coverage and is_covered),
                is_selected=is_selected,
            )
            self._cache_put(key, sprite)

        mid = ((p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2)
        surface.blit(sprite, sprite.get_rect(center=mid))

    def _bake_corridor_sprite(
        self,
        dx: int,
        dy: int,
        *,
        danger_bucket: int,
        planning_mode: bool,
        highlight_coverage: bool,
        is_selected: bool,
    ) -> pygame.Surface:
        """Bake a 1x armored pixel canyon/asphalt corridor and rotate+outline+scale 2x."""
        raw_len = max(4, int(round(math.hypot(dx, dy) / self.PIXEL_SCALE)))
        raw_h = 10
        raw = pygame.Surface((raw_len, raw_h), pygame.SRCALPHA)

        if planning_mode:
            curb_bright = Palette.EMERALD if highlight_coverage else (94, 118, 134)
        else:
            curb_bright = danger_to_color(danger_bucket / 11.0)

        curb_dark = _darken(curb_bright, 0.50)
        curb_hi = _lighten(curb_bright, 0.24)
        asphalt_base = lerp_color((20, 30, 28), curb_dark, 0.22 if not planning_mode else 0.08)
        asphalt_alt = _lighten(asphalt_base, 0.08)
        asphalt_dk = _darken(asphalt_base, 0.78)
        shoulder_tint = lerp_color(asphalt_base, curb_bright, 0.36)
        lane_col = lerp_color((185, 206, 196), curb_hi, 0.30)

        for x in range(raw_len):
            block = (x // 4) % 2
            curb_c = curb_bright if block == 0 else curb_dark
            if highlight_coverage and not planning_mode and (x % 8 in (1, 2)):
                curb_c = Palette.AMBER
            raw.set_at((x, 0), (*curb_c, 255))
            raw.set_at((x, 9), (*curb_c, 255))

            raw.set_at((x, 1), (*(curb_hi if block == 0 else shoulder_tint), 255))
            raw.set_at((x, 8), (*shoulder_tint, 255))

            for ry in range(2, 8):
                h = ((x * 73) ^ (ry * 151)) & 15
                c = asphalt_alt if h == 0 else (asphalt_dk if h == 5 else asphalt_base)
                raw.set_at((x, ry), (*c, 255))

            if (x % 8) < 4:
                raw.set_at((x, 4), (*lane_col, 235))
                raw.set_at((x, 5), (*_darken(lane_col, 0.72), 220))

        return self._rotate_and_scale(
            raw,
            dx,
            dy,
            outline_color=(5, 10, 8, 255),
            glow_color=(*Palette.PRIMARY, 255) if is_selected else None,
        )

    # -------------------------------------------------------------------------
    # Layer 4: Elevated Graph G_E Pixel Catwalks & Dynamic Suspension Bridges
    # -------------------------------------------------------------------------

    def draw_elevated_path(
        self,
        surface: pygame.Surface,
        p1: Tuple[int, int],
        p2: Tuple[int, int],
        *,
        style: str,
    ) -> None:
        """Draw a pixel-art elevated catwalk / ramp with cast ground shadow.

        Args:
            style: One of ``'NORMAL'``, ``'MST'``, ``'MOTO_ONLY'``, or ``'DIM'``.
        """
        dx, dy = self._quantize_delta(p1, p2)
        if math.hypot(dx, dy) < 4.0:
            return

        mid = ((p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2)

        if style != "DIM":
            shadow_key = ("PATH_SH", dx, dy, 7 if style == "MST" else 6)
            sh_surf = self._cache_get(shadow_key)
            if sh_surf is None:
                sh_surf = self._bake_shadow_strip(dx, dy, raw_h=7 if style == "MST" else 6, alpha=75)
                self._cache_put(shadow_key, sh_surf)
            surface.blit(sh_surf, sh_surf.get_rect(center=(mid[0] + 3, mid[1] + 5)))

        key = ("PATH", dx, dy, style)
        sprite = self._cache_get(key)
        if sprite is None:
            sprite = self._bake_elevated_path_sprite(dx, dy, style=style)
            self._cache_put(key, sprite)
        surface.blit(sprite, sprite.get_rect(center=mid))

    def _bake_shadow_strip(
        self,
        dx: int,
        dy: int,
        *,
        raw_h: int,
        alpha: int,
    ) -> pygame.Surface:
        """Bake a crisp dark elevated drop-shadow strip beneath walkways/bridges."""
        raw_len = max(4, int(round(math.hypot(dx, dy) / self.PIXEL_SCALE)))
        raw = pygame.Surface((raw_len, raw_h), pygame.SRCALPHA)
        raw.fill((3, 8, 6, alpha))
        return self._rotate_and_scale(raw, dx, dy, outline_color=None)

    def _bake_elevated_path_sprite(
        self,
        dx: int,
        dy: int,
        *,
        style: str,
    ) -> pygame.Surface:
        """Bake a 1x pixel-art elevated steel catwalk / MST skyway / moto ramp."""
        raw_len = max(4, int(round(math.hypot(dx, dy) / self.PIXEL_SCALE)))

        if style == "DIM":
            raw = pygame.Surface((raw_len, 2), pygame.SRCALPHA)
            for x in range(raw_len):
                if (x % 6) < 3:
                    raw.set_at((x, 0), (46, 72, 63, 210))
                    raw.set_at((x, 1), (31, 48, 42, 185))
            return self._rotate_and_scale(raw, dx, dy, outline_color=None)

        if style == "MST":
            raw = pygame.Surface((raw_len, 5), pygame.SRCALPHA)
            rail = Palette.EMERALD
            rail_hi = Palette.PRIMARY
            deck_a = (15, 58, 45)
            deck_b = (21, 79, 60)
            conduit = (124, 245, 168)
            for x in range(raw_len):
                post = (x % 6) == 0
                raw.set_at((x, 0), (*(rail_hi if post else rail), 255))
                raw.set_at((x, 4), (*(rail_hi if post else rail), 255))
                d_col = deck_b if (x % 3) == 0 else deck_a
                raw.set_at((x, 1), (*d_col, 255))
                raw.set_at((x, 3), (*d_col, 255))
                raw.set_at((x, 2), (*(conduit if (x % 4) < 3 else rail), 255))
            return self._rotate_and_scale(raw, dx, dy, outline_color=(6, 11, 10, 255))

        if style == "MOTO_ONLY":
            raw = pygame.Surface((raw_len, 4), pygame.SRCALPHA)
            for x in range(raw_len):
                raw.set_at((x, 0), (*Palette.AMBER, 255))
                raw.set_at((x, 3), (*Palette.AMBER, 255))
                s1 = ((x + 0) // 2) % 2 == 0
                s2 = ((x + 1) // 2) % 2 == 0
                raw.set_at((x, 1), (*(Palette.AMBER if s1 else (38, 28, 12)), 255))
                raw.set_at((x, 2), (*(Palette.AMBER if s2 else (38, 28, 12)), 255))
            return self._rotate_and_scale(raw, dx, dy, outline_color=(6, 11, 10, 255))

        raw = pygame.Surface((raw_len, 4), pygame.SRCALPHA)
        rail = Palette.CYAN
        rail_post = _lighten(Palette.CYAN, 0.35)
        deck_a = (20, 44, 52)
        deck_b = (32, 68, 78)
        for x in range(raw_len):
            post = (x % 6) == 0
            raw.set_at((x, 0), (*(rail_post if post else rail), 255))
            raw.set_at((x, 3), (*(rail_post if post else _darken(rail, 0.78)), 255))
            grate = (x % 3) == 0
            c = deck_b if grate else deck_a
            raw.set_at((x, 1), (*c, 255))
            raw.set_at((x, 2), (*_darken(c, 0.85), 255))
        return self._rotate_and_scale(raw, dx, dy, outline_color=(6, 11, 10, 255))

    def draw_bridge(
        self,
        surface: pygame.Surface,
        p1: Tuple[int, int],
        p2: Tuple[int, int],
        *,
        enabled: bool,
        current_resistance: int,
        max_resistance: int,
        in_mst: bool,
        show_mst: bool,
        is_selected: bool,
        restored: bool,
        anim_time: float,
        rebuild_progress: float = 0.0,
    ) -> None:
        """Draw a stylized pixel-art truss/plank bridge (intact, worn, or broken)."""
        dx, dy = self._quantize_delta(p1, p2)
        dist_px = math.hypot(dx, dy)
        if dist_px < 6.0:
            return

        mid = ((p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2)

        if enabled:
            if restored:
                state = "RESTORED"
            elif show_mst and in_mst:
                state = "MST"
            elif current_resistance <= 1 and max_resistance > 1:
                state = "CRACKED"
            elif current_resistance <= 1 and max_resistance == 1:
                state = "FRAGILE"
            else:
                state = "INTACT"

            # Elevated drop shadow beneath intact bridge.
            sh_key = ("BR_SH", dx, dy)
            sh_surf = self._cache_get(sh_key)
            if sh_surf is None:
                sh_surf = self._bake_shadow_strip(dx, dy, raw_h=10, alpha=95)
                self._cache_put(sh_key, sh_surf)
            surface.blit(sh_surf, sh_surf.get_rect(center=(mid[0] + 4, mid[1] + 7)))

            key = ("BRIDGE_ON", dx, dy, state, bool(is_selected))
            sprite = self._cache_get(key)
            if sprite is None:
                sprite = self._bake_intact_bridge_sprite(
                    dx, dy, state=state, is_selected=is_selected
                )
                self._cache_put(key, sprite)
            surface.blit(sprite, sprite.get_rect(center=mid))
            return

        # Collapsed bridge: shattered pixel stumps at both ends + animated hazard gap.
        key = ("BRIDGE_OFF", dx, dy, bool(is_selected))
        stumps = self._cache_get(key)
        if stumps is None:
            stumps = self._bake_collapsed_bridge_sprite(dx, dy, is_selected=is_selected)
            self._cache_put(key, stumps)
        surface.blit(stumps, stumps.get_rect(center=mid))

        # Animated pixel red warning chevrons & welding sparks in the broken chasm.
        self._draw_collapsed_chasm_fx(
            surface, p1, p2, anim_time=anim_time, rebuild_progress=rebuild_progress
        )

    def _bake_intact_bridge_sprite(
        self,
        dx: int,
        dy: int,
        *,
        state: str,
        is_selected: bool,
    ) -> pygame.Surface:
        """Bake a crisp 1x pixel-art suspension/truss bridge with abutments & planks."""
        raw_len = max(8, int(round(math.hypot(dx, dy) / self.PIXEL_SCALE)))
        raw_h = 8
        raw = pygame.Surface((raw_len, raw_h), pygame.SRCALPHA)

        if state == "RESTORED":
            rail_col = Palette.PRIMARY
            post_col = Palette.FOREGROUND
            plank_a = (26, 98, 72)
            plank_b = (19, 72, 54)
            rib_col = Palette.EMERALD
        elif state in ("CRACKED", "FRAGILE"):
            rail_col = Palette.AMBER
            post_col = (255, 224, 140)
            plank_a = (76, 56, 30)
            plank_b = (56, 40, 22)
            rib_col = (186, 122, 34)
        elif state == "MST":
            rail_col = Palette.EMERALD
            post_col = Palette.PRIMARY
            plank_a = (24, 72, 58)
            plank_b = (18, 55, 44)
            rib_col = (56, 178, 134)
        else:  # INTACT
            rail_col = Palette.CYAN
            post_col = Palette.FOREGROUND
            plank_a = (38, 66, 76)
            plank_b = (28, 50, 58)
            rib_col = (74, 138, 156)

        stone_a = (72, 92, 96)
        stone_b = (48, 64, 68)
        abutment_end = min(6, max(3, raw_len // 7))

        for x in range(raw_len):
            is_abutment = (x < abutment_end) or (x >= raw_len - abutment_end)
            if is_abutment:
                for ry in range(8):
                    is_edge = ry in (0, 7) or x in (0, abutment_end - 1, raw_len - abutment_end, raw_len - 1)
                    col = stone_a if is_edge else stone_b
                    if ry in (1, 6) and (x == 1 or x == raw_len - 2):
                        col = rail_col
                    raw.set_at((x, ry), (*col, 255))
                continue

            is_post = ((x - abutment_end) % 5) == 0
            raw.set_at((x, 0), (*(post_col if is_post else rail_col), 255))
            raw.set_at((x, 7), (*(post_col if is_post else _darken(rail_col, 0.78)), 255))
            raw.set_at((x, 1), (*(rib_col if is_post else (10, 16, 15)), 255))
            raw.set_at((x, 6), (*(rib_col if is_post else _darken(plank_b, 0.7)), 255))

            seam = (x % 2) == 0
            for ry in range(2, 6):
                p_col = plank_a if seam else plank_b
                if ry in (3, 4) and ((x - abutment_end) % 5) == 2:
                    p_col = rib_col
                raw.set_at((x, ry), (*p_col, 255))

            if state == "CRACKED":
                cx1 = raw_len // 3
                cx2 = (raw_len * 2) // 3
                if abs(x - cx1) <= 1:
                    crack_y = 2 + (x - cx1 + 1)
                    raw.set_at((x, crack_y), (12, 8, 8, 255))
                    raw.set_at((x, min(5, crack_y + 1)), (239, 68, 68, 230))
                if abs(x - cx2) <= 1:
                    crack_y = 5 - (x - cx2 + 1)
                    raw.set_at((x, crack_y), (12, 8, 8, 255))
                    raw.set_at((x, max(2, crack_y - 1)), (239, 68, 68, 230))

        return self._rotate_and_scale(
            raw,
            dx,
            dy,
            outline_color=(6, 11, 10, 255),
            glow_color=(*Palette.PRIMARY, 255) if is_selected else None,
        )

    def _bake_collapsed_bridge_sprite(
        self,
        dx: int,
        dy: int,
        *,
        is_selected: bool,
    ) -> pygame.Surface:
        """Bake jagged shattered bridge stumps on both ends with an open central gap."""
        raw_len = max(8, int(round(math.hypot(dx, dy) / self.PIXEL_SCALE)))
        raw_h = 8
        raw = pygame.Surface((raw_len, raw_h), pygame.SRCALPHA)

        stump_len = max(4, min(14, int(round(raw_len * 0.24))))
        jag = (-1, 1, 2, 0, 2, -1, 1, -1)
        for x in range(raw_len):
            in_left = x < stump_len
            in_right = x >= raw_len - stump_len
            if not in_left and not in_right:
                continue

            dist_from_end = x if in_left else (raw_len - 1 - x)
            for ry in range(8):
                limit = stump_len + jag[ry]
                if dist_from_end >= limit:
                    continue
                if ry in (0, 7):
                    col: ColorRGBA = (*Palette.DANGER, 255) if dist_from_end >= limit - 2 else (130, 44, 46, 255)
                elif dist_from_end == limit - 1:
                    col = (24, 14, 16, 255)
                else:
                    col = (64, 34, 38, 255) if (x % 2 == 0) else (48, 26, 29, 255)
                raw.set_at((x, ry), col)

        return self._rotate_and_scale(
            raw,
            dx,
            dy,
            outline_color=(6, 11, 10, 255),
            glow_color=(*Palette.PRIMARY, 255) if is_selected else None,
        )

    def _draw_collapsed_chasm_fx(
        self,
        surface: pygame.Surface,
        p1: Tuple[int, int],
        p2: Tuple[int, int],
        *,
        anim_time: float,
        rebuild_progress: float,
    ) -> None:
        """Draw crisp animated pixel danger blocks & reconstruction sparks across gap."""
        dx = float(p2[0] - p1[0])
        dy = float(p2[1] - p1[1])
        length = math.hypot(dx, dy)
        if length < 24.0:
            return
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux

        start_d = length * 0.25
        end_d = length * 0.75
        pulse = 0.5 + 0.5 * math.sin(anim_time * 6.5)
        warn_col = lerp_color((150, 34, 38), Palette.DANGER, pulse)

        # Stepping 4px pixel danger blocks across the broken gap.
        step = 10.0
        phase = (anim_time * 18.0) % step
        d = start_d + phase
        while d < end_d:
            bx = int(round(p1[0] + ux * d)) // 2 * 2
            by = int(round(p1[1] + uy * d)) // 2 * 2
            pygame.draw.rect(surface, (6, 11, 10), pygame.Rect(bx - 3, by - 3, 6, 6))
            pygame.draw.rect(surface, warn_col, pygame.Rect(bx - 2, by - 2, 4, 4))
            d += step

        # Two animated amber pixel welding sparks approaching from both broken ends.
        prog = max(0.0, min(1.0, float(rebuild_progress)))
        spark_t = (anim_time * 4.0) % 1.0
        if spark_t < 0.65:
            for frac in (0.24 + 0.24 * prog, 0.76 - 0.24 * prog):
                sx = int(round(p1[0] + ux * (length * frac) + nx * math.sin(anim_time * 19.0) * 3.0))
                sy = int(round(p1[1] + uy * (length * frac) + ny * math.cos(anim_time * 19.0) * 3.0))
                sx = (sx // 2) * 2
                sy = (sy // 2) * 2
                pygame.draw.rect(surface, Palette.AMBER, pygame.Rect(sx - 2, sy - 2, 4, 4))
                pygame.draw.rect(surface, Palette.FOREGROUND, pygame.Rect(sx, sy, 2, 2))

    # -------------------------------------------------------------------------
    # Pixel-Styled Route Previews (Ground Dijkstra & Helicopter Air Vector)
    # -------------------------------------------------------------------------

    @staticmethod
    def draw_pixel_route_preview(
        surface: pygame.Surface,
        points: Sequence[Tuple[int, int]],
        *,
        anim_time: float,
    ) -> None:
        """Render crisp marching pixel-art lime chevrons for pending ground routes."""
        step = 16.0
        phase = (anim_time * 44.0) % step
        for idx in range(len(points) - 1):
            p1, p2 = points[idx], points[idx + 1]
            dx, dy = float(p2[0] - p1[0]), float(p2[1] - p1[1])
            length = math.hypot(dx, dy)
            if length < 6.0:
                continue
            ux, uy = dx / length, dy / length
            nx, ny = -uy, ux

            d = phase
            while d < length - 4.0:
                cx = p1[0] + ux * d
                cy = p1[1] + uy * d
                # Pixel chevron tip + two wings (2x2 aligned blocks).
                for bx_f, by_f, col in (
                    (cx + ux * 2.0, cy + uy * 2.0, Palette.FOREGROUND),
                    (cx, cy, Palette.PRIMARY),
                    (cx - ux * 2.0 + nx * 3.0, cy - uy * 2.0 + ny * 3.0, Palette.PRIMARY),
                    (cx - ux * 2.0 - nx * 3.0, cy - uy * 2.0 - ny * 3.0, Palette.PRIMARY),
                ):
                    bx = (int(round(bx_f)) // 2) * 2
                    by = (int(round(by_f)) // 2) * 2
                    pygame.draw.rect(surface, (6, 11, 10), pygame.Rect(bx - 1, by - 1, 4, 4))
                    pygame.draw.rect(surface, col, pygame.Rect(bx, by, 2, 2))
                d += step

    @staticmethod
    def draw_pixel_air_preview(
        surface: pygame.Surface,
        p1: Tuple[int, int],
        p2: Tuple[int, int],
        *,
        anim_time: float,
    ) -> None:
        """Render animated pixel violet flight beacons and target brackets."""
        dx, dy = float(p2[0] - p1[0]), float(p2[1] - p1[1])
        length = math.hypot(dx, dy)
        if length >= 8.0:
            ux, uy = dx / length, dy / length
            step = 14.0
            phase = (anim_time * 48.0) % step
            d = phase
            while d < length - 6.0:
                bx = (int(round(p1[0] + ux * d)) // 2) * 2
                by = (int(round(p1[1] + uy * d)) // 2) * 2
                pygame.draw.rect(surface, (6, 11, 10), pygame.Rect(bx - 1, by - 1, 6, 6))
                pygame.draw.rect(surface, Palette.VIOLET, pygame.Rect(bx, by, 4, 4))
                d += step

        # Pulsing pixel landing brackets [ ] around destination.
        r = 16 + int(round(2.0 * math.sin(anim_time * 6.0)))
        tx, ty = p2
        for sx_s, sy_s in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            cx = tx + sx_s * r
            cy = ty + sy_s * r
            pygame.draw.line(surface, Palette.VIOLET, (cx, cy), (cx - sx_s * 6, cy), 2)
            pygame.draw.line(surface, Palette.VIOLET, (cx, cy), (cx, cy - sy_s * 6), 2)
