"""Prize chute (printed x1), absolute frame, front-left inside the cabinet.

Three walls standing on the table, a ramp on ribs from the back (z 64) down to the front, an angled guide wall
that funnels prizes into the tongue, and the tongue: floor + side walls through the skirt's door, resting on the
bottom front rail (two M5 into its top slot), legs and a lip outside. The IR break beam crosses the tongue
outside the skirt (two 5.5 mm holes, shelves for the two halves).
Print: standing on its legs/ribs (table side down); the tongue floor bridges 26 mm between the legs and the ribs.
"""
from params import *
from geom import box, poly_yz, poly_xy, xcyl, cyl
import joints


def make():
    w = CH_WALL
    s = box(CH_X0, CH_X0 + w, CH_Y0, CH_Y1, 0.0, CH_TOP)                              # left wall
    s = s.union(box(CH_X1 - w, CH_X1, CH_Y0, CH_Y1, 0.0, CH_TOP))                      # right wall
    s = s.union(box(CH_X0, CH_X1, CH_Y1 - w, CH_Y1, 0.0, CH_TOP))                      # back wall (front open)
    zf = BOT_Z1 + CH_FLOOR_T
    ramp = [(CH_Y1 - w, CH_RAMP_Z_BACK), (CH_Y0, zf), (CH_Y0, BOT_Z1), (CH_Y1 - w, CH_RAMP_Z_BACK - CH_FLOOR_T)]
    s = s.union(poly_yz(ramp, CH_X0 + w, CH_X1 - w))
    rib = [(CH_Y1 - w, 0.0), (CH_Y0, 0.0), (CH_Y0, BOT_Z1), (CH_Y1 - w, CH_RAMP_Z_BACK - CH_FLOOR_T)]
    for xr in (-140.0, -115.0, -90.0, -66.0):
        s = s.union(poly_yz(rib, xr, xr + w))
    # guide wall from the left wall to the left tongue wall
    ax, ay, bx, by = CH_X0 + w / 2, -118.0, CH_TONGUE_X[0] + w / 2, CH_Y0   # ends inside the tongue wall (no edge contact)
    L = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
    nx, ny = (by - ay) / L * -w, (bx - ax) / L * w
    s = s.union(poly_xy([(ax, ay), (bx, by), (bx + nx, by + ny), (ax + nx, ay + ny)], 0.0, CH_TOP))
    # tongue
    tx0, tx1 = CH_TONGUE_X
    s = s.union(box(tx0, tx1, CH_TONGUE_Y0, CH_Y0, BOT_Z1, zf))                         # floor
    for x0 in (tx0, tx1 - w):
        s = s.union(box(x0, x0 + w, CH_TONGUE_Y0, CH_Y0 + w, BOT_Z1, CH_TONGUE_TOP))     # side walls
        s = s.union(box(x0, x0 + w, CH_TONGUE_Y0, -HOUT - SKIRT_T - 1.0, 0.0, BOT_Z1))   # legs outside
    s = s.union(box(tx0, tx1, CH_TONGUE_Y0, CH_TONGUE_Y0 + w, 0.0, 36.0))               # lip
    # IR break beam: holes and pillars under the two halves
    s = s.cut(xcyl(BEAM_Y, BEAM_Z, tx0 - 1, tx1 + 1, 5.5))
    s = s.union(box(tx0 - 8.0, tx0, BEAM_Y - 10.0, BEAM_Y + 10.0, 0.0, BEAM_Z - 5.0))
    s = s.union(box(tx1, tx1 + 8.0, BEAM_Y - 10.0, BEAM_Y + 10.0, 0.0, BEAM_Z - 5.0))
    for j in joints.chute():
        for dia, s0, s1 in j["cuts"].get("chute", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
