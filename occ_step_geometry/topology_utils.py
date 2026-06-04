"""Shared helper functions for topology-oriented sampling and stitching."""

from __future__ import annotations

from typing import Any

from .models import Point3D


DEFAULT_POINT_KEY_TOLERANCE = 1e-4
DEFAULT_POINT_DEDUP_TOLERANCE = 1e-7


def _linspace(start: float, stop: float, count: int) -> list[float]:
    """Return an evenly spaced sequence that includes both endpoints."""
    if count <= 1:
        return [0.5 * (start + stop)]
    step = (stop - start) / float(count - 1)
    return [start + step * index for index in range(count)]


def _shape_hash(shape: Any) -> int:
    """Return a stable OCC hash when available, otherwise fall back to object id."""
    try:
        return int(shape.HashCode(2_147_483_647))
    except Exception:
        return id(shape)


def _point_key(
    point: Point3D,
    tolerance: float = DEFAULT_POINT_KEY_TOLERANCE,
) -> tuple[int, int, int]:
    """Quantize a 3D point into an integer tuple for approximate matching."""
    inv = 1.0 / tolerance
    return (
        int(round(point[0] * inv)),
        int(round(point[1] * inv)),
        int(round(point[2] * inv)),
    )


def _deduplicate_points(
    points: list[Point3D],
    *,
    closed: bool = False,
    tolerance: float = DEFAULT_POINT_DEDUP_TOLERANCE,
) -> list[Point3D]:
    """Remove adjacent duplicate points while keeping closed-loop endpoints clean."""
    deduped: list[Point3D] = []
    tolerance_sq = tolerance * tolerance
    for point in points:
        if not deduped:
            deduped.append(point)
            continue
        delta_x = deduped[-1][0] - point[0]
        delta_y = deduped[-1][1] - point[1]
        delta_z = deduped[-1][2] - point[2]
        if (delta_x * delta_x + delta_y * delta_y + delta_z * delta_z) > tolerance_sq:
            deduped.append(point)
    if closed and len(deduped) > 1:
        delta_x = deduped[0][0] - deduped[-1][0]
        delta_y = deduped[0][1] - deduped[-1][1]
        delta_z = deduped[0][2] - deduped[-1][2]
        if (delta_x * delta_x + delta_y * delta_y + delta_z * delta_z) <= tolerance_sq:
            deduped.pop()
    return deduped
