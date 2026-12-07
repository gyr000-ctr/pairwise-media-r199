"""旋转必须用逆映射采样：正向映射会留下空洞。构造参数 angle 为有限数（度），否则抛 ValueError。map_back(x, y) 返回该目标像素对应的源坐标；rotate(image) 返回同尺寸旋转结果；bounds() 返回 (cx, cy)；filled(image) 返回非零像素数。边界：angle 为 NaN、图为空、行宽不等、像素 NaN、空图计数，都要给出确定行为；全部抛 ValueError（空图计数返回 0）。硬性能：二十万像素旋转一次总耗时不超过 300 毫秒；朴素做法每像素正向映射再回填，必然超时。结构性要求：必须维护「旋转矩阵（正弦余弦）+ 中心坐标」两张结构，采样只做一次逆变换与双线性插值。领域约束：map_back 必须是正向映射的逆运算，越界采样必须取 0，且输出尺寸与输入完全一致。"""

import math


class ImgRotate:
    """逆映射旋转器。

    维护两张结构：

    * ``_matrix`` —— 旋转矩阵的正弦、余弦 ``(cos, sin)``；
    * ``_center`` —— 旋转中心 ``(cx, cy)``。

    旋转只对每个目标像素做一次逆变换，再用双线性插值采样源图；
    越界采样按 0，输出尺寸与输入完全一致。
    """

    def __init__(self, angle):
        """构造。

        参数 ``angle`` 必须是有限数（单位为度），否则抛 ValueError。
        旋转中心默认取 (2.0, 2.0)，``rotate(image)`` 会按图像尺寸更新它。
        """
        if isinstance(angle, bool):
            raise ValueError("angle must be a finite number in degrees")
        try:
            value = float(angle)
        except (TypeError, ValueError):
            raise ValueError("angle must be a finite number in degrees") from None
        if not math.isfinite(value):
            raise ValueError("angle must be a finite number in degrees")
        radians = math.radians(value)
        self._angle = value
        self._matrix = (math.cos(radians), math.sin(radians))
        self._center = (2.0, 2.0)

    # ------------------------------------------------------------------
    # 结构访问
    # ------------------------------------------------------------------
    def bounds(self):
        """返回旋转中心 (cx, cy)。"""
        return self._center

    def map_back(self, x, y):
        """把目标像素 (x, y) 逆映射回源坐标。

        与正向映射（绕中心旋转 angle 度）严格互逆：若
        ``forward(sx, sy) = center + R * (s - center)``，
        则本方法返回 ``center + R^T * (p - center)``。
        """
        cos_a, sin_a = self._matrix
        cx, cy = self._center
        dx = x - cx
        dy = y - cy
        return (cx + dx * cos_a + dy * sin_a,
                cy - dx * sin_a + dy * cos_a)

    # ------------------------------------------------------------------
    # 输入校验
    # ------------------------------------------------------------------
    @staticmethod
    def _prepare(image):
        """校验图像并返回 ``(width, height, rows)``。

        空图返回 ``(0, 0, [])``；行宽不等、像素 NaN / 非有限数、
        形状非法一律抛 ValueError。
        """
        try:
            height = len(image)
        except TypeError:
            raise ValueError("image must be a sequence of rows") from None
        if height == 0:
            return 0, 0, []
        try:
            width = len(image[0])
        except (TypeError, IndexError):
            raise ValueError("image must be a sequence of rows") from None
        if width == 0:
            return 0, 0, []

        rows = []
        for row in image:
            try:
                row_len = len(row)
            except TypeError:
                raise ValueError("image rows must be sequences") from None
            if row_len != width:
                raise ValueError("image rows must all have the same width")
            # sum() 在 C 层遍历：任一 NaN 会污染结果，inf 也会被识别；
            # 比逐像素 Python 比较快得多，且不改变像素类型。
            try:
                total = sum(row)
            except TypeError:
                raise ValueError("image pixels must be numbers") from None
            try:
                finite = math.isfinite(total)
            except OverflowError:
                finite = True  # 大整数求和溢出 float，但不是 NaN
            if not finite:
                for value in row:
                    try:
                        pixel = float(value)
                    except (TypeError, ValueError):
                        raise ValueError(
                            "image pixels must be numbers") from None
                    if not math.isfinite(pixel):
                        raise ValueError(
                            "image pixels must be finite numbers")
            rows.append(row)
        return width, height, rows

    # ------------------------------------------------------------------
    # 旋转
    # ------------------------------------------------------------------
    def rotate(self, image):
        """按逆映射 + 双线性插值旋转图像，尺寸与输入一致。

        每个输出像素只做一次逆变换，坐标按行线性递推；
        四个采样点中越界的部分取 0。
        """
        width, height, rows = self._prepare(image)
        if width == 0 or height == 0:
            return []

        cos_a, sin_a = self._matrix
        cx = width / 2.0
        cy = height / 2.0
        self._center = (cx, cy)

        # 源图四周各留 2 像素零边：采样下标无需再做逐点边界判定，
        # 落在零边上的点自然贡献 0。
        pad = 2
        stride = width + 2 * pad
        flat = [0.0] * (stride * (height + 2 * pad))
        for r, row in enumerate(rows):
            base = (r + pad) * stride + pad
            flat[base:base + width] = row

        # 目标像素 x 递增时源坐标线性变化；每行起点只算一次。
        # 平移 +2 使所有合法下标落在非负区间，int() 即 floor。
        x_limit = width + 3.0
        y_limit = height + 3.0

        result = []
        append = result.append
        for y in range(height):
            dy = y - cy
            tx = cx - cx * cos_a + dy * sin_a + 2.0
            ty = cy + cx * sin_a + dy * cos_a + 2.0
            out_row = []
            out_append = out_row.append
            for _ in range(width):
                if 0.0 <= tx < x_limit and 0.0 <= ty < y_limit:
                    ix = int(tx)
                    iy = int(ty)
                    fx = tx - ix
                    fy = ty - iy
                    p = iy * stride + ix
                    v00 = flat[p]
                    v10 = flat[p + 1]
                    v01 = flat[p + stride]
                    v11 = flat[p + stride + 1]
                    value = (v00
                             + fx * (v10 - v00)
                             + fy * (v01 - v00)
                             + fx * fy * (v00 - v10 - v01 + v11))
                    if value < 0.0:
                        value = 0.0
                    out_append(value)
                else:
                    out_append(0.0)
                tx += cos_a
                ty -= sin_a
            append(out_row)
        return result

    # ------------------------------------------------------------------
    # 非零像素计数
    # ------------------------------------------------------------------
    def filled(self, image):
        """返回图像中非零像素的个数；空图返回 0。"""
        width, height, rows = self._prepare(image)
        if width == 0 or height == 0:
            return 0
        count = 0
        for row in rows:
            for value in row:
                if value != 0.0:
                    count += 1
        return count
