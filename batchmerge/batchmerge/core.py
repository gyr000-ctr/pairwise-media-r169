"""零碎小批比状态切换还贵：批要按容量切，小批还得并入相邻批。构造参数 cap 与 min_batch 为正整数且 min_batch 不大于 cap，否则抛 ValueError。push(shader, tex, inst) 追加实例返回是否新开批次；batches() 返回 [(shader, tex, 实例列表)]；switches() 返回相邻异状态批次数；merged() 返回被合并的小批数。边界：shader 或 tex 为空串、inst 重复、cap 为 0、min_batch 大于 cap、空提交后取 batches，都要给出确定行为；其中前四类抛 ValueError，空提交返回空列表。硬性能：二十万实例、状态每 512 个变一次总耗时不超过 300 毫秒；朴素做法每个实例回扫已有批次，必然超时。结构性要求：必须维护「当前批次游标 + 小批合并队列」两张结构，合并只与相邻批比较。领域约束：合并后除唯一批次外每批实例数不得少于 min_batch，被并小批的状态必须由前一批吸收，switches 反映合并后的结果。"""


class BatchMerge:
    """零碎小批比状态切换还贵：批要按容量切，小批还得并入相邻批。构造参数 cap 与 min_batch 为正整数且 min_batch 不大于 cap，否则抛 ValueError。push(shader, tex, inst) 追加实例返回是否新开批次；batches() 返回 [(shader, tex, 实例列表)]；switches() 返回相邻异状态批次数；merged() 返回被合并的小批数。边界：shader 或 tex 为空串、inst 重复、cap 为 0、min_batch 大于 cap、空提交后取 batches，都要给出确定行为；其中前四类抛 ValueError，空提交返回空列表。硬性能：二十万实例、状态每 512 个变一次总耗时不超过 300 毫秒；朴素做法每个实例回扫已有批次，必然超时。结构性要求：必须维护「当前批次游标 + 小批合并队列」两张结构，合并只与相邻批比较。领域约束：合并后除唯一批次外每批实例数不得少于 min_batch，被并小批的状态必须由前一批吸收，switches 反映合并后的结果。"""

    def __init__(self, cap, min_batch):
        """构造"""
        raise NotImplementedError

    def push(self, shader, tex, inst):
        """追加"""
        raise NotImplementedError

    def batches(self):
        """批次"""
        raise NotImplementedError

    def switches(self):
        """切换数"""
        raise NotImplementedError

    def merged(self):
        """合并数"""
        raise NotImplementedError
