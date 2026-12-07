"""匹配不是映射完就算：匹配后与参考的累计分布偏差必须压到容差以内。构造参数 bins 为不小于 2 的整数，tol 为 (0,1] 内有限数，非法抛 ValueError。cdf(image) 返回累计分布；lut(ref) 返回映射表；match(image, ref) 返回映射后图像；error(image, ref) 返回匹配后与参考的 CDF 最大偏差；bins() 返回分箱数。边界：bins 小于 2、tol 越界、像素越界、像素 NaN、空图；全部抛 ValueError（空图返回空列表）。硬性能：十万像素匹配一次总耗时不超过 150 毫秒；朴素做法每像素重算两次累计分布，必然超时。结构性要求：必须维护「输入 CDF + 参考 CDF + 映射表」三张结构，匹配只做一次下标查表。领域约束：映射表必须单调不减且两端固定，匹配后的 CDF 与参考 CDF 的最大逐箱偏差必须不超过 tol。 工作目录为仓库内的 histquant/。 验收：cd histquant && python -m pytest tests -q。 实现只允许使用 Python 标准库。"""


class HistQuant:
    """匹配不是映射完就算：匹配后与参考的累计分布偏差必须压到容差以内。构造参数 bins 为不小于 2 的整数，tol 为 (0,1] 内有限数，否则抛 ValueError。cdf(image) 返回累计分布；lut(ref) 返回映射表；match(image, ref) 返回映射后图像；error(image, ref) 返回匹配后与参考的 CDF 最大偏差；bins() 返回分箱数。边界：bins 小于 2、tol 越界、像素越界、像素 NaN、空图，都要给出确定行为；全部抛 ValueError（空图返回空列表）。硬性能：二十万像素匹配一次总耗时不超过 300 毫秒；朴素做法每像素重算两次累计分布，必然超时。结构性要求：必须维护「输入 CDF + 参考 CDF + 映射表」三张结构，匹配只做一次下标查表。领域约束：映射表必须单调不减且两端固定，匹配后的 CDF 与参考 CDF 的最大逐箱偏差必须不超过 tol。"""

    def __init__(self, bins, tol):
        """构造"""
        raise NotImplementedError

    def cdf(self, image):
        """累计分布"""
        raise NotImplementedError

    def lut(self, ref):
        """映射表"""
        raise NotImplementedError

    def match(self, image, ref):
        """匹配"""
        raise NotImplementedError

    def error(self, image, ref):
        """最大偏差"""
        raise NotImplementedError

    def bins(self):
        """分箱数"""
        raise NotImplementedError
