"""
Final preview images rendered from the exported (printable) colour parts.

usage: python3 final_renders.py EXPORT_DIR OUT_DIR [samples]
writes  OUT_DIR/<name>.png for each view, previa_grade.jpg (2x2 sheet) and
        thumbnail_3mf.png (512x512, embedded in the 3MF)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import knight as KN  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = ["steel", "gold", "cloak", "shield_paint", "leather", "stone"]

VIEWS = [
    # name, mode, az, el, fill, res, target(None = whole model)
    ("pintado_frente", "painted", -32, 12, 0.80, (1100, 1400), None),
    ("pintado_direita", "painted", 38, 10, 0.80, (1100, 1400), None),
    ("pintado_costas", "painted", 158, 16, 0.80, (1100, 1400), None),
    ("pintado_lado", "painted", -96, 8, 0.80, (1100, 1400), None),
    ("pintado_detalhe", "painted", -24, 9, 0.36, (1100, 1100), [-0.6, -1.5, 27.5]),
    ("resina_frente", "resin", -25, 14, 0.80, (1100, 1400), None),
    ("resina_costas", "resin", 150, 18, 0.80, (1100, 1400), None),
    ("thumbnail_3mf", "painted", -30, 14, 0.84, (512, 512), None),
]


def backdrop(w, h):
    """Soft radial studio backdrop (display space)."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = 0.5 * w, 0.62 * h
    r = np.sqrt(((x - cx) / (0.85 * w)) ** 2 + ((y - cy) / (0.95 * h)) ** 2)
    t = np.clip(r, 0, 1) ** 1.3
    c0 = np.array([92, 97, 106], np.float32)
    c1 = np.array([20, 22, 27], np.float32)
    img = c0[None, None, :] * (1 - t[..., None]) + c1[None, None, :] * t[..., None]
    noise = np.random.default_rng(3).normal(0, 1.2, img.shape[:2])[..., None]   # break up banding
    return Image.fromarray(np.clip(img + noise, 0, 255).astype(np.uint8), "RGB")


def composite(png):
    fg = Image.open(png).convert("RGBA")
    bg = backdrop(*fg.size).convert("RGBA")
    out = Image.alpha_composite(bg, fg).convert("RGB")
    out.save(png, optimize=True)
    return out


def render_set(exp_dir, out_dir, mode, views, samples):
    parts = []
    for p in ORDER:
        fp = os.path.join(exp_dir, f"part_{p}.npz")
        if not os.path.exists(fp):
            continue
        info = KN.PART_INFO[p]
        parts.append(dict(name=p, npz=fp, color=list(info["color"]), kind=info["kind"]))
    if mode == "resin":
        parts = [dict(name="solid", npz=os.path.join(exp_dir, "solid_mm.npz"), color=[0.5] * 3, kind="resin")]
    groups = {}
    for v in views:
        groups.setdefault(tuple(v[5]), []).append(v)
    outs = []
    for res, vs in groups.items():
        vlist = []
        for name, _, az, el, fill, _, target in vs:
            d = dict(az=az, el=el, fill=fill, lens=90, out=os.path.join(out_dir, f"{name}.png"))
            if target is not None:
                d["target"] = target
            vlist.append(d)
        man = dict(parts=parts, views=vlist, res=list(res), samples=samples, mode=mode, transparent=True,
                   smooth_angle=38)
        mp = os.path.join(out_dir, f"manifest_{mode}_{res[0]}x{res[1]}.json")
        json.dump(man, open(mp, "w"))
        t0 = time.time()
        r = subprocess.run(["blender", "-b", "-noaudio", "-P", os.path.join(HERE, "render_blender.py"), "--", mp],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout[-3000:], r.stderr[-3000:])
            raise SystemExit("blender failed")
        print(f"[render] {mode} {res} x{len(vlist)} in {time.time() - t0:.0f}s", flush=True)
        outs += [v["out"] for v in vlist]
    return outs


def sheet(paths, out, cols=2, pad=0):
    ims = [Image.open(p).convert("RGB") for p in paths]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    S = Image.new("RGB", (cols * w, rows * h), (20, 22, 27))
    for i, im in enumerate(ims):
        S.paste(im.resize((w, h)), ((i % cols) * w, (i // cols) * h))
    S = S.resize((S.width // 2, S.height // 2), Image.LANCZOS)
    S.save(out, quality=90)


if __name__ == "__main__":
    exp_dir, out_dir = sys.argv[1], sys.argv[2]
    samples = int(sys.argv[3]) if len(sys.argv) > 3 else 128
    os.makedirs(out_dir, exist_ok=True)
    allv = []
    for mode in ("painted", "resin"):
        vs = [v for v in VIEWS if v[1] == mode]
        allv += render_set(exp_dir, out_dir, mode, vs, samples)
    for p in allv:
        composite(p)
    d = {os.path.splitext(os.path.basename(p))[0]: p for p in allv}
    sheet([d["pintado_frente"], d["pintado_direita"], d["pintado_costas"], d["resina_frente"]],
          os.path.join(out_dir, "previa_grade.jpg"))
    print("done", flush=True)
