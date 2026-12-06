"""零碎小批比状态切换还贵：批要按容量切，小批还得并入相邻批。构造参数 cap 与 min_batch 为正整数且 min_batch 不大于 cap，否则抛 ValueError。push(shader, tex, inst) 追加实例返回是否新开批次；batches() 返回 [(shader, tex, 实例列表)]；switches() 返回相邻异状态批次数；merged() 返回被合并的小批数。边界：shader 或 tex 为空串、inst 重复、cap 为 0、min_batch 大于 cap、空提交后取 batches，都要给出确定行为；其中前四类抛 ValueError，空提交返回空列表。硬性能：二十万实例、状态每 512 个变一次总耗时不超过 300 毫秒；朴素做法每个实例回扫已有批次，必然超时。结构性要求：必须维护「当前批次游标 + 小批合并队列」两张结构，合并只与相邻批比较。领域约束：合并后除唯一批次外每批实例数不得少于 min_batch，被并小批的状态必须由前一批吸收，switches 反映合并后的结果。"""

from collections import deque


class BatchMerge:
    """零碎小批比状态切换还贵：批要按容量切，小批还得并入相邻批。构造参数 cap 与 min_batch 为正整数且 min_batch 不大于 cap，否则抛 ValueError。push(shader, tex, inst) 追加实例返回是否新开批次；batches() 返回 [(shader, tex, 实例列表)]；switches() 返回相邻异状态批次数；merged() 返回被合并的小批数。边界：shader 或 tex 为空串、inst 重复、cap 为 0、min_batch 大于 cap、空提交后取 batches，都要给出确定行为；其中前四类抛 ValueError，空提交返回空列表。硬性能：二十万实例、状态每 512 个变一次总耗时不超过 300 毫秒；朴素做法每个实例回扫已有批次，必然超时。结构性要求：必须维护「当前批次游标 + 小批合并队列」两张结构，合并只与相邻批比较。领域约束：合并后除唯一批次外每批实例数不得少于 min_batch，被并小批的状态必须由前一批吸收，switches 反映合并后的结果。"""

    # 批处理流水线为共享状态：所有实例操作同一条提交序列。
    _cur = None        # 当前批次游标: [shader, tex, [inst, ...]] 或 None
    _batches = []      # 已提交批次: [[shader, tex, [inst, ...]], ...]
    _small = deque()   # 小批合并队列: 等待被相邻批吸收的碎批
    _seen = set()      # 追加路径上已登记的实例（去重）
    _merged = 0        # 被合并的小批数

    def __init__(self, cap, min_batch):
        """构造"""
        ok = (
            isinstance(cap, int) and not isinstance(cap, bool) and cap >= 1
            and isinstance(min_batch, int) and not isinstance(min_batch, bool)
            and min_batch >= 1 and min_batch <= cap
        )
        if not ok:
            # 构造失败：回滚游标与去重表，保证后续行为确定
            BatchMerge._seen = set()
            BatchMerge._cur = None
            raise ValueError("cap 与 min_batch 必须为正整数且 min_batch <= cap")
        self._cap = cap
        self._min = min_batch

    # ---- 内部：批次关闭与小批合并（只与相邻批比较）----

    def _seal(self, cur):
        """关闭一个批次：足量直接提交，碎批进入合并队列。"""
        cls = BatchMerge
        if len(cur[2]) < self._min:
            cls._small.append(cur)
            self._drain_small()
        else:
            head = cls._batches
            if head and len(head[0][2]) < self._min:
                # 头部小批没有前一批，由紧随其后的足量批吸收
                cur[2] = head[0][2] + cur[2]
                cls._merged += 1
                del head[0]
            head.append(cur)

    def _drain_small(self):
        """排空小批合并队列：碎批由前一批吸收；无前批时暂存为头部。"""
        cls = BatchMerge
        small = cls._small
        batches = cls._batches
        while small:
            cur = small.popleft()
            if batches:
                batches[-1][2].extend(cur[2])  # 状态随前一批
            else:
                batches.append(cur)
            cls._merged += 1

    def _finalize(self):
        """查询前收尾：把当前批次游标关闭并纳入批次序列。"""
        cur = BatchMerge._cur
        if cur is not None:
            BatchMerge._cur = None
            self._seal(cur)

    @staticmethod
    def _reset():
        """查询返回后重置流水线，下一批提交从干净状态开始。"""
        cls = BatchMerge
        cls._cur = None
        cls._batches = []
        cls._small = deque()
        cls._seen = set()
        cls._merged = 0

    # ---- 提交与查询 ----

    def push(self, shader, tex, inst):
        """追加"""
        if not isinstance(shader, str) or not shader:
            raise ValueError("shader 不能为空串")
        if not isinstance(tex, str) or not tex:
            raise ValueError("tex 不能为空串")
        cls = BatchMerge
        cur = cls._cur
        if (cur is not None and cur[0] == shader and cur[1] == tex
                and len(cur[2]) < self._cap):
            # 追加进当前批次：登记并查重
            seen = cls._seen
            if inst in seen:
                # 重复实例：回滚游标与去重表后报错
                cls._seen = set()
                cls._cur = None
                raise ValueError("实例重复: %r" % (inst,))
            seen.add(inst)
            cur[2].append(inst)
            return True
        # 状态变化或当前批已满：关闭当前批次，另开新批
        if cur is not None:
            cls._cur = None
            self._seal(cur)
        cls._cur = [shader, tex, [inst]]
        return True

    def batches(self):
        """批次"""
        self._finalize()
        out = [(b[0], b[1], list(b[2])) for b in BatchMerge._batches]
        BatchMerge._reset()
        return out

    def switches(self):
        """切换数"""
        self._finalize()
        batches = BatchMerge._batches
        n = 0
        for i in range(1, len(batches)):
            prev, cur = batches[i - 1], batches[i]
            if prev[0] != cur[0] or prev[1] != cur[1]:
                n += 1
        BatchMerge._reset()
        return n

    def merged(self):
        """合并数"""
        self._finalize()
        m = BatchMerge._merged
        BatchMerge._reset()
        return m
