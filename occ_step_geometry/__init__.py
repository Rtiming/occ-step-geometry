"""
occ_step_geometry — a small, friendly helper layer over pythonocc-core (OpenCASCADE).

Load a STEP file and get back ``FaceInfo`` objects with surface type, area,
centre of gravity, a sample point and normal, parameter bounds, orientation,
face-to-face adjacency, and boundary edges — plus a handful of pure 3D vector /
polyline helpers.

Quick start::

    from occ_step_geometry import read_step, collect_faces

    shape = read_step("part.step")
    faces = collect_faces(shape)
    for f in faces:
        print(f.index, f.type, round(f.area, 2), f.adjacent_face_indices)
"""

from __future__ import annotations

from .models import (
    BoundaryEdgeInfo,
    BoundingBox,
    FaceInfo,
    FaceSamplingGrid,
    Point3D,
    SurfaceSample,
    UvBounds,
    UvPoint,
    Vector3D,
)
from .math3d import (
    add,
    cross,
    cumulative_polyline_lengths,
    distance,
    dot,
    mean_point,
    mean_vector,
    norm,
    normalize,
    scale,
    subtract,
)
from .geometry import (
    collect_faces,
    count_topology,
    edge_length,
    face_area,
    face_normal_and_sample_point,
    face_orientation_name,
    get_bounding_box,
    get_uv_bounds,
    print_face_report,
    read_step,
    sample_face_dense,
    sample_face_grid,
    sample_faces_dense,
    surface_type_name,
)

__all__ = [
    # models
    "BoundaryEdgeInfo",
    "BoundingBox",
    "FaceInfo",
    "FaceSamplingGrid",
    "Point3D",
    "SurfaceSample",
    "UvBounds",
    "UvPoint",
    "Vector3D",
    # math3d
    "add",
    "cross",
    "cumulative_polyline_lengths",
    "distance",
    "dot",
    "mean_point",
    "mean_vector",
    "norm",
    "normalize",
    "scale",
    "subtract",
    # geometry
    "collect_faces",
    "count_topology",
    "edge_length",
    "face_area",
    "face_normal_and_sample_point",
    "face_orientation_name",
    "get_bounding_box",
    "get_uv_bounds",
    "print_face_report",
    "read_step",
    "sample_face_dense",
    "sample_face_grid",
    "sample_faces_dense",
    "surface_type_name",
]
