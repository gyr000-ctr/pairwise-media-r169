"""scanfill —— 定死边界规则的三角形扫描线填充（仅标准库）。

边界规则（全模块唯一、与顶点给出顺序无关）
------------------------------------------
像素 ``(x, y)`` 是整数格点样本，画布覆盖 ``x in [0, width)``、
``y in [0, height)`` 的整数格点行/列。扫描线逐整数行 ``y`` 推进：

1. 每条非水平边按 ``y`` 归一化为下端点 ``(x0, y0)``、上端点
   ``(x1, y1)``（``y0 < y1``），边记录为
   ``(y0, y1, x0, x1)``；扫描行 ``y`` 上的交点由参数式
   ``x = x0 + (x1 - x0) * (y - y0) / (y1 - y0)`` 直接求值。
2. 活动边表（AET）按扫描线维护：``y0 <= y`` 的边在本行加入，
   ``y1 <= y`` 的边在本行相交前删除 —— 即边在扫描方向上采用
   **半开区间 ``[y0, y1)``**（顶点行只保留“从该顶点出发”的边，
   结束于该顶点的边不计入）。
3. 本行所有活动边的交点 ``x`` 排序后两两配对，得到截面区间
   ``[xl, xr]``。像素列采用 **左闭右开** 映射：
   ``x in [ceil(xl), ceil(xr))``，再裁剪到 ``[0, width)``。
   行号本身只遍历 ``[0, height)``。

这套约定等价于扫描线版本的 top-left（上/左边界归属）规则：
共享同一条边的两个相邻三角形，在同一扫描线上把共享边分别视为
右端点（右开，排除）与左端点（左闭，包含），因此共享边上的
像素恰好只被一个三角形覆盖，``shared(a, b) == 0`` 对边相邻
三角形成立；不会出现逐像素三次点内测试。

异常与边界行为
--------------
* ``ScanFill(width, height)``：width/height 必须是 ``int`` 且
  ``>= 1``（bool 是 int 子类，按 1/0 处理），否则 ``ValueError``。
* 三角形必须是 3 个二维顶点；空序列（空三角形列表）返回空覆盖、
  ``rule_hits/covered`` 为 0、``shared`` 为 0，不抛异常。
* 任一顶点含 NaN 或非有限数 -> ``ValueError``。
* 三点共线（有向面积叉积恰为 0，含重复顶点）-> ``ValueError``。
* 顶点坐标允许落在画布外：光栅化时统一裁剪，完全不相交时
  ``fill`` 返回 ``[]``（确定行为，与 ``offscreen_empty`` 一致）；
  恰好在画布外边界线上（如 ``x == width``）的顶点合法。
"""

import math

__all__ = ["ScanFill"]


def _validate_tri(tri):
    """校验并归一化三角形。

    返回 ``[(x, y), (x, y), (x, y)]``（float）；空三角形列表返回
    ``None``（调用方据此返回空结果）。非法输入抛 ``ValueError``。
    """
    if tri is None:
        return None
    try:
        n = len(tri)
    except TypeError as exc:
        raise ValueError("triangle must be a sequence of 3 vertices") from exc
    if n == 0:
        return None
    if n != 3:
        raise ValueError("triangle must contain exactly 3 vertices")

    verts = []
    for v in tri:
        try:
            x, y = v
        except (TypeError, ValueError) as exc:
            raise ValueError("each triangle vertex must be a (x, y) pair") from exc
        try:
            xf = float(x)
            yf = float(y)
        except (TypeError, ValueError) as exc:
            raise ValueError("triangle vertex coordinates must be numbers") from exc
        if math.isnan(xf) or math.isnan(yf):
            raise ValueError("triangle vertex contains NaN")
        if not (math.isfinite(xf) and math.isfinite(yf)):
            raise ValueError("triangle vertex coordinates must be finite")
        verts.append((xf, yf))

    (ax, ay), (bx, by), (cx, cy) = verts
    area2 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if area2 == 0.0:
        raise ValueError("degenerate triangle: three vertices are collinear")
    return verts


def _on_edge(px, py, ax, ay, bx, by):
    """整数格点 (px, py) 是否精确落在边段 (a)-(b) 上。"""
    cross = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
    if cross != 0.0:
        return False
    return (min(ax, bx) <= px <= max(ax, bx)
            and min(ay, by) <= py <= max(ay, by))


class ScanFill:
    """活动边表扫描线三角形填充器。

    用法::

        sf = ScanFill(8, 8)
        sf.fill(((0, 0), (1, 0), (0, 1)))  # [(0, 0)]
        sf.covered(tri)                    # == len(sf.fill(tri))
        sf.rule_hits(tri)                  # 落在规则边上的像素数
        sf.shared(t1, t2)                  # 两三角形共同覆盖像素数
    """

    def __init__(self, width, height):
        if not isinstance(width, int) or width < 1:
            raise ValueError("width must be an integer >= 1")
        if not isinstance(height, int) or height < 1:
            raise ValueError("height must be an integer >= 1")
        self.width = width
        self.height = height

    # ------------------------------------------------------------------
    # 核心：活动边表 + 扫描线推进（无逐像素点内测试）
    # ------------------------------------------------------------------
    def _rasterize(self, verts):
        """按定死的半开边界规则光栅化已校验的三角形。

        返回按 ``(y, x)`` 升序排列的 ``(x, y)`` 整数像素列表。
        """
        w = self.width
        h = self.height

        # 构造边表：只保留非水平边，并按扫描方向（y 升序）归一化。
        # 每条边为 (y_low, y_high, x_at_y_low, x_at_y_high)，
        # 交点在每个扫描行直接由端点参数式求值（不做逐行累加，
        # 避免浮点漂移把恰好落在整数格点上的边界像素推到另一侧）。
        edges = []
        for i in range(3):
            x0, y0 = verts[i]
            x1, y1 = verts[(i + 1) % 3]
            if y0 == y1:
                # 水平边不产生扫描交点；其端点由相邻两条非水平边在
                # 同一扫描行上的交点体现，跨度映射自然覆盖其内部像素。
                continue
            if y0 > y1:
                x0, x1 = x1, x0
                y0, y1 = y1, y0
            edges.append((y0, y1, x0, x1))
        edges.sort(key=lambda e: e[0])

        y_min = min(v[1] for v in verts)
        y_max = max(v[1] for v in verts)
        # 与半开 y 规则一致：首个可能有交点的整数行 = ceil(y_min)，
        # 最后一行满足 y < y_max，即 ceil(y_max) - 1；再裁剪到画布。
        row_start = max(0, math.ceil(y_min))
        row_end = min(h - 1, math.ceil(y_max) - 1)
        if row_start > row_end:
            return []

        pixels = []
        active = []  # 活动边表：元素即归一化边 (y0, y1, x0, x1)
        edge_idx = 0
        n_edges = len(edges)
        w_clip = float(w) + 1.0

        for y in range(row_start, row_end + 1):
            # 1) 入表：下端点已到达本行的边加入活动边表。
            while edge_idx < n_edges and edges[edge_idx][0] <= y:
                active.append(edges[edge_idx])
                edge_idx += 1

            # 2) 出表：y_high <= y 的边在本行相交前移除（半开 [y0, y1)）。
            if active:
                active = [e for e in active if e[1] > y]

            # 3) 收集本行各活动边的交点 x（参数式直接求值），排序配对。
            if len(active) >= 2:
                xs = []
                for y0, y1, x0, x1 in active:
                    xs.append(x0 + (x1 - x0) * (y - y0) / (y1 - y0))
                xs.sort()
                for k in range(0, len(xs) - 1, 2):
                    xl = xs[k]
                    xr = xs[k + 1]
                    if xl > xr:
                        xl, xr = xr, xl
                    # 非有限交点（极端坐标溢出）按画布外处理。
                    if not math.isfinite(xl):
                        xl = -1.0 if xl < 0 else w_clip
                    if not math.isfinite(xr):
                        xr = -1.0 if xr < 0 else w_clip
                    # 钳到与画布列相邻的安全范围，避免巨型 ceil/range。
                    if xl < -1.0:
                        xl = -1.0
                    elif xl > w_clip:
                        xl = w_clip
                    if xr < -1.0:
                        xr = -1.0
                    elif xr > w_clip:
                        xr = w_clip

                    # 左闭右开：整数像素 x 满足 ceil(xl) <= x < ceil(xr)。
                    x_lo = max(0, math.ceil(xl))
                    x_hi = min(w, math.ceil(xr))
                    if x_lo < x_hi:
                        # range 天然按 x 升序；行按 y 升序追加，
                        # 故整个结果已是 (y, x) 升序。
                        for x in range(x_lo, x_hi):
                            pixels.append((x, y))

            # 扫描线推进到下一个整数行（y += 1），活动边表的增删与
            # 交点重算都在下一轮循环完成；这里无需逐像素点内测试。

        return pixels

    # ------------------------------------------------------------------
    # 公共 API
    # ------------------------------------------------------------------
    def fill(self, tri):
        """返回三角形覆盖的像素 ``(x, y)`` 列表，按 ``(y, x)`` 升序。"""
        verts = _validate_tri(tri)
        if verts is None:
            return []
        return self._rasterize(verts)

    def rule_hits(self, tri):
        """返回落在（被边界规则计入的）三角形边上的像素数。

        即 ``fill(tri)`` 中样本点恰好位于某条边段上的像素数；
        顶点由多条边共享时只计一次。
        """
        verts = _validate_tri(tri)
        if verts is None:
            return 0
        pixels = self._rasterize(verts)
        if not pixels:
            return 0
        (ax, ay), (bx, by), (cx, cy) = verts
        count = 0
        for px, py in pixels:
            if (_on_edge(px, py, ax, ay, bx, by)
                    or _on_edge(px, py, bx, by, cx, cy)
                    or _on_edge(px, py, cx, cy, ax, ay)):
                count += 1
        return count

    def covered(self, tri):
        """返回覆盖像素数，恒等于 ``len(self.fill(tri))``。"""
        return len(self.fill(tri))

    def shared(self, a, b):
        """返回两个三角形共同覆盖的像素数（集合交集大小）。"""
        return len(set(self.fill(a)) & set(self.fill(b)))
