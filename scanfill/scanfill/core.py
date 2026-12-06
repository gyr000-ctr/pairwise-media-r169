"""scanfill —— 定死边界规则的三角形扫描线填充（仅标准库）。

像素 ``(x, y)`` 是整数格点样本，画布覆盖 ``x in [0, width)``、
``y in [0, height)`` 的整数格点。填充严格按扫描线 + 活动边表推进，
不做逐像素的三角形内点测试。

边界规则（全模块唯一，与顶点给出顺序无关）
------------------------------------------
* 每条非水平边按 ``y`` 归一化为下端点 ``(x0, y0)``、上端点
  ``(x1, y1)``（``y0 < y1``），扫描行 ``y`` 上的交点由参数式
  ``x = x0 + (x1 - x0) * (y - y0) / (y1 - y0)`` 求值。
* 活动边表（AET）：下端点到达本行的边加入，上端点到达本行的边
  在本行求交前移除 —— 即扫描方向采用**半开区间 ``[y0, y1)``**。
  行号只遍历 ``[max(0, ceil(ymin)), min(height-1, ceil(ymax)-1)]``。
* 本行活动边的交点排序后两两配对，得到截面区间 ``[xl, xr]``；
  像素列采用**左闭右开** ``x in [ceil(xl), ceil(xr))``，再裁剪
  到 ``[0, width)``。

半开规则等价于「下/左边界归属」规则：共享一条边的相邻三角形，
在同一条扫描线上把共享边分别视为右端点（右开，排除）与左端点
（左闭，包含），因此共享边上的像素恰好只被一个三角形覆盖，
``shared(a, b) == 0`` 对边相邻三角形成立。

异常与边界行为
--------------
* ``ScanFill(width, height)``：width/height 必须是 ``int``
  （``bool`` 不算），且 ``>= 1``，否则 ``ValueError``。
* ``tri`` 为空序列（空三角形列表）或 ``None``：``fill`` 返回
  ``[]``，``rule_hits`` / ``covered`` / ``shared`` 返回 0，不抛异常。
* 顶点含 NaN 或非有限数（``inf``）-> ``ValueError``。
* 三点共线（有向面积叉积为 0，含重复顶点）-> ``ValueError``。
* 顶点坐标允许落在画布外：光栅化时统一裁剪；与画布完全不相交
  时 ``fill`` 返回 ``[]``（确定行为）。
"""

import math

__all__ = ["ScanFill"]


def _validate(tri):
    """校验三角形并转为 float 顶点列表。

    空输入返回 ``None``（调用方据此返回空结果）；非法输入抛
    ``ValueError``。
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
    append = verts.append
    for v in tri:
        try:
            x, y = v
        except (TypeError, ValueError) as exc:
            raise ValueError("each vertex must be an (x, y) pair") from exc
        try:
            xf = float(x)
            yf = float(y)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("vertex coordinates must be numbers") from exc
        if not math.isfinite(xf) or not math.isfinite(yf):
            raise ValueError("vertex contains NaN or non-finite coordinate")
        append((xf, yf))

    (ax, ay), (bx, by), (cx, cy) = verts
    area2 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if area2 == 0.0:
        raise ValueError("degenerate triangle: vertices are collinear")
    return verts


def _on_segment(px, py, ax, ay, bx, by):
    """整数格点 (px, py) 是否恰好落在线段 (a)-(b) 上。"""
    if (bx - ax) * (py - ay) - (by - ay) * (px - ax) != 0.0:
        return False
    return (ax if ax <= bx else bx) <= px <= (bx if ax <= bx else ax) and \
           (ay if ay <= by else by) <= py <= (by if ay <= by else ay)


class ScanFill:
    """扫描线 + 活动边表（AET）三角形填充器。"""

    def __init__(self, width, height):
        if isinstance(width, bool) or not isinstance(width, int) or width < 1:
            raise ValueError("width must be an integer >= 1")
        if isinstance(height, bool) or not isinstance(height, int) or height < 1:
            raise ValueError("height must be an integer >= 1")
        self.width = width
        self.height = height

    def _rasterize(self, verts):
        """按定死的半开边界规则光栅化，返回按 (y, x) 升序的像素。"""
        w = self.width
        h = self.height
        (ax, ay), (bx, by), (cx, cy) = verts

        # ---- 建边表：只保留非水平边，且按扫描方向 y 归一化 ----
        edges = []
        if ay != by:
            edges.append((ay, by, ax, bx) if ay < by else (by, ay, bx, ax))
        if by != cy:
            edges.append((by, cy, bx, cx) if by < cy else (cy, by, cx, bx))
        if cy != ay:
            edges.append((cy, ay, cx, ax) if cy < ay else (ay, cy, ax, cx))
        edges.sort()

        ymin = ay if ay < by else by
        if cy < ymin:
            ymin = cy
        ymax = ay if ay > by else by
        if cy > ymax:
            ymax = cy

        # 半开 y：整数行 y 满足 ymin <= y < ymax，再裁剪到画布。
        if ymin >= h or ymax <= 0.0:
            return []
        row_start = 0 if ymin < 0.0 else math.ceil(ymin)
        row_end = h - 1 if ymax > h else math.ceil(ymax) - 1
        if row_start > row_end:
            return []

        w_f = float(w)
        pixels = []
        extend = pixels.extend
        active = []          # 活动边表：元素为 (y0, y1, x0, x1)
        next_edge = 0
        n_edges = len(edges)

        for y in range(row_start, row_end + 1):
            # 1) 入表：下端点已到达本行的边。
            while next_edge < n_edges and edges[next_edge][0] <= y:
                active.append(edges[next_edge])
                next_edge += 1
            # 2) 出表：上端点已到达本行的边（半开 [y0, y1)）。
            if active:
                active = [e for e in active if e[1] > y]
            m = len(active)
            if m < 2:
                continue

            if m == 2:
                # 三角形的常见情形：本行恰有两条活动边。
                e1 = active[0]
                e2 = active[1]
                xl = e1[2] + (e1[3] - e1[2]) * (y - e1[0]) / (e1[1] - e1[0])
                xr = e2[2] + (e2[3] - e2[2]) * (y - e2[0]) / (e2[1] - e2[0])
                if xl > xr:
                    xl, xr = xr, xl
            else:  # 稳健兜底：奇形输入仍按排序后两两配对。
                xs = [
                    e[2] + (e[3] - e[2]) * (y - e[0]) / (e[1] - e[0])
                    for e in active
                ]
                xs.sort()
                xl, xr = xs[0], xs[1]

            # 非有限交点（极端坐标溢出）按画布外处理；NaN 跳过本行。
            if xl != xl or xr != xr:
                continue
            if xl < -1.0:
                xl = -1.0
            elif xl > w_f:
                xl = w_f
            if xr < -1.0:
                xr = -1.0
            elif xr > w_f:
                xr = w_f

            # 左闭右开映射到整数列，并裁剪到 [0, width)。
            x0 = math.ceil(xl)
            if x0 < 0:
                x0 = 0
            x1 = math.ceil(xr)
            if x1 > w:
                x1 = w
            if x0 < x1:
                # y 递增、x 递增 => 结果天然按 (y, x) 升序。
                extend([(x, y) for x in range(x0, x1)])

        return pixels

    # ------------------------------------------------------------------
    # 公共 API
    # ------------------------------------------------------------------
    def fill(self, tri):
        """返回三角形覆盖的像素列表，按 (y, x) 升序。"""
        verts = _validate(tri)
        if verts is None:
            return []
        return self._rasterize(verts)

    def rule_hits(self, tri):
        """返回 fill(tri) 中恰好落在三角形边段上的像素数（顶点只计一次）。"""
        verts = _validate(tri)
        if verts is None:
            return 0
        pixels = self._rasterize(verts)
        if not pixels:
            return 0
        (ax, ay), (bx, by), (cx, cy) = verts
        count = 0
        for px, py in pixels:
            if (_on_segment(px, py, ax, ay, bx, by)
                    or _on_segment(px, py, bx, by, cx, cy)
                    or _on_segment(px, py, cx, cy, ax, ay)):
                count += 1
        return count

    def covered(self, tri):
        """返回覆盖像素数，恒等于 len(fill(tri))。"""
        verts = _validate(tri)
        if verts is None:
            return 0
        return len(self._rasterize(verts))

    def shared(self, a, b):
        """返回两个三角形共同覆盖的像素数（集合交集大小）。"""
        return len(set(self.fill(a)) & set(self.fill(b)))
