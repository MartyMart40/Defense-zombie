# Panoramas de ciel pour Dernier toit, rendus par Cycles (module bpy), sans aucune image extérieure.
# Lancer :  <python avec bpy> outils/blender/ciels.py [--ciel coucher,nuit] [--apercu] [--larg 2048] [--ech 8]
#   --apercu   : petit rendu de réglage (512 x 256, 4 échantillons), écrit seulement le JPG d'aperçu
#   sans --apercu : rendu final, écrit hdri/ciel-<nom>.exr (2048 x 1024, fond) et hdri/ciel-<nom>-512.exr (lumière)
#   --apercus DOSSIER : où mettre les JPG tonemappés (par défaut : rien d'autre que les EXR)
#   --sans-astre : la version 512 (lumière) est écrite sans le disque du soleil ou de la lune (si le jeu garde son soleil)
# Méthode : le fond du monde est le ciel physique de Blender (texture Sky « Multiple Scattering », sans disque)
# passé dans un nuanceur OSL (outils/blender/ciel.osl) qui ajoute soleil ou lune, nuages en volume par marche de
# rayon, couche haute, étoiles, brume et silhouettes de ville. Une caméra panoramique équirectangulaire rend tout.
# Repère : la colonne u de l'image (0 à gauche) regarde vers Blender (-sin 2πu, -cos 2πu, 0). Dans Three.js
# (equirectUv), la même colonne correspond à la direction (x, z) = (-cos 2πu, -sin 2πu) : le soleil du jeu
# (js/03-scene.js, position (-30, 25, -120)) tombe à u = 0,21, élévation 11,5 degrés.
# Calibrage : chaque ciel est mis à l'échelle pour que le ciel du haut (sans l'astre) ait la clarté moyenne visée
# (proche des images de Poly Haven déjà dans hdri/), l'astre gardant sa vraie part de lumière (ratio éclairement
# de l'astre / éclairement du ciel sur un sol horizontal). Le rendu se fait sur un seul fil de calcul.
import sys, os, time, math, hashlib, tempfile
import numpy as np
import bpy

T0 = time.time()
ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.normpath(os.path.join(ICI, '..', '..'))
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
def arg(nom, defaut=None):
    return ARGS[ARGS.index(nom) + 1] if nom in ARGS else defaut
APERCU = '--apercu' in ARGS
APERCUS = arg('--apercus')
SANS_ASTRE = '--sans-astre' in ARGS
LARG = int(arg('--larg', 512 if APERCU else 2048))
ECH = int(arg('--ech', 4 if APERCU else 8))
FILS = int(arg('--fils', 1))
DEMI = 60000.0          # plafond des flottants 16 bits (65504), avec une marge
U_SOLEIL = 0.21         # colonne du soleil du jeu

def note(*a):
    print('[%6.1f s]' % (time.time() - T0), *a, flush=True)

def dirU(u, elev):
    """Direction Blender pour la colonne u de l'image et une élévation en degrés."""
    e = math.radians(elev); a = 2 * math.pi * u
    return (-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))

# ---------------------------------------------------------------- les cinq ciels
# Couleurs linéaires. Sky : réglages de la texture physique. Lum : clarté moyenne visée du ciel du haut,
# Ratio : éclairement normal de l'astre divisé par l'éclairement du ciel sur un sol horizontal.
CIELS = {
  'coucher': dict(
    titre='Coucher de soleil dramatique', lum=0.55, ratio=3.0, u=U_SOLEIL, elev=1.0, rayon=0.009, expo=0.8,
    sky=dict(elev=0.3, air=1.3, aerosol=2.0, ozone=1.5), SkyK=1.0, HorK=0.6, ZenK=0.2, VilleTrou=0.25,
    AstreNuages=-1.2, teinte=(1.0, 0.34, 0.09), AureoleL=0.07, aureole=0.5,
    Base=2800., Haut=3700., Couv=0.55, Dens=0.014, Echelle=0.0007, Erosion=0.65, Det=3.5, Etirement=1.8,
    Cisaille=0.3, Graine=3.0, VarCouv=0.8, Forme=1.0, Gain=2.2, Diffus=0.3, Ombre=0.97, TeinteLoin=(0.9, 0.35, 0.7), DistMax=75000.,
    AmbHaut=(0.12, 0.1, 0.2), AmbBas=(0.12, 0.06, 0.05), Poudre=0.3, NuageCiel=0.5, DistBrume=60000.,
    HHaut=8500., OpaHaut=0.7, EchHaut=0.00006, EtirHaut=5.0, CouvHaut=0.5, TeinteHaut=(1.0, 0.75, 0.6),
    BrumeCol=(2.6, 1.0, 0.35), BrumeF=0.3, BrumeH=0.03,
    SolCol=(0.1, 0.08, 0.07), solSoleil=0.6, VilleCol=(0.06, 0.05, 0.05), VilleBrume=0.05, Fenetres=0.08),
  'nuit': dict(
    titre='Nuit claire', lum=0.12, ratio=3.0, u=0.62, elev=32., rayon=0.0075, lune=True, expo=0.9,
    sky=None, SkyK=0.0, GradK=1.0, Zenith=(0.004, 0.008, 0.022), Horizon=(0.03, 0.04, 0.07),
    teinte=(0.75, 0.82, 1.0), AureoleL=0.05, aureole=0.06,
    Base=1800., Haut=2400., Couv=0.07, Dens=0.004, Echelle=0.0005, Erosion=0.8, Det=4.0, Etirement=2.5,
    Cisaille=0.3, Graine=11.0, VarCouv=0.9, Forme=1.0, Gain=0.8, Diffus=0.3,
    AmbHaut=(0.6, 0.7, 1.0), AmbBas=(1.6, 0.9, 0.5), Poudre=0.3, NuageCiel=0.3, DistBrume=50000.,
    Etoiles=1.0, VoieLactee=0.035, VoieN=(0.35, -0.55, 0.75),
    Lueur=(0.05, 0.025, 0.009), LueurH=0.07, LueurAz=2.6,
    BrumeCol=(1.2, 0.9, 0.8), BrumeF=0.0, BrumeH=0.03,
    SolCol=(0.1, 0.1, 0.11), VilleCol=(0.08, 0.08, 0.1), VilleBrume=0.2, Fenetres=0.3),
  'orage': dict(
    titre='Orage', lum=0.32, ratio=2.5, u=U_SOLEIL, elev=26., rayon=0.009, expo=0.8,
    sky=dict(elev=26., air=1.0, aerosol=1.5, ozone=1.0), SkyK=1.0, HorK=0.5,
    teinte=(1.0, 0.95, 0.85), AureoleL=0.1, aureole=0.15,
    Base=600., Haut=4200., Couv=0.9, Dens=0.04, Echelle=0.00035, Erosion=0.5, Det=3.5, Etirement=1.0,
    Cisaille=0.8, Graine=7.0, VarCouv=0.6, Forme=1.0, Gain=1.2, Diffus=0.6, DiffusK=0.03,
    AmbHaut=(0.22, 0.23, 0.26), AmbBas=(0.12, 0.12, 0.13), Poudre=0.5, NuageCiel=0.0, DistBrume=30000., LongMax=12000.,
    Trou=26., TrouR=3000., TrouF=1.0, pas=56, VilleCiel=0.0, Occlusion=1.0,
    Rayons=3.0, RayonsCol=(1.0, 0.95, 0.85),
    Pluie=0.7, PluieCol=(0.1, 0.105, 0.115),
    BrumeCol=(0.42, 0.43, 0.46), BrumeF=0.3, BrumeH=0.04,
    SolCol=(0.09, 0.09, 0.095), solSoleil=0.5, VilleCol=(0.06, 0.06, 0.065), VilleBrume=0.45, Fenetres=0.0),
  'automne': dict(
    titre="Plein jour d'automne", lum=1.0, ratio=5.0, u=U_SOLEIL, elev=38., rayon=0.009, expo=0.55,
    sky=dict(elev=38., air=1.0, aerosol=0.4, ozone=2.0), SkyK=1.0, HorK=0.45,
    teinte=(1.0, 0.96, 0.9), AureoleL=0.05, aureole=0.4,
    Base=1300., Haut=2900., Couv=0.25, Dens=0.035, Echelle=0.0006, Erosion=0.45, Det=4.0, Etirement=1.0,
    Cisaille=0.2, Graine=21.0, VarCouv=0.5, Forme=0.0, Gain=1.0, Diffus=1.5,
    AmbHaut=(0.75, 0.85, 1.05), AmbBas=(0.4, 0.36, 0.3), TrouSoleil=900., Poudre=0.5, DistBrume=70000.,
    HHaut=9000., OpaHaut=0.35, EchHaut=0.00007, EtirHaut=7.0, CouvHaut=0.45,
    BrumeCol=(0.85, 0.92, 1.05), BrumeF=0.12, BrumeH=0.03,
    SolCol=(0.12, 0.1, 0.08), VilleCol=(0.1, 0.1, 0.11), VilleBrume=0.5, Fenetres=0.0),
  'aube': dict(
    titre='Aube brumeuse', lum=0.6, ratio=1.5, u=U_SOLEIL, elev=3.0, rayon=0.009, expo=0.9, VilleTrou=0.2, AstreNuages=-0.5,
    sky=dict(elev=3.0, air=1.0, aerosol=3.5, ozone=1.0), SkyK=1.0, HorK=0.7,
    teinte=(1.0, 0.62, 0.42), AureoleL=0.12, aureole=0.6,
    Base=1500., Haut=2000., Couv=0.0, Dens=0.008, Echelle=0.0005, Erosion=0.7, Det=4.0, Etirement=1.8,
    Cisaille=0.4, Graine=33.0, VarCouv=0.9, Forme=1.0, Gain=1.0, Diffus=0.6,
    AmbHaut=(0.6, 0.55, 0.65), AmbBas=(0.4, 0.33, 0.3), Poudre=0.3, NuageCiel=0.6, DistBrume=30000.,
    HHaut=6500., OpaHaut=0.75, EchHaut=0.00009, EtirHaut=3.0, CouvHaut=0.65, TeinteHaut=(1.0, 0.8, 0.8),
    BrumeCol=(1.0, 0.85, 0.8), BrumeF=0.85, BrumeH=0.11, Voile=0.2,
    SolCol=(0.1, 0.09, 0.09), solSoleil=0.8, VilleCol=(0.1, 0.09, 0.1), VilleBrume=0.65, Fenetres=0.03),
}

# ---------------------------------------------------------------- scène
def scene_base():
    sc = bpy.context.scene
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob)
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.shading_system = True
    sc.render.threads_mode = 'FIXED'; sc.render.threads = FILS
    sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False
    sc.cycles.max_bounces = 0
    sc.cycles.sample_clamp_direct = 0.0; sc.cycles.sample_clamp_indirect = 0.0
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    cam = bpy.data.cameras.new('panorama'); cam.type = 'PANO'; cam.panorama_type = 'EQUIRECTANGULAR'
    o = bpy.data.objects.new('panorama', cam); sc.collection.objects.link(o); sc.camera = o
    o.rotation_euler = (math.pi / 2, 0, 0)    # centre de l'image vers +Y de Blender
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '32'
    sc.render.image_settings.exr_codec = 'ZIP'
    return sc

_OSO = {}
def bytecode():
    if 'bc' in _OSO: return _OSO['bc']
    import _cycles
    src = os.environ.get('CIEL_OSL') or os.path.join(ICI, 'ciel.osl')
    oso = os.path.join(tempfile.gettempdir(), 'ciel-%d.oso' % os.getpid())
    if not _cycles.osl_compile(src, oso): raise RuntimeError('compilation OSL ratée : ' + src)
    _OSO['bc'] = open(oso).read(); os.remove(oso)
    return _OSO['bc']

# Paramètres du nuanceur : nom -> type de prise
PARAMS = dict(SkyK='F', HorK='F', ZenK='F', TeinteLoin='C', Zenith='C', Horizon='C', GradK='F', Astre='V', AstreNuages='V', AstreCol='C', AstreRayon='F',
  AstreRad='F', DiffusK='F', Occlusion='F', VilleCiel='F', Diffus='F', Ombre='F', VilleTrou='F', Lune='F', LuneLumiere='V', Aureole='C', AureoleL='F', Base='F', Haut='F', Couv='F', Dens='F',
  Echelle='F', Erosion='F', Det='F', Etirement='F', Cisaille='F', Graine='F', VarCouv='F', Forme='F', Gain='F',
  AmbHaut='C', AmbBas='C', Poudre='F', NuageCiel='F', DistMax='F', LongMax='F', Pas='I', DistBrume='F', Trou='V', TrouR='F',
  TrouF='F', HHaut='F', OpaHaut='F', EchHaut='F', EtirHaut='F', CouvHaut='F', TeinteHaut='C', Rayons='F',
  RayonsCol='C', Pluie='F', PluieCol='C', Etoiles='F', VoieLactee='F', VoieN='V', Lueur='C', LueurH='F',
  LueurAz='F', BrumeCol='C', BrumeF='F', Voile='F', BrumeH='F', SolCol='C', Ville='F', VilleCol='C', VilleBrume='F',
  Fenetres='F', FenetreCol='C', CamH='F')
TYPES = dict(F='NodeSocketFloat', C='NodeSocketColor', V='NodeSocketVector', I='NodeSocketInt')

def defauts_osl():
    """Valeurs par défaut des paramètres, lues dans ciel.osl (une prise neuve vaut 0 sinon)."""
    import re
    src = open(os.path.join(ICI, 'ciel.osl')).read()
    src = src[src.index('shader ciel('):src.index('output color Out')]
    D = {}
    for typ, nom, val in re.findall(r'\b(float|int|color|vector)\s+(\w+)\s*=\s*((?:color|vector)\([^)]*\)|[-0-9.e]+)', src):
        if val.startswith(('color', 'vector')):
            n = [float(x) for x in val[val.index('(') + 1:-1].split(',')]
            D[nom] = tuple(n * 3) if len(n) == 1 else tuple(n)
        else:
            D[nom] = float(val)
    return D

def monde(nom, P, sc, astre_rad, astre_e, amb=1.0, e_sol=None):
    """Monde de Cycles pour un ciel : texture Sky -> nuanceur OSL -> fond."""
    w = bpy.data.worlds.new('ciel-' + nom); sc.world = w; w.use_nodes = True
    w.cycles.sampling_method = 'NONE'     # rien n'est éclairé par le monde : pas de carte d'importance
    nt = w.node_tree; N = nt.nodes; Lk = nt.links
    tc = N.new('ShaderNodeTexCoord')
    # direction ramenée au-dessus de l'horizon pour la texture Sky (sous l'horizon : la couleur de l'horizon)
    sep = N.new('ShaderNodeSeparateXYZ'); Lk.new(tc.outputs['Generated'], sep.inputs[0])
    mx = N.new('ShaderNodeMath'); mx.operation = 'MAXIMUM'; mx.inputs[1].default_value = 0.002
    Lk.new(sep.outputs['Z'], mx.inputs[0])
    com = N.new('ShaderNodeCombineXYZ')
    Lk.new(sep.outputs['X'], com.inputs['X']); Lk.new(sep.outputs['Y'], com.inputs['Y']); Lk.new(mx.outputs[0], com.inputs['Z'])
    s = N.new('ShaderNodeScript'); s.mode = 'INTERNAL'
    bc = bytecode(); s.bytecode = bc; s.bytecode_hash = hashlib.md5(bc.encode()).hexdigest()
    s.inputs.new(type='NodeSocketVector', name='Dir', identifier='Dir')
    s.inputs.new(type='NodeSocketColor', name='Sky', identifier='Sky')
    for k, t in PARAMS.items(): s.inputs.new(type=TYPES[t], name=k, identifier=k)
    s.outputs.new(type='NodeSocketColor', name='Out', identifier='Out')
    Lk.new(tc.outputs['Generated'], s.inputs['Dir'])
    if P.get('sky'):
        sk = N.new('ShaderNodeTexSky'); sk.sky_type = 'MULTIPLE_SCATTERING'; sk.sun_disc = False
        S = P['sky']
        sk.sun_elevation = math.radians(S['elev']); sk.sun_rotation = (P['u'] - 0.5) * 2 * math.pi
        sk.air_density = S['air']; sk.aerosol_density = S['aerosol']; sk.ozone_density = S['ozone']; sk.altitude = 60
        Lk.new(com.outputs[0], sk.inputs['Vector']); Lk.new(sk.outputs['Color'], s.inputs['Sky'])
    else:
        s.inputs['Sky'].default_value = (0, 0, 0, 1)
    # valeurs
    v = defauts_osl()
    v.update(HorK=1.0, DistMax=140000., LongMax=25000., Pas=P.get('pas', 40) if not APERCU else 32, CamH=30., Ville=1.0,
             FenetreCol=(4.0, 2.3, 0.9), LuneLumiere=(0, 0, 1), Trou=(0, 1, 0.3), VoieN=(0, 0, 1))
    for k in PARAMS:
        if k in P: v[k] = P[k]
    A = dirU(P['u'], P['elev'])
    v['Astre'] = A
    v['AstreNuages'] = dirU(P['u'], P.get('AstreNuages', P['elev']))
    v['AstreRayon'] = P['rayon']; v['AstreRad'] = astre_rad
    v['AstreCol'] = tuple(c * astre_e for c in P['teinte'])
    v['Aureole'] = tuple(c * astre_e * P['aureole'] * 0.15 for c in P['teinte'])
    v['Lune'] = 1.0 if P.get('lune') else 0.0
    if P.get('lune'): v['LuneLumiere'] = dirU(P['u'] + 0.08, P['elev'] - 50)   # gibbeuse : éclairée de biais
    # couleurs relatives à la clarté du ciel clair (amb = éclairement du ciel / pi) : ambiance des nuages,
    # sol, façades, brume, pluie ; le sol reçoit aussi le soleil
    for k in ('AmbHaut', 'AmbBas', 'VilleCol', 'BrumeCol', 'PluieCol'):
        if k in P: v[k] = tuple(c * amb for c in P[k])
    if 'SolCol' in P:
        # sol : albédo x éclairement réel du haut de l'image (mesuré sur un petit rendu complet), sinon estimé
        sol = e_sol / math.pi if e_sol else amb + astre_e * max(math.sin(math.radians(P['elev'])), 0) / math.pi
        v['SolCol'] = tuple(c * sol * P.get('solSoleil', 1.0) for c in P['SolCol'])
        if e_sol and 'VilleCol' in P: v['VilleCol'] = tuple(c * e_sol / math.pi * 0.5 for c in P['VilleCol'])
    if 'Trou' in P: v['Trou'] = dirU(P.get('TrouU', P['u']), P['Trou'])
    elif P.get('TrouSoleil'):           # éclaircie autour du soleil pour qu'il éclaire
        v['Trou'] = dirU(P['u'], P['elev']); v['TrouR'] = P['TrouSoleil']; v['TrouF'] = 1.0
    if 'LueurAz' in P: v['LueurAz'] = P['LueurAz']
    for k, val in v.items():
        if k not in PARAMS: continue
        sock = s.inputs[k]
        if PARAMS[k] == 'C': sock.default_value = (val[0], val[1], val[2], 1.0)
        elif PARAMS[k] == 'V': sock.default_value = val
        elif PARAMS[k] == 'I': sock.default_value = int(val)
        else: sock.default_value = float(val)
    Lk.new(s.outputs['Out'], N['Background'].inputs['Color'])
    return w

def rendre(sc, larg, ech, chemin):
    sc.render.resolution_x = larg; sc.render.resolution_y = larg // 2
    sc.cycles.samples = ech
    sc.render.filepath = chemin
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(chemin, check_existing=False)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(larg // 2, larg, 4)[..., :3]
    bpy.data.images.remove(im); os.remove(chemin)
    return a[::-1].copy()     # première ligne = haut du ciel

# ---------------------------------------------------------------- mesures
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
def angles(h, w):
    el = (0.5 - (np.arange(h) + 0.5) / h) * math.pi       # élévation de chaque ligne (haut = +90)
    dom = (2 * math.pi / w) * (math.pi / h) * np.cos(el)  # angle solide d'un pixel
    return el, dom

def eclairement_ciel(a):
    """Éclairement d'un sol horizontal par le haut de l'image."""
    h, w, _ = a.shape; el, dom = angles(h, w)
    L = a @ LUMA
    return float((L * (np.sin(np.maximum(el, 0)) * dom)[:, None]).sum())

def moyenne_haut(a):
    h, w, _ = a.shape; el, dom = angles(h, w)
    L = a @ LUMA; up = el > 0
    return float((L[up] * dom[up, None]).sum() / (dom[up].sum() * w))

# ---------------------------------------------------------------- post-traitement
def reduire(a, f):
    h, w, _ = a.shape
    el, dom = angles(h, w)
    wgt = np.repeat(dom[:, None], w, 1)[..., None]
    s = (a * wgt).reshape(h // f, f, w // f, f, 3).sum((1, 3))
    ws = wgt.reshape(h // f, f, w // f, f, 1).sum((1, 3))
    return s / ws

def plafonner(a, lim=DEMI):
    """Ramène les pixels au-dessus du plafond 16 bits en étalant l'excès sur les voisins (énergie gardée)."""
    a = a.copy()
    for _ in range(40):
        L = a.max(-1)
        if L.max() <= lim: break
        ex = np.clip(a - lim, 0, None)
        a -= ex
        s = np.zeros_like(ex)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                s += np.roll(np.roll(ex, dy, 0), dx, 1) * (1 / 9.0)
        a += s
    return a

def ecrire_exr(a, chemin, sc):
    h, w, _ = a.shape
    im = bpy.data.images.new('sortie', w, h, alpha=False, float_buffer=True)
    rgba = np.ones((h, w, 4), np.float32); rgba[..., :3] = a[::-1]
    im.pixels.foreach_set(rgba.ravel())
    s = sc.render.image_settings
    s.file_format = 'OPEN_EXR'; s.color_depth = '16'; s.exr_codec = 'DWAB'; s.color_mode = 'RGB'
    im.save_render(chemin, scene=sc)
    bpy.data.images.remove(im)
    s.color_depth = '32'; s.exr_codec = 'ZIP'; s.color_mode = 'RGBA'

def aces(x):
    return np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)

def apercu_jpg(a, chemin, expo):
    import imageio.v3 as iio
    x = aces(a * expo)
    s = np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)
    iio.imwrite(chemin, (np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8), quality=90)

# ---------------------------------------------------------------- principal
def faire(nom, sc):
    P = CIELS[nom]
    tmp = os.path.join(tempfile.gettempdir(), 'ciel-rendu-%d.exr' % os.getpid())
    # 1) Mesure rapide du ciel sans astre pour fixer la force de l'astre
    Om = math.pi * P['rayon'] ** 2 * 0.8          # angle solide effectif du disque (assombri au bord)
    # le ciel clair seul (sans nuages ni astre) fixe la force de l'astre : ratio * éclairement du ciel clair
    clair = dict(P, Couv=0.0, OpaHaut=0.0, Ville=0.0)
    monde(nom, clair, sc, 0.0, 1.0)
    Es = eclairement_ciel(rendre(sc, 128, 2, tmp))
    e_guess = P['ratio'] * Es
    rad = e_guess / Om
    note(nom, ': ciel seul E=%.3f, astre E=%.3f, radiance %.0f' % (Es, e_guess, rad))
    # 2) Rendu
    monde(nom, P, sc, rad, e_guess, Es / math.pi)
    e_sol = eclairement_ciel(rendre(sc, 256, 2, tmp))   # éclairement réel (nuages et astre compris) pour le sol
    monde(nom, P, sc, rad, e_guess, Es / math.pi, e_sol)
    t = time.time()
    a = rendre(sc, LARG, ECH, tmp)
    note(nom, ': rendu %d x %d, %d éch. en %.0f s' % (LARG, LARG // 2, ECH, time.time() - t))
    # 3) Calibrage : clarté moyenne du ciel du haut sans l'astre
    sans = a.copy()
    h, w, _ = a.shape
    el, _ = angles(h, w)
    az_u = (np.arange(w) + 0.5) / w
    D = np.stack([-np.sin(2 * np.pi * az_u)[None, :] * np.cos(el)[:, None],
                  -np.cos(2 * np.pi * az_u)[None, :] * np.cos(el)[:, None],
                  np.repeat(np.sin(el)[:, None], w, 1)], -1)
    A = np.array(dirU(P['u'], P['elev']))
    ang = np.arccos(np.clip(D @ A, -1, 1))
    disque = ang < P['rayon'] * 1.4
    if disque.any():
        anneau = (ang > P['rayon'] * 1.6) & (ang < P['rayon'] * 3)
        if anneau.any(): sans[disque] = sans[anneau].mean(0)
    K = P['lum'] / max(moyenne_haut(sans), 1e-6)
    a *= K; sans *= K
    Es = eclairement_ciel(sans); Et = eclairement_ciel(a)
    note(nom, ': échelle %.4f, ciel du haut %.3f, E ciel %.3f, E avec astre %.3f (astre %.0f %%), max %.0f'
         % (K, moyenne_haut(sans), Es, Et, 100 * (Et - Es) / max(Et, 1e-6), a.max()))
    return a, sans

def main():
    sc = scene_base()
    noms = arg('--ciel', ','.join(CIELS)).split(',')
    if APERCUS: os.makedirs(APERCUS, exist_ok=True)
    for nom in noms:
        a, sans = faire(nom, sc)
        expo = CIELS[nom].get('expo', 0.55)
        if APERCU:
            if APERCUS: apercu_jpg(a, os.path.join(APERCUS, 'essai-%s.jpg' % nom), expo)
            continue
        fond = plafonner(a)
        src = sans if SANS_ASTRE else a
        lum = plafonner(reduire(src, LARG // 512)) if LARG > 512 else plafonner(src)
        d = os.path.join(DEPOT, 'hdri')
        ecrire_exr(fond, os.path.join(d, 'ciel-%s.exr' % nom), sc)
        ecrire_exr(lum, os.path.join(d, 'ciel-%s-512.exr' % nom), sc)
        note(nom, ': écrit ciel-%s.exr (%d ko) et ciel-%s-512.exr (%d ko)' % (
            nom, os.path.getsize(os.path.join(d, 'ciel-%s.exr' % nom)) // 1024,
            nom, os.path.getsize(os.path.join(d, 'ciel-%s-512.exr' % nom)) // 1024))
        if APERCUS:
            apercu_jpg(fond, os.path.join(APERCUS, '%s.jpg' % nom), expo)
            apercu_jpg(reduire(fond, 4) if LARG >= 2048 else fond, os.path.join(APERCUS, '%s-petit.jpg' % nom), expo)
    note('fini')

main()
