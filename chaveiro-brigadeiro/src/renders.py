"""
Preview images of the keychain, rendered with Blender Cycles from the
exported colour parts (or the single-colour solid).

usage: python3 renders.py EXPORT_DIR OUT_DIR [samples] [quick]
writes OUT_DIR/<view>.png, previa_grade.jpg (2x2 sheet) and thumbnail_3mf.png;
"quick" renders only two small views.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brigadeiro as BR  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PLA = (0.36, 0.22, 0.15)          # a chocolate-brown PLA for the single-colour views

VIEWS = [
    # name, mode, az, el, fill, res, flip
    ("colorido_cobertura", "color", -28, 48, 0.78, (1200, 1200), False),
    ("colorido_corte", "color", -18, 62, 0.78, (1200, 1200), True),
    ("colorido_lado", "color", -78, 16, 0.80, (1200, 1200), False),
    ("colorido_furo", "color", 165, 30, 0.80, (1200, 1200), False),   # from behind: key-ring hole
    ("uma_cor_cobertura", "pla", -28, 48, 0.78, (1200, 1200), False),
    ("uma_cor_corte", "pla", -18, 62, 0.78, (1200, 1200), True),
    ("thumbnail_3mf", "color", -28, 48, 0.82, (512, 512), False),
]
QUICK = [
    ("rapida_cobertura", "color", -28, 48, 0.80, (800, 800), False),
    ("rapida_corte", "color", -18, 62, 0.80, (800, 800), True),
]


def backdrop(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((x - 0.5 * w) / (0.9 * w)) ** 2 + ((y - 0.55 * h) / (0.9 * h)) ** 2)
    t = np.clip(r, 0, 1) ** 1.4
    c0 = np.array([246, 239, 229], np.float32)
    c1 = np.array([200, 186, 168], np.float32)
    img = c0 * (1 - t[..., None]) + c1 * t[..., None]
    img += np.random.default_rng(3).normal(0, 1.0, img.shape[:2])[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")


def composite(png):
    fg = Image.open(png).convert("RGBA")
    out = Image.alpha_composite(backdrop(*fg.size).convert("RGBA"), fg).convert("RGB")
    out.save(png, optimize=True)


def parts_for(exp_dir, mode):
    if mode == "pla":
        return [dict(name="solid", npz=os.path.join(exp_dir, "solid_mm.npz"), color=list(PLA), kind="pla")]
    return [dict(name=p, npz=os.path.join(exp_dir, f"part_{p}.npz"), color=list(BR.PART_INFO[p]["color"]), kind=p)
            for p in BR.PART_ORDER]


def render(exp_dir, out_dir, views, samples):
    groups = {}
    for v in views:
        groups.setdefault((v[1], v[5]), []).append(v)
    outs = []
    for (mode, res), vs in groups.items():
        vl = [dict(az=az, el=el, fill=fill, lens=90, flip=flip, out=os.path.join(out_dir, f"{name}.png"))
              for name, _, az, el, fill, _, flip in vs]
        man = dict(parts=parts_for(exp_dir, mode), views=vl, res=list(res), samples=samples, transparent=True)
        mp = os.path.join(out_dir, f"manifest_{mode}_{res[0]}.json")
        json.dump(man, open(mp, "w"))
        t0 = time.time()
        r = subprocess.run(["blender", "-b", "-noaudio", "-P", os.path.join(HERE, "render_blender.py"), "--", mp],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout[-3000:], r.stderr[-3000:])
            raise SystemExit("blender failed")
        for v in vl:
            composite(v["out"])
        print(f"[render] {mode} {res} x{len(vl)} in {time.time() - t0:.0f}s", flush=True)
        outs += [v["out"] for v in vl]
    return outs


def sheet(paths, out, cols=2):
    ims = [Image.open(p).convert("RGB") for p in paths]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    S = Image.new("RGB", (cols * w, rows * h), (246, 239, 229))
    for i, im in enumerate(ims):
        S.paste(im.resize((w, h)), ((i % cols) * w, (i // cols) * h))
    S = S.resize((S.width // 2, S.height // 2), Image.LANCZOS)
    S.save(out, quality=90)


if __name__ == "__main__":
    exp_dir, out_dir = sys.argv[1], sys.argv[2]
    samples = int(sys.argv[3]) if len(sys.argv) > 3 else 128
    quick = len(sys.argv) > 4 and sys.argv[4] == "quick"
    os.makedirs(out_dir, exist_ok=True)
    outs = render(exp_dir, out_dir, QUICK if quick else VIEWS, samples)
    if quick:
        sheet(outs, os.path.join(out_dir, "rapida.jpg"))
    else:
        sheet([os.path.join(out_dir, f"{n}.png") for n in
               ("colorido_cobertura", "colorido_corte", "colorido_lado", "uma_cor_cobertura")],
              os.path.join(out_dir, "previa_grade.jpg"))
