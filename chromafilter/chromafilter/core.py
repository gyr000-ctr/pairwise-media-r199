"""直接 2x2 平均会串色：下采样前必须先做 3x3 高斯低通，否则高频边缘漏进色度。构造参数 w 与 h 为不小于 4 的偶数，非法抛 ValueError。kernel() 返回 3x3 高斯核；to420(rgb) 返回 (y, u, v)；to444(y, u, v) 返回 rgb；chroma_size() 返回色度尺寸。边界：宽高为奇数、宽高小于 4、rgb 尺寸不符、像素越界、像素 NaN；全部抛 ValueError。硬性能：十万像素往返转换一次总耗时不超过 150 毫秒；朴素做法每像素重算卷积，必然超时。结构性要求：必须维护「可分离 3x3 高斯（先横后纵）+ 色度平面」两张结构，下采样只做一次卷积加块内平均。领域约束：色度样本必须等于「先 3x3 高斯再加权平均 2x2 块」的结果（边界按复制延拓），上采样必须仍为最近邻复制。 工作目录为仓库内的 chromafilter/。 验收：cd chromafilter && python -m pytest tests -q。 实现只允许使用 Python 标准库。"""


class ChromaFilter:
    """直接 2x2 平均会串色：下采样前必须先做 3x3 高斯低通，否则高频边缘漏进色度。构造参数 w 与 h 为不小于 4 的偶数，否则抛 ValueError。kernel() 返回 3x3 高斯核；to420(rgb) 返回 (y, u, v)；to444(y, u, v) 返回 rgb；chroma_size() 返回色度尺寸。边界：宽高为奇数、宽高小于 4、rgb 尺寸不符、像素越界、像素 NaN，都要给出确定行为；全部抛 ValueError。硬性能：二十万像素往返转换一次总耗时不超过 300 毫秒；朴素做法每像素重算卷积，必然超时。结构性要求：必须维护「可分离 3x3 高斯（先横后纵）+ 色度平面」两张结构，下采样只做一次卷积加块内平均。领域约束：色度样本必须等于「先 3x3 高斯再加权平均 2x2 块」的结果（边界按复制延拓），上采样必须仍为最近邻复制。"""

    def __init__(self, w, h):
        """构造"""
        raise NotImplementedError

    def kernel(self):
        """高斯核"""
        raise NotImplementedError

    def to420(self, rgb):
        """转 420"""
        raise NotImplementedError

    def to444(self, y, u, v):
        """转 444"""
        raise NotImplementedError

    def chroma_size(self):
        """色度尺寸"""
        raise NotImplementedError
