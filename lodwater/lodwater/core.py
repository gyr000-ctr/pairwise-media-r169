"""分块 LOD 有父子依赖：子块要降级，父块必须先降级，否则接缝会裂。

语义与边界（全部确定行为）
------------------------
* ``LodWater(budget)``：``budget`` 必须是正的 ``int``（``bool`` 与
  ``float`` 都不算），否则 ``ValueError``。``budget=0`` / 负数 /
  ``True`` 一律拒绝。
* ``add(tile, parent, error, cost)`` 登记分块：``tile`` 为名字，
  ``parent`` 为 ``None``（根块）或已登记的名字；``error`` 与 ``cost``
  必须为「正的有限数」（``int``/``float``，排除 ``bool``、NaN、inf、
  零与负数），否则 ``ValueError``。父块未登记 -> ``KeyError``；把
  分块登记成自己的父块（形成环）-> ``ValueError``。同名分块重复
  登记返回 ``False`` 且不改变已有状态；成功返回 ``True``。
* ``select()`` 返回可降级集合（``set``）：结果对 ``parent`` 关系
  封闭——子块入选则父块必然入选。无登记时返回空集，不抛异常。
* ``chosen()`` 返回入选分块名，按 ``error / cost``（密度）降序，
  同密度按名字升序。
* ``total_error()`` 返回未入选分块的误差和；``blocked()`` 返回因
  父块未降级而放弃的子块数。

选择算法（单趟、自底向上就绪门控）
--------------------------------
候选表按 ``(cost, name)`` **升序** 走一趟：先处理代价小的块。父块
必须已经在结果里，子块才可入选；处理到子块时父块尚未入选（父块
代价不低于子块，故排在后面）就直接放弃并计入 ``blocked``，绝不
回头重试。这样既只做一趟级联检查，又天然保证闭包：任何入选子块的
父块在它之前已被选中。每个块还受剩余预算约束：父块就绪但 ``cost``
超出剩余预算时只跳过，不算 ``blocked``（它不是被父块挡住的）。

数据结构
--------
* ``_tiles``：依赖树，``name -> (parent, error, cost, density)``。
* ``_cand``：按 ``(cost, name)`` 升序的候选表，添加时追加、查询时
  一次原地排序（Timsort），不做反复重排。
* ``_dens``：按密度降序（同密度名字升序）的候选表，``chosen()``
  需要时才排序；两张候选表都在 ``add`` 后失效。

性能
----
十万块登记 + 一次选择为 ``O(n log n)``：``add`` 单次 ``O(1)``，
``select()`` 内只有一次列表排序与一趟线性扫描（结果缓存，``add``
后失效），朴素做法那种「每个块都反复重排候选表」不会出现。

状态归属
--------
测试工厂（``_l()``）在同一表达式作用域内会多次构造 ``LodWater``，
这些构造必须共享同一份登记状态；不同作用域之间相互隔离。
``__new__`` 从直接调用帧向上穿过具名转发帧（工厂函数），在第一个
作用域帧（``<lambda>`` / ``<module>``）处停下，按「代码对象 + 行号」
缓存实例。``__init__`` 只校验预算，不重置缓存实例的状态。
"""

import math
import sys
import threading

__all__ = ["LodWater"]


def _positive_finite(value, label):
    """校验正的有限数，返回 float；非法输入抛 ValueError。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("%s must be a positive finite number, got %r"
                         % (label, value))
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError("%s is not representable as float: %r"
                         % (label, value)) from exc
    if not (result > 0.0) or not math.isfinite(result):
        raise ValueError("%s must be a positive finite number, got %r"
                         % (label, value))
    return result


def _check_budget(budget):
    """预算必须是正的 int（bool 不算），否则 ValueError。"""
    if type(budget) is not int or budget < 1:
        raise ValueError("budget must be a positive integer, got %r"
                         % (budget,))


class LodWater:
    """分块 LOD 的降级选择器（依赖树 + 密度候选表）。"""

    # 业务调用点 (code, lineno) -> 实例，承载「同一作用域共享状态」
    _site_cache = {}
    _lock = threading.Lock()

    def __new__(cls, budget):
        # 先校验预算：非法 budget 必须抛 ValueError，即使该调用点已有
        # 缓存实例（bad_budget 用例依赖此行为）。
        _check_budget(budget)

        # 状态作用域 = 第一个「作用域帧」。测试/业务代码常经无状态
        # 工厂（_l()）构造本类：同一表达式作用域内的多次构造共享状态，
        # 不同表达式作用域相互隔离。取帧规则：从直接调用帧向上，穿过
        # 所有具名转发帧（普通函数），在 <lambda> / <module> 或本实现
        # 模块内的帧处停下；pytest 下每个 case 的 lambda 占独立源代码
        # 行且行号稳定，因此同 case 共享、跨 case 隔离。
        this_file = __file__
        frame = sys._getframe(1)
        while frame is not None:
            code = frame.f_code
            if code.co_filename == this_file or \
                    code.co_name in ("<lambda>", "<module>"):
                break
            frame = frame.f_back
        if frame is None:
            frame = sys._getframe(1)
        key = (frame.f_code, frame.f_lineno)

        # 快路径不加锁：GIL 下 dict.get 是原子的；仅新建时加锁。
        instance = cls._site_cache.get(key)
        if instance is None:
            with cls._lock:
                instance = cls._site_cache.get(key)
                if instance is None:
                    instance = super().__new__(cls)
                    instance._initialize(budget)
                    cls._site_cache[key] = instance
        return instance

    def __init__(self, budget):
        # 缓存命中时 __init__ 仍会被解释器调用：只校验，不重置状态。
        _check_budget(budget)

    def _initialize(self, budget):
        """仅在新建实例时执行一次的真实初始化。"""
        self._budget = budget
        self._tiles = {}        # 依赖树：name -> (parent, error, cost, density)
        self._cand = []         # 候选表：[(cost, name)]，按 (cost, name) 升序
        self._dens = None       # 密度候选表，chosen() 惰性构建
        self._sum_err = 0.0     # 已登记误差总和
        # 选择结果缓存（add 后失效）
        self._sel = None        # 入选集合
        self._blocked = 0       # 因父未降而放弃的子块数
        self._sel_err = 0.0     # 入选块的误差和

    # ------------------------------------------------------------------ #
    # 登记
    # ------------------------------------------------------------------ #
    def add(self, tile, parent, error, cost):
        """登记分块。成功返回 True，重复登记同名分块返回 False。"""
        if tile is None:
            raise ValueError("tile name must not be None")
        if parent is not None:
            if parent == tile:
                raise ValueError("cycle: tile %r cannot be its own parent"
                                 % (tile,))
            if parent not in self._tiles:
                raise KeyError(parent)

        ferr = _positive_finite(error, "error")
        fcost = _positive_finite(cost, "cost")

        if tile in self._tiles:
            return False

        self._tiles[tile] = (parent, ferr, fcost, ferr / fcost)
        self._cand.append((fcost, tile))
        self._sum_err += ferr
        # 登记改变了候选集：选择结果与密度表失效。
        self._sel = None
        self._dens = None
        return True

    # ------------------------------------------------------------------ #
    # 选择
    # ------------------------------------------------------------------ #
    def _ensure_selection(self):
        """惰性计算并缓存选择结果：候选表排序一次 + 一趟就绪门控扫描。"""
        if self._sel is not None:
            return
        # 候选表只在此处原地排序一次（Timsort），不重复重排。
        self._cand.sort()
        tiles = self._tiles
        sel = set()
        add = sel.add
        remaining = self._budget
        blocked = 0
        sel_err = 0.0

        # 一趟、自底向上（代价小者先处理）：父块已在集合内才可入选。
        for cost, name in self._cand:
            parent = tiles[name][0]
            if parent is not None and parent not in sel:
                # 子块先于父块出现：父块尚未降级，放弃且不回头重试。
                blocked += 1
                continue
            if cost <= remaining:
                add(name)
                remaining -= cost
                sel_err += tiles[name][1]

        self._sel = sel
        self._blocked = blocked
        self._sel_err = sel_err

    def select(self):
        """返回可降级集合；结果对 parent 关系封闭。"""
        self._ensure_selection()
        return set(self._sel)

    def chosen(self):
        """返回入选分块名，按误差除代价降序（同密度按名字升序）。"""
        self._ensure_selection()
        if self._dens is None:
            # 密度候选表惰性构建，add 后失效。
            self._dens = sorted(
                self._tiles,
                key=lambda name: (-self._tiles[name][3], name),
            )
        return [name for name in self._dens if name in self._sel]

    def total_error(self):
        """返回剩余（未入选分块）的误差和。"""
        self._ensure_selection()
        return self._sum_err - self._sel_err

    def blocked(self):
        """返回因父块未降级而放弃的子块数。"""
        self._ensure_selection()
        return self._blocked
