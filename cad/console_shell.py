"""Control console shell (printed x1), absolute frame, in front of the right half of the cabinet.

Open-bottom box: 4 mm top panel with the joystick (24 mm shaft hole, four M3 through the mounting plate's slots),
the 30 mm button (panel thinned to 2 mm around it from below), the OLED window with four bosses; four corner
columns with M3 inserts for the base; USB-B opening and vents in the left wall; DC jack and rocker in the right
wall; back wall bolted to the skirt (two M3) with clearance holes for the skirt's screw heads and a cable hole.
Print: upside down (top panel on the bed); no supports (the wall openings bridge <= 14 mm).
"""
from params import *
from geom import box, zcyl, xcyl, ycyl, cyl
import joints


def make():
    x0, x1, y0, y1, z0, z1 = CON
    w = CON_WALL
    s = box(x0, x1, y0, y1, z0, z1).cut(box(x0 + w, x1 - w, y0 + w, y1 - w, z0 - 1, z1 - CON_TOP_T))
    zt = z1 - CON_TOP_T
    for x, y in joints.CON_BOSSES:
        s = s.union(zcyl(x, y, CON_BASE_T + 0.2, zt, 10.0))   # overlaps the walls by 0.5 (no tangent edge)
    for i in (-1, 1):
        for j in (-1, 1):
            s = s.union(zcyl(OLED_XY[0] + i * OLED_HOLES[0], OLED_XY[1] + j * OLED_HOLES[1], zt - 1.4, zt, 4.0))
    s = s.cut(zcyl(JOY_XY[0], JOY_XY[1], zt - 1, z1 + 1, JOY_HOLE))
    s = s.cut(zcyl(BTN_XY[0], BTN_XY[1], zt - 1, z1 + 1, BTN_HOLE))
    s = s.cut(zcyl(BTN_XY[0], BTN_XY[1], zt - 1, z1 - BTN_PANEL, BTN_CBORE_D))
    s = s.cut(box(OLED_XY[0] - OLED_WIN[0] / 2, OLED_XY[0] + OLED_WIN[0] / 2, OLED_XY[1] - 1.5 - OLED_WIN[1] / 2,
                  OLED_XY[1] - 1.5 + OLED_WIN[1] / 2, zt - 1, z1 + 1))
    # left wall: USB-B opening and vents
    uy = MEGA_ORIGIN[1] + 37.46
    uz = CON_BASE_T + MEGA_STANDOFF + MEGA[2] + 5.45
    s = s.cut(box(x0 - 1, x0 + w + 1, uy - USB_CUT[0] / 2, uy + USB_CUT[0] / 2, uz - USB_CUT[1] / 2, uz + USB_CUT[1] / 2))
    for k in range(5):
        yv = -270.0 + k * 7.0
        s = s.cut(box(x0 - 1, x0 + w + 1, yv, yv + 3.0, 50.0, 80.0))
    # right wall: DC jack, rocker
    s = s.cut(xcyl(DCJACK_YZ[0], DCJACK_YZ[1], x1 - w - 1, x1 + 1, DCJACK_HOLE))
    s = s.cut(box(x1 - w - 1, x1 + 1, ROCKER_YZ[0] - ROCKER_CUT[1] / 2, ROCKER_YZ[0] + ROCKER_CUT[1] / 2,
                  ROCKER_YZ[1] - ROCKER_CUT[0] / 2, ROCKER_YZ[1] + ROCKER_CUT[0] / 2))
    # back wall: cable hole
    cx, cz, cd = joints.CABLE_HOLE
    s = s.cut(ycyl(cx, cz, y1 - w - 1, y1 + 1, cd))
    jl = joints.console() + joints.skirt("console")
    for j in jl:
        for dia, s0, s1 in j["cuts"].get("console_shell", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
