"""
Fill the phone viewer template with the measured numbers of the export.

usage: python3 build_viewer.py EXPORT_DIR DELIVERY_DIR OUT_DIR [GLB_URL]
writes OUT_DIR/index.html and copies the GLB next to it.
GLB_URL is where the page fetches the model from (default: the copy next to it;
for the claude.ai artifact it is the url returned when the GLB is uploaded as an asset).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import knight as KN  # noqa: E402
import make_3mf as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LABELS_PT = {
    "steel": "Aço (armadura, elmo, lâmina)",
    "gold": "Dourado (emblema, rebites, guarda)",
    "cloak": "Capa (tecido vermelho)",
    "shield_paint": "Campo do escudo (azul)",
    "leather": "Couro (cinto, empunhadura, tiras)",
    "stone": "Base (pedras)",
}
TEMPLATE = os.path.join(HERE, "..", "viewer", "index.template.html")


def pt_num(x, nd=1):
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def human(n):
    return pt_num(n / 1e6, 1) + " MB"


def main():
    exp_dir, deliv, out = sys.argv[1:4]
    glb_url = sys.argv[4] if len(sys.argv) > 4 else "cavaleiro_do_sol.glb"
    assert re.fullmatch(r"[A-Za-z0-9_./-]+", glb_url), "unexpected characters in GLB_URL"
    os.makedirs(out, exist_ok=True)
    rep = json.load(open(os.path.join(exp_dir, "report.json")))
    s = rep["solid"]
    height = s["bbox_max"][2] - s["bbox_min"][2]
    tris = s["faces"]
    parts = [dict(label=LABELS_PT[p], hex=KN.PART_INFO[p]["hex"], n=i + 1)
             for i, p in enumerate(T.FILAMENTS)]
    f = lambda n: os.path.join(deliv, n)  # noqa: E731
    files = [
        dict(name="cavaleiro_do_sol.stl", size=human(os.path.getsize(f("cavaleiro_do_sol.stl"))),
             what="Sólido único em milímetros, pronto para fatiar (resina ou FDM)."),
        dict(name="cavaleiro_do_sol.3mf", size=human(os.path.getsize(f("cavaleiro_do_sol.3mf"))),
             what="Mesma peça dividida em 6 cores (PrusaSlicer, Bambu Studio, OrcaSlicer, Cura)."),
        dict(name="cavaleiro_do_sol.glb", size=human(os.path.getsize(f("cavaleiro_do_sol.glb"))),
             what="Versão leve e colorida para ver no celular Android e em visualizadores 3D."),
        dict(name="cavaleiro_do_sol.usdz", size=human(os.path.getsize(f("cavaleiro_do_sol.usdz"))),
             what="Versão para iPhone e iPad: abre direto no app Arquivos (Visualização Rápida e RA)."),
    ]
    glb = f("cavaleiro_do_sol.glb")
    html = open(TEMPLATE, encoding="utf-8").read()
    rep_ = {
        "{{EYE}}": pt_num(KN.EYE_HEIGHT_MM, 0),
        "{{HEIGHT}}": pt_num(height, 1),
        "{{BASE_H}}": pt_num(KN.BASE_H * KN.SCALE_MM_PER_CM, 1),
        "{{TRIS}}": f"{tris:,}".replace(",", "."),
        "{{PARTS_JSON}}": json.dumps(parts, ensure_ascii=False),
        "{{FILES_JSON}}": json.dumps(files, ensure_ascii=False),
        "{{GLB_BYTES}}": str(os.path.getsize(glb)),
        "{{GLB_URL}}": glb_url,
    }
    for k, v in rep_.items():
        html = html.replace(k, v)
    assert "{{" not in html, "unfilled placeholder"
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(html)
    shutil.copy(glb, os.path.join(out, "cavaleiro_do_sol.glb"))
    print("viewer written to", out, f"(height {height:.2f} mm, {tris} triangles)")


if __name__ == "__main__":
    main()
