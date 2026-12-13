"""
sdfkit — a small signed-distance-field modelling kernel (numpy only).

Every node answers ``ev(P, lo, hi)``: P is an (N, 3) float32 array of query
points and (lo, hi) the axis-aligned box that contains them.  Composite
nodes skip children whose bounding box (grown by the blend radius plus the
global culling pad) does not touch that box, so large scenes stay fast.

Distances are in model units (this project models in centimetres of a
real-size figure and scales to miniature size on export).
"""
from __future__ import annotations

import math
import numpy as np

F32 = np.float32
BIG = F32(1.0e5)

# Culling pad: children farther than (k + PAD) from the query box are skipped.
# The mesher sets it from the voxel size; it must exceed a couple of voxels.
PAD = 1.0


def set_pad(v: float) -> None:
    global PAD
    PAD = float(v)


# ----------------------------------------------------------------------------
# small vector helpers
# ----------------------------------------------------------------------------
def v3(*a) -> np.ndarray:
    if len(a) == 1:
        return np.asarray(a[0], dtype=np.float64).reshape(3)
    return np.asarray(a, dtype=np.float64).reshape(3)


def unit(v) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v)
    if n == 0:
        raise ValueError("zero vector")
    return v / n


def rot_axis(axis, deg) -> np.ndarray:
    """Rotation matrix (Rodrigues) about ``axis`` by ``deg`` degrees."""
    a = unit(axis)
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    x, y, z = a
    C = 1 - c
    return np.array([
        [c + x * x * C, x * y * C - z * s, x * z * C + y * s],
        [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
        [z * x * C - y * s, z * y * C + x * s, c + z * z * C],
    ])


def rx(d):
    return rot_axis((1, 0, 0), d)


def ry(d):
    return rot_axis((0, 1, 0), d)


def rz(d):
    return rot_axis((0, 0, 1), d)


def frame_z(z, x_hint=(1, 0, 0)) -> np.ndarray:
    """Orthonormal frame (columns x, y, z) whose z axis is ``z``."""
    z = unit(z)
    xh = np.asarray(x_hint, dtype=np.float64)
    x = xh - z * np.dot(xh, z)
    if np.linalg.norm(x) < 1e-6:
        alt = np.array([0.0, 1.0, 0.0]) if abs(z[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
        x = alt - z * np.dot(alt, z)
    x = unit(x)
    y = np.cross(z, x)
    return np.stack([x, y, z], axis=1)


def frame_x(x, z_hint=(0, 0, 1)) -> np.ndarray:
    """Orthonormal frame (columns x, y, z) whose x axis is ``x``."""
    x = unit(x)
    zh = np.asarray(z_hint, dtype=np.float64)
    z = zh - x * np.dot(zh, x)
    if np.linalg.norm(z) < 1e-6:
        alt = np.array([0.0, 1.0, 0.0])
        z = alt - x * np.dot(alt, x)
    z = unit(z)
    y = np.cross(z, x)
    return np.stack([x, y, z], axis=1)


def _overlap(alo, ahi, blo, bhi, r) -> bool:
    return bool(np.all(alo - r <= bhi) and np.all(blo <= ahi + r))


def _local(P, c, R):
    """World points -> local coordinates of a frame (columns of R) at c."""
    return ((P - c.astype(F32)) @ R.astype(F32)).astype(F32, copy=False)


def _aabb_of_points(pts):
    pts = np.asarray(pts, dtype=np.float64)
    return pts.min(axis=0), pts.max(axis=0)


def _box_corners(lo, hi):
    return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])


# ----------------------------------------------------------------------------
# smooth boolean helpers (quadratic polynomial smin: exact min when |a-b|>=k)
# ----------------------------------------------------------------------------
def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(F32(k) - np.abs(a - b), F32(0)) / F32(k)
    return np.minimum(a, b) - h * h * F32(k * 0.25)


def smax(a, b, k):
    if k <= 0:
        return np.maximum(a, b)
    h = np.maximum(F32(k) - np.abs(a - b), F32(0)) / F32(k)
    return np.maximum(a, b) + h * h * F32(k * 0.25)


# ----------------------------------------------------------------------------
# base node
# ----------------------------------------------------------------------------
class Node:
    lo: np.ndarray
    hi: np.ndarray
    name: str = ""

    def ev(self, P, lo, hi):  # pragma: no cover - abstract
        raise NotImplementedError

    def __call__(self, P):
        P = np.asarray(P, dtype=F32)
        if P.ndim == 1:
            P = P[None, :]
        return self.ev(P, P.min(axis=0), P.max(axis=0))

    def touches(self, lo, hi, r=0.0) -> bool:
        return _overlap(self.lo, self.hi, lo, hi, r + PAD)

    # sugar
    def __or__(self, o):
        return Union([self, o])

    def __sub__(self, o):
        return Subtract(self, o)

    def __and__(self, o):
        return Intersect(self, o)


# ----------------------------------------------------------------------------
# primitives
# ----------------------------------------------------------------------------
class Sphere(Node):
    def __init__(self, c, r):
        self.c = v3(c)
        self.r = float(r)
        self.lo, self.hi = self.c - self.r, self.c + self.r

    def ev(self, P, lo, hi):
        return np.linalg.norm(P - self.c.astype(F32), axis=1) - F32(self.r)


class Ellipsoid(Node):
    """Ellipsoid with semi-axes ``radii`` along the columns of ``R``."""

    def __init__(self, c, radii, R=None):
        self.c = v3(c)
        self.r = v3(radii)
        self.R = np.eye(3) if R is None else np.asarray(R, dtype=np.float64)
        half = np.sqrt(((self.R * self.r[None, :]) ** 2).sum(axis=1))
        self.lo, self.hi = self.c - half, self.c + half

    def ev(self, P, lo, hi):
        q = _local(P, self.c, self.R)
        r = self.r.astype(F32)
        k0 = np.linalg.norm(q / r, axis=1)
        k1 = np.linalg.norm(q / (r * r), axis=1)
        k1 = np.maximum(k1, F32(1e-9))
        return k0 * (k0 - F32(1.0)) / k1


class RoundCone(Node):
    """Capsule-like solid between a (radius ra) and b (radius rb). Exact SDF (I. Quilez)."""

    def __init__(self, a, b, ra, rb=None):
        self.a = v3(a)
        self.b = v3(b)
        self.ra = float(ra)
        self.rb = float(ra if rb is None else rb)
        ba = self.b - self.a
        self.l2 = float(np.dot(ba, ba))
        if self.l2 < 1e-12:
            self.l2 = 1e-12
        rr = self.ra - self.rb
        if rr * rr >= self.l2:  # one sphere swallows the other -> treat as sphere
            self.degenerate = True
        else:
            self.degenerate = False
        lo = np.minimum(self.a - self.ra, self.b - self.rb)
        hi = np.maximum(self.a + self.ra, self.b + self.rb)
        self.lo, self.hi = lo, hi

    def ev(self, P, lo, hi):
        a = self.a.astype(F32)
        if self.degenerate:
            if self.ra >= self.rb:
                return np.linalg.norm(P - a, axis=1) - F32(self.ra)
            return np.linalg.norm(P - self.b.astype(F32), axis=1) - F32(self.rb)
        ba = (self.b - self.a).astype(F32)
        l2 = F32(self.l2)
        rr = F32(self.ra - self.rb)
        a2 = l2 - rr * rr
        il2 = F32(1.0) / l2
        pa = P - a
        y = pa @ ba
        z = y - l2
        xv = pa * l2 - y[:, None] * ba[None, :]
        x2 = np.einsum("ij,ij->i", xv, xv)
        y2 = y * y * l2
        z2 = z * z * l2
        k = np.sign(rr) * rr * rr * x2
        d3 = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - F32(self.ra)
        d1 = np.sqrt(x2 + z2) * il2 - F32(self.rb)
        d2 = np.sqrt(x2 + y2) * il2 - F32(self.ra)
        out = np.where(np.sign(y) * a2 * y2 < k, d2, d3)
        out = np.where(np.sign(z) * a2 * z2 > k, d1, out)
        return out.astype(F32, copy=False)


def Capsule(a, b, r):
    return RoundCone(a, b, r, r)


class Box(Node):
    """Rounded box: half extents ``half`` along the columns of R, edge radius ``rr``."""

    def __init__(self, c, half, R=None, rr=0.0):
        self.c = v3(c)
        self.h = v3(half)
        self.R = np.eye(3) if R is None else np.asarray(R, dtype=np.float64)
        self.rr = float(rr)
        ext = np.abs(self.R) @ self.h
        self.lo, self.hi = self.c - ext, self.c + ext

    def ev(self, P, lo, hi):
        q = np.abs(_local(P, self.c, self.R)) - (self.h - self.rr).astype(F32)
        outside = np.linalg.norm(np.maximum(q, 0), axis=1)
        inside = np.minimum(q.max(axis=1), 0)
        return outside + inside - F32(self.rr)


class Cylinder(Node):
    """Capped cylinder from a to b, radius r, edges rounded by rr."""

    def __init__(self, a, b, r, rr=0.0):
        self.a, self.b = v3(a), v3(b)
        self.c = 0.5 * (self.a + self.b)
        axis = self.b - self.a
        self.hlen = 0.5 * float(np.linalg.norm(axis))
        self.R = frame_z(axis)
        self.r = float(r)
        self.rr = float(rr)
        ext = np.abs(self.R) @ np.array([self.r, self.r, self.hlen])
        self.lo, self.hi = self.c - ext, self.c + ext

    def ev(self, P, lo, hi):
        q = _local(P, self.c, self.R)
        dr = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - F32(self.r - self.rr)
        dz = np.abs(q[:, 2]) - F32(self.hlen - self.rr)
        outside = np.sqrt(np.maximum(dr, 0) ** 2 + np.maximum(dz, 0) ** 2)
        inside = np.minimum(np.maximum(dr, dz), 0)
        return outside + inside - F32(self.rr)


class Cone(Node):
    """Truncated cone (frustum) from a (radius ra) to b (radius rb), rounded edges rr."""

    def __init__(self, a, b, ra, rb, rr=0.0):
        self.a, self.b = v3(a), v3(b)
        axis = self.b - self.a
        self.h = float(np.linalg.norm(axis))
        self.R = frame_z(axis)
        self.ra, self.rb, self.rr = float(ra), float(rb), float(rr)
        m = max(ra, rb)
        lo = np.minimum(self.a, self.b) - m
        hi = np.maximum(self.a, self.b) + m
        self.lo, self.hi = lo, hi

    def ev(self, P, lo, hi):
        # exact capped cone (Quilez sdCappedCone) with rounding by shrinking
        q = _local(P, self.a, self.R)
        rr = F32(self.rr)
        ra, rb = F32(self.ra) - rr, F32(self.rb) - rr
        h = F32(self.h * 0.5) - rr
        x = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2)
        y = q[:, 2] - F32(self.h * 0.5)
        k1 = np.array([rb, h], dtype=F32)
        k2 = np.array([rb - ra, F32(2.0) * h], dtype=F32)
        cax = x - np.minimum(x, np.where(y < 0, ra, rb))
        cay = np.abs(y) - h
        k2d = F32(np.dot(k2, k2))
        t = np.clip(((k1[0] - x) * k2[0] + (k1[1] - y) * k2[1]) / k2d, 0, 1)
        cbx = x - k1[0] + k2[0] * t
        cby = y - k1[1] + k2[1] * t
        s = np.where((cbx < 0) & (cay < 0), F32(-1), F32(1))
        d = s * np.sqrt(np.minimum(cax * cax + cay * cay, cbx * cbx + cby * cby))
        return d - rr


class Torus(Node):
    """Torus in the plane spanned by the first two columns of R."""

    def __init__(self, c, R, major, minor, minor_z=None):
        self.c = v3(c)
        self.R = np.asarray(R, dtype=np.float64)
        self.M, self.m = float(major), float(minor)
        self.mz = float(minor if minor_z is None else minor_z)
        e = self.M + max(self.m, self.mz)
        ext = np.abs(self.R) @ np.array([e, e, self.mz])
        self.lo, self.hi = self.c - ext, self.c + ext

    def ev(self, P, lo, hi):
        q = _local(P, self.c, self.R)
        a = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - F32(self.M)
        b = q[:, 2] * F32(self.m / self.mz)
        return np.sqrt(a * a + b * b) - F32(self.m)


# ---------------------------------------------------------------- 2-D helpers
def sd_polygon(xy, poly):
    """Signed distance from 2-D points xy (N,2) to a simple polygon (M,2)."""
    poly = np.asarray(poly, dtype=F32)
    px, py = xy[:, 0], xy[:, 1]
    d = (px - poly[0, 0]) ** 2 + (py - poly[0, 1]) ** 2
    s = np.ones_like(px)
    n = len(poly)
    j = n - 1
    for i in range(n):
        ex, ey = poly[j, 0] - poly[i, 0], poly[j, 1] - poly[i, 1]
        wx, wy = px - poly[i, 0], py - poly[i, 1]
        ee = ex * ex + ey * ey
        t = np.clip((wx * ex + wy * ey) / (ee if ee > 0 else F32(1e-12)), 0, 1)
        bx, by = wx - ex * t, wy - ey * t
        d = np.minimum(d, bx * bx + by * by)
        c1 = py >= poly[i, 1]
        c2 = py < poly[j, 1]
        c3 = ex * wy > ey * wx
        flip = (c1 & c2 & c3) | (~c1 & ~c2 & ~c3)
        s = np.where(flip, -s, s)
        j = i
    return s * np.sqrt(d)


class ExtrudePoly(Node):
    """Planar polygon (in the frame's x/y) extruded ±h along the frame z,
    all edges rounded with radius rr.  Optional linear taper of thickness
    (h scaled by (1 - taper * x_normalised))."""

    def __init__(self, poly, origin, R, h, rr=0.0):
        self.poly = np.asarray(poly, dtype=np.float64)
        self.o = v3(origin)
        self.R = np.asarray(R, dtype=np.float64)
        self.h = float(h)
        self.rr = float(rr)
        pts3 = np.concatenate([
            np.c_[self.poly, np.full(len(self.poly), -self.h)],
            np.c_[self.poly, np.full(len(self.poly), self.h)],
        ])
        wp = self.o + pts3 @ self.R.T
        self.lo, self.hi = _aabb_of_points(wp)

    def ev(self, P, lo, hi):
        q = _local(P, self.o, self.R)
        d2 = sd_polygon(q[:, :2], self.poly) + F32(self.rr)
        dz = np.abs(q[:, 2]) - F32(self.h - self.rr)
        outside = np.sqrt(np.maximum(d2, 0) ** 2 + np.maximum(dz, 0) ** 2)
        inside = np.minimum(np.maximum(d2, dz), 0)
        return outside + inside - F32(self.rr)


# ---------------------------------------------------------------- curves
def catmull_rom(points, samples_per_seg=8, closed=False):
    """Centripetal-ish Catmull-Rom resampling of control points (n,d)."""
    P = np.asarray(points, dtype=np.float64)
    if closed:
        P = np.vstack([P[-1], P, P[0], P[1]])
    else:
        P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2])
    return np.array(out)


class Tube(Node):
    """Union of round cones through a poly-line with per-point radii."""

    def __init__(self, pts, radii, k=0.0):
        self.pts = np.asarray(pts, dtype=np.float64)
        rad = np.broadcast_to(np.asarray(radii, dtype=np.float64), (len(self.pts),)).copy()
        self.rad = rad
        self.k = float(k)
        self.segs = [RoundCone(self.pts[i], self.pts[i + 1], rad[i], rad[i + 1])
                     for i in range(len(self.pts) - 1)]
        self.lo = np.min([s.lo for s in self.segs], axis=0)
        self.hi = np.max([s.hi for s in self.segs], axis=0)

    def ev(self, P, lo, hi):
        out = None
        for s in self.segs:
            if not s.touches(lo, hi, self.k):
                continue
            d = s.ev(P, lo, hi)
            out = d if out is None else smin(out, d, self.k)
        if out is None:
            return np.full(len(P), BIG, dtype=F32)
        return out


# ----------------------------------------------------------------------------
# operators
# ----------------------------------------------------------------------------
class Union(Node):
    def __init__(self, children, k=0.0, name=""):
        self.children = [c for c in children if c is not None]
        self.k = float(k)
        self.name = name
        self.lo = np.min([c.lo for c in self.children], axis=0) - self.k
        self.hi = np.max([c.hi for c in self.children], axis=0) + self.k

    def ev(self, P, lo, hi):
        out = None
        for c in self.children:
            if not c.touches(lo, hi, self.k):
                continue
            d = c.ev(P, lo, hi)
            out = d if out is None else smin(out, d, self.k)
        if out is None:
            return np.full(len(P), BIG, dtype=F32)
        return out


class Subtract(Node):
    def __init__(self, a, b, k=0.0):
        self.a, self.b, self.k = a, b, float(k)
        self.lo, self.hi = a.lo, a.hi

    def ev(self, P, lo, hi):
        if not self.a.touches(lo, hi, self.k):
            return np.full(len(P), BIG, dtype=F32)
        d = self.a.ev(P, lo, hi)
        if self.b.touches(lo, hi, self.k):
            d = smax(d, -self.b.ev(P, lo, hi), self.k)
        return d


class SubtractMany(Node):
    def __init__(self, a, tools, k=0.0):
        self.a, self.tools, self.k = a, [t for t in tools if t is not None], float(k)
        self.lo, self.hi = a.lo, a.hi

    def ev(self, P, lo, hi):
        if not self.a.touches(lo, hi, self.k):
            return np.full(len(P), BIG, dtype=F32)
        d = self.a.ev(P, lo, hi)
        for t in self.tools:
            if t.touches(lo, hi, self.k):
                d = smax(d, -t.ev(P, lo, hi), self.k)
        return d


class Intersect(Node):
    def __init__(self, a, b, k=0.0):
        self.a, self.b, self.k = a, b, float(k)
        self.lo = np.maximum(a.lo, b.lo)
        self.hi = np.minimum(a.hi, b.hi)
        if np.any(self.lo > self.hi):  # empty: keep a degenerate box
            self.hi = self.lo.copy()

    def ev(self, P, lo, hi):
        if not (self.a.touches(lo, hi, self.k) and self.b.touches(lo, hi, self.k)):
            return np.full(len(P), BIG, dtype=F32)
        return smax(self.a.ev(P, lo, hi), self.b.ev(P, lo, hi), self.k)


class Offset(Node):
    """Grow (t>0) or shrink (t<0) a solid."""

    def __init__(self, a, t):
        self.a, self.t = a, float(t)
        g = max(self.t, 0.0)
        self.lo, self.hi = a.lo - g, a.hi + g

    def touches(self, lo, hi, r=0.0):
        return _overlap(self.lo, self.hi, lo, hi, r + PAD)

    def ev(self, P, lo, hi):
        return self.a.ev(P, lo, hi) - F32(self.t)


class Emboss(Node):
    """Raise the surface of ``base`` by ``h`` inside ``region`` (a solid)."""

    def __init__(self, base, region, h, k=0.0, k_join=0.0):
        self.base, self.region, self.h, self.k = base, region, float(h), float(k)
        self.kj = float(k_join)
        self.lo = base.lo - self.h
        self.hi = base.hi + self.h

    def ev(self, P, lo, hi):
        d = self.base.ev(P, lo, hi)
        if self.region.touches(lo, hi, self.k + self.h):
            r = self.region.ev(P, lo, hi)
            raised = smax(d - F32(self.h), r, self.k)
            d = smin(d, raised, self.kj)
        return d


class Xform(Node):
    """Place a child defined in local coordinates: world = R @ local + t."""

    def __init__(self, child, R=None, t=(0, 0, 0)):
        self.child = child
        self.R = np.eye(3) if R is None else np.asarray(R, dtype=np.float64)
        self.t = v3(t)
        corners = _box_corners(child.lo, child.hi) @ self.R.T + self.t
        self.lo, self.hi = _aabb_of_points(corners)

    def ev(self, P, lo, hi):
        q = _local(P, self.t, self.R)
        corners = _box_corners(lo, hi)
        lc = (corners - self.t) @ self.R
        llo, lhi = lc.min(axis=0), lc.max(axis=0)
        return self.child.ev(q, llo, lhi)


class Displace(Node):
    """Add a displacement field f(P) (|f| <= amp) to a child distance."""

    def __init__(self, child, func, amp):
        self.child, self.func, self.amp = child, func, float(amp)
        self.lo, self.hi = child.lo - self.amp, child.hi + self.amp

    def ev(self, P, lo, hi):
        if not self.child.touches(lo, hi, self.amp):
            return np.full(len(P), BIG, dtype=F32)
        return self.child.ev(P, lo, hi) + self.func(P).astype(F32, copy=False)


class Lambda(Node):
    """Arbitrary vectorised SDF function with a declared bounding box."""

    def __init__(self, func, lo, hi, name=""):
        self.func = func
        self.lo, self.hi = v3(lo), v3(hi)
        self.name = name

    def ev(self, P, lo, hi):
        return self.func(P).astype(F32, copy=False)


class HalfSpace(Node):
    """Solid on the side of the plane opposite to normal n (n·(p-o) <= 0)."""

    def __init__(self, o, n, extent=1e4):
        self.o, self.n = v3(o), unit(n)
        self.lo = np.full(3, -extent)
        self.hi = np.full(3, extent)

    def ev(self, P, lo, hi):
        return (P - self.o.astype(F32)) @ self.n.astype(F32)


# ----------------------------------------------------------------------------
# value noise (for stone / fabric texture)
# ----------------------------------------------------------------------------
def _hash3(ix, iy, iz, seed=0):
    h = (ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 144665) & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF).astype(np.float32) / F32(0xFFFFFF)


def value_noise3(P, scale, seed=0):
    """Smooth value noise in [-1, 1]."""
    q = P.astype(np.float64) / scale
    i = np.floor(q).astype(np.int64)
    f = (q - i).astype(F32)
    u = f * f * (3 - 2 * f)
    out = np.zeros(len(P), dtype=F32)
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (u[:, 0] if dx else 1 - u[:, 0]) * (u[:, 1] if dy else 1 - u[:, 1]) * (u[:, 2] if dz else 1 - u[:, 2])
                out += w * _hash3(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out * 2 - 1


def fbm3(P, scale, octaves=3, seed=0, gain=0.5):
    amp, tot, s = 1.0, 0.0, scale
    out = np.zeros(len(P), dtype=F32)
    for o in range(octaves):
        out += F32(amp) * value_noise3(P, s, seed + o * 17)
        tot += amp
        amp *= gain
        s *= 0.5
    return out / F32(tot)


# ----------------------------------------------------------------------------
# ray casting / gradient helpers (for placing details on surfaces)
# ----------------------------------------------------------------------------
def gradient(node, P, eps=0.05):
    P = np.asarray(P, dtype=F32).reshape(-1, 3)
    g = np.zeros_like(P)
    for i in range(3):
        e = np.zeros(3, dtype=F32)
        e[i] = eps
        g[:, i] = node(P + e) - node(P - e)
    n = np.linalg.norm(g, axis=1, keepdims=True)
    return g / np.maximum(n, 1e-9)


def raycast(node, origins, dirs, tmax=500.0, eps=1e-3, max_steps=400):
    """Sphere-trace rays; returns hit points (nan where missed)."""
    o = np.asarray(origins, dtype=np.float64).reshape(-1, 3)
    d = np.asarray(dirs, dtype=np.float64).reshape(-1, 3)
    d = d / np.linalg.norm(d, axis=1, keepdims=True)
    t = np.zeros(len(o))
    hit = np.zeros(len(o), dtype=bool)
    for _ in range(max_steps):
        p = o + d * t[:, None]
        dist = node(p.astype(F32)).astype(np.float64)
        hit |= np.abs(dist) < eps
        step = np.where(hit, 0.0, np.maximum(dist * 0.8, eps * 0.5))
        t = t + step
        if np.all(hit | (t > tmax)):
            break
    # refine by bisection-free Newton step
    p = o + d * t[:, None]
    p[~hit] = np.nan
    return p


def surface_frame(node, p, up=(0, 0, 1), eps=0.05):
    """Outward normal n and tangent frame (u right, v up-ish) at surface point p."""
    n = gradient(node, p, eps)[0].astype(np.float64)
    upv = np.asarray(up, dtype=np.float64)
    u = np.cross(upv, n)
    if np.linalg.norm(u) < 1e-6:
        u = np.cross([0, 1, 0], n)
    u = unit(u)
    v = np.cross(n, u)
    return n, u, v
