# -*- coding: utf-8 -*-
# Armes des bras du robot, vues de l'habitacle : modèles bâtis de zéro par script Blender (formes dures).
#   python outils/blender/armes-robot.py --arme minigun                 -> modeles/arme-minigun.glb
#   python outils/blender/armes-robot.py --arme roquettes --apercus DOSSIER [--tex 1024]
# Repère : celui du groupe de l'arme dans le jeu (mechArmsG[id] dans js/39-robot.js, origine de mechCk).
#   Blender (x, y, z) = jeu (x, -z, y) : l'axe de tir du jeu (-z) est +y dans Blender, le haut reste le haut.
#   Le GLB s'ajoute tel quel au groupe de l'arme : chaque pièce est déjà à la place des boîtes du jeu.
# Textures : couleur (ombre de cavité comprise), rugosité et métal (G et B d'une même image), normales ;
#   tout est cuit avec Cycles depuis un matériau procédural (usure des arêtes, éclats, rayures, crasse, pochoirs projetés).
import bpy, bmesh, math, os, sys, time, tempfile
import numpy as np
from mathutils import Vector, Matrix, Euler
from PIL import Image, ImageDraw, ImageFont

T0 = time.time()
def note(*a):
    print('[%6.1f s]' % (time.time() - T0), *a, flush=True)

ARGS = sys.argv[1:]
def arg(nom, defaut=None):
    return ARGS[ARGS.index(nom) + 1] if nom in ARGS else defaut
ARME = arg('--arme', 'minigun')
APERCUS = arg('--apercus')
TEX = int(arg('--tex', '2048'))
ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.normpath(os.path.join(ICI, '..', '..'))
SORTIE = os.path.join(DEPOT, 'modeles', 'arme-%s.glb' % ARME)
TMP = tempfile.mkdtemp(prefix='armes-robot-')

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1
COL = scene.collection

# ---------------------------------------------------------------- zones (matières de base)
Z_PEINT, Z_ACIER, Z_BRONZE, Z_LAITON, Z_CAOUT, Z_RAYURE, Z_PEINT2, Z_CUIVRE, Z_NOIR, Z_CHROME, Z_OGIVE = range(11)

PIECES = []          # pièces du corps (fusionnées à la fin)
GROUPES = {}         # nom -> liste de pièces fusionnées en un objet à part (canons, ogives)
POCHOIRS = []        # projecteurs de pochoirs

def actif(ob):
    for o in list(bpy.context.selected_objects): o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)

def mat_rot(axe):
    # matrice qui tourne +z vers le vecteur axe
    a = Vector(axe).normalized()
    return a.to_track_quat('Z', 'Y').to_matrix().to_4x4()

def finir_bm(nom, bm, zone, groupe=None, zone_fn=None):
    lay = bm.faces.layers.float.new('zone')     # zone par face : jamais de mélange entre deux matières
    for f in bm.faces:
        f[lay] = zone_fn(f) if zone_fn else zone
    me = bpy.data.meshes.new(nom); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(nom, me); COL.objects.link(ob)
    (GROUPES.setdefault(groupe, []) if groupe else PIECES).append(ob)
    return ob

def biseau(bm, aretes, larg, seg):
    if larg > 0 and aretes:
        bmesh.ops.bevel(bm, geom=list(aretes), offset=larg, offset_type='OFFSET', segments=seg, profile=0.5,
                        affect='EDGES', clamp_overlap=True)

def boite(nom, t, pos, rot=(0, 0, 0), bis=0.01, seg=2, zone=Z_PEINT, groupe=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(t), verts=bm.verts)
    biseau(bm, bm.edges, min(bis, min(t) * 0.45), seg)
    M = Matrix.Translation(Vector(pos)) @ Euler(rot).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return finir_bm(nom, bm, zone, groupe)

def cyl(nom, r, long, pos, axe=(0, 1, 0), n=16, bis=0.004, seg=1, zone=Z_ACIER, r2=None, groupe=None, zone_fn=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=long)
    if bis > 0:
        h = long / 2
        ar = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6 and abs(abs(e.verts[0].co.z) - h) < 1e-6]
        biseau(bm, ar, min(bis, long * 0.4, r * 0.4), seg)
    M = Matrix.Translation(Vector(pos)) @ mat_rot(axe)
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return finir_bm(nom, bm, zone, groupe, zone_fn)

def cyl_ab(nom, A, B, r, n=12, zone=Z_ACIER, bis=0.0, groupe=None, r2=None):
    A, B = Vector(A), Vector(B)
    return cyl(nom, r, (B - A).length, (A + B) / 2, B - A, n=n, bis=bis, zone=zone, groupe=groupe, r2=r2)

def anneau(nom, ro, ri, long, pos, axe=(0, 1, 0), n=16, zone=Z_ACIER, zone_int=Z_NOIR, bis=0.0, groupe=None, fond=False):
    # tube creux : faces extérieures, intérieures (zone sombre), et les deux bords ; fond : bouche fermée au fond
    bm = bmesh.new(); h = long / 2
    def cercle(r, z):
        return [bm.verts.new((math.cos(2 * math.pi * i / n) * r, math.sin(2 * math.pi * i / n) * r, z)) for i in range(n)]
    ob_, oh, ib, ih = cercle(ro, -h), cercle(ro, h), cercle(ri, -h), cercle(ri, h)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ob_[i], ob_[j], oh[j], oh[i]))
        bm.faces.new((ib[j], ib[i], ih[i], ih[j]))
        bm.faces.new((oh[i], oh[j], ih[j], ih[i]))
        bm.faces.new((ob_[j], ob_[i], ib[i], ib[j]))
    if fond: bm.faces.new(list(reversed(ib)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bis > 0:
        ar = [e for e in bm.edges if all(abs(abs(v.co.z) - h) < 1e-6 for v in e.verts) and
              abs(e.verts[0].co.xy.length - e.verts[1].co.xy.length) < 1e-6]
        biseau(bm, ar, bis, 1)
    M = Matrix.Translation(Vector(pos)) @ mat_rot(axe)
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    c = Vector(pos); a = Vector(axe).normalized()
    def zf(f):
        d = f.calc_center_median() - c; d = d - a * d.dot(a)
        return zone if d.length > ri + (ro - ri) * 0.25 else zone_int
    return finir_bm(nom, bm, zone, groupe, zf)

def tour(nom, profil, pos, axe=(0, 1, 0), n=16, zone=Z_OGIVE, groupe=None, zones=None, zf_rayon=None):
    # solide de révolution : profil = [(r, z)] du bas vers le haut (r = 0 aux bouts pour fermer)
    bm = bmesh.new(); anneaux = []
    for (r, z) in profil:
        if r <= 1e-6: anneaux.append([bm.verts.new((0, 0, z))])
        else: anneaux.append([bm.verts.new((math.cos(2 * math.pi * i / n) * r, math.sin(2 * math.pi * i / n) * r, z)) for i in range(n)])
    lay = None
    for a, b in zip(anneaux[:-1], anneaux[1:]):
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1: bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1: bm.faces.new((a[i], a[j], b[0]))
            else: bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    M = Matrix.Translation(Vector(pos)) @ mat_rot(axe)
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    zf = None
    if zf_rayon:
        c = Vector(pos); a = Vector(axe).normalized()
        def zf(f):
            d = f.calc_center_median() - c; d = d - a * d.dot(a)
            return zf_rayon[1] if d.length < zf_rayon[0] else zone
    if zones:
        c = Vector(pos); a = Vector(axe).normalized()
        def zf(f):
            t = (f.calc_center_median() - c).dot(a)
            for (z0, z1, zz) in zones:
                if z0 <= t <= z1: return zz
            return zone
    return finir_bm(nom, bm, zone, groupe, zf)

def tuyau(nom, pts, r, n=8, zone=Z_CAOUT, groupe=None, res=6):
    cu = bpy.data.curves.new(nom, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = r; cu.bevel_resolution = max(0, n // 4 - 1); cu.resolution_u = res
    cu.use_fill_caps = True
    sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts): p.co = (q[0], q[1], q[2], 1.0)
    sp.use_endpoint_u = True; sp.order_u = min(4, len(pts))
    ob = bpy.data.objects.new(nom + '_c', cu); COL.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); me.name = nom
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return finir_bm(nom, bm, zone, groupe)

def vis(pos, normale, r=0.011, zone=Z_ACIER, groupe=None, long=0.009):
    # tête de vis hexagonale posée sur une surface (normale vers l'extérieur)
    nm = Vector(normale).normalized()
    return cyl('vis', r, long, Vector(pos) + nm * long / 2, nm, n=6, bis=0.0, zone=zone, groupe=groupe)

def vide(nom, pos, parent=None):
    o = bpy.data.objects.new(nom, None); COL.objects.link(o); o.location = pos; o.empty_display_size = 0.05
    return o

def percer(ob, trous):
    # trous : (x, y, z, rayon, longueur) le long de y ; booléen exact, appliqué tout de suite
    for (x, y, z, r, L) in trous:
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r, radius2=r, depth=L)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector((x, y, z))) @ mat_rot((0, 1, 0)), verts=bm.verts)
        me = bpy.data.meshes.new('trou'); bm.to_mesh(me); bm.free()
        c = bpy.data.objects.new('trou', me); COL.objects.link(c)
        m = ob.modifiers.new('trou', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = c; m.solver = 'EXACT'
        actif(ob); bpy.ops.object.modifier_apply(modifier='trou')
        bpy.data.objects.remove(c); bpy.data.meshes.remove(me)

def verin(nom, A, C, rc=0.028, rt=0.014, frac=0.58):
    # vérin hydraulique : corps peint, tige chromée, chapes aux deux bouts
    A, C = Vector(A), Vector(C); d = (C - A).normalized(); L = (C - A).length
    M = A + d * L * frac
    cyl_ab(nom + '_corps', A + d * 0.03, M, rc, n=14, zone=Z_PEINT2, bis=0.004)
    cyl_ab(nom + '_bague', M - d * 0.012, M + d * 0.006, rc * 1.12, n=14, zone=Z_ACIER)
    cyl_ab(nom + '_tige', M, C - d * 0.025, rt, n=10, zone=Z_CHROME)
    for P in (A, C):
        cyl(nom + '_chape', 0.02, 0.05, P, (1, 0, 0), n=8, zone=Z_ACIER, bis=0.003)
    cyl_ab(nom + '_fond', A + d * 0.012, A + d * 0.035, rc * 1.05, n=14, zone=Z_ACIER)
    return M

# ---------------------------------------------------------------- pochoirs (textes projetés)
POLICE = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
POLICE_M = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'

def image_texte(nom, lignes, larg, haut, police=POLICE, cadre=False):
    W = 1024; H = max(64, int(W * haut / larg))
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    n = len(lignes); hl = H / n
    for i, l in enumerate(lignes):
        taille = int(hl * 0.78)
        while taille > 8:
            f = ImageFont.truetype(police, taille)
            b = dr.textbbox((0, 0), l, font=f)
            if b[2] - b[0] <= W * 0.94: break
            taille -= 2
        b = dr.textbbox((0, 0), l, font=f)
        x = (W - (b[2] - b[0])) / 2 - b[0]; y = hl * i + (hl - (b[3] - b[1])) / 2 - b[1]
        dr.text((x, y), l, font=f, fill=(255, 255, 255, 255))
    if cadre:
        e = max(4, H // 22); dr.rectangle((e, e, W - e, H - e), outline=(255, 255, 255, 255), width=e)
    p = os.path.join(TMP, nom + '.png'); im.save(p)
    return p

def image_rayures(nom):
    W, H = 512, 128
    a = np.zeros((H, W, 4), np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]
    a[..., :3] = 255; a[..., 3] = np.where(((xx + yy) // 48) % 2 == 0, 255, 0)
    p = os.path.join(TMP, nom + '.png'); Image.fromarray(a).save(p); return p

def pochoir(nom, lignes, centre, normale, larg, haut, couleur, haut_vec=(0, 0, 1), police=POLICE, cadre=False, fichier=None,
            profondeur=0.03, usure=0.35):
    chemin = fichier or image_texte(nom, lignes, larg, haut, police, cadre)
    e = vide('poch_' + nom, Vector(centre))
    nz = Vector(normale).normalized(); ny = Vector(haut_vec); ny = (ny - nz * ny.dot(nz)).normalized(); nx = ny.cross(nz)
    R = Matrix((nx, ny, nz)).transposed()
    e.matrix_world = Matrix.Translation(Vector(centre)) @ R.to_4x4()
    POCHOIRS.append(dict(vide=e, image=chemin, larg=larg, haut=haut, couleur=couleur, n=nz, prof=profondeur, usure=usure))
    return e

# ---------------------------------------------------------------- outils de nœuds
class Noeuds:
    def __init__(self, mat):
        mat.use_nodes = True
        self.t = mat.node_tree; self.n = self.t.nodes; self.l = self.t.links
        self.n.clear()
    def _in(self, sock, v):
        if isinstance(v, (int, float)): sock.default_value = v
        elif isinstance(v, tuple): sock.default_value = v
        else: self.l.new(v, sock)
    def m(self, op, a, b=None, c=None, clamp=False):
        nd = self.n.new('ShaderNodeMath'); nd.operation = op; nd.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            if v is not None: self._in(nd.inputs[i], v)
        return nd.outputs[0]
    def vm(self, op, a, b=None, s=None):
        nd = self.n.new('ShaderNodeVectorMath'); nd.operation = op
        self._in(nd.inputs[0], a)
        if b is not None: self._in(nd.inputs[1], b)
        if s is not None: self._in(nd.inputs['Scale'], s)
        return nd.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else nd.outputs['Vector']
    def attr(self, nom):
        nd = self.n.new('ShaderNodeAttribute'); nd.attribute_name = nom; return nd.outputs['Fac']
    def lisse(self, v, a, b):
        nd = self.n.new('ShaderNodeMapRange'); nd.interpolation_type = 'SMOOTHSTEP'; nd.clamp = True
        self._in(nd.inputs['Value'], v); nd.inputs['From Min'].default_value = a; nd.inputs['From Max'].default_value = b
        return nd.outputs['Result']
    def mix(self, f, a, b):
        nd = self.n.new('ShaderNodeMix'); nd.data_type = 'RGBA'; nd.clamp_factor = True
        self._in(nd.inputs[0], f); self._in(nd.inputs[6], a); self._in(nd.inputs[7], b)
        return nd.outputs[2]
    def mul_col(self, f, a):
        nd = self.n.new('ShaderNodeMix'); nd.data_type = 'RGBA'; nd.blend_type = 'MULTIPLY'; nd.clamp_factor = True
        nd.inputs[0].default_value = 1.0; self._in(nd.inputs[6], a); self._in(nd.inputs[7], f)
        return nd.outputs[2]
    def mixf(self, f, a, b):
        return self.m('ADD', a, self.m('MULTIPLY', f, self.m('SUBTRACT', b, a)))
    def bruit(self, vec, echelle, detail=4.0, rug=0.6):
        nd = self.n.new('ShaderNodeTexNoise'); self._in(nd.inputs['Vector'], vec)
        nd.inputs['Scale'].default_value = echelle; nd.inputs['Detail'].default_value = detail
        nd.inputs['Roughness'].default_value = rug
        return nd.outputs['Fac']
    def zone(self, Z, k):
        return self.m('COMPARE', Z, float(k), 0.5)
    def un_moins(self, v):
        return self.m('SUBTRACT', 1.0, v)

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple([(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c] + [1.0])

# ---------------------------------------------------------------- les armes
PAL = {}
ARMES = {}

def arme(f):
    ARMES[f.__name__] = f; return f

AXE_MINI = Vector((-1.05, 1.72, -0.90))   # pivot des canons (jeu : mechBarrels à -1.05, -0.9, -1.72)

@arme
def minigun():
    PAL.update(peint='#3b3f41', peint2='#8a7a58', chaleur=True)
    X, Zc = -1.05, -0.92
    # boîtier (culasse)
    boite('boitier', (0.30, 0.58, 0.24), (X, 1.24, Zc), bis=0.03, seg=3)
    boite('couvercle', (0.20, 0.46, 0.04), (X - 0.04, 1.22, Zc + 0.135), bis=0.012, seg=2)
    for i in range(5):
        boite('nervure', (0.17, 0.016, 0.018), (X - 0.04, 1.05 + i * 0.085, Zc + 0.162), bis=0.005, seg=1)
    for s in (-1, 1):
        x = X + s * 0.162
        boite('flanc', (0.026, 0.44, 0.16), (x, 1.25, Zc - 0.01), bis=0.008, seg=2)
        for (yy, zz) in ((1.055, 0.055), (1.445, 0.055), (1.055, -0.075), (1.445, -0.075)):
            vis((x + s * 0.013, yy, Zc + zz), (s, 0, 0), r=0.009)
        # fentes d'aération du flanc (bas), le haut reste lisse pour les inscriptions
        for k in range(3):
            boite('fente', (0.006, 0.24, 0.01), (x + s * 0.013, 1.25, Zc - 0.07 + k * 0.022), bis=0.0, seg=1, zone=Z_NOIR)
    # plaque arrière (vers le pilote), poignée et plaque signalétique
    boite('arriere', (0.27, 0.04, 0.21), (X, 0.94, Zc), bis=0.014, seg=2, zone=Z_ACIER)
    for (dx, dz) in ((-0.1, 0.075), (0.1, 0.075), (-0.1, -0.075), (0.1, -0.075)):
        vis((X + dx, 0.92, Zc + dz), (0, -1, 0), r=0.01)
    boite('plaque', (0.13, 0.006, 0.065), (X, 0.918, Zc - 0.005), bis=0.002, seg=1, zone=Z_ACIER)
    tuyau('poignee_arr', [(X - 0.08, 0.92, Zc + 0.06), (X - 0.08, 0.86, Zc + 0.08), (X + 0.08, 0.86, Zc + 0.08), (X + 0.08, 0.92, Zc + 0.06)],
          0.011, n=8, zone=Z_ACIER)
    # carter avant (palier des canons)
    cyl('palier', 0.155, 0.2, (X, 1.6, -0.90), n=28, bis=0.012, seg=2, zone=Z_ACIER)
    cyl('collier', 0.168, 0.035, (X, 1.52, -0.90), n=28, bis=0.006, zone=Z_PEINT)
    cyl('collier2', 0.162, 0.03, (X, 1.69, -0.90), n=28, bis=0.006, zone=Z_PEINT)
    for k in range(8):
        t = 2 * math.pi * k / 8 + 0.3
        vis((X + math.cos(t) * 0.14, 1.705, -0.90 + math.sin(t) * 0.14), (0, 1, 0), r=0.008)
        if k % 2 == 0: vis((X + math.cos(t) * 0.168, 1.52, -0.90 + math.sin(t) * 0.168), (math.cos(t), 0, math.sin(t)), r=0.007, long=0.006)
    # moteur électrique (haut, côté pilote)
    mx, mz = X + 0.15, Zc + 0.15
    cyl('moteur', 0.064, 0.34, (mx, 1.2, mz), n=24, bis=0.006, zone=Z_PEINT2)
    for k in range(7):
        cyl('ailette', 0.074, 0.011, (mx, 1.08 + k * 0.034, mz), n=16, bis=0.0, zone=Z_PEINT2)
    cyl('moteur_fond', 0.068, 0.035, (mx, 1.02, mz), n=24, bis=0.008, zone=Z_ACIER)
    cyl('moteur_av', 0.068, 0.03, (mx, 1.385, mz), n=24, bis=0.006, zone=Z_ACIER)
    for k in range(4):
        t = 2 * math.pi * k / 4 + math.pi / 4
        vis((mx + math.cos(t) * 0.05, 1.0, mz + math.sin(t) * 0.05), (0, -1, 0), r=0.007)
    for yy in (1.12, 1.30):
        boite('sangle', (0.15, 0.022, 0.02), (mx - 0.03, yy, mz - 0.06), rot=(0, 0.5, 0), bis=0.004, seg=1, zone=Z_ACIER)
    boite('engrenage', (0.11, 0.12, 0.15), (mx - 0.02, 1.47, mz - 0.05), bis=0.02, seg=2)
    cyl('presse_etoupe', 0.018, 0.03, (mx, 0.995, mz + 0.03), n=10, zone=Z_LAITON)
    tuyau('cable_moteur', [(mx, 0.985, mz + 0.03), (mx, 0.93, mz + 0.04), (mx + 0.02, 0.86, mz - 0.05), (mx - 0.02, 0.8, mz - 0.25), (mx - 0.06, 0.78, mz - 0.45)],
          0.016, n=8, zone=Z_CAOUT)
    # boîtier de commande sur le flanc côté pilote, câble qui plonge sous le berceau ; anneau de levage
    boite('commande', (0.04, 0.12, 0.09), (X + 0.195, 1.02, Zc - 0.03), bis=0.008, seg=1, zone=Z_PEINT2)
    for dz in (-0.025, 0.025):
        vis((X + 0.215, 0.975, Zc - 0.03 + dz), (1, 0, 0), r=0.006)
        vis((X + 0.215, 1.065, Zc - 0.03 + dz), (1, 0, 0), r=0.006)
    cyl('presse_cmd', 0.013, 0.025, (X + 0.195, 1.02, Zc - 0.085), (0, 0, 1), n=8, zone=Z_LAITON)
    tuyau('cable_cmd', [(X + 0.195, 1.02, Zc - 0.09), (X + 0.2, 1.0, Zc - 0.16), (X + 0.15, 0.95, Zc - 0.26), (X + 0.08, 0.86, Zc - 0.42)], 0.01, n=8)
    cyl('voyant_cmd', 0.008, 0.008, (X + 0.215, 1.0, Zc - 0.0), (1, 0, 0), n=8, zone=Z_CUIVRE)
    tuyau('levage', [(X - 0.12, 1.33, Zc + 0.155), (X - 0.12, 1.33, Zc + 0.2), (X - 0.12, 1.39, Zc + 0.2), (X - 0.12, 1.39, Zc + 0.155)], 0.009, n=8, zone=Z_ACIER)
    # boîte à munitions (côté extérieur, bas) et couloir d'alimentation en maillons
    bx, by, bz = X - 0.33, 1.08, -1.0
    boite('caisse', (0.2, 0.40, 0.28), (bx, by, bz), bis=0.016, seg=2, zone=Z_PEINT2)
    boite('caisse_couv', (0.215, 0.415, 0.03), (bx, by, bz + 0.145), bis=0.008, seg=2, zone=Z_PEINT2)
    for k in range(3):
        boite('caisse_nerv', (0.205, 0.012, 0.24), (bx, by - 0.12 + k * 0.12, bz - 0.01), bis=0.004, seg=1, zone=Z_PEINT2)
    for yy in (by - 0.15, by + 0.15):
        boite('loquet', (0.03, 0.035, 0.06), (bx + 0.105, yy, bz + 0.11), bis=0.005, seg=1, zone=Z_ACIER)
    tuyau('anse', [(bx - 0.1, by - 0.08, bz + 0.03), (bx - 0.14, by - 0.06, bz + 0.03), (bx - 0.14, by + 0.06, bz + 0.03), (bx - 0.1, by + 0.08, bz + 0.03)],
          0.009, n=8, zone=Z_ACIER)
    # couloir : chemin de la caisse vers la fenêtre d'alimentation (flanc extérieur haut)
    chemin = [Vector(p) for p in ((bx, by + 0.12, bz + 0.16), (bx + 0.01, by + 0.2, bz + 0.24), (bx + 0.05, by + 0.3, bz + 0.27),
                                   (bx + 0.12, by + 0.38, bz + 0.25), (X - 0.17, 1.47, Zc + 0.11))]
    # échantillonne une courbe douce
    def bez(t):
        n = len(chemin) - 1; P = [c.copy() for c in chemin]
        for r in range(n):
            P = [P[i] * (1 - t) + P[i + 1] * t for i in range(len(P) - 1)]
        return P[0]
    NS = 7
    pts = [bez(i / NS) for i in range(NS + 1)]
    for i in range(NS):
        A, B = pts[i], pts[i + 1]; d = (B - A); L = d.length; d.normalize()
        c = (A + B) / 2
        lat = Vector((0, 0, 1)).cross(d)
        if lat.length < 1e-3: lat = Vector((1, 0, 0))
        lat.normalize(); up = d.cross(lat).normalized()
        R = Matrix((lat, d, up)).transposed().to_4x4()
        def piece(nom, t, off, zone=Z_PEINT):
            bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=Vector(t), verts=bm.verts)
            biseau(bm, bm.edges, min(0.004, min(t) * 0.45), 1)
            bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ R @ Matrix.Translation(Vector(off)), verts=bm.verts)
            finir_bm(nom, bm, zone)
        piece('maillon_fond', (0.13, L * 0.92, 0.012), (0, 0, -0.03))
        piece('maillon_c1', (0.012, L * 0.92, 0.05), (0.068, 0, -0.008))
        piece('maillon_c2', (0.012, L * 0.92, 0.05), (-0.068, 0, -0.008))
        # charnière à la jonction
        cyl('charniere', 0.008, 0.16, A + up * -0.03, lat, n=6, bis=0.0, zone=Z_ACIER)
        # deux cartouches dans le maillon
        for k in (-0.25, 0.25):
            p = c + d * (k * L)
            tour('cartouche', [(0.0, -0.045), (0.0135, -0.045), (0.0125, -0.038), (0.0125, 0.045), (0.008, 0.064), (0.0, 0.074)],
                 p + lat * -0.008, lat, n=8, zone=Z_LAITON, zones=[(0.0455, 0.2, Z_CUIVRE)])
    boite('fenetre_alim', (0.06, 0.12, 0.1), (X - 0.165, 1.47, Zc + 0.09), bis=0.01, seg=2, zone=Z_ACIER)
    # berceau, tourillon, socle et vérin
    boite('berceau', (0.24, 0.5, 0.04), (X, 1.24, Zc - 0.14), bis=0.01, seg=2)
    for s in (-1, 1):
        boite('joue', (0.03, 0.2, 0.17), (X + s * 0.095, 1.26, Zc - 0.23), bis=0.008, seg=2)
        vis((X + s * 0.112, 1.26, Zc - 0.25), (s, 0, 0), r=0.016, long=0.012)
    cyl('tourillon', 0.03, 0.27, (X, 1.26, Zc - 0.25), (1, 0, 0), n=16, zone=Z_ACIER, bis=0.004)
    boite('socle', (0.16, 0.2, 0.14), (X, 1.26, Zc - 0.33), bis=0.02, seg=2)
    M = verin('verin', (X + 0.04, 0.98, Zc - 0.33), (X + 0.04, 1.44, Zc - 0.17))
    tuyau('hydro1', [(X + 0.07, 1.06, Zc - 0.32), (X + 0.10, 1.0, Zc - 0.28), (X + 0.11, 0.9, Zc - 0.33), (X + 0.08, 0.82, Zc - 0.45)], 0.009, n=8)
    tuyau('hydro2', [(X + 0.07, 1.22, Zc - 0.28), (X + 0.12, 1.15, Zc - 0.25), (X + 0.14, 0.95, Zc - 0.3), (X + 0.12, 0.84, Zc - 0.47)], 0.009, n=8)
    for p in ((X + 0.07, 1.06, Zc - 0.32), (X + 0.07, 1.22, Zc - 0.28)):
        cyl('raccord', 0.014, 0.025, p, (1, 0, 0), n=6, zone=Z_LAITON, bis=0.0)
    # canons (objet séparé, tourne autour de +y)
    G = 'canons'; A = AXE_MINI
    cyl('moyeu', 0.12, 0.06, A + Vector((0, 0.03, 0)), n=24, bis=0.008, zone=Z_ACIER, groupe=G)
    cyl('broche', 0.026, 0.8, A + Vector((0, 0.42, 0)), n=12, zone=Z_ACIER, groupe=G)
    for k in range(6):
        t = 2 * math.pi * k / 6
        o = A + Vector((math.cos(t) * 0.09, 0, math.sin(t) * 0.09))
        anneau('canon', 0.031, 0.0145, 0.86, o + Vector((0, 0.45, 0)), n=14, zone=Z_BRONZE, groupe=G)
        # bouche : couronne chanfreinée, âme évasée
        tour('bouche_c', [(0.0145, -0.02), (0.036, -0.02), (0.036, 0.014), (0.031, 0.02), (0.019, 0.02), (0.0145, 0.012), (0.0145, -0.02)],
             o + Vector((0, 0.88, 0)), n=12, zone=Z_BRONZE, groupe=G, zf_rayon=(0.0175, Z_NOIR))
    for (yy, rr, ep) in ((0.32, 0.075, 0.035), (0.76, 0.07, 0.045)):
        cyl('frette_c', rr, ep, A + Vector((0, yy, 0)), n=24, bis=0.005, zone=Z_PEINT, groupe=G)
        for k in range(6):
            t = 2 * math.pi * k / 6
            cyl('frette_l', 0.046, ep, A + Vector((math.cos(t) * 0.09, yy, math.sin(t) * 0.09)), n=14, bis=0.0, zone=Z_PEINT, groupe=G)
            t2 = t + math.pi / 6
            vis(A + Vector((math.cos(t2) * 0.07, yy + ep / 2, math.sin(t2) * 0.07)), (0, 1, 0), r=0.007, groupe=G, long=0.006)
    # pochoirs
    pochoir('flanc_int', ['M6-R  ROTATIVE 20 MM', 'SÉRIE 0417-B  LOT 22'], (X + 0.176, 1.25, Zc + 0.03), (1, 0, 0), 0.3, 0.055,
            '#d8d2c0', profondeur=0.012)
    pochoir('flanc_ext', ['M6-R  ROTATIVE 20 MM'], (X - 0.176, 1.25, Zc + 0.03), (-1, 0, 0), 0.3, 0.035, '#d8d2c0', profondeur=0.012)
    pochoir('couvercle', ['→ ROTATION →'], (X - 0.04, 1.22, Zc + 0.156), (0, 0, 1), 0.16, 0.035, '#e0c040', haut_vec=(-1, 0, 0))
    pochoir('plaque', ['ATELIER 7', 'N° 0417', '20 MM x 102'], (X, 0.914, Zc - 0.005), (0, -1, 0), 0.12, 0.058, '#141414',
            police=POLICE_M, usure=0.1)
    pochoir('caisse', ['20 MM', '1200 CPS'], (bx, by, bz + 0.161), (0, 0, 1), 0.3, 0.13, '#e8e0c8', haut_vec=(1, 0, 0), cadre=True)
    pochoir('caisse_cote', ['MUNITIONS'], (bx + 0.101, by, bz - 0.04), (1, 0, 0), 0.3, 0.06, '#1a1a1a')
    pochoir('moteur', ['07'], (mx + 0.065, 1.20, mz + 0.0), (1, 0, 0), 0.1, 0.07, '#f0f0f0')
    pochoir('arriere', ['NE PAS SE TENIR', 'DEVANT LES CANONS'], (X, 0.919, Zc + 0.075), (0, -1, 0), 0.22, 0.05, '#e0c040')
    pochoir('palier', ['CHAUD'], (X + 0.156, 1.6, -0.90), (1, 0, 0), 0.12, 0.04, '#e05020')
    vide('bouche', (-1.05, 2.62, -0.90))
    return dict(pivots={'canons': AXE_MINI}, cam_pilote=(-0.3, 0.3, -0.62), detail=(X + 0.12, 1.2, Zc + 0.06))

TUBES = [(0.96 + (i % 3) * 0.14, -0.80 - (i // 3) * 0.15) for i in range(6)]   # x, z des 6 tubes (js/39 : nacelle)

@arme
def roquettes():
    PAL.update(peint='#4f553f', peint2='#7d7356', chaleur=False)
    X, Y, Zc = 1.10, 1.40, -0.88
    boite('carter', (0.48, 0.64, 0.40), (X, Y - 0.06, Zc), bis=0.05, seg=1)
    boite('dessus', (0.42, 0.56, 0.035), (X, Y - 0.08, Zc + 0.215), bis=0.016, seg=1)
    for (dx, dy) in ((-0.18, -0.31), (0.18, -0.31), (-0.18, 0.15), (0.18, 0.15), (0, -0.31), (0, 0.15), (-0.18, -0.08), (0.18, -0.08)):
        vis((X + dx, Y + dy, Zc + 0.2325), (0, 0, 1), r=0.01)
    for s in (-1, 1):
        x = X + s * 0.245
        boite('flanc', (0.03, 0.54, 0.30), (x, Y - 0.08, Zc - 0.01), bis=0.014, seg=1)
        for k in range(5):
            boite('ailette', (0.03, 0.3, 0.008), (x + s * 0.022, Y - 0.15, Zc - 0.12 + k * 0.03), rot=(0, s * 0.6, 0), bis=0.0, seg=1, zone=Z_ACIER)
        boite('cadre_ailettes', (0.012, 0.33, 0.012), (x + s * 0.02, Y - 0.15, Zc - 0.137), bis=0.003, seg=1, zone=Z_ACIER)
        boite('cadre_ailettes', (0.012, 0.33, 0.012), (x + s * 0.02, Y - 0.15, Zc + 0.007), bis=0.003, seg=1, zone=Z_ACIER)
        for (yy, zz) in ((-0.32, 0.12), (0.16, 0.12), (-0.32, -0.14), (0.16, -0.14)):
            vis((x + s * 0.015, Y + yy, Zc + zz), (s, 0, 0), r=0.01)
    # avant : bloc percé des 6 tubes, cerclé d'une bande jaune et noire
    avant = boite('avant', (0.47, 0.15, 0.39), (X, Y + 0.33, Zc), bis=0.03, seg=1, zone=Z_ACIER)
    percer(avant, [(tx, Y + 0.33, tz, 0.05, 0.3) for (tx, tz) in TUBES])
    for (t, p_) in (((0.49, 0.06, 0.02), (X, Y + 0.31, Zc + 0.198)), ((0.49, 0.06, 0.02), (X, Y + 0.31, Zc - 0.198)),
                    ((0.02, 0.06, 0.41), (X - 0.238, Y + 0.31, Zc)), ((0.02, 0.06, 0.41), (X + 0.238, Y + 0.31, Zc))):
        boite('bande', t, p_, bis=0.006, seg=1, zone=Z_RAYURE)
    for (dx, dz) in ((-0.2, 0.165), (0.2, 0.165), (-0.2, -0.165), (0.2, -0.165), (0, 0.165), (0, -0.165)):
        vis((X + dx, Y + 0.405, Zc + dz), (0, 1, 0), r=0.01)
    for i, (tx, tz) in enumerate(TUBES):
        # tube : lèvre chanfreinée qui dépasse, âme sombre jusqu'au fond
        tour('tube', [(0.049, -0.115), (0.061, -0.115), (0.061, 0.07), (0.057, 0.075), (0.049, 0.075), (0.049, -0.115)],
             (tx, Y + 0.405, tz), n=16, zone=Z_ACIER, zf_rayon=(0.0505, Z_NOIR))
        cyl('fond_tube', 0.05, 0.01, (tx, Y + 0.29, tz), n=16, zone=Z_NOIR, bis=0.0)
        g = 'ogive_%d' % (i + 1)
        tour(g, [(0.0, -0.07), (0.044, -0.07), (0.045, 0.0), (0.045, 0.03), (0.043, 0.06), (0.036, 0.09), (0.024, 0.115),
                 (0.011, 0.132), (0.006, 0.14), (0.0, 0.142)], (tx, Y + 0.30, tz), n=16, zone=Z_OGIVE, groupe=g,
             zones=[(0.012, 0.03, Z_RAYURE), (0.128, 0.2, Z_ACIER)])
        vide('bouche_%d' % (i + 1), (tx, Y + 0.48, tz))
    # trappe de rechargement (arrière, face au pilote)
    ty = Y - 0.395
    boite('trappe', (0.40, 0.03, 0.32), (X, ty, Zc), bis=0.012, seg=1, zone=Z_PEINT2)
    boite('trappe_cadre', (0.44, 0.012, 0.36), (X, ty + 0.012, Zc), bis=0.006, seg=1, zone=Z_PEINT)
    for zz in (0.075, -0.105):
        boite('trappe_renf', (0.34, 0.012, 0.022), (X, ty - 0.018, Zc + zz), bis=0.004, seg=1, zone=Z_PEINT2)
    for dx in (-0.13, 0.13):
        cyl('charniere', 0.018, 0.08, (X + dx, ty - 0.01, Zc + 0.175), (1, 0, 0), n=12, zone=Z_ACIER, bis=0.003)
        boite('charn_patte', (0.07, 0.006, 0.05), (X + dx, ty - 0.017, Zc + 0.145), bis=0.002, seg=1, zone=Z_ACIER)
        vis((X + dx - 0.02, ty - 0.02, Zc + 0.14), (0, -1, 0), r=0.006)
        vis((X + dx + 0.02, ty - 0.02, Zc + 0.14), (0, -1, 0), r=0.006)
    cyl('axe_charniere', 0.008, 0.36, (X, ty - 0.01, Zc + 0.175), (1, 0, 0), n=8, zone=Z_CHROME)
    for dx in (-0.15, 0.15):
        boite('loquet', (0.04, 0.025, 0.05), (X + dx, ty - 0.022, Zc - 0.13), bis=0.006, seg=1, zone=Z_ACIER)
        cyl_ab('levier', (X + dx, ty - 0.04, Zc - 0.12), (X + dx * 0.75, ty - 0.045, Zc - 0.155), 0.008, n=8, zone=Z_ACIER)
    tuyau('poignee_trappe', [(X - 0.15, ty - 0.018, Zc - 0.04), (X - 0.15, ty - 0.055, Zc - 0.04), (X - 0.15, ty - 0.055, Zc + 0.05),
                             (X - 0.15, ty - 0.018, Zc + 0.05)], 0.009, n=8, zone=Z_ACIER)
    boite('bande_trappe', (0.40, 0.006, 0.035), (X, ty - 0.018, Zc + 0.115), bis=0.002, seg=1, zone=Z_RAYURE)
    # poignée de transport (dessus)
    hz = Zc + 0.235
    for yy in (Y - 0.22, Y + 0.12):
        boite('poignee_patte', (0.05, 0.05, 0.04), (X - 0.05, yy, hz + 0.015), bis=0.008, seg=1, zone=Z_ACIER)
    tuyau('poignee', [(X - 0.05, Y - 0.22, hz + 0.03), (X - 0.05, Y - 0.2, hz + 0.1), (X - 0.05, Y - 0.05, hz + 0.115),
                      (X - 0.05, Y + 0.1, hz + 0.1), (X - 0.05, Y + 0.12, hz + 0.03)], 0.014, n=10, zone=Z_ACIER)
    cyl('poignee_gaine', 0.019, 0.16, (X - 0.05, Y - 0.05, hz + 0.112), (0, 1, 0), n=10, zone=Z_CAOUT, bis=0.004)
    # voyant d'état (côté pilote, arrière) : boîtier ici, lentille en objet à part
    vx = X - 0.265
    boite('voyant_boitier', (0.03, 0.09, 0.07), (vx, Y - 0.27, Zc + 0.1), bis=0.008, seg=1, zone=Z_ACIER)
    for k in range(3):
        cyl_ab('grille', (vx - 0.035, Y - 0.30 + k * 0.03, Zc + 0.07), (vx - 0.035, Y - 0.30 + k * 0.03, Zc + 0.13), 0.004, n=6, zone=Z_ACIER)
    cyl('voyant', 0.022, 0.02, (vx - 0.02, Y - 0.27, Zc + 0.1), (-1, 0, 0), n=16, zone=Z_NOIR, groupe='voyant', bis=0.004)
    # panneau de connecteurs (côté pilote, sous le voyant) et ses câbles
    boite('connecteurs', (0.025, 0.16, 0.07), (vx + 0.005, Y - 0.02, Zc + 0.09), bis=0.006, seg=1, zone=Z_PEINT2)
    for k in range(3):
        cyl('prise', 0.017, 0.03, (vx - 0.015, Y - 0.07 + k * 0.05, Zc + 0.09), (-1, 0, 0), n=12, zone=Z_ACIER, bis=0.003)
        cyl('prise_bague', 0.02, 0.01, (vx - 0.033, Y - 0.07 + k * 0.05, Zc + 0.09), (-1, 0, 0), n=12, zone=Z_LAITON)
    tuyau('cable_prise1', [(vx - 0.035, Y - 0.07, Zc + 0.09), (vx - 0.06, Y - 0.08, Zc + 0.05), (vx - 0.06, Y - 0.12, Zc - 0.2), (X - 0.1, Y - 0.1, Zc - 0.4)], 0.009, n=8)
    tuyau('cable_prise2', [(vx - 0.035, Y - 0.02, Zc + 0.09), (vx - 0.07, Y - 0.03, Zc + 0.04), (vx - 0.075, Y - 0.06, Zc - 0.22), (X - 0.1, Y - 0.03, Zc - 0.42)], 0.008, n=8)
    pochoir('prises', ['28 V  BUS A'], (vx - 0.008, Y - 0.02, Zc + 0.14), (-1, 0, 0), 0.14, 0.025, '#e8e0c8', profondeur=0.015)
    # berceau, tourillon, socle, vérin, câbles
    boite('berceau', (0.3, 0.56, 0.04), (X, Y - 0.05, Zc - 0.22), bis=0.01, seg=1)
    for s in (-1, 1):
        boite('joue', (0.03, 0.22, 0.17), (X + s * 0.11, Y - 0.06, Zc - 0.31), bis=0.008, seg=1)
        vis((X + s * 0.127, Y - 0.06, Zc - 0.33), (s, 0, 0), r=0.016, long=0.012)
    cyl('tourillon', 0.03, 0.3, (X, Y - 0.06, Zc - 0.33), (1, 0, 0), n=16, zone=Z_ACIER, bis=0.004)
    boite('socle', (0.18, 0.22, 0.14), (X, Y - 0.06, Zc - 0.41), bis=0.02, seg=1)
    verin('verin', (X - 0.05, Y - 0.42, Zc - 0.41), (X - 0.05, Y + 0.12, Zc - 0.245))
    tuyau('hydro1', [(X - 0.08, Y - 0.36, Zc - 0.40), (X - 0.12, Y - 0.42, Zc - 0.36), (X - 0.13, Y - 0.5, Zc - 0.42), (X - 0.1, Y - 0.58, Zc - 0.55)], 0.009, n=8)
    tuyau('cable1', [(X - 0.15, Y - 0.38, Zc - 0.12), (X - 0.17, Y - 0.45, Zc - 0.15), (X - 0.14, Y - 0.42, Zc - 0.33), (X - 0.06, Y - 0.2, Zc - 0.42)], 0.016, n=10)
    tuyau('cable2', [(X + 0.12, Y - 0.38, Zc - 0.12), (X + 0.13, Y - 0.45, Zc - 0.16), (X + 0.11, Y - 0.4, Zc - 0.33), (X + 0.06, Y - 0.2, Zc - 0.42)], 0.012, n=8)
    for p in ((X - 0.15, Y - 0.385, Zc - 0.12), (X + 0.12, Y - 0.385, Zc - 0.12)):
        cyl('presse', 0.022, 0.025, p, (0, 1, 0), n=10, zone=Z_LAITON, bis=0.002)
    # pochoirs
    pochoir('trappe', ['TRAPPE DE', 'RECHARGEMENT'], (X, ty - 0.016, Zc + 0.012), (0, -1, 0), 0.26, 0.07, '#e8e0c8', profondeur=0.02)
    pochoir('trappe2', ['6 x 120 MM  HE'], (X, ty - 0.016, Zc - 0.065), (0, -1, 0), 0.22, 0.032, '#c83424', profondeur=0.02, usure=0.15)
    pochoir('flanc_int', ['R-2', '6 TUBES'], (X - 0.262, Y + 0.125, Zc + 0.06), (-1, 0, 0), 0.11, 0.1, '#e8e0c8', profondeur=0.02)
    pochoir('dessus', ['DANGER  SOUFFLE ARRIÈRE'], (X + 0.05, Y + 0.17, Zc + 0.234), (0, 0, 1), 0.3, 0.035, '#e0c040', haut_vec=(0, -1, 0))
    pochoir('dessus2', ['CHARGE  EXPLOSIVE'], (X + 0.08, Y - 0.04, Zc + 0.234), (0, 0, 1), 0.08, 0.2, '#c03020', haut_vec=(1, 0, 0))
    pochoir('flanc_ext', ['R-2  NACELLE 6 TUBES'], (X + 0.262, Y + 0.05, Zc + 0.06), (1, 0, 0), 0.34, 0.04, '#e8e0c8')
    return dict(pivots={}, cam_pilote=(0.3, 0.3, -0.62), detail=(X - 0.1, Y - 0.38, Zc + 0.0))


def support(X, Yc, Zc, larg, cote):
    # berceau sous l'arme, joues, tourillon, socle, vérin d'élévation et flexibles (commun aux armes)
    boite('berceau', (larg, 0.5, 0.04), (X, Yc, Zc - 0.14), bis=0.01, seg=1)
    for s in (-1, 1):
        boite('joue', (0.03, 0.2, 0.17), (X + s * (larg / 2 - 0.025), Yc + 0.02, Zc - 0.23), bis=0.008, seg=1)
        vis((X + s * (larg / 2 - 0.008), Yc + 0.02, Zc - 0.25), (s, 0, 0), r=0.016, long=0.012)
    cyl('tourillon', 0.03, larg + 0.03, (X, Yc + 0.02, Zc - 0.25), (1, 0, 0), n=16, zone=Z_ACIER, bis=0.004)
    boite('socle', (0.16, 0.2, 0.14), (X, Yc + 0.02, Zc - 0.33), bis=0.02, seg=1)
    xv = X + cote * 0.04
    verin('verin', (xv, Yc - 0.26, Zc - 0.33), (xv, Yc + 0.2, Zc - 0.17))
    tuyau('hydro1', [(xv + cote * 0.03, Yc - 0.18, Zc - 0.32), (xv + cote * 0.06, Yc - 0.24, Zc - 0.28), (xv + cote * 0.07, Yc - 0.3, Zc - 0.34), (xv + cote * 0.02, Yc - 0.12, Zc - 0.42)], 0.009, n=8)
    cyl('raccord', 0.014, 0.025, (xv + cote * 0.03, Yc - 0.18, Zc - 0.32), (1, 0, 0), n=6, zone=Z_LAITON, bis=0.0)

def flancs_boitier(X, Yc, Zc, t, zone=Z_PEINT):
    # boîtier biseauté, plaque du dessus nervurée, flancs vissés
    boite('boitier', t, (X, Yc, Zc), bis=0.03, seg=2, zone=zone)
    boite('couvercle', (t[0] - 0.08, t[1] - 0.12, 0.035), (X, Yc - 0.01, Zc + t[2] / 2 + 0.012), bis=0.01, seg=1, zone=zone)
    for i in range(4):
        boite('nervure', (t[0] - 0.12, 0.016, 0.016), (X, Yc - t[1] / 2 + 0.12 + i * (t[1] - 0.24) / 3, Zc + t[2] / 2 + 0.035), bis=0.004, seg=1, zone=zone)
    for s in (-1, 1):
        x = X + s * (t[0] / 2 + 0.01)
        boite('flanc', (0.024, t[1] - 0.14, t[2] - 0.08), (x, Yc, Zc - 0.005), bis=0.007, seg=1, zone=zone)
        for (dy, dz) in ((-1, 1), (1, 1), (-1, -1), (1, -1)):
            vis((x + s * 0.012, Yc + dy * (t[1] / 2 - 0.1), Zc + dz * (t[2] / 2 - 0.065)), (s, 0, 0), r=0.009)
    boite('arriere', (t[0] - 0.04, 0.035, t[2] - 0.04), (X, Yc - t[1] / 2 - 0.012, Zc), bis=0.012, seg=1, zone=Z_ACIER)
    for (dx, dz) in ((-1, 1), (1, 1), (-1, -1), (1, -1)):
        vis((X + dx * (t[0] / 2 - 0.05), Yc - t[1] / 2 - 0.03, Zc + dz * (t[2] / 2 - 0.05)), (0, -1, 0), r=0.009)

@arme
def flamer():
    PAL.update(peint='#3e4038', peint2='#7a6a4a', chaleur=(1.95, 2.27))
    X, Zc = -1.05, -0.92
    flancs_boitier(X, 1.25, Zc, (0.32, 0.6, 0.26))
    # réservoir de carburant (dessus), sangles, bouchon, manomètre
    tour('reservoir', [(0.0, -0.27), (0.07, -0.265), (0.11, -0.245), (0.13, -0.21), (0.13, 0.21), (0.11, 0.245), (0.07, 0.265), (0.0, 0.27)],
         (X, 1.2, -0.67), (0, 1, 0), n=24, zone=Z_OGIVE)
    cyl('bande_res', 0.133, 0.04, (X, 1.36, -0.67), n=24, zone=Z_RAYURE, bis=0.0)
    for yy in (1.05, 1.32):
        tour('sangle', [(0.131, -0.012), (0.138, -0.012), (0.138, 0.012), (0.131, 0.012), (0.131, -0.012)], (X, yy, -0.67), (0, 1, 0), n=24, zone=Z_ACIER)
        boite('sangle_pied', (0.2, 0.03, 0.06), (X, yy, -0.765), bis=0.006, seg=1, zone=Z_ACIER)
    cyl('bouchon', 0.03, 0.03, (X - 0.03, 1.12, -0.54), (0, 0, 1), n=12, zone=Z_LAITON, bis=0.004)
    cyl('mano', 0.03, 0.02, (X + 0.1, 0.99, -0.6), (0.6, -0.8, 0.3), n=16, zone=Z_ACIER, bis=0.003)
    cyl('mano_verre', 0.025, 0.005, Vector((X + 0.1, 0.99, -0.6)) + Vector((0.6, -0.8, 0.3)).normalized() * 0.012, (0.6, -0.8, 0.3), n=16, zone=Z_PEINT2)
    cyl_ab('mano_tige', (X + 0.06, 1.03, -0.64), (X + 0.1, 0.99, -0.6), 0.008, n=6)
    # bouteille de gaz propulseur (côté pilote) et vanne
    cyl('bouteille', 0.05, 0.4, (X + 0.2, 1.15, -0.82), n=16, zone=Z_PEINT2, bis=0.012)
    tour('bouteille_tete', [(0.05, 0.0), (0.045, 0.02), (0.02, 0.035), (0.0, 0.04)], (X + 0.2, 1.35, -0.82), (0, 1, 0), n=16, zone=Z_PEINT2)
    for yy in (1.02, 1.28):
        boite('collier_b', (0.03, 0.02, 0.11), (X + 0.18, yy, -0.82), bis=0.004, seg=1, zone=Z_ACIER)
    cyl('vanne', 0.012, 0.04, (X + 0.2, 1.4, -0.82), n=8)
    tour('volant', [(0.03, -0.005), (0.036, -0.005), (0.036, 0.005), (0.03, 0.005), (0.03, -0.005)], (X + 0.2, 1.42, -0.82), (0, 1, 0), n=12, zone=Z_OGIVE)
    # canon : tube, gaine percée, buse, allumeur
    cyl('tube_lf', 0.062, 0.72, (X, 1.86, -0.90), n=16, zone=Z_BRONZE, bis=0.006)
    cyl('gaine', 0.085, 0.42, (X, 1.75, -0.90), n=20, zone=Z_PEINT, bis=0.008)
    for k in range(5):
        for q in range(6):
            a = 2 * math.pi * q / 6 + (0.5 if k % 2 else 0)
            n_ = Vector((math.cos(a), 0, math.sin(a)))
            cyl('trou_gaine', 0.012, 0.006, Vector((X, 1.6 + k * 0.07, -0.90)) + n_ * 0.085, n_, n=8, zone=Z_NOIR, bis=0.0)
    tour('buse', [(0.06, -0.06), (0.1, -0.05), (0.11, 0.03), (0.09, 0.06), (0.05, 0.06), (0.035, 0.0), (0.035, -0.06), (0.06, -0.06)],
         (X, 2.21, -0.90), (0, 1, 0), n=20, zone=Z_BRONZE, zf_rayon=(0.04, Z_NOIR))
    cyl_ab('allumeur', (X, 2.0, -0.97), (X, 2.25, -0.985), 0.012, n=8, zone=Z_ACIER)
    cyl('allumeur_bout', 0.014, 0.02, (X, 2.26, -0.985), n=8, zone=Z_CUIVRE)
    cyl_ab('allumeur_fil', (X, 2.0, -0.97), (X, 1.55, -0.99), 0.006, n=6, zone=Z_CAOUT)
    for yy in (1.55, 2.0):
        tour('collier_t', [(0.062, -0.012), (0.075, -0.012), (0.075, 0.012), (0.062, 0.012), (0.062, -0.012)], (X, yy, -0.90), (0, 1, 0), n=16, zone=Z_ACIER)
    tuyau('flex1', [(X - 0.04, 1.44, -0.73), (X - 0.05, 1.56, -0.74), (X - 0.05, 1.6, -0.84), (X - 0.03, 1.56, -0.88)], 0.016, n=10)
    tuyau('flex2', [(X + 0.2, 1.44, -0.82), (X + 0.18, 1.55, -0.8), (X + 0.1, 1.58, -0.84), (X + 0.06, 1.55, -0.88)], 0.011, n=8)
    support(X, 1.25, Zc, 0.24, 1)
    pochoir('reservoir', ['INFLAMMABLE'], (X + 0.131, 1.2, -0.67), (1, 0, 0), 0.26, 0.05, '#e8e0c8', haut_vec=(0, 0, 1))
    pochoir('flanc_int', ['LF-4  LANCE-FLAMMES', 'PRESSION 200 BAR'], (X + 0.172, 1.25, Zc + 0.02), (1, 0, 0), 0.32, 0.06, '#d8d2c0', profondeur=0.012)
    pochoir('bouteille', ['GAZ'], (X + 0.25, 1.15, -0.82), (1, 0, 0), 0.12, 0.04, '#1a1a1a')
    vide('bouche', (X, 2.27, -0.90))
    return dict(pivots={}, cam_pilote=(-0.3, 0.3, -0.62), detail=(X + 0.12, 1.25, Zc + 0.1))

@arme
def laser():
    PAL.update(peint='#8f918c', peint2='#3c3f43', chaleur=(1.9, 2.22), lueur='#40e8ff')
    X, Zc = -1.05, -0.92
    flancs_boitier(X, 1.35, Zc, (0.34, 0.7, 0.28))
    # radiateur à ailettes (dessus)
    for k in range(9):
        boite('ailette', (0.22, 0.012, 0.07), (X, 1.08 + k * 0.05, Zc + 0.2), bis=0.003, seg=1, zone=Z_PEINT2)
    boite('ailette_pied', (0.24, 0.46, 0.02), (X, 1.28, Zc + 0.16), bis=0.005, seg=1, zone=Z_PEINT2)
    # bande lumineuse des flancs (objet émissif à part)
    for s in (-1, 1):
        boite('bande_l', (0.008, 0.5, 0.018), (X + s * 0.187, 1.36, Zc + 0.06), bis=0.0, seg=1, zone=Z_NOIR, groupe='lueur')
        boite('bande_l', (0.008, 0.5, 0.018), (X + s * 0.187, 1.36, Zc - 0.04), bis=0.0, seg=1, zone=Z_NOIR, groupe='lueur')
    # condensateurs (côté pilote)
    for k in range(3):
        cyl('condo', 0.035, 0.16, (X + 0.21, 1.12 + k * 0.09, Zc - 0.04), (0, 0, 1), n=14, zone=Z_PEINT2, bis=0.006)
        cyl('condo_tete', 0.03, 0.012, (X + 0.21, 1.12 + k * 0.09, Zc + 0.045), (0, 0, 1), n=14, zone=Z_ACIER)
    boite('condo_pied', (0.08, 0.3, 0.03), (X + 0.21, 1.21, Zc - 0.13), bis=0.006, seg=1, zone=Z_ACIER)
    tuyau('cable_hv1', [(X + 0.21, 1.12, Zc + 0.05), (X + 0.24, 1.15, Zc + 0.1), (X + 0.2, 1.55, Zc + 0.1), (X + 0.1, 1.72, Zc + 0.04)], 0.014, n=8)
    tuyau('cable_hv2', [(X + 0.21, 1.3, Zc + 0.05), (X + 0.23, 1.4, Zc + 0.11), (X + 0.15, 1.65, Zc + 0.12), (X + 0.08, 1.76, Zc + 0.07)], 0.012, n=8, zone=Z_RAYURE)
    # canon : corps conique, trois dissipateurs, lentille
    cyl('canon_l', 0.13, 0.5, (X, 1.95, -0.90), n=28, zone=Z_PEINT, bis=0.01, r2=0.095)
    for k, yy in enumerate((1.8, 1.94, 2.08)):
        tour('dissip', [(0.11 - k * 0.008, -0.02), (0.145 - k * 0.006, -0.02), (0.145 - k * 0.006, 0.02), (0.11 - k * 0.008, 0.02), (0.11 - k * 0.008, -0.02)],
             (X, yy, -0.90), (0, 1, 0), n=28, zone=Z_BRONZE)
        for q in range(6):
            a = 2 * math.pi * q / 6
            vis((X + math.cos(a) * 0.13, yy - 0.02, -0.90 + math.sin(a) * 0.13), (0, -1, 0), r=0.006, long=0.005)
    tour('emetteur', [(0.05, -0.02), (0.095, -0.02), (0.095, 0.02), (0.08, 0.03), (0.05, 0.03), (0.05, -0.02)], (X, 2.21, -0.90), (0, 1, 0), n=24, zone=Z_ACIER)
    tour('lentille', [(0.0, -0.01), (0.05, -0.01), (0.048, 0.005), (0.03, 0.018), (0.0, 0.022)], (X, 2.225, -0.90), (0, 1, 0), n=20, zone=Z_NOIR, groupe='lueur')
    support(X, 1.3, Zc, 0.26, 1)
    pochoir('flanc_int', ['LASER LOURD  L-9', 'CLASSE 4  NE PAS REGARDER'], (X + 0.182, 1.36, Zc + 0.01), (1, 0, 0), 0.4, 0.05, '#1a1a1a', profondeur=0.012)
    pochoir('canon', ['DANGER  RAYON'], (X + 0.115, 1.88, -0.86), (0.95, 0, 0.3), 0.14, 0.03, '#c03020', profondeur=0.03)
    vide('bouche', (X, 2.24, -0.90))
    return dict(pivots={}, cam_pilote=(-0.3, 0.3, -0.62), detail=(X + 0.15, 1.4, Zc + 0.05))

@arme
def gl():
    PAL.update(peint='#4f553f', peint2='#7d7356', chaleur=(1.85, 2.13))
    X, Zc = 1.10, -0.90
    flancs_boitier(X, 1.3, Zc, (0.44, 0.6, 0.34))
    # barillet à six chambres (objet à part, pivot sur l'axe : le jeu peut le faire tourner)
    A = Vector((X, 1.55, -0.85))
    cyl('barillet_corps', 0.24, 0.3, A, n=36, zone=Z_PEINT, bis=0.02, seg=2, groupe='barillet')
    for k in range(6):
        t = 2 * math.pi * k / 6 + math.pi / 6
        o = A + Vector((math.cos(t) * 0.15, 0, math.sin(t) * 0.15))
        tour('chambre', [(0.052, -0.03), (0.066, -0.03), (0.066, 0.152), (0.06, 0.158), (0.052, 0.158), (0.052, -0.03)], o, (0, 1, 0),
             n=16, zone=Z_ACIER, groupe='barillet', zf_rayon=(0.0535, Z_NOIR))
        cyl('rainure', 0.012, 0.29, A + Vector((math.cos(t + math.pi / 6) * 0.238, 0, math.sin(t + math.pi / 6) * 0.238)), n=6, zone=Z_NOIR, groupe='barillet', bis=0.0)
        g = 'grenade_%d' % (k + 1)
        tour(g, [(0.0, -0.05), (0.048, -0.05), (0.05, -0.03), (0.05, 0.02), (0.046, 0.05), (0.03, 0.075), (0.012, 0.088), (0.0, 0.09)],
             o + Vector((0, 0.03, 0)), (0, 1, 0), n=14, zone=Z_OGIVE, groupe=g, zones=[(0.0, 0.02, Z_RAYURE), (0.08, 0.2, Z_LAITON)])
    cyl('barillet_axe', 0.04, 0.36, A, n=14, zone=Z_CHROME, groupe='barillet')
    # canon et frein de bouche
    cyl('canon_g', 0.1, 0.42, (X, 1.9, -0.85), n=24, zone=Z_BRONZE, bis=0.01)
    tour('frein', [(0.05, -0.05), (0.115, -0.05), (0.115, 0.05), (0.1, 0.06), (0.05, 0.06), (0.05, -0.05)], (X, 2.07, -0.85), (0, 1, 0), n=24, zone=Z_ACIER,
         zf_rayon=(0.055, Z_NOIR))
    for s in (-1, 1):
        boite('event', (0.012, 0.05, 0.05), (X + s * 0.112, 2.07, -0.85), bis=0.0, seg=1, zone=Z_NOIR)
    boite('guidon', (0.02, 0.04, 0.05), (X, 2.03, -0.72), bis=0.004, seg=1, zone=Z_ACIER)
    tour('collier_c', [(0.1, -0.015), (0.112, -0.015), (0.112, 0.015), (0.1, 0.015), (0.1, -0.015)], (X, 1.78, -0.85), (0, 1, 0), n=24, zone=Z_ACIER)
    # boîte de cartouches côté pilote
    boite('chargeur', (0.08, 0.22, 0.16), (X - 0.27, 1.25, Zc - 0.02), bis=0.01, seg=1, zone=Z_PEINT2)
    tuyau('anse', [(X - 0.31, 1.18, Zc + 0.04), (X - 0.34, 1.2, Zc + 0.04), (X - 0.34, 1.3, Zc + 0.04), (X - 0.31, 1.32, Zc + 0.04)], 0.008, n=8, zone=Z_ACIER)
    support(X, 1.3, Zc, 0.3, -1)
    pochoir('flanc_int', ['LG-6  40 MM', 'GRENADES HE'], (X - 0.232, 1.33, Zc + 0.05), (-1, 0, 0), 0.24, 0.07, '#e8e0c8', profondeur=0.012)
    pochoir('chargeur', ['40 MM'], (X - 0.311, 1.25, Zc - 0.02), (-1, 0, 0), 0.14, 0.05, '#e8e0c8', profondeur=0.012)
    pochoir('barillet', ['6'], (X - 0.241, 1.55, -0.85), (-1, 0, 0), 0.08, 0.08, '#e0c040', profondeur=0.02)
    vide('bouche', (X, 2.13, -0.85))
    return dict(pivots={'barillet': A}, cam_pilote=(0.3, 0.3, -0.62), detail=(X - 0.15, 1.4, Zc + 0.05))

@arme
def arc():
    PAL.update(peint='#3a4554', peint2='#c8c4b4', chaleur=False, lueur='#b070ff')
    X, Zc = 1.10, -0.90
    flancs_boitier(X, 1.25, Zc, (0.4, 0.6, 0.32))
    # tige centrale, bobines de cuivre, isolateurs en céramique
    cyl('tige', 0.05, 0.8, (X, 1.75, -0.85), n=14, zone=Z_ACIER, bis=0.006)
    for k in range(7):
        yy = 1.5 + k * 0.08
        tour('bobine', [(0.06, -0.02), (0.14, -0.02), (0.145, -0.012), (0.145, 0.012), (0.14, 0.02), (0.06, 0.02), (0.06, -0.02)], (X, yy, -0.85), (0, 1, 0), n=24, zone=Z_CUIVRE)
        if k < 6:
            tour('isolant', [(0.05, -0.02), (0.075, -0.02), (0.085, -0.008), (0.075, 0.0), (0.085, 0.008), (0.075, 0.02), (0.05, 0.02), (0.05, -0.02)],
                 (X, yy + 0.04, -0.85), (0, 1, 0), n=16, zone=Z_PEINT2)
    for q in range(4):
        a = 2 * math.pi * q / 4 + math.pi / 4
        cyl_ab('cage', (X + math.cos(a) * 0.16, 1.45, -0.85 + math.sin(a) * 0.16), (X + math.cos(a) * 0.12, 2.1, -0.85 + math.sin(a) * 0.12), 0.01, n=6, zone=Z_ACIER)
    tour('collet', [(0.05, -0.03), (0.18, -0.03), (0.18, 0.03), (0.05, 0.03), (0.05, -0.03)], (X, 1.43, -0.85), (0, 1, 0), n=28, zone=Z_PEINT)
    # boule émettrice (émissive à part) et sa monture
    tour('monture', [(0.05, -0.04), (0.13, -0.04), (0.14, 0.0), (0.12, 0.02), (0.05, 0.02), (0.05, -0.04)], (X, 2.12, -0.85), (0, 1, 0), n=24, zone=Z_ACIER)
    prof = [(0.0, -0.15)] + [(0.15 * math.sin(math.pi * i / 10), -0.15 * math.cos(math.pi * i / 10)) for i in range(1, 10)] + [(0.0, 0.15)]
    tour('sphere', prof, (X, 2.24, -0.85), (0, 1, 0), n=20, zone=Z_NOIR, groupe='lueur')
    # câbles haute tension et isolateurs du boîtier
    for s in (-1, 1):
        tour('isol_hv', [(0.0, 0.0), (0.03, 0.0), (0.03, 0.02), (0.04, 0.03), (0.025, 0.04), (0.035, 0.05), (0.02, 0.06), (0.0, 0.065)],
             (X + s * 0.1, 1.1, Zc + 0.175), (0, 0, 1), n=12, zone=Z_PEINT2)
        tuyau('cable_hv', [(X + s * 0.1, 1.1, Zc + 0.24), (X + s * 0.12, 1.2, Zc + 0.3), (X + s * 0.1, 1.42, Zc + 0.2), (X + s * 0.05, 1.47, Zc + 0.1)], 0.012, n=8,
              zone=Z_RAYURE if s < 0 else Z_CAOUT)
    support(X, 1.25, Zc, 0.28, -1)
    pochoir('flanc_int', ['ARC  AE-3', 'HAUTE TENSION'], (X - 0.212, 1.25, Zc + 0.04), (-1, 0, 0), 0.26, 0.07, '#e0c040', profondeur=0.012)
    pochoir('dessus', ['⚡ 40 kV ⚡'], (X, 1.25, Zc + 0.189), (0, 0, 1), 0.2, 0.05, '#e0c040', haut_vec=(0, -1, 0), profondeur=0.01)
    vide('bouche', (X, 2.39, -0.85))
    return dict(pivots={}, cam_pilote=(0.3, 0.3, -0.62), detail=(X - 0.12, 1.5, Zc + 0.08))

@arme
def railgun():
    PAL.update(peint='#34404e', peint2='#7f7a6c', chaleur=(2.0, 2.45), lueur='#3aa8ff')
    X, Zc = 1.10, -0.92
    flancs_boitier(X, 1.2, Zc, (0.44, 0.55, 0.34))
    # rails, plaques de cuivre, frettes et bobines
    for s in (-1, 1):
        boite('rail', (0.06, 1.2, 0.2), (X + s * 0.1, 1.85, -0.85), bis=0.012, seg=1, zone=Z_PEINT)
        boite('rail_cuivre', (0.012, 1.18, 0.12), (X + s * 0.066, 1.86, -0.85), bis=0.0, seg=1, zone=Z_CUIVRE)
        for k in range(10):
            vis((X + s * 0.132, 1.32 + k * 0.12, -0.85 + 0.06), (s, 0, 0), r=0.007, long=0.006)
            vis((X + s * 0.132, 1.32 + k * 0.12, -0.85 - 0.06), (s, 0, 0), r=0.007, long=0.006)
    for k in range(4):
        yy = 1.55 + k * 0.2
        tour('bobine_r', [(0.16, -0.03), (0.2, -0.03), (0.205, -0.02), (0.205, 0.02), (0.2, 0.03), (0.16, 0.03), (0.16, -0.03)], (X, yy, -0.85), (0, 1, 0), n=28, zone=Z_CUIVRE)
        boite('frette_r', (0.3, 0.04, 0.05), (X, yy, -0.68), bis=0.008, seg=1, zone=Z_ACIER)
        boite('frette_r', (0.3, 0.04, 0.05), (X, yy, -1.02), bis=0.008, seg=1, zone=Z_ACIER)
    boite('noyau', (0.08, 1.2, 0.05), (X, 1.85, -0.85), bis=0.0, seg=1, zone=Z_NOIR, groupe='lueur')
    boite('bouche_r', (0.3, 0.05, 0.26), (X, 2.43, -0.85), bis=0.015, seg=1, zone=Z_ACIER)
    # condensateurs (dessus) et câbles
    for s in (-1, 1):
        cyl('condo', 0.06, 0.34, (X + s * 0.11, 1.14, Zc + 0.24), n=20, zone=Z_PEINT2, bis=0.01)
        cyl('condo_tete', 0.05, 0.02, (X + s * 0.11, 1.32, Zc + 0.24), n=20, zone=Z_ACIER)
        tuyau('cable_r', [(X + s * 0.11, 1.33, Zc + 0.24), (X + s * 0.12, 1.4, Zc + 0.24), (X + s * 0.13, 1.48, Zc + 0.15), (X + s * 0.13, 1.5, Zc + 0.1)], 0.014, n=8)
    support(X, 1.2, Zc, 0.3, -1)
    pochoir('flanc_int', ['CANON EM  R-12', 'CHARGE 9 MJ'], (X - 0.232, 1.2, Zc + 0.04), (-1, 0, 0), 0.26, 0.07, '#e8e0c8', profondeur=0.012)
    pochoir('rail', ['DANGER  HAUTE TENSION'], (X - 0.131, 1.95, -0.85), (-1, 0, 0), 0.5, 0.04, '#e0c040', profondeur=0.012)
    vide('bouche', (X, 2.46, -0.85))
    return dict(pivots={}, cam_pilote=(0.3, 0.3, -0.62), detail=(X - 0.1, 1.5, Zc + 0.1))

if ARME not in ARMES:
    raise SystemExit('arme inconnue : %s (%s)' % (ARME, ', '.join(ARMES)))
INFO = ARMES[ARME]()
note('pièces bâties : %d corps, groupes %s' % (len(PIECES), {k: len(v) for k, v in GROUPES.items()}))

# ---------------------------------------------------------------- fusion, normales

def fusion(nom, obs, pivot=None):
    actif(obs[0])
    for o in obs[1:]: o.select_set(True)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = nom; ob.data.name = nom
    if pivot is not None:
        ob.data.transform(Matrix.Translation(-Vector(pivot))); ob.location = Vector(pivot)
    me = ob.data
    for p in me.polygons: p.use_smooth = True
    try: me.set_sharp_from_angle(angle=math.radians(38))
    except Exception as e: note('angle :', e)
    m = ob.modifiers.new('wn', 'WEIGHTED_NORMAL'); m.keep_sharp = True; m.weight = 50
    actif(ob); bpy.ops.object.modifier_apply(modifier='wn')
    return ob

PIECES_NOMS = [(o.name.split('.')[0], sum(len(p.vertices) - 2 for p in o.data.polygons)) for o in PIECES + sum(GROUPES.values(), [])]
OBJS = []
corps = fusion('corps', PIECES); OBJS.append(corps)
for g, obs in GROUPES.items():
    ob = fusion(g, obs, INFO['pivots'].get(g))
    if g.startswith('ogive_') or g.startswith('grenade_'):
        # pivot de l'ogive : son centre
        bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        c = sum(bb, Vector()) / 8
        ob.data.transform(Matrix.Translation(-c)); ob.location = c
    OBJS.append(ob)
TRIS = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in OBJS}
note('triangles :', sum(TRIS.values()), TRIS)
if '--compte' in ARGS:
    from collections import Counter
    cc = Counter()
    for o in PIECES_NOMS: cc[o[0]] += o[1]
    note('par pièce :', cc.most_common(25)); raise SystemExit(0)

# ---------------------------------------------------------------- UV (tout dans une même image)
EMISSIFS = {'voyant': ('#3a2a10', '#ffa020'), 'lueur': ('#101418', PAL.get('lueur', '#40e0ff'))}
CUITS = [o for o in OBJS if o.name not in EMISSIFS]
actif(CUITS[0])
for o in CUITS: o.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.002, scale_to_bounds=False)
bpy.ops.object.mode_set(mode='OBJECT')
# faces sombres de l'intérieur (âmes, fonds de tubes, fentes) : presque pas de place dans l'image
for o in CUITS:
    me = o.data; zl = me.attributes['zone'].data; uv = me.uv_layers.active.data
    for p in me.polygons:
        if abs(zl[p.index].value - Z_NOIR) < 0.5:
            idx = list(p.loop_indices); c = sum((uv[i].uv for i in idx), Vector((0, 0))) / len(idx)
            for i in idx: uv[i].uv = c + (uv[i].uv - c) * 0.12
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.pack_islands(margin=0.0025, rotate=True)
bpy.ops.object.mode_set(mode='OBJECT')
note('UV faits')

# ---------------------------------------------------------------- matériau source procédural
src = bpy.data.materials.new('source')
N = Noeuds(src)
geo = N.n.new('ShaderNodeNewGeometry')
P = geo.outputs['Position']; Nw = geo.outputs['Normal']
sep = N.n.new('ShaderNodeSeparateXYZ'); N.l.new(P, sep.inputs[0]); PX, PY, PZ = sep.outputs
Z = N.attr('zone')
zm = {k: N.zone(Z, k) for k in range(11)}
n_grand = N.bruit(P, 2.5, 4, 0.55)
n_moy = N.bruit(P, 14, 5, 0.6)
n_fin = N.bruit(P, 90, 3, 0.6)
n_grain = N.bruit(P, 400, 2, 0.5)
# arêtes : écart entre la normale arrondie (Bevel) et la vraie normale
bev = N.n.new('ShaderNodeBevel'); bev.samples = 8; bev.inputs['Radius'].default_value = 0.006
arete = N.m('SUBTRACT', 1.0, N.vm('DOT_PRODUCT', bev.outputs['Normal'], Nw))
arete = N.lisse(arete, 0.004, 0.06)
# cavités : occlusion locale
aon = N.n.new('ShaderNodeAmbientOcclusion'); aon.samples = 8; aon.inputs['Distance'].default_value = 0.035; aon.only_local = False
cav = N.un_moins(aon.outputs['AO'])
cav = N.lisse(cav, 0.15, 0.85)
# usure des arêtes (peinture arrachée) et éclats
usure = N.m('ADD', N.m('MULTIPLY', arete, 1.1), N.m('MULTIPLY', N.m('SUBTRACT', n_moy, 0.5), 0.6))
usure = N.m('ADD', usure, N.m('MULTIPLY', N.m('SUBTRACT', n_fin, 0.5), 0.45))
usure = N.lisse(usure, 0.6, 0.66)
eclats = N.lisse(N.bruit(P, 9, 8, 0.75), 0.71, 0.725)
usure = N.m('MAXIMUM', usure, N.m('MULTIPLY', eclats, 0.85))
# rayures fines
wv = N.n.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'DIAGONAL'
N.l.new(P, wv.inputs['Vector']); wv.inputs['Scale'].default_value = 35; wv.inputs['Distortion'].default_value = 18
wv.inputs['Detail'].default_value = 6; wv.inputs['Detail Scale'].default_value = 1.5
rayure = N.m('MULTIPLY', N.lisse(wv.outputs['Fac'], 0.965, 0.99), N.lisse(N.bruit(P, 3.5, 2, 0.5), 0.5, 0.62))
# coulures de crasse verticales
vsc = N.n.new('ShaderNodeVectorMath'); vsc.operation = 'MULTIPLY'; N.l.new(P, vsc.inputs[0]); vsc.inputs[1].default_value = (40, 40, 2.5)
coulure = N.lisse(N.bruit(vsc.outputs[0], 1.0, 3, 0.5), 0.55, 0.75)
# zones peintes
peinte = N.m('MAXIMUM', N.m('MAXIMUM', zm[Z_PEINT], zm[Z_PEINT2]), N.m('MAXIMUM', zm[Z_RAYURE], zm[Z_OGIVE]))
# couleurs de base
def varie(c1, c2, f): return N.mix(f, srgb(c1), srgb(c2))
c_peint = varie(PAL['peint'], '#2e3133' if ARME == 'minigun' else '#454a37', N.lisse(n_grand, 0.35, 0.7))
c_peint2 = varie(PAL['peint2'], '#6e6247', N.lisse(n_grand, 0.3, 0.7))
c_acier = varie('#4b4e52', '#65686c', N.lisse(n_moy, 0.3, 0.7))
c_bronze = varie('#232426', '#303236', n_moy)
stripe = N.m('GREATER_THAN', N.m('FRACT', N.m('MULTIPLY', N.m('ADD', N.m('ADD', PX, PY), PZ), 11.0)), 0.5)
c_rayure = N.mix(stripe, srgb('#151515'), srgb('#c79a1e'))
c_laiton = varie('#9c7a3a', '#b8954e', n_moy)
c_caout = varie('#161718', '#222324', n_fin)
c_cuivre = varie('#8a5030', '#a8673c', n_moy)
c_noir = srgb('#0b0b0c')
c_chrome = srgb('#c9cbcd')
c_ogive = varie('#6c2a1c', '#5a2418', n_grand)
col = c_peint
for k, c in ((Z_PEINT2, c_peint2), (Z_ACIER, c_acier), (Z_BRONZE, c_bronze), (Z_RAYURE, c_rayure), (Z_LAITON, c_laiton),
             (Z_CAOUT, c_caout), (Z_CUIVRE, c_cuivre), (Z_NOIR, c_noir), (Z_CHROME, c_chrome), (Z_OGIVE, c_ogive)):
    col = N.mix(zm[k], col, c)
# bleuissement de chaleur au bout des canons (minigun)
if PAL.get('chaleur'):
    y0, y1 = PAL['chaleur'] if isinstance(PAL['chaleur'], tuple) else (2.2, 2.62)
    ch = N.m('MULTIPLY', N.lisse(PY, y0, y1), zm[Z_BRONZE])
    teinte = N.mix(N.lisse(PY, y0 + (y1 - y0) * 0.35, y1 - 0.02), srgb('#3a3020'), srgb('#283246'))
    col = N.mix(N.m('MULTIPLY', ch, 0.75), col, teinte)
# pochoirs projetés (sur la peinture, avant l'usure)
masque_poch = None
for i, pc in enumerate(POCHOIRS):
    tc = N.n.new('ShaderNodeTexCoord'); tc.object = pc['vide']
    sxyz = N.n.new('ShaderNodeSeparateXYZ'); N.l.new(tc.outputs['Object'], sxyz.inputs[0])
    u = N.m('ADD', N.m('DIVIDE', sxyz.outputs[0], pc['larg']), 0.5)
    v = N.m('ADD', N.m('DIVIDE', sxyz.outputs[1], pc['haut']), 0.5)
    cxyz = N.n.new('ShaderNodeCombineXYZ'); N.l.new(u, cxyz.inputs[0]); N.l.new(v, cxyz.inputs[1])
    it = N.n.new('ShaderNodeTexImage'); it.image = bpy.data.images.load(pc['image']); it.image.colorspace_settings.name = 'Non-Color'
    it.extension = 'CLIP'; it.interpolation = 'Cubic'
    N.l.new(cxyz.outputs[0], it.inputs['Vector'])
    face = N.lisse(N.vm('DOT_PRODUCT', Nw, tuple(pc['n'])), 0.55, 0.75)
    prof = N.m('LESS_THAN', N.m('ABSOLUTE', sxyz.outputs[2]), pc['prof'])
    a = N.m('MULTIPLY', N.m('MULTIPLY', it.outputs['Alpha'], face), prof)
    # pochoir un peu effacé
    a = N.m('MULTIPLY', a, N.un_moins(N.m('MULTIPLY', N.lisse(n_fin, 0.45, 0.75), pc['usure'])))
    col = N.mix(a, col, srgb(pc['couleur']))
    masque_poch = a if masque_poch is None else N.m('MAXIMUM', masque_poch, a)
# usure : la peinture part sur les arêtes et les éclats, l'acier dessous
us_p = N.m('MULTIPLY', usure, peinte)
col = N.mix(us_p, col, varie('#48494b', '#66686a', n_fin))
# acier nu : arêtes polies
col = N.mix(N.m('MULTIPLY', N.m('MULTIPLY', arete, 0.5), N.m('MAXIMUM', zm[Z_ACIER], zm[Z_BRONZE])), col, srgb('#7f8184'))
# rayures claires
col = N.mix(N.m('MULTIPLY', rayure, 0.7), col, srgb('#9a9a96'))
# crasse dans les creux et coulures
crasse = N.m('MINIMUM', 1.0, N.m('ADD', N.m('MULTIPLY', cav, 0.8), N.m('MULTIPLY', coulure, 0.35)))
crasse = N.m('MULTIPLY', crasse, N.un_moins(N.m('MAXIMUM', zm[Z_NOIR], zm[Z_CHROME])))
col = N.mix(N.m('MULTIPLY', crasse, 0.55), col, srgb('#2b241c'))
# rugosité et métal
rg = N.m('ADD', 0.58, N.m('MULTIPLY', n_moy, 0.18))
for k, v in ((Z_ACIER, N.m('ADD', 0.34, N.m('MULTIPLY', n_moy, 0.2))), (Z_BRONZE, N.m('ADD', 0.42, N.m('MULTIPLY', n_fin, 0.15))),
             (Z_LAITON, 0.32), (Z_CAOUT, 0.82), (Z_CUIVRE, 0.35), (Z_NOIR, 0.75), (Z_CHROME, 0.12), (Z_RAYURE, 0.5), (Z_OGIVE, 0.48)):
    rg = N.mixf(zm[k], rg, v)
if masque_poch is not None: rg = N.mixf(masque_poch, rg, 0.5)
rg = N.mixf(us_p, rg, 0.3)
rg = N.mixf(N.m('MULTIPLY', rayure, 0.6), rg, 0.25)
rg = N.m('MINIMUM', 1.0, N.m('ADD', rg, N.m('MULTIPLY', crasse, 0.25)))
mt = N.m('ADD', 0.0, 0.0)
for k, v in ((Z_ACIER, 1.0), (Z_BRONZE, 0.85), (Z_LAITON, 1.0), (Z_CUIVRE, 1.0), (Z_NOIR, 0.4), (Z_CHROME, 1.0)):
    mt = N.mixf(zm[k], mt, v)
mt = N.mixf(us_p, mt, 1.0)
mt = N.mixf(N.m('MULTIPLY', rayure, 0.7), mt, 1.0)
mt = N.m('MULTIPLY', mt, N.un_moins(N.m('MULTIPLY', crasse, 0.4)))
# relief : épaisseur de peinture (bord des éclats), rayures creuses, grain, peau d'orange
h = N.m('MULTIPLY', N.un_moins(us_p), N.m('MULTIPLY', peinte, 0.00025))
h = N.m('SUBTRACT', h, N.m('MULTIPLY', rayure, 0.00012))
h = N.m('ADD', h, N.m('MULTIPLY', n_grain, 0.00004))
h = N.m('ADD', h, N.m('MULTIPLY', n_fin, 0.00006))
if masque_poch is not None: h = N.m('ADD', h, N.m('MULTIPLY', masque_poch, 0.00005))
bump = N.n.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0; bump.inputs['Strength'].default_value = 1.0
N.l.new(h, bump.inputs['Height'])
emis = N.n.new('ShaderNodeEmission')
bsdf = N.n.new('ShaderNodeBsdfPrincipled'); N.l.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
N.l.new(col, bsdf.inputs['Base Color']); N.l.new(rg, bsdf.inputs['Roughness']); N.l.new(mt, bsdf.inputs['Metallic'])
sortie = N.n.new('ShaderNodeOutputMaterial')
cmr = N.n.new('ShaderNodeCombineColor'); cmr.inputs[0].default_value = 1.0; N.l.new(rg, cmr.inputs[1]); N.l.new(mt, cmr.inputs[2])
SRC = dict(col=col, mr=cmr.outputs[0])
for o in CUITS:
    o.data.materials.clear(); o.data.materials.append(src)

# ---------------------------------------------------------------- cuisson
def image(nom, couleur):
    im = bpy.data.images.new(nom, TEX, TEX, alpha=False)
    im.colorspace_settings.name = 'sRGB' if couleur else 'Non-Color'
    return im
IM = dict(col=image('%s_couleur' % ARME, True), mr=image('%s_rugo_metal' % ARME, False),
          nrm=image('%s_normales' % ARME, False), ao=image('%s_ao' % ARME, False))
cible = N.n.new('ShaderNodeTexImage')
scene.world = bpy.data.worlds.new('monde')
def cuire(type_, cle, echant):
    if type_ == 'EMIT':
        N.l.new(SRC[cle], emis.inputs['Color']); N.l.new(emis.outputs[0], sortie.inputs['Surface'])
    else:
        N.l.new(bsdf.outputs[0], sortie.inputs['Surface'])
    cible.image = IM[cle]; N.n.active = cible; cible.select = True
    scene.cycles.samples = echant
    actif(CUITS[0])
    for o in CUITS: o.select_set(True)
    kw = dict(type=type_, margin=6, use_selected_to_active=False)
    if type_ == 'NORMAL': kw['normal_space'] = 'TANGENT'
    t = time.time(); bpy.ops.object.bake(**kw)
    note('cuisson %s %s (%.0f s)' % (type_, cle, time.time() - t))

ao_n = N.n.new('ShaderNodeAmbientOcclusion'); ao_n.samples = 24; ao_n.inputs['Distance'].default_value = 0.08
SRC['ao'] = ao_n.outputs['AO']
cuire('EMIT', 'col', 4)
cuire('EMIT', 'mr', 2)
cuire('NORMAL', 'nrm', 2)
cuire('EMIT', 'ao', 2)
px = np.empty(TEX * TEX * 4, np.float32); IM['col'].pixels.foreach_get(px)
ao = np.empty(TEX * TEX * 4, np.float32); IM['ao'].pixels.foreach_get(ao)
f = 0.55 + 0.45 * ao[0::4]
for c in range(3): px[c::4] *= f
IM['col'].pixels.foreach_set(px)
# rugosité un peu plus haute dans les creux
mr = np.empty(TEX * TEX * 4, np.float32); IM['mr'].pixels.foreach_get(mr)
mr[1::4] = np.minimum(1.0, mr[1::4] + (1 - ao[0::4]) * 0.15); mr[0::4] = 1.0
IM['mr'].pixels.foreach_set(mr)
for k in ('col', 'mr', 'nrm'):
    IM[k].pack()
    if APERCUS:
        os.makedirs(APERCUS, exist_ok=True); IM[k].save(filepath=os.path.join(APERCUS, 'tex-%s.png' % k))

# ---------------------------------------------------------------- matériaux du jeu
def mat_jeu(nom):
    m = bpy.data.materials.new(nom); G = Noeuds(m)
    pb = G.n.new('ShaderNodeBsdfPrincipled'); out = G.n.new('ShaderNodeOutputMaterial'); G.l.new(pb.outputs[0], out.inputs['Surface'])
    tc = G.n.new('ShaderNodeTexImage'); tc.image = IM['col']; G.l.new(tc.outputs['Color'], pb.inputs['Base Color'])
    tm = G.n.new('ShaderNodeTexImage'); tm.image = IM['mr']
    sp = G.n.new('ShaderNodeSeparateColor'); G.l.new(tm.outputs['Color'], sp.inputs[0])
    G.l.new(sp.outputs[1], pb.inputs['Roughness']); G.l.new(sp.outputs[2], pb.inputs['Metallic'])
    tn = G.n.new('ShaderNodeTexImage'); tn.image = IM['nrm']
    nm = G.n.new('ShaderNodeNormalMap'); G.l.new(tn.outputs['Color'], nm.inputs['Color']); G.l.new(nm.outputs[0], pb.inputs['Normal'])
    return m
M_ARME = mat_jeu('arme')
M_PART = {}
for o in CUITS:
    nom = 'arme'
    if o.name in ('canons', 'barillet'): nom = o.name
    elif o.name.startswith('ogive_') or o.name.startswith('grenade_'): nom = 'ogives'
    if nom not in M_PART: M_PART[nom] = M_ARME if nom == 'arme' else mat_jeu(nom)
    o.data.materials.clear(); o.data.materials.append(M_PART[nom])
for o in OBJS:
    if o.name in EMISSIFS:
        mv = bpy.data.materials.new(o.name); mv.use_nodes = True; pb = mv.node_tree.nodes.get('Principled BSDF')
        pb.inputs['Base Color'].default_value = srgb(EMISSIFS[o.name][0]); pb.inputs['Roughness'].default_value = 0.15
        pb.inputs['Emission Color'].default_value = srgb(EMISSIFS[o.name][1]); pb.inputs['Emission Strength'].default_value = 1.0
        o.data.materials.clear(); o.data.materials.append(mv)

# ---------------------------------------------------------------- hiérarchie et export
racine = vide('arme_%s' % ARME, (0, 0, 0))
for o in list(COL.objects):
    if o is racine or o.parent is not None: continue
    if o.type == 'EMPTY' and o.name.startswith('poch_'): continue
    mw = o.matrix_world.copy(); o.parent = racine; o.matrix_world = mw
for o in list(COL.objects):
    if o.name.startswith('poch_'): bpy.data.objects.remove(o)
os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
for o in list(bpy.context.selected_objects): o.select_set(False)
for o in racine.children_recursive: o.select_set(True)
racine.select_set(True); bpy.context.view_layer.objects.active = racine
bpy.ops.export_scene.gltf(filepath=SORTIE, export_format='GLB', use_selection=True, export_image_format='JPEG',
                          export_jpeg_quality=86, export_image_quality=86, export_yup=True, export_apply=True,
                          export_animations=False)
note('GLB écrit : %s (%.2f Mo), %d triangles' % (SORTIE, os.path.getsize(SORTIE) / 1e6, sum(TRIS.values())))

# ---------------------------------------------------------------- aperçus (Cycles, lumière de soir)
if APERCUS:
    w = scene.world; w.use_nodes = True; wn = w.node_tree.nodes; wn.clear()
    sky = wn.new('ShaderNodeTexGradient'); tco = wn.new('ShaderNodeTexCoord'); sepw = wn.new('ShaderNodeSeparateXYZ')
    w.node_tree.links.new(tco.outputs['Generated'], sepw.inputs[0])
    ramp = wn.new('ShaderNodeValToRGB'); w.node_tree.links.new(sepw.outputs[2], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.45; ramp.color_ramp.elements[0].color = (0.05, 0.045, 0.04, 1)
    ramp.color_ramp.elements[1].position = 0.6; ramp.color_ramp.elements[1].color = (0.35, 0.3, 0.32, 1)
    bg = wn.new('ShaderNodeBackground'); bg.inputs[1].default_value = 0.8; w.node_tree.links.new(ramp.outputs[0], bg.inputs[0])
    wo = wn.new('ShaderNodeOutputWorld'); w.node_tree.links.new(bg.outputs[0], wo.inputs[0])
    centre = sum((o.matrix_world.translation for o in OBJS), Vector()) / len(OBJS)
    bb = [o.matrix_world @ Vector(c) for o in OBJS for c in o.bound_box]
    centre = (Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb))) +
              Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))) / 2
    def lampe(nom, pos, energie, couleur, taille, typ='AREA'):
        ld = bpy.data.lights.new(nom, typ); ld.energy = energie; ld.color = couleur
        if typ == 'AREA': ld.size = taille
        else: ld.angle = taille
        lo_ = bpy.data.objects.new(nom, ld); COL.objects.link(lo_); lo_.location = centre + Vector(pos)
        lo_.rotation_euler = (-Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    lampe('soleil', (1.5, -1.0, 1.6), 3.2, (1.0, 0.78, 0.55), 0.08, 'SUN')
    lampe('remplissage', (-1.2, 0.5, 0.6), 60, (0.6, 0.72, 1.0), 1.5)
    lampe('contre', (0.2, 2.0, 0.8), 80, (1.0, 0.9, 0.8), 0.8)
    cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); COL.objects.link(cam); scene.camera = cam
    cam_d.clip_start = 0.01
    scene.cycles.samples = 16
    try: scene.cycles.use_denoising = True
    except Exception: pass
    scene.view_settings.view_transform = 'AgX'
    def rendre(nom, pos, cible_, focale=None, fov=None, res=(640, 480)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.location = Vector(pos)
        if fov:
            cam_d.sensor_fit = 'VERTICAL'; cam_d.angle_y = math.radians(fov)
        else:
            cam_d.sensor_fit = 'AUTO'; cam_d.lens = focale
        cam.rotation_euler = (Vector(cible_) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(APERCUS, nom + '.png')
        t = time.time(); bpy.ops.render.render(write_still=True); note('aperçu', nom, '(%.0f s)' % (time.time() - t))
    s = 1 if centre.x > 0 else -1
    # vue du pilote : caméra du jeu (fov 55, 16:9) placée comme au maximum (bras remontés de 0,62, avancés de 0,3)
    cp = Vector(INFO['cam_pilote'])
    rendre('pilote', cp, cp + Vector((0, 1, 0)), fov=55, res=(640, 360))
    rendre('pilote-zoom', cp, Vector(INFO['detail']) + Vector((0, 0.25, 0)), fov=26, res=(640, 360))
    rendre('trois-quarts-arriere', centre + Vector((-s * 1.3, -1.5, 0.8)), centre, focale=40)
    rendre('trois-quarts-avant', centre + Vector((-s * 1.1, 2.1, 0.45)), centre + Vector((0, 0.1, 0)), focale=40)
    dc = Vector(INFO.get('detail', centre))
    rendre('detail', dc + Vector((-s * 0.42, -0.45, 0.3)), dc, focale=45)
note('fini')
