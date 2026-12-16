# Zombies spéciaux pour Dernier toit (costaud, coureur, gonflé), bâtis par script avec Blender (module bpy).
# Même méthode que main-gantee.py et zombie.py : champ de distance en numpy, surface par marching cubes,
# maillage fin pour la cuisson, maillage léger décimé pour le jeu, textures cuites avec Cycles, squelette, poids, animations.
# Lancer :  <python avec bpy et scikit-image> outils/blender/zombies-types.py --gabarit costaud|coureur|gonfle
#           [--apercus DOSSIER] [--voxel MM] [--forme DOSSIER]
#   --apercus : aperçus rendus avec Cycles (face, profil, dos, visage, images clés des animations, poses extrêmes)
#   --voxel   : pas de la grille fine en mm du repère humain (3 par défaut ; 6 pour un essai rapide)
#   --forme   : rend seulement la forme fine en argile (3 vues) puis s'arrête
# Écrit modeles/zombie-<gabarit>.glb : maillage du jeu (environ 4 500 triangles), maillage loin (environ 800),
# squelette (mêmes noms d'os que modeles/zombie.glb, plus « ventre » pour le gonflé), poids, 3 ou 4 textures 1024
# (couleur, rugosité avec le masque des vêtements dans R, normales, et lueur des pustules pour le gonflé), animations.
# Les formes sont dans zombies-types-formes.py (mesures en mm d'un « repère humain » d'environ 1,80 m), puis le
# gabarit est mis à son échelle K (costaud 1,5 ; coureur 0,95 ; gonflé 1,12), comme ZTYPES[type].scale dans le jeu.
# Repère Blender : Z en haut, le zombie regarde vers -Y, sa gauche est +X (après export : regarde vers +Z dans Three.js).
import sys, os, time, math, io, json, struct
import numpy as np
import bpy, bmesh
from mathutils import Matrix, Vector, Quaternion
from skimage.measure import marching_cubes

T0 = time.time()
ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.normpath(os.path.join(ICI, '..', '..'))
exec(compile(open(os.path.join(ICI, 'zombies-types-formes.py'), encoding='utf-8').read(), 'zombies-types-formes.py', 'exec'), globals())
ARGS = sys.argv[1:]
def arg(nom, defaut=None):
    return ARGS[ARGS.index(nom) + 1] if nom in ARGS else defaut
GAB = arg('--gabarit', 'costaud')
G = GABARITS[GAB]
K = G['K']
SORTIE = os.path.join(DEPOT, 'modeles', 'zombie-%s.glb' % GAB)
APERCUS = arg('--apercus')
FORME = arg('--forme')
VOXEL = float(arg('--voxel', 3.0))
GROS = 4
TRIS_JEU = int(arg('--tris', 4600))
TRIS_LOIN = 800
TEX = 1024
FPS = 24
MM = 0.001 * K          # mm du repère humain vers mètres du modèle

def note(*a):
    print('[%6.1f s]' % (time.time() - T0), GAB, *a, flush=True)

def champ(P, complet=False):
    return champ_g(G, P, complet)

COTES = cotes_de(G)

# ---------------------------------------------------------------- 1. surface fine (bande étroite)
# cache de la surface fine : réutilisée tant que les formes (pas les couleurs) n'ont pas changé
import hashlib
_src = open(os.path.join(ICI, 'zombies-types-formes.py'), encoding='utf-8').read()
_cle = hashlib.sha1((_src.split('# ---------------------------------------------------------------- attributs pour la texture')[0] + GAB + str(VOXEL)).encode()).hexdigest()[:12]
CACHE = arg('--cache')
_fc = os.path.join(CACHE, 'surface-%s-%s.npz' % (GAB, _cle)) if CACHE else None
if _fc and os.path.exists(_fc):
    _d = np.load(_fc); V, F = _d['V'], _d['F']
    note('surface fine lue dans le cache : %d triangles' % len(F))
else:
  note('champ grossier')
  lo =   np.array([-560 if GAB != 'costaud' else -640, -480 if GAB == 'gonfle' else -300, -8], np.float32)
  hi = np.array([-lo[0], 300, 1840], np.float32)
  PG = VOXEL * GROS
  ng = ((hi - lo) / PG).astype(int) + 2
  hi = lo + PG * (ng - 1)
  gx = [lo[i] + PG * np.arange(ng[i]) for i in range(3)]
  GR = np.meshgrid(*gx, indexing='ij')
  Pg = np.stack([g.ravel() for g in GR], 1).astype(np.float32)
  volg = np.concatenate([champ(Pg[i:i + 300000]) for i in range(0, len(Pg), 300000)]).reshape(ng)
  del Pg, GR
  note('grille grossière %s' % (tuple(int(v) for v in ng),))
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
  note('grille fine %s, %d points près de la surface' % (tuple(int(v) for v in nf), len(proche)))
  for i in range(0, len(proche), 300000):
      idx = proche[i:i + 300000]
      ii = np.stack(np.unravel_index(idx, nf), 1).astype(np.float32)
      vol.ravel()[idx] = champ(lo + ii * VOXEL)
  V, F, _, _ = marching_cubes(vol, 0.0, spacing=(VOXEL,) * 3)
  V = (V + lo).astype(np.float32)
  del vol
  note('surface fine : %d sommets, %d triangles' % (len(V), len(F)))
  if _fc:
    os.makedirs(CACHE, exist_ok=True); np.savez(_fc, V=V, F=F)

# ---------------------------------------------------------------- scène Blender
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

def objet_maillage(nom, V, F):
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', (V * MM).astype(np.float32).ravel())
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype=np.int32))
    me.update(calc_edges=True); me.validate()
    ob = bpy.data.objects.new(nom, me); scene.collection.objects.link(ob)
    return ob

def actif(ob):
    for o in list(bpy.context.selected_objects): o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)

# garde seulement le plus gros morceau (pas de bulles isolées)
def plus_gros_morceau(V, F):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(V)
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]]])
    _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
    cnt = np.bincount(lab, minlength=n)
    garde = lab == np.argmax(cnt)
    Fk = F[garde[F[:, 0]]]
    return Fk
F = plus_gros_morceau(V, F)
haut = objet_maillage('zombie_fin', V, F)
del V, F
actif(haut)
bm = bmesh.new(); bm.from_mesh(haut.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(haut.data); bm.free()
m = haut.modifiers.new('lisse', 'SMOOTH'); m.factor = 0.5; m.iterations = 2
bpy.ops.object.modifier_apply(modifier='lisse')
for p in haut.data.polygons: p.use_smooth = True

# ---------------------------------------------------------------- outils d'aperçu (Cycles, un seul fil)
def preparer_rendu(echant=16):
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
        ld = bpy.data.lights.new(nom, 'AREA'); ld.energy = energie * K * K; ld.color = couleur; ld.size = taille * K
        lo_ = bpy.data.objects.new(nom, ld); scene.collection.objects.link(lo_); lo_.location = Vector(pos) * K
        lo_.rotation_euler = (Vector(cible) * K - Vector(pos) * K).to_track_quat('-Z', 'Y').to_euler()
    lampe('cle', (-2.2, -2.6, 3.0), 320, (1.0, 0.88, 0.75), 1.2)
    lampe('remplissage', (2.8, -1.6, 1.4), 70, (0.7, 0.8, 1.0), 2.0)
    lampe('contre', (0.8, 3.0, 2.6), 300, (0.85, 0.9, 1.0), 1.0)
    bpy.ops.mesh.primitive_plane_add(size=14 * K, location=(0, 0, 0))
    sol = bpy.context.active_object; sol.name = 'sol_apercu'
    ms = bpy.data.materials.new('sol'); ms.use_nodes = True
    pbs = ms.node_tree.nodes.get('Principled BSDF'); pbs.inputs['Base Color'].default_value = (0.09, 0.085, 0.08, 1); pbs.inputs['Roughness'].default_value = 0.9
    sol.data.materials.append(ms)
    # repère de taille humaine : une silhouette de 1,80 m (gris clair) à côté
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.16, depth=1.55, location=(-1.1 * K - 0.4, 0.3, 0.775))
    rep = bpy.context.active_object; rep.name = 'repere_humain'
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(-1.1 * K - 0.4, 0.3, 1.68))
    rep2 = bpy.context.active_object; rep2.name = 'repere_tete'
    mr_ = bpy.data.materials.new('repere'); mr_.use_nodes = True
    mr_.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (0.35, 0.36, 0.4, 1)
    rep.data.materials.append(mr_); rep2.data.materials.append(mr_)
    cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); scene.collection.objects.link(cam)
    scene.camera = cam
    return cam

def photo(cam, dossier, nom, pos, cible, focale, echelle=True):
    k = K if echelle else 1.0
    cam.location = Vector(pos) * k; cam.data.lens = focale
    cam.rotation_euler = (Vector(cible) * k - Vector(pos) * k).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = os.path.join(dossier, nom + '.png')
    bpy.ops.render.render(write_still=True)
    note('aperçu', nom)

HT = depuis_tete(G, (0, -40, 1690))      # milieu du visage (repère humain, mm)
if FORME:
    os.makedirs(FORME, exist_ok=True)
    argile = bpy.data.materials.new('argile'); argile.use_nodes = True
    pa = argile.node_tree.nodes.get('Principled BSDF'); pa.inputs['Base Color'].default_value = (0.5, 0.48, 0.45, 1); pa.inputs['Roughness'].default_value = 0.6
    haut.data.materials.append(argile)
    cam = preparer_rendu(12)
    photo(cam, FORME, 'forme-face', (0.5, -4.4, 1.1), (-0.3, 0, 0.92), 45)
    photo(cam, FORME, 'forme-profil', (4.4, -0.4, 1.1), (0, 0, 0.92), 45)
    photo(cam, FORME, 'forme-dos', (-0.4, 4.4, 1.1), (-0.3, 0, 0.92), 45)
    photo(cam, FORME, 'forme-visage', (0.25, -0.8 + HT[1] * 0.001, HT[2] * 0.001 + 0.05), (0, HT[1] * 0.001, HT[2] * 0.001 - 0.02), 70)
    note('forme seulement : fini')
    sys.exit(0)

# ---------------------------------------------------------------- 2. maillage du jeu (décimé)
def decimer(ob, cible):
    actif(ob)
    m = ob.modifiers.new('deci', 'DECIMATE'); m.ratio = min(1.0, cible / len(ob.data.polygons)); m.use_collapse_triangulate = True
    while ob.modifiers[0].name != 'deci':
        bpy.ops.object.modifier_move_up(modifier='deci')
    bpy.ops.object.modifier_apply(modifier='deci')

bas = haut.copy(); bas.data = haut.data.copy(); bas.name = 'zombie_' + GAB; bas.data.name = 'zombie_' + GAB
scene.collection.objects.link(bas)
decimer(bas, 60000)
decimer(bas, TRIS_JEU)
note('maillage du jeu : %d triangles' % len(bas.data.polygons))

# ---------------------------------------------------------------- 3. attributs du maillage fin (pour la cuisson)
Vh = np.empty(len(haut.data.vertices) * 3, np.float32); haut.data.vertices.foreach_get('co', Vh)
Vh = Vh.reshape(-1, 3) / MM
ATT = {}
for i in range(0, len(Vh), 250000):
    a = attributs_g(G, Vh[i:i + 250000])
    for k_, v in a.items(): ATT.setdefault(k_, []).append(v.astype(np.float32))
for k_, v in ATT.items():
    at = haut.data.attributes.new(k_, 'FLOAT', 'POINT'); at.data.foreach_set('value', np.concatenate(v))
del ATT
note('attributs du maillage fin')

# ---------------------------------------------------------------- 4. dépliage UV (tête et mains agrandies : plus de pixels)
actif(bas)
Vb0 = np.empty(len(bas.data.vertices) * 3, np.float32); bas.data.vertices.foreach_get('co', Vb0)
Vb0 = Vb0.reshape(-1, 3)
Vt = Vb0.copy() / MM
ct = depuis_tete(G, (0, -10, 1660))
zcou = depuis_tete(G, (0, 0, 1560))[2]
wt = sstep(zcou - 20, zcou + 20, Vt[:, 2])[:, None] * (np.abs(Vt[:, 0]) < 150)[:, None]
Vt = Vt + wt * (Vt - ct) * 1.1
bas.data.vertices.foreach_set('co', (Vt * MM).astype(np.float32).ravel())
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
vmm = N.n.new('ShaderNodeVectorMath'); vmm.operation = 'SCALE'; N.l.new(geo.outputs['Position'], vmm.inputs[0]); vmm.inputs['Scale'].default_value = 1.0 / MM
Pmm = vmm.outputs[0]
NOMS_A = ('chemise', 'pantalon', 'ceinture', 'boucle', 'chaussure', 'bretelle', 'chair', 'dents', 'oeil', 'plaie', 'sang',
          'sale', 'sombre', 'peau', 'cheveux', 'pustule', 'ventre')
A_ = {k_: N.attr(k_) for k_ in NOMS_A}
n_fin = N.bruit(Pmm, 0.9, 6, 0.6)
n_moy = N.bruit(Pmm, 0.08, 4, 0.55)
n_gros = N.bruit(Pmm, 0.02, 3, 0.5)
n_trame = N.bruit(Pmm, 2.2, 3, 0.4)
v1 = N.veines(Pmm, 0.025); v2 = N.veines(Pmm, 0.06)
veine = N.m('MAXIMUM', N.m('SUBTRACT', 1.0, N.lisse(v1, 0.0, 0.035)), N.m('MULTIPLY', N.m('SUBTRACT', 1.0, N.lisse(v2, 0.0, 0.05)), 0.6))
veine = N.m('MULTIPLY', veine, N.lisse(n_gros, 0.5, 0.8))
# sur le ventre du gonflé : veines violacées partout, bien visibles
veine = N.m('MAXIMUM', veine, N.m('MULTIPLY', A_['ventre'], N.m('SUBTRACT', 1.0, N.lisse(N.veines(Pmm, 0.03), 0.0, 0.05))))
n_crasse = N.bruit(Pmm, 0.035, 4, 0.6)
P0, P1, P2 = G['peau']
c_peau = N.mix(n_moy, srgb(P0), srgb(P1))
c_peau = N.mix(N.m('MULTIPLY', N.lisse(n_gros, 0.55, 0.75), 0.65), c_peau, srgb(P2))
c_peau = N.mix(N.m('MULTIPLY', N.lisse(n_moy, 0.62, 0.8), 0.35), c_peau, srgb('#7f7a5c'))
c_peau = N.mix(N.m('MULTIPLY', N.lisse(n_crasse, 0.5, 0.75), 0.55), c_peau, srgb('#352f25'))
c_peau = N.mix(N.m('MULTIPLY', veine, 0.45), c_peau, srgb('#3a2a3e' if GAB == 'gonfle' else '#2c3534'))
# ventre tendu : plus clair, luisant, jaunâtre
c_peau = N.mix(N.m('MULTIPLY', A_['ventre'], 0.45), c_peau, srgb('#9c9a62'))
c_peau = N.mix(N.m('MULTIPLY', A_['sombre'], 0.9), c_peau, srgb('#1a1412'))
c_chev = N.mix(N.bruit(Pmm, 3.0, 2, 0.5), srgb('#1c1915'), srgb('#3a342b'))
c_peau = N.mix(N.lisse(A_['cheveux'], 0.2, 0.6), c_peau, c_chev)
c_plaie = N.mix(n_fin, srgb('#2a0806'), srgb('#5e130d'))
c_plaie = N.mix(N.lisse(n_moy, 0.55, 0.7), c_plaie, srgb('#2a120c'))
c_chair = N.mix(n_fin, srgb('#2a0907'), srgb('#4e120d'))
c_dents = N.mix(n_fin, srgb('#6f603f'), srgb('#9c8c64'))
c_oeil = N.mix(n_fin, srgb('#6a6650'), srgb('#8c876c'))
c_pus = N.mix(n_fin, srgb('#9db52a'), srgb('#d5e05a'))
C0, C1 = G['chem']; Q0, Q1 = G['pant']
c_chem = N.mix(n_trame, srgb(C0), srgb(C1))
c_pant = N.mix(n_trame, srgb(Q0), srgb(Q1))
crasse = N.m('MULTIPLY', N.lisse(n_gros, 0.4, 0.75), 0.55)
c_chem = N.mix(crasse, c_chem, srgb('#8c8474'))
c_pant = N.mix(crasse, c_pant, srgb('#857d6c'))
c_ch = N.mix(n_moy, srgb('#2a211a'), srgb('#46372a'))
if G['chaussure'] == 'basket':
    c_ch = N.mix(n_moy, srgb('#8a8a86'), srgb('#a9a8a2'))
c_ceint = N.mix(n_fin, srgb('#241a14'), srgb('#3a2a1f'))
c_bret = N.mix(n_trame, srgb('#5a4a2c'), srgb('#6e5a36'))
c_boucle = srgb('#77705f')
col = c_peau
col = N.mix(A_['plaie'], col, c_plaie)
col = N.mix(A_['chair'], col, c_chair)
col = N.mix(A_['dents'], col, c_dents)
col = N.mix(A_['oeil'], col, c_oeil)
col = N.mix(A_['pustule'], col, c_pus)
col = N.mix(A_['chemise'], col, c_chem)
col = N.mix(A_['pantalon'], col, c_pant)
col = N.mix(A_['chaussure'], col, c_ch)
col = N.mix(A_['ceinture'], col, c_ceint)
col = N.mix(A_['bretelle'], col, c_bret)
col = N.mix(A_['boucle'], col, c_boucle)
sale = N.m('MULTIPLY', A_['sale'], N.m('ADD', 0.45, N.m('MULTIPLY', n_moy, 0.6)))
col = N.mix(N.m('MINIMUM', sale, 0.85), col, srgb('#4a3e2e'))
sang = N.m('MULTIPLY', A_['sang'], N.lisse(N.m('ADD', n_moy, N.m('MULTIPLY', A_['sang'], 0.5)), 0.35, 0.6))
c_sang = N.mix(N.lisse(n_gros, 0.3, 0.7), srgb('#4a0e09'), srgb('#230705'))
col = N.mix(sang, col, c_sang)
tis = N.m('ADD', A_['chemise'], A_['pantalon'])
rg = N.m('ADD', 0.52, N.m('MULTIPLY', n_moy, 0.18))
rg = N.mixf(A_['ventre'], rg, 0.30)
rg = N.mixf(tis, rg, N.m('ADD', 0.86, N.m('MULTIPLY', n_trame, 0.1)))
rg = N.mixf(A_['chaussure'], rg, N.m('ADD', 0.5, N.m('MULTIPLY', n_moy, 0.25)))
rg = N.mixf(A_['ceinture'], rg, 0.55); rg = N.mixf(A_['boucle'], rg, 0.35); rg = N.mixf(A_['bretelle'], rg, 0.8)
rg = N.mixf(N.m('MAXIMUM', A_['plaie'], A_['chair']), rg, 0.28)
rg = N.mixf(A_['pustule'], rg, 0.22)
rg = N.mixf(A_['cheveux'], rg, 0.75); rg = N.mixf(A_['oeil'], rg, 0.18); rg = N.mixf(A_['dents'], rg, 0.4)
rg = N.mixf(N.m('MULTIPLY', sang, 0.8), rg, 0.32)
# masque des vêtements : 1 chemise, 0,5 pantalon, 0 le reste (peau, chaussures, ceinture, bretelles)
masque = N.m('ADD', A_['chemise'], N.m('MULTIPLY', A_['pantalon'], 0.5))
# lueur des pustules (gonflé) : le jeu peut la faire pulser
lueur = N.mix(N.m('MULTIPLY', A_['pustule'], N.lisse(n_fin, 0.3, 0.7)), srgb('#000000'), srgb('#7a9a10'))
h = N.m('MULTIPLY', n_fin, N.m('MULTIPLY', A_['peau'], 0.18))
h = N.m('ADD', h, N.m('MULTIPLY', veine, N.m('MULTIPLY', A_['peau'], N.m('ADD', 0.25, N.m('MULTIPLY', A_['ventre'], 0.35)))))
h = N.m('ADD', h, N.m('MULTIPLY', N.m('ADD', N.m('MULTIPLY', n_trame, 0.16), N.m('MULTIPLY', n_moy, 0.6)), tis))
h = N.m('ADD', h, N.m('MULTIPLY', N.bruit(Pmm, 0.35, 5, 0.7), N.m('MULTIPLY', N.m('MAXIMUM', A_['plaie'], A_['chair']), 1.2)))
h = N.m('ADD', h, N.m('MULTIPLY', n_moy, N.m('MULTIPLY', A_['chaussure'], 0.4)))
h = N.m('ADD', h, N.m('MULTIPLY', N.bruit(Pmm, 3.0, 2, 0.5), N.m('MULTIPLY', A_['cheveux'], 0.3)))
h = N.m('MULTIPLY', h, MM)
bump = N.n.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0; bump.inputs['Strength'].default_value = 1.0
N.l.new(h, bump.inputs['Height'])
emis = N.n.new('ShaderNodeEmission')
bsdf = N.n.new('ShaderNodeBsdfPrincipled'); N.l.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
sortie = N.n.new('ShaderNodeOutputMaterial')
haut.data.materials.append(src)
SRC = dict(col=col, rg=rg, masque=masque, lueur=lueur, emis=emis, bsdf=bsdf, out=sortie)

# ---------------------------------------------------------------- 6. matériau du jeu et cuisson
LUEUR = GAB == 'gonfle'
def image(nom, couleur):
    im = bpy.data.images.new(nom, TEX, TEX, alpha=False)
    im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
    return im
pre = 'zombie_%s_' % GAB
IM = dict(col=image(pre + 'couleur', True), rg=image(pre + 'rugosite', False), nrm=image(pre + 'normales', False),
          ao=image(pre + 'ao', False), masque=image(pre + 'masque', False))
if LUEUR: IM['lueur'] = image(pre + 'lueur', True)
jeu = bpy.data.materials.new('zombie_' + GAB)
G_ = Noeuds(jeu)
pb = G_.n.new('ShaderNodeBsdfPrincipled'); out = G_.n.new('ShaderNodeOutputMaterial')
G_.l.new(pb.outputs[0], out.inputs['Surface'])
pb.inputs['Metallic'].default_value = 0.0
TN = {}
for k_, im in IM.items():
    nd = G_.n.new('ShaderNodeTexImage'); nd.image = im; TN[k_] = nd
G_.l.new(TN['col'].outputs['Color'], pb.inputs['Base Color'])
spl = G_.n.new('ShaderNodeSeparateColor'); G_.l.new(TN['rg'].outputs['Color'], spl.inputs[0]); G_.l.new(spl.outputs[1], pb.inputs['Roughness'])
nm = G_.n.new('ShaderNodeNormalMap'); G_.l.new(TN['nrm'].outputs['Color'], nm.inputs['Color']); G_.l.new(nm.outputs[0], pb.inputs['Normal'])
if LUEUR:
    G_.l.new(TN['lueur'].outputs['Color'], pb.inputs['Emission Color']); pb.inputs['Emission Strength'].default_value = 1.0
jeu.use_backface_culling = True
bas.data.materials.clear(); bas.data.materials.append(jeu)

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1
CAGE, RAYON = 0.014 * K, 0.03 * K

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
if LUEUR: cuire('EMIT', 'lueur', 2)
cuire('NORMAL', 'NORMAL', 4)
scene.world.light_settings.distance = 0.04 * K
cuire('AO', 'AO', 6)
NPX = TEX * TEX * 4
def px(im):
    a = np.empty(NPX, np.float32); im.pixels.foreach_get(a); return a
pc, prg, pao, pms = px(IM['col']), px(IM['rg']), px(IM['ao']), px(IM['masque'])
f = 0.55 + 0.45 * pao[0::4]
for c in range(3): pc[c::4] *= f
IM['col'].pixels.foreach_set(pc)
rgo = prg.copy(); rgo[0::4] = pms[0::4]; rgo[2::4] = 0.0; rgo[3::4] = 1.0
IM['rg'].pixels.foreach_set(rgo)
for k_ in ('ao', 'masque'):
    jeu.node_tree.nodes.remove(TN[k_]); bpy.data.images.remove(IM[k_]); del IM[k_]
for k_ in list(IM.keys()):
    IM[k_].pack()
    if APERCUS:
        os.makedirs(APERCUS, exist_ok=True)
        IM[k_].save(filepath=os.path.join(APERCUS, 'tex-%s.png' % k_))
bpy.data.objects.remove(haut)
note('textures faites')

# ---------------------------------------------------------------- 7. squelette
zH, zS = G['H'][2], G['S'][2]
TB = depuis_tete(G, (0, -4, 1585)); TT = depuis_tete(G, (0, -6, 1760))
JH = depuis_tete(G, PIVOT_M)
JT = depuis_tete(G, PIVOT_M + rot((1, 0, 0), G['bouche']) @ (np.array([0, -84, 1566.0]) - PIVOT_M))
OS = [('bassin', (0, 14, zH + 35), (0, 18, zH + 165), (0, -1, 0), None),
      ('colonne', (0, 18, zH + 165), (0, 24, zH + 330), (0, -1, 0), 'bassin'),
      ('torse', (0, 24, zH + 330), (0, 14, zS + 32), (0, -1, 0), 'colonne'),
      ('cou', (0, 14, zS + 32), tuple(TB), (0, -1, 0), 'torse'),
      ('tete', tuple(TB), tuple(TT), (0, -1, 0), 'cou'),
      ('machoire', tuple(JH), tuple(JT), (0, 0, 1), 'tete')]
for s, C in COTES:
    c = 'g' if s > 0 else 'd'
    OS += [('epaule_' + c, (s * 28, 16, zS + 20), tuple(C['S']), (0, 0, 1), 'torse'),
           ('bras_' + c, tuple(C['S']), tuple(C['E']), (0, -1, 0), 'epaule_' + c),
           ('avantbras_' + c, tuple(C['E']), tuple(C['W']), (0, -1, 0), 'bras_' + c),
           ('main_' + c, tuple(C['W']), tuple(C['Hn']), (0, -1, 0), 'avantbras_' + c),
           ('cuisse_' + c, tuple(C['H']), tuple(C['K']), (0, -1, 0), 'bassin'),
           ('tibia_' + c, tuple(C['K']), tuple(C['A']), (0, -1, 0), 'cuisse_' + c),
           ('pied_' + c, tuple(C['A']), tuple(C['T']), (0, 0, 1), 'tibia_' + c)]
if 'ventre' in G:
    vc = np.array(G['ventre'][0], float)
    OS.append(('ventre', tuple(vc + np.array([0, 60, 0])), tuple(vc + np.array([0, -200, 0])), (0, 0, 1), 'colonne'))
OSD = {o[0]: o for o in OS}
noms = [o[0] for o in OS]

def cadre(nom):
    _, h, t, up, _ = OSD[nom]
    yv = nrm(np.array(t, float) - h); zv = np.array(up, float); zv = nrm(zv - yv * (zv @ yv)); xv = np.cross(yv, zv)
    return np.stack([xv, yv, zv], 1), np.array(h, float)
RF = {n: cadre(n) for n in noms}

arm_d = bpy.data.armatures.new('squelette'); arm = bpy.data.objects.new('squelette_' + GAB, arm_d)
scene.collection.objects.link(arm); actif(arm)
bpy.ops.object.mode_set(mode='EDIT')
for nom, h, t, up, par in OS:
    eb = arm_d.edit_bones.new(nom)
    eb.head = Vector(np.array(h) * MM); eb.tail = Vector(np.array(t) * MM)
    eb.align_roll(Vector(up))
    if par: eb.parent = arm_d.edit_bones[par]
    eb.use_deform = True
bpy.ops.object.mode_set(mode='OBJECT')

# ---------------------------------------------------------------- 8. poids de peau
def param_chaine(P, pts):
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
    R, _ = anatomie(G, Vmm.astype(np.float32))
    x, y, z = Vmm[:, 0], Vmm[:, 1], Vmm[:, 2]
    grp = [R['tronc_lisse'], R['cou'], np.minimum(R['tete'], R['tete_sans_yeux']), R['machoire'],
           R['bras+1'], R['bras-1'], np.minimum(R['jambe+1'], R['chaussure+1']), np.minimum(R['jambe-1'], R['chaussure-1'])]
    grp = np.stack(grp, 1)
    tau = 5.0 * (1.6 if GAB == 'costaud' else 1.0)
    gw = np.exp(-(grp - grp.min(1, keepdims=True)) / tau); gw /= gw.sum(1, keepdims=True)
    W = {n: np.zeros(len(Vmm)) for n in noms}
    z1 = zH + 165; z2 = zH + 330; zc = zS + 32; zt = TB[2]
    g = gw[:, 0]
    wb = 1 - sstep(z1 - 60, z1 + 30, z); wt = sstep(z2 - 50, z2 + 60, z); wc = np.clip(1 - wb - wt, 0, 1)
    W['bassin'] += g * wb; W['colonne'] += g * wc
    sx = G['S'][0]
    for s in (1, -1):
        c = 'g' if s > 0 else 'd'
        we = sstep(sx * 0.42, sx * 0.85, s * x) * sstep(zS - 80, zS + 10, z) * (s * x > 0)
        W['epaule_' + c] += g * wt * we
    W['torse'] += g * wt * (1 - sstep(sx * 0.42, sx * 0.85, np.abs(x)) * sstep(zS - 80, zS + 10, z))
    if 'ventre' in G:
        v = sstep(20, -30, R['ventre_seul'] - R['tronc_sans_ventre']) * gw[:, 0]
        for n in ('bassin', 'colonne', 'torse'): W[n] *= (1 - v)
        W['ventre'] += v
    g = gw[:, 1]
    a = sstep(zc, zc + 60, z); b = sstep(zt - 15, zt + 27, z)
    W['torse'] += g * (1 - a); W['cou'] += g * (a - b); W['tete'] += g * b
    W['tete'] += gw[:, 2]
    W['machoire'] += gw[:, 3]
    for i, (s, C) in enumerate(COTES):
        c = 'g' if s > 0 else 'd'
        g = gw[:, 4 + i]
        L1 = np.linalg.norm(C['E'] - C['S']); L2 = np.linalg.norm(C['W'] - C['E'])
        sb = param_chaine(Vmm, [C['S'], C['E'], C['W'], C['Hn']])
        rr = G['bras_r'][0]
        a = sstep(-55 * rr / 40, 15, sb); b = sstep(L1 - 32, L1 + 28, sb); cc = sstep(L1 + L2 - 22, L1 + L2 + 16, sb)
        W['epaule_' + c] += g * (1 - a); W['bras_' + c] += g * (a - b); W['avantbras_' + c] += g * (b - cc); W['main_' + c] += g * cc
        g = gw[:, 6 + i]
        L1 = np.linalg.norm(C['K'] - C['H']); L2 = np.linalg.norm(C['A'] - C['K'])
        sj = param_chaine(Vmm, [C['H'], C['K'], C['A']])
        a = sstep(-90, 10, sj); b = sstep(L1 - 38, L1 + 34, sj)
        za = C['A'][2]
        cc = np.maximum(sstep(L1 + L2 - 30, L1 + L2 + 15, sj), sstep(za + (60 if G['chaussure'] == 'botte' else 43), za - 2, z))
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
Vb = Vb.reshape(-1, 3) / MM
poids(Vb, bas)
note('poids de peau')

loin = bas.copy(); loin.data = bas.data.copy(); loin.name = 'zombie_%s_loin' % GAB; loin.data.name = loin.name
scene.collection.objects.link(loin)
decimer(loin, TRIS_LOIN)
note('maillage loin : %d triangles' % len(loin.data.polygons))

# ---------------------------------------------------------------- 9. poses (cinématique en numpy) et animations
I3 = np.eye(3)
def E(x=0.0, y=0.0, z=0.0):
    """Rotation en degrés : x > 0 penche le haut vers l'avant."""
    return rot((0, 0, 1), z) @ rot((0, 1, 0), y) @ rot((1, 0, 0), x)

def arc(a, b):
    a = nrm(a); b = nrm(b); ax = np.cross(a, b); sn = np.linalg.norm(ax)
    if sn < 1e-8: return I3.copy()
    return rot(ax, math.degrees(math.atan2(sn, a @ b)))

class Pose:
    def __init__(self):
        self.L = {}; self.dep = np.zeros(3); self.h = 0.0; self.S = {}; self.mode = 'pieds'
    def copie(self):
        P = Pose(); P.L = dict(self.L); P.dep = self.dep.copy(); P.h = self.h; P.S = dict(self.S); P.mode = self.mode
        return P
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

fch = {'botte': 1.22, 'basket': 0.98, 'soulier': 1.0}[G['chaussure']]
SEMELLE = {}
for s, C in COTES:
    c = 'g' if s > 0 else 'd'
    A_p, T_p = C['A'], C['T']
    SEMELLE[c] = [np.array([A_p[0], A_p[1] + 62 * fch, 2.0]), np.array([T_p[0], T_p[1] + 68, 2.0]), np.array([T_p[0], T_p[1] - 50 * fch, 6.0])]
tr0 = G['tronc'][0][1]
RAYONS = dict(bassin=tr0[0] * 0.75, colonne=tr0[0] * 0.7, torse=tr0[0] * 0.72, cou=G['cou'][2], tete=88 * G['hs'], machoire=25, ventre=G.get('ventre', ((0,), (60,)))[1][0] * 0.9)
for c in 'gd':
    RAYONS.update({'epaule_' + c: G['bras_r'][0], 'bras_' + c: G['bras_r'][0] * 0.9, 'avantbras_' + c: G['avb_r'][0], 'main_' + c: 22 * G['main'],
                   'cuisse_' + c: G['cuisse_r'][0] * 0.8, 'tibia_' + c: G['tibia_r'][0], 'pied_' + c: 30 * fch})

def bas_du_corps(D):
    zmin = 1e9
    for nom, h, t, _, _ in OS:
        M, tt = D[nom]
        for u in (0.0, 0.5, 1.0):
            p = M @ (np.array(h, float) * (1 - u) + np.array(t, float) * u) + tt
            zmin = min(zmin, p[2] - RAYONS[nom] * (0.6 if nom.startswith(('main', 'pied')) else 1.0))
    return zmin

def au_sol(pose):
    """pieds : semelles sur le sol (plus pose.h en l'air) ; pose : le point le plus bas du corps sur le sol ;
    hors : seulement rien sous le sol."""
    D = fk(pose)
    if pose.mode == 'pieds':
        zmin = min((D['pied_' + c][0] @ p + D['pied_' + c][1])[2] for c in 'gd' for p in SEMELLE[c])
        pose.dep[2] -= zmin - pose.h
    elif pose.mode == 'pose':
        pose.dep[2] -= bas_du_corps(D)
    else:
        zmin = bas_du_corps(D)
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

def melange(A, B, t):
    P = Pose()
    for n in noms:
        qa = Matrix(A.L.get(n, I3).tolist()).to_quaternion(); qb = Matrix(B.L.get(n, I3).tolist()).to_quaternion()
        P.L[n] = np.array(qa.slerp(qb, t).to_matrix())
    P.dep = A.dep * (1 - t) + B.dep * t
    P.h = A.h * (1 - t) + B.h * t
    for n in set(A.S) | set(B.S):
        P.S[n] = A.S.get(n, 1.0) * (1 - t) + B.S.get(n, 1.0) * t
    P.mode = B.mode if t > 0.5 else A.mode
    if A.mode != B.mode: P.mode = 'pose' if 'pose' in (A.mode, B.mode) else 'hors'
    return P

def cles(liste, t):
    for i in range(len(liste) - 1):
        t0, A, _ = liste[i]; t1, B, mode = liste[i + 1]
        if t <= t1 or i == len(liste) - 2:
            u = min(1.0, max(0.0, (t - t0) / (t1 - t0)))
            u = u * u * (3 - 2 * u) if mode == 'doux' else (u * u if mode == 'chute' else (1 - (1 - u) ** 2 if mode == 'freine' else u))
            P = melange(A, B, u)
            if A.mode == B.mode == 'pieds': P.mode = 'pieds'
            return au_sol(P)

def fige(P, mode=None, dep=None, h=None):
    if mode: P.mode = mode
    if dep is not None: P.dep = np.array(dep, float)
    if h is not None: P.h = h
    return au_sol(P)

exec(compile(open(os.path.join(ICI, 'zombies-types-anims.py'), encoding='utf-8').read(), 'zombies-types-anims.py', 'exec'), globals())
ANIMS = ANIMATIONS[GAB]()

def quat(Mx):
    return Matrix(Mx.tolist()).to_quaternion()

arm.animation_data_create()
ACTIONS = {}
for nom_, nf_, fn in ANIMS:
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
        pbb.location = Vector(RF['bassin'][0].T @ P.dep * MM)
        pbb.keyframe_insert('location', frame=f)
        if 'ventre' in OSD:
            pv = arm.pose.bones['ventre']; sc = P.S.get('ventre', 1.0)
            pv.scale = Vector((sc, sc * 1.05, sc)); pv.keyframe_insert('scale', frame=f)
    ACTIONS[nom_] = act
    note('animation %s : %d images (%.2f s)' % (nom_, nf_, nf_ / FPS))
scene.render.fps = FPS

arm.animation_data.action = ACTIONS[ANIMS[0][0]]
scene.frame_set(8); bpy.context.view_layer.update()
Dv_ = fk(ANIMS[0][2](8 / ANIMS[0][1])); ecart = 0.0
for n in noms:
    t_np = Dv_[n][0] @ np.array(OSD[n][2], float) + Dv_[n][1]
    ecart = max(ecart, np.linalg.norm(np.array(arm.matrix_world @ arm.pose.bones[n].tail) / MM - t_np))
note('écart cinématique numpy / Blender : %.3f mm' % ecart)
# vitesse au sol de la boucle de déplacement (pied d'appui qui recule)
nom0, nf0, fn0 = ANIMS[0]
ys = np.array([(lambda D: (D['pied_g'][0] @ SEMELLE['g'][1] + D['pied_g'][1])[1])(fk(fn0(f / nf0))) for f in range(nf0)])
note('%s : environ %.2f m par cycle de %.2f s, soit %.2f m/s (à l\'échelle du modèle)' % (nom0, 2 * np.ptp(ys) * MM, nf0 / FPS, 2 * np.ptp(ys) * MM / (nf0 / FPS)))

# ---------------------------------------------------------------- 10. export GLB
os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
arm.animation_data.action = None
for pbn in arm.pose.bones:
    pbn.rotation_quaternion = Quaternion(); pbn.location = Vector(); pbn.scale = Vector((1, 1, 1))
for o in list(bpy.context.selected_objects): o.select_set(False)
for o in (arm, bas, loin): o.select_set(True)
bpy.context.view_layer.objects.active = arm
# repères pour le jeu (userData du nœud du squelette dans Three.js)
arm['gabarit'] = GAB; arm['echelle_type'] = K; arm['hauteur_m'] = round(float(TT[2] * MM), 3)
bpy.ops.export_scene.gltf(export_extras=True, filepath=SORTIE, export_format='GLB', use_selection=True,
                          export_image_format='JPEG', export_jpeg_quality=88, export_image_quality=88,
                          export_animations=True, export_animation_mode='ACTIONS', export_skins=True,
                          export_yup=True, export_apply=False, export_force_sampling=True)
# L'exportateur glTF refait l'image métal-rugosité (R mis à 1) : on remet la nôtre, R = masque des vêtements.
def remplacer_image_glb(chemin, nom, octets):
    b = open(chemin, 'rb').read()
    lj = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20 + lj])
    o_bin = 20 + lj + 8; BIN = b[o_bin:o_bin + struct.unpack('<I', b[20 + lj:24 + lj])[0]]
    cible = [im['bufferView'] for im in J['images'] if im.get('name') == nom]
    assert len(cible) == 1, (nom, [im.get('name') for im in J['images']])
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
from PIL import Image as PILImage
img = (np.clip(rgo.reshape(TEX, TEX, 4)[::-1, :, :3], 0, 1) * 255 + 0.5).astype(np.uint8)
tampon = io.BytesIO(); PILImage.fromarray(img).save(tampon, 'JPEG', quality=90, subsampling=0)
remplacer_image_glb(SORTIE, pre + 'rugosite', tampon.getvalue())
note('GLB écrit : %s (%.2f Mo), jeu %d triangles, loin %d triangles' % (SORTIE, os.path.getsize(SORTIE) / 1e6, len(bas.data.polygons), len(loin.data.polygons)))

# ---------------------------------------------------------------- 11. aperçus rendus avec Cycles
if APERCUS:
    loin.hide_render = True
    nd = jeu.node_tree.nodes
    tc = nd.new('ShaderNodeTexImage'); tc.image = IM['rg']
    sp2 = nd.new('ShaderNodeSeparateColor'); jeu.node_tree.links.new(tc.outputs['Color'], sp2.inputs[0])
    mr = nd.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.7; mr.inputs['From Max'].default_value = 0.9
    jeu.node_tree.links.new(sp2.outputs[0], mr.inputs['Value'])
    mp = nd.new('ShaderNodeMapRange'); mp.inputs['From Min'].default_value = 0.3; mp.inputs['From Max'].default_value = 0.45
    jeu.node_tree.links.new(sp2.outputs[0], mp.inputs['Value'])
    m1 = nd.new('ShaderNodeMix'); m1.data_type = 'RGBA'; m1.blend_type = 'MULTIPLY'
    jeu.node_tree.links.new(mp.outputs[0], m1.inputs[0]); jeu.node_tree.links.new(TN['col'].outputs['Color'], m1.inputs[6])
    m1.inputs[7].default_value = (0.30, 0.34, 0.45, 1) if GAB == 'costaud' else (0.45, 0.36, 0.25, 1)
    m2 = nd.new('ShaderNodeMix'); m2.data_type = 'RGBA'; m2.blend_type = 'MULTIPLY'
    jeu.node_tree.links.new(mr.outputs[0], m2.inputs[0]); jeu.node_tree.links.new(m1.outputs[2], m2.inputs[6])
    m2.inputs[7].default_value = {'costaud': (0.75, 0.32, 0.10, 1), 'coureur': (0.12, 0.30, 0.65, 1), 'gonfle': (0.55, 0.52, 0.45, 1)}[GAB]
    jeu.node_tree.links.new(m2.outputs[2], pb.inputs['Base Color'])
    cam = preparer_rendu(16)
    def poser(action, frame):
        arm.animation_data.action = ACTIONS[action]; scene.frame_set(frame); bpy.context.view_layer.update()
    marche = ANIMS[0][0]
    poser(marche, 0)
    photo(cam, APERCUS, 'face', (0.3, -4.4, 1.05), (-0.3, -0.1, 0.9), 45)
    photo(cam, APERCUS, 'profil', (4.4, -0.3, 1.05), (0, -0.1, 0.9), 45)
    photo(cam, APERCUS, 'dos', (-0.3, 4.4, 1.05), (-0.3, 0, 0.9), 45)
    for nom_, fr_, pos_, cib_ in APERCUS_ANIM[GAB]:
        poser(nom_, fr_)
        photo(cam, APERCUS, '%s-%d' % (nom_, fr_), pos_, cib_, 45)
note('fini')
