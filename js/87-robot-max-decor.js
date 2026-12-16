'use strict';
/* ================= Robot au maximum : les vrais objets de la rue (dossier 141) ================= */
// Seulement quand styleRobotMax() est vrai (style Ultra, ordi, mode robot) et la Haute définition prête (js/58).
// Les modèles bâtis par script Blender (docs/modeles-rue.md, docs/modeles-mobilier.md) remplacent À L'ÉCRAN :
//   - les autos en boîtes de buildWorld (groupes userData.auto) : berline ou camionnette teintées d'après la couleur de la
//     boîte, carcasse brûlée pour les autos brûlées ; niveau éloigné au-delà de RMXD_REGL.loinAutos ; phares allumés la nuit ;
//   - les lampadaires (maillages fusionnés par js/03-scene-fusion.js), les barils des feux de la rue ;
//   - les cônes, bornes-fontaines, blocs de béton et feux de circulation de js/87-robot-max-rue.js (leurs lots d'instances
//     sont cachés, ou leurs instances mises à zéro, depuis ce fichier : js/87-robot-max-rue.js n'est pas modifié) ;
//   - et ajoute bennes, poubelles renversées, bancs, palettes, caisses, panneaux tordus, sacs de sable, barricades, barils
//     et tas de gravats, semés par un hasard à part (rmxdR).
// Les arbres sont dans js/87-robot-max-arbres.js (même mécanique, famille « arbres » inscrite dans RMXD.fams).
// Le jeu ne change pas : les objets d'origine restent dans world (rx2Autos de js/89, les tests et js/59 les retrouvent),
// seulement cachés (visible = false), et remis en quittant. Rien n'est ajouté à hitMeshes.
// Chargement : lib/three-gltf.js à la demande, un fichier analysé une seule fois par session, dès que le maximum s'allume ;
// pendant l'analyse, Math.random est prêté à un hasard à part pour les seuls appels venus de lib/three-gltf.js ; création des
// instances dans styleCalme (js/57). Tant qu'un fichier n'est pas prêt, ou s'il échoue (errNote), les objets d'origine restent.
// Les instances sont dans un groupe à part (RMXD.racine, dans scene, qui suit world.position : la rue défile vers le robot),
// donc ni les styles (js/57, js/58) ni disposeWorld n'y touchent ; matériaux marqués userData.keep.

const RMXD_REGL = {
  on:true, autos:true, mobilier:true, arbres:true,        // interrupteurs par famille
  loinAutos:28, derriere:14, lod:6,                        // niveau éloigné des autos (m), retirées derrière la caméra (m), une mise à jour aux 6 images
  teinte:2.2, phares:1.4,                                  // peinture (multiplie la couleur d'origine, en linéaire), phares la nuit
  lanterne:6, feuRouge:7, feuAutres:.25,                   // lampadaires la nuit, feux de circulation
  env:1.25,                                                // reflets d'ambiance (× HD_REGL.env)
  extras:{ benne:3, poubelle:6, banc:4, palette:6, caisse:5, panneau:4, sacs:3, barricade:2, baril:6, eventre:3, gravats:7 }
};
const RMXD = { racine:null, monde:null, fams:[], glb:{}, lib:null, file:Promise.resolve(), n:0, cam:new THREE.Vector3(), nuit:null };

/* ---------- Hasard à part ---------- */
let rmxdGr = 4141, rmxdGl = 7;
const rmxdR = () => { rmxdGr = (rmxdGr * 16807) % 2147483647; return (rmxdGr - 1) / 2147483646; };
const rmxdE = (a, b) => a + rmxdR() * (b - a);
const rmxdHasard = () => { rmxdGl = (rmxdGl * 48271) % 2147483647; return (rmxdGl - 1) / 2147483646; }; // celui du chargeur
const rmxdHache = (x, z) => { const h = Math.sin(x * 12.9898 + z * 78.233) * 43758.5453; return h - Math.floor(h); };

/* ---------- Chargement des modèles ---------- */
function rmxdVersion(){ const sc = document.querySelector('script[src*="87-robot-max-decor"]'), m = sc && /\?v=[0-9]+/.exec(sc.getAttribute('src')); return m ? m[0] : ''; }
function rmxdLib(){
  if (RMXD.lib) return RMXD.lib;
  RMXD.lib = new Promise((ok, non) => {
    if (THREE.GLTFLoader) return ok();
    if (!document.querySelector('script[src*="three-gltf"]')){ // js/88 l'a peut-être déjà demandé : on attend le même
      const sc = document.createElement('script'); sc.src = 'lib/three-gltf.js' + rmxdVersion();
      sc.onerror = () => non(new Error('lib/three-gltf.js introuvable'));
      document.head.appendChild(sc);
    }
    let n = 0; const att = () => { if (THREE.GLTFLoader) ok(); else if (++n > 300) non(new Error('lib/three-gltf.js : délai dépassé')); else setTimeout(att, 50); };
    att();
  });
  return RMXD.lib;
}
// Analyse d'un fichier : Math.random prêté aux seuls appels venus du chargeur (identifiants des objets de Three.js).
// Si un autre prêt est en cours (js/88), on attend qu'il soit fini. Le prêt se retire seul même si un autre l'a recouvert.
function rmxdAnalyser(buf){
  return new Promise((ok, non) => {
    let essais = 0;
    const go = () => {
      if (String(Math.random).indexOf('three-gltf') >= 0 && ++essais < 100) return setTimeout(go, 100);
      const R = Math.random; let fini = false;
      const pret = function(){
        if (fini){ if (Math.random === pret) Math.random = R; return R(); }
        const st = new Error().stack || ''; return st.indexOf('three-gltf') >= 0 ? rmxdHasard() : R();
      };
      const fin = () => { fini = true; if (Math.random === pret) Math.random = R; };
      Math.random = pret;
      setTimeout(fin, 20000);
      try { new THREE.GLTFLoader().parse(buf, '', g => { fin(); ok(g); }, e => { fin(); non(e); }); } catch (e) { fin(); non(e); }
    };
    go();
  });
}
// Un fichier : chargé et analysé une seule fois par session (RMXD.glb[nom].etat : charge, pret, casse)
function rmxdCharger(nom){
  if (RMXD.glb[nom]) return RMXD.glb[nom].prom;
  const G = RMXD.glb[nom] = { etat:'charge', gltf:null, prom:null };
  G.prom = rmxdLib().then(() => fetch('modeles/' + nom + '.glb' + rmxdVersion()))
    .then(r => { if (!r.ok) throw new Error('modeles/' + nom + '.glb : ' + r.status); return r.arrayBuffer(); })
    .then(b => (RMXD.file = RMXD.file.then(() => rmxdAnalyser(b), () => rmxdAnalyser(b)))) // une analyse à la fois
    .then(g => { rmxdPreparer(g); G.gltf = g; G.etat = 'pret'; })
    .catch(e => { G.etat = 'casse'; errNote(e); });
  return G.prom;
}
const rmxdPret = nom => RMXD.glb[nom] && RMXD.glb[nom].etat === 'pret' ? RMXD.glb[nom].gltf : null;
const rmxdFini = nom => RMXD.glb[nom] && RMXD.glb[nom].etat !== 'charge';
// Matériaux du modèle : gardés (keep) ; leurs couleurs sont en linéaire (glTF) et js/58 les passe en linéaire avant chaque
// rendu : on les met donc en sRGB une fois. Reflets d'ambiance comme le reste du maximum.
function rmxdPreparer(gltf){
  gltf.scene.traverse(o => {
    if (!o.isMesh) return;
    (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
      if (m.userData.rmxd) return;
      m.userData.rmxd = true; m.userData.keep = true;
      if (m.color) m.color.convertLinearToSRGB();
      if (m.emissive) m.emissive.convertLinearToSRGB();
      m.envMapIntensity = (typeof HD_REGL !== 'undefined' ? HD_REGL.env : .55) * RMXD_REGL.env;
    });
  });
}
// Libère la mémoire de la carte graphique (les objets restent : une autre entrée au maximum les renvoie)
function rmxdLiberer(gltf){
  const vus = new Set();
  gltf.scene.traverse(o => {
    if (!o.isMesh) return;
    o.geometry.dispose();
    (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
      if (vus.has(m)) return; vus.add(m);
      ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap', 'alphaMap'].forEach(k => { if (m[k] && !vus.has(m[k])){ vus.add(m[k]); m[k].dispose(); } });
      m.dispose();
    });
  });
}

/* ---------- Outils de pose ---------- */
const rmxdO = new THREE.Object3D(), rmxdM4 = new THREE.Matrix4(), rmxdV = new THREE.Vector3(), rmxdQ = new THREE.Quaternion(), rmxdS = new THREE.Vector3();
function rmxdMat(x, y, z, ry, s, rx, rz){
  rmxdO.position.set(x, y, z); rmxdO.rotation.set(rx || 0, ry || 0, rz || 0); rmxdO.scale.setScalar(s || 1); rmxdO.updateMatrix();
  return rmxdO.matrix.clone();
}
// Les maillages d'un nœud du modèle (un par matériau)
function rmxdMorceaux(gltf, nom){
  const n = gltf && gltf.scene.getObjectByName(nom), out = [];
  if (n) n.traverse(o => { if (o.isMesh) out.push(o); });
  return out;
}
function rmxdInstances(F, geo, mat, n, ombre){
  const im = new THREE.InstancedMesh(geo, mat, Math.max(1, n));
  im.castShadow = ombre !== false; im.receiveShadow = true; im.frustumCulled = false; // count : posé par le lot (setColorAt a besoin du nombre plein)
  RMXD.racine.add(im); F.ims.push(im); return im;
}
// Lot simple : un objet du modèle posé par des matrices (un InstancedMesh par matériau)
function rmxdLot(F, gltf, nom, mats, geos){
  if (!mats.length) return;
  const ms = rmxdMorceaux(gltf, nom);
  ms.forEach((m, k) => {
    const im = rmxdInstances(F, geos ? geos[k] : m.geometry, m.material, mats.length, !m.material.transparent);
    mats.forEach((M, i) => im.setMatrixAt(i, M)); im.count = mats.length; im.instanceMatrix.needsUpdate = true;
  });
}
// Lot à deux niveaux (proche, éloigné), refait selon la distance à la caméra : items { x, z, ry, s, col }
function rmxdLotLod(F, gltf, nom, nomLoin, items, opt){
  if (!items.length) return null;
  const L = { proche:[], loin:[], items, loinD:opt.loin, teinte:opt.teinte };
  [[nom, L.proche], [nomLoin, L.loin]].forEach(([n, liste]) => rmxdMorceaux(gltf, n).forEach(m => {
    const im = rmxdInstances(F, m.geometry, m.material, items.length, !m.material.transparent);
    if (opt.teinte && opt.teinte(m.material)) items.forEach((it, i) => im.setColorAt(i, it.col)); // crée la couleur par instance
    if (opt.prep) opt.prep(im, m.material);
    liste.push(im);
  }));
  F.lods.push(L); rmxdLodMaj(L);
  return L;
}
function rmxdLodMaj(L){
  if (!world) return;
  camera.getWorldPosition(RMXD.cam);
  const wz = world.position.z, wx = world.position.x;
  let np = 0, nl = 0;
  L.items.forEach(it => {
    const dz = it.z + wz - RMXD.cam.z, dx = it.x + wx - RMXD.cam.x;
    if (dz > RMXD_REGL.derriere) return; // derrière le robot : plus dessiné
    if (!it.M) it.M = rmxdMat(it.x, it.y || 0, it.z, it.ry, it.s);
    const proche = dx * dx + dz * dz < L.loinD * L.loinD || !L.loin.length;
    const liste = proche ? L.proche : L.loin, i = proche ? np++ : nl++;
    liste.forEach(im => { im.setMatrixAt(i, it.M); if (im.instanceColor) im.setColorAt(i, it.col); });
  });
  [[L.proche, np], [L.loin, nl]].forEach(([liste, n]) => liste.forEach(im => {
    im.count = n; im.visible = n > 0; im.instanceMatrix.needsUpdate = true; if (im.instanceColor) im.instanceColor.needsUpdate = true;
  }));
}
// Cacher un objet d'origine (remis en quittant), mettre une instance d'un lot d'origine à zéro (remise en quittant)
function rmxdCacher(F, o){ if (o && o.visible){ o.visible = false; F.caches.push(o); } }
const rmxdZeroM = new THREE.Matrix4().makeScale(0, 0, 0);
function rmxdZero(F, im, i){ const m = new THREE.Matrix4(); im.getMatrixAt(i, m); F.zeros.push([im, i, m]); im.setMatrixAt(i, rmxdZeroM); im.instanceMatrix.needsUpdate = true; }

/* ---------- Familles ---------- */
// Une famille : { nom, glbs, veut(), poser(F) (rend false pour réessayer plus tard), cle() (refaire si elle change), image(F, dt) }
function rmxdFamille(f){ RMXD.fams.push(Object.assign({ fait:false, casse:false, ims:[], lods:[], caches:[], zeros:[], geos:[], mats:[], monde:null, k:null, cle:() => null }, f)); }
function rmxdFamRetirer(F){
  F.ims.forEach(im => { if (im.parent) im.parent.remove(im); im.dispose(); });
  F.caches.forEach(o => { o.visible = true; });
  F.zeros.forEach(([im, i, m]) => { im.setMatrixAt(i, m); im.instanceMatrix.needsUpdate = true; });
  F.geos.forEach(g => g.dispose()); F.mats.forEach(m => m.dispose());
  F.ims = []; F.lods = []; F.caches = []; F.zeros = []; F.geos = []; F.mats = []; F.fait = false; F.monde = null; F.k = null;
  if (F.retirer) F.retirer(F);
}
function rmxdRetirer(){
  RMXD.fams.forEach(F => { if (F.fait || F.ims.length || F.caches.length) rmxdFamRetirer(F); F.casse = false; });
  if (RMXD.racine){ if (RMXD.racine.parent) RMXD.racine.parent.remove(RMXD.racine); RMXD.racine = null;
    Object.keys(RMXD.glb).forEach(k => { const G = RMXD.glb[k]; if (G.gltf) rmxdLiberer(G.gltf); }); }
  RMXD.monde = null; RMXD.nuit = null;
}
const rmxdVeut = () => RMXD_REGL.on && typeof styleRobotMax === 'function' && styleRobotMax() && typeof HD !== 'undefined' && HD.pret && !HD.casse && STY.orig.length > 0 && !!world;
// La nuit : lampadaires allumés (js/58) ou brume très sombre
function rmxdNuit(){
  if (typeof styleHDNuitVeut === 'function' && styleHDNuitVeut()) return true;
  const c = scene.fog && scene.fog.color; return !!c && c.r + c.g + c.b < .25;
}
function rmxdImage(dt){
  const max = RMXD_REGL.on && typeof styleRobotMax === 'function' && styleRobotMax();
  if (max) RMXD.fams.forEach(F => { if (F.veut()) F.glbs.forEach(rmxdCharger); }); // dès que le maximum s'allume
  if (!rmxdVeut()){ if (RMXD.racine || RMXD.monde) rmxdRetirer(); return; }
  if (!RMXD.racine){ styleCalme(() => { RMXD.racine = new THREE.Group(); RMXD.racine.name = 'rmxd'; }); scene.add(RMXD.racine); }
  const R = RMXD.racine; R.position.copy(world.position); R.quaternion.copy(world.quaternion); R.scale.copy(world.scale);
  if (RMXD.monde !== world){ RMXD.fams.forEach(F => { if (F.fait || F.ims.length) rmxdFamRetirer(F); F.casse = false; }); RMXD.monde = world; RMXD.nuit = null; }
  const lod = ++RMXD.n % RMXD_REGL.lod === 0;
  RMXD.fams.forEach(F => {
    if (!F.veut()){ if (F.fait) rmxdFamRetirer(F); return; }
    if (F.fait && F.cle() !== F.k) rmxdFamRetirer(F);
    if (!F.fait && !F.casse && F.glbs.every(rmxdFini)){
      try { styleCalme(() => { if (F.poser(F) !== false){ F.fait = true; F.monde = world; F.k = F.cle(); } else rmxdFamRetirer(F); }); }
      catch (e) { errNote(e); rmxdFamRetirer(F); F.casse = true; }
    }
    if (!F.fait) return;
    if (lod) F.lods.forEach(rmxdLodMaj);
    if (F.image) F.image(F, dt);
  });
  const nuit = rmxdNuit();
  if (nuit !== RMXD.nuit){ RMXD.nuit = nuit; rmxdLumieres(nuit); }
}
// Phares des autos, lanternes des lampadaires (émissifs : l'éclat les prend)
function rmxdLumieres(nuit){
  ['auto', 'camionnette'].forEach(n => { const g = rmxdPret(n); rmxdMorceaux(g, 'auto').concat(rmxdMorceaux(g, 'auto_loin')).forEach(m => {
    const mt = m.material; if (!/^phares/.test(mt.name)) return;
    if (mt.emissiveMap !== mt.map){ mt.emissiveMap = mt.map; mt.needsUpdate = true; }
    mt.emissive.setRGB(1, 1, 1); mt.emissiveIntensity = nuit ? RMXD_REGL.phares : 0;
  }); });
  const g = rmxdPret('mobilier'), L = STY.L || {};
  rmxdMorceaux(g, 'lampadaire').forEach(m => { const mt = m.material; if (mt.name !== 'lanterne_verre') return;
    if (!mt.emissiveMap) mt.emissiveMap = mt.map; mt.emissive.setRGB(1, 1, 1); mt.emissiveIntensity = nuit || L.lampGlow ? RMXD_REGL.lanterne : 0; mt.needsUpdate = true; });
  rmxdMorceaux(g, 'feu_circulation').forEach(m => { const mt = m.material; if (!/^feu_/.test(mt.name)) return;
    if (!mt.emissiveMap) mt.emissiveMap = mt.map; mt.emissive.setRGB(1, 1, 1); mt.emissiveIntensity = mt.name === 'feu_rouge' ? RMXD_REGL.feuRouge : RMXD_REGL.feuAutres; mt.needsUpdate = true; });
}

/* ---------- Autos ---------- */
// Peinture seulement là où la texture est grise (docs/modeles-rue.md, teinter) : la rouille et la saleté gardent leur couleur
function rmxdTeinter(mat){
  if (mat.userData.rmxdTeinte) return; mat.userData.rmxdTeinte = true;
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
function rmxdAutos(F){
  const A = rmxdPret('auto'); if (!A) return false;
  const B = rmxdPret('auto-brulee'), C = rmxdPret('camionnette'), sortes = { auto:[], camionnette:[], brulee:[] };
  const gs = []; world.traverse(o => { if (o.userData && o.userData.auto && o.visible) gs.push(o); });
  gs.forEach(g => {
    const brule = !!g.userData.auto.burnt, x = g.position.x, z = g.position.z;
    const sorte = brule ? (B ? 'brulee' : null) : (C && rmxdHache(x, z) < .35 ? 'camionnette' : 'auto');
    if (!sorte) return; // brûlée sans son modèle : la boîte reste
    sortes[sorte].push({ x, z, ry:g.rotation.y, col:rmxdPeinture(rmxdCouleurOrig(g.children[0])) });
    rmxdCacher(F, g);
  });
  const opt = { loin:RMXD_REGL.loinAutos, teinte:m => m.name === 'carrosserie' };
  const prep = (im, m) => { if (m.name === 'carrosserie') rmxdTeinter(m); if (m.transparent) m.depthWrite = false; };
  rmxdLotLod(F, A, 'auto', 'auto_loin', sortes.auto, Object.assign({ prep }, opt));
  if (C) rmxdLotLod(F, C, 'auto', 'auto_loin', sortes.camionnette, Object.assign({ prep }, opt));
  if (B) rmxdLotLod(F, B, 'auto', 'auto_loin', sortes.brulee, { loin:RMXD_REGL.loinAutos });
  RMXD.nuit = null; // phares à rallumer
}
rmxdFamille({ nom:'autos', glbs:['auto', 'auto-brulee', 'camionnette'], veut:() => RMXD_REGL.autos, poser:rmxdAutos });

/* ---------- Mobilier ---------- */
const rmxdPres = (a, b, e) => Math.abs(a - b) < (e || .02);
// Maillage fusionné (js/03-scene-fusion.js) posé sur sa première pièce : retrouvé par cette position
function rmxdFusionne(x, y, z){
  let r = null; world.children.forEach(o => { if (!r && o.isMesh && o.userData.fusion && rmxdPres(o.position.x, x) && rmxdPres(o.position.y, y) && rmxdPres(o.position.z, z)) r = o; });
  return r;
}
// Les lots de js/87-robot-max-rue.js, reconnus par leur forme
function rmxdRueLots(){
  const out = { cone:null, borne:null, bloc:null, rouge:null, boites:[] };
  if (typeof RMXR !== 'object' || !RMXR.objets) return out;
  RMXR.objets.forEach(o => {
    if (!o.isInstancedMesh || !o.geometry) return;
    const g = o.geometry, p = g.parameters || {};
    if (g.type === 'ConeGeometry' && rmxdPres(p.radius, .2) && rmxdPres(p.height, .72)) out.cone = o;
    else if (g.type === 'CylinderGeometry' && rmxdPres(p.radiusTop, .16) && rmxdPres(p.radiusBottom, .2) && rmxdPres(p.height, 1.1)) out.borne = o;
    else if (g.type === 'ExtrudeGeometry') out.bloc = o;
    else if (g.type === 'CircleGeometry' && rmxdPres(p.radius, .14)) out.rouge = o;
    else if (g.type === 'BoxGeometry') out.boites.push(o);
  });
  return out;
}
function rmxdLire(im, i){ im.getMatrixAt(i, rmxdM4); rmxdM4.decompose(rmxdV, rmxdQ, rmxdS); return rmxdM4; }
function rmxdMiroir(F, geos){ // copie en miroir (x = -1), faces remises dans le bon sens
  return geos.map(g0 => {
    const g = g0.clone(); g.scale(-1, 1, 1);
    if (g.index){ const a = g.index.array; for (let i = 0; i < a.length; i += 3){ const t = a[i + 1]; a[i + 1] = a[i + 2]; a[i + 2] = t; } }
    F.geos.push(g); return g;
  });
}
function rmxdMobilier(F){
  const G = rmxdPret('mobilier'); if (!G) return false;
  const L = STY.L || {}, R = typeof RMXR === 'object' ? RMXR : null;
  // La rue chargée de js/87 se bâtit 0,25 s après la rue : on l'attend (si elle doit venir)
  if (R && typeof rmxrVeut === 'function' && rmxrVeut() && R.monde !== world) return false;
  const pris = []; // places prises (autos, lampadaires, feux, barils) : les objets ajoutés les évitent
  world.traverse(o => { if (o.userData && o.userData.auto) pris.push([o.position.x, o.position.z, 3.4]); });
  const libre = (x, z, r) => pris.every(p => (p[0] - x) * (p[0] - x) + (p[1] - z) * (p[1] - z) > (p[2] + r) * (p[2] + r));
  // Lampadaires (fusionnés : mâts et bras, têtes)
  const T = world.userData.tetes || [];
  if (T.length){
    const mat = rmxdFusionne(-14, 3.5, T[0][2]), tete = rmxdFusionne(T[0][0], T[0][1], T[0][2]);
    if (mat && tete){
      rmxdCacher(F, mat); rmxdCacher(F, tete);
      rmxdLot(F, G, 'lampadaire', T.map(t => { const sd = Math.sign(t[0]) || 1; pris.push([t[0] + sd * 1.3, t[2], .6]); return rmxdMat(t[0] + sd * 1.3, 0, t[2], sd > 0 ? Math.PI : 0); }));
    }
  }
  // Barils des feux de la rue (boîtes fusionnées)
  const barils = (L.fires || []).filter(f => !f[4]);
  if (barils.length){
    const b = rmxdFusionne(barils[0][0], .5, barils[0][2]);
    if (b && b.geometry && b.geometry.attributes.position.count === 36 * barils.length){
      rmxdCacher(F, b);
      rmxdLot(F, G, 'baril', barils.map(f => { pris.push([f[0], f[2], .6]); return rmxdMat(f[0], 0, f[2], rmxdHache(f[0], f[2]) * 6.28); }));
    }
  }
  // Les formes simples de js/87-robot-max-rue.js
  const U = rmxdRueLots(), cones = [], bornes = [], blocs = [], casses = [], feux = [], feuxM = [];
  const T0 = new THREE.Matrix4();
  if (U.cone){ rmxdCacher(F, U.cone); for (let i = 0; i < U.cone.count; i++){ const M = rmxdLire(U.cone, i).clone(), couche = Math.abs(M.elements[5]) < .5;
    M.multiply(T0.makeTranslation(0, -.36, 0)); if (couche) M.elements[13] += .07; cones.push(M); } }
  if (U.borne){ rmxdCacher(F, U.borne); for (let i = 0; i < U.borne.count; i++) bornes.push(rmxdLire(U.borne, i).clone().multiply(T0.makeTranslation(0, -.55, 0))); }
  if (U.bloc){ rmxdCacher(F, U.bloc); for (let i = 0; i < U.bloc.count; i++){ const M = rmxdLire(U.bloc, i).clone(); (rmxdHache(rmxdV.x, rmxdV.z) < .25 ? casses : blocs).push(M); } }
  // Feux de circulation : poteau (0,22 x 7,2 à y 3,6), bras (8,4 à y 7,1), boîtiers (0,45 x 1,4 à y 6,3) mis à zéro ; lumières rouges cachées
  U.boites.forEach(im => { for (let i = 0; i < im.count; i++){
    rmxdLire(im, i); const x = rmxdV.x, y = rmxdV.y, z = rmxdV.z, s = rmxdS;
    if (rmxdPres(s.x, .22) && rmxdPres(s.y, 7.2) && rmxdPres(y, 3.6)){ rmxdZero(F, im, i); (x > 0 ? feuxM : feux).push(rmxdMat(x, 0, z, 0)); pris.push([x, z, 1]); }
    else if ((rmxdPres(s.x, 8.4) && rmxdPres(y, 7.1)) || (rmxdPres(s.x, .45) && rmxdPres(s.y, 1.4) && rmxdPres(y, 6.3))) rmxdZero(F, im, i);
  } });
  if (U.rouge && (feux.length || feuxM.length)) rmxdCacher(F, U.rouge);
  rmxdLot(F, G, 'cone', cones); rmxdLot(F, G, 'borne_fontaine', bornes); rmxdLot(F, G, 'bloc_beton', blocs); rmxdLot(F, G, 'bloc_beton_casse', casses);
  rmxdLot(F, G, 'feu_circulation', feux);
  if (feuxM.length){ const ms = rmxdMorceaux(G, 'feu_circulation'); if (!F.miroir) F.miroir = rmxdMiroir(F, ms.map(m => m.geometry)); rmxdLot(F, G, 'feu_circulation', feuxM, F.miroir); }
  // Objets ajoutés, semés par un hasard à part (même rue = mêmes objets)
  rmxdGr = 31 + (L.id || '').length * 4243 + (typeof MECH === 'object' ? (MECH.street || 0) * 17 : 0);
  const E = RMXD_REGL.extras, place = {};
  const semer = (nom, n, fx, rayon, rot) => {
    const out = place[nom] || (place[nom] = []);
    for (let k = 0; k < n; k++) for (let essai = 0; essai < 8; essai++){
      const sd = rmxdR() < .5 ? -1 : 1, p = fx(sd), z = rmxdE(-166, -16);
      if (!libre(p, z, rayon)) continue;
      pris.push([p, z, rayon]); out.push(rmxdMat(p, 0, z, rot(sd), rmxdE(.92, 1.08))); break;
    }
  };
  const trottoir = sd => sd * rmxdE(13.4, 14.6), bord = sd => sd * rmxdE(9.5, 12.4), rue = () => rmxdE(-9, 9);
  semer('benne', E.benne, sd => sd * 14.4, 1.3, sd => sd * Math.PI / 2 + rmxdE(-.08, .08));
  semer('poubelle_renversee', E.poubelle, bord, .9, () => rmxdR() * 6.28);
  semer('banc', E.banc, sd => sd * 14.6, 1, sd => -sd * Math.PI / 2);
  semer('palette', E.palette, bord, .8, () => rmxdR() * 6.28);
  semer('caisse', E.caisse, trottoir, .8, () => rmxdR() * 6.28);
  semer('panneau_tordu', E.panneau, sd => sd * 13.3, .5, () => rmxdR() * 6.28);
  semer('sacs_sable', E.sacs, rue, 1.5, () => rmxdE(-.4, .4));
  semer('barricade', E.barricade, rue, 2, () => rmxdE(-.3, .3));
  semer('baril', E.baril, bord, .6, () => rmxdR() * 6.28);
  semer('baril_eventre', E.eventre, bord, .6, () => rmxdR() * 6.28);
  ['gravats_briques', 'gravats_beton', 'gravats_ferraille'].forEach((n, i) => semer(n, Math.ceil(E.gravats / 3) - (i === 2 ? 1 : 0), bord, 1.4, () => rmxdR() * 6.28));
  Object.keys(place).forEach(n => rmxdLot(F, G, n, place[n]));
  RMXD.nuit = null;
}
rmxdFamille({ nom:'mobilier', glbs:['mobilier'], veut:() => RMXD_REGL.mobilier, poser:rmxdMobilier,
  cle:() => (typeof RMXR === 'object' && RMXR.objets && RMXR.objets[0]) || null, retirer:F => { F.miroir = null; } });

Jeu.on('image', dt => { try { rmxdImage(dt || 0); } catch (e) { errNote(e); rmxdRetirer(); } });

// Accès pour les tests automatiques
window.__rmxd = { RMXD, RMXD_REGL, rmxdImage, rmxdRetirer, rmxdCharger, rmxdPret, rmxdVeut,
  get charges(){ return Promise.all(RMXD.fams.filter(F => F.veut()).reduce((a, F) => a.concat(F.glbs.map(rmxdCharger)), [])); },
  appels(){ return RMXD.racine ? RMXD.racine.children.filter(o => o.visible && o.count > 0).length : 0; },
  triangles(){ let n = 0; if (RMXD.racine) RMXD.racine.children.forEach(o => { if (o.visible && o.count > 0){ const g = o.geometry; n += (g.index ? g.index.count : g.attributes.position.count) / 3 * o.count; } }); return n; } };
