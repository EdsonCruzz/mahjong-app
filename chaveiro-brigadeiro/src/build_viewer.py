"""
Fill the phone viewer template with the measured numbers of the export.

usage: python3 build_viewer.py EXPORT_DIR MEASURE_JSON DELIVERY_DIR OUT_DIR
writes OUT_DIR/index.html and OUT_DIR/modelo.json.  modelo.json holds the GLB
as base64 ({"glb": "..."}): the page fetches it from its own folder, which works
both on a local server and on the claude.ai artifact host (that host does not
serve .glb files, but it does serve .json next to index.html).
"""
from __future__ import annotations

import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brigadeiro as BR  # noqa: E402
import make_3mf as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "viewer", "index.template.html")
NAME = "chaveiro_brigadeiro"
LABELS_PT = {
    "massa": "Massa de chocolate (o corte)",
    "granulado": "Granulado",
    "forminha": "Forminha dourada e ponta abridora",
}


def pt_num(x, nd=1):
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def human(n):
    return pt_num(n / 1e6, 1) + " MB" if n >= 1e5 else pt_num(n / 1e3, 0) + " kB"


def main():
    exp_dir, meas_json, deliv, out = sys.argv[1:5]
    os.makedirs(out, exist_ok=True)
    rep = json.load(open(os.path.join(exp_dir, "report.json")))
    meas = json.load(open(meas_json))
    s = rep["solid"]
    size = [s["bbox_max"][i] - s["bbox_min"][i] for i in range(3)]
    tip = next(p["thickness_mm"] for p in meas["tongue_profile"] if p["from_tip_mm"] == 0.3)
    hole = meas["hole"]["z1.0"]["diameter_mm"]
    parts = [dict(label=LABELS_PT[p], hex=BR.PART_INFO[p]["hex"], n=i + 1) for i, p in enumerate(T.FILAMENTS)]
    f = lambda n: os.path.join(deliv, n)  # noqa: E731
    files = [
        dict(name=f"{NAME}.stl", size=human(os.path.getsize(f(f"{NAME}.stl"))),
             what="Peça única em milímetros, pronta para fatiar em uma cor."),
        dict(name=f"{NAME}.3mf", size=human(os.path.getsize(f(f"{NAME}.3mf"))),
             what="A mesma peça com as 3 cores já pintadas (PrusaSlicer, Bambu Studio, OrcaSlicer)."),
        dict(name=f"{NAME}.glb", size=human(os.path.getsize(f(f"{NAME}.glb"))),
             what="Versão leve e colorida para ver no celular Android e em visualizadores 3D."),
        dict(name=f"{NAME}.usdz", size=human(os.path.getsize(f(f"{NAME}.usdz"))),
             what="Versão para iPhone e iPad: abre no app Arquivos (Visualização Rápida e realidade aumentada)."),
    ]
    glb = open(f(f"{NAME}.glb"), "rb").read()
    model_path = os.path.join(out, "modelo.json")
    with open(model_path, "w") as fh:
        json.dump({"glb": base64.b64encode(glb).decode("ascii")}, fh)
    html = open(TEMPLATE, encoding="utf-8").read()
    rep_ = {
        "{{BALL}}": pt_num(2 * BR.CORE_A / 10, 1),
        "{{SIZE_XY}}": f"{pt_num(size[0], 0)} × {pt_num(size[1], 0)}",
        "{{SIZE_Z}}": pt_num(size[2], 0),
        "{{TIP}}": pt_num(tip, 1),
        "{{HOLE}}": pt_num(hole, 0),
        "{{PARTS_JSON}}": json.dumps(parts, ensure_ascii=False),
        "{{FILES_JSON}}": json.dumps(files, ensure_ascii=False),
        "{{MODEL_BYTES}}": str(os.path.getsize(model_path)),
        "{{MODEL_URL}}": "modelo.json",
    }
    for k, v in rep_.items():
        html = html.replace(k, v)
    assert "{{" not in html, "unfilled placeholder"
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(html)
    print("viewer written to", out, f"(size {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm, tip {tip} mm, "
          f"hole {hole} mm, modelo.json {os.path.getsize(model_path) / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
