"""Lightweight 3D vector and polyline helpers.

These functions are intentionally tiny, stateless and pure:
- no OpenCASCADE dependency;
- reusable across the geometry layer;
- easy to unit-test.
"""

from __future__ import annotations

from .models import Point3D, Vector3D


def subtract(a: Point3D, b: Point3D) -> Vector3D:
    """Return the vector ``a - b``."""
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a: Point3D, b: Vector3D) -> Point3D:
    """Return the point ``a + b``."""
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def scale(v: Vector3D, scalar: float) -> Vector3D:
    """Scale a vector by a scalar."""
    return (v[0] * scalar, v[1] * scalar, v[2] * scalar)


def dot(a: Vector3D, b: Vector3D) -> float:
    """Vector dot product."""
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vector3D, b: Vector3D) -> Vector3D:
    """Vector cross product."""
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def norm(v: Vector3D) -> float:
    """Vector length."""
    return dot(v, v) ** 0.5


def normalize(v: Vector3D, *, tolerance: float = 1e-12) -> Vector3D | None:
    """Return the unit vector.

    Args:
        v: the vector to normalize.
        tolerance: if the length is below this, the vector is treated as
            degenerate and ``None`` is returned.
    """
    length = norm(v)
    if length <= tolerance:
        return None
    return scale(v, 1.0 / length)


def distance(a: Point3D, b: Point3D) -> float:
    """Euclidean distance between two points."""
    return norm(subtract(a, b))


def mean_point(points) -> Point3D:
    """Geometric centre of a set of points."""
    points = list(points)
    if not points:
        raise ValueError("mean_point() requires at least one point.")
    count = float(len(points))
    return (
        sum(point[0] for point in points) / count,
        sum(point[1] for point in points) / count,
        sum(point[2] for point in points) / count,
    )


def mean_vector(vectors) -> Vector3D:
    """Component-wise mean of a set of vectors."""
    vectors = list(vectors)
    if not vectors:
        raise ValueError("mean_vector() requires at least one vector.")
    count = float(len(vectors))
    return (
        sum(vector[0] for vector in vectors) / count,
        sum(vector[1] for vector in vectors) / count,
        sum(vector[2] for vector in vectors) / count,
    )


def cumulative_polyline_lengths(points) -> list[float]:
    """Return cumulative arc-length along a polyline.

    For input ``[p0, p1, p2]`` this returns
    ``[0, |p1-p0|, |p1-p0|+|p2-p1|]``.
    """
    points = list(points)
    if not points:
        return []
    lengths = [0.0]
    total = 0.0
    for index in range(1, len(points)):
        total += distance(points[index], points[index - 1])
        lengths.append(total)
    return lengths
