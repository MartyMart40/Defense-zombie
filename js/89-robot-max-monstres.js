'use strict';
/* ================= Robot au maximum : les vrais monstres à parade (dossiers 140 et 148) ================= */
// Seulement quand styleRobotMax() est vrai (style Ultra, robot ; js/57). Le Bélier, le Grappin et le Mortier vivant
// (js/73-robot-monstres2.js) sont dessinés avec les modèles animés modeles/belier.glb, grappin.glb et mortier.glb
// (docs/modeles-monstres.md) au lieu de leurs boîtes ; js/89-robot-max-titan.js ajoute le Titan. Visuel seulement : le monstre
// du jeu reste tel quel (position, vie, boîtes de tir, points faibles, états z.mr, parades) ; le modèle suit sa position,
// son orientation et son état.
//   Chargement (dossier 148) : tout passe par le module commun js/83-modeles.js (modele, mdlClone) : une analyse par fichier,
//     le prêt commun du hasard (mdlAnalyserGlb), les couleurs accordées à la chaîne du maximum, la libération. Un fichier
//     n'est demandé que pour une rue qui en a besoin (file de la rue, monstres présents, Titan roi de la dernière rue) ;
//     tant qu'il n'est pas arrivé, ou s'il manque, le monstre garde ses boîtes (une seule note dans errNote, par le module).
//   Hasard : aucun tirage dans Math.random (clones et actions créés sous mdlCalme, analyse sous le prêt du module).
//   Boîtes cachées : z.inst (la liste des morceaux à copier dans les lots d'instances de js/07) devient une liste vide à
//     moi ; zInstSync saute alors le monstre (rien n'est dessiné), mais z.meshes reste la cible des tirs (les rayons
//     touchent les boîtes, dessinées ou non). Les repères de lueurs (z.g.userData.lueurs, dessinés par js/78) sont mis de
//     côté. On ne touche jamais à visible : le jeu s'en sert (Grappin sur la vitre). Tout est remis exactement quand le
//     maximum s'éteint, à la rue suivante et en quittant.
//   Repères du joueur : la bosse du Bélier s'allume pendant l'élan et brille fort quand il est sonné, ses yeux luisent ;
//     la gorge et le cratère du Mortier montent pendant les 0,6 s avant le tir et éclatent au tir ; le modèle rougit quand
//     on le touche (comme les boîtes). La bande rouge, le cercle de l'obus, l'alerte et les effets de js/78 ne changent pas.
//   Niveaux de puissance (rmxPuiss, js/87-robot-max-puissance.js) : voir RXM_REGL.niv.

const RXM_REGL = {
  on:true,
  types:{ belier:true, grappin:true, mortier:true },   // false : ce monstre reste en boîtes
  fondu:.15,            // fondu entre deux animations (s)
  cadavre:1.5,          // genre « cadavre » (Titan) : le corps reste encore ... s à terre après « mort », puis s'enfonce
  jour:1.2,             // lueurs plus fortes de jour (× 1 + jour × part du jour) : l'éclat de jour a un seuil plus haut
  flash:0x772211,       // coup reçu : la peau rougit (la même teinte que les boîtes, js/07)
  // Lisibilité : la peau luit un peu de sa couleur du jeu (ZTYPES.skin), surtout la nuit, pour que la silhouette se
  // détache comme les boîtes d'avant : [couleur, de jour, de nuit]. Le Grappin, fin et sombre, en a le plus besoin.
  peau:{ grappin:[0xb4a23c, .1, .55], belier:[0x5a4636, 0, .25], mortier:[0x7a4a7a, 0, .25], titan:[0x5c7048, 0, .2] },
  // Par niveau : ombre portée du modèle, taille max des textures (0 : telles quelles), clones gardés par type pour le prochain
  // monstre. Léger (cell) : pas d'ombre portée, textures du Titan ramenées de 2048 à 1024 (environ 90 Mo de mémoire vidéo → 25 Mo).
  niv:{
    complet:   { ombre:true,  tex:0,    reserve:3 },
    equilibre: { ombre:true,  tex:0,    reserve:2 },
    leger:     { ombre:false, tex:1024, reserve:1 }
  },
  lueur:{
    yeux:2.6, yeuxAlerte:4.5, yeuxGrappin:4,            // yeux (Bélier en élan ou en charge : plus fort ; Grappin, petit : plus fort)
    bosse:.35, bosseElan:2.2, bosseCharge:1.4, bosseSonne:4.5,
    gorge:.3, gorgeMax:3.2,
    cratere:.7, cratereMax:3.6, cratereTir:6
  },
  // Vitesse des animations : approche et repli du Bélier (il n'a pas de marche à lui), galop, rampe du Grappin (à sa
  // vitesse de base 7 m/s)
  vit:{ approche:.32, attend:.1, repli:.55, charge:1.25, recul:-.8, rampe:1 }
};
const RXM = { on:false, rue:-1, niv:'', gen:0, actifs:[], parZ:new Map(), reserve:{}, attente:{}, pret:{}, demande:{}, casse:{},
  voulus:{}, voulusT:0, sale:false, demandes:0, crees:0, nuit:0, t:0 };
const RXM_EMIS = ['belier_bosse', 'belier_yeux', 'grappin_yeux', 'mortier_gorge', 'mortier_cratere', 'mortier_yeux', 'titan_plaies', 'titan_coeur', 'titan_couronne_lueur'];

const rxmModule = () => typeof modele === 'function' && typeof mdlClone === 'function' && typeof mdlDeja === 'function' && typeof mdlCalme === 'function';
// Garde des clones (module) : tant que le maximum est là ; attache : seulement en jeu dans le robot
const rxmGarde = () => RXM_REGL.on && typeof styleRobotMax === 'function' && !!styleRobotMax();
const rxmActif = () => rxmGarde() && typeof MECH === 'object' && MECH.on && (state === 'mech' || state === 'mechover');
function rxmNiveau(){
  if (typeof rmxPuiss !== 'function' || typeof RMX_PUISS !== 'object') return 'complet';
  const P = rmxPuiss();
  return P === RMX_PUISS.leger ? 'leger' : P === RMX_PUISS.equilibre ? 'equilibre' : 'complet';
}
const rxmNivR = () => RXM_REGL.niv[RXM.niv] || RXM_REGL.niv.complet;

// Genres branchés : type du jeu -> { glb, anim(o, z, t, dt), on(), echelle, cadavre }. js/89-robot-max-titan.js ajoute le Titan.
const RXM_GENRES = {};
const rxmGenreOn = (G, type) => !!G && (G.on ? !!G.on() : !!RXM_REGL.types[type]);
const rxmGlbDe = type => (RXM_GENRES[type] && RXM_GENRES[type].glb) || type;

/* ---------- Chargement : seulement ce que la rue demande ---------- */
// Textures ramenées à max (léger) : une fois par fichier analysé, avant le premier dessin
function rxmTexReduire(g, max){
  if (!max || !g || g.rxmTex === max) return;
  g.rxmTex = max;
  const vus = new Set();
  g.scene.traverse(o => {
    if (!o.isMesh) return;
    (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
      ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap', 'aoMap'].forEach(k => {
        const t = m && m[k], im = t && t.image; if (!im || vus.has(t)) return; vus.add(t);
        const w = im.width || 0, h = im.height || 0; if (w <= max && h <= max) return;
        const k2 = max / Math.max(w, h), c = document.createElement('canvas');
        c.width = Math.max(1, Math.round(w * k2)); c.height = Math.max(1, Math.round(h * k2));
        c.getContext('2d').drawImage(im, 0, 0, c.width, c.height);
        if (typeof im.close === 'function') im.close();
        t.image = c; t.needsUpdate = true;
      });
    });
  });
}
function rxmCharger(nom){
  if (RXM.demande[nom] || RXM.casse[nom] || !rxmModule()) return;
  RXM.demande[nom] = true; RXM.demandes++;
  const gen = RXM.gen;
  modele(nom).then(g => {
    if (gen !== RXM.gen) return;
    if (!g){
      const e = typeof MDL === 'object' && MDL.cache && MDL.cache.get(nom);
      if (e && e.casse) RXM.casse[nom] = true; // l'erreur est déjà notée par le module : on ne réessaie pas
      RXM.demande[nom] = false; return;
    }
    try { rxmTexReduire(g, rxmNivR().tex); } catch (e) { errNote(e); }
    RXM.pret[nom] = true;
  }).catch(e => { errNote(e); RXM.casse[nom] = true; });
}
// Types voulus pour la rue : la file de la rue (plan.queue), les monstres présents, le Titan roi de la dernière rue
function rxmVoulus(){
  const V = RXM.voulus; Object.keys(V).forEach(k => { V[k] = false; });
  const q = typeof plan === 'object' && plan && Array.isArray(plan.queue) ? plan.queue : [];
  for (let i = 0; i < q.length; i++) if (RXM_GENRES[q[i]]) V[q[i]] = true;
  for (let i = 0; i < zombies.length; i++) if (RXM_GENRES[zombies[i].type]) V[zombies[i].type] = true;
  if (typeof MECH_FIN === 'object' && MECH.street >= MECH_FIN.rues) V.titan = true;
  Object.keys(V).forEach(t => { if (V[t] && rxmGenreOn(RXM_GENRES[t], t)) rxmCharger(rxmGlbDe(t)); });
}

/* ---------- Clones : demandés au module, gardés dans une petite réserve ---------- */
function rxmDemander(type){
  const nom = rxmGlbDe(type), gen = RXM.gen;
  RXM.attente[type] = (RXM.attente[type] || 0) + 1;
  mdlClone(nom, { materiaux:'propres', auto:false, garde:rxmGarde }).then(h => {
    RXM.attente[type] = Math.max(0, (RXM.attente[type] || 0) - 1);
    if (!h) return;
    if (gen !== RXM.gen || !rxmGarde()){ h.liberer(); return; }
    try { (RXM.reserve[type] || (RXM.reserve[type] = [])).push(rxmEmballer(type, h)); }
    catch (e) { errNote(e); h.liberer(); RXM.casse[nom] = true; }
  }, e => { RXM.attente[type] = Math.max(0, (RXM.attente[type] || 0) - 1); errNote(e); });
}
function rxmEmballer(type, h){
  return mdlCalme(() => {
    const o = { type, h, r:h.objet, mixer:h.melangeur, mats:{}, flash:[], meshes:[], act:{}, cur:null, z:null, vide:[], inst:null,
      lueurs:undefined, aLueurs:false, mort:false, crache:0, vu:false, cadavre:false, finT:0, zInit:null };
    o.r.userData.keep = true; o.r.userData.rxm = type; o.r.name = 'rxm:' + type;
    o.r.traverse(m => {
      if (!m.isMesh) return;
      o.meshes.push(m);
      (Array.isArray(m.material) ? m.material : [m.material]).forEach(x => {
        if (!x) return;
        x.userData.keep = true;
        if (RXM_EMIS.indexOf(x.name) >= 0){ if (!o.mats[x.name]) o.mats[x.name] = x; }
        else if (x.emissive && o.flash.indexOf(x) < 0){ o.flash.push(x); x.userData.rxmE = x.emissive.getHex(); }
      });
    });
    const pe = RXM_REGL.peau[type]; o.peau = pe ? new THREE.Color(pe[0]) : null;
    if (o.mixer) (h.gltf.animations || []).forEach(c => { o.act[c.name] = o.mixer.clipAction(c); });
    rxmOmbres(o);
    RXM.crees++;
    return o;
  });
}
function rxmOmbres(o){ const om = rxmNivR().ombre; for (let i = 0; i < o.meshes.length; i++){ o.meshes[i].castShadow = om; o.meshes[i].receiveShadow = true; } }
const rxmVivant = o => o && o.h && !o.h.libre;
function rxmPrendre(type){
  const R = RXM.reserve[type];
  while (R && R.length){ const o = R.pop(); if (rxmVivant(o)) return o; }
  return null;
}
function rxmRendre(o){
  if (o.mixer) o.mixer.stopAllAction();
  o.cur = null; o.mort = false; o.crache = 0; o.z = null; o.vu = false; o.zInit = null; o.cadavre = false; o.finT = 0;
  if (o.r.parent) o.r.parent.remove(o.r);
  const R = RXM.reserve[o.type] || (RXM.reserve[o.type] = []);
  if (rxmVivant(o) && R.length < rxmNivR().reserve) R.push(o);
  else o.h.liberer();
}

/* ---------- Prendre la place des boîtes, puis les rendre ---------- */
function rxmAttacher(z, o){
  o.z = z; o.inst = z.inst; z.inst = o.vide;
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
    if (o.aLueurs && z.g.userData.lueurs === null) z.g.userData.lueurs = o.lueurs;
    RXM.parZ.delete(z);
  }
  o.inst = null; o.lueurs = undefined; o.aLueurs = false;
  if (cadavre && rxmVivant(o)){
    const a = o.act.mort; o.cadavre = true; o.r.position.y = 0;
    o.finT = (a ? Math.max(0, (a.getClip().duration - a.time) / Math.max(.1, Math.abs(a.timeScale) || 1)) : 0) + RXM_REGL.cadavre;
    return;
  }
  o.cadavre = false;
  const i = RXM.actifs.indexOf(o); if (i >= 0) RXM.actifs.splice(i, 1);
  rxmRendre(o);
}
function rxmTout(){ for (let i = RXM.actifs.length - 1; i >= 0; i--) rxmDetacher(RXM.actifs[i]); }
// Tout libérer (clones, réserve) ; le module libère son cache quand plus personne ne s'en sert hors du maximum
function rxmLiberer(){
  rxmTout();
  Object.keys(RXM.reserve).forEach(t => { RXM.reserve[t].forEach(o => { o.h.liberer(); }); RXM.reserve[t].length = 0; });
  RXM.gen++; RXM.attente = {}; RXM.demande = {}; RXM.pret = {}; RXM.sale = false;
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
  else rxmJouer(o, 'charge', 'boucle', (MECH_CAM.z - z.g.position.z) > (z.mrDist || 40) ? V.approche : V.attend);
  rxmLueur(o, 'belier_bosse', bosse); rxmLueur(o, 'belier_yeux', yeux);
}
function rxmGrappin(o, z){
  const L = RXM_REGL.lueur;
  if (z.dead) rxmMort(o);
  else if (z.mr === 'saut') rxmJouer(o, 'saute', 'fixe', z.mrT / MR2_GRA.saut);
  else if (z.mr === 'accroche') rxmJouer(o, 'accroche', 'boucle', 1);
  else if (z.mr === 'chute') rxmJouer(o, 'lache', 'fixe', z.mrT / .7);
  else if (z.mr === 'sonne') rxmJouer(o, 'lache', 'fixe', 1);
  else rxmJouer(o, 'rampe', 'boucle', RXM_REGL.vit.rampe * Math.max(.5, (z.speed || 7) / 7));
  rxmLueur(o, 'grappin_yeux', z.dead ? L.yeuxGrappin * Math.max(0, 1 - z.deadT) : L.yeuxGrappin);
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
  const z = o.z, G = RXM_GENRES[o.type];
  if (o.cadavre){
    o.finT -= dt;
    if (o.finT < RXM_REGL.cadavre * .6) o.r.position.y -= dt * 1.2 * (o.r.scale.y || 1); // il s'enfonce avant de disparaître
    if (o.z) G.anim(o, o.z, RXM.t, dt);       // il finit « mort »
  } else {
    const g = z.g, T = ZTYPES[z.type];
    o.r.position.copy(g.position); o.r.rotation.set(0, g.rotation.y, 0);
    o.r.scale.setScalar((G.echelle || 1) * (T && T.scale ? (g.scale.y || T.scale) / T.scale : 1));
    o.r.visible = g.visible;                    // Grappin sur la vitre : caché comme ses boîtes
    if (G.cadavre && z.dead) o.r.position.y = 0; // le jeu fait couler le corps : le modèle, lui, finit de tomber
    // Coup reçu : la peau rougit comme les boîtes (js/07)
    const fl = z.flashT > 0 && !z.dead, pe = RXM_REGL.peau[o.type], kp = pe && o.peau ? (pe[1] + (pe[2] - pe[1]) * RXM.nuit) * (z.dead ? 0 : 1) : 0;
    for (let i = 0; i < o.flash.length; i++){
      const m = o.flash[i];
      if (fl) m.emissive.setHex(RXM_REGL.flash);
      else if (kp > 0) m.emissive.copy(o.peau).multiplyScalar(kp);
      else m.emissive.setHex(m.userData.rxmE);
    }
    G.anim(o, z, RXM.t, dt);
  }
  if (o.mixer) o.mixer.update(o.vu ? dt : 0);
  o.vu = true;
}
function rxmImage(dt){
  if (!rxmActif()){
    if (RXM.on){ RXM.on = false; rxmTout(); RXM.rue = -1; }
    if (RXM.sale && !rxmGarde()) rxmLiberer();
    return;
  }
  if (!rxmModule()) return;
  const niv = rxmNiveau();
  if (niv !== RXM.niv){ if (RXM.niv) rxmLiberer(); RXM.niv = niv; }      // autre niveau : clones refaits (ombres, réserve)
  if (!RXM.on){ RXM.on = true; RXM.voulusT = 0; }
  RXM.sale = true;
  if (MECH.street !== RXM.rue){ rxmTout(); RXM.rue = MECH.street; RXM.voulusT = 0; }
  if ((RXM.voulusT -= dt || 0) <= 0){ RXM.voulusT = 1; rxmVoulus(); }
  // monstres retirés par le jeu (mort, rue vidée), clones libérés par le module
  // Un genre « cadavre » (le Titan) garde son modèle à terre le temps de finir « mort » (js/07 retire le corps plus tôt)
  for (let i = RXM.actifs.length - 1; i >= 0; i--){
    const o = RXM.actifs[i], G = RXM_GENRES[o.type];
    if (!rxmVivant(o) || !rxmGenreOn(G, o.type)){ rxmDetacher(o); continue; }
    if (o.cadavre){ if (o.finT <= 0) rxmDetacher(o); continue; }
    if (zombies.indexOf(o.z) >= 0) continue;
    if (G.cadavre && o.mort){ rxmDetacher(o, true); continue; }
    rxmDetacher(o);
  }
  // Monstres sans modèle : un clone de la réserve, sinon on en demande un au module (il arrive à une image suivante)
  let manque = null;
  for (let i = 0; i < zombies.length; i++){
    const z = zombies[i], G = RXM_GENRES[z.type];
    if (z.dead || !G || RXM.parZ.has(z) || !rxmGenreOn(G, z.type)) continue;
    const nom = rxmGlbDe(z.type);
    if (!RXM.pret[nom]){ rxmCharger(nom); continue; }
    if (!mdlDeja(nom)){ RXM.pret[nom] = false; RXM.demande[nom] = false; continue; } // cache vidé par le module : relu
    if (!Array.isArray(z.inst) || !z.inst.length) continue; // rien de connu à cacher : il reste en boîtes
    const o = rxmPrendre(z.type);
    if (o){ try { rxmAttacher(z, o); } catch (e) { errNote(e); RXM.casse[nom] = true; } continue; }
    (manque || (manque = {}))[z.type] = (manque[z.type] || 0) + 1;
  }
  if (manque) Object.keys(manque).forEach(t => { for (let k = Math.min(3, manque[t]) - (RXM.attente[t] || 0); k > 0; k--) rxmDemander(t); });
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
window.__rxm = { RXM, RXM_REGL, RXM_GENRES, rxmActif, rxmGarde, rxmNiveau, rxmCharger, rxmVoulus, rxmImage, rxmAttacher, rxmDetacher, rxmTout, rxmLiberer, rxmJouer, rxmTexReduire };
