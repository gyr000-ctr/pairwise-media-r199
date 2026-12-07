"""暗角中心不一定在画面正中：镜头光心偏了，用画面中心算会一侧过暗。构造参数 strength 为 [0,1] 内有限数，radius 为 (0,1] 内有限数，aspect 为正有限数，cx 与 cy 为 [0,1] 内有限数，非法抛 ValueError。center() 返回 (cx, cy)；at(x, y, w, h) 返回该像素系数；apply(image) 返回压暗图；restore(image) 返回还原图；strength() 返回强度。边界：strength 越界、radius 越界、aspect 非正、center 越界、坐标为负、宽高非正；全部抛 ValueError。硬性能：十万像素 apply 与 restore 各一次总耗时不超过 150 毫秒；朴素做法每像素重算开方，必然超时。结构性要求：必须维护「光心（相对坐标）+ 归一化半径平方 + 宽高比校正」三个常量，判定只用平方比较。领域约束：归一化距离必须按 (x 除 w 减 cx) 与 (y 除 h 减 cy) 各除半幅再取平方相加，且 restore(apply(x)) 必须逐像素回到原值（误差不超过 1e-9）。 工作目录为仓库内的 vigcenter/。 验收：cd vigcenter && python -m pytest tests -q。 实现只允许使用 Python 标准库。"""


class VigCenter:
    """暗角中心不一定在画面正中：镜头光心偏了，用画面中心算会一侧过暗。构造参数 strength 为 [0,1] 内有限数，radius 为 (0,1] 内有限数，aspect 为正有限数，cx 与 cy 为 [0,1] 内有限数，否则抛 ValueError。center() 返回 (cx, cy)；at(x, y, w, h) 返回该像素系数；apply(image) 返回压暗图；restore(image) 返回还原图；strength() 返回强度。边界：strength 越界、radius 越界、aspect 非正、center 越界、坐标为负、宽高非正，都要给出确定行为；全部抛 ValueError。硬性能：二十万像素 apply 与 restore 各一次总耗时不超过 300 毫秒；朴素做法每像素重算开方，必然超时。结构性要求：必须维护「光心（相对坐标）+ 归一化半径平方 + 宽高比校正」三个常量，判定只用平方比较。领域约束：归一化距离必须按 (x 除 w 减 cx) 与 (y 除 h 减 cy) 各除半幅再取平方相加，且 restore(apply(x)) 必须逐像素回到原值（误差不超过 1e-9）。"""

    def __init__(self, strength, radius, aspect, cx, cy):
        """构造"""
        raise NotImplementedError

    def center(self):
        """光心"""
        raise NotImplementedError

    def at(self, x, y, w, h):
        """系数"""
        raise NotImplementedError

    def apply(self, image):
        """压暗"""
        raise NotImplementedError

    def restore(self, image):
        """还原"""
        raise NotImplementedError

    def strength(self):
        """强度"""
        raise NotImplementedError
