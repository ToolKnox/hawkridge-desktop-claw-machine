"""Winch spool (printed x1) on the winch motor shaft (D-flat, M3 set screw into a nut trap), drawn at
(x_c, y_c) = (0, 0). Core 20 mm, flanges 32 mm. The string is tied through the 2 mm cross hole in the core.
Print: flange A on the bed, hub up; no supports.
"""
from params import *
from geom import box, ycyl, zcyl
import joints

HUB = (-7.0, -3.0)              # y range of the hub (motor side)
FL_A = (-3.0, -1.5)
CORE = (-1.5, 8.0)
FL_B = (8.0, 9.5)


def make():
    z = joints.WM_AXIS_Z
    s = ycyl(0.0, z, HUB[0], HUB[1], 14.0)
    s = s.union(ycyl(0.0, z, FL_A[0], FL_A[1], SPOOL_FL_D)).union(ycyl(0.0, z, CORE[0], CORE[1], SPOOL_CORE_D))
    s = s.union(ycyl(0.0, z, FL_B[0], FL_B[1], SPOOL_FL_D))
    s = s.cut(ycyl(0.0, z, HUB[0] - 1, FL_B[1] + 1, NEMA_SHAFT_D + 0.2))                     # shaft bore
    s = s.cut(zcyl(0.0, (HUB[0] + HUB[1]) / 2, z, z + 8.0, 3.2))                              # set-screw hole
    s = s.cut(box(-M3_NUT_AF / 2 - 0.2, M3_NUT_AF / 2 + 0.2, HUB[0] - 1, HUB[1] - 0.8,
                  z + 3.3, z + 3.3 + M3_NUT_H + 0.4))                                       # nut trap (slot)
    s = s.cut(box(-1.0, 1.0, 1.0, 3.0, z - SPOOL_CORE_D, z + SPOOL_CORE_D))                    # string cross hole
    return s


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
