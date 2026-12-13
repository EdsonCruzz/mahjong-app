"""
"Cavaleiro do Sol" — an original armoured paladin miniature, built from
signed distance fields.

Model units: centimetres of a real-size figure (~185 cm tall).  The export
step scales to miniature size (see SCALE_MM_PER_CM).  Z is up, the figure
faces -Y, the top of the base is z = 0.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.spatial import cKDTree

import sdfkit as K
from sdfkit import F32, BIG, v3, unit, rx, ry, rz, frame_z, frame_x

# ----------------------------------------------------------------------------
# global parameters
# ----------------------------------------------------------------------------
BASE_DIAM_MM = 25.0          # standard round base for a medium creature
EYE_HEIGHT_MM = 30.0         # sole-to-eye height at miniature scale
EYE_HEIGHT_CM = 172.0        # eye height of the real-size figure (upright)
SCALE_MM_PER_CM = EYE_HEIGHT_MM / EYE_HEIGHT_CM   # ~0.1744 mm per cm (≈1:57)

BASE_R_BOTTOM = BASE_DIAM_MM / 2 / SCALE_MM_PER_CM          # ~71.7 cm
BASE_R_TOP = BASE_R_BOTTOM - 0.55 / SCALE_MM_PER_CM          # 0.55 mm bevel
BASE_H = 3.4 / SCALE_MM_PER_CM                                # 3.4 mm tall

PART_ORDER = ["gold", "leather", "shield_paint", "cloak", "steel", "stone"]
# priority: earlier wins where regions overlap; "steel" is the default part
PART_INFO = {
    "steel":        dict(label="Aco (armadura, elmo, lamina)", color=(0.66, 0.68, 0.71), kind="steel", hex="#A8ADB5"),
    "gold":         dict(label="Dourado (emblema, rebites, guarda)", color=(0.83, 0.66, 0.25), kind="gold", hex="#D4A940"),
    "leather":      dict(label="Couro (cinto, empunhadura, tiras)", color=(0.36, 0.23, 0.14), kind="leather", hex="#5C3A23"),
    "cloak":        dict(label="Capa (tecido vermelho)", color=(0.48, 0.07, 0.09), kind="cloth", hex="#7A1218"),
    "shield_paint": dict(label="Campo do escudo (azul)", color=(0.11, 0.21, 0.42), kind="paint", hex="#1C366B"),
    "stone":        dict(label="Base (pedras)", color=(0.43, 0.42, 0.40), kind="stone", hex="#6E6B66"),
}

_parts: dict[str, list] = {}


def add(part, node):
    _parts.setdefault(part, []).append(node)
    return node


def ell_band(c, R, a, b, h, rr=0.5, bulge=3.0):
    """Barrel-shaped elliptical band (armour lame): ellipsoid ∩ slab."""
    e = K.Ellipsoid(c, (a, b, h * bulge), R)
    s = K.Box(c, (a + 5, b + 5, h), R)
    return K.Intersect(e, s, k=rr)


def two_bone_ik(root, target, l1, l2, pole):
    root, target, pole = v3(root), v3(target), v3(pole)
    d = target - root
    L = float(np.linalg.norm(d))
    L = min(max(L, abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
    dirv = unit(d)
    pv = pole - root
    pv = pv - dirv * np.dot(pv, dirv)
    pv = unit(pv)
    ca = (l1 * l1 + L * L - l2 * l2) / (2 * l1 * L)
    a = math.acos(max(-1.0, min(1.0, ca)))
    mid = root + l1 * (math.cos(a) * dirv + math.sin(a) * pv)
    end = root + dirv * L
    return mid, end


# ----------------------------------------------------------------------------
# pose
# ----------------------------------------------------------------------------
PELVIS_C = v3(0.0, 3.0, 89.0)
R_PELVIS = rz(-18)
R_TORSO = R_PELVIS @ rz(-6) @ rx(6)
WAIST = PELVIS_C + R_PELVIS @ v3(0, 0, 11)
R_HEAD = R_TORSO @ rz(22) @ rx(6)


def T(p):
    """torso-local -> world"""
    return WAIST + R_TORSO @ v3(p)


def Pv(p):
    """pelvis-local -> world"""
    return PELVIS_C + R_PELVIS @ v3(p)


HS = 1.12   # heroic head scale (minis exaggerate heads, hands and weapons)
NECK_BASE = T((0, 1.0, 50.0))
NECK_TOP = NECK_BASE + R_TORSO @ v3(0, -0.5, 7.0)
HEAD_C = NECK_TOP + R_HEAD @ v3(0, -1.0, 11.5 * HS)


def H(p):
    """head-local (unscaled design units) -> world, scaled by HS"""
    return HEAD_C + R_HEAD @ (v3(p) * HS)


# ----------------------------------------------------------------------------
# base: bevelled 25 mm disc with cobblestones and a rock
# ----------------------------------------------------------------------------
ROCK_C = v3(15.5, -25.0, 0.0)
ROCK_TOP = 7.0


def _make_cobbles(seed=7):
    rng = np.random.default_rng(seed)
    pts = []
    sp = 17.0
    for j in range(-6, 7):
        for i in range(-6, 7):
            x = i * sp + (j % 2) * sp * 0.5
            y = j * sp * 0.866
            if x * x + y * y < (BASE_R_TOP + 18) ** 2:
                pts.append((x + rng.normal(0, 3.2), y + rng.normal(0, 3.2)))
    pts = np.array(pts)
    heights = rng.uniform(0.9, 2.2, len(pts))
    tilts = rng.normal(0, 0.06, (len(pts), 2))
    return pts, heights, tilts


COB_PTS, COB_H, COB_TILT = _make_cobbles()
COB_TREE = cKDTree(COB_PTS)


def cobble_height(P):
    xy = P[:, :2].astype(np.float64)
    d, idx = COB_TREE.query(xy, k=2)
    f1, f2 = d[:, 0], d[:, 1]
    i = idx[:, 0]
    # distance to the Voronoi border (exact for the bisector of the 2 nearest)
    c1 = COB_PTS[i]
    c2 = COB_PTS[idx[:, 1]]
    m = 0.5 * (c1 + c2)
    nrm = c2 - c1
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    e = np.einsum("ij,ij->i", m - xy, nrm)            # >= 0 inside own cell
    gap = 1.0
    top = COB_H[i] + np.einsum("ij,ij->i", xy - c1, COB_TILT[i]) - 0.004 * f1 * f1
    edge = -0.8 + 2.2 * np.sqrt(np.clip(e - gap * 0.5, 0, None))
    h = np.minimum(top, edge)
    h = np.maximum(h, -0.8)
    return h.astype(F32)


def base_node():
    zbot = -BASE_H
    ztop = 14.0
    frustum = K.Cone((0, 0, zbot), (0, 0, ztop), BASE_R_BOTTOM,
                     BASE_R_BOTTOM - (BASE_R_BOTTOM - BASE_R_TOP) * (BASE_H + ztop) / BASE_H, rr=0.0)

    def stones(P):
        h = cobble_height(P)
        n = K.fbm3(P, 3.5, octaves=2, seed=11) * F32(0.22)
        return (P[:, 2] - h - n) * F32(0.7)

    lam = K.Lambda(stones, (-BASE_R_BOTTOM - 1, -BASE_R_BOTTOM - 1, zbot - 1),
                   (BASE_R_BOTTOM + 1, BASE_R_BOTTOM + 1, 3.5), "stones")
    base = K.Intersect(frustum, lam, k=0.6)

    # rock under the left foot
    def rock(P):
        q = (P - ROCK_C.astype(F32)) / np.array([15.0, 12.5, 9.5], dtype=F32)
        r = np.linalg.norm(q, axis=1)
        d = (r - 1.0) * F32(9.5)
        d += K.fbm3(P, 6.0, octaves=2, seed=5) * F32(1.0)
        d = np.maximum(d, (P[:, 2] - F32(ROCK_TOP)) * F32(1.0))
        return d * F32(0.8)

    rk = K.Lambda(rock, ROCK_C - (18, 15, 11), ROCK_C + (18, 15, ROCK_TOP + 0.5), "rock")
    return K.Union([base, K.Intersect(rk, frustum)], k=1.2, name="base")


# ----------------------------------------------------------------------------
# legs
# ----------------------------------------------------------------------------
def leg(side):
    s = 1 if side == "L" else -1
    hip = Pv((10.0 * s, 0.5, -2.0))
    if side == "L":
        ankle = v3(16.5, -25.5, ROCK_TOP + 9.0)
        fdir = unit((math.sin(math.radians(14)), -math.cos(math.radians(14)), 0))
        sole_z = ROCK_TOP - 0.45
    else:
        ankle = v3(-14.0, 20.5, 9.0)
        fdir = unit((-math.sin(math.radians(32)), -math.cos(math.radians(32)), 0))
        sole_z = 1.3
    pole = 0.5 * (hip + ankle) + fdir * 60 + v3(4 * s, 0, 0)
    knee, ankle = two_bone_ik(hip, ankle, 46.0, 43.0, pole)
    along_t = unit(knee - hip)
    along_s = unit(ankle - knee)
    Ft = frame_z(along_t, fdir)       # x ~ front, z down the thigh
    Fs = frame_z(along_s, fdir)
    front_t, front_s = Ft[:, 0], Fs[:, 0]
    out = unit(np.cross(fdir, (0, 0, 1))) * (-s)   # lateral outward
    out = out if np.dot(out, (s, 0, 0)) > 0 else -out

    steel = []
    gold = []
    # thigh core + cuisse plate
    steel.append(K.RoundCone(hip + front_t * 0.5, knee - along_t * 2, 10.4, 7.8))
    steel.append(K.RoundCone(hip + front_t * 2.2 + along_t * 6, knee + front_t * 1.8 - along_t * 7, 9.6, 7.5))
    steel.append(ell_band(knee - along_t * 6.8 + front_t * 1.4, Ft, 8.7, 9.1, 1.7, rr=0.5))
    # tassets: curved articulated lames over the front/outer thigh
    tas_dir = unit(front_t + out * 0.55)
    for i in range(3):
        c = hip + along_t * (-3.5 + 4.6 * i) + front_t * 0.6
        r = 11.9 + 0.5 * i
        lame = K.Cylinder(c - along_t * 2.7, c + along_t * 2.7, r, rr=0.7)
        keep = K.HalfSpace(c - tas_dir * 3.0, -tas_dir)
        steel.append(K.Intersect(lame, keep, k=1.2))
        for ang in (-35.0, 35.0):
            dv = unit(tas_dir * math.cos(math.radians(ang)) + unit(np.cross(along_t, tas_dir)) * math.sin(math.radians(ang)))
            gold.append(K.Sphere(c + dv * (r - 0.05) - along_t * 1.2, 0.78))
    # poleyn (knee cop) + lames + side wing
    steel.append(K.Ellipsoid(knee + front_t * 4.0, (5.0, 7.4, 7.0), Ft))
    steel.append(K.Ellipsoid(knee + front_t * 3.3 + along_t * 6.0, (4.4, 7.3, 2.6), Fs))
    wing_c = knee + out * 7.0 + front_t * 1.0
    Fw = frame_z(out, along_t)
    steel.append(K.Ellipsoid(wing_c, (7.3, 6.4, 1.6), Fw))
    steel.append(K.Ellipsoid(wing_c + out * 1.0, (5.6, 1.0, 1.0), Fw))   # wing rib
    gold.append(K.Sphere(knee + front_t * 8.95, 1.3))
    gold.append(K.Sphere(wing_c + out * 1.55, 1.05))
    # greave with calf
    steel.append(K.RoundCone(knee + along_s * 4.0, ankle - along_s * 2.5, 7.2, 5.2))
    steel.append(K.Ellipsoid(knee + along_s * 15.0 - front_s * 2.0, (6.2, 7.0, 11.5), Fs))
    steel.append(K.Ellipsoid(ankle - along_s * 1.5, (5.4, 5.8, 4.4), Fs))   # ankle flare
    # sabaton: heel, five articulated lames, toe cap
    up = v3(0, 0, 1)
    lat = unit(np.cross(up, fdir))
    S0 = v3(ankle[0], ankle[1], sole_z)
    Ff = np.stack([fdir, lat, up], axis=1)
    foot = [K.Ellipsoid(S0 - fdir * 2.8 + up * 4.8, (5.6, 5.4, 5.3), Ff)]
    for i in range(5):
        t = 2.0 + 3.2 * i
        hgt = 8.0 - 1.0 * i
        foot.append(K.Ellipsoid(S0 + fdir * t + up * 1.2, (3.2, 5.9 - 0.12 * i, hgt), Ff))
    foot.append(K.Ellipsoid(S0 + fdir * 19.0 + up * 1.4, (6.8, 5.4, 3.9), Ff))
    foot.append(K.Ellipsoid(S0 + fdir * 22.6 + up * 1.2, (2.9, 3.8, 2.8), Ff))
    foot_u = K.Union(foot, k=0.0)
    sole_cut = K.HalfSpace((0, 0, sole_z), (0, 0, -1))
    steel.append(K.Intersect(foot_u, sole_cut))
    for p in steel:
        add("steel", p)
    for g in gold:
        add("gold", g)
    return K.Union(steel + gold, k=0.0, name="leg" + side), dict(hip=hip, knee=knee, ankle=ankle, fdir=fdir, out=out)


# ----------------------------------------------------------------------------
# torso
# ----------------------------------------------------------------------------
def torso():
    st, gd, lt = [], [], []
    Rt = R_TORSO
    st.append(K.Ellipsoid(Pv((0, 1.0, 0.0)), (18.0, 12.5, 11.5), R_PELVIS))
    # breastplate with medial ridge: intersection of two ellipsoids shifted outward
    chest = T((0, -0.5, 30.5))
    eL = K.Ellipsoid(chest + Rt @ v3(-4.5, 0, 0), (23.0, 14.8, 20.0), Rt @ rz(-9))
    eR = K.Ellipsoid(chest + Rt @ v3(4.5, 0, 0), (23.0, 14.8, 20.0), Rt @ rz(9))
    breast = K.Intersect(eL, eR, k=0.6)
    back = K.Ellipsoid(chest + Rt @ v3(0, 3.4, 1.0), (19.5, 12.5, 19.5), Rt)
    waist_core = K.Ellipsoid(T((0, 0.5, 10.0)), (17.2, 12.4, 12.0), Rt)
    st += [breast, back, waist_core]

    def plackart_region(P):
        q = K._local(P, chest, Rt)
        vtop = (q[:, 2] - F32(6.0) + F32(1.05) * np.abs(q[:, 0])) / F32(1.45)
        front = q[:, 1] + F32(2.0)
        return np.maximum(vtop, front)

    plack = K.Intersect(K.Lambda(plackart_region, chest - 40, chest + 40, "plackart"), K.Offset(breast, 1.5))
    # faulds: three lames stepping outward, with brass rivets at the front
    for i in range(3):
        c = T((0, 0.5 + 0.2 * i, 4.5 - 4.3 * i))
        Rf = Rt @ rx(-4)
        a, b = 18.0 + 1.1 * i, 13.4 + 0.9 * i
        st.append(ell_band(c, Rf, a, b, 2.4, rr=0.45))
        for ph in (-38.0, 38.0):
            p = c + Rf @ v3(a * math.sin(math.radians(ph)), -b * math.cos(math.radians(ph)), 0.9)
            gd.append(K.Sphere(p, 0.75))
    # belt + buckle
    belt_c = T((0, 0.3, 8.6))
    lt.append(ell_band(belt_c, Rt, 17.9, 13.3, 1.6, rr=0.4, bulge=4.0))
    gd.append(K.Box(belt_c + Rt @ v3(-4.8, -13.5, 0), (2.1, 0.75, 2.0), Rt @ rz(-16), rr=0.45))
    # gorget (stacked neck rings)
    for i in range(3):
        c = NECK_BASE + Rt @ v3(0, 0.2, 0.2 + 2.6 * i)
        st.append(ell_band(c, Rt, 12.4 - 1.35 * i, 10.8 - 1.15 * i, 1.45, rr=0.4))
    for p in st:
        add("steel", p)
    for g in gd:
        add("gold", g)
    for l in lt:
        add("leather", l)
    body = K.Union(st, k=0.0)
    body = K.Emboss(body, plack, 0.8, k=0.25)
    return K.Union([body] + gd + lt, k=0.0, name="torso")


# ----------------------------------------------------------------------------
# arms
# ----------------------------------------------------------------------------
def arm(side, wrist_local, pole_local, wing=True):
    s = 1 if side == "L" else -1
    sh = T((20.0 * s, 1.5, 45.5))
    elbow, wrist = two_bone_ik(sh, T(wrist_local), 31.0, 26.0, T(pole_local))
    ua = unit(elbow - sh)
    fa = unit(wrist - elbow)
    bend_n = np.cross(ua, fa)
    if np.linalg.norm(bend_n) < 1e-3:
        bend_n = R_TORSO @ v3(0, 1, 0)
    bend_n = unit(bend_n)
    elbow_back = unit(ua - fa)
    st, gd = [], []
    Rt = R_TORSO
    outv = Rt @ v3(s, 0, 0)
    # pauldron: dome + 3 lames on the outer side + haute-piece
    pd_c = sh + outv * 2.4 + Rt @ v3(0, 0.5, 2.8)
    Fp = frame_z(Rt @ v3(0.32 * s, 0, 1.0), Rt @ v3(0, -1, 0))
    st.append(K.Ellipsoid(pd_c, (12.0, 12.6, 8.8), Fp))
    backv = Rt @ v3(0, 1, 0)
    keep_out = K.Intersect(K.HalfSpace(sh - outv * 3.0, -outv), K.HalfSpace(sh + backv * 5.0, backv), k=2.0)
    for i in range(3):
        c = sh + outv * (3.4 + 0.6 * i) + Rt @ v3(0, 0.5, -3.6 - 3.8 * i)
        lame = ell_band(c, Fp, 10.6 - 0.5 * i, 11.0 - 0.5 * i, 1.9, rr=0.5, bulge=2.2)
        st.append(K.Intersect(lame, keep_out, k=1.5))
        gd.append(K.Sphere(c + Rt @ v3(0, -10.5 + 0.5 * i, 0.6), 0.8))
    hp = Rt @ v3(0, -1, 0)
    Fh = frame_x(hp, Rt @ v3(0, 0, 1))
    hp_poly = [(-7.0, -2.5), (7.0, -2.5), (6.2, 1.4), (-4.0, 2.6), (-6.8, 1.2)]
    st.append(K.ExtrudePoly(hp_poly, pd_c + outv * (-6.0) + Rt @ v3(0, 0, 7.6), Fh @ rx(90), 1.3, rr=0.9))
    # rerebrace, couter, vambrace
    st.append(K.RoundCone(sh + ua * 6.0, elbow - ua * 2.0, 6.5, 5.8))
    st.append(ell_band(elbow - ua * 6.5, frame_z(ua, elbow_back), 6.4, 6.4, 1.5, rr=0.4))
    st.append(K.Ellipsoid(elbow + elbow_back * 2.6, (5.6, 5.6, 6.0), frame_z(elbow_back, ua)))
    if wing:
        wing_c = elbow + bend_n * (5.9 * (1 if np.dot(bend_n, outv) > 0 else -1)) + elbow_back * 1.0
        wn = unit(wing_c - elbow)
        st.append(K.Ellipsoid(wing_c, (6.4, 5.8, 1.6), frame_z(wn, ua)))
        gd.append(K.Sphere(wing_c + wn * 1.35, 0.9))
    st.append(K.RoundCone(elbow + fa * 4.0, wrist - fa * 1.5, 5.4, 4.5))
    st.append(K.Cone(wrist + fa * 1.6, wrist - fa * 6.5, 4.6, 6.3, rr=0.45))
    for g in gd:
        add("gold", g)
    for p in st:
        add("steel", p)
    return st + gd, dict(sh=sh, elbow=elbow, wrist=wrist, ua=ua, fa=fa, bend_n=bend_n)


def fist(wrist, fa, grip_dir, dorsal_hint):
    """Armoured fist closed around a grip running along grip_dir."""
    g = unit(grip_dir)
    d = dorsal_hint - g * np.dot(dorsal_hint, g)
    d = unit(d)
    n = np.cross(g, d)
    if np.dot(n, fa) < 0:
        n = -n
    c = wrist + fa * 6.2
    R = np.stack([g, d, n], axis=1)
    parts = [K.Box(c + d * 0.9, (4.6, 3.0, 4.4), R, rr=2.0)]
    for i in range(4):
        fc = c + g * (-3.3 + 2.2 * i) - d * 0.6 + n * 2.9
        parts.append(K.Capsule(fc + d * 2.2, fc - d * 2.8, 1.3 - 0.05 * i))
    parts.append(K.Capsule(c + g * 3.6 + d * 1.6 - n * 2.2, c + g * 4.6 - d * 1.5 + n * 1.1, 1.3))
    for p in parts:
        add("steel", p)
    return parts, c, R


# ----------------------------------------------------------------------------
# sword
# ----------------------------------------------------------------------------
def sword(fist_c, g, n):
    """Longsword with its grip centred on fist_c, blade along +g, flat facing n."""
    g = unit(g)
    w = unit(np.cross(n, g))        # width direction of the blade (guard direction)
    nn = np.cross(g, w)
    R = np.stack([g, w, nn], axis=1)
    grip_a, grip_b = fist_c - g * 8.0, fist_c + g * 7.0
    lt = [K.Capsule(grip_a, grip_b, 1.75)]
    gd = []
    guard_c = fist_c + g * 8.2
    gd.append(K.Box(guard_c, (1.6, 2.6, 2.0), R, rr=0.7))                  # quillon block
    for s in (1, -1):
        pts = [guard_c, guard_c + w * 5.5 * s + g * 0.4, guard_c + w * 10.0 * s + g * 1.5]
        gd.append(K.Tube(K.catmull_rom(pts, 6), np.linspace(1.75, 1.55, len(K.catmull_rom(pts, 6)))))
        gd.append(K.Sphere(guard_c + w * 10.5 * s + g * 1.7, 2.1))
    pom_c = fist_c - g * 10.2
    gd.append(K.Cylinder(pom_c - nn * 1.7, pom_c + nn * 1.7, 3.3, rr=1.0))  # wheel pommel
    gd.append(K.Sphere(pom_c - g * 3.4, 1.4))
    # blade
    L = 86.0
    b0 = guard_c + g * 1.0

    def blade(P):
        q = K._local(P, b0, R)
        x, y, z = q[:, 0], q[:, 1], q[:, 2]
        t = np.clip(x / F32(L), 0, 1)
        tip = np.clip((t - F32(0.80)) / F32(0.20), 0, 1)
        wdt = F32(4.0) - F32(0.85) * t
        wdt = (wdt - F32(0.9)) * np.sqrt(np.maximum(F32(1.0) - tip * tip, F32(0.0))) + F32(0.9)
        tc = (F32(2.5) - F32(0.25) * t) * (F32(1.0) - F32(0.35) * tip)
        te = np.minimum(F32(0.95), tc * F32(0.95))
        kk = (tc - te) / wdt
        ay = np.sqrt(y * y + F32(0.09)) - F32(0.3)            # softened centre ridge
        d1 = np.abs(y) - wdt
        d2 = (np.abs(z) + kk * ay - tc) / np.sqrt(F32(1.0) + kk * kk)
        d = K.smax(d1, d2, 0.35)
        d = np.maximum(d, -x)
        d = np.maximum(d, x - F32(L))
        # fuller
        fl = (np.abs(y) - F32(1.2))
        fz = (tc - np.abs(z)) - F32(0.8)
        ful = np.maximum(K.smax(fl, fz, 0.3), np.maximum(x - F32(L * 0.62), F32(4.0) - x))
        d = K.smax(d, -ful, 0.3)
        return d

    lo, hi = K._aabb_of_points([b0 + w * sw + nn * sn + g * sg for sw in (-4.5, 4.5) for sn in (-2.5, 2.5) for sg in (0, L)])
    bl = K.Lambda(blade, lo - 1, hi + 1, "blade")
    add("steel", bl)
    for p in gd:
        add("gold", p)
    for p in lt:
        add("leather", p)
    return K.Union([bl] + gd + lt, k=0.0, name="sword"), dict(tip=b0 + g * L)


# ----------------------------------------------------------------------------
# shield (heater) with sun emblem
# ----------------------------------------------------------------------------
SH_W, SH_TOP = 58.0, 17.0


def heater_outline(W=SH_W, top_h=SH_TOP, n=40):
    """Heater shield outline centred near its middle; returns (M,2) CCW polygon."""
    R = W
    xc = W / 2 - R
    vc = 0.0
    pts = []
    pts.append((-W / 2, top_h))
    pts.append((W / 2, top_h))
    phi_end = math.acos(-xc / R)
    for i in range(n + 1):
        ph = phi_end * i / n
        pts.append((xc + R * math.cos(ph), vc - R * math.sin(ph)))
    # mirrored left side going back up (skip the duplicated tip)
    right = pts[2:]
    left = [(-x, y) for (x, y) in reversed(right[:-1])]
    poly = [pts[0], pts[1]] + right + left
    poly = np.array(poly)
    poly[:, 1] -= (top_h + (vc - R * math.sin(phi_end))) / 2   # centre vertically
    # ensure CCW
    area = 0.5 * np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1])
    if area < 0:
        poly = poly[::-1]
    return poly


def sun_shape_sd(xy, r_disc=8.5, n_rays=16, r_long=21.0, r_short=15.5):
    x, y = xy[:, 0], xy[:, 1]
    rr = np.sqrt(x * x + y * y)
    d = rr - F32(r_disc)
    ang = np.arctan2(y, x)
    sector = F32(2 * math.pi / n_rays)
    k = np.round(ang / sector)
    a0 = ang - k * sector
    xr = rr * np.cos(a0)
    yr = np.abs(rr * np.sin(a0))
    long_ray = (k.astype(np.int64) % 2) == 0
    rout = np.where(long_ray, F32(r_long), F32(r_short))
    hw = np.where(long_ray, F32(2.6), F32(1.9))
    # triangle from (r_disc-1, ±hw) to (rout, 0)
    x0 = F32(r_disc - 1.0)
    slope = hw / (rout - x0)
    edge = (yr - (rout - xr) * slope) / np.sqrt(F32(1.0) + slope * slope)
    tri = np.maximum(edge, np.maximum(x0 - xr, xr - rout))
    d = np.minimum(d, tri)
    return d


def shield(arm_info):
    fa = arm_info["fa"]
    wr = arm_info["wrist"]
    el = arm_info["elbow"]
    mid = 0.5 * (wr + el) + fa * 2.0
    up = v3(0, 0, 1)
    nface = unit(np.cross(up, fa))          # perpendicular to the forearm
    if np.dot(nface, v3(0, -1, 0)) < 0:
        nface = -nface
    nface = unit(nface + v3(0, 0, 0.12))    # tilt slightly up
    vax = unit(up - nface * np.dot(up, nface))
    uax = np.cross(vax, nface)
    Rs = np.stack([uax, vax, nface], axis=1)
    c = mid + nface * 7.2 + vax * 6.0
    poly = heater_outline()
    thick = 2.5
    Rc = 85.0

    def plate_q(P):
        q = K._local(P, c, Rs)
        qz = q[:, 2] + (q[:, 0] ** 2) / F32(2 * Rc)
        return q, qz

    def shield_body(P):
        q, qz = plate_q(P)
        d2 = K.sd_polygon(q[:, :2], poly)
        dz = np.abs(qz) - F32(thick)
        rr = F32(0.5)
        d2r = d2 + rr
        dzr = dz + rr
        out = np.sqrt(np.maximum(d2r, 0) ** 2 + np.maximum(dzr, 0) ** 2)
        ins = np.minimum(np.maximum(d2r, dzr), 0)
        base = out + ins - rr
        # raised rim on the front
        rim = K.smax(K.smax(-(d2 + F32(2.6)), d2, 0.35), np.abs(qz - F32(thick)) - F32(0.95), 0.35)
        # sun emblem on the front
        sun = K.smax(sun_shape_sd(q[:, :2] - np.array([0.0, 3.0], dtype=F32)),
                     np.abs(qz - F32(thick)) - F32(0.85), 0.3)
        return K.smin(base, np.minimum(rim, sun), 0.25)

    lo, hi = K._aabb_of_points(c + np.c_[poly, np.zeros(len(poly))] @ Rs.T)
    lo, hi = lo - 8, hi + 8
    body = K.Lambda(shield_body, lo, hi, "shield")

    def r_sun(P):
        q, qz = plate_q(P)
        r = np.maximum(sun_shape_sd(q[:, :2] - np.array([0.0, 3.0], dtype=F32)) - F32(0.15),
                       F32(0.7) - qz)
        return np.maximum(r, qz - F32(thick + 1.5))

    def r_paint(P):
        q, qz = plate_q(P)
        d2 = K.sd_polygon(q[:, :2], poly)
        return np.maximum(np.maximum(d2 + F32(2.6), F32(0.1) - qz), qz - F32(thick + 1.5))

    def r_rim(P):
        q, qz = plate_q(P)
        d2 = K.sd_polygon(q[:, :2], poly)
        return np.maximum(np.maximum(-(d2 + F32(2.6)), d2 - F32(0.5)), np.abs(qz) - F32(thick + 1.6))

    def r_back(P):
        q, qz = plate_q(P)
        d2 = K.sd_polygon(q[:, :2], poly)
        r = np.maximum(d2 + F32(0.2), qz - F32(0.1))
        return np.maximum(r, -qz - F32(thick + 0.8))

    add("gold", K.Lambda(r_sun, lo, hi))
    add("shield_paint", K.Lambda(r_paint, lo, hi))
    add("steel", K.Lambda(r_rim, lo, hi))
    add("leather", K.Lambda(r_back, lo, hi))
    # arm straps connecting forearm and shield back
    straps = []
    for t in (0.25, 0.75):
        p = el + (wr - el) * t
        straps.append(K.Box(p + nface * 3.2, (2.0, 4.9, 3.6), np.stack([fa, unit(np.cross(nface, fa)), nface], axis=1), rr=0.8))
    for s_ in straps:
        add("leather", s_)
    return K.Union([body] + straps, k=0.6, name="shield"), dict(c=c, R=Rs)


# ----------------------------------------------------------------------------
# helmet (armet-like with pointed visor), scaled by HS
# ----------------------------------------------------------------------------
def helmet():
    st, gd = [], []
    Rh = R_HEAD

    def E(c, r, R=None):
        return K.Ellipsoid(H(c), tuple(np.asarray(r) * HS), Rh if R is None else R)

    skull = E((0, 1.2, 2.0), (10.6, 12.6, 12.8))
    comb = K.Intersect(E((0, 1.2, 2.0), (11.6, 13.8, 14.2)),
                       K.Box(H((0, 1.2, 9.0)), (0.6 * HS, 16.0 * HS, 8.0 * HS), Rh, rr=0.3), k=0.3)
    vis_c = (0, -5.5, -1.5)
    vL = K.Ellipsoid(H(vis_c) + Rh @ v3(-2.8 * HS, 0, 0), tuple(np.array((11.0, 10.5, 9.8)) * HS), Rh @ rz(-14))
    vR = K.Ellipsoid(H(vis_c) + Rh @ v3(2.8 * HS, 0, 0), tuple(np.array((11.0, 10.5, 9.8)) * HS), Rh @ rz(14))
    visor = K.Intersect(vL, vR, k=0.4)
    beakL = E((-1.6, -10.0, -3.2), (6.6, 6.2, 6.4), Rh @ rz(-22))
    beakR = E((1.6, -10.0, -3.2), (6.6, 6.2, 6.4), Rh @ rz(22))
    beak = K.Intersect(beakL, beakR, k=0.3)
    bevor = E((0, -3.5, -9.0), (9.2, 9.6, 5.8))
    neck = K.RoundCone(NECK_TOP - R_TORSO @ v3(0, 0, 4), H((0, 1.0, -9.0)), 8.6, 8.4 * HS)
    # rondel: small disc on a short stem at the back of the helmet (armet feature)
    rondel_c = H((0, 13.6, -5.5))
    rn = unit(R_HEAD @ v3(0, 1, -0.15))
    rondel = K.Cylinder(rondel_c - rn * 0.5, rondel_c + rn * 0.5, 3.4 * HS, rr=0.45)
    stem = K.Capsule(H((0, 11.0, -4.8)), rondel_c, 1.0)
    st += [skull, comb, visor, beak, bevor, neck, stem, rondel]
    helm = K.Union(st[:6], k=0.5)

    def slit(P):
        q = K._local(P, HEAD_C, Rh) / F32(HS)
        band = np.abs(q[:, 2] - F32(2.2)) - F32(1.0)
        front = q[:, 1] + F32(5.0)
        side = np.abs(q[:, 0]) - F32(9.0)
        return np.maximum(np.maximum(band, front), side) * F32(HS)

    slit_n = K.Lambda(slit, HEAD_C - 24, HEAD_C + 24, "slit")
    shell_cut = K.Intersect(slit_n, helm, k=0.0)
    inner = K.Offset(helm, -2.0)
    slit_tool = K.Subtract(shell_cut, inner)
    helm_cut = K.SubtractMany(helm, [slit_tool], k=0.15)
    breaths = []
    for i in range(3):
        for j in range(3):
            target = H((-3.0 - 2.5 * j, -9.0 + 1.4 * j, -1.6 - 2.4 * i))
            o = target + R_HEAD @ v3(-6.0, -8.0, 0.0)
            hit = K.raycast(helm, o, target - o)[0]
            if np.any(np.isnan(hit)):
                continue
            nrm = K.gradient(helm, hit)[0].astype(np.float64)
            breaths.append(K.Capsule(hit + nrm * 1.2, hit - nrm * 1.2, 0.95))
    helm_cut = K.SubtractMany(helm_cut, breaths, k=0.1)
    for s in (1, -1):
        gd.append(K.Sphere(H((10.6 * s, -1.0, 1.5)), 1.4))
    rivet_ring = [K.Sphere(rondel_c + rn * 0.55, 0.9)]
    gd += rivet_ring
    for g in gd:
        add("gold", g)
    add("steel", helm_cut)
    add("steel", stem)
    add("steel", rondel)
    return K.Union([helm_cut, stem, rondel] + gd, k=0.0, name="helmet")


# ----------------------------------------------------------------------------
# cloak: draped over the back of the shoulders, pipe folds, wind-swept hem
# ----------------------------------------------------------------------------
def cloak():
    Rt = R_TORSO
    z_top0, z_sh, z_bot = 52.5, 46.0, -95.0     # torso-local: collar, shoulder line, hem

    def shape(z):
        t = np.clip((z_sh - z) / (z_sh - z_bot), 0, 1)          # 0 at shoulders, 1 at hem
        u = np.clip((z - z_sh) / (z_top0 - z_sh), 0, 1)          # 0 at shoulders, 1 at collar
        # hugs the back plate under the pauldrons, then falls and flares
        a = (F32(30.5) + F32(13.0) * t ** 0.9) * (F32(1.0) - u) + F32(27.0) * u
        b = (F32(12.5) + F32(26.0) * t ** 0.8) * (F32(1.0) - u) + F32(11.3) * u
        xc = F32(-10.0) * t ** 1.8
        yc = F32(1.5) + F32(10.0) * t ** 1.5
        A = F32(1.1) + F32(7.0) * t
        # near the top the cloth wraps forward under the pauldrons to the clasps
        half = (F32(math.radians(100)) - F32(math.radians(20)) * t
                + F32(math.radians(28)) * np.clip(F32(1.0) - t / F32(0.08), 0, 1) ** 1.5)
        thc = F32(-0.38) * t ** 1.5                               # swing toward the right side
        return t, a, b, xc, yc, A, half, thc

    def implicit(x, y, z):
        t, a, b, xc, yc, A, half, thc = shape(z)
        dx, dy = x - xc, y - yc
        rho = np.sqrt(dx * dx + dy * dy) + F32(1e-6)
        th = np.arctan2(dx, dy)                       # 0 = straight back
        ell = a * b / np.sqrt((b * np.sin(th)) ** 2 + (a * np.cos(th)) ** 2)
        thf = (th - thc) * (F32(1.0) - F32(0.2) * t)  # folds fan out from the shoulders
        fold = (F32(0.58) * np.sin(F32(9.0) * thf + F32(0.8) * t)
                + F32(0.27) * np.sin(F32(15.0) * thf + F32(2.1) - F32(1.3) * t)
                + F32(0.30) * np.sin(F32(4.4) * thf + F32(1.3) + F32(0.6) * t))
        return rho - (ell + A * fold), th - thc, rho, t, half

    thick = 2.0

    def cloak_sd(P):
        q = K._local(P, WAIST, Rt)
        x, y, z = q[:, 0], q[:, 1], q[:, 2]
        f, th, rho, t, half = implicit(x, y, z)
        e = F32(0.25)
        gx = (implicit(x + e, y, z)[0] - implicit(x - e, y, z)[0]) / (2 * e)
        gy = (implicit(x, y + e, z)[0] - implicit(x, y - e, z)[0]) / (2 * e)
        gz = (implicit(x, y, z + e)[0] - implicit(x, y, z - e)[0]) / (2 * e)
        g = np.sqrt(gx * gx + gy * gy + gz * gz) + F32(1e-6)
        hem = np.clip((z - F32(z_bot)) / F32(6.0), 0, 1)
        th_ = F32(thick) * (F32(1.0) + F32(0.45) * (F32(1.0) - hem))
        d_shell = (np.abs(f) - th_) / g
        d_ang = (np.abs(th) - half) * rho
        zb = (F32(z_bot) + F32(5.0) * np.sin(F32(2.5) * th + F32(0.6)) + F32(2.2) * np.sin(F32(6.0) * th + F32(1.2))
              + F32(9.0) * np.clip(-th / F32(1.3), 0, 1) ** 1.5)
        d_bot = zb - z
        d_top = z - (F32(z_top0) - F32(9.0) * np.sin(th) ** 2)
        d = K.smax(d_shell, d_ang, 0.9)
        d = K.smax(d, d_bot, 0.9)
        d = K.smax(d, d_top, 0.9)
        return d

    corners = np.array([[sx, sy, sz] for sx in (-75.0, 65.0) for sy in (-50.0, 80.0) for sz in (z_bot - 14.0, z_top0 + 6.0)])
    wc = WAIST + corners @ Rt.T
    cl = K.Lambda(cloak_sd, wc.min(axis=0), wc.max(axis=0), "cloak")
    cl = K.Intersect(cl, K.HalfSpace((0, 0, 0.6), (0, 0, -1)))
    add("cloak", cl)
    # clasps: brass discs where the cloak meets the front of the shoulders
    clasps = []
    for s in (1, -1):
        p = T((13.0 * s, -9.5, 47.0))
        nrm = unit(R_TORSO @ v3(0.35 * s, -1.0, 0.25))
        clasps.append(K.Cylinder(p - nrm * 0.6, p + nrm * 0.9, 2.3, rr=0.5))
    for c_ in clasps:
        add("gold", c_)
    return K.Union([cl] + clasps, k=0.0, name="cloak")


# ----------------------------------------------------------------------------
# assemble
# ----------------------------------------------------------------------------
def build():
    _parts.clear()
    groups = []
    b = base_node()
    add("stone", b)
    groups.append(b)
    for sd in ("L", "R"):
        node, _ = leg(sd)
        groups.append(node)
    groups.append(torso())
    armL, infoL = arm("L", (1.0, -27.0, 21.0), (45.0, -6.0, 8.0), wing=False)
    armR, infoR = arm("R", (-25.0, -21.0, 11.0), (-48.0, 22.0, 25.0))
    # right fist + sword
    blade_dir = unit(R_TORSO @ v3(-0.52, -0.30, 0.80))
    dorsal = unit(np.cross(infoR["fa"], blade_dir))
    if np.dot(dorsal, R_TORSO @ v3(-1, 0, 0)) < 0:
        dorsal = -dorsal
    fparts, fc, Rf = fist(infoR["wrist"], infoR["fa"], blade_dir, dorsal)
    sw, swinfo = sword(fc, blade_dir, dorsal)
    # left fist (behind the shield)
    lparts, lc, _ = fist(infoL["wrist"], infoL["fa"], v3(0, 0, 1), -infoL["bend_n"])
    shd, shinfo = shield(infoL)
    groups += [K.Union(armL + lparts, k=0.0, name="armL"), K.Union(armR + fparts, k=0.0, name="armR"), sw, shd]
    groups.append(helmet())
    groups.append(cloak())
    body = K.Union(groups, k=0.0, name="figure")
    info = dict(sword=swinfo, shield=shinfo, armL=infoL, armR=infoR)
    return body, dict(_parts), info


def regions(parts):
    """Union of the components of each colour part."""
    return {p: K.Union(nodes, k=0.0) for p, nodes in parts.items() if nodes}


def make_fields(body, parts):
    regs = regions(parts)
    order = [p for p in PART_ORDER if p in regs or p == "steel"]

    def fn(P, lo, hi):
        b = body.ev(P, lo, hi)
        out = {"solid": b}
        acc = None    # union of higher-priority regions
        for p in order:
            if p == "steel":
                continue
            r = regs[p].ev(P, lo, hi) if regs[p].touches(lo, hi) else np.full(len(P), BIG, dtype=F32)
            f = np.maximum(b, r)
            if acc is not None:
                f = np.maximum(f, -acc)
                acc = np.minimum(acc, r)
            else:
                acc = r
            out[p] = f
        out["steel"] = np.maximum(b, -acc) if acc is not None else b
        return out

    names = ["solid"] + [p for p in order]
    return fn, names
