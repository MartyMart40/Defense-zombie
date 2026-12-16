# Aperçus Cycles de l'habitacle depuis la caméra du pilote (lu par outils/blender/habitacle.py après l'export ; les objets
# sont alors dans le repère de Blender, z en haut, le pilote regarde vers +y).
# Caméra comme vmCam (js/04) : champ vertical 55 degrés, plan proche .01 ; tangage du regard en radians (-0.2 au départ).
import bpy, math, os

FOND = os.path.join(DEPOT, 'essais', 'habitacle-fond.jpg')
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'; scene.render.threads = 1
scene.cycles.samples = 16; scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 640, 360
scene.view_settings.view_transform = 'AgX' if 'AgX' in [v.identifier for v in type(scene.view_settings).bl_rna.properties['view_transform'].enum_items] else 'Filmic'
scene.render.film_transparent = False

# monde : la capture de la rue vue seulement par la caméra, un ciel de soir pour l'éclairage
w = bpy.data.worlds.new('apercu'); scene.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
tc = nt.nodes.new('ShaderNodeTexCoord'); img = nt.nodes.new('ShaderNodeTexImage')
if os.path.exists(FOND): img.image = bpy.data.images.load(FOND)
nt.links.new(tc.outputs['Window'], img.inputs['Vector'])
ciel = nt.nodes.new('ShaderNodeTexSky')
try: ciel.sky_type = 'NISHITA'; ciel.sun_elevation = math.radians(12); ciel.sun_rotation = math.radians(200)
except Exception: pass
bg1 = nt.nodes.new('ShaderNodeBackground'); bg1.inputs['Strength'].default_value = .35; nt.links.new(ciel.outputs[0], bg1.inputs['Color'])
bg2 = nt.nodes.new('ShaderNodeBackground'); bg2.inputs['Strength'].default_value = 1.0; nt.links.new(img.outputs['Color'], bg2.inputs['Color'])
lp = nt.nodes.new('ShaderNodeLightPath'); mx = nt.nodes.new('ShaderNodeMixShader'); out = nt.nodes.new('ShaderNodeOutputWorld')
nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0]); nt.links.new(bg1.outputs[0], mx.inputs[1]); nt.links.new(bg2.outputs[0], mx.inputs[2])
nt.links.new(mx.outputs[0], out.inputs['Surface'])

def jeu(x, y, z): return (x, -z, y)          # repère du jeu -> Blender
def lampe(nom, typ, pos, energie, couleur, taille=.05):
    d = bpy.data.lights.new(nom, typ); d.energy = energie; d.color = couleur
    if typ == 'SUN': d.angle = math.radians(3)
    else: d.shadow_soft_size = taille
    o = bpy.data.objects.new(nom, d); scene.collection.objects.link(o); o.location = jeu(*pos)
    return o
from mathutils import Vector
cle = lampe('cle', 'SUN', (-1.2, 1.4, -1.6), 3.0, (1.0, .8, .62))
cle.rotation_euler = (-Vector(jeu(-1.2, 1.4, -1.6))).to_track_quat('-Z', 'Y').to_euler()
remp = lampe('remplissage', 'SUN', (.6, .3, 1.2), .5, (.7, .8, 1.0))
remp.rotation_euler = (-Vector(jeu(.6, .3, 1.2))).to_track_quat('-Z', 'Y').to_euler()
for x in (-.42, .42): lampe('rouge', 'POINT', (x, .22, -.82), 1.5, (1, .2, .1), .03)
lampe('ecrans', 'POINT', (0, -.45, -.65), 1.2, (.3, 1, .6), .1)
for k, m in MATS.items():
    if k.startswith('voyants'):
        b = m.node_tree.nodes.get('Principled BSDF'); b.inputs['Emission Strength'].default_value = 6.0

cam_d = bpy.data.cameras.new('pilote'); cam_d.sensor_fit = 'VERTICAL'; cam_d.clip_start = .01; cam_d.clip_end = 10
cam_d.angle_y = math.radians(55)
cam = bpy.data.objects.new('pilote', cam_d); scene.collection.objects.link(cam); scene.camera = cam
for nom, tangage, lacet, champ in (('milieu', -.2, 0, 55), ('haut', .45, 0, 55), ('bas', -1.0, 0, 55), ('detail', -.05, .55, 30)):
    cam.location = (0, 0, 0)
    cam_d.angle_y = math.radians(champ)
    cam.rotation_euler = (math.pi / 2 + tangage, 0, lacet)
    scene.render.filepath = os.path.join(APERCUS, nom + '.png')
    bpy.ops.render.render(write_still=True)
    note('aperçu', nom)
