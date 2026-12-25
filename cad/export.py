"""Export STL + STEP per printed part (print orientation, mm) and the assembly STEP (assembly frame).

Run (from cad/): ../../../.tools/cq-venv/bin/python export.py
Writes out/stl/*.stl, out/step/*.step, out/step/desktop-claw-machine-assembly.step, out/manifest.json
"""
import json
import os
import cadquery as cq
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from params import *
import corner_motor, corner_idler, y_carriage, y_belt_clamp, x_motor_mount, x_carriage, x_clamp, z_arm, spool
import claw_body, claw_finger, chute, skirt, clip, console_shell, console_base

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

# printed file -> (builder, print orientation, quantity, rotations [(axis, deg)])
FLIP = [((1, 0, 0), 180)]
PRINTED = {
    "corner-motor": (corner_motor.make, "plate top face on the bed (upside down)", 2, FLIP),
    "corner-idler": (corner_idler.make, "plate top face on the bed (upside down)", 2, FLIP),
    "y-carriage-left": (lambda: y_carriage.make(-1), "outer side face (x = -153) on the bed", 1, [((0, 1, 0), -90)]),
    "y-carriage-right": (lambda: y_carriage.make(1), "outer side face (x = +153) on the bed", 1, [((0, 1, 0), 90)]),
    "y-belt-clamp": (lambda: y_belt_clamp.make(-1), "bottom face on the bed", 2, []),
    "x-motor-mount": (x_motor_mount.make, "motor face of the plate on the bed", 1, [((1, 0, 0), 90)]),
    "x-carriage": (x_carriage.make, "-x side face on the bed", 1, [((0, 1, 0), -90)]),
    "x-belt-clamp": (x_clamp.make, "top face on the bed (upside down)", 1, FLIP),
    "z-stop-arm": (z_arm.make, "flange top face on the bed (upside down)", 1, FLIP),
    "winch-spool": (spool.make, "outer flange on the bed", 1, [((1, 0, 0), -90)]),
    "claw-body": (claw_body.make, "back face on the bed", 1, [((1, 0, 0), 90)]),
    "claw-finger-a": (lambda: claw_finger.make("A", 0.0), "flat, front face on the bed", 1, [((1, 0, 0), -90)]),
    "claw-finger-b": (lambda: claw_finger.make("B", 0.0), "flat, front face on the bed", 1, [((1, 0, 0), -90)]),
    "prize-chute": (chute.make, "standing (table side on the bed)", 1, []),
    "skirt-plain": (lambda: skirt.make("plain"), "flat", 6, [((1, 0, 0), 90)]),
    "skirt-door": (lambda: skirt.make("door"), "flat", 1, [((1, 0, 0), 90)]),
    "skirt-console": (lambda: skirt.make("console"), "flat", 1, [((1, 0, 0), 90)]),
    "acrylic-clip": (clip.make, "cover plate on the bed", 16, [((1, 0, 0), 90)]),
    "console-shell": (console_shell.make, "top panel on the bed (upside down)", 1, FLIP),
    "console-base": (console_base.make, "flat (table side on the bed)", 1, []),
}


def tight_bbox(shape):
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape.wrapped, b, False, False)
    return list(b.Get())  # xmin, ymin, zmin, xmax, ymax, zmax


def to_print(shape, rots):
    s = shape
    for ax, deg in rots:
        s = s.rotate((0, 0, 0), ax, deg)
    bb = tight_bbox(s)
    return s.translate((-(bb[0] + bb[3]) / 2, -(bb[1] + bb[4]) / 2, -bb[2]))


def printed_shapes():
    res = {}
    for fname, (fn, orient, qty, rots) in PRINTED.items():
        res[fname] = dict(shape=to_print(fn().val(), rots), orient=orient, qty=qty)
    return res


def main(step_assembly=True):
    os.makedirs(os.path.join(OUT, "stl"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "step"), exist_ok=True)
    res = printed_shapes()
    man = {}
    for fname, r in res.items():
        s = r["shape"]
        stl = os.path.join(OUT, "stl", f"{fname}.stl")
        stp = os.path.join(OUT, "step", f"{fname}.step")
        cq.exporters.export(s, stl, tolerance=0.02, angularTolerance=0.1)
        cq.exporters.export(s, stp)
        bb = tight_bbox(s)
        man[fname] = dict(stl=os.path.relpath(stl, HERE), step=os.path.relpath(stp, HERE), orientation=r["orient"],
                          qty=r["qty"], bbox=[round(v, 4) for v in bb], volume_mm3=round(s.Volume(), 2),
                          area_mm2=round(s.Area(), 2))
        print("exported", fname)
    if step_assembly:
        import assembly
        P = assembly.parts(assembly.DEFAULT)
        asm = cq.Assembly(name="desktop-claw-machine")
        for p in P:
            asm.add(p["shape"], name=p["name"], color=cq.Color(*p["colour"]))
        asm.save(os.path.join(OUT, "step", "desktop-claw-machine-assembly.step"))
        man["_assembly"] = dict(step="out/step/desktop-claw-machine-assembly.step", parts=len(P),
                                pose=assembly.DEFAULT)
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump(man, f, indent=1)
    print(json.dumps({k: (v.get("qty"), v.get("bbox")) for k, v in man.items() if not k.startswith("_")}, indent=0))


if __name__ == "__main__":
    import sys
    main(step_assembly="--no-assembly" not in sys.argv)
