"""Acrylic clip (printed x16): a spacer as thick as the sheet against the post face and a cover plate that
presses the sheet's edge; one M5 into the post's outer slot. Canonical: front-left post, sheet on the front face.
Holds 12 x 12 in (304.8) and 300 x 300 mm sheets: spacers 2 x 153.5 apart, cover to 143 from the centre, so a
300 mm sheet pushed against one spacer still has 3.5 mm under the other side's cover (305 mm: 8.5 mm).
Print: cover plate on the bed; no supports.
"""
from params import *
from geom import box, cyl
import joints


def make(z=CLIP_Z[0]):
    z0, z1 = z - CLIP_H / 2, z + CLIP_H / 2
    s = box(-168.0, -CLIP_SPACER_X, -HOUT - ACR_T, -HOUT, z0, z1)               # spacer (sheet thickness)
    s = s.union(box(-168.0, -CLIP_COVER_X, -HOUT - ACR_T - CLIP_T, -HOUT - ACR_T, z0, z1))   # cover over the sheet edge
    for j in joints.clip(z):
        for dia, s0, s1 in j["cuts"].get("clip", []):
            p = tuple(j["p"][i] + j["d"][i] * s0 for i in range(3))
            s = s.cut(cyl(p, j["d"], s1 - s0, dia))
    return s


if __name__ == "__main__":
    v = make().val()
    print(v.isValid(), v.Volume())
