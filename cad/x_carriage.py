"""X carriage (printed x1), drawn at (x_c, y_c) = (0, 0).

Block riding both X rods on one LM8UU each (pushed in from -x against a lip at +x), the winch motor on top
(shaft +y) on a vertical plate with two gussets, a string slot down through the block, M3 inserts underneath for
the belt clamp and the z-stop arm.
Print: on its -x side face (x = -22 on the bed): bores vertical, plate and block both start on the bed.
"""
from params import *
from geom import box, xcyl, ycyl, cyl
import joints

SLOT = (STRING_DX - 4.0, STRING_DX + 4.0, -2.5, 9.0)


def body():
    x0, x1, y0, y1, z0, z1 = XCAR
    s = box(x0, x1, y0, y1, z0, z1)
    for yy in (-XR_DY, XR_DY):
        s = s.cut(xcyl(yy, XR_Z, x0 - 1, x0 + LM_L, LM_BORE))
        s = s.cut(xcyl(yy, XR_Z, x0 + LM_L - 0.01, x1 + 1, 12.0))       # lip (rod clearance 2 mm)
    s = s.cut(box(SLOT[0], SLOT[1], SLOT[2], SLOT[3], z0 - 1, z1 + 1))  # string slot
    return s


def plate():
    y0 = joints.WM_FACE_Y
    p = box(XCAR[0], XCAR[1], y0, y0 + WM_PLATE_T, XCAR[5], joints.WM_AXIS_Z + NEMA / 2 + 1.0)
    p = p.cut(ycyl(0.0, joints.WM_AXIS_Z, y0 - 1, y0 + WM_PLATE_T + 1, NEMA_BOSS_HOLE))
    for x0 in (XCAR[0], XCAR[1] - 3.0):            # side gussets behind the spool
        p = p.union(box(x0, x0 + 3.0, y0 + WM_PLATE_T, y0 + WM_PLATE_T + 6.0, XCAR[5], XCAR[5] + 20.0))
    return p


def make():
    s = body().union(plate())
    for j in joints.xcar():
        for dia, s0, s1 in j["cuts"].get("xcar", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
