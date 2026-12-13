"""
Final export of "Cavaleiro do Sol".

  1. mesh the solid at a fine voxel size (default 0.28 cm = 0.049 mm at
     print scale) and keep only the outer shell (drops enclosed air pockets)
  2. scale to millimetres, put the base bottom on z = 0
  3. decimate with quadric edge collapse (topology preserving) and check the
     deviation against the dense mesh (Hausdorff)
  4. validate: watertight, consistent winding, positive volume, manifold3d,
     no self-intersections
  5. colour parts: every colour region is meshed slightly dilated (so its
     surface crosses the figure surface instead of touching it) and the solid
     is split with exact booleans in priority order.  The parts partition the
     solid exactly: their union is the STL.

usage: python3 export.py OUTDIR [vox_cm] [target_faces]
writes OUTDIR/solid_mm.npz, OUTDIR/part_<name>.npz and OUTDIR/report.json
"""
from __future__ import annotations

import json
import os
import sys
import time

import manifold3d as mf
import numpy as np
import pymeshlab
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import knight as KN  # noqa: E402
import mesher as M  # noqa: E402
import sdfkit as K  # noqa: E402
from sdfkit import F32  # noqa: E402

S = KN.SCALE_MM_PER_CM
Z_LIFT = KN.BASE_H * S          # base bottom (z = -BASE_H cm) -> z = 0 mm


def log(*a):
    print(*a, flush=True)


def to_mm(V):
    W = V * S
    W[:, 2] += Z_LIFT
    return W


def largest_shell(V, F):
    m = trimesh.Trimesh(V, F, process=False)
    cc = trimesh.graph.connected_components(m.face_adjacency, nodes=np.arange(len(F)), min_len=1)
    cc = sorted(cc, key=len, reverse=True)
    keep = np.zeros(len(F), bool)
    keep[cc[0]] = True
    dropped = [len(c) for c in cc[1:]]
    F2 = F[keep]
    used = np.unique(F2)
    remap = -np.ones(len(V), np.int64)
    remap[used] = np.arange(len(used))
    return V[used], remap[F2], dropped


def decimate(V, F, target, quality=0.5):
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=V.astype(np.float64), face_matrix=F.astype(np.int32)), "m")
    ms.meshing_decimation_quadric_edge_collapse(
        targetfacenum=int(target), qualitythr=quality, preserveboundary=True, boundaryweight=1.0,
        preservenormal=True, preservetopology=True, optimalplacement=True, planarquadric=True,
        planarweight=0.002, qualityweight=False, autoclean=True)
    ms.meshing_remove_duplicate_vertices()
    ms.meshing_remove_null_faces()
    ms.meshing_remove_unreferenced_vertices()
    m = ms.current_mesh()
    return m.vertex_matrix().astype(np.float64), m.face_matrix().astype(np.int64)


def rebuild_bottom(V, F, tol=0.01):
    """Replace the flat underside of the base (z = 0) by a clean fan of
    triangles around its centre.  Quadric decimation can fold coplanar
    triangles over each other there (zero-area self-intersections)."""
    tri = V[F]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    # every horizontal face lying on the underside, folded (normal up) or not
    bottom = np.all(np.abs(tri[:, :, 2]) < tol, axis=1) & (np.abs(n[:, 2]) > 0.98)
    keep = F[~bottom]
    # boundary edges of what is left: directed edges without their twin
    e = np.concatenate([keep[:, [0, 1]], keep[:, [1, 2]], keep[:, [2, 0]]])
    key = e[:, 0] * (len(V) + 1) + e[:, 1]
    twin = e[:, 1] * (len(V) + 1) + e[:, 0]
    border = e[~np.isin(key, twin)]
    nxt = {int(a): int(b) for a, b in border}
    if len(nxt) != len(border):
        raise RuntimeError("bottom boundary is not a simple loop")
    start = int(border[0, 0])
    loop = [start]
    while True:
        b = nxt[loop[-1]]
        if b == start:
            break
        loop.append(b)
    if len(loop) != len(border):
        raise RuntimeError(f"bottom boundary has several loops ({len(loop)} of {len(border)} edges)")
    ring = V[loop]
    if np.abs(ring[:, 2]).max() > tol:
        raise RuntimeError("bottom boundary is not planar")
    c = np.array([ring[:, 0].mean(), ring[:, 1].mean(), 0.0])
    ci = len(V)
    V2 = np.vstack([V, c[None, :]])
    V2[loop, 2] = 0.0
    a = np.array(loop)
    b = np.roll(a, -1)
    fan = np.stack([b, a, np.full(len(a), ci)], axis=1)      # reversed border edges -> normals down
    F2 = np.vstack([keep, fan])
    used = np.unique(F2)
    remap = -np.ones(len(V2), np.int64)
    remap[used] = np.arange(len(used))
    return V2[used], remap[F2], int(bottom.sum()), len(loop)


def hausdorff(Va, Fa, Vb, Fb):
    """max / mean distance from mesh b (sampled) to mesh a, in mesh units."""
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=Va, face_matrix=Fa.astype(np.int32)), "a")
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=Vb, face_matrix=Fb.astype(np.int32)), "b")
    r = ms.get_hausdorff_distance(sampledmesh=1, targetmesh=0, samplevert=True, sampleface=True,
                                  samplenum=max(200000, len(Fb)))
    return dict(max=float(r["max"]), mean=float(r["mean"]), rms=float(r["RMS"]))


def self_intersections(V, F):
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=V, face_matrix=F.astype(np.int32)), "m")
    ms.compute_selection_by_self_intersections_per_face()
    return int(ms.current_mesh().selected_face_number())


def topo(V, F):
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=V, face_matrix=F.astype(np.int32)), "m")
    t = ms.get_topological_measures()
    return {k: (int(v) if isinstance(v, (int, np.integer)) else v) for k, v in t.items()}


def check_mesh(V, F, name, si=True):
    m = trimesh.Trimesh(V, F, process=False)
    rep = dict(name=name, faces=int(len(F)), vertices=int(len(V)),
               watertight=bool(m.is_watertight), winding=bool(m.is_winding_consistent),
               volume_mm3=float(m.volume), area_mm2=float(m.area),
               bbox_min=[round(float(x), 4) for x in m.bounds[0]],
               bbox_max=[round(float(x), 4) for x in m.bounds[1]])
    man = mf.Manifold(mf.Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
    rep["manifold3d_status"] = str(man.status())
    rep["genus"] = int(man.genus())
    t = topo(V, F)
    rep["non_manifold_edges"] = t.get("non_two_manifold_edges")
    rep["non_manifold_vertices"] = t.get("non_two_manifold_vertices")
    rep["boundary_edges"] = t.get("boundary_edges")
    rep["shells"] = t.get("connected_components_number")
    if si:
        rep["self_intersecting_faces"] = self_intersections(V, F)
    return rep


def to_manifold(V, F):
    man = mf.Manifold(mf.Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
    if man.status() != mf.Error.NoError:
        raise RuntimeError(f"manifold3d rejected mesh: {man.status()}")
    return man


def from_manifold(man):
    m = man.to_mesh()
    V = np.asarray(m.vert_properties, dtype=np.float64)[:, :3]
    F = np.asarray(m.tri_verts, dtype=np.int64)
    return V, F


def clean_part(man, eps=1e-3, min_vol=1e-5):
    """Merge boolean slivers (surface tolerance eps mm, i.e. 1 micron) and drop
    zero-volume shells left where two cutting surfaces nearly touch."""
    man = man.simplify(eps)
    comps = man.decompose()
    keep = [c for c in comps if c.volume() > min_vol]
    out = mf.Manifold.batch_boolean(keep, mf.OpType.Add) if len(keep) > 1 else keep[0]
    return out, len(comps) - len(keep)


def finish_parts(part_meshes, rs, out, report, t0):
    total = 0.0
    report["parts"] = {}
    for p, man in part_meshes.items():
        man, dropped = clean_part(man)
        Vp, Fp = from_manifold(man)
        r = check_mesh(Vp, Fp, p, si=False)
        r["label"] = KN.PART_INFO[p]["label"]
        r["dropped_sliver_shells"] = dropped
        report["parts"][p] = r
        total += r["volume_mm3"]
        np.savez_compressed(os.path.join(out, f"part_{p}.npz"), v=Vp.astype(np.float64), f=Fp.astype(np.int32))
        log(f"[export] {p}: {len(Fp)} tris after cleanup, {dropped} sliver shells dropped, {r['shells']} shells")
    report["parts_volume_sum_mm3"] = total
    report["solid_volume_mm3"] = rs["volume_mm3"]
    report["partition_volume_error_mm3"] = total - rs["volume_mm3"]
    report["seconds"] = round(time.time() - t0, 1)
    json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=1)
    log(f"[export] parts volume sum {total:.4f} vs solid {rs['volume_mm3']:.4f} mm3; done in {report['seconds']}s")


def main():
    out = sys.argv[1]
    vox = float(sys.argv[2]) if len(sys.argv) > 2 else 0.28
    target = int(sys.argv[3]) if len(sys.argv) > 3 else 650000
    rvox = 0.32
    delta = 0.5          # cm: dilation of colour regions (0.09 mm at print scale)
    os.makedirs(out, exist_ok=True)
    report = dict(vox_cm=vox, vox_mm=vox * S, target_faces=target, region_vox_cm=rvox, region_dilation_cm=delta)
    t0 = time.time()

    body, parts, info = KN.build()
    resume = os.path.exists(os.path.join(out, "solid_mm.npz")) and os.path.exists(os.path.join(out, "solid_report.json"))

    # ------------------------------------------------------------ solid
    def solid_fn(P, lo, hi):
        return {"solid": body.ev(P, lo, hi)}

    if resume:
        d = np.load(os.path.join(out, "solid_mm.npz"))
        Vs, Fs = d["v"].astype(np.float64), d["f"].astype(np.int64)
        report.update(json.load(open(os.path.join(out, "solid_report.json"))))
        rs = report["solid"]
        log("[export] reusing", os.path.join(out, "solid_mm.npz"))
    else:
        Vs, Fs, rs = mesh_solid(body, solid_fn, vox, target, out, report, t0)
    regions_and_parts(body, parts, Vs, Fs, rs, out, report, t0, delta, rvox)


def mesh_solid(body, solid_fn, vox, target, out, report, t0):
    res = M.mesh_fields(solid_fn, ["solid"], body.lo, body.hi, vox, B=36, workers=4)
    V, F = res["solid"]
    log(f"[export] dense solid {len(F)} faces  ({time.time() - t0:.0f}s)")
    V, F, dropped = largest_shell(V, F)
    report["dense_faces"] = int(len(F))
    report["dropped_inner_shells"] = dict(count=len(dropped), faces=int(sum(dropped)))
    Vd = to_mm(V)
    Fd = F
    np.savez_compressed(os.path.join(out, "dense_mm.npz"), v=Vd.astype(np.float32), f=Fd.astype(np.int32))

    Vs, Fs = decimate(Vd, Fd, target)
    log(f"[export] decimated to {len(Fs)} faces  ({time.time() - t0:.0f}s)")
    Vs, Fs, nb, nring = rebuild_bottom(Vs, Fs)
    log(f"[export] underside rebuilt: {nb} faces -> fan of {nring}")
    report["hausdorff_mm"] = hausdorff(Vd, Fd, Vs, Fs)
    log("[export] hausdorff (mm)", report["hausdorff_mm"])
    rs = check_mesh(Vs, Fs, "solid")
    report["solid"] = rs
    log("[export] solid check", json.dumps(rs))
    if not (rs["watertight"] and rs["winding"] and rs["volume_mm3"] > 0 and rs["manifold3d_status"] == str(mf.Error.NoError)
            and rs["self_intersecting_faces"] == 0 and rs["non_manifold_edges"] == 0 and rs["shells"] == 1):
        raise SystemExit("solid failed validation")
    np.savez_compressed(os.path.join(out, "solid_mm.npz"), v=Vs.astype(np.float64), f=Fs.astype(np.int32))
    json.dump({k: report[k] for k in ("dense_faces", "dropped_inner_shells", "hausdorff_mm", "solid")},
              open(os.path.join(out, "solid_report.json"), "w"), indent=1)
    return Vs, Fs, rs


def regions_and_parts(body, parts, Vs, Fs, rs, out, report, t0, delta, rvox):
    # ------------------------------------------------------------ colour regions
    regs = KN.regions(parts)
    names = [p for p in KN.PART_ORDER if p in regs and p != "steel"]

    # Bounding-box culling is only exact for the zero level set plus the
    # smooth-blend radius; the dilated level set needs a wider culling box so
    # that neighbouring blocks always see the same primitives.
    cull = delta + 3.0

    def reg_fn(P, lo, hi):
        o = {}
        for p in names:
            r = regs[p]
            if r.touches(lo, hi, cull):
                o[p] = r.ev(P, lo - cull, hi + cull) - F32(delta)
            else:
                o[p] = np.full(len(P), K.BIG, dtype=F32)
        return o

    lo, hi = body.lo - 2 * delta, body.hi + 2 * delta
    rres = M.mesh_fields(reg_fn, names, lo, hi, rvox, B=36, workers=4)
    log(f"[export] region meshes  ({time.time() - t0:.0f}s)")
    solid = to_manifold(Vs, Fs)
    rest = solid
    part_meshes = {}
    report["parts"] = {}
    for p in names:
        Vr, Fr = rres[p]
        Vr = to_mm(Vr)
        R = to_manifold(Vr, Fr)          # marching-cubes output: closed 2-manifold
        piece = rest ^ R
        rest = rest - R
        part_meshes[p] = piece
        log(f"[export] part {p}: region {len(Fr)} f -> part {piece.num_tri()} tris, vol {piece.volume():.3f} mm3")
    part_meshes["steel"] = rest
    log(f"[export] part steel: {rest.num_tri()} tris, vol {rest.volume():.3f} mm3")

    finish_parts(part_meshes, rs, out, report, t0)


if __name__ == "__main__":
    main()
