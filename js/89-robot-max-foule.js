'use strict';
/* ================= Robot au maximum : vrais zombies 3D dans la foule (dossier 150) ================= */
// Seulement quand styleRobotMax() est vrai (Ultra, ordi, robot ; js/57). Visuel seulement : les zombies du jeu (position,
// vitesse, vie, boîte de tir z.proxy, maillages visés z.meshes, hauteur visée aimY) ne changent pas.
// Les zombies ordinaires (marcheur, coureur, costaud) sont dessinés par les modèles GLB bâtis par script Blender
// (modeles/zombie.glb, zombie-coureur.glb, zombie-costaud.glb) en foule animée (mdlFoule, js/83-modeles-foule.js) :
// un appel de dessin par type, chaque zombie avec sa propre animation et ses habits teints.
//   Marche (ou course) calée sur la vitesse réelle du zombie ; frappe quand il attaque ; sursaut au coup reçu (et éclair
//   rouge, comme les boîtes) ; chute à la mort, accélérée pour finir avant que le jeu retire le corps (kill et les
//   récompenses ne sont pas retardés : la chute joue pendant le temps que le jeu laisse déjà au corps). Écrasé par le robot
//   (js/75) : il est tout de suite couché. Tête emportée : la foule ne sait pas cacher un os (limite connue).
// Comment l'ancien dessin est caché : comme js/86-rts-zombies-anim.js, cet écouteur Jeu.on('image') passe juste après la
// copie des poses dans les lots d'instances (zInstSync, js/07) ; il retrouve les places de chaque zombie dessiné par le modèle
// en refaisant le même parcours, et aplatit ses copies à rien. z.g.visible n'est jamais touché (les yeux qui luisent la nuit,
// js/89-robot-max-fx2, et tout ce qui le lit restent comme avant) ; rien n'est retiré de hitMeshes. Si le compte ne tombe pas
// juste une image, rien n'est aplati cette image-là. En quittant, il n'y a rien à remettre : zInstSync réécrit tout.
// Plafond ZF_REGL : au-delà, les plus lointains gardent les boîtes. Le gonflé garde son dessin : ses pustules sont des
// points faibles du jeu (userData.weak) et celles du modèle ne sont pas aux mêmes places.
// Hasard : aucun tirage dans Math.random (création par le module, sous son générateur ; teinte tirée du numéro du zombie).
// Niveaux (rmxPuiss, js/87-robot-max-puissance) : voir ZF_REGL.niv ; tout est libéré et refait en changeant de niveau.

const ZF_REGL = {
  on:true,
  // Par niveau : max = zombies dessinés par le modèle au plus (tous types), loin = distance (m) au-delà de laquelle on garde les
  // boîtes, ombres = ombres portées, types = types branchés, simple = maillage loin du modèle (794 triangles au lieu de 4 197)
  niv:{
    complet:   { max:150, loin:95, ombres:true,  simple:false, types:['walker', 'runner', 'brute'] },
    equilibre: { max:90,  loin:75, ombres:true,  simple:false, types:['walker', 'runner', 'brute'] },
    leger:     { max:40,  loin:45, ombres:false, simple:true,  types:['walker', 'runner', 'brute'] }
  },
  // Par type : modèle, maillage proche, hauteur du modèle (m), animations, vitesse du pas à la lecture 1 (m/s, échelle 1)
  types:{
    walker: { nom:'zombie',         maillage:'zombie',         haut:1.8,  marche:'marche', pas:.8,  court:'court', pasC:3,  frappe:'frappe' },
    runner: { nom:'zombie-coureur', maillage:'zombie_coureur', haut:1.681, marche:'court',  pas:3.5, court:'court', pasC:3.5, frappe:'bondit' },
    brute:  { nom:'zombie-costaud', maillage:'zombie_costaud', haut:2.56, marche:'marche', pas:.73, court:'',      pasC:0,  frappe:'frappe' }
  },
  hautJeu:2.07,          // hauteur du modèle posé pour une échelle de jeu 1 (la tête tombe dans la boîte de tête : 1,9 à 2,11)
  courtSi:2.2,           // marcheur plus rapide que ça (m/s) : il court
  lecture:[.35, 3.2],    // vitesse de lecture des pas, bornes
  fondu:.25,
  touche:{ vitesse:1.35, fondu:.06, rejoue:.18 },   // sursaut : vitesse de lecture, fondu, rejoué au plus tôt quand il en reste si peu (s)
  mort:{ fondu:.12, part:1.35, ecrase:.72 },          // chute finie en part × crowd s ; écrasé : commence à cette part de la chute
  flash:[1.9, .55, .45],  // éclair du coup (couleur d'instance, linéaire)
  tourne:6,               // vitesse à laquelle il se tourne vers le robot (1/s)
  echange:4,              // un zombie sans modèle prend la place du plus lointain s'il est plus près d'au moins tant (m)
  reessai:3               // secondes avant de refaire une foule libérée par un autre (mdlLiberer)
};
// Teintes des motifs (les matériaux à motif sont blancs, la texture fait la couleur)
const ZF_MOTIFS = { carreaux:0x8a2a20, damier:0x76746c, pois:0x2f63b8 };

const ZF = { actif:false, niv:'', gen:0, h:{}, k:{}, prom:{}, casse:{}, libereT:-1e9, t:0, frame:0,
  st:new WeakMap(), act:[], nAct:0, cnt:new Int32Array(64), slots:new Int32Array(4096), bIdx:new Map(), bLen:-1,
  decale:0, aplatis:0, dessines:0, echanges:0, temps:{ ms:0, n:0 } };
const ZF_COL = new THREE.Color(), ZF_COL2 = new THREE.Color(), ZF_BLANC = new THREE.Color(1, 1, 1), ZF_ROUGE = new THREE.Color();
const ZF_OPA = { fondu:.25, vitesse:1 };                         // options réutilisées (rien d'alloué par image)
const ZF_OPT = { fondu:.06, vitesse:1.35, boucle:false, temps:0 };
const ZF_OPM = { fondu:.12, vitesse:1, boucle:false, temps:0 };
ZF_ROUGE.setRGB(ZF_REGL.flash[0], ZF_REGL.flash[1], ZF_REGL.flash[2]);

const zfActif = () => ZF_REGL.on && typeof styleRobotMax === 'function' && !!styleRobotMax() && typeof MECH === 'object' && !!MECH.on
  && typeof mdlFoule === 'function' && typeof MDL_REGL === 'object' && MDL_REGL.on;
const zfNiveau = () => (typeof rmxPuissNiveau === 'function' && ZF_REGL.niv[rmxPuissNiveau()]) ? rmxPuissNiveau() : 'complet';
const zfR = () => ZF_REGL.niv[ZF.niv] || ZF_REGL.niv.complet;

/* ---------- Entrer, sortir ---------- */
function zfEntrer(){
  ZF.actif = true; ZF.niv = zfNiveau(); ZF.gen++;
  zfCharger();
}
function zfCharger(){
  const R = zfR(), gen = ZF.gen;
  R.types.forEach(t => {
    if (ZF.h[t] || ZF.prom[t] || ZF.casse[t]) return;
    const D = ZF_REGL.types[t]; if (!D) return;
    ZF.prom[t] = mdlFoule(D.nom, R.max, { parent:scene, anim:D.marche, maillages:[R.simple ? D.maillage + '_loin' : D.maillage], habits:true, ombres:R.ombres }).then(h => {
      if (gen !== ZF.gen || !ZF.actif){ if (h) h.liberer(); return; }   // sorti ou changé de niveau entre-temps : rien à retenir
      ZF.prom[t] = null;
      if (!h){ ZF.casse[t] = true; return; }             // fichier absent ou illisible : boîtes (errNote fait une fois par le module)
      h.objet.name = 'zf-foule:' + t;
      ZF.h[t] = h; ZF.k[t] = ZF_REGL.hautJeu / D.haut;
    }).catch(e => { if (gen === ZF.gen){ ZF.prom[t] = null; ZF.casse[t] = true; } errNote(e); });
  });
}
function zfLacher(){
  for (let i = 0; i < ZF.nAct; i++){ const st = ZF.st.get(ZF.act[i]); if (st) st.id = -1; ZF.act[i] = null; }
  ZF.nAct = 0;
}
function zfQuitter(){
  zfLacher();
  Object.keys(ZF.h).forEach(t => { try { ZF.h[t].liberer(); } catch (e) { errNote(e); } });
  ZF.h = {}; ZF.k = {}; ZF.prom = {}; ZF.casse = {};
  ZF.actif = false; ZF.niv = ''; ZF.gen++;
}

/* ---------- Teinte : couleurs de la tenue du jeu, nuance du numéro, hasard à part ---------- */
function zfHex(m){
  if (!m || typeof ZMATS === 'undefined') return 0x5b3a2e;
  for (const [k, v] of ZMATS){
    if (v !== m) continue;
    if (typeof k === 'number') return k;
    const nom = String(k).replace('motif:', ''); return ZF_MOTIFS[nom] != null ? ZF_MOTIFS[nom] : 0x6a6a5a;
  }
  return 0x5b3a2e;
}
let zfGr = 150;
const zfHasard = () => { zfGr = zfGr * 16807 % 2147483647; return (zfGr - 1) / 2147483646; };
function zfTeindre(h, id, z){
  const T = typeof zTeinte === 'function' ? zTeinte(z.uid || 0) : { hk:1, hs:0 };
  const M = z.mats || [];
  zfGr = 1 + ((z.uid || 0) * 2654435761 % 2147483646);   // hasard à part, tiré du numéro : même zombie, même teinte
  const nuance = c => {
    const gr = (c.r + c.g + c.b) / 3 * .8, k = T.hk * (.85 + zfHasard() * .3), s = T.hs;
    c.setRGB((c.r + (gr - c.r) * s) * k * (.92 + zfHasard() * .16), (c.g + (gr - c.g) * s) * k * (.92 + zfHasard() * .16), (c.b + (gr - c.b) * s) * k * (.92 + zfHasard() * .16));
    return c;
  };
  ZF_COL.set(zfHex(M[1])); ZF_COL2.set(zfHex(M[2]));
  h.habits(id, nuance(ZF_COL), nuance(ZF_COL2));
}

/* ---------- Prendre et lâcher un zombie ---------- */
function zfPrendre(z, st, t){
  const h = ZF.h[t]; if (!h) return false;
  const id = h.ajouter(); if (id < 0) return false;
  st.id = id; st.h = h; st.t = t; st.gen = ZF.gen; st.mort = false; st.hp = z.hp; st.toucheT = 0; st.anim = ''; st.flash = false;
  st.yaw = z.g.rotation.y || 0;
  zfTeindre(h, id, z);
  ZF.act[ZF.nAct++] = z;
  return true;
}
function zfRendre(i){
  const z = ZF.act[i], st = z ? ZF.st.get(z) : null;
  if (st && st.id >= 0 && st.h && !st.h.libre) st.h.retirer(st.id);
  if (st) st.id = -1;
  ZF.act[i] = ZF.act[--ZF.nAct]; ZF.act[ZF.nAct] = null;
}
const zfType = z => (ZF.h[z.type] && zfR().types.indexOf(z.type) >= 0) ? z.type : '';

/* ---------- Chaque image ---------- */
function zfImage(dt){
  if (!zfActif()){ if (ZF.actif) zfQuitter(); return; }
  if (!ZF.actif) zfEntrer();
  else if (ZF.niv !== zfNiveau()){ zfQuitter(); zfEntrer(); }
  const t0 = performance.now();
  ZF.t += dt || 0; ZF.frame = (ZF.frame + 1) | 0;
  // Foule libérée par quelqu'un d'autre (mdlLiberer) : on lâche ses zombies et on la refait un peu plus tard
  let perdue = false;
  Object.keys(ZF.h).forEach(t => { if (ZF.h[t].libre){ delete ZF.h[t]; perdue = true; } });
  if (perdue){ zfLacher(); ZF.gen++; ZF.libereT = ZF.t; }
  if (ZF.t - ZF.libereT > ZF_REGL.reessai) zfCharger();
  if (!Object.keys(ZF.h).length){ ZF.dessines = 0; return; }
  zfSuivre(dt || 0);
  zfAplatir();
  const ms = performance.now() - t0; ZF.temps.ms += ms; ZF.temps.n++;
}

// Choisir qui est dessiné par le modèle, le poser, l'animer
function zfSuivre(dt){
  const R = zfR(), F = ZF.frame, cx = camera.position.x, cz = camera.position.z, L2 = R.loin * R.loin;
  let candZ = null, candD = 1e18;
  for (let i = 0; i < zombies.length; i++){
    const z = zombies[i];
    if (!z.inst || !z.g || !z.g.visible) continue;
    let st = ZF.st.get(z);
    if (st && st.id >= 0 && st.gen === ZF.gen){ st.vu = F; continue; }
    const t = z.dead ? '' : zfType(z); if (!t) continue;
    const p = z.g.position, d2 = (p.x - cx) * (p.x - cx) + (p.z - cz) * (p.z - cz); if (d2 > L2) continue;
    if (!st){ st = { id:-1, h:null, t:'', gen:0, vu:0, mort:false, hp:0, toucheT:0, anim:'', flash:false, yaw:0, d2:0 }; ZF.st.set(z, st); }
    if (ZF.nAct < R.max){ if (zfPrendre(z, st, t)) st.vu = F; }
    else if (d2 < candD){ candD = d2; candZ = z; }
  }
  // Plein : le plus proche sans modèle prend la place du plus lointain vivant (une fois par image au plus)
  const PR = typeof MECH === 'object' ? MECH.x : cx, MZ = typeof MECH_CAM === 'object' ? MECH_CAM.z : cz;
  let loinI = -1, loinD = -1;
  for (let i = ZF.nAct - 1; i >= 0; i--){
    const z = ZF.act[i], st = ZF.st.get(z);
    if (!st || st.vu !== F || !st.h || st.h.libre){ zfRendre(i); continue; }   // parti (corps retiré par disposeZombie, caché par le jeu)
    const p = z.g.position;
    st.d2 = (p.x - cx) * (p.x - cx) + (p.z - cz) * (p.z - cz);
    if (!z.dead && st.d2 > loinD){ loinD = st.d2; loinI = i; }
  }
  if (candZ && loinI >= 0){
    const e = Math.sqrt(loinD) - Math.sqrt(candD);
    if (e > ZF_REGL.echange || loinD > L2){ zfRendre(loinI); ZF.echanges++; const st = ZF.st.get(candZ), t = zfType(candZ); if (st && t && zfPrendre(candZ, st, t)) st.vu = F; }
  }
  // Poser et animer
  for (let i = 0; i < ZF.nAct; i++){
    const z = ZF.act[i], st = ZF.st.get(z), h = st.h, D = ZF_REGL.types[st.t], p = z.g.position;
    const s = ZF.k[st.t] * (z.g.scale.y || 1);
    // Face au robot (lissé) ; mort : il garde sa direction
    if (!z.dead){
      const a = Math.atan2(PR - p.x, MZ - p.z);   // devant le robot : vers +z ; passé derrière (z.mechBack) : vers -z
      let da = a - st.yaw; da -= Math.round(da / 6.283185) * 6.283185;
      st.yaw += da * Math.min(1, dt * ZF_REGL.tourne);
    }
    h.poser(st.id, p.x, p.y, p.z, st.yaw, s);
    zfAnimer(z, st, h, D, s, dt);
  }
  ZF.dessines = ZF.nAct;
}
function zfAnimer(z, st, h, D, s, dt){
  const id = st.id;
  if (z.dead){
    if (!st.mort){
      st.mort = true;
      const crowd = zombies.length > 150 ? .3 : zombies.length > 45 ? .45 : 1;     // même règle que updateZombies (js/07)
      const dur = h.cuite.info.mort ? h.cuite.info.mort.duree : 1.5;
      const ecrase = typeof RCH === 'object' && z.rcT != null && RCH.t - z.rcT < .25;
      ZF_OPM.vitesse = Math.max(1, dur / (ZF_REGL.mort.part * crowd));
      ZF_OPM.temps = ecrase ? dur * ZF_REGL.mort.ecrase : 0; ZF_OPM.fondu = ecrase ? .05 : ZF_REGL.mort.fondu;
      h.anim(id, 'mort', ZF_OPM); st.anim = 'mort';
    }
    if (st.flash){ st.flash = false; h.teinter(id, ZF_BLANC); }
    return;
  }
  // Coup reçu : sursaut (rejoué si le précédent est presque fini) et éclair rouge tant que le jeu fait clignoter les boîtes
  if (z.hp < st.hp - 1e-6 && st.toucheT < ZF_REGL.touche.rejoue){
    const ci = h.cuite.info.touche;
    if (ci){ ZF_OPT.vitesse = ZF_REGL.touche.vitesse; ZF_OPT.fondu = ZF_REGL.touche.fondu; h.anim(id, 'touche', ZF_OPT); st.anim = 'touche'; st.toucheT = ci.duree / ZF_REGL.touche.vitesse - ZF_REGL.fondu * .5; }
  }
  st.hp = z.hp;
  const fl = z.flashT > 0;
  if (fl !== st.flash){ st.flash = fl; h.teinter(id, fl ? ZF_ROUGE : ZF_BLANC); }
  if (st.toucheT > 0){ st.toucheT -= dt; return; }
  let nom, v;
  if (z.st === 'attack'){ nom = D.frappe; v = 1; }
  else {
    const court = D.court && z.speed > ZF_REGL.courtSi && D.marche !== D.court;
    nom = court ? D.court : D.marche;
    v = (z.speed || 1) / ((court ? D.pasC : D.pas) * s);
    v = Math.min(ZF_REGL.lecture[1], Math.max(ZF_REGL.lecture[0], v));
  }
  ZF_OPA.fondu = ZF_REGL.fondu; ZF_OPA.vitesse = v;
  h.anim(id, nom, ZF_OPA); st.anim = nom;
}

// Aplatir les copies des boîtes des zombies dessinés par le modèle (places retrouvées comme zInstSync les a remplies)
function zfAplatir(){
  const L = zbList, Z = zombies;
  if (ZF.bLen !== L.length){ ZF.bIdx.clear(); for (let i = 0; i < L.length; i++) ZF.bIdx.set(L[i], i); ZF.bLen = L.length; }
  if (ZF.cnt.length < L.length) ZF.cnt = new Int32Array(L.length * 2);
  const cnt = ZF.cnt, bI = ZF.bIdx; cnt.fill(0, 0, L.length);
  let c = 0;
  for (let i = 0; i < Z.length; i++){
    const z = Z[i], I = z.inst; if (!I || !z.g.visible) continue;
    const far = !!z._rel, st = ZF.st.get(z), moi = !!st && st.id >= 0 && st.gen === ZF.gen;
    if (moi){
      if (c + I.length > ZF.slots.length){ const s = new Int32Array(ZF.slots.length * 2); s.set(ZF.slots); ZF.slots = s; }
      st.s0 = c;
    }
    for (let k = 0; k < I.length; k++){
      const e = I[k]; if (!e.m.visible || (far && e.small)){ if (moi) ZF.slots[c++] = -1; continue; }
      const b = bI.get(e.b); if (b === undefined){ ZF.decale++; return; }
      if (moi){ ZF.slots[c++] = b * 1048576 + cnt[b]; }
      cnt[b]++;
    }
  }
  for (let i = 0; i < L.length; i++) if (cnt[i] !== L[i].n){ ZF.decale++; return; }   // le compte ne tombe pas juste : rien cette image
  let n = 0;
  for (let j = 0; j < ZF.nAct; j++){
    const z = ZF.act[j], st = ZF.st.get(z), I = z.inst; if (!I || !z.g.visible) continue;
    for (let k = 0; k < I.length; k++){
      const v = ZF.slots[st.s0 + k]; if (v < 0) continue;
      const b = (v / 1048576) | 0, sl = v - b * 1048576, im = L[b].im;
      im.instanceMatrix.array.fill(0, sl * 16, sl * 16 + 16); n++;
    }
  }
  ZF.aplatis = n;
}

Jeu.on('image', dt => { try { zfImage(dt); } catch (e) { errNote(e); } });

// Accès pour les tests et les mesures
window.__zf = { ZF, ZF_REGL, zfActif, zfImage, zfQuitter, zfNiveau };
