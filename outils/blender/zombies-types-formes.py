# Formes des zombies spéciaux (costaud, coureur, gonflé) : chargé par zombies-types.py (exec dans ses globales).
# Tout est décrit dans un « repère humain » en millimètres (homme de 1,80 m environ) ; le gabarit est ensuite
# mis à son échelle (K) au moment de créer les objets Blender.
# Repère : Z en haut, le zombie regarde vers -Y, sa gauche est +X (après export : regarde vers +Z dans Three.js).
import math
import numpy as np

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

# ---------------------------------------------------------------- les gabarits
# Chaque gabarit : mesures du squelette (épaule, coude, poignet, bout de la main, hanche, genou, cheville, orteils),
# volumes du tronc, rayons des membres, tête (centre, échelle, ouverture de la bouche), habits, plaies, couleurs.
def bras_pts(S, dirs, L):
    E = S + L[0] * nrm(dirs[0]); W = E + L[1] * nrm(dirs[1]); Hn = W + L[2] * nrm(dirs[2])
    return E, W, Hn, nrm(dirs[2])

GABARITS = {}

GABARITS['costaud'] = dict(
    nom='costaud', K=1.5, titre='Costaud',
    # épaules très larges et basses, bras longs (les mains pendent aux genoux), jambes courtes et épaisses
    S=(242, 34, 1390), dirs=((0.48, -0.06, -0.87), (0.34, -0.20, -0.92), (0.24, -0.24, -0.94)), L=(300, 290, 200),
    H=(126, 16, 872), Kn=(134, -10, 478), A=(138, 34, 98), T=(146, -150, 28),
    tronc=[((0, 22, 1268), (208, 152, 182), 0), ((0, -6, 1350), (228, 138, 106), 40), ((0, -62, 1080), (188, 178, 168), 70),
           ((0, 24, 930), (186, 126, 116), 60)],
    fesses=((70, 82, 892), (70, 56, 66)),
    trapezes=((50, 44, 1540), (226, 36, 1414), 76, 54),        # cou de taureau : trapèzes énormes
    bosse=((0, 86, 1462), (140, 80, 92)),                       # bosse de muscle entre les épaules, dans le dos
    pecs=[((s * 100, -104, 1336), (98, 54, 68)) for s in (1, -1)],
    cou=((0, 24, 1400), (0, -6, 1560), 86, 78),
    tete_c=(0, -24, 1622), hs=0.92, bouche=6, cheveux=False, sourcils=True,
    bras_r=(80, 62), delto=(86, 84, 92), avb_r=(68, 50), avb_bosse=(66, 64, 106), main=1.42,
    cuisse_r=(122, 84), cuisse_bosse=(96, 84, 134), tibia_r=(74, 52), mollet=(64, 64, 100),
    chaussure='botte', creux=False, vertebres=False,
    plaies=[((-206, -60, 1430), 38, 6.0), ((104, -190, 1150), 34, 5.0), ((-128, -84, 660), 34, 5.0),
            ((40, 140, 1300), 40, 5.0), ((70, -94, 1686), 16, 4.0)],
    peau=('#3f4a33', '#5d6a47', '#4a3f45'), chem=('#c9c1ae', '#ddd6c4'), pant=('#aaa391', '#c1bba9'),
)

GABARITS['coureur'] = dict(
    nom='coureur', K=0.95, titre='Coureur',
    # maigre, sec, membres longs, bouche grande ouverte
    S=(174, 26, 1424), dirs=((0.52, -0.10, -0.85), (0.46, -0.24, -0.86), (0.36, -0.28, -0.89)), L=(318, 298, 196),
    H=(86, 16, 956), Kn=(92, -6, 522), A=(95, 30, 90), T=(102, -132, 22),
    tronc=[((0, 22, 1306), (130, 88, 166), 0), ((0, 10, 1366), (132, 80, 78), 30), ((0, 34, 1132), (90, 58, 110), 40),
           ((0, 22, 990), (128, 82, 100), 40)],
    fesses=((50, 60, 960), (46, 38, 54)),
    trapezes=((30, 28, 1478), (150, 30, 1432), 24, 19),
    bosse=None, pecs=[],
    cou=((0, 18, 1428), (0, -8, 1610), 36, 31),
    tete_c=(0, 2, 1716), hs=0.95, bouche=26, cheveux=True, sourcils=False,
    bras_r=(36, 27), delto=(40, 40, 46), avb_r=(28, 20), avb_bosse=(24, 24, 60), main=1.02,
    cuisse_r=(62, 40), cuisse_bosse=(48, 40, 100), tibia_r=(36, 24), mollet=(30, 32, 78),
    chaussure='basket', creux=True, vertebres=True,
    plaies=[((-120, -60, 1250), 30, 5.0), ((84, -40, 1470), 22, 4.0), ((-98, -40, 610), 26, 4.0),
            ((60, 90, 1180), 34, 5.0), ((-50, -60, 1748), 15, 4.0)],
    peau=('#59604c', '#7d8466', '#5c4a55'), chem=('#c4bdad', '#d9d3c5'), pant=('#a7a191', '#bfb9aa'),
)

GABARITS['gonfle'] = dict(
    nom='gonfle', K=1.12, titre='Gonflé',
    # corps ordinaire, membres maigres, ventre énorme et tendu couvert de pustules
    S=(172, 30, 1404), dirs=((0.70, -0.10, -0.70), (0.66, -0.30, -0.69), (0.46, -0.36, -0.81)), L=(292, 262, 182),
    H=(104, 16, 912), Kn=(116, -6, 500), A=(118, 30, 92), T=(124, -128, 22),
    tronc=[((0, 20, 1300), (140, 98, 168), 0), ((0, 8, 1362), (150, 92, 84), 30), ((0, 26, 975), (152, 96, 108), 45)],
    fesses=((60, 66, 930), (56, 44, 60)),
    trapezes=((36, 30, 1478), (160, 32, 1424), 32, 25),
    bosse=None, pecs=[],
    ventre=((0, -104, 1062), (226, 238, 232)),                 # le ventre gonflé
    ventre_bas=((0, -120, 950), (205, 205, 150)),
    cou=((0, 18, 1420), (0, -6, 1598), 56, 50),
    tete_c=(0, -6, 1698), hs=0.90, bouche=10, cheveux=False, sourcils=False,
    bras_r=(36, 27), delto=(42, 42, 50), avb_r=(30, 22), avb_bosse=(28, 28, 66), main=1.0,
    cuisse_r=(68, 46), cuisse_bosse=(52, 46, 108), tibia_r=(42, 29), mollet=(36, 38, 86),
    chaussure='soulier', creux=False, vertebres=False,
    plaies=[((-150, -40, 1430), 28, 5.0), ((-104, -40, 380), 24, 4.0), ((-40, 95, 1300), 30, 4.5)],
    peau=('#6a6a45', '#8c8a5c', '#6b4c5e'), chem=('#c6bfae', '#dbd5c6'), pant=('#a8a292', '#c0baab'),
)

def cotes_de(G):
    out = []
    for sgn in (1, -1):
        m = np.array([sgn, 1.0, 1.0])
        S = np.array(G['S'], float) * m
        dirs = [np.array(d, float) * m for d in G['dirs']]
        E, W, Hn, d3 = bras_pts(S, dirs, G['L'])
        out.append((sgn, dict(S=S, E=E, W=W, Hn=Hn, d3=d3, H=np.array(G['H'], float) * m,
                              K=np.array(G['Kn'], float) * m, A=np.array(G['A'], float) * m, T=np.array(G['T'], float) * m)))
    return out

# ---------------------------------------------------------------- la tête (mesures d'une tête de référence, puis déplacée)
HC0 = np.array([0, 8, 1704.0])
PIVOT_M = np.array([0, -30, 1625.0])

def vers_tete(G, P):
    """Point du repère humain vers le repère de la tête de référence."""
    return ((P - np.asarray(G['tete_c'], np.float32)) / G['hs'] + HC0).astype(np.float32)

def depuis_tete(G, Q):
    return (np.asarray(Q, float) - HC0) * G['hs'] + np.asarray(G['tete_c'], float)

def cheveux_q(Q):
    x, y, z = Q[:, 0], Q[:, 1], Q[:, 2]
    zone = sstep(1688, 1715, z + 0.25 * np.maximum(0, y + 20)) * sstep(-62, -40, y) * (1 - sstep(70, 82, np.abs(x)) * sstep(1700, 1690, z))
    # longues mèches à l'arrière (coureur)
    zone = np.maximum(zone, sstep(1720, 1600, z) * sstep(10, 40, y) * sstep(1560, 1600, z))
    plaques = sstep(0.38, 0.55, bruit(Q, 22, 81) * 0.7 + bruit(Q, 9, 83) * 0.3)
    return zone * plaques

def tete_champs(G, P):
    hs = G['hs']
    Q = vers_tete(G, P)
    x, y, z = Q[:, 0], Q[:, 1], Q[:, 2]
    R = {}
    crane = ellip(Q, (0, 8, 1704), (72, 90, 86))
    face = ellip(Q, (0, -50, 1660), (58, 52, 62))
    tete = smin(crane, face, 22)
    arc_k = 12 if G['sourcils'] else 8
    for s_ in (1, -1):
        tete = smin(tete, caps(Q, (0, -84, 1708), (s_ * 46, -66, 1712), 12 if G['sourcils'] else 10, 9), arc_k)   # arcades
    tete = smin(tete, ellip(Q, (0, -78, 1616), (34, 22, 18)), 12)
    for s in (1, -1):
        tete = smin(tete, ellip(Q, (s * 46, -70, 1662), (20, 16, 12)), 8)
        tete = smax(tete, -ellip(Q, (s * 44, -86, 1624), (18, 18, 24)), 10)
        tete = smax(tete, -ellip(Q, (s * 30, -84, 1684), (19, 22, 15)), 5)
    nez = rcone(Q, (0, -96, 1694), (0, -108, 1656), (0, -1, 0), 7, 9, 0.9)[0]
    tete = smin(tete, nez, 6)
    tete = smax(tete, -ellip(Q, (0, -108, 1652), (11, 8, 8)), 3)
    tete = smax(tete, -ellip(Q, (6, -106, 1668), (6, 8, 11)), 3)
    tete = smax(tete, -ellip(Q, (0, -112, 1596), (24, 17, 18)), 4)
    tete = smax(tete, -ellip(Q, (0, -88, 1598), (21, 14, 8)), 3)
    if G['bouche'] > 15:                                          # gorge creusée quand la bouche est grande ouverte
        tete = smax(tete, -ellip(Q, (0, -72, 1592), (24, 34, 22)), 6)
    oreilles = np.full(len(P), 1e3, np.float32)
    for s in (1, -1):
        o = ellip(Q, (s * 79, 2, 1672), (9, 22, 31))
        o = smax(o, -ellip(Q, (s * 85, 2, 1667), (6, 12, 16)), 3)
        if s < 0: o = smax(o, 1662 + 8 * np.sin(y * 0.5) - z, 2)
        oreilles = np.minimum(oreilles, o)
    tete = smin(tete, oreilles, 5)
    ch = cheveux_q(Q) if G['cheveux'] else np.zeros(len(P), np.float32)
    R['cheveux'] = ch
    tete = tete - 2.2 * ch
    R['tete_sans_yeux'] = tete * hs
    yeux = np.minimum(sphere(Q, (30, -65, 1683), 9.5), sphere(Q, (-30, -65, 1683), 9.5))
    dents_h = np.full(len(P), 1e3, np.float32); dents_b = dents_h.copy()
    # mâchoire ouverte : on tourne les points autour du pivot (bouche en degrés)
    Qj = (PIVOT_M + (Q - PIVOT_M) @ rot((1, 0, 0), G['bouche'])).astype(np.float32)
    for i in range(-4, 5):
        a = i * 0.27
        xx = 22 * math.sin(a); yy = -99 + 20 * (1 - math.cos(a))
        lg = 7.0 - 0.5 * abs(i) + (3.0 if G['bouche'] > 15 else 0.0)
        dents_h = np.minimum(dents_h, ellip(Q, (xx, yy, 1605), (4.4, 4.0, lg)))
        dents_b = np.minimum(dents_b, ellip(Qj, (xx * 0.95, yy + 2, 1584), (4.2, 3.8, lg - 0.5)))
    tete = smin(tete, yeux, 1.0)
    tete = smin(tete, dents_h, 1.5)
    R['tete'] = tete * hs; R['yeux'] = yeux * hs; R['dents'] = np.minimum(dents_h, dents_b) * hs
    jw = 1.18 if G['nom'] == 'costaud' else 1.0                    # mâchoire carrée du costaud
    mach = ellip(Qj, (0, -86, 1566), (24 * jw, 17, 18))
    for s in (1, -1):
        mach = smin(mach, rcone(Qj, (s * 50 * jw, -36, 1610), (s * 19 * jw, -82, 1566), (0, 0, 1), 13 * jw, 14 * jw, 0.9)[0], 10)
        mach = smin(mach, caps(Qj, (s * 54 * jw, -26, 1642), (s * 50 * jw, -36, 1604), 12), 8)
    mach = smax(mach, -ellip(Qj, (0, -110, 1592), (28, 15, 14)), 4)
    mach = smin(mach, dents_b, 1.5)
    R['machoire'] = mach * hs
    R['Q'] = Q; R['Qj'] = Qj
    return R

# ---------------------------------------------------------------- le corps
def anatomie(G, P):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    R = {}
    tr = None
    for c, r, k in G['tronc']:
        e = ellip(P, c, r)
        tr = e if tr is None else smin(tr, e, k)
    for s in (1, -1):
        fc, fr = G['fesses']
        tr = smin(tr, ellip(P, (s * fc[0], fc[1], fc[2]), fr), 22)
        a, b, ra, rb = G['trapezes']
        tr = smin(tr, caps(P, (s * a[0], a[1], a[2]), (s * b[0], b[1], b[2]), ra, rb), max(24, ra * 0.6))
        sx = G['S'][0]
        tr = smin(tr, caps(P, (s * 18, -52, G['S'][2] + 28), (s * sx * 0.84, -8, G['S'][2] + 30), 10), 10)   # clavicules
        tr = smin(tr, ellip(P, (s * sx * 0.45, 98 if sx < 200 else 118, G['S'][2] - 70), (sx * 0.29, 13, 66)), 14)  # omoplates
        tr = smin(tr, ellip(P, (s * G['H'][0] * 1.06, -40, G['H'][2] + 78), (26, 30, 34)), 18)                # os des hanches
    for c, r in G['pecs']:
        tr = smin(tr, ellip(P, c, r), 30)
    if G['bosse'] is not None:
        tr = smin(tr, ellip(P, *G['bosse']), 50)
    if G['creux']:
        tr = smax(tr, -ellip(P, (0, -76, 1150), (66, 26, 60)), 20)       # ventre creusé
    R['tronc_sans_ventre'] = tr
    if 'ventre' in G:
        vc, vr = G['ventre']
        bel = ellip(P, vc, vr)
        if 'ventre_bas' in G:                                             # le ventre pend : poire, pas boule
            bel = smin(bel, ellip(P, *G['ventre_bas']), 90)
        bel = bel + 6.0 * (fbm(P, 70, 2, 5) - 0.5)                        # bosses, pas une sphère parfaite
        bel = smax(bel, -ellip(P, (0, vc[1] - vr[1] + 4, vc[2] - 30), (14, 12, 16)), 6)   # nombril
        R['ventre_seul'] = bel
        tr = smin(tr, bel, 100)
    R['tronc_lisse'] = tr
    if G['vertebres']:
        for zz in range(1010, 1470, 34):
            yb = 20 + 84 * math.sqrt(max(0.0, 1 - ((zz - 1306) / 166.0) ** 2)) if zz > 1190 else 34 + 58 * math.sqrt(max(0.0, 1 - ((zz - 1132) / 110.0) ** 2))
            tr = smin(tr, sphere(P, (0, yb - 4, zz), 9), 8)
        for k in range(6):                                                # côtes qui marquent sous la peau
            zk = 1372 - k * 36
            tr = smin(tr, rcone(P, (-100, -40 + k * 2, zk), (100, -40 + k * 2, zk), (0, -1, 0), 6, 6, 1.0)[0] + 70 * (1 - sstep(70, 0, np.abs(y + 70))), 12)
    # pustules du gonflé (sur la peau du ventre)
    R['pustules'] = np.full(len(P), 1e3, np.float32)
    if 'ventre' in G:
        vc, vr = np.array(G['ventre'][0], float), np.array(G['ventre'][1], float)
        gen = np.random.default_rng(11)
        pus = np.full(len(P), 1e3, np.float32)
        for i in range(26):
            # directions sur l'avant et les côtés du ventre
            th = gen.uniform(-1.9, 1.9); ph = gen.uniform(-0.75, 0.85)
            d = np.array([math.sin(th) * math.cos(ph), -math.cos(th) * math.cos(ph), math.sin(ph)])
            p = vc + d * vr * 0.98
            r = gen.uniform(12, 28) if i % 4 else gen.uniform(28, 40)
            pus = np.minimum(pus, sphere(P, p, r))
        R['pustules'] = pus
        tr = smin(tr, pus, 8)
    R['tronc'] = tr
    a, b, ra, rb = G['cou']
    cou = rcone(P, a, b, (0, -1, 0), ra, rb, 0.92)[0]
    for s in (1, -1):
        cou = smin(cou, caps(P, (s * ra * 1.25, b[1] + 6, b[2] + 32), (s * ra * 0.35, b[1] - 40, a[2] + 20), ra * 0.25, ra * 0.22), 10)   # tendons
    R['cou'] = cou
    R.update(tete_champs(G, P))
    for s, C in cotes_de(G):
        S, E, W, Hn, d3 = C['S'], C['E'], C['W'], C['Hn'], C['d3']
        r1, r2 = G['bras_r']; a1, a2 = G['avb_r']
        hb, t1, _ = rcone(P, S, E, (0, -1, 0), r1, r2, 0.92)
        hb = smin(hb, ellip(P, S + np.array([s * 6, 0, -22.0]), G['delto']), 16)
        hb = smin(hb, ellip(P, S + 0.45 * (E - S) + np.array([0, -r1 * 0.25, 0.0]), (r1 * 0.85, r1 * 0.85, np.linalg.norm(E - S) * 0.3)), 18)  # biceps
        ab, t2, _ = rcone(P, E, W, (0, -1, 0), a1, a2, 0.85)
        ab = smin(ab, sphere(P, E + np.array([0, a1 * 0.7, 4.0]), a1 * 0.65), 10)
        ab = smin(ab, ellip(P, E + 0.3 * (W - E) + np.array([0, -4, 0.0]), G['avb_bosse']), 16)
        hf = G['main']
        n_paume = nrm(np.array([-s, 0.0, 0.0]) - d3 * (np.array([-s, 0, 0.0]) @ d3))
        w_ = nrm(np.cross(d3, n_paume))
        if w_[1] > 0: w_ = -w_
        main_ = rcone(P, W, W + d3 * 78 * hf, n_paume, 26 * hf, 36 * hf, 0.45)[0]
        for i, (ofs, L1, L2) in enumerate(((-1.5, 44, 34), (-0.5, 50, 38), (0.5, 47, 36), (1.5, 38, 30))):
            K0 = W + d3 * 80 * hf + w_ * (ofs * 17.0 * hf)
            f1 = nrm(d3 + w_ * ofs * 0.06)
            M1 = K0 + f1 * L1 * hf
            f2 = nrm(f1 + n_paume * 0.75)
            T1 = M1 + f2 * L2 * hf
            dg = smin(caps(P, K0, M1, 10 * hf, 9 * hf), caps(P, M1, T1, 9 * hf, 7.0 * hf), 4)
            main_ = smin(main_, dg, 4.5)
        P1 = W + d3 * 22 * hf + w_ * 26 * hf + n_paume * 10 * hf
        P2 = P1 + nrm(d3 * 0.6 + w_ * 0.6 + n_paume * 0.4) * 38 * hf
        P3 = P2 + nrm(d3 * 0.8 + n_paume * 0.6) * 30 * hf
        main_ = smin(main_, smin(caps(P, P1, P2, 13 * hf, 10.5 * hf), caps(P, P2, P3, 10.5 * hf, 8.5 * hf), 4), 8)
        bras = smin(smin(hb, ab, 8), main_, 10)
        R['bras%+d' % s] = bras; R['main%+d' % s] = main_; R['hb%+d' % s] = hb
        H, Kn, A, T = C['H'], C['K'], C['A'], C['T']
        c1, c2 = G['cuisse_r']; t1r, t2r = G['tibia_r']
        cu = rcone(P, H, Kn, (0, -1, 0), c1, c2, 0.95)[0]
        cu = smin(cu, ellip(P, H + 0.33 * (Kn - H) + np.array([s * 4, -30, 0.0]), G['cuisse_bosse']), 30)
        ti = rcone(P, Kn, A, (0, -1, 0), t1r, t2r, 0.95)[0]
        ti = smin(ti, ellip(P, Kn + 0.32 * (A - Kn) + np.array([0, 22, 0.0]), G['mollet']), 22)
        ti = smin(ti, sphere(P, Kn + np.array([0, -t1r * 0.58, 0.0]), t1r * 0.6), 10)
        R['jambe%+d' % s] = smin(cu, ti, 14)
        R['cuisse%+d' % s] = cu; R['tibia%+d' % s] = ti
        # chaussures
        f = {'botte': 1.22, 'basket': 0.98, 'soulier': 1.0}[G['chaussure']]
        talon = np.array([A[0], A[1] + 28 * f, 40.0 * f]); bout = np.array([T[0] * 1.0, T[1] - 14 * f, 32.0 * f])
        ch = rcone(P, talon, bout, (0, 0, 1), 38 * f, 35 * f, 0.82)[0]
        haut_ch = 34 if G['chaussure'] != 'botte' else 150
        ch = smin(ch, rcone(P, A + np.array([0, 4, haut_ch]), A + np.array([0, -10, -20.0]), (0, -1, 0), 39 * f, 42 * f, 0.9)[0], 14)
        ch = smax(ch, -z, 3)
        semelle = smax(ch - (6.5 if G['chaussure'] == 'botte' else 4.5), slab(z, 0, 22 if G['chaussure'] == 'botte' else 17), 1.5)
        if G['chaussure'] == 'botte':                                        # crampons de la semelle
            semelle = smax(semelle, -(np.abs(np.sin(y * 0.16)) * 4 - 2.0 + z - 2.0), 1.0)
        R['chaussure%+d' % s] = smin(ch, semelle, 2)
    corps = smin(R['tronc'], R['cou'], 30 if G['nom'] != 'costaud' else 60)
    corps = smin(corps, R['tete'], 24)
    corps = smin(corps, R['machoire'], 4)
    for s in (1, -1):
        corps = smin(corps, R['bras%+d' % s], 18 if G['nom'] != 'costaud' else 30)
        corps = smin(corps, R['jambe%+d' % s], 40)
    return R, corps

def creux_plaies(G, P, d, k=1.0):
    n = bruit(P, 9.0, 5)
    for c, r, p in G['plaies']:
        w = 1 - sstep(r * 0.5, r, sphere(P, c, 0))
        d = d + k * p * w * (0.55 + 0.45 * n)
    return d

# ---------------------------------------------------------------- les habits
def habits(G, P, R, corps):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    nom = G['nom']
    plis = (fbm(P * np.array([1, 1, 0.55], np.float32), 55, 3, 3) - 0.5) * (14.0 if nom == 'costaud' else 10.0)
    base_tr = R['tronc_sans_ventre'] if nom == 'gonfle' else R['tronc_lisse']
    # le haut du bras ne compte que près de l'épaule (les manches font le reste)
    hbs = []
    for s, C in cotes_de(G):
        _, tq, _ = rcone(P, C['S'], C['E'], (0, -1, 0), 1, 1)
        hbs.append(R['hb%+d' % s] + 400 * np.maximum(0, tq - 0.08))
    base_ch = smin(base_tr, smin(hbs[0], hbs[1], 1), 30)
    base_ch = smin(base_ch, R['cou'] + 6, 18)
    ep = {'costaud': 7.5, 'coureur': 5.0, 'gonfle': 6.0}[nom]
    chem = base_ch - ep + plis
    if nom == 'gonfle':                                    # la chemise tendue par-dessus le haut du ventre
        chem = smin(chem, R['ventre_seul'] - 5.0 + plis * 0.4, 20)
    zS = G['S'][2]
    # manches
    manches = []
    for s, C in cotes_de(G):
        S, E, W = C['S'], C['E'], C['W']
        r1 = G['bras_r'][0]
        mb, t1, _ = rcone(P, S, E, (0, -1, 0), r1 + 10, G['bras_r'][1] + 10, 0.95)
        m_ = mb + plis * 0.8
        dch = bruit(P, 14, 11 + s)
        if nom == 'costaud':
            lim = (t1 - (0.10 + 0.25 * (dch - 0.5))) * 300           # manches arrachées au ras de l'épaule
        elif nom == 'coureur':
            lim = (t1 + 0.35) * 300                                     # camisole : pas de manche
        else:
            lim = (t1 - (0.42 + 0.3 * (dch - 0.5))) * 300 if s > 0 else (t1 - (0.20 + 0.3 * (dch - 0.5))) * 300
        m_ = smax(m_, lim, 2)
        manches.append(m_)
    chem = smin(chem, np.minimum(*manches), 10)
    # coupes : col, emmanchures, bas en lambeaux, trous
    if nom == 'coureur':
        # camisole : grand col, emmanchures profondes
        zcol = 1440 - 110 * np.clip((-y - 10) / 80.0, 0, 1) * (1 - sstep(30, 70, np.abs(x)))
        coupe = z - zcol
        emm = np.maximum(np.abs(x) - 108, 0) - 0.0
        coupe = np.maximum(coupe, np.where(np.abs(x) > 100, (z - (1330 + 0.9 * np.maximum(0, 130 - np.abs(x)))) , -1e3))
        coupe = np.maximum(coupe, np.where(np.abs(x) > 128, z - 1280, -1e3))
    else:
        zcol = zS + 52 - 80 * np.clip((-y - 10) / 80.0, 0, 1) * (1 - sstep(40, 90, np.abs(x)))
        coupe = z - zcol
    lamb = bruit(P * np.array([1, 1, 0.15], np.float32), 22, 21)
    if nom == 'costaud':
        # chemise de travail trop courte et ouverte : le ventre sort par en dessous
        zbas = 1140 + 60 * (fbm(P, 60, 2, 23) - 0.5) + 50 * sstep(0.55, 0.8, lamb)
        zbas = np.where(y > 0, zbas - 170, zbas)                               # le dos descend plus bas
        zbas = np.where((y < -40) & (np.abs(x) < 70), zbas + 100, zbas)        # ouverte devant (boutons arrachés)
        coupe = np.maximum(coupe, np.where((y < -80) & (np.abs(x) < 45 + 30 * bruit(P, 30, 25)) & (z > 1150), 1.0, -1e3) * 50)
    elif nom == 'coureur':
        zbas = 960 + 60 * (fbm(P, 60, 2, 23) - 0.5) + 60 * sstep(0.55, 0.8, lamb)
    else:
        # gonflé : la chemise remonte, le bas du ventre est nu
        zbas = 1150 + 50 * (fbm(P, 50, 2, 23) - 0.5) + 40 * sstep(0.55, 0.8, lamb)
        zbas = np.where(y > 40, zbas - 160, zbas)
        # boutons sautés : fente sur le devant du ventre
        fente = np.where((y < -150) & (np.abs(x) < 30 + 40 * sstep(1300, 1150, z)), 1.0, -1e3)
        coupe = np.maximum(coupe, fente * 50)
    coupe = np.maximum(coupe, zbas - z)
    for c, r, p in G['plaies']:                                                  # trous du tissu sur les plaies
        tr_ = 1 - sstep(0, 1, np.linalg.norm((P - np.asarray(c, np.float32)) / (r * 1.6), axis=1) - 0.3 * bruit(P, 10, 33))
        coupe = np.maximum(coupe, (tr_ - 0.5) * 80)
    chem = smax(chem, coupe, 2.0)
    # bretelles du costaud (salopette de travail)
    bret = np.full(len(P), 1e3, np.float32)
    if nom == 'costaud':
        for s in (1, -1):
            xb = s * (95 + 0.10 * (1400 - z))
            band = np.abs(x - xb) - 22
            band = np.maximum(band, z - (zS + 70))
            band = np.maximum(band, (G['H'][2] + 170) - z)
            bret = np.minimum(bret, smax(smin(R['tronc_lisse'], smin(R['hb+1'], R['hb-1'], 1), 30) - 13.0, band, 1.5))
    # pantalon
    pl2 = (fbm(P, 55, 2, 41) - 0.5) * 8.0
    H0 = G['H']
    hanches = ellip(P, (0, 22, H0[2] + 60), (H0[0] * 1.42, 90 if nom != 'costaud' else 116, 100))
    base_p = R['tronc_sans_ventre'] if nom == 'gonfle' else R['tronc_lisse']
    pant = smin(smin(hanches, base_p, 20), smin(R['jambe+1'], R['jambe-1'], 1), 40) - 7.5 + pl2
    jambes_l = []
    for s, C in cotes_de(G):
        jl = rcone(P, C['H'], C['K'], (0, -1, 0), G['cuisse_r'][0] - 2, G['cuisse_r'][1] + 6, 0.95)[0]
        jl = smin(jl, rcone(P, C['K'], C['A'], (0, -1, 0), G['tibia_r'][0] + 9, G['tibia_r'][1] + 16, 0.95)[0], 20) + pl2
        jambes_l.append(jl)
    pant = smin(pant, np.minimum(*jambes_l), 20)
    db = bruit(P, 16, 43)
    if nom == 'costaud':
        ztaille = H0[2] + 200 + 60 * (y > 0)                 # pantalon de travail tenu par les bretelles, sous le ventre
        zbas_g = 130 + 30 * (db - 0.5); zbas_d = 260 + 60 * (db - 0.5)
    elif nom == 'coureur':
        ztaille = H0[2] + 70
        zbas_g = 760 + 40 * (db - 0.5); zbas_d = 700 + 70 * (db - 0.5) + 60 * sstep(0.6, 0.85, bruit(P * np.array([1, 1, 0.2], np.float32), 18, 45))
    else:
        ztaille = H0[2] + 70 + 40 * np.clip((y + 40) / 120.0, -1, 1)   # sous le ventre devant
        zbas_g = 150 + 40 * (db - 0.5); zbas_d = 330 + 60 * (db - 0.5)
    pcoupe = np.maximum(z - ztaille, np.where(x > 0, zbas_g - z, zbas_d - z))
    if nom == 'costaud':                                      # genou déchiré
        tg = 1 - sstep(0, 1, np.linalg.norm((P - np.array([-128, -70, 480], np.float32)) / np.array([60, 60, 70], np.float32), axis=1) - 0.3 * bruit(P, 9, 47))
        pcoupe = np.maximum(pcoupe, (tg - 0.5) * 80)
    if nom == 'gonfle':                                       # braguette ouverte sous le ventre
        pcoupe = np.maximum(pcoupe, np.where((y < -60) & (np.abs(x) < 26) & (z > H0[2] - 10), 40.0, -1e3))
    for c, r, p in G['plaies']:
        if c[2] < H0[2] + 120:
            tr_ = 1 - sstep(0, 1, np.linalg.norm((P - np.asarray(c, np.float32)) / (r * 1.6), axis=1) - 0.3 * bruit(P, 9, 47))
            pcoupe = np.maximum(pcoupe, (tr_ - 0.5) * 80)
    pant = smax(pant, pcoupe, 2.0)
    # ceinture
    if nom == 'coureur':
        ceint = np.full(len(P), 1e3, np.float32)               # short à élastique : pas de ceinture
    else:
        cz = H0[2] + 160 if nom == 'costaud' else H0[2] + 50
        ceint = smax(smin(hanches, base_p, 20) - 13.0, slab(z, cz - 18, cz + 18), 1.5)
        # boucle : posée sur la ceinture, devant (on cherche le devant de la ceinture une fois)
        if nom not in BOUCLE_Y:
            yy = np.arange(-450, 0, 1.0, dtype=np.float32)
            Pq = np.stack([np.zeros_like(yy), yy, np.full_like(yy, cz)], 1)
            Rq, _ = anatomie(G, Pq)
            bq = Rq['tronc_sans_ventre'] if nom == 'gonfle' else Rq['tronc_lisse']
            hq = ellip(Pq, (0, 22, H0[2] + 60), (H0[0] * 1.42, 90 if nom != 'costaud' else 116, 100))
            fq = smin(hq, bq, 20) - 13.0
            BOUCLE_Y[nom] = float(yy[np.argmax(fq < 0)])
        ceint = smin(ceint, rbox(P, (0, BOUCLE_Y[nom] + 2, cz), (26, 7, 20), 3), 2)
    chaus = np.minimum(R['chaussure+1'], R['chaussure-1'])
    tout = smin(corps, chem, 1.2)
    tout = smin(tout, pant, 1.2)
    tout = smin(tout, ceint, 1.0)
    tout = smin(tout, bret, 1.0)
    tout = smin(tout, chaus, 6)
    return dict(tout=tout, chem=chem, pant=pant, ceint=ceint, chaus=chaus, bret=bret, coupe=coupe, pcoupe=pcoupe)

BOUCLE_Y = {}

def champ_g(G, P, complet=False):
    P = P.astype(np.float32)
    R, corps = anatomie(G, P)
    corps = creux_plaies(G, P, corps)
    H = habits(G, P, R, corps)
    if not complet:
        return H['tout']
    H['R'] = R; H['corps'] = corps
    return H

# ---------------------------------------------------------------- attributs pour la texture
def attributs_g(G, P):
    C = champ_g(G, P, True); R = C['R']
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    D = np.stack([C['corps'], C['chem'], C['pant'], C['ceint'], C['chaus'], C['bret']], 1)
    W = np.exp(-(D - D.min(1, keepdims=True)) / 0.8); W /= W.sum(1, keepdims=True)
    peau, chem, pant, ceint, chaus, bret = W.T
    devant = (y < -60)
    A = dict(chemise=chem, pantalon=pant, ceinture=ceint * (1 - sstep(16, 26, np.abs(x)) * devant),
             boucle=ceint * (1 - sstep(16, 26, np.abs(x))) * devant, chaussure=chaus, bretelle=bret)
    pres = (1 - sstep(150, 190, sphere(P, G['tete_c'], 0) / G['hs'])).astype(np.float32)   # loin de la tête, les distances approchées ne valent rien
    dn = peau * pres * (1 - sstep(0.3, 1.6, R['dents'] - np.minimum(R['tete_sans_yeux'], R['machoire'])))
    Q = R['Q']
    ai = np.arcsin(np.clip(Q[:, 0] / 23.0, -1, 1)) / 0.27 + 0.5
    fente = 1 - sstep(0.12, 0.3, np.abs(ai - np.round(ai)))
    A['dents'] = dn * (1 - 0.85 * fente)
    A['oeil'] = peau * pres * (1 - sstep(0.3, 1.5, R['yeux'] - R['tete_sans_yeux']))
    pl = np.zeros(len(P), np.float32); halo = np.zeros(len(P), np.float32); cou_ = np.zeros(len(P), np.float32)
    nb = bruit(P, 7, 61)
    for c, r, p in G['plaies']:
        d = sphere(P, c, 0)
        pl = np.maximum(pl, (1 - sstep(r * 0.45, r * 1.05, d + 8 * (nb - 0.5))))
        halo = np.maximum(halo, (1 - sstep(r * 0.9, r * 2.0, d + 14 * (nb - 0.5))))
        bande = 1 - sstep(0.2, 0.6, np.abs(x - c[0] + 20 * (bruit(P * np.array([1, 0.2, 0.05], np.float32), 9, 63) - 0.5)) / r)
        cote_ = 1 - sstep(30, 70, np.abs(y - c[1]))
        long_ = 120 + 160 * bruit(P * np.array([1, 1, 0.1], np.float32), 12, 65)
        cou_ = np.maximum(cou_, bande * cote_ * (z < c[2]) * np.exp(-(c[2] - z) / long_))
    A['plaie'] = pl * peau
    A['chair'] = pl * peau * sstep(0.6, 0.9, nb)
    # sang de la bouche : menton, cou, devant de la chemise
    zb = depuis_tete(G, (0, -100, 1592))[2]
    trainee = sstep(0.48, 0.72, bruit(P * np.array([1, 0.2, 0.04], np.float32), 13, 67))
    bouche = (1 - sstep(60, 120, np.abs(x))) * (1 - sstep(-40, 0, y)) * (z < zb + 10) * np.exp(-np.maximum(0, zb - z) / 300)
    bouche = bouche * np.maximum(trainee, (1 - sstep(8, 40, zb - z)) * sstep(0.4, 0.6, bruit(P, 10, 71)))
    tache = (1 - sstep(0.6, 1.0, np.linalg.norm((P[:, [0, 2]] - np.array([-25, 1230], np.float32)) / np.array([90, 130], np.float32), axis=1) + 0.35 * (bruit(P, 25, 69) - 0.5))) * (y < -30)
    A['sang'] = np.clip(np.maximum.reduce([halo * 0.85, cou_, bouche, tache * 0.8 * chem]), 0, 1)
    A['sale'] = np.clip(sstep(560, 140, z) * (pant + chaus * 0.5) + (1 - sstep(0, 10, np.abs(C['coupe']))) * chem * 0.8
                        + (1 - sstep(0, 10, np.abs(C['pcoupe']))) * pant * 0.8, 0, 1)
    so = np.zeros(len(P), np.float32)
    hs = G['hs']
    for s in (1, -1):
        so = np.maximum(so, 1 - sstep(10, 32, sphere(Q, (s * 30, -80, 1683), 0)))
    gorge = 46 if G['bouche'] > 15 else 30
    so = np.maximum(so, 1 - sstep(18, gorge, sphere(Q, (0, -96 if G['bouche'] > 15 else -104, 1592), 0)))
    so = np.maximum(so, 1 - sstep(6, 22, sphere(Q, (0, -108, 1654), 0)))
    A['sombre'] = np.maximum(so * peau, dn * fente * 0.9)
    A['peau'] = peau
    A['cheveux'] = peau * R['cheveux']
    # pustules et veines du ventre (gonflé)
    if 'ventre' in G:
        A['pustule'] = peau * (1 - sstep(-0.5, 4.0, R['pustules'] - (R['tronc'] - 0.0)))
        A['ventre'] = peau * (1 - sstep(-10, 25, R['ventre_seul'] - R['tronc_sans_ventre'] + 30))
    else:
        A['pustule'] = np.zeros(len(P), np.float32); A['ventre'] = np.zeros(len(P), np.float32)
    return A
