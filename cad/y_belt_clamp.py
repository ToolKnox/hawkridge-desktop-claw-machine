"""Y belt clamp (printed x2, the right one is the mirror image: same file, printed mirrored in the slicer...
no: it is symmetric about its own y axis, so one file serves both sides), drawn on the left carriage at y_c = 0.
Two slots take the doubled ends of the outer Y belt run; two M3 from the top into the carriage's inserts.
Print: on its bottom face; the slots bridge 3 mm.
"""
from params import *
from geom import box, cyl
import joints

TOWER = (-140.0, -124.0, -12.0, 12.0, YCAR_HOUSE[5], 396.0)


def make(side=-1):
    m = lambda x: x if side < 0 else -x     # noqa: E731
    s = box(m(TOWER[0]), m(TOWER[1]), TOWER[2], TOWER[3], TOWER[4], TOWER[5])
    bx = -(PULLEY_X + (BELT_R0 + BELT_R1) / 2)
    for y0, y1 in ((TOWER[2] - 1, -2.0), (2.0, TOWER[3] + 1)):
        s = s.cut(box(m(bx - 1.5), m(bx + 1.5), y0, y1, Y_BELT_ZC - 4.0, Y_BELT_ZC + 4.0))
    for j in joints.ycar(side):
        for dia, s0, s1 in j["cuts"].get("y_clamp", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
