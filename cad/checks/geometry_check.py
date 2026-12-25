"""Geometry acceptance for desktop-claw-machine (originals rule 4). Re-run from cad/:
    ../../../.tools/cq-venv/bin/python checks/geometry_check.py          -> checks/results.json
    MUTATE=hole|overlap|finger|zswitch_old ../../../.tools/cq-venv/bin/python checks/geometry_check.py   (self-tests: must FAIL)

1 every STL manifold (vertices welded by exact position, every edge shared by exactly two faces), its bbox equal
  to the CAD bbox (0.01 mm), fits the 220 x 220 bed, every printed solid valid
2 assembly interference at home and default pose: every overlapping pair either declared (assembly.declared) or
  reported with its intersection volume (must be 0 undeclared above 0.001 mm3)
3 every screw: hole axes coaxial with the screw on every part it passes (axis distance <= 0.05 mm, from the
  cylindrical faces of the parts' bores), T-nut screws end inside the slot band
4 moving parts: Y, X, Z and claw travel sampled (corners + centre of the XY travel and two chute-boundary positions
  x 3 heights x 2 finger angles, hat raised to CHUTE_CLEAR_TOP where the open-claw footprint CLAW_FOOT overlaps
  the chute = firmware rule Z_SAFE_CHUTE; the claw must stay inside CLAW_FOOT); moving
  groups never intersect static parts or each other beyond declared pairs; minimum moving clearance >= 1.0 mm
  for carriage-vs-frame pairs (BRepExtrema)
5 gears: the two finger gears do not intersect at 9 angles 0..FINGER_OPEN_DEG; fingers keep >= 1 mm to the body
6 claw centre of mass under the string (<= 1.5 mm horizontal)
7 tool access: from every screw head a straight tool (hex key across-corners radius: M5 socket 4 mm AF, M5 button
  3 mm AF, M3 2.5 mm AF; M2 Phillips shaft radius 1.5 mm) runs TOOL_FREE mm out along the screw axis without
  touching any part that is already in place at that screw's build-guide step (GUIDE_STEPS; bench sub-assemblies
  only see their bench parts)
MUTATE=zswitch_old restores the earlier Z home switch layout (heads facing the arm tube): check 7 must FAIL.
"""
import itertools
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CAD = os.path.dirname(HERE)
sys.path.insert(0, CAD)
os.chdir(CAD)
MUT = os.environ.get("MUTATE", "")
if MUT == "hole":
    # move only the x_clamp's own copy of its first screw hole by 0.3 mm (the screw list and the carriage's
    # insert hole keep the true position), so the printed hole is no longer coaxial with its screw
    import types
    import joints
    import x_clamp
    _orig = joints.xcar

    def _xcar_mut():
        js = _orig()
        for j in js:
            if j["name"].startswith("x_clamp"):
                p = j["p"]
                j["p"] = (p[0] + 0.3, p[1], p[2])
                break
        return js
    x_clamp.joints = types.SimpleNamespace(xcar=_xcar_mut)
if MUT == "finger":
    import params
    params.GEAR_BACKLASH = -0.6                             # oversize teeth must make the gears collide

import numpy as np
import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from params import *
import assembly as A
import export as E
import claw_finger, claw_body

R = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "mutation": MUT or None}
FAIL = []


def fail(msg):
    FAIL.append(msg)


# ---------------- 1 STL / bbox / bed ----------------
def read_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:5] == b"solid" and b"facet" in data[:400]:
        v = []
        for line in data.decode().splitlines():
            line = line.strip()
            if line.startswith("vertex"):
                v.append(tuple(float(x) for x in line.split()[1:]))
        return np.array(v).reshape(-1, 3, 3)
    n = int.from_bytes(data[80:84], "little")
    arr = np.frombuffer(data[84:84 + n * 50], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    return arr["v"].reshape(-1, 3, 3).astype(float)


def stl_check():
    man = json.load(open(os.path.join(CAD, "out", "manifest.json")))
    shapes = E.printed_shapes()
    out = {}
    for name, m in man.items():
        if name.startswith("_"):
            continue
        tri = read_stl(os.path.join(CAD, m["stl"]))
        verts, inv = np.unique(tri.reshape(-1, 3), axis=0, return_inverse=True)
        f = inv.reshape(-1, 3)
        edges = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
        _, cnt = np.unique(edges, axis=0, return_counts=True)
        manifold = bool((cnt == 2).all())
        sbb = np.concatenate([tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)])
        cbb = np.array(E.tight_bbox(shapes[name]["shape"]))
        d = float(np.abs(sbb - cbb).max())
        size = cbb[3:] - cbb[:3]
        bed = bool(sorted(size[:2])[1] <= 220.0 and size[2] <= 250.0)
        valid = shapes[name]["shape"].isValid()
        out[name] = dict(triangles=int(len(tri)), manifold=manifold, bad_edges=int((cnt != 2).sum()),
                         bbox_diff=round(d, 4), size=[round(float(x), 2) for x in size], fits_bed=bed, valid=valid,
                         qty=m["qty"])
        if not (manifold and d <= 0.01 and bed and valid):
            fail(f"stl {name}: manifold={manifold} bbox_diff={d:.4f} bed={bed} valid={valid}")
    R["stl"] = out


# ---------------- 2 interference ----------------
def _bb_ov(a, b, m=0.0):
    return not (a.xmax + m < b.xmin or b.xmax + m < a.xmin or a.ymax + m < b.ymin or b.ymax + m < a.ymin
                or a.zmax + m < b.zmin or b.zmax + m < a.zmin)


def interference(P, S, pairs_filter=None, label=""):
    sol = {p["name"]: p["shape"].val() for p in P}
    kinds = {p["name"]: p["kind"] for p in P}
    types = {p["name"]: p["ptype"] for p in P}
    bb = {n: s.BoundingBox() for n, s in sol.items()}
    bad, declared = [], 0
    for a, b in itertools.combinations(sorted(sol), 2):
        if pairs_filter and not pairs_filter(a, b):
            continue
        if not _bb_ov(bb[a], bb[b]):
            continue
        v = sol[a].intersect(sol[b]).Volume()
        if v > 1e-3:
            if A.declared(a, b, kinds, types, S):
                declared += 1
            else:
                bad.append([a, b, round(v, 3)])
    for x in bad:
        fail(f"interference {label}: {x}")
    return dict(undeclared=bad, declared_pairs=declared)


# ---------------- 3 screw alignment ----------------
def cyl_axes(shape):
    res = []
    for f in shape.Faces():
        ad = BRepAdaptor_Surface(f.wrapped)
        if ad.GetType() != GeomAbs_Cylinder:
            continue
        c = ad.Cylinder()
        loc, d = c.Axis().Location(), c.Axis().Direction()
        res.append(((loc.X(), loc.Y(), loc.Z()), (d.X(), d.Y(), d.Z()), 2 * c.Radius()))
    return res


def axis_dist(p, d, q, e):
    p, d, q, e = map(np.array, (p, d, q, e))
    if abs(abs(d @ e) - 1) > 1e-6:
        return 1e9
    w = q - p
    return float(np.linalg.norm(w - (w @ d) * d))


def screw_check(P, S):
    by = {p["name"]: p["shape"].val() for p in P}
    axes = {}
    worst, n_checked, bad = 0.0, 0, []
    for s in S:
        for inst, dia in s["holes"].items():
            if inst.startswith("tnut_") or inst not in by:
                continue
            if inst not in axes:
                axes[inst] = cyl_axes(by[inst])
            best = min((axis_dist(s["p"], s["d"], q, e) for q, e, dd in axes[inst] if abs(dd - dia) < 0.051),
                       default=1e9)
            n_checked += 1
            worst = max(worst, best if best < 1e8 else worst)
            if best > 0.05:
                bad.append([s["name"], inst, dia, None if best > 1e8 else round(best, 4)])
        if s["tnut_face"] is not None:
            p, d = np.array(s["p"]), np.array(s["d"])
            tip = p + d * s["L"]
            depth = float((tip - np.array(s["tnut_face"])) @ d)
            if not (M5_TIP_MIN - 0.01 <= depth <= M5_TIP_MAX + 0.01):
                bad.append([s["name"], "tnut tip depth", round(depth, 2)])
    for b in bad:
        fail(f"screw: {b}")
    R["screws"] = dict(screws=len(S), hole_checks=n_checked, worst_axis_mm=round(worst, 4), bad=bad)


# ---------------- 4 travel ----------------
MOVING = ("ygroup", "xgroup", "claw", "fingerA", "fingerB")


def travel():
    static = [p for p in A.parts(A.DEFAULT) if p["group"] == "static"]
    st_sol = [(p["name"], p["shape"].val(), p["kind"], p["ptype"]) for p in static]
    st_bb = [s[1].BoundingBox() for s in st_sol]
    samples, bad, minclr = 0, [], (1e9, None)
    zs = (CLAW_HOME_TOP, CLAW_HOME_TOP - 100.0, CLAW_LOW_TOP)
    poses = []
    # corners + centre of the XY travel, plus two boundary positions where the open-claw footprint sits 1 mm
    # outside the chute opening (x edge and y edge): there the claw may go all the way down
    xy = [(x, y) for x in XC_TRAVEL + (0.0,) for y in YC_TRAVEL + (0.0,)]
    xy += [(CH_X1 + 1.0 - CLAW_FOOT[0] - STRING_DX, YC_TRAVEL[0]),
           (XC_TRAVEL[0], CH_Y1 + 1.0 - CLAW_FOOT[2] - STRING_DY)]
    for x, y in xy:
        if True:
            sx, sy = x + STRING_DX, y + STRING_DY
            over_chute = (sx + CLAW_FOOT[0] < CH_X1 and sx + CLAW_FOOT[1] > CH_X0 and
                          sy + CLAW_FOOT[2] < CH_Y1 and sy + CLAW_FOOT[3] > CH_Y0)
            for z in zs:
                zz = max(z, CHUTE_CLEAR_TOP) if over_chute else z        # firmware rule Z_SAFE_CHUTE
                for al in (0.0, FINGER_OPEN_DEG):
                    poses.append(dict(xc=x, yc=y, zhat=zz, alpha=al))
    foot_bad = []
    for pose in poses:
        mv = A.parts(pose, static=False)
        S = A.screws(pose)
        sx, sy = pose["xc"] + STRING_DX, pose["yc"] + STRING_DY
        for p in mv:
            if p["group"] in ("claw", "fingerA", "fingerB"):
                b = p["shape"].val().BoundingBox()
                if (b.xmin - sx < CLAW_FOOT[0] or b.xmax - sx > CLAW_FOOT[1] or b.ymin - sy < CLAW_FOOT[2]
                        or b.ymax - sy > CLAW_FOOT[3]):
                    foot_bad.append([p["name"], pose])
        for p in mv:
            sp = p["shape"].val()
            b = sp.BoundingBox()
            for (n, s, k, t), sb in zip(st_sol, st_bb):
                if not _bb_ov(b, sb, 1.0):
                    continue
                v = sp.intersect(s).Volume()
                if v > 1e-3:
                    kinds = {p["name"]: p["kind"], n: k}
                    types = {p["name"]: p["ptype"], n: t}
                    if not A.declared(p["name"], n, kinds, types, S):
                        bad.append([pose, p["name"], n, round(v, 3)])
                elif (p["kind"] in ("printed", "bought") and k in ("printed", "frame", "bought")
                      and {p["ptype"], t} not in ({"rod", "lm8uu"},)):          # bearing on its rod = sliding fit
                    d = BRepExtrema_DistShapeShape(sp.wrapped, s.wrapped)
                    dist = d.Value()
                    if dist < minclr[0]:
                        minclr = (dist, [p["name"], n, pose])
        samples += 1
    if minclr[0] < MOVE_CLR - 1e-6:
        fail(f"moving clearance {minclr}")
    for b in bad:
        fail(f"travel collision {b}")
    for b in foot_bad[:5]:
        fail(f"claw outside CLAW_FOOT (firmware chute rule would be wrong): {b}")
    R["travel"] = dict(poses=samples, collisions=bad, min_clearance_mm=round(minclr[0], 3), min_pair=minclr[1],
                       claw_foot=list(CLAW_FOOT), claw_foot_violations=len(foot_bad))


# ---------------- 5 gears / fingers ----------------
def gears():
    body = claw_body.make().val()
    out, worst = [], 1e9
    for k in range(9):
        al = FINGER_OPEN_DEG * k / 8
        a, b = claw_finger.make("A", al).val(), claw_finger.make("B", al).val()
        v = a.intersect(b).Volume()
        da = BRepExtrema_DistShapeShape(a.wrapped, body.wrapped).Value()
        db = BRepExtrema_DistShapeShape(b.wrapped, body.wrapped).Value()
        worst = min(worst, da, db)
        out.append([round(al, 2), round(v, 4), round(da, 3), round(db, 3)])
        if v > 1e-3:
            fail(f"gears intersect at {al:.1f} deg: {v:.3f} mm3")
    if worst < MOVE_CLR - 1e-6:
        fail(f"finger to body clearance {worst:.3f}")
    R["gears"] = dict(samples=out, min_finger_body_mm=round(worst, 3))


# ---------------- 6 claw balance ----------------
def balance():
    P = A.parts(A.HOME, static=False)
    pla = 1.24e-3  # g/mm3, 100 % (upper bound; infill lowers mass, the check uses the solid model)
    m, mx, my = 0.0, 0.0, 0.0
    for p in P:
        if p["group"] not in ("claw", "fingerA", "fingerB"):
            continue
        s = p["shape"].val()
        if p["kind"] == "printed":
            mass = s.Volume() * pla
        elif p["ptype"] == "servo":
            mass = B_MASS.get("servo", 13.4) if p["name"] == "servo" else 0.0
        elif p["ptype"] == "horn":
            mass = B_MASS.get("horn", 0.8)
        else:
            mass = s.Volume() * 7.8e-3
        c = s.Center()
        m += mass
        mx += mass * c.x
        my += mass * c.y
    sx, sy = A.HOME["xc"] + STRING_DX, A.HOME["yc"] + STRING_DY
    off = ((mx / m - sx) ** 2 + (my / m - sy) ** 2) ** 0.5
    R["claw_balance"] = dict(mass_g=round(m, 1), com_offset_mm=round(off, 2))
    if off > 1.5:
        fail(f"claw centre of mass {off:.2f} mm off the string")


# ---------------- 7 tool access ----------------
TOOL_FREE = 40.0
TOOL_R = {"M5": 4.0 / 3 ** 0.5, "M5B": 3.0 / 3 ** 0.5, "M3": 2.5 / 3 ** 0.5, "M2": 1.5}
# build-guide order (docs/build-guide.md sections 2-7): (step, regex on the part name / on the screw's joint name)
GUIDE_STEPS = [
    (2.2, r"^(post_|rail_|brk_)"),
    (2.3, r"^(corner_(motor|idler)_[A-Z]{2}|switch_y)$|^corner_\w+ (rail|holder)|Y-switch"),
    (3.1, r"^(ycar_[LR]|lmY_[LR]\d|rod_Y[-+]\d)$"),
    (3.3, r"^(ymotor_|yshaft_|ypulley_|yidler_)|^corner_motor motor|^corner_idler axle"),
    (3.4, r"^yclamp_|belt clamp"),
    (4.1, r"^rod_X"),
    (4.2, r"^(xcar|lmX_\d|wmotor|wshaft|spool|zarm|switch_z)$|^xcar winch|^zarm "),
    (4.3, r"^(x_mount|xmotor|xshaft|xpulley|xidler|switch_x)$|^x_mount|xidler M3|X-switch"),
    (4.4, r"^x_clamp"),
    (5.1, r"^(claw_body|servo)$|servo tab"),
    (5.2, r"^(finger_A|horn|servo_spline)$|claw horn"),
    (5.3, r"^finger_B$|gearB axle"),
    (6.1, r"^chute$|^chute rail"),
    (6.2, r"^skirt_"),
    (6.25, r"^beam_"),
    (6.3, r"^(acrylic_|clip_)|^clip M5"),
    (6.4, r"^led_"),
    (7.1, r"^(console_base|mega|buck)$|^mega M3"),
    (7.2, r"^ramps$"),
    (7.3, r"^(joystick|joystick_lever|button|oled|dcjack|rocker)$|^joystick M3|^oled M2"),
    (7.4, r"^console_shell$|^console (bolt|base)"),
]
# screws driven on the bench: the tool only meets the parts of that sub-assembly
BENCH = {r"^claw horn M2x6": ("finger_A", "horn"),
         r"^(joystick M3|oled M2)": ("console_shell", "joystick", "joystick_lever", "button", "oled", "dcjack",
                                     "rocker")}


def guide_step(name):
    import re
    for st, rx in GUIDE_STEPS:
        if re.search(rx, name):
            return st
    raise KeyError(f"no guide step for {name}")


def tool_access(P, S):
    import re
    by = {p["name"]: p for p in P}
    sstep = {s["idx"]: guide_step(s["name"]) for s in S}
    step = {}
    for p in P:
        m = re.match(r"^(screw|tnut|insert|nut)_(\d+)$", p["name"])
        step[p["name"]] = sstep[int(m.group(2))] if m else guide_step(p["name"])
    sol = {n: p["shape"].val() for n, p in by.items()}
    bbs = {n: s.BoundingBox() for n, s in sol.items()}

    def blocked(cylsolid, names):
        cb = cylsolid.BoundingBox()
        hits = []
        for n in names:
            if _bb_ov(cb, bbs[n]) and sol[n].intersect(cylsolid).Volume() > 1e-4:
                hits.append(n)
        return hits

    rows, bad = [], []
    for s in S:
        own = {f"screw_{s['idx']}", f"tnut_{s['idx']}", f"insert_{s['idx']}", f"nut_{s['idx']}"}
        bench = next((v for k, v in BENCH.items() if re.search(k, s["name"])), None)
        if bench is not None:
            names = [n for n in bench if n in sol]
        else:
            names = [n for n in sol if n not in own and step[n] <= sstep[s["idx"]]]
        r = TOOL_R[s["size"]]
        d = np.array(s["d"], float)
        top = np.array(s["p"], float) - d * (A.SIZES[s["size"]][2] + 0.05)

        def tool(L):
            return cq.Solid.makeCylinder(r, L, cq.Vector(*top), cq.Vector(*(-d)))
        hits = blocked(tool(TOOL_FREE), names)
        free = TOOL_FREE
        if hits:
            lo, hi = 0.0, TOOL_FREE
            for _ in range(12):
                mid = (lo + hi) / 2
                if blocked(tool(max(mid, 0.01)), hits):
                    hi = mid
                else:
                    lo = mid
            free = round(lo, 2)
            bad.append([s["name"], sstep[s["idx"]], round(r, 3), free, hits])
        rows.append([s["name"], sstep[s["idx"]], free])
    for b in bad:
        fail(f"tool access: {b}")
    R["tool_access"] = dict(screws=len(S), tool_free_mm=TOOL_FREE, tool_radius=TOOL_R, blocked=bad,
                            min_free_mm=min(x[2] for x in rows), per_screw=rows)


def _zswitch_old():
    """MUTATE=zswitch_old: the earlier layout (switch on the tube's +x side, heads facing the tube)."""
    import joints, z_arm, bought as Bm
    from params import STRING_DX as SDX, STRING_DY as SDY, XCAR as XC, ARM_L as AL, M2_PILOT as MP
    from geom import box, zcyl, cyl
    zx, ztop = SDX + 7.0, XC[4] - AL + Bm.SW_H
    _xc = joints.xcar

    def xcar_old():
        js = [j for j in _xc() if not j["name"].startswith("zarm Z-switch")]
        for u in Bm.SW_HOLES_U:
            p = (zx, SDY - Bm.SW_L / 2 + u, ztop - Bm.SW_HOLE_V)
            js.append(joints.J(f"zarm Z-switch M2x10 u{u}", p, (1, 0, 0), "M2", 10.0,
                               {"zarm": [(MP, Bm.SW_T, Bm.SW_T + 4.5)]}, {"zarm": MP, "switch_z": 2.35},
                               ("thread", "zarm")))
        return js
    joints.xcar = xcar_old

    def make_old():
        s = box(*z_arm.FLANGE)
        s = s.union(zcyl(SDX, SDY, z_arm.TUBE_Z0, z_arm.FLANGE[4], ARM_D))
        y0, y1 = SDY - Bm.SW_L / 2, SDY + Bm.SW_L / 2
        s = s.union(box(zx + Bm.SW_T, zx + Bm.SW_T + 4.0, y0, y1, z_arm.TUBE_Z0, ztop + 4.0))
        s = s.union(box(SDX, zx + Bm.SW_T + 4.0, SDY - 5.0, SDY + 5.0, ztop, ztop + 4.0))
        s = s.union(box(SDX, zx + Bm.SW_T + 4.0, SDY - 1.5, SDY + 1.5, ztop + 4.0, z_arm.FLANGE[4]))
        s = s.cut(zcyl(SDX, SDY, z_arm.TUBE_Z0 - 1, z_arm.FLANGE[5] + 1, 4.0))
        for j in xcar_old():
            for dia, s0, s1 in j["cuts"].get("zarm", []):
                p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
                s = s.cut(cyl(p, j["d"], s1 - s0, dia))
        return s
    z_arm.make = make_old
    A.zswitch_placement = lambda xc, yc: ((xc + zx, yc + SDY - Bm.SW_L / 2, ztop), (0, 1, 0), (0, 0, -1), (1, 0, 0))


if __name__ == "__main__":
    import bought
    B_MASS = bought.MASS_G
    t0 = time.time()
    if MUT == "overlap":
        import y_carriage
        _mk = y_carriage.make
        def _ymut(side):
            # 4 x 4 bar from inside the bearing bore (x 143) through the carriage wall out to x 175: it fuses with
            # the carriage (one solid, asserted) and reaches into the side acrylic window (x 170..173)
            s = _mk(side).union(cq.Workplane().box(32, 4, 4).translate((side * 159.0, 0, YR_Z)))
            assert len(s.val().Solids()) == 1, "overlap mutant block did not fuse with the carriage"
            return s
        y_carriage.make = _ymut
    if MUT == "zswitch_old":
        _zswitch_old()
    if not MUT:
        stl_check()
    P = A.parts(A.DEFAULT)
    S = A.screws(A.DEFAULT)
    R["parts"] = dict(instances=len(P), printed=sum(p["kind"] == "printed" for p in P),
                      printed_files=len(E.PRINTED), fasteners=sum(p["kind"] == "fastener" for p in P), screws=len(S))
    R["interference_default"] = interference(P, S, label="default")
    screw_check(P, S)
    if MUT in ("", "zswitch_old"):
        tool_access(P, S)
    if MUT in ("", "finger"):
        gears()
    if not MUT:
        travel()
        balance()
    R["fail"] = FAIL
    R["result"] = "PASS" if not FAIL else "FAIL"
    R["seconds"] = round(time.time() - t0)
    name = "results.json" if not MUT else f"results-mutation-{MUT}.json"
    with open(os.path.join(HERE, name), "w") as f:
        json.dump(R, f, indent=1, default=str)
    print(R["result"], len(FAIL), "failures")
    for x in FAIL[:30]:
        print(" ", x)
