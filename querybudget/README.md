# querybudget

## 题面（可直接粘贴）

查询池不只是复用槽位：每帧有提交配额，超额必须排队到下一帧，不能无限塞。构造参数 slots 为正整数槽数，quota 为正整数每帧配额，否则抛 ValueError。issue(frame, n) 提交 n 个查询返回本帧实际入池数，超出配额部分计入 deferred()；put(slot, visible) 回填返回是否成功；take(slot) 返回 (tag, visible) 或 None；drain(frame) 把排队项释放到本帧并返回释放数；free_slots() 返回空槽数。边界：frame 倒退、n 为负、配额为 0、槽号越界、重复回填同一槽，都要给出确定行为；其中前三类抛 ValueError，越界抛 IndexError，重复回填返回 False。硬性能：二十万次 issue 与 drain 交替执行总耗时不超过 250 毫秒；朴素做法每次重建槽表，必然超时。结构性要求：必须维护「环形槽位表 + 每帧待处理队列」两张结构，配额判定只做一次比较。领域约束：同一帧内入池数必须严格不超过 quota，超出的必须留在队列里等 drain。 工作目录为仓库内的 querybudget/。 验收：cd querybudget && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd querybudget && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
