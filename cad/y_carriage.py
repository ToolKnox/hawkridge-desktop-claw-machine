"""Y carriages (printed: 'y-carriage-left' and 'y-carriage-right'), drawn at y_c = 0.

Housing with two LM8UU on the Y rod (pressed in from both ends against a centre ring), a lower block with blind
sockets for both X rods, two inserts on top for the Y belt clamp (y_belt_clamp.py).
Left: two inserts underneath for the X motor mount (x_motor_mount.py), X home switch shelf, Y home flag.
Right: two cheeks that carry the X idler on an M3 axle.
Print: on the outer side face (x = -+153, the lower block) on the bed: X sockets vertical, bearing bore a
horizontal 15 mm hole (allowed), cheeks stand upright; no supports.
"""
from params import *
from geom import box, ycyl, xcyl, cyl
import joints


def make(side):
    """side = -1 left (canonical numbers), +1 right (mirrored in x)."""
    m = lambda x: x if side < 0 else -x     # noqa: E731
    H, L = YCAR_HOUSE, YCAR_LOWER
    s = box(m(H[0]), m(H[1]), H[2], H[3], H[4], H[5]).union(box(m(L[0]), m(L[1]), L[2], L[3], L[4], L[5]))
    s = s.cut(ycyl(m(-YR_X), YR_Z, H[2] - 1, -4.0, LM_BORE)).cut(ycyl(m(-YR_X), YR_Z, 4.0, H[3] + 1, LM_BORE))
    s = s.cut(ycyl(m(-YR_X), YR_Z, -5.0, 5.0, 12.0))                                       # centre ring
    for yy in (-XR_DY, XR_DY):
        s = s.cut(xcyl(yy, XR_Z, m(L[1] + 1), m(-(ROD_L / 2 + ROD_END_PLAY)), ROD_HOLE))  # X rod sockets
    if side < 0:
        s = s.union(box(-124.0, -114.0, -10.0, 10.0, L[4], 327.0))                         # X switch shelf
        s = s.union(box(L[0], -144.0, H[2] - YFLAG_FWD, H[2] + 4.0, H[5] - 2.0, 378.0))     # Y home flag
    else:
        yi0, yi1 = XB_DY - IDL_W / 2, XB_DY + IDL_W / 2
        for (c0, c1, b0, b1) in ((yi0 - 4.0, yi0 - 1.0, yi0 - 1.0, yi0), (yi1 + 1.0, yi1 + 4.0, yi1, yi1 + 1.0)):
            s = s.union(box(110.0, 130.0, c0, c1, XB_Z - 11.0, XB_Z + 11.0))                 # cheek
            s = s.union(box(124.0, -L[0], c0, c1, XB_Z - 11.0, L[4] + 1))                    # cheek -> block
            s = s.union(ycyl(XP_X, XB_Z, b0, b1, 6.0))                                       # boss on inner race
    part = "ycar_L" if side < 0 else "ycar_R"
    for j in joints.ycar(side):
        for dia, s0, s1 in j["cuts"].get(part, []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    for sd in (-1, 1):
        v = make(sd).val()
        print(sd, v.isValid(), v.Volume())
