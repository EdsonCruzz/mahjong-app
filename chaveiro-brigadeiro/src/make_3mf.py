"""
Write the multi-part colour 3MF and the STL from the export step.

3MF layout (3MF Core 1.3, Materials extension not required) for the brigadeiro keychain:
  [Content_Types].xml, _rels/.rels, 3D/3dmodel.model, Metadata/thumbnail.png
  - one <basematerials> group with a named colour per part
  - one mesh object per colour part (pid/pindex = its colour)
  - one assembly object whose components are the parts, and one build item
  - every triangle also carries slic3rpe:mmu_segmentation with its filament
    index, so PrusaSlicer opens it already painted (ignored by other software)

usage: python3 make_3mf.py EXPORT_DIR OUT_3MF OUT_STL [thumbnail.png]
"""
from __future__ import annotations

import datetime as dt
import io
import os
import sys
import zipfile
from xml.sax.saxutils import escape, quoteattr

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brigadeiro as KN  # noqa: E402

TITLE = "Chaveiro abridor de latinha - meio brigadeiro"
DESCRIPTION = ("Chaveiro em forma de brigadeiro cortado verticalmente ao meio (2,8 cm, tamanho real), "
               "com ponta abridora de lacre de latinha (0,8 mm na ponta) e furo de 5 mm para argola. "
               "Imprimir com a face do corte na mesa, sem suportes, em PETG ou PLA. "
               "Pecas coloridas: massa, granulado e forminha com a ponta.")
LICENSE = "Uso pessoal livre."

# filament / extruder order used for the PrusaSlicer paint codes
FILAMENTS = ["massa", "granulado", "forminha"]
BED_CENTER = (110.0, 110.0)      # inside the bed of common FDM printers; slicers may re-centre


def mmu_code(state: int) -> str:
    """PrusaSlicer TriangleSelector serialisation of an unsplit triangle."""
    if state <= 0:
        return ""
    if state < 3:
        return format(state << 2, "X")                 # 1 -> "4", 2 -> "8"
    return format(state - 3, "X") + "C"                # 3 -> "0C", 4 -> "1C", ...


def fmt_vertices(V):
    lines = ["<vertex x=\"%.6f\" y=\"%.6f\" z=\"%.6f\"/>" % tuple(p) for p in V]
    return "\n".join(lines)


def fmt_triangles(F, code):
    attr = f' slic3rpe:mmu_segmentation="{code}"' if code else ""
    return "\n".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"{attr}/>' for a, b, c in F)


def load_parts(exp_dir):
    parts = {}
    for p in FILAMENTS:
        fp = os.path.join(exp_dir, f"part_{p}.npz")
        if os.path.exists(fp):
            d = np.load(fp)
            parts[p] = (d["v"].astype(np.float64), d["f"].astype(np.int64))
    return parts


def build_model_xml(parts):
    today = dt.date.today().isoformat()
    out = io.StringIO()
    w = out.write
    w('<?xml version="1.0" encoding="UTF-8"?>\n')
    w('<model unit="millimeter" xml:lang="pt-BR" '
      'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">\n')
    meta = [("Title", TITLE), ("Designer", "Chaveiro brigadeiro - modelo procedural original"),
            ("Description", DESCRIPTION), ("Copyright", "Modelo original."),
            ("LicenseTerms", LICENSE), ("CreationDate", today), ("ModificationDate", today)]
    for k, v in meta:
        w(f' <metadata name="{k}">{escape(v)}</metadata>\n')
    w(' <resources>\n')
    w('  <basematerials id="1">\n')
    names = list(parts.keys())
    for p in names:
        info = KN.PART_INFO[p]
        w(f'   <base name={quoteattr(info["label"])} displaycolor="{info["hex"]}"/>\n')
    w('  </basematerials>\n')
    oid = 2
    ids = {}
    for i, p in enumerate(names):
        V, F = parts[p]
        state = FILAMENTS.index(p) + 1
        info = KN.PART_INFO[p]
        w(f'  <object id="{oid}" type="model" name={quoteattr(info["label"])} pid="1" pindex="{i}">\n')
        w('   <mesh>\n    <vertices>\n')
        w(fmt_vertices(V))
        w('\n    </vertices>\n    <triangles>\n')
        w(fmt_triangles(F, mmu_code(state)))
        w('\n    </triangles>\n   </mesh>\n  </object>\n')
        ids[p] = oid
        oid += 1
    asm = oid
    w(f'  <object id="{asm}" type="model" name={quoteattr(TITLE)}>\n   <components>\n')
    for p in names:
        w(f'    <component objectid="{ids[p]}"/>\n')
    w('   </components>\n  </object>\n')
    w(' </resources>\n')
    tx, ty = BED_CENTER
    w(f' <build>\n  <item objectid="{asm}" transform="1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} 0"/>\n </build>\n')
    w('</model>\n')
    return out.getvalue()


CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
</Types>
"""


def rels(with_thumb):
    s = ('<?xml version="1.0" encoding="UTF-8"?>\n'
         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
         ' <Relationship Target="/3D/3dmodel.model" Id="rel0" '
         'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n')
    if with_thumb:
        s += (' <Relationship Target="/Metadata/thumbnail.png" Id="rel1" '
              'Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>\n')
    return s + '</Relationships>\n'


def write_3mf(parts, path, thumb=None):
    xml = build_model_xml(parts)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", rels(thumb is not None))
        z.writestr("3D/3dmodel.model", xml.encode("utf-8"))
        if thumb:
            z.write(thumb, "Metadata/thumbnail.png")
    return len(xml)


def write_stl(exp_dir, path):
    """Binary STL in millimetres; the header does not start with "solid"."""
    d = np.load(os.path.join(exp_dir, "solid_mm.npz"))
    m = trimesh.Trimesh(d["v"].astype(np.float64), d["f"].astype(np.int64), process=False)
    tri = m.triangles
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-30)
    rec = np.zeros(len(tri), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = nrm
    rec["v"] = tri
    header = b"Chaveiro abridor de latinha - meio brigadeiro - binary STL, unidades: mm"
    with open(path, "wb") as fh:
        fh.write(header.ljust(80, b" "))
        fh.write(np.uint32(len(tri)).tobytes())
        fh.write(rec.tobytes())
    return m


if __name__ == "__main__":
    exp_dir, out3mf, outstl = sys.argv[1], sys.argv[2], sys.argv[3]
    thumb = sys.argv[4] if len(sys.argv) > 4 else None
    parts = load_parts(exp_dir)
    n = write_3mf(parts, out3mf, thumb)
    m = write_stl(exp_dir, outstl)
    print(f"3MF: {out3mf} ({os.path.getsize(out3mf) / 1e6:.1f} MB, xml {n / 1e6:.1f} MB, "
          f"{sum(len(f) for _, f in parts.values())} triangles in {len(parts)} parts)")
    print(f"STL: {outstl} ({os.path.getsize(outstl) / 1e6:.1f} MB, {len(m.faces)} triangles)")
