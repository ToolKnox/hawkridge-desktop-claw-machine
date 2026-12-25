"""Claw body (printed x1), in the claw design frame: hat (string knot, coiled-cord anchor, servo cable hole), neck,
servo housing with the MG90S held by its two tabs (servo-kit screws), and the boss + insert that carry the idle
gear's M3 axle. The finger gears run in front of the housing (y 3..13); see claw_finger.py.
Hat centre = (CLAW_OX, CLAW_OY), tuned to the claw's centre of mass so it hangs level (checked).
Print: back face (y = -30) on the bed; the tab seat, the boss and the hat's round edge face up; no supports.
"""
from params import *
from geom import box, zcyl, ycyl, cyl
import joints

CLAW_OX, CLAW_OY = -2.25, -9.32         # hat centre in the design frame (tuned to the centre of mass, see check)
HOUSE = (-25.0, 20.0, -30.0, -9.2, -56.0, -12.0)
NECK = (-10.0, 10.0, -30.0, -9.2, -12.0, -HAT_T)


def make():
    r = HAT_D / 2
    s = zcyl(CLAW_OX, CLAW_OY, -HAT_T, 0.0, HAT_D).union(
        box(CLAW_OX - r, CLAW_OX + r, HOUSE[2], CLAW_OY, -HAT_T, 0.0))                     # D-shaped hat
    s = s.union(box(*NECK)).union(box(*HOUSE))
    s = s.union(ycyl(GEAR_CX, GEAR_CZ, HOUSE[3], CLAW_GY - GEAR_W / 2 - MOVE_CLR, 8.0))      # idle gear boss
    s = s.cut(zcyl(CLAW_OX, CLAW_OY, -HAT_T - 1, 1, 3.0))                                # string hole
    s = s.cut(zcyl(CLAW_OX - 12.0, CLAW_OY, -HAT_T - 1, 1, 4.0))                         # coiled cord anchor
    s = s.cut(zcyl(CLAW_OX + 12.0, -24.0, -HAT_T - 1, 1, 6.0))                           # servo cable
    sx = -GEAR_CX
    s = s.cut(box(sx - SV_W / 2 - SLIDE, sx + SV_W / 2 + SLIDE, -27.9, HOUSE[3] + 1,
                  GEAR_CZ - (SV_L - SV_SHAFT_OFF) - SLIDE, GEAR_CZ + SV_SHAFT_OFF + SLIDE))  # servo pocket
    s = s.cut(box(sx - 3.5, sx + 3.5, -27.0, -12.0, HOUSE[4] - 1, GEAR_CZ - (SV_L - SV_SHAFT_OFF)))  # cable slot
    for j in joints.claw(0.0):
        for dia, s0, s1 in j["cuts"].get("claw_body", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
