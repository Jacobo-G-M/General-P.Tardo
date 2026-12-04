"""2D affine viewport projection, camera controls, and spatial hit-testing."""

from __future__ import annotations

import math
from typing import Any, List, Optional, Tuple

import pygame

from Models.bridge import Bridge


class Viewport2D:
    """Affine 2D projection mapping shared (x, y) world coordinates to screen pixels.

    Projects both the elevated graph (G_E) and maze graph (G_M) onto the same
    2D screen rectangle with uniform isotropic scaling so spatial overlays
    (surveillance radii R_v and effective weapon ranges R_ef) remain true
    circles. Supports cursor-centered zoom, middle/right-button panning, and
    pixel-space entity hit-testing without implementing any graph algorithms.
    """

    DEFAULT_PADDING: int = 56
    DEFAULT_VERTEX_HIT_RADIUS_PX: int = 18
    DEFAULT_EDGE_HIT_TOLERANCE_PX: int = 12
    ZOOM_STEP_FACTOR: float = 1.12

    def __init__(
        self,
        rect: pygame.Rect,
        *,
        min_zoom: float = 0.5,
        max_zoom: float = 4.0,
    ) -> None:
        """Initialize a 2D tactical viewport bound to a target screen rectangle.

        Args:
            rect: Screen-space bounding rectangle for the map canvas.
            min_zoom: Minimum allowed user zoom multiplier (> 0).
            max_zoom: Maximum allowed user zoom multiplier (>= min_zoom).

        Raises:
            ValueError: If zoom bounds are invalid.
        """
        if min_zoom <= 0.0 or max_zoom < min_zoom:
            raise ValueError("min_zoom must be > 0 and max_zoom must be >= min_zoom.")

        self.rect: pygame.Rect = pygame.Rect(rect)
        self._min_zoom: float = float(min_zoom)
        self._max_zoom: float = float(max_zoom)

        # World-space bounding box captured by fit_graphs().
        self._has_bounds: bool = False
        self._world_min_x: float = 0.0
        self._world_max_x: float = 100.0
        self._world_min_y: float = 0.0
        self._world_max_y: float = 100.0
        self._world_cx: float = 50.0
        self._world_cy: float = 50.0
        self._padding: int = self.DEFAULT_PADDING

        # Affine transform state: base scale from fit_graphs * interactive zoom + pan.
        self._base_scale: float = 1.0
        self._zoom: float = 1.0
        self._pan_x: float = 0.0
        self._pan_y: float = 0.0

        # Interactive pan drag state.
        self._is_panning: bool = False
        self._last_pan_pos: Optional[Tuple[int, int]] = None

    # -------------------------------------------------------------------------
    # Read-Only Camera Properties
    # -------------------------------------------------------------------------

    @property
    def zoom(self) -> float:
        """Return the current interactive zoom multiplier."""
        return self._zoom

    @property
    def scale(self) -> float:
        """Return the effective pixels-per-world-unit scale factor."""
        return self._base_scale * self._zoom

    @property
    def pan_offset(self) -> Tuple[float, float]:
        """Return the current screen-space pan offset (pan_x, pan_y) in pixels."""
        return (self._pan_x, self._pan_y)

    # -------------------------------------------------------------------------
    # Framing & Geometry Updates
    # -------------------------------------------------------------------------

    def set_rect(self, rect: pygame.Rect) -> None:
        """Update the viewport rectangle and recompute the auto-fit base scale.

        Args:
            rect: New screen-space rectangle after layout or window resize.
        """
        self.rect = pygame.Rect(rect)
        if self._has_bounds:
            self._recompute_base_scale()

    def reset_view(self) -> None:
        """Reset interactive zoom and pan back to the fitted framing."""
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._is_panning = False
        self._last_pan_pos = None

    def fit_graphs(
        self,
        elevated_graph: Optional[Any],
        maze_graph: Optional[Any],
        padding: int = DEFAULT_PADDING,
    ) -> None:
        """Auto-fit the shared 2D bounding box of G_E and G_M inside self.rect.

        Computes a uniform scale factor preserving aspect ratio and centers the
        combined world bounds inside ``self.rect`` with at least ``padding``
        pixels on each side.

        Args:
            elevated_graph: ElevatedGraph instance (G_E), or None.
            maze_graph: MazeGraph instance (G_M), or None.
            padding: Inner pixel margin around the fitted graphs (>= 0).
        """
        coords: List[Tuple[float, float]] = []
        for graph in (elevated_graph, maze_graph):
            if graph is None:
                continue
            vertices = self._extract_vertices(graph)
            for vertex in vertices:
                vx, vy = vertex.get_coords()
                if math.isfinite(vx) and math.isfinite(vy):
                    coords.append((float(vx), float(vy)))

        self._padding = max(0, int(padding))
        self.reset_view()

        if not coords:
            self._has_bounds = False
            self._world_min_x = 0.0
            self._world_max_x = 100.0
            self._world_min_y = 0.0
            self._world_max_y = 100.0
            self._world_cx = 50.0
            self._world_cy = 50.0
            self._base_scale = 1.0
            return

        xs = [pt[0] for pt in coords]
        ys = [pt[1] for pt in coords]
        self._world_min_x = min(xs)
        self._world_max_x = max(xs)
        self._world_min_y = min(ys)
        self._world_max_y = max(ys)
        self._world_cx = (self._world_min_x + self._world_max_x) * 0.5
        self._world_cy = (self._world_min_y + self._world_max_y) * 0.5
        self._has_bounds = True
        self._recompute_base_scale()

    def _recompute_base_scale(self) -> None:
        """Recompute the uniform base scale from stored world bounds and rect."""
        avail_w = max(1.0, float(self.rect.width - 2 * self._padding))
        avail_h = max(1.0, float(self.rect.height - 2 * self._padding))
        span_x = self._world_max_x - self._world_min_x
        span_y = self._world_max_y - self._world_min_y

        if span_x <= 1e-6 and span_y <= 1e-6:
            self._base_scale = 1.0
        elif span_x <= 1e-6:
            self._base_scale = avail_h / span_y
        elif span_y <= 1e-6:
            self._base_scale = avail_w / span_x
        else:
            self._base_scale = min(avail_w / span_x, avail_h / span_y)

    # -------------------------------------------------------------------------
    # Coordinate Conversions
    # -------------------------------------------------------------------------

    def world_to_screen_float(self, x: float, y: float) -> Tuple[float, float]:
        """Project world coordinates (x, y) to sub-pixel screen coordinates.

        Args:
            x: World X coordinate.
            y: World Y coordinate.

        Returns:
            Floating-point ``(px, py)`` tuple in Pygame surface space.
        """
        eff_scale = self.scale
        px = self.rect.centerx + self._pan_x + (float(x) - self._world_cx) * eff_scale
        py = self.rect.centery + self._pan_y + (float(y) - self._world_cy) * eff_scale
        return (px, py)

    def world_to_screen(self, x: float, y: float) -> Tuple[int, int]:
        """Project world coordinates (x, y) to integer screen pixel coordinates.

        Args:
            x: World X coordinate.
            y: World Y coordinate.

        Returns:
            Integer ``(px, py)`` screen pixel coordinates.
        """
        px, py = self.world_to_screen_float(x, y)
        return (int(round(px)), int(round(py)))

    def screen_to_world(self, px: float, py: float) -> Tuple[float, float]:
        """Unproject screen coordinates (px, py) back into shared world space.

        Args:
            px: Screen X coordinate in pixels.
            py: Screen Y coordinate in pixels.

        Returns:
            Floating-point ``(x, y)`` coordinates in the shared graph plane.
        """
        eff_scale = self.scale
        if eff_scale <= 1e-9:
            return (self._world_cx, self._world_cy)
        wx = self._world_cx + (float(px) - self.rect.centerx - self._pan_x) / eff_scale
        wy = self._world_cy + (float(py) - self.rect.centery - self._pan_y) / eff_scale
        return (wx, wy)

    def world_radius_to_pixels(self, radius: float) -> int:
        """Convert a world-space distance or radius into integer screen pixels.

        Args:
            radius: Radius in world units (e.g., surveillance R_v or range R_ef).

        Returns:
            Non-negative pixel radius (0 if ``radius <= 0``, otherwise >= 1).
        """
        value = float(radius)
        if not math.isfinite(value) or value <= 0.0:
            return 0
        return max(1, int(round(value * self.scale)))

    # -------------------------------------------------------------------------
    # Interactive Camera Events (Optional Zoom & Pan)
    # -------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Handle cursor-centered mouse-wheel zoom and right/middle-button pan.

        Left-clicks are intentionally never consumed here so screens can use
        them for entity selection via ``pick_entity``.

        Args:
            event: Incoming Pygame event.

        Returns:
            True if the viewport consumed the event; False otherwise.
        """
        if event.type == pygame.MOUSEWHEEL:
            mouse_pos = pygame.mouse.get_pos()
            if self.rect.collidepoint(mouse_pos) and event.y != 0:
                self._apply_zoom_at(mouse_pos, self.ZOOM_STEP_FACTOR ** float(event.y))
                return True
            return False

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button in (2, 3) and self.rect.collidepoint(event.pos):
                self._is_panning = True
                self._last_pan_pos = (int(event.pos[0]), int(event.pos[1]))
                return True
            return False

        if event.type == pygame.MOUSEBUTTONUP:
            if event.button in (2, 3) and self._is_panning:
                self._is_panning = False
                self._last_pan_pos = None
                return True
            return False

        if event.type == pygame.MOUSEMOTION:
            if self._is_panning and self._last_pan_pos is not None:
                cur_x, cur_y = int(event.pos[0]), int(event.pos[1])
                self._pan_x += float(cur_x - self._last_pan_pos[0])
                self._pan_y += float(cur_y - self._last_pan_pos[1])
                self._last_pan_pos = (cur_x, cur_y)
                return True
            return False

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_0, pygame.K_KP0, pygame.K_HOME):
                if self.rect.collidepoint(pygame.mouse.get_pos()):
                    self.reset_view()
                    return True
            return False

        return False

    def _apply_zoom_at(self, pivot_px: Tuple[int, int], factor: float) -> None:
        """Zoom while keeping the world point under pivot_px fixed on screen."""
        mx, my = float(pivot_px[0]), float(pivot_px[1])
        world_x, world_y = self.screen_to_world(mx, my)

        new_zoom = max(self._min_zoom, min(self._max_zoom, self._zoom * factor))
        if math.isclose(new_zoom, self._zoom, rel_tol=1e-9, abs_tol=1e-9):
            return

        self._zoom = new_zoom
        new_scale = self.scale
        self._pan_x = mx - self.rect.centerx - (world_x - self._world_cx) * new_scale
        self._pan_y = my - self.rect.centery - (world_y - self._world_cy) * new_scale

    # -------------------------------------------------------------------------
    # Spatial Hit-Testing
    # -------------------------------------------------------------------------

    def pick_entity(
        self,
        screen_pos: Tuple[int, int],
        elevated_graph: Optional[Any],
        maze_graph: Optional[Any],
        *,
        vertex_radius_px: int = DEFAULT_VERTEX_HIT_RADIUS_PX,
        edge_tolerance_px: int = DEFAULT_EDGE_HIT_TOLERANCE_PX,
    ) -> Optional[Tuple[str, str]]:
        """Identify the topmost graph entity located near screen_pos.

        Evaluation priority matches visual layering:
        1. Elevated vertices (``("elevated_vertex", vid)``) — bases, towers,
           candidates, helipads, and transit nodes.
        2. Maze vertices (``("maze_vertex", vid)``) — entry, exit, intersections.
        3. Dynamic bridges in G_E (``("bridge", eid)``).
        4. Maze corridors in G_M (``("corridor", cid)``).

        Within each layer, selects the closest entity inside its pixel hit
        threshold, breaking exact distance ties lexicographically by ID.

        Args:
            screen_pos: Mouse click position ``(px, py)`` in surface coordinates.
            elevated_graph: ElevatedGraph instance (G_E), or None.
            maze_graph: MazeGraph instance (G_M), or None.
            vertex_radius_px: Maximum pixel distance for vertex selection.
            edge_tolerance_px: Maximum pixel distance for bridge/corridor selection.

        Returns:
            Tuple ``(entity_kind, entity_id)`` or ``None`` if nothing was hit.
        """
        px, py = float(screen_pos[0]), float(screen_pos[1])
        if not self.rect.collidepoint(int(round(px)), int(round(py))):
            return None

        v_tol = max(1.0, float(vertex_radius_px))
        e_tol = max(1.0, float(edge_tolerance_px))

        # 1. Elevated graph vertices (highest visual priority).
        if elevated_graph is not None:
            hit_id = self._pick_closest_vertex(px, py, elevated_graph, v_tol)
            if hit_id is not None:
                return ("elevated_vertex", hit_id)

        # 2. Maze graph vertices.
        if maze_graph is not None:
            hit_id = self._pick_closest_vertex(px, py, maze_graph, v_tol)
            if hit_id is not None:
                return ("maze_vertex", hit_id)

        # 3. Bridges in G_E.
        if elevated_graph is not None:
            hit_id = self._pick_closest_edge(
                px, py, elevated_graph, e_tol, only_bridges=True
            )
            if hit_id is not None:
                return ("bridge", hit_id)

        # 4. Corridors in G_M.
        if maze_graph is not None:
            hit_id = self._pick_closest_edge(
                px, py, maze_graph, e_tol, only_bridges=False
            )
            if hit_id is not None:
                return ("corridor", hit_id)

        return None

    # -------------------------------------------------------------------------
    # Internal Geometry & Extraction Helpers
    # -------------------------------------------------------------------------

    def _pick_closest_vertex(
        self,
        px: float,
        py: float,
        graph: Any,
        max_dist_px: float,
    ) -> Optional[str]:
        """Return the ID of the closest vertex in graph within max_dist_px."""
        best_id: Optional[str] = None
        best_dist: float = max_dist_px

        for vertex in self._extract_vertices(graph):
            vid = vertex.get_id()
            vx, vy = vertex.get_coords()
            sx, sy = self.world_to_screen_float(vx, vy)
            dist = math.hypot(px - sx, py - sy)
            if dist <= max_dist_px:
                if (
                    best_id is None
                    or dist < best_dist - 1e-9
                    or (math.isclose(dist, best_dist, abs_tol=1e-9) and vid < best_id)
                ):
                    best_id = vid
                    best_dist = dist

        return best_id

    def _pick_closest_edge(
        self,
        px: float,
        py: float,
        graph: Any,
        max_dist_px: float,
        *,
        only_bridges: bool,
    ) -> Optional[str]:
        """Return the ID of the closest edge segment in graph within max_dist_px."""
        best_id: Optional[str] = None
        best_dist: float = max_dist_px

        for edge in self._extract_edges(graph):
            if only_bridges and not isinstance(edge, Bridge):
                continue

            u_id, v_id = edge.get_endpoints()
            u_vertex = graph.get_vertex(u_id)
            v_vertex = graph.get_vertex(v_id)
            if u_vertex is None or v_vertex is None:
                continue

            ux, uy = self.world_to_screen_float(*u_vertex.get_coords())
            vx, vy = self.world_to_screen_float(*v_vertex.get_coords())
            dist = self._point_to_segment_distance(px, py, ux, uy, vx, vy)

            eid = edge.get_id()
            if dist <= max_dist_px:
                if (
                    best_id is None
                    or dist < best_dist - 1e-9
                    or (math.isclose(dist, best_dist, abs_tol=1e-9) and eid < best_id)
                ):
                    best_id = eid
                    best_dist = dist

        return best_id

    @staticmethod
    def _point_to_segment_distance(
        px: float,
        py: float,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
    ) -> float:
        """Compute exact Euclidean distance from point (px, py) to segment AB."""
        dx = x2 - x1
        dy = y2 - y1
        seg_len_sq = dx * dx + dy * dy
        if seg_len_sq <= 1e-12:
            return math.hypot(px - x1, py - y1)

        t = ((px - x1) * dx + (py - y1) * dy) / seg_len_sq
        t_clamped = max(0.0, min(1.0, t))
        proj_x = x1 + t_clamped * dx
        proj_y = y1 + t_clamped * dy
        return math.hypot(px - proj_x, py - proj_y)

    @staticmethod
    def _extract_vertices(graph: Any) -> List[Any]:
        """Read all vertex objects from a Graph instance without mutating it."""
        if hasattr(graph, "vertices_by_id") and isinstance(graph.vertices_by_id, dict):
            return list(graph.vertices_by_id.values())
        return []

    @staticmethod
    def _extract_edges(graph: Any) -> List[Any]:
        """Read all edge objects from a Graph instance without mutating it."""
        if hasattr(graph, "edges_by_id") and isinstance(graph.edges_by_id, dict):
            return list(graph.edges_by_id.values())
        return []
