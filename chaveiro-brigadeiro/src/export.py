"""
Export of the brigadeiro keychain (tab opener).

  1. mesh the solid (it reaches 0.4 mm below the cut plane) at a fine voxel
     size and keep only the outer shell (drops enclosed air pockets)
  2. decimate with quadric edge collapse (topology preserving)
  3. cut exactly at z = 0 with manifold3d: the cut face, which lies on the
     print bed, is one exact plane with a clean triangulation; any faces the
     decimation folded through each other (a few, on the key-ring hole wall)
     are removed with a small ring around them and the holes are refilled
  4. validate: watertight, consistent winding, positive volume, manifold3d,
     no self-intersections, one shell; deviation against the dense mesh
  5. colour parts: each colour region is meshed slightly dilated (so its
     surface crosses the outer surface instead of touching it) and the solid
     is split with exact booleans in priority order granulado > forminha >
     massa.  The parts partition the solid exactly: their union is the STL.

usage: python3 export.py OUTDIR [vox_mm] [target_faces] [region_vox_mm]
       target_faces 0 = no decimation (quick preview)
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
import brigadeiro as BR  # noqa: E402
import mesher as M  # noqa: E402
import sdfkit as K  # noqa: E402
from sdfkit import F32  # noqa: E402

# meshing box: whole keychain, from 0.6 mm below the cut plane
LO = np.array([-17.0, BR.Y_TIP - 1.0, BR.Z_MESH_MIN - 0.2])
HI = np.array([17.0, BR.CORE_B + 2.0, 17.0])


def log(*a):
    print(*a, flush=True)


def shells(V, F):
    m = trimesh.Trimesh(V, F, process=False)
    cc = trimesh.graph.connected_components(m.face_adjacency, nodes=np.arange(len(F)), min_len=1)
    return sorted(cc, key=len, reverse=True)


def keep_faces(V, F, keep):
    F2 = F[keep]
    used = np.unique(F2)
    remap = -np.ones(len(V), np.int64)
    remap[used] = np.arange(len(used))
    return V[used], remap[F2]


def largest_shell(V, F):
    cc = shells(V, F)
    keep = np.zeros(len(F), bool)
    keep[cc[0]] = True
    V2, F2 = keep_faces(V, F, keep)
    return V2, F2, [len(c) for c in cc[1:]]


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


def repair_self_intersections(V, F, rings=2, max_iter=4):
    """Delete self-intersecting faces plus `rings` rings of neighbours and refill
    the holes (ear cutting, refusing fills that would self-intersect).
    Returns the mesh and a log with one entry per pass."""
    passes = []
    for it in range(max_iter):
        ms = pymeshlab.MeshSet()
        ms.add_mesh(pymeshlab.Mesh(vertex_matrix=V.astype(np.float64), face_matrix=F.astype(np.int32)), "m")
        ms.compute_selection_by_self_intersections_per_face()
        n = int(ms.current_mesh().selected_face_number())
        if n == 0:
            break
        for _ in range(rings + it):
            ms.apply_selection_dilatation()
        nsel = int(ms.current_mesh().selected_face_number())
        ms.meshing_remove_selected_faces()
        ms.meshing_remove_unreferenced_vertices()
        ms.meshing_close_holes(maxholesize=4 * nsel + 30, selected=False, newfaceselected=False,
                               selfintersection=True)
        m = ms.current_mesh()
        V, F = m.vertex_matrix().astype(np.float64), m.face_matrix().astype(np.int64)
        passes.append(dict(self_intersecting_faces=n, faces_removed=nsel, faces_after=int(len(F))))
    return V, F, passes


def hausdorff(Va, Fa, Vb, Fb):
    """max / mean distance from mesh b (sampled) to mesh a, in mm."""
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


def cut_at_bed(V, F):
    """Keep z >= 0 (exact plane cut, manifold3d) and drop specks the cut may
    separate from the body (the tips of sprinkles that dip below the cut)."""
    man = to_manifold(V, F).trim_by_plane((0.0, 0.0, 1.0), 0.0)
    comps = sorted(man.decompose(), key=lambda c: c.volume(), reverse=True)
    specks = [c.volume() for c in comps[1:]]
    Vc, Fc = from_manifold(comps[0])
    on_plane = np.abs(Vc[:, 2]) < 1e-5
    Vc[on_plane, 2] = 0.0
    return Vc, Fc, specks


def clean_part(man, eps=1e-3, min_vol=1e-5):
    """Merge boolean slivers (tolerance 1 micron) and drop zero-volume shells
    left where two cutting surfaces nearly touch."""
    man = man.simplify(eps)
    comps = man.decompose()
    keep = [c for c in comps if c.volume() > min_vol]
    out = mf.Manifold.batch_boolean(keep, mf.OpType.Add) if len(keep) > 1 else keep[0]
    return out, len(comps) - len(keep)


def mesh_solid(solid, vox, target, out, report, t0):
    def solid_fn(P, lo, hi):
        return {"solid": solid.ev(P, lo, hi)}

    res = M.mesh_fields(solid_fn, ["solid"], LO, HI, vox, B=36, workers=4)
    V, F = res["solid"]
    log(f"[export] dense solid {len(F)} faces  ({time.time() - t0:.0f}s)")
    V, F, dropped = largest_shell(V, F)
    report["dense_faces"] = int(len(F))
    report["dropped_inner_shells"] = dict(count=len(dropped), faces=int(sum(dropped)))
    Vd, Fd, _ = cut_at_bed(V, F)
    np.savez_compressed(os.path.join(out, "dense_mm.npz"), v=Vd.astype(np.float32), f=Fd.astype(np.int32))
    if target and len(F) > target:
        V, F = decimate(V, F, target)
        log(f"[export] decimated to {len(F)} faces  ({time.time() - t0:.0f}s)")
    Vs, Fs, specks = cut_at_bed(V, F)
    report["cut_specks_dropped"] = dict(count=len(specks), volume_mm3=float(sum(specks)))
    log(f"[export] cut at z=0: {len(Fs)} faces, {len(specks)} specks dropped ({sum(specks):.2e} mm3)")
    Vs, Fs, passes = repair_self_intersections(Vs, Fs)
    report["self_intersection_repair"] = passes
    if passes:
        log("[export] self-intersection repair", passes)
    if target:
        report["hausdorff_mm"] = hausdorff(Vd, Fd, Vs, Fs)
        log("[export] hausdorff (mm)", report["hausdorff_mm"])
    rs = check_mesh(Vs, Fs, "solid")
    report["solid"] = rs
    log("[export] solid check", json.dumps(rs))
    if not (rs["watertight"] and rs["winding"] and rs["volume_mm3"] > 0
            and rs["manifold3d_status"] == str(mf.Error.NoError)
            and rs["self_intersecting_faces"] == 0 and rs["non_manifold_edges"] == 0 and rs["shells"] == 1):
        raise SystemExit("solid failed validation")
    np.savez_compressed(os.path.join(out, "solid_mm.npz"), v=Vs.astype(np.float64), f=Fs.astype(np.int32))
    json.dump({k: report[k] for k in report if k in ("dense_faces", "dropped_inner_shells", "hausdorff_mm",
                                                     "cut_specks_dropped", "self_intersection_repair",
                                                     "solid")},
              open(os.path.join(out, "solid_report.json"), "w"), indent=1)
    return Vs, Fs, rs


def regions_and_parts(parts, Vs, Fs, rs, out, report, t0, delta, rvox, rtarget):
    regs = BR.regions(parts)
    names = [p for p in BR.PART_ORDER if p in regs]
    cull = delta + 2.0

    def reg_fn(P, lo, hi):
        o = {}
        for p in names:
            r = regs[p]
            if r.touches(lo, hi, cull):
                o[p] = r.ev(P, lo - cull, hi + cull) - F32(delta)
            else:
                o[p] = np.full(len(P), K.BIG, dtype=F32)
        return o

    rres = M.mesh_fields(reg_fn, names, LO - 2 * delta, HI + 2 * delta, rvox, B=36, workers=4)
    log(f"[export] region meshes  ({time.time() - t0:.0f}s)")
    solid = to_manifold(Vs, Fs)
    rest = solid
    part_meshes = {}
    report["region_faces"] = {}
    for p in names:
        Vr, Fr = rres[p]
        Vr, Fr, dropped = largest_shell(Vr, Fr) if p == "forminha" else (Vr, Fr, [])
        tgt = rtarget.get(p, 0)
        if tgt and len(Fr) > tgt:
            Vr, Fr = decimate(Vr, Fr, tgt)
        report["region_faces"][p] = int(len(Fr))
        R = to_manifold(Vr, Fr)          # closed 2-manifold, or this raises
        piece = rest ^ R
        rest = rest - R
        part_meshes[p] = piece
        log(f"[export] part {p}: region {len(Fr)} f -> part {piece.num_tri()} tris, vol {piece.volume():.3f} mm3")
    part_meshes["massa"] = rest
    log(f"[export] part massa: {rest.num_tri()} tris, vol {rest.volume():.3f} mm3")

    total = 0.0
    report["parts"] = {}
    for p in BR.PART_ORDER:
        man, dropped = clean_part(part_meshes[p])
        Vp, Fp = from_manifold(man)
        r = check_mesh(Vp, Fp, p, si=False)
        r["label"] = BR.PART_INFO[p]["label"]
        r["dropped_sliver_shells"] = dropped
        report["parts"][p] = r
        total += r["volume_mm3"]
        np.savez_compressed(os.path.join(out, f"part_{p}.npz"), v=Vp.astype(np.float64), f=Fp.astype(np.int32))
        log(f"[export] {p}: {len(Fp)} tris, {dropped} sliver shells dropped, {r['shells']} shells, "
            f"watertight {r['watertight']}")
    report["parts_volume_sum_mm3"] = total
    report["solid_volume_mm3"] = rs["volume_mm3"]
    report["partition_volume_error_mm3"] = total - rs["volume_mm3"]
    report["seconds"] = round(time.time() - t0, 1)
    json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=1)
    log(f"[export] parts volume sum {total:.4f} vs solid {rs['volume_mm3']:.4f} mm3; done in {report['seconds']}s")


def main():
    out = sys.argv[1]
    vox = float(sys.argv[2]) if len(sys.argv) > 2 else 0.05
    target = int(sys.argv[3]) if len(sys.argv) > 3 else 800000
    rvox = float(sys.argv[4]) if len(sys.argv) > 4 else 0.08
    delta = 0.06                         # mm: dilation of the colour regions
    rtarget = {"granulado": 450000, "forminha": 150000} if target else {}
    os.makedirs(out, exist_ok=True)
    report = dict(vox_mm=vox, target_faces=target, region_vox_mm=rvox, region_dilation_mm=delta)
    t0 = time.time()
    solid, parts, info = BR.build()
    report["model"] = info
    log(f"[export] model: {info}")
    resume = all(os.path.exists(os.path.join(out, f)) for f in ("solid_mm.npz", "solid_report.json"))
    if resume:
        d = np.load(os.path.join(out, "solid_mm.npz"))
        Vs, Fs = d["v"].astype(np.float64), d["f"].astype(np.int64)
        report.update(json.load(open(os.path.join(out, "solid_report.json"))))
        rs = report["solid"]
        log("[export] reusing", os.path.join(out, "solid_mm.npz"))
    else:
        Vs, Fs, rs = mesh_solid(solid, vox, target, out, report, t0)
    regions_and_parts(parts, Vs, Fs, rs, out, report, t0, delta, rvox, rtarget)


if __name__ == "__main__":
    main()
