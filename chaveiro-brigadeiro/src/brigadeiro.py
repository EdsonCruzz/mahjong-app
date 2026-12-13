"""
Chaveiro abridor de latinha: meio brigadeiro, cortado verticalmente ao meio.

Units: millimetres, real size.  Frame used everywhere:
  * z = 0 is the cut face; it lies on the print bed.  The sprinkled half of the
    brigadeiro (the dome) rises to +z.
  * +y is the brigadeiro's own "up": the paper cup is at -y, the key-ring hole
    at +y, and the tab-lifter tongue sticks out of the bottom of the cup.
  * x is across.

How the opener works: the tongue is a flat plate on the bed whose underside
is the same plane as the cut face.  It is 0.8 mm thick at the tip and its top
rises 0.2 mm per mm (an 11.3 degree wedge).  Slide the tip under the finger
end of the can's stay-on tab, rest the flat face on the can rim and push the
keychain down: the rim is the fulcrum and the wedge lifts the tab.

Dimensions of a beverage can that set the tongue (see README for sources):
  * the tab's lift end sits more than 0.050 in (1.27 mm) above the centre
    panel  -> tip thickness 0.8 mm slides under it
  * countersink depth 0.270 in (6.86 mm) minus ~2.36 mm panel height: the panel
    is ~4.5 mm below the top of the rim  -> tongue reaches 13 mm
  * 6-8 mm between the rim wall and the tab heel  -> reach and tip width 9 mm
"""
from __future__ import annotations

import math

import numpy as np

import sdfkit as K
from sdfkit import F32

# ----------------------------------------------------------------------------
# dimensions (mm)
# ----------------------------------------------------------------------------
CORE_A = 14.0            # fudge ball semi-axis across (x) and in depth (z)
CORE_B = 13.6            # fudge ball semi-axis up (y): brigadeiros are a bit squat
FLAT_Y = -11.0           # the ball's bottom is flattened where it sits in the cup
FLAT_K = 3.0             # blend radius of that flattening
NOISE_AMP = 0.16         # hand-rolled unevenness
NOISE_SCALE = 7.0

SPR_R = (0.52, 0.60)     # sprinkle radius range (1.04-1.2 mm thick: FDM-printable)
SPR_LEN = (2.4, 4.8)     # sprinkle length, end to end
SPR_OUT = 0.15           # sprinkle axis sits this far outside the fudge surface
SPR_TILT = 10.0          # deg, random tilt out of the tangent plane
SPR_N = 470              # target number of sprinkles
SPR_MIN_DIST = 1.05      # minimum distance between sprinkle centres
SPR_K = 0.25             # fillet between sprinkles and fudge
ENV = SPR_OUT + SPR_R[1]  # coated envelope above the fudge surface

PAPER = 0.5              # paper cup outer surface above the sprinkle envelope
CUP_IN_Y = FLAT_Y - ENV - 0.05     # inner face of the cup base
CUP_B_Y = CUP_IN_Y - 0.9           # outer face of the cup base (bottom of the brigadeiro)
CUP_T_Y = -1.5           # top edge of the cup
CUP_R_B = 10.2           # outer radius of the cup at its base
CUP_TAPER = math.tan(math.radians(20.0))
PLEATS = 32              # pleats around the whole cup (16 on this half)
PLEAT_A = (0.12, 0.38)   # pleat depth at the base and at the top edge
PLEAT_C = 0.9            # rounding of the pleat folds (1 = sharp triangle wave)
FLARE = 0.30             # extra outward flare at the top edge
CUP_K = 0.8              # rounding of the base edge and of the rim
CUP_CLEAR = 0.12        # mm: sprinkles under the paper stay this far inside its outer face

TONGUE_LEN = 13.0        # from the cup base to the tip
TIP_T = 0.8              # tip thickness (4 layers of 0.2 mm, 5 of 0.16 mm)
SLOPE = 0.20             # rise of the top face per mm toward the root
TIP_R = 4.5              # tip end radius (tip width 9 mm)
ROOT_R = 6.5             # root half width (13 mm)
Y_TIP = CUP_B_Y - TONGUE_LEN
TONGUE_K = 3.0           # fillet where the tongue meets the cup base

HOLE_R = 2.5             # key-ring hole: 5 mm bore
HOLE_WALL = 3.6          # material between the hole and the top of the brigadeiro (at the bed)
HOLE_Y = CORE_B + ENV - HOLE_WALL - HOLE_R
HOLE_CHAMFER = 0.45      # 45 deg chamfer at the bed (against elephant's foot)
HOLE_K = 0.6
HOLE_CLEAR = HOLE_R + 1.25   # no sprinkles closer than this to the hole axis

Z_MESH_MIN = -0.4        # meshing goes this far below the cut; trimmed at z = 0 afterwards

PART_ORDER = ["massa", "granulado", "forminha"]
PART_INFO = {
    "massa": dict(label="Massa do brigadeiro", hex="#6B3A22", color=(0.420, 0.227, 0.133)),
    "granulado": dict(label="Granulado", hex="#2A1810", color=(0.165, 0.094, 0.063)),
    "forminha": dict(label="Forminha e ponta abridora", hex="#C9A043", color=(0.788, 0.627, 0.263)),
}


# ----------------------------------------------------------------------------
# fudge ball
# ----------------------------------------------------------------------------
def core_node():
    ell = K.Ellipsoid((0, 0, 0), (CORE_A, CORE_B, CORE_A))
    flat = K.HalfSpace((0, FLAT_Y, 0), (0, -1, 0))
    body = K.Intersect(ell, flat, FLAT_K)

    def bumps(P):
        return F32(NOISE_AMP) * K.value_noise3(P, NOISE_SCALE, seed=11)

    return K.Displace(body, bumps, NOISE_AMP)


def core_radius(y):
    """Radius of the (noise-free) fudge ball at height y; constant below the flat."""
    yy = np.maximum(y, FLAT_Y)
    return CORE_A * np.sqrt(np.clip(1.0 - (yy / CORE_B) ** 2, 0.0, 1.0))


# ----------------------------------------------------------------------------
# sprinkles: all capsules in one node, evaluated only near each block
# ----------------------------------------------------------------------------
class SprinkleCloud(K.Node):
    def __init__(self, A, B, R):
        self.A = np.asarray(A, np.float64)
        self.B = np.asarray(B, np.float64)
        self.R = np.asarray(R, np.float64)
        self.clo = np.minimum(self.A, self.B) - self.R[:, None]
        self.chi = np.maximum(self.A, self.B) + self.R[:, None]
        self.lo = self.clo.min(axis=0)
        self.hi = self.chi.max(axis=0)
        self.name = "sprinkles"

    def select(self, lo, hi, margin):
        m = margin + K.PAD
        ok = np.all(self.clo - m <= hi, axis=1) & np.all(lo <= self.chi + m, axis=1)
        return np.nonzero(ok)[0]

    def ev(self, P, lo, hi, margin=0.0):
        idx = self.select(lo, hi, margin)
        if len(idx) == 0:
            return np.full(len(P), K.BIG, dtype=F32)
        out = np.full(len(P), K.BIG, dtype=F32)
        A = self.A[idx].astype(F32)
        D = (self.B[idx] - self.A[idx]).astype(F32)
        DD = np.maximum(np.einsum("ij,ij->i", D, D), F32(1e-9))
        R = self.R[idx].astype(F32)
        step = max(1, int(4_000_000 // max(1, len(P))))
        for s in range(0, len(idx), step):
            a, d, dd, r = A[s:s + step], D[s:s + step], DD[s:s + step], R[s:s + step]
            pa = P[:, None, :] - a[None, :, :]
            t = np.clip(np.einsum("nmk,mk->nm", pa, d) / dd[None, :], 0, 1)
            q = pa - t[..., None] * d[None, :, :]
            dist = np.sqrt(np.einsum("nmk,nmk->nm", q, q)) - r[None, :]
            out = np.minimum(out, dist.min(axis=1))
        return out


def make_sprinkles(core, seed=7, n_target=SPR_N):
    """Scatter sprinkles over the fudge surface (blue-noise rejection sampling).

    Kept: sprinkles that can be seen, i.e. on the dome above the paper cup, or
    crossing the cut plane anywhere (they show on the cut face).  Hidden ones
    (fully inside the paper, or below the cut) are skipped, and so is any
    sprinkle whose part under the paper comes closer than CUP_CLEAR to the
    paper's outer face (it would show as a dark dot on the gold cup)."""
    rng = np.random.default_rng(seed)
    n_cand = 9000
    u = rng.normal(size=(n_cand, 3))
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    u[:, 2] = np.abs(u[:, 2]) * np.where(rng.random(n_cand) < 0.12, -0.08, 1.0)   # dome, plus a few just below the cut
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    origins = u * 30.0
    hits = K.raycast(core, origins, -u, tmax=40.0, eps=2e-3)
    good = np.all(np.isfinite(hits), axis=1)
    hits, u = hits[good], u[good]
    normals = K.gradient(core, hits.astype(F32), eps=0.03).astype(np.float64)

    centers, A, B, R = [], [], [], []
    cell = {}

    def near(c):
        key = tuple(np.floor(c / SPR_MIN_DIST).astype(int))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in cell.get((key[0] + dx, key[1] + dy, key[2] + dz), ()):
                        if np.linalg.norm(centers[j] - c) < SPR_MIN_DIST:
                            return True
        return False

    order = rng.permutation(len(hits))
    for i in order:
        if len(centers) >= n_target:
            break
        p, n = hits[i], normals[i]
        L = rng.uniform(*SPR_LEN)
        r = rng.uniform(*SPR_R)
        c = p + n * SPR_OUT
        # tangent direction with a small tilt out of the surface
        t1 = np.cross(n, rng.normal(size=3))
        t1 /= np.linalg.norm(t1)
        tilt = math.radians(rng.uniform(-SPR_TILT, SPR_TILT))
        d = t1 * math.cos(tilt) + n * math.sin(tilt)
        half = 0.5 * L - r
        a, b = c - d * half, c + d * half
        zmin, zmax = min(a[2], b[2]) - r, max(a[2], b[2]) + r
        if zmax < 0.05:                      # entirely below the cut
            continue
        under_paper = max(a[1], b[1]) + r < CUP_T_Y - 0.2
        if under_paper and zmin > 0.05:      # hidden inside the paper cup
            continue
        # the part under the paper must stay inside it, clear of its outer face
        if min(a[1], b[1]) - r < CUP_T_Y:
            S = a + (b - a) * np.linspace(0.0, 1.0, 13)[:, None]
            S = S[(S[:, 1] < CUP_T_Y) & (S[:, 2] > -r)]
            if len(S) and np.any(cup_side_distance(S) + r > -CUP_CLEAR):
                continue
        # keep the key-ring hole collar clean
        seg = np.array([a[:2], b[:2]])
        hp = np.array([0.0, HOLE_Y])
        ab = seg[1] - seg[0]
        tt = np.clip(np.dot(hp - seg[0], ab) / max(np.dot(ab, ab), 1e-9), 0, 1)
        if np.linalg.norm(seg[0] + tt * ab - hp) < HOLE_CLEAR + r:
            continue
        if near(c):
            continue
        key = tuple(np.floor(c / SPR_MIN_DIST).astype(int))
        cell.setdefault(key, []).append(len(centers))
        centers.append(c)
        A.append(a)
        B.append(b)
        R.append(r)
    return SprinkleCloud(np.array(A), np.array(B), np.array(R))


# ----------------------------------------------------------------------------
# paper cup (forminha): pleated surface of revolution about +y, filled solid
# ----------------------------------------------------------------------------
def _pleat(phi):
    s = np.sin(phi)
    return np.arcsin(PLEAT_C * s) / math.asin(PLEAT_C)


def _pleat_d(phi):
    s, c = np.sin(phi), np.cos(phi)
    return PLEAT_C * c / (np.sqrt(np.maximum(1.0 - (PLEAT_C * s) ** 2, 1e-6)) * math.asin(PLEAT_C))


def _smax_np(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.maximum(a, b) + h * h * k * 0.25


def cup_radius(y, th):
    """Outer radius of the pleated cup at height y and angle th (about the y axis)."""
    yc = np.clip(y, CUP_B_Y, CUP_T_Y)
    hug = core_radius(yc) + ENV + PAPER
    cone = CUP_R_B + (yc - CUP_B_Y) * CUP_TAPER
    R = _smax_np(cone, hug, 1.5)
    s = (yc - CUP_B_Y) / (CUP_T_Y - CUP_B_Y)
    sm = np.clip((yc - (CUP_T_Y - 3.0)) / 3.0, 0, 1)
    R = R + FLARE * sm * sm * (3 - 2 * sm)
    A = PLEAT_A[0] + (PLEAT_A[1] - PLEAT_A[0]) * s
    return R + A * _pleat(PLEATS * th), A


def cup_side_distance(P):
    """Signed distance (slightly underestimated) to the cup's pleated side face,
    ignoring its top and bottom: negative inside the paper's outer surface."""
    x, y, z = P[:, 0].astype(np.float64), P[:, 1].astype(np.float64), P[:, 2].astype(np.float64)
    rho = np.sqrt(x * x + z * z)
    th = np.arctan2(z, x)
    R, A = cup_radius(y, th)
    # gradient of the pleat term, so the field stays close to a distance
    g_t = A * PLEATS * _pleat_d(PLEATS * th) / np.maximum(rho, 1.0)
    return (rho - R) / np.sqrt(1.0 + g_t * g_t + 0.25)


def cup_node():
    def f(P):
        y = P[:, 1].astype(np.float64)
        d_side = cup_side_distance(P)
        d_cap = np.maximum(CUP_B_Y - y, y - CUP_T_Y)
        return _smax_np(d_side, d_cap, CUP_K)

    r = CUP_R_B + (CUP_T_Y - CUP_B_Y) + 3.0
    return K.Lambda(f, (-r, CUP_B_Y - 0.5, -r), (r, CUP_T_Y + 0.5, r), name="cup")


# ----------------------------------------------------------------------------
# tab-lifter tongue
# ----------------------------------------------------------------------------
ROOT_CY = CUP_B_Y + 1.0
TIP_CY = Y_TIP + TIP_R


def tongue_plan_sd(x, y):
    """2-D signed distance to the tongue outline: an uneven capsule from the
    root circle (r = ROOT_R) down to the tip circle (r = TIP_R)."""
    px = np.abs(x)
    py = ROOT_CY - y                    # distance along the tongue toward the tip
    h = ROOT_CY - TIP_CY
    b = (ROOT_R - TIP_R) / h
    a = math.sqrt(1.0 - b * b)
    k = -b * px + a * py
    d_lin = a * px + b * py - ROOT_R
    d_root = np.sqrt(px * px + py * py) - ROOT_R
    d_tip = np.sqrt(px * px + (py - h) ** 2) - TIP_R
    return np.where(k < 0, d_root, np.where(k > a * h, d_tip, d_lin))


def tongue_top(y):
    return TIP_T + SLOPE * (y - Y_TIP)


def tongue_node():
    inv = 1.0 / math.sqrt(1.0 + SLOPE * SLOPE)

    def f(P):
        x, y, z = P[:, 0].astype(np.float64), P[:, 1].astype(np.float64), P[:, 2].astype(np.float64)
        d2 = tongue_plan_sd(x, y)
        d_top = (z - tongue_top(y)) * inv
        d_bot = -1.0 - z
        return np.maximum(np.maximum(d2, d_top), d_bot)

    return K.Lambda(f, (-ROOT_R, Y_TIP, -1.0), (ROOT_R, ROOT_CY + ROOT_R, tongue_top(ROOT_CY + ROOT_R)),
                    name="tongue")


# ----------------------------------------------------------------------------
# assembly
# ----------------------------------------------------------------------------
def build(seed=7):
    core = core_node()
    cup = cup_node()
    spr = make_sprinkles(core, seed=seed)
    tongue = tongue_node()
    coated = K.Union([core, spr], k=SPR_K, name="coated")
    body = K.Union([coated, cup], k=0.35, name="brigadeiro")
    body = K.Union([body, tongue], k=TONGUE_K, name="with_tongue")
    hole = K.Cylinder((0, HOLE_Y, -5.0), (0, HOLE_Y, 25.0), HOLE_R)
    chamfer = K.Cone((0, HOLE_Y, -1.0), (0, HOLE_Y, HOLE_CHAMFER), HOLE_R + HOLE_CHAMFER + 1.0, HOLE_R)
    body = K.Subtract(body, hole, k=HOLE_K)
    body = K.Subtract(body, chamfer, k=0.0)
    solid = K.Intersect(body, K.HalfSpace((0, 0, Z_MESH_MIN), (0, 0, -1)))
    parts = dict(core=core, sprinkles=spr, cup=cup, tongue=tongue)
    info = dict(n_sprinkles=int(len(spr.R)), hole_y=HOLE_Y, y_tip=Y_TIP, cup_bottom_y=CUP_B_Y)
    return solid, parts, info


def regions(parts):
    """Colour regions as solids (before the cut).  Priority on export:
    granulado > forminha > massa (the rest)."""
    core, spr, cup, tongue = parts["core"], parts["sprinkles"], parts["cup"], parts["tongue"]
    paper = K.Subtract(K.Union([cup, tongue], k=TONGUE_K), core, k=0.0)
    paper = K.Subtract(paper, K.Cylinder((0, HOLE_Y, -5.0), (0, HOLE_Y, 25.0), HOLE_R), k=0.0)
    cut = K.HalfSpace((0, 0, Z_MESH_MIN), (0, 0, -1))
    return {
        "granulado": K.Intersect(spr, cut),
        "forminha": K.Intersect(paper, cut),
    }


if __name__ == "__main__":
    import time
    t0 = time.time()
    solid, parts, info = build()
    print("sprinkles:", info["n_sprinkles"], f"({time.time() - t0:.1f}s)")
    print("bbox", np.round(solid.lo, 2), np.round(solid.hi, 2))
    print("tongue tip y", round(Y_TIP, 2), "hole y", round(HOLE_Y, 2), "cup base y", round(CUP_B_Y, 2))
    print("tongue top at root", round(float(tongue_top(CUP_B_Y)), 2))
