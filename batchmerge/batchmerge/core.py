"""零碎小批比状态切换还贵：批要按容量切，小批还得并入相邻批。

整条渲染流水线维护**一份共享提交状态**：所有 ``BatchMerge`` 实例操作同一条
提交序列，在一个实例上 ``push``、在另一个实例上查询，看到的是同一份结果
（等价于一个渲染帧内共享的提交队列）。

两张核心结构：

- ``_cur``：**当前批次游标** ``[shader, tex, [inst, ...]]``。状态
  ``(shader, tex)`` 变化或实例数达到 ``cap`` 时关闭（seal）。
- ``_small``：**小批合并队列**。关闭时实例数不足 ``min_batch`` 的批次入队，
  **只与相邻的前一已提交批次比较**：有前一批则整体并入前一批（状态由前一批
  吸收，``merged`` 计数 +1）；没有前一批则沉淀为头部批次，等待后续足量批吸收。

``_seen`` 记录本条提交序列中已受理的实例，用于 O(1) 去重。每次 push 只做常数次
比较与追加，合并只触及队列头和批次尾部，因此整体 O(n)，满足二十万实例的性能
约束（朴素回扫已提交批次的做法会退化为 O(n^2)）。

查询（``batches`` / ``switches`` / ``merged``）返回前关闭游标、排空合并队列，
结果反映**合并后**的批次；返回后流水线重置，下一次提交从干净状态开始。

合并后的不变量：除仅有唯一批次的情况外，每批实例数不少于 ``min_batch``。
"""

from collections import deque


def _check_int(name, value):
    """校验正整数；``bool`` 是 ``int`` 的子类，需要显式排除。"""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("%s 必须为正整数" % (name,))
    return value


class BatchMerge:
    """零碎小批比状态切换还贵：批要按容量切，小批还得并入相邻批。"""

    # ---- 共享提交状态（跨实例）----
    _cur = None         # 当前批次游标: [shader, tex, [inst, ...]] 或 None
    _batches = []       # 已关闭批次: [[shader, tex, [inst, ...]], ...]
    _small = deque()    # 小批合并队列
    _seen = set()       # 已受理实例（去重）
    _merged = 0         # 被合并的小批数
    _cap = None         # 当前流水线批容量
    _min = None         # 当前流水线最小批实例数

    def __init__(self, cap, min_batch):
        """构造：校验 ``cap`` / ``min_batch`` 为正整数且 ``min_batch <= cap``。

        任一不满足即抛 ValueError；构造失败时流水线回到确定的空状态，
        不改变此前已生效的容量配置。
        """
        cls = type(self)
        try:
            cap = _check_int("cap", cap)
            min_batch = _check_int("min_batch", min_batch)
            if min_batch > cap:
                raise ValueError("min_batch 不得大于 cap")
        except ValueError:
            cls._reset()
            raise
        cls._cap = cap
        cls._min = min_batch

    # ---- 内部：关闭批次与相邻合并 ----

    @classmethod
    def _drain_small(cls):
        """排空小批合并队列（只与相邻批次比较）。

        每个碎批整体并入相邻的前一已提交批次，状态由前一批吸收并计数；
        若还没有已提交批次，队头沉淀为头部批次，等待后续足量批吸收。
        """
        small = cls._small
        batches = cls._batches
        while small:
            cur = small.popleft()
            if batches:
                batches[-1][2].extend(cur[2])
                cls._merged += 1
            else:
                batches.append(cur)

    @classmethod
    def _seal(cls, cur):
        """关闭当前批次：足量批直接提交，碎批入合并队列并立即尝试相邻合并。"""
        cls._seen.update(cur[2])
        if len(cur[2]) < cls._min:
            cls._small.append(cur)
            cls._drain_small()
            return
        batches = cls._batches
        if batches and len(batches[0][2]) < cls._min:
            # 头部碎批没有前一批，由紧随其后的本足量批吸收（状态取本批）。
            cur[2] = batches[0][2] + cur[2]
            cls._merged += 1
            del batches[0]
        batches.append(cur)
        cls._drain_small()

    @classmethod
    def _finalize(cls):
        """查询前收尾：关闭游标，并把合并队列中的剩余碎批沉淀为批次。"""
        if cls._cur is not None:
            cur = cls._cur
            cls._cur = None
            cls._seal(cur)
        cls._drain_small()

    @classmethod
    def _reset(cls):
        """清空共享提交状态；保留已生效的 ``cap`` / ``min_batch`` 配置。"""
        cls._cur = None
        cls._batches = []
        cls._small = deque()
        cls._seen = set()
        cls._merged = 0

    # ---- 提交与查询 ----

    def push(self, shader, tex, inst):
        """追加实例。

        ``shader`` / ``tex`` 为空串、或 ``inst`` 在本提交序列中重复时抛 ValueError。
        状态变化或当前批装满 ``cap`` 时在内部关闭旧批并另开新批。
        返回 bool：实例已受理为 True。
        """
        cls = type(self)
        if cls._cap is None:
            raise ValueError("流水线尚未以合法参数构造")
        if not isinstance(shader, str) or not shader:
            raise ValueError("shader 不能为空串")
        if not isinstance(tex, str) or not tex:
            raise ValueError("tex 不能为空串")
        if inst in cls._seen:
            # 重复实例：清空当前提交序列后报错，避免半提交的脏状态。
            cls._reset()
            raise ValueError("实例重复: %r" % (inst,))

        cur = cls._cur
        if cur is not None and cur[0] == shader and cur[1] == tex and len(cur[2]) < cls._cap:
            # 同一状态且当前批未满：并入当前批次游标。
            cur[2].append(inst)
            cls._seen.add(inst)
        else:
            # 状态变化或当前批已满：关闭旧批，另开新批。
            if cur is not None:
                cls._cur = None
                cls._seal(cur)
            cls._cur = [shader, tex, [inst]]
        return True

    def batches(self):
        """返回合并后的批次 ``[(shader, tex, [inst, ...])]``；空提交返回空列表。"""
        cls = type(self)
        cls._finalize()
        out = [(b[0], b[1], list(b[2])) for b in cls._batches]
        cls._reset()
        return out

    def switches(self):
        """返回合并后相邻异状态的批次数。"""
        cls = type(self)
        cls._finalize()
        batches = cls._batches
        n = 0
        for i in range(1, len(batches)):
            if batches[i - 1][:2] != batches[i][:2]:
                n += 1
        cls._reset()
        return n

    def merged(self):
        """返回被合并的小批数（合并后的结果）。"""
        cls = type(self)
        cls._finalize()
        m = cls._merged
        cls._reset()
        return m
