# Titan (boss géant du mode robot) pour Dernier toit, bâti par script avec Blender (module bpy).
# Lancer :  <python avec bpy et scikit-image> outils/blender/titan.py [--apercus DOSSIER] [--rapide]
#   --rapide : forme seulement (grille grossière, pas de cuisson, pas d'export), aperçus du maillage avec son matériau source.
# Écrit modeles/titan.glb : corps (chair, plaies qui luisent, cœur), squelette de 18 os, poids de peau,
# 5 animations (marche, frappe, rugit, touche, mort), couronne en objet séparé, repère « coeur ».
# Méthode : champ de distance (SDF) en numpy, surface par marching cubes (scikit-image) dans une bande autour de la surface,
# maillage fin pour la cuisson, maillage léger décimé pour le jeu, textures 2048 cuites avec Cycles (un seul fil).
# Repère Blender : Z en haut, le Titan regarde vers -Y (donc +Z dans Three.js), son côté droit est en -X. Mètres, pieds à z = 0.
import sys, os, time, math
import numpy as np
import bpy, bmesh
from mathutils import Matrix, Vector
from skimage.measure import marching_cubes
from scipy.ndimage import map_coordinates

T0 = time.time()
ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.normpath(os.path.join(ICI, '..', '..'))
SORTIE = os.path.join(DEPOT, 'modeles', 'titan.glb')
ARGS = sys.argv[1:]
APERCUS = ARGS[ARGS.index('--apercus') + 1] if '--apercus' in ARGS else None
RAPIDE = '--rapide' in ARGS
VOX_G = 0.08                       # grille grossière (placement, bande)
VOX = 0.06 if RAPIDE else 0.03     # grille fine
TRIS_CORPS = 21500
TEX = 2048
gen = np.random.default_rng(11)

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

def capsule(P, a, b, ra, rb):
    a = np.asarray(a, np.float32); b = np.asarray(b, np.float32)
    ba = b - a; L2 = float(ba @ ba)
    t = np.clip(((P - a) @ ba) / L2, 0, 1)
    d = P - (a + t[:, None] * ba)
    return np.sqrt((d * d).sum(1)) - (ra + (rb - ra) * t)

def ellip(P, c, r, R=None):
    q = P - np.asarray(c, np.float32)
    if R is not None: q = q @ R
    q = q / np.asarray(r, np.float32)
    k0 = np.linalg.norm(q, axis=1)
    k1 = np.linalg.norm(q / np.asarray(r, np.float32), axis=1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)

def rbox(P, c, h, r, R=None):
    q = P - np.asarray(c, np.float32)
    if R is not None: q = q @ R
    q = np.abs(q) - (np.asarray(h, np.float32) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r

def cone_pointe(P, a, b, ra):
    """Cône pointu de a (rayon ra) vers b (pointe)."""
    return capsule(P, a, b, ra, 0.004)

# bruit de valeurs 3D, vectorisé
PERM = np.concatenate([gen.permutation(256)] * 2).astype(np.int32)
VAL = gen.random(256).astype(np.float32)
def bruit(P, f):
    Q = P.astype(np.float32) * f + 37.0
    I = np.floor(Q).astype(np.int32); F = Q - I
    U = F * F * (3 - 2 * F)
    I &= 255
    def h(dx, dy, dz):
        return VAL[PERM[PERM[PERM[I[:, 0] + dx] + I[:, 1] + dy] + I[:, 2] + dz]]
    x0 = h(0, 0, 0) + U[:, 0] * (h(1, 0, 0) - h(0, 0, 0))
    x1 = h(0, 1, 0) + U[:, 0] * (h(1, 1, 0) - h(0, 1, 0))
    x2 = h(0, 0, 1) + U[:, 0] * (h(1, 0, 1) - h(0, 0, 1))
    x3 = h(0, 1, 1) + U[:, 0] * (h(1, 1, 1) - h(0, 1, 1))
    y0 = x0 + U[:, 1] * (x1 - x0); y1 = x2 + U[:, 1] * (x3 - x2)
    return y0 + U[:, 2] * (y1 - y0)

def fbm(P, f, oct=3):
    s = 0.0; a = 0.5; tot = 0.0
    for o in range(oct):
        s = s + a * bruit(P, f * (2.03 ** o)); tot += a; a *= 0.5
    return s / tot

# ---------------------------------------------------------------- squelette au repos (m)
OS = [  # nom, tête, queue, parent
    ('bassin',      (0, 0.05, 3.55),     (0, 0.0, 4.45),     None),
    ('colonne',     (0, 0.0, 4.45),      (0, -0.2, 5.85),    'bassin'),
    ('torse',       (0, -0.2, 5.85),     (0, -0.25, 7.25),   'colonne'),
    ('tete',        (0, -0.85, 7.45),    (0, -1.35, 8.30),   'torse'),
    ('machoire',    (0, -1.05, 7.62),    (0, -1.85, 7.15),   'tete'),
    ('bras_G',      (2.0, -0.2, 7.25),   (2.45, -0.55, 5.2), 'torse'),
    ('avantbras_G', (2.45, -0.55, 5.2),  (2.5, -0.95, 3.5),  'bras_G'),
    ('main_G',      (2.5, -0.95, 3.5),   (2.55, -1.1, 2.75), 'avantbras_G'),
    ('bras_D',      (-2.15, -0.2, 7.2),  (-2.8, -0.6, 5.0),  'torse'),
    ('avantbras_D', (-2.8, -0.6, 5.0),   (-2.9, -1.0, 3.2),  'bras_D'),
    ('main_D',      (-2.9, -1.0, 3.2),   (-2.95, -1.15, 1.9), 'avantbras_D'),
    ('cuisse_G',    (0.85, 0.05, 3.5),   (1.05, -0.35, 2.0), 'bassin'),
    ('tibia_G',     (1.05, -0.35, 2.0),  (1.1, 0.0, 0.55),   'cuisse_G'),
    ('pied_G',      (1.1, 0.0, 0.55),    (1.15, -0.85, 0.18), 'tibia_G'),
    ('cuisse_D',    (-0.85, 0.05, 3.5),  (-1.05, -0.35, 2.0), 'bassin'),
    ('tibia_D',     (-1.05, -0.35, 2.0), (-1.1, 0.0, 0.55),  'cuisse_D'),
    ('pied_D',      (-1.1, 0.0, 0.55),   (-1.15, -0.85, 0.18), 'tibia_D'),
]
NOMS = [o[0] for o in OS]
OSD = {o[0]: o for o in OS}
BI = {n: i for i, n in enumerate(NOMS)}
J = {n: np.array(OSD[n][1], float) for n in NOMS}
Q_ = {n: np.array(OSD[n][2], float) for n in NOMS}
H = np.array((0, -1.42, 7.6))    # centre du crâne

# ---------------------------------------------------------------- primitives de chair (forme de base)
# chaque primitive : (fonction, centre de tri, rayon de tri, douceur k, os)
CHAIR = []
def ch(fn, c, R, k, os_):
    CHAIR.append((fn, np.asarray(c, np.float32), float(R), k, os_))

def membre(a, b, ra, rb, k, os_):
    a = np.asarray(a, float); b = np.asarray(b, float)
    ch(lambda P, a=a, b=b: capsule(P, a, b, ra, rb), (a + b) / 2, np.linalg.norm(b - a) / 2 + max(ra, rb), k, os_)

def masse(c, r, k, os_, R=None):
    ch(lambda P, c=c, r=r, R=R: ellip(P, c, r, R), c, max(r), k, os_)

# bassin et ventre
masse((0, 0.1, 3.75), (1.2, 0.85, 0.75), 0.3, 'bassin')
masse((0.55, 0.55, 3.55), (0.6, 0.55, 0.6), 0.25, 'bassin')            # fesses
masse((-0.55, 0.55, 3.55), (0.6, 0.55, 0.6), 0.25, 'bassin')
masse((0, -0.55, 4.55), (1.25, 1.0, 1.05), 0.4, 'colonne')              # bedaine boursouflée
masse((0.25, -0.95, 4.2), (0.7, 0.6, 0.55), 0.3, 'colonne')             # bourrelet qui pend
masse((0, 0.35, 4.9), (1.1, 0.7, 1.0), 0.4, 'colonne')                  # bas du dos
# torse énorme
masse((0, -0.4, 6.25), (1.55, 1.0, 1.05), 0.4, 'torse')                 # poitrine
masse((0.75, -0.95, 6.45), (0.75, 0.45, 0.6), 0.3, 'torse')             # pectoraux
masse((-0.8, -0.95, 6.45), (0.8, 0.5, 0.62), 0.3, 'torse')
masse((0, 0.45, 6.4), (1.55, 0.85, 1.3), 0.45, 'torse')                 # dos et dorsaux
masse((0, 0.3, 7.6), (1.55, 0.95, 0.85), 0.5, 'torse')                  # bosse des trapèzes
masse((0.15, 0.5, 8.1), (1.0, 0.65, 0.5), 0.45, 'torse')                # bosse qui dépasse la tête
masse((0.9, 0.05, 7.55), (0.75, 0.65, 0.4), 0.35, 'torse', rot((0, 1, 0), -25))   # trapèzes en pente vers les épaules
masse((-0.95, 0.05, 7.6), (0.8, 0.68, 0.42), 0.35, 'torse', rot((0, 1, 0), 25))
masse((0, -0.75, 7.05), (0.75, 0.55, 0.5), 0.35, 'torse')               # gorge, sous la mâchoire
# épaules (deltoïdes) : la droite plus grosse
masse((1.95, -0.2, 7.45), (0.85, 0.85, 0.85), 0.5, 'bras_G', rot((0, 1, 0), -20))
masse((-2.2, -0.15, 7.5), (1.05, 1.0, 1.05), 0.55, 'bras_D', rot((0, 1, 0), 20))
# bras gauche (normal)
membre(J['bras_G'], J['avantbras_G'], 0.55, 0.43, 0.25, 'bras_G')
masse((2.3, -0.75, 6.0), (0.45, 0.42, 0.75), 0.25, 'bras_G', rot((1, 0, 0), -10))   # biceps
membre(J['avantbras_G'], J['main_G'], 0.47, 0.27, 0.15, 'avantbras_G')
masse(J['avantbras_G'] + (0.05, 0.25, 0.05), (0.3, 0.28, 0.3), 0.15, 'avantbras_G')   # coude
masse((2.5, -0.65, 4.65), (0.5, 0.45, 0.65), 0.18, 'avantbras_G')
# main gauche : paume et doigts recourbés, griffes
masse((2.55, -1.05, 3.05), (0.38, 0.4, 0.5), 0.15, 'main_G')
for i, dx in enumerate((-0.17, -0.05, 0.07, 0.19)):
    b0 = np.array((2.55 + dx * 0.9, -1.25, 2.78)); b1 = b0 + (0.02 * i - 0.03, -0.18, -0.38); b2 = b1 + (0, 0.15, -0.25)
    membre(b0, b1, 0.12, 0.1, 0.06, 'main_G'); membre(b1, b2, 0.1, 0.08, 0.04, 'main_G')
membre((2.3, -1.15, 3.1), (2.2, -1.42, 2.8), 0.12, 0.09, 0.08, 'main_G')    # pouce
# bras droit (énorme), avant-bras soudé à la massue
membre(J['bras_D'], J['avantbras_D'], 0.78, 0.62, 0.3, 'bras_D')
masse((-2.55, -0.85, 6.0), (0.7, 0.6, 0.95), 0.3, 'bras_D', rot((1, 0, 0), -12))
masse((-3.0, 0.1, 5.9), (0.55, 0.55, 0.85), 0.3, 'bras_D')                   # triceps
membre(J['avantbras_D'], J['main_D'], 0.72, 0.62, 0.25, 'avantbras_D')
masse((-2.9, -0.7, 4.2), (0.75, 0.7, 0.9), 0.3, 'avantbras_D')
CLUB = np.array((-3.0, -1.2, 1.95))
masse(CLUB + (0, 0.1, 0.4), (0.85, 0.8, 0.8), 0.4, 'main_D')               # chair qui avale les gravats
# jambes courtes et massives
for s, n in ((1, 'G'), (-1, 'D')):
    membre(J['cuisse_' + n], J['tibia_' + n], 0.72, 0.52, 0.3, 'cuisse_' + n)
    masse((s * 1.05, -0.35, 2.85), (0.62, 0.6, 0.85), 0.3, 'cuisse_' + n)      # quadriceps
    membre(J['tibia_' + n], J['pied_' + n], 0.5, 0.36, 0.2, 'tibia_' + n)
    masse((s * 1.1, 0.2, 1.45), (0.5, 0.48, 0.7), 0.25, 'tibia_' + n)          # mollet
    masse((s * 1.12, -0.35, 0.28), (0.55, 0.85, 0.3), 0.2, 'pied_' + n)       # pied large et plat
    for i in range(4):
        tx = s * (1.12 + (i - 1.5) * 0.24)
        membre((tx, -0.75, 0.25), (tx * 1.01, -1.12, 0.14), 0.15, 0.13, 0.08, 'pied_' + n)
# tête petite, enfoncée entre les épaules
masse(H, (0.5, 0.56, 0.5), 0.25, 'tete')                                     # crâne
for s in (1, -1):                                                           # arcades en colère, plus basses au milieu
    masse(H + (s * 0.2, -0.44, 0.1), (0.27, 0.17, 0.12), 0.1, 'tete', rot((0, 1, 0), s * 20))
masse(H + (0, -0.6, -0.08), (0.13, 0.12, 0.13), 0.08, 'tete')               # nez écrasé
masse(H + (0, -0.36, -0.2), (0.4, 0.32, 0.2), 0.15, 'tete')                  # mâchoire du haut
masse(H + (0.3, -0.38, -0.05), (0.15, 0.15, 0.13), 0.1, 'tete')              # pommettes
masse(H + (-0.3, -0.38, -0.05), (0.15, 0.15, 0.13), 0.1, 'tete')
# mâchoire du bas : lourde, en avant
for s in (1, -1):
    membre(H + (s * 0.42, -0.15, -0.18), H + (s * 0.26, -0.64, -0.48), 0.19, 0.17, 0.1, 'machoire')
masse(H + (0, -0.64, -0.5), (0.38, 0.22, 0.18), 0.12, 'machoire')

def chair_base(P, complet=False):
    """Union douce des primitives de chair. complet : rend aussi la distance par os."""
    d = np.full(len(P), 10.0, np.float32)
    parOs = np.full((len(P), len(NOMS)), 10.0, np.float32) if complet else None
    for fn, c, R, k, os_ in CHAIR:
        m = ((P - c) ** 2).sum(1) < (R + k + 0.6) ** 2
        if not m.any(): continue
        di = np.full(len(P), 10.0, np.float32); di[m] = fn(P[m])
        d = smin(d, di, k)
        if complet:
            j = BI[os_]; parOs[:, j] = np.minimum(parOs[:, j], di)
    d = smax(d, -P[:, 2], 0.05)               # semelles à plat sur le sol
    return d, parOs

# ---------------------------------------------------------------- 1. surface grossière pour placer les détails
def grille(lo, hi, vox):
    n = ((hi - lo) / vox).astype(int) + 2
    ax = [lo[i] + vox * np.arange(n[i]) for i in range(3)]
    return n, ax

LO = np.array([-4.3, -2.6, -0.1], np.float32); HI = np.array([3.4, 1.8, 9.0], np.float32)

def evaluer(fn, lo, hi, vox):
    n, ax = grille(lo, hi, vox)
    vol = np.empty(n, np.float32)
    YY, ZZ = np.meshgrid(ax[1], ax[2], indexing='ij')
    for i, xv in enumerate(ax[0]):
        P = np.stack([np.full(YY.size, xv, np.float32), YY.ravel().astype(np.float32), ZZ.ravel().astype(np.float32)], 1)
        vol[i] = fn(P).reshape(n[1], n[2])
    return vol

note('surface grossière')
volb = evaluer(lambda P: chair_base(P)[0], LO, HI, VOX_G)
Vg, Fg, _, _ = marching_cubes(volb, 0.0, spacing=(VOX_G,) * 3); Vg = (Vg + LO).astype(np.float32)
def gradient(fn, P, e=0.02):
    g = np.zeros_like(P)
    for i in range(3):
        dP = np.zeros(3, np.float32); dP[i] = e
        g[:, i] = fn(P + dP) - fn(P - dP)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
Ng = gradient(lambda P: chair_base(P)[0], Vg)
note('surface grossière : %d sommets' % len(Vg))

def surface_pres(T, dir_=None):
    """Point de la surface de base le plus proche de T (et dont la normale va dans le sens de dir_)."""
    d = np.linalg.norm(Vg - np.asarray(T, np.float32), axis=1)
    if dir_ is not None: d = d + 2.0 * (1 - Ng @ nrm(dir_).astype(np.float32))
    i = int(np.argmin(d)); return Vg[i].astype(float), Ng[i].astype(float)

def os_pres(p):
    _, po = chair_base(np.asarray(p, np.float32)[None], True)
    return NOMS[int(np.argmin(po[0]))]

def repere(n, spin=0.0):
    a = np.cross(n, (0, 0, 1.0))
    if np.linalg.norm(a) < 0.2: a = np.cross(n, (1.0, 0, 0))
    a = nrm(a); b = np.cross(n, a)
    R = rot(n, spin) @ np.stack([a, b, n], 1)
    return R   # colonnes : axe a, axe b, normale

# ---------------------------------------------------------------- 2. détails placés sur la surface
DUR = []      # plaques et gravats : (centre, demi-tailles, rayon de coin, R, genre, os)
def plaque(T, dir_, h, genre, spin=0.0, enfonce=0.5, r=0.04):
    p, n = surface_pres(T, dir_)
    R = repere(n, spin)
    c = p - n * h[2] * (2 * enfonce - 1)
    DUR.append((c, np.array(h, float), r, R, genre, os_pres(p)))
    return p, n

ANCRES = []   # pour les barres d'armature : (point, normale, os)
def ancre(p, n): ANCRES.append((np.array(p), np.array(n), os_pres(p)))
for args in [((2.55, -0.2, 7.9), (1, 0, 0.7), (0.5, 0.42, 0.12), 'beton', 20, 0.55),        # dalle sur l'épaule gauche
             ((-2.85, -0.1, 7.95), (-1, 0, 0.6), (0.62, 0.5, 0.14), 'beton', -15, 0.55),    # dalle sur la grosse épaule
             ((0.25, 1.25, 6.5), (0, 1, 0.2), (0.75, 0.62, 0.12), 'beton', 8),       # grande dalle dans le dos
             ((-0.75, -1.45, 6.15), (-0.2, -1, 0), (0.42, 0.5, 0.1), 'beton', 12),    # poitrine, côté droit
             ((1.15, -0.9, 2.75), (0.3, -1, 0), (0.33, 0.42, 0.09), 'beton', -5),     # cuisse gauche
             ((-2.95, -1.25, 4.1), (-0.3, -1, 0), (0.42, 0.55, 0.05), 'fer', 30),     # tôle sur l'avant-bras droit
             ((1.15, -0.55, 1.15), (0, -1, 0), (0.24, 0.36, 0.045), 'fer', 0),       # tôle sur le tibia gauche
             ((0.65, -1.5, 4.5), (0.4, -1, -0.2), (0.36, 0.3, 0.045), 'fer', 18),    # plaque boulonnée sur la bedaine
             ((-1.25, 0.9, 4.3), (-0.4, 1, 0), (0.42, 0.38, 0.1), 'beton', 40),      # bas du dos
             ((-1.1, -0.9, 2.6), (-0.3, -1, 0), (0.3, 0.3, 0.045), 'fer', -20)]:     # cuisse droite
    p, n = plaque(*args)
    if args[3] == 'beton' or gen.random() < 0.5: ancre(p, n)

# massue de gravats autour de la main droite
for i in range(22):
    u = nrm(gen.normal(size=3)); u[2] *= 0.85
    c = CLUB + u * gen.uniform(0.45, 0.95)
    h = gen.uniform(0.25, 0.5, 3)
    R = rot(nrm(gen.normal(size=3)), gen.uniform(0, 180))
    DUR.append((c, h, gen.uniform(0.02, 0.06), R, 'beton' if i % 5 else 'fer', 'main_D'))
for k in range(5):
    u = nrm(gen.normal(size=3) + (0, -0.3, -0.2)); ANCRES.append((CLUB + u * 0.95, u, 'main_D'))
# bosse du dos : bouquet de barres qui sortent
for k in range(6):
    p, n = surface_pres((gen.uniform(-0.9, 0.9), gen.uniform(0.5, 1.0), gen.uniform(7.7, 8.3)), (0, 0.6, 1))
    ANCRES.append((p, nrm(n + (0, 0.5, 0.6)), 'torse'))

def dur_dist(P, genre=None):
    d = np.full(len(P), 10.0, np.float32)
    for c, h, r, R, g, _ in DUR:
        if genre and g != genre: continue
        m = ((P - c) ** 2).sum(1) < (np.linalg.norm(h) + 0.3) ** 2
        if not m.any(): continue
        di = np.full(len(P), 10.0, np.float32); di[m] = rbox(P[m], c, h, r, R)
        d = np.minimum(d, di)
    return d

# plaies : entailles carvées dans la chair, qui luisent au fond
PLAIES = []
for T, dir_, L in [((2.45, -0.9, 6.2), (0.3, -1, 0), 0.5), ((-0.75, -1.4, 4.4), (-0.3, -1, -0.2), 0.55),
                   ((-1.2, -0.6, 2.4), (-0.6, -1, 0), 0.45), ((0.8, 1.1, 5.6), (0.5, 1, 0), 0.6),
                   ((-2.3, -0.9, 7.6), (-0.3, -1, 0.5), 0.45), ((2.6, -0.95, 4.4), (0.2, -1, 0), 0.4),
                   ((0.7, -1.05, 7.1), (0.4, -1, 0.3), 0.32), ((1.3, 0.55, 1.4), (0.3, 1, 0), 0.38),
                   ((-1.4, -0.9, 6.7), (-0.4, -1, 0), 0.35), ((-0.4, 0.95, 4.0), (0, 1, -0.2), 0.42)]:
    p, n = surface_pres(T, dir_)
    t = nrm(np.cross(n, nrm(gen.normal(size=3))))
    R = np.stack([t, np.cross(n, t), n], 1)
    PLAIES.append((p + n * 0.03, np.array((L, 0.06, 0.18)), R))
# cœur : cavité dans la poitrine, cœur lumineux derrière des côtes
pc, nc = surface_pres((0, -1.6, 6.0), (0, -1, 0))
COEUR = pc - nc * 0.25
CAVITE = (pc + nc * 0.02, np.array((0.46, 0.55, 0.36)))
COTES = []
for dz in (-0.33, -0.11, 0.11, 0.33):
    a = pc + (0.5, 0.05, dz); m_ = pc + (0, -0.06, dz + 0.02); b = pc + (-0.5, 0.05, dz)
    COTES += [(a, m_), (m_, b)]
# pustules
PUST = []
ok = (Vg[:, 2] > 1.0) & (np.linalg.norm(Vg - H, axis=1) > 0.9) & (np.linalg.norm(Vg - CLUB, axis=1) > 1.2)
cand = np.nonzero(ok)[0]
for i in gen.choice(cand, 70, replace=False):
    r = gen.uniform(0.05, 0.15)
    PUST.append((Vg[i] + Ng[i] * r * 0.15, r, gen.random() < 0.18))
# yeux et dents
YEUX = [H + (s * 0.19, -0.46, 0.0) for s in (1, -1)]
DENTS = []
for i in range(7):          # dents du haut : vers le bas, en arc
    a = (i - 3) / 3.0
    b = H + (a * 0.25, -0.62 + abs(a) * 0.1, -0.33)
    DENTS.append((b + (0, 0, 0.08), b + (0, -0.02, -0.07), 0.04, 'tete'))
for i in range(6):          # dents du bas : vers le haut, deux crocs
    a = (i - 2.5) / 2.5
    b = H + (a * 0.27, -0.72 + abs(a) * 0.12, -0.42)
    L = 0.2 if abs(a) > 0.9 else 0.08
    DENTS.append((b - (0, 0, 0.06), b + (0, -0.03, L), 0.045 if L > 0.1 else 0.035, 'machoire'))

# plis de graisse et de muscles : disques minces, creusés seulement près de la surface
PLIS = [((0, -0.7, 4.0), (1.4, 1.2, 0.045), rot((1, 0, 0), -12)),       # sous la bedaine
        ((0, -0.8, 5.25), (1.4, 1.2, 0.04), rot((1, 0, 0), 10)),        # sous les pectoraux
        ((0, -1.3, 6.2), (0.035, 0.5, 0.55), None),                     # entre les pectoraux
        ((0, 0.9, 5.4), (0.03, 0.6, 1.4), None),                        # colonne dans le dos
        ((2.3, -0.6, 5.35), (0.6, 0.6, 0.04), None),                    # pli du coude
        ((-2.85, -0.65, 5.1), (0.8, 0.8, 0.045), None)]

def blessures(P):
    d = np.full(len(P), 10.0, np.float32)
    for c, r, R in PLAIES:
        m = ((P - c) ** 2).sum(1) < (r.max() + 0.3) ** 2
        if m.any():
            di = np.full(len(P), 10.0, np.float32); di[m] = ellip(P[m], c, r, R); d = np.minimum(d, di)
    return d

# ---------------------------------------------------------------- 3. champ complet
def champ(P, complet=False):
    P = P.astype(np.float32)
    base, parOs = chair_base(P, complet)
    # chair boursouflée : grosses bosses et plis
    chair = base - 0.12 * (fbm(P, 0.9, 3) - 0.5) - 0.06 * (fbm(P, 2.2, 2) - 0.5)
    for c, r, Rp in PLIS:
        g_ = smax(ellip(P, c, r, Rp), -(base + 0.09), 0.03)
        chair = smax(chair, -g_, 0.05)
    for c, r, glow in PUST:
        m = ((P - c) ** 2).sum(1) < (r + 0.2) ** 2
        if m.any():
            di = np.full(len(P), 10.0, np.float32); di[m] = np.linalg.norm(P[m] - c, axis=1) - r
            chair = smin(chair, di, 0.06)
    # plaques et gravats : la chair remonte sur leurs bords
    dur = dur_dist(P)
    dur = dur + 0.018 * (bruit(P, 7.0) - 0.5)
    chair = smin(chair, dur + 0.05, 0.14)
    # entailles et cavité du cœur
    bl = blessures(P)
    chair = smax(chair, -bl, 0.04)
    cav = ellip(P, CAVITE[0], CAVITE[1])
    chair = smax(chair, -cav, 0.06)
    # bouche : fente entre les deux mâchoires ; orbites
    fente = rbox(P, H + (0, -0.55, -0.335), (0.3, 0.3, 0.035), 0.03)
    chair = smax(chair, -fente, 0.03)
    for e in YEUX: chair = smax(chair, -(np.linalg.norm(P - e, axis=1) - 0.1), 0.04)
    for s in (1, -1): chair = smax(chair, -(np.linalg.norm(P - (H + (s * 0.055, -0.7, -0.13)), axis=1) - 0.035), 0.02)   # narines
    # os : côtes, dents, griffes
    osd = np.full(len(P), 10.0, np.float32)
    for a, b in COTES: osd = smin(osd, capsule(P, a, b, 0.06, 0.06), 0.03)
    for a, b, r, _ in DENTS: osd = np.minimum(osd, cone_pointe(P, a, b, r))
    for i, dx in enumerate((-0.17, -0.05, 0.07, 0.19)):
        b0 = np.array((2.55 + dx * 0.9, -1.25, 2.78)); b1 = b0 + (0.02 * i - 0.03, -0.18, -0.38); b2 = b1 + (0, 0.15, -0.25)
        osd = np.minimum(osd, cone_pointe(P, b2 - nrm(b2 - b1) * 0.04, b2 + nrm(b2 - b1) * 0.14, 0.06))
    coeur = np.linalg.norm(P - COEUR, axis=1) - 0.27
    coeur = coeur - 0.03 * (bruit(P, 9.0) - 0.5)
    yeux = np.minimum(*[np.linalg.norm(P - e, axis=1) - 0.05 for e in YEUX])
    tout = np.minimum(np.minimum(chair, dur), np.minimum(osd, np.minimum(coeur, yeux)))
    tout = smax(tout, -P[:, 2], 0.02)
    if not complet:
        return tout
    # ----- informations pour la texture, les matériaux et les poids
    pust_glow = np.zeros(len(P), np.float32)
    for c, r, glow in PUST:
        if glow: pust_glow = np.maximum(pust_glow, sstep(r + 0.05, r * 0.3, np.linalg.norm(P - c, axis=1)))
    plaie = np.maximum(sstep(0.015, -0.03, bl), sstep(0.04, 0.0, yeux)) * (chair <= dur + 0.01)
    plaie = np.maximum(plaie, 0.7 * pust_glow)
    sang = np.maximum(sstep(0.22, 0.0, bl), sstep(0.25, 0.0, cav))
    sang = np.maximum(sang, sstep(0.12, 0.0, dur - 0.05) * 0.6)    # chair à vif autour des plaques
    beton = (dur_dist(P, 'beton') <= np.minimum(chair, osd) + 0.005).astype(np.float32)
    fer = (dur_dist(P, 'fer') <= np.minimum(chair, osd) + 0.005).astype(np.float32)
    osm = (osd <= np.minimum(chair, dur) + 0.005).astype(np.float32)
    co = (coeur <= np.minimum(chair, osd) + 0.01).astype(np.float32)
    # os pour les poids : distances par os, les détails durs suivent leur os
    for c, h, r, R, g, os_ in DUR:
        j = BI[os_]; parOs[:, j] = np.minimum(parOs[:, j], rbox(P, c, h, r, R))
    for a, b, r, os_ in DENTS:
        j = BI[os_]; parOs[:, j] = np.minimum(parOs[:, j], cone_pointe(P, a, b, r) - 0.02)
    j = BI['torse']; parOs[:, j] = np.minimum(parOs[:, j], np.minimum(coeur, cav))
    return dict(tout=tout, plaie=plaie, sang=sang, beton=beton, fer=fer, os=osm, coeur=co, parOs=parOs)

# ---------------------------------------------------------------- 4. surface fine (bande autour de la surface)
note('champ grossier')
volg = evaluer(champ, LO, HI, VOX_G)
nf, axf = grille(LO, HI, VOX)
note('champ fin %dx%dx%d dans la bande' % tuple(nf))
vol = np.empty(nf, np.float32)
YY, ZZ = np.meshgrid(axf[1], axf[2], indexing='ij')
n_eval = 0
for i, xv in enumerate(axf[0]):
    gx = (xv - LO[0]) / VOX_G
    gy = (YY.ravel() - LO[1]) / VOX_G; gz = (ZZ.ravel() - LO[2]) / VOX_G
    est = map_coordinates(volg, [np.full(gy.shape, gx), gy, gz], order=1, mode='nearest').astype(np.float32)
    m = np.abs(est) < 0.22
    if m.any():
        P = np.stack([np.full(int(m.sum()), xv, np.float32), YY.ravel()[m].astype(np.float32), ZZ.ravel()[m].astype(np.float32)], 1)
        est[m] = champ(P); n_eval += int(m.sum())
    vol[i] = est.reshape(nf[1], nf[2])
note('points évalués : %.1f M' % (n_eval / 1e6))
V, F, _, _ = marching_cubes(vol, 0.0, spacing=(VOX,) * 3)
V = (V + LO).astype(np.float32)
del vol
note('surface fine : %d sommets, %d triangles' % (len(V), len(F)))

# barres d'armature : tubes en numpy (fins pour la cuisson, légers pour le jeu)
def chemin_barre(p, n, os_):
    L1 = gen.uniform(0.35, 0.8); L2 = gen.uniform(0.25, 0.6)
    tord = nrm(np.cross(n, nrm(gen.normal(size=3))))
    p0 = p - n * 0.3; p1 = p + n * L1; p2 = p1 + nrm(n * 0.5 + tord) * L2
    if gen.random() < 0.4: p2 = p1 + nrm(n * 0.8 + tord * 0.3) * L2 * 0.6
    return [p0, p1, p2], os_
BARRES = [chemin_barre(*a) for a in ANCRES]

def tube(pts, r, cotes, sub):
    pts = [np.asarray(p, float) for p in pts]
    # chemin adouci (coin arrondi)
    path = []
    for k in range(len(pts) - 1):
        for u in np.linspace(0, 1, sub, endpoint=False): path.append(pts[k] * (1 - u) + pts[k + 1] * u)
    path.append(pts[-1]); path = np.array(path)
    if len(pts) > 2:
        for _ in range(3): path[1:-1] = 0.5 * path[1:-1] + 0.25 * (path[:-2] + path[2:])
    Vt = []; Ft = []
    t0 = nrm(path[1] - path[0]); a = nrm(np.cross(t0, (0.3, 0.5, 0.8)))
    for i, c in enumerate(path):
        t = nrm(path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)])
        a = nrm(a - t * (a @ t)); b = np.cross(t, a)
        for j in range(cotes):
            ang = 2 * math.pi * j / cotes
            Vt.append(c + r * (math.cos(ang) * a + math.sin(ang) * b))
    for i in range(len(path) - 1):
        for j in range(cotes):
            a0 = i * cotes + j; a1 = i * cotes + (j + 1) % cotes
            Ft += [(a0, a1, a1 + cotes), (a0, a1 + cotes, a0 + cotes)]
    # bout coupé : bouchon
    cbase = len(Vt); Vt.append(path[-1])
    for j in range(cotes):
        Ft.append(((len(path) - 1) * cotes + j, (len(path) - 1) * cotes + (j + 1) % cotes, cbase))
    return np.array(Vt, np.float32), np.array(Ft, np.int32)

def barres(cotes, sub):
    VV, FF, OO = [], [], []; off = 0
    for pts, os_ in BARRES:
        v, f = tube(pts, 0.042, cotes, sub)
        VV.append(v); FF.append(f + off); OO += [os_] * len(v); off += len(v)
    return np.concatenate(VV), np.concatenate(FF), OO

# ---------------------------------------------------------------- scène Blender
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1

def objet_maillage(nom, V, F):
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', np.asarray(V, np.float32).ravel())
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype=np.int32))
    me.update(calc_edges=True); me.validate()
    ob = bpy.data.objects.new(nom, me); scene.collection.objects.link(ob)
    return ob

def actif(ob):
    for o in list(bpy.context.selected_objects): o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)

def coords(ob):
    a = np.empty(len(ob.data.vertices) * 3, np.float32); ob.data.vertices.foreach_get('co', a); return a.reshape(-1, 3)

corps_fin = objet_maillage('corps_fin', V, F)
actif(corps_fin)
bm = bmesh.new(); bm.from_mesh(corps_fin.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(corps_fin.data); bm.free()
m = corps_fin.modifiers.new('lisse', 'SMOOTH'); m.factor = 0.5; m.iterations = 2
bpy.ops.object.modifier_apply(modifier='lisse')
for p in corps_fin.data.polygons: p.use_smooth = True

# maillage fin complet (corps + barres fines) avec ses attributs
Vb_f, Fb_f, _ = barres(12, 8)
Vc = coords(corps_fin)
Fc = np.empty(len(corps_fin.data.polygons) * 3, np.int32); corps_fin.data.polygons.foreach_get('vertices', Fc); Fc = Fc.reshape(-1, 3)
haut = objet_maillage('titan_fin', np.concatenate([Vc, Vb_f]), np.concatenate([Fc, Fb_f + len(Vc)]))
for p in haut.data.polygons: p.use_smooth = True
nC = len(Vc)
note('attributs du maillage fin')
Ch = champ(Vc, True)
for nom in ('plaie', 'sang', 'beton', 'fer', 'os', 'coeur'):
    val = np.concatenate([Ch[nom], np.full(len(Vb_f), 1.0 if nom == 'fer' else 0.0, np.float32)])
    a = haut.data.attributes.new(nom, 'FLOAT', 'POINT'); a.data.foreach_set('value', val.astype(np.float32))
a = haut.data.attributes.new('barre', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.concatenate([np.zeros(nC), np.ones(len(Vb_f))]).astype(np.float32))

# ---------------------------------------------------------------- matériau source (pour la cuisson et les aperçus rapides)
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
    def voronoi(self, vec, echelle):
        nd = self.n.new('ShaderNodeTexVoronoi'); nd.feature = 'DISTANCE_TO_EDGE'; self._in(nd.inputs['Vector'], vec)
        nd.inputs['Scale'].default_value = echelle
        return nd.outputs['Distance']

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple([(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c] + [1.0])

LUEUR = srgb('#ffa02a')
src = bpy.data.materials.new('source')
N = Noeuds(src)
geo = N.n.new('ShaderNodeNewGeometry'); Pm = geo.outputs['Position']
Pl = N.attr('plaie'); Sg = N.attr('sang'); Bt = N.attr('beton'); Fe = N.attr('fer'); Os = N.attr('os'); Co = N.attr('coeur'); Ba = N.attr('barre')
beton = N.lisse(Bt, 0.3, 0.7); fer = N.lisse(Fe, 0.3, 0.7); osm = N.lisse(Os, 0.3, 0.7); coeur = N.lisse(Co, 0.3, 0.7)
dur_ = N.m('MAXIMUM', N.m('MAXIMUM', beton, fer), N.m('MAXIMUM', osm, coeur))
chair = N.m('SUBTRACT', 1.0, dur_)
n_grand = N.bruit(Pm, 0.7, 3, 0.5)
n_moyen = N.bruit(Pm, 2.6, 5, 0.6)
n_fin = N.bruit(Pm, 14.0, 6, 0.65)
n_pore = N.bruit(Pm, 70.0, 3, 0.5)
# veines : crêtes d'un bruit
vn = N.bruit(Pm, 1.8, 4, 0.55)
veine = N.lisse(N.m('SUBTRACT', 1.0, N.m('ABSOLUTE', N.m('SUBTRACT', N.m('MULTIPLY', vn, 2.0), 1.0))), 0.955, 0.99)
veine = N.m('MULTIPLY', veine, chair)
# plis de la chair : bords de cellules
pli = N.m('SUBTRACT', 1.0, N.lisse(N.voronoi(Pm, 1.6), 0.0, 0.04))
# couleurs
c_chair = N.mix(n_grand, srgb('#3c4234'), srgb('#5e5846'))
c_chair = N.mix(N.lisse(n_moyen, 0.55, 0.72), c_chair, srgb('#4a3242'))            # meurtrissures violacées
c_chair = N.mix(N.m('MULTIPLY', N.lisse(n_moyen, 0.25, 0.12), 0.8), c_chair, srgb('#6e6638'))   # jaunâtre, pus
c_chair = N.mix(N.m('MULTIPLY', veine, 0.6), c_chair, srgb('#3a2838'))
sepz = N.n.new('ShaderNodeSeparateXYZ'); N.l.new(Pm, sepz.inputs[0])
boue = N.m('MULTIPLY', N.lisse(sepz.outputs[2], 1.6, 0.2), N.m('ADD', 0.5, N.m('MULTIPLY', n_moyen, 0.6)))
c_chair = N.mix(boue, c_chair, srgb('#2e2a22'))
c_vif = N.mix(n_fin, srgb('#5a1712'), srgb('#8c2a1c'))
c_chair = N.mix(Sg, c_chair, c_vif)
c_chair = N.mix(Pl, c_chair, srgb('#ffb050'))
c_beton = N.mix(n_fin, srgb('#6e6b64'), srgb('#98948a'))
c_beton = N.mix(N.lisse(n_pore, 0.6, 0.66), c_beton, srgb('#4a4842'))
c_beton = N.mix(N.m('MULTIPLY', N.lisse(n_moyen, 0.5, 0.8), 0.7), c_beton, srgb('#3e3428'))   # crasse, sang séché
rouille = N.lisse(N.m('ADD', n_moyen, N.m('MULTIPLY', n_fin, 0.3)), 0.5, 0.62)
c_fer = N.mix(rouille, srgb('#36373a'), N.mix(n_fin, srgb('#3e2214'), srgb('#6a3a1c')))
c_os = N.mix(n_fin, srgb('#9c9070'), srgb('#c8bc98'))
c_os = N.mix(N.lisse(n_moyen, 0.55, 0.8), c_os, srgb('#6a4a30'))
col = N.mix(beton, c_chair, c_beton)
col = N.mix(fer, col, c_fer)
col = N.mix(osm, col, c_os)
col = N.mix(coeur, col, srgb('#ffc070'))
# rugosité, métal
rg = N.m('ADD', 0.42, N.m('MULTIPLY', n_moyen, 0.2))
rg = N.mixf(Sg, rg, 0.3)
rg = N.mixf(beton, rg, N.m('ADD', 0.85, N.m('MULTIPLY', n_fin, 0.12)))
rg = N.mixf(fer, rg, N.mixf(rouille, 0.42, 0.86))
rg = N.mixf(osm, rg, 0.55)
rg = N.mixf(coeur, rg, 0.3)
mt = N.m('MULTIPLY', fer, N.mixf(rouille, 0.85, 0.15))
# émission (plaies, yeux, pustules, cœur)
em = N.m('MAXIMUM', N.m('MULTIPLY', Pl, N.m('ADD', 0.6, N.m('MULTIPLY', n_fin, 0.6))), coeur)
# relief (m)
h = N.m('MULTIPLY', n_fin, 0.012)
h = N.m('ADD', h, N.m('MULTIPLY', n_pore, 0.0025))
h = N.m('ADD', h, N.m('MULTIPLY', veine, 0.006))
h = N.m('SUBTRACT', h, N.m('MULTIPLY', pli, 0.006))
h = N.m('MULTIPLY', h, chair)
hb = N.m('MULTIPLY', N.m('ADD', N.m('MULTIPLY', n_pore, 0.008), N.m('MULTIPLY', N.lisse(n_fin, 0.62, 0.72), -0.01)), beton)
hf = N.m('MULTIPLY', N.m('MULTIPLY', rouille, N.m('MULTIPLY', n_pore, 0.004)), fer)
h = N.m('ADD', N.m('ADD', h, hb), hf)
bump = N.n.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0; bump.inputs['Strength'].default_value = 1.0
N.l.new(h, bump.inputs['Height'])
emis = N.n.new('ShaderNodeEmission')
bsdf = N.n.new('ShaderNodeBsdfPrincipled'); N.l.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
N.l.new(col, bsdf.inputs['Base Color']); N.l.new(rg, bsdf.inputs['Roughness']); N.l.new(mt, bsdf.inputs['Metallic'])
N.l.new(em, bsdf.inputs['Emission Strength']); bsdf.inputs['Emission Color'].default_value = LUEUR
# couleur combinée (0, rugosité, métal) pour la cuisson
cmb = N.n.new('ShaderNodeCombineColor'); N.l.new(rg, cmb.inputs[1]); N.l.new(mt, cmb.inputs[2])
cem = N.n.new('ShaderNodeCombineColor'); N.l.new(em, cem.inputs[0]); N.l.new(em, cem.inputs[1]); N.l.new(em, cem.inputs[2])
sortie = N.n.new('ShaderNodeOutputMaterial')
N.l.new(bsdf.outputs[0], sortie.inputs['Surface'])
haut.data.materials.append(src)
SRC = dict(col=col, rm=cmb.outputs[0], em=cem.outputs[0], emis=emis, bsdf=bsdf, out=sortie)
bpy.data.objects.remove(corps_fin)

# ---------------------------------------------------------------- aperçus (Cycles, petits)
def preparer_apercus():
    w = bpy.data.worlds.new('monde'); scene.world = w; w.use_nodes = True
    bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (0.05, 0.055, 0.065, 1); bg.inputs[1].default_value = 1.0
    if not w.node_tree.nodes.get('World Output'):
        wo = w.node_tree.nodes.new('ShaderNodeOutputWorld'); w.node_tree.links.new(bg.outputs[0], wo.inputs[0])
    def lampe(nom, pos, energie, couleur, taille):
        ld = bpy.data.lights.new(nom, 'AREA'); ld.energy = energie; ld.color = couleur; ld.size = taille
        lo_ = bpy.data.objects.new(nom, ld); scene.collection.objects.link(lo_); lo_.location = pos
        lo_.rotation_euler = (Vector((0, 0, 4.5)) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    lampe('cle', (-9, -12, 12), 9000, (1.0, 0.82, 0.65), 4)
    lampe('remplissage', (12, -6, 5), 2500, (0.7, 0.8, 1.0), 6)
    lampe('contre', (2, 12, 10), 6000, (1, 1, 1), 3)
    me = bpy.data.meshes.new('sol'); bm_ = bmesh.new(); bmesh.ops.create_grid(bm_, x_segments=1, y_segments=1, size=30); bm_.to_mesh(me); bm_.free()
    sol = bpy.data.objects.new('sol', me); scene.collection.objects.link(sol)
    ms = bpy.data.materials.new('sol'); ms.use_nodes = True
    ms.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (0.03, 0.03, 0.035, 1)
    me.materials.append(ms)
    cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    scene.cycles.samples = 16
    try: scene.cycles.use_denoising = True
    except Exception: pass
    scene.view_settings.view_transform = 'AgX'
    return cam, cam_d

def rendre(cam, cam_d, nom, pos, cible, focale):
    cam.location = pos; cam_d.lens = focale
    cam.rotation_euler = (Vector(cible) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = os.path.join(APERCUS, nom + '.png')
    bpy.ops.render.render(write_still=True)
    note('aperçu', nom)

VUES = [('face', (-7, -22, 6), (-0.3, 0, 4.4), 45), ('trois-quarts', (14, -17, 7), (-0.3, 0, 4.4), 45),
        ('tete', (-2.5, -7.5, 7.8), (0, -1.3, 7.3), 50)]
if RAPIDE:
    if APERCUS:
        os.makedirs(APERCUS, exist_ok=True)
        cam, cam_d = preparer_apercus()
        for nom, pos, cible, f in VUES:
            rendre(cam, cam_d, "forme-" + nom, pos, cible, f)
    note('fini (rapide)')
    sys.exit(0)

# ---------------------------------------------------------------- 5. maillage du jeu
bas_c = objet_maillage('bas_c', Vc, Fc)
actif(bas_c)
m = bas_c.modifiers.new('deci', 'DECIMATE'); m.ratio = TRIS_CORPS / len(Fc); m.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier='deci')
Vl = coords(bas_c)
Fl = np.empty(len(bas_c.data.polygons) * 3, np.int32); bas_c.data.polygons.foreach_get('vertices', Fl); Fl = Fl.reshape(-1, 3)
bpy.data.objects.remove(bas_c)
Vb_l, Fb_l, Ob_l = barres(6, 3)
nL = len(Vl)
bas = objet_maillage('titan_corps', np.concatenate([Vl, Vb_l]), np.concatenate([Fl, Fb_l + nL]))
for p in bas.data.polygons: p.use_smooth = True
note('maillage du jeu : %d triangles (corps %d, barres %d)' % (len(bas.data.polygons), len(Fl), len(Fb_l)))

actif(bas)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003, area_weight=0.0)
bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
bpy.ops.object.mode_set(mode='OBJECT')
note('UV faits')

# matériaux du jeu : chair, plaies (émissif), cœur (émissif) ; mêmes images
def image(nom, couleur, taille=TEX):
    im = bpy.data.images.new(nom, taille, taille, alpha=False)
    im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
    return im
IM = dict(col=image('titan_couleur', True), rm=image('titan_rugmetal', False), nrm=image('titan_normales', False),
          em=image('titan_lueur', True), ao=image('titan_ao', False, 1024))

def mat_jeu(nom, emissif):
    mat = bpy.data.materials.new(nom); G = Noeuds(mat)
    pb = G.n.new('ShaderNodeBsdfPrincipled'); out = G.n.new('ShaderNodeOutputMaterial'); G.l.new(pb.outputs[0], out.inputs['Surface'])
    tn = {}
    for k, im in IM.items():
        if k == 'em' and not emissif: continue
        nd = G.n.new('ShaderNodeTexImage'); nd.image = im; tn[k] = nd
    G.l.new(tn['col'].outputs['Color'], pb.inputs['Base Color'])
    sp = G.n.new('ShaderNodeSeparateColor'); G.l.new(tn['rm'].outputs['Color'], sp.inputs[0])
    G.l.new(sp.outputs[1], pb.inputs['Roughness']); G.l.new(sp.outputs[2], pb.inputs['Metallic'])
    nm = G.n.new('ShaderNodeNormalMap'); G.l.new(tn['nrm'].outputs['Color'], nm.inputs['Color']); G.l.new(nm.outputs[0], pb.inputs['Normal'])
    if emissif:
        G.l.new(tn['em'].outputs['Color'], pb.inputs['Emission Color']); pb.inputs['Emission Strength'].default_value = 1.0
    return mat, tn
M_CHAIR, TN = mat_jeu('titan_chair', False)
M_PLAIES, _ = mat_jeu('titan_plaies', True)
M_COEUR, _ = mat_jeu('titan_coeur', True)
for mt_ in (M_CHAIR, M_PLAIES, M_COEUR): bas.data.materials.append(mt_)
# faces des plaies et du cœur (attributs au centre des faces)
cen = (np.concatenate([Vl, Vb_l])[np.concatenate([Fl, Fb_l + nL])]).mean(1)
Cl = champ(cen[:len(Fl)], True)
idx = np.zeros(len(cen), np.int32)
idx[:len(Fl)][Cl['plaie'] > 0.3] = 1
idx[:len(Fl)][Cl['coeur'] > 0.5] = 2
bas.data.polygons.foreach_set('material_index', idx)
note('faces : plaies %d, cœur %d' % ((idx == 1).sum(), (idx == 2).sum()))

scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.world = bpy.data.worlds.new('cuisson')
def cuire(type_, cle, echant):
    if type_ == 'EMIT':
        src.node_tree.links.new(SRC[cle], SRC['emis'].inputs['Color'])
        src.node_tree.links.new(SRC['emis'].outputs[0], SRC['out'].inputs['Surface'])
    else:
        src.node_tree.links.new(SRC['bsdf'].outputs[0], SRC['out'].inputs['Surface'])
    scene.cycles.samples = echant
    for o in list(bpy.context.selected_objects): o.select_set(False)
    haut.select_set(True); bas.select_set(True); bpy.context.view_layer.objects.active = bas
    k = {'NORMAL': 'nrm', 'AO': 'ao'}.get(type_, cle)
    for mt_ in (M_CHAIR, M_PLAIES, M_COEUR):
        for nd in mt_.node_tree.nodes:
            if nd.type == 'TEX_IMAGE' and nd.image == IM[k]: mt_.node_tree.nodes.active = nd
        if k == 'ao':   # l'image AO n'est pas dans les matériaux du jeu : nœud temporaire
            nd = mt_.node_tree.nodes.new('ShaderNodeTexImage'); nd.image = IM['ao']; nd.name = 'tmp_ao'; mt_.node_tree.nodes.active = nd
        if k == 'em' and mt_ is M_CHAIR:
            nd = mt_.node_tree.nodes.new('ShaderNodeTexImage'); nd.image = IM['em']; nd.name = 'tmp_em'; mt_.node_tree.nodes.active = nd
    kw = dict(type=type_, use_selected_to_active=True, cage_extrusion=0.06, max_ray_distance=0.14, margin=6)
    if type_ == 'NORMAL': kw['normal_space'] = 'TANGENT'
    bpy.ops.object.bake(**kw)
    for mt_ in (M_CHAIR, M_PLAIES, M_COEUR):
        for nm_ in ('tmp_ao', 'tmp_em'):
            nd = mt_.node_tree.nodes.get(nm_)
            if nd: mt_.node_tree.nodes.remove(nd)
    note('cuisson', type_, cle)

cuire('EMIT', 'col', 1)
cuire('EMIT', 'rm', 1)
cuire('EMIT', 'em', 1)
cuire('NORMAL', 'NORMAL', 1)
scene.world.light_settings.distance = 0.6
cuire('AO', 'AO', 8)
# ombre de cavité dans la couleur (AO 1024 agrandie)
px = np.empty(TEX * TEX * 4, np.float32); IM['col'].pixels.foreach_get(px)
ao = np.empty(1024 * 1024 * 4, np.float32); IM['ao'].pixels.foreach_get(ao)
ao = ao[0::4].reshape(1024, 1024); ao = np.kron(ao, np.ones((2, 2), np.float32)).ravel()
f = 0.55 + 0.45 * ao
for c in range(3): px[c::4] *= f
IM['col'].pixels.foreach_set(px)
bpy.data.images.remove(IM['ao']); del IM['ao']
for k in IM:
    IM[k].pack()
    if APERCUS:
        os.makedirs(APERCUS, exist_ok=True)
        IM[k].save(filepath=os.path.join(APERCUS, 'tex-%s.png' % k))
bpy.data.objects.remove(haut)

# ---------------------------------------------------------------- 6. squelette
arm_d = bpy.data.armatures.new('titan'); arm = bpy.data.objects.new('titan', arm_d)
scene.collection.objects.link(arm); actif(arm)
bpy.ops.object.mode_set(mode='EDIT')
for nom, h_, t_, par in OS:
    eb = arm_d.edit_bones.new(nom)
    eb.head = Vector(h_); eb.tail = Vector(t_)
    eb.align_roll(Vector((0, -1, 0)) if abs(nrm(np.subtract(t_, h_))[1]) < 0.8 else Vector((0, 0, 1)))
    if par: eb.parent = arm_d.edit_bones[par]
    eb.use_connect = False; eb.use_deform = True
bpy.ops.object.mode_set(mode='OBJECT')
RREST = {n: np.array(arm_d.bones[n].matrix_local.to_3x3()) for n in NOMS}

# ---------------------------------------------------------------- 7. poids de peau
Cb = champ(Vl, True)
po = Cb['parOs']
Wt = np.exp(-(po - po.min(1, keepdims=True)) / 0.09)
Wb = np.zeros((len(Vb_l), len(NOMS)))
for i, o_ in enumerate(Ob_l): Wb[i, BI[o_]] = 1.0
Wm = np.concatenate([Wt, Wb])
Wm /= Wm.sum(1, keepdims=True)
ed = np.empty(len(bas.data.edges) * 2, np.int32); bas.data.edges.foreach_get('vertices', ed); ed = ed.reshape(-1, 2)
deg = np.bincount(ed.ravel(), minlength=len(Wm)).astype(float)
for _ in range(3):
    acc = np.zeros_like(Wm); np.add.at(acc, ed[:, 0], Wm[ed[:, 1]]); np.add.at(acc, ed[:, 1], Wm[ed[:, 0]])
    Wm = np.where(deg[:, None] > 0, 0.5 * Wm + 0.5 * acc / np.maximum(deg, 1)[:, None], Wm)
ordre = np.argsort(-Wm, 1)[:, 4:]
np.put_along_axis(Wm, ordre, 0.0, 1)
Wm[Wm < 0.02] = 0; Wm /= Wm.sum(1, keepdims=True)
for j, n in enumerate(NOMS):
    vg = bas.vertex_groups.new(name=n)
    for i in np.nonzero(Wm[:, j])[0]: vg.add([int(i)], float(Wm[i, j]), 'REPLACE')
bas.parent = arm
mod = bas.modifiers.new('squelette', 'ARMATURE'); mod.object = arm
note('poids de peau')

# ---------------------------------------------------------------- 8. couronne de ferraille (objet séparé, sur l'os de la tête)
def couronne():
    VV, FF = [], []
    def ajoute(v, f):
        off = sum(len(x) for x in VV); VV.append(np.asarray(v, np.float32)); FF.append(np.asarray(f, np.int32) + off)
    c0 = H + (0, 0.02, 0.33); n_ = 28; rx, ry = 0.47, 0.52
    # bande de tôle tordue (épaisse, bord dentelé)
    v = []; f = []
    hb_ = []
    for i in range(n_):
        a = 2 * math.pi * i / n_
        bas_ = -0.1 + 0.03 * math.sin(a * 3 + 1); ht = 0.12 + 0.04 * gen.random()
        hb_.append(ht)
        for (r_, z_) in ((1.0, bas_), (1.0, ht), (0.9, ht), (0.9, bas_)):
            v.append(c0 + (math.sin(a) * rx * r_, -math.cos(a) * ry * r_, z_))
    for i in range(n_):
        i2 = (i + 1) % n_
        for k in range(4):
            a0 = i * 4 + k; a1 = i * 4 + (k + 1) % 4; b0 = i2 * 4 + k; b1 = i2 * 4 + (k + 1) % 4
            f += [(a0, b0, b1), (a0, b1, a1)]
    ajoute(v, f)
    # pointes : éclats de tôle et bouts d'armature
    nb = 9
    for k in range(nb):
        a = 2 * math.pi * (k + 0.5) / nb + gen.uniform(-0.1, 0.1)
        base = c0 + (math.sin(a) * rx * 0.97, -math.cos(a) * ry * 0.97, 0.1)
        out = nrm((math.sin(a), -math.cos(a), 0))
        L = gen.uniform(0.25, 0.5) * (1.25 if k in (4, 3, 5) else 1.0)
        tip = base + (0, 0, L) + out * L * gen.uniform(0.1, 0.35) + nrm(gen.normal(size=3)) * 0.04
        tan = nrm(np.cross(out, (0, 0, 1))); w = gen.uniform(0.07, 0.12)
        if k % 3 == 1:   # barre d'armature
            vt, ft = tube([base - (0, 0, 0.15), base + (0, 0, L * 0.5), tip], 0.025, 6, 3); ajoute(vt, ft)
        else:            # éclat triangulaire avec épaisseur
            p = [base - tan * w, base + tan * w, tip]
            e = out * 0.025
            v = [p[0] - e, p[1] - e, p[2] - e, p[0] + e, p[1] + e, p[2] + e]
            f = [(0, 1, 2), (3, 5, 4), (0, 3, 4), (0, 4, 1), (1, 4, 5), (1, 5, 2), (2, 5, 3), (2, 3, 0)]
            ajoute(v, f)
    # rivets
    for k in range(10):
        a = 2 * math.pi * k / 10
        p = c0 + (math.sin(a) * rx * 1.01, -math.cos(a) * ry * 1.01, 0.01)
        me = bmesh.new(); bmesh.ops.create_uvsphere(me, u_segments=6, v_segments=4, radius=0.03)
        vt = np.array([vv.co[:] for vv in me.verts]) + p; ft = [[vv.index for vv in fa.verts] for fa in me.faces]
        tri = []
        for fa in ft:
            for q in range(1, len(fa) - 1): tri.append((fa[0], fa[q], fa[q + 1]))
        me.free(); ajoute(vt, tri)
    return np.concatenate(VV), np.concatenate(FF)
Vk, Fk = couronne()
cour = objet_maillage('couronne', Vk, Fk)
actif(cour)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01)
bpy.ops.object.mode_set(mode='OBJECT')
# texture de rouille simple (512) faite en numpy, et lueur au bout des pointes (matériau à part)
T5 = 512
uu, vv_ = np.meshgrid(np.linspace(0, 8, T5), np.linspace(0, 8, T5))
Pn = np.stack([uu.ravel(), vv_.ravel(), np.zeros(T5 * T5)], 1).astype(np.float32)
r1 = fbm(Pn, 1.0, 4); r2 = fbm(Pn, 6.0, 2)
rouille = sstep(0.42, 0.6, r1 + 0.2 * r2)
acier = np.array([0.045, 0.045, 0.05]); rou = np.array([0.20, 0.07, 0.025]) * (0.7 + 0.6 * r2[:, None])
cc = acier[None] * (1 - rouille[:, None]) + rou * rouille[:, None]
im_k = bpy.data.images.new('couronne_couleur', T5, T5, alpha=False)
pxk = np.ones((T5 * T5, 4), np.float32); pxk[:, :3] = cc
# l'image est en sRGB : convertir les valeurs linéaires
pxk[:, :3] = np.where(pxk[:, :3] <= 0.0031308, pxk[:, :3] * 12.92, 1.055 * np.power(pxk[:, :3], 1 / 2.4) - 0.055)
im_k.pixels.foreach_set(pxk.ravel()); im_k.pack()
im_r = bpy.data.images.new('couronne_rugmetal', T5, T5, alpha=False); im_r.colorspace_settings.name = 'Non-Color'
pr = np.ones((T5 * T5, 4), np.float32); pr[:, 0] = 1; pr[:, 1] = 0.45 + 0.45 * rouille; pr[:, 2] = 0.9 - 0.75 * rouille
im_r.pixels.foreach_set(pr.ravel()); im_r.pack()
M_COUR = bpy.data.materials.new('titan_couronne'); G = Noeuds(M_COUR)
pb = G.n.new('ShaderNodeBsdfPrincipled'); out = G.n.new('ShaderNodeOutputMaterial'); G.l.new(pb.outputs[0], out.inputs['Surface'])
t1 = G.n.new('ShaderNodeTexImage'); t1.image = im_k; G.l.new(t1.outputs['Color'], pb.inputs['Base Color'])
t2 = G.n.new('ShaderNodeTexImage'); t2.image = im_r; sp = G.n.new('ShaderNodeSeparateColor'); G.l.new(t2.outputs['Color'], sp.inputs[0])
G.l.new(sp.outputs[1], pb.inputs['Roughness']); G.l.new(sp.outputs[2], pb.inputs['Metallic'])
M_COUR_L = bpy.data.materials.new('titan_couronne_lueur'); G = Noeuds(M_COUR_L)
pb = G.n.new('ShaderNodeBsdfPrincipled'); out = G.n.new('ShaderNodeOutputMaterial'); G.l.new(pb.outputs[0], out.inputs['Surface'])
pb.inputs['Base Color'].default_value = srgb('#ffb050'); pb.inputs['Emission Color'].default_value = LUEUR
pb.inputs['Emission Strength'].default_value = 2.0; pb.inputs['Roughness'].default_value = 0.4
cour.data.materials.append(M_COUR); cour.data.materials.append(M_COUR_L)
# lueur : faces dont le centre est haut au-dessus de la bande
ck = Vk[Fk].mean(1)
cour.data.polygons.foreach_set('material_index', (ck[:, 2] > H[2] + 0.33 + 0.28).astype(np.int32))
for p in cour.data.polygons: p.use_smooth = False
# attaché à l'os de la tête
cour.parent = arm; cour.parent_type = 'BONE'; cour.parent_bone = 'tete'
Mb = arm.matrix_world @ arm.data.bones['tete'].matrix_local @ Matrix.Translation((0, arm.data.bones['tete'].length, 0))
cour.matrix_parent_inverse = Mb.inverted()
note('couronne : %d triangles' % len(Fk))

# repère du cœur (point faible), attaché au torse
vide = bpy.data.objects.new('coeur', None); scene.collection.objects.link(vide)
vide.parent = arm; vide.parent_type = 'BONE'; vide.parent_bone = 'torse'
Mt = arm.matrix_world @ arm.data.bones['torse'].matrix_local @ Matrix.Translation((0, arm.data.bones['torse'].length, 0))
vide.matrix_parent_inverse = Mt.inverted()
vide.location = Vector(COEUR)

# ---------------------------------------------------------------- 9. animations
FPS = 24
scene.render.fps = FPS
def qpose(nom, rx=0.0, ry=0.0, rz=0.0):
    """Rotation exprimée sur les axes de l'armature (X : pencher en avant, Y : écarter, Z : tourner), passée dans le repère de l'os."""
    Rw = rot((0, 0, 1), rz) @ rot((0, 1, 0), ry) @ rot((1, 0, 0), rx)
    R = RREST[nom]
    return Matrix((R.T @ Rw @ R).tolist()).to_quaternion()

def poser(pose, frame, loc=(0, 0, 0)):
    for n in NOMS:
        pbn = arm.pose.bones[n]; pbn.rotation_mode = 'QUATERNION'
        pbn.rotation_quaternion = qpose(n, *pose.get(n, (0, 0, 0)))
        pbn.keyframe_insert('rotation_quaternion', frame=frame)
    pbn = arm.pose.bones['bassin']
    pbn.location = Vector(RREST['bassin'].T @ np.array(loc, float))
    pbn.keyframe_insert('location', frame=frame)

def addp(*ps):
    out = {}
    for p in ps:
        for k, v in p.items():
            a = out.get(k, (0, 0, 0)); out[k] = tuple(a[i] + v[i] for i in range(3))
    return out

REPOS = {'torse': (8, 0, 0), 'tete': (-10, 0, 0), 'bras_G': (-6, -6, 0), 'avantbras_G': (-18, 0, 0),
         'bras_D': (-4, 8, 0), 'avantbras_D': (-10, 0, 0), 'colonne': (6, 0, 0)}
arm.animation_data_create()
ACTIONS = {}
def action(nom):
    a = bpy.data.actions.new(nom); a.use_fake_user = True; arm.animation_data.action = a; ACTIONS[nom] = a; return a

# marche lourde : 2,6 s, une image clé toutes les 2 images
action('marche')
T_M = int(2.6 * FPS)
for fr in range(0, T_M + 1, 2):
    ph = 2 * math.pi * fr / T_M
    p = {}
    for s, n in ((0, 'G'), (math.pi, 'D')):
        q = ph + s
        cu = -22 * math.cos(q)
        ti = 6 + 42 * max(0.0, -math.sin(q)) ** 1.4
        pi = -(cu + ti) * 0.85 + 10 * max(0.0, math.sin(q)) * (1 if math.cos(q) > 0 else 0)
        p['cuisse_' + n] = (cu, 0, 0); p['tibia_' + n] = (ti, 0, 0); p['pied_' + n] = (pi, 0, 0)
    p['bassin'] = (0, 4 * math.sin(ph), 5 * math.sin(ph))
    p['colonne'] = (4 + 2 * math.sin(2 * ph), -2 * math.sin(ph), -4 * math.sin(ph))
    p['torse'] = (10 + 3 * math.sin(2 * ph + 0.6), -3 * math.sin(ph), -6 * math.sin(ph))
    p['tete'] = (-12 - 3 * math.sin(2 * ph + 1.2), 2 * math.sin(ph), 4 * math.sin(ph))
    p['bras_G'] = (-6 + 16 * math.cos(ph), -6, 0); p['avantbras_G'] = (-20 - 8 * max(0, -math.cos(ph)), 0, 0)
    p['bras_D'] = (-6 - 6 * math.cos(ph), 9, 0); p['avantbras_D'] = (-10, 0, 0)
    p['machoire'] = (6 + 3 * math.sin(2 * ph), 0, 0)
    z = -0.22 * (0.5 + 0.5 * math.cos(2 * ph)) - 0.05
    poser(p, fr + 1, (0.12 * math.sin(ph), 0, z))

# frappe au sol avec la massue : 2,2 s (impact à 1,0 s)
action('frappe')
leve = addp(REPOS, {'bras_D': (-150, 20, -10), 'avantbras_D': (-40, 0, 0), 'torse': (-20, 0, -18), 'colonne': (-6, 0, -8),
                    'tete': (0, 0, 0), 'bras_G': (10, -30, 0), 'cuisse_D': (-10, 0, 0), 'tibia_D': (12, 0, 0), 'pied_D': (-2, 0, 0),
                    'cuisse_G': (12, 0, 0), 'tibia_G': (8, 0, 0), 'pied_G': (-20, 0, 0), 'machoire': (25, 0, 0)})
coup = addp(REPOS, {'bras_D': (-55, 12, 10), 'avantbras_D': (-15, 0, 0), 'torse': (35, 0, 12), 'colonne': (18, 0, 6),
                    'tete': (-30, 0, 0), 'bras_G': (-20, -25, 0), 'avantbras_G': (-30, 0, 0),
                    'cuisse_D': (-35, 0, 0), 'tibia_D': (50, 0, 0), 'pied_D': (-15, 0, 0),
                    'cuisse_G': (-5, 0, 0), 'tibia_G': (45, 0, 0), 'pied_G': (-40, 0, 0), 'machoire': (30, 0, 0)})
poser(REPOS, 1)
poser(leve, 15, (0, 0.2, 0.1))
poser(addp(leve, {'bras_D': (-8, 0, 0)}), 19, (0, 0.25, 0.1))
poser(coup, 25, (0, -0.4, -0.7))
poser(addp(coup, {'torse': (3, 0, 0), 'machoire': (-10, 0, 0)}), 33, (0, -0.45, -0.75))
poser(addp(REPOS, {'torse': (10, 0, 4), 'bras_D': (-20, 0, 0)}), 45, (0, -0.15, -0.25))
poser(REPOS, 53)

# rugit : 2,5 s
action('rugit')
cri = addp(REPOS, {'torse': (-18, 0, 0), 'colonne': (-6, 0, 0), 'tete': (-10, 0, 0), 'machoire': (40, 0, 0),
                   'bras_G': (-25, -45, 0), 'avantbras_G': (-40, 0, 0), 'bras_D': (-20, 40, 0), 'avantbras_D': (-30, 0, 0)})
poser(REPOS, 1)
poser(addp(REPOS, {'torse': (14, 0, 0), 'tete': (6, 0, 0), 'machoire': (8, 0, 0)}), 10, (0, 0, -0.15))
for i, fr in enumerate(range(18, 50, 4)):
    j = 2.5 * (1 if i % 2 else -1)
    poser(addp(cri, {'torse': (j, 0, j * 0.6), 'tete': (-j, j, 0), 'machoire': (j * 1.5, 0, 0)}), fr, (0, 0, 0.05))
poser(addp(REPOS, {'torse': (4, 0, 0)}), 56)
poser(REPOS, 60)

# touche : 0,7 s
action('touche')
poser(REPOS, 1)
poser(addp(REPOS, {'torse': (-16, 0, 10), 'colonne': (-6, 0, 4), 'tete': (-14, 8, 0), 'machoire': (20, 0, 0),
                   'bras_G': (-30, -20, 0), 'bras_D': (10, 6, 0)}), 4, (0, 0.3, 0))
poser(addp(REPOS, {'torse': (4, 0, -3), 'tete': (6, 0, 0)}), 11, (0, 0.1, 0))
poser(REPOS, 17)

# mort : vacille, tombe à genoux, puis s'écroule en avant (4 s)
action('mort')
poser(REPOS, 1)
poser(addp(REPOS, {'torse': (-14, 0, 8), 'tete': (-22, 0, 0), 'machoire': (35, 0, 0), 'bras_G': (-15, -30, 0), 'bras_D': (5, 20, 0)}), 14, (0, 0.35, 0))
genoux = addp(REPOS, {'cuisse_G': (-12, 0, 0), 'tibia_G': (92, 0, 0), 'pied_G': (40, 0, 0),
                      'cuisse_D': (-8, 0, 0), 'tibia_D': (88, 0, 0), 'pied_D': (40, 0, 0),
                      'torse': (6, 0, 0), 'colonne': (4, 0, 0), 'tete': (15, 0, 0), 'machoire': (30, 0, 0),
                      'bras_G': (5, -10, 0), 'avantbras_G': (-5, 0, 0), 'bras_D': (10, 10, 0)})
poser(genoux, 34, (0, 0.1, -1.55))
poser(addp(genoux, {'torse': (8, 0, -3), 'tete': (10, 0, 0)}), 46, (0, 0.05, -1.6))
tombe = addp(genoux, {'bassin': (62, 0, 0), 'colonne': (14, 0, 0), 'torse': (12, 0, -6), 'tete': (5, 10, 0),
                      'cuisse_G': (-55, 0, 0), 'cuisse_D': (-50, 0, 0), 'tibia_G': (10, 0, 0), 'tibia_D': (10, 0, 0),
                      'bras_G': (-70, -20, 0), 'avantbras_G': (-20, 0, 0), 'bras_D': (-60, 30, 0), 'machoire': (40, 0, 0)})
poser(tombe, 70, (0, -1.4, -2.0))
poser(addp(tombe, {'torse': (-3, 0, 0), 'tete': (-4, 0, 0)}), 76, (0, -1.45, -2.08))
poser(tombe, 96, (0, -1.45, -2.05))

arm.animation_data.action = ACTIONS['marche']
scene.frame_start, scene.frame_end = 1, T_M + 1

# ---------------------------------------------------------------- 10. export GLB
os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
for o in list(bpy.context.selected_objects): o.select_set(False)
for o in (arm, bas, cour, vide): o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.gltf(filepath=SORTIE, export_format='GLB', use_selection=True,
                          export_image_format='JPEG', export_jpeg_quality=85, export_image_quality=85,
                          export_animations=True, export_animation_mode='ACTIONS', export_skins=True,
                          export_yup=True, export_apply=False, export_force_sampling=True)
note('GLB écrit : %s (%.2f Mo), %d + %d triangles' % (SORTIE, os.path.getsize(SORTIE) / 1e6, len(bas.data.polygons), len(cour.data.polygons)))

# ---------------------------------------------------------------- 11. aperçus du modèle final
if APERCUS:
    os.makedirs(APERCUS, exist_ok=True)
    cam, cam_d = preparer_apercus()
    arm.animation_data.action = ACTIONS['marche']; scene.frame_set(1)
    for nom, pos, cible, f in VUES: rendre(cam, cam_d, nom, pos, cible, f)
    for nom, fr in (('frappe', 25), ('mort', 34)):
        arm.animation_data.action = ACTIONS[nom]; scene.frame_set(fr)
        rendre(cam, cam_d, 'anim-%s-%d' % (nom, fr), (16, -18, 7), (0, 0, 3.8), 40)
    arm.animation_data.action = ACTIONS['mort']; scene.frame_set(96)
    rendre(cam, cam_d, 'anim-mort-fin', (16, -18, 7), (0, 0, 2.0), 40)
note('fini')
