'use strict';
/* ================= Modèles 3D (GLB) : chargement, copies, instances et foules (dossier 136) ================= */
// Module commun pour brancher les modèles bâtis par script Blender (modeles/*.glb, docs/modeles.md). Il ne fait rien
// tant que personne ne l'appelle. Trois façons de dessiner :
//   mdlClone(nom, options)      : une copie avec son squelette et son mélangeur (boss, monstre, arme, habitacle) ;
//   mdlInstances(nom, parent, n) : un InstancedMesh par matériau, sans animation (autos, arbres, mobilier, immeubles) ;
//   mdlFoule(nom, n, options)    : une foule animée, poses cuites dans une texture d'os (js/83-modeles-foule.js).
// Toutes rendent une promesse de « poignée » (ou null si le modèle manque : le jeu garde alors ses boîtes).
// mdlLiberer() retire et libère tout (copies, instances, foules, puis géométries, matériaux, textures du cache).
// Hasard : aucun tirage dans Math.random (Three.js en tire 4 par objet créé) : la création se fait sous mdlCalme, et
// pendant l'analyse asynchrone d'un fichier, Math.random est prêté à un générateur à part, seulement pour les appels
// qui viennent du chargeur (repérés par la pile d'appels), comme dans js/88-robot-mains-max.js.
// Couleurs : le jeu garde ses couleurs en sRGB et la Haute définition les passe en linéaire avant chaque image
// (js/58 styleHDAvant) ; les couleurs d'un GLB sont linéaires, on les remet donc en sRGB une fois au chargement.

const MDL_REGL = {
  on:true,
  dossier:'modeles/',
  env:1.3,                // reflets : envMapIntensity = HD_REGL.env × 1,3 (comme le décor de la rue du maximum, js/87-robot-max-rue)
  ombres:true,            // ombres projetées et reçues par défaut
  fondu:.25,              // fondu entre deux animations (s)
  // Vie des poignées : une poignée créée avec une garde est libérée dès que la garde devient fausse (quitter le robot,
  // changer de style) ; le cache est vidé quand il ne reste plus rien. Mettre garde:null à la création pour la garder.
  garde:() => typeof styleRobotMax === 'function' && styleRobotMax(),
  pause:() => (typeof MECH === 'object' && MECH.on && MECH.paused) || (typeof state === 'string' && state === 'paused'),
  foule:{ fps:30, texMax:4096 },
  analyse:90000,          // analyse d'un GLB plus longue : promesse rejetée (ms) ; large : un cell lent ou une machine chargée met plus de 20 s
  analyseMax:120000       // le prêt de Math.random est rendu au plus tard ici si le chargeur ne rappelle jamais (ms)
};
const MDL = { cache:new Map(), poignees:new Set(), gen:0, scripts:{}, gardeVu:false, rendu:null, prets:0, pretFn:null,
  src:(typeof document !== 'undefined' && document.currentScript && document.currentScript.src) || '' };

/* ---------- Hasard à part ---------- */
let mdlGr = 136;
const mdlRnd = () => { mdlGr = mdlGr * 16807 % 2147483647; return (mdlGr - 1) / 2147483646; };
// Création synchrone : tout le code appelé tire dans le générateur à part
function mdlCalme(fn){
  const R = Math.random; Math.random = mdlRnd;
  try { return fn(); } finally { Math.random = R; }
}
// Analyse asynchrone : seulement les appels venus du chargeur ou de ce module (le jeu continue de tirer comme avant).
// Un seul prêt pour toutes les analyses en cours (compteur), celles de ce module comme celles de js/88-robot-mains-max.js
// (dossier 147) : deux prêts indépendants qui finissent dans le désordre se remettaient l'un l'autre en place et laissaient
// Math.random détourné pour de bon, ou rendaient le vrai pendant qu'une analyse tournait encore.
// À la fin, si un autre prêt s'est posé par-dessus, le nôtre n'est pas arraché (la chaîne se casserait) : il devient un
// simple relais vers le Math.random d'en dessous, retiré dès qu'il revient au sommet.
const MDL_PILE = /three-gltf|three-squelette|83-modeles/;
function mdlRelaisRetirer(){
  for (let k = 0; k < 8 && Math.random && Math.random.mdlRelais && !Math.random.actif; k++) Math.random = Math.random.dessous;
}
function mdlPreter(){
  if (MDL.prets++ > 0) return;
  mdlRelaisRetirer();
  const R = Math.random;
  // La pile sans ses deux premières lignes (« Error » et mdlPretFn elle-même, qui est dans ce fichier)
  const f = function mdlPretFn(){
    if (!f.actif){ if (Math.random === f) Math.random = R; return R.apply(this, arguments); }   // relais revenu au sommet : retiré
    const lim = Error.stackTraceLimit; Error.stackTraceLimit = 40;
    const st = new Error().stack || ''; Error.stackTraceLimit = lim;
    const i = st.indexOf('\n', st.indexOf('\n') + 1);
    return i > 0 && MDL_PILE.test(st.slice(i)) ? mdlRnd() : R.apply(this, arguments);
  };
  f.mdlRelais = true; f.actif = true; f.dessous = R;
  MDL.pretFn = f; Math.random = f;
}
function mdlRendre(){
  if (MDL.prets <= 0 || --MDL.prets > 0) return;
  const f = MDL.pretFn; MDL.pretFn = null;
  if (f) f.actif = false;
  mdlRelaisRetirer();
}
// Analyse d'un GLB sous le prêt. Le prêt dure jusqu'au vrai rappel du chargeur (ses textures arrivent tard) ; la
// minuterie ne fait que rejeter la promesse, et une limite large rend le prêt si le chargeur ne rappelle jamais.
// La minuterie ne compte que le temps où la page est libre (dossier 150) : par pas d'une seconde, un pas en retard (image très
// longue, rendu logiciel, test qui enchaîne des images sans rendre la main) ne compte que pour 1,5 s. Avant, un fil bloqué
// 20 s faisait déclarer le modèle cassé pour de bon alors que le chargeur n'avait pas encore pu avancer.
function mdlAnalyserGlb(buf, chemin){
  return new Promise((ok, non) => {
    let fini = false, rejete = false, compte = 0, avant = Date.now(), minu = 0;
    const fin = () => { if (!fini){ fini = true; clearTimeout(limite); mdlRendre(); } };
    mdlPreter();
    const pas = () => {
      if (fini) return;
      const t = Date.now(); compte += Math.min(t - avant, 1500); avant = t;
      if (compte >= MDL_REGL.analyse){ rejete = true; non(new Error('Analyse du modèle trop longue')); return; }
      minu = setTimeout(pas, 1000);
    };
    minu = setTimeout(pas, 1000);
    const limite = setTimeout(() => { fin(); if (!rejete){ rejete = true; non(new Error('Analyse du modèle trop longue')); } }, MDL_REGL.analyseMax);
    try {
      new THREE.GLTFLoader().parse(buf, chemin, g => { fin(); clearTimeout(minu); if (rejete) mdlJeter(g); else ok(g); },
        err => { fin(); clearTimeout(minu); non(err || new Error('GLB illisible')); });
    } catch (err) { fin(); clearTimeout(minu); non(err); }
  });
}

/* ---------- Chemins et scripts chargés à la demande ---------- */
function mdlVersion(){ const m = /\?v=[0-9]+/.exec(MDL.src); return m ? m[0] : ''; }
// Chemin depuis la racine du jeu : juste aussi depuis tests/ (balise base) et essais/ (script chargé par ../js/)
function mdlChemin(rel){ try { return MDL.src ? new URL('../' + rel, MDL.src).href : rel; } catch (e) { return rel; } }
function mdlScript(fichier, pret){
  if (pret()) return Promise.resolve();
  if (MDL.scripts[fichier]) return MDL.scripts[fichier];
  return (MDL.scripts[fichier] = new Promise((ok, non) => {
    const s = document.createElement('script');
    s.src = mdlChemin('lib/' + fichier + '.js') + mdlVersion();
    s.onload = () => pret() ? ok() : non(new Error('lib/' + fichier + '.js chargé sans son contenu'));
    s.onerror = () => { MDL.scripts[fichier] = null; non(new Error('lib/' + fichier + '.js introuvable')); };
    document.head.appendChild(s);
  }));
}
const mdlLibGltf = () => mdlScript('three-gltf', () => !!THREE.GLTFLoader);
const mdlLibSquelette = () => mdlScript('three-squelette', () => !!THREE.SkeletonUtils);
function mdlRenduJeu(){ return MDL.rendu || (typeof renderer !== 'undefined' ? renderer : null); }

/* ---------- Cache : chaque fichier est lu et analysé une seule fois ---------- */
function mdlNom(nom){ return String(nom).replace(/\.glb$/i, ''); }
function modele(nom){
  nom = mdlNom(nom);
  if (!MDL_REGL.on) return Promise.resolve(null);
  let e = MDL.cache.get(nom);
  if (e && e.prom) return e.prom;
  if (!e){ e = { nom, buf:null, gltf:null, preps:new Map(), prom:null, casse:false }; MDL.cache.set(nom, e); }
  const gen = MDL.gen;
  e.prom = mdlLibGltf()
    .then(() => e.buf || fetch(mdlChemin(MDL_REGL.dossier + nom + '.glb') + mdlVersion()).then(r => {
      if (!r.ok) throw new Error(MDL_REGL.dossier + nom + '.glb : ' + r.status);
      return r.arrayBuffer();
    }))
    .then(buf => { e.buf = buf; return mdlAnalyser(buf); })
    .then(g => {
      if (gen !== MDL.gen || MDL.cache.get(nom) !== e){ mdlJeter(g); return null; }   // tout a été libéré entre-temps
      mdlCalme(() => mdlPreparer(g));
      e.gltf = g; return g;
    })
    .catch(err => { e.casse = true; errNote(err); return null; });
  return e.prom;
}
// Rend le modèle déjà analysé (ou null), sans attendre
function mdlDeja(nom){ const e = MDL.cache.get(mdlNom(nom)); return e && e.gltf || null; }
function mdlAnalyser(buf){ return mdlAnalyserGlb(buf.slice(0), mdlChemin(MDL_REGL.dossier)); }
const MDL_CARTES = ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap', 'alphaMap', 'bumpMap', 'lightMap', 'displacementMap'];
// Matériaux accordés à la chaîne du jeu (couleurs en sRGB, reflets, ombres)
function mdlPreparer(g){
  const env = (typeof HD_REGL !== 'undefined' ? HD_REGL.env : .55) * MDL_REGL.env, vus = new Set();
  g.scene.traverse(o => {
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = MDL_REGL.ombres;
    if (o.isSkinnedMesh) o.frustumCulled = false;   // la boîte de la pose de repos ne suit pas l'animation
    (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
      if (!m || vus.has(m)) return; vus.add(m);
      if (m.color) m.color.convertLinearToSRGB();
      if (m.emissive) m.emissive.convertLinearToSRGB();
      if (m.isMeshStandardMaterial) m.envMapIntensity = env;
      m.userData.mdl = true;
    });
  });
}
// Libère tout ce qu'un GLB analysé tient (géométries, matériaux, textures, squelettes)
function mdlJeter(g){
  if (!g || !g.scene) return;
  const mats = new Set(), texs = new Set(), geos = new Set(), sqs = new Set();
  g.scene.traverse(o => {
    if (o.geometry) geos.add(o.geometry);
    if (o.skeleton) sqs.add(o.skeleton);
    if (o.material) (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => m && mats.add(m));
  });
  mats.forEach(m => { MDL_CARTES.forEach(k => { if (m[k]) texs.add(m[k]); }); m.dispose(); });
  texs.forEach(t => { t.dispose(); if (t.image && typeof t.image.close === 'function') t.image.close(); });
  geos.forEach(x => x.dispose());
  sqs.forEach(s => s.dispose());
}

/* ---------- Poignées ---------- */
function mdlPoignee(h, o){
  h.garde = o && o.garde !== undefined ? o.garde : MDL_REGL.garde;
  h.auto = !(o && o.auto === false);
  h.gen = MDL.gen;
  if (h.garde) MDL.gardeVu = true;
  if (o && o.parent) o.parent.add(h.objet);
  MDL.poignees.add(h);
  return h;
}
// Chaque image (Jeu.on('image')) : animations des poignées automatiques, et rien ne reste hors de leur garde
function mdlImage(dt){
  if (!MDL.poignees.size && !MDL.gardeVu) return;
  const pause = MDL_REGL.pause && MDL_REGL.pause();
  MDL.poignees.forEach(h => {
    try {
      if (h.garde && !h.garde()){ h.liberer(); return; }
      if (!pause && h.auto) h.maj(dt);
    } catch (e) { errNote(e); }
  });
  if (MDL.gardeVu && !MDL.poignees.size && !(MDL_REGL.garde && MDL_REGL.garde())) mdlLiberer();
}
if (typeof Jeu === 'object' && Jeu && typeof Jeu.on === 'function') Jeu.on('image', mdlImage);

// Tout retirer et libérer. Garde les fichiers lus (octets) pour ne pas les relire ; tout:true les oublie aussi.
function mdlLiberer(o){
  MDL.gen++; MDL.gardeVu = false;
  Array.from(MDL.poignees).forEach(h => { try { h.liberer(); } catch (e) { errNote(e); } });
  MDL.poignees.clear();
  MDL.cache.forEach((e, nom) => {
    e.preps.forEach(mdlPrepJeter); e.preps.clear();
    if (e.gltf) mdlJeter(e.gltf);
    e.gltf = null; e.prom = null; e.casse = false;
    if (o && o.tout) MDL.cache.delete(nom);
  });
}

/* ---------- 1. Copie avec squelette et animations ---------- */
// options : parent, ombres (vrai), brume (vrai), materiaux:'propres' (matériaux à soi, pour une teinte ou un éclat),
//   maillages (noms des maillages montrés, les autres cachés : ['zombie'] sans 'zombie_loin'),
//   habits (vrai : chemise et pantalon teints par h.habits(chemise, pantalon), masque dans le rouge de la rugosité),
//   anim (nom joué tout de suite), auto (vrai : animations avancées à chaque image), garde (voir MDL_REGL.garde)
function mdlClone(nom, o){
  o = o || {};
  const gen = MDL.gen;
  return modele(nom).then(g => {
    if (!g || gen !== MDL.gen) return null;
    let peau = false; g.scene.traverse(c => { if (c.isSkinnedMesh) peau = true; });
    return (peau ? mdlLibSquelette() : Promise.resolve()).then(() => {
      if (gen !== MDL.gen || !mdlDeja(nom)) return null;
      return mdlCalme(() => mdlCopie(mdlNom(nom), g, o));
    });
  }).catch(e => { errNote(e); return null; });
}
function mdlCopie(nom, g, o){
  const racine = THREE.SkeletonUtils ? THREE.SkeletonUtils.clone(g.scene) : g.scene.clone(true);
  const h = { type:'copie', nom, objet:racine, gltf:g, melangeur:null, actuelle:null, materiaux:[], squelettes:[], libre:false };
  const ombres = o.ombres === undefined ? MDL_REGL.ombres : !!o.ombres, propres = o.materiaux === 'propres' || !!o.habits, copies = new Map();
  const habU = o.habits ? { mdlUC:{ value:new THREE.Color(1, 1, 1) }, mdlUP:{ value:new THREE.Color(1, 1, 1) } } : null;
  const rendu = mdlRenduJeu(), fvt = rendu && rendu.capabilities && rendu.capabilities.floatVertexTextures;
  racine.traverse(c => {
    if (!c.isMesh) return;
    c.castShadow = c.receiveShadow = ombres;
    if (!mdlPris(c, o.maillages)) c.visible = false;
    if (propres || o.brume === false){
      c.material = Array.isArray(c.material) ? c.material.map(m => mdlMatCopie(m, copies, h, habU)) : mdlMatCopie(c.material, copies, h, habU);
      if (o.brume === false) (Array.isArray(c.material) ? c.material : [c.material]).forEach(m => { m.fog = false; });
    }
    if (c.skeleton && h.squelettes.indexOf(c.skeleton) < 0){
      h.squelettes.push(c.skeleton);
      // Texture d'os créée ici : sinon Three.js la crée au premier dessin, en tirant dans Math.random
      if (fvt && !c.skeleton.boneTexture){
        const sk = c.skeleton; let n = Math.sqrt(sk.bones.length * 4); n = Math.max(4, THREE.MathUtils.ceilPowerOfTwo(n));
        const tab = new Float32Array(n * n * 4); tab.set(sk.boneMatrices);
        sk.boneMatrices = tab; sk.boneTexture = new THREE.DataTexture(tab, n, n, THREE.RGBAFormat, THREE.FloatType); sk.boneTextureSize = n;
      }
    }
  });
  if (g.animations && g.animations.length) h.melangeur = new THREE.AnimationMixer(racine);
  h.os = n => racine.getObjectByName(n);
  h.clip = n => (g.animations || []).find(a => a.name === n) || null;
  // Joue une animation par son nom, avec fondu depuis celle d'avant. op : fondu (s), boucle (vrai), vitesse (1),
  //   puis (nom de l'animation reprise après une animation sans boucle)
  h.jouer = (n, op) => {
    op = op || {};
    const clip = h.clip(n); if (!clip || !h.melangeur) return null;
    return mdlCalme(() => {
      const a = h.melangeur.clipAction(clip), avant = h.actuelle, f = op.fondu === undefined ? MDL_REGL.fondu : op.fondu;
      const boucle = op.boucle !== false;
      a.setLoop(boucle ? THREE.LoopRepeat : THREE.LoopOnce, Infinity); a.clampWhenFinished = !boucle;
      a.setEffectiveTimeScale(op.vitesse === undefined ? 1 : op.vitesse);
      h.puis = !boucle && op.puis ? { nom:op.puis, op:{ fondu:f } } : null;
      if (a === avant){ if (op.temps !== undefined || !a.isRunning()){ a.reset(); a.play(); } return a; }
      a.reset(); a.setEffectiveWeight(1); a.play();
      if (avant){ if (f > 0) a.crossFadeFrom(avant, f, false); else avant.stop(); }
      h.actuelle = a;
      return a;
    });
  };
  // Pose figée : animation n au temps t (s)
  h.figer = (n, t) => { const a = h.jouer(n, { fondu:0, boucle:false }); if (a){ a.time = t || 0; a.paused = true; h.melangeur.update(0); } return a; };
  h.fini = () => !h.actuelle || !h.actuelle.isRunning();
  h.habits = (chemise, pantalon) => { if (!habU) return; mdlLin(chemise, habU.mdlUC.value); mdlLin(pantalon, habU.mdlUP.value); };
  // puis : animation reprise (avec fondu) quand une animation sans boucle arrive au bout (touche puis marche)
  h.maj = dt => {
    if (!h.melangeur) return;
    h.melangeur.update(dt);
    if (h.puis && h.actuelle && !h.actuelle.isRunning()){ const p = h.puis; h.puis = null; h.jouer(p.nom, p.op); }
  };
  h.liberer = () => {
    if (h.libre) return; h.libre = true;
    MDL.poignees.delete(h);
    if (racine.parent) racine.parent.remove(racine);
    if (h.melangeur){ h.melangeur.stopAllAction(); h.melangeur.uncacheRoot(racine); }
    h.squelettes.forEach(s => s.dispose());
    h.materiaux.forEach(m => m.dispose());
    h.materiaux.length = h.squelettes.length = 0;
  };
  mdlPoignee(h, o);
  if (o.anim) h.jouer(o.anim, { fondu:0 });
  return h;
}
function mdlMatCopie(m, copies, h, habU){
  if (!m) return m;
  if (!copies.has(m)){
    const c = m.clone(); copies.set(m, c); h.materiaux.push(c);
    if (habU){ MDL_HABITS_U.set(c, habU); c.onBeforeCompile = mdlHabitsCopie; c.customProgramCacheKey = mdlCleHabits; }
  }
  return copies.get(m);
}

/* ---------- Habits : chemise et pantalon teints, d'après le masque du rouge de la rugosité (1 chemise, 0,5 pantalon, 0 peau) ---------- */
// Couleurs données en sRGB comme toutes celles du jeu ; passées en linéaire ici (la chaîne du maximum calcule en linéaire)
const MDL_HABITS_U = new WeakMap();
const MDL_HABITS_FRAG = '#include <map_fragment>\n#ifdef USE_ROUGHNESSMAP\n{ float mdlMsk = texture2D(roughnessMap, vUv).r;'
  + ' float kc = smoothstep(0.7, 0.9, mdlMsk); float kp = smoothstep(0.3, 0.45, mdlMsk) * (1.0 - kc);'
  + ' diffuseColor.rgb *= mix(vec3(1.0), vMdlC, kc) * mix(vec3(1.0), vMdlP, kp); }\n#endif';
function mdlHabitsFrag(sh){ sh.fragmentShader = 'varying vec3 vMdlC; varying vec3 vMdlP;\n' + sh.fragmentShader.replace('#include <map_fragment>', MDL_HABITS_FRAG); }
function mdlHabitsCopie(sh){
  const u = MDL_HABITS_U.get(this); if (!u) return;
  sh.uniforms.mdlUC = u.mdlUC; sh.uniforms.mdlUP = u.mdlUP;
  sh.vertexShader = 'uniform vec3 mdlUC; uniform vec3 mdlUP; varying vec3 vMdlC; varying vec3 vMdlP;\n'
    + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvMdlC = mdlUC; vMdlP = mdlUP;');
  mdlHabitsFrag(sh);
}
function mdlCleHabits(){ return 'mdl-habits'; }
function mdlLin(c, sortie){ (sortie || (sortie = new THREE.Color())).set(c === undefined || c === null ? 0xffffff : c); return sortie.convertSRGBToLinear(); }

/* ---------- Géométrie réunie par matériau (pour les instances et les foules) ---------- */
// Chaque maillage du modèle devient une pièce : un maillage à peau garde ses os, un maillage rigide suit son propre nœud.
// « Entrées » : une matrice par os et par nœud rigide, dans le repère de la racine du modèle.
// maillages : noms des maillages à prendre (ex. ['zombie'] sans 'zombie_loin') ; tous si absent
function mdlPrep(nom, maillages){
  const e = MDL.cache.get(mdlNom(nom));
  if (!e || !e.gltf) return null;
  const cle = maillages && maillages.length ? maillages.join('|') : '*';
  if (!e.preps.has(cle)) e.preps.set(cle, mdlCalme(() => mdlReunir(e.gltf, maillages)));
  return e.preps.get(cle);
}
const mdlPris = (o, maillages) => !maillages || !maillages.length || maillages.indexOf(o.name) >= 0;
function mdlReunir(g, maillages){
  const racine = g.scene, entrees = [], sqBase = new Map(), groupes = new Map();
  racine.updateMatrixWorld(true);
  racine.traverse(o => {
    if (!o.isMesh || !o.geometry || !o.geometry.attributes.position || !mdlPris(o, maillages)) return;
    const m = Array.isArray(o.material) ? o.material[0] : o.material;
    let base = -1;
    if (o.isSkinnedMesh && o.skeleton && o.geometry.attributes.skinIndex){
      if (!sqBase.has(o.skeleton)){ sqBase.set(o.skeleton, entrees.length); o.skeleton.bones.forEach((b, i) => entrees.push({ os:b, inv:o.skeleton.boneInverses[i] })); }
      base = sqBase.get(o.skeleton);
    } else { base = entrees.length; entrees.push({ noeud:o }); }
    if (!groupes.has(m)) groupes.set(m, []);
    groupes.get(m).push({ o, base, peau:o.isSkinnedMesh && !!o.geometry.attributes.skinIndex });
  });
  const parts = [];
  groupes.forEach((pieces, mat) => parts.push(mdlFusion(mat, pieces)));
  const prep = { racine, entrees, parts, foule:null };
  // Pose de repos (pour les instances fixes) : chaque sommet passé par les matrices de la pose actuelle du modèle
  const M = mdlMatrices(prep), mats = [];
  for (let i = 0; i < entrees.length; i++) mats.push(new THREE.Matrix4().fromArray(M, i * 16));
  parts.forEach(p => { p.fixe = mdlFixe(p, mats); });
  return prep;
}
// Matrices des entrées dans la pose actuelle des nœuds (Float32Array, 16 par entrée)
const _mdlInv = new THREE.Matrix4(), _mdlM = new THREE.Matrix4();
function mdlMatrices(prep, sortie, decal){
  const r = prep.racine, E = prep.entrees, out = sortie || new Float32Array(E.length * 16), d = decal || 0;
  r.updateMatrixWorld(true);
  _mdlInv.copy(r.matrixWorld).invert();
  for (let i = 0; i < E.length; i++){
    const e = E[i];
    if (e.os) _mdlM.multiplyMatrices(_mdlInv, e.os.matrixWorld).multiply(e.inv);
    else _mdlM.multiplyMatrices(_mdlInv, e.noeud.matrixWorld);
    _mdlM.toArray(out, d + i * 16);
  }
  return out;
}
// Une pièce par matériau : positions, normales, uv, couleurs, os (indices des entrées) et poids
function mdlFusion(mat, pieces){
  let nv = 0, ni = 0, uv = true, col = true;
  pieces.forEach(p => {
    const a = p.o.geometry.attributes; nv += a.position.count;
    ni += p.o.geometry.index ? p.o.geometry.index.count : a.position.count;
    if (!a.uv) uv = false; if (!a.color) col = false;
  });
  const pos = new Float32Array(nv * 3), nor = new Float32Array(nv * 3), uvs = new Float32Array(nv * 2), cols = col ? new Float32Array(nv * 3) : null;
  const os = new Float32Array(nv * 4), poids = new Float32Array(nv * 4), idx = nv > 65535 ? new Uint32Array(ni) : new Uint16Array(ni);
  const v = new THREE.Vector3(), nm = new THREE.Matrix3();
  let o0 = 0, i0 = 0;
  pieces.forEach(p => {
    const g = p.o.geometry, a = g.attributes, n = a.position.count;
    if (!a.normal) g.computeVertexNormals();
    const lie = p.peau ? p.o.bindMatrix : null;
    if (lie) nm.getNormalMatrix(lie);
    for (let i = 0; i < n; i++){
      const k = o0 + i;
      v.fromBufferAttribute(a.position, i); if (lie) v.applyMatrix4(lie); v.toArray(pos, k * 3);
      v.fromBufferAttribute(a.normal, i); if (lie) v.applyMatrix3(nm).normalize(); v.toArray(nor, k * 3);
      if (uv && a.uv){ uvs[k * 2] = a.uv.getX(i); uvs[k * 2 + 1] = a.uv.getY(i); }
      if (cols){ cols[k * 3] = a.color.getX(i); cols[k * 3 + 1] = a.color.getY(i); cols[k * 3 + 2] = a.color.getZ(i); }
      if (p.peau){
        const si = a.skinIndex, sw = a.skinWeight;
        const w = [sw.getX(i), sw.getY(i), sw.getZ(i), sw.getW(i)], s = w[0] + w[1] + w[2] + w[3] || 1;
        os[k * 4] = p.base + si.getX(i); os[k * 4 + 1] = p.base + si.getY(i); os[k * 4 + 2] = p.base + si.getZ(i); os[k * 4 + 3] = p.base + si.getW(i);
        for (let j = 0; j < 4; j++) poids[k * 4 + j] = w[j] / s;
      } else { os[k * 4] = os[k * 4 + 1] = os[k * 4 + 2] = os[k * 4 + 3] = p.base; poids[k * 4] = 1; }
    }
    if (g.index) for (let i = 0; i < g.index.count; i++) idx[i0 + i] = g.index.getX(i) + o0;
    else for (let i = 0; i < n; i++) idx[i0 + i] = o0 + i;
    o0 += n; i0 += g.index ? g.index.count : n;
  });
  const at = { position:new THREE.BufferAttribute(pos, 3), normal:new THREE.BufferAttribute(nor, 3), uv:new THREE.BufferAttribute(uvs, 2),
    mdlOs:new THREE.BufferAttribute(os, 4), mdlPoids:new THREE.BufferAttribute(poids, 4) };
  if (cols) at.color = new THREE.BufferAttribute(cols, 3);
  return { mat, at, index:new THREE.BufferAttribute(idx, 1), nv, ni, fixe:null };
}
// Copie fixe d'une pièce dans la pose donnée (sans os : pour les instances)
function mdlFixe(p, mats){
  const pos = p.at.position.array.slice(), nor = p.at.normal.array.slice(), os = p.at.mdlOs.array, w = p.at.mdlPoids.array;
  const v = new THREE.Vector3(), r = new THREE.Vector3(), nr = new THREE.Vector3(), q = new THREE.Vector3(), nm = new THREE.Matrix3();
  for (let i = 0; i < p.nv; i++){
    r.set(0, 0, 0); nr.set(0, 0, 0);
    for (let j = 0; j < 4; j++){
      const pw = w[i * 4 + j]; if (!pw) continue;
      const M = mats[os[i * 4 + j]];
      v.fromArray(p.at.position.array, i * 3).applyMatrix4(M); r.addScaledVector(v, pw);
      nm.getNormalMatrix(M); q.fromArray(p.at.normal.array, i * 3).applyMatrix3(nm); nr.addScaledVector(q, pw);
    }
    r.toArray(pos, i * 3); nr.normalize().toArray(nor, i * 3);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  g.setAttribute('uv', p.at.uv); if (p.at.color) g.setAttribute('color', p.at.color);
  g.setIndex(p.index); g.computeBoundingSphere();
  return g;
}
function mdlPrepJeter(prep){
  prep.parts.forEach(p => { if (p.fixe) p.fixe.dispose(); });
  if (prep.foule && prep.foule.tex) prep.foule.tex.dispose();
  prep.foule = null;
}

/* ---------- Cases : poser, cacher et retirer des instances sans trou ---------- */
// Les instances visibles sont rangées au début (mesh.count = visibles), les cachées juste après. Les attributs
// d'instance (matrice, couleur, animation) sont partagés par tous les maillages de la poignée.
function mdlCases(h, n, parAttr){
  h.n = n; h.nVis = 0; h.nPris = 0;
  h.idDe = new Int32Array(n); h.caseDe = new Int32Array(n).fill(-1); h.libres = [];
  for (let i = n - 1; i >= 0; i--) h.libres.push(i);
  h.mat = new THREE.InstancedBufferAttribute(new Float32Array(n * 16), 16); h.mat.setUsage(THREE.DynamicDrawUsage);
  h.col = new THREE.InstancedBufferAttribute(new Float32Array(n * 3).fill(1), 3); h.col.setUsage(THREE.DynamicDrawUsage);
  h.parAttr = parAttr || [];   // autres attributs d'instance [{ attr, taille }]
  h.etat = new Array(n).fill(null); // données propres à chaque case (animation de la foule)
  // needsUpdate ne fait que monter un numéro de version : l'envoi à la carte graphique se fait une fois, au dessin
  const sale = () => { h.mat.needsUpdate = true; h.col.needsUpdate = true; h.parAttr.forEach(p => { p.attr.needsUpdate = true; }); };
  h.sale = sale;
  const echanger = (a, b) => {
    if (a === b) return;
    const sw = (arr, k) => { for (let j = 0; j < k; j++){ const t = arr[a * k + j]; arr[a * k + j] = arr[b * k + j]; arr[b * k + j] = t; } };
    sw(h.mat.array, 16); sw(h.col.array, 3); h.parAttr.forEach(p => sw(p.attr.array, p.taille));
    const ia = h.idDe[a], ib = h.idDe[b]; h.idDe[a] = ib; h.idDe[b] = ia; h.caseDe[ib] = a; h.caseDe[ia] = b;
    const t = h.etat[a]; h.etat[a] = h.etat[b]; h.etat[b] = t;
    sale();
  };
  const compte = () => { h.meshes.forEach(m => { m.count = h.nVis; }); };
  // Ajoute une instance (cachée tant qu'elle n'est pas posée) ; rend son numéro, ou -1 si tout est pris
  h.ajouter = () => {
    if (!h.libres.length) return -1;
    const id = h.libres.pop(), c = h.nPris++;
    h.idDe[c] = id; h.caseDe[id] = c;
    h.mat.array.fill(0, c * 16, c * 16 + 16); h.col.array.fill(1, c * 3, c * 3 + 3); sale();
    if (h.nouvelle) h.nouvelle(c, id);
    return id;
  };
  h.visible = id => id >= 0 && id < n && h.caseDe[id] >= 0 && h.caseDe[id] < h.nVis;
  h.cacher = (id, oui) => {
    const c = id >= 0 && id < n ? h.caseDe[id] : -1; if (c < 0) return;
    if (oui === false) return h.montrer(id);
    if (c < h.nVis){ echanger(c, h.nVis - 1); h.nVis--; compte(); }
  };
  h.montrer = id => {
    const c = id >= 0 && id < n ? h.caseDe[id] : -1; if (c < 0) return;
    if (c >= h.nVis){ echanger(c, h.nVis); h.nVis++; compte(); }
  };
  h.retirer = id => {
    const c = id >= 0 && id < n ? h.caseDe[id] : -1; if (c < 0) return;
    h.cacher(id);
    echanger(h.caseDe[id], h.nPris - 1); h.nPris--;
    h.caseDe[id] = -1; h.etat[h.nPris] = null; h.libres.push(id);
  };
  // Pose : position, rotation autour de y, échelle ; montre l'instance
  h.poser = (id, x, y, z, ry, s) => {
    const c = id >= 0 && id < n ? h.caseDe[id] : -1; if (c < 0) return;
    const e = h.mat.array, k = c * 16, co = Math.cos(ry || 0) * (s || 1), si = Math.sin(ry || 0) * (s || 1), sy = s || 1;
    e[k] = co; e[k + 1] = 0; e[k + 2] = -si; e[k + 3] = 0;
    e[k + 4] = 0; e[k + 5] = sy; e[k + 6] = 0; e[k + 7] = 0;
    e[k + 8] = si; e[k + 9] = 0; e[k + 10] = co; e[k + 11] = 0;
    e[k + 12] = x; e[k + 13] = y; e[k + 14] = z; e[k + 15] = 1;
    h.mat.needsUpdate = true; h.montrer(id);
  };
  h.matrice = (id, m4) => { const c = id >= 0 && id < n ? h.caseDe[id] : -1; if (c < 0) return; m4.toArray(h.mat.array, c * 16); h.mat.needsUpdate = true; h.montrer(id); };
  h.teinter = (id, couleur) => {
    const c = id >= 0 && id < n ? h.caseDe[id] : -1; if (c < 0) return;
    const t = couleur && couleur.isColor ? couleur : new THREE.Color(couleur);
    h.col.array[c * 3] = t.r; h.col.array[c * 3 + 1] = t.g; h.col.array[c * 3 + 2] = t.b; h.col.needsUpdate = true;
  };
  h.vider = () => { while (h.nPris) h.retirer(h.idDe[h.nPris - 1]); };
  return h;
}
function mdlInstMesh(h, geo, mat, ombres){
  const m = new THREE.InstancedMesh(geo, mat, h.n);
  m.instanceMatrix = h.mat; m.instanceColor = h.col; m.count = 0; m.frustumCulled = false;
  m.castShadow = m.receiveShadow = ombres;
  return m;
}

/* ---------- 2. Instances sans animation ---------- */
// mdlInstances(nom, parent, n, options) : n instances au plus, un appel de dessin par matériau.
// options : ombres (vrai), garde. Poignée : ajouter(), poser(id, x, y, z, ry, s), matrice(id, m4), teinter(id, couleur),
//   cacher(id), montrer(id), retirer(id), vider(), liberer(). L'objet à placer est h.objet (déjà ajouté à parent).
function mdlInstances(nom, parent, n, o){
  o = Object.assign({}, o || {}); if (parent) o.parent = parent;
  const gen = MDL.gen;
  return modele(nom).then(g => {
    if (!g || gen !== MDL.gen) return null;
    return mdlCalme(() => {
      const prep = mdlPrep(nom, o.maillages); if (!prep) return null;
      const h = { type:'instances', nom:mdlNom(nom), objet:new THREE.Group(), meshes:[], libre:false };
      h.objet.name = 'mdl:' + h.nom;
      mdlCases(h, Math.max(1, n | 0));
      const ombres = o.ombres === undefined ? MDL_REGL.ombres : !!o.ombres;
      prep.parts.forEach(p => { const m = mdlInstMesh(h, p.fixe, p.mat, ombres); h.meshes.push(m); h.objet.add(m); });
      h.maj = () => {};
      h.liberer = () => {
        if (h.libre) return; h.libre = true;
        MDL.poignees.delete(h);
        if (h.objet.parent) h.objet.parent.remove(h.objet);
        h.meshes.forEach(m => m.dispose());
      };
      return mdlPoignee(h, o);
    });
  }).catch(e => { errNote(e); return null; });
}

// Accès pour les tests et les autres fichiers
window.__modeles = { MDL, MDL_REGL, mdlLin, modele, mdlDeja, mdlClone, mdlInstances, mdlLiberer, mdlCalme, mdlRnd, mdlImage, mdlPrep, mdlMatrices, mdlChemin };
