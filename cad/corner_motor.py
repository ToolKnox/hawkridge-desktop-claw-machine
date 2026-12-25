"""Corner motor block (printed x2: left-rear, and rotated 180 degrees at right-front).

Top plate on the two top rails + the post top, Y motor on top (shaft down), Y rod socket hanging in the
inside corner, one M5 into the side rail's inner slot. Canonical frame: left-rear corner.
Print: plate top face on the bed (upside down), the holder grows up; no supports.
"""
from params import *
from geom import box, zcyl, ycyl, cyl
import joints

PLATE = (-HOUT, -104.0, 86.0, HOUT)       # x0, x1, y0, y1 of the top plate (left-rear)


def holder(sy):
    """Rod socket block hanging in the corner (sy = +1 rear, -1 front)."""
    up = box(HOLD_X0, HOLD_X1, sy * HOLD_Y0, sy * HOLD_YMAX_HI, HOLD_ZSPLIT, PLATE_Z0)
    lo = box(HOLD_X0, -130.0, sy * HOLD_Y0, sy * HOLD_YMAX_LO, HOLD_ZLO, HOLD_ZSPLIT)
    s = up.union(lo)
    rod_end = sy * (ROD_L / 2 + ROD_END_PLAY)
    s = s.cut(ycyl(-YR_X, YR_Z, sy * (HOLD_Y0 - 1.0), rod_end, ROD_HOLE))
    return s


def make():
    s = box(PLATE[0], PLATE[1], PLATE[2], PLATE[3], PLATE_Z0, PLATE_Z1)
    s = s.union(holder(1))
    # motor: boss recess from the top, shaft clearance through
    s = s.cut(zcyl(-PULLEY_X, PULLEY_Y, PLATE_Z1 - NEMA_BOSS_H, PLATE_Z1 + 1, NEMA_BOSS_HOLE))
    s = s.cut(zcyl(-PULLEY_X, PULLEY_Y, PLATE_Z0 - 1, PLATE_Z1, 8.0))
    for j in joints.corner_motor():
        for dia, s0, s1 in j["cuts"].get("corner_motor", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
