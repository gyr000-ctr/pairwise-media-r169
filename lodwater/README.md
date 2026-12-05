# lodwater

## 题面（可直接粘贴）

分块 LOD 有父子依赖：子块要降级，父块必须先降级，否则接缝会裂。构造参数 budget 为正整数字节预算，否则抛 ValueError。add(tile, parent, error, cost) 登记分块，parent 为空表示根块，error 与 cost 为正有限数；select() 返回可降级集合，必须满足「子块在集合内则父块也在」；chosen() 返回按误差除代价降序的名字；total_error() 返回剩余误差和；blocked() 返回被父块挡住的子块数。边界：父块未登记、出现环、error 非正、cost 非正、空登记后调 select，都要给出确定行为；其中前三类与 cost 非正抛 ValueError，父块未登记抛 KeyError。硬性能：十万块上选择一次总耗时不超过 300 毫秒；朴素做法反复重排，必然超时。结构性要求：必须维护「依赖树 + 按密度排序的候选表」两张结构，级联检查只自底向上走一趟。领域约束：select() 的结果闭包必须对 parent 关系封闭，blocked() 必须等于因父未降而放弃的子块数。 工作目录为仓库内的 lodwater/。 验收：cd lodwater && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd lodwater && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
