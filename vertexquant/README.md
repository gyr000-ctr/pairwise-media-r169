# vertexquant

## 题面（可直接粘贴）

顶点属性按定点量化能压带宽，但必须能算清最大重构误差，否则形变会超预算。构造参数 bits 取 2 到 16 的整数，否则抛 ValueError。quantize(v) 把 [-1,1] 内的值映射成整数码；dequantize(code) 还原为浮点；delta_encode(vs) 返回相邻差分码列表；max_error() 返回量化步长的一半。边界：v 越界、v 为 NaN、bits 越界、空序列差分，都要给出确定行为；其中前三者抛 ValueError，空序列返回空列表。硬性能：一百万个值量化总耗时不超过 250 毫秒；朴素做法每次重算除法与取整，必然超时。结构性要求：必须维护「步长与零点」两张常数表，量化只做一次乘加，不得每次重算。 工作目录为仓库内的 vertexquant/。 验收：cd vertexquant && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd vertexquant && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
