#!/usr/bin/env python3
"""
Inspect a STEP file (or a built-in demo box) and print a per-face report.

Usage:
    python examples/inspect_step.py                # uses a demo box (no file needed)
    python examples/inspect_step.py part.step      # inspects your STEP file
"""

import sys

from occ_step_geometry import (
    collect_faces,
    count_topology,
    get_bounding_box,
    print_face_report,
    read_step,
)


def _demo_shape():
    from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox

    return BRepPrimAPI_MakeBox(100.0, 60.0, 30.0).Shape()


def main():
    if len(sys.argv) > 1:
        path = sys.argv[1]
        print(f"Reading STEP: {path}")
        shape = read_step(path)
    else:
        print("No STEP path given — using a 100x60x30 demo box.")
        shape = _demo_shape()

    n_faces, n_edges, n_verts = count_topology(shape)
    print(f"Topology: {n_faces} faces, {n_edges} edges, {n_verts} vertices")

    bb = get_bounding_box(shape)
    print(f"Bounding box: dx={bb.dx:.2f} dy={bb.dy:.2f} dz={bb.dz:.2f}")
    print(f"Center: ({bb.cx:.2f}, {bb.cy:.2f}, {bb.cz:.2f})\n")

    faces = collect_faces(shape)
    print_face_report(faces)


if __name__ == "__main__":
    main()
