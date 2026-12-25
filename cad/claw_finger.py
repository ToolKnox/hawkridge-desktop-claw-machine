"""Claw fingers (printed x2: 'A' on the servo gear, 'B' on the idle gear), in the claw design frame.

Each finger is one print: an 18-tooth module-1.5 involute spur gear (own generator, geom.involute_gear_pts,
backlash 0.2) fused to a curved finger, both 10 mm thick (y 3..13). The gears mesh at a 27 mm centre distance,
so the fingers open and close symmetrically: alpha = 0 closed (3 mm tip gap), FINGER_OPEN_DEG open.
Finger A carries the servo horn (two horn screws + the centre screw through a counterbore).
Print: flat, front face (y = 13) on the bed; no supports.
"""
from params import *
from geom import involute_gear_pts, poly_xz, cyl
import joints

# finger B outline at alpha = 0 (x, z), pivot (GEAR_CX, GEAR_CZ); finger A is its mirror
FINGER_B = [(6.0, -36.0), (21.0, -38.0), (29.0, -55.0), (27.0, -76.0), (17.0, -94.0), (FINGER_GAP / 2, -101.0),
            (FINGER_GAP / 2, -95.0), (9.0, -88.0), (16.0, -74.0), (17.0, -57.0), (11.0, -45.0)]


def _rot(pts, cx, cz, ang):
    return [joints.rot_xz(cx, cz, x, z, ang) for x, z in pts]


def make(which, alpha=0.0):
    y0, y1 = CLAW_GY - GEAR_W / 2, CLAW_GY + GEAR_W / 2
    g = involute_gear_pts(GEAR_M, GEAR_Z, GEAR_PA, GEAR_BACKLASH)
    if which == "B":
        cx, ang = GEAR_CX, alpha
        gear = _rot([(cx + u, GEAR_CZ + v) for u, v in g], cx, GEAR_CZ, 180.0 / GEAR_Z + ang)
        fing = _rot(FINGER_B, cx, GEAR_CZ, ang)
    else:
        cx, ang = -GEAR_CX, -alpha
        gear = _rot([(cx + u, GEAR_CZ + v) for u, v in g], cx, GEAR_CZ, ang)
        fing = _rot([(-x, z) for x, z in FINGER_B][::-1], cx, GEAR_CZ, ang)
    s = poly_xz(gear, y0, y1).union(poly_xz(fing, y0, y1))
    part = "finger_" + which
    for j in joints.claw(alpha):
        for dia, s0, s1 in j["cuts"].get(part, []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    for w in "AB":
        v = make(w).val()
        print(w, v.isValid(), v.Volume())
