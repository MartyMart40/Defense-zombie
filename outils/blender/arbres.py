# Végétation de la rue, bâtie de zéro par script : sapins, feuillus d'automne, arbre mort, buisson, herbes, souche.
# python outils/blender/arbres.py [--apercus /un/dossier]   ->   modeles/arbres.glb
# Textures dessinées en numpy (écorce avec relief, aiguilles, feuilles, herbes, brindilles), maillages bâtis
# directement (tubes pour le bois, cartes de feuillage à découpe alpha), version éloignée en plans croisés
# dont l'image est rendue par Cycles. Un seul fil de calcul ; même graine, même fichier.
import sys, os, time, math, tempfile
import numpy as np
import bpy
from PIL import Image
from skimage.draw import polygon as remplir
from skimage.filters import gaussian

T0 = time.time()
def note(*a): print('[%6.1f s]' % (time.time() - T0), *a, flush=True)

ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.abspath(os.path.join(ICI, '..', '..'))
SORTIE = os.path.join(DEPOT, 'modeles', 'arbres.glb')
APERCUS = sys.argv[sys.argv.index('--apercus') + 1] if '--apercus' in sys.argv else None
TMP = tempfile.mkdtemp(prefix='arbres-')
TEX = 1024

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1

def nrm(v):
    v = np.asarray(v, float); n = np.linalg.norm(v, axis=-1, keepdims=True); return v / np.maximum(n, 1e-9)

def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

# =====================================================================================================
# 1. TEXTURES (numpy)
# =====================================================================================================
def bruit(h, w, sx, sy, rng):
    """Bruit lisse et raccordable (périodique) : sx, sy = taille des motifs en pixels."""
    b = rng.standard_normal((h, w))
    fy = np.fft.fftfreq(h)[:, None]; fx = np.fft.fftfreq(w)[None, :]
    r = np.real(np.fft.ifft2(np.fft.fft2(b) * np.exp(-((fx * sx) ** 2 + (fy * sy) ** 2))))
    return (r - r.mean()) / (r.std() + 1e-9)

def normales(hgt, force, raccord=True):
    """Carte de normales (convention OpenGL de glTF) tirée d'une hauteur ; ligne 0 = haut de l'image."""
    if raccord:
        dx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * 0.5
        dy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * 0.5
    else:
        dy, dx = np.gradient(hgt)
    n = nrm(np.stack([-dx * force, dy * force, np.ones_like(hgt)], -1))
    return n * 0.5 + 0.5

def sauver(nom, arr, alpha=False):
    a = np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8)
    if alpha:
        p = os.path.join(TMP, nom + '.png'); Image.fromarray(a, 'RGBA').save(p, optimize=True)
    else:
        p = os.path.join(TMP, nom + '.jpg'); Image.fromarray(a[..., :3], 'RGB').save(p, quality=90)
    if APERCUS:
        os.makedirs(APERCUS, exist_ok=True); Image.fromarray(a).save(os.path.join(APERCUS, 'tex-' + nom + '.png'))
    return p

# ---------------------------------------------------------------- écorce (raccordable, un carreau = 0,7 m)
rng = np.random.default_rng(11)
A = bruit(TEX, TEX, 34, 210, rng)                 # longues fissures verticales qui serpentent
Bk = bruit(TEX, TEX, 60, 22, rng)                 # cassures horizontales des plaques
fin = bruit(TEX, TEX, 3, 3, rng); moy = bruit(TEX, TEX, 14, 14, rng); lic = bruit(TEX, TEX, 70, 70, rng)
plaques = sstep(0.04, 0.55, np.abs(A)) * (0.55 + 0.45 * sstep(0.03, 0.25, np.abs(Bk)))
haut_e = plaques * 0.75 + 0.12 * np.clip(np.abs(A), 0, 2) + 0.05 * moy + 0.025 * fin
haut_e = (haut_e - haut_e.min()) / (haut_e.max() - haut_e.min())
c_fente = np.array([0.13, 0.105, 0.085]); c_plaque = np.array([0.50, 0.45, 0.40]); c_clair = np.array([0.64, 0.61, 0.57])
col_e = c_fente + (c_plaque - c_fente) * sstep(0.08, 0.6, haut_e)[..., None]
col_e = col_e + (c_clair - col_e) * (sstep(0.75, 1.0, haut_e) * (0.5 + 0.5 * sstep(-0.5, 1.0, moy)))[..., None] * 0.7
lichen = sstep(1.0, 1.9, lic + 0.3 * moy) * sstep(0.4, 0.7, haut_e)
col_e = col_e + (np.array([0.42, 0.47, 0.33]) - col_e) * lichen[..., None] * 0.75
col_e *= (0.88 + 0.12 * fin[..., None] * 0.5 + 0.06 * moy[..., None])
col_e *= (0.68 + 0.32 * haut_e)[..., None]          # ombre de cavité dans la couleur
nrm_e = normales(gaussian(haut_e, 0.8), 9.0)
rug_e = np.stack([np.ones_like(haut_e), 0.97 - 0.12 * haut_e - 0.08 * lichen, np.zeros_like(haut_e)], -1)
P_ECORCE = dict(col=sauver('ecorce_couleur', col_e), nrm=sauver('ecorce_normales', nrm_e), rug=sauver('ecorce_rugosite', rug_e))
note('écorce')

# ---------------------------------------------------------------- dessus de la souche (cernes)
S2 = 512
yy, xx = np.mgrid[0:S2, 0:S2]; u = (xx - S2 / 2) / (S2 / 2); v = (yy - S2 / 2) / (S2 / 2)
r = np.hypot(u, v); ang = np.arctan2(v, u)
rng = np.random.default_rng(5); bn = bruit(S2, S2, 30, 30, rng); bf = bruit(S2, S2, 2, 2, rng)
rr = r * (1 + 0.04 * bn) + 0.01 * np.sin(ang * 3)
cernes = 0.5 + 0.5 * np.sin(rr * 2 * math.pi * 22)
bois = np.array([0.62, 0.50, 0.36]); sombre = np.array([0.44, 0.33, 0.22])
col_s = sombre + (bois - sombre) * (cernes ** 2)[..., None]
col_s *= (1 - 0.35 * sstep(0.55, 0.9, r))[..., None]                      # bord grisé par le temps
fentes = sum(np.exp(-((np.angle(np.exp(1j * (ang - a0))) * r * 60) ** 2)) * sstep(0.2, 0.9, r) for a0 in (0.4, 2.1, 3.9, 5.3))
col_s *= (1 - 0.75 * np.clip(fentes, 0, 1))[..., None]
col_s *= (0.93 + 0.07 * bf[..., None])
col_s = np.where((r > 0.97)[..., None], col_e[:S2, :S2], col_s)           # écorce sur le pourtour
hs = cernes * 0.3 - np.clip(fentes, 0, 1) + 0.1 * bf
P_COUPE = dict(col=sauver('souche_coupe', col_s), nrm=sauver('souche_coupe_normales', normales(gaussian(hs, 1.0), 4.0, False)))
note('souche')

# ---------------------------------------------------------------- feuillage : atlas 2 x 2 (aiguilles, feuilles, herbes, brindilles)
D = 2048; Q = D // 2                     # dessin à 2048, réduit à 1024 à la fin (anticrénelage)
COL = np.zeros((D, D, 3)); ALP = np.zeros((D, D)); HGT = np.zeros((D, D))
COINS = {'aiguilles': (0, 0), 'feuilles': (0, Q), 'herbes': (Q, 0), 'brindilles': (Q, Q)}   # (ligne, colonne)
# rectangle UV (Blender : v vers le haut) de chaque case, avec une petite marge
MARGE = 0.006
UVCASE = {'aiguilles': (0.0, 0.5, 0.5, 1.0), 'feuilles': (0.5, 0.5, 1.0, 1.0),
          'herbes': (0.0, 0.0, 0.5, 0.5), 'brindilles': (0.5, 0.0, 1.0, 0.5)}
UVCASE = {k: (a + MARGE, b + MARGE, c - MARGE, d - MARGE) for k, (a, b, c, d) in UVCASE.items()}

def px(case, p):
    r0, c0 = COINS[case]; return r0 + (1 - p[1]) * Q, c0 + p[0] * Q

def poly(case, pts, col, h, hmode='max'):
    rs, cs = zip(*[px(case, p) for p in pts])
    r0, c0 = COINS[case]
    rr, cc = remplir(np.array(rs), np.array(cs), shape=(D, D))
    ok = (rr >= r0) & (rr < r0 + Q) & (cc >= c0) & (cc < c0 + Q); rr, cc = rr[ok], cc[ok]
    COL[rr, cc] = col; ALP[rr, cc] = 1.0
    if hmode == 'max': HGT[rr, cc] = np.maximum(HGT[rr, cc], h)
    else: HGT[rr, cc] = h
    return rr, cc

def trait(case, a, b, w0, w1, col, h):
    a = np.array(a, float); b = np.array(b, float); d = b - a; L = np.linalg.norm(d)
    if L < 1e-6: return
    n = np.array([-d[1], d[0]]) / L
    poly(case, [a + n * w0 / 2, b + n * w1 / 2, b - n * w1 / 2, a - n * w0 / 2], col, h, 'set')

def courbe(case, pts, w0, w1, col, h):
    for i in range(len(pts) - 1):
        t0, t1 = i / (len(pts) - 1), (i + 1) / (len(pts) - 1)
        trait(case, pts[i], pts[i + 1], w0 + (w1 - w0) * t0, w0 + (w1 - w0) * t1, col, h)

def rot2(v, a):
    c, s = math.cos(a), math.sin(a); return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])

# --- aiguilles : un rameau de sapin vu de dessus (tige du bas au haut de la case)
rng = np.random.default_rng(21)
BRUN = np.array([0.24, 0.17, 0.11])
def aiguilles_le_long(a, b, jeune):
    a = np.array(a, float); b = np.array(b, float); d = b - a; L = np.linalg.norm(d); t = d / L
    n = int(L / 0.0062)
    for i in range(n):
        s = (i + rng.uniform(0, 1)) / n; p = a + d * s
        for cote in (-1, 1):
            ang = cote * math.radians(rng.uniform(42, 68))
            l = rng.uniform(0.048, 0.066) * (0.8 + 0.25 * (1 - s))
            q = p + rot2(t, ang) * l
            k = rng.uniform(0.75, 1.2)
            base = np.array([0.15, 0.25, 0.11]) * k
            if s > 1 - jeune: base = base + (np.array([0.30, 0.43, 0.15]) - base) * rng.uniform(0.4, 0.9)
            trait('aiguilles', p, q, 0.0055, 0.0025, base, 0.6 + 0.3 * rng.uniform())
        if rng.uniform() < 0.5:   # aiguilles du dessus, plus courtes
            q = p + rot2(t, rng.uniform(-0.35, 0.35)) * rng.uniform(0.02, 0.03)
            trait('aiguilles', p, q, 0.005, 0.0025, np.array([0.19, 0.30, 0.13]) * rng.uniform(0.8, 1.2), 0.95)
tige = [np.array([0.5, 0.0]), np.array([0.505, 0.35]), np.array([0.49, 0.7]), np.array([0.5, 0.97])]
for k in range(12):
    v0 = 0.07 + k * 0.072; cote = 1 if k % 2 else -1
    base = np.array([0.5 + 0.005 * math.sin(k), v0])
    ang = cote * math.radians(rng.uniform(48, 62)); L = 0.44 * (1 - v0 * 0.55) * rng.uniform(0.85, 1.05)
    dirn = rot2(np.array([0.0, 1.0]), -ang)
    bout = base + dirn * L; milieu = base + dirn * L * 0.5 + rot2(dirn, -cote * 1.57) * 0.015
    aiguilles_le_long(base, milieu, 0.0); aiguilles_le_long(milieu, bout, 0.35)
    courbe('aiguilles', [base, milieu, bout], 0.008, 0.003, BRUN * 1.2, 0.5)
aiguilles_le_long(tige[0], tige[2], 0.0); aiguilles_le_long(tige[2], tige[3], 0.3)
courbe('aiguilles', tige, 0.014, 0.005, BRUN, 0.7)
note('aiguilles')

# --- feuilles : grappe de feuilles lobées (couleur presque neutre : le jeu donne la teinte)
rng = np.random.default_rng(33)
def feuille(c, dirn, R, ton):
    th0 = math.atan2(dirn[1], dirn[0])
    th = np.linspace(0, 2 * math.pi, 90, endpoint=False)
    rel = np.angle(np.exp(1j * (th - th0)))
    rad = R * (0.50 + 0.50 * np.abs(np.cos(rel * 2.5)) ** 0.75)
    rad *= 1 - 0.45 * np.exp(-((np.abs(rel) - math.pi) / 0.55) ** 2)          # creux à la queue
    rad *= 1 + 0.05 * np.sign(np.sin(th * 21 + rng.uniform(0, 6)))            # dents
    pts = [c + rad[i] * np.array([math.cos(th[i]), math.sin(th[i])]) for i in range(len(th))]
    rr, cc = poly('feuilles', pts, ton, 0.0, 'set')
    # dôme de la feuille, bord plus sombre et taches
    pr, pc = px('feuilles', c); d = np.hypot(rr - pr, cc - pc) / (R * Q)
    HGT[rr, cc] = 0.75 * (1 - np.clip(d, 0, 1) ** 2) + 0.15
    COL[rr, cc] *= (1 - 0.28 * sstep(0.55, 1.0, d))[:, None]
    for _ in range(rng.integers(0, 3)):
        sc = c + rot2(np.array([R * rng.uniform(0.1, 0.6), 0]), rng.uniform(0, 6.3)); sr = R * rng.uniform(0.06, 0.16)
        spr, spc = px('feuilles', sc); m = np.hypot(rr - spr, cc - spc) < sr * Q
        COL[rr[m], cc[m]] *= np.array([0.8, 0.68, 0.55])
    for k in range(5):   # nervures vers les lobes
        a = th0 + (k - 2) * (2 * math.pi / 5) * 0.86
        trait('feuilles', c, c + R * 0.8 * np.array([math.cos(a), math.sin(a)]), 0.0032, 0.001, ton * 0.9, 0.5)
centres = []
for i in range(220):
    p = np.array([0.5, 0.52]) + np.array([rng.uniform(-0.39, 0.39), rng.uniform(-0.40, 0.42)])
    if ((p[0] - 0.5) / 0.41) ** 2 + ((p[1] - 0.53) / 0.44) ** 2 > 1: continue
    if all(np.linalg.norm(p - q) > 0.105 for q in centres): centres.append(p)
tige_f = [np.array([0.5, 0.0]), np.array([0.49, 0.3]), np.array([0.51, 0.62]), np.array([0.5, 0.8])]
courbe('feuilles', tige_f, 0.016, 0.006, BRUN * 1.4, 0.6)
centres.sort(key=lambda p: -p[1])
for p in centres:
    tv = np.array(tige_f); j = int(np.argmin(np.linalg.norm(tv - p, axis=1))); s = tv[j]
    dirn = nrm(p - s + np.array([0, 0.05]))
    trait('feuilles', s, p - dirn * 0.06, 0.0045, 0.003, BRUN * 2.0, 0.5)
for p in centres:
    tv = np.array(tige_f); j = int(np.argmin(np.linalg.norm(tv - p, axis=1)))
    dirn = nrm(p - tv[j] + np.array([0, 0.05]) + rng.normal(0, 0.25, 2))
    k = rng.uniform(0.72, 0.92)
    ton = np.array([1.0, rng.uniform(0.93, 1.0), rng.uniform(0.80, 0.94)]) * k
    if rng.uniform() < 0.18: ton = ton * np.array([1.0, 0.85, 0.7]) * 0.85      # feuilles plus mûres
    feuille(p, dirn, rng.uniform(0.085, 0.112), ton)
note('feuilles :', len(centres))

# --- herbes hautes
rng = np.random.default_rng(44)
for i in range(70):
    x0 = 0.5 + rng.normal(0, 0.09); hgt = rng.uniform(0.45, 0.97); pen = rng.normal(0, 0.18) + (x0 - 0.5) * 1.2
    pts = [np.array([x0 + pen * (t ** 2) * hgt, t * hgt]) for t in np.linspace(0, 1, 8)]
    k = rng.uniform(0.75, 1.15); vert = np.array([0.24, 0.36, 0.11]) * k; sec = np.array([0.58, 0.52, 0.30]) * k
    for j in range(len(pts) - 1):
        t = j / (len(pts) - 1); c = vert + (sec - vert) * sstep(0.35, 1.0, t) * rng.uniform(0.3, 1.0)
        trait('herbes', pts[j], pts[j + 1], 0.018 * (1 - t) + 0.002, 0.018 * (1 - (j + 1) / 7) + 0.001, c, 0.6)
note('herbes')

# --- brindilles nues
rng = np.random.default_rng(55)
def brindille(p, d, L, w, n):
    q = p + d * L; m = p + d * L * 0.5 + rot2(d, 1.57) * rng.normal(0, 0.01)
    courbe('brindilles', [p, m, q], w, w * 0.62, np.array([0.46, 0.41, 0.36]) * rng.uniform(0.85, 1.15), 0.6)
    if n == 0 or L < 0.03: return
    for k in range(rng.integers(2, 4)):
        s = rng.uniform(0.35, 1.0); a = rng.choice([-1, 1]) * rng.uniform(0.35, 0.8)
        brindille(p + d * L * s, nrm(rot2(d, a) + np.array([0, 0.15])), L * rng.uniform(0.45, 0.65), w * 0.62, n - 1)
brindille(np.array([0.5, 0.0]), np.array([0.0, 1.0]), 0.42, 0.02, 5)
note('brindilles')

# --- réduction, couleur prolongée sous le transparent (pas de liseré noir dans les mips), normales
def reduire(x):
    return x.reshape(x.shape[0] // 2, 2, x.shape[1] // 2, 2, *x.shape[2:]).mean((1, 3))
alp = reduire(ALP); colp = reduire(COL * ALP[..., None]); hg = reduire(HGT)
col = colp / np.maximum(alp, 1e-4)[..., None]
plein = alp > 0.02; rem = col.copy()
for s in (2, 6, 18, 48):
    num = gaussian(colp, s, channel_axis=-1); den = gaussian(alp, s)
    rem = np.where(plein[..., None], rem, np.where((den > 1e-4)[..., None], num / np.maximum(den, 1e-4)[..., None], rem))
    plein = plein | (den > 1e-3)
hgb = gaussian(hg, 1.2); nf = normales(hgb, 6.0, False)
nf[alp < 0.02] = (0.5, 0.5, 1.0)
alp_b = np.clip(alp * 1.15, 0, 1)    # bords un peu plus pleins : moins d'érosion dans les mips
P_FEUIL = dict(col=sauver('feuillage_couleur', np.dstack([rem, alp_b]), True), nrm=sauver('feuillage_normales', nf))
note('atlas du feuillage')

# =====================================================================================================
# 2. MATÉRIAUX
# =====================================================================================================
def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple([(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c] + [1.0])

IMG = {}
def img(chemin, couleur):
    if chemin not in IMG:
        im = bpy.data.images.load(chemin); im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
        im.alpha_mode = 'STRAIGHT'; im.pack(); IMG[chemin] = im
    return IMG[chemin]

MATS = {}
def materiau(nom, col, nrmp=None, rugp=None, teinte='#ffffff', decoupe=False, rug=0.8):
    m = bpy.data.materials.new(nom); m.use_nodes = True
    t = m.node_tree; n = t.nodes; l = t.links; n.clear()
    pb = n.new('ShaderNodeBsdfPrincipled'); out = n.new('ShaderNodeOutputMaterial'); l.new(pb.outputs[0], out.inputs['Surface'])
    tc = n.new('ShaderNodeTexImage'); tc.image = img(col, True)
    mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1.0
    l.new(tc.outputs['Color'], mx.inputs[6]); mx.inputs[7].default_value = srgb(teinte)
    l.new(mx.outputs[2], pb.inputs['Base Color'])
    pb.inputs['Metallic'].default_value = 0.0
    if rugp:
        tr = n.new('ShaderNodeTexImage'); tr.image = img(rugp, False)
        sp = n.new('ShaderNodeSeparateColor'); l.new(tr.outputs['Color'], sp.inputs[0]); l.new(sp.outputs[1], pb.inputs['Roughness'])
    else:
        pb.inputs['Roughness'].default_value = rug
    if nrmp:
        tn = n.new('ShaderNodeTexImage'); tn.image = img(nrmp, False)
        nm = n.new('ShaderNodeNormalMap'); l.new(tn.outputs['Color'], nm.inputs['Color']); l.new(nm.outputs[0], pb.inputs['Normal'])
    if decoupe:
        rd = n.new('ShaderNodeMath'); rd.operation = 'ROUND'; l.new(tc.outputs['Alpha'], rd.inputs[0]); l.new(rd.outputs[0], pb.inputs['Alpha'])
        m.use_backface_culling = False
        try: m.surface_render_method = 'DITHERED'
        except Exception: pass
    else:
        m.use_backface_culling = True
    MATS[nom] = dict(mat=m, mix=mx, pb=pb, teinte=teinte)
    return m

TEINTE_FEUILLES = '#d9822f'    # orange d'automne par défaut (le jeu change la teinte)
TEINTE_BUISSON = '#7d9a48'
materiau('ecorce', P_ECORCE['col'], P_ECORCE['nrm'], P_ECORCE['rug'], '#ece6e0')
materiau('ecorce_sapin', P_ECORCE['col'], P_ECORCE['nrm'], P_ECORCE['rug'], '#f2d6c4')
materiau('aiguilles', P_FEUIL['col'], P_FEUIL['nrm'], None, '#ffffff', True, 0.72)
materiau('feuilles', P_FEUIL['col'], P_FEUIL['nrm'], None, TEINTE_FEUILLES, True, 0.8)
materiau('brindilles', P_FEUIL['col'], P_FEUIL['nrm'], None, '#ffffff', True, 0.9)
materiau('feuillage_buisson', P_FEUIL['col'], P_FEUIL['nrm'], None, TEINTE_BUISSON, True, 0.7)
materiau('herbes', P_FEUIL['col'], P_FEUIL['nrm'], None, '#ffffff', True, 0.75)
materiau('souche_coupe', P_COUPE['col'], P_COUPE['nrm'], None, '#ffffff', False, 0.85)

# =====================================================================================================
# 3. GÉOMÉTRIE
# =====================================================================================================
class Bati:
    """Maillage en cours : sommets, triangles, UV, normales et couleurs par sommet, matériau par triangle."""
    def __init__(s): s.V, s.F, s.UV, s.N, s.C, s.M = [], [], [], [], [], []; s.n = 0
    def ajoute(s, V, F, UV, N, C, mat):
        V = np.asarray(V, float); F = np.asarray(F, int)
        s.V.append(V); s.F.append(F + s.n); s.UV.append(np.asarray(UV, float)); s.N.append(nrm(N))
        C = np.asarray(C, float)
        if C.ndim == 1: C = np.tile(C, (len(V), 1))
        s.C.append(C); s.M.append(np.full(len(F), mat)); s.n += len(V)
    def objet(s, nom, mats):
        V = np.concatenate(s.V); F = np.concatenate(s.F); UV = np.concatenate(s.UV); N = np.concatenate(s.N)
        C = np.concatenate(s.C); M = np.concatenate(s.M)
        me = bpy.data.meshes.new(nom)
        me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype(np.float32).ravel())
        me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.astype(np.int32).ravel())
        me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype=np.int32))
        me.update(calc_edges=True)
        for m in mats: me.materials.append(MATS[m]['mat'])
        me.polygons.foreach_set('material_index', M.astype(np.int32))
        me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
        uv = me.uv_layers.new(name='UVMap'); uv.data.foreach_set('uv', UV[F.ravel()].astype(np.float32).ravel())
        ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        ca.data.foreach_set('color', np.hstack([np.clip(C, 0, 1), np.ones((len(V), 1))]).astype(np.float32).ravel())
        me.color_attributes.active_color = ca
        me.validate()
        me.normals_split_custom_set_from_vertices([tuple(x) for x in N])
        ob = bpy.data.objects.new(nom, me); scene.collection.objects.link(ob)
        return ob

def cadres(P):
    T = nrm(np.gradient(P, axis=0))
    ref = np.array([1.0, 0, 0]) if abs(T[0][0]) < 0.9 else np.array([0, 1.0, 0])
    N = np.zeros_like(P); N[0] = nrm(ref - T[0] * (ref @ T[0]))
    for i in range(1, len(P)):
        v = N[i - 1] - T[i] * (N[i - 1] @ T[i]); N[i] = nrm(v)
    return T, N, np.cross(T, N)

def tube(B, P, R, cotes, mat, rng, bosse=0.06, evase=0.0, lobes=5, couleur=None, tuile=0.7):
    """Tube le long d'un chemin P (n, 3) de rayons R (n) : tronc, branche ou racine."""
    P = np.asarray(P, float); R = np.asarray(R, float); n = len(P)
    T, N, Bn = cadres(P)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    ku = max(1, int(round(2 * math.pi * R[0] / tuile)))
    per = 2 * math.pi * R[0] / ku
    ph = rng.uniform(0, 6.3, 3)
    V, UV, NN, C = [], [], [], []
    for i in range(n):
        for j in range(cotes + 1):
            a = 2 * math.pi * j / cotes; jj = j % cotes; aa = 2 * math.pi * jj / cotes
            off = math.cos(a) * N[i] + math.sin(a) * Bn[i]
            k = 1 + bosse * (math.sin(aa * 3 + ph[0] + s[i] * 2.1) * 0.6 + math.sin(aa * 5 + ph[1] - s[i] * 3.7) * 0.4)
            if evase > 0:
                fl = evase * math.exp(-s[i] / 0.35)
                k *= 1 + fl * (0.55 + 0.45 * math.cos(aa * lobes + ph[2]))
            V.append(P[i] + off * R[i] * k)
            UV.append((j / cotes * ku, s[i] / per))
            NN.append(off - T[i] * 0.15)
            C.append(couleur[i] if couleur is not None else (1, 1, 1))
    F = []
    for i in range(n - 1):
        for j in range(cotes):
            a = i * (cotes + 1) + j
            F += [(a, a + 1, a + cotes + 2), (a, a + cotes + 2, a + cotes + 1)]
    B.ajoute(V, F, UV, NN, C, mat)

def carte(B, centre_bas, axe_v, axe_u, L, W, case, mat, normale_f, couleur, rangs=3, courbe_v=0.0, bas=None):
    """Carte de feuillage (rangs x 2 sommets) : bas au point d'attache, haut vers axe_v ; courbe_v la fait plier."""
    u0, v0, u1, v1 = UVCASE[case]
    axe_v = nrm(axe_v); axe_u = nrm(axe_u); n_c = nrm(np.cross(axe_u, axe_v))
    V, UV, NN, C, F = [], [], [], [], []
    for i in range(rangs):
        t = i / (rangs - 1)
        c = centre_bas + axe_v * L * t + np.array([0, 0, -1.0]) * courbe_v * L * t * t
        for j, su in enumerate((-0.5, 0.5)):
            p = c + axe_u * W * su * (1 - 0.15 * t)
            V.append(p); UV.append((u0 + (u1 - u0) * (su + 0.5), v0 + (v1 - v0) * t))
            NN.append(normale_f(p, n_c)); C.append(couleur(p) if callable(couleur) else couleur)
    for i in range(rangs - 1):
        a = i * 2; F += [(a, a + 1, a + 3), (a, a + 3, a + 2)]
    B.ajoute(V, F, UV, NN, C, mat)

def mettre_a_hauteur(ob, h):
    zs = [v.co.z for v in ob.data.vertices]; k = h / max(zs)
    for v in ob.data.vertices: v.co *= k
    return k

def perp(d, rng):
    a = nrm(np.cross(d, rng.normal(0, 1, 3))); return a

OBJ = {}

# ---------------------------------------------------------------- sapin
def sapin(nom, H, graine, etage, nb, retombe, Lmax):
    rng = np.random.default_rng(graine); B = Bati()
    zt = np.linspace(0, H, 15)
    P = np.stack([0.03 * np.sin(zt * 1.3 + graine), 0.03 * np.cos(zt * 0.9 + graine), zt], 1)
    R = 0.2 * (1 - zt / H) ** 0.85 + 0.012
    ao = [(0.72 + 0.28 * min(1, z / 1.2),) * 3 for z in zt]
    tube(B, P, R, 8, 0, rng, 0.05, 0.6, 5, ao)
    def tronc_en(z): return np.array([0.03 * math.sin(z * 1.3 + graine), 0.03 * math.cos(z * 0.9 + graine), z])
    z = 0.85; phase = rng.uniform(0, 6.3)
    while z < H - 0.55:
        t = (z - 0.85) / (H - 1.4)
        L = (0.3 + Lmax * (1 - t) ** 1.08) * rng.uniform(0.92, 1.05)
        n_b = nb if t < 0.75 else nb - 1
        for k in range(n_b):
            a = phase + k * 2 * math.pi / n_b + rng.uniform(-0.25, 0.25)
            d = np.array([math.cos(a), math.sin(a), 0.0])
            base = tronc_en(z) + d * R[min(14, int(z / H * 14))] * 0.6
            e0 = 0.05 + 0.35 * t; dr = retombe * (1 - t) * L
            def chemin(s):
                return base + d * L * s + np.array([0, 0, 1.0]) * (L * e0 * s - dr * s * s + 0.18 * L * max(0, s - 0.75) ** 2)
            pts = np.array([chemin(s) for s in np.linspace(0, 1, 4)])
            if L > 1.4:
                tube(B, pts[[0, 2, 3]], np.array([0.03 * L, 0.014, 0.006]), 3, 0, rng, 0.0, 0.0, 5, [(0.7,) * 3] * 3)
            def couleur(p, k_=rng.uniform(0.88, 1.1)):
                rho = math.hypot(p[0], p[1]) / max(0.4, Lmax * (1 - (p[2] - 0.85) / H) + 0.3)
                f = (0.55 + 0.45 * min(1, rho) ** 1.2) * (0.85 + 0.15 * min(1, p[2] / H * 1.5)) * k_
                return (f, f, f)
            def normale(p, nc):
                ro = nrm(np.array([p[0], p[1], 0]) + 1e-6)
                return ro * 0.7 + np.array([0, 0, 0.6]) + nc * 0.15 * np.sign(nc[2] + 1e-6)
            # carte à plat sur toute la branche, deux cartes en toit et deux rameaux qui pendent (silhouette pleine de côté)
            u_h = nrm(np.cross(np.array([0, 0, 1.0]), d))
            carte(B, chemin(0.02), chemin(1.0) - chemin(0.02), u_h, L * 1.05, L * 0.85 + 0.2, 'aiguilles', 1, normale, couleur, 4, dr / max(L, 1e-3) * 0.3)
            cartes_t = ((-0.6, 0.25, 0.8, 0.62), (0.6, 0.25, 0.8, 0.62), (-1.25, 0.45, 0.6, 0.5), (1.25, 0.45, 0.6, 0.5))
            for roule, s0, lg, la in (cartes_t if t < 0.6 else cartes_t[:2]):
                uu = u_h * math.cos(roule) + np.array([0, 0, 1.0]) * math.sin(roule)
                carte(B, chemin(s0), chemin(1.02) - chemin(s0), uu, L * lg, L * la + 0.12, 'aiguilles', 1, normale, couleur, 3, dr / max(L, 1e-3) * 0.25)
        z += etage * rng.uniform(0.85, 1.15) * (1 - 0.3 * t); phase += rng.uniform(0.5, 1.2)
    # flèche
    for a in (0.0, math.pi / 2):
        u = np.array([math.cos(a), math.sin(a), 0])
        carte(B, tronc_en(H - 0.95), np.array([0, 0, 1.0]), u, 1.05, 0.55, 'aiguilles', 1,
              lambda p, nc: np.array([p[0], p[1], 0.3]) + np.array([0, 0, 0.6]), (0.95, 0.95, 0.95), 3)
    ob = B.objet(nom, ['ecorce_sapin', 'aiguilles'])
    mettre_a_hauteur(ob, H)
    OBJ[nom] = ob; note(nom, len(ob.data.polygons), 'triangles'); return ob

# ---------------------------------------------------------------- arbres à branches (feuillu, mort)
def squelette(rng, H_tronc, n1, L1, prof, ang1, tord, R0=0.2):
    """Liste de branches : (points, rayons, niveau). Croissance récursive simple."""
    br = []
    zt = np.linspace(0, H_tronc, 9)
    P = np.stack([0.05 * np.sin(zt * 1.7) + rng.normal(0, 0.01, 9) * zt, 0.04 * np.cos(zt * 1.1), zt], 1)
    R = R0 * (1 - zt / H_tronc * 0.45)
    br.append((P, R, 0))
    def pousse(p0, d, L, r0, niv):
        n = 5 if niv <= 1 else 4
        pts = [p0]; dd = d.copy()
        for i in range(1, n):
            dd = nrm(dd + rng.normal(0, tord, 3) + np.array([0, 0, 0.12 if niv > 0 else 0]))
            pts.append(pts[-1] + dd * L / (n - 1))
        pts = np.array(pts); rad = np.linspace(r0, r0 * 0.45, n)
        br.append((pts, rad, niv))
        if niv >= prof: return
        nk = rng.integers(2, 4)
        for k in range(nk):
            s = rng.uniform(0.45, 0.95); i = min(n - 2, int(s * (n - 1)))
            q = pts[i] + (pts[i + 1] - pts[i]) * (s * (n - 1) - i)
            tdir = nrm(pts[i + 1] - pts[i]); a = perp(tdir, rng)
            ang = rng.uniform(0.55, 0.95)
            nd = nrm(tdir * math.cos(ang) + a * math.sin(ang))
            pousse(q, nd, L * rng.uniform(0.5, 0.68), rad[i] * 0.62, niv + 1)
        # prolongement
        pousse(pts[-1], nrm(dd + rng.normal(0, 0.2, 3)), L * 0.55, rad[-1] * 0.9, niv + 1) if niv < prof - 1 and rng.uniform() < 0.5 else None
    sommet = P[-1]; td = nrm(P[-1] - P[-2])
    ph = rng.uniform(0, 6.3)
    for k in range(n1):
        a = ph + k * 2 * math.pi / n1 + rng.uniform(-0.3, 0.3)
        h = np.array([math.cos(a), math.sin(a), 0])
        an = ang1 * rng.uniform(0.8, 1.15)
        pousse(sommet - td * rng.uniform(0, 0.35), nrm(td * math.cos(an) + h * math.sin(an)), L1 * rng.uniform(0.85, 1.1), R0 * 0.55, 1)
    return br

COTES = {0: 10, 1: 7, 2: 5, 3: 3, 4: 3}

def feuillu(nom, H, graine, Ht, n1, L1, ang1, ncartes):
    rng = np.random.default_rng(graine); B = Bati()
    br = squelette(rng, Ht, n1, L1, 3, ang1, 0.22)
    for P, R, niv in br:
        cs = COTES[niv]
        if niv == 0:
            tube(B, P, R, cs, 0, rng, 0.06, 0.55, 5, [(0.72 + 0.28 * min(1, p[2] / 1.0),) * 3 for p in P])
        else:
            tube(B, P, R, cs, 0, rng, 0.04 if niv < 2 else 0.0, 0.0, 5, [(0.8,) * 3] * len(P))
    # houppier : cartes au bout des rameaux et le long des branches fines
    att = []
    for P, R, niv in br:
        if niv >= 2:
            for s in (0.5, 1.0): att.append((P[int(s * (len(P) - 1))], nrm(P[-1] - P[0]), niv))
    att = np.array([a[0] for a in att])
    ctr = (att.min(0) + att.max(0)) / 2; ray = np.maximum((att.max(0) - att.min(0)) / 2 * 0.92, 0.8)
    ray[:2] = max(ray[0], ray[1]) * np.array([1.0, 0.92]); ray[2] = max(ray[2], ray[0] * 0.72)
    def normale(p, nc):
        o = nrm((p - ctr) / ray ** 2)
        return o * 0.85 + nc * 0.15 * np.sign(nc @ o + 1e-6) + np.array([0, 0, 0.12])
    def coul_f(k_, h_):
        def f(p):
            q = np.linalg.norm((p - ctr) / ray)
            a = (0.38 + 0.62 * min(1, q) ** 1.6) * (0.85 + 0.15 * np.clip((p[2] - ctr[2]) / ray[2] + 0.6, 0, 1))
            return (a * k_ * h_[0], a * k_ * h_[1], a * k_ * h_[2])
        return f
    # cartes semées dans la coquille du houppier (plus dense vers le bord), dirigées depuis le bois le plus proche
    bois = np.concatenate([P for P, R, niv in br if niv >= 1])
    for i in range(ncartes):
        o = nrm(rng.normal(0, 1, 3)); o[2] *= 0.8
        if o[2] < -0.3: o[2] *= 0.5
        q = 1.0 - 0.5 * rng.uniform() ** 2
        p = ctr + nrm(o) * ray * q
        j = int(np.argmin(np.linalg.norm(bois - p, axis=1))); a0 = bois[j]
        d = nrm(nrm(p - a0 + 1e-6) * 0.6 + nrm(p - ctr) * 0.5 + rng.normal(0, 0.3, 3) + np.array([0, 0, 0.1]))
        u_ = perp(d, rng)
        Lc = rng.uniform(0.95, 1.3)
        k_ = rng.uniform(0.85, 1.1); h_ = (1.0, rng.uniform(0.92, 1.05), rng.uniform(0.9, 1.06))
        carte(B, p - d * Lc * 0.45, d, u_, Lc, Lc * 0.92, 'feuilles', 1, normale, coul_f(k_, h_), 3, 0.12)
    ob = B.objet(nom, ['ecorce', 'feuilles'])
    k = mettre_a_hauteur(ob, H)
    OBJ[nom] = ob; note(nom, len(ob.data.polygons), 'triangles')
    return ob, [(P * k, R * k, niv) for P, R, niv in br if niv <= 1]

def arbre_mort(nom, H, graine):
    rng = np.random.default_rng(graine); B = Bati()
    br = squelette(rng, 2.6, 3, 2.1, 3, 0.62, 0.38, 0.19)
    bouts = []
    for P, R, niv in br:
        tube(B, P, R, COTES[niv], 0, rng, 0.07 if niv < 2 else 0.0, 0.5 if niv == 0 else 0.0, 4,
             [(0.72 + 0.28 * min(1, p[2] / 1.0),) * 3 for p in P] if niv == 0 else [(0.85,) * 3] * len(P))
        if niv >= 2: bouts.append((P[-1], nrm(P[-1] - P[-2])))
    for p, d in bouts:
        for _ in range(2):
            dd = nrm(d + rng.normal(0, 0.3, 3)); u_ = perp(dd, rng); Lc = rng.uniform(0.6, 0.85)
            carte(B, p - dd * 0.05, dd, u_, Lc, Lc * 0.8, 'brindilles', 1, lambda q, nc: nc * 0.3 + np.array([0, 0, 0.5]), (0.9, 0.9, 0.9), 2)
    ob = B.objet(nom, ['ecorce', 'brindilles'])
    mettre_a_hauteur(ob, H); OBJ[nom] = ob; note(nom, len(ob.data.polygons), 'triangles'); return ob

def buisson(nom, graine):
    rng = np.random.default_rng(graine); B = Bati()
    ctr = np.array([0, 0, 0.55]); ray = np.array([0.85, 0.75, 0.62])
    for k in range(5):
        a = k * 1.26 + rng.uniform(-0.3, 0.3); d = nrm(np.array([math.cos(a) * 0.5, math.sin(a) * 0.5, 1]))
        P = np.array([d * s * 0.9 for s in np.linspace(0, 1, 3)]); tube(B, P, np.linspace(0.035, 0.012, 3), 3, 0, rng, 0, 0, 5, [(0.6,) * 3] * 3)
    def normale(p, nc): return nrm((p - ctr) / ray ** 2) * 0.85 + np.array([0, 0, 0.2])
    for i in range(78):
        o = nrm(rng.normal(0, 1, 3)); o[2] = abs(o[2]) * 0.9 + 0.1; o = nrm(o)
        p = ctr + o * ray * rng.uniform(0.25, 0.75); p[2] = max(p[2], 0.08)
        d = nrm(o + rng.normal(0, 0.5, 3)); u_ = perp(d, rng); Lc = rng.uniform(0.5, 0.7)
        q = np.linalg.norm((p - ctr) / ray); kk = rng.uniform(0.85, 1.1)
        f = (0.42 + 0.58 * min(1, q * 1.2)) * kk * (0.75 + 0.25 * min(1, p[2] / 0.8))
        carte(B, p - d * 0.25, d, u_, Lc, Lc * 0.9, 'feuilles', 1, normale, (f, f * rng.uniform(0.95, 1.05), f), 2)
    ob = B.objet(nom, ['ecorce', 'feuillage_buisson'])
    mettre_a_hauteur(ob, 1.2); OBJ[nom] = ob; note(nom, len(ob.data.polygons), 'triangles'); return ob

def herbes(nom, graine):
    rng = np.random.default_rng(graine); B = Bati()
    for k in range(7):
        a = k * 2 * math.pi / 7 * 0.5 + rng.uniform(-0.2, 0.2)
        u_ = np.array([math.cos(a), math.sin(a), 0]); out = nrm(np.cross(u_, [0, 0, 1])) * rng.choice([-1, 1])
        Lh = rng.uniform(0.6, 0.78)
        carte(B, out * 0.04, nrm(np.array([0, 0, 1.0]) + out * 0.25), u_, Lh, 0.55, 'herbes', 0,
              lambda p, nc: np.array([p[0], p[1], 0]) * 1.5 + np.array([0, 0, 1.0]),
              lambda p: ((0.55 + 0.45 * min(1, p[2] / 0.4)),) * 3, 4, 0.15)
    ob = B.objet(nom, ['herbes'])
    OBJ[nom] = ob; note(nom, len(ob.data.polygons), 'triangles'); return ob

def souche(nom, graine):
    rng = np.random.default_rng(graine); B = Bati()
    zt = np.linspace(0, 0.42, 5); P = np.stack([0 * zt, 0 * zt, zt], 1); R = np.full(5, 0.26)
    tube(B, P, R, 12, 0, rng, 0.06, 0.7, 5, [(0.6 + 0.4 * z / 0.42,) * 3 for z in zt])
    # dessus coupé en biais, cernes
    n = 12; ctr = np.array([0, 0, 0.42]); V = [ctr + np.array([0, 0, 0.02])]; UV = [(0.5, 0.5)]
    for j in range(n + 1):
        a = 2 * math.pi * j / n
        k = 1 + 0.06 * (math.sin(a * 3) * 0.6 + math.sin(a * 5) * 0.4)
        V.append(ctr + np.array([math.cos(a) * 0.26 * k, math.sin(a) * 0.26 * k, 0.04 * math.cos(a) + rng.uniform(-0.01, 0.01)]))
        UV.append((0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)))
    F = [(0, j, j + 1) for j in range(1, n + 1)]
    B.ajoute(V, F, UV, [(0, 0, 1)] * len(V), (1, 1, 1), 1)
    for k in range(4):   # racines
        a = k * 1.57 + rng.uniform(-0.3, 0.3); d = np.array([math.cos(a), math.sin(a), 0])
        P = np.array([d * 0.15 + [0, 0, 0.12], d * 0.42 + [0, 0, 0.03], d * 0.62 + [0, 0, -0.04]])
        tube(B, P, [0.09, 0.06, 0.02], 5, 0, rng, 0.05, 0, 5, [(0.6,) * 3] * 3)
    ob = B.objet(nom, ['ecorce', 'souche_coupe'])
    OBJ[nom] = ob; note(nom, len(ob.data.polygons), 'triangles'); return ob

sapin('sapin_a', 6.9, 101, 0.36, 6, 0.32, 1.75)
sapin('sapin_b', 7.6, 202, 0.34, 5, 0.48, 1.95)
_, BR_A = feuillu('feuillu_a', 5.6, 303, 2.2, 4, 1.8, 0.62, 300)
_, BR_B = feuillu('feuillu_b', 5.1, 404, 1.9, 3, 1.85, 0.72, 290)
arbre_mort('arbre_mort', 5.4, 505)
buisson('buisson', 606)
herbes('herbes', 707)
souche('souche', 808)

# =====================================================================================================
# 4. VERSIONS ÉLOIGNÉES : plans croisés, image rendue par Cycles (vue de face et de côté)
# =====================================================================================================
# case : (colonne px, ligne px depuis le haut, largeur px, hauteur px) dans l'atlas 1024 ; largeur du cadre en mètres
CASES = {
    'sapin_a': [(0, 0, 256, 512), (256, 0, 256, 512), 4.4],
    'sapin_b': [(512, 0, 256, 512), (768, 0, 256, 512), 4.4],
    'feuillu_a': [(0, 512, 256, 320), (256, 512, 256, 320), 6.0],
    'feuillu_b': [(512, 512, 256, 320), (768, 512, 256, 320), 6.0],
    'arbre_mort': [(0, 832, 128, 192), (128, 832, 128, 192), 3.8],
    'buisson': [(256, 832, 256, 192), (512, 832, 256, 192), 2.2],
}
CROWN_SEUL = ('feuillu_a', 'feuillu_b', 'buisson')
ATLAS = np.zeros((1024, 1024, 4))

scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.cycles.samples = 28; scene.cycles.use_denoising = False
scene.cycles.transparent_max_bounces = 24; scene.cycles.max_bounces = 4
scene.render.film_transparent = True
scene.view_settings.view_transform = 'Standard'; scene.view_settings.look = 'None'
scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_mode = 'RGBA'
monde = bpy.data.worlds.new('monde'); monde.use_nodes = True; scene.world = monde
bg = monde.node_tree.nodes.get('Background'); bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = 1.0
sol_d = bpy.data.lights.new('haut', 'SUN'); sol_d.energy = 1.6; sol_d.angle = math.radians(40)
sol_o = bpy.data.objects.new('haut', sol_d); scene.collection.objects.link(sol_o); sol_o.rotation_euler = (math.radians(20), 0, 0)
cam_d = bpy.data.cameras.new('cam'); cam_d.type = 'ORTHO'; cam = bpy.data.objects.new('cam', cam_d)
scene.collection.objects.link(cam); scene.camera = cam

transp = bpy.data.materials.new('invisible'); transp.use_nodes = True
tn = transp.node_tree.nodes; tn.clear(); tt = tn.new('ShaderNodeBsdfTransparent'); to = tn.new('ShaderNodeOutputMaterial')
transp.node_tree.links.new(tt.outputs[0], to.inputs['Surface'])

def rendre_case(nom, case, vue, Wm):
    c0, r0, w, h = case
    Hm = Wm * h / w
    scene.render.resolution_x, scene.render.resolution_y = w, h; scene.render.resolution_percentage = 100
    cam_d.ortho_scale = max(Wm, Hm)
    if vue == 'face':
        cam.location = (0, -30, Hm / 2); cam.rotation_euler = (math.radians(90), 0, 0)
    else:
        cam.location = (30, 0, Hm / 2); cam.rotation_euler = (math.radians(90), 0, math.radians(90))
    cam_d.clip_end = 100
    p = os.path.join(TMP, 'loin-%s-%s.png' % (nom, vue)); scene.render.filepath = p
    bpy.ops.render.render(write_still=True)
    im = np.asarray(Image.open(p).convert('RGBA'), float) / 255.0
    if nom == 'arbre_mort': im[..., :3] *= 0.62   # bois nu rendu sous un ciel blanc : trop pâle sans cela
    im[:2, :, 3] = 0; im[-2:, :, 3] = 0; im[:, :2, 3] = 0; im[:, -2:, 3] = 0   # bord vide : rien ne bave d'une case à l'autre
    ATLAS[r0:r0 + h, c0:c0 + w] = im
    note('image éloignée', nom, vue)

for nom, (cf, cs, Wm) in CASES.items():
    for o in OBJ.values(): o.hide_render = True
    ob = OBJ[nom]; ob.hide_render = False
    gardes = list(ob.data.materials)
    if nom in CROWN_SEUL:
        ob.data.materials[0] = transp
    # feuillage du feuillu rendu en teinte neutre (le jeu le teinte)
    for k in ('feuilles', 'feuillage_buisson'):
        MATS[k]['mix'].inputs[7].default_value = (1, 1, 1, 1)
    rendre_case(nom, cf, 'face', Wm); rendre_case(nom, cs, 'cote', Wm)
    for i, m in enumerate(gardes): ob.data.materials[i] = m
    MATS['feuilles']['mix'].inputs[7].default_value = srgb(TEINTE_FEUILLES)
    MATS['feuillage_buisson']['mix'].inputs[7].default_value = srgb(TEINTE_BUISSON)
for o in OBJ.values(): o.hide_render = False

# couleur prolongée sous le transparent, alpha franc
a = ATLAS[..., 3]; c = ATLAS[..., :3]; plein = a > 0.02; rem = c.copy(); cp = c * a[..., None]
for s in (2, 6, 18):
    num = gaussian(cp, s, channel_axis=-1); den = gaussian(a, s)
    rem = np.where(plein[..., None], rem, np.where((den > 1e-4)[..., None], num / np.maximum(den, 1e-4)[..., None], rem))
    plein = plein | (den > 1e-3)
rem = np.clip(rem * 1.3, 0, 1)   # l'image éloignée est relue sous la lumière du jeu : on rend l'albédo, pas l'éclairage du rendu
P_LOIN = sauver('loin_couleur', np.dstack([rem, np.clip(a * 1.2, 0, 1)]), True)
materiau('loin', P_LOIN, None, None, '#ffffff', True, 0.85)
materiau('loin_feuilles', P_LOIN, None, None, TEINTE_FEUILLES, True, 0.75)
materiau('loin_buisson', P_LOIN, None, None, TEINTE_BUISSON, True, 0.8)

def plans_croises(nom, mat, nu, nv, tronc=None):
    cf, cs, Wm = CASES[nom]; B = Bati()
    for case, axe in ((cf, np.array([1.0, 0, 0])), (cs, np.array([0, 1.0, 0]))):
        c0, r0, w, h = case; Hm = Wm * h / w
        u0, u1 = (c0 + 1) / 1024, (c0 + w - 1) / 1024; v1, v0 = 1 - (r0 + 1) / 1024, 1 - (r0 + h - 1) / 1024
        V, UV, NN, F = [], [], [], []
        for i in range(nv + 1):
            for j in range(nu + 1):
                x = (j / nu - 0.5) * Wm; z = i / nv * Hm
                p = axe * x + np.array([0, 0, z]); V.append(p)
                UV.append((u0 + (u1 - u0) * j / nu, v0 + (v1 - v0) * i / nv))
                NN.append(np.array([p[0], p[1], 0]) / (Wm * 0.5) * 0.8 + np.array([0, 0, 0.6]))
        for i in range(nv):
            for j in range(nu):
                a = i * (nu + 1) + j; F += [(a, a + 1, a + nu + 2), (a, a + nu + 2, a + nu + 1)]
        B.ajoute(V, F, UV, NN, (1, 1, 1), 1 if tronc is not None else 0)
    mats = [mat]
    if tronc is not None:
        rng = np.random.default_rng(9)
        for P, R, niv in tronc:
            idx = np.linspace(0, len(P) - 1, 3).astype(int)
            tube(B, P[idx], R[idx], 6 if niv == 0 else 4, 0, rng, 0, 0, 5, [(0.75,) * 3] * 3)
        mats = ['ecorce', mat]
    ob = B.objet(nom + '_loin', mats); OBJ[nom + '_loin'] = ob
    note(nom + '_loin', len(ob.data.polygons), 'triangles')

plans_croises('sapin_a', 'loin', 5, 10)
plans_croises('sapin_b', 'loin', 5, 10)
plans_croises('feuillu_a', 'loin_feuilles', 5, 6, BR_A)
plans_croises('feuillu_b', 'loin_feuilles', 5, 6, BR_B)
plans_croises('arbre_mort', 'loin', 6, 8)
plans_croises('buisson', 'loin_buisson', 3, 2)

# =====================================================================================================
# 5. EXPORT
# =====================================================================================================
os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
for o in list(bpy.context.selected_objects): o.select_set(False)
for o in OBJ.values(): o.select_set(True)
bpy.context.view_layer.objects.active = OBJ['sapin_a']
bpy.ops.export_scene.gltf(filepath=SORTIE, export_format='GLB', use_selection=True,
                          export_image_format='JPEG', export_jpeg_quality=88, export_image_quality=88,
                          export_vertex_color='ACTIVE', export_normals=True, export_yup=True, export_apply=False,
                          export_animations=False)
tri = {k: len(o.data.polygons) for k, o in OBJ.items()}
note('GLB écrit : %s (%.2f Mo)' % (SORTIE, os.path.getsize(SORTIE) / 1e6))
for k, v in tri.items(): note('  %-16s %5d triangles' % (k, v))

# =====================================================================================================
# 6. APERÇU (Cycles, petit)
# =====================================================================================================
if APERCUS:
    Image.fromarray(np.clip(ATLAS * 255, 0, 255).astype(np.uint8)).save(os.path.join(APERCUS, 'tex-loin-brut.png'))
    pos = {'sapin_a': (-9, 4), 'sapin_b': (-4.5, 6), 'feuillu_a': (0.5, 3), 'feuillu_b': (6, 5),
           'arbre_mort': (10.5, 6), 'buisson': (3.5, -1), 'herbes': (-1.5, -2.5), 'souche': (-5, -1.5)}
    for k, o in OBJ.items():
        if k in pos: o.location = (pos[k][0], pos[k][1], 0)
        else: o.hide_render = True
    bpy.ops.mesh.primitive_plane_add(size=60); solp = bpy.context.active_object
    ms = bpy.data.materials.new('sol'); ms.use_nodes = True
    ms.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.09, 0.08, 0.06, 1)
    solp.data.materials.append(ms)
    scene.render.film_transparent = False
    bg.inputs[0].default_value = (0.55, 0.68, 0.9, 1); bg.inputs[1].default_value = 0.7
    sol_d.energy = 3.5; sol_d.angle = math.radians(3); sol_o.rotation_euler = (math.radians(50), 0, math.radians(35))
    sol_d.color = (1.0, 0.9, 0.78)
    cam_d.type = 'PERSP'; cam_d.lens = 30
    cam.location = (0.5, -17, 3.2); cam.rotation_euler = (math.radians(84), 0, 0)
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    scene.cycles.samples = 16; scene.view_settings.view_transform = 'AgX'
    scene.render.filepath = os.path.join(APERCUS, 'cycles-ensemble.png')
    bpy.ops.render.render(write_still=True); note('aperçu Cycles')
note('fini')
