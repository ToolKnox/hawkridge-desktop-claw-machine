"""Skirt panels (printed x8): the lower 95 mm of every cabinet face, outside the posts and the bottom rails,
two halves per face. 'plain' (x6, used mirrored/rotated), 'door' (front-left, prize door for the chute tongue),
'console' (front-right, cable hole and the two console bolts). Canonical: front face.
Print: flat; no supports.
"""
from params import *
from geom import box, ycyl, cyl
import joints


def make(kind="plain"):
    x0, x1 = (-SKIRT_HALF, 0.0) if kind != "console" else (0.0, SKIRT_HALF)
    s = box(x0, x1, -HOUT - SKIRT_T, -HOUT, 0.0, SKIRT_H)
    if kind == "door":
        s = s.cut(box(DOOR[0], DOOR[1], -HOUT - SKIRT_T - 1, -HOUT + 1, DOOR[2], DOOR[3]))
    if kind == "console":
        x, z, d = joints.CABLE_HOLE
        s = s.cut(ycyl(x, z, -HOUT - SKIRT_T - 1, -HOUT + 1, d))
    part = {"plain": "skirt_plain", "door": "skirt_door", "console": "skirt_console"}[kind]
    for j in joints.skirt(kind):
        for dia, s0, s1 in j["cuts"].get(part, []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    for k in ("plain", "door", "console"):
        v = make(k).val()
        print(k, v.isValid(), v.Volume())
