"""Bought-part stand-ins from datasheet dimensions (docs/sources.md) and typical masses (g).

Every function returns a cq.Workplane in the assembly frame. Simple shapes: envelopes plus the holes the
assembly check needs (screw holes, bores).
"""
import cadquery as cq
from params import *
from geom import box, zcyl, ycyl, xcyl, cyl, hex_along

MASS_G = dict(nema=140.0, servo=13.4, horn=0.8, lm8uu=17.0, pulley=8.0, idler=6.0)


# ---------- generic oriented helpers (axis-aligned unit vectors) ----------
def _pt(o, U, V, W, u, v, w):
    return tuple(o[i] + u * U[i] + v * V[i] + w * W[i] for i in range(3))


def obox(o, U, V, W, u0, u1, v0, v1, w0, w1):
    a = _pt(o, U, V, W, u0, v0, w0)
    b = _pt(o, U, V, W, u1, v1, w1)
    return box(a[0], b[0], a[1], b[1], a[2], b[2])


def ocyl(o, U, V, W, u, v, w0, w1, d):
    """Cylinder along W at (u, v) from w0 to w1."""
    p = _pt(o, U, V, W, u, v, w0)
    return cyl(p, W, w1 - w0, d)


# ---------- frame ----------
def profile(axis, c1, c2, a0, a1):
    """2020 profile along `axis` ('x'|'y'|'z'); c1, c2 = centre coordinates of the other two axes (in xyz order);
    a0..a1 = extent along the axis. Four slots: opening SLOT_W x SLOT_LIP, cavity SLOT_CAV_W to SLOT_DEPTH."""
    h = F / 2
    if axis == "z":
        s = box(c1 - h, c1 + h, c2 - h, c2 + h, a0, a1)
        cuts = []
        for sx in (-1, 1):
            cuts.append(box(c1 + sx * h, c1 + sx * (h - SLOT_LIP), c2 - SLOT_W / 2, c2 + SLOT_W / 2, a0, a1))
            cuts.append(box(c1 + sx * (h - SLOT_LIP), c1 + sx * (h - SLOT_DEPTH), c2 - SLOT_CAV_W / 2,
                            c2 + SLOT_CAV_W / 2, a0, a1))
            cuts.append(box(c1 - SLOT_W / 2, c1 + SLOT_W / 2, c2 + sx * h, c2 + sx * (h - SLOT_LIP), a0, a1))
            cuts.append(box(c1 - SLOT_CAV_W / 2, c1 + SLOT_CAV_W / 2, c2 + sx * (h - SLOT_LIP),
                            c2 + sx * (h - SLOT_DEPTH), a0, a1))
    elif axis == "x":
        s = box(a0, a1, c1 - h, c1 + h, c2 - h, c2 + h)
        cuts = []
        for sx in (-1, 1):
            cuts.append(box(a0, a1, c1 + sx * h, c1 + sx * (h - SLOT_LIP), c2 - SLOT_W / 2, c2 + SLOT_W / 2))
            cuts.append(box(a0, a1, c1 + sx * (h - SLOT_LIP), c1 + sx * (h - SLOT_DEPTH), c2 - SLOT_CAV_W / 2,
                            c2 + SLOT_CAV_W / 2))
            cuts.append(box(a0, a1, c1 - SLOT_W / 2, c1 + SLOT_W / 2, c2 + sx * h, c2 + sx * (h - SLOT_LIP)))
            cuts.append(box(a0, a1, c1 - SLOT_CAV_W / 2, c1 + SLOT_CAV_W / 2, c2 + sx * (h - SLOT_LIP),
                            c2 + sx * (h - SLOT_DEPTH)))
    else:
        s = box(c1 - h, c1 + h, a0, a1, c2 - h, c2 + h)
        cuts = []
        for sx in (-1, 1):
            cuts.append(box(c1 + sx * h, c1 + sx * (h - SLOT_LIP), a0, a1, c2 - SLOT_W / 2, c2 + SLOT_W / 2))
            cuts.append(box(c1 + sx * (h - SLOT_LIP), c1 + sx * (h - SLOT_DEPTH), a0, a1, c2 - SLOT_CAV_W / 2,
                            c2 + SLOT_CAV_W / 2))
            cuts.append(box(c1 - SLOT_W / 2, c1 + SLOT_W / 2, a0, a1, c2 + sx * h, c2 + sx * (h - SLOT_LIP)))
            cuts.append(box(c1 - SLOT_CAV_W / 2, c1 + SLOT_CAV_W / 2, a0, a1, c2 + sx * (h - SLOT_LIP),
                            c2 + sx * (h - SLOT_DEPTH)))
    for c in cuts:
        s = s.cut(c)
    return s


def tnut(p_face, n_in, along):
    """M5 T-nut in the slot under the face point p_face (slot centre), n_in = inward normal, along = slot axis."""
    W = n_in
    U = along
    V = tuple(U[(i + 1) % 3] * W[(i + 2) % 3] - U[(i + 2) % 3] * W[(i + 1) % 3] for i in range(3))
    tongue = obox(p_face, U, V, W, -TNUT_L / 2, TNUT_L / 2, -TNUT_TONGUE_W / 2, TNUT_TONGUE_W / 2,
                  SLOT_LIP - (TNUT_T - TNUT_BODY), SLOT_LIP)
    body = obox(p_face, U, V, W, -TNUT_L / 2, TNUT_L / 2, -TNUT_W / 2, TNUT_W / 2, SLOT_LIP, SLOT_LIP + TNUT_BODY)
    s = tongue.union(body)
    return s.cut(ocyl(p_face, U, V, W, 0, 0, 0, SLOT_LIP + TNUT_BODY + 1, TNUT_HOLE))


def bracket(o, U, V):
    """Cast corner bracket: inner corner o, leg A along U (lies on the face whose normal is -V... i.e. on the
    surface V=0), leg B along V (on the surface U=0); material on the +U/+V side between the legs."""
    W = tuple(U[(i + 1) % 3] * V[(i + 2) % 3] - U[(i + 2) % 3] * V[(i + 1) % 3] for i in range(3))
    a = obox(o, U, V, W, 0, BRK_LEG, 0, BRK_T, -BRK_W / 2, BRK_W / 2)
    b = obox(o, U, V, W, 0, BRK_T, 0, BRK_LEG, -BRK_W / 2, BRK_W / 2)
    s = a.union(b)
    for k in (-1, 1):   # side gussets (triangles approximated by two steps)
        w0, w1 = (BRK_W / 2 - 2.5, BRK_W / 2) if k > 0 else (-BRK_W / 2, -BRK_W / 2 + 2.5)
        s = s.union(obox(o, U, V, W, BRK_T, 14, BRK_T, 8, w0, w1)).union(obox(o, U, V, W, BRK_T, 8, 8, 14, w0, w1))
    # holes: leg A along V at u = BRK_HOLE_POS, leg B along U at v = BRK_HOLE_POS
    s = s.cut(cyl(_pt(o, U, V, W, BRK_HOLE_POS, -1, 0), V, BRK_T + 2, BRK_HOLE))
    s = s.cut(cyl(_pt(o, U, V, W, -1, BRK_HOLE_POS, 0), U, BRK_T + 2, BRK_HOLE))
    return s


# ---------- fasteners ----------
def screw(p_seat, d, L, dia, head_d, head_h):
    """Socket head screw: head behind p_seat (opposite d), shank from p_seat along d."""
    back = tuple(-v for v in d)
    return cyl(p_seat, back, head_h, head_d).union(cyl(p_seat, d, L, dia))


def insert(p_face, d):
    """M3 heat-set insert from the face point into the part along d (melt-in fit, declared)."""
    return cyl(p_face, d, M3_INSERT_L, M3_INSERT_OD).cut(cyl(p_face, d, M3_INSERT_L, 2.5))


def nut(p, d, af, h, hole):
    return hex_along(p, d, h, af).cut(cyl(p, d, h, hole))


# ---------- motion ----------
def rod(axis_pt, d_axis, L):
    return cyl(axis_pt, d_axis, L, ROD_D)


def lm8uu(c, d_axis):
    p = tuple(c[i] - d_axis[i] * LM_L / 2 for i in range(3))
    return cyl(p, d_axis, LM_L, LM_D).cut(cyl(p, d_axis, LM_L, ROD_D))


def nema(face_c, S, rot_axes):
    """Pancake NEMA17: face centre face_c, shaft direction S, rot_axes = the two axes across the face."""
    A, B = rot_axes
    back = tuple(-v for v in S)
    body = obox(face_c, A, B, back, -NEMA / 2, NEMA / 2, -NEMA / 2, NEMA / 2, 0, NEMA_L)
    for i in (-1, 1):
        for j in (-1, 1):
            body = body.cut(ocyl(face_c, A, B, back, i * NEMA_HOLE / 2, j * NEMA_HOLE / 2, 0, 4.0, 2.5))
    boss = cyl(face_c, S, NEMA_BOSS_H, NEMA_BOSS_D)
    return body.union(boss), cyl(face_c, S, NEMA_SHAFT_L, NEMA_SHAFT_D)


def motor_holes(face_c, rot_axes):
    A, B = rot_axes
    return [tuple(face_c[k] + i * NEMA_HOLE / 2 * A[k] + j * NEMA_HOLE / 2 * B[k] for k in range(3))
            for i in (-1, 1) for j in (-1, 1)]


def pulley(hub_end, S):
    """GT2 20T pulley, hub first from hub_end along S."""
    hub_l = PUL_L - PUL_FLW
    p = cyl(hub_end, S, hub_l, PUL_HUB_D)
    q = tuple(hub_end[i] + S[i] * hub_l for i in range(3))
    p = p.union(cyl(q, S, 1.0, PUL_FL))
    q1 = tuple(q[i] + S[i] * 1.0 for i in range(3))
    p = p.union(cyl(q1, S, PUL_FLW - 2.0, PUL_OD))
    q2 = tuple(q[i] + S[i] * (PUL_FLW - 1.0) for i in range(3))
    p = p.union(cyl(q2, S, 1.0, PUL_FL))
    return p.cut(cyl(hub_end, S, PUL_L, NEMA_SHAFT_D))


def idler(end, S):
    p = cyl(end, S, 1.0, IDL_FL)
    q1 = tuple(end[i] + S[i] * 1.0 for i in range(3))
    p = p.union(cyl(q1, S, IDL_W - 2.0, PUL_OD))
    q2 = tuple(end[i] + S[i] * (IDL_W - 1.0) for i in range(3))
    p = p.union(cyl(q2, S, 1.0, IDL_FL))
    return p.cut(cyl(end, S, IDL_W, IDL_BORE))


# ---------- switches, electronics ----------
SW_L, SW_H, SW_T = 19.8, 10.2, 6.4          # Omron SS-5GL body (S6)
SW_HOLES_U, SW_HOLE_V, SW_HOLE_D = (5.1, 14.6), 2.8, 2.35
SW_LEVER_FP, SW_LEVER_OP = 3.0, 1.5         # lever plane above the body top in free / operating position (assumed)


def microswitch(o, U, V, W):
    """Body corner o; U along the length, V towards the lever side, W through the mounting holes."""
    s = obox(o, U, V, W, 0, SW_L, 0, SW_H, 0, SW_T)
    for u in SW_HOLES_U:
        s = s.cut(ocyl(o, U, V, W, u, SW_HOLE_V, 0, SW_T, SW_HOLE_D))
    return s


def microswitch_lever(o, U, V, W, pos=SW_LEVER_FP):
    return obox(o, U, V, W, 1.5, SW_L - 1.5, SW_H + pos - 0.5, SW_H + pos, 1.2, SW_T - 1.2)


def servo_mg90s(top_c, S, U, W):
    """MG90S: top_c = centre of the spline top, S = shaft direction (out of the body), U = body length axis
    (shaft sits SV_SHAFT_OFF from the -U end), W = width axis. Returns body (with tabs) and the spline."""
    back = tuple(-v for v in S)
    o = tuple(top_c[i] + back[i] * SV_TOWER_H for i in range(3))     # point on the body top under the shaft
    body = obox(o, U, W, back, -SV_SHAFT_OFF, SV_L - SV_SHAFT_OFF, -SV_W / 2, SV_W / 2, 0, SV_H)
    cu = SV_L / 2 - SV_SHAFT_OFF
    tab_w0 = SV_H - SV_TAB_TOP
    tabs = obox(o, U, W, back, cu - SV_TAB_L / 2, cu + SV_TAB_L / 2, -SV_W / 2, SV_W / 2, tab_w0, tab_w0 + SV_TAB_T)
    for k in (-1, 1):
        tabs = tabs.cut(ocyl(o, U, W, back, cu + k * SV_HOLE_SP / 2, 0, tab_w0, tab_w0 + SV_TAB_T, SV_HOLE_D))
    tower = cyl(o, S, SV_TOWER_H - 0.01, 11.6).intersect(obox(o, U, W, S, -5.8, 5.8, -SV_W / 2, SV_W / 2, 0, 5))
    spline = cyl(o, S, SV_TOWER_H, 4.8)
    return body.union(tabs).union(tower), spline


def servo_tab_holes(top_c, S, U):
    back = tuple(-v for v in S)
    o = tuple(top_c[i] + back[i] * SV_TOWER_H for i in range(3))
    cu = SV_L / 2 - SV_SHAFT_OFF
    w = SV_H - SV_TAB_TOP          # tab face towards the shaft side at depth w below the body top
    return [tuple(o[i] + (cu + k * SV_HOLE_SP / 2) * U[i] + back[i] * w for i in range(3)) for k in (-1, 1)]


HORN_HUB_D, HORN_HUB_H, HORN_ARM_W, HORN_ARM_T, HORN_ARM_L = 7.0, 4.0, 5.0, 1.6, 17.0
HORN_HOLES_R = (10.0, 14.0)        # single-arm horn holes (assumed)
HORN_HOLE_D = 1.6


def horn(hub_c, S, arm_dir):
    """Single-arm horn: hub_c = hub end on the servo side, S = shaft direction; the arm lies against the
    far face of the hub, pointing along arm_dir."""
    hub = cyl(hub_c, S, HORN_HUB_H, HORN_HUB_D)
    W = tuple(S[(i + 1) % 3] * arm_dir[(i + 2) % 3] - S[(i + 2) % 3] * arm_dir[(i + 1) % 3] for i in range(3))
    arm = obox(hub_c, arm_dir, W, S, 0, HORN_ARM_L, -HORN_ARM_W / 2, HORN_ARM_W / 2, HORN_HUB_H - HORN_ARM_T,
               HORN_HUB_H)
    s = hub.union(arm)
    for r in HORN_HOLES_R:
        s = s.cut(ocyl(hub_c, arm_dir, W, S, r, 0, 0, HORN_HUB_H, HORN_HOLE_D))
    return s.cut(cyl(hub_c, S, HORN_HUB_H, 2.0))


def mega_ramps():
    ox, oy = MEGA_ORIGIN
    z0 = CON_BASE_T + MEGA_STANDOFF
    pcb = box(ox, ox + MEGA[0], oy, oy + MEGA[1], z0, z0 + MEGA[2])
    for hx, hy in MEGA_HOLES:
        pcb = pcb.cut(zcyl(ox + hx, oy + hy, z0, z0 + MEGA[2], 3.2))
    usb = box(ox - 6.35, ox + 9.7, oy + 31.75, oy + 43.18, z0 + MEGA[2], z0 + MEGA[2] + 10.9)
    dc = box(ox - 1.9, ox + 12.0, oy + 3.3, oy + 12.2, z0 + MEGA[2], z0 + MEGA[2] + 10.9)
    # RAMPS + drivers envelope: starts at the header height above the Mega, keeps clear of the screw heads
    ramps = box(ox + 8.0, ox + MEGA[0], oy + 1.0, oy + MEGA[1] - 1.0, z0 + MEGA[2] + 11.0, z0 + MEGA[2] + RAMPS_H)
    return pcb.union(usb).union(dc), ramps


def joystick():
    x, y = JOY_XY
    zt = CON[5] - CON_TOP_T
    plate = box(x - JOY_PLATE[0] / 2, x + JOY_PLATE[0] / 2, y - JOY_PLATE[1] / 2, y + JOY_PLATE[1] / 2,
                zt - JOY_PLATE[2], zt)
    plate = plate.cut(zcyl(x, y, zt - 2, zt, 21.3))
    for i in (-1, 1):
        for j in (-1, 1):
            plate = plate.cut(zcyl(x + i * JOY_SLOTS[0], y + j * JOY_SLOTS[1], zt - 2, zt, 5.2))
    base = box(x - 32.5, x + 32.5, y - 32.5, y + 32.5, zt - JOY_PLATE[2] - 34.0, zt - JOY_PLATE[2])
    shaft = zcyl(x, y, zt - JOY_PLATE[2], zt - JOY_PLATE[2] + 66.66 - 17.5, 9.0)
    ball = cq.Workplane("XY").sphere(17.5).translate((x, y, zt - JOY_PLATE[2] + 66.66 - 17.5))
    return plate.union(base), shaft.union(ball)


def button():
    x, y = BTN_XY
    zt = CON[5]
    bezel = zcyl(x, y, zt, zt + 3.0, 33.0)
    plunger = zcyl(x, y, zt + 3.0, zt + 9.0, 24.0)
    body = zcyl(x, y, zt - 26.0, zt, 29.6)
    sw = box(x - 10, x + 10, y - 5, y + 5, zt - 42.0, zt - 26.0)
    return bezel.union(plunger).union(body).union(sw)


def oled():
    x, y = OLED_XY
    zt = CON[5] - CON_TOP_T
    glass = box(x - 13.0, x + 13.0, y - 9.0, y + 6.0, zt - 1.4, zt)
    pcb = box(x - OLED_PCB[0] / 2, x + OLED_PCB[0] / 2, y - OLED_PCB[1] / 2, y + OLED_PCB[1] / 2,
              zt - 1.4 - OLED_PCB[2], zt - 1.4)
    for i in (-1, 1):
        for j in (-1, 1):
            pcb = pcb.cut(zcyl(x + i * OLED_HOLES[0], y + j * OLED_HOLES[1], zt - 3.0 - 1.4, zt, 2.0))
    hdr = box(x - 5.2, x + 5.2, y + 11.0, y + 13.5, zt - 1.4 - OLED_PCB[2] - 8.5, zt - 1.4 - OLED_PCB[2])
    return glass.union(pcb).union(hdr)


def buck():
    return box(130.0, 152.0, -272.0, -255.0, CON_BASE_T, CON_BASE_T + 4.0)


def dc_jack():
    y, z = DCJACK_YZ
    xo = CON[1]
    flange = xcyl(y, z, xo, xo + 2.0, 13.0)
    barrel = xcyl(y, z, xo - CON_WALL - 14.0, xo, 11.0)
    nutp = hex_along((xo - CON_WALL - 2.0, y, z), (1, 0, 0), 2.0, 14.0).cut(xcyl(y, z, xo - 10, xo, 11.5))
    return flange.union(barrel).union(nutp)


def rocker():
    y, z = ROCKER_YZ
    xo = CON[1]
    bezel = box(xo, xo + 3.0, y - 7.5, y + 7.5, z - 10.5 / 2 - 1.0, z + 10.5 / 2 + 1.0)
    body = box(xo - 16.0, xo, y - (ROCKER_CUT[1] - 0.4) / 2, y + (ROCKER_CUT[1] - 0.4) / 2,
               z - (ROCKER_CUT[0] - 0.4) / 2, z + (ROCKER_CUT[0] - 0.4) / 2)
    return bezel.union(body)


def beam_half(face_x, side):
    """IR break-beam half (20 x 10 x 8, S7) against the outer face of a tongue wall; side = -1 left wall."""
    return box(face_x, face_x + side * 8.0, BEAM_Y - 10.0, BEAM_Y + 10.0, BEAM_Z - 5.0, BEAM_Z + 5.0)


def led_strip(y_face, sign):
    """WS2812B strip on the inner face of a top rail (sign: +1 strip extends to +y)."""
    return box(-LED_X, LED_X, y_face, y_face + sign * LED_T, TOP_Z0 + 5.0, TOP_Z0 + 5.0 + LED_W)
