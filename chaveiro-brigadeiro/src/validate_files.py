"""
Independent checks of the delivered files (reads them back from disk).

  * STL  : binary layout, triangle count, watertight, winding, volume, shells,
           self-intersections (pymeshlab), admesh report
  * 3MF  : lib3mf strict-mode read (warnings), every mesh object manifold and
           oriented, materials, components, build item, thumbnail; volume of
           the parts equals the STL volume
  * GLB  : glTF validation by loading with trimesh
  * USDZ : opened with the USD library

usage: python3 validate_files.py STL 3MF GLB USDZ [report.json]
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import zipfile

import lib3mf
import numpy as np
import pymeshlab
import trimesh


def stl_check(path):
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[80:84])[0]
    ok_size = len(raw) == 84 + 50 * n
    m = trimesh.load(path, file_type="stl", process=True)
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=np.asarray(m.vertices), face_matrix=np.asarray(m.faces, dtype=np.int32)))
    topo = ms.get_topological_measures()
    ms.compute_selection_by_self_intersections_per_face()
    si = ms.current_mesh().selected_face_number()
    rep = dict(file=os.path.basename(path), bytes=len(raw), header_starts_with_solid=raw[:5].lower() == b"solid",
               triangles=n, size_consistent=ok_size, watertight=bool(m.is_watertight),
               winding=bool(m.is_winding_consistent), volume_mm3=round(float(m.volume), 3),
               bbox_mm=[[round(float(x), 3) for x in m.bounds[0]], [round(float(x), 3) for x in m.bounds[1]]],
               shells=int(topo["connected_components_number"]), non_manifold_edges=int(topo["non_two_manifold_edges"]),
               boundary_edges=int(topo["boundary_edges"]), self_intersecting_faces=int(si))
    try:
        r = subprocess.run(["admesh", path], capture_output=True, timeout=600)
        keep = [ln.strip() for ln in r.stdout.decode("utf-8", "replace").splitlines()
                if any(k in ln for k in ("Number of facets", "Number of parts", "Volume", "Degenerate", "Edges fixed",
                                         "Facets removed", "Facets added", "Facets reversed", "Backwards edges",
                                         "Normals fixed"))]
        rep["admesh"] = keep
    except Exception as e:  # admesh is optional
        rep["admesh"] = str(e)
    return rep, m


def threemf_check(path):
    w = lib3mf.get_wrapper()
    model = w.CreateModel()
    reader = model.QueryReader("3mf")
    reader.SetStrictModeActive(True)
    reader.ReadFromFile(path)
    warns = []
    for i in range(reader.GetWarningCount()):
        warns.append(reader.GetWarning(i))
    objs = []
    it = model.GetMeshObjects()
    while it.MoveNext():
        o = it.GetCurrentMeshObject()
        res_id, prop_id, has = o.GetObjectLevelProperty()
        pid, pindex = (int(res_id), int(prop_id)) if has else (None, None)
        objs.append(dict(name=o.GetName(), triangles=o.GetTriangleCount(), vertices=o.GetVertexCount(),
                         manifold_and_oriented=bool(o.IsManifoldAndOriented()), pid=pid, prop_id=pindex))
    mats = []
    mg = model.GetBaseMaterialGroups()
    while mg.MoveNext():
        g = mg.GetCurrentBaseMaterialGroup()
        for pid in g.GetAllPropertyIDs():
            c = g.GetDisplayColor(pid)
            mats.append(dict(name=g.GetName(pid), color="#%02X%02X%02X" % (c.Red, c.Green, c.Blue)))
    items = []
    bi = model.GetBuildItems()
    while bi.MoveNext():
        b = bi.GetCurrent()
        items.append(dict(object=b.GetObjectResourceID()))
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        bad = z.testzip()
    # trimesh: parts as a scene -> total volume
    sc = trimesh.load(path, file_type="3mf")
    geoms = list(sc.geometry.values()) if hasattr(sc, "geometry") else [sc]
    vol = sum(float(g.volume) for g in geoms)
    wt = all(bool(g.is_watertight) for g in geoms)
    rep = dict(file=os.path.basename(path), bytes=os.path.getsize(path), zip_entries=names, zip_crc_ok=bad is None,
               lib3mf_strict_warnings=warns, mesh_objects=objs, base_materials=mats, build_items=items,
               has_thumbnail=bool(model.HasPackageThumbnailAttachment()),
               parts_all_watertight_trimesh=wt, parts_volume_sum_mm3=round(vol, 3))
    return rep


def glb_check(path):
    sc = trimesh.load(path)
    g = list(sc.geometry.values())
    return dict(file=os.path.basename(path), bytes=os.path.getsize(path), meshes=len(g),
                triangles=int(sum(len(x.faces) for x in g)),
                materials=[getattr(x.visual.material, "name", None) for x in g],
                extent_m=[round(float(v), 5) for v in sc.extents])


def usdz_check(path):
    from pxr import Usd, UsdGeom
    st = Usd.Stage.Open(path)
    meshes = [p for p in st.Traverse() if p.IsA(UsdGeom.Mesh)]
    tri = sum(len(UsdGeom.Mesh(p).GetFaceVertexCountsAttr().Get()) for p in meshes)
    bb = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default"]).ComputeWorldBound(st.GetDefaultPrim()).ComputeAlignedRange()
    return dict(file=os.path.basename(path), bytes=os.path.getsize(path), meshes=len(meshes), triangles=int(tri),
                up_axis=str(UsdGeom.GetStageUpAxis(st)), meters_per_unit=UsdGeom.GetStageMetersPerUnit(st),
                size_units=[round(float(v), 3) for v in (bb.GetMax() - bb.GetMin())])


if __name__ == "__main__":
    stl, tmf, glb, usdz = sys.argv[1:5]
    out = sys.argv[5] if len(sys.argv) > 5 else None
    rs, m = stl_check(stl)
    r3 = threemf_check(tmf)
    r3["parts_vs_stl_volume_diff_mm3"] = round(r3["parts_volume_sum_mm3"] - rs["volume_mm3"], 4)
    rep = dict(stl=rs, threemf=r3, glb=glb_check(glb), usdz=usdz_check(usdz))
    txt = json.dumps(rep, indent=1, ensure_ascii=False)
    print(txt)
    if out:
        open(out, "w").write(txt)
