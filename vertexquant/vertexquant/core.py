"""顶点属性按定点量化能压带宽，但必须能算清最大重构误差，否则形变会超预算。构造参数 bits 取 2 到 16 的整数，否则抛 ValueError。quantize(v) 把 [-1,1] 内的值映射成整数码；dequantize(code) 还原为浮点；delta_encode(vs) 返回相邻差分码列表；max_error() 返回量化步长的一半。边界：v 越界、v 为 NaN、bits 越界、空序列差分，都要给出确定行为；其中前三者抛 ValueError，空序列返回空列表。硬性能：一百万个值量化总耗时不超过 250 毫秒；朴素做法每次重算除法与取整，必然超时。结构性要求：必须维护「步长与零点」两张常数表，量化只做一次乘加，不得每次重算。"""


class VertexQuant:
    """顶点属性按定点量化能压带宽，但必须能算清最大重构误差，否则形变会超预算。构造参数 bits 取 2 到 16 的整数，否则抛 ValueError。quantize(v) 把 [-1,1] 内的值映射成整数码；dequantize(code) 还原为浮点；delta_encode(vs) 返回相邻差分码列表；max_error() 返回量化步长的一半。边界：v 越界、v 为 NaN、bits 越界、空序列差分，都要给出确定行为；其中前三者抛 ValueError，空序列返回空列表。硬性能：一百万个值量化总耗时不超过 250 毫秒；朴素做法每次重算除法与取整，必然超时。结构性要求：必须维护「步长与零点」两张常数表，量化只做一次乘加，不得每次重算。"""

    def __init__(self, bits):
        """构造"""
        raise NotImplementedError

    def quantize(self, v):
        """量化"""
        raise NotImplementedError

    def dequantize(self, code):
        """还原"""
        raise NotImplementedError

    def delta_encode(self, vs):
        """差分编码"""
        raise NotImplementedError

    def max_error(self):
        """最大误差"""
        raise NotImplementedError

