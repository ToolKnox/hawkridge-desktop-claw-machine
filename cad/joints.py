"""Every screw of the machine, in one place, so the parts cut their holes from the same numbers the check uses.

A joint: name, p (head seat point), d (axis into the stack), size, L (shank length), cuts (part type ->
[(diameter, s0, s1)] cut along d from p + s0 d to p + s1 d), holes (role -> diameter expected on that part:
'self' = the part type the joint belongs to), anchor ('tnut', face_pt, n_in, along) | ('insert', face_pt, d) |
('nut', start_pt, d) | ('thread', role).
Canonical frames: corner_motor = left-rear corner, corner_idler = left-front, ycar = carriage at y_c = 0,
xcar / zarm = carriage at (x_c, y_c) = (0, 0), claw = claw design frame, the rest absolute.
"""
import math
from params import *
from bought import SW_HOLES_U, SW_HOLE_V, SW_L, SW_H, SW_T, servo_tab_holes, HORN_HOLES_R


def J(name, p, d, size, L, cuts, holes, anchor):
    return dict(name=name, p=tuple(p), d=tuple(d), size=size, L=L, cuts=cuts, holes=holes, anchor=anchor)


# ---------------- corners ----------------
def _corner_rail_screws(part, sy):
    out = []
    for x, y, along, lab in ((-160.0, 100.0, (0, 1, 0), "side a"), (-160.0, 130.0, (0, 1, 0), "side b"),
                             (-135.0, 160.0, (1, 0, 0), "end a"), (-115.0, 160.0, (1, 0, 0), "end b")):
        y = sy * y
        out.append(J(f"{part} rail {lab} M5x10", (x, y, PLATE_Z1), (0, 0, -1), "M5", 10.0,
                     {part: [(M5_CLEAR, -1, 6)]}, {"self": M5_CLEAR, "tnut": TNUT_HOLE},
                     ("tnut", (x, y, TOP_Z1), (0, 0, -1), along)))
    y = sy * 141.0
    out.append(J(f"{part} holder M5x12", (-142.0, y, 390.0), (-1, 0, 0), "M5", 12.0,
                 {part: [(M5_CLEAR, -1, 9), (M5_CBORE, -15, 0)]}, {"self": M5_CLEAR, "tnut": TNUT_HOLE},
                 ("tnut", (-HIN, y, 390.0), (-1, 0, 0), (0, 1, 0))))
    return out


def corner_motor():
    out = _corner_rail_screws("corner_motor", 1)
    for i in (-1, 1):
        for j in (-1, 1):
            x, y = -PULLEY_X + i * NEMA_HOLE / 2, PULLEY_Y + j * NEMA_HOLE / 2
            out.append(J(f"corner_motor motor M3x6 {i}{j}", (x, y, PLATE_Z0 + 1.5), (0, 0, 1), "M3", 6.0,
                         {"corner_motor": [(M3_CLEAR, -1, 4.5), (6.2, -4, 0)]}, {"self": M3_CLEAR, "ymotor": 2.5},
                         ("thread", "ymotor")))
    return out


def corner_idler():
    out = _corner_rail_screws("corner_idler", -1)
    out.append(J("corner_idler axle M3x25", (-PULLEY_X, -PULLEY_Y, PLATE_Z1), (0, 0, -1), "M3", 25.0,
                 {"corner_idler": [(M3_CLEAR, -1, 21)]}, {"self": M3_CLEAR, "yidler": IDL_BORE},
                 ("nut", (-PULLEY_X, -PULLEY_Y, Y_BELT_ZC - IDL_W / 2), (0, 0, -1))))
    for u in SW_HOLES_U:
        p = (-HIN + u, -HOLD_Y0 + SW_HOLE_V, 366.0 + SW_T)
        zp = p[2]
        out.append(J(f"corner_idler Y-switch M2x12 u{u}", p, (0, 0, -1), "M2", 12.0,
                     {"corner_idler": [(M2_PILOT, SW_T, SW_T + 7.2),
                                       (YSW_DRIVER_HOLE, zp - PLATE_Z1 - 1.0, zp - PLATE_Z0 + 1.0)]},   # driver hole
                     {"self": M2_PILOT, "switch_y": 2.35}, ("thread", "self")))
    return out


YSW_DRIVER_HOLE = 6.0      # through the corner plate above each Y switch screw: a straight screwdriver reaches it


# ---------------- carriages ----------------
X_PUL_FACE_Y = XB_DY - PUL_FLW / 2 - (PUL_L - PUL_FLW) - 0.5 - WM_PLATE_T   # X motor face (relative y)
YCLAMP_SEAT = 369.0


def ycar(side):
    part = "ycar_L" if side < 0 else "ycar_R"
    sx = side
    out = []
    for y in (-8.0, 8.0):
        x = sx * 128.0
        out.append(J(f"{part} belt clamp M3x10 y{y}", (x, y, 369.0), (0, 0, -1), "M3", 10.0,
                     {"y_clamp": [(M3_CLEAR, -1, 28.0), (6.2, -28.0, 0.0)],
                      part: [(M3_INSERT_HOLE, YCLAMP_SEAT - YCAR_HOUSE[5], YCLAMP_SEAT - YCAR_HOUSE[5] + 7.0)]},
                     {"y_clamp": M3_CLEAR, "self": M3_INSERT_HOLE}, ("insert", (x, y, YCAR_HOUSE[5]), (0, 0, -1))))
    if side < 0:
        for x in (-138.0, -128.0):
            out.append(J(f"x_mount M3x8 x{x}", (x, -12.0, YCAR_LOWER[4] - 4.0), (0, 0, 1), "M3", 8.0,
                         {"x_mount": [(M3_CLEAR, -1, 5.0)], part: [(M3_INSERT_HOLE, 4.0, 11.0)]},
                         {"x_mount": M3_CLEAR, "self": M3_INSERT_HOLE},
                         ("insert", (x, -12.0, YCAR_LOWER[4]), (0, 0, 1))))
        yp = X_PUL_FACE_Y + WM_PLATE_T
        for i in (-1, 1):
            for j in (-1, 1):
                x, z = -XP_X + i * NEMA_HOLE / 2, XB_Z + j * NEMA_HOLE / 2
                out.append(J(f"x_mount xmotor M3x6 {i}{j}", (x, yp, z), (0, -1, 0), "M3", 6.0,
                             {"x_mount": [(M3_CLEAR, -1, 4.5)]}, {"x_mount": M3_CLEAR, "xmotor": 2.5},
                             ("thread", "xmotor")))
        for u in SW_HOLES_U:
            p = (-124.0 + SW_HOLE_V, -SW_L / 2 + u, 327.0 + SW_T)
            out.append(J(f"ycar_L X-switch M2x12 u{u}", p, (0, 0, -1), "M2", 12.0,
                         {part: [(M2_PILOT, SW_T, SW_T + 7.2)]}, {"self": M2_PILOT, "switch_x": 2.35},
                         ("thread", "self")))
    else:
        y0 = XB_DY - IDL_W / 2 - 1.0 - 3.0
        out.append(J("ycar_R xidler M3x20", (XP_X, y0, XB_Z), (0, 1, 0), "M3", 20.0,
                     {part: [(M3_CLEAR, -1, 17.5)]}, {"self": M3_CLEAR, "xidler": IDL_BORE},
                     ("nut", (XP_X, XB_DY + IDL_W / 2 + 1.0 + 3.0, XB_Z), (0, 1, 0))))
    return out


WM_AXIS_Z = XCAR[5] + NEMA / 2
WM_FACE_Y = WM_Y0 + NEMA_L


def xcar():
    out = []
    for i in (-1, 1):
        for j in (-1, 1):
            x, z = i * NEMA_HOLE / 2, WM_AXIS_Z + j * NEMA_HOLE / 2
            out.append(J(f"xcar winch M3x6 {i}{j}", (x, WM_FACE_Y + WM_PLATE_T, z), (0, -1, 0), "M3", 6.0,
                         {"xcar": [(M3_CLEAR, -1, 4.5)]}, {"self": M3_CLEAR, "wmotor": 2.5}, ("thread", "wmotor")))
    for (x, y) in CLAMP_SCREWS:
        out.append(J(f"x_clamp M3x10 ({x},{y})", (x, y, CLAMP_SEAT_Z), (0, 0, 1), "M3", 10.0,
                     {"x_clamp": [(M3_CLEAR, -1, 7.0), (6.2, -14.0, 0.0)],
                      "xcar": [(M3_INSERT_HOLE, XCAR[4] - CLAMP_SEAT_Z, XCAR[4] - CLAMP_SEAT_Z + 7.0)]},
                     {"x_clamp": M3_CLEAR, "xcar": M3_INSERT_HOLE}, ("insert", (x, y, XCAR[4]), (0, 0, 1))))
    for (x, y) in ARM_SCREWS:
        out.append(J(f"zarm M3x8 ({x},{y})", (x, y, XCAR[4] - 4.0), (0, 0, 1), "M3", 8.0,
                     {"zarm": [(M3_CLEAR, -1, 4.5)], "xcar": [(M3_INSERT_HOLE, 4.0, 11.0)]},
                     {"zarm": M3_CLEAR, "xcar": M3_INSERT_HOLE}, ("insert", (x, y, XCAR[4]), (0, 0, 1))))
    for u in SW_HOLES_U:
        p = (STRING_DX + ZSW_U0 + u, STRING_DY + ZSW_SIDE * (ZSW_TAB_DY + SW_T), ZSW_TOP - SW_HOLE_V)
        out.append(J(f"zarm Z-switch M2x10 u{u}", p, (0, -ZSW_SIDE, 0), "M2", 10.0,
                     {"zarm": [(M2_PILOT, SW_T, SW_T + 4.5)]}, {"zarm": M2_PILOT, "switch_z": 2.35}, ("thread", "zarm")))
    return out


ARM_SCREWS = ((0.0, STRING_DY), (18.0, 10.0))
CLAMP_SCREWS = ((-8.0, -5.0), (2.0, -5.0))
CLAMP_SEAT_Z = XCAR[4] - 6.0
# Z home switch on the back (+y) side of the arm tube, mounting holes along y: tab between tube and switch, screw
# heads on the switch's outer face (open space behind them), threads self-tapping into the tab. x range keeps the
# tab clear of the straight tool paths of the x_clamp and zarm M3 screws above it (check 7).
ZSW_SIDE = 1                             # +1: switch behind the tube (+y)
ZSW_U0 = -16.0                           # switch body x from string + ZSW_U0 (lever over the hat's round side)
ZSW_TAB_DY = 10.0                        # tab face (switch back) at string y + ZSW_SIDE * ZSW_TAB_DY
ZSW_TOP = XCAR[4] - ARM_L + SW_H         # switch body top (terminal side), body bottom = tube bottom


# ---------------- claw (design frame; alpha = opening in degrees) ----------------
def rot_xz(cx, cz, x, z, ang_deg):
    """Rotate (x, z) about (cx, cz) by ang (positive: from +x towards +z)."""
    a = math.radians(ang_deg)
    dx, dz = x - cx, z - cz
    return cx + dx * math.cos(a) - dz * math.sin(a), cz + dx * math.sin(a) + dz * math.cos(a)


SERVO_TOP = (-GEAR_CX, CLAW_GY - GEAR_W / 2 - 4.0, GEAR_CZ)     # spline top (horn hub 4 mm)


def claw(alpha):
    out = []
    for p in servo_tab_holes(SERVO_TOP, (0, 1, 0), (0, 0, -1)):
        out.append(J(f"claw servo tab M2x8 z{p[2]:.1f}", p, (0, -1, 0), "M2", 8.0,
                     {"claw_body": [(M2_PILOT, SV_TAB_T, SV_TAB_T + 6.5)]}, {"claw_body": M2_PILOT, "servo": SV_HOLE_D},
                     ("thread", "claw_body")))
    gy1 = CLAW_GY + GEAR_W / 2
    out.append(J("claw gearB axle M3x16", (GEAR_CX, gy1 + 0.3, GEAR_CZ), (0, -1, 0), "M3", 16.0,
                 {"finger_B": [(M3_CLEAR, -1, 11.0)],
                  "claw_body": [(M3_INSERT_HOLE, GEAR_W + 0.6, GEAR_W + 0.6 + 7.0)]},
                 {"finger_B": M3_CLEAR, "claw_body": M3_INSERT_HOLE},
                 ("insert", (GEAR_CX, CLAW_GY - GEAR_W / 2 - 0.3, GEAR_CZ), (0, -1, 0))))
    gy0 = CLAW_GY - GEAR_W / 2
    for r in HORN_HOLES_R:
        x, z = rot_xz(-GEAR_CX, GEAR_CZ, -GEAR_CX, GEAR_CZ - r, -alpha)
        out.append(J(f"claw horn M2x6 r{r}", (x, gy0 - 1.6, z), (0, 1, 0), "M2", 6.0,
                     {"finger_A": [(M2_PILOT, 1.6, 7.5)]}, {"finger_A": M2_PILOT, "horn": 1.6}, ("thread", "finger_A")))
    out.append(J("claw horn centre M2x10", (-GEAR_CX, CLAW_GY + GEAR_W / 2 - 6.0, GEAR_CZ), (0, -1, 0), "M2", 10.0,
                 {"finger_A": [(M2_CLEAR, -1, 5.0), (4.5, -7, 0)]}, {"finger_A": M2_CLEAR, "horn": 2.0},
                 ("thread", "servo")))
    return out


# ---------------- chute, skirts, clips ----------------
def chute():
    out = []
    for x in (-110.0, -78.0):
        out.append(J(f"chute rail M5x8 x{x}", (x, -160.0, BOT_Z1 + CH_FLOOR_T), (0, 0, -1), "M5", 8.0,
                     {"chute": [(M5_CLEAR, -1, 4)]}, {"chute": M5_CLEAR, "tnut": TNUT_HOLE},
                     ("tnut", (x, -160.0, BOT_Z1), (0, 0, -1), (1, 0, 0))))
    return out


SKIRT_POST_Z = (50.0, 80.0)
SKIRT_RAIL_X = (-110.0, -40.0)      # canonical (front-left half)
DOOR_RAIL_X = (-142.0, -40.0)       # door skirt: left screw outside the chute tongue / beam pillar (x -136), key access


def skirt(kind):
    """kind 'plain'/'door': canonical front-left half x[-170, 0]; 'console': front-right half x[0, 170]."""
    sx = -1 if kind != "console" else 1
    part = {"plain": "skirt_plain", "door": "skirt_door", "console": "skirt_console"}[kind]
    rail_x = DOOR_RAIL_X if kind == "door" else SKIRT_RAIL_X
    out = []
    pts = [(sx * 160.0, z, (0, 0, 1)) for z in SKIRT_POST_Z] + [(-sx * x, 10.0, (1, 0, 0)) if sx > 0 else
                                                                 (x, 10.0, (1, 0, 0)) for x in rail_x]
    for x, z, along in pts:
        cuts = {part: [(M5_CLEAR, -1, 4)]}
        if kind == "console":
            cuts["console_shell"] = [(10.0, -4.0, 0.5)]
        out.append(J(f"{part} M5x8 x{x} z{z}", (x, -HOUT - SKIRT_T, z), (0, 1, 0), "M5", 8.0, cuts,
                     {"self": M5_CLEAR, "tnut": TNUT_HOLE}, ("tnut", (x, -HOUT, z), (0, 1, 0), along)))
    if kind == "console":
        for x in CON_BOLTS_X:
            out.append(J(f"console bolt M3x10 x{x}", (x, -HOUT, CON_BOLT_Z), (0, -1, 0), "M3", 10.0,
                         {part: [(M3_CLEAR, -1, 3.5)], "console_shell": [(M3_CLEAR, 2.0, 6.5)]},
                         {"self": M3_CLEAR, "console_shell": M3_CLEAR},
                         ("nut", (x, CON[3] - CON_WALL, CON_BOLT_Z), (0, -1, 0))))
    return out


CON_BOLTS_X = (30.0, 140.0)
CON_BOLT_Z = 60.0
CABLE_HOLE = (90.0, 60.0, 20.0)       # x, z, diameter (skirt + console back wall)


def clip(z):
    """Canonical clip at the front-left post (sheet on the front face)."""
    return [J(f"clip M5x10 z{z}", (-160.0, -HOUT - 2 * CLIP_T, z), (0, 1, 0), "M5", 10.0,
              {"clip": [(M5_CLEAR, -1, 7)]}, {"self": M5_CLEAR, "tnut": TNUT_HOLE},
              ("tnut", (-160.0, -HOUT, z), (0, 1, 0), (0, 0, 1)))]


# ---------------- console ----------------
CON_BOSSES = ((16.9, -276.1), (163.1, -276.1), (16.9, -185.0), (163.1, -185.0))


def console():
    out = []
    for x, y in CON_BOSSES:
        out.append(J(f"console base M3x6 ({x},{y})", (x, y, 3.2), (0, 0, 1), "M3", 6.0,
                     {"console_base": [(M3_CLEAR, -1, 2.5), (6.2, -4, 0)],
                      "console_shell": [(M3_INSERT_HOLE, 2.0, 9.0)]},
                     {"console_base": M3_CLEAR, "console_shell": M3_INSERT_HOLE},
                     ("insert", (x, y, CON_BASE_T + 0.2), (0, 0, 1))))
    z_pcb_top = CON_BASE_T + MEGA_STANDOFF + MEGA[2]
    for hx, hy in MEGA_HOLES:
        x, y = MEGA_ORIGIN[0] + hx, MEGA_ORIGIN[1] + hy
        out.append(J(f"mega M3x6 ({hx},{hy})", (x, y, z_pcb_top), (0, 0, -1), "M3", 6.0,
                     {"console_base": [(M3_INSERT_HOLE, MEGA[2], MEGA[2] + 7.0)]},
                     {"console_base": M3_INSERT_HOLE, "mega": 3.2},
                     ("insert", (x, y, CON_BASE_T + MEGA_STANDOFF), (0, 0, -1))))
    zt = CON[5]
    for i in (-1, 1):
        for j in (-1, 1):
            x, y = JOY_XY[0] + i * JOY_SLOTS[0], JOY_XY[1] + j * JOY_SLOTS[1]
            out.append(J(f"joystick M3x10 {i}{j}", (x, y, zt), (0, 0, -1), "M3", 10.0,
                         {"console_shell": [(M3_CLEAR, -1, CON_TOP_T + 1)]}, {"console_shell": M3_CLEAR, "joy": 5.2},
                         ("nut", (x, y, zt - CON_TOP_T - JOY_PLATE[2]), (0, 0, -1))))
    zb = zt - CON_TOP_T - 1.4 - OLED_PCB[2]
    for i in (-1, 1):
        for j in (-1, 1):
            x, y = OLED_XY[0] + i * OLED_HOLES[0], OLED_XY[1] + j * OLED_HOLES[1]
            out.append(J(f"oled M2x6 {i}{j}", (x, y, zb), (0, 0, 1), "M2", 6.0,
                         {"console_shell": [(M2_PILOT, OLED_PCB[2], 6.5)]}, {"console_shell": M2_PILOT, "oled": 2.0},
                         ("thread", "console_shell")))
    return out
