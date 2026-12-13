"""
Phone-friendly copies of the coloured model:
  * GLB  (glTF 2.0 binary) - Android Scene Viewer, web viewers, Windows 3D Viewer
  * USDZ                   - iPhone / iPad Quick Look (Files app, Safari, AR)

Each colour part keeps only its visible faces (the faces shared with a
neighbouring part inside the figure are dropped) and is decimated so the whole
model has about TARGET triangles.  Real size: the figure is ~3.4 cm tall.

usage: python3 export_mobile.py EXPORT_DIR OUT.glb OUT.usdz [target_triangles]
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pymeshlab
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import knight as KN  # noqa: E402
from sdfkit import F32  # noqa: E402

S = KN.SCALE_MM_PER_CM
Z_LIFT = KN.BASE_H * S
ORDER = ["steel", "gold", "cloak", "shield_paint", "leather", "stone"]
PBR = {   # metallic, roughness
    "steel": (1.0, 0.30), "gold": (1.0, 0.28), "leather": (0.0, 0.62),
    "cloak": (0.0, 0.78), "shield_paint": (0.0, 0.45), "stone": (0.0, 0.92),
}


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def eval_cells(node, P, cell=12.0):
    """Evaluate an SDF node on scattered points, binned so bbox culling works."""
    out = np.empty(len(P), dtype=F32)
    key = np.floor(P / cell).astype(np.int64)
    order = np.lexsort((key[:, 2], key[:, 1], key[:, 0]))
    ks = key[order]
    brk = np.r_[0, np.nonzero(np.any(np.diff(ks, axis=0) != 0, axis=1))[0] + 1, len(P)]
    for a, b in zip(brk[:-1], brk[1:]):
        idx = order[a:b]
        Q = P[idx].astype(F32)
        out[idx] = node.ev(Q, Q.min(axis=0), Q.max(axis=0))
    return out


def outer_faces(body, V, F):
    """True for faces on the outside of the figure (not internal part interfaces)."""
    tri = V[F]
    c = tri.mean(axis=1)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    probe = c + n * 0.03                      # 30 microns outside the face
    q = probe.copy()
    q[:, 2] -= Z_LIFT
    q /= S                                    # back to model centimetres
    return eval_cells(body, q) > 0


def decimate_open(V, F, target):
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=V, face_matrix=F.astype(np.int32)), "m")
    if len(F) > target:
        ms.meshing_decimation_quadric_edge_collapse(
            targetfacenum=int(target), qualitythr=0.5, preserveboundary=True, boundaryweight=3.0,
            preservenormal=True, preservetopology=False, optimalplacement=True, planarquadric=True,
            autoclean=True)
    m = ms.current_mesh()
    return m.vertex_matrix().astype(np.float64), m.face_matrix().astype(np.int64)


def build_visible_parts(exp_dir, target):
    body, _, _ = KN.build()
    parts = {}
    for p in ORDER:
        fp = os.path.join(exp_dir, f"part_{p}.npz")
        if not os.path.exists(fp):
            continue
        d = np.load(fp)
        V, F = d["v"].astype(np.float64), d["f"].astype(np.int64)
        keep = outer_faces(body, V, F)
        F = F[keep]
        used = np.unique(F)
        remap = -np.ones(len(V), np.int64)
        remap[used] = np.arange(len(used))
        parts[p] = (V[used], remap[F])
        print(f"[mobile] {p}: {keep.sum()} visible of {len(keep)} faces", flush=True)
    total = sum(len(f) for _, f in parts.values())
    out = {}
    for p, (V, F) in parts.items():
        t = max(400, int(target * len(F) / total))
        out[p] = decimate_open(V, F, t)
        print(f"[mobile] {p}: decimated to {len(out[p][1])}", flush=True)
    return out


def zup_mm_to_yup_m(V):
    """Z-up millimetres -> Y-up metres (glTF / USD convention), base centred."""
    W = np.empty_like(V)
    W[:, 0] = V[:, 0]
    W[:, 1] = V[:, 2]
    W[:, 2] = -V[:, 1]
    return W * 0.001


def write_glb(parts, path):
    scene = trimesh.Scene()
    for p, (V, F) in parts.items():
        m = trimesh.Trimesh(zup_mm_to_yup_m(V), F, process=False)
        m = trimesh.graph.smooth_shade(m, angle=np.radians(38))
        lin = srgb_to_linear(hex_rgb(KN.PART_INFO[p]["hex"]))
        met, rough = PBR[p]
        mat = trimesh.visual.material.PBRMaterial(
            name=p, baseColorFactor=[float(lin[0]), float(lin[1]), float(lin[2]), 1.0],
            metallicFactor=met, roughnessFactor=rough, doubleSided=False)
        m.visual = trimesh.visual.TextureVisuals(material=mat)
        scene.add_geometry(m, node_name=p, geom_name=p)
    data = scene.export(file_type="glb", include_normals=True)
    with open(path, "wb") as fh:
        fh.write(data)


def write_usdz(parts, path):
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, UsdUtils, Vt
    base = os.path.splitext(path)[0]
    usdc = base + "_tmp.usdc"
    stage = Usd.Stage.CreateNew(usdc)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(stage, 0.01)          # centimetres
    root = UsdGeom.Xform.Define(stage, "/CavaleiroDoSol")
    stage.SetDefaultPrim(root.GetPrim())
    for p, (V, F) in parts.items():
        m = trimesh.Trimesh(zup_mm_to_yup_m(V) * 100.0, F, process=False)
        m = trimesh.graph.smooth_shade(m, angle=np.radians(38))
        mesh = UsdGeom.Mesh.Define(stage, f"/CavaleiroDoSol/{p}")
        mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(m.vertices.astype(np.float32)))
        mesh.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(m.faces), 3, dtype=np.int32)))
        mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(m.faces.astype(np.int32).ravel()))
        mesh.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(m.vertex_normals.astype(np.float32)))
        mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
        mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
        mesh.CreateDoubleSidedAttr(False)
        lo, hi = m.bounds
        mesh.CreateExtentAttr([Gf.Vec3f(*map(float, lo)), Gf.Vec3f(*map(float, hi))])
        mat = UsdShade.Material.Define(stage, f"/CavaleiroDoSol/Looks/{p}")
        sh = UsdShade.Shader.Define(stage, f"/CavaleiroDoSol/Looks/{p}/PBR")
        sh.CreateIdAttr("UsdPreviewSurface")
        lin = srgb_to_linear(hex_rgb(KN.PART_INFO[p]["hex"]))
        met, rough = PBR[p]
        sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*map(float, lin)))
        sh.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(float(met))
        sh.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(float(rough))
        mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface")
        UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(mat)
    stage.GetRootLayer().Save()
    ok = UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(usdc), path)
    os.remove(usdc)
    if not ok:
        raise RuntimeError("usdz packaging failed")


if __name__ == "__main__":
    exp_dir, glb, usdz = sys.argv[1], sys.argv[2], sys.argv[3]
    target = int(sys.argv[4]) if len(sys.argv) > 4 else 260000
    parts = build_visible_parts(exp_dir, target)
    np.savez_compressed(os.path.join(exp_dir, "mobile_parts.npz"),
                        **{f"{p}_v": v.astype(np.float32) for p, (v, f) in parts.items()},
                        **{f"{p}_f": f.astype(np.int32) for p, (v, f) in parts.items()})
    write_glb(parts, glb)
    write_usdz(parts, usdz)
    print(f"GLB {os.path.getsize(glb) / 1e6:.1f} MB, USDZ {os.path.getsize(usdz) / 1e6:.1f} MB, "
          f"{sum(len(f) for _, f in parts.values())} triangles")
