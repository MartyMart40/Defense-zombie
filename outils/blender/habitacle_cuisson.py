# Cuisson des textures de l'habitacle (lu par outils/blender/habitacle.py, dans son espace de noms : OBJ, MATS, ETIQ,
# TRAITS, COUL, RUG, MET, GENRES, TEX, srgb, note, scene, APERCUS).
# Une seule texture pour toute la structure (et les socles, les aiguilles) : couleur (avec ombre de cavité, usure des
# arêtes, crasse, coulures, pochoirs), rugosité et métal (une image, canaux vert et bleu comme glTF), normales.
import bpy, bmesh, math, os
from mathutils import Vector, Matrix
import numpy as np

DURS = [k for k in OBJ if k == 'structure' or k.startswith('socle_') or k.startswith('aiguille_')]

# ---------------------------------------------------------------- 1. dépliage UV commun (une seule image pour tout)
for o in list(bpy.context.selected_objects): o.select_set(False)
for k in DURS: OBJ[k].select_set(True)
bpy.context.view_layer.objects.active = OBJ['structure']
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0015, area_weight=0.0, scale_to_bounds=False)
bpy.ops.object.mode_set(mode='OBJECT')
# Plus de pixels pour ce qui est près de la caméra et face à elle : chaque îlot est agrandi selon sa distance au pilote
def poids_ilots(ob):
    me = ob.data; bm = bmesh.new(); bm.from_mesh(me); uvl = bm.loops.layers.uv.active
    bm.faces.ensure_lookup_table()
    # îlots : faces reliées par des sommets UV communs
    vu = set(); ilots = []
    cle = lambda l: (round(l[uvl].uv.x, 6), round(l[uvl].uv.y, 6), l.vert.index)
    for f in bm.faces:
        if f.index in vu: continue
        pile = [f]; vu.add(f.index); ilot = []
        while pile:
            g = pile.pop(); ilot.append(g)
            for l in g.loops:
                for e in (l.edge,):
                    for h in e.link_faces:
                        if h.index in vu: continue
                        # même îlot si les deux faces partagent les UV de l'arête
                        ok = False
                        for l2 in h.loops:
                            if l2.edge == e:
                                a = {cle(l), cle(l.link_loop_next)}; b = {cle(l2), cle(l2.link_loop_next)}
                                ok = a == b
                        if ok: vu.add(h.index); pile.append(h)
        ilots.append(ilot)
    lay = bm.faces.layers.float.get('mid')
    for ilot in ilots:
        c = sum((f.calc_center_median() for f in ilot), Vector((0, 0, 0))) / len(ilot)
        d = max(.35, c.length)
        k = max(.4, min(1.6, .75 / d))
        if c.y < -1.0 or c.y > .45: k *= .35          # plancher et plafond arrière : vus seulement en levant ou baissant les yeux
        g = int(round(ilot[0][lay])) if lay else 0
        if g in (3, 7, 8): k *= .4                     # caoutchouc et gaines : presque unis
        if g == 9: k *= .4                             # fond noir des écrans (caché par l'écran du jeu)
        cu = sum((l[uvl].uv.copy() for f in ilot for l in f.loops), Vector((0, 0))) / sum(len(f.loops) for f in ilot)
        for f in ilot:
            for l in f.loops: l[uvl].uv = cu + (l[uvl].uv - cu) * k
    bm.to_mesh(me); bm.free()
for k in DURS: poids_ilots(OBJ[k])
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.pack_islands(margin=0.002, rotate=True, scale=True)
bpy.ops.object.mode_set(mode='OBJECT')
note('UV faits')

# ---------------------------------------------------------------- 2. matériau de cuisson (procédural) et matériau du jeu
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
    def v(self, op, a, b=None, s=None):
        nd = self.n.new('ShaderNodeVectorMath'); nd.operation = op
        self._in(nd.inputs[0], a)
        if b is not None: self._in(nd.inputs[1], b)
        if s is not None: nd.inputs['Scale'].default_value = s
        return nd.outputs[1] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else nd.outputs[0]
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
    def bruit(self, vec, echelle, detail=4.0, rug=0.6):
        nd = self.n.new('ShaderNodeTexNoise'); self._in(nd.inputs['Vector'], vec)
        nd.inputs['Scale'].default_value = echelle; nd.inputs['Detail'].default_value = detail
        nd.inputs['Roughness'].default_value = rug
        return nd.outputs['Fac']
    def rampe(self, v, couleurs):
        """Rampe en escalier : genre (0..GENRES-1) -> valeur."""
        nd = self.n.new('ShaderNodeValToRGB'); r = nd.color_ramp; r.interpolation = 'CONSTANT'
        while len(r.elements) > 1: r.elements.remove(r.elements[-1])
        r.elements[0].position = 0.0; r.elements[0].color = couleurs[0]
        for i in range(1, len(couleurs)):
            e = r.elements.new((i - .5) / (len(couleurs) - 1)); e.color = couleurs[i]
        self._in(nd.inputs[0], self.m('DIVIDE', v, float(len(couleurs) - 1)))
        return nd.outputs[0]

S = bpy.data.materials.new('structure'); N = Noeuds(S)
geo = N.n.new('ShaderNodeNewGeometry'); P = geo.outputs['Position']; Nrm = geo.outputs['Normal']
at = N.n.new('ShaderNodeAttribute'); at.attribute_type = 'GEOMETRY'; at.attribute_name = 'mid'; MID = at.outputs['Fac']
eq = lambda g: N.m('COMPARE', MID, float(g), .1)
# usure des arêtes : écart entre la normale arrondie (nœud Biseau) et la vraie normale
bev = N.n.new('ShaderNodeBevel'); bev.samples = 8; bev.inputs['Radius'].default_value = .0035
arete = N.lisse(N.m('SUBTRACT', 1.0, N.v('DOT_PRODUCT', bev.outputs[0], Nrm)), .015, .12)
ao_n = N.n.new('ShaderNodeAmbientOcclusion'); ao_n.samples = 8; ao_n.inputs['Distance'].default_value = .05
AO = ao_n.outputs['AO']
n_fin = N.bruit(N.v('SCALE', P, s=1.0), 180, 6, .65)
n_moy = N.bruit(P, 18, 5, .6)
n_gros = N.bruit(P, 3.5, 3, .5)
# coulures verticales (axe y du jeu) : bruit étiré
Pc = N.v('MULTIPLY', P, (60.0, 2.5, 60.0))
n_coul = N.bruit(Pc, 1.0, 3, .5)
# éraflures : bruit fin très étiré dans deux sens
n_raye = N.m('MAXIMUM', N.bruit(N.v('MULTIPLY', P, (300.0, 12.0, 30.0)), 1.0, 2, .4), N.bruit(N.v('MULTIPLY', P, (14.0, 280.0, 40.0)), 1.0, 2, .4))
peint = N.m('MAXIMUM', N.m('MAXIMUM', eq(0), eq(1)), N.m('MAXIMUM', N.m('MAXIMUM', eq(4), eq(5)), N.m('MAXIMUM', eq(7), eq(8))))
# masque d'usure : arêtes cassées par le bruit, plus quelques éraflures sur les grandes faces
use = N.m('MULTIPLY', N.lisse(N.m('ADD', N.m('MULTIPLY', arete, 1.3), N.m('MULTIPLY', N.m('SUBTRACT', n_moy, .5), .9)), .45, .7), peint)
use = N.m('MAXIMUM', use, N.m('MULTIPLY', N.lisse(n_raye, .72, .8), N.m('MULTIPLY', peint, .8)))
# couleurs par genre
col = N.rampe(MID, [srgb(c) for c in COUL])
# bandes jaune et noir (genre 4) : diagonales en 3D
sep = N.n.new('ShaderNodeSeparateXYZ'); N.l.new(P, sep.inputs[0])
diag = N.m('FRACT', N.m('MULTIPLY', N.m('ADD', N.m('ADD', sep.outputs[0], sep.outputs[1]), N.m('MULTIPLY', sep.outputs[2], .5)), 14.0))
noir_b = N.m('MULTIPLY', N.m('GREATER_THAN', diag, .5), eq(4))
col = N.mix(noir_b, col, srgb('#141414'))
# variations de la peinture (taches, décoloration)
col = N.mix(N.m('MULTIPLY', N.lisse(n_gros, .35, .75), .18), col, N.mix(.5, col, srgb('#6b6a5a')))
col = N.mix(N.m('MULTIPLY', N.m('SUBTRACT', n_fin, .5), .5), col, srgb('#000000'))
# coulures de crasse
col = N.mix(N.m('MULTIPLY', N.lisse(n_coul, .58, .8), N.m('MULTIPLY', peint, .35)), col, srgb('#2a241b'))
# métal nu sous la peinture usée
col = N.mix(use, col, srgb('#8d8a84'))
# crasse dans les creux (cavité)
crasse = N.m('MULTIPLY', N.m('SUBTRACT', 1.0, AO), N.m('ADD', .55, N.m('MULTIPLY', n_moy, .6)))
col = N.mix(N.lisse(crasse, .05, .6), col, srgb('#1c1712'))
# poussière sur les faces tournées vers le haut
sepn = N.n.new('ShaderNodeSeparateXYZ'); N.l.new(Nrm, sepn.inputs[0])
pouss = N.m('MULTIPLY', N.lisse(sepn.outputs[1], .6, .95), N.m('MULTIPLY', N.lisse(n_moy, .4, .8), .35))
col = N.mix(N.m('MULTIPLY', pouss, N.m('SUBTRACT', 1.0, eq(9))), col, srgb('#7d7262'))
# rugosité et métal
rgv = N.rampe(MID, [(v, v, v, 1) for v in RUG])
rgs = N.n.new('ShaderNodeSeparateColor'); N.l.new(rgv, rgs.inputs[0]); RG = rgs.outputs[0]
RG = N.m('ADD', RG, N.m('MULTIPLY', N.m('SUBTRACT', n_moy, .5), .25))
RG = N.mixf(use, RG, .38)
RG = N.mixf(N.lisse(crasse, .1, .7), RG, .9)
RG = N.mixf(N.m('MULTIPLY', N.lisse(n_raye, .72, .8), N.m('SUBTRACT', 1.0, peint)), RG, .2)
RG = N.m('MAXIMUM', N.m('MINIMUM', RG, 1.0), .04)
mtv = N.rampe(MID, [(v, v, v, 1) for v in MET])
mts = N.n.new('ShaderNodeSeparateColor'); N.l.new(mtv, mts.inputs[0]); MT = mts.outputs[0]
MT = N.mixf(use, MT, 1.0)
MT = N.mixf(N.lisse(crasse, .3, .8), MT, 0.0)
orm = N.n.new('ShaderNodeCombineColor'); orm.inputs[0].default_value = 1.0; N.l.new(RG, orm.inputs[1]); N.l.new(MT, orm.inputs[2])
# relief : bosses de la tôle, éraflures en creux, peinture qui s'arrête au bord de l'usure
haut = N.m('ADD', N.m('MULTIPLY', n_moy, .00025), N.m('MULTIPLY', n_fin, .00006))
haut = N.m('SUBTRACT', haut, N.m('MULTIPLY', N.lisse(n_raye, .72, .8), .00012))
haut = N.m('SUBTRACT', haut, N.m('MULTIPLY', use, .00008))
bump = N.n.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0; bump.inputs['Strength'].default_value = 1.0
N.l.new(haut, bump.inputs['Height']); N.l.new(bev.outputs[0], bump.inputs['Normal'])
bsdf = N.n.new('ShaderNodeBsdfPrincipled'); N.l.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
emis = N.n.new('ShaderNodeEmission'); out = N.n.new('ShaderNodeOutputMaterial')
SRC = dict(col=col, orm=orm.outputs[0])

def image(nom, couleur, taille=None):
    t = taille or TEX
    im = bpy.data.images.new(nom, t, t, alpha=False)
    im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
    return im
IM = dict(col=image('habitacle_couleur', True), orm=image('habitacle_orm', False), nrm=image('habitacle_normales', False))
TN = {}
for k, im in IM.items():
    nd = N.n.new('ShaderNodeTexImage'); nd.image = im; TN[k] = nd
for k in DURS:
    OBJ[k].data.materials.clear(); OBJ[k].data.materials.append(S)

scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1
scene.world = bpy.data.worlds.new('monde')
def cuire(type_, cle, echant):
    if type_ == 'EMIT':
        N.l.new(SRC[cle], emis.inputs['Color']); N.l.new(emis.outputs[0], out.inputs['Surface'])
    else:
        N.l.new(bsdf.outputs[0], out.inputs['Surface'])
    scene.cycles.samples = echant
    for o in list(bpy.context.selected_objects): o.select_set(False)
    for k in DURS: OBJ[k].select_set(True)
    bpy.context.view_layer.objects.active = OBJ['structure']
    N.n.active = TN[{'col': 'col', 'orm': 'orm', 'NORMAL': 'nrm'}[cle if type_ == 'EMIT' else type_]]
    kw = dict(type=type_, margin=6, use_clear=True)
    if type_ == 'NORMAL': kw['normal_space'] = 'TANGENT'
    bpy.ops.object.bake(**kw)
    note('cuisson', type_, cle)
cuire('EMIT', 'col', 6)
cuire('EMIT', 'orm', 4)
cuire('NORMAL', 'NORMAL', 4)

# ---------------------------------------------------------------- 3. pochoirs et traits peints (cuits depuis du texte posé sur les faces)
DEC = dict(blanc='#d9d3c1', noir='#16161a', rouge='#a3221a', jaune='#c9a227')
sources = []
mats_dec = {}
for k, c in DEC.items():
    m = bpy.data.materials.new('dec_' + k); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = srgb(c); o = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(e.outputs[0], o.inputs['Surface']); mats_dec[k] = m
blancm = bpy.data.materials.new('dec_masque'); blancm.use_nodes = True; nt = blancm.node_tree; nt.nodes.clear()
e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (1, 1, 1, 1); o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs['Surface'])
dg = bpy.context.evaluated_depsgraph_get()
for i, E in enumerate(ETIQ):
    cu = bpy.data.curves.new('etiq%d' % i, 'FONT'); cu.body = E['texte']; cu.size = E['h'] / .7
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.space_character = 1.08
    ob = bpy.data.objects.new('etiq%d' % i, cu); scene.collection.objects.link(ob)
    ob.matrix_world = E['M'] @ Matrix.Translation((0, 0, .0012))
    sources.append((ob, E['coul']))
for i, Tr in enumerate(TRAITS):
    me = bpy.data.meshes.new('trait%d' % i); w, h = Tr['w'] / 2, Tr['h'] / 2
    me.from_pydata([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new('trait%d' % i, me); scene.collection.objects.link(ob)
    ob.matrix_world = Tr['M'] @ Matrix.Translation((0, 0, .0012))
    sources.append((ob, Tr['coul']))
# texte -> maillage
dg = bpy.context.evaluated_depsgraph_get(); maill = []
for ob, c in sources:
    if ob.type == 'FONT':
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        nob = bpy.data.objects.new(ob.name + '_m', me); scene.collection.objects.link(nob); nob.matrix_world = ob.matrix_world
        bpy.data.objects.remove(ob); ob = nob
    ob.data.materials.clear(); ob.data.materials.append(mats_dec[c]); maill.append(ob)
note('pochoirs : %d textes, %d traits' % (len(ETIQ), len(TRAITS)))

# une seule cuisson : rouge = masque, vert = numéro de la couleur (structure seulement : les socles n'ont que deux mots)
DEC_K = list(DEC.keys())
for k, m in mats_dec.items():
    e = m.node_tree.nodes['Emission']; e.inputs['Color'].default_value = (1.0, (DEC_K.index(k) + .5) / len(DEC_K), 0.0, 1.0)
IM['dec'] = image('dec', False)
nd = N.n.new('ShaderNodeTexImage'); nd.image = IM['dec']; TN['dec'] = nd
scene.cycles.samples = 1
for o in list(bpy.context.selected_objects): o.select_set(False)
for ob in maill: ob.select_set(True)
OBJ['structure'].select_set(True); bpy.context.view_layer.objects.active = OBJ['structure']
N.n.active = TN['dec']
bpy.ops.object.bake(type='EMIT', use_selected_to_active=True, cage_extrusion=.003, max_ray_distance=.006, margin=2, use_clear=True)
note('cuisson des pochoirs')

def px(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a); return a.reshape(im.size[1], im.size[0], 4)
C = px(IM['col']); O = px(IM['orm']); DD = px(IM['dec'])
PAL = np.array([srgb(DEC[k])[:3] for k in DEC_K], np.float32)
idx = np.clip((DD[..., 1] * len(DEC_K)).astype(int), 0, len(DEC_K) - 1)
DC = PAL[idx]; DM = DD[..., 0:1].repeat(4, 2)
# pochoir un peu usé : le bruit de la peinture ronge le bord des lettres
rng = np.random.default_rng(7)
H, W = C.shape[:2]
bruit = rng.random((H // 8 + 1, W // 8 + 1)).astype(np.float32)
bruit = np.kron(bruit, np.ones((8, 8), np.float32))[:H, :W]
from skimage.filters import gaussian
bruit = gaussian(bruit, 3)
m = np.clip(DM[..., 0], 0, 1) * np.clip(0.55 + 1.2 * (bruit - .5) + .45, 0, 1)
m = np.clip(m * 1.15, 0, 1)
for c in range(3):
    C[..., c] = C[..., c] * (1 - m) + DC[..., c] * m
O[..., 1] = O[..., 1] * (1 - m) + .55 * m
O[..., 2] = O[..., 2] * (1 - m)
IM['col'].pixels.foreach_set(C.ravel()); IM['orm'].pixels.foreach_set(O.ravel())
for ob in maill: bpy.data.objects.remove(ob)
N.n.remove(TN['dec']); bpy.data.images.remove(IM['dec']); del IM['dec']; del TN['dec']

# ---------------------------------------------------------------- 4. matériau du jeu (images seulement)
for nd in list(N.n):
    if nd not in TN.values(): N.n.remove(nd)
pb = N.n.new('ShaderNodeBsdfPrincipled'); out = N.n.new('ShaderNodeOutputMaterial'); N.l.new(pb.outputs[0], out.inputs['Surface'])
N.l.new(TN['col'].outputs['Color'], pb.inputs['Base Color'])
sp = N.n.new('ShaderNodeSeparateColor'); N.l.new(TN['orm'].outputs['Color'], sp.inputs[0])
N.l.new(sp.outputs[1], pb.inputs['Roughness']); N.l.new(sp.outputs[2], pb.inputs['Metallic'])
nm = N.n.new('ShaderNodeNormalMap'); N.l.new(TN['nrm'].outputs['Color'], nm.inputs['Color']); N.l.new(nm.outputs[0], pb.inputs['Normal'])
for k, im in IM.items():
    im.pack()
    if TEXDIR:
        os.makedirs(TEXDIR, exist_ok=True); im.save(filepath=os.path.join(TEXDIR, 'tex-%s.png' % k))
for k, o in OBJ.items():
    if k in MATS: o.data.materials.clear(); o.data.materials.append(MATS[k])
note('textures cuites')
