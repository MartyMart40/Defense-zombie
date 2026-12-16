# Zombie pour Dernier toit, bâti par script avec Blender (module bpy). Même méthode que main-gantee.py.
# Lancer :  <python avec bpy et scikit-image> outils/blender/zombie.py [--apercus DOSSIER] [--voxel MM] [--forme DOSSIER]
#   --apercus : aperçus rendus avec Cycles (face, profil, dos, visage, marche, mort, poses extrêmes)
#   --voxel   : pas de la grille fine en mm (3 par défaut ; 6 pour un essai rapide)
#   --forme   : rend seulement la forme fine en argile (3 vues) puis s'arrête (pour régler la forme vite)
# Écrit modeles/zombie.glb : maillage du jeu (environ 4 000 triangles), maillage loin (environ 800 triangles),
# un squelette de 19 os, les poids, 3 textures 1024 (couleur, rugosité + masque, normales) et 5 animations.
# Mesures en millimètres jusqu'à la conversion finale en mètres.
# Repère Blender : Z en haut, le zombie regarde vers -Y, sa gauche est +X (après export : regarde vers +Z dans Three.js).
import sys, os, time, math
import numpy as np
import bpy, bmesh
from mathutils import Matrix, Vector, Quaternion
from skimage.measure import marching_cubes

T0 = time.time()
ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.normpath(os.path.join(ICI, '..', '..'))
SORTIE = os.path.join(DEPOT, 'modeles', 'zombie.glb')
ARGS = sys.argv[1:]
def arg(nom, defaut=None):
    return ARGS[ARGS.index(nom) + 1] if nom in ARGS else defaut
APERCUS = arg('--apercus')
FORME = arg('--forme')
VOXEL = float(arg('--voxel', 3.0))      # mm, grille fine
GROS = 4                                # la grille grossière a un pas de GROS × VOXEL
TRIS_JEU = 4200
TRIS_LOIN = 800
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
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25

def smax(a, b, k):
    return -smin(-a, -b, k)

def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

def rcone(P, a, b, up, ra, rb, zf=1.0):
    """Cône arrondi à section elliptique (aplati de zf selon 'up'). Rend (dist, t brut, dz)."""
    a = np.asarray(a, np.float32); b = np.asarray(b, np.float32)
    ba = b - a; L2 = float(ba @ ba)
    tb = ((P - a) @ ba) / L2
    t = np.clip(tb, 0, 1)
    d = P - (a + t[:, None] * ba)
    u = np.asarray(up, float); u = u - ba * (u @ ba) / L2; u = (u / np.linalg.norm(u)).astype(np.float32)
    dz = d @ u
    dr2 = np.maximum((d * d).sum(1) - dz * dz, 0)
    dist = np.sqrt(dr2 + (dz / zf) ** 2) - (ra + (rb - ra) * t)
    return dist, tb, dz

def caps(P, a, b, ra, rb=None):
    return rcone(P, a, b, (0, 0, 1) if abs(b[2] - a[2]) < 0.9 * np.linalg.norm(np.subtract(b, a)) else (1, 0, 0), ra, ra if rb is None else rb)[0]

def ellip(P, c, r):
    q = (P - np.asarray(c, np.float32)) / np.asarray(r, np.float32)
    k0 = np.linalg.norm(q, axis=1)
    k1 = np.linalg.norm(q / np.asarray(r, np.float32), axis=1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)

def sphere(P, c, r):
    return np.linalg.norm(P - np.asarray(c, np.float32), axis=1) - r

def rbox(P, c, h, r):
    q = np.abs(P - np.asarray(c, np.float32)) - (np.asarray(h, np.float32) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r

def slab(v, lo, hi):
    return np.maximum(lo - v, v - hi)

def _hash(ix, iy, iz, graine):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (graine * 2654435761)
    h = h & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    h = h ^ (h >> 16)
    return (h & 0xffff).astype(np.float32) / 65535.0

def bruit(P, echelle, graine=0):
    """Bruit de valeurs 3D lissé, entre 0 et 1."""
    q = P / echelle
    i0 = np.floor(q).astype(np.int64); f = (q - i0).astype(np.float32)
    u = f * f * (3 - 2 * f)
    out = np.zeros(len(P), np.float32)
    for dx in (0, 1):
        wx = u[:, 0] if dx else 1 - u[:, 0]
        for dy in (0, 1):
            wy = u[:, 1] if dy else 1 - u[:, 1]
            for dz in (0, 1):
                wz = u[:, 2] if dz else 1 - u[:, 2]
                out += wx * wy * wz * _hash(i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz, graine)
    return out

def fbm(P, echelle, oct_=3, graine=0):
    s = np.zeros(len(P), np.float32); a = 0.5; tot = 0
    for o in range(oct_):
        s += a * bruit(P, echelle / (2 ** o), graine + 17 * o); tot += a; a *= 0.5
    return s / tot

# ---------------------------------------------------------------- squelette au repos (mm), pose en A
# Homme maigre de 1,80 m environ (chaussures comprises).
def cote(sgn):
    S = np.array([sgn * 178, 28, 1408.0])                                   # épaule
    d1 = nrm((sgn * 0.62, -0.06, -0.78)); E = S + 292 * d1                  # coude
    d2 = nrm((sgn * 0.60, -0.16, -0.78)); W = E + 262 * d2                  # poignet
    d3 = nrm((sgn * 0.52, -0.20, -0.83)); Hn = W + 182 * d3                 # bout de la main
    H = np.array([sgn * 92, 16, 925.0])                                     # hanche
    K = np.array([sgn * 100, -6, 505.0])                                    # genou
    A = np.array([sgn * 104, 30, 92.0])                                     # cheville
    T = np.array([sgn * 112, -128, 22.0])                                   # orteils
    return dict(S=S, E=E, W=W, Hn=Hn, H=H, K=K, A=A, T=T, d3=d3)
GA, DR = cote(1), cote(-1)
COTES = ((1, GA), (-1, DR))

# ---------------------------------------------------------------- champ du zombie
def plaies_liste():
    # (centre, rayon, profondeur mm) : morsures et plaies
    return [((-158, -40, 1452), 34, 6.0),     # morsure à l'épaule droite (manche arrachée)
            ((-38, -38, 1498), 20, 4.0),      # morsure au cou
            ((112, -62, 722), 30, 5.0),       # cuisse gauche (trou du pantalon)
            ((-104, -42, 360), 26, 4.5),      # tibia droit (pantalon déchiré au genou)
            ((58, -40, 1738), 17, 5.0),       # tempe gauche enfoncée
            ((-60, 92, 1215), 36, 4.0)]       # dos, côté droit (trou de la chemise)
PLAIES = plaies_liste()

def zone_cotes(P):
    """Poids de la zone où la chemise est arrachée et les côtes sortent (devant, côté gauche)."""
    q = (P[:, [0, 2]] - np.array([82, 1272], np.float32)) / np.array([62, 104], np.float32)
    r = np.sqrt((q ** 2).sum(1))
    return (1 - sstep(0.75, 1.0, r)) * sstep(-20, -60, P[:, 1])

def cheveux(P):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    zone = sstep(1688, 1715, z + 0.25 * np.maximum(0, y + 20)) * sstep(-62, -40, y) * (1 - sstep(70, 82, np.abs(x)) * sstep(1700, 1690, z))
    plaques = sstep(0.38, 0.55, bruit(P, 22, 81) * 0.7 + bruit(P, 9, 83) * 0.3)
    return zone * plaques

def anatomie(P):
    """Le corps nu : rend les distances par région (pour les poids) et quelques infos."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    R = {}
    # --- tronc
    cage = ellip(P, (0, 20, 1300), (138, 98, 172))
    poit = ellip(P, (0, 8, 1362), (148, 92, 84))
    ventre = ellip(P, (0, 30, 1128), (108, 72, 118))
    bass = ellip(P, (0, 22, 975), (148, 94, 108))
    tr = smin(cage, poit, 30); tr = smin(tr, ventre, 45); tr = smin(tr, bass, 45)
    for s in (1, -1):
        tr = smin(tr, ellip(P, (s * 58, 66, 930), (55, 44, 60)), 22)                     # fesses
        tr = smin(tr, caps(P, (s * 36, 30, 1472), (s * 156, 32, 1424), 30, 24), 24)      # trapèzes
        tr = smin(tr, caps(P, (s * 18, -52, 1432), (s * 150, -8, 1436), 10), 10)         # clavicules
        tr = smin(tr, ellip(P, (s * 78, 98, 1335), (50, 13, 66)), 14)                    # omoplates
        tr = smin(tr, ellip(P, (s * 100, -40, 1000), (26, 30, 34)), 18)                  # os des hanches
    # ventre creusé
    tr = smax(tr, -ellip(P, (0, -78, 1150), (70, 26, 60)), 20)
    R['tronc_lisse'] = tr
    # vertèbres qui saillent
    for zz in range(1010, 1470, 36):
        yb = 20 + 98 * math.sqrt(max(0.0, 1 - ((zz - 1300) / 172.0) ** 2)) if zz > 1180 else 30 + 72 * math.sqrt(max(0.0, 1 - ((zz - 1128) / 118.0) ** 2))
        tr = smin(tr, sphere(P, (0, yb - 4, zz), 10), 9)
    # côtes de la zone ouverte
    wz = zone_cotes(P)
    tr_z = tr + 10.0 * wz
    cotes = np.full(len(P), 1e3, np.float32)
    for k in range(6):
        zk = 1372 - k * 37
        a_, b_ = 134 + 3 * k, 96
        qx = x; qy = y - 20
        ang = np.arctan2(qy / b_, qx / a_)
        ex = a_ * np.cos(ang); ey = b_ * np.sin(ang)
        zc = zk - 0.38 * np.maximum(0, -(ey))
        d = np.sqrt((qx - ex) ** 2 + (qy - ey) ** 2 + (z - zc) ** 2) - 8.5
        cotes = np.minimum(cotes, d)
    cotes = cotes + 34 * (1 - wz)
    tronc = smin(tr_z, cotes, 4)
    R['tronc'] = tronc; R['zone'] = wz; R['cotes'] = cotes
    # --- cou
    cou = rcone(P, (0, 18, 1420), (0, -6, 1600), (0, -1, 0), 44, 38, 0.92)[0]
    for s in (1, -1):
        cou = smin(cou, caps(P, (s * 56, 0, 1640), (s * 16, -42, 1440), 11, 10), 10)     # tendons
    cou = smin(cou, ellip(P, (0, -40, 1522), (12, 11, 16)), 6)                           # pomme d'Adam
    R['cou'] = cou
    # --- tête
    crane = ellip(P, (0, 8, 1704), (72, 90, 86))
    face = ellip(P, (0, -50, 1660), (58, 52, 62))
    tete = smin(crane, face, 22)
    for s_ in (1, -1):
        tete = smin(tete, caps(P, (0, -84, 1708), (s_ * 44, -66, 1710), 10, 8), 8)     # arcades
    tete = smin(tete, ellip(P, (0, -78, 1616), (34, 22, 18)), 12)                        # mâchoire du haut
    for s in (1, -1):
        tete = smin(tete, ellip(P, (s * 46, -70, 1662), (20, 16, 12)), 8)                # pommettes
        tete = smax(tete, -ellip(P, (s * 44, -86, 1624), (18, 18, 24)), 10)              # joues creuses
        tete = smax(tete, -ellip(P, (s * 30, -84, 1684), (19, 22, 15)), 5)               # orbites
    # nez rongé
    nez = rcone(P, (0, -96, 1694), (0, -108, 1656), (0, -1, 0), 7, 9, 0.9)[0]
    tete = smin(tete, nez, 6)
    tete = smax(tete, -ellip(P, (0, -108, 1652), (11, 8, 8)), 3)
    tete = smax(tete, -ellip(P, (6, -106, 1668), (6, 8, 11)), 3)
    # bouche sans lèvres : creux devant les dents et gorge sombre derrière
    tete = smax(tete, -ellip(P, (0, -112, 1596), (24, 17, 18)), 4)
    tete = smax(tete, -ellip(P, (0, -88, 1598), (21, 14, 8)), 3)
    # oreilles (la droite déchirée)
    oreilles = np.full(len(P), 1e3, np.float32)
    for s in (1, -1):
        o = ellip(P, (s * 79, 2, 1672), (9, 22, 31))
        o = smax(o, -ellip(P, (s * 85, 2, 1667), (6, 12, 16)), 3)
        if s < 0:
            o = smax(o, 1662 + 8 * np.sin(y * 0.5) - z, 2)
        oreilles = np.minimum(oreilles, o)
    tete = smin(tete, oreilles, 5)
    # plaie à la tempe (creux)
    # cheveux clairsemés : une fine couche de 2 mm, par plaques
    R['cheveux'] = cheveux(P)
    tete = tete - 2.2 * R['cheveux']
    R['tete_sans_yeux'] = tete
    yeux = np.minimum(sphere(P, (30, -65, 1683), 9.5), sphere(P, (-30, -65, 1683), 9.5))
    dents_h = np.full(len(P), 1e3, np.float32); dents_b = dents_h.copy()
    for i in range(-4, 5):
        a = i * 0.27
        xx = 22 * math.sin(a); yy = -99 + 20 * (1 - math.cos(a))
        lg = 7.0 - 0.5 * abs(i)
        dents_h = np.minimum(dents_h, ellip(P, (xx, yy, 1605), (4.4, 4.0, lg)))
        dents_b = np.minimum(dents_b, ellip(P, (xx * 0.95, yy + 2, 1584), (4.2, 3.8, lg - 0.5)))
    tete = smin(tete, yeux, 1.0)
    tete = smin(tete, dents_h, 1.5)
    R['tete'] = tete; R['yeux'] = yeux; R['dents'] = np.minimum(dents_h, dents_b)
    # --- mâchoire
    mach = ellip(P, (0, -86, 1566), (24, 17, 18))
    for s in (1, -1):
        mach = smin(mach, rcone(P, (s * 50, -36, 1610), (s * 19, -82, 1566), (0, 0, 1), 13, 14, 0.9)[0], 10)
        mach = smin(mach, caps(P, (s * 54, -26, 1642), (s * 50, -36, 1604), 12), 8)
    mach = smax(mach, -ellip(P, (0, -110, 1592), (28, 15, 14)), 4)
    mach = smin(mach, dents_b, 1.5)
    R['machoire'] = mach
    # --- bras
    for s, C in COTES:
        S, E, W, Hn, d3 = C['S'], C['E'], C['W'], C['Hn'], C['d3']
        hb, t1, _ = rcone(P, S, E, (0, -1, 0), 40, 29, 0.92)
        hb = smin(hb, ellip(P, S + np.array([s * 4, 0, -20.0]), (46, 46, 56)), 16)      # deltoïde
        ab, t2, _ = rcone(P, E, W, (0, -1, 0), 31, 23, 0.85)
        ab = smin(ab, sphere(P, E + np.array([0, 22, 4.0]), 20), 10)                     # coude pointu
        ab = smin(ab, ellip(P, E + 0.3 * (W - E) + np.array([0, -4, 0.0]), (30, 30, 70)), 16)
        # main en moufle, doigts suggérés, un peu crochus
        n_paume = nrm(np.array([-s, 0.0, 0.0]) - d3 * (np.array([-s, 0, 0.0]) @ d3))   # paume vers le corps
        w_ = nrm(np.cross(d3, n_paume))
        if w_[1] > 0: w_ = -w_                                                           # w_ vers l'avant (côté pouce)
        main_ = rcone(P, W, W + d3 * 78, n_paume, 26, 36, 0.45)[0]
        for i, (ofs, L1, L2) in enumerate(((-1.5, 44, 34), (-0.5, 50, 38), (0.5, 47, 36), (1.5, 38, 30))):
            K0 = W + d3 * 80 + w_ * (ofs * 17.0)
            f1 = nrm(d3 + w_ * ofs * 0.06)
            M1 = K0 + f1 * L1
            f2 = nrm(f1 + n_paume * 0.75)
            T1 = M1 + f2 * L2
            dg = smin(caps(P, K0, M1, 10, 9), caps(P, M1, T1, 9, 7.5), 4)
            main_ = smin(main_, dg, 4.5)
        P1 = W + d3 * 22 + w_ * 26 + n_paume * 10
        P2 = P1 + nrm(d3 * 0.6 + w_ * 0.6 + n_paume * 0.4) * 38
        P3 = P2 + nrm(d3 * 0.8 + n_paume * 0.6) * 30
        main_ = smin(main_, smin(caps(P, P1, P2, 13, 10.5), caps(P, P2, P3, 10.5, 8.5), 4), 8)
        bras = smin(smin(hb, ab, 8), main_, 10)
        R['bras%+d' % s] = bras; R['main%+d' % s] = main_
        R['hb%+d' % s] = hb
        # --- jambe
        H, K, A, T = C['H'], C['K'], C['A'], C['T']
        cu = rcone(P, H, K, (0, -1, 0), 70, 45, 0.95)[0]
        cu = smin(cu, ellip(P, (s * 96, -30, 800), (52, 42, 110)), 30)
        ti = rcone(P, K, A, (0, -1, 0), 42, 29, 0.95)[0]
        ti = smin(ti, ellip(P, (s * 100, 18, 380), (36, 38, 90)), 22)                      # mollet maigre
        ti = smin(ti, sphere(P, K + np.array([0, -24, 0.0]), 25), 10)                       # rotule
        R['jambe%+d' % s] = smin(cu, ti, 14)
        R['cuisse%+d' % s] = cu; R['tibia%+d' % s] = ti
        # chaussure (pied dedans)
        talon = np.array([s * 104, 58, 40.0]); bout = np.array([s * 110, -142, 32.0])
        ch = rcone(P, talon, bout, (0, 0, 1), 38, 35, 0.82)[0]
        ch = smin(ch, rcone(P, A + np.array([0, 4, 34.0]), A + np.array([0, -10, -20.0]), (0, -1, 0), 39, 42, 0.9)[0], 14)
        ch = smax(ch, -z, 3)
        semelle = smax(ch - 4.5, slab(z, 0, 17), 1.5)
        R['chaussure%+d' % s] = smin(ch, semelle, 2)
    # plaies : creux peu profonds
    corps = smin(R['tronc'], R['cou'], 30)
    corps = smin(corps, R['tete'], 24)
    corps = smin(corps, R['machoire'], 4)
    for s in (1, -1):
        corps = smin(corps, R['bras%+d' % s], 18)
        corps = smin(corps, R['jambe%+d' % s], 40)
    return R, corps

def creux_plaies(P, d, k=1.0):
    n = bruit(P, 9.0, 5)
    for c, r, p in PLAIES:
        w = 1 - sstep(r * 0.5, r, sphere(P, c, 0) )
        d = d + k * p * w * (0.55 + 0.45 * n)
    return d

def champ(P, complet=False):
    P = P.astype(np.float32)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    R, corps = anatomie(P)
    corps = creux_plaies(P, corps)
    # --- chemise
    plis = (fbm(P * np.array([1, 1, 0.55], np.float32), 55, 3, 3) - 0.5) * 11.0
    base_ch = smin(R['tronc_lisse'], ellip(P, (0, 24, 1110), (134, 92, 200)), 50)
    base_ch = smin(base_ch, smin(R['hb+1'], R['hb-1'], 1), 30)
    base_ch = smin(base_ch, R['cou'] + 6, 18)
    chem = base_ch - (7.0 + 6.0 * sstep(1110, 990, z)) + plis
    # manches : gauche longue déchirée à mi-avant-bras, droite arrachée en haut du bras
    manches = []
    for s, C in COTES:
        S, E, W = C['S'], C['E'], C['W']
        mb, t1, _ = rcone(P, S, E, (0, -1, 0), 48, 39, 0.95)
        ma, t2, _ = rcone(P, E, W, (0, -1, 0), 40, 33, 0.9)
        m_ = smin(mb, ma, 12) + plis * 0.8
        dch = bruit(P, 14, 11 + s)
        if s > 0:
            lim = (t2 - (0.45 + 0.22 * (dch - 0.5))) * 260        # >0 au-delà du bord
            m_ = smax(m_, np.where(t2 > -0.2, lim, -1e3), 2)
        else:
            lim = (t1 - (0.30 + 0.35 * (dch - 0.5))) * 290
            m_ = smax(m_, lim, 2)
        manches.append(m_)
    chem = smin(chem, np.minimum(*manches), 10)
    # coupes : col, bas en lambeaux, trous
    zcol = 1448 - 80 * np.clip((-y - 10) / 80.0, 0, 1) * (1 - sstep(40, 80, np.abs(x)))
    coupe = z - zcol
    lamb = bruit(P * np.array([1, 1, 0.15], np.float32), 22, 21)       # lanières verticales
    zbas = 905 + 70 * (fbm(P, 60, 2, 23) - 0.5) + 55 * sstep(0.55, 0.8, lamb)
    zbas = np.where(x < -40, zbas - 40 * sstep(0.6, 0.85, lamb), zbas)  # un pan plus long à droite
    coupe = np.maximum(coupe, zbas - z)
    wz = R['zone']
    trou1 = (wz + 0.35 * (bruit(P, 12, 31) - 0.5)) - 0.42
    trou2 = 1 - sstep(0, 1, np.linalg.norm((P - np.array([-62, 100, 1212], np.float32)) / np.array([48, 60, 58], np.float32), axis=1) - 0.25 * bruit(P, 10, 33))
    trou2 = trou2 - 0.5
    coupe = np.maximum(coupe, np.maximum(trou1, trou2) * 80)
    chem = smax(chem, coupe, 2.0)
    # --- pantalon
    pl2 = (fbm(P, 55, 2, 41) - 0.5) * 8.0
    hanches = ellip(P, (0, 22, 985), (132, 88, 96))
    pant = smin(smin(hanches, R['tronc_lisse'], 20), smin(R['jambe+1'], R['jambe-1'], 1), 40) - 7.5 + pl2
    jambes_l = []
    for s, C in COTES:
        jl = rcone(P, C['H'], C['K'], (0, -1, 0), 68, 51, 0.95)[0]
        jl = smin(jl, rcone(P, C['K'], C['A'], (0, -1, 0), 51, 46, 0.95)[0], 20) + pl2
        jambes_l.append(jl)
    pant = smin(pant, np.minimum(*jambes_l), 20)
    db = bruit(P, 16, 43)
    zbas_g = 150 + 40 * (db - 0.5)
    zbas_d = 455 + 60 * (db - 0.5) + 40 * sstep(0.6, 0.85, bruit(P * np.array([1, 1, 0.2], np.float32), 18, 45))
    pcoupe = np.maximum(z - 1050, np.where(x > 0, zbas_g - z, zbas_d - z))
    trou3 = 1 - sstep(0, 1, np.linalg.norm((P - np.array([112, -62, 722], np.float32)) / np.array([44, 60, 52], np.float32), axis=1) - 0.3 * bruit(P, 9, 47))
    pcoupe = np.maximum(pcoupe, (trou3 - 0.5) * 80)
    pant = smax(pant, pcoupe, 2.0)
    # ceinture et boucle
    ceint = smax(hanches - 13.0, slab(z, 1008, 1040), 1.5)
    ceint = smin(ceint, rbox(P, (0, -112, 1024), (24, 6, 18), 3), 2)
    # chaussures
    chaus = np.minimum(R['chaussure+1'], R['chaussure-1'])
    tout = smin(corps, chem, 1.2)
    tout = smin(tout, pant, 1.2)
    tout = smin(tout, ceint, 1.0)
    tout = smin(tout, chaus, 6)
    if not complet:
        return tout
    return dict(tout=tout, R=R, corps=corps, chem=chem, pant=pant, ceint=ceint, chaus=chaus, coupe=coupe, pcoupe=pcoupe)

# ---------------------------------------------------------------- 1. surface fine (bande étroite)
note('champ grossier')
lo = np.array([-680, -260, -8], np.float32); hi = np.array([680, 300, 1820], np.float32)
PG = VOXEL * GROS
ng = ((hi - lo) / PG).astype(int) + 2
hi = lo + PG * (ng - 1)
gx = [lo[i] + PG * np.arange(ng[i]) for i in range(3)]
G = np.meshgrid(*gx, indexing='ij')
Pg = np.stack([g.ravel() for g in G], 1).astype(np.float32)
volg = np.concatenate([champ(Pg[i:i + 400000]) for i in range(0, len(Pg), 400000)]).reshape(ng)
del Pg, G
note('grille grossière %s' % (tuple(ng),))
nf = (ng - 1) * GROS + 1
def agrandir(a, ax):
    a = np.moveaxis(a, ax, 0); n = a.shape[0]
    out = np.empty(((n - 1) * GROS + 1,) + a.shape[1:], np.float32)
    for k in range(GROS):
        out[k:-1:GROS] = a[:-1] * (1 - k / GROS) + a[1:] * (k / GROS)
    out[-1] = a[-1]
    return np.moveaxis(out, 0, ax)
vol = volg
for ax in range(3): vol = agrandir(vol, ax)
vol = np.ascontiguousarray(vol)
del volg
proche = np.nonzero(np.abs(vol.ravel()) < PG * 1.6)[0]
note('grille fine %s, %d points près de la surface' % (tuple(nf), len(proche)))
for i in range(0, len(proche), 400000):
    idx = proche[i:i + 400000]
    ii = np.stack(np.unravel_index(idx, nf), 1).astype(np.float32)
    vol.ravel()[idx] = champ(lo + ii * VOXEL)
V, F, _, _ = marching_cubes(vol, 0.0, spacing=(VOXEL,) * 3)
V = (V + lo).astype(np.float32)
del vol
note('surface fine : %d sommets, %d triangles' % (len(V), len(F)))

# ---------------------------------------------------------------- scène Blender
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

def objet_maillage(nom, V, F):
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', (V * 0.001).astype(np.float32).ravel())
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype=np.int32))
    me.update(calc_edges=True); me.validate()
    ob = bpy.data.objects.new(nom, me); scene.collection.objects.link(ob)
    return ob

def actif(ob):
    for o in list(bpy.context.selected_objects): o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)

haut = objet_maillage('zombie_fin', V, F)
del V, F
actif(haut)
bm = bmesh.new(); bm.from_mesh(haut.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(haut.data); bm.free()
m = haut.modifiers.new('lisse', 'SMOOTH'); m.factor = 0.5; m.iterations = 2
bpy.ops.object.modifier_apply(modifier='lisse')
for p in haut.data.polygons: p.use_smooth = True

# ---------------------------------------------------------------- outils d'aperçu (Cycles, un seul fil)
def preparer_rendu(echant=24):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.render.threads_mode = 'FIXED'; scene.render.threads = 1
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    scene.cycles.samples = echant
    try: scene.cycles.use_denoising = True
    except Exception: pass
    scene.view_settings.view_transform = 'AgX'
    if not scene.world: scene.world = bpy.data.worlds.new('monde')
    w = scene.world; w.use_nodes = True
    bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (0.05, 0.055, 0.065, 1); bg.inputs[1].default_value = 1.0
    if not w.node_tree.nodes.get('World Output'):
        wo = w.node_tree.nodes.new('ShaderNodeOutputWorld'); w.node_tree.links.new(bg.outputs[0], wo.inputs[0])
    def lampe(nom, pos, energie, couleur, taille, cible=(0, 0, 1.0)):
        ld = bpy.data.lights.new(nom, 'AREA'); ld.energy = energie; ld.color = couleur; ld.size = taille
        lo_ = bpy.data.objects.new(nom, ld); scene.collection.objects.link(lo_); lo_.location = pos
        lo_.rotation_euler = (Vector(cible) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    lampe('cle', (-2.2, -2.6, 3.0), 320, (1.0, 0.88, 0.75), 1.2)
    lampe('remplissage', (2.8, -1.6, 1.4), 70, (0.7, 0.8, 1.0), 2.0)
    lampe('contre', (0.8, 3.0, 2.6), 300, (0.85, 0.9, 1.0), 1.0)
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
    sol = bpy.context.active_object; sol.name = 'sol_apercu'
    ms = bpy.data.materials.new('sol'); ms.use_nodes = True
    pbs = ms.node_tree.nodes.get('Principled BSDF'); pbs.inputs['Base Color'].default_value = (0.09, 0.085, 0.08, 1); pbs.inputs['Roughness'].default_value = 0.9
    sol.data.materials.append(ms)
    cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); scene.collection.objects.link(cam)
    scene.camera = cam
    return cam

def photo(cam, dossier, nom, pos, cible, focale):
    cam.location = pos; cam.data.lens = focale
    cam.rotation_euler = (Vector(cible) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = os.path.join(dossier, nom + '.png')
    bpy.ops.render.render(write_still=True)
    note('aperçu', nom)

if FORME:
    os.makedirs(FORME, exist_ok=True)
    argile = bpy.data.materials.new('argile'); argile.use_nodes = True
    pa = argile.node_tree.nodes.get('Principled BSDF'); pa.inputs['Base Color'].default_value = (0.5, 0.48, 0.45, 1); pa.inputs['Roughness'].default_value = 0.6
    haut.data.materials.append(argile)
    cam = preparer_rendu(16)
    photo(cam, FORME, 'forme-face', (0.5, -4.2, 1.1), (0, 0, 0.92), 50)
    photo(cam, FORME, 'forme-profil', (4.2, -0.4, 1.1), (0, 0, 0.92), 50)
    photo(cam, FORME, 'forme-dos', (-0.4, 4.2, 1.1), (0, 0, 0.92), 50)
    photo(cam, FORME, 'forme-visage', (0.25, -0.75, 1.72), (0, -0.04, 1.66), 70)
    note('forme seulement : fini')
    sys.exit(0)

# ---------------------------------------------------------------- 2. maillage du jeu (décimé)
def decimer(ob, cible):
    actif(ob)
    m = ob.modifiers.new('deci', 'DECIMATE'); m.ratio = min(1.0, cible / len(ob.data.polygons)); m.use_collapse_triangulate = True
    while ob.modifiers[0].name != 'deci':
        bpy.ops.object.modifier_move_up(modifier='deci')
    bpy.ops.object.modifier_apply(modifier='deci')

bas = haut.copy(); bas.data = haut.data.copy(); bas.name = 'zombie'; bas.data.name = 'zombie'
scene.collection.objects.link(bas)
decimer(bas, 60000)
decimer(bas, TRIS_JEU)
note('maillage du jeu : %d triangles' % len(bas.data.polygons))

# ---------------------------------------------------------------- 3. attributs du maillage fin (pour la cuisson)
def attributs(P):
    C = champ(P, True); R = C['R']
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    D = np.stack([C['corps'], C['chem'], C['pant'], C['ceint'], C['chaus']], 1)
    W = np.exp(-(D - D.min(1, keepdims=True)) / 0.8); W /= W.sum(1, keepdims=True)
    peau, chem, pant, ceint, chaus = W.T
    A = dict(chemise=chem, pantalon=pant, ceinture=ceint * (1 - sstep(16, 26, np.abs(x)) * (y < -90)),
             boucle=ceint * (1 - sstep(16, 26, np.abs(x))) * (y < -90), chaussure=chaus)
    wz = R['zone']
    A['os'] = peau * np.clip(wz * 1.6, 0, 1) * (1 - sstep(-0.5, 2.0, R['cotes'] - (R['tronc'] - 0.0)))
    A['chair'] = peau * np.clip((wz - 0.25) * 2.0, 0, 1) * (1 - A['os'])
    dn = peau * (1 - sstep(0.3, 1.6, R['dents'] - np.minimum(R['tete_sans_yeux'], R['machoire'])))
    ai = np.arcsin(np.clip(x / 23.0, -1, 1)) / 0.27 + 0.5
    fente = 1 - sstep(0.12, 0.3, np.abs(ai - np.round(ai)))
    A['dents'] = dn * (1 - 0.85 * fente)
    A['oeil'] = peau * (1 - sstep(0.3, 1.5, R['yeux'] - R['tete_sans_yeux']))
    pl = np.zeros(len(P), np.float32); halo = np.zeros(len(P), np.float32); cou_ = np.zeros(len(P), np.float32)
    nb = bruit(P, 7, 61)
    for c, r, p in PLAIES:
        d = sphere(P, c, 0)
        pl = np.maximum(pl, (1 - sstep(r * 0.45, r * 1.05, d + 8 * (nb - 0.5))))
        halo = np.maximum(halo, (1 - sstep(r * 0.9, r * 2.0, d + 14 * (nb - 0.5))))
        # coulures vers le bas
        bande = 1 - sstep(0.2, 0.6, np.abs(x - c[0] + 20 * (bruit(P * np.array([1, 0.2, 0.05], np.float32), 9, 63) - 0.5)) / r)
        cote_ = 1 - sstep(30, 70, np.abs(y - c[1]))
        long_ = 120 + 160 * bruit(P * np.array([1, 1, 0.1], np.float32), 12, 65)
        cou_ = np.maximum(cou_, bande * cote_ * (z < c[2]) * np.exp(-(c[2] - z) / long_))
    A['plaie'] = pl * peau
    # sang de la bouche : menton, cou, devant de la chemise
    trainee = sstep(0.48, 0.72, bruit(P * np.array([1, 0.2, 0.04], np.float32), 13, 67))
    bouche = (1 - sstep(60, 110, np.abs(x))) * (1 - sstep(-40, 0, y)) * (z < 1600) * np.exp(-np.maximum(0, 1592 - z) / 260)
    bouche = bouche * np.maximum(trainee, (1 - sstep(8, 40, 1598 - z)) * sstep(0.4, 0.6, bruit(P, 10, 71)))
    tache = (1 - sstep(0.6, 1.0, np.linalg.norm((P[:, [0, 2]] - np.array([-25, 1230], np.float32)) / np.array([85, 120], np.float32), axis=1) + 0.35 * (bruit(P, 25, 69) - 0.5))) * (y < -30)
    A['sang'] = np.clip(np.maximum.reduce([halo * 0.85, cou_, bouche, tache * 0.8 * chem]), 0, 1)
    # salissures : bas du pantalon, bords déchirés
    A['sale'] = np.clip(sstep(560, 140, z) * (pant + chaus * 0.5) + (1 - sstep(0, 10, np.abs(C['coupe']))) * chem * 0.8
                        + (1 - sstep(0, 10, np.abs(C['pcoupe']))) * pant * 0.8, 0, 1)
    so = np.zeros(len(P), np.float32)
    for s in (1, -1):
        so = np.maximum(so, 1 - sstep(10, 32, sphere(P, (s * 30, -80, 1683), 0)))
    so = np.maximum(so, 1 - sstep(18, 46, sphere(P, (0, -104, 1596), 0)))
    so = np.maximum(so, 1 - sstep(6, 22, sphere(P, (0, -108, 1654), 0)))
    A['sombre'] = np.maximum(so * peau, dn * fente * 0.9)
    A['peau'] = peau
    A['cheveux'] = peau * R['cheveux']
    return A

Vh = np.empty(len(haut.data.vertices) * 3, np.float32); haut.data.vertices.foreach_get('co', Vh)
Vh = Vh.reshape(-1, 3) * 1000.0
ATT = {}
for i in range(0, len(Vh), 300000):
    a = attributs(Vh[i:i + 300000])
    for k, v in a.items(): ATT.setdefault(k, []).append(v.astype(np.float32))
for k, v in ATT.items():
    at = haut.data.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set('value', np.concatenate(v))
del ATT
note('attributs du maillage fin')

# ---------------------------------------------------------------- 4. dépliage UV (tête et mains agrandies : plus de pixels)
actif(bas)
Vb0 = np.empty(len(bas.data.vertices) * 3, np.float32); bas.data.vertices.foreach_get('co', Vb0)
Vb0 = Vb0.reshape(-1, 3)
Vt = Vb0.copy() * 1000
ct = np.array([0, -10, 1660.0])
wt = sstep(1540, 1580, Vt[:, 2])[:, None]
Vt = Vt + wt * (Vt - ct) * 1.1                      # tête 2,1 fois plus grande au dépliage
bas.data.vertices.foreach_set('co', (Vt * 0.001).astype(np.float32).ravel())
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003, area_weight=0.0)
bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
bpy.ops.object.mode_set(mode='OBJECT')
bas.data.vertices.foreach_set('co', Vb0.ravel())
bas.data.update()
for p in bas.data.polygons: p.use_smooth = True
note('UV faits')

# ---------------------------------------------------------------- 5. matériau source (maillage fin)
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
    def veines(self, vec, echelle):
        nd = self.n.new('ShaderNodeTexVoronoi'); nd.feature = 'DISTANCE_TO_EDGE'; self._in(nd.inputs['Vector'], vec)
        nd.inputs['Scale'].default_value = echelle
        return nd.outputs['Distance']

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple([(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c] + [1.0])

src = bpy.data.materials.new('source')
N = Noeuds(src)
geo = N.n.new('ShaderNodeNewGeometry')
vmm = N.n.new('ShaderNodeVectorMath'); vmm.operation = 'SCALE'; N.l.new(geo.outputs['Position'], vmm.inputs[0]); vmm.inputs['Scale'].default_value = 1000.0
Pmm = vmm.outputs[0]
sep = N.n.new('ShaderNodeSeparateXYZ'); N.l.new(Pmm, sep.inputs[0])
Zmm = sep.outputs[2]
A_ = {k: N.attr(k) for k in ('chemise', 'pantalon', 'ceinture', 'boucle', 'chaussure', 'os', 'chair', 'dents', 'oeil', 'plaie', 'sang', 'sale', 'sombre', 'peau', 'cheveux')}
n_fin = N.bruit(Pmm, 0.9, 6, 0.6)            # grain fin (pores, trame)
n_moy = N.bruit(Pmm, 0.08, 4, 0.55)          # marbrures
n_gros = N.bruit(Pmm, 0.02, 3, 0.5)          # grandes taches
n_trame = N.bruit(Pmm, 2.2, 3, 0.4)          # fils du tissu
v1 = N.veines(Pmm, 0.025); v2 = N.veines(Pmm, 0.06)
veine = N.m('MAXIMUM', N.m('SUBTRACT', 1.0, N.lisse(v1, 0.0, 0.035)), N.m('MULTIPLY', N.m('SUBTRACT', 1.0, N.lisse(v2, 0.0, 0.05)), 0.6))
veine = N.m('MULTIPLY', veine, N.lisse(n_gros, 0.5, 0.8))
# peau gris vert malade, marbrures violacées, veines sombres
n_crasse = N.bruit(Pmm, 0.035, 4, 0.6)
c_peau = N.mix(n_moy, srgb('#4b5442'), srgb('#6e7559'))
c_peau = N.mix(N.m('MULTIPLY', N.lisse(n_gros, 0.55, 0.75), 0.65), c_peau, srgb('#564550'))
c_peau = N.mix(N.m('MULTIPLY', N.lisse(n_moy, 0.62, 0.8), 0.35), c_peau, srgb('#7f7a5c'))
c_peau = N.mix(N.m('MULTIPLY', N.lisse(n_crasse, 0.5, 0.75), 0.55), c_peau, srgb('#352f25'))
c_peau = N.mix(N.m('MULTIPLY', veine, 0.4), c_peau, srgb('#2c3534'))
c_peau = N.mix(N.m('MULTIPLY', A_['sombre'], 0.9), c_peau, srgb('#1a1412'))
c_chev = N.mix(N.bruit(Pmm, 3.0, 2, 0.5), srgb('#1c1915'), srgb('#3a342b'))
c_peau = N.mix(N.lisse(A_['cheveux'], 0.2, 0.6), c_peau, c_chev)
c_plaie = N.mix(n_fin, srgb('#2a0806'), srgb('#5e130d'))
c_plaie = N.mix(N.lisse(n_moy, 0.55, 0.7), c_plaie, srgb('#2a120c'))
c_os = N.mix(n_fin, srgb('#7d7052'), srgb('#a39672'))
c_chair = N.mix(n_fin, srgb('#2a0907'), srgb('#4e120d'))
c_dents = N.mix(n_fin, srgb('#6f603f'), srgb('#9c8c64'))
c_oeil = N.mix(n_fin, srgb('#6a6650'), srgb('#8c876c'))
# tissus clairs et neutres (le jeu les teinte), saleté
c_chem = N.mix(n_trame, srgb('#bdb6a6'), srgb('#d6d0c2'))
c_pant = N.mix(n_trame, srgb('#a9a394'), srgb('#c2bcad'))
crasse = N.m('MULTIPLY', N.lisse(n_gros, 0.4, 0.75), 0.55)
c_chem = N.mix(crasse, c_chem, srgb('#8c8474'))
c_pant = N.mix(crasse, c_pant, srgb('#857d6c'))
c_ch = N.mix(n_moy, srgb('#2a211a'), srgb('#46372a'))
c_ceint = N.mix(n_fin, srgb('#241a14'), srgb('#3a2a1f'))
c_boucle = srgb('#77705f')
col = c_peau
col = N.mix(A_['plaie'], col, c_plaie)
col = N.mix(A_['chair'], col, c_chair)
col = N.mix(A_['os'], col, c_os)
col = N.mix(A_['dents'], col, c_dents)
col = N.mix(A_['oeil'], col, c_oeil)
col = N.mix(A_['chemise'], col, c_chem)
col = N.mix(A_['pantalon'], col, c_pant)
col = N.mix(A_['chaussure'], col, c_ch)
col = N.mix(A_['ceinture'], col, c_ceint)
col = N.mix(A_['boucle'], col, c_boucle)
sale = N.m('MULTIPLY', A_['sale'], N.m('ADD', 0.45, N.m('MULTIPLY', n_moy, 0.6)))
col = N.mix(N.m('MINIMUM', sale, 0.85), col, srgb('#4a3e2e'))
sang = N.m('MULTIPLY', A_['sang'], N.lisse(N.m('ADD', n_moy, N.m('MULTIPLY', A_['sang'], 0.5)), 0.35, 0.6))
c_sang = N.mix(N.lisse(n_gros, 0.3, 0.7), srgb('#4a0e09'), srgb('#230705'))
col = N.mix(sang, col, c_sang)
# rugosité
tis = N.m('ADD', N.m('ADD', A_['chemise'], A_['pantalon']), 0.0)
rg = N.m('ADD', 0.52, N.m('MULTIPLY', n_moy, 0.18))                      # peau un peu grasse
rg = N.mixf(tis, rg, N.m('ADD', 0.86, N.m('MULTIPLY', n_trame, 0.1)))
rg = N.mixf(A_['chaussure'], rg, N.m('ADD', 0.5, N.m('MULTIPLY', n_moy, 0.25)))
rg = N.mixf(A_['ceinture'], rg, 0.55); rg = N.mixf(A_['boucle'], rg, 0.35)
rg = N.mixf(N.m('MAXIMUM', A_['plaie'], A_['chair']), rg, 0.28)
rg = N.mixf(A_['cheveux'], rg, 0.75); rg = N.mixf(A_['oeil'], rg, 0.18); rg = N.mixf(A_['dents'], rg, 0.4); rg = N.mixf(A_['os'], rg, 0.45)
rg = N.mixf(N.m('MULTIPLY', sang, 0.8), rg, 0.32)
# masque des vêtements : 1 chemise, 0,5 pantalon, 0 le reste (peau, chaussures, ceinture)
masque = N.m('ADD', A_['chemise'], N.m('MULTIPLY', A_['pantalon'], 0.5))
# relief (mm)
h = N.m('MULTIPLY', n_fin, N.m('MULTIPLY', A_['peau'], 0.18))
h = N.m('ADD', h, N.m('MULTIPLY', veine, N.m('MULTIPLY', A_['peau'], 0.25)))
h = N.m('ADD', h, N.m('MULTIPLY', N.m('ADD', N.m('MULTIPLY', n_trame, 0.16), N.m('MULTIPLY', n_moy, 0.6)), tis))
h = N.m('ADD', h, N.m('MULTIPLY', N.bruit(Pmm, 0.35, 5, 0.7), N.m('MULTIPLY', N.m('MAXIMUM', A_['plaie'], A_['chair']), 1.2)))
h = N.m('ADD', h, N.m('MULTIPLY', n_moy, N.m('MULTIPLY', A_['chaussure'], 0.4)))
h = N.m('ADD', h, N.m('MULTIPLY', N.bruit(Pmm, 3.0, 2, 0.5), N.m('MULTIPLY', A_['cheveux'], 0.3)))
h = N.m('MULTIPLY', h, 0.001)
bump = N.n.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0; bump.inputs['Strength'].default_value = 1.0
N.l.new(h, bump.inputs['Height'])
emis = N.n.new('ShaderNodeEmission')
bsdf = N.n.new('ShaderNodeBsdfPrincipled'); N.l.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
sortie = N.n.new('ShaderNodeOutputMaterial')
haut.data.materials.append(src)
SRC = dict(col=col, rg=rg, masque=masque, emis=emis, bsdf=bsdf, out=sortie)

# ---------------------------------------------------------------- 6. matériau du jeu et cuisson
def image(nom, couleur):
    im = bpy.data.images.new(nom, TEX, TEX, alpha=False)
    im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
    return im
IM = dict(col=image('zombie_couleur', True), rg=image('zombie_rugosite', False), nrm=image('zombie_normales', False),
          ao=image('zombie_ao', False), masque=image('zombie_masque', False))
jeu = bpy.data.materials.new('zombie')
G_ = Noeuds(jeu)
pb = G_.n.new('ShaderNodeBsdfPrincipled'); out = G_.n.new('ShaderNodeOutputMaterial')
G_.l.new(pb.outputs[0], out.inputs['Surface'])
pb.inputs['Metallic'].default_value = 0.0
TN = {}
for k, im in IM.items():
    nd = G_.n.new('ShaderNodeTexImage'); nd.image = im; TN[k] = nd
G_.l.new(TN['col'].outputs['Color'], pb.inputs['Base Color'])
spl = G_.n.new('ShaderNodeSeparateColor'); G_.l.new(TN['rg'].outputs['Color'], spl.inputs[0]); G_.l.new(spl.outputs[1], pb.inputs['Roughness'])
nm = G_.n.new('ShaderNodeNormalMap'); G_.l.new(TN['nrm'].outputs['Color'], nm.inputs['Color']); G_.l.new(nm.outputs[0], pb.inputs['Normal'])
jeu.use_backface_culling = True
bas.data.materials.clear(); bas.data.materials.append(jeu)

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1
CAGE, RAYON = 0.014, 0.03

def cuire(type_, cle, echant):
    if type_ == 'EMIT':
        src.node_tree.links.new(SRC[cle], SRC['emis'].inputs['Color'])
        src.node_tree.links.new(SRC['emis'].outputs[0], SRC['out'].inputs['Surface'])
    else:
        src.node_tree.links.new(SRC['bsdf'].outputs[0], SRC['out'].inputs['Surface'])
    scene.cycles.samples = echant
    for o in list(bpy.context.selected_objects): o.select_set(False)
    haut.select_set(True); bas.select_set(True); bpy.context.view_layer.objects.active = bas
    jeu.node_tree.nodes.active = TN[cle if type_ == 'EMIT' else {'NORMAL': 'nrm', 'AO': 'ao'}[type_]]
    kw = dict(type=type_, use_selected_to_active=True, cage_extrusion=CAGE, max_ray_distance=RAYON, margin=6)
    if type_ == 'NORMAL': kw['normal_space'] = 'TANGENT'
    bpy.ops.object.bake(**kw)
    note('cuisson', type_, cle)

scene.world = bpy.data.worlds.new('monde')
cuire('EMIT', 'col', 4)
cuire('EMIT', 'rg', 4)
cuire('EMIT', 'masque', 1)
cuire('NORMAL', 'NORMAL', 4)
scene.world.light_settings.distance = 0.04
cuire('AO', 'AO', 12)
NPX = TEX * TEX * 4
def px(im):
    a = np.empty(NPX, np.float32); im.pixels.foreach_get(a); return a
pc, prg, pao, pms = px(IM['col']), px(IM['rg']), px(IM['ao']), px(IM['masque'])
f = 0.55 + 0.45 * pao[0::4]                         # ombre de cavité dans la couleur
for c in range(3): pc[c::4] *= f
IM['col'].pixels.foreach_set(pc)
# texture rugosité : R = masque des vêtements, G = rugosité, B = 0 (métal)
rgo = prg.copy(); rgo[0::4] = pms[0::4]; rgo[2::4] = 0.0; rgo[3::4] = 1.0
IM['rg'].pixels.foreach_set(rgo)
for k in ('ao', 'masque'):
    jeu.node_tree.nodes.remove(TN[k]); bpy.data.images.remove(IM[k]); del IM[k]
for k in ('col', 'rg', 'nrm'):
    IM[k].pack()
    if APERCUS:
        os.makedirs(APERCUS, exist_ok=True)
        IM[k].save(filepath=os.path.join(APERCUS, 'tex-%s.png' % k))
bpy.data.objects.remove(haut)
note('textures faites')

# ---------------------------------------------------------------- 7. squelette
OS = [('bassin', (0, 14, 960), (0, 18, 1090), (0, -1, 0), None),
      ('colonne', (0, 18, 1090), (0, 24, 1250), (0, -1, 0), 'bassin'),
      ('torse', (0, 24, 1250), (0, 14, 1440), (0, -1, 0), 'colonne'),
      ('cou', (0, 14, 1440), (0, -4, 1585), (0, -1, 0), 'torse'),
      ('tete', (0, -4, 1585), (0, -6, 1760), (0, -1, 0), 'cou'),
      ('machoire', (0, -30, 1625), (0, -84, 1566), (0, 0, 1), 'tete')]
for s, C in COTES:
    c = 'g' if s > 0 else 'd'
    OS += [('epaule_' + c, (s * 28, 16, 1428), (s * 168, 28, 1412), (0, 0, 1), 'torse'),
           ('bras_' + c, tuple(C['S']), tuple(C['E']), (0, -1, 0), 'epaule_' + c),
           ('avantbras_' + c, tuple(C['E']), tuple(C['W']), (0, -1, 0), 'bras_' + c),
           ('main_' + c, tuple(C['W']), tuple(C['Hn']), (0, -1, 0), 'avantbras_' + c),
           ('cuisse_' + c, tuple(C['H']), tuple(C['K']), (0, -1, 0), 'bassin'),
           ('tibia_' + c, tuple(C['K']), tuple(C['A']), (0, -1, 0), 'cuisse_' + c),
           ('pied_' + c, tuple(C['A']), tuple(C['T']), (0, 0, 1), 'tibia_' + c)]
OSD = {o[0]: o for o in OS}
noms = [o[0] for o in OS]

def cadre(nom):
    _, h, t, up, _ = OSD[nom]
    yv = nrm(np.array(t, float) - h); zv = np.array(up, float); zv = nrm(zv - yv * (zv @ yv)); xv = np.cross(yv, zv)
    return np.stack([xv, yv, zv], 1), np.array(h, float)
RF = {n: cadre(n) for n in noms}

arm_d = bpy.data.armatures.new('squelette'); arm = bpy.data.objects.new('squelette', arm_d)
scene.collection.objects.link(arm); actif(arm)
bpy.ops.object.mode_set(mode='EDIT')
for nom, h, t, up, par in OS:
    eb = arm_d.edit_bones.new(nom)
    eb.head = Vector(np.array(h) * 0.001); eb.tail = Vector(np.array(t) * 0.001)
    eb.align_roll(Vector(up))
    if par: eb.parent = arm_d.edit_bones[par]
    eb.use_deform = True
bpy.ops.object.mode_set(mode='OBJECT')

# ---------------------------------------------------------------- 8. poids de peau
def param_chaine(P, pts):
    """Abscisse le long d'une chaîne de points (mm), prolongée au-delà des deux bouts."""
    best = np.full(len(P), 1e9); s = np.zeros(len(P)); cum = 0.0
    for k in range(len(pts) - 1):
        a, b = np.asarray(pts[k], float), np.asarray(pts[k + 1], float)
        ba = b - a; L = np.linalg.norm(ba)
        tb = ((P - a) @ ba) / (L * L)
        t = np.clip(tb, -1e9 if k == 0 else 0, 1e9 if k == len(pts) - 2 else 1)
        d = np.linalg.norm(P - (a + np.clip(tb, 0, 1)[:, None] * ba), axis=1)
        m = d < best; best = np.where(m, d, best); s = np.where(m, cum + t * L, s)
        cum += L
    return s

def poids(Vmm, ob):
    R, _ = anatomie(Vmm.astype(np.float32))
    x, y, z = Vmm[:, 0], Vmm[:, 1], Vmm[:, 2]
    grp = [R['tronc_lisse'], R['cou'], np.minimum(R['tete'], R['tete_sans_yeux']), R['machoire'],
           R['bras+1'], R['bras-1'], np.minimum(R['jambe+1'], R['chaussure+1']), np.minimum(R['jambe-1'], R['chaussure-1'])]
    grp = np.stack(grp, 1)
    gw = np.exp(-(grp - grp.min(1, keepdims=True)) / 5.0); gw /= gw.sum(1, keepdims=True)
    W = {n: np.zeros(len(Vmm)) for n in noms}
    g = gw[:, 0]
    wb = 1 - sstep(1030, 1120, z); wt = sstep(1200, 1310, z); wc = np.clip(1 - wb - wt, 0, 1)
    W['bassin'] += g * wb; W['colonne'] += g * wc
    for s in (1, -1):
        c = 'g' if s > 0 else 'd'
        we = sstep(70, 150, s * x) * sstep(1330, 1420, z) * (s * x > 0)
        W['epaule_' + c] += g * wt * we
    W['torse'] += g * wt * (1 - sstep(70, 150, np.abs(x)) * sstep(1330, 1420, z))
    g = gw[:, 1]
    a = sstep(1440, 1500, z); b = sstep(1570, 1612, z)
    W['torse'] += g * (1 - a); W['cou'] += g * (a - b); W['tete'] += g * b
    W['tete'] += gw[:, 2]
    W['machoire'] += gw[:, 3]
    for i, (s, C) in enumerate(COTES):
        c = 'g' if s > 0 else 'd'
        g = gw[:, 4 + i]
        L1 = np.linalg.norm(C['E'] - C['S']); L2 = np.linalg.norm(C['W'] - C['E'])
        sb = param_chaine(Vmm, [C['S'], C['E'], C['W'], C['Hn']])
        a = sstep(-55, 15, sb); b = sstep(L1 - 32, L1 + 28, sb); cc = sstep(L1 + L2 - 22, L1 + L2 + 16, sb)
        W['epaule_' + c] += g * (1 - a); W['bras_' + c] += g * (a - b); W['avantbras_' + c] += g * (b - cc); W['main_' + c] += g * cc
        g = gw[:, 6 + i]
        L1 = np.linalg.norm(C['K'] - C['H']); L2 = np.linalg.norm(C['A'] - C['K'])
        sj = param_chaine(Vmm, [C['H'], C['K'], C['A']])
        a = sstep(-90, 10, sj); b = sstep(L1 - 38, L1 + 34, sj)
        cc = np.maximum(sstep(L1 + L2 - 30, L1 + L2 + 15, sj), sstep(135, 90, z))
        b = np.maximum(b, cc)
        W['bassin'] += g * (1 - a); W['cuisse_' + c] += g * (a - b); W['tibia_' + c] += g * (b - cc); W['pied_' + c] += g * cc
    M = np.stack([W[n] for n in noms], 1)
    ed = np.empty(len(ob.data.edges) * 2, np.int32); ob.data.edges.foreach_get('vertices', ed); ed = ed.reshape(-1, 2)
    deg = np.bincount(ed.ravel(), minlength=len(Vmm)).astype(float)
    for _ in range(3):
        acc = np.zeros_like(M); np.add.at(acc, ed[:, 0], M[ed[:, 1]]); np.add.at(acc, ed[:, 1], M[ed[:, 0]])
        M = 0.5 * M + 0.5 * acc / np.maximum(deg, 1)[:, None]
    ordre = np.argsort(-M, 1)[:, 4:]
    np.put_along_axis(M, ordre, 0.0, 1)
    M[M < 0.01] = 0; M /= np.maximum(M.sum(1, keepdims=True), 1e-9)
    for j, n in enumerate(noms):
        vg = ob.vertex_groups.new(name=n)
        idx = np.nonzero(M[:, j])[0]
        for i in idx: vg.add([int(i)], float(M[i, j]), 'REPLACE')
    ob.parent = arm
    mod = ob.modifiers.new('squelette', 'ARMATURE'); mod.object = arm

Vb = np.empty(len(bas.data.vertices) * 3, np.float32); bas.data.vertices.foreach_get('co', Vb)
Vb = Vb.reshape(-1, 3) * 1000.0
poids(Vb, bas)
note('poids de peau')

# niveau loin : copie décimée (UV, matériau et poids suivent)
loin = bas.copy(); loin.data = bas.data.copy(); loin.name = 'zombie_loin'; loin.data.name = 'zombie_loin'
scene.collection.objects.link(loin)
decimer(loin, TRIS_LOIN)
note('maillage loin : %d triangles' % len(loin.data.polygons))

# ---------------------------------------------------------------- 9. poses (cinématique en numpy) et animations
I3 = np.eye(3)
def E(x=0.0, y=0.0, z=0.0):
    """Rotation en degrés autour des axes du repère au repos (Blender) : x > 0 penche le haut vers l'avant."""
    return rot((0, 0, 1), z) @ rot((0, 1, 0), y) @ rot((1, 0, 0), x)

def arc(a, b):
    a = nrm(a); b = nrm(b); ax = np.cross(a, b); sn = np.linalg.norm(ax)
    if sn < 1e-8: return I3.copy()
    return rot(ax, math.degrees(math.atan2(sn, a @ b)))

class Pose:
    def __init__(self):
        self.L = {}; self.dep = np.zeros(3)
    def mw(self, nom):
        if nom is None: return I3
        par = OSD[nom][4]
        return self.mw(par) @ self.L.get(nom, I3)
    def vise(self, nom, cible, torsion=0.0):
        _, h, t, _, par = OSD[nom]
        d0 = nrm(np.array(t, float) - h)
        v = self.mw(par).T @ nrm(cible)
        R = arc(d0, v)
        if torsion: R = rot(v, torsion) @ R
        self.L[nom] = R

def fk(pose):
    D = {}
    for nom, h, t, up, par in OS:
        hd = np.array(h, float)
        Ml = pose.L.get(nom, I3); tl = hd - Ml @ hd
        if par:
            Mp, tp = D[par]; D[nom] = (Mp @ Ml, Mp @ tl + tp)
        else:
            D[nom] = (Ml, tl + pose.dep)
    return D

# points des semelles (talon, plante, bout) au repos, attachés aux pieds
SEMELLE = {c: [np.array([s * 104, 92, 2.0]), np.array([s * 108, -60, 2.0]), np.array([s * 112, -178, 6.0])] for s, c in ((1, 'g'), (-1, 'd'))}
RAYONS = dict(bassin=105, colonne=95, torse=100, cou=40, tete=88, machoire=25)
for c in 'gd':
    RAYONS.update({'epaule_' + c: 40, 'bras_' + c: 36, 'avantbras_' + c: 30, 'main_' + c: 22, 'cuisse_' + c: 55, 'tibia_' + c: 40, 'pied_' + c: 30})

def au_sol(pose, contact=True):
    """Pieds sur le sol (contact=True), ou seulement rien sous le sol (corps entier, pour la chute)."""
    D = fk(pose)
    if contact:
        zmin = min((D['pied_' + c][0] @ p + D['pied_' + c][1])[2] for c in 'gd' for p in SEMELLE[c])
        pose.dep[2] -= zmin
    else:
        zmin = 1e9
        for nom, h, t, _, _ in OS:
            M, tt = D[nom]
            for u in (0.0, 0.5, 1.0):
                p = M @ (np.array(h, float) * (1 - u) + np.array(t, float) * u) + tt
                zmin = min(zmin, p[2] - RAYONS[nom] * (0.6 if nom.startswith(('main', 'pied')) else 1.0))
        if zmin < 0: pose.dep[2] -= zmin
    return pose

def bras(P, c, dir_b, dir_a, dir_m, elev=0.0, prot=0.0, tb=0.0, ta=0.0):
    s = 1 if c == 'g' else -1
    P.L['epaule_' + c] = E(y=-s * elev, z=-s * prot)
    P.vise('bras_' + c, (s * dir_b[0], dir_b[1], dir_b[2]), tb * s)
    P.vise('avantbras_' + c, (s * dir_a[0], dir_a[1], dir_a[2]), ta * s)
    P.vise('main_' + c, (s * dir_m[0], dir_m[1], dir_m[2]))

def jambe(P, c, avant, genou, cheville=0.0, ouvert=0.0, bassin_x=0.0):
    s = 1 if c == 'g' else -1
    P.L['cuisse_' + c] = E(x=-avant - bassin_x, z=-s * ouvert)
    P.L['tibia_' + c] = E(x=genou)
    P.L['pied_' + c] = E(x=avant - genou + cheville)

def p_marche(ph):
    w = 2 * math.pi * ph
    P = Pose()
    bx = 11 + 2 * math.cos(2 * w)
    P.L['bassin'] = E(x=bx, y=4 * math.sin(w), z=-7 * math.sin(w))
    fg = 24 * math.sin(w); fd = 14 * math.sin(w + math.pi)
    sg = max(0.0, math.cos(w - 0.35)); sd = max(0.0, math.cos(w + math.pi - 0.35))
    jambe(P, 'g', fg, 8 + 52 * sg ** 1.5, -6 * sg, 3, bx)
    jambe(P, 'd', fd, 6 + 20 * sd ** 1.5, 28 * sd, 14, bx)              # jambe droite traînée, pied tourné
    P.L['colonne'] = E(x=12, y=3, z=4 * math.sin(w))
    P.L['torse'] = E(x=14, y=7 + 2 * math.sin(w), z=7 * math.sin(w))
    P.L['cou'] = E(x=-24, y=-4)
    P.L['tete'] = E(x=-4 + 4 * math.sin(2 * w), y=-15, z=9)
    P.L['machoire'] = E(x=14 + 6 * math.sin(2 * w + 1))
    o = 0.08 * math.sin(w)
    bras(P, 'g', (0.16, -0.97, -0.06 + o), (0.08, -0.95, -0.24 + o), (0.05, -0.55, -0.85), 6, 10, -70)
    bras(P, 'd', (0.22, -0.78, -0.58 - o), (0.12, -0.62, -0.78 - o), (0.08, -0.3, -0.95), 2, 6, -40)
    return au_sol(P)

def p_court(ph):
    w = 2 * math.pi * ph
    P = Pose()
    bx = 24
    P.L['bassin'] = E(x=bx, y=5 * math.sin(w), z=-11 * math.sin(w))
    for c, d in (('g', 0.0), ('d', math.pi)):
        f = 42 * math.sin(w + d); sw = max(0.0, math.cos(w + d - 0.5))
        jambe(P, c, f, 14 + 90 * sw ** 1.2, 22 * sw - 8, 4, bx)
    P.L['colonne'] = E(x=8, z=5 * math.sin(w))
    P.L['torse'] = E(x=12, y=4, z=12 * math.sin(w))
    P.L['cou'] = E(x=-30)
    P.L['tete'] = E(x=-6 + 5 * math.sin(2 * w), y=-9)
    P.L['machoire'] = E(x=18 + 6 * math.sin(2 * w))
    for c, d in (('g', math.pi), ('d', 0.0)):
        u = math.sin(w + d)
        bras(P, c, (0.2, -0.9, 0.05 + 0.45 * u), (0.1, -0.95, 0.2 + 0.4 * u), (0.05, -0.8, -0.5), 8, 14, -60)
    return au_sol(P)

def melange(A, B, t):
    P = Pose()
    for n in noms:
        qa = Matrix(A.L.get(n, I3).tolist()).to_quaternion(); qb = Matrix(B.L.get(n, I3).tolist()).to_quaternion()
        P.L[n] = np.array(qa.slerp(qb, t).to_matrix())
    P.dep = A.dep * (1 - t) + B.dep * t
    return P

def cles(liste, t, contact=True):
    """liste de (temps, Pose, facile) : facile = 'doux' (smoothstep), 'chute' (accélère), 'lin'."""
    for i in range(len(liste) - 1):
        t0, A, _ = liste[i]; t1, B, mode = liste[i + 1]
        if t <= t1 or i == len(liste) - 2:
            u = min(1.0, max(0.0, (t - t0) / (t1 - t0)))
            u = u * u * (3 - 2 * u) if mode == 'doux' else (u * u if mode == 'chute' else u)
            return au_sol(melange(A, B, u), contact)

def p_frappe_cles():
    P0 = p_marche(0.0)
    P1 = p_marche(0.0)                                  # bras levés, buste en arrière
    P1.L['torse'] = E(x=-4, y=4); P1.L['colonne'] = E(x=0); P1.L['cou'] = E(x=-14); P1.L['tete'] = E(x=-10, y=-8)
    P1.L['machoire'] = E(x=26)
    bras(P1, 'g', (0.3, -0.35, 0.88), (0.15, 0.25, 0.95), (0.1, 0.45, 0.88), -18, 4, -40)
    bras(P1, 'd', (0.3, -0.3, 0.9), (0.15, 0.3, 0.94), (0.1, 0.5, 0.86), -18, 4, -40)
    P2 = p_marche(0.0)                                  # le coup : tout s'abat vers l'avant
    P2.L['bassin'] = E(x=16); P2.L['colonne'] = E(x=18); P2.L['torse'] = E(x=26, y=4); P2.L['cou'] = E(x=-30); P2.L['tete'] = E(x=-6, y=-10)
    P2.L['machoire'] = E(x=20)
    bras(P2, 'g', (0.12, -0.8, -0.58), (0.05, -0.55, -0.83), (0.0, -0.3, -0.95), 4, 16, -60)
    bras(P2, 'd', (0.12, -0.78, -0.6), (0.05, -0.5, -0.86), (0.0, -0.3, -0.95), 4, 16, -60)
    for Pp in (P1, P2): au_sol(Pp)
    return [(0.0, P0, 'doux'), (0.38, P1, 'doux'), (0.52, P2, 'chute'), (0.66, P2, 'lin'), (1.0, P0, 'doux')]

def p_touche_cles():
    P0 = p_marche(0.0)
    P1 = p_marche(0.0)
    P1.L['colonne'] = E(x=-4, z=6); P1.L['torse'] = E(x=-16, y=-6, z=14); P1.L['cou'] = E(x=-26); P1.L['tete'] = E(x=-26, y=12, z=-10)
    P1.L['machoire'] = E(x=24)
    bras(P1, 'g', (0.75, -0.35, 0.3), (0.55, -0.4, 0.55), (0.4, -0.3, 0.8), -12, -6, -40)
    bras(P1, 'd', (0.7, -0.2, -0.1), (0.6, -0.3, 0.3), (0.5, -0.2, 0.6), -8, -6, -40)
    P2 = melange(P0, P1, 0.35)
    for Pp in (P1, P2): au_sol(Pp)
    return [(0.0, P0, 'doux'), (0.18, P1, 'chute'), (0.5, P2, 'doux'), (1.0, P0, 'doux')]

def p_mort_cles():
    P0 = p_marche(0.0)
    P1 = p_marche(0.0)                                  # les genoux lâchent, la tête part en arrière
    P1.L['bassin'] = E(x=2); P1.L['torse'] = E(x=-8, y=6); P1.L['colonne'] = E(x=-4); P1.L['cou'] = E(x=-20); P1.L['tete'] = E(x=-28, y=10)
    P1.L['machoire'] = E(x=26)
    jambe(P1, 'g', 30, 62, 0, 4, 2); jambe(P1, 'd', 22, 50, 10, 12, 2)
    bras(P1, 'g', (0.6, -0.55, 0.35), (0.5, -0.5, 0.6), (0.3, -0.3, 0.9), -10, 0, -30)
    bras(P1, 'd', (0.65, -0.45, 0.2), (0.6, -0.3, 0.55), (0.4, -0.2, 0.85), -10, 0, -30)
    au_sol(P1)
    P2 = Pose(); P2.L = dict(P1.L)                      # en pleine chute vers l'arrière
    P2.L['bassin'] = E(x=-48, y=4); P2.L['colonne'] = E(x=-6); P2.L['torse'] = E(x=-10, y=6); P2.L['cou'] = E(x=-6); P2.L['tete'] = E(x=-20, y=10)
    jambe(P2, 'g', 62, 70, -20, 6, -48); jambe(P2, 'd', 52, 45, -10, 14, -48)
    bras(P2, 'g', (0.7, 0.1, 0.7), (0.5, 0.4, 0.75), (0.3, 0.6, 0.7), -20, 0, -20)
    bras(P2, 'd', (0.8, 0.0, 0.6), (0.6, 0.3, 0.7), (0.4, 0.5, 0.75), -20, 0, -20)
    P2.dep = P1.dep + np.array([0, 260, -380.0])
    P3 = Pose(); P3.L = dict(P2.L)                      # au sol, sur le dos (rebond)
    P3.L['bassin'] = E(x=-86, y=6, z=6); P3.L['colonne'] = E(x=-2); P3.L['torse'] = E(x=-4, y=5); P3.L['cou'] = E(x=6); P3.L['tete'] = E(x=-4, y=12, z=20)
    P3.L['machoire'] = E(x=30)
    jambe(P3, 'g', 96, 14, -70, 8, -86); jambe(P3, 'd', 90, 6, -62, 18, -86)
    bras(P3, 'g', (0.88, 0.4, -0.06), (0.6, 0.78, -0.06), (0.4, 0.9, -0.1), -10, 0, -10)
    bras(P3, 'd', (0.92, 0.2, -0.05), (0.85, 0.5, -0.06), (0.7, 0.7, -0.1), -10, 0, -10)
    P3.dep = P1.dep + np.array([0, 560, -2000.0])
    P4 = Pose(); P4.L = dict(P3.L)                      # immobile
    P4.L['cou'] = E(x=-6); P4.L['tete'] = E(x=-14, y=14, z=38)
    jambe(P4, 'g', 93, 10, -75, 10, -86); jambe(P4, 'd', 89, 3, -66, 20, -86)
    P4.dep = P3.dep.copy()
    return [(0.0, P0, 'doux'), (0.18, P1, 'doux'), (0.52, P2, 'chute'), (0.72, P3, 'chute'), (0.82, P3, 'doux'), (1.0, P4, 'doux')]

ANIMS = [('marche', 40, lambda t: p_marche(t), True),
         ('court', 16, lambda t: p_court(t), True)]
for nom_, nf_, k_ in (('frappe', 24, p_frappe_cles()), ('touche', 12, p_touche_cles()), ('mort', 36, p_mort_cles())):
    ANIMS.append((nom_, nf_, (lambda K, mort: (lambda t: cles(K, t, not mort)))(k_, nom_ == 'mort'), nom_ == 'mort'))

def quat(Mx):
    return Matrix(Mx.tolist()).to_quaternion()

arm.animation_data_create()
ACTIONS = {}
for nom_, nf_, fn, _ in ANIMS:
    act = bpy.data.actions.new(nom_); act.use_fake_user = True; arm.animation_data.action = act
    prev = {}
    for f in range(nf_ + 1):
        P = fn(f / nf_)
        for n in noms:
            R, _h = RF[n]
            q = quat(R.T @ P.L.get(n, I3) @ R)
            if n in prev and prev[n].dot(q) < 0: q.negate()
            prev[n] = q.copy()
            pbn = arm.pose.bones[n]; pbn.rotation_mode = 'QUATERNION'
            pbn.rotation_quaternion = q
            pbn.keyframe_insert('rotation_quaternion', frame=f)
        pbb = arm.pose.bones['bassin']
        pbb.location = Vector(RF['bassin'][0].T @ P.dep * 0.001)
        pbb.keyframe_insert('location', frame=f)
    ACTIONS[nom_] = act
    note('animation %s : %d images (%.2f s)' % (nom_, nf_, nf_ / FPS))
scene.render.fps = FPS

# vérification : la cinématique numpy doit donner la même chose que Blender
arm.animation_data.action = ACTIONS['marche']
scene.frame_set(8); bpy.context.view_layer.update()
Dv_ = fk(p_marche(8 / 40)); ecart = 0.0
for n in noms:
    t_np = Dv_[n][0] @ np.array(OSD[n][2], float) + Dv_[n][1]
    ecart = max(ecart, np.linalg.norm(np.array(arm.matrix_world @ arm.pose.bones[n].tail) * 1000 - t_np))
note('écart cinématique numpy / Blender : %.3f mm' % ecart)
Dm = fk(ANIMS[4][2](1.0))
note('mort, fin : bassin %s, genou g %s, pied g %s, tête %s' % tuple(np.round(Dm[n][0] @ np.array(OSD[n][2 if n != 'bassin' else 1], float) + Dm[n][1]).astype(int)
                                                                   for n in ('bassin', 'cuisse_g', 'pied_g', 'tete')))
# pas de la marche : distance parcourue par cycle (pied au sol qui recule)
ys = [fk(p_marche(f / 40))['pied_g'][0] @ SEMELLE['g'][1] + fk(p_marche(f / 40))['pied_g'][1] for f in range(40)]
ys = np.array([v[1] for v in ys])
PAS = 2 * (ys.max() - ys.min())
yc = np.array([(lambda D: (D['pied_g'][0] @ SEMELLE['g'][1] + D['pied_g'][1])[1])(fk(p_court(f / 16))) for f in range(16)])
note('court : environ %.2f m par cycle de %.2f s, soit %.2f m/s à vitesse 1' % (2 * np.ptp(yc) / 1000, 16 / FPS, 2 * np.ptp(yc) / 1000 / (16 / FPS)))
note('marche : environ %.2f m par cycle de %.2f s, soit %.2f m/s à vitesse 1' % (PAS / 1000, 40 / FPS, PAS / 1000 / (40 / FPS)))

# ---------------------------------------------------------------- 10. export GLB
os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
arm.animation_data.action = None
for pbn in arm.pose.bones:
    pbn.rotation_quaternion = Quaternion(); pbn.location = Vector()
for o in list(bpy.context.selected_objects): o.select_set(False)
for o in (arm, bas, loin): o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.gltf(filepath=SORTIE, export_format='GLB', use_selection=True,
                          export_image_format='JPEG', export_jpeg_quality=88, export_image_quality=88,
                          export_animations=True, export_animation_mode='ACTIONS', export_skins=True,
                          export_yup=True, export_apply=False, export_force_sampling=True)
# L'exportateur glTF refait l'image métal-rugosité (R mis à 1) : on remet la nôtre, R = masque des vêtements.
def remplacer_image_glb(chemin, nom, octets):
    import json, struct
    b = open(chemin, 'rb').read()
    lj = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20 + lj])
    o_bin = 20 + lj + 8; BIN = b[o_bin:o_bin + struct.unpack('<I', b[20 + lj:24 + lj])[0]]
    cible = [im['bufferView'] for im in J['images'] if im.get('name') == nom]
    assert len(cible) == 1, nom
    nouv = bytearray()
    for i, bv in sorted(enumerate(J['bufferViews']), key=lambda e: e[1].get('byteOffset', 0)):
        d = octets if i == cible[0] else BIN[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
        while len(nouv) % 4: nouv.append(0)
        bv['byteOffset'] = len(nouv); bv['byteLength'] = len(d); nouv += d
    while len(nouv) % 4: nouv.append(0)
    J['buffers'][0]['byteLength'] = len(nouv)
    js = json.dumps(J, separators=(',', ':')).encode()
    js += b' ' * ((4 - len(js) % 4) % 4)
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(nouv)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(nouv), 0x004E4942) + bytes(nouv)
    open(chemin, 'wb').write(out)
import io
from PIL import Image as PILImage
img = (np.clip(rgo.reshape(TEX, TEX, 4)[::-1, :, :3], 0, 1) * 255 + 0.5).astype(np.uint8)
tampon = io.BytesIO(); PILImage.fromarray(img).save(tampon, 'JPEG', quality=90, subsampling=0)
remplacer_image_glb(SORTIE, 'zombie_rugosite', tampon.getvalue())
note('GLB écrit : %s (%.2f Mo), jeu %d triangles, loin %d triangles' % (SORTIE, os.path.getsize(SORTIE) / 1e6, len(bas.data.polygons), len(loin.data.polygons)))

# ---------------------------------------------------------------- 11. aperçus rendus avec Cycles
if APERCUS:
    loin.hide_render = True
    # aperçu seulement : vêtements teintés par le masque, comme le jeu pourra le faire
    nd = jeu.node_tree.nodes
    tc = nd.new('ShaderNodeTexImage'); tc.image = IM['rg']
    sp2 = nd.new('ShaderNodeSeparateColor'); jeu.node_tree.links.new(tc.outputs['Color'], sp2.inputs[0])
    mr = nd.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.7; mr.inputs['From Max'].default_value = 0.9
    jeu.node_tree.links.new(sp2.outputs[0], mr.inputs['Value'])
    mp = nd.new('ShaderNodeMapRange'); mp.inputs['From Min'].default_value = 0.3; mp.inputs['From Max'].default_value = 0.45
    jeu.node_tree.links.new(sp2.outputs[0], mp.inputs['Value'])
    m1 = nd.new('ShaderNodeMix'); m1.data_type = 'RGBA'; m1.blend_type = 'MULTIPLY'
    jeu.node_tree.links.new(mp.outputs[0], m1.inputs[0]); jeu.node_tree.links.new(TN['col'].outputs['Color'], m1.inputs[6])
    m1.inputs[7].default_value = (0.45, 0.36, 0.25, 1)
    m2 = nd.new('ShaderNodeMix'); m2.data_type = 'RGBA'; m2.blend_type = 'MULTIPLY'
    jeu.node_tree.links.new(mr.outputs[0], m2.inputs[0]); jeu.node_tree.links.new(m1.outputs[2], m2.inputs[6])
    m2.inputs[7].default_value = (0.32, 0.42, 0.55, 1)
    jeu.node_tree.links.new(m2.outputs[2], pb.inputs['Base Color'])
    cam = preparer_rendu(24)
    def poser(action, frame):
        arm.animation_data.action = ACTIONS[action]; scene.frame_set(frame); bpy.context.view_layer.update()
    poser('marche', 0)
    photo(cam, APERCUS, 'face', (0.3, -4.0, 1.05), (0, -0.1, 0.88), 50)
    photo(cam, APERCUS, 'profil', (4.0, -0.3, 1.05), (0, -0.1, 0.88), 50)
    photo(cam, APERCUS, 'dos', (-0.3, 4.0, 1.05), (0, 0, 0.88), 50)
    photo(cam, APERCUS, 'visage', (0.32, -0.95, 1.62), (0, -0.16, 1.55), 70)
    photo(cam, APERCUS, 'marche-1', (2.6, -2.9, 1.2), (0, -0.1, 0.85), 50)
    poser('marche', 20)
    photo(cam, APERCUS, 'marche-2', (2.6, -2.9, 1.2), (0, -0.1, 0.85), 50)
    poser('court', 4)
    photo(cam, APERCUS, 'court-genou', (3.2, -1.6, 1.0), (0, -0.1, 0.8), 50)
    poser('frappe', 9)
    photo(cam, APERCUS, 'frappe-bras-leves', (2.4, -3.0, 1.4), (0, -0.1, 1.0), 45)
    poser('mort', 36)
    photo(cam, APERCUS, 'mort', (2.2, -2.2, 2.0), (0, 0.5, 0.15), 45)
    photo(cam, APERCUS, 'mort-profil', (3.6, 0.4, 0.35), (0, 0.4, 0.2), 40)
    poser('mort', 17)
    photo(cam, APERCUS, 'mort-chute', (3.6, 0.0, 0.9), (0, 0.2, 0.6), 40)
note('fini')
