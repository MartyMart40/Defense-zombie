# Les trois monstres à parade du mode robot (Bélier, Grappin, Mortier vivant), bâtis par script avec Blender (module bpy).
# Lancer :  <python avec bpy, scipy et scikit-image> outils/blender/monstres.py --quoi belier|grappin|mortier [--apercus DOSSIER]
# Écrit modeles/<quoi>.glb : maillage, squelette, poids, textures cuites, animations.
# Méthode (celle de main-gantee.py) : champ de distance en numpy (formes fondues), surface par marching cubes,
# maillage fin pour la cuisson, maillage léger décimé pour le jeu, textures cuites avec Cycles, poids tirés des formes.
# Repère du jeu (celui de js/73-robot-monstres2.js) : mètres, Y en haut, le monstre regarde vers +Z (vers le robot),
# origine au sol sous le monstre, taille finale (l'échelle T.scale du jeu est déjà comprise).
# Côtés : G = +X (sa gauche), D = -X (sa droite).
import sys, os, time, math
import numpy as np
import bpy, bmesh
from mathutils import Matrix, Vector
from skimage.measure import marching_cubes
from scipy.ndimage import map_coordinates

T0 = time.time()
ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.normpath(os.path.join(ICI, '..', '..'))
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
QUOI = ARGS[ARGS.index('--quoi') + 1] if '--quoi' in ARGS else 'belier'
APERCUS = ARGS[ARGS.index('--apercus') + 1] if '--apercus' in ARGS else None
TEX = 1024
FPS = 24

def note(*a):
    print('[%6.1f s]' % (time.time() - T0), *a, flush=True)

# ---------------------------------------------------------------- outils numpy
def nrm(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)

def rot(axe, deg):
    a = nrm(axe); t = math.radians(deg); c, s = math.cos(t), math.sin(t)
    x, y, z = a
    return np.array([[c+x*x*(1-c), x*y*(1-c)-z*s, x*z*(1-c)+y*s],
                     [y*x*(1-c)+z*s, c+y*y*(1-c), y*z*(1-c)-x*s],
                     [z*x*(1-c)-y*s, z*y*(1-c)+x*s, c+z*z*(1-c)]])

def smin(a, b, k):
    if k <= 0: return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25

def smax(a, b, k):
    return -smin(-a, -b, k)

def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

_GR = np.random.default_rng(11).random((40, 40, 40)).astype(np.float32)
def bruit(P, ech, oct=2):
    """Bruit de valeur 3D périodique, environ dans [-1, 1]. ech : nombre de cellules par mètre."""
    v = np.zeros(len(P), np.float32); a = 1.0; tot = 0.0
    for o in range(oct):
        q = (P * (ech * 2 ** o) + 7.3 * o).T
        v += a * (map_coordinates(_GR, q, order=1, mode='grid-wrap') * 2 - 1); tot += a; a *= 0.5
    return v / tot

# ---------------------------------------------------------------- formes (repère du jeu, mètres)
class Prim:
    def __init__(s, f, lo, hi, extra=None):
        s.f = f; s.lo = np.asarray(lo, np.float32); s.hi = np.asarray(hi, np.float32); s.extra = extra

def _rcone(P, a, b, up, ra, rb, zf):
    ba = b - a; L2 = float(ba @ ba)
    tb = ((P - a) @ ba) / L2
    t = np.clip(tb, 0, 1)
    d = P - (a + t[:, None] * ba)
    if zf == 1.0:
        return np.linalg.norm(d, axis=1) - (ra + (rb - ra) * t), tb
    u = np.asarray(up, float); u = u - ba * (u @ ba) / L2; u = (u / np.linalg.norm(u)).astype(np.float32)
    dz = d @ u
    dr2 = np.maximum((d * d).sum(1) - dz * dz, 0)
    return np.sqrt(dr2 + (dz / zf) ** 2) - (ra + (rb - ra) * t), tb

def capsule(a, b, ra, rb=None, up=(0, 1, 0), zf=1.0, extra=None):
    rb = ra if rb is None else rb
    a = np.asarray(a, np.float32); b = np.asarray(b, np.float32); m = max(ra, rb) / min(zf, 1.0)
    return Prim(lambda P: _rcone(P, a, b, up, ra, rb, zf)[0], np.minimum(a, b) - m, np.maximum(a, b) + m, extra)

def ellipsoide(c, r, R=None):
    c = np.asarray(c, np.float32); r = np.asarray(r, np.float32)
    Rm = np.eye(3, dtype=np.float32) if R is None else np.asarray(R, np.float32)
    def f(P):
        q = ((P - c) @ Rm) / r
        k0 = np.linalg.norm(q, axis=1); k1 = np.linalg.norm(q / r, axis=1)
        return k0 * (k0 - 1) / np.maximum(k1, 1e-6)
    m = float(r.max()); return Prim(f, c - m, c + m)

def boite(c, h, r=0.0, R=None):
    c = np.asarray(c, np.float32); h = np.asarray(h, np.float32)
    Rm = np.eye(3, dtype=np.float32) if R is None else np.asarray(R, np.float32)
    def f(P):
        q = np.abs((P - c) @ Rm) - (h - r)
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r
    m = float(np.linalg.norm(h)); return Prim(f, c - m, c + m)

def perso(f, lo, hi, extra=None):
    return Prim(f, lo, hi, extra)

def courbe(pts, rayons, k=0.02, extra=None):
    """Tube le long d'une ligne de points (chaîne de cônes arrondis fondus). Rend une seule forme."""
    pts = np.asarray(pts, np.float32); rayons = np.asarray(rayons, float)
    m = float(rayons.max()); lo = pts.min(0) - m; hi = pts.max(0) + m
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]); L /= L[-1]
    def f(P, avec_t=False):
        d = np.full(len(P), 1e3, np.float32); tt = np.zeros(len(P), np.float32); best = d.copy()
        for i in range(len(pts) - 1):
            ds, tb = _rcone(P, pts[i], pts[i + 1], (0, 1, 0), rayons[i], rayons[i + 1], 1.0)
            d = smin(d, ds, k)
            if avec_t:
                mm = ds < best; best = np.where(mm, ds, best); tt = np.where(mm, L[i] + np.clip(tb, 0, 1) * (L[i + 1] - L[i]), tt)
        return (d, tt) if avec_t else d
    pr = Prim(f, lo, hi, extra); pr.ft = lambda P: f(P, True)[1]
    return pr

class Champ:
    """Accumule les formes. complet : garde aussi les étiquettes (matières), les os et les valeurs en plus."""
    def __init__(s, P, complet=False):
        s.P = P.astype(np.float32); s.n = len(P); s.d = np.full(s.n, 1e3, np.float32); s.complet = complet
        s.tags = {}; s.os = []; s.extra = {}
    def _eval(s, pr, marge):
        lo = pr.lo - marge; hi = pr.hi + marge
        m = (s.P[:, 0] >= lo[0]) & (s.P[:, 0] <= hi[0]) & (s.P[:, 1] >= lo[1]) & (s.P[:, 1] <= hi[1]) & (s.P[:, 2] >= lo[2]) & (s.P[:, 2] <= hi[2])
        idx = np.nonzero(m)[0]
        if not len(idx): return idx, None
        return idx, pr.f(s.P[idx]).astype(np.float32)
    def _note(s, idx, dd, tag, os_, pr):
        if not s.complet: return
        full = np.full(s.n, 1e3, np.float32); full[idx] = dd
        if tag:
            s.tags[tag] = np.minimum(s.tags[tag], full) if tag in s.tags else full
        if os_ is not None: s.os.append((full, os_))
        if pr is not None and pr.extra:
            nom = pr.extra
            val = np.zeros(s.n, np.float32); val[idx] = pr.ft(s.P[idx])
            if nom in s.extra:
                dv, vv = s.extra[nom]; mm = full < dv
                s.extra[nom] = (np.where(mm, full, dv), np.where(mm, val, vv))
            else: s.extra[nom] = (full, val)
    def u(s, pr, k=0.0, tag='peau', os=None, rel=None):
        """Union douce. rel : fonction P -> relief ajouté à la distance (bosses, rides)."""
        idx, dd = s._eval(pr, k + 0.06)
        if dd is None: return
        if rel is not None: dd = dd - rel(s.P[idx])
        s.d[idx] = smin(s.d[idx], dd, k)
        s._note(idx, dd, tag, os, pr)
    def sub(s, pr, k=0.0, tag=None):
        idx, dd = s._eval(pr, k + 0.06)
        if dd is None: return
        s.d[idx] = smax(s.d[idx], -dd, k)
        if s.complet and tag:
            full = np.full(s.n, 1e3, np.float32); full[idx] = np.abs(dd)
            s.tags[tag] = np.minimum(s.tags[tag], full) if tag in s.tags else full
    def sous(s):
        return Champ(s.P, s.complet)
    def fusion(s, c, k=0.0, rel=None):
        """Fond un sous-champ (groupe de formes) dans celui-ci, avec un relief commun."""
        dd = c.d
        if rel is not None:
            m = dd < 0.25; dd = dd.copy(); dd[m] = dd[m] - rel(s.P[m])
        s.d = smin(s.d, dd, k)
        if s.complet:
            for t, v in c.tags.items(): s.tags[t] = np.minimum(s.tags[t], v) if t in s.tags else v
            s.os += c.os
            for t, v in c.extra.items(): s.extra[t] = v

def surface_y(build, x, z, y0=8.0, y1=0.0, pas=0.01):
    """Hauteur de la surface du dessus en (x, z) pour un champ donné."""
    ys = np.arange(y0, y1, -pas, dtype=np.float32)
    P = np.stack([np.full_like(ys, x), ys, np.full_like(ys, z)], 1)
    c = Champ(P); build(c); i = int(np.argmax(c.d < 0)); return float(ys[i])

def srgb_l(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c]

# ---------------------------------------------------------------- repère : jeu -> Blender
def g2b(v):
    v = np.asarray(v, float); return np.array([v[0], -v[2], v[1]])
CGB = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)   # matrice jeu -> Blender

def rxyz(rx=0.0, ry=0.0, rz=0.0):
    """Rotation dans les axes du jeu : lacet (Y), puis tangage (X, + = le nez descend), puis roulis (Z)."""
    return rot((0, 1, 0), ry) @ rot((1, 0, 0), rx) @ rot((0, 0, 1), rz)

# ================================================================ BÉLIER
def def_belier():
    D = dict(nom='belier', voxel=0.028, lo=(-2.25, -0.04, -2.55), hi=(2.25, 4.95, 3.75), tris=8000,
             cage=0.07, ao=0.35, lisse=2)
    S = (1, -1); NS = {1: 'G', -1: 'D'}
    OS = [('racine', (0, 0, 0), (0, 0, 0.6), (0, 1, 0), None),
          ('bassin', (0, 2.35, -1.3), (0, 2.6, -0.2), (0, 1, 0), 'racine'),
          ('dos', (0, 2.6, -0.2), (0, 2.95, 0.8), (0, 1, 0), 'bassin'),
          ('torse', (0, 2.95, 0.8), (0, 3.0, 1.5), (0, 1, 0), 'dos'),
          ('cou', (0, 2.9, 1.5), (0, 2.55, 2.3), (0, 1, 0), 'torse'),
          ('tete', (0, 2.55, 2.3), (0, 2.35, 3.1), (0, 1, 0), 'cou'),
          ('bosse', (0, 3.25, -1.25), (0, 3.85, -1.25), (0, 0, 1), 'bassin')]
    for s in S:
        n = NS[s]
        OS += [('epaule_' + n, (s * 0.7, 3.4, 1.0), (s * 1.3, 3.0, 1.05), (0, 1, 0), 'torse'),
               ('bras_' + n, (s * 1.3, 3.0, 1.05), (s * 1.45, 1.75, 1.25), (0, 0, 1), 'epaule_' + n),
               ('avbras_' + n, (s * 1.45, 1.75, 1.25), (s * 1.38, 0.55, 1.45), (0, 0, 1), 'bras_' + n),
               ('poing_' + n, (s * 1.38, 0.55, 1.45), (s * 1.38, 0.12, 1.8), (0, 0, 1), 'avbras_' + n),
               ('cuisse_' + n, (s * 0.85, 2.3, -1.5), (s * 1.0, 1.35, -0.95), (0, 0, 1), 'bassin'),
               ('jambe_' + n, (s * 1.0, 1.35, -0.95), (s * 1.0, 0.65, -1.85), (0, 0, 1), 'cuisse_' + n),
               ('pied_' + n, (s * 1.0, 0.65, -1.85), (s * 1.0, 0.05, -1.65), (0, 0, 1), 'jambe_' + n)]
    COL = [('bassin', (0, 2.4, -1.5)), ('dos', (0, 2.7, -0.3)), ('torse', (0, 3.1, 0.9))]
    colonne = ('chaine', COL, 0.6)

    def corps(c):
        c.u(ellipsoide((0, 2.55, -0.6), (1.0, 0.82, 1.55)), 0, 'peau', colonne)
        c.u(ellipsoide((0, 2.1, -0.3), (0.82, 0.55, 1.05)), 0.3, 'peau', colonne)
        c.u(ellipsoide((0, 3.2, 0.7), (1.22, 1.0, 1.05)), 0.4, 'peau', colonne)
        for s in S:
            c.u(ellipsoide((s * 0.55, 3.82, 0.72), (0.66, 0.52, 0.8), rot((0, 0, 1), -s * 18)), 0.3, 'peau', 'torse')
        c.u(ellipsoide((0, 2.55, 1.35), (0.92, 0.72, 0.55)), 0.3, 'peau', 'torse')
        c.u(ellipsoide((0, 2.55, -1.85), (0.85, 0.7, 0.55)), 0.3, 'peau', 'bassin')
    D['corps'] = corps
    TOPS = None

    def build(c):
        nonlocal TOPS
        peau = c.sous()
        corps(peau)
        for s in S:
            n = NS[s]
            peau.u(ellipsoide((s * 1.18, 3.12, 1.05), (0.62, 0.72, 0.64)), 0.25, 'peau', 'epaule_' + n)
            peau.u(ellipsoide((s * 0.72, 2.35, -1.45), (0.5, 0.62, 0.62)), 0.3, 'peau', 'cuisse_' + n)
            # bras de gorille
            peau.u(capsule((s * 1.3, 3.0, 1.05), (s * 1.45, 1.75, 1.25), 0.5, 0.4), 0.2, 'peau', 'bras_' + n)
            peau.u(ellipsoide((s * 1.4, 2.45, 1.38), (0.42, 0.56, 0.42)), 0.2, 'peau', 'bras_' + n)
            peau.u(capsule((s * 1.45, 1.75, 1.25), (s * 1.38, 0.6, 1.45), 0.44, 0.34), 0.15, 'peau', 'avbras_' + n)
            peau.u(ellipsoide((s * 1.45, 1.28, 1.33), (0.5, 0.58, 0.5)), 0.18, 'peau', 'avbras_' + n)
            # poing qui marche sur les jointures
            peau.u(boite((s * 1.38, 0.38, 1.62), (0.36, 0.28, 0.3), 0.14), 0.12, 'peau', 'poing_' + n)
            for i, dx in enumerate((-0.21, -0.07, 0.07, 0.21)):
                peau.u(ellipsoide((s * 1.38 + dx, 0.15, 1.84), (0.085, 0.12, 0.11)), 0.05, 'peau', 'poing_' + n)
                peau.u(capsule((s * 1.38 + dx, 0.16, 1.84), (s * 1.38 + dx, 0.32, 1.66), 0.075, 0.08), 0.04, 'peau', 'poing_' + n)
            peau.u(capsule((s * 1.38 - s * 0.32, 0.4, 1.55), (s * 1.38 - s * 0.36, 0.2, 1.78), 0.09, 0.075), 0.05, 'peau', 'poing_' + n)
            # pattes arrière
            peau.u(capsule((s * 0.85, 2.3, -1.5), (s * 1.0, 1.35, -0.95), 0.6, 0.4), 0.2, 'peau', 'cuisse_' + n)
            peau.u(ellipsoide((s * 0.95, 1.92, -1.22), (0.5, 0.68, 0.62)), 0.2, 'peau', 'cuisse_' + n)
            peau.u(capsule((s * 1.0, 1.35, -0.95), (s * 1.0, 0.65, -1.85), 0.38, 0.24), 0.12, 'peau', 'jambe_' + n)
            peau.u(ellipsoide((s * 1.0, 1.1, -1.45), (0.34, 0.42, 0.4)), 0.12, 'peau', 'jambe_' + n)
            peau.u(capsule((s * 1.0, 0.65, -1.85), (s * 1.0, 0.3, -1.72), 0.25, 0.22), 0.08, 'peau', 'pied_' + n)
        # cou et tête (cachée en partie par la plaque), mâchoire lourde qui dépasse dessous
        peau.u(capsule((0, 3.0, 1.35), (0, 2.45, 2.25), 0.8, 0.6, (0, 1, 0), 0.9), 0.3, 'peau', ('chaine', [('torse', (0, 3.0, 1.3)), ('cou', (0, 2.7, 1.9)), ('tete', (0, 2.4, 2.5))], 0.35))
        peau.u(ellipsoide((0, 2.2, 2.3), (0.62, 0.55, 0.6)), 0.2, 'peau', 'tete')
        peau.u(capsule((0, 1.66, 2.2), (0, 1.42, 2.82), 0.5, 0.4, (0, 1, 0), 0.5), 0.12, 'peau', 'tete')
        for s in S:
            peau.u(ellipsoide((s * 0.42, 1.75, 2.45), (0.22, 0.3, 0.42)), 0.12, 'peau', 'tete')
        muscles = lambda P: 0.04 * bruit(P, 1.4) + 0.014 * bruit(P, 5.0) - 0.02 * np.abs(bruit(P, 2.6))
        c.fusion(peau, 0, muscles)
        # gueule : fond sombre, dents, défenses
        c.u(ellipsoide((0, 1.62, 2.7), (0.45, 0.12, 0.28)), 0.03, 'chair', 'tete')
        for i, x in enumerate(np.linspace(-0.3, 0.3, 7)):
            zt = 2.98 - 0.25 * (x / 0.3) ** 2
            c.u(capsule((x, 1.5, zt), (x * 1.05, 1.72 + 0.04 * (i % 2), zt + 0.03), 0.05, 0.012), 0.02, 'os', 'tete')
        for s in S:
            c.u(courbe([(s * 0.4, 1.38, 2.8), (s * 0.52, 1.6, 3.0), (s * 0.62, 1.92, 3.12), (s * 0.66, 2.15, 3.1)], [0.1, 0.085, 0.06, 0.015], 0.02), 0.04, 'os', 'tete')
        # bosse du dos (point faible : luit quand il est sonné)
        c.u(ellipsoide((0, 3.32, -1.25), (0.62, 0.44, 0.76)), 0.12, 'bosse', 'bosse',
            rel=lambda P: 0.05 * np.maximum(bruit(P, 4.5), 0) + 0.015 * bruit(P, 14))
        # plaque frontale : bouclier d'os bombé, plus large en haut, bord épais, quille, arcades
        Cc = np.array([0, 2.45, 1.55], np.float32); Rc = np.array([1.7, 1.6, 1.5], np.float32)
        def plaque(P):
            q = (P - Cc) / Rc; k0 = np.linalg.norm(q, axis=1); k1 = np.linalg.norm(q / Rc, axis=1)
            dsh = k0 * (k0 - 1) / np.maximum(k1, 1e-6)
            x, y = np.abs(P[:, 0]), P[:, 1]
            reg = smax(smax(x - (0.62 + 0.36 * (y - 1.45)), 1.45 - y, 0.3), y - 3.5, 0.35) * 0.93
            reg = smax(reg, 2.2 - P[:, 2], 0.05)
            ep = 0.07 + 0.09 * sstep(-0.3, 0.0, reg)
            return smax(np.abs(dsh + ep * 0.4) - ep, reg, 0.06)
        c.u(perso(plaque, (-1.5, 1.3, 2.1), (1.5, 3.7, 3.25)), 0.06, 'os', 'tete',
            rel=lambda P: 0.014 * bruit(P, 8.0) - 0.01 * np.abs(bruit(P, 3.0)))
        surf = lambda yy, xx=0.0: Cc + Rc * nrm(np.array([xx / Rc[0], (yy - Cc[1]) / Rc[1], math.sqrt(max(1 - (xx / Rc[0]) ** 2 - ((yy - Cc[1]) / Rc[1]) ** 2, 0.02))]))
        quille = [surf(yy) for yy in np.linspace(1.55, 3.45, 8)]
        c.u(courbe(quille, [0.06, 0.1, 0.12, 0.13, 0.13, 0.12, 0.1, 0.07], 0.03), 0.06, 'os', 'tete')
        for yy in (2.0, 2.45, 3.1):
            c.u(ellipsoide(surf(yy) + np.array([0, 0, 0.06]), (0.14, 0.12, 0.1)), 0.04, 'os', 'tete')
        c.u(ellipsoide((0, 3.3, 2.2), (0.95, 0.5, 0.7)), 0.2, 'os', 'tete', rel=lambda P: 0.02 * bruit(P, 5))
        # plaques de tôle rivetées sur l'os
        for (ax, ay, w, h, tilt) in ((-0.62, 3.0, 0.34, 0.3, 12), (0.6, 1.95, 0.28, 0.22, -9), (0.7, 3.15, 0.26, 0.2, 20)):
            p0 = surf(ay, ax); n = nrm((p0 - Cc) / Rc); xv = nrm(np.cross((0, 1, 0), n)); yv = np.cross(n, xv)
            R = np.stack([xv, yv, n], 1) @ rot((0, 0, 1), tilt)
            pc = p0 + n * 0.09
            c.u(boite(pc, (w, h, 0.03), 0.012, R), 0.01, 'metal', 'tete')
            for cx in (-1, 1):
                for cy in (-1, 1):
                    c.u(ellipsoide(pc + R @ np.array([cx * (w - 0.06), cy * (h - 0.06), 0.03]), (0.035, 0.035, 0.03), R), 0.0, 'metal', 'tete')
        # yeux : deux fentes en biais (air mauvais) et les yeux qui luisent derrière
        for s in S:
            Rf = rot((0, 0, 1), s * 17)
            c.u(capsule(surf(2.98, s * 0.12) + np.array([0, 0.02, 0.05]), surf(3.08, s * 0.62) + np.array([0, 0.02, 0.0]), 0.075, 0.06), 0.05, 'os', 'tete')
            c.sub(boite((s * 0.38, 2.82, 3.0), (0.23, 0.055, 0.45), 0.03, Rf), 0.025, 'chair')
            c.u(ellipsoide((s * 0.38, 2.82, 2.8), (0.26, 0.11, 0.12), Rf), 0.01, 'yeux', 'tete')
        c.u(ellipsoide((0, 2.82, 2.72), (0.75, 0.2, 0.16)), 0.02, 'chair', 'tete')
        # cornes de bélier : partent du haut du bouclier, tournent vers l'arrière et reviennent pointer vers l'avant
        for s in S:
            nn = 46; th = np.radians(np.linspace(80, 410, nn)); t = np.linspace(0, 1, nn)
            R_ = 0.8 - 0.32 * t
            pts = np.stack([s * (0.95 + 1.0 * np.sqrt(t)), 2.75 + R_ * np.sin(th), 2.45 + R_ * np.cos(th)], 1)
            ray = (0.36 - 0.33 * t ** 1.2) * (1 + 0.06 * np.sin(t * 70))
            c.u(courbe(pts, ray, 0.02, extra='anneau'), 0.1, 'corne', 'tete')
        # échine hérissée : os et ferraille plantés dans le dos
        if TOPS is None:
            TOPS = {}
        for i, z in enumerate(np.linspace(-2.1, 1.7, 15)):
            if -1.95 < z < -0.55: continue
            if z not in TOPS: TOPS[z] = surface_y(corps, 0.0, z)
            y = TOPS[z]; L = 1.0 - 0.35 * abs(z - 0.4) / 2.2
            metal = i % 3 == 1
            tip = np.array([0, y + L, z - 0.45 * L]) if not metal else np.array([0.1 * (-1) ** i, y + L * 0.85, z - 0.2 * L])
            c.u(capsule((0, y - 0.15, z), tip, 0.06 if metal else 0.16, 0.035 if metal else 0.012), 0.08 if not metal else 0.02,
                'metal' if metal else 'os', ('chaine', COL, 0.6))
        for s in S:
            for j, xs_ in enumerate((0.45, 0.85)):
                for i, z in enumerate(np.linspace(-2.0, 1.3, 8 - 2 * j)):
                    key = (s, xs_, z)
                    if key not in TOPS: TOPS[key] = surface_y(corps, s * xs_, z)
                    y = TOPS[key]; L = 0.55 - 0.2 * j
                    c.u(capsule((s * xs_, y - 0.1, z), (s * (xs_ + 0.32), y + L * 0.8, z - 0.35 * L), 0.11 - 0.02 * j, 0.01), 0.06, 'os', ('chaine', COL, 0.6))
        # bracelets de tôle sur les avant-bras, sabots fendus
        for s in S:
            n = NS[s]
            a = np.array([s * 1.45, 1.75, 1.25], np.float32); b = np.array([s * 1.38, 0.6, 1.45], np.float32)
            for t0 in (0.32, 0.62):
                def bande(P, a=a, b=b, t0=t0):
                    dcap, tb = _rcone(P, a, b, (0, 1, 0), 0.5, 0.42, 1.0)
                    L = float(np.linalg.norm(b - a))
                    return smax(np.abs(dcap) - 0.035, np.abs(tb - t0) * L - 0.11, 0.02)
                c.u(perso(bande, np.minimum(a, b) - 0.6, np.maximum(a, b) + 0.6), 0.015, 'metal', 'avbras_' + n,
                    rel=lambda P: 0.006 * bruit(P, 12))
            c.u(boite((s * 1.0, 0.17, -1.6), (0.31, 0.17, 0.34), 0.08), 0.06, 'corne', 'pied_' + n)
            c.sub(boite((s * 1.0, 0.12, -1.36), (0.035, 0.17, 0.16), 0.01), 0.02, 'corne')
            for dx in (-0.21, -0.07, 0.07, 0.21):
                c.u(boite((s * 1.38 + dx, 0.24, 1.9), (0.06, 0.05, 0.05), 0.02), 0.03, 'corne', 'poing_' + n)
    D['build'] = build
    D['OS'] = OS

    # matières : couleurs (sRGB), échelles du grain (cellules par mètre), rugosité, métal, relief (m)
    D['tags'] = {
        'peau':  dict(c1='#3b342e', c2='#5a4c40', c3='#2a2420', ech=9, rg=0.72, met=0, relief=0.006, motif='ecailles', ech2=26),
        'chair': dict(c1='#2a0d0b', c2='#4a1712', c3='#160505', ech=14, rg=0.45, met=0, relief=0.004, motif='veines'),
        'os':    dict(c1='#7d715b', c2='#b0a283', c3='#4d4334', ech=7, rg=0.6, met=0, relief=0.006, motif='fissures'),
        'corne': dict(c1='#1d1a17', c2='#3e362d', c3='#55493a', ech=5, rg=0.5, met=0, relief=0.008, motif='anneau', freq=90),
        'metal': dict(c1='#3a3b3d', c2='#5c5d5f', c3='#6b3a1d', ech=11, rg=0.48, met=1, relief=0.003, motif='rouille'),
        'bosse': dict(c1='#7a2a14', c2='#d0682a', c3='#ffb050', ech=10, rg=0.38, met=0, relief=0.006, motif='veines'),
        'yeux':  dict(c1='#ff8a20', c2='#ffd070', c3='#ffffff', ech=10, rg=0.3, met=0, relief=0.0, motif=None),
    }
    D['emissifs'] = {'bosse': 1.0, 'yeux': 4.0}
    D['matieres'] = {'peau': 'belier_peau', 'chair': 'belier_peau', 'os': 'belier_peau', 'corne': 'belier_peau', 'metal': 'belier_peau',
                     'bosse': 'belier_bosse', 'yeux': 'belier_yeux'}
    D['boue'] = 0.9

    # ---------- animations (images à 24 par seconde) ; rotations en degrés dans les axes du jeu
    def gratte(f):
        # 1,5 s, en boucle : avant baissé, tête vers le bas, le poing droit racle le sol deux fois
        ph = 2 * math.pi * f / 36
        p = {'racine': dict(t=(0, -0.12 + 0.03 * math.sin(2 * ph), -0.1)),
             'dos': dict(r=rxyz(4)), 'torse': dict(r=rxyz(6)), 'cou': dict(r=rxyz(12 + 3 * math.sin(2 * ph))),
             'tete': dict(r=rxyz(8, rz=4 * math.sin(2 * ph))),
             'bosse': dict(s=1 + 0.03 * math.sin(4 * ph))}
        k = math.sin(2 * ph)
        p['bras_D'] = dict(r=rxyz(-10 + 28 * k)); p['avbras_D'] = dict(r=rxyz(-18 + 14 * max(-k, 0) - 30 * max(math.cos(2 * ph), 0) * (k < 0)))
        p['poing_D'] = dict(r=rxyz(10 * k))
        p['bras_G'] = dict(r=rxyz(-6)); p['avbras_G'] = dict(r=rxyz(-6))
        p['cuisse_G'] = dict(r=rxyz(-6)); p['cuisse_D'] = dict(r=rxyz(-4))
        p['jambe_G'] = dict(r=rxyz(10)); p['jambe_D'] = dict(r=rxyz(8)); p['pied_G'] = dict(r=rxyz(-4)); p['pied_D'] = dict(r=rxyz(-4))
        return p
    def charge(f):
        # 16 images (0,67 s), en boucle : galop, tête baissée, la plaque devant
        ph = 2 * math.pi * f / 16
        p = {'racine': dict(t=(0, 0.18 * max(math.sin(ph), 0) - 0.05, 0), r=rxyz(4 * math.sin(ph + 0.6))),
             'bassin': dict(r=rxyz(5 * math.sin(ph))), 'dos': dict(r=rxyz(-5 * math.sin(ph))), 'torse': dict(r=rxyz(4 * math.sin(ph + 1))),
             'cou': dict(r=rxyz(16)), 'tete': dict(r=rxyz(12 + 4 * math.sin(ph))), 'bosse': dict(s=1.0)}
        for n, lag in (('G', 0.0), ('D', 0.5)):
            a = ph + lag
            p['bras_' + n] = dict(r=rxyz(-34 * math.cos(a)))
            p['avbras_' + n] = dict(r=rxyz(-26 * max(math.sin(a), 0)))
            p['poing_' + n] = dict(r=rxyz(20 * max(math.sin(a), 0)))
            b = a + math.pi * 0.9
            p['cuisse_' + n] = dict(r=rxyz(-30 * math.cos(b)))
            p['jambe_' + n] = dict(r=rxyz(22 * max(math.sin(b), 0)))
            p['pied_' + n] = dict(r=rxyz(-18 * max(math.sin(b), 0)))
        return p
    def sonne(f):
        # 1,6 s, en boucle : tête pendante, il tangue
        ph = 2 * math.pi * f / 38.4
        p = {'racine': dict(t=(0, -0.22, 0), r=rxyz(0, 3 * math.sin(ph * 0.5), 6 * math.sin(ph))),
             'dos': dict(r=rxyz(-4)), 'cou': dict(r=rxyz(26 + 4 * math.sin(ph * 2))), 'tete': dict(r=rxyz(10, 0, 10 * math.sin(ph + 0.8))),
             'bosse': dict(s=1 + 0.07 * math.sin(ph * 3))}
        for n, s in (('G', 1), ('D', -1)):
            p['bras_' + n] = dict(r=rxyz(-8, 0, s * 8)); p['avbras_' + n] = dict(r=rxyz(10)); p['poing_' + n] = dict(r=rxyz(-10))
            p['cuisse_' + n] = dict(r=rxyz(-10, 0, s * 5)); p['jambe_' + n] = dict(r=rxyz(16)); p['pied_' + n] = dict(r=rxyz(-6))
        return p
    def mort(f):
        # 2 s, une fois : il fléchit, puis roule sur le flanc
        k1 = sstep(0, 10, f); k2 = sstep(12, 40, f); k3 = sstep(36, 48, f)
        roule = 86 * k2
        p = {'racine': dict(t=(-0.9 * k2, -0.45 * k1 + 1.05 * k2 - 0.08 * k3, 0.2 * k2), r=rxyz(0, 6 * k2, roule)),
             'cou': dict(r=rxyz(20 * k1 - 30 * k2, 0, -20 * k2)), 'tete': dict(r=rxyz(10 * k1, 0, -15 * k2)), 'bosse': dict(s=1 - 0.15 * k2)}
        for n, s in (('G', 1), ('D', -1)):
            p['bras_' + n] = dict(r=rxyz(-20 * k1 + 15 * k2, 0, s * 10 * k2)); p['avbras_' + n] = dict(r=rxyz(-35 * k1 + 20 * k2))
            p['poing_' + n] = dict(r=rxyz(30 * k2))
            p['cuisse_' + n] = dict(r=rxyz(-15 * k1 + (25 if s > 0 else -10) * k2)); p['jambe_' + n] = dict(r=rxyz(30 * k1 - 10 * k2))
            p['pied_' + n] = dict(r=rxyz(-20 * k1 + 10 * k2))
        return p
    D['anims'] = [('gratte', gratte, 36, True), ('charge', charge, 16, True), ('sonne', sonne, 38, True), ('mort', mort, 48, False)]
    D['vues'] = [('face', (2.5, 3.6, 10.5), (0, 2.3, 0.5), 38), ('profil', (-10.5, 3.2, 1.2), (0, 2.2, 0.3), 38),
                 ('dos', (-5.5, 7.0, -7.5), (0, 2.5, 0), 38)]
    return D

DEFS = {'belier': def_belier}
if os.path.exists(os.path.join(ICI, 'monstres_defs.py')):
    exec(open(os.path.join(ICI, 'monstres_defs.py'), encoding='utf-8').read())
D = DEFS[QUOI]()
NOM = D['nom']
SORTIE = os.path.join(DEPOT, 'modeles', NOM + '.glb')
VOX = float(ARGS[ARGS.index('--vox') + 1]) if '--vox' in ARGS else D['voxel']

# ---------------------------------------------------------------- 1. surface fine
note(NOM, ': champ sur la grille')
lo = np.array(D['lo'], np.float32); hi = np.array(D['hi'], np.float32)
nx, ny, nz = ((hi - lo) / VOX).astype(int) + 1
xs = lo[0] + VOX * np.arange(nx); ys = lo[1] + VOX * np.arange(ny); zs = lo[2] + VOX * np.arange(nz)
vol = np.empty((nx, ny, nz), np.float32)
YY, ZZ = np.meshgrid(ys, zs, indexing='ij')
PAQ = max(1, 300000 // (ny * nz))
for i0 in range(0, nx, PAQ):
    i1 = min(nx, i0 + PAQ)
    P = np.concatenate([np.stack([np.full(YY.size, xv, np.float32), YY.ravel(), ZZ.ravel()], 1) for xv in xs[i0:i1]])
    c = Champ(P); D['build'](c)
    vol[i0:i1] = c.d.reshape(i1 - i0, ny, nz)
note('grille %dx%dx%d' % (nx, ny, nz))
vol[0] = vol[-1] = 1; vol[:, 0] = vol[:, -1] = 1; vol[:, :, 0] = vol[:, :, -1] = 1
V, F, _, _ = marching_cubes(vol, 0.0, spacing=(VOX,) * 3)
V = V + lo
del vol
note('surface fine : %d sommets, %d triangles' % (len(V), len(F)))

# ---------------------------------------------------------------- scène Blender
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

def objet_maillage(nom, Vg, F):
    Vb = Vg @ CGB.T
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(Vb)); me.vertices.foreach_set('co', Vb.astype(np.float32).ravel())
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype=np.int32))
    me.update(calc_edges=True); me.validate()
    ob = bpy.data.objects.new(nom, me); scene.collection.objects.link(ob)
    return ob

def actif(ob):
    for o in list(bpy.context.selected_objects): o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)

def sommets_jeu(ob):
    Vb = np.empty(len(ob.data.vertices) * 3, np.float32); ob.data.vertices.foreach_get('co', Vb)
    return Vb.reshape(-1, 3) @ CGB   # Blender -> jeu

TAGS = list(D['tags'].keys())
if '--forme' in ARGS:
    # Essai rapide de la forme : maillage brut coloré par matière, sans cuisson ni squelette
    c = Champ(V, True); D['build'](c)
    dm = np.stack([c.tags.get(t, np.full(c.n, 1e3, np.float32)) for t in TAGS], 1)
    j = np.argmin(dm, 1)
    pal = np.array([srgb_l(D['tags'][t]['c2']) for t in TAGS])
    ob = objet_maillage(NOM + '_forme', V, F)
    ca = ob.data.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set('color', np.concatenate([pal[j], np.ones((len(V), 1))], 1).astype(np.float32).ravel())
    for p in ob.data.polygons: p.use_smooth = True
    actif(ob)
    sortie_f = ARGS[ARGS.index('--forme') + 1]
    bpy.ops.export_scene.gltf(filepath=sortie_f, export_format='GLB', use_selection=True, export_vertex_color='ACTIVE', export_yup=True)
    note('forme écrite', sortie_f, len(F), 'triangles')
    sys.exit(0)

haut = objet_maillage(NOM + '_fin', V, F)
actif(haut)
bm = bmesh.new(); bm.from_mesh(haut.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(haut.data); bm.free()
m = haut.modifiers.new('lisse', 'SMOOTH'); m.factor = 0.5; m.iterations = D.get('lisse', 2)
bpy.ops.object.modifier_apply(modifier='lisse')
for p in haut.data.polygons: p.use_smooth = True

# ---------------------------------------------------------------- 2. maillage du jeu (décimé)
bas = haut.copy(); bas.data = haut.data.copy(); bas.name = NOM; bas.data.name = NOM
scene.collection.objects.link(bas)
actif(bas)
m = bas.modifiers.new('deci', 'DECIMATE'); m.ratio = D['tris'] / len(haut.data.polygons); m.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier='deci')
note('maillage du jeu : %d triangles' % len(bas.data.polygons))

# matières sur le maillage fin (poids par étiquette, en morceaux pour la mémoire)
TAGS = list(D['tags'].keys())
def poids_tags(Pg, sigma):
    out = {t: np.zeros(len(Pg), np.float32) for t in TAGS}; ex = {}
    for i0 in range(0, len(Pg), 200000):
        c = Champ(Pg[i0:i0 + 200000], True); D['build'](c)
        dm = np.stack([c.tags.get(t, np.full(c.n, 1e3, np.float32)) for t in TAGS], 1)
        w = np.exp(-(dm - dm.min(1, keepdims=True)) / sigma); w /= w.sum(1, keepdims=True)
        for j, t in enumerate(TAGS): out[t][i0:i0 + 200000] = w[:, j]
        for nom, (dv, vv) in c.extra.items():
            ex.setdefault(nom, np.zeros(len(Pg), np.float32))[i0:i0 + 200000] = np.where(dv < 0.15, vv, 0)
    return out, ex
Vh = sommets_jeu(haut)
WT, EX = poids_tags(Vh, VOX * 0.5)
for t in TAGS:
    a = haut.data.attributes.new('w_' + t, 'FLOAT', 'POINT'); a.data.foreach_set('value', WT[t])
for nom, v in EX.items():
    a = haut.data.attributes.new(nom, 'FLOAT', 'POINT'); a.data.foreach_set('value', v)
a = haut.data.attributes.new('haut', 'FLOAT', 'POINT'); a.data.foreach_set('value', Vh[:, 1].astype(np.float32))
note('matières du maillage fin')

# ---------------------------------------------------------------- 3. matières du maillage du jeu (par face) et dépliage UV
Vg = sommets_jeu(bas)
WTb, _ = poids_tags(Vg, VOX * 0.5)
MATS = []
for t in TAGS:
    nm = D['matieres'][t]
    if nm not in MATS: MATS.append(nm)
tag_mat = np.array([MATS.index(D['matieres'][t]) for t in TAGS])
Wv = np.stack([WTb[t] for t in TAGS], 1)
nf = len(bas.data.polygons)
fv = np.empty(nf * 3, np.int32); bas.data.polygons.foreach_get('vertices', fv); fv = fv.reshape(-1, 3)
Wf = Wv[fv].mean(1)                       # poids moyens par face
Wm = np.zeros((nf, len(MATS)))
for j in range(len(TAGS)): Wm[:, tag_mat[j]] += Wf[:, j]
fmat = np.argmax(Wm, 1).astype(np.int32)
actif(bas)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003, area_weight=0.0)
bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
bpy.ops.object.mode_set(mode='OBJECT')
for p in bas.data.polygons: p.use_smooth = True
note('UV faits ; faces par matière :', {MATS[i]: int((fmat == i).sum()) for i in range(len(MATS))})

# ---------------------------------------------------------------- 4. matériau source (maillage fin)
class Noeuds:
    def __init__(self, mat):
        mat.use_nodes = True
        self.t = mat.node_tree; self.n = self.t.nodes; self.l = self.t.links
        self.n.clear()
    def _in(self, sock, v):
        if isinstance(v, (int, float)): sock.default_value = v
        elif isinstance(v, tuple): sock.default_value = v
        else: self.l.new(v, sock)
    def m(self, op, a, b=None, c=None):
        nd = self.n.new('ShaderNodeMath'); nd.operation = op
        for i, v in enumerate((a, b, c)):
            if v is not None: self._in(nd.inputs[i], v)
        return nd.outputs[0]
    def attr(self, nom):
        nd = self.n.new('ShaderNodeAttribute'); nd.attribute_name = nom; return nd.outputs['Fac']
    def lisse(self, v, a, b):
        nd = self.n.new('ShaderNodeMapRange'); nd.interpolation_type = 'SMOOTHSTEP'; nd.clamp = True
        self._in(nd.inputs['Value'], v); nd.inputs['From Min'].default_value = a; nd.inputs['From Max'].default_value = b
        return nd.outputs['Result']
    def mix(self, f, a, b):
        nd = self.n.new('ShaderNodeMix'); nd.data_type = 'RGBA'
        self._in(nd.inputs[0], f); self._in(nd.inputs[6], a); self._in(nd.inputs[7], b)
        return nd.outputs[2]
    def mixf(self, f, a, b):
        return self.m('ADD', a, self.m('MULTIPLY', f, self.m('SUBTRACT', b, a)))
    def bruit(self, vec, echelle, detail=4.0, rug=0.6):
        nd = self.n.new('ShaderNodeTexNoise'); self._in(nd.inputs['Vector'], vec)
        nd.inputs['Scale'].default_value = echelle; nd.inputs['Detail'].default_value = detail
        nd.inputs['Roughness'].default_value = rug
        return nd.outputs['Fac']
    def voro(self, vec, echelle, feature='F1', sortie='Distance', rnd=1.0):
        nd = self.n.new('ShaderNodeTexVoronoi'); nd.feature = feature; self._in(nd.inputs['Vector'], vec)
        nd.inputs['Scale'].default_value = echelle
        try: nd.inputs['Randomness'].default_value = rnd
        except Exception: pass
        return nd.outputs[sortie]
    def vadd(self, a, b):
        nd = self.n.new('ShaderNodeVectorMath'); nd.operation = 'ADD'; self._in(nd.inputs[0], a); self._in(nd.inputs[1], b); return nd.outputs[0]
    def vscale(self, a, k):
        nd = self.n.new('ShaderNodeVectorMath'); nd.operation = 'SCALE'; self._in(nd.inputs[0], a); nd.inputs['Scale'].default_value = k; return nd.outputs[0]

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple([(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c] + [1.0])

src = bpy.data.materials.new('source')
N = Noeuds(src)
geo = N.n.new('ShaderNodeNewGeometry')
Pos = geo.outputs['Position']
Hy = N.attr('haut')
col = None; rg = None; met = None; h = None
for t in TAGS:
    T = D['tags'][t]; w = N.attr('w_' + t)
    n1 = N.bruit(Pos, T['ech'], 6, 0.62)
    n2 = N.bruit(Pos, T['ech'] * 0.18, 3, 0.5)
    c_t = N.mix(N.lisse(n1, 0.3, 0.7), srgb(T['c1']), srgb(T['c2']))
    c_t = N.mix(N.m('MULTIPLY', N.lisse(n2, 0.5, 0.72), 0.75), c_t, srgb(T['c3']))
    r_t = N.m('ADD', T['rg'], N.m('MULTIPLY', N.m('SUBTRACT', n1, 0.5), 0.25))
    m_t = T['met']
    h_t = N.m('MULTIPLY', n1, T['relief'])
    mo = T.get('motif')
    if mo == 'ecailles':
        v = N.voro(Pos, T['ech2'], 'F1', 'Distance')
        bosse = N.m('SUBTRACT', 1.0, N.lisse(v, 0.0, 0.55))
        h_t = N.m('ADD', h_t, N.m('MULTIPLY', bosse, T['relief'] * 0.8))
        c_t = N.mix(N.m('MULTIPLY', N.lisse(v, 0.35, 0.6), 0.55), c_t, srgb(T['c3']))
        rid = N.bruit(N.vscale(Pos, 1.0), 3.0, 2, 0.5)
        ride = N.m('SUBTRACT', 1.0, N.lisse(N.m('ABSOLUTE', N.m('SUBTRACT', rid, 0.5)), 0.0, 0.03))
        h_t = N.m('SUBTRACT', h_t, N.m('MULTIPLY', ride, T['relief'] * 1.5))
        c_t = N.mix(N.m('MULTIPLY', ride, 0.5), c_t, srgb('#191410'))
    elif mo == 'fissures':
        v = N.voro(Pos, 5.0, 'DISTANCE_TO_EDGE', 'Distance')
        fis = N.m('SUBTRACT', 1.0, N.lisse(v, 0.0, 0.025))
        fis = N.m('MULTIPLY', fis, N.lisse(N.bruit(Pos, 2.0, 2), 0.42, 0.55))
        h_t = N.m('SUBTRACT', h_t, N.m('MULTIPLY', fis, 0.012))
        c_t = N.mix(N.m('MULTIPLY', fis, 0.85), c_t, srgb('#2a2219'))
        r_t = N.mixf(fis, r_t, 0.85)
    elif mo == 'anneau':
        an = N.attr('anneau')
        s_ = N.m('SINE', N.m('MULTIPLY', an, T['freq']))
        h_t = N.m('ADD', h_t, N.m('MULTIPLY', s_, T['relief'] * 0.7))
        c_t = N.mix(N.m('MULTIPLY', N.lisse(s_, -0.2, 1.0), 0.45), c_t, srgb(T['c3']))
        c_t = N.mix(N.lisse(an, 0.75, 1.0), c_t, srgb('#6a5c48'))
    elif mo == 'rouille':
        ru = N.lisse(N.bruit(Pos, 3.0, 5, 0.7), 0.48, 0.62)
        c_t = N.mix(ru, c_t, srgb(T['c3']))
        r_t = N.mixf(ru, r_t, 0.9)
        m_t = N.m('SUBTRACT', 1.0, N.m('MULTIPLY', ru, 0.9))
        ray = N.bruit(N.vscale(Pos, 1.0), 40.0, 1, 0.5)
        h_t = N.m('ADD', h_t, N.m('MULTIPLY', ru, 0.002))
    elif mo == 'veines':
        vn = N.bruit(Pos, T['ech'] * 0.5, 3, 0.55)
        ve = N.m('SUBTRACT', 1.0, N.lisse(N.m('ABSOLUTE', N.m('SUBTRACT', vn, 0.5)), 0.0, 0.035))
        c_t = N.mix(N.m('MULTIPLY', ve, 0.9), c_t, srgb(T['c3']))
        h_t = N.m('ADD', h_t, N.m('MULTIPLY', ve, 0.004))
    # somme pondérée (les poids font 1 au total)
    vm = N.n.new('ShaderNodeVectorMath'); vm.operation = 'SCALE'; N.l.new(c_t, vm.inputs[0]); N.l.new(w, vm.inputs['Scale'])
    cw = vm.outputs[0]
    if col is None:
        col = cw; rg = N.m('MULTIPLY', w, r_t); met = N.m('MULTIPLY', w, m_t); h = N.m('MULTIPLY', w, h_t)
    else:
        col = N.vadd(col, cw)
        rg = N.m('ADD', rg, N.m('MULTIPLY', w, r_t)); met = N.m('ADD', met, N.m('MULTIPLY', w, m_t)); h = N.m('ADD', h, N.m('MULTIPLY', w, h_t))
# boue et poussière en bas des pattes
boue = N.m('MULTIPLY', N.m('SUBTRACT', 1.0, N.lisse(Hy, 0.0, D.get('boue', 0.8))), N.lisse(N.bruit(Pos, 4.0, 4), 0.3, 0.55))
col = N.mix(N.m('MULTIPLY', boue, 0.85), col, srgb('#3a2e22'))
rg = N.mixf(boue, rg, 0.9)
EMIS_TAGS = list(D.get('emissifs', {}).keys())
bump = N.n.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0; bump.inputs['Strength'].default_value = 1.0
N.l.new(h, bump.inputs['Height'])
emis = N.n.new('ShaderNodeEmission')
bsdf = N.n.new('ShaderNodeBsdfPrincipled'); N.l.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
N.l.new(col, bsdf.inputs['Base Color']); N.l.new(rg, bsdf.inputs['Roughness']); N.l.new(met, bsdf.inputs['Metallic'])
orm = N.n.new('ShaderNodeCombineColor'); orm.inputs[0].default_value = 1.0; N.l.new(rg, orm.inputs[1]); N.l.new(met, orm.inputs[2])
sortie = N.n.new('ShaderNodeOutputMaterial')
haut.data.materials.append(src)
SRC = dict(col=col, orm=orm.outputs[0], emis=emis, bsdf=bsdf, out=sortie)

# ---------------------------------------------------------------- 5. matériaux du jeu et cuisson
def image(nom, couleur):
    im = bpy.data.images.new(nom, TEX, TEX, alpha=False)
    im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
    return im
IM = dict(col=image(NOM + '_couleur', True), orm=image(NOM + '_rugosite_metal', False),
          nrm=image(NOM + '_normales', False), ao=image(NOM + '_ao', False))
JEU = []; TNS = []
for nm in MATS:
    jeu = bpy.data.materials.new(nm)
    G = Noeuds(jeu)
    pb = G.n.new('ShaderNodeBsdfPrincipled'); out = G.n.new('ShaderNodeOutputMaterial')
    G.l.new(pb.outputs[0], out.inputs['Surface'])
    TN = {}
    for k, im in IM.items():
        nd = G.n.new('ShaderNodeTexImage'); nd.image = im; TN[k] = nd
    G.l.new(TN['col'].outputs['Color'], pb.inputs['Base Color'])
    spl = G.n.new('ShaderNodeSeparateColor'); G.l.new(TN['orm'].outputs['Color'], spl.inputs[0])
    G.l.new(spl.outputs[1], pb.inputs['Roughness']); G.l.new(spl.outputs[2], pb.inputs['Metallic'])
    nmap = G.n.new('ShaderNodeNormalMap'); G.l.new(TN['nrm'].outputs['Color'], nmap.inputs['Color']); G.l.new(nmap.outputs[0], pb.inputs['Normal'])
    for t, k in D.get('emissifs', {}).items():
        if D['matieres'][t] == nm:
            G.l.new(TN['col'].outputs['Color'], pb.inputs['Emission Color']); pb.inputs['Emission Strength'].default_value = 1.0
    JEU.append(jeu); TNS.append((G, TN))
    bas.data.materials.append(jeu)
bas.data.polygons.foreach_set('material_index', fmat)

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1
CAGE = D['cage']

def cuire(type_, cle, echant):
    if type_ == 'EMIT':
        src.node_tree.links.new(SRC[cle], SRC['emis'].inputs['Color'])
        src.node_tree.links.new(SRC['emis'].outputs[0], SRC['out'].inputs['Surface'])
    else:
        src.node_tree.links.new(SRC['bsdf'].outputs[0], SRC['out'].inputs['Surface'])
    scene.cycles.samples = echant
    for o in list(bpy.context.selected_objects): o.select_set(False)
    haut.select_set(True); bas.select_set(True); bpy.context.view_layer.objects.active = bas
    k_ = {'col': 'col', 'orm': 'orm', 'NORMAL': 'nrm', 'AO': 'ao'}[cle if type_ == 'EMIT' else type_]
    for G_, TN_ in TNS: G_.t.nodes.active = TN_[k_]
    kw = dict(type=type_, use_selected_to_active=True, cage_extrusion=CAGE, max_ray_distance=CAGE * 2, margin=6)
    if type_ == 'NORMAL': kw['normal_space'] = 'TANGENT'
    bpy.ops.object.bake(**kw)
    note('cuisson', type_, cle)

scene.world = bpy.data.worlds.new('monde')
cuire('EMIT', 'col', 2)
cuire('EMIT', 'orm', 2)
cuire('NORMAL', 'NORMAL', 2)
scene.world.light_settings.distance = D['ao']
cuire('AO', 'AO', 10)
px = np.empty(TEX * TEX * 4, np.float32); IM['col'].pixels.foreach_get(px)
ao = np.empty(TEX * TEX * 4, np.float32); IM['ao'].pixels.foreach_get(ao)
f = 0.55 + 0.45 * ao[0::4]
for c_ in range(3): px[c_::4] *= f
IM['col'].pixels.foreach_set(px)
for G_, TN_ in TNS: G_.n.remove(TN_['ao'])
bpy.data.images.remove(IM['ao'])
for k in ('col', 'orm', 'nrm'):
    IM[k].pack()
    if APERCUS:
        os.makedirs(APERCUS, exist_ok=True)
        IM[k].save(filepath=os.path.join(APERCUS, 'tex-%s.png' % k))
bpy.data.objects.remove(haut)

# ---------------------------------------------------------------- 6. squelette (repère Blender)
OS = D['OS']; noms = [o[0] for o in OS]
arm_d = bpy.data.armatures.new(NOM + '_squelette'); arm = bpy.data.objects.new(NOM + '_squelette', arm_d)
scene.collection.objects.link(arm); actif(arm)
bpy.ops.object.mode_set(mode='EDIT')
for nom, h_, t_, up, par in OS:
    eb = arm_d.edit_bones.new(nom)
    eb.head = Vector(g2b(h_)); eb.tail = Vector(g2b(t_))
    eb.align_roll(Vector(g2b(up)))
    if par: eb.parent = arm_d.edit_bones[par]
    eb.use_deform = nom != 'racine'
bpy.ops.object.mode_set(mode='OBJECT')

# ---------------------------------------------------------------- 7. poids de peau (tirés des formes)
Vg = sommets_jeu(bas); nb = len(Vg)
c = Champ(Vg, True); D['build'](c)
dmin = np.min(np.stack([dd for dd, _ in c.os], 1), 1)
SIG = D.get('sigma_poids', VOX * 1.5)
W = {n: np.zeros(nb) for n in noms}
tot = np.zeros(nb)
for dd, spec in c.os:
    fw = np.exp(-np.clip(dd - dmin, 0, 50 * SIG) / SIG)
    tot += fw
    if isinstance(spec, str):
        W[spec] += fw
    else:
        _, pts, sg = spec
        ww = np.stack([np.exp(-np.sum((Vg - np.array(p_)) ** 2, 1) / (2 * sg * sg)) for _, p_ in pts], 1)
        ww /= ww.sum(1, keepdims=True)
        for j, (b_, _) in enumerate(pts): W[b_] += fw * ww[:, j]
ed = np.empty(len(bas.data.edges) * 2, np.int32); bas.data.edges.foreach_get('vertices', ed); ed = ed.reshape(-1, 2)
deg = np.bincount(ed.ravel(), minlength=nb).astype(float)
M = np.stack([W[n] for n in noms], 1); M /= np.maximum(M.sum(1, keepdims=True), 1e-9)
for _ in range(D.get('lisse_poids', 3)):
    acc = np.zeros_like(M); np.add.at(acc, ed[:, 0], M[ed[:, 1]]); np.add.at(acc, ed[:, 1], M[ed[:, 0]])
    M = 0.5 * M + 0.5 * acc / np.maximum(deg, 1)[:, None]
ordre = np.argsort(-M, 1)[:, 4:]
np.put_along_axis(M, ordre, 0.0, 1)
M[M < 0.02] = 0; M /= M.sum(1, keepdims=True)
for j, n in enumerate(noms):
    idx = np.nonzero(M[:, j])[0]
    if not len(idx): continue
    vg = bas.vertex_groups.new(name=n)
    for i in idx: vg.add([int(i)], float(M[i, j]), 'REPLACE')
bas.parent = arm
mod = bas.modifiers.new('squelette', 'ARMATURE'); mod.object = arm
note('poids de peau : %d os' % len(noms))

# ---------------------------------------------------------------- 8. animations
RB = {n: np.array(arm_d.bones[n].matrix_local.to_3x3()) for n in noms}
arm.animation_data_create()
def poser(pose, frame):
    for nom in noms:
        pb_ = arm.pose.bones[nom]; pb_.rotation_mode = 'QUATERNION'
        q = pose.get(nom, {})
        A = q.get('r', np.eye(3)); Ab = CGB @ A @ CGB.T
        Ql = RB[nom].T @ Ab @ RB[nom]
        pb_.rotation_quaternion = Matrix(Ql.tolist()).to_quaternion()
        pb_.keyframe_insert('rotation_quaternion', frame=frame)
        t = q.get('t', (0, 0, 0))
        pb_.location = Vector(RB[nom].T @ g2b(t))
        pb_.keyframe_insert('location', frame=frame)
        s = q.get('s', 1.0)
        s = (s, s, s) if isinstance(s, (int, float)) else tuple(s)
        pb_.scale = Vector(s)
        pb_.keyframe_insert('scale', frame=frame)
ACTS = []
for nom_a, fn, nfr, boucle in D['anims']:
    act = bpy.data.actions.new(nom_a); act.use_fake_user = True; arm.animation_data.action = act
    for f_ in range(0, nfr + 1):
        poser(fn(f_ if not boucle or f_ < nfr else 0) if boucle else fn(f_), f_ + 1)
    ACTS.append(act)
arm.animation_data.action = ACTS[0]
scene.render.fps = FPS
note('animations :', ', '.join('%s (%d images)' % (a[0], a[2]) for a in D['anims']))

# ---------------------------------------------------------------- 9. export GLB
os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
for o in list(bpy.context.selected_objects): o.select_set(False)
for o in (arm, bas): o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.gltf(filepath=SORTIE, export_format='GLB', use_selection=True,
                          export_image_format='JPEG', export_jpeg_quality=86, export_image_quality=86,
                          export_animations=True, export_animation_mode='ACTIONS', export_skins=True,
                          export_yup=True, export_apply=False, export_force_sampling=True)
note('GLB écrit : %s (%.2f Mo), %d triangles' % (SORTIE, os.path.getsize(SORTIE) / 1e6, len(bas.data.polygons)))

# ---------------------------------------------------------------- 10. aperçus Cycles (petits, sur demande)
if APERCUS:
    os.makedirs(APERCUS, exist_ok=True)
    w = scene.world; w.use_nodes = True
    bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (0.05, 0.055, 0.065, 1); bg.inputs[1].default_value = 1.0
    if not w.node_tree.nodes.get('World Output'):
        wo = w.node_tree.nodes.new('ShaderNodeOutputWorld'); w.node_tree.links.new(bg.outputs[0], wo.inputs[0])
    def lampe(nom, pos, energie, couleur, taille, cible):
        ld = bpy.data.lights.new(nom, 'AREA'); ld.energy = energie; ld.color = couleur; ld.size = taille
        lo_ = bpy.data.objects.new(nom, ld); scene.collection.objects.link(lo_); lo_.location = Vector(g2b(pos))
        lo_.rotation_euler = (Vector(g2b(cible)) - Vector(g2b(pos))).to_track_quat('-Z', 'Y').to_euler()
    ctr = np.array(D['vues'][0][2]); E = float(np.max(np.array(D['hi']) - np.array(D['lo'])))
    lampe('cle', ctr + E * np.array([0.9, 1.0, 0.8]), 900 * E * E / 25, (1.0, 0.82, 0.65), E * 0.4, ctr)
    lampe('remplissage', ctr + E * np.array([-1.0, 0.3, 0.6]), 250 * E * E / 25, (0.65, 0.78, 1.0), E * 0.6, ctr)
    lampe('contre', ctr + E * np.array([0.0, 0.8, -1.2]), 500 * E * E / 25, (1, 1, 1), E * 0.3, ctr)
    bpy.ops.mesh.primitive_plane_add(size=E * 6); sol = bpy.context.active_object
    ms = bpy.data.materials.new('sol'); ms.use_nodes = True
    ms.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (0.03, 0.03, 0.03, 1)
    sol.data.materials.append(ms)
    cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    scene.cycles.samples = 16
    try: scene.cycles.use_denoising = True
    except Exception: pass
    scene.view_settings.view_transform = 'AgX'
    for nom_v, pos, cible, focale in D['vues']:
        arm.animation_data.action = ACTS[0]; scene.frame_set(1)
        cam.location = Vector(g2b(pos)); cam_d.lens = focale
        cam.rotation_euler = (Vector(g2b(cible)) - Vector(g2b(pos))).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(APERCUS, NOM + '-' + nom_v + '.png')
        bpy.ops.render.render(write_still=True)
        note('aperçu', nom_v)
note('fini')
