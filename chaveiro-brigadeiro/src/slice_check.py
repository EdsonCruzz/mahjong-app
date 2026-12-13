"""
FDM slicing check (the keychain is a lever: print it in PETG or PLA).

1. Slices the STL with PrusaSlicer (0.4 mm nozzle, 0.2 mm layers, 3 perimeters,
   20 % gyroid infill, NO supports) and reads the G-code back.
2. Compares every layer with the mesh section at mid-layer height: the outer
   0.9 mm band of each section (walls, the opener tip, the sprinkle bumps) must
   be covered by the extrusions (each segment widened to its ;WIDTH:).
   PrusaSlicer finishes without error even when it drops features thinner than
   one extrusion, so this is the check that the tip and the sprinkles print.
3. Optionally slices the 3MF on a 3-extruder printer and counts tool changes,
   which shows that the painted colours are read.

usage: python3 slice_check.py STL OUTDIR [3MF]
writes OUTDIR/teste_0.4mm.gcode, OUTDIR/fatiamento.json, OUTDIR/fatiamento_camadas.png
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

import manifold3d as mf
import matplotlib
import numpy as np
import shapely
import trimesh
from shapely.geometry import Polygon

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brigadeiro as BR  # noqa: E402

CENTER = (100.0, 100.0)
SKIP_TYPES = {None, "Skirt/Brim", "Skirt", "Brim", "Wipe tower", "Custom"}
BAND = 0.9          # mm: outer band of each section that perimeters must cover
COMMON = ["--nozzle-diameter", "0.4", "--layer-height", "0.2", "--first-layer-height", "0.2",
          "--perimeters", "3", "--top-solid-layers", "5", "--bottom-solid-layers", "4",
          "--fill-density", "20%", "--fill-pattern", "gyroid", "--filament-diameter", "1.75",
          "--filament-type", "PETG", "--temperature", "240", "--first-layer-temperature", "240",
          "--bed-temperature", "80", "--first-layer-bed-temperature", "80"]


def run_slicer(args, src, out):
    cmd = ["prusa-slicer", "--export-gcode", *args, "--center", f"{CENTER[0]:g},{CENTER[1]:g}",
           "--output", out, src]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-6:]


def parse_gcode(path):
    """extrusion segments per layer top z: (x0, y0, x1, y1, width, type)"""
    layers, stats = {}, {"arcs": 0, "tools": set(), "tool_changes": 0}
    x = y = z = 0.0
    e = 0.0
    rel = False
    width, typ = 0.45, None
    tool = None
    tail = {}
    for line in open(path):
        if line[0] == ";":
            if line.startswith(";TYPE:"):
                typ = line[6:].strip()
            elif line.startswith(";WIDTH:"):
                width = float(line[7:])
            elif line.startswith("; estimated printing time (normal mode)") or line.startswith("; filament used ["):
                k, v = line[2:].split("=", 1)
                tail[k.strip()] = v.strip()
            continue
        code = line.split(";", 1)[0].split()
        if not code:
            continue
        c = code[0]
        if c == "M83":
            rel = True
        elif c == "M82":
            rel = False
        elif c == "G92":
            for p in code[1:]:
                if p[0] == "E":
                    e = float(p[1:])
        elif c in ("G2", "G3"):
            stats["arcs"] += 1
        elif re.fullmatch(r"T\d+", c):
            if tool is not None and c != tool:
                stats["tool_changes"] += 1
            tool = c
            stats["tools"].add(c)
        elif c in ("G0", "G1"):
            nx, ny, nz, ne = x, y, z, None
            for p in code[1:]:
                k, v = p[0], p[1:]
                if k == "X":
                    nx = float(v)
                elif k == "Y":
                    ny = float(v)
                elif k == "Z":
                    nz = float(v)
                elif k == "E":
                    ne = float(v)
            de = 0.0
            if ne is not None:
                de = ne if rel else ne - e
                if not rel:
                    e = ne
            if de > 1e-7 and (nx != x or ny != y):
                stats.setdefault("types", set()).add(typ)
                if typ not in SKIP_TYPES:
                    layers.setdefault(round(nz, 3), []).append((x, y, nx, ny, width, typ))
            x, y, z = nx, ny, nz
    stats["tools"] = sorted(stats["tools"])
    stats["types"] = sorted(t for t in stats.get("types", ()) if t)
    return layers, stats, tail


def section(man, z):
    rings = [np.asarray(p) for p in man.slice(z).to_polygons() if len(p) >= 3]
    geom = Polygon()
    for r in sorted(rings, key=lambda r: -abs(Polygon(r).area)):
        geom = geom.symmetric_difference(shapely.make_valid(Polygon(r)))
    return geom


def main():
    stl, out = sys.argv[1:3]
    tmf = sys.argv[3] if len(sys.argv) > 3 else None
    os.makedirs(out, exist_ok=True)
    m = trimesh.load(stl, file_type="stl", process=True)
    man = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                              tri_verts=np.asarray(m.faces, np.uint32)))
    lo, hi = m.bounds
    cxy = 0.5 * (lo[:2] + hi[:2])
    shift = cxy - np.array(CENTER)          # model = gcode + shift
    gpath = os.path.join(out, "teste_0.4mm.gcode")
    rc, msg = run_slicer(COMMON, stl, gpath)
    rep = {"prusaslicer": subprocess.run(["prusa-slicer", "--help"], capture_output=True, text=True)
           .stdout.splitlines()[0].strip(),
           "settings": "bico 0,4 mm, camadas 0,2 mm, 3 perímetros, 5 topo / 4 base, gyroid 20 %, PETG, sem suporte",
           "exit_code": rc, "slicer_output_tail": msg}
    if rc != 0:
        print(json.dumps(rep, indent=1, ensure_ascii=False))
        raise SystemExit("slicing failed")
    layers, stats, tail = parse_gcode(gpath)
    rep.update({k: v for k, v in tail.items()})
    rep["arc_moves"] = stats["arcs"]
    rep["extrusion_types"] = stats["types"]
    rep["support_material_extruded"] = any("Support" in t for t in stats["types"])
    zs = sorted(layers)
    rep["layers"] = len(zs)
    rep["top_layer_z_mm"] = zs[-1]

    per, misses = [], []
    keep = {}
    tip_rows = []
    for zt in zs:
        zm = round(zt - 0.1, 3)
        sec = section(man, zm)
        if sec.is_empty:
            continue
        seg = np.array([s[:5] for s in layers[zt]], float)
        seg[:, [0, 2]] += shift[0]
        seg[:, [1, 3]] += shift[1]
        lines = shapely.linestrings(np.stack([seg[:, [0, 1]], seg[:, [2, 3]]], axis=1))
        ext = shapely.union_all(shapely.buffer(lines, seg[:, 4] / 2, quad_segs=4))
        band = sec.difference(sec.buffer(-BAND))
        cov = band.intersection(ext).area / max(band.area, 1e-9)
        miss = band.difference(ext.buffer(0.03))
        blobs = [g for g in getattr(miss, "geoms", [miss]) if not g.is_empty and g.area > 0.02]
        for g in blobs:
            c = g.centroid
            misses.append(dict(z_mm=zt, area_mm2=round(g.area, 3), x=round(c.x, 2), y=round(c.y, 2),
                               where="ponta" if c.y < BR.Y_TIP + 6 else "corpo"))
        per.append(dict(z_mm=zt, band_mm2=round(band.area, 2), coverage=round(cov, 4),
                        missed_mm2=round(sum(g.area for g in blobs), 3)))
        if zt <= 1.2:   # opener tip: how close to the very tip do the extrusions reach
            ymin_model = sec.bounds[1]
            ends = np.concatenate([seg[:, [0, 1, 4]], seg[:, [2, 3, 4]]])
            ymin_ext = float((ends[:, 1] - ends[:, 2] / 2).min())
            tip_rows.append(dict(z_mm=zt, model_tip_y=round(ymin_model, 3), extruded_tip_y=round(ymin_ext, 3),
                                 gap_mm=round(ymin_ext - ymin_model, 3),
                                 tongue_tip_coverage=round(band.intersection(ext).intersection(
                                     shapely.box(-20, BR.Y_TIP - 1, 20, BR.Y_TIP + 6)).area / max(
                                     band.intersection(shapely.box(-20, BR.Y_TIP - 1, 20, BR.Y_TIP + 6)).area,
                                     1e-9), 4)))
        keep[zt] = (sec, ext, miss)
    cov = np.array([p["coverage"] for p in per])
    rep["band_mm"] = BAND
    rep["band_coverage_min"] = float(cov.min())
    rep["band_coverage_mean"] = round(float(cov.mean()), 4)
    rep["worst_layers"] = sorted(per, key=lambda p: p["coverage"])[:5]
    rep["missed_blobs_over_0.02mm2"] = len(misses)
    rep["missed_area_total_mm2"] = round(sum(b["area_mm2"] for b in misses), 3)
    rep["largest_missed_blobs"] = sorted(misses, key=lambda b: -b["area_mm2"])[:8]
    rep["opener_tip"] = tip_rows

    # ---- figure: 4 layers, extruded area over the model section, misses in red
    worst = max(per, key=lambda p: p["missed_mm2"])["z_mm"]
    pick = [zs[0], 0.6, min(zs, key=lambda z: abs(z - 6.0)), worst]
    fig, axs = plt.subplots(1, 4, figsize=(16, 5.6), dpi=110)
    for ax, zt in zip(axs, pick):
        sec, ext, miss = keep[zt]
        for g in getattr(ext, "geoms", [ext]):
            ax.fill(*g.exterior.xy, color="#c8873f", lw=0)
            for h in g.interiors:
                ax.fill(*h.xy, color="white", lw=0)
        for g in getattr(sec, "geoms", [sec]):
            ax.plot(*g.exterior.xy, color="black", lw=0.6)
            for h in g.interiors:
                ax.plot(*h.xy, color="black", lw=0.6)
        for g in getattr(miss, "geoms", [miss]):
            if not g.is_empty and g.area > 0.02:
                ax.fill(*g.exterior.xy, color="red", lw=0)
        ax.set_aspect("equal")
        if zt == 0.6:
            ax.set_xlim(-8, 8)
            ax.set_ylim(BR.Y_TIP - 1, BR.Y_TIP + 13)
        ax.set_title(f"camada z = {zt:.1f} mm" + (" (ponta)" if zt == 0.6 else "")
                     + (" (pior camada)" if zt == worst else ""))
        ax.set_xticks([])
        ax.set_yticks([])
    fig.suptitle("Fatiamento PrusaSlicer 0,4 mm / 0,2 mm sem suporte: área extrudada (marrom) sobre o corte do "
                 "modelo (linha preta); falhas em vermelho")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "fatiamento_camadas.png"))

    if tmf:
        g3 = os.path.join(out, "teste_3cores.gcode")
        args3 = list(COMMON)          # same settings, one value per extruder
        for k in ("--nozzle-diameter", "--filament-diameter", "--temperature", "--first-layer-temperature"):
            i = args3.index(k)
            args3[i + 1] = ",".join([args3[i + 1]] * 3)
        rc3, msg3 = run_slicer(args3 + ["--wipe-tower", "--use-relative-e-distances"], tmf, g3)
        if rc3 == 0:
            l3, s3, t3 = parse_gcode(g3)
            rep3 = dict(exit_code=rc3, tools=s3["tools"], tool_changes=s3["tool_changes"],
                        estimated_time=t3.get("estimated printing time (normal mode)"))
        else:
            rep3 = dict(exit_code=rc3, slicer_output_tail=msg3)
        rep["threemf_3_extruders"] = rep3
    txt = json.dumps(rep, indent=1, ensure_ascii=False)
    print(txt)
    open(os.path.join(out, "fatiamento.json"), "w").write(txt)


if __name__ == "__main__":
    main()
