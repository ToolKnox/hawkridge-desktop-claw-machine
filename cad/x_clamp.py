"""X belt clamp (printed x1), drawn at (x_c, y_c) = (0, 0): two slots that take the doubled ends of the upper
X belt run, screwed up into two inserts in the X carriage block.
Print: on its top face (z = block bottom face on the bed); no supports.
"""
from params import *
from geom import box, cyl
import joints

CLAMP = (-10.0, 10.0, -17.0, -2.0, XB_Z + BELT_R0 - 2.0, XCAR[4])


def make():
    c = box(*CLAMP)
    zc = XB_Z + (BELT_R0 + BELT_R1) / 2
    for x0, x1 in ((CLAMP[0] - 1, -2.0), (2.0, CLAMP[1] + 1)):
        c = c.cut(box(x0, x1, XB_DY - 3.5, XB_DY + 3.5, zc - 1.5, zc + 1.5))
    for j in joints.xcar():
        for dia, s0, s1 in j["cuts"].get("x_clamp", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            c = c.cut(cyl(p, j["d"], s1 - s0, dia))
    return c


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
