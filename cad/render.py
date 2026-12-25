"""Renders (no paid tools): own z-buffer rasteriser on the CadQuery tessellation, flat + Lambert shading, the acrylic
windows blended in a second pass so the machine inside stays visible.

Run from cad/:  ../../../.tools/cq-venv/bin/python render.py [job ...]
Writes ../renders/cover.png, exploded.png, detail-*.png (no text overlay). Bought parts are the datasheet stand-ins of
bought.py; belts and wires are not modelled.
"""
import math
import os
import sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from params import *  # noqa
import assembly  # noqa

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "renders")
W, H, SS = 1600, 1200, 2
GLASS = ("acrylic",)


def tess(shape, tol=0.12):
    vs, ts = shape.tessellate(tol, 0.3)
    V = np.array([(v.x, v.y, v.z) for v in vs], dtype=np.float64)
    T = np.array(ts, dtype=np.int64).reshape(-1, 3)
    return V, T


def look_at(eye, target, up=(0, 0, 1)):
    eye, target, up = map(lambda a: np.array(a, float), (eye, target, up))
    f = target - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return eye, r, u, f


def raster(meshes, eye, r, u, f, fl, w, h, light, zbuf, img):
    L = np.array(light, float); L /= np.linalg.norm(L)
    for V, T, col in meshes:
        if len(T) == 0:
            continue
        rel = V - eye
        xc, yc, zc = rel @ r, rel @ u, rel @ f
        zc_safe = np.where(zc > 1, zc, 1)
        sx = w / 2 + fl * xc / zc_safe
        sy = h / 2 - fl * yc / zc_safe
        P = V[T]
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        nn = np.linalg.norm(n, axis=1); nn[nn == 0] = 1
        n /= nn[:, None]
        view = P.mean(axis=1) - eye
        facing = np.einsum("ij,ij->i", n, view) < 0
        n[~facing] *= -1
        shade = 0.35 + 0.65 * np.clip(n @ L, 0, 1) + 0.12 * np.clip(n @ np.array([0.5, 0.3, 0.2]), 0, 1)
        cols = np.clip(np.array(col)[None, :] * shade[:, None], 0, 1)
        X, Y, Z = sx[T], sy[T], zc[T]
        keep = (Z > 1).all(axis=1) & (X.max(1) >= 0) & (X.min(1) < w) & (Y.max(1) >= 0) & (Y.min(1) < h)
        for k in np.nonzero(keep)[0]:
            xs, ys, zs = X[k], Y[k], Z[k]
            x0, x1 = max(int(xs.min()), 0), min(int(xs.max()) + 1, w - 1)
            y0, y1 = max(int(ys.min()), 0), min(int(ys.max()) + 1, h - 1)
            if x0 > x1 or y0 > y1:
                continue
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-9:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            a = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
            b = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
            c = 1 - a - b
            m = (a >= -1e-6) & (b >= -1e-6) & (c >= -1e-6)
            if not m.any():
                continue
            zinv = a / zs[0] + b / zs[1] + c / zs[2]
            z = 1.0 / np.where(zinv > 0, zinv, 1e-9)
            sub = zbuf[y0:y1 + 1, x0:x1 + 1]
            upd = m & (z < sub)
            sub[upd] = z[upd]
            img[y0:y1 + 1, x0:x1 + 1][upd] = cols[k]


def edges(zbuf, rel=0.015):
    zf = np.where(np.isinf(zbuf), 1e6, zbuf)
    e = np.zeros_like(zf, bool)
    e[1:, :] |= np.abs(zf[1:, :] - zf[:-1, :]) > rel * np.minimum(zf[1:, :], zf[:-1, :])
    e[:, 1:] |= np.abs(zf[:, 1:] - zf[:, :-1]) > rel * np.minimum(zf[:, 1:], zf[:, :-1])
    return e


def render(meshes, glass, eye, target, fov=30.0, fname="x.png", bg_top=(0.97, 0.97, 0.98), bg_bot=(0.80, 0.83, 0.87),
           light=(-0.4, -0.6, 1.0), up=(0, 0, 1)):
    w, h = W * SS, H * SS
    eye, r, u, f = look_at(eye, target, up)
    fl = 0.5 * h / math.tan(math.radians(fov) / 2)
    zbuf = np.full((h, w), np.inf)
    img = np.zeros((h, w, 3))
    t = np.linspace(0, 1, h)[:, None]
    img[:] = (np.array(bg_top) * (1 - t) + np.array(bg_bot) * t)[:, None, :]
    raster(meshes, eye, r, u, f, fl, w, h, light, zbuf, img)
    img[edges(zbuf)] *= 0.35
    if glass:
        gz = np.full((h, w), np.inf)
        gimg = np.zeros((h, w, 3))
        raster(glass, eye, r, u, f, fl, w, h, light, gz, gimg)
        front = np.isfinite(gz) & (gz < zbuf)
        img[front] = img[front] * 0.80 + gimg[front] * 0.20
        ge = edges(gz, 0.03) & front
        img[ge] *= 0.55
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, fname)
    im.save(p, optimize=True)
    print("wrote", p, flush=True)


FACE = {"F": (0, -1, 0), "B": (0, 1, 0), "L": (-1, 0, 0), "R": (1, 0, 0)}


def offset(p):
    n, g, t = p["name"], p["group"], p["ptype"]
    o = np.zeros(3)
    if g == "static" and p["kind"] == "fastener":
        return None                                        # static fasteners hidden in the exploded view
    if n.startswith(("acrylic_", "skirt_", "clip_")):
        face = n.split("_")[1][0]
        o += np.array(FACE[face]) * (130 if n.startswith("acrylic") else 95)
    if n.startswith(("corner_", "ymotor", "yidler", "ypulley", "yshaft", "switch_y")):
        o += (0, 0, 190)
    if n.startswith("rod_Y"):
        o += (0, 0, 150)
    if g == "ygroup":
        o += (0, 0, 110)
    if g == "xgroup":
        o += (0, 0, 60)
    if g in ("claw", "fingerA", "fingerB"):
        o += (0, 0, -30)
    if n in ("console_shell", "button", "joystick", "joystick_lever", "oled", "dcjack", "rocker"):
        o += (0, 0, 90)
    if n.startswith(("console_", "mega", "ramps", "buck", "button", "joystick", "oled", "dcjack", "rocker")):
        o += (0, -90, 0)
    if n == "chute":
        o += (0, 0, 40)
    return o


def main():
    only = sys.argv[1:]
    cover_pose = dict(xc=15.0, yc=10.0, zhat=CLAW_HOME_TOP - 95.0, alpha=40.0)
    P = assembly.parts(cover_pose)
    mesh = {}
    for p in P:
        V, T = tess(p["shape"].val())
        mesh[p["name"]] = (V, T, p["colour"], p)
    print("tessellated", len(mesh), sum(len(m[1]) for m in mesh.values()), "triangles", flush=True)

    def sel(skip=(), explode=False, only_names=None, glass=True, groups=None):
        out, gl = [], []
        for n, (V, T, col, p) in mesh.items():
            if groups is not None and p["group"] not in groups:
                continue
            if only_names is not None and not n.startswith(tuple(only_names)):
                continue
            if n.startswith(tuple(skip)):
                continue
            o = 0
            if explode:
                o = offset(p)
                if o is None:
                    continue
            if p["ptype"] in GLASS:
                if glass:
                    gl.append((V + o, T, col))
                continue
            out.append((V + o, T, col))
        return out, gl

    sx, sy = cover_pose["xc"] + STRING_DX, cover_pose["yc"] + STRING_DY
    jobs = {
        "cover": lambda: render(*sel(), eye=(620, -900, 640), target=(15, -40, 175), fov=34, fname="cover.png"),
        "exploded": lambda: render(*sel(explode=True), eye=(900, -1250, 900), target=(10, -40, 230), fov=38,
                                   fname="exploded.png"),
        "claw": lambda: render(*sel(glass=False, groups=("claw", "fingerA", "fingerB")),
                               eye=(sx + 110, sy - 190, CLAW_HOME_TOP - 95 + 20),
                               target=(sx, sy, CLAW_HOME_TOP - 95 - 50), fov=30, fname="detail-claw.png",
                               light=(0.4, -0.7, 0.8)),
        "gantry": lambda: render(*sel(glass=False, skip=("rail_top_y-", "acrylic")),
                                 eye=(cover_pose["xc"] - 60, -330, 520), target=(cover_pose["xc"] - 40, 10, 320),
                                 fov=40, fname="detail-gantry.png"),
        "corner": lambda: render(*sel(glass=False), eye=(-20, 20, 560), target=(-128, 110, 380), fov=34,
                                 fname="detail-corner.png", light=(0.3, -0.5, 1.0)),
        "console": lambda: render(*sel(glass=False, skip=("console_shell",)), eye=(330, -520, 330),
                                  target=(90, -228, 40), fov=34, fname="detail-console.png"),
    }
    for k, fn in jobs.items():
        if not only or k in only:
            fn()


if __name__ == "__main__":
    main()
