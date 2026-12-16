# Façades modulaires pour Dernier toit (rue du robot au maximum), bâties par script avec Blender (module bpy).
# Lancer :  <python avec bpy> outils/blender/immeubles.py [--apercus DOSSIER]
# Écrit modeles/immeubles.glb : un objet nommé par module, tous posés à l'origine, et un atlas 2048 partagé
# (couleur, rugosité et métal, normales) pour brique, crépi, béton, bardeaux, bois, métal et intérieurs de fenêtres.
#
# Repère d'un module de façade (Blender, mètres) : X le long de la façade (de -2 à +2), Z vers le haut (0 = trottoir),
# la face du mur est le plan Y = 0, tournée vers -Y (la rue) ; le bâtiment est derrière (+Y). Exporté en Y vers le haut :
# dans Three.js le mur regarde +Z, le bâtiment est vers -Z, X ne change pas.
# Module : 4 m de large. Rez-de-chaussée : 4,2 m. Étage : 3,2 m. Couronnement : 1,55 m au-dessus du dernier étage.
# Toutes les textures sont calculées en numpy (périodiques, aucune image externe) ; les UV sont calculées en mètres et
# chaque face est coupée aux bords de sa case d'atlas, donc les motifs se raccordent d'un module à l'autre.
import sys, os, time, math, json, struct
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

T0 = time.time()
ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.normpath(os.path.join(ICI, '..', '..'))
SORTIE = os.path.join(DEPOT, 'modeles', 'immeubles.glb')
ARGS = sys.argv[1:]
APERCUS = ARGS[ARGS.index('--apercus') + 1] if '--apercus' in ARGS else None
LM, HR, HE = 4.0, 4.2, 3.2          # largeur de module, hauteur du rez-de-chaussée, hauteur d'étage
ATLAS = 2048
PAD = 12                            # marge de chaque case (motif prolongé) contre les fuites du filtrage
GEN = np.random.default_rng(1913)

def note(*a):
    print('[%6.1f s]' % (time.time() - T0), *a, flush=True)

MATS = ['mur', 'crepi', 'beton', 'toiture', 'bois', 'bardage', 'metal', 'cadre', 'vitre', 'vitre_allumee', 'interieur']
MI = {m: i for i, m in enumerate(MATS)}
# case d'atlas de chaque matériau : (x, y, largeur, hauteur) en pixels depuis le bas à gauche, période (mètres) en u et v
CASES = {
    'brique':    (0, 1024, 1024, 1024, 4.0, 3.2),
    'crepi':     (1024, 1024, 1024, 1024, 4.0, 4.2),
    'beton':     (0, 512, 1024, 512, 2.0, 1.0),
    'toiture':   (0, 0, 1024, 512, 4.0, 2.0),
    'bois':      (1024, 512, 1024, 512, 4.0, 2.0),
    'metal':     (1024, 0, 512, 512, 2.0, 2.0),
    'interieur': (1536, 0, 512, 512, 0, 0),
}
CASE_MAT = {'mur': 'brique', 'crepi': 'crepi', 'beton': 'beton', 'toiture': 'toiture', 'bois': 'bois', 'bardage': 'bois',
            'metal': 'metal', 'cadre': 'metal', 'interieur': 'beton'}

# =====================================================================================================================
# 1. Géométrie
# =====================================================================================================================
class Cadre:
    """Repère local d'un mur : a le long du mur (vers la droite vu de dehors), d vers l'intérieur, b vers le haut."""
    def __init__(s, o, ea, ed, eb):
        s.o, s.ea, s.ed, s.eb = Vector(o), Vector(ea), Vector(ed), Vector(eb)
    def P(s, a, d, b):
        return s.o + s.ea * a + s.ed * d + s.eb * b
    def V(s, h):
        return s.ea * h[0] + s.ed * h[1] + s.eb * h[2]

AVANT = Cadre((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))

class Mod:
    def __init__(s, nom):
        s.nom = nom
        s.bm = bmesh.new()
        s.uv = s.bm.loops.layers.uv.new('UVMap')
        s.lv = s.bm.faces.layers.int.new('verre')     # 1 : UV déjà posées (vitres)

    def poly(s, F, pts, mat, hint, uvs=None):
        vs = [s.bm.verts.new(F.P(*p)) for p in pts]
        f = s.bm.faces.new(vs)
        f.material_index = MI[mat]
        f.normal_update()
        if f.normal.dot(F.V(hint)) < 0:
            f.normal_flip()
            if uvs: uvs = None   # l'ordre des boucles a changé : on repose les UV plus bas
        if uvs is not None or mat in ('vitre', 'vitre_allumee'):
            f[s.lv] = 1
        return f

    def box(s, F, a0, a1, d0, d1, b0, b1, mat, skip='', rot=0.0, ch=0.0):
        """Boîte dans le repère F. skip : faces omises (a A d D b B = côté min / max). rot : rotation dans le plan (a, b)."""
        ca, cb = (a0 + a1) / 2, (b0 + b1) / 2
        c, sn = math.cos(rot), math.sin(rot)
        def q(a, d, b):
            x, y = a - ca, b - cb
            return (ca + x * c - y * sn, d, cb + x * sn + y * c)
        if ch > 0:
            r = bmesh.ops.create_cube(s.bm, size=1.0)
            vs = r['verts']
            for v in vs:
                x, y, z = v.co
                a = a0 if x < 0 else a1; d = d0 if y < 0 else d1; b = b0 if z < 0 else b1
                v.co = F.P(*q(a, d, b))
            ed = list({e for v in vs for e in v.link_edges})
            fs = {f for v in vs for f in v.link_faces}
            for f in fs: f.material_index = MI[mat]          # avant le biseau : les faces du biseau copient leurs voisines
            ch = min(ch, (a1 - a0) * 0.45, (d1 - d0) * 0.45, (b1 - b0) * 0.45)
            o = bmesh.ops.bevel(s.bm, geom=ed, offset=ch, offset_type='OFFSET', segments=1, profile=0.5, affect='EDGES', clamp_overlap=True)
            fs |= set(o['faces'])
            for f in fs:
                if f.is_valid: f.material_index = MI[mat]
            return
        A = (a0, a1); D = (d0, d1); B = (b0, b1)
        faces = {
            'a': ([(a0, d0, b0), (a0, d1, b0), (a0, d1, b1), (a0, d0, b1)], (-1, 0, 0)),
            'A': ([(a1, d0, b0), (a1, d0, b1), (a1, d1, b1), (a1, d1, b0)], (1, 0, 0)),
            'd': ([(a0, d0, b0), (a0, d0, b1), (a1, d0, b1), (a1, d0, b0)], (0, -1, 0)),
            'D': ([(a0, d1, b0), (a1, d1, b0), (a1, d1, b1), (a0, d1, b1)], (0, 1, 0)),
            'b': ([(a0, d0, b0), (a1, d0, b0), (a1, d1, b0), (a0, d1, b0)], (0, 0, -1)),
            'B': ([(a0, d0, b1), (a0, d1, b1), (a1, d1, b1), (a1, d0, b1)], (0, 0, 1)),
        }
        for k, (pts, h) in faces.items():
            if k in skip: continue
            hh = (h[0] * c - h[2] * sn, h[1], h[0] * sn + h[2] * c)
            s.poly(F, [q(*p) for p in pts], mat, hh)

    def hexa(s, F, P8, mat, skip=()):
        """Hexaèdre convexe : P8 = 4 coins du bas puis 4 du haut (même ordre). Faces orientées depuis le centre."""
        cen = [sum(p[i] for p in P8) / 8 for i in range(3)]
        idx = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        for k, ii in enumerate(idx):
            if k in skip: continue
            pts = [P8[i] for i in ii]
            fc = [sum(p[j] for p in pts) / 4 for j in range(3)]
            s.poly(F, pts, mat, tuple(fc[j] - cen[j] for j in range(3)))

    def profil(s, F, pts, a0, a1, mat, caps=True):
        """Profil fermé (d, b) tiré le long de a, de a0 à a1."""
        n = len(pts)
        aire = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
        sg = 1 if aire > 0 else -1
        for i in range(n):
            (d0, b0), (d1, b1) = pts[i], pts[(i + 1) % n]
            hd, hb = (b1 - b0) * sg, -(d1 - d0) * sg
            s.poly(F, [(a0, d0, b0), (a1, d0, b0), (a1, d1, b1), (a0, d1, b1)], mat, (0, hd, hb))
        if caps:
            s.poly(F, [(a0, d, b) for d, b in pts], mat, (-1, 0, 0))
            s.poly(F, [(a1, d, b) for d, b in pts], mat, (1, 0, 0))

    def mur(s, F, a0, a1, b0, b1, trous, mat, prof=0.0, mat_rev=None, d=0.0, haut=None):
        """Mur plan (d constant, tourné vers -d) percé de trous rectangulaires (a0, a1, b0, b1[, profondeur, matériau, dessous]).
        Le tableau du dessous est omis quand un appui le couvre (dessous = False) ; haut : matériau du tableau du haut."""
        As = sorted({a0, a1} | {t[0] for t in trous} | {t[1] for t in trous})
        Bs = sorted({b0, b1} | {t[2] for t in trous} | {t[3] for t in trous})
        As = [x for x in As if a0 <= x <= a1]; Bs = [x for x in Bs if b0 <= x <= b1]
        for i in range(len(As) - 1):
            for j in range(len(Bs) - 1):
                ca, cb = (As[i] + As[i + 1]) / 2, (Bs[j] + Bs[j + 1]) / 2
                if any(t[0] < ca < t[1] and t[2] < cb < t[3] for t in trous): continue
                s.poly(F, [(As[i], d, Bs[j]), (As[i + 1], d, Bs[j]), (As[i + 1], d, Bs[j + 1]), (As[i], d, Bs[j + 1])], mat, (0, -1, 0))
        for t in trous:
            p = t[4] if len(t) > 4 else prof
            if p <= 0: continue
            mr = t[5] if len(t) > 5 else (mat_rev or mat)
            ta0, ta1, tb0, tb1 = t[:4]
            e = d + p
            s.poly(F, [(ta0, d, tb0), (ta0, e, tb0), (ta0, e, tb1), (ta0, d, tb1)], mr, (1, 0, 0))
            s.poly(F, [(ta1, d, tb0), (ta1, e, tb0), (ta1, e, tb1), (ta1, d, tb1)], mr, (-1, 0, 0))
            dessous = t[6] if len(t) > 6 else (tb0 > b0 + 1e-6)
            if dessous:
                s.poly(F, [(ta0, d, tb0), (ta1, d, tb0), (ta1, e, tb0), (ta0, e, tb0)], mr, (0, 0, 1))
            s.poly(F, [(ta0, d, tb1), (ta1, d, tb1), (ta1, e, tb1), (ta0, e, tb1)], haut or mr, (0, 0, -1))

    def verre(s, F, a0, a1, b0, b1, d, mat, sous, rect=None):
        """Vitre (quad tourné vers -d). Ses UV couvrent une sous-case d'intérieur (0 à 3) selon le rectangle de la fenêtre."""
        ra0, ra1, rb0, rb1 = rect or (a0, a1, b0, b1)
        x0, y0, w, h = CASES['interieur'][:4]
        sx, sy = x0 + (sous % 2) * w / 2, y0 + (sous // 2) * h / 2
        m = 8
        def uv(a, b):
            u = (a - ra0) / (ra1 - ra0); v = (b - rb0) / (rb1 - rb0)
            return ((sx + m + u * (w / 2 - 2 * m)) / ATLAS, (sy + m + v * (h / 2 - 2 * m)) / ATLAS)
        pts = [(a0, d, b0), (a1, d, b0), (a1, d, b1), (a0, d, b1)]
        f = s.poly(F, pts, mat, (0, -1, 0), uvs=True)
        for l in f.loops:
            co = l.vert.co - F.o
            l[s.uv].uv = uv(co.dot(F.ea), co.dot(F.eb))
        return f

    def eclat(s, F, pts, d, rect, sous):
        """Éclat de verre resté dans le cadre (triangle)."""
        ra0, ra1, rb0, rb1 = rect
        x0, y0, w, h = CASES['interieur'][:4]
        sx, sy = x0 + (sous % 2) * w / 2, y0 + (sous // 2) * h / 2
        f = s.poly(F, [(a, d, b) for a, b in pts], 'vitre', (0, -1, 0), uvs=True)
        for l in f.loops:
            co = l.vert.co - F.o
            u = (co.dot(F.ea) - ra0) / (ra1 - ra0); v = (co.dot(F.eb) - rb0) / (rb1 - rb0)
            l[s.uv].uv = ((sx + 8 + u * (w / 2 - 16)) / ATLAS, (sy + 8 + v * (h / 2 - 16)) / ATLAS)

    def cylindre(s, F, a, d, b0, b1, r, mat, n=8):
        pts_bas = [(a + r * math.cos(2 * math.pi * k / n), d + r * math.sin(2 * math.pi * k / n), b0) for k in range(n)]
        pts_haut = [(x, y, b1) for x, y, _ in pts_bas]
        for k in range(n):
            k2 = (k + 1) % n
            h = (math.cos(2 * math.pi * (k + .5) / n), math.sin(2 * math.pi * (k + .5) / n), 0)
            s.poly(F, [pts_bas[k], pts_bas[k2], pts_haut[k2], pts_haut[k]], mat, h)
        s.poly(F, pts_haut, mat, (0, 0, 1))

# ---------------------------------------------------------------- découpe aux cases d'atlas et UV
def axes(n):
    n = Vector(n).normalized()
    if abs(n.z) > 0.985:
        u = Vector((1, 0, 0))
    else:
        u = Vector((0, 0, 1)).cross(n).normalized()
    v = n.cross(u).normalized()
    return u, v

def uv_atlas(M):
    bm = M.bm
    eps = 1e-4
    # 1. couper les faces texturées aux bords de leur case
    pret = False
    tours = 0
    while not pret:
        pret = True; tours += 1
        for f in list(bm.faces):
            if not f.is_valid or f[M.lv]: continue
            mat = MATS[f.material_index]
            cs = CASES[CASE_MAT[mat]]
            u, v = axes(f.normal)
            for dirv, P in ((u, cs[4]), (v, cs[5])):
                vals = [x.co.dot(dirv) for x in f.verts]
                lo, hi = min(vals), max(vals)
                k0 = math.floor(lo / P + eps); k1 = math.ceil(hi / P - eps)
                if k1 - k0 > 1:
                    geom = [f] + list(f.edges) + list(f.verts)
                    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=dirv * ((k0 + 1) * P), plane_no=dirv)
                    pret = False
                    break
            if not pret: break
        if tours > 20000: raise RuntimeError('découpe sans fin')
    # 2. UV
    for f in bm.faces:
        if f[M.lv]: continue
        mat = MATS[f.material_index]
        x0, y0, w, h, Pu, Pv = CASES[CASE_MAT[mat]]
        u, v = axes(f.normal)
        c = f.calc_center_median()
        cu = math.floor(c.dot(u) / Pu); cv = math.floor(c.dot(v) / Pv)
        for l in f.loops:
            uu = l.vert.co.dot(u) / Pu - cu; vv = l.vert.co.dot(v) / Pv - cv
            uu = min(max(uu, 0.0), 1.0); vv = min(max(vv, 0.0), 1.0)
            l[M.uv].uv = ((x0 + PAD + uu * (w - 2 * PAD)) / ATLAS, (y0 + PAD + vv * (h - 2 * PAD)) / ATLAS)
    return tours

# =====================================================================================================================
# 2. Les modules
# =====================================================================================================================
def appui(M, F, a0, a1, b, saillie=0.06, prof=0.16, mat='beton'):
    """Appui de fenêtre en béton, dessus en pente, goutte d'eau dessous."""
    M.profil(F, [(prof, b), (-saillie, b - 0.025), (-saillie, b - 0.075), (-saillie + 0.02, b - 0.085), (0.0, b - 0.085)], a0, a1, mat)

def fenetre(M, F, c, b0, w, h, genre, sous=0, prof=0.16, mat_mur='mur', linteau='beton', volets=False):
    """Fenêtre à guillotine. genre : 'vitre', 'allumee', 'brisee', 'planches'. Le trou est fait par M.mur."""
    a0, a1, b1 = c - w / 2, c + w / 2, b0 + h
    rect = (a0, a1, b0, b1)
    t = 0.065
    # appui et linteau
    appui(M, F, a0 - 0.12, a1 + 0.12, b0, prof=prof)
    if linteau == 'beton':
        M.box(F, a0 - 0.14, a1 + 0.14, -0.025, 0.0, b1, b1 + 0.22, 'beton', skip='D')
    elif linteau == 'cadre':
        M.box(F, a0 - 0.1, a1 + 0.1, -0.05, 0.0, b1, b1 + 0.16, 'cadre', skip='D')
        M.box(F, a0 - 0.14, a1 + 0.14, -0.08, 0.0, b1 + 0.16, b1 + 0.2, 'cadre', skip='D')
    # dormant
    dd0, dd1 = prof - 0.07, prof - 0.01
    M.box(F, a0, a0 + t, dd0, dd1, b0, b1, 'cadre', skip='Dbb')
    M.box(F, a1 - t, a1, dd0, dd1, b0, b1, 'cadre', skip='Dbb')
    M.box(F, a0 + t, a1 - t, dd0, dd1, b0, b0 + t, 'cadre', skip='Dab')
    M.box(F, a0 + t, a1 - t, dd0, dd1, b1 - t, b1, 'cadre', skip='DaB')
    bm_ = b0 + h * 0.52
    if genre == 'brisee':
        # plus de vitre : intérieur sombre, rideau arraché, quelques éclats
        p = 1.1
        M.poly(F, [(a0, p, b0), (a1, p, b0), (a1, p, b1), (a0, p, b1)], 'interieur', (0, -1, 0))
        M.poly(F, [(a0, prof, b0), (a0, p, b0), (a0, p, b1), (a0, prof, b1)], 'interieur', (1, 0, 0))
        M.poly(F, [(a1, prof, b0), (a1, prof, b1), (a1, p, b1), (a1, p, b0)], 'interieur', (-1, 0, 0))
        M.poly(F, [(a0, prof, b1), (a1, prof, b1), (a1, p, b1), (a0, p, b1)], 'interieur', (0, 0, -1))
        M.poly(F, [(a0, prof, b0), (a0, p, b0), (a1, p, b0), (a1, prof, b0)], 'interieur', (0, 0, 1))
        M.box(F, a0 + t, a1 - t, dd0 + 0.01, dd0 + 0.04, bm_ - 0.03, bm_ + 0.03, 'cadre', rot=0.22)   # traverse tordue
        dv = dd0 + 0.03
        A0, A1, B0, B1 = a0 + t, a1 - t, b0 + t, b1 - t
        M.eclat(F, [(A0, B1), (A0 + 0.32, B1), (A0, B1 - 0.45)], dv, rect, sous)
        M.eclat(F, [(A1, B0), (A1, B0 + 0.38), (A1 - 0.22, B0)], dv, rect, sous)
        M.eclat(F, [(A1, B1), (A1, B1 - 0.2), (A1 - 0.12, B1)], dv, rect, sous)
        M.eclat(F, [(A0, B0), (A0 + 0.18, B0), (A0, B0 + 0.12)], dv, rect, sous)
        # rideau qui pend dehors par le trou
        M.hexa(F, [(a0 + 0.12, prof - 0.02, b1 - 0.1), (a0 + 0.42, prof - 0.02, b1 - 0.1), (a0 + 0.42, prof + 0.01, b1 - 0.1), (a0 + 0.12, prof + 0.01, b1 - 0.1),
                   (a0 + 0.05, -0.02, b0 + 0.25), (a0 + 0.38, -0.05, b0 + 0.1), (a0 + 0.38, -0.02, b0 + 0.1), (a0 + 0.05, 0.0, b0 + 0.25)], 'bois')
    else:
        mv = 'vitre_allumee' if genre == 'allumee' else 'vitre'
        # deux châssis : bas en arrière, haut en avant
        M.verre(F, a0 + t, a1 - t, b0 + t, bm_, dd0 + 0.035, mv, sous, rect)
        M.verre(F, a0 + t, a1 - t, bm_, b1 - t, dd0 + 0.02, mv, sous, rect)
        M.box(F, a0 + t, a1 - t, dd0 + 0.0, dd0 + 0.045, bm_ - 0.035, bm_ + 0.035, 'cadre', skip='D')    # traverse
        M.box(F, a0 + t, a0 + t + 0.045, dd0, dd0 + 0.03, bm_, b1 - t, 'cadre', skip='Dbd')                # montants du haut
        M.box(F, a1 - t - 0.045, a1 - t, dd0, dd0 + 0.03, bm_, b1 - t, 'cadre', skip='Dbd')
        if genre == 'planches':
            # condamnée : planches clouées devant le trou
            R = np.random.default_rng(int(c * 100 + b0 * 7) & 0xffff)
            n = 4
            for k in range(n):
                bb = b0 + 0.15 + k * (h - 0.3) / (n - 1)
                ang = R.uniform(-0.14, 0.14)
                M.box(F, a0 - 0.16, a1 + 0.16, -0.045 - 0.003 * k, -0.003 * k, bb - 0.09, bb + 0.09, 'bois', rot=ang)
    if volets:
        for sg in (-1, 1):
            va0 = a0 - 0.08 - w / 2 if sg < 0 else a1 + 0.08
            M.box(F, va0, va0 + w / 2, -0.06, -0.025, b0 + 0.02, b1 - 0.02, 'bois', skip='D')
            for k in range(1, 3):
                M.box(F, va0 + 0.04, va0 + w / 2 - 0.04, -0.075, -0.06, b0 + k * h / 3 - 0.02, b0 + k * h / 3 + 0.02, 'bois', skip='D')

# ---------------------------------------------------------------- rez-de-chaussée commercial
def rdc_commun(M, trous, enseigne=True):
    F = AVANT
    M.mur(F, -2, 2, 0, HR, trous, 'crepi', prof=0.12)
    # demi-pilastres aux deux bords (deux modules voisins font un pilastre entier)
    for sg in (-1, 1):
        a0, a1 = (-2, -1.74) if sg < 0 else (1.74, 2)
        M.box(F, a0, a1, -0.09, 0, 0.36, 3.24, 'crepi', skip='aADb' if sg < 0 else 'aADb')
        M.poly(F, [(a1 if sg < 0 else a0, -0.09, 0.36), (a1 if sg < 0 else a0, 0, 0.36), (a1 if sg < 0 else a0, 0, 3.24), (a1 if sg < 0 else a0, -0.09, 3.24)], 'crepi', (-sg, 0, 0))
        e0, e1 = (-2, -1.7) if sg < 0 else (1.7, 2)
        M.box(F, e0, e1, -0.13, 0, 0, 0.36, 'beton', skip='D' + ('a' if sg < 0 else 'A'))        # socle
        M.box(F, e0, e1, -0.14, 0, 3.24, 3.38, 'beton', skip='D' + ('a' if sg < 0 else 'A'))      # chapiteau
    # bandeau d'enseigne et corniche du rez-de-chaussée
    M.box(F, -1.74, 1.74, -0.04, 0, 3.38, 3.92, 'crepi', skip='DaA')
    M.profil(F, [(0, 3.92), (-0.10, 3.92), (-0.12, 3.95), (-0.20, 4.0), (-0.22, 4.06), (-0.22, 4.12), (0.0, 4.12)], -2, 2, 'beton', caps=False)

def rdc_a():
    M = Mod('rdc_a'); F = AVANT
    # vitrine + porte en retrait
    va0, va1, vb0, vb1 = -1.6, 0.42, 0.5, 3.2
    pa0, pa1, pb1 = 0.62, 1.6, 3.2
    rdc_commun(M, [(va0, va1, vb0, vb1, 0.14, 'crepi', False), (pa0, pa1, 0.0, pb1, 0.9, 'crepi', False)])
    # vitrine : cadre métal, imposte, vitre allumée (intérieur de boutique)
    t = 0.06; dd = 0.1
    M.box(F, va0, va1, dd - 0.04, dd + 0.02, vb0, vb0 + 0.1, 'metal', skip='D')
    M.box(F, va0, va0 + t, dd - 0.04, dd + 0.02, vb0 + 0.1, vb1, 'metal', skip='D')
    M.box(F, va1 - t, va1, dd - 0.04, dd + 0.02, vb0 + 0.1, vb1, 'metal', skip='D')
    M.box(F, va0 + t, va1 - t, dd - 0.04, dd + 0.02, vb1 - t, vb1, 'metal', skip='D')
    M.box(F, va0 + t, va1 - t, dd - 0.05, dd + 0.02, 2.62, 2.7, 'metal', skip='D')
    M.box(F, -0.62, -0.56, dd - 0.04, dd + 0.02, 2.7, vb1 - t, 'metal', skip='D')
    M.verre(F, va0 + t, va1 - t, vb0 + 0.1, 2.62, dd, 'vitre_allumee', 3)
    M.verre(F, va0 + t, -0.62, 2.7, vb1 - t, dd, 'vitre', 1, (va0, va1, 2.0, vb1 + 0.6))
    M.verre(F, -0.56, va1 - t, 2.7, vb1 - t, dd, 'vitre', 1, (va0, va1, 2.0, vb1 + 0.6))
    appui(M, F, va0, va1, vb0, saillie=0.05, prof=0.1)
    # porte en retrait : marche, sol du retrait, fond et porte
    M.box(F, pa0 - 0.05, pa1 + 0.05, -0.28, 0.9, 0, 0.16, 'beton', skip='D', ch=0.01)
    fd = 0.9
    M.mur(F, pa0, pa1, 0.16, pb1, [(0.74, 1.48, 0.16, 2.48, 0.0)], 'crepi', d=fd)
    M.box(F, 0.74, 1.48, fd + 0.04, fd + 0.08, 0.16, 2.48, 'bois', skip='D')                       # battant
    M.box(F, 0.86, 1.36, fd + 0.02, fd + 0.04, 1.3, 2.32, 'metal', skip='D')                       # cadre du hublot
    M.verre(F, 0.9, 1.32, 1.34, 2.28, fd + 0.015, 'vitre', 2)
    M.box(F, 0.84, 0.9, fd - 0.02, fd + 0.04, 1.0, 1.12, 'metal', skip='D')                        # poignée
    M.box(F, 0.68, 1.54, fd - 0.04, fd + 0.0, 2.48, 2.56, 'metal', skip='D')                       # linteau de la porte
    M.verre(F, 0.74, 1.48, 2.6, 3.1, fd - 0.01, 'vitre_allumee', 0)                               # imposte
    return M

def rdc_b():
    M = Mod('rdc_b'); F = AVANT
    oa0, oa1, ob0, ob1 = -1.6, 1.6, 0.14, 3.0
    rdc_commun(M, [(oa0, oa1, ob0, ob1, 0.12)])
    M.box(F, oa0 - 0.02, oa1 + 0.02, -0.06, 0.12, 0, ob0, 'beton', skip='D', ch=0.01)             # seuil
    # rideau de fer baissé : lames en relief
    n = int((2.96 - ob0) / 0.1)
    pts = []
    for k in range(n):
        b = ob0 + 0.1 + k * 0.1
        pts.append((b, 0.075)); pts.append((b + 0.05, 0.055))
    for i in range(len(pts) - 1):
        (b0, d0), (b1, d1) = pts[i], pts[i + 1]
        M.poly(F, [(oa0 + 0.07, d0, b0), (oa1 - 0.07, d0, b0), (oa1 - 0.07, d1, b1), (oa0 + 0.07, d1, b1)], 'metal', (0, -1, 0))
    M.box(F, oa0 + 0.07, oa1 - 0.07, 0.04, 0.09, ob0, ob0 + 0.1, 'metal', skip='D')                # lame du bas
    M.box(F, -0.25, 0.25, 0.02, 0.04, ob0 + 0.03, ob0 + 0.08, 'metal', skip='D')                   # poignée
    M.box(F, 0.6, 0.68, 0.01, 0.04, ob0 + 0.02, ob0 + 0.14, 'metal', skip='D')                     # cadenas
    for sg in (-1, 1):
        g0 = oa0 if sg < 0 else oa1 - 0.07
        M.box(F, g0, g0 + 0.07, 0.03, 0.12, ob0, ob1, 'metal', skip='D')                          # coulisses
    M.box(F, oa0 - 0.05, oa1 + 0.05, -0.16, 0.0, ob1, ob1 + 0.34, 'metal', skip='D', ch=0.015)   # coffre
    return M

def rdc_c():
    M = Mod('rdc_c'); F = AVANT
    pa0, pa1, pb0, pb1 = -0.72, 0.72, 0.3, 3.15
    fa = [(-1.58, -1.06), (1.06, 1.58)]
    trous = [(pa0, pa1, 0.0, pb1, 0.45, 'crepi', False)] + [(a0, a1, 1.0, 2.6, 0.14, 'crepi', False) for a0, a1 in fa]
    rdc_commun(M, trous)
    # entourage de pierre, clé
    M.box(F, pa0 - 0.2, pa0, -0.05, 0.0, 0.3, pb1, 'beton', skip='D', ch=0.01)
    M.box(F, pa1, pa1 + 0.2, -0.05, 0.0, 0.3, pb1, 'beton', skip='D', ch=0.01)
    M.box(F, pa0 - 0.24, pa1 + 0.24, -0.07, 0.0, pb1, pb1 + 0.22, 'beton', skip='D', ch=0.01)
    M.hexa(F, [(-0.16, -0.1, pb1 - 0.12), (0.16, -0.1, pb1 - 0.12), (0.16, 0.0, pb1 - 0.12), (-0.16, 0.0, pb1 - 0.12),
               (-0.22, -0.1, pb1 + 0.3), (0.22, -0.1, pb1 + 0.3), (0.22, 0.0, pb1 + 0.3), (-0.22, 0.0, pb1 + 0.3)], 'beton')
    # marches
    M.box(F, -1.02, 1.02, -0.62, 0.0, 0, 0.15, 'beton', skip='D', ch=0.012)
    M.box(F, -0.9, 0.9, -0.32, 0.45, 0.15, 0.3, 'beton', skip='D', ch=0.012)
    # double porte en bois à panneaux, vitrée en haut
    fd = 0.45
    M.mur(F, pa0, pa1, 0.3, pb1, [(-0.62, 0.62, 0.3, 2.62, 0.0)], 'crepi', d=fd)
    for sg in (-1, 1):
        b0_, b1_ = (-0.62, -0.01) if sg < 0 else (0.01, 0.62)
        M.box(F, b0_, b1_, fd + 0.02, fd + 0.07, 0.3, 2.62, 'bois', skip='D')
        M.box(F, b0_ + 0.09, b1_ - 0.09, fd - 0.0, fd + 0.02, 0.45, 1.25, 'bois', skip='D', ch=0.012)
        M.verre(F, b0_ + 0.1, b1_ - 0.1, 1.45, 2.45, fd + 0.01, 'vitre_allumee', 1, (-0.62, 0.62, 1.2, 2.6))
        M.box(F, b0_ + 0.06, b1_ - 0.06, fd + 0.005, fd + 0.02, 1.38, 1.45, 'bois', skip='D')
    M.box(F, -0.04, 0.04, fd - 0.04, fd + 0.02, 1.1, 1.35, 'metal', skip='D')                     # poignées
    M.box(F, pa0, pa1, fd - 0.04, fd + 0.0, 2.62, 2.72, 'bois', skip='D')
    M.verre(F, pa0, pa1, 2.72, pb1, fd - 0.01, 'vitre_allumee', 1, (pa0, pa1, 2.2, pb1 + 0.4))       # imposte du hall
    # petites fenêtres grillagées de chaque côté
    for a0, a1 in fa:
        M.verre(F, a0, a1, 1.0, 2.6, 0.12, 'vitre', 2)
        appui(M, F, a0 - 0.06, a1 + 0.06, 1.0, prof=0.14)
        M.box(F, a0, a1, 0.08, 0.12, 1.78, 1.83, 'cadre', skip='D')
        for k in range(5):
            x = a0 + (k + 0.5) * (a1 - a0) / 5
            M.box(F, x - 0.012, x + 0.012, -0.03, -0.006, 1.0, 2.6, 'metal', skip='D')
        M.box(F, a0 - 0.02, a1 + 0.02, -0.04, -0.006, 1.6, 1.64, 'metal', skip='D')
    return M

# ---------------------------------------------------------------- étages
def etage(nom, genres, sous):
    M = Mod(nom); F = AVANT
    w, b0, h = 1.08, 0.82, 1.78
    cs = (-1.0, 1.0)
    M.mur(F, -2, 2, 0, HE, [(c - w / 2, c + w / 2, b0, b0 + h, 0.16, 'mur', False) for c in cs], 'mur', prof=0.16, haut='beton')
    for c, g, so in zip(cs, genres, sous):
        fenetre(M, F, c, b0, w, h, g, so)
    return M

# ---------------------------------------------------------------- couronnements, toit
def couronnement():
    M = Mod('couronnement'); F = AVANT
    M.mur(F, -2, 2, 0, 0.44, [], 'mur')
    for k in range(16):                                  # denticules
        a = -2 + 0.125 + k * 0.25
        M.box(F, a - 0.055, a + 0.055, -0.13, 0.0, 0.3, 0.42, 'beton', skip='D')
    for a in (-1.0, 1.0):                                # consoles
        M.profil(F, [(0, 0.05), (0, 0.42), (-0.36, 0.42), (-0.36, 0.34), (-0.16, 0.24), (-0.08, 0.1)], a - 0.09, a + 0.09, 'beton')
    M.profil(F, [(0.3, 0.42), (-0.14, 0.42), (-0.16, 0.45), (-0.3, 0.49), (-0.42, 0.55), (-0.48, 0.56), (-0.5, 0.6),
                 (-0.5, 0.68), (-0.46, 0.7), (0.3, 0.7)], -2, 2, 'beton', caps=False)
    M.mur(F, -2, 2, 0.7, 1.46, [], 'mur')                                                    # acrotère
    M.poly(F, [(-2, 0.3, 0.7), (-2, 0.3, 1.46), (2, 0.3, 1.46), (2, 0.3, 0.7)], 'mur', (0, 1, 0))
    M.box(F, -2, 2, -0.05, 0.36, 1.46, 1.56, 'beton', skip='aA')                              # chaperon
    return M

def couronnement_simple():
    M = Mod('couronnement_simple'); F = AVANT
    M.mur(F, -2, 2, 0, 0.95, [], 'mur')
    M.box(F, -2, 2, -0.035, 0.0, 0.0, 0.22, 'beton', skip='aAD')                              # bandeau
    M.poly(F, [(-2, 0.28, 0.0), (-2, 0.28, 0.95), (2, 0.28, 0.95), (2, 0.28, 0.0)], 'mur', (0, 1, 0))
    M.box(F, -2, 2, -0.045, 0.32, 0.95, 1.0, 'metal', skip='aA')                              # couvertine
    M.box(F, -2, 2, -0.045, -0.035, 0.88, 0.95, 'metal', skip='aAD')
    return M

def cheminee():
    M = Mod('cheminee'); F = AVANT
    M.box(F, -0.42, 0.42, -0.3, 0.3, 0.0, 1.5, 'mur', skip='b')
    M.box(F, -0.47, 0.47, -0.35, 0.35, 1.38, 1.5, 'mur', skip='b')
    M.box(F, -0.5, 0.5, -0.38, 0.38, 1.5, 1.6, 'beton', ch=0.015)
    for a in (-0.2, 0.2):
        M.cylindre(F, a, 0.0, 1.6, 1.92, 0.11, 'beton', n=8)
        M.cylindre(F, a, 0.0, 1.6, 1.68, 0.14, 'beton', n=8)
    return M

def edicule():
    M = Mod('edicule'); F = AVANT
    W, D, H = 2.6, 2.4, 2.5
    M.mur(F, -W / 2, W / 2, 0, H, [(-0.45, 0.45, 0.0, 2.05, 0.06)], 'mur')
    M.box(F, -0.45, 0.45, 0.06, 0.1, 0.0, 2.05, 'metal', skip='D')                            # porte
    M.box(F, 0.3, 0.38, 0.02, 0.06, 0.95, 1.05, 'metal', skip='D')
    for k in range(3):
        M.box(F, -0.36, 0.36, 0.045, 0.06, 1.5 + k * 0.12, 1.55 + k * 0.12, 'metal', skip='D')   # grille d'aération
    M.poly(F, [(W / 2, 0, 0), (W / 2, D, 0), (W / 2, D, H), (W / 2, 0, H)], 'mur', (1, 0, 0))
    M.poly(F, [(-W / 2, 0, 0), (-W / 2, 0, H), (-W / 2, D, H), (-W / 2, D, 0)], 'mur', (-1, 0, 0))
    M.poly(F, [(-W / 2, D, 0), (W / 2, D, 0), (W / 2, D, H), (-W / 2, D, H)], 'mur', (0, 1, 0))
    M.box(F, -W / 2 - 0.12, W / 2 + 0.12, -0.15, D + 0.12, H, H + 0.16, 'beton', ch=0.015)
    M.cylindre(F, 0.7, 1.4, H + 0.16, H + 0.9, 0.1, 'metal', n=8)
    M.box(F, 0.55, 0.85, 1.25, 1.55, H + 0.9, H + 0.98, 'metal')
    return M

def pignon(nom, h):
    M = Mod(nom); F = AVANT
    M.mur(F, -2, 2, 0, h, [], 'mur')
    # ancres de tirants (plaques en croix)
    for a in (-1.0, 1.0):
        bb = h - 0.5
        M.box(F, a - 0.16, a + 0.16, -0.025, 0.0, bb - 0.025, bb + 0.025, 'metal', skip='D')
        M.box(F, a - 0.025, a + 0.025, -0.025, 0.0, bb - 0.16, bb + 0.16, 'metal', skip='D')
        M.box(F, a - 0.04, a + 0.04, -0.05, -0.025, bb - 0.04, bb + 0.04, 'metal', skip='D')
    return M

# ---------------------------------------------------------------- coins
def coin_etage(cote):
    M = Mod('coin_etage_' + ('d' if cote > 0 else 'g')); F = AVANT
    for k in range(10):
        b0, b1 = k * 0.32 + 0.012, (k + 1) * 0.32 - 0.012
        lf = 0.46 if k % 2 == 0 else 0.28     # longueur sur la façade
        ls = 0.28 if k % 2 == 0 else 0.46     # longueur sur le pignon
        if cote > 0:
            M.box(F, 2 - lf, 2.035, -0.035, ls, b0, b1, 'beton', skip='D', ch=0.012)
        else:
            M.box(F, -2.035, -2 + lf, -0.035, ls, b0, b1, 'beton', skip='D', ch=0.012)
    return M

def coin_rdc(cote):
    M = Mod('coin_rdc_' + ('d' if cote > 0 else 'g')); F = AVANT
    s = cote
    a0, a1 = (1.66, 2.08) if s > 0 else (-2.08, -1.66)
    M.box(F, a0, a1, -0.12, 0.42, 0.42, 3.24, 'crepi', skip='D')
    b0_, b1_ = (a0 - 0.04, a1 + 0.03) if s > 0 else (a0 - 0.03, a1 + 0.04)
    M.box(F, b0_, b1_, -0.16, 0.46, 0.0, 0.42, 'beton', skip='D', ch=0.012)
    M.box(F, b0_, b1_, -0.17, 0.47, 3.24, 3.4, 'beton', skip='D', ch=0.012)
    return M

# ---------------------------------------------------------------- maisons de village
def toit_pan(M, F, a0, a1, d_bas, b_bas, d_haut, b_haut, ep=0.14, rive=('bois', 'cadre')):
    """Pan de toit : dalle inclinée de a0 à a1, du bas (d_bas, b_bas) au faîte (d_haut, b_haut)."""
    L = math.hypot(d_haut - d_bas, b_haut - b_bas)
    nd, nb = -(b_haut - b_bas) / L, (d_haut - d_bas) / L       # normale du dessus (vers le haut et dehors)
    if nb < 0: nd, nb = -nd, -nb
    P8 = [(a0, d_bas - nd * ep, b_bas - nb * ep), (a1, d_bas - nd * ep, b_bas - nb * ep), (a1, d_haut - nd * ep, b_haut - nb * ep), (a0, d_haut - nd * ep, b_haut - nb * ep),
          (a0, d_bas, b_bas), (a1, d_bas, b_bas), (a1, d_haut, b_haut), (a0, d_haut, b_haut)]
    # dessus en bardeaux, dessous en planches peintes, bords en planches de rive
    M.poly(F, [P8[4], P8[5], P8[6], P8[7]], 'toiture', (0, nd, nb))
    M.poly(F, [P8[0], P8[1], P8[2], P8[3]], 'cadre', (0, -nd, -nb))
    M.poly(F, [P8[0], P8[1], P8[5], P8[4]], 'cadre', (0, (d_bas - d_haut), (b_bas - b_haut)))
    M.poly(F, [P8[0], P8[3], P8[7], P8[4]], 'cadre', (-1, 0, 0))
    M.poly(F, [P8[1], P8[2], P8[6], P8[5]], 'cadre', (1, 0, 0))

def maison_a():
    """Maison d'un étage et demi, faîte parallèle à la rue, galerie couverte sur toute la façade."""
    M = Mod('maison_a')
    W, D, FD, H = 8.6, 8.6, 0.6, 3.8            # largeur (rue), profondeur, fondation, hauteur des murs
    pente = math.radians(36); R = (D / 2) * math.tan(pente)
    murs = {
        'avant':  Cadre((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)),
        'arriere': Cadre((0, D, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1)),
        'droite': Cadre((W / 2, 0, 0), (0, 1, 0), (-1, 0, 0), (0, 0, 1)),
        'gauche': Cadre((-W / 2, D, 0), (0, -1, 0), (1, 0, 0), (0, 0, 1)),
    }
    # fondation en béton (légère saillie)
    for k, F in murs.items():
        lg = W if k in ('avant', 'arriere') else D
        a0, a1 = (-lg / 2, lg / 2) if k in ('avant', 'arriere') else (0, lg)
        M.box(F, a0 - 0.05, a1 + 0.05, -0.05, 0.0, 0, FD, 'beton', skip='Db')
    # avant : porte au centre, deux fenêtres avec volets
    F = murs['avant']
    fen = [(-2.5, 1.1), (2.5, 1.1)]
    trous = [(-0.5, 0.5, FD, FD + 2.15, 0.12, 'cadre')] + [(c - w / 2, c + w / 2, FD + 0.9, FD + 2.4, 0.12, 'bardage', False) for c, w in fen]
    M.mur(F, -W / 2, W / 2, FD, H, trous, 'bardage', mat_rev='cadre')
    for (c, w), g, so in zip(fen, ('allumee', 'vitre'), (0, 1)):
        fenetre(M, F, c, FD + 0.9, w, 1.5, g, so, prof=0.12, linteau='cadre', volets=True)
    M.box(F, -0.5, 0.5, 0.06, 0.1, FD, FD + 2.15, 'bois', skip='D')                    # porte
    for k in range(2):
        M.box(F, -0.38, 0.38, 0.045, 0.06, FD + 0.15 + k * 0.95, FD + 0.95 + k * 0.95, 'bois', skip='D', ch=0.01)
    M.box(F, -0.62, 0.62, -0.06, 0.0, FD + 2.15, FD + 2.32, 'cadre', skip='D')
    M.box(F, 0.32, 0.38, 0.0, 0.06, FD + 1.0, FD + 1.1, 'metal', skip='D')
    # galerie : plancher, marches, poteaux, garde-corps, petit toit
    gp = -2.1
    M.box(F, -3.9, 3.9, gp, 0.0, FD - 0.12, FD, 'bois', skip='D')
    M.box(F, -3.9, 3.9, gp + 0.1, -0.02, 0.0, FD - 0.12, 'beton', skip='DB')
    for k in range(3):
        M.box(F, -0.7, 0.7, gp - 0.3 * (k + 1), gp - 0.3 * k, 0, FD * (1 - (k + 1) / 4), 'bois', skip='D')
    for a in (-3.8, -0.8, 0.8, 3.8):
        M.box(F, a - 0.08, a + 0.08, gp + 0.04, gp + 0.2, FD, H - 1.08, 'cadre')
    for a0, a1 in ((-3.72, -0.88), (0.88, 3.72)):
        M.box(F, a0, a1, gp + 0.09, gp + 0.15, FD + 0.9, FD + 0.96, 'cadre')
        M.box(F, a0, a1, gp + 0.1, gp + 0.14, FD + 0.12, FD + 0.17, 'cadre')
        n = int((a1 - a0) / 0.22)
        for k in range(n):
            x = a0 + (k + 0.5) * (a1 - a0) / n
            M.box(F, x - 0.022, x + 0.022, gp + 0.1, gp + 0.14, FD + 0.17, FD + 0.9, 'cadre', skip='bB')
    toit_pan(M, F, -4.15, 4.15, gp - 0.3, H - 0.85, 0.0, H - 0.3, ep=0.12)
    M.box(F, -4.0, 4.0, gp - 0.05, gp + 0.25, H - 1.08, H - 0.9, 'cadre')                   # poutre de la galerie
    # côtés : deux fenêtres, pignon triangulaire en bardage avec une lucarne d'aération
    for k in ('droite', 'gauche'):
        F = murs[k]
        fen = [(2.2, 1.0), (6.4, 1.0)]
        M.mur(F, 0, D, FD, H, [(c - w / 2, c + w / 2, FD + 0.9, FD + 2.3, 0.12, 'bardage', False) for c, w in fen], 'bardage')
        for (c, w), g in zip(fen, ('vitre', 'allumee' if k == 'droite' else 'vitre')):
            fenetre(M, F, c, FD + 0.9, w, 1.4, g, 2, prof=0.12, linteau='cadre')
        M.poly(F, [(0, 0, H), (D, 0, H), (D / 2, 0, H + R)], 'bardage', (0, -1, 0))
        M.box(F, D / 2 - 0.4, D / 2 + 0.4, -0.06, 0.0, H + 0.6, H + 1.3, 'cadre', skip='D')
        for j in range(5):
            M.box(F, D / 2 - 0.32, D / 2 + 0.32, -0.09, -0.06, H + 0.68 + j * 0.12, H + 0.72 + j * 0.12, 'cadre', skip='D', rot=0.0)
    # arrière
    F = murs['arriere']
    fen = [(-2.2, 1.0), (2.0, 1.4)]
    M.mur(F, -W / 2, W / 2, FD, H, [(c - w / 2, c + w / 2, FD + 0.9, FD + 2.3, 0.12, 'bardage', False) for c, w in fen], 'bardage')
    for (c, w) in fen:
        fenetre(M, F, c, FD + 0.9, w, 1.4, 'vitre', 1, prof=0.12, linteau='cadre')
    # planches de coin
    for (x, y, sx, sy) in ((-W / 2, 0, -1, -1), (W / 2, 0, 1, -1), (W / 2, D, 1, 1), (-W / 2, D, -1, 1)):
        x0, x1 = sorted((x, x + sx * 0.05)); y0, y1 = sorted((y, y + sy * 0.05))
        M.box(AVANT, x0 - (0.12 if sx < 0 else 0), x1 + (0.12 if sx > 0 else 0), y0 - (0.12 if sy < 0 else 0), y1 + (0.12 if sy > 0 else 0), FD, H, 'cadre', skip='bB')
    # toit à deux pans (faîte le long de la rue), débords de 0,4 m
    ov = 0.45
    ob = ov * math.tan(pente)
    toit_pan(M, AVANT, -W / 2 - 0.35, W / 2 + 0.35, -ov, H - ob, D / 2 + 0.001, H + R)
    Fa = murs['arriere']
    toit_pan(M, Fa, -W / 2 - 0.35, W / 2 + 0.35, -ov, H - ob, D / 2 + 0.001, H + R)
    # cheminée de brique qui traverse le toit
    M.box(AVANT, 2.3, 3.0, D / 2 + 0.3, D / 2 + 0.95, H, H + R + 1.0, 'mur', skip='b')
    M.box(AVANT, 2.24, 3.06, D / 2 + 0.24, D / 2 + 1.01, H + R + 1.0, H + R + 1.12, 'beton', ch=0.015)
    return M

def maison_b():
    """Maison de deux étages, pignon sur rue, perron couvert d'un auvent."""
    M = Mod('maison_b')
    W, D, FD, H = 7.6, 9.6, 0.7, 6.1
    pente = math.radians(40); R = (W / 2) * math.tan(pente)
    murs = {
        'avant':  Cadre((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)),
        'arriere': Cadre((0, D, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1)),
        'droite': Cadre((W / 2, 0, 0), (0, 1, 0), (-1, 0, 0), (0, 0, 1)),
        'gauche': Cadre((-W / 2, D, 0), (0, -1, 0), (1, 0, 0), (0, 0, 1)),
    }
    for k, F in murs.items():
        lg = W if k in ('avant', 'arriere') else D
        a0, a1 = (-lg / 2, lg / 2) if k in ('avant', 'arriere') else (0, lg)
        M.box(F, a0 - 0.05, a1 + 0.05, -0.05, 0.0, 0, FD, 'beton', skip='Db')
        # cordon entre les deux étages
        M.box(F, a0 - 0.04, a1 + 0.04, -0.04, 0.0, FD + 2.85, FD + 3.0, 'cadre', skip='D')
    e1, e2 = FD + 0.85, FD + 3.75                     # appuis du rez et de l'étage
    # avant
    F = murs['avant']
    trous = [(-2.55, -1.55, FD + 0.45, FD + 2.65, 0.12, 'cadre'), (0.3, 2.3, e1, e1 + 1.55, 0.12, 'bardage', False),
             (-2.15, -1.05, e2, e2 + 1.45, 0.12, 'bardage', False), (1.05, 2.15, e2, e2 + 1.45, 0.12, 'bardage', False)]
    M.mur(F, -W / 2, W / 2, FD, H, trous, 'bardage', mat_rev='cadre')
    fenetre(M, F, 1.3, e1, 2.0, 1.55, 'allumee', 3 if False else 0, prof=0.12, linteau='cadre')
    fenetre(M, F, -1.6, e2, 1.1, 1.45, 'brisee', 2, prof=0.12, linteau='cadre', volets=True)
    fenetre(M, F, 1.6, e2, 1.1, 1.45, 'planches', 1, prof=0.12, linteau='cadre', volets=True)
    M.box(F, -2.55, -1.55, 0.06, 0.1, FD + 0.45, FD + 2.65, 'bois', skip='D')            # porte
    M.box(F, -2.4, -1.7, 0.045, 0.06, FD + 1.6, FD + 2.45, 'bois', skip='D', ch=0.01)
    M.box(F, -2.4, -1.7, 0.045, 0.06, FD + 0.6, FD + 1.45, 'bois', skip='D', ch=0.01)
    M.box(F, -2.7, -1.4, -0.06, 0.0, FD + 2.65, FD + 2.8, 'cadre', skip='D')
    # perron : palier et marches en béton, rampes, auvent à deux pentes sur consoles
    M.box(F, -3.0, -1.1, -1.3, 0.0, 0, FD + 0.45, 'beton', skip='D', ch=0.015)
    for k in range(2):
        M.box(F, -2.9, -1.2, -1.3 - 0.32 * (k + 1), -1.3 - 0.32 * k, 0, FD + 0.45 - 0.38 * (k + 1), 'beton', skip='D', ch=0.012)
    for a in (-3.0, -1.1):
        M.box(F, a - 0.03, a + 0.03, -1.95, -0.1, FD + 1.3, FD + 1.36, 'metal')
        for k in range(4):
            M.box(F, a - 0.02, a + 0.02, -1.85 + k * 0.5, -1.81 + k * 0.5, 0.4, FD + 1.3, 'metal', skip='bB')
    cb = FD + 2.95
    for a in (-2.9, -1.2):
        M.profil(murs['avant'], [(0, cb - 0.5), (0, cb), (-0.75, cb), (-0.75, cb - 0.08), (-0.2, cb - 0.4)], a - 0.05, a + 0.05, 'cadre')
    # auvent : deux pans en hexaèdres
    for sg in (-1, 1):
        ax, ab = -2.05 + sg * 1.1, cb + 0.05
        M.hexa(F, [(ax, -0.95, ab - 0.1), (-2.05, -0.95, ab + 0.55 - 0.1), (-2.05, 0.0, ab + 0.55 - 0.1), (ax, 0.0, ab - 0.1),
                   (ax, -0.95, ab), (-2.05, -0.95, ab + 0.55), (-2.05, 0.0, ab + 0.55), (ax, 0.0, ab)], 'toiture')
    M.poly(F, [(-3.15, -0.95, cb - 0.05), (-0.95, -0.95, cb - 0.05), (-2.05, -0.95, cb + 0.5)], 'cadre', (0, -1, 0))
    # pignon avant en bardage, fenêtre de grenier
    M.poly(F, [(-W / 2, 0, H), (W / 2, 0, H), (0, 0, H + R)], 'bardage', (0, -1, 0))
    M.box(F, -0.5, 0.5, -0.05, 0.0, H + 0.55, H + 1.75, 'cadre', skip='D')
    M.verre(F, -0.4, 0.4, H + 0.65, H + 1.65, -0.06, 'vitre_allumee', 1)
    M.box(F, -0.03, 0.03, -0.08, -0.05, H + 0.65, H + 1.65, 'cadre', skip='D')
    M.box(F, -0.4, 0.4, -0.08, -0.05, H + 1.12, H + 1.18, 'cadre', skip='D')
    # arrière (pignon aussi)
    F = murs['arriere']
    fen = [(-1.6, e1), (1.6, e1), (-1.6, e2), (1.6, e2)]
    M.mur(F, -W / 2, W / 2, FD, H, [(c - 0.5, c + 0.5, b, b + 1.4, 0.12, 'bardage', False) for c, b in fen], 'bardage')
    for (c, b), g in zip(fen, ('vitre', 'allumee', 'vitre', 'vitre')):
        fenetre(M, F, c, b, 1.0, 1.4, g, 1, prof=0.12, linteau='cadre')
    M.poly(F, [(-W / 2, 0, H), (W / 2, 0, H), (0, 0, H + R)], 'bardage', (0, -1, 0))
    # côtés
    for k in ('droite', 'gauche'):
        F = murs[k]
        fen = [(2.2, e1), (7.2, e1), (2.2, e2), (7.2, e2)]
        M.mur(F, 0, D, FD, H, [(c - 0.5, c + 0.5, b, b + 1.4, 0.12, 'bardage', False) for c, b in fen], 'bardage')
        for (c, b), g in zip(fen, ('vitre', 'vitre', 'allumee' if k == 'gauche' else 'vitre', 'vitre')):
            fenetre(M, F, c, b, 1.0, 1.4, g, 2 if b == e1 else 0, prof=0.12, linteau='cadre')
    # planches de coin
    for (x, y, sx, sy) in ((-W / 2, 0, -1, -1), (W / 2, 0, 1, -1), (W / 2, D, 1, 1), (-W / 2, D, -1, 1)):
        x0, x1 = sorted((x, x + sx * 0.05)); y0, y1 = sorted((y, y + sy * 0.05))
        M.box(AVANT, x0 - (0.12 if sx < 0 else 0), x1 + (0.12 if sx > 0 else 0), y0 - (0.12 if sy < 0 else 0), y1 + (0.12 if sy > 0 else 0), FD, H, 'cadre', skip='bB')
    # toit : faîte perpendiculaire à la rue
    ov = 0.45; ob = ov * math.tan(pente)
    for k in ('droite', 'gauche'):
        F = murs[k]
        toit_pan(M, F, -0.4, D + 0.4, -ov, H - ob, W / 2 + 0.001, H + R)
    # cheminée extérieure en brique contre le mur de droite
    Fd = murs['droite']
    M.box(Fd, 4.2, 5.2, -0.65, 0.0, 0, H + R * 0.55 + 1.2, 'mur', skip='D')
    M.box(Fd, 4.1, 5.3, -0.75, 0.0, H - 0.2, H + 0.0, 'mur', skip='D')
    M.box(Fd, 4.12, 5.28, -0.73, 0.06, H + R * 0.55 + 1.2, H + R * 0.55 + 1.32, 'beton', ch=0.015)
    return M

# =====================================================================================================================
# 3. Textures (numpy, périodiques)
# =====================================================================================================================
def bruit(h, w, sy, sx, rng=GEN):
    """Bruit gaussien périodique, écart type 1 ; sy, sx : flou en pixels (anisotrope)."""
    n = rng.standard_normal((h, w))
    F = np.fft.fft2(n)
    ky = np.fft.fftfreq(h)[:, None]; kx = np.fft.fftfreq(w)[None, :]
    G = np.exp(-2 * (np.pi ** 2) * ((ky * sy) ** 2 + (kx * sx) ** 2))
    r = np.real(np.fft.ifft2(F * G))
    return (r - r.mean()) / (r.std() + 1e-9)

def flou(a, s):
    h, w = a.shape
    ky = np.fft.fftfreq(h)[:, None]; kx = np.fft.fftfreq(w)[None, :]
    G = np.exp(-2 * (np.pi ** 2) * ((ky * s) ** 2 + (kx * s) ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * G))

def rgb(*c):
    return np.stack(np.broadcast_arrays(*[np.asarray(x, float) for x in c]), -1)

def lisse(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

def grille(h, w, Pu, Pv):
    u = (np.arange(w) + 0.5) / w * Pu; v = (np.arange(h) + 0.5) / h * Pv
    return np.meshgrid(u, v)          # U, V de forme (h, w), ligne 0 = bas

def tex_brique(h, w, Pu, Pv):
    U, V = grille(h, w, Pu, Pv)
    hc, lb = 0.08, 0.25
    rang = np.floor(V / hc).astype(int)
    off = (rang % 2) * lb / 2
    uu = U + off
    bi = np.floor(uu / lb).astype(int) % int(round(Pu / lb))
    bx = np.mod(uu, lb); by = V - rang * hc
    d = np.minimum(np.minimum(bx, lb - bx) - 0.005, np.minimum(by, hc - by) - 0.006)
    nr = int(round(Pv / hc))
    T = GEN.uniform(0.88, 1.08, (nr, int(round(Pu / lb))))
    T[GEN.random(T.shape) < 0.07] *= 0.78                       # briques brûlées
    Tr = GEN.uniform(-0.015, 0.015, T.shape)                    # petit écart de teinte
    ton = T[rang % nr, bi]; tr = Tr[rang % nr, bi]
    nf = bruit(h, w, 1.2, 1.2); nm = bruit(h, w, 5, 5); ng = bruit(h, w, 60, 60)
    eclat = (bruit(h, w, 5, 5) > 1.5) & (d < 0.016)
    H = -0.007 + 0.007 * lisse(-0.0005, 0.004, d) + 0.0006 * nf + 0.0004 * nm
    H = np.where(eclat, H - 0.003 * lisse(0.9, 1.0, np.abs(nm) / 2 + 0.6), H)
    brique = lisse(-0.0005, 0.0015, d)
    base = rgb(0.78 + tr, 0.74, 0.70 - tr) * (ton * (1 + 0.05 * nm + 0.03 * nf))[..., None]
    mortier = rgb(0.86, 0.85, 0.82) * (1 + 0.05 * nf)[..., None] * np.ones((h, w, 1))
    col = mortier + (base - mortier) * brique[..., None]
    coulure = np.clip(bruit(h, w, 140, 3.5), 0, None) * lisse(0.0, 1.0, ng + 0.6)
    col *= (1 - 0.07 * coulure)[..., None]
    col *= (1 - 0.05 * np.clip(ng, -1, 2))[..., None]
    rg = np.where(brique > 0.5, 0.84 + 0.05 * nm, 0.95)
    return col, rg, np.zeros((h, w)), H

def tex_crepi(h, w, Pu, Pv):
    U, V = grille(h, w, Pu, Pv)
    nf = bruit(h, w, 1.0, 1.0); n2 = bruit(h, w, 3, 3); ng = bruit(h, w, 50, 70)
    H = 0.0012 * nf + 0.0007 * n2
    g = np.mod(V - 0.36, 0.42)
    sillon = 1 - lisse(0.004, 0.012, np.minimum(g, 0.42 - g))
    sillon *= (V > 0.4)                                          # bossages au-dessus du soubassement
    H -= 0.006 * sillon
    col = rgb(0.80, 0.78, 0.74) * (1 + 0.05 * ng + 0.025 * nf)[..., None] * np.ones((h, w, 1))
    sale = 1 - 0.32 * (1 - lisse(0.0, 0.65, V)) * (0.7 + 0.3 * lisse(-1, 1, n2))   # éclaboussures en bas
    col *= sale[..., None]
    coulure = np.clip(bruit(h, w, 160, 4), 0, None) * lisse(0.3, 1.2, ng)
    col *= (1 - 0.07 * coulure)[..., None]
    col *= (1 - 0.25 * sillon)[..., None]
    rg = 0.9 + 0.04 * nf
    return col, rg, np.zeros((h, w)), H

def tex_beton(h, w, Pu, Pv):
    nf = bruit(h, w, 0.9, 0.9); n2 = bruit(h, w, 4, 4); ng = bruit(h, w, 40, 40)
    pores = lisse(2.3, 2.9, bruit(h, w, 0.7, 0.7))
    H = 0.0006 * nf + 0.0005 * n2 - 0.0018 * pores
    col = rgb(0.68, 0.67, 0.65) * (1 + 0.07 * ng + 0.03 * nf)[..., None] * np.ones((h, w, 1))
    col *= (1 - 0.45 * pores)[..., None]
    coulure = np.clip(bruit(h, w, 70, 2.5), 0, None) * lisse(0.2, 1.4, ng)
    col *= (1 - 0.06 * coulure)[..., None]
    rg = 0.86 + 0.05 * n2
    return col, rg, np.zeros((h, w)), H

def tex_toiture(h, w, Pu, Pv):
    U, V = grille(h, w, Pu, Pv)
    hc, lb = 0.125, Pu / 12
    rang = np.floor(V / hc).astype(int)
    off = (rang % 2) * lb / 2
    uu = U + off
    bi = np.floor(uu / lb).astype(int) % 12
    fv = V / hc - rang
    bx = np.mod(uu, lb)
    nr = int(round(Pv / hc))
    T = GEN.uniform(0.8, 1.15, (nr, 12))
    ton = T[rang % nr, bi]
    nf = bruit(h, w, 0.8, 0.8); nm = bruit(h, w, 4, 4); ng = bruit(h, w, 30, 50)
    H = 0.006 * (1 - fv) + 0.0005 * nf
    fente = (np.minimum(bx, lb - bx) < 0.007) & (fv < 0.55)
    H = np.where(fente, 0.0, H)
    col = rgb(0.42, 0.42, 0.43) * (ton * (1 + 0.08 * nf + 0.05 * nm))[..., None]
    col *= (1 - 0.35 * fente)[..., None]
    col *= (0.75 + 0.25 * lisse(0.0, 0.35, fv))[..., None]          # ombre sous le rang
    mousse = lisse(0.8, 1.8, ng) * lisse(0.0, 0.2, 1 - fv)
    col = col * (1 - mousse * 0.4)[..., None] + np.array([0.22, 0.26, 0.15]) * (mousse * 0.4)[..., None]
    rg = 0.93 + 0.03 * nf
    return col, rg, np.zeros((h, w)), H

def tex_bois(h, w, Pu, Pv):
    U, V = grille(h, w, Pu, Pv)
    hp = 0.2
    rang = np.floor(V / hp).astype(int); fv = V / hp - rang
    nr = int(round(Pv / hp))
    # joints de bout : un ou deux par planche, placés au hasard (périodiques)
    joints = GEN.uniform(0, Pu, (nr, 2)); joints[GEN.random(nr) < 0.5, 1] = -10
    dj = np.full((h, w), 9.0)
    for k in range(2):
        J = joints[rang % nr, k]
        dd = np.abs(np.mod(U - J + Pu / 2, Pu) - Pu / 2)
        dj = np.minimum(dj, dd)
    T = GEN.uniform(0.86, 1.1, nr * 3)
    seg = (np.floor(np.mod(U - joints[rang % nr, 0], Pu) / Pu * 2)).astype(int)
    ton = T[(rang % nr) * 3 + seg]
    fil = bruit(h, w, 0.9, 45); fil2 = bruit(h, w, 2.5, 120); nf = bruit(h, w, 0.8, 0.8)
    H = 0.011 * (1 - fv) ** 0.8 + 0.0005 * fil
    H -= 0.003 * (1 - lisse(0.0015, 0.004, dj))
    clou = (np.hypot(dj - 0.03, (fv - 0.25) * hp) < 0.005)
    col = rgb(0.80, 0.77, 0.72) * (ton * (1 + 0.07 * fil + 0.05 * fil2 + 0.02 * nf))[..., None]
    pele = lisse(1.4, 1.9, bruit(h, w, 6, 18))                        # peinture qui pèle : bois gris dessous
    col = col * (1 - pele * 0.4)[..., None] + np.array([0.42, 0.40, 0.37]) * (pele * 0.4)[..., None]
    col *= (0.72 + 0.28 * lisse(0.0, 0.12, fv))[..., None]            # ombre sous la planche du dessus
    col *= (1 - 0.4 * (1 - lisse(0.0015, 0.004, dj)))[..., None]
    col = np.where(clou[..., None], np.array([0.25, 0.22, 0.2]), col)
    rg = 0.78 + 0.06 * fil + 0.1 * pele
    return col, rg, np.zeros((h, w)), H

def tex_metal(h, w, Pu, Pv):
    U, V = grille(h, w, Pu, Pv)
    nf = bruit(h, w, 0.8, 0.8); nm = bruit(h, w, 5, 5); ng = bruit(h, w, 25, 25)
    rouille = lisse(1.3, 2.1, ng + 0.4 * nm)
    traine = np.clip(bruit(h, w, 60, 2.0), 0, None) * lisse(0.0, 1.0, flou(rouille, 12) * 3)
    col = rgb(0.66, 0.67, 0.68) * (1 + 0.04 * nm + 0.02 * nf)[..., None] * np.ones((h, w, 1))
    rc = rgb(0.62, 0.40, 0.25) * (1 + 0.15 * nf)[..., None]
    col = col * (1 - rouille)[..., None] + rc * rouille[..., None]
    col = col * (1 - 0.25 * traine)[..., None] + np.array([0.6, 0.42, 0.3]) * (0.25 * traine)[..., None]
    # rayures : traits fins où la peinture est partie
    ray = np.zeros((h, w))
    for _ in range(30):
        x, y = GEN.uniform(0, w), GEN.uniform(0, h); a = GEN.uniform(0, math.pi); L = GEN.uniform(10, 60)
        for t in np.linspace(0, L, int(L * 2)):
            ray[int(y + t * math.sin(a)) % h, int(x + t * math.cos(a)) % w] = 1
    ray = np.clip(flou(ray, 0.6) * 1.6, 0, 1) * (1 - rouille) * 0.7
    col = col * (1 - ray)[..., None] + np.array([0.8, 0.8, 0.8]) * ray[..., None]
    met = np.clip(ray, 0, 1)
    rg = 0.5 + 0.06 * nm + 0.4 * rouille - 0.2 * ray
    H = 0.0004 * nf + 0.0012 * rouille * (0.5 + 0.5 * nm) - 0.0003 * ray
    return col, np.clip(rg, 0.2, 1), met, H

def tex_interieurs(n):
    """4 intérieurs de fenêtre (n x n chacun) : rideaux, store, pièce bleutée, boutique. Valeurs sRGB, lumineuses."""
    out = []
    y, x = np.mgrid[0:n, 0:n] / n          # y = 0 en bas
    chaud = np.array([1.0, 0.78, 0.46])
    # 0 : rideaux tirés sur les côtés, mur éclairé au centre
    fond = chaud * (0.35 + 0.6 * np.exp(-((x - 0.5) ** 2 / 0.08 + (y - 0.75) ** 2 / 0.25)))[..., None]
    pli = 0.6 + 0.4 * np.sin(x * 60) ** 2
    rideau = (x < 0.3) | (x > 0.7)
    r = np.array([0.95, 0.55, 0.35]) * (0.55 * pli)[..., None]
    out.append(np.where(rideau[..., None], r, fond))
    # 1 : store vénitien
    lame = 0.55 + 0.45 * (np.mod(y * 18, 1) > 0.25)
    out.append(chaud * (lame * (0.5 + 0.5 * np.exp(-((x - 0.5) ** 2) / 0.2)))[..., None])
    # 2 : pièce bleutée (écran), meuble sombre en bas
    bleu = np.array([0.45, 0.6, 1.0]) * (0.25 + 0.6 * np.exp(-((x - 0.65) ** 2 + (y - 0.55) ** 2) / 0.05))[..., None]
    meuble = (y < 0.32) & (x > 0.1) & (x < 0.8)
    out.append(np.where(meuble[..., None], bleu * 0.15, bleu))
    # 3 : boutique : néons au plafond, étagères chargées
    c = np.array([0.9, 0.92, 0.85]) * (0.45 + 0.35 * y)[..., None] * np.ones((n, n, 1))
    for k in range(4):
        yy = 0.15 + k * 0.18
        et = (np.abs(y - yy) < 0.012)
        c = np.where(et[..., None], np.array([0.15, 0.15, 0.15]), c)
        boites = (y > yy + 0.012) & (y < yy + 0.12) & (np.mod(x * 14 + k * 0.37, 1) < 0.78)
        teinte = rgb(0.5 + 0.5 * np.sin(x * 40 + k), 0.5 + 0.5 * np.sin(x * 23 + 2 + k), 0.5 + 0.5 * np.sin(x * 31 + 4)) * 0.8
        c = np.where(boites[..., None], teinte, c)
    c = np.where((y > 0.93)[..., None], np.array([1.0, 1.0, 0.95]), c)
    out.append(c)
    return out

def atlas():
    col = np.zeros((ATLAS, ATLAS, 3), np.float32); col[:] = 0.5
    orm = np.zeros((ATLAS, ATLAS, 3), np.float32); orm[..., 0] = 1; orm[..., 1] = 0.8
    nrm = np.zeros((ATLAS, ATLAS, 3), np.float32); nrm[..., 0] = 0.5; nrm[..., 1] = 0.5; nrm[..., 2] = 1.0
    gens = {'brique': tex_brique, 'crepi': tex_crepi, 'beton': tex_beton, 'toiture': tex_toiture, 'bois': tex_bois, 'metal': tex_metal}
    for nom, fn in gens.items():
        x0, y0, w, h, Pu, Pv = CASES[nom]
        iw, ih = w - 2 * PAD, h - 2 * PAD
        c, rg, me, H = fn(ih, iw, Pu, Pv)
        du, dv = Pu / iw, Pv / ih
        gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * du)
        gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * dv)
        n = np.stack([-gx, -gy, np.ones_like(H)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
        cav = np.clip(1 + (H - flou(H, 5)) * 45, 0.55, 1.08)
        c = np.clip(c * cav[..., None], 0, 1)
        P = ((PAD, PAD), (PAD, PAD), (0, 0))
        col[y0:y0 + h, x0:x0 + w] = np.pad(c, P, mode='wrap')
        orm[y0:y0 + h, x0:x0 + w, 1] = np.pad(np.clip(rg, 0.05, 1), P[:2], mode='wrap')
        orm[y0:y0 + h, x0:x0 + w, 2] = np.pad(me, P[:2], mode='wrap')
        nrm[y0:y0 + h, x0:x0 + w] = np.pad(n * 0.5 + 0.5, P, mode='wrap')
        note('texture', nom)
    x0, y0, w, h = CASES['interieur'][:4]
    for k, im in enumerate(tex_interieurs(w // 2)):
        sx, sy = x0 + (k % 2) * w // 2, y0 + (k // 2) * h // 2
        col[sy:sy + h // 2, sx:sx + w // 2] = np.clip(im, 0, 1)
        orm[sy:sy + h // 2, sx:sx + w // 2, 1] = 0.05
    return col, orm, nrm

# =====================================================================================================================
# 4. Scène, matériaux, export
# =====================================================================================================================
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    col, orm, nrm = atlas()
    def image(nom, a, couleur):
        im = bpy.data.images.new(nom, ATLAS, ATLAS, alpha=False)
        im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
        px = np.ones((ATLAS, ATLAS, 4), np.float32); px[..., :3] = a
        im.pixels.foreach_set(px.ravel()); im.pack()
        if APERCUS:
            os.makedirs(APERCUS, exist_ok=True); im.filepath_raw = os.path.join(APERCUS, 'atlas-%s.png' % nom); im.file_format = 'PNG'; im.save()
        return im
    IMC, IMO, IMN = image('immeubles_couleur', col, True), image('immeubles_orm', orm, False), image('immeubles_normales', nrm, False)
    note('atlas prêt')
    mats = {}
    for nom in MATS:
        m = bpy.data.materials.new(nom); m.use_nodes = True
        nt = m.node_tree; pb = nt.nodes['Principled BSDF']
        tc = nt.nodes.new('ShaderNodeTexImage'); tc.image = IMC
        nt.links.new(tc.outputs['Color'], pb.inputs['Base Color'])
        if nom in ('vitre', 'vitre_allumee'):
            pb.inputs['Roughness'].default_value = 0.06
            pb.inputs['Metallic'].default_value = 0.0
            if nom == 'vitre_allumee':
                nt.links.new(tc.outputs['Color'], pb.inputs['Emission Color']); pb.inputs['Emission Strength'].default_value = 1.0
        else:
            to = nt.nodes.new('ShaderNodeTexImage'); to.image = IMO
            sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(to.outputs['Color'], sp.inputs[0])
            nt.links.new(sp.outputs[1], pb.inputs['Roughness']); nt.links.new(sp.outputs[2], pb.inputs['Metallic'])
            tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = IMN
            nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs[0], pb.inputs['Normal'])
        mats[nom] = m
    modules = [rdc_a(), rdc_b(), rdc_c(),
               etage('etage_a', ('allumee', 'vitre'), (0, 1)),
               etage('etage_b', ('brisee', 'vitre'), (2, 2)),
               etage('etage_c', ('planches', 'allumee'), (1, 1)),
               couronnement(), couronnement_simple(), cheminee(), edicule(),
               pignon('pignon', HE), pignon('pignon_rdc', HR),
               coin_etage(1), coin_etage(-1), coin_rdc(1), coin_rdc(-1),
               maison_a(), maison_b()]
    bilan = {}
    objets = []
    for M in modules:
        tours = uv_atlas(M)
        me = bpy.data.meshes.new(M.nom)
        M.bm.to_mesh(me); M.bm.free()
        for m in MATS: me.materials.append(mats[m])
        for p in me.polygons: p.use_smooth = False
        ob = bpy.data.objects.new(M.nom, me); scene.collection.objects.link(ob)
        tri = sum(len(p.vertices) - 2 for p in me.polygons)
        used = sorted({MATS[p.material_index] for p in me.polygons})
        bilan[M.nom] = dict(triangles=tri, materiaux=used)
        objets.append(ob)
        note('%-20s %5d triangles, %d matériaux (%s)' % (M.nom, tri, len(used), ', '.join(used)))
    # retirer les emplacements de matériaux inutilisés (une primitive par matériau utilisé)
    for ob in objets:
        me = ob.data
        used = sorted({p.material_index for p in me.polygons})
        remap = {o: n for n, o in enumerate(used)}
        idx = [remap[p.material_index] for p in me.polygons]
        keep = [me.materials[i] for i in used]
        me.materials.clear()
        for m in keep: me.materials.append(m)
        for p, i in zip(me.polygons, idx): p.material_index = i
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    for o in list(bpy.context.selected_objects): o.select_set(False)
    for o in objets: o.select_set(True)
    bpy.context.view_layer.objects.active = objets[0]
    bpy.ops.export_scene.gltf(filepath=SORTIE, export_format='GLB', use_selection=True,
                              export_image_format='JPEG', export_jpeg_quality=90, export_image_quality=90,
                              export_yup=True, export_apply=False, export_animations=False, export_materials='EXPORT')
    retouche(SORTIE)
    note('GLB écrit : %s (%.2f Mo)' % (SORTIE, os.path.getsize(SORTIE) / 1e6))
    if APERCUS:
        with open(os.path.join(APERCUS, 'bilan.json'), 'w') as f:
            json.dump(dict(modules=bilan, largeur=LM, rdc=HR, etage=HE), f, ensure_ascii=False, indent=1)
    note('fini')

# Facteurs des matériaux (linéaires), posés dans le GLB après l'export
FACTEURS = {
    'mur':       dict(baseColorFactor=[0.62, 0.30, 0.20, 1]),
    'crepi':     dict(baseColorFactor=[0.92, 0.88, 0.80, 1]),
    'beton':     dict(baseColorFactor=[0.92, 0.92, 0.90, 1]),
    'toiture':   dict(baseColorFactor=[0.55, 0.55, 0.58, 1]),
    'bois':      dict(baseColorFactor=[0.55, 0.40, 0.27, 1]),
    'bardage':   dict(baseColorFactor=[0.60, 0.68, 0.74, 1]),
    'metal':     dict(baseColorFactor=[0.42, 0.45, 0.47, 1], metallicFactor=1.0),
    'cadre':     dict(baseColorFactor=[0.92, 0.90, 0.85, 1], metallicFactor=0.0),
    'vitre':     dict(baseColorFactor=[0.09, 0.09, 0.1, 1], metallicFactor=0.0, roughnessFactor=0.06),
    'vitre_allumee': dict(baseColorFactor=[0.11, 0.1, 0.09, 1], metallicFactor=0.0, roughnessFactor=0.06, emissiveFactor=[1.0, 0.9, 0.75]),
    'interieur': dict(baseColorFactor=[0.05, 0.045, 0.04, 1]),
}

def retouche(chemin):
    """Pose les facteurs de couleur, de métal et d'émission dans le JSON du GLB."""
    with open(chemin, 'rb') as f: data = f.read()
    mg, ver, ln = struct.unpack('<III', data[:12])
    l0, t0 = struct.unpack('<II', data[12:20])
    js = json.loads(data[20:20 + l0])
    rest = data[20 + l0:]
    for m in js.get('materials', []):
        fx = FACTEURS.get(m['name'])
        if not fx: continue
        pbr = m.setdefault('pbrMetallicRoughness', {})
        for k in ('baseColorFactor', 'metallicFactor', 'roughnessFactor'):
            if k in fx: pbr[k] = fx[k]
        if m['name'] in ('vitre', 'vitre_allumee'):
            pbr.pop('metallicRoughnessTexture', None); m.pop('normalTexture', None)
        if 'emissiveFactor' in fx:
            m['emissiveFactor'] = fx['emissiveFactor']
            if 'emissiveTexture' not in m:
                m['emissiveTexture'] = dict(pbr['baseColorTexture'])
        else:
            m.pop('emissiveFactor', None); m.pop('emissiveTexture', None)
        m.pop('extensions', None)
    # une seule texture par image : les 11 matériaux partagent les 3 images de l'atlas
    canon, remap = {}, {}
    for i, t in enumerate(js.get('textures', [])):
        k = (t.get('source'), t.get('sampler'))
        remap[i] = canon.setdefault(k, len(canon))
    js['textures'] = [dict(source=k[0], **({'sampler': k[1]} if k[1] is not None else {})) for k in canon]
    def refaire(o):
        if isinstance(o, dict):
            if 'index' in o and len(o) <= 3 and set(o) <= {'index', 'texCoord', 'scale', 'strength'}:
                o['index'] = remap[o['index']]
            for v in o.values(): refaire(v)
        elif isinstance(o, list):
            for v in o: refaire(v)
    for m in js.get('materials', []):
        refaire(m)
        m.pop('doubleSided', None)          # faces d'un seul côté : le dos des murs n'est jamais vu
    js['asset']['extras'] = dict(module=LM, rdc=HR, etage=HE, note='Dernier toit : façades modulaires (outils/blender/immeubles.py)')
    for cle in ('extensionsUsed', 'extensionsRequired'):
        if cle in js:
            js[cle] = [e for e in js[cle] if not e.startswith('KHR_materials')]
            if not js[cle]: del js[cle]
    b = json.dumps(js, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    b += b' ' * ((4 - len(b) % 4) % 4)
    out = struct.pack('<II', len(b), 0x4E4F534A) + b + rest
    with open(chemin, 'wb') as f:
        f.write(struct.pack('<III', mg, ver, 12 + len(out)) + out)

if __name__ == '__main__':
    main()
