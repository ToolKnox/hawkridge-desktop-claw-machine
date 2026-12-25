"""Corner idler block (printed x2: left-front, and rotated 180 degrees at right-rear).

Same plate and rod socket as the motor corner (mirrored in y), plus a boss under the plate on which the Y belt
idler hangs (M3 x 25 down through plate, boss and idler, nut under the idler's inner race), and a shelf for the
Y home switch (used at left-front only).
Print: plate top face on the bed (upside down), holder, boss and shelf grow up; no supports.
"""
from params import *
from geom import box, zcyl, cyl
import joints
import corner_motor

PLATE = (-HOUT, -104.0, -HOUT, -86.0)
IDL_Z0 = Y_BELT_ZC - IDL_W / 2
IDL_Z1 = Y_BELT_ZC + IDL_W / 2


def make():
    s = box(PLATE[0], PLATE[1], PLATE[2], PLATE[3], PLATE_Z0, PLATE_Z1)
    s = s.union(corner_motor.holder(-1))
    s = s.union(zcyl(-PULLEY_X, -PULLEY_Y, IDL_Z1, PLATE_Z0, 6.0))                  # boss on the inner race
    s = s.union(box(-HIN, -130.0, -HOLD_Y0, -HOLD_Y0 + 10.0, 359.0, 366.0))         # Y home switch shelf
    for j in joints.corner_idler():
        for dia, s0, s1 in j["cuts"].get("corner_idler", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
