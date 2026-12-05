"""三角形填充必须定死边界规则，否则相邻两个三角形会重复覆盖共享边上的像素。构造参数 width 与 height 为不小于 1 的整数，否则抛 ValueError。fill(tri) 返回覆盖像素 (x, y) 列表，按 (y, x) 升序；rule_hits(tri) 返回落在规则边上的像素数；covered(tri) 返回覆盖数；shared(a, b) 返回两三角形共同覆盖像素数。边界：顶点含 NaN、三角形退化"""


class ScanFill:
    """三角形填充必须定死边界规则，否则相邻两个三角形会重复覆盖共享边上的像素。构造参数 width 与 height 为不小于 1 的整数，否则抛 ValueError。fill(tri) 返回覆盖像素 (x, y) 列表，按 (y, x) 升序；rule_hits(tri) 返回落在规则边上的像素数；covered(tri) 返回覆盖数；shared(a, b) 返回两三角形共同覆盖像素数。边界：顶点含 NaN、三角形退化"""

    def __init__(self, width, height):
        """构造"""
        raise NotImplementedError

    def fill(self, tri):
        """填充"""
        raise NotImplementedError

    def rule_hits(self, tri):
        """规则边像素"""
        raise NotImplementedError

    def covered(self, tri):
        """覆盖数"""
        raise NotImplementedError

    def shared(self, a, b):
        """共同像素"""
        raise NotImplementedError

