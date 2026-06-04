<h1 align="center">occ-step-geometry</h1>

<p align="center">
  <strong>pythonocc 一直没给你的那层"友好 STEP 读取封装"。</strong>
</p>

<p align="center">
  读入 STEP → 得到干净的 <code>FaceInfo</code>：曲面类型、面积、重心、采样点与法向、参数域范围、<strong>面-面邻接关系</strong>、边界边。
</p>

<p align="center">
  <a href="./README.md">English</a> · <a href="#为什么">为什么</a> · <a href="#安装">安装</a> · <a href="#快速开始">快速开始</a>
</p>

---

## 为什么

pythonocc-core 给了你 OpenCASCADE 的全部能力，也给了你它全部的学习曲线。哪怕只是想做一件最基础的事——"读这个 STEP，告诉我每个面的面积、法向、和哪些面相邻"——你都得手动摆弄 `TopExp_Explorer`、`BRep_Tool`、`BRepGProp`、`GeomLProp_SLProps`、曲面类型转换、UV 范围、朝向标志。

occ-step-geometry 就是把这堆样板代码一次写好、测好：

```python
from occ_step_geometry import read_step, collect_faces

shape = read_step("part.step")
for f in collect_faces(shape):
    print(f.index, f.type, round(f.area, 1), f.normal, f.adjacent_face_indices)
```

它返回的是纯 frozen dataclass（除非你主动要，OCC 对象不会泄进你的业务逻辑），所以结果容易打印、对比、序列化和单测。

---

## 安装

```bash
# pythonocc-core 通过 conda 分发（自带 OpenCASCADE 的 C++ 库）
conda install -c conda-forge pythonocc-core

git clone https://github.com/Rtiming/occ-step-geometry.git
cd occ-step-geometry
pip install -e .
```

pythonocc-core 走 conda-forge，不在 PyPI 上。除它之外本库是纯 Python。

---

## 快速开始

```python
from occ_step_geometry import (
    read_step, collect_faces, count_topology, get_bounding_box, print_face_report,
)

shape = read_step("part.step")
print(count_topology(shape))          # (面数, 边数, 顶点数)
bb = get_bounding_box(shape)
print(bb.dx, bb.dy, bb.dz, bb.cx)

faces = collect_faces(shape)          # list[FaceInfo]
print_face_report(faces)

f = faces[0]
f.type                    # plane / cylinder / cone / sphere ...
f.area                    # 面积
f.cog                     # 重心
f.normal                  # 代表性外法向
f.adjacent_face_indices   # 共享边的相邻面索引
f.boundary_edges          # 每条边界边的长度/端点/邻面
```

不需要任何文件也能试——demo 会在内存里构造一个立方体：

```bash
python examples/inspect_step.py             # 演示立方体
python examples/inspect_step.py part.step   # 你的文件
```

---

## 说明

- 法向在曲面上求值，并遵循每个面的朝向标志。
- 邻接关系通过带几何容差的共享边匹配建立，因此对拓扑未完美缝合的导入 STEP 实体也有效。
- 公开 API 和文档为英文；部分深层实现注释为中英双语。

## 测试

```bash
pip install pytest
python -m pytest tests/ -q   # 自包含：构造一个 OCC 立方体，无需 STEP 文件
```

## 许可

MIT
