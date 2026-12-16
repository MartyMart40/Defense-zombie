# Berline abandonnée pour Dernier toit, bâtie par script avec Blender (module bpy).
# Lancer :  <python avec bpy> outils/blender/auto.py [--brulee] [--apercus DOSSIER] [--forme]
#   (sans option)  écrit modeles/auto.glb : nœuds « auto » (environ 10 000 triangles) et « auto_loin » (environ 1 500)
#   --brulee       écrit modeles/auto-brulee.glb : même forme, tôle noircie et tordue, sans vitres, pneus fondus
#   --apercus D    rend des aperçus Cycles (640 x 480) dans le dossier D
#   --forme        saute la cuisson (aperçus avec le matériau procédural, pour régler la forme vite)
# Méthode : carrosserie « lissée en sections » (une coupe transversale calculée pour chaque station le long de l'auto),
# passages de roue par booléens, détails conformés par lancer de rayons, textures procédurales cuites avec Cycles.
# Repère Blender : X largeur, -Y vers l'avant, Z vers le haut, origine au sol au centre (avant de l'auto = +Z dans Three.js).
import sys, os, time, math
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

T0 = time.time()
ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.normpath(os.path.join(ICI, '..', '..'))
ARGS = sys.argv[1:]
BRULEE = '--brulee' in ARGS
CAMION = '--camionnette' in ARGS   # deuxième carrosserie : petite camionnette à benne ouverte (cabine simple)
FORME = '--forme' in ARGS
APERCUS = ARGS[ARGS.index('--apercus') + 1] if '--apercus' in ARGS else None
SORTIE = os.path.join(DEPOT, 'modeles', ('camionnette' if CAMION else 'auto') + ('-brulee' if BRULEE else '') + '.glb')
TEX = {'carrosserie': 2048, 'pieces': 1024, 'vitres': 512, 'phares': 512}
TRIS_LOIN = 1500
RNG = np.random.default_rng(7)

def note(*a):
    print('[%6.1f s]' % (time.time() - T0), *a, flush=True)

# ---------------------------------------------------------------- 0. scène vide
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

MATS = [bpy.data.materials.new(n) for n in
        (('carrosserie_brulee' if BRULEE else 'carrosserie'), 'vitres', ('pieces_brulees' if BRULEE else 'pieces'), 'phares')]
def slots(ob):
    ob.data.materials.clear()
    for m in MATS: ob.data.materials.append(m)

def actif(ob):
    for o in list(bpy.context.selected_objects): o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)

def objet(nom, V, F, mat_idx=None):
    me = bpy.data.meshes.new(nom)
    me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F])
    me.update(calc_edges=True)
    ob = bpy.data.objects.new(nom, me); scene.collection.objects.link(ob)
    slots(ob)
    if mat_idx is not None:
        for p in me.polygons: p.material_index = mat_idx
    return ob

# ---------------------------------------------------------------- 1. profils de la carrosserie
L2 = 2.15            # demi-longueur (4,30 m hors tout, comme les autos du jeu)
W0 = 0.93            # demi-largeur de la caisse (1,86 m ; 2,06 m avec les rétroviseurs)
RC = 0.46            # rayon des coins en plan
ROUE_Y, ROUE_X, ROUE_R, ROUE_L = 1.40, 0.80, 0.355, 0.235   # roues : empattement 2,80 m, voie 1,60 m
if CAMION: ROUE_R = 0.375
ARC_R = 0.415        # rayon des passages de roue
TW0, TW1 = -0.90, -0.10      # pare-brise : bas (auvent) et haut (avant du toit)
TB0, TB1 = 0.30, 0.40        # montant central
TR0, TR1 = 0.86, 1.50        # lunette arrière : haut et bas
TD2 = 0.97                   # arrière de la portière arrière
if CAMION:
    TW0, TW1 = -0.95, -0.28
    TB0, TB1 = 0.16, 0.24        # arrière de la portière, montant de la cabine
    TR0, TR1 = 0.33, 0.45        # lunette verticale du dos de la cabine
    TD2 = TB0
ZPC = 0.10 if CAMION else 0.0   # pare-chocs plus hauts sur la camionnette

def lisse_courbe(pts, sigma):
    T = np.linspace(-L2, L2, 4301)
    a = np.array(pts, float)
    z = np.interp(T, a[:, 0], a[:, 1])
    if sigma > 0:
        k = int(sigma * 1000 * 3); g = np.exp(-0.5 * (np.arange(-k, k + 1) / (sigma * 1000)) ** 2); g /= g.sum()
        zp = np.concatenate([np.full(k, z[0]), z, np.full(k, z[-1])])
        z = np.convolve(zp, g, 'valid')
    return T, z

if CAMION:
    C_TOP = lisse_courbe([(-2.15, 0.78), (-2.12, 0.90), (-2.04, 0.97), (-1.8, 1.01), (-1.2, 1.05), (TW0, 1.07),
                          (TW1 - 0.05, 1.57), (TW1 + 0.05, 1.60), (0.15, 1.61), (TR0 - 0.02, 1.60), (TR0 + 0.02, 1.56),
                          (TR1, 1.14), (0.6, 1.135), (2.05, 1.13), (2.12, 1.10), (2.15, 0.98)], 0.025)
    C_BELT = lisse_courbe([(-2.15, 0.74), (-2.10, 0.85), (-2.0, 0.92), (-1.7, 0.97), (TW0, 1.0), (TR1, 1.04),
                           (1.9, 1.07), (2.08, 1.06), (2.15, 0.95)], 0.03)
    C_BOT = lisse_courbe([(-2.15, 0.50), (-2.08, 0.42), (-1.85, 0.36), (-1.5, 0.33), (1.5, 0.33), (1.85, 0.36),
                          (2.08, 0.42), (2.15, 0.52)], 0.03)
    ROOF_H = 1.61
C_TOP = C_TOP if CAMION else lisse_courbe([(-2.15, 0.66), (-2.12, 0.76), (-2.04, 0.83), (-1.8, 0.875), (-1.2, 0.925), (TW0, 0.945),
                      (TW1 - 0.06, 1.40), (TW1 + 0.05, 1.435), (0.45, 1.445), (TR0 - 0.05, 1.425),
                      (TR1, 1.03), (1.62, 1.01), (2.02, 1.005), (2.10, 0.97), (2.15, 0.84)], 0.035)
C_BELT = C_BELT if CAMION else lisse_courbe([(-2.15, 0.62), (-2.10, 0.73), (-2.0, 0.80), (-1.7, 0.845), (TW0, 0.885), (0.9, 0.925),
                       (1.9, 0.955), (2.08, 0.93), (2.15, 0.80)], 0.03)
C_BOT = C_BOT if CAMION else lisse_courbe([(-2.15, 0.40), (-2.08, 0.31), (-1.85, 0.25), (-1.5, 0.215), (1.5, 0.215), (1.85, 0.26),
                      (2.08, 0.33), (2.15, 0.42)], 0.03)
ROOF_H = 1.61 if CAMION else 1.445

def prof(C, t):
    return float(np.interp(t, C[0], C[1]))

def plan(t):
    """facteur de largeur en plan (1 au milieu, 0 au bout) : coins arrondis en superellipse"""
    d = abs(t) - (L2 - RC)
    if d <= 0: return 1.0
    u = min(d / RC, 1.0)
    return max(0.0, 1.0 - u ** 2.6) ** (1 / 2.6)

NB_SEC = 22   # points par demi-coupe (bas au centre -> toit au centre)
P6, P7 = 12, 16

def coupe(t):
    """demi-coupe de la caisse à la station t : tableaux X, Z (X >= 0)"""
    zb, zbelt, ztop = prof(C_BOT, t), prof(C_BELT, t), prof(C_TOP, t)
    ztop = max(ztop, zbelt + 0.03)
    s = plan(t)
    # léger renflement des ailes au-dessus des roues
    renfl = 0.018 * (math.exp(-((t + ROUE_Y) / 0.45) ** 2) + math.exp(-((t - ROUE_Y) / 0.45) ** 2))
    W = W0 + renfl
    g = min(1.0, max(0.0, (ztop - zbelt - 0.05) / (ROOF_H - zbelt - 0.05)))   # 0 capot/coffre, 1 toit
    X, Z = [], []
    for k in range(4):                       # dessous, du centre vers le bord
        X.append((W - 0.11) * k / 3.0); Z.append(zb)
    for u in (0.03, 0.09, 0.18, 0.32, 0.50, 0.68, 0.86, 1.0):   # flanc, avec le bas rentré et une ligne de caisse
        z = zb + (zbelt - zb) * u
        x = W - 0.115 * (max(0.0, 0.26 - u) / 0.26) ** 1.8 - 0.035 * u ** 3
        x -= 0.006 * math.exp(-((z - (zbelt - 0.16)) / 0.02) ** 2)   # ligne de caisse en creux
        X.append(x); Z.append(z)
    wgb = W - 0.075                           # rebord sous les vitres
    X.append(wgb); Z.append(zbelt + 0.012)
    wgt = (1 - g) * (W * 0.80) + g * (W - 0.215)
    r = 0.012 + 0.05 * g
    for k in range(1, 5):                     # bande des vitres de côté (P6 -> P7)
        f = k / 4.0
        X.append(wgb + (wgt - wgb) * f - 0.012 * math.sin(f * math.pi) * g)
        Z.append(zbelt + 0.012 + (ztop - r - zbelt - 0.012) * f)
    crown = 0.025 + 0.015 * (1 - g)
    for a in (0.45, 0.85):                    # arrondi du bord du toit
        X.append(wgt - r * 0.9 * math.sin(a * math.pi / 2) - 0.02 * a); Z.append(ztop - crown + (r - 0.0) * (1 - math.cos(a * math.pi / 2)) * 0.9 + (crown - 0.0) * 0)
    xr = X[-1]
    for k in range(1, 4):                     # dessus, jusqu'au centre
        f = k / 3.0
        x = xr * (1 - f); X.append(x)
        Z.append(ztop - crown * (x / max(xr, 1e-6)) ** 2)
    X = np.array(X) * s; Z = np.array(Z)
    return X, Z

def stations():
    T = set()
    mid = L2 - RC
    for t in np.arange(-mid, mid + 1e-6, 0.095): T.add(round(float(t), 4))
    for c in (TW0, TW1, TB0, TB1, TR0, TR1, TD2, -0.93 + 0.0): T.add(c)
    for th in np.linspace(0, math.pi / 2, 10)[1:]:
        d = RC * math.sin(th)
        T.add(round(mid + d, 4)); T.add(round(-mid - d, 4))
    T = sorted(T)
    out = []
    for t in T:   # enlève les stations trop proches (sauf les clés)
        if out and t - out[-1] < 0.03 and t not in (TW0, TW1, TB0, TB1, TR0, TR1, TD2):
            continue
        if out and t - out[-1] < 0.03: out.pop()
        out.append(t)
    return out

ST = stations()
note('stations :', len(ST))

def caisse(echelle=1.0, zdec=0.0, tmin=None, tmax=None, pas=1):
    """maillage de la caisse lissée ; renvoie V, F et des infos par face"""
    ts = [t for t in ST if (tmin is None or t >= tmin) and (tmax is None or t <= tmax)]
    ts = ts[::pas] if ts[::pas][-1] == ts[-1] else ts[::pas] + [ts[-1]]
    V, F, info = [], [], []
    n = 2 * NB_SEC - 2
    for i, t in enumerate(ts):
        X, Z = coupe(t)
        X = X * echelle; Z = (Z - 0.85) * echelle + 0.85 + zdec
        ring = [(X[k], t, Z[k]) for k in range(NB_SEC)] + [(-X[k], t, Z[k]) for k in range(NB_SEC - 2, 0, -1)]
        V.extend(ring)
    for i in range(len(ts) - 1):
        for j in range(n):
            a = i * n + j; b = i * n + (j + 1) % n
            F.append((a, b, b + n, a + n))
            row = j if j <= NB_SEC - 2 else (2 * NB_SEC - 3 - j)
            info.append((i, row, 1 if j <= NB_SEC - 2 else -1, 0.5 * (ts[i] + ts[i + 1])))
    return np.array(V), F, info, ts

# ---------------------------------------------------------------- 2. carrosserie : maillage et zones
V, F, INFO, TS = caisse()
# bouts : on ferme par un éventail (la coupe extrême est presque une ligne)
n = 2 * NB_SEC - 2
for bout, i0 in (('avant', 0), ('arriere', len(TS) - 1)):
    c = V[i0 * n:(i0 + 1) * n].mean(0); c[1] += (-0.004 if bout == 'avant' else 0.004)
    V = np.vstack([V, c]); ic = len(V) - 1
    for j in range(n):
        a = i0 * n + j; b = i0 * n + (j + 1) % n
        F.append((b, a, ic) if bout == 'avant' else (a, b, ic)); INFO.append((-1, -1, 0, TS[i0]))

M_CARRO, M_VITRE, M_PIECE, M_PHARE = 0, 1, 2, 3
SORTES = dict(peint=0, pneu=1, jante=2, noir=3, chrome=4, tissu=5, tableau=6, plaque=7, calandre=8, dessous=9, miroir=10)

def zone(i, row, side, t):
    if i < 0: return M_CARRO, 0
    side_band = P6 <= row < P7
    toit = P7 + 1 <= row <= NB_SEC - 2
    if toit and TW0 < t < TW1: return M_VITRE, 0          # pare-brise
    if toit and TR0 < t < TR1: return M_VITRE, 0          # lunette
    if side_band:
        if TW0 < t < TB0: return M_VITRE, 0               # vitre avant (avec le petit triangle)
        if TB0 < t < TB1: return M_PIECE, SORTES['noir']   # montant central noir
        if TB1 < t < 1.06 and not CAMION: return M_VITRE, 0              # vitre arrière
    if row == P7 and TW0 < t < (TR0 if CAMION else 1.06): return M_PIECE, SORTES['noir']   # joint noir autour des vitres
    if row == P6 - 0 and TW0 < t < 1.06 and side_band is False and False: return M_PIECE, SORTES['noir']
    return M_CARRO, SORTES['peint']

carro = objet('caisse', V, F)
sorte_f = []
for p, inf in zip(carro.data.polygons, INFO):
    m, s = zone(*inf); p.material_index = m; sorte_f.append(s)
# rangée de la face (pour couper la portière) et station
def attr_face(ob, nom, vals, typ='FLOAT'):
    a = ob.data.attributes.get(nom) or ob.data.attributes.new(nom, typ, 'FACE')
    a.data.foreach_set('value', np.array(vals, np.float32 if typ == 'FLOAT' else np.int32))
attr_face(carro, 'sorte', sorte_f)
attr_face(carro, 'rangee', [inf[1] for inf in INFO])
attr_face(carro, 'cote', [inf[2] for inf in INFO])
note('caisse : %d faces' % len(carro.data.polygons))

# fusion des points confondus (bouts) et normales vers l'extérieur
bm = bmesh.new(); bm.from_mesh(carro.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(carro.data); bm.free()

# ---------------------------------------------------------------- 3. bosses (avant de couper)
def bosses(ob, liste):
    me = ob.data
    for c, r, prof_, dirn in liste:
        c = Vector(c); dirn = Vector(dirn).normalized()
        for v in me.vertices:
            d = (v.co - c).length
            if d < r * 2.2:
                w = math.exp(-(d / r) ** 2)
                v.co += dirn * (-prof_ * w)
BOSSES = [((0.80, -2.0, 0.62), 0.22, 0.06, (0.6, -0.8, 0)),      # coin avant droit enfoncé
          ((-0.92, 0.70, 0.55), 0.20, 0.035, (1, 0, 0)),         # portière arrière gauche
          ((0.20, (0.0 if CAMION else 0.35), ROOF_H + 0.01), 0.30, 0.05, (0, 0, 1)),           # toit écrasé par une chute
          ((-0.55, 1.95, 1.00), 0.16, 0.03, (0, 0, 1)),          # coffre
          ((0.0, 2.15, 0.55), 0.25, 0.04, (0, 1, 0))]            # arrière
if BRULEE:
    BOSSES += [((0.0, 0.3, 1.52), 0.55, 0.10, (0, 0, 1)), ((0.0, -1.4, 0.95), 0.4, 0.05, (0, 0, 1))]
bosses(carro, BOSSES)
if BRULEE:   # tôle tordue par la chaleur : toit qui s'affaisse, panneaux gondolés
    from mathutils import noise as mnoise
    for v in carro.data.vertices:
        c = v.co
        sag = 0.07 * max(0.0, (c.z - 1.0) / 0.45) * max(0.0, 1 - (c.y / 1.3) ** 2)
        d = mnoise.noise_vector(c * 2.2) * 0.022 + mnoise.noise_vector(c * 6.0) * 0.006
        v.co = Vector((c.x + d.x * (abs(c.x) / W0), c.y + d.y * 0.3, c.z - sag + d.z * 0.5))

# ---------------------------------------------------------------- 4. passages de roue (booléens)
def cylindre(nom, r, x0, x1, y, z, seg=28):
    V, F = [], []
    for k in range(seg):
        a = 2 * math.pi * k / seg
        V.append((x0, y + r * math.cos(a), z + r * math.sin(a))); V.append((x1, y + r * math.cos(a), z + r * math.sin(a)))
    for k in range(seg):
        a, b = 2 * k, 2 * ((k + 1) % seg)
        F.append((a, b, b + 1, a + 1))
    F.append(tuple(2 * k for k in range(seg))[::-1]); F.append(tuple(2 * k + 1 for k in range(seg)))
    ob = objet(nom, V, F)
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()
    return ob

PNEU_Z = ROUE_R
coupeurs = []
for sy in (-1, 1):
    for sx in (-1, 1):
        c = cylindre('coupe', ARC_R, sx * 0.50, sx * 1.3, sy * ROUE_Y, PNEU_Z + 0.02)
        coupeurs.append(c)
actif(carro)
for c in coupeurs:
    mod = carro.modifiers.new('arc', 'BOOLEAN'); mod.operation = 'DIFFERENCE'; mod.object = c; mod.solver = 'EXACT'
    bpy.ops.object.modifier_apply(modifier=mod.name)
for c in coupeurs: bpy.data.objects.remove(c)
# faces des passages : noires
me = carro.data
sa = me.attributes['sorte']
for p in me.polygons:
    cc = p.center; nn = p.normal
    for sy in (-1, 1):
        d = math.hypot(cc.y - sy * ROUE_Y, cc.z - PNEU_Z - 0.02)
        tunnel = abs(d - ARC_R) < 0.006 and abs(nn.x) < 0.2 and abs(cc.x) > 0.48
        fond = abs(abs(cc.x) - 0.50) < 0.004 and abs(nn.x) > 0.95 and d < ARC_R + 0.01
        if tunnel or fond:
            p.material_index = M_PIECE; sa.data[p.index].value = SORTES['dessous']
note('passages de roue : %d faces' % len(me.polygons))

# position d'origine (pour les motifs des textures)
def garde_p0(ob):
    a = ob.data.attributes.get('p0') or ob.data.attributes.new('p0', 'FLOAT_VECTOR', 'POINT')
    co = np.empty(len(ob.data.vertices) * 3, np.float32); ob.data.vertices.foreach_get('co', co)
    a.data.foreach_set('vector', co)
garde_p0(carro)

# ---------------------------------------------------------------- 5. portière avant gauche entrouverte
bm = bmesh.new(); bm.from_mesh(carro.data)
rg = bm.faces.layers.float.get('rangee'); ct = bm.faces.layers.float.get('cote')
porte_f = [f for f in bm.faces if f[ct] > 0 and 5 <= f[rg] < P7 and TW0 + 0.02 < f.calc_center_median().y < TB0
           and f.calc_center_median().z > 0.3]
vitre_porte = [f for f in porte_f if f.material_index == M_VITRE]
porte_f = [f for f in porte_f if f.material_index != M_VITRE]
bm.faces.ensure_lookup_table()
# copie de la portière dans un maillage à part
bm_p = bmesh.new()
for lay in ('sorte', 'rangee', 'cote'): bm_p.faces.layers.float.new(lay)
p0p = bm_p.verts.layers.float_vector.new('p0') if False else None
vmap = {}
for f in porte_f:
    vs = []
    for v in f.verts:
        if v.index not in vmap:
            vmap[v.index] = bm_p.verts.new(v.co)
        vs.append(vmap[v.index])
    nf = bm_p.faces.new(vs); nf.material_index = f.material_index
# retire portière et vitre de la caisse, puis épaissit le bord du trou (cadre de porte)
bmesh.ops.delete(bm, geom=porte_f + vitre_porte, context='FACES')
bords = [e for e in bm.edges if e.is_boundary]
ext = bmesh.ops.extrude_edge_only(bm, edges=bords)
for v in [g for g in ext['geom'] if isinstance(g, bmesh.types.BMVert)]:
    v.co.x -= 0.06
for f in [g for g in ext['geom'] if isinstance(g, bmesh.types.BMFace)]:
    f.material_index = M_PIECE
    f[bm.faces.layers.float['sorte']] = SORTES['tableau']
bm.to_mesh(carro.data); bm.free()
porte = bpy.data.objects.new('porte', bpy.data.meshes.new('porte')); scene.collection.objects.link(porte)
bm_p.to_mesh(porte.data); bm_p.free(); slots(porte)
for m in range(4): pass
garde_p0(porte)
# épaisseur de la portière, panneau intérieur sombre
actif(porte)
mod = porte.modifiers.new('epais', 'SOLIDIFY'); mod.thickness = 0.05; mod.offset = -1; mod.use_rim = True
mod.material_offset = 2; mod.material_offset_rim = 2
# matériaux de la portière : mêmes emplacements que la caisse
bpy.ops.object.modifier_apply(modifier='epais')
sa = porte.data.attributes['sorte']
for p in porte.data.polygons:
    if p.material_index == M_PIECE: sa.data[p.index].value = SORTES['tableau']
# charnière : axe vertical au bord avant de la porte
xs = [v.co.x for v in porte.data.vertices]; ys = [v.co.y for v in porte.data.vertices]
charn = Vector((max(xs) - 0.03, min(ys), 0))
ang = -math.radians(27 if not BRULEE else 18)
R = Matrix.Translation(charn) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Translation(-charn)
porte.data.transform(R)
note('portière : %d faces' % len(porte.data.polygons))

if CAMION:   # benne ouverte : on retire le dessus entre la cabine et le hayon, on borde, on pose un caisson intérieur
    bm = bmesh.new(); bm.from_mesh(carro.data)
    rg = bm.faces.layers.float.get('rangee')
    trou = [f for f in bm.faces if f[rg] >= P6 and 0.52 < f.calc_center_median().y < 2.06 and f.calc_center_median().z > 0.9]
    bmesh.ops.delete(bm, geom=trou, context='FACES')
    bords = [e for e in bm.edges if e.is_boundary and all(v.co.y > 0.45 for v in e.verts)]
    ext = bmesh.ops.extrude_edge_only(bm, edges=bords)
    for v in [g for g in ext['geom'] if isinstance(g, bmesh.types.BMVert)]: v.co.z -= 0.07
    bm.to_mesh(carro.data); bm.free()
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * 1.62, 0.54 + (v.co.y + 0.5) * 1.50, 0.72 + (v.co.z + 0.5) * 0.40))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z > 0.9], context='FACES')
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new('caisson'); bm.to_mesh(me); bm.free()
    caisson = bpy.data.objects.new('caisson', me); scene.collection.objects.link(caisson); slots(caisson)
    for p in me.polygons: p.material_index = M_CARRO
    garde_p0(caisson)

# ---------------------------------------------------------------- 6. lancer de rayons sur la carrosserie (détails conformés)
def arbre(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data); t = BVHTree.FromBMesh(bm); bm.free(); return t
BVH = arbre(carro)

def surface(x, z, avant, decal):
    """point de la carrosserie vu de l'avant (avant=True) ou de l'arrière, décalé vers l'extérieur"""
    y0 = -3.0 if avant else 3.0
    d = Vector((0, 1 if avant else -1, 0))
    hit = BVH.ray_cast(Vector((x, y0, z)), d, 6.0)
    if hit[0] is None: return None
    return hit[0] + hit[1] * decal, hit[1]

def plaque_conforme(nom, x0, x1, z0, z1, avant, decal, nx=6, nz=3, prof_=0.03, mat=M_PIECE, sorte=0, bord_round=0.0):
    """pièce mince collée à la carrosserie (phare, feu, calandre, plaque) : dessus en grille + rebord"""
    V, F, LP = [], [], []
    for j in range(nz + 1):
        for i in range(nx + 1):
            u, w = i / nx, j / nz
            x = x0 + (x1 - x0) * u; z = z0 + (z1 - z0) * w
            if bord_round > 0:   # coins arrondis : on rentre les coins
                cu, cw = abs(u - 0.5) * 2, abs(w - 0.5) * 2
                k = max(0, (cu ** 4 + cw ** 4) - 1) if False else 0
            r = surface(x, z, avant, decal)
            if r is None: r = (Vector((x, -2.2 if avant else 2.2, z)), Vector((0, -1 if avant else 1, 0)))
            V.append(tuple(r[0])); LP.append((u, w, 0))
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            q = (a, a + 1, a + nx + 2, a + nx + 1)
            F.append(q if avant else q[::-1])
    # rebord qui rentre dans la caisse
    bordi = [j * (nx + 1) for j in range(nz + 1)][::-1] + list(range(nx + 1)) + [j * (nx + 1) + nx for j in range(nz + 1)] + list(range(nz * (nx + 1), (nz + 1) * (nx + 1)))[::-1]
    contour = []
    for i in range(nx + 1): contour.append(i)
    for j in range(1, nz + 1): contour.append(j * (nx + 1) + nx)
    for i in range(nx - 1, -1, -1): contour.append(nz * (nx + 1) + i)
    for j in range(nz - 1, 0, -1): contour.append(j * (nx + 1))
    base = len(V)
    dy = prof_ if avant else -prof_
    for k in contour:
        x, y, z = V[k]; V.append((x, y + dy, z)); LP.append((LP[k][0], LP[k][1], 1))
    m = len(contour)
    for k in range(m):
        a, b = contour[k], contour[(k + 1) % m]
        q = (a, base + k, base + (k + 1) % m, b)
        F.append(q if avant else q[::-1])
    ob = objet(nom, V, F, mat)
    a = ob.data.attributes.new('lp', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.array(LP, np.float32).ravel())
    attr_face(ob, 'sorte', [sorte] * len(ob.data.polygons))
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()
    return ob

PIECES_CARRO, PIECES = [carro, porte] + ([caisson] if CAMION else []), []
for sx in (-1, 1):
    a, b = (0.44, 0.80) if sx > 0 else (-0.80, -0.44)
    PIECES.append(plaque_conforme('phare', a, b, 0.665 + ZPC * 1.2, 0.80 + ZPC * 1.2, True, 0.012, 6, 3, mat=M_PHARE))
    a, b = ((0.44, 0.86) if not CAMION else (0.70, 0.88)) if sx > 0 else ((-0.86, -0.44) if not CAMION else (-0.88, -0.70))
    PIECES.append(plaque_conforme('feu', a, b, 0.76 if not CAMION else 0.74, 0.93 if not CAMION else 1.02, False, 0.01, 6, 3, mat=M_PHARE))
PIECES.append(plaque_conforme('calandre', -0.40, 0.40, 0.60 + ZPC, 0.78 + ZPC * 1.3, True, 0.008, 6, 2, sorte=SORTES['calandre']))
PIECES.append(plaque_conforme('plaque_av', -0.25, 0.25, 0.40 + ZPC, 0.52 + ZPC, True, 0.045, 2, 1, sorte=SORTES['plaque']))
PIECES.append(plaque_conforme('plaque_ar', -0.25, 0.25, 0.70 + ZPC * 1.5, 0.82 + ZPC * 1.5, False, 0.01, 2, 1, sorte=SORTES['plaque']))

# pare-chocs : barre balayée le long du contour en plan, à la hauteur des pare-chocs
def balayage(nom, chemin, normales, profil, ferme=False, mat=M_PIECE, sorte=SORTES['noir']):
    V, F = [], []
    m = len(profil)
    for P, N in zip(chemin, normales):
        for (o, z) in profil:
            V.append((P[0] + N[0] * o, P[1] + N[1] * o, z))
    for i in range(len(chemin) - 1):
        for k in range(m - 1):
            a = i * m + k
            F.append((a, a + 1, a + m + 1, a + m))
    ob = objet(nom, V, F, mat)
    attr_face(ob, 'sorte', [sorte] * len(ob.data.polygons))
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()
    return ob

def contour_plan(z, t0, t1, n_pts=24, sens=1):
    """points du contour de la caisse en plan à la hauteur z (côté +X puis -X en passant par le bout)"""
    pts = []
    ts = np.linspace(t0, t1, n_pts)
    for t in ts:
        r = BVH.ray_cast(Vector((2.0, t, z)), Vector((-1, 0, 0)), 3.0)
        pts.append((r[0].x if r[0] else 0.0, t))
    return pts

def pare_chocs(nom, avant):
    sgn = -1 if avant else 1
    pts = []
    # demi-contour : on lance des rayons en éventail depuis un centre dans le plan z = 0,47
    cy = sgn * (L2 - 0.75)
    for a in np.linspace(-math.pi / 2, math.pi / 2, 19):
        d = Vector((math.sin(a), sgn * math.cos(a), 0)).normalized()
        o = Vector((0, cy, 0.47 + ZPC))
        r = BVH.ray_cast(o + d * 3.0, -d, 3.2)
        if r[0] is None: continue
        pts.append((r[0].x, r[0].y))
    pts = np.array(pts)
    # normales en plan
    N = []
    for i in range(len(pts)):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, len(pts) - 1)]
        tg = b - a; nn = np.array([tg[1], -tg[0]]); nn /= np.linalg.norm(nn) + 1e-9
        if (nn @ (pts[i] - np.array([0, cy]))) < 0: nn = -nn
        N.append(nn)
    prof_ = [(o_, z + ZPC) for o_, z in [(-0.02, 0.37), (0.035, 0.375), (0.055, 0.40), (0.06, 0.47), (0.05, 0.54), (0.025, 0.565), (-0.02, 0.565)]]
    return balayage(nom, pts, N, prof_)
PIECES.append(pare_chocs('pare_chocs_av', True))
PIECES.append(pare_chocs('pare_chocs_ar', False))

# rétroviseurs, poignées, baguettes de côté
def boite(nom, c, taille, mat=M_PIECE, sorte=SORTES['noir'], biseau=0.01, segs=2, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * taille[0], v.co.y * taille[1], v.co.z * taille[2]))
    if biseau > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=biseau, segments=segs, affect='EDGES', profile=0.5)
    if rot: bmesh.ops.rotate(bm, verts=bm.verts, cent=Vector((0, 0, 0)), matrix=rot)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(c))
    me = bpy.data.meshes.new(nom); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(nom, me); scene.collection.objects.link(ob)
    slots(ob)
    for p in me.polygons: p.material_index = mat
    attr_face(ob, 'sorte', [sorte] * len(me.polygons))
    return ob

for sx in (-1, 1):
    zb = prof(C_BELT, -0.78)
    retro = boite('retro', (sx * (W0 + 0.075), -0.80, zb + 0.10), (0.16, 0.07, 0.10), M_CARRO, 0, 0.025, 2)
    if sx > 0:  # la portière ouverte emporte son rétroviseur
        retro.data.transform(R)
    PIECES_CARRO.append(retro)
    PIECES.append(boite('retro_miroir', (sx * (W0 + 0.075), -0.80 + 0.037, zb + 0.10), (0.14, 0.006, 0.085), M_PIECE, SORTES['miroir'], 0.005, 1))
    if sx > 0: PIECES[-1].data.transform(R)
    PIECES.append(boite('retro_bras', (sx * (W0 + 0.02), -0.80, zb + 0.07), (0.07, 0.04, 0.03), M_PIECE, SORTES['noir'], 0.008, 1))
    if sx > 0: PIECES[-1].data.transform(R)
    for ty in ((0.02,) if CAMION else (0.12, 0.80)):
        zp = prof(C_BELT, ty) - 0.085
        h = boite('poignee', (sx * (W0 - 0.005), ty, zp), (0.03, 0.15, 0.035), M_PIECE, SORTES['chrome'], 0.012, 2)
        if sx > 0 and ty < 0.3: h.data.transform(R)
        PIECES.append(h)

# ---------------------------------------------------------------- 7. roues
def roue(nom, cx, cy, cz, sx, a_plat=False, fondu=False):
    """pneu et jante par révolution d'un profil (r, x) ; sx : côté extérieur"""
    seg = 18
    pneu = [(0.235, -0.105), (0.285, -0.118), (0.33, -0.112), (0.352, -0.09), ((ROUE_R, -0.045)), (ROUE_R, 0.045),
            (0.352, 0.09), (0.33, 0.112), (0.285, 0.118), (0.235, 0.105)]
    jante = [(0.235, 0.105), (0.225, 0.11), (0.215, 0.095), (0.17, 0.085), (0.075, 0.075), (0.05, 0.085), (0.0, 0.085)]
    dedans = [(0.235, -0.105), (0.0, -0.06)]
    V, F, S, LP = [], [], [], []
    def revol(prof_, sorte):
        base = len(V); m = len(prof_)
        for k in range(seg):
            a = 2 * math.pi * k / seg
            for (r, x) in prof_:
                V.append((cx + sx * x, cy + r * math.cos(a), cz + r * math.sin(a))); LP.append((r, k / seg, x))
        for k in range(seg):
            for i in range(m - 1):
                a_ = base + k * m + i; b_ = base + ((k + 1) % seg) * m + i
                F.append((a_, b_, b_ + 1, a_ + 1)); S.append(sorte)
    if not fondu: revol(pneu, SORTES['pneu'])
    else: revol([(0.235, -0.09), (0.26, -0.07), (0.255, 0.07), (0.235, 0.09)], SORTES['pneu'])
    revol(jante, SORTES['jante'])
    revol(dedans, SORTES['dessous'])
    V = np.array(V)
    if a_plat:   # pneu à plat : le bas s'écrase sur le sol et gonfle sur les côtés
        for i in range(len(V)):
            if S and LP[i][0] > 0.24:
                dz = V[i][2]
                if dz < 0.07:
                    k = (0.07 - dz) / 0.07
                    V[i][2] = max(V[i][2], 0.0) + k * 0.03
                    V[i][0] += sx * np.sign(LP[i][2] + 1e-6) * 0.02 * k * (1 if LP[i][2] * sx > 0 else 1)
    if fondu:
        for i in range(len(V)): V[i][2] = max(V[i][2], 0.005)
    ob = objet(nom, V, F, M_PIECE)
    attr_face(ob, 'sorte', S)
    a = ob.data.attributes.new('lp', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.array(LP, np.float32).ravel())
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()
    for p in ob.data.polygons: p.use_smooth = True
    return ob

ROUES = []
for sy in (-1, 1):
    for sx in (-1, 1):
        plat = (sx < 0 and sy > 0) and not BRULEE
        cz = (0.24 if BRULEE else (ROUE_R - 0.07 if plat else ROUE_R))
        ROUES.append(roue('roue', sx * ROUE_X, sy * ROUE_Y, cz, sx, a_plat=plat, fondu=BRULEE))
PIECES += ROUES

# essieux et dessous
PIECES.append(boite('essieu', (0, -ROUE_Y, ROUE_R), (1.5, 0.08, 0.08), M_PIECE, SORTES['dessous'], 0, 0))
PIECES.append(boite('essieu', (0, ROUE_Y, ROUE_R), (1.5, 0.08, 0.08), M_PIECE, SORTES['dessous'], 0, 0))
PIECES.append(boite('echappement', (0.45, 0.6, 0.17), (0.07, 3.0, 0.07), M_PIECE, SORTES['dessous'], 0.02, 1))

# ---------------------------------------------------------------- 8. intérieur (habitacle sombre, sièges, tableau de bord)
Vi, Fi, _, tsi = caisse(echelle=0.93, zdec=-0.02, tmin=TW0 - 0.25, tmax=(TR0 + 0.02 if CAMION else TR1 - 0.15), pas=(2 if CAMION else 3))
ni = 2 * NB_SEC - 2
Vi = np.array(Vi)
Fi = [f[::-1] for f in Fi]   # normales vers l'intérieur
k0 = len(Vi)
for i0, sgn in ((0, 1), (len(tsi) - 1, -1)):
    c = Vi[i0 * ni:(i0 + 1) * ni].mean(0); Vi = np.vstack([Vi, c]); ic = len(Vi) - 1
    for j in range(ni):
        a = i0 * ni + j; b = i0 * ni + (j + 1) % ni
        Fi.append((a, b, ic) if sgn > 0 else (b, a, ic))
hab = objet('habitacle', Vi, Fi, M_PIECE)
attr_face(hab, 'sorte', [SORTES['tissu']] * len(hab.data.polygons))
PIECES.append(hab)
for sx in (-1, 1):
    DY, DZ = (-0.16, 0.12) if CAMION else (0.0, 0.0)
    PIECES.append(boite('siege', (sx * 0.38, -0.05 + DY, 0.52 + DZ), (0.50, 0.52, 0.16), M_PIECE, SORTES['tissu'], 0.05, 2))
    PIECES.append(boite('dossier', (sx * 0.38, 0.24 + DY, 0.88 + DZ), (0.50, 0.13, 0.62), M_PIECE, SORTES['tissu'], 0.05, 2,
                        rot=Matrix.Rotation(math.radians(-14), 3, 'X')))
    PIECES.append(boite('appuie_tete', (sx * 0.38, 0.33 + DY, 1.25 + DZ), (0.26, 0.10, 0.16), M_PIECE, SORTES['tissu'], 0.04, 1))
if not CAMION: PIECES.append(boite('banquette', (0, 0.80, 0.50), (1.40, 0.50, 0.16), M_PIECE, SORTES['tissu'], 0.05, 2))
if not CAMION: PIECES.append(boite('dossier_ar', (0, 1.08, 0.82), (1.40, 0.14, 0.52), M_PIECE, SORTES['tissu'], 0.05, 2,
                    rot=Matrix.Rotation(math.radians(-18), 3, 'X')))
PIECES.append(boite('tableau', (0, -0.68 - (0.05 if CAMION else 0), 0.86 + DZ), (1.55, 0.36, 0.20), M_PIECE, SORTES['tableau'], 0.06, 2))
# volant : tore bas
Vv, Fv = [], []
for i in range(14):
    a1 = 2 * math.pi * i / 14
    for j in range(5):
        a2 = 2 * math.pi * j / 5
        r = 0.17 + 0.018 * math.cos(a2)
        Vv.append((r * math.cos(a1), r * math.sin(a1), 0.018 * math.sin(a2)))
for i in range(14):
    for j in range(5):
        a_ = i * 5 + j; b_ = ((i + 1) % 14) * 5 + j; c_ = ((i + 1) % 14) * 5 + (j + 1) % 5; d_ = i * 5 + (j + 1) % 5
        Fv.append((a_, b_, c_, d_))
volo = objet('volant', Vv, Fv, M_PIECE)
volo.data.transform(Matrix.Translation((0.38, -0.52 - (0.05 if CAMION else 0), 1.0 + DZ)) @ Matrix.Rotation(math.radians(62), 4, 'X'))
attr_face(volo, 'sorte', [SORTES['tableau']] * len(volo.data.polygons))
PIECES.append(volo)

# ---------------------------------------------------------------- 9. vitres : séparées de la caisse, fêlures, vitres absentes
bm = bmesh.new(); bm.from_mesh(carro.data)
vit = [f for f in bm.faces if f.material_index == M_VITRE]
retirer = []
for f in vit:
    c = f.calc_center_median()
    if BRULEE: retirer.append(f); continue
    if c.x < -0.3 and TB1 < c.y < 1.06 and not CAMION: retirer.append(f)                   # vitre arrière droite absente
bmesh.ops.delete(bm, geom=retirer, context='FACES')
bm.to_mesh(carro.data); bm.free()
for ob in PIECES_CARRO + PIECES:
    for p in ob.data.polygons: p.use_smooth = True
# arêtes vives là où il faut (passages, bords des pièces conformées)
carro.data.shade_smooth()

note('pièces faites')

# ---------------------------------------------------------------- 10. regroupement par matériau et dépliage UV
def joindre(liste, nom):
    actif(liste[0])
    for o in liste[1:]: o.select_set(True)
    bpy.context.view_layer.objects.active = liste[0]
    bpy.ops.object.join()
    ob = bpy.context.active_object; ob.name = nom; ob.data.name = nom
    return ob

tout = joindre(PIECES_CARRO + PIECES, 'auto')
# position d'origine pour toutes les pièces sans p0 (garde_p0 refait sur les sommets sans valeur : on recalcule partout
# sauf la portière, marquée par sa rotation)
p0 = tout.data.attributes['p0']
co = np.empty(len(tout.data.vertices) * 3, np.float32); tout.data.vertices.foreach_get('co', co)
cur = np.empty(len(tout.data.vertices) * 3, np.float32); p0.data.foreach_get('vector', cur)
vide = np.all(np.abs(cur.reshape(-1, 3)) < 1e-9, axis=1)
cur = cur.reshape(-1, 3); cur[vide] = co.reshape(-1, 3)[vide]; p0.data.foreach_set('vector', cur.ravel())
note('auto : %d triangles avant triangulation' % sum(len(p.vertices) - 2 for p in tout.data.polygons))

# assiette : le coin du pneu à plat descend un peu
if not BRULEE:
    tout.data.transform(Matrix.Translation((0, 0, 0)) @ Matrix.Rotation(math.radians(-0.9), 4, 'Y') @ Matrix.Rotation(math.radians(0.7), 4, 'X'))
else:
    tout.data.transform(Matrix.Translation((0, 0, -0.10)))

# triangulation (budget clair) puis UV par matériau
bm = bmesh.new(); bm.from_mesh(tout.data)
bmesh.ops.triangulate(bm, faces=bm.faces)
bm.to_mesh(tout.data); bm.free()
NTRI = len(tout.data.polygons)
note('auto : %d triangles' % NTRI)

def uv_par_materiau(ob):
    """sépare par matériau, déplie chaque morceau dans tout le carré, puis rejoint"""
    actif(ob)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.separate(type='MATERIAL')
    bpy.ops.object.mode_set(mode='OBJECT')
    morceaux = list(bpy.context.selected_objects)
    for m in morceaux:
        actif(m)
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(52), island_margin=0.004, area_weight=0.0, scale_to_bounds=False)
        bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
        bpy.ops.object.mode_set(mode='OBJECT')
    return joindre(morceaux, ob.name)
tout = uv_par_materiau(tout)
note('UV faits')

# ---------------------------------------------------------------- 11. matériaux procéduraux (source de la cuisson)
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
    def add(self, *v):
        r = v[0]
        for x in v[1:]: r = self.m('ADD', r, x)
        return r
    def mul(self, *v):
        r = v[0]
        for x in v[1:]: r = self.m('MULTIPLY', r, x)
        return r
    def inv(self, a): return self.m('SUBTRACT', 1.0, a)
    def attr(self, nom, sortie='Fac'):
        nd = self.n.new('ShaderNodeAttribute'); nd.attribute_name = nom; return nd.outputs[sortie]
    def lisse(self, v, a, b):
        nd = self.n.new('ShaderNodeMapRange'); nd.interpolation_type = 'SMOOTHSTEP'; nd.clamp = True
        self._in(nd.inputs['Value'], v); nd.inputs['From Min'].default_value = a; nd.inputs['From Max'].default_value = b
        return nd.outputs['Result']
    def mix(self, f, a, b):
        nd = self.n.new('ShaderNodeMix'); nd.data_type = 'RGBA'; nd.clamp_factor = True
        self._in(nd.inputs[0], f); self._in(nd.inputs[6], a); self._in(nd.inputs[7], b)
        return nd.outputs[2]
    def mixf(self, f, a, b):
        return self.m('ADD', a, self.m('MULTIPLY', f, self.m('SUBTRACT', b, a)))
    def bruit(self, vec, echelle, detail=4.0, rug=0.6, sortie='Fac'):
        nd = self.n.new('ShaderNodeTexNoise'); self._in(nd.inputs['Vector'], vec)
        nd.inputs['Scale'].default_value = echelle; nd.inputs['Detail'].default_value = detail
        nd.inputs['Roughness'].default_value = rug
        return nd.outputs[sortie]
    def voronoi(self, vec, echelle, feature='DISTANCE_TO_EDGE', sortie='Distance'):
        nd = self.n.new('ShaderNodeTexVoronoi'); nd.feature = feature; self._in(nd.inputs['Vector'], vec)
        nd.inputs['Scale'].default_value = echelle
        return nd.outputs[sortie]
    def sep(self, v):
        nd = self.n.new('ShaderNodeSeparateXYZ'); self._in(nd.inputs[0], v); return nd.outputs[0], nd.outputs[1], nd.outputs[2]
    def vec(self, op, a, b=None, s=None):
        nd = self.n.new('ShaderNodeVectorMath'); nd.operation = op
        self._in(nd.inputs[0], a)
        if b is not None: self._in(nd.inputs[1], b)
        if s is not None: nd.inputs['Scale'].default_value = s
        return nd.outputs[0] if op not in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else nd.outputs['Value']
    def comb(self, x, y, z):
        nd = self.n.new('ShaderNodeCombineXYZ'); self._in(nd.inputs[0], x); self._in(nd.inputs[1], y); self._in(nd.inputs[2], z)
        return nd.outputs[0]
    def egal(self, v, k): return self.inv(self.lisse(self.m('ABSOLUTE', self.m('SUBTRACT', v, k)), 0.3, 0.45))
    def ligne(self, v, centre, demi):
        return self.inv(self.lisse(self.m('ABSOLUTE', self.m('SUBTRACT', v, centre)), demi * 0.5, demi))
    def entre(self, v, a, b, doux=0.01):
        return self.mul(self.lisse(v, a - doux, a + doux), self.inv(self.lisse(v, b - doux, b + doux)))

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple([(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c] + [1.0])

SRC = {}
def finir_source(N, mat, col, rg, mt, h, alpha=None, bump_force=1.0):
    bump = N.n.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0; bump.inputs['Strength'].default_value = bump_force
    N._in(bump.inputs['Height'], h)
    bsdf = N.n.new('ShaderNodeBsdfPrincipled'); N.l.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    N._in(bsdf.inputs['Base Color'], col); N._in(bsdf.inputs['Roughness'], rg); N._in(bsdf.inputs['Metallic'], mt)
    if alpha is not None: N._in(bsdf.inputs['Alpha'], alpha)
    emis = N.n.new('ShaderNodeEmission'); out = N.n.new('ShaderNodeOutputMaterial')
    N.l.new(bsdf.outputs[0], out.inputs['Surface'])
    SRC[mat.name] = dict(N=N, col=col, rg=rg, mt=mt, alpha=alpha, bsdf=bsdf, emis=emis, out=out)

def mat_carrosserie(mat):
    N = Noeuds(mat)
    P = N.attr('p0', 'Vector'); X, Y, Z = N.sep(P)
    geo = N.n.new('ShaderNodeNewGeometry'); _, _, Nz = N.sep(geo.outputs['True Normal'])
    AX = N.m('ABSOLUTE', X)
    nb = N.bruit(P, 1.3, 5, 0.6); nm = N.bruit(P, 5.5, 6, 0.6); nf = N.bruit(P, 30, 4, 0.6); npit = N.bruit(P, 140, 2, 0.5)
    nm2 = N.bruit(N.vec('ADD', P, (3.1, 1.7, 0.4)), 9.0, 6, 0.65)
    bas = N.inv(N.lisse(Z, 0.28, 0.62))
    arcs = N.add(*[N.inv(N.lisse(N.m('ABSOLUTE', N.m('SUBTRACT', N.vec('LENGTH', N.vec('SUBTRACT', N.comb(0, Y, Z), (0, sy * ROUE_Y, PNEU_Z + 0.02))), ARC_R)), 0.0, 0.09)) for sy in (-1, 1)])
    # joints des panneaux (portières, capot, coffre)
    cote = N.mul(N.lisse(AX, 0.70, 0.80), N.entre(Z, 0.30, prof(C_BELT, 0) + 0.01))
    jp = N.add(*[N.ligne(Y, c, 0.0045) for c in ((TW0 - 0.01, TB0 + 0.005, 0.50) if CAMION else (-0.93, TB0 + 0.005, TB1 - 0.005, TD2))])
    jp = N.mul(jp, cote)
    dessus = N.lisse(Nz, 0.45, 0.7)
    capot = N.add(N.mul(N.ligne(Y, TW0 - 0.04, 0.0045), N.lisse(Z, 0.8, 0.85), N.inv(N.lisse(AX, 0.74, 0.76))),
                  N.mul(N.ligne(AX, 0.75, 0.0045), N.inv(N.lisse(Y, TW0 - 0.05, TW0 - 0.03)), dessus),
                  N.mul(N.ligne(Y, TR1 + 0.03, 0.0045), N.lisse(Z, 0.9, 0.95), N.inv(N.lisse(AX, 0.74, 0.76))),
                  N.mul(N.ligne(AX, 0.75, 0.0045), N.lisse(Y, TR1 + 0.02, TR1 + 0.04), dessus))
    bas_porte = N.mul(N.ligne(Z, 0.33, 0.004), N.entre(Y, -0.93, TD2), N.lisse(AX, 0.7, 0.8))
    joint = N.m('MINIMUM', N.add(jp, capot, bas_porte), 1.0)
    # rouille : par le bas, autour des passages, le long des joints, et des plaques au hasard
    r = N.add(N.mul(nm, 0.75), N.mul(nb, 0.55), N.mul(bas, 0.42), N.mul(arcs, 0.45), N.mul(joint, 0.25), N.mul(dessus, 0.06), -1.05)
    if BRULEE: r = N.add(r, 0.35)
    rouille = N.lisse(r, 0.0, 0.06)
    rouille_bord = N.mul(N.lisse(r, -0.05, 0.0), N.inv(rouille))   # auréole brune sous la peinture
    # éclats de peinture (apprêt et métal nu)
    ec = N.add(N.mul(nm2, 0.9), N.mul(nf, 0.35), N.mul(arcs, 0.1), -0.80)
    eclat = N.mul(N.lisse(ec, 0.0, 0.02), N.inv(rouille))
    nu = N.mul(N.lisse(ec, 0.05, 0.07), eclat)
    # poussière sur le dessus, coulures sous les vitres, boue en bas
    pous = N.mul(dessus, N.add(0.35, N.mul(nb, 0.65)))
    coul = N.mul(N.lisse(N.bruit(N.vec('MULTIPLY', P, (14, 14, 0.8)), 1.0, 3, 0.5), 0.5, 0.75), N.entre(Z, 0.35, 0.92), N.lisse(AX, 0.6, 0.8))
    boue = N.mul(N.lisse(N.add(bas, N.mul(nm, 0.6), N.mul(arcs, 0.3)), 0.75, 1.05), N.lisse(AX, 0.5, 0.8))
    dessous = N.inv(N.lisse(Nz, -0.6, -0.35))
    c_peint = N.mix(N.lisse(nb, 0.3, 0.8), srgb('#b4b4b0'), srgb('#c4c4bf'))
    c_peint = N.mix(N.mul(dessus, 0.5), c_peint, srgb('#d0d0ca'))                         # peinture farinée au soleil
    c_rouille = N.mix(N.lisse(nf, 0.35, 0.65), srgb('#4a2312'), srgb('#7e3d18'))
    c_rouille = N.mix(N.lisse(npit, 0.55, 0.7), c_rouille, srgb('#2c170c'))
    col = N.mix(N.mul(rouille_bord, 0.55), c_peint, srgb('#8a6a4a'))
    col = N.mix(eclat, col, srgb('#6e6a62'))
    col = N.mix(nu, col, srgb('#8c8b88'))
    col = N.mix(rouille, col, c_rouille)
    col = N.mix(N.mul(coul, 0.35), col, srgb('#6a6050'))
    col = N.mix(N.mul(pous, 0.4), col, srgb('#a49c8e'))
    col = N.mix(N.mul(boue, 0.85), col, srgb('#4d4234'))
    col = N.mix(N.mul(joint, 0.85), col, srgb('#141210'))
    col = N.mix(dessous, col, srgb('#24211d'))
    if BRULEE:
        suie = N.lisse(N.add(N.mul(nb, 0.6), N.mul(nm, 0.5), N.mul(N.lisse(Z, 0.4, 1.2), 0.5), -0.55), 0.0, 0.25)
        c_ch = N.mix(N.lisse(nm, 0.3, 0.7), srgb('#0f0e0d'), srgb('#24211e'))
        c_cendre = N.mix(nf, srgb('#3e3b38'), srgb('#5a5651'))
        col = N.mix(N.mul(N.lisse(N.add(nm2, N.mul(nf, 0.3), -0.70), 0.0, 0.08), N.lisse(Nz, 0.2, 0.6)), c_ch, c_cendre)   # cendre sur le dessus
        chaleur = N.mul(N.lisse(N.add(N.mul(nb, 1.0), N.mul(nm, 0.15), N.mul(N.lisse(Z, 0.7, 1.3), 0.35), -0.95), 0.0, 0.25), N.inv(suie))
        col = N.mix(N.mul(chaleur, 0.75), col, N.mix(N.lisse(nf, 0.3, 0.7), srgb('#2e180c'), srgb('#553018')))      # tôle rouillée par la chaleur
        col = N.mix(N.mul(rouille, 0.25), col, c_rouille)
        col = N.mix(N.mul(bas, N.lisse(nm, 0.55, 0.7), 0.6), col, srgb('#34322f'))          # restes de peinture en bas
        col = N.mix(N.mul(joint, 0.6), col, srgb('#050505'))
    rg = N.add(0.38, N.mul(nb, 0.12))
    rg = N.mixf(eclat, rg, 0.75); rg = N.mixf(nu, rg, 0.42); rg = N.mixf(rouille, rg, N.add(0.82, N.mul(npit, 0.15)))
    rg = N.mixf(N.m('MAXIMUM', N.mul(pous, 0.8), boue), rg, 0.9); rg = N.mixf(dessous, rg, 0.9)
    mt = N.add(0.18, 0.0)
    mt = N.mixf(eclat, mt, 0.0); mt = N.mixf(nu, mt, 0.85); mt = N.mixf(rouille, mt, 0.0); mt = N.mixf(N.m('MAXIMUM', pous, boue), mt, 0.0)
    if BRULEE:
        rg = N.add(0.78, N.mul(nf, 0.18)); mt = N.mul(N.lisse(nm2, 0.6, 0.7), 0.5)
    h = N.add(N.mul(rouille, N.add(0.0006, N.mul(npit, 0.0016))), N.mul(joint, -0.0035), N.mul(eclat, -0.00025),
              N.mul(N.bruit(P, 60, 3, 0.5), 0.00012))
    if BRULEE: h = N.add(h, N.mul(N.bruit(P, 25, 4, 0.7), 0.0012))
    finir_source(N, mat, col, rg, mt, h)

def mat_pieces(mat):
    N = Noeuds(mat)
    P = N.attr('p0', 'Vector'); X, Y, Z = N.sep(P)
    S = N.attr('sorte'); LP = N.attr('lp', 'Vector'); Lr, La, Lx = N.sep(LP)
    geo = N.n.new('ShaderNodeNewGeometry'); _, _, Nz = N.sep(geo.outputs['True Normal'])
    nb = N.bruit(P, 2.0, 5, 0.6); nm = N.bruit(P, 9, 5, 0.6); nf = N.bruit(P, 60, 3, 0.5)
    e = {k: N.egal(S, v) for k, v in SORTES.items()}
    # pneu : bande de roulement en blocs, flancs lisses avec des anneaux, poussière en bas
    bande = N.mul(N.lisse(Lr, 0.335, 0.345), N.inv(N.lisse(N.m('ABSOLUTE', Lx), 0.08, 0.095)))
    blocs = N.m('GREATER_THAN', N.mul(N.m('SINE', N.mul(La, 2 * math.pi * 44)), N.m('SINE', N.add(N.mul(Lx, 60), N.mul(N.m('SINE', N.mul(La, 2 * math.pi * 44)), 0.8)))), 0.0)
    rainure = N.mul(bande, N.inv(blocs))
    anneau = N.mul(N.ligne(Lr, 0.30, 0.004), N.inv(bande))
    c_pneu = N.mix(N.mul(N.lisse(N.add(nb, N.inv(N.lisse(Z, 0.05, 0.4))), 0.8, 1.3), 0.7), srgb('#1b1b1a'), srgb('#5e564a'))
    c_pneu = N.mix(N.mul(rainure, 0.6), c_pneu, srgb('#0b0b0b'))
    # jante : 5 ouvertures, écrous, poussière de frein
    trous = N.mul(N.lisse(N.m('SINE', N.mul(La, 2 * math.pi * 5)), 0.35, 0.5), N.entre(Lr, 0.09, 0.165, 0.008))
    ecrous = N.mul(N.lisse(N.m('SINE', N.add(N.mul(La, 2 * math.pi * 5), math.pi)), 0.9, 0.97), N.entre(Lr, 0.045, 0.06, 0.003))
    c_jante = N.mix(N.lisse(N.add(N.mul(nm, 0.7), N.mul(N.lisse(Lr, 0.17, 0.23), 0.5)), 0.5, 0.85), srgb('#8f8f8c'), srgb('#5a3a22'))
    c_jante = N.mix(trous, c_jante, srgb('#060606')); c_jante = N.mix(ecrous, c_jante, srgb('#b0aea8'))
    # calandre à lattes avec contour chrome
    Lu, Lw = Lr, La
    lattes = N.lisse(N.m('SINE', N.mul(Lw, 2 * math.pi * 6)), -0.2, 0.3)
    contour = N.inv(N.mul(N.entre(Lu, 0.04, 0.96, 0.01), N.entre(Lw, 0.08, 0.92, 0.02)))
    c_cal = N.mix(lattes, srgb('#060606'), srgb('#2a2a2a')); c_cal = N.mix(contour, c_cal, srgb('#9a9890'))
    # plaque : fond pâle, bord, « caractères » en blocs (aucun texte réel)
    cell = N.m('FLOOR', N.mul(Lu, 7)); fu = N.m('FRACT', N.mul(Lu, 7))
    trait = N.bruit(N.comb(N.add(cell, 0.13), N.m('FLOOR', N.mul(Lw, 5)), N.m('FLOOR', N.mul(fu, 3))), 1.0, 1, 0.5)
    car = N.mul(N.m('GREATER_THAN', trait, 0.5), N.entre(Lu, 0.12, 0.88, 0.002), N.entre(Lw, 0.25, 0.75, 0.002), N.entre(fu, 0.12, 0.88, 0.002))
    c_pl = N.mix(car, srgb('#d6d0b4'), srgb('#1f2b52')); c_pl = N.mix(N.inv(N.mul(N.entre(Lu, 0.03, 0.97, 0.004), N.entre(Lw, 0.08, 0.92, 0.01))), c_pl, srgb('#2a2a2a'))
    c_pl = N.mix(N.mul(N.lisse(nm, 0.55, 0.8), 0.8), c_pl, srgb('#6a4a2a'))
    c_tissu = N.mix(N.lisse(nm, 0.3, 0.8), srgb('#2e2b27'), srgb('#4a4339'))
    c_tissu = N.mix(N.mul(N.lisse(nb, 0.6, 0.72), 0.8), c_tissu, srgb('#1c1712'))           # taches
    c_noir = N.mix(N.lisse(nb, 0.3, 0.8), srgb('#121212'), srgb('#2d2c2a'))
    c_tab = N.mix(nm, srgb('#1e1d1b'), srgb('#2c2a27'))
    c_chrome = N.mix(N.lisse(N.add(nm, N.mul(nf, 0.4)), 0.75, 0.9), srgb('#c2c2be'), srgb('#5a3418'))
    c_dessous = N.mix(N.lisse(nm, 0.4, 0.7), srgb('#1f1c19'), srgb('#4a2a16'))
    c_miroir = srgb('#7f8b94')
    col = c_noir
    for k, c in (('pneu', c_pneu), ('jante', c_jante), ('chrome', c_chrome), ('tissu', c_tissu), ('tableau', c_tab),
                 ('plaque', c_pl), ('calandre', c_cal), ('dessous', c_dessous), ('miroir', c_miroir)):
        col = N.mix(e[k], col, c)
    pous = N.mul(N.lisse(Nz, 0.5, 0.8), N.add(0.3, N.mul(nb, 0.5)), N.inv(e['tissu']), N.inv(e['tableau']))
    col = N.mix(N.mul(pous, 0.5), col, srgb('#8a7e6a'))
    rg = N.add(0.72, N.mul(nm, 0.1))
    for k, v in (('pneu', 0.9), ('jante', 0.48), ('chrome', 0.22), ('tissu', 0.97), ('tableau', 0.62), ('plaque', 0.55),
                 ('calandre', 0.55), ('dessous', 0.88), ('miroir', 0.06)):
        rg = N.mixf(e[k], rg, v)
    rg = N.mixf(pous, rg, 0.92)
    mt = N.add(N.mul(e['jante'], N.inv(trous), 0.85), N.mul(e['chrome'], 1.0), N.mul(e['miroir'], 1.0), N.mul(e['calandre'], contour, 0.9))
    h = N.add(N.mul(e['pneu'], N.add(N.mul(rainure, -0.004), N.mul(anneau, 0.0008))), N.mul(e['jante'], N.add(N.mul(trous, -0.006), N.mul(ecrous, 0.003))),
              N.mul(e['calandre'], N.mul(lattes, 0.004)), N.mul(e['plaque'], N.mul(car, 0.0012)), N.mul(e['tissu'], N.mul(nf, 0.0015)),
              N.mul(N.bruit(P, 40, 3, 0.5), 0.0002))
    if BRULEE:
        cendre = N.mul(N.lisse(N.add(nm, N.mul(nf, 0.4), -0.72), 0.0, 0.15), 0.4)
        col = N.mix(N.mul(N.inv(e['jante']), N.lisse(nb, 0.3, 0.8)), srgb('#0b0a0a'), srgb('#24211f'))
        col = N.mix(N.mul(cendre, N.inv(e['jante'])), col, srgb('#4a4744'))
        col = N.mix(e['jante'], col, N.mix(nm, srgb('#3a2214'), srgb('#5e3a22')))
        rg = N.add(0.85, N.mul(nf, 0.1)); mt = N.mul(e['jante'], 0.3)
    finir_source(N, mat, col, rg, mt, h)

def mat_vitres(mat):
    N = Noeuds(mat)
    P = N.attr('p0', 'Vector'); X, Y, Z = N.sep(P)
    nb = N.bruit(P, 2.5, 5, 0.6); nm = N.bruit(P, 12, 4, 0.6)
    fel = 0.0
    for c, ray in (((0.30, -0.55, 1.22), 0.38), ((-0.25, 1.15, 1.30), 0.30), ((0.85, 0.65, 1.15), 0.25)):
        d = N.vec('DISTANCE', P, c)
        zone_ = N.inv(N.lisse(d, ray * 0.3, ray))
        rel = N.vec('SUBTRACT', P, c)
        rx, ry, rz = N.sep(rel)
        angle = N.m('ARCTAN2', rz, N.add(rx, ry))
        rayons = N.lisse(N.m('ABSOLUTE', N.m('SINE', N.add(N.mul(angle, 11), N.mul(N.bruit(P, 6, 2, 0.5), 3)))), 0.96, 0.995)
        cellules = N.inv(N.lisse(N.voronoi(N.vec('MULTIPLY', P, (1, 1, 1)), 18), 0.0, 0.03))
        anneau = N.inv(N.lisse(d, 0.0, 0.05))
        f = N.mul(zone_, N.m('MAXIMUM', rayons, N.mul(cellules, N.inv(N.lisse(d, 0.0, ray * 0.55)))))
        fel = N.m('MAXIMUM', fel, N.m('MAXIMUM', f, anneau)) if not isinstance(fel, float) else N.m('MAXIMUM', f, anneau)
    sale = N.mul(N.lisse(N.add(N.mul(nb, 0.8), N.mul(nm, 0.3), N.mul(N.inv(N.lisse(Z, 0.95, 1.25)), 0.35), -0.75), 0.0, 0.4), 0.7)
    col = N.mix(sale, srgb('#0d1214'), srgb('#6a6455'))
    col = N.mix(fel, col, srgb('#c8ccc8'))
    alpha = N.m('MINIMUM', N.add(0.32, N.mul(sale, 0.55), N.mul(fel, 0.6)), 1.0)
    rg = N.add(0.05, N.mul(sale, 0.6), N.mul(fel, 0.3))
    finir_source(N, mat, col, rg, 0.0, N.mul(fel, -0.0004), alpha=alpha)

def mat_phares(mat):
    N = Noeuds(mat)
    P = N.attr('p0', 'Vector'); X, Y, Z = N.sep(P)
    LP = N.attr('lp', 'Vector'); U, Wv, Rb = N.sep(LP)
    nm = N.bruit(P, 14, 4, 0.6); nb = N.bruit(P, 3, 4, 0.6)
    arriere = N.lisse(Y, -0.1, 0.1)
    # phare : deux réflecteurs ronds sous la glace
    du1 = N.mul(N.m('SUBTRACT', U, 0.27), 2.67); du2 = N.mul(N.m('SUBTRACT', U, 0.73), 2.67); dw = N.m('SUBTRACT', Wv, 0.5)
    r1 = N.vec('LENGTH', N.comb(du1, dw, 0)); r2 = N.vec('LENGTH', N.comb(du2, dw, 0))
    r = N.m('MINIMUM', r1, r2)
    refl = N.inv(N.lisse(r, 0.36, 0.40))
    ampoule = N.inv(N.lisse(r, 0.05, 0.09))
    c_av = N.mix(refl, srgb('#2a2a28'), N.mix(N.lisse(r, 0.1, 0.36), srgb('#e8e6dc'), srgb('#a8a8a2')))
    c_av = N.mix(ampoule, c_av, srgb('#fff4dc'))
    c_av = N.mix(N.mul(N.lisse(nb, 0.5, 0.8), 0.6), c_av, srgb('#b0a070'))                 # glace jaunie
    # feu : rouge à côtes, clignotant orange vers l'intérieur, recul blanc
    cotes = N.lisse(N.m('SINE', N.mul(Wv, 2 * math.pi * 5)), -0.3, 0.6)
    ext = N.lisse(N.m('ABSOLUTE', X), 0.58, 0.60)
    c_ar = N.mix(cotes, srgb('#4a0606'), srgb('#9a1410'))
    c_ar = N.mix(N.inv(ext), c_ar, N.mix(cotes, srgb('#8a4a08'), srgb('#d07a12')))
    c_ar = N.mix(N.mul(N.inv(N.lisse(N.m('ABSOLUTE', X), 0.50, 0.52)), 1.0), c_ar, srgb('#d8d6d0'))
    col = N.mix(arriere, c_av, c_ar)
    col = N.mix(N.lisse(Rb, 0.5, 0.6), col, srgb('#1a1a1a'))                                  # rebord
    # fêlure d'un phare
    fel = N.mul(N.inv(N.lisse(N.voronoi(P, 40), 0.0, 0.025)), N.inv(N.lisse(N.vec('DISTANCE', P, (-0.62, -2.15, 0.73)), 0.03, 0.12)))
    col = N.mix(fel, col, srgb('#e0e0e0'))
    sale = N.lisse(N.add(nm, nb, -1.05), 0.0, 0.3)
    col = N.mix(N.mul(sale, 0.7), col, srgb('#6a6050'))
    if BRULEE:
        col = N.mix(N.lisse(nm, 0.3, 0.7), srgb('#0c0b0a'), srgb('#2a2724'))
    rg = N.add(0.12, N.mul(sale, 0.6), N.mul(fel, 0.3))
    mt = N.mul(refl, N.inv(arriere), 0.0)
    finir_source(N, mat, col, rg, mt, N.add(N.mul(cotes, arriere, 0.0008), N.mul(fel, -0.0005)))

mat_carrosserie(MATS[0]); mat_vitres(MATS[1]); mat_pieces(MATS[2]); mat_phares(MATS[3])
note('matériaux procéduraux')

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1
scene.world = bpy.data.worlds.new('monde')

# ---------------------------------------------------------------- 12. cuisson
IMGS = {}
def image(nom, taille, couleur, alpha=False):
    im = bpy.data.images.new(nom, taille, taille, alpha=alpha)
    im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
    return im

def cuire_tout():
    passes = ('col', 'rg', 'mt', 'alpha', 'NORMAL', 'AO')
    for mat, t in zip(MATS, (TEX['carrosserie'], TEX['vitres'], TEX['pieces'], TEX['phares'])):
        IMGS[mat.name] = {p: image('%s_%s' % (mat.name, p), t, p == 'col') for p in passes}
        IMGS[mat.name]['_nodes'] = {}
        N = SRC[mat.name]['N']
        for p in passes:
            nd = N.n.new('ShaderNodeTexImage'); nd.image = IMGS[mat.name][p]; IMGS[mat.name]['_nodes'][p] = nd
    actif(tout)
    for p in passes:
        typ = 'EMIT' if p in ('col', 'rg', 'mt', 'alpha') else p
        for mat in MATS:
            s = SRC[mat.name]; N = s['N']
            if typ == 'EMIT':
                v = s[p] if s.get(p) is not None else (1.0 if p == 'alpha' else 0.0)
                if isinstance(v, float): s['emis'].inputs['Color'].default_value = (v, v, v, 1)
                else:
                    for l in list(s['emis'].inputs['Color'].links): N.l.remove(l)
                    N.l.new(v, s['emis'].inputs['Color'])
                N.l.new(s['emis'].outputs[0], s['out'].inputs['Surface'])
            else:
                N.l.new(s['bsdf'].outputs[0], s['out'].inputs['Surface'])
            N.n.active = IMGS[mat.name]['_nodes'][p]
            for nd in IMGS[mat.name]['_nodes'].values(): nd.select = False
            IMGS[mat.name]['_nodes'][p].select = True
        scene.cycles.samples = 1 if typ == 'EMIT' else (2 if typ == 'NORMAL' else 6)
        kw = dict(type=typ, margin=8, use_clear=True)
        if typ == 'NORMAL': kw['normal_space'] = 'TANGENT'
        if typ == 'AO': scene.world.light_settings.distance = 0.35
        bpy.ops.object.bake(**kw)
        note('cuisson', p)

def pixels(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a); return a.reshape(-1, 4)

def materiaux_du_jeu():
    """remplace chaque matériau procédural par un matériau à images (couleur, ORM, normales)"""
    for mat in MATS:
        I = IMGS[mat.name]; t = I['col'].size[0]
        col = pixels(I['col']); ao = pixels(I['AO'])[:, 0]
        k = 0.42 + 0.58 * ao if mat.name.startswith(('pieces', 'carrosserie')) else np.ones_like(ao)
        col[:, :3] *= k[:, None]
        verre = mat.name == 'vitres'
        if verre: col[:, 3] = pixels(I['alpha'])[:, 0]
        else: col[:, 3] = 1.0
        imc = image('%s_couleur' % mat.name, t, True, alpha=verre); imc.pixels.foreach_set(col.ravel())
        orm = np.ones_like(col); orm[:, 0] = 1.0; orm[:, 1] = pixels(I['rg'])[:, 0]; orm[:, 2] = pixels(I['mt'])[:, 0]
        imo = image('%s_orm' % mat.name, t, False); imo.pixels.foreach_set(orm.ravel())
        imn = I['NORMAL']; imn.name = '%s_normales' % mat.name
        for im, fmt in ((imc, 'PNG' if verre else 'JPEG'), (imo, 'JPEG'), (imn, 'JPEG')):
            im.file_format = fmt; im.pack()
        G = Noeuds(mat)
        pb = G.n.new('ShaderNodeBsdfPrincipled'); out = G.n.new('ShaderNodeOutputMaterial'); G.l.new(pb.outputs[0], out.inputs['Surface'])
        tc = G.n.new('ShaderNodeTexImage'); tc.image = imc; G.l.new(tc.outputs['Color'], pb.inputs['Base Color'])
        if verre:
            G.l.new(tc.outputs['Alpha'], pb.inputs['Alpha'])
            try: mat.surface_render_method = 'BLENDED'
            except Exception: pass
        to = G.n.new('ShaderNodeTexImage'); to.image = imo
        sp = G.n.new('ShaderNodeSeparateColor'); G.l.new(to.outputs['Color'], sp.inputs[0])
        G.l.new(sp.outputs[1], pb.inputs['Roughness']); G.l.new(sp.outputs[2], pb.inputs['Metallic'])
        tn = G.n.new('ShaderNodeTexImage'); tn.image = imn
        nm = G.n.new('ShaderNodeNormalMap'); G.l.new(tn.outputs['Color'], nm.inputs['Color']); G.l.new(nm.outputs[0], pb.inputs['Normal'])
        if APERCUS:
            os.makedirs(APERCUS, exist_ok=True)
            for im, nom in ((imc, 'couleur'), (imo, 'orm'), (imn, 'normales')):
                im.save(filepath=os.path.join(APERCUS, 'tex-%s%s-%s.png' % ('brulee-' if BRULEE else '', mat.name, nom)))
        for p in ('col', 'rg', 'mt', 'alpha', 'AO'):
            bpy.data.images.remove(I[p])

if not FORME:
    cuire_tout()
    materiaux_du_jeu()
    note('textures cuites')
else:
    for mat in MATS:
        if mat.name == 'vitres':
            try: mat.surface_render_method = 'BLENDED'
            except Exception: pass

# ---------------------------------------------------------------- 13. niveau éloigné et export
loin = tout.copy(); loin.data = tout.data.copy(); loin.name = 'auto_loin'; loin.data.name = 'auto_loin'
scene.collection.objects.link(loin)
actif(loin)
# l'intérieur et les petites pièces ne se voient pas de loin : on les retire avant de décimer
bm = bmesh.new(); bm.from_mesh(loin.data)
sl = bm.faces.layers.float.get('sorte')
P0 = bm.verts.layers.float_vector.get('p0')
retire = []
for f in bm.faces:
    s = round(f[sl]) if sl else 0
    if f.material_index == M_PIECE and s in (SORTES['tissu'], SORTES['tableau'], SORTES['miroir']): retire.append(f)
bmesh.ops.delete(bm, geom=retire, context='FACES')
bm.to_mesh(loin.data); bm.free()
mod = loin.modifiers.new('deci', 'DECIMATE'); mod.ratio = min(1.0, TRIS_LOIN / max(1, len(loin.data.polygons)))
mod.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier='deci')
loin.location.x = 0
note('niveau éloigné : %d triangles' % len(loin.data.polygons))

# les attributs de calcul ne vont pas dans le GLB
for ob in ((tout, loin) if not FORME else ()):
    for nom in ('sorte', 'rangee', 'cote', 'p0', 'lp'):
        a = ob.data.attributes.get(nom)
        if a: ob.data.attributes.remove(a)

if not FORME:
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    for o in list(bpy.context.selected_objects): o.select_set(False)
    tout.select_set(True); loin.select_set(True); bpy.context.view_layer.objects.active = tout
    bpy.ops.export_scene.gltf(filepath=SORTIE, export_format='GLB', use_selection=True,
                              export_image_format='JPEG', export_jpeg_quality=88, export_image_quality=88,
                              export_yup=True, export_apply=False, export_attributes=False)
    note('GLB écrit : %s (%.2f Mo), %d + %d triangles' % (SORTIE, os.path.getsize(SORTIE) / 1e6, len(tout.data.polygons), len(loin.data.polygons)))
loin.hide_render = True

# ---------------------------------------------------------------- 14. aperçus Cycles
if APERCUS:
    os.makedirs(APERCUS, exist_ok=True)
    w = scene.world; w.use_nodes = True
    bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground')
    sky = w.node_tree.nodes.new('ShaderNodeTexGradient') if False else None
    bg.inputs[0].default_value = (0.32, 0.36, 0.42, 1); bg.inputs[1].default_value = 0.55
    if not w.node_tree.nodes.get('World Output'):
        wo = w.node_tree.nodes.new('ShaderNodeOutputWorld'); w.node_tree.links.new(bg.outputs[0], wo.inputs[0])
    sd = bpy.data.lights.new('soleil', 'SUN'); sd.energy = 2.2; sd.color = (1.0, 0.82, 0.62); sd.angle = math.radians(3)
    so = bpy.data.objects.new('soleil', sd); scene.collection.objects.link(so); so.rotation_euler = (math.radians(58), 0, math.radians(-35))
    ld = bpy.data.lights.new('rempl', 'AREA'); ld.energy = 400; ld.size = 6; ld.color = (0.75, 0.85, 1.0)
    lo = bpy.data.objects.new('rempl', ld); scene.collection.objects.link(lo); lo.location = (-5, -4, 5)
    lo.rotation_euler = (Vector((0, 0, 0.5)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
    # sol d'asphalte
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    sol = bpy.context.active_object
    ms = bpy.data.materials.new('asphalte'); Ns = Noeuds(ms)
    pb = Ns.n.new('ShaderNodeBsdfPrincipled'); out = Ns.n.new('ShaderNodeOutputMaterial'); Ns.l.new(pb.outputs[0], out.inputs['Surface'])
    tc = Ns.n.new('ShaderNodeTexCoord')
    nz = Ns.bruit(tc.outputs['Object'], 3.0, 6, 0.7)
    Ns.l.new(Ns.mix(nz, srgb('#2a2a2a'), srgb('#3c3a37')), pb.inputs['Base Color']); pb.inputs['Roughness'].default_value = 0.85
    sol.data.materials.append(ms)
    cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    scene.cycles.samples = 24
    try: scene.cycles.use_denoising = True
    except Exception: pass
    scene.view_settings.view_transform = 'AgX'
    pre = ('brulee-' if BRULEE else '') + ('forme-' if FORME else '')
    def rendre(nom, pos, cible, focale):
        cam.location = pos; cam_d.lens = focale
        cam.rotation_euler = (Vector(cible) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(APERCUS, pre + nom + '.png')
        bpy.ops.render.render(write_still=True)
        note('aperçu', nom)
    VUES = [('avant', (4.2, -5.6, 1.7), (0, -0.1, 0.65), 40),
            ('arriere', (-4.0, 5.4, 2.0), (0, 0.1, 0.65), 40),
            ('cote', (-7.5, 0.0, 1.0), (0, 0, 0.7), 40),
            ('dessus', (0.0, -0.3, 9.0), (0, 0, 0), 32),
            ('detail', (2.6, -2.4, 1.3), (0.9, -0.5, 0.75), 35),
            ('roue', (-2.1, 2.9, 0.7), (-0.85, 1.4, 0.35), 45)]
    only = os.environ.get('VUES')
    for v in VUES:
        if only and v[0] not in only.split(','): continue
        rendre(*v)
note('fini')
