# scanfill

## 题面（可直接粘贴）

三角形填充必须定死边界规则，否则相邻两个三角形会重复覆盖共享边上的像素。构造参数 width 与 height 为不小于 1 的整数，否则抛 ValueError。fill(tri) 返回覆盖像素 (x, y) 列表，按 (y, x) 升序；rule_hits(tri) 返回落在规则边上的像素数；covered(tri) 返回覆盖数；shared(a, b) 返回两三角形共同覆盖像素数。边界：顶点含 NaN、三角形退化（三点共线）、顶点越界、空三角形列表，都要给出确定行为；其中前三者抛 ValueError。硬性能：一万个三角形各填一次总耗时不超过 300 毫秒；朴素做法对包围盒每像素再测三次边，必然超时。结构性要求：必须维护「活动边表」，按扫描线推进，不得逐像素点内测试。 工作目录为仓库内的 scanfill/。 验收：cd scanfill && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd scanfill && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
