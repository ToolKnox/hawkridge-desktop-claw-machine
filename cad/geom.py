"""Small CadQuery helpers shared by the parts (assembly frame, mm)."""
import math
import cadquery as cq


def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def zcyl(x, y, z0, z1, d):
    z0, z1 = sorted((z0, z1))
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((x, y, z0))


def ycyl(x, z, y0, y1, d):
    y0, y1 = sorted((y0, y1))
    return cq.Workplane("XZ").circle(d / 2).extrude(-(y1 - y0)).translate((x, y0, z))


def xcyl(y, z, x0, x1, d):
    x0, x1 = sorted((x0, x1))
    return cq.Workplane("YZ").circle(d / 2).extrude(x1 - x0).translate((x0, y, z))


def cyl(p, d_axis, length, dia):
    """Cylinder from point p along the axis d_axis (one of +-x, +-y, +-z) for `length`."""
    ax = [abs(v) for v in d_axis]
    s = sum(d_axis)
    if ax[2] > 0.5:
        return zcyl(p[0], p[1], p[2], p[2] + s * length, dia)
    if ax[1] > 0.5:
        return ycyl(p[0], p[2], p[1], p[1] + s * length, dia)
    return xcyl(p[1], p[2], p[0], p[0] + s * length, dia)


def hex_along(p, d_axis, length, af):
    """Hex prism (nut) from point p along an axis."""
    s = cq.Workplane("XY").polygon(6, af / 0.8660254).extrude(length)
    ax = [abs(v) for v in d_axis]
    sg = sum(d_axis)
    if ax[2] > 0.5:
        s = s if sg > 0 else s.mirror("XY")
    elif ax[0] > 0.5:
        s = s.rotate((0, 0, 0), (0, 1, 0), 90 if sg > 0 else -90)
    else:
        s = s.rotate((0, 0, 0), (1, 0, 0), -90 if sg > 0 else 90)
    return s.translate(p)


def sphere(x, y, z, d):
    return cq.Workplane("XY").sphere(d / 2).translate((x, y, z))


def poly_xz(pts, y0, y1):
    """Closed polygon in the x-z plane (points (x, z)) extruded from y0 to y1."""
    y0, y1 = sorted((y0, y1))
    return cq.Workplane("XZ").polyline(pts).close().extrude(-(y1 - y0)).translate((0, y0, 0))


def poly_xy(pts, z0, z1):
    z0, z1 = sorted((z0, z1))
    return cq.Workplane("XY").polyline(pts).close().extrude(z1 - z0).translate((0, 0, z0))


def poly_yz(pts, x0, x1):
    """Closed polygon in the y-z plane (points (y, z)) extruded from x0 to x1."""
    x0, x1 = sorted((x0, x1))
    return cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).translate((x0, 0, 0))


def rot_z180(shape):
    return shape.rotate((0, 0, 0), (0, 0, 1), 180)


def involute_gear_pts(m, z, pa_deg=20.0, backlash=0.0, n_inv=10):
    """Closed outline (u, v) of a spur gear centred at 0, counter-clockwise, one tooth centred on +u.
    backlash (total, mm at the pitch circle) is taken off each tooth's thickness."""
    pa = math.radians(pa_deg)
    rp = m * z / 2
    rb = rp * math.cos(pa)
    ra = rp + m
    rf = rp - 1.25 * m

    def inv(a):
        return math.tan(a) - a
    half = math.pi / (2 * z) - (backlash / 2) / (2 * rp)
    r0 = max(rb, rf)
    rs = [r0 + (ra - r0) * i / n_inv for i in range(n_inv + 1)]
    off = [half + inv(pa) - inv(math.acos(min(1.0, rb / r))) for r in rs]
    flank = list(zip(rs, off))
    if rf < rb:
        flank = [(rf, off[0])] + flank
    pts = []
    for k in range(z):
        c = 2 * math.pi * k / z
        for r, o in flank:                       # right flank, root -> tip
            pts.append((r * math.cos(c - o), r * math.sin(c - o)))
        for r, o in reversed(flank):             # left flank, tip -> root
            pts.append((r * math.cos(c + o), r * math.sin(c + o)))
    return pts
