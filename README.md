<h1 align="center">step-faces</h1>

<p align="center">
  <strong>Read STEP CAD files in Python and get each face's type, area, normal and neighbours.</strong>
</p>

<p align="center">
  Load a STEP file → get clean <code>FaceInfo</code> objects: surface type, area, centre of gravity, sample point &amp; normal, parameter bounds, <strong>face-to-face adjacency</strong>, and boundary edges.
</p>

<p align="center">
  For Python users of pythonocc-core / OpenCASCADE who need per-face geometry from STEP files without learning the whole OCC API.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.1.0-orange.svg" alt="Version 0.1.0">
  <img src="https://img.shields.io/badge/license-MIT-green.svg" alt="MIT License">
  <img src="https://img.shields.io/badge/python-3.9%2B-blue.svg" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/built%20on-pythonocc--core-orange.svg" alt="pythonocc-core">
</p>

<p align="center">
  <a href="./README.zh-CN.md">简体中文</a> · <a href="#why">Why</a> · <a href="#install">Install</a> · <a href="#quick-start">Quick Start</a> · <a href="#api">API</a>
</p>

---

## Why

[pythonocc-core](https://github.com/tpaviot/pythonocc-core) gives you the full power of OpenCASCADE — and its full learning curve. Doing something as basic as *"read this STEP file and tell me each face's area, normal, and which faces touch it"* means wrangling `TopExp_Explorer`, `BRep_Tool`, `BRepGProp`, `GeomLProp_SLProps`, surface casts, UV bounds, and orientation flags by hand.

`step-faces` is that boilerplate, done once and tested:

```python
from occ_step_geometry import read_step, collect_faces

shape = read_step("part.step")
for f in collect_faces(shape):
    print(f.index, f.type, round(f.area, 1), f.normal, f.adjacent_face_indices)
```

It returns plain frozen dataclasses (no OCC objects leak into your logic unless you ask for them), so the output is easy to print, diff, serialize, and unit-test.

---

## Install

```bash
# pythonocc-core ships via conda (it bundles the OpenCASCADE C++ libs)
conda install -c conda-forge pythonocc-core

git clone https://github.com/Rtiming/step-faces.git
cd step-faces
pip install -e .          # or just put occ_step_geometry/ on your path
```

> `pythonocc-core` is distributed through conda-forge, not PyPI. Everything else here is pure Python. The import name is `occ_step_geometry`.

---

## Quick Start

```python
from occ_step_geometry import (
    read_step, collect_faces, count_topology, get_bounding_box, print_face_report,
)

shape = read_step("part.step")

print(count_topology(shape))          # (n_faces, n_edges, n_vertices)
bb = get_bounding_box(shape)
print(bb.dx, bb.dy, bb.dz, bb.cx)     # size + center helpers

faces = collect_faces(shape)          # list[FaceInfo]
print_face_report(faces)              # pretty table to stdout

f = faces[0]
f.type                  # "plane" | "cylinder" | "cone" | "sphere" | ...
f.area                  # surface area
f.cog                   # centre of gravity (x, y, z)
f.normal                # representative outward normal
f.uv_bounds             # parameter-domain extent
f.adjacent_face_indices # indices of faces sharing an edge
f.boundary_edges        # per-edge length + endpoints + neighbours
```

Try it with no file at all — the demo builds an in-memory box:

```bash
python examples/inspect_step.py             # demo box
python examples/inspect_step.py part.step   # your file
```

---

## API

| Function | Returns |
|----------|---------|
| `read_step(path)` | the OCC `TopoDS_Shape` for a STEP file |
| `count_topology(shape)` | `(n_faces, n_edges, n_vertices)` |
| `get_bounding_box(shape)` | `BoundingBox` (with `dx/dy/dz`, `cx/cy/cz`) |
| `collect_faces(shape, sample_u_count=7, sample_v_count=7)` | `list[FaceInfo]` with adjacency + boundary edges |
| `sample_face_grid(face, u, v)` / `sample_face_dense(face_info, ...)` | grid / dense `SurfaceSample`s |
| `face_normal_and_sample_point(face)` | a robust on-surface point + normal |
| `surface_type_name(face)` / `face_area(face)` / `edge_length(edge)` / `get_uv_bounds(face)` | per-primitive queries |
| `print_face_report(faces)` | human-readable table |

Plus tiny dependency-free 3D helpers: `subtract`, `add`, `scale`, `dot`, `cross`, `norm`, `normalize`, `distance`, `mean_point`, `mean_vector`, `cumulative_polyline_lengths`.

All data objects (`FaceInfo`, `BoundingBox`, `SurfaceSample`, `UvBounds`, `BoundaryEdgeInfo`, `FaceSamplingGrid`) are frozen dataclasses.

### Notes

- Normals are evaluated on-surface and respect each face's orientation flag.
- Adjacency is built by matching shared edges with a geometric tolerance, so it works on imported STEP solids where topology isn't perfectly sewn.
- Public API and docs are English; some deep implementation comments are bilingual (English / Chinese).

---

## Testing

```bash
pip install pytest
python -m pytest tests/ -q   # self-contained: builds an OCC box, no STEP file needed
```

## Status

Version 0.1.0, first public release (June 2026). The tests build an OCC box in memory, so they need pythonocc-core but no STEP file. The repository was renamed from `occ-step-geometry` in December 2026; the import name did not change. See [CHANGELOG.md](CHANGELOG.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
