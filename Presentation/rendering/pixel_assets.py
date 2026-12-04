"""Lightweight procedural pixel-art animated sprites cached as Pygame surfaces.

All pixel sprites are baked once at native 1x resolution and scaled 2x using
integer nearest-neighbor scaling (``pygame.transform.scale``) so rendering each
animated entity costs only one or two fast ``Surface.blit`` calls per frame
with minimal CPU/RAM overhead and crisp retro-tactical character.

Provides three cohesive sprite renderers sharing ``SCALE = 2``:
  - ``PixelTowerSpriteRenderer``: animated defensive watchtowers & turrets.
  - ``PixelNodeSpriteRenderer``: Base HQ, Helipad, Transit hubs, Candidate
    foundations, and Maze Entry/Exit/Junction tiles.
  - ``PixelUnitSpriteRenderer``: Enemy Convoy (Tank/Truck/Mech + escort),
    Motorcycles, Walking Soldiers, Halted indicators, and Airborne Helicopters.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import pygame

from Presentation.theme import ColorRGB, Palette

ColorRGBA = Tuple[int, int, int, int]


def bake_pixel_grid(
    rows: Tuple[str, ...],
    palette_map: Dict[str, ColorRGBA],
    *,
    scale: int = 2,
    flip_x: bool = False,
) -> pygame.Surface:
    """Convert an ASCII pixel bitmap into a scaled nearest-neighbor RGBA Surface."""
    h = len(rows)
    w = max((len(r) for r in rows), default=1)
    raw = pygame.Surface((w, h), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            color = palette_map.get(ch)
            if color is not None:
                raw.set_at((x, y), color)
    if flip_x:
        raw = pygame.transform.flip(raw, True, False)
    return pygame.transform.scale(raw, (w * scale, h * scale))


# =============================================================================
# 1. Defensive Towers (16x18 -> 32x36 px)
# =============================================================================


class PixelTowerSpriteRenderer:
    """Cached 16x18 procedural pixel-art renderer for defensive Tower nodes.

    Renders crisp, retro-tactical defense towers styled in the Banani obsidian /
    emerald / lime / cyan palette with lightweight real-time animations:
      - Planning mode: emerald blueprint tower with pulsing top beacon.
      - Standby (0 soldiers): 4-frame rotating pixel radar sweep + blinking LED.
      - Armed (1-3 soldiers): lit armored windows matching occupancy/reservations,
        specialty-specific rotating pixel turret tracking the enemy convoy
        (Infantry twin-cannon, Sniper cyan railgun, Artillery heavy mortar), and
        pixel muzzle-flash + recoil when firing.
    """

    GRID_W: int = 16
    GRID_H: int = 18
    SCALE: int = 2  # Final crisp sprite size: 32 x 36 px

    _BODY_ROWS: Tuple[str, ...] = (
        "................",  # 0 (turret / radar area)
        "................",  # 1
        "................",  # 2
        "................",  # 3
        "................",  # 4
        "................",  # 5
        "..OO.OOOOOO.OO..",  # 6 battlement crenellations
        "..OTOTTTTTTOTO..",  # 7 parapet highlight
        "..OMMMMMMMMMMO..",  # 8 upper bunker
        "..OM11M22M33MO..",  # 9 3 occupancy window slits
        "..ODDDDDDDDDDO..",  # 10 underside shadow
        "...OODDCCDDOO...",  # 11 tower shaft
        "...ODMLCCLMDO...",  # 12 core conduit
        "...ODMLCCLMDO...",  # 13 core conduit
        "..OODDDCCDDDOO..",  # 14 reinforced collar
        ".OODMMMMMMMMDOO.",  # 15 armored foundation
        ".ODTDDDDDDDDTDO.",  # 16 base rivets
        ".SSSSSSSSSSSSSS.",  # 17 subtle drop shadow
    )

    _RADAR_FRAMES: Tuple[Tuple[str, ...], ...] = (
        (
            "................",
            "....TT..........",
            "...TLT..........",
            "....OOT.K.......",
            ".....OOOMO......",
            "....OOMMMOO.....",
        ),
        (
            "......KK........",
            "......TT........",
            ".....TLLT.......",
            "......OO........",
            ".....OOMOO......",
            "....OOMMMOO.....",
        ),
        (
            "................",
            "..........TT....",
            "..........TLT...",
            ".......K.TOO....",
            ".....OMOOO......",
            "....OOMMMOO.....",
        ),
        (
            ".......K........",
            ".....TTTTT......",
            "......TLLT......",
            ".......OO.......",
            ".....OOMOO......",
            "....OOMMMOO.....",
        ),
    )

    _PLANNING_TOP_FRAMES: Tuple[Tuple[str, ...], ...] = (
        (
            ".......K........",
            "......KKK.......",
            ".......K........",
            "......OOT.......",
            ".....OOMOO......",
            "....OOMMMOO.....",
        ),
        (
            "................",
            ".......K........",
            "......TKT.......",
            "......OOT.......",
            ".....OOMOO......",
            "....OOMMMOO.....",
        ),
    )

    _TURRET_CUPOLA_ROWS: Tuple[str, ...] = (
        "................",
        "................",
        "................",
        ".....OOOOOO.....",
        "....OMTTTTMO....",
        "...OOMMMMMMOO...",
    )

    def __init__(self) -> None:
        self._body_cache: Dict[Tuple[bool, int, int, int, int], pygame.Surface] = {}
        self._radar_cache: Dict[Tuple[int, bool], pygame.Surface] = {}
        self._planning_top_cache: Dict[int, pygame.Surface] = {}
        self._cupola_cache: Dict[str, pygame.Surface] = {}

    @classmethod
    def _bake_grid(
        cls,
        rows: Tuple[str, ...],
        palette_map: Dict[str, ColorRGBA],
    ) -> pygame.Surface:
        return bake_pixel_grid(rows, palette_map, scale=cls.SCALE)

    def _get_body_surface(
        self,
        *,
        planning_mode: bool,
        stationed: int,
        reserved: int,
        core_phase: int,
        selected: bool,
    ) -> pygame.Surface:
        key = (
            bool(planning_mode),
            max(0, min(3, int(stationed))),
            max(0, min(3, int(reserved))),
            int(core_phase) % 2,
            1 if selected else 0,
        )
        cached = self._body_cache.get(key)
        if cached is not None:
            return cached

        if planning_mode:
            trim = Palette.PRIMARY if selected else Palette.EMERALD
            core = Palette.PRIMARY if core_phase == 0 else Palette.TEAL
            armor_dark = (14, 48, 38)
            armor_mid = (20, 74, 58)
            armor_light = (52, 148, 114)
        elif stationed > 0:
            trim = Palette.PRIMARY if selected else Palette.CYAN
            core = Palette.PRIMARY if core_phase == 0 else Palette.EMERALD
            armor_dark = (19, 32, 29)
            armor_mid = (34, 54, 49)
            armor_light = (78, 118, 106)
        else:
            trim = Palette.PRIMARY if selected else Palette.EMERALD
            core = Palette.EMERALD if core_phase == 0 else (26, 92, 72)
            armor_dark = (15, 24, 21)
            armor_mid = (26, 40, 36)
            armor_light = (56, 82, 74)

        def slot_col(slot_idx: int) -> ColorRGBA:
            if planning_mode:
                return (*Palette.PRIMARY, 240)
            if slot_idx < stationed:
                return (*Palette.PRIMARY, 255)
            if slot_idx < stationed + reserved:
                return (*Palette.AMBER, 255)
            return (11, 18, 16, 255)

        pmap: Dict[str, ColorRGBA] = {
            "O": (7, 11, 10, 255),
            "D": (*armor_dark, 255),
            "M": (*armor_mid, 255),
            "L": (*armor_light, 255),
            "T": (*trim, 255),
            "C": (*core, 255),
            "1": slot_col(0),
            "2": slot_col(1),
            "3": slot_col(2),
            "S": (5, 9, 8, 160),
        }
        surf = self._bake_grid(self._BODY_ROWS, pmap)
        self._body_cache[key] = surf
        return surf

    def _get_radar_top(self, frame_idx: int, selected: bool) -> pygame.Surface:
        key = (frame_idx % len(self._RADAR_FRAMES), bool(selected))
        cached = self._radar_cache.get(key)
        if cached is not None:
            return cached

        accent = Palette.PRIMARY if selected else Palette.EMERALD
        pmap: Dict[str, ColorRGBA] = {
            "O": (7, 11, 10, 255),
            "M": (32, 48, 43, 255),
            "T": (*accent, 255),
            "L": (*Palette.TEAL, 255),
            "K": (*Palette.PRIMARY, 255) if frame_idx in (1, 3) else (*Palette.CYAN, 220),
        }
        surf = self._bake_grid(self._RADAR_FRAMES[key[0]], pmap)
        self._radar_cache[key] = surf
        return surf

    def _get_planning_top(self, frame_idx: int) -> pygame.Surface:
        idx = frame_idx % len(self._PLANNING_TOP_FRAMES)
        cached = self._planning_top_cache.get(idx)
        if cached is not None:
            return cached

        pmap: Dict[str, ColorRGBA] = {
            "O": (7, 11, 10, 255),
            "M": (20, 74, 58, 255),
            "T": (*Palette.EMERALD, 255),
            "K": (*Palette.PRIMARY, 255),
        }
        surf = self._bake_grid(self._PLANNING_TOP_FRAMES[idx], pmap)
        self._planning_top_cache[idx] = surf
        return surf

    def _get_cupola_top(self, specialty: str) -> pygame.Surface:
        cached = self._cupola_cache.get(specialty)
        if cached is not None:
            return cached

        trim_map = {
            "ARTILLERY": Palette.AMBER,
            "SNIPER": Palette.CYAN,
            "INFANTRY": Palette.PRIMARY,
        }
        trim = trim_map.get(specialty, Palette.PRIMARY)
        pmap: Dict[str, ColorRGBA] = {
            "O": (7, 11, 10, 255),
            "M": (38, 60, 54, 255),
            "T": (*trim, 255),
        }
        surf = self._bake_grid(self._TURRET_CUPOLA_ROWS, pmap)
        self._cupola_cache[specialty] = surf
        return surf

    @staticmethod
    def _dominant_specialty(soldiers: List[object]) -> str:
        names = {type(s).__name__.upper() for s in soldiers}
        if "ARTILLERY" in names:
            return "ARTILLERY"
        if "SNIPER" in names:
            return "SNIPER"
        return "INFANTRY"

    @classmethod
    def _draw_pixel_block(
        cls,
        surface: pygame.Surface,
        x: int,
        y: int,
        color: ColorRGB,
        size: int = 2,
    ) -> None:
        s = max(1, int(size))
        px = (x // s) * s
        py = (y // s) * s
        pygame.draw.rect(surface, color, pygame.Rect(px, py, s, s))

    def _draw_aimed_turret(
        self,
        surface: pygame.Surface,
        pivot: Tuple[int, int],
        angle_rad: float,
        specialty: str,
        *,
        is_firing: bool,
    ) -> None:
        px, py = pivot
        ux, uy = math.cos(angle_rad), math.sin(angle_rad)
        nx, ny = -uy, ux

        recoil = 2.0 if is_firing else 0.0
        if specialty == "SNIPER":
            length = 12.0 - recoil
            barrel_col = Palette.CYAN
            tip_col = Palette.FOREGROUND
            offsets = (0.0,)
        elif specialty == "ARTILLERY":
            length = 9.0 - recoil
            barrel_col = Palette.AMBER
            tip_col = Palette.PRIMARY
            offsets = (-2.0, 2.0)
        else:
            length = 9.0 - recoil
            barrel_col = Palette.PRIMARY
            tip_col = Palette.FOREGROUND
            offsets = (-1.5, 1.5)

        steps = max(3, int(round(length / 2.0)))
        for off in offsets:
            for i in range(1, steps + 1):
                d = i * 2.0
                bx = int(round(px + ux * d + nx * off))
                by = int(round(py + uy * d + ny * off))
                self._draw_pixel_block(surface, bx, by + 2, Palette.BACKGROUND, size=2)
                col = tip_col if i == steps else barrel_col
                self._draw_pixel_block(surface, bx, by, col, size=2)

        if is_firing:
            fx = int(round(px + ux * (length + 3.0)))
            fy = int(round(py + uy * (length + 3.0)))
            flash_col = Palette.AMBER if specialty == "ARTILLERY" else Palette.PRIMARY
            self._draw_pixel_block(surface, fx, fy, Palette.FOREGROUND, size=2)
            for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                self._draw_pixel_block(surface, fx + dx, fy + dy, flash_col, size=2)

    def draw_tower(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        anim_time: float,
        stationed_soldiers: List[object],
        reserved_slots: int,
        planning_mode: bool,
        selected: bool,
        target_screen_pos: Optional[Tuple[int, int]] = None,
        is_firing: bool = False,
    ) -> None:
        """Render the animated pixel-art tower sprite centered on ``center``."""
        sx, sy = center
        stationed = len(stationed_soldiers)
        core_phase = int(anim_time * (4.0 if stationed > 0 else 2.0)) % 2

        sprite_w = self.GRID_W * self.SCALE
        sprite_h = self.GRID_H * self.SCALE
        top_left = (sx - sprite_w // 2, sy - sprite_h // 2 - 4)

        body = self._get_body_surface(
            planning_mode=planning_mode,
            stationed=stationed,
            reserved=reserved_slots,
            core_phase=core_phase,
            selected=selected,
        )
        surface.blit(body, top_left)

        if planning_mode:
            top_surf = self._get_planning_top(int(anim_time * 3.0))
            surface.blit(top_surf, top_left)
        elif stationed == 0:
            radar_frame = int(anim_time * 3.2) % len(self._RADAR_FRAMES)
            top_surf = self._get_radar_top(radar_frame, selected=selected)
            surface.blit(top_surf, top_left)
        else:
            specialty = self._dominant_specialty(stationed_soldiers)
            cupola = self._get_cupola_top(specialty)
            surface.blit(cupola, top_left)

            turret_pivot = (sx, top_left[1] + 9)
            if target_screen_pos is not None:
                angle = math.atan2(
                    target_screen_pos[1] - turret_pivot[1],
                    target_screen_pos[0] - turret_pivot[0],
                )
            else:
                angle = math.sin(anim_time * 1.4) * 0.9 - math.pi / 2.0
            self._draw_aimed_turret(
                surface,
                turret_pivot,
                angle,
                specialty,
                is_firing=is_firing,
            )


# =============================================================================
# 2. Tactical Graph Nodes (Base HQ, Helipad, Transit, Candidate, Maze Portals)
# =============================================================================


class PixelNodeSpriteRenderer:
    """Cached 2x pixel-art sprite renderer for all non-tower graph vertices."""

    SCALE: int = 2

    # 20x18 Command HQ Fortress (40x36 px)
    _BASE_ROWS: Tuple[str, ...] = (
        ".........K..........",  # 0 antenna beacon
        ".........A..........",  # 1 mast
        "........OAO.........",  # 2 comms mount
        "......OOTTTTOO......",  # 3 command dome roof
        ".....OTLLLLLLTO.....",  # 4 upper command tier
        "....OMMWWWWWWMMO....",  # 5 cyan visor windows
        "...OOMMMMMMMMMMOO...",  # 6 armored parapet
        "..OOTDDTTTTTTDDTOO..",  # 7 trim collar
        "..ODMMDDDDDDDDMMDO..",  # 8 fortress wall
        "..ODMLDOOOOOODLMDO..",  # 9 vehicle bay header
        "..ODMLDOGGGGODLMDO..",  # 10 vehicle bay dark gate
        "..ODMLDOGGGGODLMDO..",  # 11 vehicle bay
        "..ODMLDOOOOOODLMDO..",  # 12 bay sill
        ".OODDDDDDDDDDDDDDOO.",  # 13 armored foundation
        ".ODTMMMMMMMMMMMMTDO.",  # 14 reinforced apron
        ".ODDDDDDDDDDDDDDDDO.",  # 15 base trim
        "..OOOOOOOOOOOOOOOO..",  # 16 bottom outline
        "..SSSSSSSSSSSSSSSS..",  # 17 cast shadow
    )

    # 16x16 Octagonal Elevated Helipad (32x32 px)
    _HELIPAD_ROWS: Tuple[str, ...] = (
        "....OOOOOOOO....",
        "..OOTTTTTTTTOO..",
        ".OT1MMMMMMMM2TO.",
        ".OTMDDDDDDDDMTO.",
        "OTMDHHHHHHHHMDTO",
        "OTMDHDDDDDDHDMTO",
        "OTMDHDWDDWDHDMTO",
        "OTMDHDWDDWDHDMTO",
        "OTMDHDWWWWDHDMTO",
        "OTMDHDWDDWDHDMTO",
        "OTMDHDWDDWDHDMTO",
        "OTMDHDDDDDDHDMTO",
        "OTMDHHHHHHHHMDTO",
        ".OT4MMMMMMMM3TO.",
        "..OOTTTTTTTTOO..",
        "...SSSSSSSSSS...",
    )

    # 12x12 Elevated Steel Skyway Junction Hub (24x24 px)
    _TRANSIT_ROWS: Tuple[str, ...] = (
        "...OOOOOO...",
        "..OTTTTTTO..",
        ".OTLMMMMLTO.",
        "OTMMDDDDMMTO",
        "OTMDCCCCDMTO",
        "OTMDCCCCDMTO",
        "OTMDCCCCDMTO",
        "OTMMDDDDMMTO",
        ".OTLMMMMLTO.",
        "..OTTTTTTO..",
        "...OOOOOO...",
        "...SSSSSS...",
    )

    # 14x14 Unbuilt Tower Candidate Concrete Pad (28x28 px)
    _CANDIDATE_ROWS: Tuple[str, ...] = (
        "..OOOOOOOOOO..",
        ".OPTTTTTTTTPO.",
        ".OTMMMMMMMMTO.",
        "OTMMDDDDDDMMTO",
        "OTMDDOOOODDMTO",
        "OTMDO....ODMTO",
        "OTMDO.KK.ODMTO",
        "OTMDO.KK.ODMTO",
        "OTMDO....ODMTO",
        "OTMDDOOOODDMTO",
        "OTMMDDDDDDMMTO",
        ".OPTTTTTTTTPO.",
        "..OOOOOOOOOO..",
        "..SSSSSSSSSS..",
    )

    # 13x13 Ground Maze Armored Road Junction Roundabout (26x26 px)
    _MAZE_JUNCTION_ROWS: Tuple[str, ...] = (
        "....OOOOO....",
        "..OOTTTTTOO..",
        ".OTMMMMMMMMO.",
        ".OMMDDDDDDMO.",
        "OTMDDDDDDDDMO",
        "OTMDDDKKDDDMO",
        "OTMDDKKKKDDMO",
        "OTMDDDKKDDDMO",
        "OTMDDDDDDDDMO",
        ".OMMDDDDDDMO.",
        ".OTMMMMMMMMO.",
        "..OOTTTTTOO..",
        "....OOOOO....",
    )

    # 18x16 Fortified Enemy Entry Tunnel Portal (36x32 px)
    _MAZE_ENTRY_ROWS: Tuple[str, ...] = (
        "....OOOOOOOOOO....",
        "...OTKTTTTTTKTO...",
        "..OOMMMMMMMMMMOO..",
        ".OTMMLLLLLLLLMMTO.",
        ".OTMDDOOOOOODDMTO.",
        "OTMMDOGGGGGGODMMTO",
        "OTMDOGGGAAGGGODMTO",
        "OTMDOGGGAAGGGOOMTO",
        "OTMDOGGGAAGGGODMTO",
        "OTMMDOGGGGGGODMMTO",
        ".OTMDDOOOOOODDMTO.",
        ".OTMMMMMMMMMMMMTO.",
        "..ODTTDDDDDDTTDO..",
        "..OODDDDDDDDDDOO..",
        "...OOOOOOOOOOOO...",
        "...SSSSSSSSSSSS...",
    )

    # 18x16 Fortified Red Hazard Exit Gate (36x32 px)
    _MAZE_EXIT_ROWS: Tuple[str, ...] = (
        "....OOOOOOOOOO....",
        "...O1TDDDDDDT2O...",
        "..OOTTTTTTTTTTOO..",
        ".OTMMDDDDDDDDMMTO.",
        ".OTMDYBYBYBYBDMTO.",
        "OTMMDOOOOOOOODMMTO",
        "OTMDORRRRRRRRODMTO",
        "OTMDORWWRRWWRODMTO",
        "OTMDORRRRRRRRODMTO",
        "OTMMDOOOOOOOODMMTO",
        ".OTMDYBYBYBYBDMTO.",
        ".OTMMDDDDDDDDMMTO.",
        "..OOTTTTTTTTTTOO..",
        "..ODDDDDDDDDDDDO..",
        "...OOOOOOOOOOOO...",
        "...SSSSSSSSSSSS...",
    )

    def __init__(self) -> None:
        self._cache: Dict[Tuple, pygame.Surface] = {}

    def draw_base(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        anim_time: float,
        selected: bool,
    ) -> None:
        """Render the animated 40x36 pixel-art Command HQ Base."""
        phase = int(anim_time * 3.0) % 2
        key = ("BASE", phase, bool(selected))
        sprite = self._cache.get(key)
        if sprite is None:
            trim = Palette.PRIMARY if selected else Palette.CYAN
            beacon = Palette.PRIMARY if phase == 0 else Palette.FOREGROUND
            win = Palette.CYAN if phase == 0 else Palette.TEAL
            pmap: Dict[str, ColorRGBA] = {
                "O": (7, 11, 10, 255),
                "A": (128, 178, 186, 255),
                "K": (*beacon, 255),
                "T": (*trim, 255),
                "L": (86, 134, 140, 255),
                "M": (34, 58, 64, 255),
                "D": (20, 36, 40, 255),
                "W": (*win, 255),
                "G": (10, 16, 18, 255),
                "S": (5, 9, 8, 165),
            }
            sprite = bake_pixel_grid(self._BASE_ROWS, pmap, scale=self.SCALE)
            self._cache[key] = sprite
        surface.blit(sprite, sprite.get_rect(center=(center[0], center[1] - 3)))

    def draw_helipad(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        anim_time: float,
        selected: bool,
    ) -> None:
        """Render the 32x32 octagonal pixel Helipad with chasing corner lights."""
        step = int(anim_time * 4.0) % 4
        key = ("HELIPAD", step, bool(selected))
        sprite = self._cache.get(key)
        if sprite is None:
            trim = Palette.PRIMARY if selected else Palette.VIOLET
            dim_v = (92, 74, 146, 255)
            lit_v = (*Palette.FOREGROUND, 255)
            mid_v = (*Palette.VIOLET, 255)
            pmap: Dict[str, ColorRGBA] = {
                "O": (7, 11, 10, 255),
                "T": (*trim, 255),
                "M": (42, 38, 60, 255),
                "D": (24, 24, 36, 255),
                "H": (118, 96, 186, 255),
                "W": (*Palette.FOREGROUND, 255),
                "1": lit_v if step == 0 else (mid_v if step == 3 else dim_v),
                "2": lit_v if step == 1 else (mid_v if step == 0 else dim_v),
                "3": lit_v if step == 2 else (mid_v if step == 1 else dim_v),
                "4": lit_v if step == 3 else (mid_v if step == 2 else dim_v),
                "S": (5, 9, 8, 150),
            }
            sprite = bake_pixel_grid(self._HELIPAD_ROWS, pmap, scale=self.SCALE)
            self._cache[key] = sprite
        surface.blit(sprite, sprite.get_rect(center=center))

    def draw_transit(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        anim_time: float,
        selected: bool,
    ) -> None:
        """Render a 24x24 elevated steel catwalk intersection hub."""
        phase = int(anim_time * 2.5) % 2
        key = ("TRANSIT", phase, bool(selected))
        sprite = self._cache.get(key)
        if sprite is None:
            trim = Palette.PRIMARY if selected else Palette.CYAN
            core = Palette.PRIMARY if selected else (Palette.CYAN if phase == 0 else (28, 128, 146))
            pmap: Dict[str, ColorRGBA] = {
                "O": (7, 11, 10, 255),
                "T": (*trim, 255),
                "L": (92, 134, 140, 255),
                "M": (34, 56, 62, 255),
                "D": (18, 32, 36, 255),
                "C": (*core, 255),
                "S": (5, 9, 8, 145),
            }
            sprite = bake_pixel_grid(self._TRANSIT_ROWS, pmap, scale=self.SCALE)
            self._cache[key] = sprite
        surface.blit(sprite, sprite.get_rect(center=center))

    def draw_tower_candidate(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        selected: bool,
    ) -> None:
        """Render a 28x28 unbuilt concrete tower foundation socket."""
        key = ("CANDIDATE", bool(selected))
        sprite = self._cache.get(key)
        if sprite is None:
            trim = Palette.PRIMARY if selected else (86, 110, 102)
            pylon = Palette.PRIMARY if selected else Palette.AMBER
            pmap: Dict[str, ColorRGBA] = {
                "O": (7, 11, 10, 255),
                "T": (*trim, 255),
                "P": (*pylon, 255),
                "M": (36, 48, 44, 255),
                "D": (22, 30, 28, 255),
                "K": (*(Palette.PRIMARY if selected else (70, 92, 84)), 255),
                "S": (5, 9, 8, 140),
            }
            sprite = bake_pixel_grid(self._CANDIDATE_ROWS, pmap, scale=self.SCALE)
            self._cache[key] = sprite
        surface.blit(sprite, sprite.get_rect(center=center))

    def draw_maze_junction(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        selected: bool,
    ) -> None:
        """Render a 26x26 pixel armored asphalt roundabout covering road joints."""
        key = ("MAZE_JUNC", bool(selected))
        sprite = self._cache.get(key)
        if sprite is None:
            rim = Palette.PRIMARY if selected else (76, 98, 92)
            stud = Palette.PRIMARY if selected else (130, 154, 146)
            pmap: Dict[str, ColorRGBA] = {
                "O": (5, 10, 8, 255),
                "T": (*rim, 255),
                "M": (34, 48, 44, 255),
                "D": (20, 30, 28, 255),
                "K": (*stud, 255),
            }
            sprite = bake_pixel_grid(self._MAZE_JUNCTION_ROWS, pmap, scale=self.SCALE)
            self._cache[key] = sprite
        surface.blit(sprite, sprite.get_rect(center=center))

    def draw_maze_entry(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        anim_time: float,
        selected: bool,
    ) -> None:
        """Render a 36x32 fortified enemy entry tunnel gate with pulsing beacons."""
        phase = int(anim_time * 3.0) % 2
        key = ("MAZE_ENTRY", phase, bool(selected))
        sprite = self._cache.get(key)
        if sprite is None:
            trim = Palette.PRIMARY if selected else (132, 152, 162)
            lamp = Palette.AMBER if phase == 0 else Palette.DANGER
            arrow = Palette.AMBER if phase == 0 else (255, 224, 140)
            pmap: Dict[str, ColorRGBA] = {
                "O": (6, 10, 9, 255),
                "T": (*trim, 255),
                "L": (96, 116, 124, 255),
                "M": (44, 56, 62, 255),
                "D": (26, 34, 38, 255),
                "G": (10, 14, 15, 255),
                "K": (*lamp, 255),
                "A": (*arrow, 255),
                "S": (5, 9, 8, 160),
            }
            sprite = bake_pixel_grid(self._MAZE_ENTRY_ROWS, pmap, scale=self.SCALE)
            self._cache[key] = sprite
        surface.blit(sprite, sprite.get_rect(center=(center[0], center[1] - 2)))

    def draw_maze_exit(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        anim_time: float,
        selected: bool,
    ) -> None:
        """Render a 36x32 red hazard escape checkpoint with alternating sirens."""
        phase = int(anim_time * 4.5) % 2
        key = ("MAZE_EXIT", phase, bool(selected))
        sprite = self._cache.get(key)
        if sprite is None:
            trim = Palette.PRIMARY if selected else Palette.DANGER
            s1 = Palette.DANGER if phase == 0 else Palette.AMBER
            s2 = Palette.AMBER if phase == 0 else Palette.DANGER
            pmap: Dict[str, ColorRGBA] = {
                "O": (6, 10, 9, 255),
                "T": (*trim, 255),
                "M": (62, 28, 30, 255),
                "D": (34, 16, 18, 255),
                "Y": (*Palette.AMBER, 255),
                "B": (18, 12, 12, 255),
                "R": (*Palette.DANGER, 255),
                "W": (*Palette.FOREGROUND, 255),
                "1": (*s1, 255),
                "2": (*s2, 255),
                "S": (5, 9, 8, 165),
            }
            sprite = bake_pixel_grid(self._MAZE_EXIT_ROWS, pmap, scale=self.SCALE)
            self._cache[key] = sprite
        surface.blit(sprite, sprite.get_rect(center=(center[0], center[1] - 2)))


# =============================================================================
# 3. Dynamic Units (Convoy Tank/Truck/Mech, Moto, Walking Soldier, Helicopter)
# =============================================================================


class PixelUnitSpriteRenderer:
    """Cached 2x animated pixel-art sprite renderer for moving tactical units."""

    SCALE: int = 2

    # 18x13 Heavy Crimson Dictator Battle Tank (36x26 px, faces RIGHT)
    _TANK_FRAMES: Tuple[Tuple[str, ...], ...] = (
        (
            "......OOOOOO......",
            ".....ORRRRRRO.....",
            "....ORRHHRRROOOOO.",
            "....ORRRRRRRLLLLW.",
            "...OORRRRRRROOOOO.",
            "..ORRRRRRRRRRRO...",
            ".ORRRLLLLLLRRRRO..",
            ".ORDDDDDDDDDDDRO..",
            ".OOKGKGGKGKGGKOO..",
            ".OOGKGKKGKGKKGOO..",
            "..OOOOOOOOOOOOOO..",
            "...SSSSSSSSSSSS...",
            "..................",
        ),
        (
            "..................",
            "......OOOOOO......",
            ".....ORRRRRRO.....",
            "....ORRHHRRROOOOO.",
            "....ORRRRRRRLLLLW.",
            "...OORRRRRRROOOOO.",
            "..ORRRRRRRRRRRO...",
            ".ORRRLLLLLLRRRRO..",
            ".OOGKGKKGKGKKGOO..",
            ".OOKGKGGKGKGGKOO..",
            "..OOOOOOOOOOOOOO..",
            "...SSSSSSSSSSSS...",
            "..................",
        ),
    )

    # 18x13 Crimson Armored Convoy Truck (36x26 px, faces RIGHT)
    _TRUCK_FRAMES: Tuple[Tuple[str, ...], ...] = (
        (
            "..OOOOOOOOOO......",
            ".ORRRRRRRRRROOO...",
            ".ORLLRRLLRRROCCO..",
            ".ORRRRRRRRRROCWWO.",
            ".ORLLRRLLRRROCCCO.",
            ".ORRRRRRRRRRROCCO.",
            ".ODDDDDDDDDDDDCCO.",
            ".OOKKOOOOOOOOKKOO.",
            "..OGGO......OGGO..",
            "..OOOO......OOOO..",
            "..SSSSSSSSSSSSSS..",
            "..................",
            "..................",
        ),
        (
            "..................",
            "..OOOOOOOOOO......",
            ".ORRRRRRRRRROOO...",
            ".ORLLRRLLRRROCCO..",
            ".ORRRRRRRRRROCWWO.",
            ".ORLLRRLLRRROCCCO.",
            ".ORRRRRRRRRRROCCO.",
            ".OOGGOOOOOOOOGGOO.",
            "..OKKO......OKKO..",
            "..OOOO......OOOO..",
            "..SSSSSSSSSSSSSS..",
            "..................",
            "..................",
        ),
    )

    # 14x14 Crimson Combat Robot-Soldier Mech (28x28 px, faces RIGHT)
    _MECH_FRAMES: Tuple[Tuple[str, ...], ...] = (
        (
            "....OOOOOO....",
            "...ORRRRRRO...",
            "...ORWWWWRO...",
            "..OORRRRRROO..",
            ".ORLLRRRRLLRO.",
            ".ORRRRRRRROOO.",
            ".ODRRRRRRROWW.",
            "..ODDDDDDDO...",
            "...OO...OO....",
            "..ORRO..ORRO..",
            "..ODDO...ODDO.",
            "..OOOO...OOOO.",
            "..SSSS...SSSS.",
            "..............",
        ),
        (
            "..............",
            "....OOOOOO....",
            "...ORRRRRRO...",
            "...ORWWWWRO...",
            "..OORRRRRROO..",
            ".ORLLRRRRLLRO.",
            ".ORRRRRRRROOO.",
            ".ODRRRRRRROWW.",
            "..ODDDDDDDO...",
            "...OO...OO....",
            "...ORRO.ORRO..",
            "..ODDO..ODDO..",
            "..OOOO..OOOO..",
            "..SSSSSSSSSS..",
        ),
    )

    # 10x8 Mini Trailing Convoy Escort (20x16 px, faces RIGHT)
    _ESCORT_ROWS: Tuple[str, ...] = (
        "..OOOOOO..",
        ".ORRRWRO..",
        "ORRRRRRROO",
        "ODDDDDDDDO",
        ".OOGOOOGO.",
        "..OOOOOO..",
        "..SSSSSS..",
        "..........",
    )

    # 14x10 Amber Armored Tactical Motorcycle + Rider (28x20 px, faces RIGHT)
    _MOTO_FRAMES: Tuple[Tuple[str, ...], ...] = (
        (
            ".....OOOO.....",
            "....OCWWCO....",
            "....OCCCCO....",
            "...OAAAAAO....",
            "..OAAAAAAAO...",
            ".OAAAOOAAAWO..",
            "OOGGOOOOGGGO..",
            ".OKKO..OKKO...",
            "..OO....OO....",
            "..SSSSSSSS....",
        ),
        (
            "..............",
            ".....OOOO.....",
            "....OCWWCO....",
            "....OCCCCO....",
            "...OAAAAAO....",
            "..OAAAAAAAO...",
            ".OAAAOOAAAWO..",
            "OOKKOOOOKKKO..",
            ".OGGO..OGGO...",
            "..SSSSSSSS....",
        ),
    )

    # 10x12 Marching Tactical Trooper (20x24 px, faces RIGHT)
    _SOLDIER_FRAMES: Tuple[Tuple[str, ...], ...] = (
        (
            "...OOOO...",
            "..OTTTTO..",
            "..OTWWTO..",
            "..OCCCCO..",
            ".OBTTTTBOO",
            ".OBTTTTOWW",
            "..OTDDTO..",
            "..OO..OO..",
            ".OTTO..OO.",
            ".OOOO..OO.",
            "..SSSSSS..",
            "..........",
        ),
        (
            "..........",
            "...OOOO...",
            "..OTTTTO..",
            "..OTWWTO..",
            "..OCCCCO..",
            ".OBTTTTBOO",
            ".OBTTTTOWW",
            "..OTDDTO..",
            "...OOOO...",
            "..OO..OTTO",
            "..OO..OOOO",
            "..SSSSSS..",
        ),
    )

    # 20x14 Airborne Violet Transport Helicopter (40x28 px, faces RIGHT)
    _HELI_FRAMES: Tuple[Tuple[str, ...], ...] = (
        (
            "..WWWWWWOOOOOWWWWWW.",  # 0 wide rotor blur frame A
            ".........OO.........",  # 1 mast
            ".......OOOOOO.......",  # 2 top cowling
            "......OVVVVVVO......",  # 3 fuselage
            ".K...OVVVVCCVVO.....",  # 4 tail strobe + cyan cockpit
            "OOVVVOVVVVCCCVVO....",  # 5 tail boom + cabin
            ".OOOOOVVVVVVVVVO....",  # 6 lower hull
            "......ODDDDDDDO.....",  # 7 belly shadow
            ".......O....O.......",  # 8 skid struts
            ".....OOOOOOOOOO.....",  # 9 landing skid
            "....................",
            "....................",
            "....................",
            "....................",
        ),
        (
            ".....WWOOOOOOWW.....",  # 0 narrow rotor phase B
            ".........OO.........",
            ".......OOOOOO.......",
            "......OVVVVVVO......",
            ".R...OVVVVCCVVO.....",
            "OOVVVOVVVVCCCVVO....",
            ".OOOOOVVVVVVVVVO....",
            "......ODDDDDDDO.....",
            ".......O....O.......",
            ".....OOOOOOOOOO.....",
            "....................",
            "....................",
            "....................",
            "....................",
        ),
    )

    # 16x6 Translucent Helicopter Ground Shadow (32x12 px)
    _HELI_SHADOW_ROWS: Tuple[str, ...] = (
        "....SSSSSSSS....",
        "..SSSSSSSSSSSS..",
        ".SSSSSSSSSSSSSS.",
        "..SSSSSSSSSSSS..",
        "....SSSSSSSS....",
        "................",
    )

    # 7x9 Amber Pixel Alert '!' Badge for Halted Transports (14x18 px)
    _ALERT_ROWS: Tuple[str, ...] = (
        "..OOO..",
        ".OAAAO.",
        "OAAKAAO",
        "OAAKAAO",
        "OAAKAAO",
        "OAAAAAO",
        "OAAKAAO",
        ".OAAAO.",
        "..OOO..",
    )

    def __init__(self) -> None:
        self._cache: Dict[Tuple, pygame.Surface] = {}

    def draw_convoy(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        lead_unit_type: str,
        alive_count: int,
        facing_left: bool,
        trail_dir: Optional[Tuple[float, float]],
        anim_time: float,
    ) -> None:
        """Render the animated pixel-art dictator convoy + optional mini escort."""
        frame = int(anim_time * 6.5) % 2
        unit_kind = lead_unit_type.upper()

        # Optional mini trailing escort behind the lead vehicle when >= 3 units alive.
        if alive_count >= 3 and trail_dir is not None:
            ex = int(round(center[0] - trail_dir[0] * 21.0))
            ey = int(round(center[1] - trail_dir[1] * 21.0))
            esc_key = ("ESCORT", bool(facing_left))
            esc_surf = self._cache.get(esc_key)
            if esc_surf is None:
                esc_pmap: Dict[str, ColorRGBA] = {
                    "O": (7, 11, 10, 255),
                    "R": (198, 46, 52, 255),
                    "D": (118, 26, 30, 255),
                    "W": (*Palette.AMBER, 255),
                    "G": (62, 68, 72, 255),
                    "S": (5, 9, 8, 145),
                }
                esc_surf = bake_pixel_grid(
                    self._ESCORT_ROWS, esc_pmap, scale=self.SCALE, flip_x=facing_left
                )
                self._cache[esc_key] = esc_surf
            surface.blit(esc_surf, esc_surf.get_rect(center=(ex, ey)))

        # Tiny animated dark-smoke pixel exhaust puff behind the lead engine.
        smoke_phase = (anim_time * 3.8) % 1.0
        back_x = center[0] + (16 if facing_left else -16)
        puff_x = int(round(back_x + (6 if facing_left else -6) * smoke_phase)) // 2 * 2
        puff_y = int(round(center[1] - 4 - 8 * smoke_phase)) // 2 * 2
        pygame.draw.rect(surface, (92, 68, 70), pygame.Rect(puff_x, puff_y, 4, 4))

        # Main lead convoy vehicle sprite.
        key = ("CONVOY", unit_kind, frame, bool(facing_left))
        sprite = self._cache.get(key)
        if sprite is None:
            pmap: Dict[str, ColorRGBA] = {
                "O": (7, 11, 10, 255),
                "R": (*Palette.DANGER, 255),
                "C": (184, 42, 48, 255),
                "D": (124, 24, 28, 255),
                "L": (250, 128, 120, 255),
                "H": (*Palette.AMBER, 255),
                "W": (*Palette.FOREGROUND, 255),
                "K": (44, 52, 56, 255),
                "G": (96, 108, 114, 255),
                "S": (5, 9, 8, 170),
            }
            if unit_kind == "TRUCK":
                rows = self._TRUCK_FRAMES[frame]
            elif unit_kind == "ROBOT_SOLDIER":
                rows = self._MECH_FRAMES[frame]
            else:
                rows = self._TANK_FRAMES[frame]
            sprite = bake_pixel_grid(rows, pmap, scale=self.SCALE, flip_x=facing_left)
            self._cache[key] = sprite

        surface.blit(sprite, sprite.get_rect(center=(center[0], center[1] - 1)))

    def draw_moto(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        facing_left: bool,
        anim_time: float,
        halted: bool = False,
    ) -> None:
        """Render the 28x20 animated amber pixel tactical motorcycle + rider."""
        frame = 0 if halted else (int(anim_time * 9.0) % 2)
        key = ("MOTO", frame, bool(facing_left))
        sprite = self._cache.get(key)
        if sprite is None:
            pmap: Dict[str, ColorRGBA] = {
                "O": (7, 11, 10, 255),
                "A": (*Palette.AMBER, 255),
                "C": (*Palette.CYAN, 255),
                "W": (*Palette.FOREGROUND, 255),
                "K": (42, 48, 52, 255),
                "G": (120, 134, 140, 255),
                "S": (5, 9, 8, 155),
            }
            sprite = bake_pixel_grid(
                self._MOTO_FRAMES[frame], pmap, scale=self.SCALE, flip_x=facing_left
            )
            self._cache[key] = sprite
        surface.blit(sprite, sprite.get_rect(center=(center[0], center[1] - 2)))

    def draw_walking_soldier(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        facing_left: bool,
        anim_time: float,
        halted: bool = False,
    ) -> None:
        """Render a 20x24 animated marching tactical trooper."""
        frame = 0 if halted else (int(anim_time * 6.5) % 2)
        key = ("SOLDIER", frame, bool(facing_left))
        sprite = self._cache.get(key)
        if sprite is None:
            pmap: Dict[str, ColorRGBA] = {
                "O": (7, 11, 10, 255),
                "T": (*Palette.TEAL, 255),
                "D": (34, 110, 98, 255),
                "C": (*Palette.PRIMARY, 255),
                "B": (38, 62, 56, 255),
                "W": (*Palette.FOREGROUND, 255),
                "S": (5, 9, 8, 150),
            }
            sprite = bake_pixel_grid(
                self._SOLDIER_FRAMES[frame], pmap, scale=self.SCALE, flip_x=facing_left
            )
            self._cache[key] = sprite
        surface.blit(sprite, sprite.get_rect(center=(center[0], center[1] - 3)))

    def draw_halted_sign(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        anim_time: float,
    ) -> None:
        """Render a bobbing pixel amber '!' alert icon for HALTED transports."""
        key = ("HALTED_ALERT",)
        sprite = self._cache.get(key)
        if sprite is None:
            pmap: Dict[str, ColorRGBA] = {
                "O": (7, 11, 10, 255),
                "A": (*Palette.AMBER, 255),
                "K": (11, 18, 6, 255),
            }
            sprite = bake_pixel_grid(self._ALERT_ROWS, pmap, scale=self.SCALE)
            self._cache[key] = sprite
        bob = int(round(math.sin(anim_time * 7.0) * 2.0))
        surface.blit(sprite, sprite.get_rect(center=(center[0] + 13, center[1] - 11 + bob)))

    def draw_helicopter(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        *,
        facing_left: bool,
        anim_time: float,
    ) -> None:
        """Render an airborne 40x28 violet pixel helicopter with cast ground shadow."""
        frame = int(anim_time * 16.0) % 2
        hover = int(round(math.sin(anim_time * 5.0) * 1.5))

        # 1. Offset translucent ground shadow to convey genuine flight altitude.
        sh_key = ("HELI_SH",)
        sh_surf = self._cache.get(sh_key)
        if sh_surf is None:
            sh_surf = bake_pixel_grid(
                self._HELI_SHADOW_ROWS, {"S": (4, 8, 7, 105)}, scale=self.SCALE
            )
            self._cache[sh_key] = sh_surf
        surface.blit(sh_surf, sh_surf.get_rect(center=(center[0] + 6, center[1] + 15)))

        # 2. Helicopter fuselage + spinning pixel rotor blur.
        key = ("HELI", frame, bool(facing_left))
        sprite = self._cache.get(key)
        if sprite is None:
            pmap: Dict[str, ColorRGBA] = {
                "O": (7, 11, 10, 255),
                "V": (*Palette.VIOLET, 255),
                "D": (92, 68, 158, 255),
                "C": (*Palette.CYAN, 255),
                "W": (*Palette.FOREGROUND, 235),
                "K": (*Palette.FOREGROUND, 255),
                "R": (*Palette.DANGER, 255),
            }
            sprite = bake_pixel_grid(
                self._HELI_FRAMES[frame], pmap, scale=self.SCALE, flip_x=facing_left
            )
            self._cache[key] = sprite
        surface.blit(sprite, sprite.get_rect(center=(center[0], center[1] - 2 + hover)))
