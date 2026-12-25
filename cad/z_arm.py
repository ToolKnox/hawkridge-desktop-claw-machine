"""Z-stop arm (printed x1), drawn at (x_c, y_c) = (0, 0): flange under the X carriage block, a tube around the
string down to the home height, and behind the tube (+y) a tab that carries the Z home switch with its lever
facing down. The claw's hat presses the lever at home; the coiled cord compresses around the tube.
The switch's two M2 screws go in from the back (heads in open space) and cut their thread in the tab.
Print: flange top face on the bed (upside down), tube up; the tab hangs from the tube on a 45 degree gusset and a
rib, so it needs no support.
"""
from params import *
from geom import box, zcyl, cyl, poly_xz
import joints
from bought import SW_L, SW_T

FLANGE = (-4.0, 22.0, -1.0, 14.0, XCAR[4] - 4.0, XCAR[4])
TUBE_Z0 = XCAR[4] - ARM_L
TAB_X = (STRING_DX + joints.ZSW_U0 - 2.0, STRING_DX + joints.ZSW_U0 + SW_L + 2.0)
TAB_Y = tuple(sorted((STRING_DY + joints.ZSW_SIDE * joints.ZSW_TAB_DY, STRING_DY + joints.ZSW_SIDE * 3.0)))  # fused into the tube wall (r 5)
RIB_W = 3.0


def make():
    s = box(*FLANGE)
    s = s.union(zcyl(STRING_DX, STRING_DY, TUBE_Z0, FLANGE[4], ARM_D))
    zt = joints.ZSW_TOP + 4.0
    s = s.union(box(TAB_X[0], TAB_X[1], TAB_Y[0], TAB_Y[1], TUBE_Z0, zt))                       # switch tab
    r0, r1 = STRING_DX - RIB_W / 2, STRING_DX + RIB_W / 2
    gusset = [(TAB_X[0], zt), (TAB_X[1], zt), (r1, zt + TAB_X[1] - r1), (r0, zt + r0 - TAB_X[0])]   # 45 deg sides
    s = s.union(poly_xz(gusset, TAB_Y[0], TAB_Y[1]))
    s = s.union(box(r0, r1, TAB_Y[0], TAB_Y[1], zt, FLANGE[4]))                                    # rib to the flange
    s = s.cut(zcyl(STRING_DX, STRING_DY, TUBE_Z0 - 1, FLANGE[5] + 1, 4.0))
    for j in joints.xcar():
        for dia, s0, s1 in j["cuts"].get("zarm", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    v = make().val()
    bb = v.BoundingBox()
    print(v.isValid(), len(v.Solids()), round(v.Volume(), 1), [round(x, 2) for x in (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)])
