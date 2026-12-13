"""
Functional measurements on the exported keychain mesh (planar sections).

  * tongue: thickness and width along its length (the tip must slide under a
    can tab whose lift end is > 1.27 mm above the lid)
  * key-ring hole: bore at several heights and wall to the top edge
  * size, volume, PLA mass, downward-facing (overhang) area

usage: python3 measure.py SOLID_NPZ [out.json]
"""
from __future__ import annotations

import json
import os
import sys

import manifold3d as mf
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brigadeiro as BR  # noqa: E402


def load(npz):
    d = np.load(npz)
    V, F = d["v"].astype(np.float64), d["f"].astype(np.int64)
    man = mf.Manifold(mf.Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
    assert man.status() == mf.Error.NoError
    return V, F, man


def polys(cs):
    return [np.asarray(p, dtype=np.float64) for p in cs.to_polygons()]


def area(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def section_y(man, y0):
    """Section at y = y0, as polygons in (x, z)."""
    r = man.rotate((-90.0, 0.0, 0.0))          # (x, y, z) -> (x, z, -y)
    return polys(r.slice(-y0))


def chord(polys_, at, axis_a=0, axis_b=1):
    """Extent along axis_b of the material crossing the line axis_a = at."""
    best = None
    for p in polys_:
        a, b = p[:, axis_a], p[:, axis_b]
        a2, b2 = np.roll(a, -1), np.roll(b, -1)
        m = (a - at) * (a2 - at) < 0
        if not np.any(m):
            continue
        t = (at - a[m]) / (a2[m] - a[m])
        hits = b[m] + t * (b2[m] - b[m])
        lo, hi = float(hits.min()), float(hits.max())
        best = (lo, hi) if best is None else (min(best[0], lo), max(best[1], hi))
    return best


def main():
    npz = sys.argv[1]
    V, F, man = load(npz)
    rep = {}
    lo, hi = V.min(axis=0), V.max(axis=0)
    rep["size_mm"] = [round(float(x), 2) for x in (hi - lo)]
    rep["volume_mm3"] = round(float(man.volume()), 1)
    rep["mass_g_solid_pla"] = round(float(man.volume()) * 1.24e-3, 1)

    # ---- tongue profile
    y_tip = float(lo[1])
    prof = []
    for d in (0.3, 0.6, 1.0, 2.0, 3.0, 5.0, 8.0, 10.0, 12.0):
        P = section_y(man, y_tip + d)
        thick = chord(P, 0.0, 0, 1)                  # z extent at x = 0
        width = chord(P, 0.2, 1, 0)                  # x extent at z = 0.2
        prof.append(dict(from_tip_mm=d,
                         thickness_mm=round(thick[1] - thick[0], 3) if thick else None,
                         design_mm=round(BR.TIP_T + BR.SLOPE * d, 3),
                         width_mm=round(width[1] - width[0], 3) if width else None))
    rep["tongue_profile"] = prof
    rep["tongue_tip_y_mm"] = round(y_tip, 3)
    rep["tongue_length_from_cup_mm"] = round(BR.CUP_B_Y - y_tip, 2)

    # ---- key-ring hole
    hole = {}
    for z in (0.05, 0.3, 1.0, 3.0, 6.0):
        P = polys(man.slice(z))
        inner = [p for p in P if area(p) < 0 and abs(p[:, 1].mean() - BR.HOLE_Y) < 3 and abs(p[:, 0].mean()) < 3]
        if not inner:
            continue
        p = inner[0]
        dia = 2 * np.sqrt(abs(area(p)) / np.pi)
        top = chord(P, 0.0, 0, 1)                    # y extent of material at x = 0
        hole[f"z{z}"] = dict(diameter_mm=round(float(dia), 3),
                             wall_to_top_mm=round(top[1] - float(p[:, 1].max()), 3) if top else None)
    rep["hole"] = hole

    # ---- downward-facing area above the bed (needs support if large)
    tri = V[F]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    a = 0.5 * np.linalg.norm(n, axis=1)
    nz = n[:, 2] / np.maximum(2 * a, 1e-30)
    above = tri[:, :, 2].min(axis=1) > 0.2
    for ang, lim in (("over_45deg", -0.7071), ("over_60deg", -0.866)):
        sel = above & (nz < lim)
        rep[f"overhang_area_mm2_{ang}"] = round(float(a[sel].sum()), 2)
        rep[f"overhang_max_z_extent_mm_{ang}"] = round(float(np.ptp(tri[sel][:, :, 2]) if sel.any() else 0), 2)
    rep["bed_area_mm2"] = round(float(a[(np.abs(tri[:, :, 2]).max(axis=1) < 1e-6)].sum()), 1)
    out = json.dumps(rep, indent=1)
    print(out)
    if len(sys.argv) > 2:
        open(sys.argv[2], "w").write(out)


if __name__ == "__main__":
    main()
