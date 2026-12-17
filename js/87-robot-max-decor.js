'use strict';
/* ================= Robot au maximum : les vrais modèles de la rue, autos et mobilier (dossiers 141 et 149) ================= */
// Seulement quand styleRobotMax() est vrai (style Ultra, ordi ou ?ultra=1, mode robot) et la Haute définition prête (js/58).
// Les modèles bâtis par script Blender (docs/modeles-rue.md, docs/modeles-mobilier.md) habillent À L'ÉCRAN ce que le jeu pose :
//   - autos (RMXD_REGL.autos) : chaque groupe userData.auto de buildWorld est caché et dessiné en berline ou camionnette
//     teintée d'après sa couleur, ou en carcasse brûlée (épaves en feu, autos détruites par js/75-robot-choc.js). Le groupe
//     du jeu reste la vérité : sa place, sa rotation et son aplatissement (écrasée, projetée, affaissée) sont recopiés quand
//     ils changent. Niveau éloigné au-delà de RMXD_REGL.autos.loin ; phares la nuit.
//   - mobilier (RMXD_REGL.mobilier) : bornes-fontaines et blocs de béton de js/87-robot-max-rue.js (leurs lots sont cachés,
//     les places lues), barils des feux de la rue, et des objets ajoutés sur les trottoirs seulement (bennes, poubelles
//     renversées, bancs, palettes, panneaux tordus, sacs de sable, barricades, tas de gravats). Les lampadaires, les feux de
//     circulation et les cônes ne sont PAS remplacés : js/89-robot-max-fils.js les arrache et les botte. Rien d'ajouté ne
//     ressemble à un objet cassable du jeu (barils et caisses de js/75 restent seuls).
//   - le cœur commun (lots) sert aussi js/87-robot-max-immeubles.js et js/87-robot-max-arbres.js.
// Lots : chaque maillage d'un nœud du modèle est une poignée mdlInstances (js/83-modeles.js), donc un appel de dessin par
// matériau. Chargement par modele() : prêt commun du hasard (mdlAnalyserGlb), un fichier analysé une fois, libéré par le
// module en quittant le maximum. Les objets d'origine restent dans world (cibles, chocs, js/59, js/89 les retrouvent),
// seulement cachés (visible = false) et remis en quittant, en changeant de rue ou de niveau. Rien n'est ajouté à hitMeshes.
// Niveaux de puissance (js/87-robot-max-puissance.js) : en « léger » (cell), autos et mobilier restent à l'ancien dessin
// (aucun fichier chargé). Hasard : rmxdR (graine par rue) et hachage des positions ; création dans mdlCalme / styleCalme.

const RMXD_REGL = {
  on:true,
  autos:{ on:true, leger:false, loin:30, derriere:14 },     // niveau éloigné au-delà de loin (m) ; plus dessinées derrière la caméra
  mobilier:{ on:true, leger:false },
  arbres:{ on:true, leger:false },                          // utilisé par js/87-robot-max-arbres.js
  teinte:2.2, phares:1.4,                                    // peinture des autos (en linéaire), phares la nuit
  nuitEnv:.22,                                               // la nuit, lumière d'ambiance HDR des modèles à 22 % (l'image HDR de la ville reste celle du jour)
  lod:6,                                                     // une mise à jour des niveaux éloignés toutes les 6 images
  attente:6,                                                 // secondes (temps réel) au maximum avant de télécharger : un passage bref (menu, essai) ne charge pas 18 Mo
  analyse:90000,                                             // délai d'analyse permis au module pendant nos chargements (ms) : 4 Mo sur une machine lente dépassent ses 20 s
  extras:{ benne:3, poubelle_renversee:5, banc:4, palette:5, panneau_tordu:4, sacs_sable:3, barricade:2, gravats:6 }
};
const RMXD = { racine:null, monde:null, fams:[], n:0, cam:new THREE.Vector3(), nuit:null, poses:0, mats:[], envs:[], charge:null };

/* ---------- Hasard à part ---------- */
let rmxdGr = 4141;
const rmxdR = () => { rmxdGr = (rmxdGr * 16807) % 2147483647; return (rmxdGr - 1) / 2147483646; };
const rmxdE = (a, b) => a + rmxdR() * (b - a);
const rmxdHache = (x, z) => { const h = Math.sin(x * 12.9898 + z * 78.233) * 43758.5453; return h - Math.floor(h); };

/* ---------- Lots : un nœud d'un modèle, un mdlInstances par maillage (donc par matériau) ---------- */
// opt : ombres(mat) (vrai par défaut sauf transparent), teinte(mat) (couleur d'instance), prep(part) (matériau à soi, etc.),
//   double : nom du matériau dont on veut deux parts, allumée et éteinte (vitres des immeubles), eteinte(mat) rend la copie
function rmxdNoeud(nom, noeud){
  const g = typeof mdlDeja === 'function' ? mdlDeja(nom) : null, n = g && g.scene.getObjectByName(noeud), out = [];
  if (n) n.traverse(o => { if (o.isMesh) out.push(o); });
  return out;
}
// Passes : une part peut être sautée dans le miroir de la rue mouillée (js/61, autre caméra que celle du jeu) ou dans la
// passe des normales et de la profondeur des ombres de contact (js/58, matériau imposé). Le nombre d'instances est remis
// juste avant chaque dessin (onBeforeRender), donc la vue du joueur les a toujours toutes. Aucune allocation.
const RMXD_PART = new WeakMap();   // maillage -> part (pas dans userData : Object3D.clone le recopie par JSON)
function rmxdFiltre(r, s, cam){
  const p = RMXD_PART.get(this); if (!p) return;
  const ok = cam === camera ? (s.overrideMaterial ? p.ao : true) : p.miroir || cam.isOrthographicCamera;
  this.count = ok ? p.h.nVis : 0;
}
// Couleurs de sommets normalisées du fichier (entiers 16 bits : arbres, mobilier) : la géométrie réunie par le module
// (js/83, mdlFusion) les recopie brutes (getX ne les ramène pas entre 0 et 1 dans r128), d'où des objets blancs ou noirs.
// On les ramène une fois, sur place (la géométrie est celle du cache du module, partagée).
const RMXD_COUL_FAITES = new WeakSet();
function rmxdCouleursSommets(src, dst){
  if (!src || !dst || !src.normalized || RMXD_COUL_FAITES.has(dst.array)) return;
  const k = src.array instanceof Uint8Array ? 255 : src.array instanceof Uint16Array ? 65535 : src.array instanceof Int16Array ? 32767 : src.array instanceof Int8Array ? 127 : 1;
  RMXD_COUL_FAITES.add(dst.array);
  if (k === 1) return;
  let max = 0; for (let i = 0; i < dst.array.length; i++) if (dst.array[i] > max) max = dst.array[i];
  if (max <= 1.001) return;                      // déjà entre 0 et 1 (module corrigé)
  for (let i = 0; i < dst.array.length; i++) dst.array[i] /= k;
  dst.needsUpdate = true;
}
function rmxdLotCreer(F, cle, nom, noeud, cap, opt){
  const L = { cle, nom, noeud, cap, parts:[], pret:false, casse:false, n:0 };
  F.lots.set(cle, L);
  const ms = rmxdNoeud(nom, noeud);
  if (!ms.length){ L.casse = true; return L; }
  const demandes = [];
  ms.forEach(m => {
    const mat = m.material, ombre = opt.ombres ? opt.ombres(mat) : !mat.transparent;
    const deux = opt.double && mat.name === opt.double;
    [deux ? true : null, deux ? false : undefined].forEach(allume => {
      if (allume === undefined) return;
      demandes.push(mdlInstances(nom, RMXD.racine, cap, { maillages:[m.name], ombres:ombre }).then(h => styleCalme(() => {   // copies de matériaux : hasard à part
        if (!h) return null;
        const part = { h, mesh:h.meshes[0], mat, nomMat:mat.name, teinte:!!(opt.teinte && opt.teinte(mat)), allume };
        rmxdCouleursSommets(m.geometry.attributes.color, part.mesh.geometry.attributes.color);
        part.mesh.name = 'rmxd:' + noeud + ':' + mat.name;
        if (allume === false && opt.eteinte) part.mesh.material = opt.eteinte(mat);
        part.miroir = opt.miroir ? opt.miroir(mat) : true; part.ao = opt.ao ? opt.ao(mat) : true;
        RMXD_PART.set(part.mesh, part);
        if (!part.miroir || !part.ao) part.mesh.onBeforeRender = rmxdFiltre;
        if (opt.prep) opt.prep(part);
        return part;
      })));
    });
  });
  L.prom = Promise.all(demandes).then(parts => {
    if (F.lots.get(cle) !== L){ parts.forEach(p => { if (p) p.h.liberer(); }); return; }  // retiré entre-temps
    if (parts.some(p => !p)){ parts.forEach(p => { if (p) p.h.liberer(); }); L.casse = true; return; }
    L.parts = parts; L.pret = true;
  }).catch(e => { errNote(e); L.casse = true; });
  return L;
}
function rmxdLotLiberer(L){
  L.parts.forEach(p => {
    try { p.h.liberer(); } catch (e) { errNote(e); }
    const m = p.mesh.material, i = RMXD.mats.indexOf(m); if (i >= 0){ RMXD.mats.splice(i, 1); m.dispose(); }   // copie à soi
  });
  L.parts = []; L.pret = false;
}
// Demande des lots d'au moins n places : vrai quand tous sont prêts (ou cassés : on fait sans eux)
function rmxdLots(F, besoins){
  let pret = true;
  besoins.forEach(b => {
    let L = F.lots.get(b.cle);
    if (L && L.pret && L.parts.some(p => p.h.libre)){ rmxdLotLiberer(L); F.lots.delete(b.cle); L = null; }   // libéré par le module
    if (L && (L.pret || !L.casse) && L.cap < b.n){ rmxdLotLiberer(L); F.lots.delete(b.cle); L = null; }       // trop petit : refait plus grand
    if (!L) L = rmxdLotCreer(F, b.cle, b.nom, b.noeud, Math.max(4, Math.ceil(b.n * 1.25)), b.opt || {});
    if (!L.pret && !L.casse) pret = false;
  });
  return pret;
}
function rmxdLotVider(L){ if (L && L.pret){ L.parts.forEach(p => p.h.vider()); L.n = 0; } }
// Une instance de plus dans le lot : matrice, couleur d'instance (pour les parts teintées ; couleur2 pour celles marquées
// p.couleur2, le bardage des maisons), allumée ou non
function rmxdLotPoser(L, m4, couleur, allume, couleur2){
  if (!L || !L.pret || L.n >= L.cap) return false;
  L.parts.forEach(p => {
    if (p.allume !== null && p.allume !== !!allume) return;
    const id = p.h.ajouter(); if (id < 0) return;
    p.h.matrice(id, m4);
    const c = p.couleur2 && couleur2 ? couleur2 : couleur;
    if (p.teinte && c) p.h.teinter(id, c);
  });
  L.n++;
  return true;
}

/* ---------- Matériaux à soi (copies des matériaux du modèle, libérées par nous) ---------- */
function rmxdCopie(mat, nom){
  const c = mat.clone(); c.name = nom || mat.name; c.userData = { keep:true, rmxd:true };
  RMXD.mats.push(c); return c;
}
function rmxdCopiesLiberer(){ RMXD.mats.forEach(m => m.dispose()); RMXD.mats = []; }

/* ---------- Outils de pose ---------- */
// Rien qui tire dans Math.random au chargement (un Object3D tire 4 nombres pour son identifiant : le simulateur le verrait)
const rmxdM4 = new THREE.Matrix4(), rmxdV = new THREE.Vector3(), rmxdQ = new THREE.Quaternion(), rmxdS = new THREE.Vector3(), rmxdE3 = new THREE.Euler(), rmxdP3 = new THREE.Vector3(), rmxdS3 = new THREE.Vector3();
function rmxdMat(x, y, z, ry, s, rx, rz, sortie){
  rmxdE3.set(rx || 0, ry || 0, rz || 0); rmxdQ.setFromEuler(rmxdE3); rmxdP3.set(x, y, z); rmxdS3.setScalar(s || 1);
  return (sortie || new THREE.Matrix4()).compose(rmxdP3, rmxdQ, rmxdS3);
}
// Cacher un objet d'origine (remis en quittant)
function rmxdCacher(F, o){ if (o && o.visible){ o.visible = false; F.caches.push(o); } }

/* ---------- Familles ---------- */
// { nom, glbs, veut(), poser(F) (rend false : réessayer à l'image suivante), cle(), image(F, dt), retirer(F) }
function rmxdFamille(f){ RMXD.fams[f.premier ? 'unshift' : 'push'](Object.assign({ fait:false, casse:false, lots:new Map(), caches:[], monde:null, k:null, cle:() => null }, f)); }
// Rue suivante : instances vidées, objets d'origine remontrés ; les lots restent (réserves de taille fixe)
function rmxdFamVider(F){
  F.lots.forEach(rmxdLotVider);
  F.caches.forEach(o => { o.visible = true; }); F.caches = [];
  if (F.vider) F.vider(F);
  F.fait = false; F.monde = null; F.k = null;
}
function rmxdFamRetirer(F){
  rmxdFamVider(F);
  F.lots.forEach(rmxdLotLiberer); F.lots.clear();
  if (F.retirer) F.retirer(F);
}
function rmxdRetirer(){
  RMXD.fams.forEach(F => { rmxdFamRetirer(F); F.casse = false; });
  if (RMXD.racine){ if (RMXD.racine.parent) RMXD.racine.parent.remove(RMXD.racine); RMXD.racine = null; }
  rmxdEnvRemettre(); rmxdCopiesLiberer();
  RMXD.monde = null; RMXD.nuit = null; RMXD.poses = 0;
}
const rmxdNiveau = () => typeof rmxPuissNiveau === 'function' && typeof rmxPuissOn === 'function' && rmxPuissOn() ? rmxPuissNiveau() : 'complet';
// Une partie est voulue à ce niveau ? (en léger, seulement si son réglage leger est vrai)
const rmxdPartie = R => !!R && R.on && (rmxdNiveau() !== 'leger' || R.leger);
const rmxdVeut = () => RMXD_REGL.on && typeof styleRobotMax === 'function' && styleRobotMax() && typeof HD !== 'undefined' && HD.pret && !HD.casse
  && STY.orig.length > 0 && !!world && typeof mdlInstances === 'function';
// La nuit : lampadaires allumés (js/58) ou brume très sombre
function rmxdNuit(){
  if (typeof styleHDNuitVeut === 'function' && styleHDNuitVeut()) return true;
  const c = scene.fog && scene.fog.color; return !!c && c.r + c.g + c.b < .25;
}
// Temps réel passé au maximum sans interruption (s)
const rmxdDepuis = () => RMXD.t0 ? (performance.now() - RMXD.t0) / 1000 : 0;
function rmxdImage(dt){
  if (!rmxdVeut()){ RMXD.t0 = 0; if (RMXD.racine || RMXD.monde) rmxdRetirer(); return; }
  if (!RMXD.t0) RMXD.t0 = performance.now();
  if (!RMXD.racine){ styleCalme(() => { RMXD.racine = new THREE.Group(); RMXD.racine.name = 'rmxd'; }); scene.add(RMXD.racine); }
  const R = RMXD.racine; R.position.copy(world.position); R.quaternion.copy(world.quaternion); R.scale.copy(world.scale);
  if (RMXD.monde !== world){ RMXD.fams.forEach(F => { rmxdFamVider(F); F.casse = false; }); RMXD.monde = world; RMXD.nuit = null; }
  const lod = ++RMXD.n % RMXD_REGL.lod === 0;
  RMXD.fams.forEach(F => {
    if (!F.veut()){ if (F.fait || F.lots.size) rmxdFamRetirer(F); return; }
    if (F.fait && F.cle() !== F.k) rmxdFamVider(F);
    if (!F.fait && !F.casse){
      let tous = true;
      F.glbs.forEach(n => { if (!mdlDeja(n)){ tous = false; if (rmxdCasse(n)) F.casse = true; else if (rmxdDepuis() >= RMXD_REGL.attente) rmxdCharger(n); } });   // repli : l'ancien dessin
      if (tous){
        try { styleCalme(() => { if (F.poser(F) !== false){ F.fait = true; F.monde = world; F.k = F.cle(); } else rmxdFamVider(F); }); }
        catch (e) { errNote(e); rmxdFamRetirer(F); F.casse = true; }
      }
    }
    if (!F.fait) return;
    if (F.image) F.image(F, dt, lod);
  });
  const nuit = rmxdNuit(), poses = RMXD.fams.reduce((n, F) => n + (F.fait ? 1 : 0), 0);
  if (nuit !== RMXD.nuit || poses !== RMXD.poses){
    RMXD.nuit = nuit; RMXD.poses = poses;
    RMXD.fams.forEach(F => { if (F.fait && F.lumiere) F.lumiere(F, nuit); });
    rmxdEnvNuit(nuit);
  }
}
// Un fichier à la fois (six analyses en même temps dépassaient le délai du module sur une machine chargée) : les familles
// sont servies dans leur ordre (immeubles, autos, mobilier, arbres selon le chargement des fichiers)
const rmxdCasse = n => { const e = typeof MDL === 'object' && MDL.cache.get(n); return !!(e && e.casse); };
function rmxdCharger(n){
  if (RMXD.charge) return;
  if (typeof MDL === 'object' && MDL.prets > 0) return;   // une autre analyse tourne (mains de js/88) : on ne la ralentit pas
  RMXD.charge = n;
  const R = typeof MDL_REGL === 'object' ? MDL_REGL : null, avant = R ? R.analyse : 0;
  if (R && R.analyse < RMXD_REGL.analyse) R.analyse = RMXD_REGL.analyse;     // remis dès que ce fichier est analysé
  const fin = () => { if (R && R.analyse === RMXD_REGL.analyse && avant < RMXD_REGL.analyse) R.analyse = avant; if (RMXD.charge === n) RMXD.charge = null; };
  modele(n).then(fin, fin);
}
// Lumière d'ambiance : l'image HDR est choisie par ville, pas par heure (js/58) ; les façades des modèles, claires,
// sortaient éclairées comme en plein jour la nuit. Intensité d'origine gardée dans userData, remise en quittant.
function rmxdEnvNuit(nuit){
  if (!RMXD.racine) return;
  RMXD.racine.traverse(o => {
    if (!o.isMesh) return;
    const m = o.material; if (!m || m.envMapIntensity === undefined) return;
    if (m.userData.rmxdEnv0 === undefined){ m.userData.rmxdEnv0 = m.envMapIntensity; RMXD.envs.push(m); }
    m.envMapIntensity = m.userData.rmxdEnv0 * (nuit ? RMXD_REGL.nuitEnv : 1);
  });
}
function rmxdEnvRemettre(){ RMXD.envs.forEach(m => { if (m.userData.rmxdEnv0 !== undefined){ m.envMapIntensity = m.userData.rmxdEnv0; delete m.userData.rmxdEnv0; } }); RMXD.envs = []; }
// Tout ce qu'une famille voulue attend encore (pour les captures et les tests)
function rmxdPret(){
  if (!rmxdVeut()) return true;
  return RMXD.fams.every(F => !F.veut() || F.fait || F.casse || F.glbs.some(rmxdCasse));
}

/* ---------- Autos ---------- */
// Peinture seulement là où la texture est grise (docs/modeles-rue.md, teinter) : la rouille et la saleté gardent leur couleur
function rmxdTeinter(mat){
  mat.onBeforeCompile = function(sh){
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <map_fragment>', [
        'float peint = 0.0;',
        '#ifdef USE_MAP',
        '  vec4 texelColor = texture2D( map, vUv );',
        '  texelColor = mapTexelToLinear( texelColor );',
        '  float sat = max(texelColor.r, max(texelColor.g, texelColor.b)) - min(texelColor.r, min(texelColor.g, texelColor.b));',
        '  float lum = dot(texelColor.rgb, vec3(0.3, 0.59, 0.11));',
        '  peint = (1.0 - smoothstep(0.05, 0.13, sat)) * smoothstep(0.08, 0.2, lum);',
        '  diffuseColor *= texelColor;',
        '#endif'].join('\n'))
      .replace('#include <color_fragment>', '#if defined( USE_COLOR )\n  diffuseColor.rgb *= mix(vec3(1.0), vColor, peint);\n#endif');
  };
  mat.customProgramCacheKey = () => 'rmxd-peint';
  mat.needsUpdate = true;
}
// Couleur d'origine d'une boîte (avant les styles : STY.orig garde [objet, matériau d'origine])
function rmxdCouleurOrig(o){
  if (!o) return 0x5c5a50;
  for (let i = 0; i < STY.orig.length; i++) if (STY.orig[i][0] === o) return STY.orig[i][1].color ? STY.orig[i][1].color.getHex() : 0x5c5a50;
  return o.material && o.material.color ? o.material.color.getHex() : 0x5c5a50;
}
const rmxdHsl = {};
function rmxdPeinture(hex){
  const c = new THREE.Color(hex); c.getHSL(rmxdHsl);
  c.setHSL(rmxdHsl.h, Math.min(1, rmxdHsl.s * 1.2 + .05), Math.max(.2, Math.min(.5, .14 + rmxdHsl.l * 1.1)));
  return c.convertSRGBToLinear().multiplyScalar(RMXD_REGL.teinte);
}
const RMXD_AUTOS = [['auto', 'auto'], ['camionnette', 'camionnette'], ['brulee', 'auto-brulee']];
function rmxdAutoPrep(part){
  const m = part.mat;
  if (/^carrosserie$/.test(m.name)){ part.mesh.material = rmxdCopie(m); rmxdTeinter(part.mesh.material); }
  else if (m.transparent){ part.mesh.material = rmxdCopie(m); part.mesh.material.depthWrite = false; }
  else if (/^phares/.test(m.name)){ const c = rmxdCopie(m); c.emissiveMap = c.map; c.emissive.setRGB(1, 1, 1); c.emissiveIntensity = 0; part.mesh.material = c; part.phares = true; }
}
function rmxdAutos(F){
  const gs = world.children.filter(g => g.userData && g.userData.auto && g.isGroup && g.visible), n = Math.max(4, gs.length);
  const besoins = [];
  RMXD_AUTOS.forEach(([s, glb]) => ['auto', 'auto_loin'].forEach(nd => besoins.push({ cle:s + ':' + nd, nom:glb, noeud:nd, n,
    opt:{ teinte:m => m.name === 'carrosserie', prep:rmxdAutoPrep, ombres:m => !m.transparent && !/^phares/.test(m.name) } })));
  if (!rmxdLots(F, besoins)) return false;
  if (!F.lots.get('auto:auto').pret) return false;   // la berline sert de repli : sans elle, les boîtes restent
  F.autos = [];
  gs.forEach(g => {
    const camion = !g.userData.auto.burnt && rmxdHache(g.position.x, g.position.z) < .35;
    F.autos.push({ g, sy:g.scale.y || 1, sorte:camion ? 'camionnette' : 'auto', col:rmxdPeinture(rmxdCouleurOrig(g.children[0])), loin:false, derriere:false, etat:'' });
    rmxdCacher(F, g);
  });
  F.sig = NaN;
  rmxdAutosMaj(F, true);
  RMXD.nuit = null; // phares à rallumer
}
// État d'une auto (js/75-robot-choc.js) : détruite par les tirs, elle devient une carcasse brûlée
function rmxdAutoEtat(g){
  if (typeof RCH !== 'object' || !RCH.autos) return '';
  for (let i = 0; i < RCH.autos.length; i++) if (RCH.autos[i].g === g) return RCH.autos[i].etat;
  return '';
}
const rmxdAQ = new THREE.Quaternion(), rmxdAS = new THREE.Vector3(), rmxdAM = new THREE.Matrix4();
// Recopie places et états (seulement quand quelque chose a changé, ou les niveaux éloignés toutes les RMXD_REGL.lod images)
function rmxdAutosMaj(F, lod){
  if (!F.autos) return;
  const R = RMXD_REGL.autos; camera.getWorldPosition(RMXD.cam);
  const wx = world.position.x, wz = world.position.z;
  let sig = 0;
  F.autos.forEach((a, i) => {
    const g = a.g, e = rmxdAutoEtat(g);
    if (lod){ const dz = g.position.z + wz - RMXD.cam.z, dx = g.position.x + wx - RMXD.cam.x; a.loin = dx * dx + dz * dz > R.loin * R.loin; a.derriere = dz > R.derriere; }
    a.etat = e;
    sig += (i + 1) * (g.position.x * 3.1 + g.position.z * 1.7 + g.rotation.x * 5 + g.rotation.y * 7 + g.rotation.z * 11 + g.scale.y * 13
      + (a.loin ? 17 : 0) + (a.derriere ? 19 : 0) + (e === 'detruite' ? 23 : 0));
  });
  if (sig === F.sig) return;
  F.sig = sig;
  RMXD_AUTOS.forEach(([s]) => { rmxdLotVider(F.lots.get(s + ':auto')); rmxdLotVider(F.lots.get(s + ':auto_loin')); });
  F.autos.forEach(a => {
    if (a.derriere) return;
    const g = a.g, brule = g.userData.auto.burnt || a.etat === 'detruite';
    let s = brule ? 'brulee' : a.sorte;
    let L = F.lots.get(s + (a.loin ? ':auto_loin' : ':auto'));
    if (!L || !L.pret){ s = 'auto'; L = F.lots.get(s + (a.loin ? ':auto_loin' : ':auto')); }   // fichier absent : la berline
    // Aplatissement du jeu (0,35 écrasée à 1 intacte) adouci : un modèle aplati à 35 % ne se lit plus comme une auto
    const r = g.scale.y / Math.max(.01, a.sy), ky = clamp(.2 + .8 * r, .45, 1) * (brule && a.etat === 'detruite' ? .9 : 1);
    rmxdAQ.setFromEuler(g.rotation); rmxdAS.set(g.scale.x, ky, g.scale.z);
    rmxdAM.compose(g.position, rmxdAQ, rmxdAS);
    rmxdLotPoser(L, rmxdAM, brule ? null : a.col, false);
  });
}
function rmxdAutosLumiere(F, nuit){
  F.lots.forEach(L => L.parts.forEach(p => { if (p.phares) p.mesh.material.emissiveIntensity = nuit ? RMXD_REGL.phares : 0; }));
}
rmxdFamille({ nom:'autos', glbs:['auto', 'auto-brulee', 'camionnette'], veut:() => rmxdPartie(RMXD_REGL.autos), poser:rmxdAutos,
  image:(F, dt, lod) => rmxdAutosMaj(F, lod), lumiere:rmxdAutosLumiere, vider:F => { F.autos = null; } });

/* ---------- Mobilier ---------- */
const rmxdPres = (a, b, e) => Math.abs(a - b) < (e || .02);
// Maillage fusionné (js/03-scene-fusion.js) posé sur sa première pièce : retrouvé par cette position
function rmxdFusionne(x, y, z){
  let r = null; world.children.forEach(o => { if (!r && o.isMesh && o.userData.fusion && rmxdPres(o.position.x, x) && rmxdPres(o.position.y, y) && rmxdPres(o.position.z, z)) r = o; });
  return r;
}
// Les lots de js/87-robot-max-rue.js, reconnus par leur forme : bornes-fontaines et blocs de béton
function rmxdRueLots(){
  const out = { borne:null, bloc:null };
  if (typeof RMXR !== 'object' || !RMXR.objets) return out;
  RMXR.objets.forEach(o => {
    if (!o.isInstancedMesh || !o.geometry) return;
    const g = o.geometry, p = g.parameters || {};
    if (g.type === 'CylinderGeometry' && rmxdPres(p.radiusTop, .16) && rmxdPres(p.radiusBottom, .2) && rmxdPres(p.height, 1.1)) out.borne = o;
    else if (g.type === 'ExtrudeGeometry') out.bloc = o;
  });
  return out;
}
const RMXD_MOB = ['borne_fontaine', 'bloc_beton', 'bloc_beton_casse', 'baril', 'benne', 'poubelle_renversee', 'banc', 'palette', 'panneau_tordu',
  'sacs_sable', 'barricade', 'gravats_briques', 'gravats_beton', 'gravats_ferraille'];
function rmxdMobilier(F){
  const L = STY.L || {}, R = typeof RMXR === 'object' ? RMXR : null;
  // La rue chargée de js/87 se bâtit 0,25 s après la rue : on l'attend (si elle doit venir)
  if (R && typeof rmxrVeut === 'function' && rmxrVeut() && R.monde !== world) return false;
  const E = RMXD_REGL.extras;
  const pose = {}; RMXD_MOB.forEach(n => { pose[n] = []; });
  const pris = []; // places prises (autos, lampadaires, feux, arbres, barils) : les objets ajoutés les évitent
  world.children.forEach(o => { if (o.userData && o.userData.auto) pris.push([o.position.x, o.position.z, 3.4]); });
  (world.userData.tetes || []).forEach(t => pris.push([Math.sign(t[0]) * 14, t[2], 1]));
  if (typeof TREES !== 'undefined') TREES.forEach(t => pris.push([t.x, t.z, 1.6]));
  if (typeof RCH === 'object') (RCH.barils || []).concat(RCH.caisses || []).forEach(b => { const x = b.x !== undefined ? b.x : b.lx, z = b.z !== undefined ? b.z : b.lz; if (x !== undefined) pris.push([x, z, 1.2]); });
  const libre = (x, z, r) => pris.every(p => (p[0] - x) * (p[0] - x) + (p[1] - z) * (p[1] - z) > (p[2] + r) * (p[2] + r));
  // Barils des feux de la rue (boîtes fusionnées)
  const barils = (L.fires || []).filter(f => !f[4]);
  if (barils.length){
    const b = rmxdFusionne(barils[0][0], .5, barils[0][2]);
    if (b && b.geometry && b.geometry.attributes.position.count === 36 * barils.length){
      rmxdCacher(F, b);
      barils.forEach(f => { pris.push([f[0], f[2], .8]); pose.baril.push(rmxdMat(f[0], 0, f[2], rmxdHache(f[0], f[2]) * 6.28)); });
    }
  }
  // Bornes et blocs de js/87-robot-max-rue.js (leur nombre suit déjà le niveau de puissance)
  const U = rmxdRueLots();
  if (U.borne){ rmxdCacher(F, U.borne); for (let i = 0; i < U.borne.count; i++){ U.borne.getMatrixAt(i, rmxdM4); rmxdM4.decompose(rmxdV, rmxdQ, rmxdS);
    pris.push([rmxdV.x, rmxdV.z, .6]); pose.borne_fontaine.push(rmxdMat(rmxdV.x, Math.abs(rmxdV.x) > 13 ? .2 : 0, rmxdV.z, rmxdHache(rmxdV.x, rmxdV.z) * 6.28)); } }
  if (U.bloc){ rmxdCacher(F, U.bloc); for (let i = 0; i < U.bloc.count; i++){ U.bloc.getMatrixAt(i, rmxdM4); rmxdM4.decompose(rmxdV, rmxdQ, rmxdS);
    pose[rmxdHache(rmxdV.x, rmxdV.z) < .25 ? 'bloc_beton_casse' : 'bloc_beton'].push(rmxdM4.clone()); } }   // même sens : la longueur sur x
  // Objets ajoutés sur les trottoirs (|x| de 13,4 à 18,5 ; dessus du trottoir à 0,2 m), semés par un hasard à part (même rue = mêmes objets)
  rmxdGr = 31 + (L.id || '').length * 4243 + (typeof MECH === 'object' ? (MECH.street || 0) * 17 : 0);
  const maisons = L.style === 'houses', port = L.style === 'port';
  const xMax = port ? 15.2 : maisons ? 18.4 : 18.2;
  const semer = (nom, n, rayon, prs, rot) => {
    for (let k = 0; k < n; k++) for (let essai = 0; essai < 10; essai++){
      const sd = rmxdR() < .5 ? -1 : 1, x = sd * rmxdE(prs ? 13.6 : 14.6, prs ? 14.4 : xMax), z = rmxdE(-168, -16);
      if (!libre(x, z, rayon)) continue;
      pris.push([x, z, rayon]); pose[nom].push(rmxdMat(x, .2, z, rot(sd), rmxdE(.92, 1.08))); break;
    }
  };
  semer('benne', E.benne, 1.5, false, sd => sd * Math.PI / 2 + rmxdE(-.08, .08));
  semer('poubelle_renversee', E.poubelle_renversee, .9, false, () => rmxdR() * 6.28);
  semer('banc', E.banc, 1.1, true, sd => -sd * Math.PI / 2);
  semer('palette', E.palette, .8, false, () => rmxdR() * 6.28);
  semer('panneau_tordu', E.panneau_tordu, .5, true, () => rmxdR() * 6.28);
  semer('sacs_sable', E.sacs_sable, 1.4, false, sd => sd * Math.PI / 2 + rmxdE(-.3, .3));
  semer('barricade', E.barricade, 1.8, false, sd => sd * Math.PI / 2 + rmxdE(-.2, .2));
  ['gravats_briques', 'gravats_beton', 'gravats_ferraille'].forEach((n, i) => semer(n, Math.ceil(E.gravats / 3) - (i === 2 ? 1 : 0), 1.4, false, () => rmxdR() * 6.28));
  // Petits objets : pas dans le miroir de la rue mouillée (on ne les y verrait pas), le reste comme d'habitude
  if (!rmxdLots(F, RMXD_MOB.filter(n => pose[n].length).map(n => ({ cle:n, nom:'mobilier', noeud:n, n:pose[n].length, opt:{ miroir:() => false } })))) return false;
  F.compte = 0;
  RMXD_MOB.forEach(n => { const Lt = F.lots.get(n); pose[n].forEach(m => { if (rmxdLotPoser(Lt, m)) F.compte++; }); });
}
rmxdFamille({ nom:'mobilier', glbs:['mobilier'], veut:() => rmxdPartie(RMXD_REGL.mobilier), poser:rmxdMobilier,
  cle:() => (typeof RMXR === 'object' && RMXR.objets && RMXR.objets[0]) || null });

Jeu.on('image', dt => { try { rmxdImage(dt || 0); } catch (e) { errNote(e); try { rmxdRetirer(); } catch (e2) { errNote(e2); } } });

// Accès pour les tests automatiques et les captures
function rmxdCompte(){
  let appels = 0, tri = 0, inst = 0;
  const vu = o => { const p = RMXD_PART.get(o), n = p ? p.h.nVis : o.count; if (o.isInstancedMesh && o.visible && n > 0){ appels++; inst += n; const g = o.geometry; tri += (g.index ? g.index.count : g.attributes.position.count) / 3 * n; } };
  if (RMXD.racine) RMXD.racine.traverse(o => { if (o.visible === false) return; vu(o); });
  return { appels, triangles:Math.round(tri), instances:inst };
}
window.__rmxd = { RMXD, RMXD_REGL, rmxdImage, rmxdRetirer, rmxdVeut, rmxdNiveau, rmxdPartie, rmxdCompte, pret:rmxdPret,
  fini(){ return rmxdVeut() && RMXD.fams.every(F => !F.veut() || F.fait || F.casse || F.glbs.some(rmxdCasse)); },
  etat(){ return RMXD.fams.map(F => F.nom + ':' + (F.fait ? 'posé' : F.casse ? 'cassé' : F.veut() ? 'attend' : 'coupé')).join(' '); } };
