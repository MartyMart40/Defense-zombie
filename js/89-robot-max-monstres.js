'use strict';
/* ================= Robot au maximum : les vrais monstres à parade (dossier 140) ================= */
// Seulement quand styleRobotMax() est vrai (style Ultra, ordi, robot ; js/57). Le Bélier, le Grappin et le Mortier vivant
// (js/73-robot-monstres2.js) sont dessinés avec les modèles animés modeles/belier.glb, grappin.glb et mortier.glb
// (docs/modeles-monstres.md) au lieu de leurs boîtes. Visuel seulement : le monstre du jeu reste tel quel (position, vie,
// boîtes de tir, points faibles, états z.mr, parades) ; le modèle suit sa position et son orientation.
//   Chargement : lib/three-gltf.js et lib/three-squelette.js (SkeletonUtils de r128) à la demande, les GLB lus une fois par
//     session dès que le maximum s'allume, puis un clone par monstre vivant, recyclé dans une petite réserve.
//   Hasard : aucun tirage dans Math.random. Pendant l'analyse d'un GLB, seuls les appels venus de lib/three-gltf.js tirent
//     dans un générateur à part (comme js/88-robot-mains-max.js) ; les clones sont faits avec Math.random prêté en entier.
//   Boîtes cachées : z.inst (la liste des morceaux à copier dans les lots d'instances de js/07) devient une liste vide à
//     moi ; zInstSync saute alors le monstre (rien n'est dessiné), mais z.meshes reste la cible des tirs (zProxyRaycast
//     appelle raycast des boîtes, dessinées ou non). Les repères de lueurs (z.g.userData.lueurs, dessinés par js/78) sont
//     mis de côté. On ne touche jamais à visible : le jeu s'en sert (bosse du Bélier, Grappin sur la vitre). Tout est remis
//     exactement quand le maximum s'éteint ; à la mort, le modèle joue « mort » jusqu'au retrait par le jeu (js/07).
//   Repères du joueur : la bosse du Bélier s'allume pendant l'élan et brille fort quand il est sonné, ses yeux luisent ;
//     la gorge et le cratère du Mortier montent pendant les 0,6 s avant le tir et éclatent au tir. La bande rouge, le
//     cercle de l'obus, l'alerte et les effets de js/78 (poussière, briques, traînées, vitre) ne changent pas.

const RXM_REGL = {
  on:true,
  types:{ belier:true, grappin:true, mortier:true },   // false : ce monstre reste en boîtes
  fondu:.15,            // fondu entre deux animations (s)
  cadavre:1.5,          // genre « cadavre » (Titan) : le corps reste encore ... s à terre après « mort », puis s'enfonce
  reserve:3,            // clones gardés par type pour le prochain monstre
  env:.85,              // reflets de la lumière HDR
  jour:1.2,             // lueurs plus fortes de jour (× 1 + jour × part du jour) : l'éclat de jour a un seuil plus haut
  lueur:{
    yeux:2.6, yeuxAlerte:4.5,                           // yeux (Bélier en élan ou en charge : plus fort)
    bosse:.35, bosseElan:2.2, bosseCharge:1.4, bosseSonne:4.5,
    gorge:.3, gorgeMax:3.2,
    cratere:.7, cratereMax:3.6, cratereTir:6
  },
  // Vitesse des animations : approche et repli du Bélier (il n'a pas de marche à lui), galop, rampe du Grappin (à sa
  // vitesse de base 7 m/s)
  vit:{ approche:.32, attend:.1, repli:.55, charge:1.25, recul:-.8, rampe:1 }
};
const RXM = { on:false, rue:-1, etat:{}, glb:{}, prom:{}, actifs:[], parZ:new Map(), reserve:{}, emis:{}, crees:0, nuit:0, t:0, scripts:null };
const RXM_EMIS = ['belier_bosse', 'belier_yeux', 'grappin_yeux', 'mortier_gorge', 'mortier_cratere', 'mortier_yeux', 'titan_plaies', 'titan_coeur', 'titan_couronne_lueur'];

/* ---------- Hasard à part ---------- */
let rxmGr = 1403;
const rxmRnd = () => { rxmGr = (rxmGr * 16807) % 2147483647; return (rxmGr - 1) / 2147483646; };
function rxmCalme(fn){ const R = Math.random; Math.random = rxmRnd; try { return fn(); } finally { Math.random = R; } }
const rxmActif = () => RXM_REGL.on && typeof styleRobotMax === 'function' && !!styleRobotMax() && typeof MECH === 'object' && MECH.on
  && (state === 'mech' || state === 'mechover');

/* ---------- Chargement (une fois par session) ---------- */
function rxmVersion(){ const sc = document.querySelector('script[src*="89-robot-max-monstres"]'), m = sc && /\?v=[0-9]+/.exec(sc.getAttribute('src')); return m ? m[0] : ''; }
function rxmScript(src, pret){
  return new Promise((ok, non) => {
    if (pret()) return ok();
    const sc = document.createElement('script'); sc.src = src + rxmVersion();
    sc.onload = () => ok(); sc.onerror = () => non(new Error(src + ' introuvable'));
    document.head.appendChild(sc);
  });
}
function rxmLibs(){
  if (!RXM.scripts) RXM.scripts = rxmScript('lib/three-gltf.js', () => !!THREE.GLTFLoader)
    .then(() => rxmScript('lib/three-squelette.js', () => !!THREE.SkeletonUtils));
  return RXM.scripts;
}
// Les mains gantées (js/88) prêtent aussi Math.random pendant leur analyse : on attend qu'elles aient fini pour ne pas
// emmêler les deux prêts (au plus 10 s).
function rxmAttendre(){
  const occupe = () => typeof HMG === 'object' && HMG.etat === 'pret' && typeof HM === 'object' && HM.glbFait && !HM.glbPret;
  return new Promise(ok => { let n = 0; const f = () => { if (!occupe() || ++n > 100) return ok(); setTimeout(f, 100); }; f(); });
}
// Une analyse à la fois (file) ; Math.random prêté seulement aux appels venus du chargeur
let rxmFile = Promise.resolve();
function rxmParse(buf){
  const p = rxmFile.then(rxmAttendre).then(() => new Promise((ok, non) => {
    const R = Math.random; let fini = false;
    const pret = function(){ if (fini) return R(); const st = new Error().stack || ''; return st.indexOf('three-gltf') >= 0 ? rxmRnd() : R(); };
    const fin = () => { if (fini) return; fini = true; if (Math.random === pret) Math.random = R; };
    Math.random = pret;
    try { new THREE.GLTFLoader().parse(buf, '', g => { fin(); ok(g); }, e => { fin(); non(e); }); } catch (e) { fin(); non(e); }
    setTimeout(fin, 15000);
  }));
  rxmFile = p.catch(() => {});
  return p;
}
// Prépare l'original une fois : ombres, pas de découpe hors champ (la boîte d'un maillage avec peau ne suit pas
// l'animation), reflets HDR, matériaux marqués pour que les styles ne les remplacent pas (styleAppliquer, js/57)
function rxmPreparer(g){
  g.scene.traverse(o => {
    o.userData.keep = true;
    if (!o.isMesh) return;
    o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;
    (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
      m.userData.keep = true; m.userData.rxm = true;
      if (m.isMeshStandardMaterial) m.envMapIntensity = RXM_REGL.env;
    });
  });
  g.clips = {}; g.animations.forEach(c => { g.clips[c.name] = c; });
  return g;
}
// Charge un modèle (nom de fichier sans .glb) : promesse de l'original préparé ; RXM.etat[nom] : rien, charge, pret, casse
function rxmGlb(nom){
  if (RXM.prom[nom]) return RXM.prom[nom];
  RXM.etat[nom] = 'charge';
  RXM.prom[nom] = rxmLibs()
    .then(() => fetch('modeles/' + nom + '.glb' + rxmVersion()))
    .then(r => { if (!r.ok) throw new Error('modeles/' + nom + '.glb : ' + r.status); return r.arrayBuffer(); })
    .then(b => rxmParse(b))
    .then(g => { RXM.glb[nom] = rxmPreparer(g); RXM.etat[nom] = 'pret'; return RXM.glb[nom]; })
    .catch(e => { RXM.etat[nom] = 'casse'; errNote(e); return null; });
  return RXM.prom[nom];
}
// Genres branchés : type du jeu -> { glb, anim(o, z, t, dt), on(), echelle, cadavre }. js/89-robot-max-titan.js ajoute le Titan.
const RXM_GENRES = {};
const rxmGenreOn = (G, type) => !!G && (G.on ? !!G.on() : !!RXM_REGL.types[type]);
function rxmCharger(){
  return Promise.all(Object.keys(RXM_GENRES).filter(t => rxmGenreOn(RXM_GENRES[t], t)).map(t => rxmGlb(RXM_GENRES[t].glb || t)));
}

/* ---------- Un clone par monstre ---------- */
function rxmCloner(type){
  const G = RXM.glb[(RXM_GENRES[type] && RXM_GENRES[type].glb) || type];
  return rxmCalme(() => {
    const r = THREE.SkeletonUtils.clone(G.scene), o = { type, r, mats:{}, act:{}, cur:null, z:null, vide:[], inst:null, lueurs:undefined, mort:false, crache:0, vu:false };
    r.userData.keep = true; r.userData.rxm = type;
    r.traverse(m => {
      if (!m.isMesh) return;
      // matériaux qui s'allument pour ce monstre seulement : clonés ; les autres restent partagés
      const ms = Array.isArray(m.material) ? m.material : [m.material];
      const neufs = ms.map(x => { if (RXM_EMIS.indexOf(x.name) < 0) return x; const c = o.mats[x.name] || (o.mats[x.name] = x.clone()); return c; });
      m.material = Array.isArray(m.material) ? neufs : neufs[0];
      if (m.skeleton) o.squelette = m.skeleton;
    });
    o.mixer = new THREE.AnimationMixer(r);
    Object.keys(G.clips).forEach(n => { o.act[n] = o.mixer.clipAction(G.clips[n]); });
    RXM.crees++;
    return o;
  });
}
function rxmPrendre(type){
  const R = RXM.reserve[type]; if (R && R.length) return R.pop();
  return rxmCloner(type);
}
function rxmRendre(o){
  o.mixer.stopAllAction(); o.cur = null; o.mort = false; o.crache = 0; o.z = null; o.vu = false; o.zInit = null; o.cadavre = false;
  if (o.r.parent) o.r.parent.remove(o.r);
  const R = RXM.reserve[o.type] || (RXM.reserve[o.type] = []);
  if (R.length < RXM_REGL.reserve) R.push(o);
  else rxmDetruire(o);
}
function rxmDetruire(o){
  o.mixer.stopAllAction(); o.mixer.uncacheRoot(o.r);
  Object.keys(o.mats).forEach(k => o.mats[k].dispose());
  if (o.squelette && o.squelette.boneTexture) o.squelette.dispose();
  if (o.r.parent) o.r.parent.remove(o.r);
}

/* ---------- Prendre la place des boîtes, puis les rendre ---------- */
function rxmAttacher(z){
  const o = rxmPrendre(z.type); if (!o) return null;
  o.z = z; o.inst = z.inst;
  if (Array.isArray(z.inst)) z.inst = o.vide;
  else { o.vis = []; z.g.traverse(m => { if (m.isMesh){ o.vis.push(m, m.visible); m.visible = false; } }); } // dessiné hors des instances : maillages cachés
  const U = z.g.userData; o.aLueurs = Object.prototype.hasOwnProperty.call(U, 'lueurs'); o.lueurs = U.lueurs;
  if (o.aLueurs) U.lueurs = null;  // js/78 saute un monstre sans repères (yeux et gorge : ceux du modèle les remplacent)
  RXM.parZ.set(z, o); RXM.actifs.push(o);
  scene.add(o.r);
  rxmSuivre(o, 0);
  return o;
}
// cadavre vrai : le monstre a été retiré par le jeu, mais son modèle reste à terre le temps de finir « mort » (rien du jeu)
function rxmDetacher(o, cadavre){
  const z = o.z;
  if (z){
    if (z.inst === o.vide){ z.inst = o.inst; z._rel = false; z._mwF = -1; } // (mort et retiré : js/07 a déjà mis z.inst à null)
    if (o.vis){ for (let i = 0; i < o.vis.length; i += 2) o.vis[i].visible = o.vis[i + 1]; }
    if (o.aLueurs && z.g.userData.lueurs === null) z.g.userData.lueurs = o.lueurs;
    RXM.parZ.delete(z);
  }
  o.inst = null; o.lueurs = undefined; o.aLueurs = false; o.vis = null;
  if (cadavre){
    const a = o.act.mort; o.cadavre = true; o.r.position.y = 0;
    o.finT = (a ? Math.max(0, (a.getClip().duration - a.time) / Math.max(.1, Math.abs(a.timeScale) || 1)) : 0) + RXM_REGL.cadavre;
    return;
  }
  o.cadavre = false;
  const i = RXM.actifs.indexOf(o); if (i >= 0) RXM.actifs.splice(i, 1);
  rxmRendre(o);
}
function rxmTout(){ for (let i = RXM.actifs.length - 1; i >= 0; i--) rxmDetacher(RXM.actifs[i]); }
// Tout libérer (clones, réserve) ; les originaux chargés restent pour la session
function rxmLiberer(){
  rxmTout();
  Object.keys(RXM.reserve).forEach(t => { RXM.reserve[t].forEach(rxmDetruire); RXM.reserve[t].length = 0; });
}

/* ---------- Animations ---------- */
// mode : 'boucle' (v : vitesse), 'une' (une fois, garde la dernière pose ; v : vitesse), 'fixe' (v : part de la durée)
function rxmJouer(o, nom, mode, v){
  const a = o.act[nom]; if (!a) return;
  if (o.cur !== nom){
    const anc = o.cur ? o.act[o.cur] : null;
    a.reset(); a.setLoop(mode === 'boucle' ? THREE.LoopRepeat : THREE.LoopOnce, Infinity); a.clampWhenFinished = mode !== 'boucle';
    a.setEffectiveWeight(1); a.play();
    if (anc && o.vu) a.crossFadeFrom(anc, RXM_REGL.fondu, false);
    else if (anc) anc.stop();
    o.cur = nom;
  }
  if (mode === 'fixe'){ a.timeScale = 0; a.time = clamp(v, 0, .999) * a.getClip().duration; }
  else a.timeScale = v;
}
const rxmDuree = (o, nom) => o.act[nom] ? o.act[nom].getClip().duration : 1;
function rxmLueur(o, nom, v){ const m = o.mats[nom]; if (m) m.emissiveIntensity = v * (1 + RXM_REGL.jour * (1 - RXM.nuit)); }
// Mort : « mort » une fois, assez vite pour finir avant que js/07 ne fasse couler le corps puis le retire (2,8 s, moins
// dans une grosse foule)
function rxmMort(o){
  if (!o.mort){
    o.mort = true;
    const foule = zombies.length > 150 ? .3 : zombies.length > 45 ? .45 : 1;
    o.mortV = Math.max(1, rxmDuree(o, 'mort') / Math.max(.8, 1.5 * foule));
  }
  rxmJouer(o, 'mort', 'une', o.mortV);
}

function rxmBelier(o, z, t){
  const B = MR2_BEL, L = RXM_REGL.lueur, V = RXM_REGL.vit, pulse = .5 + .5 * Math.sin(t * 9);
  let bosse = L.bosse, yeux = L.yeux;
  if (z.dead){ rxmMort(o); bosse = 0; yeux = L.yeux * Math.max(0, 1 - z.deadT); }
  else if (z.mr === 'elan'){
    const k = clamp(z.mrT / mr2Rgl(B, 'elan'), 0, 1);
    rxmJouer(o, 'gratte', 'fixe', k);           // un cycle « gratte » pendant toute l'annonce
    bosse = L.bosse + (L.bosseElan - L.bosse) * k * (.65 + .35 * pulse); yeux = L.yeuxAlerte;
  } else if (z.mr === 'charge' || z.mr === 'rate'){ rxmJouer(o, 'charge', 'boucle', V.charge); bosse = L.bosseCharge; yeux = L.yeuxAlerte; }
  else if (z.mr === 'recul') rxmJouer(o, 'charge', 'boucle', V.recul);
  else if (z.mr === 'sonne'){ rxmJouer(o, 'sonne', 'boucle', 1); bosse = L.bosseSonne * (.7 + .3 * pulse); yeux = L.yeux * .5; }
  else if (z.mr === 'repli') rxmJouer(o, 'charge', 'boucle', V.repli);
  else rxmJouer(o, 'charge', 'boucle', (MECH_CAM.z - z.g.position.z) > z.mrDist ? V.approche : V.attend);
  rxmLueur(o, 'belier_bosse', bosse); rxmLueur(o, 'belier_yeux', yeux);
}
function rxmGrappin(o, z, t){
  const L = RXM_REGL.lueur;
  if (z.dead) rxmMort(o);
  else if (z.mr === 'saut') rxmJouer(o, 'saute', 'fixe', z.mrT / MR2_GRA.saut);
  else if (z.mr === 'accroche') rxmJouer(o, 'accroche', 'boucle', 1);
  else if (z.mr === 'chute') rxmJouer(o, 'lache', 'fixe', z.mrT / .7);
  else if (z.mr === 'sonne') rxmJouer(o, 'lache', 'fixe', 1);
  else rxmJouer(o, 'rampe', 'boucle', RXM_REGL.vit.rampe * Math.max(.5, (z.speed || 7) / 7));
  rxmLueur(o, 'grappin_yeux', z.dead ? L.yeux * Math.max(0, 1 - z.deadT) : L.yeux);
}
function rxmMortier(o, z, t, dt){
  const L = RXM_REGL.lueur, pulse = .5 + .5 * Math.sin(t * 2.2);
  o.crache = Math.max(0, o.crache - dt);
  let gorge = L.gorge, cratere = L.cratere * (.75 + .25 * pulse), yeux = L.yeux;
  if (z.dead){ rxmMort(o); const f = Math.max(0, 1 - z.deadT / 1.2); gorge *= f; cratere *= f; yeux *= f; }
  else {
    // même k que mr2Mortier (js/73) : il se gonfle pendant les 0,6 s avant le tir
    const k = z.mr === 'plante' && z.mrCd < .6 ? clamp(1 - z.mrCd / .6, 0, 1) : 0;
    if (k > 0){ rxmJouer(o, 'gonfle', 'fixe', k); gorge = L.gorge + (L.gorgeMax - L.gorge) * k; cratere = L.cratere + (L.cratereMax - L.cratere) * k; }
    else if (o.crache > 0){ rxmJouer(o, 'crache', 'une', 1); const f = o.crache / rxmDuree(o, 'crache'); gorge = L.gorgeMax * f; cratere = L.cratere + (L.cratereTir - L.cratere) * f; }
    else rxmJouer(o, 'repos', 'boucle', 1);
  }
  rxmLueur(o, 'mortier_gorge', gorge); rxmLueur(o, 'mortier_cratere', cratere); rxmLueur(o, 'mortier_yeux', yeux);
}

Object.assign(RXM_GENRES, { belier:{ anim:rxmBelier }, grappin:{ anim:rxmGrappin }, mortier:{ anim:rxmMortier } });

/* ---------- Chaque image ---------- */
function rxmSuivre(o, dt){
  const z = o.z, g = z.g, T = ZTYPES[z.type], G = RXM_GENRES[z.type];
  if (o.cadavre){
    o.finT -= dt;
    if (o.finT < RXM_REGL.cadavre * .6) o.r.position.y -= dt * 1.2 * (o.r.scale.y || 1); // il s'enfonce avant de disparaître
  } else {
    o.r.position.copy(g.position); o.r.rotation.set(0, g.rotation.y, 0);
    o.r.scale.setScalar((G.echelle || 1) * (T && T.scale ? (g.scale.y || T.scale) / T.scale : 1));
    o.r.visible = g.visible;                    // Grappin sur la vitre : caché comme ses boîtes
    if (G.cadavre && z.dead) o.r.position.y = 0; // le jeu fait couler le corps : le modèle, lui, finit de tomber
  }
  G.anim(o, z, RXM.t, dt);
  o.mixer.update(o.vu ? dt : 0);
  o.vu = true;
}
function rxmImage(dt){
  if (!rxmActif()){
    if (RXM.on){ RXM.on = false; rxmLiberer(); RXM.rue = -1; }
    return;
  }
  if (!RXM.on){ RXM.on = true; rxmCharger(); }
  if (MECH.street !== RXM.rue){ rxmTout(); RXM.rue = MECH.street; }
  // monstres retirés par le jeu (mort, rue vidée)
  // Un genre « cadavre » (le Titan) garde son modèle à terre le temps de finir « mort » (js/07 retire le corps plus tôt)
  for (let i = RXM.actifs.length - 1; i >= 0; i--){
    const o = RXM.actifs[i], G = RXM_GENRES[o.type];
    if (!rxmGenreOn(G, o.type)){ rxmDetacher(o); continue; }
    if (o.cadavre){ if (o.finT <= 0) rxmDetacher(o); continue; }
    if (zombies.indexOf(o.z) >= 0) continue;
    if (G.cadavre && o.mort){ rxmDetacher(o, true); continue; }
    rxmDetacher(o);
  }
  for (let i = 0; i < zombies.length; i++){
    const z = zombies[i], G = RXM_GENRES[z.type];
    if (z.dead || !G || RXM.parZ.has(z) || !rxmGenreOn(G, z.type) || RXM.etat[G.glb || z.type] !== 'pret') continue;
    if (Array.isArray(z.inst) ? !z.inst.length : z.g.parent !== scene) continue; // rien de connu à cacher : il reste en boîtes
    try { rxmAttacher(z); } catch (e) { errNote(e); RXM.etat[G.glb || z.type] = 'casse'; }
  }
  const jeu = (state === 'mech' || state === 'mechover') && !MECH.paused, d = jeu ? Math.min(.1, dt || 0) : 0; // victoire : le Titan roi finit de tomber
  RXM.t += d;
  const fc = scene.fog ? scene.fog.color : null;
  RXM.nuit = fc ? clamp(1 - (fc.r + fc.g + fc.b) / .9, 0, 1) : 0;
  for (let i = 0; i < RXM.actifs.length; i++) rxmSuivre(RXM.actifs[i], d);
}
function rxmMonstre(quoi, z){
  if (quoi !== 'tir' || !z) return;
  const o = RXM.parZ.get(z); if (o) o.crache = rxmDuree(o, 'crache');
}
try { Jeu.on('image', dt => { try { rxmImage(dt); } catch (e) { errNote(e); } }); } catch (e) { errNote(e); }
try { Jeu.on('monstre', (quoi, z) => { try { rxmMonstre(quoi, z); } catch (e) { errNote(e); } }); } catch (e) { errNote(e); }

// Accès pour les tests automatiques et les captures (et js/89-robot-max-titan.js)
window.__rxm = { RXM, RXM_REGL, RXM_GENRES, rxmLibs, rxmPreparer, rxmActif, rxmCharger, rxmGlb, rxmParse, rxmCalme, rxmImage, rxmAttacher, rxmDetacher, rxmTout, rxmLiberer, rxmJouer };
