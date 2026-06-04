"""Geometry and topology helper layer.

Turns OpenCASCADE's low-level face / edge / vertex objects into convenient data:
- read a STEP file;
- count topology (faces / edges / vertices);
- sample face normals and a regular grid;
- build face-to-face adjacency;
- identify each face's boundary edges.

Callers work with the produced ``FaceInfo`` objects instead of touching the raw
OCC API directly.
"""

from __future__ import annotations

from dataclasses import replace
import math
from pathlib import Path

from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepAdaptor import BRepAdaptor_Curve
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.BRepBndLib import brepbndlib
from OCC.Core.BRepClass import BRepClass_FaceClassifier
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.BRepTools import breptools
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.GProp import GProp_GProps
from OCC.Core.GeomAbs import (
    GeomAbs_BSplineSurface,
    GeomAbs_BezierSurface,
    GeomAbs_Cone,
    GeomAbs_Cylinder,
    GeomAbs_OffsetSurface,
    GeomAbs_OtherSurface,
    GeomAbs_Plane,
    GeomAbs_Sphere,
    GeomAbs_SurfaceOfExtrusion,
    GeomAbs_SurfaceOfRevolution,
    GeomAbs_Torus,
)
from .topology_utils import DEFAULT_POINT_KEY_TOLERANCE, _linspace, _point_key, _shape_hash


# 将三维点量化为整数 key 时使用的容差。
EDGE_POINT_KEY_TOLERANCE = DEFAULT_POINT_KEY_TOLERANCE
# 通过边长匹配近似相同边时使用的容差。
EDGE_LENGTH_KEY_TOLERANCE = 1e-4
# 低于该长度的边，不参与近似共享边修正，避免短边噪声。
APPROX_SHARED_EDGE_MIN_LENGTH = 1.0
# 近似共享边允许的相对长度误差。
APPROX_SHARED_EDGE_REL_LENGTH_TOL = 2e-3
# 近似共享边两条曲线之间允许的最大平均距离。
APPROX_SHARED_EDGE_MAX_DISTANCE = 0.35
from OCC.Core.GeomLProp import GeomLProp_SLProps
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.TopAbs import (
    TopAbs_EDGE,
    TopAbs_EXTERNAL,
    TopAbs_FACE,
    TopAbs_FORWARD,
    TopAbs_IN,
    TopAbs_INTERNAL,
    TopAbs_ON,
    TopAbs_REVERSED,
    TopAbs_VERTEX,
)
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.gp import gp_Pnt2d

from .models import (
    BoundaryEdgeInfo,
    BoundingBox,
    FaceInfo,
    FaceSamplingGrid,
    SurfaceSample,
    UvBounds,
)

try:
    from OCC.Core.TopoDS import topods

    def cast_face(shape):
        """把 OCC Shape 安全转换为 Face。"""
        return topods.Face(shape)

    def cast_edge(shape):
        """把 OCC Shape 安全转换为 Edge。"""
        return topods.Edge(shape)

    def cast_vertex(shape):
        """把 OCC Shape 安全转换为 Vertex。"""
        return topods.Vertex(shape)
except Exception:
    try:
        from OCC.Core.TopoDS import topods_Edge, topods_Face, topods_Vertex

        def cast_face(shape):
            """兼容旧版 pythonOCC 的 Face 转换入口。"""
            return topods_Face(shape)

        def cast_edge(shape):
            """兼容旧版 pythonOCC 的 Edge 转换入口。"""
            return topods_Edge(shape)

        def cast_vertex(shape):
            """兼容旧版 pythonOCC 的 Vertex 转换入口。"""
            return topods_Vertex(shape)
    except Exception as exc:
        raise ImportError(
            "Current pythonOCC build exposes neither topods nor topods_Face."
        ) from exc


def count_topology(shape) -> tuple[int, int, int]:
    """统计一个 Shape 中的面、边、顶点数量。"""
    face_count = 0
    edge_count = 0
    vertex_count = 0

    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face_count += 1
        explorer.Next()

    explorer = TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        edge_count += 1
        explorer.Next()

    explorer = TopExp_Explorer(shape, TopAbs_VERTEX)
    while explorer.More():
        vertex_count += 1
        explorer.Next()

    return face_count, edge_count, vertex_count


def get_bounding_box(shape) -> BoundingBox:
    """计算 Shape 的三维包围盒。"""
    bbox = Bnd_Box()
    bbox.SetGap(0.0)
    brepbndlib.Add(shape, bbox)

    xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()
    return BoundingBox(
        xmin=xmin,
        ymin=ymin,
        zmin=zmin,
        xmax=xmax,
        ymax=ymax,
        zmax=zmax,
    )


def read_step(step_file_path: Path):
    """读取 STEP 文件并返回 OCC Shape。"""
    reader = STEPControl_Reader()
    status = reader.ReadFile(str(step_file_path))
    if status != IFSelect_RetDone:
        raise RuntimeError(f"Failed to read STEP file, status={status}")

    ok = reader.TransferRoots()
    if ok == 0:
        raise RuntimeError("STEP TransferRoots failed")

    return reader.OneShape()


def surface_type_name(face) -> str:
    """把 OCC 曲面类型枚举转换为更友好的字符串。"""
    surf = BRepAdaptor_Surface(face, True)
    surface_type = surf.GetType()
    mapping = {
        GeomAbs_Plane: "plane",
        GeomAbs_Cylinder: "cylinder",
        GeomAbs_Cone: "cone",
        GeomAbs_Sphere: "sphere",
        GeomAbs_Torus: "torus",
        GeomAbs_BezierSurface: "bezier",
        GeomAbs_BSplineSurface: "bspline",
        GeomAbs_SurfaceOfRevolution: "revolution",
        GeomAbs_SurfaceOfExtrusion: "extrusion",
        GeomAbs_OffsetSurface: "offset",
        GeomAbs_OtherSurface: "other",
    }
    return mapping.get(surface_type, f"unknown({int(surface_type)})")


def face_area(face):
    """返回面的面积和面积中心。"""
    props = GProp_GProps()
    brepgprop.SurfaceProperties(face, props)
    return props.Mass(), props.CentreOfMass()


def edge_length(edge) -> float:
    """返回边的三维长度。"""
    props = GProp_GProps()
    brepgprop.LinearProperties(edge, props)
    return props.Mass()


def _mid_uv(face) -> tuple[float, float]:
    """返回面参数域中心点。"""
    umin, umax, vmin, vmax = breptools.UVBounds(face)
    return 0.5 * (umin + umax), 0.5 * (vmin + vmax)


def get_uv_bounds(face) -> UvBounds:
    """读取面在 UV 参数域中的边界范围。"""
    umin, umax, vmin, vmax = breptools.UVBounds(face)
    return UvBounds(umin=umin, umax=umax, vmin=vmin, vmax=vmax)


def face_orientation_name(face) -> str:
    """把 OCC 面方向枚举转换为字符串。"""
    mapping = {
        TopAbs_FORWARD: "forward",
        TopAbs_REVERSED: "reversed",
        TopAbs_INTERNAL: "internal",
        TopAbs_EXTERNAL: "external",
    }
    return mapping.get(face.Orientation(), f"unknown({int(face.Orientation())})")


def _face_location_transform(face):
    """读取 face 的局部位姿变换。"""
    location = face.Location()
    try:
        if location.IsIdentity():
            return None
    except Exception:
        pass
    return location.Transformation()


def _apply_face_location_to_point_and_normal(face, point, normal):
    # STEP 子形状可能带有非单位的 TopLoc_Location。
    # 曲面评估得到的是底层几何曲面的局部坐标，所以这里必须把采样点和法向
    # 映射回 face 实际放置后的世界坐标系。
    transform = _face_location_transform(face)
    if transform is None:
        return point, normal
    point.Transform(transform)
    normal.Transform(transform)
    return point, normal


def _face_surface_props(face, u: float, v: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """在指定 UV 上采样三维点与法向。"""
    surf = BRepAdaptor_Surface(face, True)
    geom_surf = surf.Surface().Surface()
    props = GeomLProp_SLProps(geom_surf, u, v, 1, 1e-6)

    if not props.IsNormalDefined():
        raise RuntimeError("Surface normal is undefined at the sampled UV.")

    point = props.Value()
    normal = props.Normal()
    point, normal = _apply_face_location_to_point_and_normal(face, point, normal)
    if face.Orientation() == TopAbs_REVERSED:
        normal.Reverse()

    return (
        (point.X(), point.Y(), point.Z()),
        (normal.X(), normal.Y(), normal.Z()),
    )


def _is_uv_on_face(face, u: float, v: float, tolerance: float = 1e-7) -> bool:
    """判断某个 UV 点是否落在修剪后的 face 内部。"""
    classifier = None
    uv = gp_Pnt2d(u, v)
    try:
        classifier = BRepClass_FaceClassifier(face, uv, tolerance)
    except Exception:
        classifier = BRepClass_FaceClassifier()
        classifier.Perform(face, uv, tolerance)
    return classifier.State() in (TopAbs_IN, TopAbs_ON)


def face_normal_and_sample_point(face):
    """在面中心附近采样一个代表点和法向量。"""
    u, v = _mid_uv(face)
    surf = BRepAdaptor_Surface(face, True)
    geom_surf = surf.Surface().Surface()
    props = GeomLProp_SLProps(geom_surf, u, v, 1, 1e-6)

    if not props.IsNormalDefined():
        raise RuntimeError("Surface normal is undefined at the sampled UV.")

    point = props.Value()
    normal = props.Normal()
    point, normal = _apply_face_location_to_point_and_normal(face, point, normal)

    if face.Orientation() == TopAbs_REVERSED:
        normal.Reverse()

    return point, normal


def sample_face_grid(face, u_count: int = 7, v_count: int = 7) -> FaceSamplingGrid:
    """对单个面做规则 UV 网格采样。"""
    bounds = get_uv_bounds(face)
    u_values = _linspace(bounds.umin, bounds.umax, u_count)
    v_values = _linspace(bounds.vmin, bounds.vmax, v_count)

    grid_uvs = []
    grid_points = []
    grid_normals = []

    for v in v_values:
        row_uvs = []
        row_points = []
        row_normals = []
        for u in u_values:
            # 先判断 UV 是否在修剪后的有效区域内，再做曲面采样。
            if not _is_uv_on_face(face, u, v):
                row_uvs.append(None)
                row_points.append(None)
                row_normals.append(None)
                continue
            try:
                point, normal = _face_surface_props(face, u, v)
            except Exception:
                row_uvs.append(None)
                row_points.append(None)
                row_normals.append(None)
                continue
            row_uvs.append((u, v))
            row_points.append(point)
            row_normals.append(normal)
        grid_uvs.append(tuple(row_uvs))
        grid_points.append(tuple(row_points))
        grid_normals.append(tuple(row_normals))

    return FaceSamplingGrid(
        u_count=u_count,
        v_count=v_count,
        uvs=tuple(grid_uvs),
        points=tuple(grid_points),
        normals=tuple(grid_normals),
    )


def sample_face_dense(face_info: FaceInfo, u_count: int = 17, v_count: int = 17) -> list[SurfaceSample]:
    """把单个面采样成较稠密的 `SurfaceSample` 列表。"""
    grid = sample_face_grid(face_info.face, u_count=u_count, v_count=v_count)
    samples: list[SurfaceSample] = []
    for row_uvs, row_points, row_normals in zip(grid.uvs, grid.points, grid.normals):
        for uv, point, normal in zip(row_uvs, row_points, row_normals):
            if uv is None or point is None or normal is None:
                continue
            samples.append(
                SurfaceSample(
                    face_index=face_info.index,
                    uv=uv,
                    point=point,
                    normal=normal,
                )
            )
    return samples


def sample_faces_dense(face_infos, u_count: int = 17, v_count: int = 17) -> list[SurfaceSample]:
    """把多个面合并采样成一个统一样本列表。"""
    samples: list[SurfaceSample] = []
    for face_info in face_infos:
        samples.extend(sample_face_dense(face_info, u_count=u_count, v_count=v_count))
    return samples


def _distance3(a, b) -> float:
    """轻量级三维距离函数。"""
    return math.sqrt(
        (a[0] - b[0]) * (a[0] - b[0])
        + (a[1] - b[1]) * (a[1] - b[1])
        + (a[2] - b[2]) * (a[2] - b[2])
    )


def _edge_sample_midpoint(edge):
    """采样一条边的中点。

    优先按曲线参数中点取值；如果失败，再回退到端点平均。
    """
    try:
        adaptor = BRepAdaptor_Curve(edge)
        first = adaptor.FirstParameter()
        last = adaptor.LastParameter()
        point = adaptor.Value(0.5 * (first + last))
        return point.X(), point.Y(), point.Z()
    except Exception:
        vertices = _edge_vertices(edge)
        if len(vertices) >= 2:
            return (
                0.5 * (vertices[0][0] + vertices[-1][0]),
                0.5 * (vertices[0][1] + vertices[-1][1]),
                0.5 * (vertices[0][2] + vertices[-1][2]),
            )
        if vertices:
            return vertices[0]
        return 0.0, 0.0, 0.0


def _sample_edge_match_points(edge, sample_count: int = 9) -> tuple[tuple[float, float, float], ...]:
    """沿边离散采样若干点，用于近似共享边匹配。"""
    try:
        adaptor = BRepAdaptor_Curve(edge)
        first = adaptor.FirstParameter()
        last = adaptor.LastParameter()
        points = []
        for parameter in _linspace(first, last, max(2, sample_count)):
            point = adaptor.Value(parameter)
            xyz = (point.X(), point.Y(), point.Z())
            if not points or _distance3(points[-1], xyz) > 1e-7:
                points.append(xyz)
        if len(points) >= 2:
            return tuple(points)
    except Exception:
        pass
    vertices = _edge_vertices(edge)
    if len(vertices) >= 2:
        return vertices
    if vertices:
        return (vertices[0], vertices[0])
    return ()


def _edge_signature(edge) -> tuple[tuple[tuple[int, int, int], ...], tuple[int, int, int], int]:
    """构造边的粗略签名，用于快速桶分组。"""
    vertices = _edge_vertices(edge)
    vertex_keys = tuple(sorted(_point_key(vertex) for vertex in vertices))
    midpoint_key = _point_key(_edge_sample_midpoint(edge))
    length_key = int(round(edge_length(edge) / EDGE_LENGTH_KEY_TOLERANCE))
    return vertex_keys, midpoint_key, length_key


def _edge_vertices(edge) -> tuple[tuple[float, float, float], ...]:
    """提取边上的端点坐标。"""
    vertices = []
    explorer = TopExp_Explorer(edge, TopAbs_VERTEX)
    while explorer.More():
        vertex = cast_vertex(explorer.Current())
        point = BRep_Tool.Pnt(vertex)
        xyz = (point.X(), point.Y(), point.Z())
        if xyz not in vertices:
            vertices.append(xyz)
        explorer.Next()
    return tuple(vertices)


def _edge_curve_distance(
    points_a: tuple[tuple[float, float, float], ...],
    points_b: tuple[tuple[float, float, float], ...],
) -> float:
    """比较两组边采样点序列的平均距离。"""
    if not points_a or not points_b:
        return float("inf")
    count = min(len(points_a), len(points_b))
    if count <= 0:
        return float("inf")
    seq_a = points_a[:count]
    seq_b = points_b[:count]
    direct = sum(_distance3(point_a, point_b) for point_a, point_b in zip(seq_a, seq_b)) / float(count)
    reverse = sum(_distance3(point_a, point_b) for point_a, point_b in zip(seq_a, reversed(seq_b))) / float(count)
    return min(direct, reverse)


def _canonical_edge_record_id(record_by_id: dict[int, dict], edge_id: int) -> int:
    """跟踪边记录被合并后的规范 id。"""
    while True:
        record = record_by_id[edge_id]
        merged_into = record.get("merged_into")
        if merged_into is None:
            return edge_id
        edge_id = merged_into


def _merge_approximate_edge_records(
    edge_records: list[dict],
    *,
    face_to_edge_ids: dict[int, list[int]] | None = None,
) -> tuple[list[dict], dict[int, list[int]] | None]:
    """合并“几何上近似相同、但 OCC 没识别成同一条”的边记录。

    这是修复面邻接关系的关键步骤之一，尤其对导入质量一般的 STEP 模型很重要。
    """
    record_by_id = {record["id"]: record for record in edge_records}
    singleton_records = [
        record
        for record in edge_records
        if len(record["face_indices"]) == 1
        and record["length"] >= APPROX_SHARED_EDGE_MIN_LENGTH
        and len(record.get("sample_points", ())) >= 2
    ]
    if len(singleton_records) < 2:
        return edge_records, face_to_edge_ids

    best_match_by_id: dict[int, tuple[float, int]] = {}
    for index, record_a in enumerate(singleton_records):
        face_a = next(iter(record_a["face_indices"]))
        for record_b in singleton_records[index + 1 :]:
            face_b = next(iter(record_b["face_indices"]))
            if face_a == face_b:
                continue
            length_tol = max(
                EDGE_LENGTH_KEY_TOLERANCE,
                max(record_a["length"], record_b["length"]) * APPROX_SHARED_EDGE_REL_LENGTH_TOL,
            )
            if abs(record_a["length"] - record_b["length"]) > length_tol:
                continue
            match_distance = _edge_curve_distance(record_a["sample_points"], record_b["sample_points"])
            midpoint_distance = _distance3(record_a["midpoint"], record_b["midpoint"])
            max_distance = max(
                APPROX_SHARED_EDGE_MAX_DISTANCE,
                min(record_a["length"], record_b["length"]) * 0.01,
            )
            if match_distance > max_distance or midpoint_distance > max_distance:
                continue
            score = match_distance + 0.25 * midpoint_distance
            candidate_b = best_match_by_id.get(record_a["id"])
            if candidate_b is None or score < candidate_b[0]:
                best_match_by_id[record_a["id"]] = (score, record_b["id"])
            candidate_a = best_match_by_id.get(record_b["id"])
            if candidate_a is None or score < candidate_a[0]:
                best_match_by_id[record_b["id"]] = (score, record_a["id"])

    for edge_id, (_, other_id) in sorted(best_match_by_id.items()):
        if edge_id >= other_id:
            continue
        reverse = best_match_by_id.get(other_id)
        if reverse is None or reverse[1] != edge_id:
            continue
        primary_id = _canonical_edge_record_id(record_by_id, edge_id)
        secondary_id = _canonical_edge_record_id(record_by_id, other_id)
        if primary_id == secondary_id:
            continue
        primary = record_by_id[primary_id]
        secondary = record_by_id[secondary_id]
        if len(primary["face_indices"] | secondary["face_indices"]) != 2:
            continue
        primary["face_indices"].update(secondary["face_indices"])
        secondary["merged_into"] = primary_id

    active_records = [record for record in edge_records if record.get("merged_into") is None]
    if face_to_edge_ids is None:
        return active_records, None

    normalized_face_to_edge_ids: dict[int, list[int]] = {}
    for face_index, edge_ids in face_to_edge_ids.items():
        normalized = []
        for edge_id in edge_ids:
            canonical_id = _canonical_edge_record_id(record_by_id, edge_id)
            if canonical_id not in normalized:
                normalized.append(canonical_id)
        normalized_face_to_edge_ids[face_index] = normalized
    return active_records, normalized_face_to_edge_ids


def _collect_face_connectivity(face_infos):
    """根据共享边推导面的邻接关系与边界边信息。"""
    edge_records = []
    edge_buckets: dict[int, list[dict]] = {}
    edge_signature_buckets: dict[tuple[tuple[tuple[int, int, int], ...], tuple[int, int, int], int], list[dict]] = {}
    face_to_edge_ids: dict[int, list[int]] = {info.index: [] for info in face_infos}

    def match_edge_record(edge):
        bucket = edge_buckets.get(_shape_hash(edge), [])
        for record in bucket:
            try:
                if edge.IsSame(record["edge"]) or edge.IsEqual(record["edge"]):
                    return record
            except Exception:
                continue
        signature = _edge_signature(edge)
        for record in edge_signature_buckets.get(signature, []):
            if abs(record["length"] - edge_length(edge)) <= EDGE_LENGTH_KEY_TOLERANCE:
                return record
        return None

    # 先扫描所有面，把每条边登记到全局记录表中。
    for info in face_infos:
        explorer = TopExp_Explorer(info.face, TopAbs_EDGE)
        while explorer.More():
            edge = cast_edge(explorer.Current())
            record = match_edge_record(edge)
            if record is None:
                signature = _edge_signature(edge)
                record = {
                    "id": len(edge_records) + 1,
                    "edge": edge,
                    "length": edge_length(edge),
                    "vertices": _edge_vertices(edge),
                    "midpoint": _edge_sample_midpoint(edge),
                    "sample_points": _sample_edge_match_points(edge),
                    "face_indices": set(),
                    "signature": signature,
                }
                edge_records.append(record)
                edge_buckets.setdefault(_shape_hash(edge), []).append(record)
                edge_signature_buckets.setdefault(signature, []).append(record)
            if record["id"] not in face_to_edge_ids[info.index]:
                face_to_edge_ids[info.index].append(record["id"])
            record["face_indices"].add(info.index)
            explorer.Next()

    # 再做一次近似共享边合并，修正导入误差导致的“假断开”。
    edge_records, face_to_edge_ids = _merge_approximate_edge_records(
        edge_records,
        face_to_edge_ids=face_to_edge_ids,
    )

    face_to_adjacent: dict[int, set[int]] = {info.index: set() for info in face_infos}
    record_by_id = {record["id"]: record for record in edge_records}
    for record in edge_records:
        face_indices = sorted(record["face_indices"])
        for face_index in face_indices:
            face_to_adjacent[face_index].update(
                other_index for other_index in face_indices if other_index != face_index
            )

    face_to_boundary_edges: dict[int, tuple[BoundaryEdgeInfo, ...]] = {}
    for info in face_infos:
        boundary_edges = []
        for edge_id in face_to_edge_ids[info.index]:
            record = record_by_id[edge_id]
            adjacent = tuple(
                other_index
                for other_index in sorted(record["face_indices"])
                if other_index != info.index
            )
            boundary_edges.append(
                BoundaryEdgeInfo(
                    edge_index=edge_id,
                    length=record["length"],
                    vertices=record["vertices"],
                    adjacent_face_indices=adjacent,
                )
            )
        face_to_boundary_edges[info.index] = tuple(boundary_edges)

    return face_to_adjacent, face_to_boundary_edges


def collect_faces(shape, sample_u_count: int = 7, sample_v_count: int = 7) -> list[FaceInfo]:
    """从整个 Shape 中提取所有 `FaceInfo`。

    参数:
        shape:
            STEP 读取后的顶层 Shape。
        sample_u_count / sample_v_count:
            每个 face 规则采样网格的分辨率。

    返回:
        按遍历顺序编号的 `FaceInfo` 列表。
    """
    basic_infos: list[FaceInfo] = []
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    index = 1

    # 第一轮：逐个面采样基础几何信息。
    while explorer.More():
        face = cast_face(explorer.Current())
        area, cog = face_area(face)

        sample = None
        normal = None
        try:
            sample, normal = _face_surface_props(face, *_mid_uv(face))
        except Exception as exc:
            print(f"[warning] Face {index} normal sampling failed: {exc}")

        basic_infos.append(
            FaceInfo(
                index=index,
                face=face,
                type=surface_type_name(face),
                area=area,
                cog=(cog.X(), cog.Y(), cog.Z()),
                sample=sample,
                normal=normal,
                uv_bounds=get_uv_bounds(face),
                face_orientation=face_orientation_name(face),
                sample_grid=sample_face_grid(face, u_count=sample_u_count, v_count=sample_v_count),
            )
        )

        index += 1
        explorer.Next()

    # 第二轮：统一建立面邻接关系和边界边摘要。
    face_to_adjacent, face_to_boundary_edges = _collect_face_connectivity(basic_infos)

    return [
        replace(
            info,
            adjacent_face_indices=tuple(sorted(face_to_adjacent[info.index])),
            boundary_edges=face_to_boundary_edges[info.index],
        )
        for info in basic_infos
    ]


def print_face_report(face_infos, max_rows=None):
    """把面摘要打印成表格，方便人工检查。"""
    print("=" * 140)
    print("Face report")
    print("index | type       | area           | center(x, y, z)                            | sample(x, y, z)                            | normal(nx, ny, nz)")
    print("-" * 140)

    rows = face_infos if max_rows is None else face_infos[:max_rows]
    for info in rows:
        sample_str = "FAILED"
        if info.sample is not None:
            sample = info.sample
            sample_str = f"({sample[0]: .3f}, {sample[1]: .3f}, {sample[2]: .3f})"

        normal_str = "FAILED"
        if info.normal is not None:
            normal = info.normal
            normal_str = f"({normal[0]: .4f}, {normal[1]: .4f}, {normal[2]: .4f})"

        cog = info.cog
        print(
            f"{info.index:4d} | "
            f"{info.type:<10} | "
            f"{info.area:14.6f} | "
            f"({cog[0]: .3f}, {cog[1]: .3f}, {cog[2]: .3f}) | "
            f"{sample_str:<41} | "
            f"{normal_str}"
        )

    if max_rows is not None and len(face_infos) > max_rows:
        print("-" * 140)
        print(f"Showing first {max_rows} faces only; total faces = {len(face_infos)}")

    print("=" * 140)
