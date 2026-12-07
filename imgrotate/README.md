# imgrotate

## 题面（可直接粘贴）

旋转必须用逆映射采样：正向映射会留下空洞。构造参数 angle 为有限数（度），否则抛 ValueError。map_back(x, y) 返回该目标像素对应的源坐标；rotate(image) 返回同尺寸旋转结果；bounds() 返回 (cx, cy)；filled(image) 返回非零像素数。边界：angle 为 NaN、图为空、行宽不等、像素 NaN、空图计数，都要给出确定行为；全部抛 ValueError（空图计数返回 0）。硬性能：二十万像素旋转一次总耗时不超过 300 毫秒；朴素做法每像素正向映射再回填，必然超时。结构性要求：必须维护「旋转矩阵（正弦余弦）+ 中心坐标」两张结构，采样只做一次逆变换与双线性插值。领域约束：map_back 必须是正向映射的逆运算，越界采样必须取 0，且输出尺寸与输入完全一致。 工作目录为仓库内的 imgrotate/。 验收：cd imgrotate && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd imgrotate && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图像处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
