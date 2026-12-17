'use strict';
/* ================= Robot au maximum : les vrais immeubles de la rue (dossier 139) ================= */
// Seulement quand styleRobotMax() est vrai, une fois la Haute définition prête (js/58) et le modèle modeles/immeubles.glb
// chargé (docs/modeles-immeubles.md). Chaque immeuble en boîte de la rue (buildWorld, js/03-scene.js) est caché, sans être
// retiré, et remplacé à l'écran par une façade assemblée de modules : rez-de-chaussée, étages, chaînages d'angle,
// couronnement, pignons là où le côté se voit, cheminées et cage d'escalier sur le toit, et un corps plein derrière la
// façade (le soleil ne passe pas par les fenêtres, les fenêtres brisées montrent une pièce sombre).
//   - Centre-ville et Val-des-Cendres : immeubles de brique teintée d'après la couleur de la boîte ; immeuble du fond aussi.
//   - Saint-Clou et Banlieue Nord : maisons complètes (maison_a, maison_b) ; les toits en pointe d'origine (un maillage
//     fusionné par couleur, js/03-scene-fusion.js) sont cachés pendant ce temps.
//   - Port : entrepôts (rideaux de fer, murs aveugles, acrotère simple), entrepôt du fond compris.
//   - La Centrale : laissée telle quelle (bureaux derrière la clôture, dalles de béton qui débordent sur les toits).
// Tout est en InstancedMesh, un par module et par matériau. Hasard à part (rmxiR) : aucun tirage dans Math.random (il est
// prêté à mon générateur pendant l'analyse du fichier et la création des objets). Les boîtes restent dans la scène pour
// tout ce qui les lit (aucune n'est une cible de tir : fire() ne vise que hitMeshes) ; elles sont remontrées en sortant.
// Accord avec js/87-robot-max-rue.js : ses vitrines sont coupées (RMXR_REGL.vitrine baissé à 0 tant que mes façades sont
// là, remis en sortant) et ses climatiseurs sont remontés dans une vraie fenêtre ; avec js/68-toit-decor.js : ses vitres
// lumineuses posées sur les boîtes cachées sont aplaties (remises en sortant).

const RMXI_REGL = {
  on:false, // coupé en attendant les tests et les captures (dossier 139 pas fini)
  allume:{ etage:.2, rdc:.3, maison:.35, nuit:2.6, crepuscule:1.5, jour:0 }, // part des modules aux vitres allumées, éclat selon le moment
  teinte:[.5, .95],  // force de la couleur de la ville sur la brique (tirée par immeuble entre ces bornes)
  variation:.08,     // écart de clarté d'un immeuble à l'autre
  coinsMax:8,        // chaînages d'angle seulement jusqu'à ce nombre d'étages (au-delà, trop de triangles pour une tour)
  env:.8, envVitre:1.6, // reflets de la lumière HDR
  colle:.3,          // écart (m) sous lequel deux immeubles se touchent : pas de pignon entre eux
  fondMin:60         // largeur (m) d'une boîte au fond de la rue pour l'habiller
};
const RMXI = { etat:'rien', prom:null, buf:null, tpl:null, mats:null, base:{}, gpu:false, monde:null, objets:[], geos:[], caches:[], toits:[], bats:[],
  fen:null, fenPos:null, vitrine:null, clim:null, climOrig:null, t:0, stats:{}, ville:null };
const RMXI_MODULES = ['rdc_a', 'rdc_b', 'rdc_c', 'etage_a', 'etage_b', 'etage_c', 'couronnement', 'couronnement_simple', 'cheminee', 'edicule',
  'pignon', 'pignon_rdc', 'coin_etage_d', 'coin_etage_g', 'coin_rdc_d', 'coin_rdc_g', 'maison_a', 'maison_b'];
const RMXI_OMBRE = { mur:1, beton:1, crepi:1, toiture:1, bardage:1 }; // matériaux qui projettent une ombre (le corps plein aussi)
const RMXI_LM = 4, RMXI_HR = 4.2, RMXI_HE = 3.2; // largeur d'un module, rez-de-chaussée, étage (docs/modeles-immeubles.md)

/* ---------- Hasard à part ---------- */
let rmxiGr = 1;
const rmxiR = () => { rmxiGr = (rmxiGr * 16807) % 2147483647; return (rmxiGr - 1) / 2147483646; };
const rmxiE = (a, b) => a + rmxiR() * (b - a);
const rmxiChoix = t => t[Math.floor(rmxiR() * t.length)];
function rmxiGraine(s, i, z){ let h = 11; s = String(s || 'rue'); for (let k = 0; k < s.length; k++) h = (h * 31 + s.charCodeAt(k)) % 2147483000; rmxiGr = (h + i * 977 + Math.round(Math.abs(z) * 10) * 131) % 2147483000 + 1; }
// Math.random prêté à mon générateur (identifiants des objets de Three.js)
function rmxiCalme(fn){ const R = Math.random; Math.random = rmxiR; try { return fn(); } finally { Math.random = R; } }

/* ---------- Chargement (une seule analyse par session) ---------- */
function rmxiVersion(){ const sc = document.querySelector('script[src*="87-robot-max-immeubles"]'), m = sc && /\?v=[0-9]+/.exec(sc.getAttribute('src')); return m ? m[0] : ''; }
function rmxiCharger(){
  if (RMXI.prom) return RMXI.prom;
  RMXI.etat = 'charge';
  RMXI.prom = new Promise((ok, non) => {
    if (THREE.GLTFLoader) return ok();
    const sc = document.createElement('script'); sc.src = 'lib/three-gltf.js' + rmxiVersion();
    sc.onload = () => ok(); sc.onerror = () => non(new Error('lib/three-gltf.js introuvable'));
    document.head.appendChild(sc);
  }).then(() => fetch('modeles/immeubles.glb' + rmxiVersion()))
    .then(r => { if (!r.ok) throw new Error('modeles/immeubles.glb : ' + r.status); return r.arrayBuffer(); })
    .then(b => rmxiAnalyser(b))
    .then(g => { rmxiCalme(() => rmxiModeles(g)); RMXI.etat = 'pret'; })
    .catch(e => { RMXI.etat = 'casse'; errNote(e); });
  return RMXI.prom;
}
// Analyse : Math.random prêté seulement aux appels venus du chargeur (le jeu continue de tourner pendant ce temps)
function rmxiAnalyser(buf){
  return new Promise((ok, non) => {
    const R = Math.random, fin = () => { if (Math.random === pret) Math.random = R; };
    const pret = function(){ const st = new Error().stack || ''; return st.indexOf('three-gltf') >= 0 ? rmxiR() : R(); };
    Math.random = pret;
    try { new THREE.GLTFLoader().parse(buf, '', g => { fin(); ok(g); }, e => { fin(); non(e); }); } catch (e) { fin(); non(e); }
    setTimeout(fin, 15000);
  });
}
// Modèles : par module, la liste de ses morceaux { g (géométrie posée), mat } ; matériaux réglés une fois
function rmxiModeles(gltf){
  const racine = gltf.scene, tpl = {}, mats = {};
  racine.updateMatrixWorld(true);
  racine.children.forEach(n => {
    const l = [];
    n.traverse(o => { if (o.isMesh && !Array.isArray(o.material)){ const g = o.geometry.clone(); g.applyMatrix4(o.matrixWorld); g.computeBoundingSphere(); l.push({ g, mat:o.material }); mats[o.material.name] = o.material; } });
    if (l.length) tpl[n.name] = l;
  });
  const ani = typeof renderer !== 'undefined' && renderer.capabilities ? Math.min(8, renderer.capabilities.getMaxAnisotropy()) : 1;
  Object.keys(mats).forEach(k => {
    const m = mats[k];
    RMXI.base[k] = m.color.clone();
    // La chaîne Haute définition (js/58, styleHDAvant) passe chaque couleur de sRGB en linéaire avant de dessiner : celles
    // du fichier sont déjà linéaires, on les donne donc en sRGB pour retomber juste
    m.color.convertLinearToSRGB(); if (m.emissive) m.emissive.convertLinearToSRGB();
    m.side = THREE.FrontSide; m.userData.keep = true; // les styles (js/57, js/58) n'y touchent pas
    m.envMapIntensity = /vitre/.test(k) ? RMXI_REGL.envVitre : RMXI_REGL.env;
    ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap'].forEach(t => { if (m[t]) m[t].anisotropy = ani; });
  });
  // Vitre éteinte : même vitre (l'intérieur dessiné se devine le jour), sans lumière
  if (mats.vitre_allumee){ const e = mats.vitre_allumee.clone(); e.name = 'vitre_eteinte'; e.emissive.setRGB(0, 0, 0); e.emissiveIntensity = 0; e.userData.keep = true; mats.vitre_eteinte = e; }
  mats.corps = new THREE.MeshStandardMaterial({ color:0x2e2c2a, roughness:.95, envMapIntensity:RMXI_REGL.env }); mats.corps.userData.keep = true; mats.corps.name = 'corps';
  RMXI.geoCorps = new THREE.BoxGeometry(1, 1, 1);
  RMXI.tpl = tpl; RMXI.mats = mats; RMXI.gpu = true;
}

/* ---------- Lire la rue ---------- */
// Les boîtes des immeubles le long de la rue (même relevé que rmxrBatiments, js/87-robot-max-rue.js) et celle du fond
function rmxiBoites(){
  const L = [];
  world.children.forEach(o => {
    const g = o.geometry, p = g && g.parameters;
    if (!o.isMesh || !g || g.type !== 'BoxGeometry' || !p) return;
    if (Math.abs(o.position.y - p.height / 2) > .3) return;
    if (p.width >= RMXI_REGL.fondMin && Math.abs(o.position.x) < 2 && o.position.z < -150){ // immeuble du fond, tourné vers la rue (+z)
      L.push({ o, fond:true, sg:0, ox:o.position.x, oz:o.position.z + p.depth / 2, larg:p.width, prof:p.depth, h:p.height });
      return;
    }
    if (p.width < 5 || p.height < 3.5 || p.depth < 5 || Math.abs(o.position.x) < 17 || o.position.z > -2) return;
    const sg = Math.sign(o.position.x), fx = o.position.x - sg * p.width / 2;
    L.push({ o, fond:false, sg, fx, ox:fx, oz:o.position.z, z0:o.position.z + p.depth / 2, z1:o.position.z - p.depth / 2, larg:p.depth, prof:p.width, h:p.height });
  });
  return L;
}
// Les toits en pointe des maisons : un maillage fusionné par couleur (js/03-scene-fusion.js), cônes à 4 pans
function rmxiToits(L){
  const out = [], coul = new Set((L.roofs || []).map(c => c)), orig = new Map();
  if (typeof STY !== 'undefined') STY.orig.forEach(([o, m]) => orig.set(o, m));
  world.children.forEach(o => {
    if (!o.isMesh || !o.userData.fusion || !o.visible) return;
    const m = orig.get(o) || o.material, pos = o.geometry && o.geometry.attributes.position;
    if (!m || !m.color || !coul.has(m.color.getHex()) || !pos || pos.count % 36) return; // ConeGeometry(1, 1, 4) : 36 sommets
    out.push(o);
  });
  return out;
}

/* ---------- Teinte ---------- */
const rmxiLum = c => .2126 * c.r + .7152 * c.g + .0722 * c.b;
// Couleur de la boîte d'origine (sRGB) ramenée à la clarté du matériau du modèle, mêlée à sa couleur selon k
function rmxiTeinte(hex, nom, k){
  const base = RMXI.base[nom] || new THREE.Color(1, 1, 1), c = new THREE.Color(hex).convertSRGBToLinear();
  const lc = Math.max(rmxiLum(c), 1e-3), lb = rmxiLum(base);
  const t = new THREE.Color(c.r / lc * lb / Math.max(base.r, .01), c.g / lc * lb / Math.max(base.g, .01), c.b / lc * lb / Math.max(base.b, .01));
  t.lerp(new THREE.Color(1, 1, 1), 1 - k);
  const f = clamp(Math.pow(lc / .08, .4), .55, 1.1) * (1 + rmxiE(-RMXI_REGL.variation, RMXI_REGL.variation));
  return t.multiplyScalar(f);
}

/* ---------- Assembler ---------- */
const _rxQ = new THREE.Quaternion(), _rxE = new THREE.Euler(), _rxP = new THREE.Vector3(), _rxS = new THREE.Vector3(), _rxY = new THREE.Vector3(0, 1, 0);
function rmxiPose(P, nom, B, x, y, z, ry, sx, sy, sz, tMur, tBard, lit){
  _rxE.set(0, ry || 0, 0); _rxQ.setFromEuler(_rxE); _rxP.set(x, y, z); _rxS.set(sx, sy, sz);
  const m = new THREE.Matrix4().compose(_rxP, _rxQ, _rxS).premultiply(B);
  (P[nom] = P[nom] || []).push({ m, tMur, tBard, lit:!!lit });
}
// Repère d'un immeuble : X le long de la façade, la façade regarde +Z (la rue), le bâtiment vers -Z
function rmxiRepere(b){
  const a = b.fond ? 0 : b.sg > 0 ? -Math.PI / 2 : Math.PI / 2;
  b.rot = a;
  return new THREE.Matrix4().compose(new THREE.Vector3(b.ox, 0, b.oz), new THREE.Quaternion().setFromAxisAngle(_rxY, a), new THREE.Vector3(1, 1, 1));
}
// Voisin collé d'un bout (côté +z ou -z de la rue) : sa hauteur, sinon -1
function rmxiVoisin(b, B, bout){
  let h = -1;
  B.forEach(v => {
    if (v === b || v.fond || v.sg !== b.sg) return;
    const ecart = bout > 0 ? v.z1 - b.z0 : b.z1 - v.z0;
    if (ecart > -1 && ecart < RMXI_REGL.colle && Math.abs(v.fx - b.fx) < 1.5) h = Math.max(h, v.h);
  });
  return h;
}
function rmxiImmeuble(P, b, B, L, entrepot){
  const R = RMXI_REGL, A = R.allume, Bm = rmxiRepere(b);
  const y0 = !b.fond && !entrepot && Math.abs(b.fx) < 19.3 ? .2 : 0; // pied sur le trottoir
  const nm = Math.max(2, Math.round(b.larg / RMXI_LM)), sx = b.larg / (RMXI_LM * nm), W = b.larg;
  const ne = Math.max(1, Math.round((b.h - y0 - RMXI_HR) / RMXI_HE)), sy = Math.max(.3, (b.h - y0 - RMXI_HR) / (RMXI_HE * ne));
  const he = RMXI_HE * sy, haut = b.h;
  const mur = rmxiTeinte(b.coul, 'mur', rmxiE(R.teinte[0], R.teinte[1]));
  const couronne = entrepot || ne < 3 ? 'couronnement_simple' : 'couronnement', hc = entrepot || ne < 3 ? 1 : 1.56;
  Object.assign(b, { y0, nm, sx, ne, sy, W, sorte:entrepot ? 'entrepot' : 'imm', fenA:[] });
  const rdcs = entrepot ? ['rdc_b', 'rdc_b', 'pignon_rdc'] : rmxiR() < .25 ? ['rdc_c'] : ['rdc_a', 'rdc_b', 'rdc_a', 'rdc_b', 'rdc_a'];
  const porte = entrepot ? -1 : Math.floor(rmxiR() * nm);
  const loc = x => b.fond ? b.ox + x : b.oz + (b.sg > 0 ? x : -x); // X local -> z de la rue (ou x pour le fond)
  for (let i = 0; i < nm; i++){
    const x = (-W / 2 + RMXI_LM * sx / 2 + i * RMXI_LM * sx);
    const r = i === porte ? 'rdc_c' : rmxiChoix(rdcs);
    rmxiPose(P, r, Bm, x, y0, 0, 0, sx, 1, 1, mur, null, rmxiR() < A.rdc);
    for (let k = 0; k < ne; k++){
      const e = entrepot ? 'pignon' : rmxiChoix(['etage_a', 'etage_a', 'etage_b', 'etage_c', 'etage_a', 'etage_a']);
      rmxiPose(P, e, Bm, x, y0 + RMXI_HR + k * he, 0, 0, sx, sy, 1, mur, null, rmxiR() < A.etage);
      if (e === 'etage_a' && !b.fond) b.fenA.push([loc(x + sx), k]); // fenêtre de droite (sombre) : un climatiseur peut s'y poser
    }
    rmxiPose(P, couronne, Bm, x, haut, 0, 0, sx, 1, 1, mur, null, false);
  }
  // Chaînages d'angle (pas sur les entrepôts ni les tours), pignons là où le côté se voit
  [-1, 1].forEach(s => {
    const xm = s * (W / 2 - RMXI_LM * sx / 2), c = s > 0 ? '_d' : '_g';
    if (!entrepot && !b.fond && ne <= R.coinsMax){
      rmxiPose(P, 'coin_rdc' + c, Bm, xm, y0, 0, 0, sx, 1, 1, mur, null, false);
      for (let k = 0; k < ne; k++) rmxiPose(P, 'coin_etage' + c, Bm, xm, y0 + RMXI_HR + k * he, 0, 0, sx, sy, 1, mur, null, false);
    }
    if (b.fond) return;
    const bout = (b.sg > 0 ? s : -s); // X local +1 : vers +z de la rue à droite, vers -z à gauche
    const hv = rmxiVoisin(b, B, bout);
    const np = Math.max(1, Math.round(b.prof / RMXI_LM)), sp = b.prof / (RMXI_LM * np), xe = s * W / 2;
    for (let j = 0; j < np; j++){
      const z = -(j + .5) * RMXI_LM * sp, ry = s * Math.PI / 2;
      if (hv < 0) rmxiPose(P, 'pignon_rdc', Bm, xe, y0, z, ry, sp, 1, 1, mur, null, false);
      for (let k = 0; k < ne; k++){ const yb = y0 + RMXI_HR + k * he; if (yb + he > hv + .05) rmxiPose(P, 'pignon', Bm, xe, yb, z, ry, sp, sy, 1, mur, null, false); }
      rmxiPose(P, 'pignon', Bm, xe, haut, z, ry, sp, hc / RMXI_HE, 1, mur, null, false);
    }
  });
  // Corps plein en retrait de 1,25 m (toit, ombre portée, fond des pièces)
  const pr = b.prof - 1.25;
  RMXI.corps.push(new THREE.Matrix4().compose(new THREE.Vector3(0, haut / 2, -(1.25 + b.prof) / 2), new THREE.Quaternion(), new THREE.Vector3(W - .1, haut, pr)).premultiply(Bm));
  // Sur le toit : cheminées, cage d'escalier
  if (!entrepot){
    const nc = rmxiR() < .3 ? 0 : 1 + Math.floor(rmxiR() * 2);
    for (let k = 0; k < nc; k++) rmxiPose(P, 'cheminee', Bm, rmxiE(-W / 2 + 1, W / 2 - 1), haut, -rmxiE(2.2, Math.max(2.3, b.prof - 1.5)), rmxiE(0, 3), 1, 1, 1, mur, null, false);
    if (ne >= 2 && b.prof > 7 && rmxiR() < .45) rmxiPose(P, 'edicule', Bm, rmxiE(-W / 2 + 2, W / 2 - 2), haut, -rmxiE(3.5, b.prof - 3), rmxiChoix([0, Math.PI / 2, Math.PI, -Math.PI / 2]), 1, 1, 1, mur, null, false);
  }
}
// Maison complète à la place de la boîte (façade sur le plan de la boîte, posée sur le gazon)
function rmxiMaison(P, b){
  const Bm = rmxiRepere(b), A = RMXI_REGL.allume;
  const nom = b.h < 4.81 ? 'maison_a' : 'maison_b'; // le modèle le moins étiré en hauteur (murs de 3,8 ou 6,1 m)
  const sx = b.larg / (nom === 'maison_a' ? 8.6 : 7.6), sz = Math.min(1.25, b.prof / (nom === 'maison_a' ? 8.6 : 9.6)), sy = b.h / (nom === 'maison_a' ? 3.8 : 6.1);
  const bard = rmxiTeinte(b.coul, 'bardage', rmxiE(.5, 1)), mur = new THREE.Color(1, 1, 1).multiplyScalar(rmxiE(.85, 1.05));
  Object.assign(b, { sorte:'maison', sx, sy, sz, nom, fenA:[] });
  rmxiPose(P, nom, Bm, 0, .1, 0, 0, sx, sy, sz, mur, bard, rmxiR() < A.maison);
}

/* ---------- Instances ---------- */
function rmxiAjout(o){ world.add(o); RMXI.objets.push(o); return o; }
function rmxiInstances(P){
  const st = RMXI.stats = { immeubles:0, maisons:0, modules:0, maillages:0, ombres:0, triangles:0 };
  Object.keys(P).forEach(nom => {
    const tpl = RMXI.tpl[nom], liste = P[nom]; if (!tpl || !liste.length) return;
    st.modules += liste.length;
    tpl.forEach(({ g, mat }) => {
      const lots = mat.name === 'vitre_allumee' ? [[mat, liste.filter(p => p.lit)], [RMXI.mats.vitre_eteinte || mat, liste.filter(p => !p.lit)]] : [[mat, liste]];
      lots.forEach(([m, l]) => {
        if (!l.length) return;
        const im = new THREE.InstancedMesh(g, m, l.length);
        const teinte = mat.name === 'mur' ? 'tMur' : mat.name === 'bardage' ? 'tBard' : null;
        l.forEach((p, i) => { im.setMatrixAt(i, p.m); if (teinte) im.setColorAt(i, p[teinte] || p.tMur); });
        im.instanceMatrix.needsUpdate = true; if (im.instanceColor) im.instanceColor.needsUpdate = true;
        im.frustumCulled = false; // les instances couvrent toute la rue (la sphère de la géométrie est celle d'un seul module)
        im.castShadow = !!RMXI_OMBRE[mat.name] && !/^coin_/.test(nom); im.receiveShadow = true; im.name = 'rmxi:' + nom + ':' + m.name; // chaînages : trop de triangles pour l'ombre
        rmxiAjout(im);
        st.maillages++; if (im.castShadow) st.ombres++;
        st.triangles += l.length * (g.index ? g.index.count : g.attributes.position.count) / 3;
      });
    });
  });
  if (RMXI.corps.length){
    const im = new THREE.InstancedMesh(RMXI.geoCorps, RMXI.mats.corps, RMXI.corps.length);
    RMXI.corps.forEach((m, i) => im.setMatrixAt(i, m)); im.instanceMatrix.needsUpdate = true;
    im.frustumCulled = false; im.castShadow = true; im.receiveShadow = true; im.name = 'rmxi:corps';
    rmxiAjout(im); st.maillages++; st.ombres++; st.triangles += RMXI.corps.length * 12;
  }
  st.triangles = Math.round(st.triangles);
}

/* ---------- Poser, retirer ---------- */
function rmxiPoser(){
  const L = STY.L; RMXI.monde = world; RMXI.ville = L ? L.id : null; RMXI.bats = []; RMXI.corps = [];
  if (!L || !world || L.style === 'centrale') { RMXI.stats = { immeubles:0, maisons:0, modules:0, maillages:0, ombres:0, triangles:0 }; return; }
  const maisons = L.style === 'houses', entrepots = L.style === 'port';
  const B = rmxiBoites(), P = {};
  B.forEach((b, i) => {
    if (b.fond && (L.end === 'church' || L.end === 'reacteur')) return; // église : laissée telle quelle
    const m0 = b.o.material, mo = (typeof STY !== 'undefined' && STY.orig.find(e => e[0] === b.o)) || null;
    b.coul = (L.walls && L.walls.length ? L.walls[i % L.walls.length] : '#6a5040');
    const mm = mo ? mo[1] : m0; if (mm && mm.map && mm.map.image && mm.map.image.getContext) { try { const d = mm.map.image.getContext('2d').getImageData(2, 2, 1, 1).data; b.coul = 'rgb(' + d[0] + ',' + d[1] + ',' + d[2] + ')'; } catch (e) { errNote(e); } } // fond de la façade peinte
    rmxiGraine(L.id, i, b.fond ? 999 : b.z0);
    if (maisons && !b.fond) rmxiMaison(P, b); else rmxiImmeuble(P, b, B, L, entrepots);
    b.o.visible = false; RMXI.caches.push(b.o); RMXI.bats.push(b);
  });
  if (maisons){ RMXI.toits = rmxiToits(L); RMXI.toits.forEach(o => { o.visible = false; }); }
  rmxiInstances(P);
  RMXI.stats.immeubles = RMXI.bats.filter(b => b.sorte !== 'maison').length; RMXI.stats.maisons = RMXI.bats.filter(b => b.sorte === 'maison').length;
  rmxiFenCacher();
}
function rmxiRetirer(tout){
  RMXI.objets.forEach(o => { if (o.parent) o.parent.remove(o); if (o.dispose) o.dispose(); });
  RMXI.caches.forEach(o => { o.visible = true; }); RMXI.toits.forEach(o => { o.visible = true; });
  rmxiFenRemettre(); rmxiClimRemettre();
  RMXI.objets = []; RMXI.caches = []; RMXI.toits = []; RMXI.bats = []; RMXI.corps = []; RMXI.monde = null; RMXI.ville = null;
  if (tout){
    rmxiVitrine(false);
    if (RMXI.gpu && RMXI.tpl){ // on quitte le maximum : la mémoire de la carte graphique est rendue (les objets restent, renvoyés au besoin)
      Object.values(RMXI.tpl).forEach(l => l.forEach(p => p.g.dispose()));
      const tx = new Set(); Object.values(RMXI.mats).forEach(m => { ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap'].forEach(k => { if (m[k]) tx.add(m[k]); }); m.dispose(); });
      tx.forEach(t => t.dispose()); if (RMXI.geoCorps) RMXI.geoCorps.dispose();
      RMXI.gpu = false;
    }
  }
}

/* ---------- Accord avec les autres décors ---------- */
// js/68 : vitres lumineuses posées sur les façades des boîtes cachées, aplaties tant que mes façades sont là
function rmxiSur(b, w){
  if (b.fond) return Math.abs(w.z - b.oz) < .3 && Math.abs(w.x - b.ox) < b.larg / 2 + .1;
  return Math.abs(w.x - b.fx) < .3 && w.z <= b.z0 + .1 && w.z >= b.z1 - .1;
}
function rmxiFenCacher(){
  if (typeof TD === 'undefined' || !TD.fen || !TD.fen.mesh || !RMXI.bats.length) return;
  const o = TD.fen, pos = o.mesh.geometry.attributes.position;
  if (RMXI.fen !== o){ rmxiFenRemettre(); RMXI.fen = o; RMXI.fenPos = pos.array.slice(); }
  let n = 0;
  o.fen.forEach(w => { if (RMXI.bats.some(b => rmxiSur(b, w))){ pos.array.fill(0, w.i * 48, w.i * 48 + 48); n++; } });
  pos.needsUpdate = true; RMXI.stats.fenCachees = n;
}
function rmxiFenRemettre(){
  const o = RMXI.fen;
  if (o && typeof TD !== 'undefined' && TD.fen === o && RMXI.fenPos){ const pos = o.mesh.geometry.attributes.position; pos.array.set(RMXI.fenPos); pos.needsUpdate = true; }
  RMXI.fen = null; RMXI.fenPos = null;
}
// js/87-robot-max-rue.js : ses vitrines feraient double avec mes rez-de-chaussée (RMXR_REGL.vitrine baissé, puis remis)
function rmxiVitrine(couper){
  if (typeof RMXR_REGL === 'undefined') return;
  const refaire = () => { if (typeof RMXR !== 'undefined' && RMXR.monde && typeof rmxrRetirer === 'function'){ rmxrRetirer(); if (typeof rmxrMaj === 'function') rmxrMaj(); } };
  if (couper && RMXI.vitrine === null){ RMXI.vitrine = RMXR_REGL.vitrine; RMXR_REGL.vitrine = 0; refaire(); }
  else if (!couper && RMXI.vitrine !== null){ RMXR_REGL.vitrine = RMXI.vitrine; RMXI.vitrine = null; refaire(); }
}
// ... et ses climatiseurs (tous les 3,2 m à partir de 4,6 m, n'importe où le long du mur) : posés sur l'appui d'une vraie
// fenêtre de mes étages, ou cachés (maisons, entrepôts, étage qui n'existe plus, fenêtre déjà prise)
function rmxiClimTrouver(){
  if (typeof RMXR === 'undefined') return null;
  return RMXR.objets.find(o => o.isInstancedMesh && o.parent && o.material && o.material.color && o.material.color.getHex() === 0x9a9a94 && o.material.metalness === .5) || null;
}
function rmxiClim(){
  const im = rmxiClimTrouver(); if (!im || im === RMXI.clim) return;
  rmxiClimRemettre();
  const n = im.count, orig = [], m = new THREE.Matrix4(), p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3(), pris = new Set();
  for (let i = 0; i < n; i++){
    im.getMatrixAt(i, m); orig.push(m.clone()); m.decompose(p, q, s);
    const b = RMXI.bats.find(v => !v.fond && v.sg === Math.sign(p.x) && p.z <= v.z0 + .05 && p.z >= v.z1 - .05 && Math.abs(p.x - v.fx) < 1.5);
    if (!b) continue;
    let ok = false;
    if (b.sorte === 'imm'){
      const e = Math.round((p.y - 4.6) / 3.2); let best = null, bd = 1e9;
      b.fenA.forEach((f, k) => { if (f[1] !== e || pris.has(b.fx + ':' + k)) return; const d = Math.abs(f[0] - p.z); if (d < bd){ bd = d; best = k; } });
      if (best !== null){ pris.add(b.fx + ':' + best); p.z = b.fenA[best][0]; p.y = b.y0 + RMXI_HR + e * RMXI_HE * b.sy + .84 * b.sy + .29; ok = true; }
    }
    if (!ok) s.set(0, 0, 0);
    m.compose(p, q, s); im.setMatrixAt(i, m);
  }
  im.instanceMatrix.needsUpdate = true;
  RMXI.clim = im; RMXI.climOrig = orig;
}
function rmxiClimRemettre(){
  const im = RMXI.clim;
  if (im && im.parent && RMXI.climOrig){ RMXI.climOrig.forEach((m, i) => im.setMatrixAt(i, m)); im.instanceMatrix.needsUpdate = true; }
  RMXI.clim = null; RMXI.climOrig = null;
}

/* ---------- Lumière des vitres ---------- */
function rmxiMoment(){ try { return typeof tdMoment === 'function' ? tdMoment() : 'jour'; } catch (e) { errNote(e); return 'jour'; } }
function rmxiLumiere(){
  const m = RMXI.mats && RMXI.mats.vitre_allumee; if (!m) return;
  const A = RMXI_REGL.allume, k = rmxiMoment();
  m.emissiveIntensity = k === 'nuit' ? A.nuit : k === 'crepuscule' ? A.crepuscule : A.jour;
}

/* ---------- Chaque image ---------- */
const rmxiVeut = () => RMXI_REGL.on && typeof styleRobotMax === 'function' && styleRobotMax() && typeof HD !== 'undefined' && HD.pret && !HD.casse && STY.orig.length > 0;
function rmxiMaj(){
  if (!rmxiVeut()){ if (RMXI.monde || RMXI.vitrine !== null || RMXI.gpu) rmxiRetirer(true); return; }
  if (RMXI.etat === 'rien') rmxiCharger();
  if (RMXI.etat !== 'pret') return; // les boîtes restent tant que le modèle n'est pas là (ou s'il a échoué)
  if (RMXI.monde && RMXI.monde !== world) rmxiRetirer(false);
  if (!RMXI.monde){ RMXI.gpu = true; rmxiCalme(rmxiPoser); }
  rmxiVitrine(RMXI.bats.some(b => b.sorte !== 'maison'));
  if (typeof TD !== 'undefined' && RMXI.fen !== TD.fen) rmxiFenCacher();
  rmxiClim();
  rmxiLumiere();
}
Jeu.on('image', dt => {
  try {
    RMXI.t -= dt || 0;
    if (RMXI.t <= 0){ RMXI.t = .25; rmxiMaj(); }
  } catch (e) { errNote(e); try { rmxiRetirer(true); } catch (e2) { errNote(e2); } }
});

// Accès pour les tests automatiques
window.__rmxi = { RMXI, RMXI_REGL, rmxiMaj, rmxiRetirer, rmxiCharger, rmxiBoites, rmxiVeut };
