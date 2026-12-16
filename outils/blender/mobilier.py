# Mobilier de rue et gravats pour « Dernier toit », bâti de zéro par script Blender.
# Lancer :  <python avec bpy, numpy, scipy, scikit-image> outils/blender/mobilier.py [--apercus DOSSIER] [--atlas-seul]
# Sortie : modeles/mobilier.glb (un objet nommé par meuble, chacun à l'origine, posé au sol).
# Méthode : formes dures en bmesh (boîtes biseautées, profils tournés, tubes le long d'un chemin, tôles ondulées),
# un atlas 2048 partagé fait en numpy (couleur, rugosité et métal, normales), ombre de cavité cuite par Cycles
# dans les couleurs de sommets. Hasard à graine fixe : même script, même fichier.
import bpy, bmesh, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix
from scipy.ndimage import zoom, gaussian_filter
from skimage.draw import polygon as dpoly, disk as ddisk, line_aa

T0 = time.time()
ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.abspath(os.path.join(ICI, '..', '..'))
SORTIE = os.path.join(DEPOT, 'modeles', 'mobilier.glb')
APERCUS = sys.argv[sys.argv.index('--apercus') + 1] if '--apercus' in sys.argv else None
ATLAS_SEUL = '--atlas-seul' in sys.argv
def note(*a): print('[%6.1f s]' % (time.time() - T0), *a, flush=True)

# =====================================================================================================
# 1. ATLAS 2048 : 16 cases de 512 (4 x 4). Rangée 0 en bas (v croissant vers le haut, comme les UV).
# =====================================================================================================
TEX, CASE = 2048, 512
CASES = ['baril', 'beton', 'brique', 'bois',
         'acier', 'rouille', 'caoutchouc', 'orange',
         'toile', 'zinc', 'vert', 'jaune',
         'etiquette', 'picto', 'verre', 'noir']
# Régions (u0, v0, largeur, hauteur) en fraction de l'atlas ; une case entière ou un morceau de case.
REG = {}
for i, nom in enumerate(CASES):
    REG[nom] = ((i % 4) / 4, (i // 4) / 4, .25, .25)
u0, v0 = REG['etiquette'][:2]
REG['etiquette'] = (u0, v0 + .125, .25, .125)          # moitié haute : peinture du baril avec l'étiquette de danger
REG['bande'] = (u0, v0, .125, .125)                    # bande blanche réfléchissante (cône)
REG['rayures'] = (u0 + .125, v0, .125, .125)           # rayures jaunes et noires (barricade)
u0, v0 = REG['verre'][:2]
REG['l_rouge'] = (u0, v0 + .125, .125, .125); REG['l_jaune'] = (u0 + .125, v0 + .125, .125, .125)
REG['l_vert'] = (u0, v0, .125, .125); REG['lanterne'] = (u0 + .125, v0, .125, .125)
# Taille réelle (m) que couvre une case pleine : densité de texture commune
METRES = dict(baril=2.7, beton=2.4, brique=.9, bois=1.6, acier=1.8, rouille=1.6, caoutchouc=1.6, orange=1.0,
              toile=1.0, zinc=1.8, vert=2.2, jaune=1.2, noir=1.2)

RNG = np.random.default_rng(1171)
N = CASE
def vbruit(cells, n=N, ar=1.0):
    g = RNG.random((max(2, int(cells * ar)), cells))
    z = zoom(g, (n / g.shape[0], n / g.shape[1]), order=3, mode='grid-wrap', grid_mode=True)
    return z[:n, :n]
def fbm(cells, oct=5, pers=.5, n=N, ar=1.0):
    s = np.zeros((n, n)); a = 1.0; t = 0.0
    for o in range(oct):
        s += a * vbruit(cells * 2 ** o, n, ar); t += a; a *= pers
    s /= t
    s = (s - s.min()) / (s.max() - s.min() + 1e-9)
    return s
def sst(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)
def hexa(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
def melange(a, b, f):
    f = f[..., None] if np.ndim(f) == 2 else f
    return a * (1 - f) + b * f
def plein(c, n=N):
    return np.ones((n, n, 3)) * np.asarray(c)
def rayures_fines(n, nb, long_, larg, rng):
    m = np.zeros((n, n))
    for _ in range(nb):
        r0, c0 = rng.integers(0, n, 2); a = rng.random() * 6.3; L = rng.integers(long_ // 3, long_)
        r1 = int(np.clip(r0 + math.sin(a) * L, 0, n - 1)); c1 = int(np.clip(c0 + math.cos(a) * L, 0, n - 1))
        rr, cc, val = line_aa(int(r0), int(c0), r1, c1); m[rr, cc] = np.maximum(m[rr, cc], val)
    if larg > 1: m = np.clip(gaussian_filter(m, larg * .5) * larg * 1.5, 0, 1)
    return m
def coulures(n, masque, long_=40):
    # traînées vers le bas (v décroissant = rangées plus basses) sous les taches
    out = masque.copy()
    for k in range(1, long_, 2):
        out[:-k, :] = np.maximum(out[:-k, :], masque[k:, :] * (1 - k / long_) * .8)
    s = vbruit(90, n, .08)  # traînées verticales irrégulières
    return out * sst(.35, .75, s)

def peinture(base, var, n=N, ecaille=.7, rouille=.66, rayures=260, graine=0):
    """Peinture usée sur acier : couleur, rugosité, métal, hauteur."""
    rng = np.random.default_rng(graine)
    f = fbm(6, 5, n=n); g = fbm(24, 4, n=n)
    col = melange(plein(base, n), plein(var, n), f * .8 + g * .2)
    rg = .42 + .12 * g; mt = np.zeros((n, n)); h = np.zeros((n, n))
    # éclats de peinture : acier nu
    ec = sst(ecaille, ecaille + .04, fbm(14, 5, n=n)) * sst(.4, .6, fbm(40, 3, n=n))
    sc = rayures_fines(n, rayures * 2, 22, 1, rng) * .8
    nu = np.clip(ec + sc * .9, 0, 1)
    acier = melange(plein(hexa('#5a5856'), n), plein(hexa('#8a8884'), n), g)
    # rouille en plaques et coulures
    ro = sst(rouille, rouille + .08, fbm(5, 6, n=n))
    ro = np.clip(ro + coulures(n, ro, 60) * .7, 0, 1)
    c_ro = melange(plein(hexa('#4a2412'), n), plein(hexa('#8a4a1e'), n), fbm(30, 4, n=n))
    col = melange(col, acier, nu); col = melange(col, c_ro, ro)
    rg = rg * (1 - nu) + .35 * nu; rg = rg * (1 - ro) + (.8 + .15 * g) * ro
    mt = .85 * nu * (1 - ro) + .25 * ro
    h = -.6 * ec - .25 * sc + .35 * ro * fbm(60, 3, n=n) - .2 * ro
    # salissure générale
    sal = fbm(4, 4, n=n); col *= (.82 + .18 * sal)[..., None]
    return col, rg, mt, h

def t_baril():  return peinture(hexa('#8e1c12'), hexa('#b02a1a'), graine=1)
def t_vert():   return peinture(hexa('#1a3a24'), hexa('#28503a'), ecaille=.72, rouille=.62, graine=2)
def t_jaune():  return peinture(hexa('#c8920e'), hexa('#e0b020'), ecaille=.7, rouille=.76, graine=3)
def t_acier():  return peinture(hexa('#2a2e30'), hexa('#3a3f40'), ecaille=.74, rouille=.68, rayures=120, graine=4)

def t_beton():
    f = fbm(5, 6); g = fbm(70, 3); s = vbruit(200)
    col = melange(plein(hexa('#77746c'), N), plein(hexa('#9c988e'), N), f * .7 + g * .3)
    agg = sst(.72, .8, s); col = melange(col, plein(hexa('#b8b4aa'), N), agg * .5)
    agg2 = sst(.75, .82, vbruit(160)); col = melange(col, plein(hexa('#4a4844'), N), agg2 * .45)
    pores = (RNG.random((N, N)) > .9965).astype(float); pores = np.clip(gaussian_filter(pores, 1.2) * 9, 0, 1)
    col *= (1 - .5 * pores)[..., None]
    tache = sst(.55, .8, fbm(3, 5)); col *= (1 - .25 * tache)[..., None]
    h = .5 * g + .3 * agg - .9 * pores + .3 * f
    return col, .86 + .1 * g, np.zeros((N, N)), h
def t_brique():
    f = fbm(6, 5); g = fbm(50, 4)
    col = melange(plein(hexa('#6e2a1a'), N), plein(hexa('#a04a2c'), N), f)
    col = melange(col, plein(hexa('#3a1a12'), N), sst(.6, .9, g) * .4)
    mortier = sst(.66, .72, fbm(8, 5)); col = melange(col, plein(hexa('#8c887c'), N), mortier * .85)
    eclat = sst(.78, .82, fbm(20, 4)); col = melange(col, plein(hexa('#c0704a'), N), eclat * .5)
    h = .4 * g + .5 * mortier - .6 * eclat
    return col, .88 + .08 * g, np.zeros((N, N)), h
def t_bois():
    v = np.linspace(0, 1, N)[:, None] * np.ones((1, N)); u = np.ones((N, 1)) * np.linspace(0, 1, N)[None, :]
    warp = fbm(3, 4) * .9 + fbm(10, 3) * .25
    grain = (.5 + .5 * np.sin((v * 16 + warp) * 2 * math.pi)) ** 3
    g = RNG.random((260, 6)); fibres = zoom(g, (N / 260, N / 6), order=3, mode='grid-wrap', grid_mode=True)[:N, :N]
    fibres = (fibres - fibres.min()) / (fibres.max() - fibres.min())
    col = melange(plein(hexa('#7a5e3c'), N), plein(hexa('#a08058'), N), fibres * .7 + fbm(5, 4) * .3)
    col = melange(col, plein(hexa('#4a3622'), N), grain * .55)
    gris = sst(.4, .8, fbm(5, 5)); col = melange(col, plein(hexa('#7a756a'), N), gris * .55)
    # noeuds
    for _ in range(6):
        r, c = RNG.integers(0, N, 2); rr, cc = ddisk((r, c), RNG.integers(5, 12), shape=(N, N))
        col[rr, cc] *= .55
    sal = fbm(3, 4); col *= (.8 + .2 * sal)[..., None]
    h = .5 * grain + .4 * fibres
    return col, .78 + .12 * fibres, np.zeros((N, N)), h
def t_rouille():
    f = fbm(8, 6); g = fbm(40, 4); p = fbm(120, 2)
    col = melange(plein(hexa('#3a1c10'), N), plein(hexa('#8c4818'), N), f * .6 + g * .4)
    col = melange(col, plein(hexa('#b0682a'), N), sst(.7, .9, g) * .5)
    col = melange(col, plein(hexa('#26201c'), N), sst(.6, .8, fbm(5, 4)) * .5)
    h = .6 * g + .5 * p - .5 * sst(.7, .8, p)
    return col, .78 + .15 * g, .25 + .2 * (1 - f), h
def t_caoutchouc():
    f = fbm(10, 5); g = fbm(80, 3)
    col = plein(hexa('#141414'), N) * (.85 + .3 * f)[..., None]
    poussiere = sst(.6, .85, fbm(5, 5)); col = melange(col, plein(hexa('#55504a'), N), poussiere * .5)
    return col, .88 + .08 * g, np.zeros((N, N)), .4 * g + .2 * f
def t_orange():
    f = fbm(6, 5); g = fbm(60, 3)
    col = melange(plein(hexa('#d8460a'), N), plein(hexa('#f06418'), N), f)
    sal = sst(.5, .85, fbm(4, 5)); col = melange(col, plein(hexa('#4a3a2a'), N), sal * .45)
    sc = rayures_fines(N, 120, 40, 1, np.random.default_rng(7)); col = melange(col, plein(hexa('#f0a070'), N), sc * .5)
    return col, .45 + .2 * sal + .1 * g, np.zeros((N, N)), .2 * g - .3 * sc
def t_toile():
    v = np.linspace(0, 1, N)[:, None] * np.ones((1, N)); u = np.ones((N, 1)) * np.linspace(0, 1, N)[None, :]
    k = 2 * math.pi * 90
    tr = .5 + .5 * np.sin(u * k) * np.sign(np.sin(v * k / 2 + .3))
    ch = .5 + .5 * np.sin(v * k) * np.sign(np.sin(u * k / 2))
    tissage = np.maximum(tr, ch)
    f = fbm(6, 5)
    col = melange(plein(hexa('#5c5648'), N), plein(hexa('#7c7462'), N), f * .5 + tissage * .5)
    sal = sst(.5, .85, fbm(4, 5)); col = melange(col, plein(hexa('#3e3628'), N), sal * .5)
    return col, .95 + 0 * f, np.zeros((N, N)), .7 * tissage + .3 * f
def t_zinc():
    # paillettes de galvanisation : cellules aplaties
    cel = zoom(RNG.random((48, 48)), N / 48, order=0)[:N, :N]
    f = fbm(6, 5); g = fbm(50, 3)
    col = melange(plein(hexa('#6a6e70'), N), plein(hexa('#9a9ea0'), N), cel * .4 + f * .6)
    blanc = sst(.65, .8, fbm(10, 5)); col = melange(col, plein(hexa('#b8b8b0'), N), blanc * .5)
    ro = sst(.7, .78, fbm(5, 6)); ro = np.clip(ro + coulures(N, ro, 70) * .6, 0, 1)
    c_ro = melange(plein(hexa('#5a2a12'), N), plein(hexa('#9a5420'), N), g)
    col = melange(col, c_ro, ro)
    return col, .4 + .15 * cel + .4 * ro, .85 * (1 - ro) + .2 * ro, .2 * cel + .4 * ro * g
def t_noir():
    f = fbm(6, 5); r = 1 - np.abs(fbm(10, 5) - .5) * 2
    col = plein(hexa('#0c0d0e'), N) * (.8 + .4 * f)[..., None]
    sal = sst(.6, .85, fbm(4, 4)); col = melange(col, plein(hexa('#3a3630'), N), sal * .35)
    return col, .28 + .3 * sal + .1 * r, np.zeros((N, N)), .8 * sst(.6, 1, r)

def t_etiquette():
    # 512 x 256 : peinture rouge du baril, étiquette blanche en losange, pictogramme inventé (flamme à trois pointes sur une barre)
    col, rg, mt, h = t_baril()
    col, rg, mt, h = col[:256], rg[:256], mt[:256], h[:256]
    n0, n1 = 256, 512
    cx, cy = n1 // 2, n0 // 2
    def los(r):
        return dpoly([cy - r, cy, cy + r, cy], [cx, cx + r, cx, cx - r], shape=(n0, n1))
    lab = np.zeros((n0, n1))
    rr, cc = los(118); lab[rr, cc] = 1
    blanc = np.zeros((n0, n1)); rr, cc = los(110); blanc[rr, cc] = 1
    orange = np.zeros((n0, n1)); rr, cc = los(100); orange[rr, cc] = 1
    noir = np.zeros((n0, n1))
    # flamme stylisée (rangée = v : le haut de l'image est en rangée haute)
    fl = [(-50, 0), (-20, -30), (10, -42), (-5, -18), (30, -10), (8, 0), (40, 14), (0, 20), (18, 36), (-20, 30), (-50, 22)]
    rr, cc = dpoly([cy + p[0] * -1 + 10 for p in fl], [cx + p[1] for p in fl], shape=(n0, n1)); noir[rr, cc] = 1
    rr, cc = dpoly([cy - 48, cy - 48, cy - 60, cy - 60], [cx - 46, cx + 46, cx + 46, cx - 46], shape=(n0, n1)); noir[rr, cc] = 1
    # cadre noir du losange
    cadre = np.zeros((n0, n1)); rr, cc = los(96); cadre[rr, cc] = 1; rr, cc = los(90); cadre[rr, cc] = 0
    noir = np.maximum(noir, cadre)
    usure = sst(.45, .7, fbm(16, 5, n=512)[:256]) * .8
    c_lab = plein(hexa('#e8e2d0'), 512)[:256]
    c_lab = melange(c_lab, plein(hexa('#e86a10'), 512)[:256], orange)
    c_lab = melange(c_lab, plein(hexa('#161412'), 512)[:256], noir)
    m = lab * (1 - usure * (1 - blanc * 0))
    m = lab * np.clip(1 - usure * .9, 0, 1)
    col = melange(col, c_lab * .9, m)
    rg = rg * (1 - m) + .55 * m; mt = mt * (1 - m); h = h + .15 * m
    return col, rg, mt, h
def t_bande():
    n = 256; f = fbm(8, 5, n=n)
    col = melange(plein(hexa('#d8d8d2'), n), plein(hexa('#f4f4ee'), n), f)
    sal = sst(.55, .85, fbm(4, 5, n=n)); col = melange(col, plein(hexa('#5a5248'), n), sal * .5)
    # micro-prismes
    v, u = np.mgrid[0:n, 0:n]; pr = (np.sin(u * .9) * np.sin(v * .9) > 0).astype(float)
    return col, .35 + .2 * sal, np.zeros((n, n)), .3 * pr
def t_rayures():
    n = 256; v, u = np.mgrid[0:n, 0:n]
    s = ((u + v) // 32) % 2
    col = np.where(s[..., None] > 0, hexa('#d8a010'), hexa('#141210'))
    usure = sst(.55, .75, fbm(12, 5, n=n)); col = melange(col, plein(hexa('#6a5a40'), n), usure * .6)
    return col, .55 + .3 * usure, np.zeros((n, n)), -.3 * usure
def t_picto():
    # face du panneau : losange jaune (toute la case : la plaque est un losange posé sur la case), bord noir,
    # silhouette inventée d'un mort-vivant qui marche bras tendus ; trous de balles, rayures
    n = N; col = plein(hexa('#e0b010'), n); f = fbm(6, 5)
    col = melange(col, plein(hexa('#f0c828'), n), f * .5)
    cy = cx = n // 2
    def los(r): return dpoly([cy - r, cy, cy + r, cy], [cx, cx + r, cx, cx - r], shape=(n, n))
    noir = np.zeros((n, n))
    rr, cc = los(236); noir[rr, cc] = 1; rr, cc = los(222); noir[rr, cc] = 0
    rr, cc = los(214); noir[rr, cc] = 1; rr, cc = los(204); noir[rr, cc] = 0
    # silhouette (coordonnées : y vers le haut, depuis le centre)
    def poly(pts):
        rr, cc = dpoly([cy + p[1] for p in pts], [cx + p[0] for p in pts], shape=(n, n)); noir[rr, cc] = 1
    rr, cc = ddisk((cy + 78, cx - 18), 22, shape=(n, n)); noir[rr, cc] = 1          # tête penchée
    poly([(-36, 56), (0, 52), (8, 10), (-4, -40), (-34, -36), (-40, 10)])            # torse
    poly([(-8, 46), (84, 50), (86, 36), (-4, 30)])                                    # bras tendu haut
    poly([(-10, 28), (78, 24), (80, 12), (-8, 12)])                                   # bras tendu bas
    poly([(-30, -34), (-8, -38), (-30, -110), (-50, -106)])                           # jambe arrière
    poly([(-14, -36), (6, -40), (40, -104), (22, -112)])                              # jambe avant
    poly([(-50, -106), (-30, -110), (-24, -118), (-58, -116)])
    poly([(22, -112), (40, -104), (52, -112), (24, -120)])
    col = melange(col, plein(hexa('#121110'), n), noir)
    usure = sst(.6, .8, fbm(10, 5)); col = melange(col, plein(hexa('#9a9890'), n), usure * .5)
    sc = rayures_fines(n, 160, 50, 1, np.random.default_rng(13)); col = melange(col, plein(hexa('#b0aea8'), n), sc * .8)
    h = -.3 * sc - .2 * usure; mt = .7 * np.clip(sc + usure * .5, 0, 1)
    rng = np.random.default_rng(21)
    for _ in range(5):  # trous de balles : métal repoussé brillant, centre noir
        r, c = rng.integers(80, n - 80, 2)
        rr, cc = ddisk((r, c), 11, shape=(n, n)); col[rr, cc] = col[rr, cc] * .4 + hexa('#a8a8a0') * .6; h[rr, cc] += .8; mt[rr, cc] = .9
        rr, cc = ddisk((r, c), 5, shape=(n, n)); col[rr, cc] = hexa('#050505'); h[rr, cc] -= 1.6
    sal = fbm(3, 4); col *= (.8 + .2 * sal)[..., None]
    return col, .4 + .3 * usure + .2 * sc, mt, h
def t_lentille(teinte):
    n = 256; v, u = np.mgrid[0:n, 0:n] - n / 2 + .5; r = np.sqrt(u * u + v * v) / (n / 2)
    anneaux = .5 + .5 * np.cos(r * 2 * math.pi * 9)
    c = hexa(teinte)
    col = c[None, None, :] * (.55 + .45 * (1 - r[..., None] * .6)) * (.75 + .25 * anneaux[..., None])
    sal = sst(.6, .9, fbm(6, 4, n=n)); col *= (1 - .35 * sal)[..., None]
    return np.clip(col, 0, 1), .15 + .3 * sal, np.zeros((n, n)), .6 * anneaux
def t_lanterne():
    n = 256; v, u = np.mgrid[0:n, 0:n]
    pr = np.abs(((u / 16) % 1) - .5) + np.abs(((v / 16) % 1) - .5)
    col = hexa('#ffe2a8')[None, None, :] * (.7 + .3 * (1 - pr[..., None]))
    sal = sst(.55, .9, fbm(5, 4, n=n)); col *= (1 - .3 * sal)[..., None]
    return np.clip(col, 0, 1), .2 + .3 * sal, np.zeros((n, n)), 1 - pr

FORCE_NRM = dict(baril=2.0, beton=3.0, brique=3.0, bois=2.5, acier=2.0, rouille=4.0, caoutchouc=2.0, orange=1.2,
                 toile=4.0, zinc=1.5, vert=2.0, jaune=2.0, noir=3.0, etiquette=2.0, picto=2.0, bande=1.0, rayures=2.0,
                 l_rouge=1.5, l_jaune=1.5, l_vert=1.5, lanterne=2.0)
def normales(h, force):
    h = gaussian_filter(h, .7)
    dy, dx = np.gradient(h)
    nx, ny, nz = -dx * force, -dy * force, np.ones_like(h)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([nx / l, ny / l, nz / l], -1) * .5 + .5

def faire_atlas():
    col = np.zeros((TEX, TEX, 3)); orm = np.zeros((TEX, TEX, 3)); nrm = np.zeros((TEX, TEX, 3))
    orm[..., 0] = 1; nrm[..., 2] = 1; nrm[..., :2] = .5
    gens = dict(baril=t_baril, beton=t_beton, brique=t_brique, bois=t_bois, acier=t_acier, rouille=t_rouille,
                caoutchouc=t_caoutchouc, orange=t_orange, toile=t_toile, zinc=t_zinc, vert=t_vert, jaune=t_jaune,
                noir=t_noir, etiquette=t_etiquette, picto=t_picto, bande=t_bande, rayures=t_rayures,
                l_rouge=lambda: t_lentille('#ff3a20'), l_jaune=lambda: t_lentille('#ffb020'),
                l_vert=lambda: t_lentille('#30ff90'), lanterne=t_lanterne)
    for nom, fn in gens.items():
        c, r, m, h = fn()
        u0, v0, w, hh = REG[nom]
        x0, y0 = int(round(u0 * TEX)), int(round(v0 * TEX)); hh_, w_ = c.shape[0], c.shape[1]
        col[y0:y0 + hh_, x0:x0 + w_] = np.clip(c, 0, 1)
        orm[y0:y0 + hh_, x0:x0 + w_, 1] = np.clip(r, .04, 1)
        orm[y0:y0 + hh_, x0:x0 + w_, 2] = np.clip(m, 0, 1)
        nrm[y0:y0 + hh_, x0:x0 + w_] = normales(h, FORCE_NRM[nom])
    return col, orm, nrm

note('atlas...')
ATL_COL, ATL_ORM, ATL_NRM = faire_atlas()
note('atlas fait')
if APERCUS:
    os.makedirs(APERCUS, exist_ok=True)
    from skimage.io import imsave
    for k, a in (('couleur', ATL_COL), ('orm', ATL_ORM), ('normales', ATL_NRM)):
        imsave(os.path.join(APERCUS, 'atlas-%s.png' % k), (np.flipud(a) * 255).astype(np.uint8)[::2, ::2], check_contrast=False)
if ATLAS_SEUL: sys.exit(0)

# =====================================================================================================
# 2. OUTILS DE FORME (bmesh). Blender : Z en haut ; l'export glTF passe en Y en haut (Three.js).
# =====================================================================================================
from mathutils import Euler, Quaternion
PI = math.pi
bpy.ops.wm.read_factory_settings(use_empty=True)     # pas de cube, de lampe ni de caméra par défaut
def MX(t=(0, 0, 0), r=(0, 0, 0), s=(1, 1, 1)):
    return Matrix.Translation(Vector(t)) @ Euler(r, 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((s[0], s[1], s[2], 1))

class Piece:
    def __init__(s, bm=None):
        s.bm = bm or bmesh.new(); s.uvfait = False
    def tf(s, M):
        bmesh.ops.transform(s.bm, matrix=M, verts=s.bm.verts); return s
    def bev(s, off, seg=1, ang=None):
        ed = [e for e in s.bm.edges if ang is None or (len(e.link_faces) == 2 and e.calc_face_angle(0) > ang)]
        if ed:
            vs = list({v for e in ed for v in e.verts})
            bmesh.ops.bevel(s.bm, geom=ed + vs, offset=off, offset_type='OFFSET', segments=seg, profile=.5,
                            affect='EDGES', clamp_overlap=True)
        return s
    def solid(s, ep):
        # épaisseur constante le long des normales des sommets (le solidify de bmesh fait des pointes aux plis vifs)
        bm = s.bm; bm.normal_update()
        old = list(bm.verts); idx = {v: i for i, v in enumerate(old)}
        faces = list(bm.faces); bord = [e for e in bm.edges if e.is_boundary]
        nv = [bm.verts.new(v.co - v.normal * ep) for v in old]
        for f in faces: bm.faces.new([nv[idx[v]] for v in reversed(f.verts)])
        for e in bord:
            a, b = e.verts; bm.faces.new((a, b, nv[idx[b]], nv[idx[a]]))
        return s.normales()
    def normales(s):
        bmesh.ops.recalc_face_normals(s.bm, faces=list(s.bm.faces)); return s
    def deforme(s, fn):
        for v in s.bm.verts: v.co = Vector(fn(v.co.copy()))
        return s
    def suie(s, val):
        lay = s.bm.verts.layers.float.get('suie') or s.bm.verts.layers.float.new('suie')
        for v in s.bm.verts: v[lay] = val(v.co) if callable(val) else val
        return s

def boite(sx, sy, sz, bev=0.0, t=(0, 0, 0), r=(0, 0, 0)):
    p = Piece(); bmesh.ops.create_cube(p.bm, size=1.0)
    p.tf(Matrix.Diagonal((sx, sy, sz, 1)))
    if bev: p.bev(bev)
    return p.tf(MX(t, r))
def cyl(r1, r2, h, n, t=(0, 0, 0), r=(0, 0, 0), bev=0.0, caps=True):
    p = Piece(); bmesh.ops.create_cone(p.bm, cap_ends=caps, cap_tris=False, segments=n, radius1=r1, radius2=r2, depth=h)
    if bev: p.bev(bev, ang=math.radians(30))
    return p.tf(MX(t, r))
def tourne(prof, n, a0=0.0, a1=2 * PI, ferme=True):
    """Profil (r, z) tourné autour de Z."""
    p = Piece(); bm = p.bm
    k = n if ferme else n + 1
    angs = [a0 + (a1 - a0) * j / n for j in range(k)]
    rings = []
    for (r, z) in prof:
        if r < 1e-6: rings.append([bm.verts.new((0, 0, z))])
        else: rings.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for a in angs])
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]
        for j in range(n):
            j2 = (j + 1) % k if ferme else j + 1
            if len(A) == 1: bm.faces.new((A[0], B[j2], B[j]))
            elif len(B) == 1: bm.faces.new((A[j], A[j2], B[0]))
            else: bm.faces.new((A[j], A[j2], B[j2], B[j]))
    return p.normales()
def tube(pts, r, n=8, caps=True, rs=None, tw=0.0):
    """Tube le long d'un chemin (transport parallèle du repère)."""
    p = Piece(); bm = p.bm
    P = [Vector(q) for q in pts]; L = len(P)
    T = [(P[min(i + 1, L - 1)] - P[max(i - 1, 0)]).normalized() for i in range(L)]
    Nn = [T[0].orthogonal().normalized()]
    for i in range(1, L):
        q = T[i - 1].rotation_difference(T[i]); Nn.append((q @ Nn[-1]).normalized())
    rings = []
    for i in range(L):
        B = T[i].cross(Nn[i]); ri = rs[i] if rs else r
        rings.append([bm.verts.new(P[i] + (Nn[i] * math.cos(a + tw * i) + B * math.sin(a + tw * i)) * ri)
                      for a in [2 * PI * j / n for j in range(n)]])
    for i in range(L - 1):
        for j in range(n):
            j2 = (j + 1) % n
            bm.faces.new((rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]))
    if caps:
        bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    return p.normales()
def profil_x(pts, xs, caps=True):
    """Polygone (y, z) extrudé le long de X aux positions xs."""
    p = Piece(); bm = p.bm
    rings = [[bm.verts.new((x, y, z)) for (y, z) in pts] for x in xs]
    m = len(pts)
    for i in range(len(xs) - 1):
        for j in range(m):
            j2 = (j + 1) % m
            bm.faces.new((rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]))
    if caps:
        bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    return p.normales()
def grille(nx, ny, sx, sy):
    """Plaque dans le plan XY, centrée, nx x ny cases."""
    p = Piece(); bm = p.bm
    V = [[bm.verts.new(((i / nx - .5) * sx, (j / ny - .5) * sy, 0)) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx): bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i]))
    return p
def caillou(r, sub, rng, ecr=(1, 1, 1), bosse=.25):
    p = Piece(); bmesh.ops.create_icosphere(p.bm, subdivisions=sub, radius=r)
    o = rng.random(3) * 10
    for v in p.bm.verts:
        d = v.co.normalized()
        k = 1 + bosse * (math.sin(d.x * 3.1 + o[0]) * math.sin(d.y * 2.7 + o[1]) + .6 * math.sin(d.z * 4.3 + o[2]) + (rng.random() - .5) * .8)
        v.co = Vector((v.co.x * k * ecr[0], v.co.y * k * ecr[1], v.co.z * k * ecr[2]))
    # quelques faces coupées net (cassures planes)
    for _ in range(2):
        nrm = Vector(rng.normal(size=3)).normalized(); dmax = max(v.co.dot(nrm) for v in p.bm.verts) * (.55 + .2 * rng.random())
        for v in p.bm.verts:
            e = v.co.dot(nrm) - dmax
            if e > 0: v.co -= nrm * e
    return p
def bezier(p0, p1, p2, n):
    P0, P1, P2 = Vector(p0), Vector(p1), Vector(p2)
    return [P0 * (1 - t) ** 2 + P1 * 2 * t * (1 - t) + P2 * t * t for t in [i / (n - 1) for i in range(n)]]
def booleen(a, b, op='DIFFERENCE'):
    mes = []
    obs = []
    for pc in (a, b):
        me = bpy.data.meshes.new('bool'); pc.bm.to_mesh(me); pc.bm.free(); mes.append(me)
        ob = bpy.data.objects.new('bool', me); bpy.context.scene.collection.objects.link(ob); obs.append(ob)
    md = obs[0].modifiers.new('b', 'BOOLEAN'); md.object = obs[1]; md.operation = op; md.solver = 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(obs[0].evaluated_get(dg))
    p = Piece(); p.bm.from_mesh(me2)
    for ob in obs: bpy.data.objects.remove(ob)
    for me in mes + [me2]: bpy.data.meshes.remove(me)
    return p

# ---------------------------------------------------------------- UV dans l'atlas
MARGE = 12 / TEX
def _proj(f, l, mode, rc):
    p = l.vert.co
    if mode == 'boite':
        n = f.normal; a = (abs(n.x), abs(n.y), abs(n.z)); ax = a.index(max(a))
        return (p.y, p.z) if ax == 0 else (p.x, p.z) if ax == 1 else (p.x, p.y)
    if mode == 'xz': return (p.x, p.z)
    if mode == 'yz': return (p.y, p.z)
    if mode == 'xy': return (p.x, p.y)
    raise ValueError(mode)
def uv_faces(bm, faces, reg, mode='boite', rng=None, remplir=False, rc=None, axe='z'):
    if not faces: return
    uvl = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.new('UVMap')
    raw = {}
    for f in faces:
        if mode == 'cyl':
            # projection cylindrique autour de Z (ou X) ; les faces de bout en projection plane
            n = f.normal; na = abs(n.z) if axe == 'z' else abs(n.x)
            if na > .8:
                for l in f.loops: c = l.vert.co; raw[l] = (c.x, c.y) if axe == 'z' else (c.y, c.z)
                continue
            angs = []
            for l in f.loops:
                c = l.vert.co
                angs.append(math.atan2(c.y, c.x) if axe == 'z' else math.atan2(c.z, c.y))
            if max(angs) - min(angs) > PI: angs = [a + 2 * PI if a < 0 else a for a in angs]
            for l, a in zip(f.loops, angs):
                c = l.vert.co; raw[l] = (a * rc, c.z if axe == 'z' else c.x)
        else:
            for l in f.loops: raw[l] = _proj(f, l, mode, rc)
    us = [q[0] for q in raw.values()]; vs = [q[1] for q in raw.values()]
    umin, vmin = min(us), min(vs); du, dv = max(us) - umin + 1e-6, max(vs) - vmin + 1e-6
    u0, v0, w, h = REG[reg]; W, H = w - 2 * MARGE, h - 2 * MARGE
    if remplir:
        su, sv, ou, ov = W / du, H / dv, 0, 0
    else:
        k = .25 / METRES.get(reg, 1.0)
        if du * k > W or dv * k > H: k = min(W / du, H / dv)
        su = sv = k
        ou = (rng.random() if rng is not None else .5) * (W - du * k); ov = (rng.random() if rng is not None else .5) * (H - dv * k)
    for l, (u, v) in raw.items():
        l[uvl].uv = (u0 + MARGE + ou + (u - umin) * su, v0 + MARGE + ov + (v - vmin) * sv)

MATS = ['mobilier', 'lanterne_verre', 'feu_rouge', 'feu_jaune', 'feu_vert']
class Objet:
    def __init__(s, nom, graine):
        s.nom = nom; s.bm = bmesh.new(); s.bm.loops.layers.uv.new('UVMap'); s.bm.verts.layers.float.new('suie')
        s.rng = np.random.default_rng(graine)
    def ajout(s, pc, reg='beton', mode='boite', mat=0, remplir=False, rc=None, axe='z', groupes=()):
        bm = pc.bm
        if not bm.verts.layers.float.get('suie'): bm.verts.layers.float.new('suie')
        bm.normal_update()
        reste = set(bm.faces)
        for (choix, g_reg, g_mode, g_remplir, g_mat) in groupes:
            fs = [f for f in reste if choix(f)]; reste -= set(fs)
            uv_faces(bm, fs, g_reg, g_mode, s.rng, g_remplir, rc, axe)
            for f in fs: f.material_index = g_mat
        if not pc.uvfait: uv_faces(bm, list(reste), reg, mode, s.rng, remplir, rc, axe)
        for f in reste: f.material_index = mat
        me = bpy.data.meshes.new('tmp'); bm.to_mesh(me); bm.free()
        s.bm.from_mesh(me); bpy.data.meshes.remove(me)
        return s
    def finir(s):
        me = bpy.data.meshes.new(s.nom); s.bm.to_mesh(me); s.bm.free()
        for m in MATS: me.materials.append(MAT[m])
        for p in me.polygons: p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(40))
        ob = bpy.data.objects.new(s.nom, me); bpy.context.scene.collection.objects.link(ob)
        me.calc_loop_triangles()
        zs = [v.co.z for v in me.vertices]
        note('%-20s %5d triangles  hauteur %.2f m  (z min %.3f)' % (s.nom, len(me.loop_triangles), max(zs), min(zs)))
        OBJETS.append(ob)
        return ob
OBJETS = []

# =====================================================================================================
# 3. MATÉRIAUX (atlas partagé ; 4 matériaux émissifs à part que le jeu allume)
# =====================================================================================================
def image(nom, arr, couleur):
    im = bpy.data.images.new(nom, TEX, TEX, alpha=False)
    im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
    px = np.ones((TEX, TEX, 4), np.float32); px[..., :3] = arr
    im.pixels.foreach_set(px.ravel()); im.pack()
    return im
IMG = dict(col=image('mobilier_couleur', ATL_COL, True), orm=image('mobilier_orm', ATL_ORM, False),
           nrm=image('mobilier_normales', ATL_NRM, False))
MAT = {}
for nom in MATS:
    m = bpy.data.materials.new(nom); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    pb = nt.nodes.new('ShaderNodeBsdfPrincipled'); out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(pb.outputs[0], out.inputs['Surface'])
    tc = nt.nodes.new('ShaderNodeTexImage'); tc.image = IMG['col']
    to = nt.nodes.new('ShaderNodeTexImage'); to.image = IMG['orm']
    tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = IMG['nrm']
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1.0
    nt.links.new(tc.outputs['Color'], mx.inputs[6]); nt.links.new(vc.outputs['Color'], mx.inputs[7])
    nt.links.new(tc.outputs['Color'], pb.inputs['Base Color'])   # export : texture directe, COLOR_0 à part
    sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(to.outputs['Color'], sp.inputs[0])
    nt.links.new(sp.outputs[1], pb.inputs['Roughness']); nt.links.new(sp.outputs[2], pb.inputs['Metallic'])
    nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs[0], pb.inputs['Normal'])
    if nom != 'mobilier':
        nt.links.new(tc.outputs['Color'], pb.inputs['Emission Color']); pb.inputs['Emission Strength'].default_value = 1.0
    MAT[nom] = m

def relier_vc(on):
    """Aperçus Cycles : couleur x couleur des sommets (ombre de cavité) ; export : texture directe."""
    for m in MAT.values():
        nt = m.node_tree; pb = nt.nodes['Principled BSDF']; mx = nt.nodes['Mix']; tc = nt.nodes['Image Texture']
        nt.links.new(mx.outputs[2] if on else tc.outputs['Color'], pb.inputs['Base Color'])

# =====================================================================================================
# 4. LES MEUBLES (tailles calées sur le jeu : js/03-scene.js, js/23-rue.js, js/87-robot-max-rue.js)
# =====================================================================================================
def f_lampadaire():
    # Jeu : mât de 7 m, tête à 1,3 m du mât et 6,9 m de haut (js/03-scene.js). La crosse pointe vers +X.
    O = Objet('lampadaire', 11)
    O.ajout(boite(.38, .38, .03, .008, t=(0, 0, .015)), 'acier')
    for i in range(4):
        a = PI / 4 + i * PI / 2
        O.ajout(cyl(.02, .02, .05, 6, t=(.14 * math.sqrt(2) * math.cos(a), .14 * math.sqrt(2) * math.sin(a), .045)), 'rouille')
    O.ajout(tourne([(.17, .03), (.17, .07), (.15, .09), (.12, .5), (.1, .56), (.09, .6)], 8), 'acier')
    O.ajout(boite(.1, .02, .2, .004, t=(0, -.145, .3), r=(-.05, 0, 0)), 'acier')            # trappe
    O.ajout(tourne([(.09, .59), (.085, 3.0), (.07, 5.6), (.062, 6.5), (.05, 6.52), (0, 6.52)], 12), 'acier')
    pts = bezier((0, 0, 6.3), (0, 0, 7.12), (.65, 0, 7.06), 11) + [Vector((.95, 0, 7.0)), Vector((1.06, 0, 6.98))]
    O.ajout(tube(pts, .042, 10), 'acier')
    O.ajout(tube(bezier((0, 0, 5.9), (.05, 0, 6.6), (.52, 0, 7.04), 7), .018, 6), "acier")   # tirant
    O.ajout(cyl(.055, .05, .14, 10, t=(1.08, 0, 6.97), r=(0, PI / 2 + .08, 0)), 'acier')
    # tête « cobra » : coque, rebord, verre, cellule
    tete = Piece(); bmesh.ops.create_uvsphere(tete.bm, u_segments=18, v_segments=10, radius=1.0)
    bmesh.ops.delete(tete.bm, geom=[f for f in tete.bm.faces if f.calc_center_median().z < -.01], context='FACES')
    bmesh.ops.holes_fill(tete.bm, edges=list(tete.bm.edges), sides=0)
    tete.deforme(lambda c: (c.x * .38 * (1 - .12 * max(0, -c.x)), c.y * .21 * (1 - .25 * max(0, c.x)), c.z * .12 * (1 + .25 * max(0, -c.x))))
    tete.normales().tf(MX((1.36, 0, 6.9), (0, .06, 0)))
    O.ajout(tete, 'acier')
    O.ajout(tourne([(.33, 0), (.34, -.01), (.33, -.025), (0, -.025)], 18).deforme(lambda c: (c.x, c.y * .58, c.z)).tf(MX((1.36, 0, 6.905), (0, .06, 0))), 'acier')
    verre = tourne([(.3, 0), (.27, -.035), (.18, -.065), (0, -.075)], 18).deforme(lambda c: (c.x, c.y * .55, c.z))
    verre.tf(MX((1.38, 0, 6.88), (0, .06, 0)))
    O.ajout(verre, 'lanterne', 'xy', mat=1, remplir=True)
    O.ajout(cyl(.035, .03, .05, 8, t=(1.2, 0, 7.03)), 'noir')
    return O.finir()

def profil_baril(n_corps):
    zs = list(np.linspace(.07, .34, n_corps))
    pr = [(0, .014), (.37, .014), (.392, .008), (.405, 0), (.42, .006), (.423, .028), (.414, .045)]
    pr += [(.412, z) for z in zs]
    pr += [(.418, .366), (.428, .377), (.428, .393), (.418, .404), (.412, .415)]
    pr += [(.412, z) for z in np.linspace(.47, .68, max(2, n_corps))]
    pr += [(.412, .735), (.418, .746), (.428, .757), (.428, .773), (.418, .784), (.412, .795)]
    pr += [(.412, z) for z in np.linspace(.85, 1.08, max(2, n_corps))]
    pr += [(.414, 1.11), (.423, 1.124), (.423, 1.146), (.41, 1.15), (.397, 1.145), (.388, 1.133), (0, 1.13)]
    return pr
def bosses(pc, rng, nb, prof=.03):
    B = [(rng.random() * 2 * PI, .1 + rng.random() * .95, .08 + rng.random() * .1, prof * (.5 + rng.random())) for _ in range(nb)]
    def f(c):
        r = math.hypot(c.x, c.y)
        if r < .3 or c.z < .05 or c.z > 1.1: return c
        a = math.atan2(c.y, c.x); d = 0
        for (a0, z0, rr, p) in B:
            da = (a - a0 + PI) % (2 * PI) - PI
            d += p * math.exp(-((da * .41) ** 2 + (c.z - z0) ** 2) / (rr * rr))
        k = (r - d) / r
        return (c.x * k, c.y * k, c.z)
    return pc.deforme(f)
def f_baril():
    # Jeu : cylindre r 0,42, haut 1,15 (js/23-rue.js). Étiquette de danger vers -Y (l'avant dans Three.js : +Z).
    O = Objet('baril', 21)
    pc = bosses(tourne(profil_baril(3), 24, a0=-PI / 2 - PI / 4 - PI / 24), O.rng, 4)
    etiq = lambda f: (.47 < f.calc_center_median().z < .7 and -PI / 2 - .8 < math.atan2(f.calc_center_median().y, f.calc_center_median().x) < -PI / 2 + .8)
    O.ajout(pc, 'baril', 'cyl', rc=.42, groupes=[(etiq, 'etiquette', 'cyl', True, 0)])
    O.ajout(cyl(.03, .028, .02, 8, t=(.25, .08, 1.138)), 'baril')                  # bonde
    O.ajout(cyl(.016, .016, .03, 6, t=(.25, .08, 1.155)), 'acier')
    O.ajout(cyl(.017, .017, .016, 8, t=(-.27, -.1, 1.137)), 'baril')               # évent
    return O.finir()
def f_baril_eventre():
    O = Objet('baril_eventre', 22)
    pc = tourne(profil_baril(2), 14, a0=-PI / 2 - PI / 2 - PI / 14)
    # couvercle bombé par l'explosion
    pc.deforme(lambda c: (c.x, c.y, c.z + .06 * max(0, 1 - (c.x * c.x + c.y * c.y) / .16) if c.z > 1.12 and math.hypot(c.x, c.y) < .39 else c.z))
    bosses(pc, O.rng, 5, .045)
    # déchirure vers -Y, bord dentelé
    rng = O.rng; dent = rng.random(40)
    def rayon(a):
        i = (a / (2 * PI) % 1) * 40; k = int(i); t = i - k
        return .19 + .09 * (dent[k % 40] * (1 - t) + dent[(k + 1) % 40] * t)
    ctr = Vector((0, -.42, .62))
    def info(c):
        a = math.atan2(c.y, c.x); da = (a + PI / 2 + PI) % (2 * PI) - PI
        dx, dz = da * .42, (c.z - ctr.z) * 1.1
        return math.hypot(dx, dz), math.atan2(dz, dx)
    bm = pc.bm
    # plus de sommets autour de la déchirure : pétales qui se tordent au lieu de grands panneaux plats
    zone = [e for e in bm.edges if all(math.hypot(v.co.x, v.co.y) > .3 and .03 < v.co.z < 1.12 and info(v.co)[0] < .36 for v in e.verts)]
    bmesh.ops.subdivide_edges(bm, edges=zone, cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    tue = [f for f in bm.faces if (lambda c: math.hypot(c.x, c.y) > .3 and info(c)[0] < rayon(info(c)[1]))(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=tue, context='FACES')
    def petale(c):
        r = math.hypot(c.x, c.y)
        if r < .3 or c.z < .03 or c.z > 1.12: return c
        d, a = info(c); rb = rayon(a)
        e = max(0, 1 - (d - rb) / .16)
        if e <= 0: return c
        k = 1 + min(.5, .55 * e * e * (.7 + .6 * math.sin(a * 5 + 1)))   # pétales inégaux
        return (c.x * k, c.y * k, c.z + (c.z - ctr.z) * .3 * e * e)
    pc.deforme(petale)
    pc.solid(.004)
    pc.suie(lambda c: min(1, max(.25, 1.1 - (info(c)[0] - .15) * 2.5)) if math.hypot(c.x, c.y) > .3 else .45)
    O.ajout(pc, 'baril', 'cyl', rc=.42)
    O.ajout(cyl(.03, .028, .02, 8, t=(.22, .12, 1.19)), 'baril')
    return O.finir()

PROFIL_NJ = [(-.30, 0), (.30, 0), (.30, .075), (.125, .255), (.085, .80), (.06, .82), (-.06, .82), (-.085, .80), (-.125, .255), (-.30, .075)]
def f_bloc_beton():
    # Jeu : profil évasé de 0,6 m à la base, 0,82 m de haut, 3 m de long (js/87-robot-max-rue.js), long de X.
    O = Objet('bloc_beton', 31); rng = O.rng
    pc = profil_x(PROFIL_NJ, list(np.linspace(-1.5, 1.5, 7)))
    for x in (-.8, .8):
        pc = booleen(pc, boite(.32, 1.0, .2, t=(x, 0, 0)))                         # passages pour l'eau et la fourche
    pc.bev(.012, ang=math.radians(25))
    pc.deforme(lambda c: (c.x, c.y + (rng.random() - .5) * .008, c.z + (rng.random() - .5) * .008 if c.z > .01 else c.z))
    O.ajout(pc, 'beton')
    for x in (-1.05, 1.05):
        O.ajout(tube([(x - .07, 0, .8)] + [(x - .07 * math.cos(a), 0, .82 + .07 * math.sin(a)) for a in np.linspace(.3, PI - .3, 6)] + [(x + .07, 0, .8)], .009, 6), 'rouille')
    for x in (-1.5, 1.5):  # anneaux d'attache aux bouts
        O.ajout(tube([(x, -.02, .55 + .05 * math.sin(a)) if False else (x + math.copysign(.05, x) * math.sin(a), 0, .6 + .05 * math.cos(a)) for a in np.linspace(0, PI, 6)], .01, 6), 'rouille')
    return O.finir()
def f_bloc_beton_casse():
    O = Objet('bloc_beton_casse', 32); rng = O.rng
    xs = list(np.linspace(-1.5, .25, 6)) + [.38]
    pc = profil_x(PROFIL_NJ, xs, caps=False)
    bm = pc.bm
    bout = [v for v in bm.verts if v.co.x > .37]; avant = [v for v in bm.verts if .2 < v.co.x < .3]
    for v in bout: v.co.x += (rng.random() - .3) * .2; v.co.y *= .85 + rng.random() * .15; v.co.z *= .85 + rng.random() * .15
    for v in avant: v.co.x += (rng.random() - .5) * .1
    # fermer les deux bouts ; le bout cassé est piqué puis bosselé
    bord0 = [e for e in bm.edges if e.is_boundary and all(v.co.x < -1.4 for v in e.verts)]
    bmesh.ops.holes_fill(bm, edges=bord0, sides=0)
    bord1 = [e for e in bm.edges if e.is_boundary]
    r = bmesh.ops.holes_fill(bm, edges=bord1, sides=0)
    pk = bmesh.ops.poke(bm, faces=r['faces'])
    for v in pk['verts']: v.co.x += .05
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if all(v.co.x > .2 for v in e.verts) and e.calc_length() > .12], cuts=1, use_grid_fill=False)
    for v in bm.verts:
        if v.co.x > .2: v.co.x += (rng.random() - .4) * .09; v.co.y += (rng.random() - .5) * .03
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4 and f.calc_center_median().x > .2])
    pc.normales()
    pc.bev(.01, ang=math.radians(30))
    pc.suie(lambda c: .25 if c.x > .2 else 0)
    O.ajout(pc, 'beton')
    # fers d'armature tordus qui sortent de la cassure
    for (y, z) in ((-.12, .12), (.12, .14), (-.06, .55), (.06, .6), (0, .36)):
        L = .3 + rng.random() * .35; dy = (rng.random() - .5) * .4; dz = (rng.random() - .6) * .4
        pts = [(.1, y, z), (.32, y, z)] + [(.32 + L * t, y + dy * t * t, z + dz * t * t) for t in np.linspace(.2, 1, 5)]
        O.ajout(tube(pts, .011, 6), 'rouille')
    for k in range(3):  # morceaux tombés
        s = .1 + rng.random() * .1
        O.ajout(caillou(s, 1, rng, (1.2, 1, .7)).tf(MX((.75 + rng.random() * .5, (rng.random() - .5) * .9, s * .5), tuple(rng.random(3) * 6))), 'beton')
    return O.finir()

def monticule(O, R, h, reg, rng, n=10):
    pc = grille(n, n, R * 2.2, R * 1.8)
    o = rng.random(4) * 10
    def f(c):
        rr = math.hypot(c.x / R, c.y / (R * .82))
        z = h * max(0, 1 - rr * rr) * (.8 + .4 * math.sin(c.x * 3 + o[0]) * math.sin(c.y * 2.5 + o[1]))
        return (c.x, c.y, z - .015)
    pc.deforme(f)
    bmesh.ops.delete(pc.bm, geom=[f for f in pc.bm.faces if all(v.co.z < -.01 for v in f.verts)], context='FACES')
    O.ajout(pc, reg)
    return lambda x, y: max(0, h * max(0, 1 - (x / R) ** 2 - (y / (R * .82)) ** 2))
def poser(rng, H, R):
    a = rng.random() * 2 * PI; r = math.sqrt(rng.random()) * R
    x, y = math.cos(a) * r, math.sin(a) * r * .8
    return x, y, H(x, y)
def f_gravats_briques():
    O = Objet('gravats_briques', 41); rng = O.rng
    H = monticule(O, 1.15, .32, 'brique', rng)
    for k in range(26):
        x, y, z = poser(rng, H, 1.1)
        rx, ry = (rng.random() - .5) * 1.2, (rng.random() - .5) * 1.2
        O.ajout(boite(.22, .105, .065, .006, t=(x, y, z + .02), r=(rx, ry, rng.random() * 6.3)), 'brique')
    for k in range(3):  # pans de mur encore liés au mortier
        x, y, z = poser(rng, H, .8)
        O.ajout(boite(.46, .22, .14, .01, t=(x, y, z + .04), r=((rng.random() - .5) * .8, (rng.random() - .5) * .6, rng.random() * 6.3)), 'brique')
    for k in range(4):
        x, y, z = poser(rng, H, .9); s = .08 + rng.random() * .07
        O.ajout(caillou(s, 1, rng, (1.3, 1, .6)).tf(MX((x, y, z), tuple(rng.random(3) * 6))), 'beton')
    O.ajout(boite(1.1, .03, .12, .006, t=(.3, -.5, .12), r=(.1, -.25, .5)), 'bois')    # planche
    return O.finir()
def f_gravats_beton():
    O = Objet('gravats_beton', 42); rng = O.rng
    H = monticule(O, 1.25, .38, 'beton', rng)
    for k in range(11):
        x, y, z = poser(rng, H, 1.05); s = .12 + rng.random() * .2
        O.ajout(caillou(s, 1, rng, (1.3, 1, .7)).tf(MX((x, y, z + s * .2), tuple(rng.random(3) * 6))), 'beton')
    for k in range(2):  # dalles cassées avec leurs fers
        n = 7; ang = np.sort(rng.random(n)) * 2 * PI
        poly = [(math.cos(a) * (.35 + rng.random() * .2), math.sin(a) * (.3 + rng.random() * .15)) for a in ang]
        pc = Piece(); bm = pc.bm
        b0 = [bm.verts.new((x, y, 0)) for x, y in poly]; b1 = [bm.verts.new((x, y, .12)) for x, y in poly]
        bm.faces.new(list(reversed(b0))); bm.faces.new(b1)
        for i in range(n): j = (i + 1) % n; bm.faces.new((b0[i], b0[j], b1[j], b1[i]))
        pc.normales().bev(.008, ang=math.radians(30))
        x, y, z = poser(rng, H, .7); M = MX((x, y, z + .05), ((rng.random() - .5) * .9, (rng.random() - .5) * .6, rng.random() * 6.3))
        O.ajout(pc.tf(M), 'beton')
        for j in range(3):
            a = ang[j * 2]; px, py = math.cos(a) * .3, math.sin(a) * .25
            L = .25 + rng.random() * .3
            pts = [(px * .6, py * .6, .06), (px, py, .06)] + [(px * (1 + L * t * 2), py * (1 + L * t * 2), .06 + (rng.random() - .5) * .3 * t) for t in np.linspace(.3, 1, 4)]
            O.ajout(tube(pts, .009, 5).tf(M), 'rouille')
    return O.finir()
def f_gravats_ferraille():
    O = Objet('gravats_ferraille', 43); rng = O.rng
    H = monticule(O, 1.2, .26, 'beton', rng)
    # poutre en I pliée
    I = [(-.06, 0), (.06, 0), (.06, .012), (.006, .012), (.006, .138), (.06, .138), (.06, .15), (-.06, .15), (-.06, .138), (-.006, .138), (-.006, .012), (-.06, .012)]
    pc = profil_x(I, list(np.linspace(-.8, .8, 7)))
    pc.deforme(lambda c: (c.x, c.y + .25 * (c.x / .8) ** 2, c.z + .12 * max(0, c.x) ** 2))
    O.ajout(pc.tf(MX((-.1, .15, H(-.1, .15) * .6), (.15, -.05, .4))), 'rouille')
    for k in range(3):  # tuyaux tordus
        x, y, z = poser(rng, H, .8); L = .9 + rng.random() * .6; b = (rng.random() - .5) * .8
        pts = [(L * (t - .5), b * (t - .5) ** 2 * 2, .25 * math.sin(t * 3) * rng.random()) for t in np.linspace(0, 1, 8)]
        O.ajout(tube(pts, .035 + rng.random() * .025, 8).tf(MX((x, y, z + .05), (0, (rng.random() - .5) * .4, rng.random() * 6.3))), 'rouille')
    # tôle froissée
    pc = grille(7, 5, 1.1, .8)
    o = rng.random(3) * 6
    pc.deforme(lambda c: (c.x, c.y, .12 * math.sin(c.x * 4 + o[0]) * math.sin(c.y * 5 + o[1]) + .05 * math.sin(c.x * 9 + o[2]) + .06 * (c.x + .55) ** 2))
    pc.solid(.004)
    O.ajout(pc.tf(MX((.35, -.25, H(.35, -.25) * .7 + .05), (.25, -.15, .9))), 'zinc')
    for k in range(6):  # fers d'armature
        x, y, z = poser(rng, H, .9); L = .6 + rng.random() * .8
        pts = [(L * (t - .5), .15 * math.sin(t * 5 + k), .1 * math.sin(t * 3 + k) + .05) for t in np.linspace(0, 1, 7)]
        O.ajout(tube(pts, .01, 5).tf(MX((x, y, z), (0, 0, rng.random() * 6.3))), 'rouille')
    for k in range(4):
        x, y, z = poser(rng, H, 1.0); s = .1 + rng.random() * .12
        O.ajout(caillou(s, 1, rng, (1.3, 1, .7)).tf(MX((x, y, z + s * .2), tuple(rng.random(3) * 6))), 'beton')
    # jante d'auto
    O.ajout(tourne([(.05, -.1), (.2, -.1), (.22, -.11), (.22, .11), (.2, .1), (.05, .1)], 14).tf(MX((-.6, -.45, .2), (1.2, .2, 0))), 'acier')
    return O.finir()

def f_feu_circulation():
    # Jeu : poteau de 7,2 m, bras de 8,4 m à 7,1 m, feux à 3 et 7,2 m du poteau, centrés à 6,3 m (js/87-robot-max-rue.js).
    # Le bras pointe vers +X ; les feux regardent vers -Y (vers +Z dans Three.js).
    O = Objet('feu_circulation', 51); rng = O.rng
    O.ajout(boite(.5, .5, .04, .01, t=(0, 0, .02)), 'zinc')
    for i in range(4):
        a = PI / 4 + i * PI / 2
        O.ajout(cyl(.024, .024, .06, 6, t=(.19 * math.sqrt(2) * math.cos(a), .19 * math.sqrt(2) * math.sin(a), .06)), 'rouille')
    O.ajout(tourne([(.18, .04), (.18, .09), (.14, .13), (.13, .45), (.11, .5)], 12), 'zinc')
    O.ajout(tourne([(.11, .49), (.1, 4.0), (.085, 7.25), (.06, 7.3), (0, 7.32)], 12), 'zinc')
    O.ajout(tube([(-.05, 0, 7.1), (3.0, 0, 7.1), (6.0, 0, 7.12), (8.4, 0, 7.15)], .075, 10, rs=[.08, .07, .06, .05]), 'zinc')
    O.ajout(tube([(.05, 0, 6.1), (1.2, 0, 6.75), (2.4, 0, 7.06)], .03, 6), 'zinc')
    O.ajout(boite(.24, .3, .4, .01, t=(0, 0, 7.1)), 'zinc')                                 # collier
    for k, x in enumerate((3.0, 7.2)):
        z = 6.3
        O.ajout(tube([(x, 0, 7.06), (x, 0, z + .74)], .028, 6), 'zinc')
        O.ajout(boite(.14, .14, .06, .005, t=(x, 0, 7.06)), 'zinc')
        O.ajout(boite(.42, .32, 1.32, .025, t=(x, .02, z)), 'jaune')                          # boîtier
        O.ajout(boite(.66, .015, 1.56, .006, t=(x, .19, z)), 'noir')                          # plaque de fond
        O.ajout(boite(.62, .02, .05, .003, t=(x, .18, z + .75)), 'rayures')                   # bord réfléchissant
        O.ajout(boite(.62, .02, .05, .003, t=(x, .18, z - .75)), 'rayures')
        for j, (dz, reg, m) in enumerate(((.42, 'l_rouge', 2), (0, 'l_jaune', 3), (-.42, 'l_vert', 4))):
            # visière ouverte en dessous
            vis = Piece(); bm = vis.bm; n = 9
            A = [bm.verts.new((.14 * math.cos(a), 0, .14 * math.sin(a))) for a in np.linspace(-.25, PI + .25, n)]
            B = [bm.verts.new((.15 * math.cos(a), -.24, .15 * math.sin(a) - .015)) for a in np.linspace(-.1, PI + .1, n)]
            for i in range(n - 1): bm.faces.new((A[i], A[i + 1], B[i + 1], B[i]))
            vis.normales().solid(.006).tf(MX((x, -.14, z + dz)))
            O.ajout(vis, 'jaune')
            O.ajout(tourne([(.125, 0), (.125, .012), (.11, .018)], 12).tf(MX((x, -.155, z + dz), (PI / 2, 0, 0))), 'noir')
            len_ = tourne([(0, .028), (.07, .021), (.112, 0)], 14).tf(MX((x, -.16, z + dz), (PI / 2, 0, 0)))
            O.ajout(len_, reg, 'xz', mat=m, remplir=True)
    return O.finir()

def f_borne_fontaine():
    # Jeu : cylindre r 0,16 à 0,2, haut 1,1 (js/87-robot-max-rue.js). Grosse sortie vers -Y.
    O = Objet('borne_fontaine', 61); rng = O.rng
    O.ajout(tourne([(.2, 0), (.205, .01), (.205, .05), (.16, .065), (.15, .085), (.145, .1), (.142, .5), (.14, .78),
                    (.162, .79), (.164, .83), (.138, .845)], 16), 'baril', 'cyl', rc=.15)
    O.ajout(tourne([(.14, .84), (.135, .9), (.115, .96), (.08, 1.0), (.045, 1.02), (0, 1.022)], 16), 'jaune', 'cyl', rc=.12)
    O.ajout(cyl(.036, .04, .065, 5, t=(0, 0, 1.05), bev=.004), 'jaune')
    for i in range(6):
        a = i * PI / 3 + .3
        O.ajout(cyl(.017, .017, .03, 6, t=(.18 * math.cos(a), .18 * math.sin(a), .066)), 'acier')
    for sx in (-1, 1):
        O.ajout(cyl(.055, .055, .12, 10, t=(sx * .19, 0, .62), r=(0, PI / 2, 0)), 'baril')
        O.ajout(cyl(.068, .068, .05, 6, t=(sx * .265, 0, .62), r=(0, PI / 2, 0), bev=.006), 'jaune')
        O.ajout(cyl(.022, .022, .03, 5, t=(sx * .3, 0, .62), r=(0, PI / 2, 0)), 'jaune')
    O.ajout(cyl(.085, .085, .1, 12, t=(0, -.19, .52), r=(PI / 2, 0, 0)), 'baril')
    O.ajout(cyl(.1, .1, .06, 6, t=(0, -.26, .52), r=(PI / 2, 0, 0), bev=.008), 'jaune')
    O.ajout(cyl(.03, .03, .03, 5, t=(0, -.3, .52), r=(PI / 2, 0, 0)), 'jaune')
    # chaînette du bouchon
    O.ajout(tube([(.26, -.03, .6), (.2, -.08, .48), (.12, -.15, .46), (.06, -.24, .5)], .006, 4), 'rouille')
    return O.finir()

def f_cone():
    # Jeu : cône r 0,2, haut 0,72 (js/87-robot-max-rue.js). Origine au sol.
    O = Objet('cone', 71)
    O.ajout(boite(.4, .4, .035, .03, t=(0, 0, .0175)), 'caoutchouc')
    r = lambda z: .19 - (.19 - .035) * (z - .035) / (.70 - .035)
    zs = [.035, .06, .3, .31, .4, .41, .48, .49, .56, .57, .7]
    pr = [(.2, .035)] + [(r(z) + (.004 if (.31 <= z <= .4 or .49 <= z <= .56) else 0), z) for z in zs[1:]] + [(.03, .715), (0, .72)]
    bande = lambda f: (.305 < f.calc_center_median().z < .405) or (.485 < f.calc_center_median().z < .565)
    O.ajout(tourne(pr, 16), 'orange', 'cyl', rc=.15, groupes=[(bande, 'bande', 'cyl', False, 0)])
    return O.finir()

def f_benne():
    # Benne à ordures (pas dans le jeu à ce jour) : 1,9 x 1,2 m, 1,25 m derrière, 1,05 m devant (-Y).
    O = Objet('benne', 81); rng = O.rng
    pc = Piece(); bm = pc.bm
    b = [bm.verts.new(p) for p in ((-.88, -.5, .14), (.88, -.5, .14), (.88, .55, .14), (-.88, .55, .14))]
    t = [bm.verts.new(p) for p in ((-.95, -.6, 1.05), (.95, -.6, 1.05), (.95, .6, 1.25), (-.95, .6, 1.25))]
    bm.faces.new(list(reversed(b)))
    for i in range(4): j = (i + 1) % 4; bm.faces.new((b[i], b[j], t[j], t[i]))
    pc.normales().bev(.04, 2, ang=math.radians(20)).solid(.03)
    O.ajout(pc, 'vert')
    # rebord, poches de fourche, nervures
    O.ajout(tube([(-.97, -.62, 1.06), (.97, -.62, 1.06)], .03, 6), 'vert')
    O.ajout(tube([(-.97, .62, 1.26), (.97, .62, 1.26)], .03, 6), 'vert')
    for sx in (-1, 1):
        O.ajout(tube([(sx * .97, -.62, 1.06), (sx * .97, .62, 1.26)], .03, 6), 'vert')
        O.ajout(boite(.1, 1.3, .16, .012, t=(sx * 1.0, 0, .78)), 'vert')
        O.ajout(boite(.06, .9, .06, .01, t=(sx * .99, 0, .42)), 'vert')
    for x in (-.6, -.2, .2, .6):
        O.ajout(boite(.06, .05, .82, .01, t=(x, -.565, .58), r=(-.1, 0, 0)), 'vert')
        O.ajout(boite(.06, .05, .98, .01, t=(x, .585, .66), r=(.05, 0, 0)), 'vert')
    for sx in (-1, 1):
        for sy in (-1, 1):
            O.ajout(boite(.1, .1, .05, .008, t=(sx * .78, sy * .42, .12)), 'acier')
            O.ajout(cyl(.065, .065, .05, 10, t=(sx * .78, sy * .42, .065), r=(PI / 2, 0, 0)), 'caoutchouc')
    # couvercles en plastique : un fermé, un ouvert rabattu vers l'arrière
    pente = math.atan2(.2, 1.2)
    O.ajout(boite(.93, 1.26, .035, .012, t=(-.475, 0, 1.175), r=(-pente, 0, 0)), 'noir')
    O.ajout(boite(.93, 1.26, .035, .012, t=(0, -.63, 0), r=(0, 0, 0)).tf(MX((.475, .63, 1.27), (-pente + PI * .62, 0, 0))), 'noir')
    for k in range(2):  # sacs qui dépassent
        sac = caillou(.3, 2, rng, (1, .9, .8), .15)
        O.ajout(sac.tf(MX((.25 + k * .38, -.05 + k * .2, 1.0 + k * .08), tuple(rng.random(3)))), 'noir')
    return O.finir()

def f_poubelle_renversee():
    O = Objet('poubelle_renversee', 82); rng = O.rng
    pr = [(0, 0), (.2, 0), (.215, .012), (.218, .18), (.226, .19), (.226, .2), (.22, .21), (.222, .4), (.23, .41), (.23, .42),
          (.224, .43), (.228, .64), (.238, .65), (.24, .68), (.232, .685)]
    pc = tourne(pr, 16).solid(.004)
    pc.deforme(lambda c: (c.x * (1 - .12 * max(0, c.x / .23) * math.exp(-((c.z - .45) / .12) ** 2)), c.y, c.z))   # bosse
    for sx in (-1, 1):
        pc2 = tube([(sx * .235, -.07, .55), (sx * .28, -.05, .57), (sx * .28, .05, .57), (sx * .235, .07, .55)], .009, 5)
        O.ajout(pc2.tf(MX((0, 0, .238), (-PI / 2, 0, 0)) @ MX((0, 0, -.238))), 'zinc')
    O.ajout(pc.tf(MX((0, 0, .238), (-PI / 2, 0, 0)) @ MX((0, 0, 0))).tf(MX((0, 0, 0))), 'zinc', 'cyl', rc=.22, axe='z')
    # couvercle à côté, un peu de travers
    cv = tourne([(0, .045), (.1, .042), (.2, .025), (.245, .008), (.25, 0), (.245, -.004)], 16).solid(.003)
    O.ajout(cv.tf(MX((.48, .2, .05), (.25, -.1, 0))), 'zinc')
    O.ajout(tube([(.48 - .06, .2, .11), (.48, .2, .14), (.48 + .06, .2, .11)], .01, 5).tf(MX()), 'zinc')
    # sacs déversés, papiers, canette
    O.ajout(caillou(.26, 2, rng, (1.2, 1, .6), .18).tf(MX((-.05, -.95, .14), (0, 0, .4))), 'noir')
    O.ajout(caillou(.2, 1, rng, (1.1, 1, .7), .2).tf(MX((.32, -.65, .11), (0, 0, 1.1))), 'noir')
    for k in range(4):
        pp = grille(2, 2, .21, .28).deforme(lambda c: (c.x, c.y, .02 * math.sin(c.x * 20 + k)))
        O.ajout(pp.tf(MX(((rng.random() - .5) * 1.2, -.4 - rng.random() * .9, .012), (0, 0, rng.random() * 6.3))).normales(), 'bande')
    O.ajout(cyl(.033, .033, .12, 8, t=(-.35, -.7, .033), r=(PI / 2, 0, .7)), 'zinc')
    return O.finir()

def planche(L, l, e, t, r=(0, 0, 0), bev=.004):
    return boite(L, l, e, bev, t=t, r=r)
def f_palette():
    # Palette standard 1,2 x 0,8 x 0,144 m.
    O = Objet('palette', 91); rng = O.rng
    ys = [(-.3275, .145), (-.17, .1), (0, .145), (.17, .1), (.3275, .145)]
    for i, (y, w) in enumerate(ys):
        if i == 1:  # planche cassée
            O.ajout(planche(.62, w, .022, (-.29, y, .14), (0, .08, .03)), 'bois')
            O.ajout(planche(.45, w, .022, (.37, y, .135), (0, -.05, -.02)), 'bois'); continue
        O.ajout(planche(1.2, w, .022, (0, y, .133), (0, 0, (rng.random() - .5) * .01)), 'bois')
    for x in (-.5275, 0, .5275):
        O.ajout(planche(.145, .8, .022, (x, 0, .111)), 'bois')
        for y in (-.35, 0, .35):
            O.ajout(planche(.145, .1, .078, (x, y, .061)), 'bois')
    for (y, w) in ((-.3275, .145), (0, .145), (.3275, .145)):
        O.ajout(planche(1.2, w, .022, (0, y, .011)), 'bois')
    return O.finir()
def f_caisse():
    # Jeu : caisse de 1,1 m (js/23-rue.js, caisse en parachute). Origine au sol.
    O = Objet('caisse', 92); rng = O.rng
    c = .55
    O.ajout(boite(1.04, 1.04, 1.04, .005, t=(0, 0, c)), 'bois')
    w = (1.0 - .02) / 3
    for k in range(3):
        o = -.49 + w / 2 + k * (w + .01)
        for s in (-1, 1):
            O.ajout(planche(1.0, .02, w, (0, s * .53, c + o)), 'bois')            # faces avant et arrière : planches couchées
            O.ajout(planche(.02, 1.0, w, (s * .53, 0, c + o)), 'bois')            # côtés
        O.ajout(planche(1.0, w, .02, (0, o, c + .53)), 'bois')                    # dessus
    for s1 in (-1, 1):
        for s2 in (-1, 1):
            O.ajout(planche(.08, .08, 1.12, (s1 * .53, s2 * .53, c), bev=.006), 'bois')
            O.ajout(planche(1.12, .08, .08, (0, s1 * .53, c + s2 * .53), bev=.006), 'bois')
            O.ajout(planche(.08, 1.12, .08, (s1 * .53, 0, c + s2 * .53), bev=.006), 'bois')
    return O.finir()

def f_panneau_tordu():
    # Panneau d'avertissement (losange de 0,6 m de côté) sur un poteau plié par un choc, vers +X.
    O = Objet('panneau_tordu', 93); rng = O.rng
    pts = [(0, 0, -.05), (0, 0, .5), (0, 0, .78), (.06, .01, .98), (.22, .04, 1.3), (.45, .08, 1.6), (.66, .1, 1.86), (.82, .11, 2.08)]
    O.ajout(tube(pts, .03, 4, tw=0), 'zinc')
    O.ajout(cyl(.11, .13, .06, 8, t=(0, 0, .02)), 'beton')                       # pied bétonné
    T = (Vector(pts[-1]) - Vector(pts[-2])).normalized()
    haut = Vector(pts[-1]) + T * .1
    def plaque(arr, reg, mode):
        p = grille(8, 8, .6, .6).tf(MX((0, 0, 0), (0, 0, PI / 4)))               # losange dans XY
        p.tf(MX((0, 0, 0), (PI / 2, 0, 0)))                                        # dressé dans XZ, face vers -Y
        if arr: p.tf(MX((0, .006, 0)))
        uv_faces(p.bm, list(p.bm.faces), reg, 'xz', None, True); p.uvfait = True
        def froisse(c):
            k = max(0, (c.x + c.z) / .42 - .3)                                      # coin plié vers l'arrière
            return (c.x, c.y + .12 * k * k + .012 * math.sin(c.x * 17) * math.sin(c.z * 13), c.z)
        p.deforme(froisse)
        if arr: bmesh.ops.reverse_faces(p.bm, faces=list(p.bm.faces))
        return p
    # la plaque suit le poteau : basculée de l'angle du poteau
    ang = math.atan2(T.x, T.z)
    M = MX(tuple(haut + T * .32), (0, ang, 0))
    O.ajout(plaque(False, 'picto', 'xz').tf(M), 'picto')
    O.ajout(plaque(True, 'zinc', 'xz').tf(M), 'zinc')
    O.ajout(boite(.06, .03, .5, .004, t=(0, .03, 0)).tf(M), 'zinc')
    return O.finir()

def f_banc():
    # Banc public 1,8 m (pas dans le jeu à ce jour), dossier vers +Y.
    O = Objet('banc', 94); rng = O.rng
    pied = [(-.30, 0), (-.22, 0), (-.17, .34), (.13, .34), (.19, 0), (.27, 0), (.23, .38), (.33, .82), (.27, .84), (.19, .43),
            (-.2, .43), (-.25, .6), (-.33, .62), (-.34, .57), (-.28, .4)]
    for x in (-.72, .72):
        O.ajout(profil_x(pied, [x - .025, x + .025]).bev(.006, ang=math.radians(30)), 'acier')
    for k in range(5):
        y = -.22 + k * .085
        O.ajout(planche(1.8, .07, .035, (0, y, .45)), 'bois')
    for k in range(3):
        t = .25 + k * .25
        y, z = .2 + .1 * t, .48 + .38 * t
        O.ajout(planche(1.8, .07, .03, (0, y + .025, z), (-.25, 0, 0)), 'bois')
    return O.finir()

def sac(rng, L=.72, l=.4, e=.2):
    """Sac de sable : boîte arrondie (super-ellipsoïde), dessus affaissé, dessous à plat, un bout cousu, l'autre noué."""
    p = Piece(); bmesh.ops.create_cube(p.bm, size=2.0)
    bmesh.ops.subdivide_edges(p.bm, edges=list(p.bm.edges), cuts=3, use_grid_fill=True)
    o = rng.random(3) * 6
    def f(c):
        x, y, z = c.x, c.y, c.z
        nn = (abs(x) ** 3.5 + abs(y) ** 3.5 + abs(z) ** 3.5) ** (1 / 3.5)
        x, y, z = x / nn, y / nn, z / nn
        s = sst(.72, 1.0, x)                                   # bout noué : resserré, oreille qui dépasse
        y *= 1 - .55 * s; z *= 1 - .5 * s; x += .1 * s
        s2 = sst(.8, 1.0, -x); y *= 1 - .2 * s2; z *= 1 - .3 * s2  # bout cousu : aplati
        if z < 0: z *= .55                                     # posé : dessous à plat
        else: z -= .12 * (1 - min(1, x * x)) * z            # dessus affaissé au milieu
        y *= 1 + .1 * (1 - z * z)                               # flancs bombés
        n = 1 + .035 * math.sin(x * 6 + o[0]) * math.sin(y * 5 + o[1]) + .02 * math.sin(z * 9 + o[2])
        return (x * L / 2 * n, y * l / 2 * n, z * e / 2 * n + e * .1)
    return p.deforme(f).normales()
def f_sacs_sable():
    # Jeu : sac de 0,72 x 0,4 x 0,26 m (js/03-scene.js). Muret de 2,2 m le long de X.
    O = Objet('sacs_sable', 95); rng = O.rng
    pos = [(-.72, 0, .04), (0, 0, .04), (.72, 0, .04), (-.36, 0, .21), (.36, 0, .21), (0, .02, .38),
           (1.08, .05, .2), (-1.0, -.35, .04)]
    for k, (x, y, z) in enumerate(pos):
        O.ajout(sac(rng).tf(MX((x + (rng.random() - .5) * .04, y + (rng.random() - .5) * .05, z), ((rng.random() - .5) * .05, (rng.random() - .5) * .06 + (.25 if k == 6 else 0), (rng.random() - .5) * .15 + (1.4 if k == 7 else 0)))), 'toile')
    return O.finir()

def tole(L, H, ondes, rng):
    p = Piece(); bm = p.bm; n = ondes * 2
    rows = []
    for j in range(3):
        z = H * j / 2
        rows.append([bm.verts.new((L * (i / n - .5), .018 * (1 if i % 2 else -1), z)) for i in range(n + 1)])
    for j in range(2):
        for i in range(n): bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    o = rng.random(2) * 5
    p.deforme(lambda c: (c.x, c.y + .05 * math.sin(c.x * 2 + o[0]) * (c.z / H) + .04 * (c.z / H) ** 2, c.z))
    return p.normales().solid(.0025)
def f_barricade():
    # Jeu : barricade de planches de 3,6 m et poteaux de 1,6 m (js/03-scene.js). Longue de X, face vers -Y.
    O = Objet('barricade', 96); rng = O.rng
    for k, x in enumerate((-1.65, 0, 1.65)):
        O.ajout(planche(.11, .11, 1.75, (x, .05, .86), ((rng.random() - .5) * .08, (rng.random() - .5) * .08, 0), .008), 'bois')
        if k != 1: O.ajout(planche(.08, .08, 1.5, (x, .55, .6), (-.62, 0, 0), .006), 'bois')
    O.ajout(tole(1.8, 1.0, 16, rng).tf(MX((-.82, -.04, .18), (0, -.03, 0))), 'zinc')
    O.ajout(tole(1.8, 1.0, 16, rng).tf(MX((.86, -.07, .22), (.05, .05, .02))), 'zinc')
    O.ajout(planche(3.5, .03, .22, (0, -.12, 1.3), (0, .04, 0), .006), 'rayures', 'xz')
    for k in range(2):  # pneus empilés au pied
        O.ajout(tourne([(.18, .0), (.26, -.01), (.32, .01), (.36, .06), (.37, .12), (.36, .18), (.32, .23), (.26, .25), (.18, .24), (.17, .12)], 12).tf(MX((-1.5 + k * .05, -.5, k * .245), (0, 0, k))), 'caoutchouc')
    # barbelé en spirale sur le dessus
    n = 72; pts = [(-1.7 + 3.4 * i / n, .02 + .2 * math.cos(i / 8 * 2 * PI), 1.62 + .2 * math.sin(i / 8 * 2 * PI)) for i in range(n + 1)]
    O.ajout(tube(pts, .006, 3, caps=False), 'rouille')
    O.ajout(tube([(-1.7, 0, 1.6), (1.7, 0, 1.6)], .005, 3, caps=False), 'rouille')
    return O.finir()

FAIRE = [f_lampadaire, f_baril, f_baril_eventre, f_bloc_beton, f_bloc_beton_casse, f_gravats_briques, f_gravats_beton,
         f_gravats_ferraille, f_feu_circulation, f_borne_fontaine, f_cone, f_benne, f_poubelle_renversee, f_palette,
         f_caisse, f_panneau_tordu, f_banc, f_sacs_sable, f_barricade]
scene = bpy.context.scene
for fn in FAIRE: fn()
note('formes faites')

# =====================================================================================================
# 5. OMBRE DE CAVITÉ CUITE DANS LES COULEURS DE SOMMETS (Cycles, un fil), suie
# =====================================================================================================
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1
scene.world = bpy.data.worlds.new('monde'); scene.world.light_settings.distance = .6
me_sol = bpy.data.meshes.new('sol'); bs = bmesh.new(); bmesh.ops.create_grid(bs, x_segments=1, y_segments=1, size=30); bs.to_mesh(me_sol); bs.free()
SOL = bpy.data.objects.new('sol', me_sol); scene.collection.objects.link(SOL)
scene.cycles.samples = 48
for ob in OBJETS:
    for o in OBJETS: o.hide_render = o is not ob
    me = ob.data
    ca = me.color_attributes.new('Color', 'BYTE_COLOR', 'CORNER')
    me.color_attributes.active_color = ca; me.color_attributes.render_color_index = me.color_attributes.active_color_index
    for o in list(bpy.context.selected_objects): o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
    n = len(me.loops)
    c = np.empty(n * 4, np.float32); ca.data.foreach_get('color', c); c = c.reshape(n, 4)
    ao = c[:, 0]
    suie = np.zeros(len(me.vertices), np.float32)
    if 'suie' in me.attributes: me.attributes['suie'].data.foreach_get('value', suie)
    vi = np.empty(n, np.int32); me.loops.foreach_get('vertex_index', vi)
    f = (.42 + .58 * ao) * (1 - .8 * suie[vi])
    c[:, 0] = c[:, 1] = c[:, 2] = f; c[:, 3] = 1
    ca.data.foreach_set('color', c.ravel())
    if 'suie' in me.attributes: me.attributes.remove(me.attributes['suie'])
note('ombre de cavité cuite')
for o in OBJETS: o.hide_render = False

# =====================================================================================================
# 6. EXPORT GLB
# =====================================================================================================
os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
for o in list(bpy.context.selected_objects): o.select_set(False)
for o in OBJETS: o.select_set(True)
bpy.context.view_layer.objects.active = OBJETS[0]
bpy.ops.export_scene.gltf(filepath=SORTIE, export_format='GLB', use_selection=True, export_apply=True,
                          export_image_format='JPEG', export_image_quality=90, export_vertex_color='ACTIVE',
                          export_all_vertex_colors=False, export_yup=True, export_materials='EXPORT')
note('GLB : %s (%.2f Mo)' % (SORTIE, os.path.getsize(SORTIE) / 1e6))

# =====================================================================================================
# 7. APERÇUS (Cycles, 640 x 480, 16 échantillons, un fil)
# =====================================================================================================
if APERCUS:
    relier_vc(True)
    bpy.data.objects.remove(SOL)
    ms = bpy.data.meshes.new('sol2'); ms.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
    sol2 = bpy.data.objects.new('sol2', ms); scene.collection.objects.link(sol2)
    msol = bpy.data.materials.new('sol'); msol.use_nodes = True; msol.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.12, .115, .11, 1)
    ms.materials.append(msol)
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    scene.cycles.samples = 16; scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = 'PNG'
    w = scene.world; w.use_nodes = True; bg = w.node_tree.nodes['Background']
    sun = bpy.data.objects.new('soleil', bpy.data.lights.new('soleil', 'SUN')); scene.collection.objects.link(sun)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam); scene.camera = cam
    PAR = {o.name: o for o in OBJETS}
    def disposer(places):
        for o in OBJETS: o.hide_render = True; o.location = (0, 0, 0); o.rotation_euler = (0, 0, 0)
        for nom, (x, y, rz) in places.items():
            o = PAR[nom]; o.hide_render = False; o.location = (x, y, 0); o.rotation_euler = (0, 0, rz)
    def vue(nom, places, pos, cible, focale=35, nuit=False):
        disposer(places)
        cam.location = pos; d = Vector(cible) - Vector(pos); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = focale
        for m in MATS[1:]: MAT[m].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 6.0 if nuit else 1.0
        if nuit:
            bg.inputs[0].default_value = (.01, .015, .03, 1); bg.inputs[1].default_value = .5
            sun.data.energy = .15; sun.data.color = (.6, .7, 1.0)
        else:
            bg.inputs[0].default_value = (.35, .3, .3, 1); bg.inputs[1].default_value = .6
            sun.data.energy = 3.5; sun.data.color = (1.0, .72, .5)
        sun.rotation_euler = (math.radians(68), 0, math.radians(-50))
        note(nom, [o.name for o in scene.objects if not o.hide_render and o.type == 'MESH'])
        scene.render.filepath = os.path.join(APERCUS, nom + '.png')
        bpy.ops.render.render(write_still=True); note('aperçu', nom)
    vue('petits', {'baril': (-2.2, 0, .3), 'baril_eventre': (-1.1, 0, 0), 'borne_fontaine': (0, 0, 0), 'cone': (.8, -.3, 0),
                   'poubelle_renversee': (1.8, 0, .5), 'banc': (3.4, .6, 0), 'caisse': (-3.6, .3, .3), 'palette': (-3.5, -1.2, .2),
                   'panneau_tordu': (5, .8, 0)}, (0.8, -6.5, 2.0), (0.6, 0, .55), 32)
    vue('chantier', {'bloc_beton': (-2.2, 0, 0), 'bloc_beton_casse': (1.6, 0, 0), 'gravats_briques': (-2.8, 2.4, 0),
                     'gravats_beton': (0, 2.6, 0), 'gravats_ferraille': (2.8, 2.4, 0), 'sacs_sable': (-1.0, -1.6, 0)},
        (0.5, -6.8, 3.0), (0, 1.0, .3), 30)
    vue('rue-nuit', {'lampadaire': (-4, 2, 0), 'feu_circulation': (5, 4, PI), 'benne': (-2, 2.5, 0), 'barricade': (1.5, -.5, 0),
                     'baril': (3, -1.2, 0), 'cone': (-.5, -1.6, 0)}, (1, -10, 2.2), (0, 2, 2.6), 26, True)
    vue('baril-pres', {'baril': (-.5, 0, 0), 'baril_eventre': (.5, 0, 0)}, (0, -2.6, 1.1), (0, 0, .58), 50)
    vue('bois', {'palette': (-1.6, -.4, .3), 'caisse': (-.2, .4, .4), 'banc': (1.4, .3, -.2), 'panneau_tordu': (2.6, 1.0, -.9)},
        (0.4, -4.6, 1.8), (.4, 0, .6), 32)
    vue('barricade', {'barricade': (0, 0, 0), 'sacs_sable': (.3, -1.0, 0), 'benne': (-2.6, 1.2, .3)}, (0.6, -5.5, 1.5), (-.3, 0, .6), 32)
    vue('feu-pres', {'feu_circulation': (0, 0, 0)}, (6.0, -3.6, 5.6), (7.1, 0, 6.3), 40, True)
    vue('lampe-pres', {'lampadaire': (0, 0, 0)}, (2.6, -3.4, 5.2), (1.0, 0, 6.6), 35, True)
note('fini')
