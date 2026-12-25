"""X motor mount (printed x1), drawn on the left Y carriage at y_c = 0: a 4 mm plate for the pancake X motor
(boss through, four M3 from the pulley side), a rib, and a flange screwed up into two inserts under the carriage's
lower block.
Print: on the plate's motor face (y = motor face) on the bed; flange and rib grow up; no supports.
"""
from params import *
from geom import box, ycyl, cyl
import joints

YF = joints.X_PUL_FACE_Y                       # motor face plane
FLANGE = (-142.0, -124.0, YF, -8.0, YCAR_LOWER[4] - 4.0, YCAR_LOWER[4])


def make():
    p = box(-142.0, -124.0, YF, YF + WM_PLATE_T, XB_Z - 24.0, FLANGE[5]).union(
        box(-124.0, -95.0, YF, YF + WM_PLATE_T, XB_Z - 24.0, XCAR[4] - 1.5))
    p = p.union(box(-142.0, -138.0, YF + WM_PLATE_T, -15.0, XB_Z - 24.0, FLANGE[5]))      # rib
    p = p.union(box(*FLANGE))
    p = p.cut(ycyl(-XP_X, XB_Z, YF - 1, YF + WM_PLATE_T + 1, NEMA_BOSS_HOLE))
    for j in joints.ycar(-1):
        for dia, s0, s1 in j["cuts"].get("x_mount", []):
            q = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            p = p.cut(cyl(q, j["d"], s1 - s0, dia))
    return p


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
