"""
Block-sparse marching cubes for sdfkit scenes.

* The grid is split into blocks of B voxels that overlap by one sample, so
  vertices on shared block faces are computed from identical samples and are
  bit-identical; merging them by exact coordinates gives a watertight mesh.
* Blocks far from every surface (|d(center)| > L*half_diagonal + pad) are
  skipped without sampling.
* Several "fields" (e.g. colour parts) can be meshed in one pass: the caller's
  ``fields_fn(P, lo, hi)`` returns a dict {name: values}.
"""
from __future__ import annotations

import math
import multiprocessing as mp
import time

import numpy as np
from skimage.measure import marching_cubes

import sdfkit as K

_G: dict = {}


def _block_list(n, B):
    jobs = []
    for i0 in range(0, n[0] - 1, B):
        for j0 in range(0, n[1] - 1, B):
            for k0 in range(0, n[2] - 1, B):
                jobs.append((i0, j0, k0))
    return jobs


def _process(jobs):
    fields_fn = _G["fields_fn"]
    names = _G["names"]
    lo0, vox, n, B, L = _G["lo"], _G["vox"], _G["n"], _G["B"], _G["L"]
    out = {nm: ([], []) for nm in names}
    nverts = {nm: 0 for nm in names}
    skipped = 0
    for (i0, j0, k0) in jobs:
        i1, j1, k1 = min(i0 + B, n[0] - 1), min(j0 + B, n[1] - 1), min(k0 + B, n[2] - 1)
        blo = lo0 + vox * np.array([i0, j0, k0], dtype=np.float64)
        bhi = lo0 + vox * np.array([i1, j1, k1], dtype=np.float64)
        c = 0.5 * (blo + bhi)
        half = 0.5 * float(np.linalg.norm(bhi - blo))
        dc = fields_fn(c[None, :].astype(np.float32), blo, bhi)
        thr = L * half + K.PAD
        if all(abs(float(dc[nm][0])) > thr for nm in names):
            skipped += 1
            continue
        xs = (lo0[0] + vox * np.arange(i0, i1 + 1)).astype(np.float32)
        ys = (lo0[1] + vox * np.arange(j0, j1 + 1)).astype(np.float32)
        zs = (lo0[2] + vox * np.arange(k0, k1 + 1)).astype(np.float32)
        X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
        P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
        F = fields_fn(P, blo, bhi)
        shape = X.shape
        for nm in names:
            f = F[nm].reshape(shape).astype(np.float32)
            fmin, fmax = float(f.min()), float(f.max())
            if fmin >= 0.0 or fmax <= 0.0:
                continue
            f = np.where(f == 0.0, np.float32(1e-7), f)
            v, fc, _, _ = marching_cubes(f, level=0.0, spacing=(1.0, 1.0, 1.0),
                                         gradient_direction="descent",
                                         allow_degenerate=True, method="lewiner")
            v = v.astype(np.float64) + np.array([i0, j0, k0], dtype=np.float64)
            out[nm][0].append(v)
            out[nm][1].append(fc.astype(np.int64) + nverts[nm])
            nverts[nm] += len(v)
    res = {}
    for nm in names:
        if out[nm][0]:
            res[nm] = (np.concatenate(out[nm][0]), np.concatenate(out[nm][1]))
        else:
            res[nm] = (np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64))
    return res, skipped


def mesh_fields(fields_fn, names, lo, hi, vox, B=40, L=1.6, workers=4, verbose=True):
    """Mesh one or more SDF fields over the box [lo, hi] with voxel size vox.

    Returns {name: (vertices (V,3) float64 world, faces (F,3) int64)}.
    """
    lo = np.asarray(lo, dtype=np.float64)
    hi = np.asarray(hi, dtype=np.float64)
    # shift the lattice by an irrational fraction of a voxel so that flat model
    # faces at 'round' coordinates never coincide with sample planes
    shift = np.array([0.3719, 0.4123, 0.3311]) * vox
    lo = np.floor(lo / vox) * vox - 2 * vox + shift
    hi = np.ceil(hi / vox) * vox + 2 * vox + shift
    n = (np.round((hi - lo) / vox)).astype(int) + 1
    K.set_pad(max(3.0 * vox, K.PAD if K.PAD > 0 else 0))
    _G.update(dict(fields_fn=fields_fn, names=list(names), lo=lo, vox=float(vox), n=n, B=B, L=L))
    jobs = _block_list(n, B)
    # interleave jobs so workers get similar loads
    chunks = [jobs[i::workers * 8] for i in range(workers * 8)]
    t0 = time.time()
    if workers > 1:
        ctx = mp.get_context("fork")
        with ctx.Pool(workers) as pool:
            parts = pool.map(_process, chunks)
    else:
        parts = [_process(c) for c in chunks]
    skipped = sum(p[1] for p in parts)
    result = {}
    for nm in names:
        vs, fs, off = [], [], 0
        for p, _ in parts:
            v, f = p[nm]
            if len(v):
                vs.append(v)
                fs.append(f + off)
                off += len(v)
        if not vs:
            result[nm] = (np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64))
            continue
        V = np.concatenate(vs)
        Fc = np.concatenate(fs)
        # exact merge of bit-identical vertices on block seams
        Vu, inv = np.unique(V, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        Fc = inv[Fc]
        good = (Fc[:, 0] != Fc[:, 1]) & (Fc[:, 1] != Fc[:, 2]) & (Fc[:, 0] != Fc[:, 2])
        Fc = Fc[good]
        used = np.unique(Fc)
        remap = -np.ones(len(Vu), dtype=np.int64)
        remap[used] = np.arange(len(used))
        Vw = lo + Vu[used] * vox
        result[nm] = (Vw, remap[Fc])
    if verbose:
        tot = len(jobs)
        print(f"[mesher] grid {tuple(n)} vox={vox:.4g} blocks={tot} skipped={skipped} "
              f"time={time.time() - t0:.1f}s " +
              " ".join(f"{nm}:{len(result[nm][1])}f" for nm in names), flush=True)
    return result


def mesh_node(node, vox, lo=None, hi=None, **kw):
    lo = node.lo if lo is None else lo
    hi = node.hi if hi is None else hi

    def fn(P, blo, bhi):
        return {"solid": node.ev(P, blo, bhi)}

    return mesh_fields(fn, ["solid"], lo, hi, vox, **kw)["solid"]
