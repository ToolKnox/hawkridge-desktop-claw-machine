"""Console base plate (printed x1): closes the console from below, four counterbored M3 into the shell's corner
columns, four standoffs with M3 inserts for the Arduino Mega (the RAMPS shield plugs on top). The buck converter
sits on it on foam tape.
Print: flat (table side on the bed); no supports.
"""
from params import *
from geom import box, zcyl, cyl
import joints


def make():
    x0, x1, y0, y1 = CON[0] + CON_WALL + SLIDE, CON[1] - CON_WALL - SLIDE, CON[2] + CON_WALL + SLIDE, CON[3] - CON_WALL - SLIDE
    s = box(x0, x1, y0, y1, 0.0, CON_BASE_T)
    for hx, hy in MEGA_HOLES:
        s = s.union(zcyl(MEGA_ORIGIN[0] + hx, MEGA_ORIGIN[1] + hy, CON_BASE_T, CON_BASE_T + MEGA_STANDOFF, 7.0))
    for j in joints.console():
        for dia, s0, s1 in j["cuts"].get("console_base", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
