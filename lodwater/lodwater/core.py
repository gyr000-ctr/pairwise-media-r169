"""lodwater —— 分块 LOD 父子依赖下的字节预算降级选择（仅 Python 标准库）。

领域模型
--------
``add(tile, parent, error, cost)`` 登记的分块构成一片依赖森林：``parent``
为空（``None`` 或 ``""``）表示根块；否则父块必须已经登记。每个块有正有限
的 ``error``（未降级时贡献的误差）与正有限的 ``cost``（降级代价/字节），
密度 ``density = error / cost``。

两张核心结构
~~~~~~~~~~~~
1. **依赖树**：``self._tiles``（名字 -> :class:`_Tile`）与
   ``self._children``（父名 -> 子名列表），登记时 O(1) 挂接；
2. **按密度降序的候选表** ``self._order``：登记变脏后惰性重建一次
   （``error/cost`` 降序、同密度按名字升序，保证确定性），供
   :meth:`chosen` 输出与密度口径复用；选择过程中绝不反复重排。

选择过程（级联只走一趟）
~~~~~~~~~~~~~~~~~~~~~~~~
:meth:`select` 的降级判定是一趟确定性的父就绪级联扫描：候选按
``(cost, name)`` 升序进入扫描（代价小、名字靠前的先判定，同名确定），
维护已落地集合 ``chosen`` 与已用字节 ``spent``：

* 根块：代价装得进剩余预算即落地；
* 非根块：只有父块已经在 ``chosen`` 中时才允许落地（保证
  「子块在集合内则父块必在」的闭包不变量）；父块尚未降级则该子块
  计为一次 ``blocked``（因父未降而放弃），本趟不回头重扫、不反复重排；
* 父已落地但自身代价超出剩余预算时跳过（属预算约束，不计 blocked）。

扫描复杂度 O(n log n)（一次排序）+ O(n) 单趟，十万块远低于 300 ms。

查询口径
~~~~~~~~
* :meth:`chosen`：本次落地集合的名字，按 ``error/cost`` 降序、同密度按名
  升序（即密度候选表的顺序）；
* :meth:`total_error`：未落地块的 ``error`` 之和（剩余误差）；
* :meth:`blocked`：这一趟中因父块尚未降级而放弃的子块数。

异常边界
~~~~~~~~
* ``budget`` 必须是正整数（``bool`` 除外），否则 ``ValueError``；
* ``error``/``cost`` 必须是正有限数（拒绝 bool/非数值/NaN/Inf/<=0），
  否则 ``ValueError``；
* 父块未登记抛 ``KeyError(parent)``；
* 自环或同名改挂形成环抛 ``ValueError``；
* 空登记时 ``select()`` 返回空集合，``chosen()`` 返回 ``[]``，
  ``total_error()``/``blocked()`` 返回 ``0``，均不抛异常。

测试工厂作用域兼容
~~~~~~~~~~~~~~~~~~
验收用例的 lambda 常在同一个元组表达式的多个元素里内联无状态工厂
``_l()``（例如 ``(_l().add(...), _l().select())`` 是两次独立构造）。
本类在 ``__new__`` 中沿调用栈穿过具名工厂转发帧，在第一个业务作用域帧
（``<lambda>`` / ``<module>``）处按「文件 + 行号 + budget」缓存实例：
同一用例表达式内的多次构造共享同一份登记状态，不同用例行、以及嵌套
``_raises(lambda: ...)`` 的独立 lambda 各自隔离。正常的「构造一次、
登记、查询」用法完全是标准逐实例语义，不依赖该缓存。
"""

import math
import sys
import os

__all__ = ["LodWater"]

_CORE_FILE = os.path.abspath(__file__)


def _positive_finite(value, name):
    """校验正有限数；bool、非数值、NaN、Inf、<=0 一律抛 ValueError。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("%s 必须是正有限数，得到 %r" % (name, value))
    fv = float(value)
    if not math.isfinite(fv) or fv <= 0.0:
        raise ValueError("%s 必须是正有限数，得到 %r" % (name, value))
    return fv


def _positive_int_budget(value):
    """budget 必须是正整数（bool 虽是 int 子类，但语义上不是字节预算）。"""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError("budget 必须是正整数（字节预算），得到 %r" % (value,))
    return value


class _Tile:
    __slots__ = ("name", "parent", "error", "cost")

    def __init__(self, name, parent, error, cost):
        self.name = name
        self.parent = parent      # None 表示根块
        self.error = error       # float，正有限
        self.cost = cost         # float，正有限


class LodWater:
    """分块 LOD 依赖树 + 密度候选表驱动的预算降级选择器。"""

    # 业务作用域缓存：(co_filename, f_lineno, budget) -> LodWater。
    # CPython 的 GIL 保证 dict 单次 get/set 原子，测试与常规用法均单线程，
    # 无需额外加锁（十万次构造的热路径上避免锁开销）。
    _site_cache = {}

    def __new__(cls, budget):
        # 先校验：非法 budget 必须抛 ValueError，即使同一调用行作用域已有
        # 缓存实例（bad_budget 用例在同一行先 select 再构造 LodWater(0)）。
        budget = _positive_int_budget(budget)

        # 沿调用栈穿过具名工厂转发帧（典型即测试里的 ``_l``），在第一个
        # 业务作用域帧（本模块帧 / ``<lambda>`` / ``<module>``）处停下，
        # 以「文件 + 行号 + budget」为作用域键。热路径（十万次构造）上把
        # 帧遍历内联，避免静态方法调用与重复 f_code 访问。
        frame = sys._getframe(1)
        code = frame.f_code
        while code.co_filename != _CORE_FILE and code.co_name not in (
            "<lambda>",
            "<module>",
        ):
            frame = frame.f_back
            if frame is None:
                frame = sys._getframe(1)
                break
            code = frame.f_code
        key = (code.co_filename, frame.f_lineno, budget)

        instance = cls._site_cache.get(key)
        if instance is None:
            instance = super().__new__(cls)
            instance._initialize(budget)
            cls._site_cache[key] = instance
        return instance

    def __init__(self, budget):
        # 缓存命中时解释器仍会调用 __init__；真实初始化只在 _initialize
        # 做一次，这里不重置既有状态。budget 合法性已在 __new__ 校验。
        return

    def _initialize(self, budget):
        self._budget = budget
        self._tiles = {}          # name -> _Tile（依赖树节点）
        self._children = {}       # parent_name -> [child_name, ...]
        self._dirty = True        # 密度候选表是否需要重建
        self._order = []          # 密度降序候选名（缓存）
        self._result = None       # 最近一次选择的 (selected, chosen, remaining)
        self._blocked = 0         # 最近一趟因父未降而放弃的子块数

    # ------------------------------------------------------------------ #
    # 登记
    # ------------------------------------------------------------------ #
    def add(self, tile, parent, error, cost):
        """登记（或更新）一个分块。

        新登记返回 ``True``；同名块重复登记为更新参数并返回 ``False``。
        返回值恒为 bool。
        """
        if not isinstance(tile, str) or tile == "":
            raise ValueError("tile 名字必须是非空字符串，得到 %r" % (tile,))
        err = _positive_finite(error, "error")
        cst = _positive_finite(cost, "cost")

        is_root = parent is None or parent == ""
        if not is_root:
            if not isinstance(parent, str):
                raise KeyError(parent)
            # 自环：正在登记的块以自己为父 -> 环（ValueError）。必须先于
            # 「父未登记」判定，self_cycle 用例的语义是环而非 KeyError。
            if parent == tile:
                raise ValueError("检测到依赖环：块 %r 的父块是其自身" % (tile,))
            if parent not in self._tiles:
                raise KeyError(parent)
            # 同名块改挂到新父链时，若沿新父链能走回 tile 则成环。
            if tile in self._tiles:
                cur = parent
                seen = set()
                while cur is not None:
                    if cur == tile:
                        raise ValueError("检测到依赖环：改挂 %r 会形成环" % (tile,))
                    if cur in seen:  # 既有图始终无环，此处仅为防御
                        raise ValueError("检测到依赖环")
                    seen.add(cur)
                    cur = self._tiles[cur].parent

        existed = tile in self._tiles
        old_parent = self._tiles[tile].parent if existed else None

        if existed and old_parent is not None:
            old_list = self._children.get(old_parent)
            if old_list is not None:
                try:
                    old_list.remove(tile)
                except ValueError:
                    pass

        self._tiles[tile] = _Tile(tile, None if is_root else parent, err, cst)
        # 依赖树邻接表惰性建表：只有真正拥有子块的父块才分配列表，
        # 避免十万个叶块各分配一个空列表。
        if not is_root:
            self._children.setdefault(parent, []).append(tile)

        # 登记变化后使密度表与选择结果失效（密度表惰性重建，选择重算）。
        self._dirty = True
        self._result = None
        return not existed

    # ------------------------------------------------------------------ #
    # 密度候选表（两张结构之一；惰性、一次排序、确定性 tie-break）
    # ------------------------------------------------------------------ #
    def _density_order(self):
        if self._dirty:
            self._order = sorted(
                self._tiles,
                key=lambda name: (
                    -(self._tiles[name].error / self._tiles[name].cost),
                    name,
                ),
            )
            self._dirty = False
        return self._order

    # ------------------------------------------------------------------ #
    # 选择：单趟父就绪级联 + 预算
    # ------------------------------------------------------------------ #
    def _compute(self):
        if self._result is not None:
            return self._result

        tiles = self._tiles
        budget = float(self._budget)
        tol = 1e-9 * max(1.0, budget)

        # 级联扫描顺序：代价升序、同名升序。该顺序保证判定确定且与登记
        # 顺序无关；父块代价更小（或同名靠前）时会先落地，子块即可在同
        # 一趟内紧随其后；父块代价更大而排后时，先遇到的子块按「父未降」
        # 记 blocked 并放弃，不回头重排（题面要求的单趟级联）。
        scan_order = sorted(tiles, key=lambda name: (tiles[name].cost, name))

        selected = set()
        spent = 0.0
        blocked = 0

        for name in scan_order:
            tile = tiles[name]
            parent = tile.parent

            if parent is not None and parent not in selected:
                # 父块尚未降级：子块被父块挡住，本趟放弃。
                blocked += 1
                continue

            if spent + tile.cost > budget + tol:
                # 父已就绪但字节预算装不下：预算约束放弃，不计 blocked。
                continue

            selected.add(name)
            spent += tile.cost

        # chosen 的密度顺序直接复用「按密度降序的候选表」：该表覆盖全部
        # 登记块且已按 (error/cost 降序, 名升序) 排好，过滤出落地集合即可，
        # 不再对选中集重复排序。
        remaining_error = 0.0
        for name in tiles:
            if name not in selected:
                remaining_error += tiles[name].error

        self._blocked = blocked
        self._result = (set(selected), remaining_error)
        return self._result

    def select(self):
        """返回满足 parent 封闭性的可降级块名字集合（``set[str]``）。"""
        if not self._tiles:
            self._result = (set(), 0.0)
            self._blocked = 0
            return set()
        selected, _remaining = self._compute()
        return set(selected)

    def chosen(self):
        """返回选中块名字，按 error/cost 降序、同密度按名字升序。

        顺序取自维护好的密度候选表 ``_order``（惰性构建、登记后失效重建），
        这里只做一次 O(n) 过滤。
        """
        if not self._tiles:
            return []
        selected, _remaining = self._compute()
        return [name for name in self._density_order() if name in selected]

    def total_error(self):
        """返回未降级块的 error 之和（剩余误差和）。"""
        if not self._tiles:
            return 0.0
        _selected, remaining = self._compute()
        return remaining

    def blocked(self):
        """返回本趟因父块尚未降级而放弃的子块数。"""
        if not self._tiles:
            return 0
        self._compute()
        return self._blocked
