# Habitacle du robot vu par le pilote : modèle GLB bâti de zéro par script Blender (bpy en module Python).
#   python outils/blender/habitacle.py                       -> modeles/habitacle.glb (textures cuites 2048)
#   python outils/blender/habitacle.py --rapide              -> même forme, couleurs unies par pièce, sans cuisson (pour regarder vite)
#   python outils/blender/habitacle.py --tex 1024            -> textures plus petites (essais)
#   python outils/blender/habitacle.py --apercus /un/dossier -> plus des aperçus Cycles depuis la caméra du pilote
# Tout est modelé dans le repère du jeu (celui de hbRoot, js/40-robot-habitacle.js) : caméra du pilote à l'origine,
# x à droite, y en haut, le pilote regarde vers -z. À l'export, une rotation de 90 degrés autour de x passe au repère de
# Blender ; l'exportateur GLB (y en haut) remet exactement les coordonnées du jeu.
# Un seul fil de calcul (scene.render.threads = 1). Même script, même fichier (hasard à graine fixe).
import bpy, bmesh, math, os, sys, time
import numpy as np
from contextlib import contextmanager
from mathutils import Matrix, Vector, Euler

T0 = time.time()
def note(*a):
    print('[%6.1f s]' % (time.time() - T0), *a, flush=True)

ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.dirname(os.path.dirname(ICI))
SORTIE = os.path.join(DEPOT, 'modeles', 'habitacle.glb')
ARGV = sys.argv[1:]
RAPIDE = '--rapide' in ARGV
APERCUS = ARGV[ARGV.index('--apercus') + 1] if '--apercus' in ARGV else None
TEX = int(ARGV[ARGV.index('--tex') + 1]) if '--tex' in ARGV else 2048
TEXDIR = ARGV[ARGV.index('--textures') + 1] if '--textures' in ARGV else APERCUS
if '--sortie' in ARGV: SORTIE = ARGV[ARGV.index('--sortie') + 1]
RNG = np.random.default_rng(40)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ============================================================== 0. Accumulateurs de géométrie
# Chaque pièce finale (un objet du GLB) accumule ses sommets et ses faces ; chaque face garde son « genre » (mid) qui
# choisit la peinture dans la cuisson : 0 peinture olive, 1 anthracite, 2 acier nu, 3 caoutchouc, 4 bandes jaune et noir,
# 5 panneau sable, 6 plastique noir, 7 gaine rouge, 8 gaine orange, 9 verre noir (fond des écrans), 10 laiton,
# 11 cadran clair (jauges).
GENRES = 12
class Piece:
    def __init__(self, nom):
        self.nom = nom; self.V = []; self.F = []; self.mid = []; self.lisse = []
PIECES = {}
def piece(nom):
    if nom not in PIECES: PIECES[nom] = Piece(nom)
    return PIECES[nom]

ETAT = dict(cible='structure', mid=0, M=[Matrix.Identity(4)])

@contextmanager
def cadre(M):
    ETAT['M'].append(ETAT['M'][-1] @ M)
    try: yield
    finally: ETAT['M'].pop()

@contextmanager
def dans(nom=None, mid=None):
    a, b = ETAT['cible'], ETAT['mid']
    if nom is not None: ETAT['cible'] = nom
    if mid is not None: ETAT['mid'] = mid
    try: yield
    finally: ETAT['cible'], ETAT['mid'] = a, b

def T(x=0, y=0, z=0): return Matrix.Translation((x, y, z))
def R(rx=0, ry=0, rz=0): return Euler((rx, ry, rz), 'XYZ').to_matrix().to_4x4()
def TR(p=(0, 0, 0), r=(0, 0, 0)): return T(*p) @ R(*r)
def base(X, Y, Z, O=(0, 0, 0)):
    """Repère dont les axes locaux x, y, z sont X, Y, Z (orthonormés ici), origine O."""
    X, Y, Z = Vector(X).normalized(), Vector(Y).normalized(), Vector(Z).normalized()
    M = Matrix(((X.x, Y.x, Z.x, O[0]), (X.y, Y.y, Z.y, O[1]), (X.z, Y.z, Z.z, O[2]), (0, 0, 0, 1)))
    return M
def repere_face(O, normale, haut_approx=(0, 1, 0)):
    """Repère posé sur une surface : z = normale, y = vers le haut (projeté), x = y vers z."""
    Z = Vector(normale).normalized(); Y = Vector(haut_approx); Y = (Y - Z * Y.dot(Z))
    if Y.length < 1e-6: Y = Vector((0, 0, -1)) - Z * (-Z.z)
    Y.normalize(); X = Y.cross(Z)
    return base(X, Y, Z, O)

def verser(bm, M=None, mid=None, lisse=True, cible=None):
    """Transforme un bmesh temporaire par le repère courant (et M) et le verse dans la pièce cible."""
    P = piece(cible or ETAT['cible'])
    Mt = ETAT['M'][-1] @ (M if M is not None else Matrix.Identity(4))
    bm.verts.ensure_lookup_table(); bm.verts.index_update()
    o = len(P.V)
    for v in bm.verts: P.V.append(tuple(Mt @ v.co))
    g = ETAT['mid'] if mid is None else mid
    for f in bm.faces:
        P.F.append([o + v.index for v in f.verts]); P.mid.append(g); P.lisse.append(lisse)
    bm.free()

def biseauter(bm, largeur, seg=2, angle=25.0, aretes=None):
    if largeur <= 0: return
    if aretes is None:
        aretes = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(angle)]
    if aretes:
        bmesh.ops.bevel(bm, geom=list(aretes) + list({v for e in aretes for v in e.verts}), offset=largeur, segments=seg,
                        profile=0.5, affect='EDGES', clamp_overlap=True)

# ---------------------------------------------------------------- primitives
def boite(sx, sy, sz, p=(0, 0, 0), r=(0, 0, 0), bev=0.006, seg=2, mid=None, lisse=True):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    biseauter(bm, min(bev, sx * .45, sy * .45, sz * .45), seg)
    verser(bm, TR(p, r), mid, lisse)

def prisme(A, B, bev=0.008, seg=2, mid=None, angle=25.0):
    """Prisme entre deux sections A et B (listes de points 3D, même nombre, même sens)."""
    bm = bmesh.new(); n = len(A)
    va = [bm.verts.new(p) for p in A]; vb = [bm.verts.new(p) for p in B]
    bm.faces.new(list(reversed(va))); bm.faces.new(vb)
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((va[i], va[j], vb[j], vb[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    biseauter(bm, bev, seg, angle)
    verser(bm, None, mid)

def profil_x(pts, x0, x1, bev=0.008, seg=2, mid=None, angle=25.0):
    """Profil (z, y) tiré le long de x, de x0 à x1."""
    prisme([(x0, y, z) for z, y in pts], [(x1, y, z) for z, y in pts], bev, seg, mid, angle)

def plaque(pts2, ep, M, bev=0.004, seg=2, mid=None):
    """Plaque plane : contour 2D (x, y) dans le repère M, épaisseur ep vers +z."""
    with cadre(M):
        prisme([(x, y, 0) for x, y in pts2], [(x, y, ep) for x, y in pts2], bev, seg, mid)

def cylindre(a, b, r, n=16, bev=0.0, mid=None, r2=None, lisse=True):
    a, b = Vector(a), Vector(b); d = b - a; L = d.length
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=L)
    if bev > 0:
        biseauter(bm, bev, 1, 40)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    verser(bm, T(*((a + b) / 2)) @ q.to_matrix().to_4x4(), mid, lisse)

def boule(c, r, n=10, mid=None, sy=1.0):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=n, v_segments=max(4, n // 2), radius=r)
    for v in bm.verts: v.co.z *= sy
    verser(bm, T(*c), mid)

def balayage(pts, r, n=8, mid=None, ferme=True, rayons=None):
    """Tube le long d'une polyligne (transport parallèle du repère)."""
    P = [Vector(p) for p in pts]; m = len(P)
    bm = bmesh.new(); anneaux = []
    tang = []
    for i in range(m):
        t = (P[min(i + 1, m - 1)] - P[max(i - 1, 0)]); tang.append(t.normalized())
    u = tang[0].orthogonal().normalized()
    for i in range(m):
        if i:
            u = u - tang[i] * u.dot(tang[i]); u.normalize()
        w = tang[i].cross(u)
        rr = r if rayons is None else rayons[i]
        anneaux.append([bm.verts.new(P[i] + (u * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * rr) for k in range(n)])
    for i in range(m - 1):
        for k in range(n):
            j = (k + 1) % n; bm.faces.new((anneaux[i][k], anneaux[i][j], anneaux[i + 1][j], anneaux[i + 1][k]))
    if ferme:
        bm.faces.new(list(reversed(anneaux[0]))); bm.faces.new(anneaux[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    verser(bm, None, mid)

def courbe(ctrl, k=8):
    """Catmull-Rom : points de contrôle -> polyligne lisse."""
    C = [Vector(c) for c in ctrl]; C = [C[0]] + C + [C[-1]]; out = []
    for i in range(1, len(C) - 2):
        p0, p1, p2, p3 = C[i - 1], C[i], C[i + 1], C[i + 2]
        for s in range(k):
            t = s / k; t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(C[-2]); return [tuple(p) for p in out]

def faisceau(ctrl, rs, mids, ecart=None, n=8, colliers=0, k=8):
    """Faisceau de câbles gainés côte à côte le long d'une même courbe, avec des colliers."""
    pts = [Vector(p) for p in courbe(ctrl, k)]; m = len(pts)
    tang = [(pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(m)]
    u = tang[0].orthogonal().normalized(); U = []
    for i in range(m):
        if i: u = (u - tang[i] * u.dot(tang[i])).normalized()
        U.append(u.copy())
    if ecart is None:
        # câbles groupés en botte : le plus gros au centre, les autres autour
        ecart = [(0.0, 0.0)]; Rm = rs[0]
        for j in range(1, len(rs)):
            ang = 2 * math.pi * (j - 1) / max(1, len(rs) - 1) + .4
            d = Rm + rs[j] * 1.02
            ecart.append((math.cos(ang) * d, math.sin(ang) * d))
    for j, r in enumerate(rs):
        a, b = ecart[j]
        # léger vrillage du faisceau le long de sa course
        pp = []
        for i in range(m):
            tw = i / max(1, m - 1) * 1.6
            ca, sa = math.cos(tw), math.sin(tw)
            aa, bb = a * ca - b * sa, a * sa + b * ca
            pp.append(tuple(pts[i] + U[i] * aa + tang[i].cross(U[i]) * bb))
        balayage(pp, r, n, mids[j])
    if colliers:
        R0 = max(math.hypot(*e) + rr for e, rr in zip(ecart, rs)) + .002
        for c in range(colliers):
            i = int((c + .5) / colliers * (m - 1))
            a0, b0 = pts[i] - tang[i] * .007, pts[i] + tang[i] * .007
            cylindre(a0, b0, R0, 14, 0.0015, 1)

def vis(c, n, r=0.0055, h=0.003, mid=2):
    """Tête de vis ou rivet bombé, posée sur une face de normale n."""
    n = Vector(n).normalized(); c = Vector(c)
    cylindre(c - n * .001, c + n * h, r, 8, 0.0012, mid)

def rangee_vis(a, b, k, n, r=0.0055, mid=2):
    a, b = Vector(a), Vector(b)
    for i in range(k):
        vis(a.lerp(b, i / max(1, k - 1)), n, r, mid=mid)

# Étiquettes au pochoir : texte posé à 1,5 mm de la surface, cuit dans la texture (pas dans la géométrie du jeu)
ETIQ = []
def etiquette(texte, M, h=0.022, coul='blanc', gras=False):
    ETIQ.append(dict(texte=texte, M=ETAT['M'][-1] @ M, h=h, coul=coul))
# Marques peintes simples (traits de cadran, flèches) : petits rectangles cuits comme le texte
TRAITS = []
def trait(M, w, h, coul='blanc'):
    TRAITS.append(dict(M=ETAT['M'][-1] @ M, w=w, h=h, coul=coul))

# Repères pour le jeu (objets vides nommés)
VIDES = []
def face_pilote(p, haut=(0, 1, 0)):
    """Repère posé en p (repère du jeu) dont la face z regarde la caméra du pilote."""
    p = Vector(p); return repere_face(p, -p, haut)
def vide(nom, M, extras=None):
    VIDES.append((nom, ETAT['M'][-1] @ M, extras or {}))

# Voyant : socle en plastique noir et lentille émissive (matériau séparé) avec une petite collerette en acier
def voyant(c, n, couleur, r=0.008, carre=False):
    n = Vector(n).normalized(); c = Vector(c)
    cylindre(c - n * .002, c + n * .004, r * 1.45, 12, 0.001, 6)
    with dans('voyants_' + couleur, 0):
        if carre:
            M = repere_face(c + n * .0045, n)
            with cadre(M): boite(r * 1.8, r * 1.8, .004, bev=.0015, seg=1)
        else:
            bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=5, radius=r)
            for v in bm.verts: v.co.z = max(v.co.z, 0) * .6
            q = Vector((0, 0, 1)).rotation_difference(n)
            verser(bm, T(*(c + n * .004)) @ q.to_matrix().to_4x4())

def interrupteur(M, garde=True, rouge=False, leve=False):
    """Interrupteur à bascule dans le repère M (z = sortie de la surface) : socle, levier, garde en U ou capot."""
    with cadre(M):
        boite(.03, .04, .008, (0, 0, .004), bev=.002, seg=1, mid=1)
        cylindre((0, 0, .006), (0, 0, .012), .007, 10, .001, 2)
        a = .45 if leve else -.45
        cylindre((0, 0, .01), (0, math.sin(a) * .026, .01 + math.cos(a) * .026), .0028, 8, 0, 2, r2=.0022)
        boule((0, math.sin(a) * .027, .01 + math.cos(a) * .027), .0042, 8, 2)
        if garde:
            if rouge:
                # capot rouge relevé (charnière en bas)
                with cadre(TR((0, -.018, .012), (-1.15, 0, 0))):
                    boite(.028, .036, .003, (0, .018, 0), bev=.0012, seg=1, mid=7)
                    boite(.028, .003, .014, (0, .035, -.007), bev=.001, seg=1, mid=7)
                    for sx in (-1, 1): boite(.003, .036, .014, (sx * .0125, .018, -.007), bev=.001, seg=1, mid=7)
            else:
                for sx in (-1, 1):
                    balayage([(sx * .014, -.016, .006), (sx * .014, -.016, .03), (sx * .014, .016, .03), (sx * .014, .016, .006)], .0022, 6, 2)

def molette(M, r=.018, h=.016, mid=6):
    with cadre(M):
        cylindre((0, 0, 0), (0, 0, .004), r * 1.25, 18, .001, 1)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=r, radius2=r * .9, depth=h)
        # crans : un sommet sur deux un peu rentré
        for v in bm.verts:
            a = math.atan2(v.co.y, v.co.x); k = round(a / (2 * math.pi / 24))
            if k % 2: v.co.x *= .9; v.co.y *= .9
        biseauter(bm, .0015, 1, 40)
        verser(bm, T(0, 0, .004 + h / 2), mid)
        boite(.003, r * .9, .002, (0, r * .45, .004 + h + .0005), bev=0, mid=11)

def jauge(M, r=.04, nom_aiguille=None, texte='BAR'):
    """Jauge ronde : boîtier, lunette, cadran clair, traits et chiffres cuits, aiguille (pièce à part si nommée)."""
    with cadre(M):
        cylindre((0, 0, -.02), (0, 0, .012), r * 1.18, 28, .003, 1)
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=r * 1.16, radius2=r * 1.05, depth=.008)
        biseauter(bm, .0015, 1, 30); verser(bm, T(0, 0, .016), 2)
        cylindre((0, 0, .009), (0, 0, .0125), r * .98, 28, 0, 11)
        for i in range(11):
            a = math.radians(225 - i * 27)
            L = .011 if i % 5 == 0 else .006
            trait(TR((math.cos(a) * (r * .9 - L / 2), math.sin(a) * (r * .9 - L / 2), .013), (0, 0, a)), L, .0022 if i % 5 == 0 else .0014, 'blanc')
        for i in range(3):
            a = math.radians(225 - i * 135)
            etiquette(str(i * 100), TR((math.cos(a) * r * .55, math.sin(a) * r * .55, .013)), .009, 'blanc')
        trait(TR((math.cos(math.radians(-45)) * r * .83, math.sin(math.radians(-45)) * r * .83, .013), (0, 0, math.radians(-45))), .012, .006, 'rouge')
        etiquette(texte, TR((0, -r * .42, .013)), .007, 'blanc')
        cible = nom_aiguille or ETAT['cible']
        a = math.radians(140)
        with dans(cible, 6):
            cylindre((0, 0, .0125), (0, 0, .017), .005, 10, .001, 6)
            with cadre(R(0, 0, a - math.pi / 2)):
                bm = bmesh.new()
                vs = [bm.verts.new(p) for p in ((-.0016, -.008, .0145), (.0016, -.008, .0145), (.0006, r * .86, .0145), (-.0006, r * .86, .0145))]
                bm.faces.new(vs)
                bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.0012)
                verser(bm, None, 8)
        # verre bombé de la jauge
        with dans('vitre', 0):
            bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=6, radius=r)
            for v in bm.verts: v.co.z = max(v.co.z, 0) * .16
            verser(bm, T(0, 0, .0175))
        if nom_aiguille:
            vide('pivot_' + nom_aiguille, TR((0, 0, .015)))

def grille(M, w, h, n=7, mid=1):
    """Grille d'aération : cadre et lames inclinées."""
    with cadre(M):
        e = .008
        boite(w, e, .012, (0, h / 2 - e / 2, .006), bev=.002, seg=1, mid=mid)
        boite(w, e, .012, (0, -h / 2 + e / 2, .006), bev=.002, seg=1, mid=mid)
        boite(e, h, .012, (w / 2 - e / 2, 0, .006), bev=.002, seg=1, mid=mid)
        boite(e, h, .012, (-w / 2 + e / 2, 0, .006), bev=.002, seg=1, mid=mid)
        boite(w - .01, h - .01, .004, (0, 0, -.001), bev=0, mid=6)
        for i in range(n):
            y = -h / 2 + e + (i + .5) * (h - 2 * e) / n
            boite(w - 2 * e, (h - 2 * e) / n * .9, .0025, (0, y, .006), (.7, 0, 0), bev=0, mid=mid)

def trappe(M, w, h, mid=0):
    """Trappe d'accès boulonnée : plaque biseautée, charnières, loquet à poignée, vis aux coins."""
    with cadre(M):
        boite(w, h, .01, (0, 0, .005), bev=.004, seg=2, mid=mid)
        boite(w - .03, h - .03, .004, (0, 0, .011), bev=.002, seg=1, mid=mid)
        for sy in (-1, 1):
            cylindre((-w / 2 - .004, sy * h * .3 - .02, .01), (-w / 2 - .004, sy * h * .3 + .02, .01), .007, 10, .001, 2)
        boite(.016, .05, .008, (w / 2 - .03, 0, .014), bev=.002, seg=1, mid=1)
        balayage([(w / 2 - .03, -.022, .016), (w / 2 - .012, -.018, .028), (w / 2 - .012, .018, .028), (w / 2 - .03, .022, .016)], .0035, 8, 2)
        for sx in (-1, 1):
            for sy in (-1, 1):
                vis((sx * (w / 2 - .012), sy * (h / 2 - .012), .0105), (0, 0, 1), .005)

def poignee(a, b, ecart=.06, r=.011, n_vers=(0, -1, 0)):
    """Poignée de maintien : barre en U, gaine de caoutchouc au milieu, deux pattes vissées."""
    a, b = Vector(a), Vector(b); d = Vector(n_vers).normalized()
    pts = [a, a + d * ecart * .7, a + d * ecart + (b - a) * .12, b + d * ecart + (a - b) * .12, b + d * ecart * .7, b]
    balayage(courbe([tuple(p) for p in pts], 5), r * .8, 10, 2)
    m0, m1 = a + d * ecart + (b - a) * .2, b + d * ecart + (a - b) * .2
    cylindre(m0, m1, r * 1.25, 12, .002, 3)
    for p in (a, b):
        cylindre(p - d * .004, p + d * .012, r * 1.9, 12, .002, 1)

def verin(a, b, r, mid_corps=1):
    """Vérin : corps, tige chromée, deux chapes avec axe."""
    a, b = Vector(a), Vector(b); m = a.lerp(b, .58)
    cylindre(a.lerp(b, .06), m, r, 16, .003, mid_corps)
    cylindre(m - (m - a).normalized() * .01, m + (b - a).normalized() * .006, r * 1.12, 16, .002, 2)
    cylindre(m, b.lerp(a, .06), r * .46, 12, 0, 2)
    for p, q in ((a, b), (b, a)):
        cylindre(p, p + (q - p).normalized() * .035, r * .8, 12, .002, 1)
        ax = (q - p).normalized().orthogonal().normalized() * r * 1.3
        cylindre(p - ax, p + ax, r * .45, 10, .001, 2)
    # flexible hydraulique
    o = (b - a).normalized().orthogonal().normalized() * r * 1.4
    balayage(courbe([tuple(a.lerp(b, .15) + o), tuple(a.lerp(b, .3) + o * 2.2), tuple(a.lerp(b, .5) + o * 1.3)], 6), r * .22, 6, 3)

# ============================================================== 1. Mesures du jeu
# Tableau de bord (js/40 hbBuild + js/88 : hbBas monté de HMX.basY = .06) : panneau en (0, -.7 + .06, -.88), incliné de .5
DB = TR((0, -.64, -.88), (.5, 0, 0))
ECRANS = [(-.22, 0.042, 0.0), (.22, 0.042, 0.0)]       # centres des écrans dans le repère du tableau de bord
ECR_L, ECR_H = .34, .20                                 # largeur (x) et profondeur (z) des écrans
# Socles des manettes (js/40 hbDisposer, ordi 16:9, puis HMX.manettes = .8 dans js/88) : pivot de la manette
SOCLE = [(-.225, -.45, -.47), (.225, -.45, -.47)]

# ============================================================== 2. Arceau du plafond
def arceau():
    with dans('structure', 0):
        # profil (z, y) tiré le long de x : face du dessous tournée vers le pilote
        prof = [(-1.10, .135), (-1.13, .36), (-0.96, .50), (-0.40, .56), (-0.40, .47), (-0.70, .34), (-0.86, .215), (-0.95, .135)]
        profil_x(prof, -1.45, 1.45, .012, 2, 1)
        # plafond qui continue derrière (vu en levant les yeux)
        boite(2.5, .06, .62, (0, .57, -.12), bev=.01, mid=1)
        for x in (-.75, -.25, .25, .75):
            boite(.06, .1, .62, (x, .5, -.12), bev=.008, mid=0)
        # lèvre avant : joint de la vitre en caoutchouc et cornière
        boite(2.6, .022, .03, (0, .128, -1.085), bev=.006, mid=3)
        boite(2.6, .02, .05, (0, .14, -1.06), bev=.004, mid=2)
        # tôles biseautées vissées sur la pente du dessous (repère de la pente)
        t = Vector((0, .215 - .135, -.86 + .95)).normalized()      # le long de la pente basse
        n1 = Vector((0, -t.z, t.y))                                 # normale vers le pilote
        if n1.z < 0: n1 = -n1
        M1 = base((1, 0, 0), t, n1, (0, .175, -.905))
        t2 = Vector((0, .34 - .215, -.70 + .86)).normalized(); n2 = Vector((0, -t2.z, t2.y))
        if n2.z < 0: n2 = -n2
        M2 = base((1, 0, 0), t2, n2, (0, .2775, -.78))
        with cadre(M1):
            for i, x in enumerate((-1.05, -.62, -.2, .2, .62, 1.05)):
                w = .4
                plaque([(-w / 2, -.04), (w / 2, -.04), (w / 2 - .02, .04), (-w / 2 + .02, .04)], .008, T(x, 0, 0), .003, 2, 0)
                rangee_vis((x - w / 2 + .02, -.028, .0085), (x + w / 2 - .02, -.028, .0085), 6, (0, 0, 1), .0045)
        with cadre(M2):
            # nervures et plaques de la grande pente
            for x in np.linspace(-1.2, 1.2, 13):
                boite(.025, .17, .02, (x, 0, .01), bev=.005, mid=1)
            for x, w in ((-.82, .42), (.82, .42)):
                plaque([(-w / 2, -.07), (w / 2, -.07), (w / 2, .07), (-w / 2, .07)], .01, T(x, 0, .0), .004, 2, 5)
                rangee_vis((x - w / 2 + .015, -.058, .0105), (x + w / 2 - .015, -.058, .0105), 7, (0, 0, 1), .0045)
                rangee_vis((x - w / 2 + .015, .058, .0105), (x + w / 2 - .015, .058, .0105), 7, (0, 0, 1), .0045)
            etiquette('ARCEAU 2  CHARGE MAX 4 T', T(-.82, .0, .011), .022, 'noir')
            etiquette('ZONE DE TÊTE', T(.82, .02, .011), .024, 'noir')
            etiquette('ATTENTION', T(.82, -.03, .011), .016, 'rouge')
        return M1, M2

def plafond_boitiers(M1):
    # boîtiers de voyants rouges du plafond (x = ±.42 comme les lumières rouges de js/88), pendus à la pente basse
    with cadre(M1):
        for s in (-1, 1):
            x = s * .42
            with cadre(T(x, -.005, .006)):
                boite(.24, .12, .07, (0, 0, .035), bev=.01, mid=6)
                boite(.25, .03, .02, (0, .06, .07), bev=.004, mid=1)          # visière
                for k, dx in enumerate((-.06, .0, .06)):
                    cylindre((dx, -.01, .065), (dx, -.01, .078), .02, 16, .002, 2)
                    voyant((dx, -.01, .078), (0, 0, 1), 'rouges' if k != 1 else 'ambre', .014)
                rangee_vis((-.105, -.05, .071), (.105, -.05, .071), 2, (0, 0, 1), .005)
                etiquette('ALERTE' if s < 0 else 'ARMES', T(0, -.045, .0705), .012, 'blanc')
        # pupitre central du plafond : rangée de voyants cyan et ambre, deux molettes, afficheur de cap éteint
        with cadre(T(0, .01, .006)):
            boite(.42, .12, .06, (0, 0, .03), bev=.01, mid=6)
            boite(.40, .1, .004, (0, 0, .061), bev=.002, mid=1)
            for k, x in enumerate((-.15, -.1, -.05, .05, .1, .15)):
                voyant((x, .025, .062), (0, 0, 1), 'ambre' if k in (1, 4) else 'cyan', .008, carre=True)
            boite(.07, .035, .004, (0, .025, .063), bev=.001, mid=9)
            for x in (-.15, .15):
                molette(T(x, -.03, .062), .012, .01)
            for k, x in enumerate((-.08, -.04, 0, .04, .08)):
                interrupteur(TR((x, -.03, .062), (0, 0, 0)) @ Matrix.Scale(.7, 4), garde=False, leve=k % 2 == 0)
            etiquette('CAP', T(0, .05, .0625), .008, 'blanc')
        # vérins du plafond vers les montants et poignées de maintien
    for s in (-1, 1):
        verin((s * .5, .21, -.86), (s * .82, -.06, -.96), .024)
        poignee((s * .56, .265, -.77), (s * .76, .25, -.79), .07, .011, (0, -1, .35))
    # boîtes de jonction sur la pente haute de l'arceau : les faisceaux en sortent
    t3 = Vector((0, .47 - .34, -.40 + .70)).normalized(); n3 = Vector((0, -t3.z, t3.y))
    if n3.z < 0: n3 = -n3
    for s in (-1, 1):
        with dans('structure', 0), cadre(base((1, 0, 0), t3, n3, (s * .56, .405, -.55))):
            boite(.24, .2, .07, (0, 0, .035), bev=.012, mid=6)
            boite(.25, .21, .012, (0, 0, .074), bev=.004, mid=1)
            for x in (-.105, .105):
                for y in (-.09, .09): vis((x, y, .0805), (0, 0, 1), .005)
            etiquette('JONCTION 24 V', T(0, .03, .081), .018, 'blanc')
            etiquette('B-%d' % (1 if s < 0 else 2), T(0, -.03, .081), .024, 'blanc')
            for k in range(4):
                cylindre((s * .12, -.06 + k * .04, .04), (s * .135, -.06 + k * .04, .04), .014, 12, .002, 2)
    # panneau du plafond (vu en levant les yeux) : interrupteurs à garde, voyants, molettes, plafonnier en cage
    t3 = Vector((0, .47 - .34, -.40 + .70)).normalized(); n3 = Vector((0, -t3.z, t3.y))
    if n3.z < 0: n3 = -n3
    M3 = base((1, 0, 0), t3, n3, (0, .405, -.55))
    with dans('structure', 0), cadre(M3 @ T(0, 0, .03)):
        boite(.78, .3, .07, (0, 0, -.03), bev=.012, mid=1)
        plaque([(-.37, -.135), (.37, -.135), (.37, .135), (-.37, .135)], .006, T(0, 0, .005), .003, 2, 5)
        for k in range(8):
            x = -.3 + k * .0857
            interrupteur(T(x, .05, .011), garde=True, rouge=k in (0, 7), leve=k % 3 == 0)
            voyant((x, .1, .012), (0, 0, 1), 'verts' if k % 3 else 'ambre', .005)
            etiquette('ABCDEFGH'[k], T(x, .018, .0115), .01, 'noir')
        for k, x in enumerate((-.25, -.08, .08, .25)):
            molette(T(x, -.07, .011), .016, .014)
            etiquette(('LUM.', 'CHAUF.', 'VENT.', 'RADIO')[k], T(x, -.11, .0115), .011, 'noir')
        rangee_vis((-.36, -.125, .0115), (.36, -.125, .0115), 9, (0, 0, 1), .0042)
        rangee_vis((-.36, .125, .0115), (.36, .125, .0115), 9, (0, 0, 1), .0042)
        etiquette('PANNEAU PLAFOND  P-2', T(0, -.0, .0115), .012, 'noir')
    with dans('structure', 0):
        cylindre((0, .56, -.02), (0, .53, -.02), .06, 20, .004, 1)
        for k in range(6):
            a = k / 6 * math.pi * 2
            balayage([(math.cos(a) * .05, .53, -.02 + math.sin(a) * .05), (math.cos(a) * .045, .49, -.02 + math.sin(a) * .045), (0, .475, -.02)], .003, 6, 2)
        with dans('voyants_ambre', 0):
            boule((0, .515, -.02), .035, 14, sy=.6)
    # faisceaux de câbles sous l'arceau, qui descendent le long des montants
    for s in (-1, 1):
        faisceau([(s * .69, .39, -.60), (s * .74, .33, -.68), (s * .76, .27, -.76), (s * .76, .21, -.84), (s * .86, .05, -.90), (s * .95, -.25, -.86)],
                 [.013, .010, .010, .007], [3, 7 if s > 0 else 8, 3, 3], colliers=6)
        faisceau([(s * .69, .41, -.55), (s * .78, .36, -.6), (s * .84, .28, -.72), (s * .86, .16, -.9)], [.009, .009], [3, 3], colliers=3)

# ============================================================== 3. Montants
def montant(s):
    Pb = Vector((s * 1.00, -.50, -.90)); Pt = Vector((s * .73, .26, -1.00))
    a = (Pt - Pb).normalized()
    u = Vector((-s, 0, 0)); u = (u - a * u.dot(a)).normalized()        # vers l'intérieur
    w = u.cross(a) if s > 0 else a.cross(u)
    if w.z < 0: w = -w                                                 # vers le pilote
    sec = [(-.12, -.15), (.09, -.15), (.15, -.10), (.15, .0), (.06, .14), (-.12, .14)]
    A = [tuple(Pb + u * x + w * y) for x, y in sec]; B = [tuple(Pt + u * x + w * y) for x, y in sec]
    # le montant est prolongé sous la console et dans l'arceau
    Pb2 = Pb - a * .25; Pt2 = Pt + a * .2
    A = [tuple(Pb2 + u * x + w * y) for x, y in sec]; B = [tuple(Pt2 + u * x + w * y) for x, y in sec]
    with dans('structure', 0):
        prisme(A, B, .012, 2, 1)
        # joint de vitre (caoutchouc) le long de l'arête avant intérieure
        e0 = Pb2 + u * .152 - w * .125; e1 = Pt2 + u * .152 - w * .125
        cylindre(e0, e1, .011, 8, 0, 3)
        # grand biseau tourné vers le pilote : repère de cette face
        p0 = Vector((.15, .0)); p1 = Vector((.06, .14)); d = (p1 - p0).normalized()
        nb = Vector((d.y, -d.x))
        if (u * nb.x + w * nb.y).z < 0 and (u * nb.x + w * nb.y).dot(u) < 0: nb = -nb
        N = (u * nb.x + w * nb.y).normalized(); X = a.cross(N) if s < 0 else N.cross(a)
        ctr = (u * ((p0.x + p1.x) / 2) + w * ((p0.y + p1.y) / 2))
        def sur_biseau(t):   # t : position le long du montant (0 bas, 1 haut)
            return Pb.lerp(Pt, t) + ctr
        MB = lambda t: base(X if X.dot(-u) < 0 else -X, a, N, tuple(sur_biseau(t)))
        # tôles de blindage biseautées et vissées
        for t0, t1, g in ((.02, .30, 0), (.33, .62, 5), (.65, .97, 0)):
            L = (Pt - Pb).length * (t1 - t0)
            with cadre(MB((t0 + t1) / 2)):
                plaque([(-.065, -L / 2), (.065, -L / 2 + .02), (.065, L / 2 - .02), (-.065, L / 2)], .012, T(0, 0, .002), .004, 2, g)
                rangee_vis((-.05, -L / 2 + .02, .0145), (-.05, L / 2 - .02, .0145), 5, (0, 0, 1), .0045)
                rangee_vis((.05, -L / 2 + .035, .0145), (.05, L / 2 - .035, .0145), 4, (0, 0, 1), .0045)
        # face intérieure (u = .11) : bandes jaune et noir en haut, trappe, grille, boîtier
        MI = lambda t: base(a.cross(u) if s > 0 else u.cross(a), a, -u if False else u, tuple(Pb.lerp(Pt, t) + u * .11 - w * .04))
        # (repère : z = vers l'intérieur de la cabine)
        def MI2(t):
            Z = u; Y = a; X = Y.cross(Z)
            return base(X, Y, Z, tuple(Pb.lerp(Pt, t) + u * .15 - w * .045))
        with cadre(MI2(.84)):
            plaque([(-.045, -.06), (.045, -.06), (.045, .06), (-.045, .06)], .004, T(0, 0, 0), .002, 1, 4)
        with cadre(MB(.47)):
            etiquette('HYDR. 210 BAR' if s < 0 else 'TRAPPE 3', TR((0, .05, .0145), (0, 0, math.pi / 2 * (1 if s < 0 else -1))), .018, 'noir')
            etiquette('NE PAS OUVRIR EN MARCHE' if s > 0 else 'CIRCUIT B', TR((-.03, .0, .0145), (0, 0, math.pi / 2 * (1 if s < 0 else -1))), .011, 'noir')
        with cadre(MB(.84)):
            etiquette('MONTANT ' + ('G' if s < 0 else 'D'), TR((0, 0, .0145), (0, 0, math.pi / 2 * (1 if s < 0 else -1))), .02, 'blanc')
        with cadre(MB(.16)):
            etiquette('SORTIE DE SECOURS' if s < 0 else 'BLINDAGE 40 MM', TR((0, 0, .0145), (0, 0, math.pi / 2 * (1 if s < 0 else -1))), .016, 'blanc')
        # face arrière (vers le pilote, w = .14) : trappe d'accès et grille d'aération
        def MW(t, dx=0.0):
            Z = w; Y = a; X = Y.cross(Z)
            return base(X, Y, Z, tuple(Pb.lerp(Pt, t) + w * .14 + u * dx))
        with cadre(MW(.35, -.045)):
            trappe(Matrix.Identity(4), .1, .2, 0)
        with cadre(MW(.72, -.045)):
            grille(Matrix.Identity(4), .1, .14, 6)
        # boîtier à voyants accroché au montant (vers l'intérieur, à mi-hauteur)
        with cadre(MB(.40) @ T(0, 0, .016)):
            boite(.1, .16, .045, (0, 0, .0225), bev=.006, mid=6)
            for k in range(3):
                voyant((-.025, .05 - k * .04, .046), (0, 0, 1), ('cyan', 'ambre', 'verts')[k], .007)
                interrupteur(T(.02, .05 - k * .04, .045) @ Matrix.Scale(.6, 4), garde=k == 0, rouge=k == 0 and s > 0, leve=k == 1)
            rangee_vis((-.04, -.07, .046), (.04, -.07, .046), 2, (0, 0, 1), .004)
        # poignée de maintien verticale sur le biseau, au-dessus du boîtier
        with cadre(MB(.66)):
            poignee((0, -.1, .014), (0, .1, .014), .05, .01, (0, 0, 1))
        # deux conduits rigides le long de la face arrière, avec leurs brides
        for k, dx in enumerate((-.085, -.005)):
            q0 = Pb2 + w * .158 + u * dx + a * .05; q1 = Pt + w * .158 + u * dx - a * .02
            cylindre(q0, q1, .011 if k == 0 else .008, 12, 0, 8 if k == 0 else 2)
            for t in (.15, .5, .85):
                c = q0.lerp(q1, t)
                cylindre(c - a * .012, c + a * .012, .016, 12, .002, 1)
                vis(c + w * .017, w, .004)
    return Pb, Pt, u, w, a

# coins hauts : goussets entre l'arceau et les montants
def goussets():
    with dans('structure', 0):
        # petites lampes de cabine à capot sous la lèvre avant (loin du centre)
        for x in (-.62, -.48, .48, .62):
            with cadre(TR((x, .135, -1.0), (math.pi / 2 + .35, 0, 0))):
                boite(.07, .045, .025, (0, 0, .0125), bev=.006, mid=6)
                boite(.075, .012, .02, (0, .028, .02), bev=.003, mid=1)
            with dans('voyants_ambre', 0):
                boite(.05, .004, .022, (x, .108, -.994), bev=.0015, seg=1)
        # cloison avant sous la vitre, de chaque côté (remplit le bas entre console et montant)
        for s in (-1, 1):
            boite(.5, .38, .05, (s * .86, -.6, -1.02), bev=.012, mid=1)
            grille(TR((s * .80, -.58, -.994), (0, 0, 0)), .16, .12, 5, 1)
            etiquette('AIR CABINE', TR((s * .80, -.5, -.993), (0, 0, 0)), .014, 'blanc')
        for s in (-1, 1):
            M = base((1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1.02))
            pts = [(s * .86, .17), (s * .56, .17), (s * .60, .135), (s * .82, .0)]
            if s < 0: pts = list(reversed(pts))
            plaque(pts, .05, M, .006, 2, 1)
            for p in ((s * .64, .15), (s * .78, .12), (s * .81, .05)):
                vis((p[0], p[1], -.968), (0, 0, 1), .006)

# ============================================================== 4. Tableau de bord
def tableau():
    with dans('structure', 0), cadre(DB):
        # dalle : dessus en y = .025 (comme js/40), avant vers le pilote en z = +.22
        boite(1.16, .09, .5, (0, -.02, -.02), bev=.012, mid=1)
        # capot arrière bas (ne monte pas dans le champ de visée)
        profil_x([(-.27, -.06), (-.30, .03), (-.275, .058), (-.22, .058), (-.19, .03)], -.6, .6, .008, 2, 0)
        # dessus du capot : tôles vissées, bandes jaune et noir aux bouts, entaille du centre
        for x0, x1, g in ((-.58, -.44, 4), (-.42, -.06, 1), (.06, .42, 1), (.44, .58, 4)):
            boite(x1 - x0, .006, .05, ((x0 + x1) / 2, .061, -.245), bev=.002, seg=1, mid=g)
            if g == 1:
                rangee_vis((x0 + .015, .064, -.262), (x1 - .015, .064, -.262), 7, (0, 1, 0), .0042)
        etiquette('VISIÈRE AVANT', TR((-.24, .0645, -.24), (-math.pi / 2, 0, 0)), .018, 'blanc')
        etiquette('NE PAS MARCHER', TR((.24, .0645, -.24), (-math.pi / 2, 0, 0)), .018, 'blanc')
        # bord avant arrondi (main courante en caoutchouc)
        cylindre((-.58, .02, .225), (.58, .02, .225), .02, 14, 0, 3)
        for x in (-.56, .56):
            cylindre((x, .02, .225), (x + (.012 if x > 0 else -.012), .02, .225), .024, 14, .002, 2)
        # flancs du tableau : joues massives qui descendent vers les consoles
        for s in (-1, 1):
            profil_x([(-.30, -.25), (-.30, .09), (-.12, .1), (.24, .05), (.24, -.25)], s * .56, s * .66, .01, 2, 0)
            rangee_vis((s * .611 if False else s * .66, .07, -.25), (s * .66, .04, .2), 5, (s, 0, 0), .005)
        # cadres des deux écrans (écrans vides : le jeu y dessine) : cadre multifonction avec touches
        for i, (x, y, z) in enumerate(ECRANS):
            W, H = ECR_L + .08, ECR_H + .07
            # fond noir sous l'écran du jeu
            boite(ECR_L + .004, .006, ECR_H + .004, (x, .034, z), bev=0, mid=9)
            # cadre : quatre côtés biseautés autour de l'écran
            e1, e2 = .04, .035
            boite(W, .022, e2, (x, .032, z - ECR_H / 2 - e2 / 2 + .002), bev=.004, mid=6)
            boite(W, .022, e2, (x, .032, z + ECR_H / 2 + e2 / 2 - .002), bev=.004, mid=6)
            boite(e1, .022, ECR_H + .002, (x - ECR_L / 2 - e1 / 2 + .002, .032, z), bev=.004, mid=6)
            boite(e1, .022, ECR_H + .002, (x + ECR_L / 2 + e1 / 2 - .002, .032, z), bev=.004, mid=6)
            # touches sous l'écran (côté pilote) et au-dessus
            for k in range(5):
                bx = x - .12 + k * .06
                boite(.03, .008, .014, (bx, .046, z + ECR_H / 2 + .018), bev=.002, seg=1, mid=1)
                boite(.03, .008, .012, (bx, .046, z - ECR_H / 2 - .017), bev=.002, seg=1, mid=1)
            # bascules sur les côtés du cadre
            for sx in (-1, 1):
                for k in range(3):
                    boite(.012, .008, .026, (x + sx * (ECR_L / 2 + .02), .046, z - .06 + k * .06), bev=.002, seg=1, mid=1)
            for sx in (-1, 1):
                for sz in (-1, 1):
                    vis((x + sx * (W / 2 - .01), .0435, z + sz * (ECR_H / 2 + .022)), (0, 1, 0), .004)
            etiquette('ÉTAT' if i == 0 else 'ARMES', TR((x, .044, z + ECR_H / 2 + .03), (-math.pi / 2, 0, 0)), .009, 'blanc')
            vide('ecran_' + ('gauche' if i == 0 else 'droit'), TR((x, y, z), (0, 0, 0)), dict(largeur=ECR_L, hauteur=ECR_H, note='rectangle de l écran du jeu, normale +y locale'))
        # colonne du centre : voyants rouge, ambre, cyan (comme js/88) et clé de contact
        boite(.075, .03, .3, (0, .035, -.01), bev=.006, mid=6)
        for k, c in enumerate(('rouges', 'ambre', 'cyan')):
            voyant((0, .05, -.08 + k * .055), (0, 1, 0), c, .011, carre=True)
        cylindre((0, .045, .11), (0, .058, .11), .011, 14, .002, 2)
        boite(.004, .006, .014, (0, .062, .11), bev=0, mid=10)
        # rangée d'interrupteurs à garde au bord avant (côté pilote)
        for k in range(8):
            x = -.35 + k * .1
            if abs(x) < .06: continue
            interrupteur(TR((x, .025, .165), (-math.pi / 2, 0, 0)), garde=True, rouge=k in (0, 7), leve=k % 3 == 1)
            voyant((x + .028, .03, .15), (0, 1, 0), 'ambre' if k % 3 == 1 else 'verts', .0045)
            etiquette(('ARMES', 'RÉSERVE', 'LUM.', 'RADIO', 'POMPE', 'RADAR', 'FREIN', 'TIR')[k], TR((x, .026, .2), (-math.pi / 2, 0, 0)), .0075, 'blanc')
        # molettes et jauges aux deux bouts
        for s in (-1, 1):
            pj = DB @ Vector((s * .48, .07, -.13))
            boite(.12, .05, .14, (s * .48, .045, -.13), bev=.008, mid=1)
            jauge(DB.inverted() @ face_pilote(pj), .045, 'aiguille_' + ('gauche' if s < 0 else 'droite'), 'BAR' if s < 0 else 'DEG C')
            molette(TR((s * .49, .025, .07), (-math.pi / 2, 0, 0)), .02, .018)
            molette(TR((s * .49, .025, .15), (-math.pi / 2, 0, 0)), .014, .014, 6)
        # grilles de haut-parleur sur le capot
        for s in (-1, 1):
            grille(TR((s * .22, .05, -.245), (-1.1, 0, 0)), .18, .045, 5, 1)
        # câbles qui sortent sous le tableau
        for s in (-1, 1):
            faisceau([(s * .3, -.07, -.1), (s * .38, -.14, .0), (s * .5, -.2, .05), (s * .58, -.24, .0)], [.012, .009], [3, 7], colliers=2)

# ============================================================== 5. Consoles de côté, socles des manettes, plancher, pédales
def consoles():
    with dans('structure', 0):
        for s in (-1, 1):
            # console basse sous le montant : dessus incliné vers le pilote
            prof = [(-1.0, -1.1), (-1.0, -.58), (-.86, -.55), (-.40, -.62), (-.40, -1.1)]
            profil_x(prof, s * .56, s * 1.3, .012, 2, 0)
            pc = Vector((s * .80, -.50, -.68)); nc = (-pc.normalized() + Vector((0, .5, 0))).normalized()
            MC = repere_face(pc, nc)
            with cadre(MC):
                boite(.46, .46, .3, (0, 0, -.15), bev=.014, mid=1)
                boite(.46, .035, .014, (0, .215, .004), bev=.004, mid=4)      # bande jaune et noir du haut
                with cadre(T(-s * .231, 0, -.15) @ R(0, -s * math.pi / 2, 0)):
                    trappe(Matrix.Identity(4), .2, .3, 0)
                    etiquette('ACCÈS FUSIBLES', T(0, .19, .001), .016, 'noir')
                plaque([(-.2, -.2), (.2, -.2), (.2, .2), (-.2, .2)], .008, T(0, 0, 0), .004, 2, 5)
                for k in range(4):
                    interrupteur(T(-.12 + k * .08, .1, .008), garde=True, rouge=(k == 0 and s < 0), leve=k == 2)
                for k in range(2):
                    jauge(T(-.08 + k * .16, -.07, .008), .035, None, 'V' if k == 0 else 'TR/MIN')
                for k in range(3):
                    voyant((.14, .0 - k * .05, .009), (0, 0, 1), ('rouges', 'ambre', 'cyan')[k], .007)
                molette(T(.14, -.15, .008), .016, .014)
                etiquette('MOTEUR' if s < 0 else 'ARMEMENT', T(0, .17, .0085), .02, 'noir')
                rangee_vis((-.185, -.185, .0085), (.185, -.185, .0085), 6, (0, 0, 1), .0045)
                rangee_vis((-.185, .185, .0085), (.185, .185, .0085), 6, (0, 0, 1), .0045)
            # cloison qui descend du tableau au plancher
            boite(.04, .6, .5, (s * .6, -.9, -.75), bev=.01, mid=1)
        # plancher : cadre autour d'une vitre (on voit les jambes du robot), caillebotis sur les bords
        for s in (-1, 1):
            boite(.42, .05, 1.3, (s * .52, -1.25, -.45), bev=.01, mid=1)
            for k in range(9):
                boite(.36, .012, .03, (s * .52, -1.218, -1.0 + k * .13), bev=.003, seg=1, mid=2)
        boite(.66, .05, .08, (0, -1.25, -1.08), bev=.01, mid=1)
        boite(.66, .05, .08, (0, -1.25, .17), bev=.01, mid=1)
        for z in (-.7, -.3):
            boite(.66, .03, .03, (0, -1.24, z), bev=.006, mid=2)
        with dans('vitre', 0):
            boite(.64, .01, 1.2, (0, -1.25, -.45), bev=0)
        # pédales (sur rail) de chaque côté
        for s in (-1, 1):
            x = s * .5
            boite(.06, .03, .3, (x, -1.215, -.78), bev=.006, mid=2)
            with cadre(TR((x, -1.17, -.8), (.65, 0, 0))):
                boite(.12, .02, .24, (0, 0, 0), bev=.006, mid=1)
                for k in range(6):
                    boite(.11, .006, .012, (0, .013, -.1 + k * .04), bev=.002, seg=1, mid=3)
            cylindre((x - .05, -1.2, -.7), (x + .05, -1.2, -.7), .015, 12, .002, 2)

def socles():
    for i, (x, y, z) in enumerate(SOCLE):
        nom = 'socle_' + ('gauche' if i == 0 else 'droit'); s = -1 if i == 0 else 1
        with dans(nom, 0):
            # accoudoir et caisson : le dessus juste sous le pivot de la manette (pivot à y = -.45)
            boite(.17, .06, .26, (x, y - .05, z + .01), bev=.012, mid=1)
            boite(.15, .012, .2, (x, y - .016, z + .005), bev=.004, seg=1, mid=0)
            boite(.13, .14, .22, (x, y - .15, z + .02), bev=.012, mid=0)
            # colonne vers le plancher
            boite(.09, .6, .12, (x, y - .5, z + .06), bev=.012, mid=1)
            # soufflet (caoutchouc à plis) autour du pivot
            for k in range(4):
                r = .042 - k * .006
                cylindre((x, y - .012 + k * .007, z), (x, y - .006 + k * .007, z), r, 18, .002, 3)
            cylindre((x, y - .014, z), (x, y - .008, z), .05, 20, .002, 2)
            for k in range(6):
                a = k / 6 * math.pi * 2
                vis((x + math.cos(a) * .046, y - .009, z + math.sin(a) * .046), (0, 1, 0), .0035)
            # petits boutons et voyant à l'avant du socle
            voyant((x + s * .05, y - .009, z - .09), (0, 1, 0), 'verts', .005)
            interrupteur(TR((x - s * .05, y - .01, z - .09), (-math.pi / 2, 0, 0)) @ Matrix.Scale(.6, 4), garde=True, rouge=True)
            etiquette('DÉPLACEMENT' if i == 0 else 'VISÉE', TR((x, y - .1, z + .131), (0, 0, 0)), .014, 'blanc')
        vide('manette_' + ('gauche' if i == 0 else 'droite'), T(x, y, z), dict(note='pivot de la manette (socle de js/40, ordi 16:9, HMX.manettes = .8)'))

# ============================================================== 6. Vitre
def vitre():
    with dans('vitre', 0):
        # grande vitre légèrement bombée, entre l'arceau, les montants et le capot du tableau
        bm = bmesh.new(); nx, ny = 12, 6; V = []
        for j in range(ny + 1):
            row = []
            for i in range(nx + 1):
                u = i / nx * 2 - 1; v = j / ny
                y = -.48 + v * (.14 + .48)
                half = .93 + (1.0 - .93) * (1 - v)          # plus large en bas
                x = u * half
                z = -1.10 - .05 * (1 - u * u)
                row.append(bm.verts.new((x, y, z)))
            V.append(row)
        for j in range(ny):
            for i in range(nx):
                bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i]))
        verser(bm, None, 0)
    vide('vitre_centre', T(0, -.17, -1.12), dict(note='centre de la grande vitre (pour les gouttes et les fissures du jeu)'))

# ============================================================== 7. Assemblage
M1, M2 = arceau()
plafond_boitiers(M1)
for s in (-1, 1): montant(s)
goussets()
tableau()
consoles()
socles()
vitre()
vide('camera_pilote', Matrix.Identity(4), dict(note='vmCam : fov 55, proche .01, loin 10, tangage par défaut -.2'))
note('géométrie décrite : %s' % ', '.join('%s %d faces' % (k, len(p.F)) for k, p in PIECES.items()))

# Faces jamais vues : la caméra est au centre de rotation de l'habitacle (hbRoot tourne autour d'elle), donc une face
# tournée dos à l'origine reste invisible quel que soit le regard. On les retire (sauf la vitre).
def objet(p):
    me = bpy.data.meshes.new(p.nom); me.from_pydata(p.V, [], p.F); me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    lay = bm.faces.layers.float.new('mid')
    for f, g, l in zip(bm.faces, p.mid, p.lisse): f[lay] = g; f.smooth = l
    if p.nom != 'vitre':
        dos = [f for f in bm.faces if f.normal.dot(f.calc_center_median()) > 1e-4]
        bmesh.ops.delete(bm, geom=dos, context='FACES')
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(me); bm.free()
    me.set_sharp_from_angle(angle=math.radians(38))
    ob = bpy.data.objects.new(p.nom, me); scene.collection.objects.link(ob)
    # aiguilles des jauges : origine sur le pivot, z local = axe de rotation (le jeu peut les faire tourner)
    piv = [M for nom, M, ex in VIDES if nom == 'pivot_' + p.nom]
    if piv:
        me.transform(piv[0].inverted()); ob.matrix_world = piv[0]
    return ob
OBJ = {k: objet(p) for k, p in PIECES.items()}
tri = {k: sum(len(pg.vertices) - 2 for pg in o.data.polygons) for k, o in OBJ.items()}
note('triangles : %d (%s)' % (sum(tri.values()), ', '.join('%s %d' % kv for kv in tri.items())))

# ============================================================== 8. Matériaux
def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple([(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c] + [1.0])
COUL = ['#4d5248', '#2b2d30', '#9a9ca0', '#151517', '#c39a22', '#8b8571', '#1c1d1f', '#6e1a12', '#8a4b16', '#050607', '#a08040', '#18191a']
RUG = [.62, .55, .32, .85, .6, .66, .5, .8, .8, .08, .35, .5]
MET = [0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0]

def mat_simple(nom, coul, rug=.5, met=0.0, emis=None, alpha=None):
    m = bpy.data.materials.new(nom); m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = coul; b.inputs['Roughness'].default_value = rug; b.inputs['Metallic'].default_value = met
    if emis is not None:
        b.inputs['Emission Color'].default_value = emis; b.inputs['Emission Strength'].default_value = 1.0
    if alpha is not None:
        b.inputs['Alpha'].default_value = alpha; m.surface_render_method = 'BLENDED'
    return m

MATS = dict(
    voyants_rouges=mat_simple('voyant_rouge', srgb('#ff2a14'), .3, 0, srgb('#ff2a14')),
    voyants_cyan=mat_simple('voyant_cyan', srgb('#30e8ff'), .3, 0, srgb('#30e8ff')),
    voyants_ambre=mat_simple('voyant_ambre', srgb('#ffa020'), .3, 0, srgb('#ffa020')),
    voyants_verts=mat_simple('voyant_vert', srgb('#2aff8a'), .3, 0, srgb('#2aff8a')),
    vitre=mat_simple('vitre', srgb('#9fb4c0'), .04, 0, None, .12),
)

if RAPIDE:
    # une matière unie par genre (pour regarder la forme vite)
    gen = [mat_simple('g%d' % g, srgb(COUL[g]), RUG[g], MET[g]) for g in range(GENRES)]
    for k, o in OBJ.items():
        if k in MATS: o.data.materials.append(MATS[k]); continue
        for g in gen: o.data.materials.append(g)
        mids = np.zeros(len(o.data.polygons), np.float32); o.data.attributes['mid'].data.foreach_get('value', mids)
        o.data.polygons.foreach_set('material_index', mids.astype(np.int32))
else:
    exec(open(os.path.join(ICI, 'habitacle_cuisson.py'), encoding='utf-8').read())

# ============================================================== 9. Export (repère de Blender, z en haut)
RX = Matrix.Rotation(math.radians(90), 4, 'X')
for o in OBJ.values():
    if o.name.startswith('aiguille_'): o.matrix_world = RX @ o.matrix_world
    else: o.data.transform(RX)
for nom, M, ex in VIDES:
    if nom.startswith('pivot_'): continue
    e = bpy.data.objects.new(nom, None); scene.collection.objects.link(e)
    e.matrix_world = RX @ M; e.empty_display_size = .05
    for k, v in ex.items(): e[k] = v
for o in list(scene.objects): o.select_set(True)
os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=SORTIE, export_format='GLB', use_selection=True,
                          export_image_format='JPEG', export_jpeg_quality=90, export_image_quality=90,
                          export_yup=True, export_apply=False, export_extras=True, export_attributes=False)
note('écrit %s (%.2f Mo)' % (SORTIE, os.path.getsize(SORTIE) / 1e6))

if APERCUS:
    exec(open(os.path.join(ICI, 'habitacle_apercus.py'), encoding='utf-8').read())
note('fini')
