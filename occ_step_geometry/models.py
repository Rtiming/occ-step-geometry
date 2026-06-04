"""Shared geometry data models.

Plain, immutable value objects describing points, vectors, sampling results and
per-face summaries, so every module agrees on the same data shapes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# A 3D point ``(x, y, z)``.
Point3D = tuple[float, float, float]
# A 3D vector ``(vx, vy, vz)``.
Vector3D = tuple[float, float, float]
# A point ``(u, v)`` in a surface's parameter domain.
UvPoint = tuple[float, float]


@dataclass(frozen=True)
class UvBounds:
    """Parameter-domain extent of a face."""

    umin: float
    umax: float
    vmin: float
    vmax: float


@dataclass(frozen=True)
class BoundaryEdgeInfo:
    """Summary of one boundary edge of a face."""

    edge_index: int
    length: float
    vertices: tuple[Point3D, ...]
    adjacent_face_indices: tuple[int, ...] = ()


@dataclass(frozen=True)
class FaceSamplingGrid:
    """Regular-grid sampling result over a face.

    Groups the ``u/v`` samples, their 3D points and surface normals so they can
    be reused for dense sampling, visualization and debugging.
    """

    u_count: int
    v_count: int
    uvs: tuple[tuple[UvPoint | None, ...], ...]
    points: tuple[tuple[Point3D | None, ...], ...]
    normals: tuple[tuple[Vector3D | None, ...], ...]


@dataclass(frozen=True)
class SurfaceSample:
    """A single discrete sample on a surface."""

    face_index: int
    uv: UvPoint
    point: Point3D
    normal: Vector3D


@dataclass(frozen=True)
class BoundingBox:
    """An axis-aligned 3D bounding box."""

    xmin: float
    ymin: float
    zmin: float
    xmax: float
    ymax: float
    zmax: float

    @property
    def dx(self) -> float:
        """Size along X."""
        return self.xmax - self.xmin

    @property
    def dy(self) -> float:
        """Size along Y."""
        return self.ymax - self.ymin

    @property
    def dz(self) -> float:
        """Size along Z."""
        return self.zmax - self.zmin

    @property
    def cx(self) -> float:
        """Center X."""
        return 0.5 * (self.xmin + self.xmax)

    @property
    def cy(self) -> float:
        """Center Y."""
        return 0.5 * (self.ymin + self.ymax)

    @property
    def cz(self) -> float:
        """Center Z."""
        return 0.5 * (self.zmin + self.zmax)


@dataclass(frozen=True)
class FaceInfo:
    """A complete summary of one STEP face.

    This is the central object the toolkit produces for each face: its type,
    area, centre of gravity, a representative sample point and normal, parameter
    bounds, orientation, the indices of adjacent faces, its boundary edges, and
    an optional regular sampling grid.
    """

    index: int
    face: Any
    type: str
    area: float
    cog: Point3D
    sample: Point3D | None
    normal: Vector3D | None
    uv_bounds: UvBounds | None = None
    face_orientation: str | None = None
    adjacent_face_indices: tuple[int, ...] = ()
    boundary_edges: tuple[BoundaryEdgeInfo, ...] = ()
    sample_grid: FaceSamplingGrid | None = None
