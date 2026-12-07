"""缩略图按 cover 裁剪：先按目标比例居中切，再缩放，不能拉伸。构造参数 tw 与 th 为正整数目标尺寸，非法抛 ValueError。crop_box(w, h) 返回居中裁剪框 (x0, y0, x1, y1)；crop(image) 返回裁剪结果；scale(w, h) 返回缩放比；size() 返回目标尺寸。边界：目标尺寸为 0、源尺寸为 0、图小于目标、行宽不等、像素 NaN；全部抛 ValueError（图小于目标按比例放大）。硬性能：十万像素裁剪一次总耗时不超过 125 毫秒；朴素做法逐像素复制再缩放，必然超时。结构性要求：必须维护「裁剪框 + 缩放比」两张结构，裁剪只按范围切片。领域约束：裁剪框宽高比必须等于目标宽高比，且必须居中（左右/上下留白差不超过 1 像素）。 工作目录为仓库内的 thumbcrop/。 验收：cd thumbcrop && python -m pytest tests -q。 实现只允许使用 Python 标准库。"""


class ThumbCrop:
    """缩略图按 cover 裁剪：先按目标比例居中切，再缩放，不能拉伸。构造参数 tw 与 th 为正整数目标尺寸，否则抛 ValueError。crop_box(w, h) 返回居中裁剪框 (x0, y0, x1, y1)；crop(image) 返回裁剪结果；scale(w, h) 返回缩放比；size() 返回目标尺寸。边界：目标尺寸为 0、源尺寸为 0、图小于目标、行宽不等、像素 NaN，都要给出确定行为；全部抛 ValueError（图小于目标按比例放大）。硬性能：二十万像素裁剪一次总耗时不超过 250 毫秒；朴素做法逐像素复制再缩放，必然超时。结构性要求：必须维护「裁剪框 + 缩放比」两张结构，裁剪只按范围切片。领域约束：裁剪框宽高比必须等于目标宽高比，且必须居中（左右/上下留白差不超过 1 像素）。"""

    def __init__(self, tw, th):
        """构造"""
        raise NotImplementedError

    def crop_box(self, w, h):
        """裁剪框"""
        raise NotImplementedError

    def crop(self, image):
        """裁剪"""
        raise NotImplementedError

    def scale(self, w, h):
        """缩放比"""
        raise NotImplementedError

    def size(self):
        """目标尺寸"""
        raise NotImplementedError
