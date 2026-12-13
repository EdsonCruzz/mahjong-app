"""
Quick preview pipeline: mesh the model (solid + colour parts) at a given
voxel size and render it with Blender Cycles.

usage: python3 preview.py OUTDIR VOXEL_CM [painted|resin|both] [views]
"""
import json
import os
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import knight as KN  # noqa: E402
import mesher as M  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def mesh_all(vox, parts_too=True):
    body, parts, info = KN.build()
    fn, names = KN.make_fields(body, parts)
    if not parts_too:
        names = ["solid"]
    res = M.mesh_fields(fn, names, body.lo, body.hi, vox, B=32, workers=4)
    return res, info


def save_npz(res, outdir):
    os.makedirs(outdir, exist_ok=True)
    paths = {}
    s = KN.SCALE_MM_PER_CM
    for nm, (V, F) in res.items():
        if len(F) == 0:
            continue
        p = os.path.join(outdir, f"{nm}.npz")
        np.savez(p, v=(V * s).astype(np.float32), f=F.astype(np.int32))
        paths[nm] = p
    return paths


def render(paths, outdir, mode, views, res=(760, 940), samples=40, prefix="view"):
    parts = []
    if mode == "resin":
        parts.append(dict(name="solid", npz=paths["solid"], color=[0.5, 0.5, 0.5], kind="resin"))
    else:
        for nm, p in paths.items():
            if nm == "solid":
                continue
            info = KN.PART_INFO[nm]
            parts.append(dict(name=nm, npz=p, color=list(info["color"]), kind=info["kind"]))
    vlist = []
    for i, (az, el) in enumerate(views):
        vlist.append(dict(az=az, el=el, out=os.path.join(outdir, f"{prefix}_{mode}_{i}.png"), lens=90, fill=0.82))
    man = dict(parts=parts, views=vlist, res=list(res), samples=samples, mode=mode)
    mp = os.path.join(outdir, f"manifest_{mode}.json")
    json.dump(man, open(mp, "w"))
    t0 = time.time()
    r = subprocess.run(["blender", "-b", "-noaudio", "-P", os.path.join(HERE, "render_blender.py"), "--", mp],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit("blender failed")
    print(f"[render] {mode} {len(vlist)} views in {time.time() - t0:.1f}s")
    return [v["out"] for v in vlist]


if __name__ == "__main__":
    outdir = sys.argv[1]
    vox = float(sys.argv[2])
    mode = sys.argv[3] if len(sys.argv) > 3 else "both"
    views = [(-32, 12), (35, 10), (180, 12)]
    if len(sys.argv) > 4:
        views = json.loads(sys.argv[4])
    res, info = mesh_all(vox, parts_too=(mode != "resin"))
    paths = save_npz(res, outdir)
    if mode in ("resin", "both"):
        render(paths, outdir, "resin", views)
    if mode in ("painted", "both"):
        render(paths, outdir, "painted", views)
