"""Assembly: printed parts + bought stand-ins + every fastener, in the assembly frame, for one pose.

pose = dict(xc, yc, zhat, alpha): X/Y carriage centres, claw hat top height, finger opening (deg).
parts(pose) -> list of dicts: name, kind (printed|bought|frame|fastener|belt), group (static|ygroup|xgroup|claw|
               fingerA|fingerB), shape (cq.Workplane), colour (r, g, b), ptype (printed file / bought type)
screws(pose) -> every screw: name, p, d, size, L, holes {instance: diameter}, tnut_face (or None)
declared(a, b) -> reason when an overlap between instances a and b is intended, else None
"""
import math
import cadquery as cq
from params import *
import bought as B
import joints as JT
from geom import box, cyl
import corner_motor, corner_idler, y_carriage, y_belt_clamp, x_motor_mount, x_carriage, x_clamp, z_arm, spool
import claw_body, claw_finger
import chute, skirt, clip, console_shell, console_base

PLA_RED = (0.85, 0.12, 0.15)
PLA_WHITE = (0.92, 0.92, 0.90)
PLA_GREY = (0.30, 0.31, 0.34)
PLA_YELLOW = (0.98, 0.78, 0.15)
ALU = (0.70, 0.72, 0.75)
STEEL = (0.55, 0.55, 0.58)
GOLD = (0.80, 0.65, 0.25)
BLACK = (0.12, 0.12, 0.13)
ACRYL = (0.78, 0.88, 0.95)

HOME = dict(xc=XC_TRAVEL[0], yc=YC_TRAVEL[0], zhat=CLAW_HOME_TOP, alpha=0.0)
DEFAULT = dict(xc=10.0, yc=5.0, zhat=CLAW_HOME_TOP - 70.0, alpha=30.0)


# ---------------- transforms (orthogonal, axis-aligned) ----------------
def _tf_pt(p, ops):
    x, y, z = p
    for op in ops:
        if op[0] == "rz":
            a = op[1] % 360
            x, y = {0: (x, y), 90: (-y, x), 180: (-x, -y), 270: (y, -x)}[a]
        elif op[0] == "mx":
            x = -x
        elif op[0] == "my":
            y = -y
        elif op[0] == "t":
            x, y, z = x + op[1][0], y + op[1][1], z + op[1][2]
    return (x, y, z)


def _tf_vec(v, ops):
    return _tf_pt(v, [o for o in ops if o[0] != "t"])


def _tf_shape(s, ops):
    for op in ops:
        if op[0] == "rz":
            if op[1] % 360:
                s = s.rotate((0, 0, 0), (0, 0, 1), op[1])
        elif op[0] == "mx":
            s = s.mirror("YZ")
        elif op[0] == "my":
            s = s.mirror("XZ")
        elif op[0] == "t":
            s = s.translate(op[1])
    return s


def _tf_joint(j, ops):
    a = j["anchor"]
    if a[0] == "tnut":
        a = ("tnut", _tf_pt(a[1], ops), _tf_vec(a[2], ops), _tf_vec(a[3], ops))
    elif a[0] in ("insert", "nut"):
        a = (a[0], _tf_pt(a[1], ops), _tf_vec(a[2], ops))
    return dict(j, p=_tf_pt(j["p"], ops), d=_tf_vec(j["d"], ops), anchor=a)


# ---------------- static instance tables ----------------
SKIRTS = [("skirt_FL", "door", []), ("skirt_FR", "console", []), ("skirt_BL", "plain", [("my",)]),
          ("skirt_BR", "plain", [("rz", 180)]), ("skirt_LB", "plain", [("rz", 270)]),
          ("skirt_LF", "plain", [("rz", 270), ("my",)]), ("skirt_RF", "plain", [("rz", 90)]),
          ("skirt_RB", "plain", [("rz", 90), ("my",)])]
CLIP_OPS = [("FL", []), ("FR", [("mx",)]), ("BL", [("my",)]), ("BR", [("rz", 180)]), ("LB", [("rz", 270)]),
            ("LF", [("rz", 270), ("my",)]), ("RF", [("rz", 90)]), ("RB", [("rz", 90), ("my",)])]
CORNERS = [("corner_motor_BL", "corner_motor", []), ("corner_motor_FR", "corner_motor", [("rz", 180)]),
           ("corner_idler_FL", "corner_idler", []), ("corner_idler_BR", "corner_idler", [("rz", 180)])]


def _brackets():
    """16 cast corner brackets at the inside corners, with their screw joints (absolute)."""
    out = []
    for level, zf, vz in (("bot", BOT_Z1, 1), ("top", TOP_Z0, -1)):
        for sx in (-1, 1):
            for sy in (-1, 1):
                # rail along x (front/back) meeting the post at x = sx*150
                out.append((f"brk_{level}_x_{sx:+d}{sy:+d}", (sx * HIN, sy * (HIN + F / 2), zf), (-sx, 0, 0), (0, 0, vz)))
                # rail along y (sides) meeting the post at y = sy*150
                out.append((f"brk_{level}_y_{sx:+d}{sy:+d}", (sx * (HIN + F / 2), sy * HIN, zf), (0, -sy, 0), (0, 0, vz)))
    return out


def bracket_joints():
    js = []
    for name, o, U, V in _brackets():
        pa = tuple(o[i] + BRK_HOLE_POS * U[i] + BRK_T * V[i] for i in range(3))
        da = tuple(-v for v in V)
        js.append(dict(name=f"{name} rail M5x8 button", p=pa, d=da, size="M5B", L=8.0, cuts={},
                       holes={name: BRK_HOLE}, anchor=("tnut", tuple(o[i] + BRK_HOLE_POS * U[i] for i in range(3)), da, U)))
        pb = tuple(o[i] + BRK_T * U[i] + BRK_HOLE_POS * V[i] for i in range(3))
        db = tuple(-u for u in U)
        js.append(dict(name=f"{name} post M5x8 button", p=pb, d=db, size="M5B", L=8.0, cuts={},
                       holes={name: BRK_HOLE}, anchor=("tnut", tuple(o[i] + BRK_HOLE_POS * V[i] for i in range(3)), db, V)))
    return js


def zswitch_placement(xc, yc):
    """Z home switch body: (corner o, U along the length, V towards the lever, W through the mounting holes)."""
    return ((xc + STRING_DX + JT.ZSW_U0, yc + STRING_DY + JT.ZSW_SIDE * JT.ZSW_TAB_DY, JT.ZSW_TOP), (1, 0, 0),
            (0, 0, -1), (0, JT.ZSW_SIDE, 0))


def _claw_ops(pose):
    return [("t", (pose["xc"] + STRING_DX - claw_body.CLAW_OX, pose["yc"] + STRING_DY - claw_body.CLAW_OY,
                   pose["zhat"]))]


def all_joints(pose):
    """(joint, {role: instance}) for every screw in this pose."""
    out = []
    for inst, typ, ops in CORNERS:
        jl = JT.corner_motor() if typ == "corner_motor" else JT.corner_idler()
        roles = {"self": inst, "ymotor": "ymotor_" + inst[-2:], "yidler": "yidler_" + inst[-2:],
                 "switch_y": "switch_y"}
        for j in jl:
            if "switch_y" in j["holes"] and inst != "corner_idler_FL":
                continue                               # the right-rear copy carries no switch
            out.append((_tf_joint(j, ops), roles, typ, inst))
    for side, inst in ((-1, "ycar_L"), (1, "ycar_R")):
        roles = {"self": inst, "xmotor": "xmotor", "xidler": "xidler", "switch_x": "switch_x",
                 "y_clamp": "yclamp_" + inst[-1], "x_mount": "x_mount"}
        for j in JT.ycar(side):
            out.append((_tf_joint(j, [("t", (0, pose["yc"], 0))]), roles, inst, inst))
    for j in JT.xcar():
        roles = {"self": "xcar", "xcar": "xcar", "zarm": "zarm", "x_clamp": "x_clamp", "wmotor": "wmotor",
                 "switch_z": "switch_z"}
        out.append((_tf_joint(j, [("t", (pose["xc"], pose["yc"], 0))]), roles, "xcar", "xcar"))
    for j in JT.claw(pose["alpha"]):
        roles = {"claw_body": "claw_body", "finger_A": "finger_A", "finger_B": "finger_B", "servo": "servo",
                 "horn": "horn"}
        out.append((_tf_joint(j, _claw_ops(pose)), roles, "claw", "claw"))
    for j in JT.chute():
        out.append((j, {"chute": "chute"}, "chute", "chute"))
    for inst, kind, ops in SKIRTS:
        for j in JT.skirt(kind):
            out.append((_tf_joint(j, ops), {"self": inst, "console_shell": "console_shell"}, inst, inst))
    for z in CLIP_Z:
        for tag, ops in CLIP_OPS:
            inst = f"clip_{tag}_{int(z)}"
            for j in JT.clip(z):
                out.append((_tf_joint(j, ops), {"self": inst}, inst, inst))
    for j in JT.console():
        out.append((j, {"console_base": "console_base", "console_shell": "console_shell", "mega": "mega",
                        "joy": "joystick", "oled": "oled"}, "console", "console"))
    for j in bracket_joints():
        out.append((j, {}, "bracket", "bracket"))
    return out


def screws(pose):
    res = []
    for k, (j, roles, typ, inst) in enumerate(all_joints(pose)):
        holes = {}
        for role, dia in j["holes"].items():
            if role == "tnut":
                holes[f"tnut_{k}"] = dia
            else:
                holes[roles.get(role, role)] = dia
        tf = j["anchor"][1] if j["anchor"][0] == "tnut" else None
        res.append(dict(idx=k, name=j["name"], p=j["p"], d=j["d"], size=j["size"], L=j["L"], holes=holes,
                        tnut_face=tf, group=_joint_group(typ)))
    return res


def _joint_group(typ):
    return {"ycar_L": "ygroup", "ycar_R": "ygroup", "xcar": "xgroup", "claw": "claw"}.get(typ, "static")


SIZES = {"M5B": (5.0, 9.5, 2.75), "M5": (5.0, M5_HEAD_D, M5_HEAD_H), "M3": (3.0, M3_HEAD_D, M3_HEAD_H), "M2": (2.0, M2_HEAD_D, M2_HEAD_H)}


def parts(pose=None, static=True):
    """static=False: only the moving groups (and their fasteners)."""
    pose = dict(DEFAULT if pose is None else pose)
    xc, yc, zh, al = pose["xc"], pose["yc"], pose["zhat"], pose["alpha"]
    P = []

    def add(n, k, s, c, g="static", t=None):
        P.append(dict(name=n, kind=k, shape=s, colour=c, group=g, ptype=t or n))

    if static:
        # ---- frame ----
        for sx in (-1, 1):
            for sy in (-1, 1):
                add(f"post_{sx:+d}{sy:+d}", "frame", B.profile("z", sx * (HIN + F / 2), sy * (HIN + F / 2), 0, POST_L), ALU,
                    t="post")
        for zc, lv in ((F / 2, "bot"), (TOP_Z0 + F / 2, "top")):
            for sy in (-1, 1):
                add(f"rail_{lv}_x{sy:+d}", "frame", B.profile("x", sy * (HIN + F / 2), zc, -HIN, HIN), ALU, t="rail")
            for sx in (-1, 1):
                add(f"rail_{lv}_y{sx:+d}", "frame", B.profile("y", sx * (HIN + F / 2), zc, -HIN, HIN), ALU, t="rail")
        for name, o, U, V in _brackets():
            add(name, "bought", B.bracket(o, U, V), (0.45, 0.46, 0.48), t="bracket")
        # ---- printed static ----
        cm = corner_motor.make()
        ci = corner_idler.make()
        for inst, typ, ops in CORNERS:
            add(inst, "printed", _tf_shape(cm if typ == "corner_motor" else ci, ops), PLA_GREY, t=typ)
        sk = {k: skirt.make(k) for k in ("plain", "door", "console")}
        for inst, kind, ops in SKIRTS:
            add(inst, "printed", _tf_shape(sk[kind], ops), PLA_RED, t="skirt_" + kind)
        for z in CLIP_Z:
            c = clip.make(z)
            for tag, ops in CLIP_OPS:
                add(f"clip_{tag}_{int(z)}", "printed", _tf_shape(c, ops), PLA_GREY, t="clip")
        add("chute", "printed", chute.make(), PLA_YELLOW)
        add("console_shell", "printed", console_shell.make(), PLA_RED)
        add("console_base", "printed", console_base.make(), PLA_GREY)
        # ---- bought static ----
        h = ACR / 2
        add("acrylic_F", "bought", box(-h, h, -HOUT - ACR_T, -HOUT, ACR_Z0, POST_L), ACRYL, t="acrylic")
        add("acrylic_B", "bought", box(-h, h, HOUT, HOUT + ACR_T, ACR_Z0, POST_L), ACRYL, t="acrylic")
        add("acrylic_L", "bought", box(-HOUT - ACR_T, -HOUT, -h, h, ACR_Z0, POST_L), ACRYL, t="acrylic")
        add("acrylic_R", "bought", box(HOUT, HOUT + ACR_T, -h, h, ACR_Z0, POST_L), ACRYL, t="acrylic")
        add("led_F", "bought", B.led_strip(-HIN, 1), (0.95, 0.95, 0.95), t="led")
        add("led_B", "bought", B.led_strip(HIN, -1), (0.95, 0.95, 0.95), t="led")
        for sx in (-1, 1):
            add(f"rod_Y{sx:+d}", "bought", B.rod((sx * YR_X, -ROD_L / 2, YR_Z), (0, 1, 0), ROD_L), STEEL, t="rod")
        for tag, (x, y) in (("BL", (-PULLEY_X, PULLEY_Y)), ("FR", (PULLEY_X, -PULLEY_Y))):
            body, shaft = B.nema((x, y, PLATE_Z1), (0, 0, -1), ((1, 0, 0), (0, 1, 0)))
            add("ymotor_" + tag, "bought", body, BLACK, t="nema")
            add("yshaft_" + tag, "bought", shaft, STEEL, t="shaft")
            add("ypulley_" + tag, "bought", B.pulley((x, y, PLATE_Z0 - 1.0), (0, 0, -1)), ALU, t="pulley")
        for tag, (x, y) in (("FL", (-PULLEY_X, -PULLEY_Y)), ("BR", (PULLEY_X, PULLEY_Y))):
            add("yidler_" + tag, "bought", B.idler((x, y, corner_idler.IDL_Z0), (0, 0, 1)), ALU, t="idler")
        o = (-HIN, -HOLD_Y0, 366.0)
        add("switch_y", "bought", B.microswitch(o, (1, 0, 0), (0, 1, 0), (0, 0, 1)), BLACK, t="switch")
        # beam, console electronics
        add("beam_tx", "bought", B.beam_half(CH_TONGUE_X[0], -1), BLACK, t="beam")
        add("beam_rx", "bought", B.beam_half(CH_TONGUE_X[1], 1), BLACK, t="beam")
        m, r = B.mega_ramps()
        add("mega", "bought", m, (0.10, 0.35, 0.55), t="mega")
        add("ramps", "bought", r, (0.75, 0.15, 0.15), t="ramps")
        jp, jb = B.joystick()
        add("joystick", "bought", jp, BLACK, t="joystick")
        add("joystick_lever", "bought", jb, (0.85, 0.10, 0.10), t="joystick")
        add("button", "bought", B.button(), (0.15, 0.55, 0.95), t="button")
        add("oled", "bought", B.oled(), (0.10, 0.10, 0.35), t="oled")
        add("buck", "bought", B.buck(), (0.10, 0.40, 0.25), t="buck")
        add("dcjack", "bought", B.dc_jack(), BLACK, t="dcjack")
        add("rocker", "bought", B.rocker(), (0.90, 0.10, 0.10), t="rocker")
    # ---- Y group ----
    ty = [("t", (0, yc, 0))]
    for side, inst in ((-1, "ycar_L"), (1, "ycar_R")):
        add(inst, "printed", _tf_shape(y_carriage.make(side), ty), PLA_GREY, "ygroup", t=inst)
        add("yclamp_" + inst[-1], "printed", _tf_shape(y_belt_clamp.make(side), ty), PLA_RED, "ygroup", "y_clamp")
        for k, dy in ((0, -16.0), (1, 16.0)):
            add(f"lmY_{inst[-1]}{k}", "bought", B.lm8uu((side * YR_X, yc + dy, YR_Z), (0, 1, 0)), STEEL, "ygroup", "lm8uu")
    add("x_mount", "printed", _tf_shape(x_motor_mount.make(), ty), PLA_RED, "ygroup", "x_mount")
    for k, dy in ((0, -XR_DY), (1, XR_DY)):
        add(f"rod_X{k}", "bought", B.rod((-ROD_L / 2, yc + dy, XR_Z), (1, 0, 0), ROD_L), STEEL, "ygroup", "rod")
    body, shaft = B.nema((-XP_X, yc + JT.X_PUL_FACE_Y, XB_Z), (0, 1, 0), ((1, 0, 0), (0, 0, 1)))
    add("xmotor", "bought", body, BLACK, "ygroup", "nema")
    add("xshaft", "bought", shaft, STEEL, "ygroup", "shaft")
    hub_y = yc + XB_DY - PUL_FLW / 2 - (PUL_L - PUL_FLW)
    add("xpulley", "bought", B.pulley((-XP_X, hub_y, XB_Z), (0, 1, 0)), ALU, "ygroup", "pulley")
    add("xidler", "bought", B.idler((XP_X, yc + XB_DY - IDL_W / 2, XB_Z), (0, 1, 0)), ALU, "ygroup", "idler")
    add("switch_x", "bought", B.microswitch((-124.0, yc - B.SW_L / 2, 327.0), (0, 1, 0), (1, 0, 0), (0, 0, 1)), BLACK,
        "ygroup", "switch")
    # ---- X group ----
    tx = [("t", (xc, yc, 0))]
    add("xcar", "printed", _tf_shape(x_carriage.make(), tx), PLA_RED, "xgroup")
    add("x_clamp", "printed", _tf_shape(x_clamp.make(), tx), PLA_GREY, "xgroup")
    add("zarm", "printed", _tf_shape(z_arm.make(), tx), PLA_GREY, "xgroup")
    add("spool", "printed", _tf_shape(spool.make(), tx), PLA_YELLOW, "xgroup")
    for k, dy in ((0, -XR_DY), (1, XR_DY)):
        add(f"lmX_{k}", "bought", B.lm8uu((xc + XCAR[0] + LM_L / 2, yc + dy, XR_Z), (1, 0, 0)), STEEL, "xgroup", "lm8uu")
    body, shaft = B.nema((xc, yc + JT.WM_FACE_Y, JT.WM_AXIS_Z), (0, 1, 0), ((1, 0, 0), (0, 0, 1)))
    add("wmotor", "bought", body, BLACK, "xgroup", "nema")
    add("wshaft", "bought", shaft, STEEL, "xgroup", "shaft")
    add("switch_z", "bought", B.microswitch(*zswitch_placement(xc, yc)), BLACK, "xgroup", "switch")
    # ---- claw ----
    co = _claw_ops(pose)
    add("claw_body", "printed", _tf_shape(claw_body.make(), co), PLA_RED, "claw")
    sv, spl = B.servo_mg90s(JT.SERVO_TOP, (0, 1, 0), (0, 0, -1), (1, 0, 0))
    add("servo", "bought", _tf_shape(sv, co), (0.25, 0.15, 0.45), "claw", "servo")
    add("servo_spline", "bought", _tf_shape(spl, co), (0.85, 0.85, 0.85), "fingerA", "servo")
    add("finger_A", "printed", _tf_shape(claw_finger.make("A", al), co), PLA_YELLOW, "fingerA")
    add("finger_B", "printed", _tf_shape(claw_finger.make("B", al), co), PLA_YELLOW, "fingerB")
    hn = B.horn((-GEAR_CX, JT.SERVO_TOP[1], GEAR_CZ), (0, 1, 0), (0, 0, -1))
    hn = hn.rotate((-GEAR_CX, 0, GEAR_CZ), (-GEAR_CX, 1, GEAR_CZ), al)     # finger A turns by -alpha (x->z sense)
    add("horn", "bought", _tf_shape(hn, co), PLA_WHITE, "fingerA", "horn")
    # ---- fasteners ----
    for sc, (j, roles, typ, inst) in zip(screws(pose), all_joints(pose)):
        g = sc["group"]
        if not static and g == "static":
            continue
        if typ == "claw":
            g = "fingerA" if ("horn" in j["name"]) else ("claw" if "tab" in j["name"] else "claw")
        dia, hd, hh = SIZES[j["size"]]
        add(f"screw_{sc['idx']}", "fastener", B.screw(j["p"], j["d"], j["L"], dia, hd, hh), STEEL, g, "screw")
        a = j["anchor"]
        if a[0] == "tnut":
            add(f"tnut_{sc['idx']}", "fastener", B.tnut(a[1], a[2], a[3]), STEEL, g, "tnut")
        elif a[0] == "insert":
            add(f"insert_{sc['idx']}", "fastener", B.insert(a[1], a[2]), GOLD, g, "insert")
        elif a[0] == "nut":
            af, hgt, hole = (M3_NUT_AF, M3_NUT_H, 2.5) if j["size"] == "M3" else (M2_NUT_AF, M2_NUT_H, 1.6)
            add(f"nut_{sc['idx']}", "fastener", B.nut(a[1], a[2], af, hgt, hole), STEEL, g, "nut")
    return P


def belts(pose):
    """GT2 belt runs (keep-out boxes): name, shape, the part allowed to hold it."""
    yc = pose["yc"]
    zc0, zc1 = Y_BELT_ZC - BELT_W / 2, Y_BELT_ZC + BELT_W / 2
    out = []
    for sx, tag in ((-1, "L"), (1, "R")):
        xo0, xo1 = sx * (PULLEY_X + BELT_R0), sx * (PULLEY_X + BELT_R1)
        xi0, xi1 = sx * (PULLEY_X - BELT_R0), sx * (PULLEY_X - BELT_R1)
        out.append((f"beltY_{tag}_outer", box(xo0, xo1, -PULLEY_Y, PULLEY_Y, zc0, zc1), "ycar_" + tag))
        out.append((f"beltY_{tag}_inner", box(xi0, xi1, -PULLEY_Y, PULLEY_Y, zc0, zc1), None))
    y0, y1 = yc + XB_DY - BELT_W / 2, yc + XB_DY + BELT_W / 2
    out.append(("beltX_upper", box(-XP_X, XP_X, y0, y1, XB_Z + BELT_R0, XB_Z + BELT_R1), "x_clamp"))
    out.append(("beltX_lower", box(-XP_X, XP_X, y0, y1, XB_Z - BELT_R1, XB_Z - BELT_R0), None))
    return out


def declared(a, b, kinds, types, screwinfo):
    """Reason when an overlap between instances a and b is intended, else None."""
    pair = {a, b}
    ta, tb = types[a], types[b]
    tp = {ta, tb}
    if "insert" in tp and ({kinds[a], kinds[b]} & {"printed"}):
        return "heat-set insert melted into its pilot hole"
    if "screw" in tp:
        s = a if ta == "screw" else b
        o = b if s == a else a
        idx = int(s.split("_")[1])
        si = screwinfo[idx]
        if types[o] in ("tnut", "insert", "nut") and o.split("_")[1] == str(idx):
            return "screw thread in its nut/insert"
        if o in si["holes"] and si["holes"][o] < SIZES[si["size"]][0] - 1e-6:
            return "thread cut into the part (motor/self-tapping pilot)"
        if types[o] == "servo" and "centre" in si["name"]:
            return "horn centre screw in the servo spline"
    if pair <= {"servo_spline", "horn"} or pair == {"servo_spline", "servo"}:
        return "horn on the servo spline"
    if tp == {"rod", "lm8uu"}:
        return "rod in its linear bearing (sliding contact)"
    if tp == {"shaft", "pulley"} or tp == {"shaft", "nema"}:
        return "pulley on the motor shaft / shaft leaves the motor"
    return None
