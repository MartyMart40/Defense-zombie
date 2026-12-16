# Main droite gantée pour Dernier toit, bâtie par script avec Blender (module bpy).
# Lancer :  <python avec bpy> outils/blender/main-gantee.py [--sans-apercus] [--apercus DOSSIER]
# Écrit modeles/main-gantee.glb (maillage, squelette, poids, textures, 2 animations).
# Méthode : champ de distance (SDF) en numpy, surface par marching cubes (scikit-image),
# maillage fin pour la cuisson, maillage léger décimé pour le jeu, textures cuites avec Cycles.
# Toutes les mesures sont en millimètres jusqu'à la conversion finale en mètres.
# Repère Blender : +Y vers le bout des doigts, +Z dos de la main, -X côté pouce (main droite, paume en bas).
import sys, os, time, math
import numpy as np
import bpy, bmesh
from mathutils import Matrix, Vector, Quaternion
from skimage.measure import marching_cubes

T0 = time.time()
ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.normpath(os.path.join(ICI, '..', '..'))
SORTIE = os.path.join(DEPOT, 'modeles', 'main-gantee.glb')
ARGS = sys.argv[1:]
APERCUS = None if '--sans-apercus' in ARGS else (
    ARGS[ARGS.index('--apercus') + 1] if '--apercus' in ARGS else os.path.join(DEPOT, 'modeles', 'apercus'))
VOXEL = 0.7          # mm, maillage fin
TRIS_JEU = 16000     # triangles visés pour le maillage du jeu
TEX = 1024
R_POIGNEE = 17.5     # poignée de 3,5 cm de diamètre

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

def rcone(P, a, b, up, ra, rb, zf):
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

def ellip(P, c, r):
    q = (P - np.asarray(c, np.float32)) / np.asarray(r, np.float32)
    k0 = np.linalg.norm(q, axis=1)
    k1 = np.linalg.norm(q / np.asarray(r, np.float32), axis=1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)

def rbox(P, c, h, r):
    q = np.abs(P - np.asarray(c, np.float32)) - (np.asarray(h, np.float32) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r

def slab(v, lo, hi):
    return np.maximum(lo - v, v - hi)

# ---------------------------------------------------------------- squelette au repos (mm)
# Mesures d'une main d'homme adulte, gant compris (rayons = demi-largeur du doigt ganté).
DOIGTS = [
    dict(nom='index',       mcp=(-28, 92, 2), ecart=-6, L=(40, 24, 21), r=(10.9, 10.1, 9.2, 8.6)),
    dict(nom='majeur',      mcp=(-8, 96, 3),  ecart=0,  L=(45, 28, 22), r=(11.2, 10.4, 9.4, 8.8)),
    dict(nom='annulaire',   mcp=(11, 91, 2),  ecart=5,  L=(42, 27, 21), r=(10.7, 9.9, 9.0, 8.4)),
    dict(nom='auriculaire', mcp=(28, 80, 0),  ecart=12, L=(33, 20, 19), r=(9.7, 8.9, 8.1, 7.6)),
]
REPOS = (6, 10, 6)   # légère flexion naturelle au repos (degrés)
for f in DOIGTS:
    d = np.array([math.sin(math.radians(f['ecart'])), math.cos(math.radians(f['ecart'])), 0.0])
    up = np.array([0, 0, 1.0])
    J = [np.array(f['mcp'], float)]; U = []
    for k in range(3):
        lat = nrm(np.cross(d, up))
        R = rot(lat, -REPOS[k]); d = R @ d; up = R @ up
        U.append(up.copy()); J.append(J[-1] + f['L'][k] * d)
    f['J'] = J; f['U'] = U

POUCE = dict(nom='pouce', cmc=(-19, 16, -8), L=(44, 31, 24),
             dirs=[nrm((-0.60, 0.74, -0.30)), nrm((-0.42, 0.87, -0.26)), nrm((-0.30, 0.93, -0.22))],
             r=[(13.5, 11.6), (11.2, 10.4), (10.2, 9.0)])
J = [np.array(POUCE['cmc'], float)]; U = []
for k in range(3):
    dk = POUCE['dirs'][k]; ongle = nrm((-0.70, 0.05, 0.70))
    U.append(nrm(ongle - dk * (ongle @ dk))); J.append(J[-1] + POUCE['L'][k] * dk)
POUCE['J'] = J; POUCE['U'] = U

# ---------------------------------------------------------------- champ de la main gantée
def paume_seule(P):
    d = np.full(len(P), 1e3, np.float32)
    rr = [(12.5, 11.6), (12.5, 11.8), (12.0, 11.3), (11.0, 10.2)]
    for f, (ra, rb) in zip(DOIGTS, rr):
        m = np.array(f['mcp'], float); c = (m[0] * 0.5, 16, m[2] - 2)
        d = smin(d, rcone(P, c, m, (0, 0, 1), ra, rb, 0.85)[0], 9)
    return d

def champ(P, complet=False):
    P = P.astype(np.float32)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    met = paume_seule(P)
    pal = met
    pal = smin(pal, ellip(P, (-2, 50, -4), (34, 38, 12)), 10)        # creux de la paume
    pal = smin(pal, ellip(P, (-4, 80, -8), (36, 11, 8)), 8)          # coussinets sous les jointures
    pal = smin(pal, ellip(P, (25, 42, -8), (12, 27, 10)), 9)         # éminence hypothénar
    pal = smin(pal, ellip(P, (0, 8, -1), (29, 14, 18)), 10)          # carpe
    pal = smin(pal, rcone(P, (-43, 58, -17), (-27, 84, -4), (0, 0, 1), 4.0, 6.0, 0.7)[0], 7)  # pli pouce-index
    avb, _, _ = rcone(P, (0, -100, 0), (0, 4, 0), (0, 0, 1), 32, 28, 0.70)
    avb = np.maximum(avb, -(y + 95))                                   # avant-bras coupé net
    base = smin(pal, avb, 10)
    # doigts
    dd = []; info = []
    for f in DOIGTS:
        J, U, R = f['J'], f['U'], f['r']
        dch = np.full(len(P), 1e3, np.float32)
        best = np.full(len(P), 1e3, np.float32); s = np.zeros(len(P), np.float32); dzb = np.zeros(len(P), np.float32)
        cum = 0.0; segs = []
        for k in range(3):
            ds, tb, dz = rcone(P, J[k], J[k + 1], U[k], R[k], R[k + 1], 0.88)
            segs.append((ds, tb, dz))
            dch = smin(dch, ds, 2.0)
            Lk = f['L'][k]
            sk = (np.clip(tb, 0, 1) if k else np.minimum(tb, 1)) * Lk + cum
            if k == 2: sk = np.where(tb > 1, cum + Lk + (tb - 1) * Lk, sk)
            m = ds < best; best = np.where(m, ds, best); s = np.where(m, sk, s); dzb = np.where(m, dz, dzb)
            cum += Lk
        dd.append(dch); info.append((s, dzb, segs))
    # pouce
    J, U = POUCE['J'], POUCE['U']
    dpo = np.full(len(P), 1e3, np.float32); best = dpo.copy(); spo = np.zeros(len(P), np.float32); dzp = spo.copy(); cum = 0.0
    for k in range(3):
        ra, rb = POUCE['r'][k]
        ds, tb, dz = rcone(P, J[k], J[k + 1], U[k], ra, rb, 0.85)
        dpo = smin(dpo, ds, 2.5)
        Lk = POUCE['L'][k]
        sk = (np.clip(tb, 0, 1) if k else np.minimum(tb, 1)) * Lk + cum
        if k == 2: sk = np.where(tb > 1, cum + Lk + (tb - 1) * Lk, sk)
        m = ds < best; best = np.where(m, ds, best); spo = np.where(m, sk, spo); dzp = np.where(m, dz, dzp)
        cum += Lk
    main = base
    for dch in dd: main = smin(main, dch, 6)
    main = smin(main, dpo, 9)
    # ----- pièces du gant
    manch = smax(avb - 2.3, slab(y, -55, 6), 1.5)                     # manchette en néoprène
    sangle = smax(base - 4.0, slab(y, 4, 22), 1.0)                     # bande de serrage
    sangle = smin(sangle, rbox(P, (35.5, 13, 5), (2.2, 8.0, 9.0), 1.6), 0.8)   # languette
    garde = smax(met - 4.0, rbox(P, (-1, 87, 15), (40, 12.5, 13), 4), 2.0)     # coque des jointures
    for xm in (-18, 1.5, 19.5):
        garde = smax(garde, -rcone(P, (xm, 68, 17.5), (xm, 106, 16.5), (0, 0, 1), 1.9, 1.9, 1.0)[0], 0.8)
    for f, (s, dzb, segs) in zip(DOIGTS, info):
        for k, ep in ((0, 1.5),):
            ds, tb, dz = segs[k]
            Lk = f['L'][k]; c = 0.50 * Lk; hl = 0.20 * Lk
            boite = np.maximum(np.abs(tb * Lk - c) - hl, f['r'][k] * 0.35 - dz)
            garde = np.minimum(garde, smax(ds - ep, boite, 1.2))
    tout = smin(main, manch, 0.6)
    tout = smin(tout, sangle, 0.6)
    tout = smin(tout, garde, 0.5)
    if not complet:
        return tout
    # ----- informations pour les poids et la texture
    groupes = np.stack([np.minimum(pal, avb)] + dd + [dpo], 1)   # 0 base, 1..4 doigts, 5 pouce
    # côté cuir (L > 0) : paume, dessous des doigts, bouts des doigts, pouce presque tout
    Ls = [-(z + 2.0) + 0.0 * x]
    for f, (s, dzb, segs) in zip(DOIGTS, info):
        tot = sum(f['L'])
        Ls.append(np.maximum(-dzb - 1.0, s - (tot - 4.0)))
    tot = sum(POUCE['L'])
    Ls.append(np.maximum(-dzp + 3.5, spo - (tot - 6.0)))
    Ls = np.stack(Ls, 1)
    w = np.exp(-(groupes - groupes.min(1, keepdims=True)) / 1.5); w /= w.sum(1, keepdims=True)
    L = (w * Ls).sum(1)
    L = np.where(y < 18, -8.0, L)        # pas de cuir sur la manchette et le poignet
    # relief en mm : plis au dos des jointures, sillons au creux des jointures
    relief = np.zeros(len(P), np.float32)
    for gi, (f, (s, dzb, segs)) in enumerate(zip(DOIGTS, info)):
        S = (0.0, f['L'][0], f['L'][0] + f['L'][1])
        dos = sstep(0.2, 0.6, dzb / f['r'][1]); dess = sstep(0.2, 0.6, -dzb / f['r'][1])
        pli = np.zeros(len(P), np.float32)
        for j, sj in enumerate(S[1:]):
            pli += 0.14 * np.sin(2 * math.pi * (s - sj) / 3.0) * np.exp(-((s - sj) / 5.0) ** 2) * dos
            pli -= 0.35 * np.exp(-((s - sj - 1.0) / 0.9) ** 2) * dess
        relief += w[:, 1 + gi] * pli
    return dict(tout=tout, groupes=groupes, w=w, L=L, dur=garde, sangle=sangle,
                relief=relief, info=info, spo=spo, dzp=dzp, y=y)

# ---------------------------------------------------------------- 1. surface fine
note('champ sur la grille')
lo = np.array([-88, -97, -46], np.float32); hi = np.array([52, 206, 34], np.float32)
nx, ny, nz = ((hi - lo) / VOXEL).astype(int) + 1
xs = lo[0] + VOXEL * np.arange(nx); ys = lo[1] + VOXEL * np.arange(ny); zs = lo[2] + VOXEL * np.arange(nz)
vol = np.empty((nx, ny, nz), np.float32)
YY, ZZ = np.meshgrid(ys, zs, indexing='ij')
for i, xv in enumerate(xs):
    P = np.stack([np.full(YY.size, xv, np.float32), YY.ravel(), ZZ.ravel()], 1)
    vol[i] = champ(P).reshape(ny, nz)
note('grille %dx%dx%d' % (nx, ny, nz))
V, F, _, _ = marching_cubes(vol, 0.0, spacing=(VOXEL,) * 3)
V = V + lo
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

haut = objet_maillage('main_fine', V, F)
actif(haut)
bm = bmesh.new(); bm.from_mesh(haut.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(haut.data); bm.free()
m = haut.modifiers.new('lisse', 'SMOOTH'); m.factor = 0.5; m.iterations = 2
bpy.ops.object.modifier_apply(modifier='lisse')
for p in haut.data.polygons: p.use_smooth = True

# ---------------------------------------------------------------- 2. maillage du jeu (décimé)
bas = haut.copy(); bas.data = haut.data.copy(); bas.name = 'main_gantee'; bas.data.name = 'main_gantee'
scene.collection.objects.link(bas)
actif(bas)
m = bas.modifiers.new('deci', 'DECIMATE'); m.ratio = TRIS_JEU / len(haut.data.polygons); m.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier='deci')
note('maillage du jeu : %d triangles' % len(bas.data.polygons))

# attributs du maillage fin (pour la cuisson des textures)
Vh = np.empty(len(haut.data.vertices) * 3, np.float32); haut.data.vertices.foreach_get('co', Vh)
Vh = Vh.reshape(-1, 3) * 1000.0
C = champ(Vh, True)
for nom, val in (('L', C['L']), ('dur', C['dur']), ('sangle', C['sangle']), ('relief', C['relief'])):
    a = haut.data.attributes.new(nom, 'FLOAT', 'POINT'); a.data.foreach_set('value', val.astype(np.float32))
note('attributs du maillage fin')

# ---------------------------------------------------------------- 3. dépliage UV
actif(bas)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.004, area_weight=0.0)
bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
bpy.ops.object.mode_set(mode='OBJECT')
for p in bas.data.polygons: p.use_smooth = True
note('UV faits')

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

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple([(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c] + [1.0])

src = bpy.data.materials.new('source')
N = Noeuds(src)
geo = N.n.new('ShaderNodeNewGeometry')
vmm = N.n.new('ShaderNodeVectorMath'); vmm.operation = 'SCALE'; N.l.new(geo.outputs['Position'], vmm.inputs[0]); vmm.inputs['Scale'].default_value = 1000.0
Pmm = vmm.outputs[0]
sep = N.n.new('ShaderNodeSeparateXYZ'); N.l.new(Pmm, sep.inputs[0])
X, Y, Z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
Lv = N.attr('L'); Dv = N.attr('dur'); Sv = N.attr('sangle'); Rv = N.attr('relief')
cuir = N.lisse(Lv, -0.12, 0.12)
dur = N.m('SUBTRACT', 1.0, N.lisse(Dv, 0.12, 0.45))
sang = N.m('SUBTRACT', 1.0, N.lisse(Sv, 0.12, 0.45))
manch = N.m('SUBTRACT', 1.0, N.lisse(Y, 5.0, 7.0))
manche = N.m('SUBTRACT', 1.0, N.lisse(Y, -57.5, -56.0))
# motifs fins
n_tissu = N.bruit(Pmm, 1.6, 6, 0.7)          # fibres du tissu (Pmm en mm : échelle par mm)
n_cuir = N.bruit(Pmm, 0.9, 8, 0.65)          # grain du cuir
n_grand = N.bruit(Pmm, 0.06, 3, 0.5)         # usure à grande échelle
# piqûres : ligne à 1,3 mm du bord du cuir côté tissu, pointillés en damier 3D
def tirets(periode):
    k = 2 * math.pi / periode
    sx = N.m('SINE', N.m('MULTIPLY', X, k)); sy = N.m('SINE', N.m('MULTIPLY', Y, k)); sz = N.m('SINE', N.m('MULTIPLY', Z, k))
    return N.m('GREATER_THAN', N.m('MULTIPLY', N.m('MULTIPLY', sx, sy), sz), 0.0)
def ligne(v, centre, demi):
    return N.m('SUBTRACT', 1.0, N.lisse(N.m('ABSOLUTE', N.m('SUBTRACT', v, centre)), demi * 0.6, demi))
dash = tirets(3.4)
pique = N.m('MAXIMUM', ligne(Lv, -1.4, 0.34), ligne(Lv, 1.6, 0.30))
pique = N.m('MULTIPLY', pique, N.m('SUBTRACT', 1.0, manch))
pq_s = N.m('MULTIPLY', N.m('MAXIMUM', ligne(Y, 5.6, 0.3), ligne(Y, 20.4, 0.3)), sang)
pq_m = N.m('MULTIPLY', ligne(Y, -52.5, 0.32), manch)
pique = N.m('MULTIPLY', N.m('MAXIMUM', N.m('MAXIMUM', pique, pq_s), pq_m), dash)
pique = N.m('MULTIPLY', pique, N.m('SUBTRACT', 1.0, dur))
# couleurs
c_tissu = N.mix(N.m('MULTIPLY', n_tissu, 0.6), srgb('#34372f'), srgb('#4a4d42'))
c_cuir = N.mix(n_cuir, srgb('#6f5b43'), srgb('#9a8262'))
c_cuir = N.mix(N.lisse(n_grand, 0.45, 0.75), c_cuir, srgb('#7c6a52'))
c_neo = N.mix(n_tissu, srgb('#232325'), srgb('#2f2f31'))
c_manche = N.mix(n_tissu, srgb('#404532'), srgb('#4f5540'))
c_sang = N.mix(n_tissu, srgb('#1d1d1f'), srgb('#2a2a2c'))
c_dur = N.mix(N.lisse(n_grand, 0.3, 0.8), srgb('#18181a'), srgb('#25262a'))
col = N.mix(cuir, c_tissu, c_cuir)
col = N.mix(manch, col, c_neo)
col = N.mix(manche, col, c_manche)
col = N.mix(sang, col, c_sang)
col = N.mix(dur, col, c_dur)
col = N.mix(pique, col, srgb('#b3a37f'))
rg = N.mixf(cuir, N.m('ADD', 0.80, N.m('MULTIPLY', n_tissu, 0.12)), N.m('ADD', 0.52, N.m('MULTIPLY', n_cuir, 0.18)))
rg = N.mixf(manch, rg, 0.72); rg = N.mixf(manche, rg, 0.88); rg = N.mixf(sang, rg, 0.93)
rg = N.mixf(dur, rg, N.m('ADD', 0.33, N.m('MULTIPLY', n_grand, 0.15)))
rg = N.mixf(pique, rg, 0.7)
# hauteur (mm) : plis + grain + panneau de cuir un peu relevé, sillon de couture, fil en relief
h = Rv
h = N.m('ADD', h, N.m('MULTIPLY', n_tissu, N.m('MULTIPLY', N.m('SUBTRACT', 1.0, cuir), 0.10)))
h = N.m('ADD', h, N.m('MULTIPLY', n_cuir, N.m('MULTIPLY', cuir, 0.14)))
h = N.m('ADD', h, N.m('MULTIPLY', cuir, 0.25))
h = N.m('SUBTRACT', h, N.m('MULTIPLY', ligne(Lv, 0.0, 0.35), 0.25))
h = N.m('ADD', h, N.m('MULTIPLY', pique, 0.14))
h = N.m('MULTIPLY', N.m('MULTIPLY', h, N.m('SUBTRACT', 1.0, dur)), 0.001)   # en mètres
bump = N.n.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0; bump.inputs['Strength'].default_value = 1.0
N.l.new(h, bump.inputs['Height'])
emis = N.n.new('ShaderNodeEmission')
bsdf = N.n.new('ShaderNodeBsdfPrincipled'); N.l.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
sortie = N.n.new('ShaderNodeOutputMaterial')
haut.data.materials.append(src)
SRC = dict(col=col, rg=rg, emis=emis, bsdf=bsdf, out=sortie)

# ---------------------------------------------------------------- 5. matériau du jeu et cuisson
def image(nom, couleur):
    im = bpy.data.images.new(nom, TEX, TEX, alpha=False)
    im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
    return im
IM = dict(col=image('main_couleur', True), rg=image('main_rugosite', False),
          nrm=image('main_normales', False), ao=image('main_ao', False))
jeu = bpy.data.materials.new('gant')
G = Noeuds(jeu)
pb = G.n.new('ShaderNodeBsdfPrincipled'); out = G.n.new('ShaderNodeOutputMaterial')
G.l.new(pb.outputs[0], out.inputs['Surface'])
pb.inputs['Metallic'].default_value = 0.0
TN = {}
for k, im in IM.items():
    nd = G.n.new('ShaderNodeTexImage'); nd.image = im; TN[k] = nd
G.l.new(TN['col'].outputs['Color'], pb.inputs['Base Color'])
spl = G.n.new('ShaderNodeSeparateColor'); G.l.new(TN['rg'].outputs['Color'], spl.inputs[0]); G.l.new(spl.outputs[1], pb.inputs['Roughness'])
nm = G.n.new('ShaderNodeNormalMap'); G.l.new(TN['nrm'].outputs['Color'], nm.inputs['Color']); G.l.new(nm.outputs[0], pb.inputs['Normal'])
bas.data.materials.clear(); bas.data.materials.append(jeu)

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1
bk = scene.render.bake
bk.use_selected_to_active = True; bk.cage_extrusion = 0.0025; bk.max_ray_distance = 0.006; bk.margin = 8

def cuire(type_, cle, echant):
    if type_ == 'EMIT':
        src.node_tree.links.new(SRC[cle], SRC['emis'].inputs['Color'])
        src.node_tree.links.new(SRC['emis'].outputs[0], SRC['out'].inputs['Surface'])
    else:
        src.node_tree.links.new(SRC['bsdf'].outputs[0], SRC['out'].inputs['Surface'])
    scene.cycles.samples = echant
    for o in list(bpy.context.selected_objects): o.select_set(False)
    haut.select_set(True); bas.select_set(True); bpy.context.view_layer.objects.active = bas
    jeu.node_tree.nodes.active = TN[{'col': 'col', 'rg': 'rg', 'NORMAL': 'nrm', 'AO': 'ao'}[cle if type_ == 'EMIT' else type_]]
    kw = dict(type=type_, use_selected_to_active=True, cage_extrusion=0.0025, max_ray_distance=0.006, margin=8)
    if type_ == 'NORMAL': kw['normal_space'] = 'TANGENT'
    bpy.ops.object.bake(**kw)
    note('cuisson', type_, cle)

scene.world = bpy.data.worlds.new('monde')
cuire('EMIT', 'col', 4)
cuire('EMIT', 'rg', 4)
cuire('NORMAL', 'NORMAL', 4)
scene.world.light_settings.distance = 0.005
cuire('AO', 'AO', 12)
# ombre de cavité légère dans la couleur
px = np.empty(TEX * TEX * 4, np.float32); IM['col'].pixels.foreach_get(px)
ao = np.empty(TEX * TEX * 4, np.float32); IM['ao'].pixels.foreach_get(ao)
f = 0.72 + 0.28 * ao[0::4]
for c in range(3): px[c::4] *= f
IM['col'].pixels.foreach_set(px)
G.n.remove(TN['ao']); bpy.data.images.remove(IM['ao'])
for k in ('col', 'rg', 'nrm'):
    IM[k].pack()
    if APERCUS:
        os.makedirs(APERCUS, exist_ok=True)
        IM[k].save(filepath=os.path.join(APERCUS, 'tex-%s.png' % k))
bpy.data.objects.remove(haut)

# ---------------------------------------------------------------- 6. squelette
# os : (nom, tête, queue, haut, parent)
OS = [('avantbras', (0, -95, 0), (0, 0, 0), (0, 0, 1), None),
      ('main', (0, 0, 0), (-6, 72, 2), (0, 0, 1), 'avantbras')]
for f in DOIGTS:
    J, U = f['J'], f['U']
    tip = J[3] + nrm(J[3] - J[2]) * f['r'][3]
    for k in range(3):
        OS.append(('%s_%d' % (f['nom'], k + 1), J[k], tip if k == 2 else J[k + 1], U[k],
                   'main' if k == 0 else '%s_%d' % (f['nom'], k)))
J, U = POUCE['J'], POUCE['U']
tip = J[3] + nrm(J[3] - J[2]) * POUCE['r'][2][1]
for k in range(3):
    OS.append(('pouce_%d' % (k + 1), J[k], tip if k == 2 else J[k + 1], U[k], 'main' if k == 0 else 'pouce_%d' % k))
OSD = {o[0]: o for o in OS}

def cadre(nom):
    _, h, t, up, _ = OSD[nom]
    yv = nrm(np.array(t, float) - h); zv = np.array(up, float); zv = nrm(zv - yv * (zv @ yv)); xv = np.cross(yv, zv)
    return np.stack([xv, yv, zv], 1), np.array(h, float)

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

# ---------------------------------------------------------------- 7. poids de peau
Vb = np.empty(len(bas.data.vertices) * 3, np.float32); bas.data.vertices.foreach_get('co', Vb)
Vb = Vb.reshape(-1, 3) * 1000.0
Cb = champ(Vb, True)
nb = len(Vb)
W = {o[0]: np.zeros(nb) for o in OS}
gw = np.exp(-(Cb['groupes'] - Cb['groupes'].min(1, keepdims=True)) / 2.0); gw /= gw.sum(1, keepdims=True)
yb = Vb[:, 1]
wa = 1 - sstep(-14, 10, yb)
W['avantbras'] += gw[:, 0] * wa; W['main'] += gw[:, 0] * (1 - wa)
for gi, f in enumerate(DOIGTS):
    s = Cb['info'][gi][0]; L1, L2, _ = f['L']; S2, S3 = L1, L1 + L2
    a = sstep(-7, 5, s); b = sstep(S2 - 4, S2 + 4, s); c = sstep(S3 - 3.5, S3 + 3.5, s)
    g = gw[:, 1 + gi]
    W['main'] += g * (1 - a); W[f['nom'] + '_1'] += g * (a - b); W[f['nom'] + '_2'] += g * (b - c); W[f['nom'] + '_3'] += g * c
s = Cb['spo']; Lm, Lp, _ = POUCE['L']
a = sstep(-4, 22, s); b = sstep(Lm - 6, Lm + 5, s); c = sstep(Lm + Lp - 4, Lm + Lp + 4, s)
g = gw[:, 5]
W['main'] += g * (1 - a); W['pouce_1'] += g * (a - b); W['pouce_2'] += g * (b - c); W['pouce_3'] += g * c
# lissage des poids sur le maillage (2 passes) puis 4 os au plus
ed = np.empty(len(bas.data.edges) * 2, np.int32); bas.data.edges.foreach_get('vertices', ed); ed = ed.reshape(-1, 2)
deg = np.bincount(ed.ravel(), minlength=nb).astype(float)
noms = [o[0] for o in OS]
M = np.stack([W[n] for n in noms], 1)
for _ in range(2):
    acc = np.zeros_like(M); np.add.at(acc, ed[:, 0], M[ed[:, 1]]); np.add.at(acc, ed[:, 1], M[ed[:, 0]])
    M = 0.5 * M + 0.5 * acc / np.maximum(deg, 1)[:, None]
ordre = np.argsort(-M, 1)[:, 4:]
np.put_along_axis(M, ordre, 0.0, 1)
M[M < 0.01] = 0; M /= M.sum(1, keepdims=True)
for j, n in enumerate(noms):
    vg = bas.vertex_groups.new(name=n)
    idx = np.nonzero(M[:, j])[0]
    for i in idx: vg.add([int(i)], float(M[i, j]), 'REPLACE')
bas.parent = arm
mod = bas.modifiers.new('squelette', 'ARMATURE'); mod.object = arm
note('poids de peau')

# ---------------------------------------------------------------- 8. poses : prise de la poignée (résolution en numpy)
RF = {n: cadre(n) for n in noms}
def qloc(rx=0.0, rz=0.0):
    return rot((0, 0, 1), rz) @ rot((1, 0, 0), rx)

def fk(pose):
    """pose : nom -> matrice locale 3x3. Rend nom -> (M, t) transformation monde des points au repos."""
    D = {}
    for nom, h, t, up, par in OS:
        R, hd = RF[nom]
        Q = pose.get(nom, np.eye(3))
        Ml = R @ Q @ R.T; tl = hd - Ml @ hd
        if par:
            Mp, tp = D[par]; D[nom] = (Mp @ Ml, Mp @ tl + tp)
        else:
            D[nom] = (Ml, tl)
    return D

# poignée : axe oblique sous le creux de la paume, posée contre la paume
AXE = nrm((1.0, -0.75, 0.0))      # en biais : de l'éminence hypothénar vers la base de l'index
def surface_dessous(xv, yv):
    zz = np.arange(0, -45, -0.2)
    P = np.stack([np.full_like(zz, xv), np.full_like(zz, yv), zz], 1)
    v = champ(P); return zz[np.argmax(v > 0)]
yc = 62.0
zc = min(surface_dessous(xx, yc - 0.75 * xx) for xx in (-20, -5, 10, 25)) - R_POIGNEE - 0.6
CENTRE = np.array([0.0, yc, zc])
note('poignée : centre %s' % np.round(CENTRE, 1))

def dist_axe(Pts):
    d = Pts - CENTRE; return np.linalg.norm(d - (d @ AXE)[..., None] * AXE, axis=-1)

def rx_batch(ang):
    c, s = np.cos(ang), np.sin(ang); n = len(ang)
    M = np.zeros((n, 3, 3)); M[:, 0, 0] = 1; M[:, 1, 1] = c; M[:, 1, 2] = -s; M[:, 2, 1] = s; M[:, 2, 2] = c
    return M

def chaine_batch(noms3, Q1, Q2, Q3, D0=None):
    """Points échantillonnés le long d'une chaîne de 3 os pour un lot de poses. Rend (n, m, 3), rayons (m,)."""
    pts = []
    Mw = None; base = None
    for k, (nom, Q) in enumerate(zip(noms3, (Q1, Q2, Q3))):
        R, hd = RF[nom]; _, _, t, _, _ = OSD[nom]
        Ml = np.einsum('ij,njk,lk->nil', R, Q, R)
        if k == 0:
            Mw = Ml; base = np.broadcast_to(hd, (len(Q), 3))
        else:
            base = base + np.einsum('nij,j->ni', Mw, hd - prev_h)
            Mw = np.einsum('nij,njk->nik', Mw, Ml)
        v = np.array(t, float) - hd
        for u in np.linspace(0.15 if k == 0 else 0.0, 1.0, 5):
            pts.append(base + np.einsum('nij,j->ni', Mw, u * v))
        prev_h = hd
    return np.stack(pts, 1)

def grille(*rngs):
    g = np.meshgrid(*rngs, indexing='ij'); return [x.ravel() for x in g]

PRISE = {}
for f in DOIGTS:
    nn = [f['nom'] + '_%d' % (k + 1) for k in range(3)]
    a1, a2, a3 = grille(np.radians(np.arange(0, 101, 2.5)), np.radians(np.arange(0, 111, 2.5)), np.radians(np.arange(0, 86, 2.5)))
    add = np.eye(3) if f['ecart'] == 0 else rot((0, 0, 1), f['ecart'] * 0.6)
    Q1 = np.einsum('ij,njk->nik', add, rx_batch(-a1)); Q2 = rx_batch(-a2); Q3 = rx_batch(-a3)
    pts = chaine_batch(nn, Q1, Q2, Q3)
    rr = np.concatenate([np.linspace(f['r'][k], f['r'][k + 1], 5) for k in range(3)]) * 0.88
    cible = R_POIGNEE + rr + 0.3
    d = dist_axe(pts)
    poids = np.ones(15); poids[:3] = 0.25
    err = (poids * (d - cible) ** 2).sum(1) + 80 * (np.maximum(cible - 0.8 - d, 0) ** 2).sum(1)
    # le bout ne doit pas s'enfoncer dans la paume
    bout = pts[:, -4:].reshape(-1, 3)
    pen = np.maximum(rr[-1] + 0.5 - paume_seule(bout).reshape(-1, 4), 0)
    err += 40 * (pen ** 2).sum(1)
    i = int(np.argmin(err))
    PRISE[nn[0]] = add @ rot((1, 0, 0), -math.degrees(a1[i])); PRISE[nn[1]] = rot((1, 0, 0), -math.degrees(a2[i])); PRISE[nn[2]] = rot((1, 0, 0), -math.degrees(a3[i]))
    note('prise %s : %.0f %.0f %.0f deg, erreur %.1f' % (f['nom'], *np.degrees([a1[i], a2[i], a3[i]]), err[i]))

# pouce : s'enroule de l'autre côté de la poignée, sans traverser l'index
Dp = fk(PRISE)
idx_pts = []
for f in DOIGTS[:2]:
    for k in range(3):
        nom = f['nom'] + '_%d' % (k + 1); M_, t_ = Dp[nom]; _, h_, tl, _, _ = OSD[nom]
        for u in np.linspace(0, 1, 6):
            idx_pts.append((M_ @ (np.array(h_) + u * (np.array(tl) - h_)) + t_, f['r'][k] + u * (f['r'][k + 1] - f['r'][k])))
IP = np.array([p for p, _ in idx_pts]); IR = np.array([r for _, r in idx_pts])
pip_index = Dp['index_2'][0] @ np.array(OSD['index_2'][1]) + Dp['index_2'][1]
def milieu(D, n):
    M_, t_ = D[n]; return M_ @ ((np.array(OSD[n][1]) + np.array(OSD[n][2])) / 2) + t_
# le bout du pouce vient se poser sur l'index et le majeur, du côté extérieur
Tm = (milieu(Dp, 'index_3') + milieu(Dp, 'majeur_2')) / 2
dr = Tm - CENTRE; dr -= (dr @ AXE) * AXE; dr = dr / np.linalg.norm(dr)
CIBLE_POUCE = Tm + dr * (8.0 + 8.0)
RR_P = np.concatenate([np.linspace(*POUCE['r'][k], 5) for k in range(3)]) * 0.85

def ry_batch(ang):
    c, s_ = np.cos(ang), np.sin(ang); n = len(ang)
    M = np.zeros((n, 3, 3)); M[:, 1, 1] = 1; M[:, 0, 0] = c; M[:, 0, 2] = s_; M[:, 2, 0] = -s_; M[:, 2, 2] = c
    return M
def rz_batch(ang):
    c, s_ = np.cos(ang), np.sin(ang); n = len(ang)
    M = np.zeros((n, 3, 3)); M[:, 2, 2] = 1; M[:, 0, 0] = c; M[:, 0, 1] = -s_; M[:, 1, 0] = s_; M[:, 1, 1] = c
    return M
def q_pouce(X):
    """X (n,5) en radians : flexion et écart à la base (CMC), rotation propre (opposition), MCP, IP."""
    Q1 = np.einsum('nij,njk,nkl->nil', rz_batch(X[:, 1]), rx_batch(-X[:, 0]), ry_batch(X[:, 2]))
    return Q1, rx_batch(-X[:, 3]), rx_batch(-X[:, 4])
def err_pouce(X):
    pts = chaine_batch(['pouce_1', 'pouce_2', 'pouce_3'], *q_pouce(X))
    rr = RR_P
    # contact : le pouce repose sur l'enveloppe (poignée + doigts déjà serrés), sans y entrer
    ecart_c = dist_axe(pts[:, 5:]) - R_POIGNEE
    ecart_d = (np.linalg.norm(pts[:, 5:, None, :] - IP[None, None], axis=-1) - IR[None, None, :]).min(2)
    cc = np.minimum(ecart_c, ecart_d) - rr[5:] - 0.3
    e = (cc ** 2).sum(1) + 80 * (np.minimum(cc + 0.8, 0) ** 2).sum(1)
    # tout le pouce hors de la poignée, et pas dans la paume
    e += 80 * (np.maximum(R_POIGNEE + rr[None, 2:] - dist_axe(pts[:, 2:]), 0) ** 2).sum(1)
    pen = np.maximum(rr[None, 8:] - paume_seule(pts[:, 8:].reshape(-1, 3)).reshape(len(pts), -1), 0)
    e += 40 * (pen ** 2).sum(1)
    e += 0.3 * np.linalg.norm(pts[:, -2] - CIBLE_POUCE, axis=1) ** 2
    e += 0.002 * (np.degrees(X) ** 2).sum(1)          # préfère les petits angles
    return e, pts
BORNES = np.radians(np.array([[-10, 100], [-60, 60], [-90, 90], [0, 70], [0, 90]]))
gen = np.random.default_rng(7)
meilleurs = None
for _ in range(6):
    X = BORNES[:, 0] + gen.random((25000, 5)) * (BORNES[:, 1] - BORNES[:, 0])
    e, _p = err_pouce(X)
    o = np.argsort(e)[:20]; cand = (X[o], e[o])
    meilleurs = cand if meilleurs is None else (np.concatenate([meilleurs[0], cand[0]]), np.concatenate([meilleurs[1], cand[1]]))
sig = np.radians(8.0)
for it in range(12):
    o = np.argsort(meilleurs[1])[:20]; B = meilleurs[0][o]; Be = meilleurs[1][o]
    X = np.repeat(B, 250, 0) + gen.normal(0, sig, (len(B) * 250, 5))
    X = np.clip(X, BORNES[:, 0], BORNES[:, 1])
    e, _p = err_pouce(X)
    meilleurs = (np.concatenate([B, X]), np.concatenate([Be, e]))
    sig *= 0.75
i = int(np.argmin(meilleurs[1])); Xb = meilleurs[0][i:i + 1]
eb, pb_ = err_pouce(Xb)
Q1, Q2, Q3 = q_pouce(Xb)
PRISE['pouce_1'], PRISE['pouce_2'], PRISE['pouce_3'] = Q1[0], Q2[0], Q3[0]
note('prise pouce : %s deg, erreur %.1f, bout %s, cible %s' % (np.round(np.degrees(Xb[0])), eb[0], np.round(pb_[0, -2], 1), np.round(CIBLE_POUCE, 1)))

# ---------------------------------------------------------------- 9. animations
def quat(Mx):
    return Matrix(Mx.tolist()).to_quaternion()

def melange(A, B, t):
    """Mélange de deux matrices locales par quaternions (slerp)."""
    return np.array(quat(A).slerp(quat(B), t).to_matrix())

def poser(pose, frame):
    for nom in noms:
        pb_ = arm.pose.bones[nom]; pb_.rotation_mode = 'QUATERNION'
        pb_.rotation_quaternion = quat(pose.get(nom, np.eye(3)))
        pb_.keyframe_insert('rotation_quaternion', frame=frame)

arm.animation_data_create()
I3 = np.eye(3)
OUV = {}
act = bpy.data.actions.new('serre'); act.use_fake_user = True; arm.animation_data.action = act
mi = {n: melange(I3, PRISE.get(n, I3), 0.55) for n in noms}
for n in noms:
    if n.startswith('pouce'): mi[n] = melange(I3, PRISE.get(n, I3), 0.35)
poser(OUV, 1); poser(mi, 8); poser(PRISE, 16)

act2 = bpy.data.actions.new('presse'); act2.use_fake_user = True; arm.animation_data.action = act2
leve = dict(PRISE)
leve['index_1'] = PRISE['index_1'] @ rot((1, 0, 0), 14); leve['index_2'] = PRISE['index_2'] @ rot((1, 0, 0), 30)
leve['index_3'] = PRISE['index_3'] @ rot((1, 0, 0), 15)
leve['pouce_2'] = PRISE['pouce_2'] @ rot((1, 0, 0), 10); leve['pouce_3'] = PRISE['pouce_3'] @ rot((1, 0, 0), 12)
appui_index = dict(leve); appui_index.update({k: PRISE[k] for k in ('index_1', 'index_2', 'index_3')})
appui_pouce = dict(leve); appui_pouce['pouce_2'] = PRISE['pouce_2'] @ rot((1, 0, 0), -4); appui_pouce['pouce_3'] = PRISE['pouce_3'] @ rot((1, 0, 0), -6)
poser(leve, 1); poser(appui_index, 6); poser(leve, 12); poser(appui_pouce, 19); poser(leve, 26)
arm.animation_data.action = act
scene.frame_start, scene.frame_end = 1, 26
scene.render.fps = 24

# vérification : la cinématique numpy doit donner la même chose que Blender
scene.frame_set(16); bpy.context.view_layer.update()
Dv_ = fk(PRISE); ecart = 0.0
for n in noms:
    pbn = arm.pose.bones[n]
    t_np = Dv_[n][0] @ np.array(OSD[n][2], float) + Dv_[n][1]
    ecart = max(ecart, np.linalg.norm(np.array(arm.matrix_world @ pbn.tail) * 1000 - t_np))
note('écart cinématique numpy / Blender : %.3f mm' % ecart)

# repère de la poignée (nœud vide exporté) : axe local Y = axe de la poignée
vide = bpy.data.objects.new('poignee', None); scene.collection.objects.link(vide)
vide.location = Vector(CENTRE * 0.001)
vide.rotation_mode = 'QUATERNION'; vide.rotation_quaternion = Vector(AXE).to_track_quat('Y', 'Z')
vide.empty_display_size = 0.02

# ---------------------------------------------------------------- 10. export GLB
os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
for o in list(bpy.context.selected_objects): o.select_set(False)
for o in (arm, bas, vide): o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.gltf(filepath=SORTIE, export_format='GLB', use_selection=True,
                          export_image_format='JPEG', export_jpeg_quality=88, export_image_quality=88,
                          export_animations=True, export_animation_mode='ACTIONS', export_skins=True,
                          export_yup=True, export_apply=False, export_force_sampling=True)
note('GLB écrit : %s (%.2f Mo), %d triangles' % (SORTIE, os.path.getsize(SORTIE) / 1e6, len(bas.data.polygons)))

# ---------------------------------------------------------------- 11. aperçus rendus avec Cycles
if APERCUS:
    os.makedirs(APERCUS, exist_ok=True)
    w = scene.world; w.use_nodes = True
    bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (0.045, 0.05, 0.06, 1); bg.inputs[1].default_value = 1.0
    if not w.node_tree.nodes.get('World Output'):
        wo = w.node_tree.nodes.new('ShaderNodeOutputWorld'); w.node_tree.links.new(bg.outputs[0], wo.inputs[0])
    def lampe(nom, pos, energie, couleur, taille):
        ld = bpy.data.lights.new(nom, 'AREA'); ld.energy = energie; ld.color = couleur; ld.size = taille
        lo_ = bpy.data.objects.new(nom, ld); scene.collection.objects.link(lo_); lo_.location = pos
        lo_.rotation_euler = (Vector((0, 0.06, 0)) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    lampe('cle', (0.25, -0.1, 0.35), 6, (1.0, 0.86, 0.72), 0.2)
    lampe('remplissage', (-0.35, 0.15, 0.1), 1.6, (0.75, 0.85, 1.0), 0.4)
    lampe('contre', (0.0, 0.45, 0.25), 3, (1, 1, 1), 0.15)
    # poignée pour les aperçus
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=R_POIGNEE * 0.001, depth=0.13)
    cyl = bpy.context.active_object; cyl.name = 'poignee_apercu'
    cyl.location = vide.location; cyl.rotation_mode = 'QUATERNION'
    cyl.rotation_quaternion = Vector(AXE).to_track_quat('Z', 'Y')
    mc = bpy.data.materials.new('metal'); mc.use_nodes = True
    pbc = mc.node_tree.nodes.get('Principled BSDF'); pbc.inputs['Base Color'].default_value = (0.05, 0.05, 0.055, 1)
    pbc.inputs['Metallic'].default_value = 0.6; pbc.inputs['Roughness'].default_value = 0.45
    cyl.data.materials.append(mc)
    for p in cyl.data.polygons: p.use_smooth = True
    cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    scene.cycles.samples = 24
    try: scene.cycles.use_denoising = True
    except Exception: pass
    scene.view_settings.view_transform = 'AgX'
    def rendre(nom, pos, cible, focale, frame, avec_poignee, action=None):
        arm.animation_data.action = action or act
        scene.frame_set(frame)
        cyl.hide_render = not avec_poignee
        cam.location = pos; cam_d.lens = focale
        cam.rotation_euler = (Vector(cible) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(APERCUS, nom + '.png')
        bpy.ops.render.render(write_still=True)
        note('aperçu', nom)
    rendre('ouverte', (0.26, -0.06, 0.30), (-0.01, 0.075, 0.0), 50, 1, False)
    rendre('serre', (0.17, 0.30, -0.13), (-0.005, 0.075, -0.035), 50, 16, True)
    rendre('doigts', (0.10, 0.20, -0.17), (-0.005, 0.09, -0.03), 60, 16, True)
    rendre('dos', (0.0, 0.07, 0.48), (0.0, 0.07, 0.0), 50, 1, False)
    rendre('presse', (-0.24, 0.20, -0.14), (0.0, 0.075, -0.035), 50, 6, True, act2)
note('fini')
