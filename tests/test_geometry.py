"""Smoke tests for the geometry layer, using an in-memory OCC box.

No external STEP file is required; the box is built with BRepPrimAPI so the
tests are fully self-contained.
"""

import math

import pytest

OCC = pytest.importorskip("OCC.Core.BRepPrimAPI")

from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox  # noqa: E402

from occ_step_geometry import (  # noqa: E402
    collect_faces,
    count_topology,
    cumulative_polyline_lengths,
    distance,
    get_bounding_box,
    normalize,
)


@pytest.fixture(scope="module")
def box():
    # A 100 x 60 x 30 box.
    return BRepPrimAPI_MakeBox(100.0, 60.0, 30.0).Shape()


def test_topology_counts(box):
    n_faces, n_edges, n_verts = count_topology(box)
    assert n_faces == 6
    assert n_edges == 24  # each of 12 cube edges is shared, counted per-face


def test_bounding_box(box):
    bb = get_bounding_box(box)
    assert math.isclose(bb.dx, 100.0, abs_tol=1e-6)
    assert math.isclose(bb.dy, 60.0, abs_tol=1e-6)
    assert math.isclose(bb.dz, 30.0, abs_tol=1e-6)


def test_collect_faces_areas_and_adjacency(box):
    faces = collect_faces(box)
    assert len(faces) == 6
    # Areas must be the three distinct face areas of the box.
    areas = sorted(round(f.area, 3) for f in faces)
    assert areas == [1800.0, 1800.0, 3000.0, 3000.0, 6000.0, 6000.0]

    for f in faces:
        assert f.type == "plane"
        assert f.normal is not None
        # Each box face is adjacent to exactly 4 of the other 5 faces
        # (every face except the one opposite it).
        assert len(f.adjacent_face_indices) == 4
        assert f.index not in f.adjacent_face_indices


def test_math_helpers():
    assert math.isclose(distance((0, 0, 0), (3, 4, 0)), 5.0)
    assert normalize((0.0, 0.0, 0.0)) is None
    assert cumulative_polyline_lengths([(0, 0, 0), (3, 4, 0), (3, 4, 12)]) == [0.0, 5.0, 17.0]
