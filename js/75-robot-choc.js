'use strict';
/* ================= Dossier 145 : le robot percute et écrase, au prix de son blindage ; le décor casse sous les tirs ================= */
// Demande de Martin (2026-12-16) : « Même les voitures et les caisses etc., même les zombies en fait, faudrait être capable de faire du
// dégât au coût de l'armure du robot. » Puis : « Faudrait aussi être capable de détruire ces mêmes éléments-là avec les armes, juste
// avec des dégâts différents d'une arme à l'autre. Genre la mitraillette prend plus de temps que les rockets. »
// Changement de jeu : vaut dans tous les styles graphiques, au cell comme à l'ordi (rien ne dépend de styleRobotMax()).
//
// Règles (chiffres dans RC_REGL) :
//   1. Zombies ordinaires : quand le robot marche (plus de zone.vitesse m/s), ceux qui sont dans la zone devant ses pieds (dans le
//      sens où il marche) sont écrasés : ecrasePV « points de vie de base » de dégâts (tue d'un coup tout zombie dont la vie de base
//      est d'au plus 200 : marcheur, coureur, rampant, araignée, cracheur, gonflé, bouclier ; costaud et rôdeur : deux pas). Mort par
//      damage() et kill() (récompense, compteur, Jeu.emit('tue')). Coût : coutZombie × les dégâts d'un coup de ce zombie. La cible
//      de départ (2,3 coups, ce que le zombie fait en 2 à 3 s) punissait le joueur qui avance en tirant : le robot pousse devant lui
//      ceux qui le frappent de face (mechTread), ils sont donc sous ses pieds dès qu'il marche, alors qu'abattus ils meurent souvent
//      avant leur premier coup (banc : 5,1 rues sans les chocs, 2,8 avec). Gardé : 0,35 coup (docs/robot.md, dossier 145).
//      À l'arrêt, rien. Au plus jetons.max d'un coup, un jeton revient toutes les jetons.recharge s.
//   2. Monstres à parade, boss, Titan, abomination, colosse : jamais écrasés. Les percuter en marchant : lourd.deg de leur vie, coût
//      lourd.cout × leurs dégâts, le robot recule de lourd.recul m et ne peut plus avancer pendant lourd.bloque s. Leurs états (z.mr)
//      ne sont pas touchés.
//   3. Autos de la rue (userData.auto, js/03-scene.js) : marcher dessus les écrase (carcasse aplatie) ou les projette de côté si on
//      les prend par le flanc (elles blessent les zombies qu'elles touchent). Coût auto.cout du blindage maximum, auto.coutFeu pour
//      une auto en feu, presque rien pour une carcasse. Les autos du boss (bossCars, js/19-boss.js) ne sont pas concernées.
//   4. Caisses : cassent sans coût. Barils : explosent par rueBarrelBlow (js/23-rue.js, même fonction, mêmes dégâts aux zombies),
//      l'explosion blesse le robot à moins de baril.portee m. Placés à chaque rue avec un hasard à part (ni Math.random, ni simulateur dérangé).
//   5. Tirs du robot sur le décor : autos et caisses ont des points de vie (×MECH.pow, la force des armes de la rue : les temps ne
//      changent pas d'une rue à l'autre). Dégâts : ceux de l'arme du robot (wDmg × MECH.pow × k de MECH_W × amélioration), fois un
//      multiplicateur par famille (famille). Balles, laser, canon, arc : la balle abîme et continue (userData.traverse, js/08-tir.js) :
//      un zombie devant l'auto reste touché en premier, et une auto ne cache jamais un zombie. Roquettes et grenades : explosion
//      (Jeu.emit('explosion') de js/39-robot.js). Lance-flammes : son débit dans son cône. Auto abîmée sous auto.abimee de sa vie
//      (fume, s'affaisse), détruite à 0 : le réservoir explose (blesse les zombies autour, et le robot s'il est collé), carcasse.
//   6. Retour : secousse (réglage « Secousses »), vibration, son de choc et de tôle, barre de blindage qui clignote, chiffre perdu.
// Crochets : Jeu.on('robotPas') (émis à la fin de mechStep, js/39) et Jeu.on('explosion') ; pas de réaffectation.
// Sauvegarde : rien de neuf.

const RC_REGL = {
  on: true,
  zone: { avant: 5.2, arriere: .5, demi: 2.4, vitesse: 1.2 }, // emprise au sol devant les pieds (m), vitesse minimale (m/s)
  jetons: { max: 3, recharge: .25 },                       // écrasés d'un coup au plus, un de plus toutes les 0,25 s
  ecrasePV: 200,                                           // dégâts d'écrasement, en vie de base (ZTYPES[type].hp)
  coutZombie: .35,                                         // blindage perdu = 0,35 × z.dmg (un tiers d'un coup du zombie)
  revoir: .5,                                              // un même zombie n'est pas écrasé deux fois en moins de 0,5 s
  lourd: { deg: .05, cout: 2, bloque: .7, recul: 1.2, cd: 1.2, avant: 3.6 },
  auto: { pv: 2200, pvBrulee: .5, demiX: 1.05, demiZ: 2.2, haut: 1.6, rayon: 2, devant: 1, cout: .04, coutFeu: .08, coutCarcasse: .005,
          projEcart: 1.1, projV: 9, projFrein: 14, projR: 1.9, projPV: 200, abimee: .5, explR: 5.5, explPV: 300, explRobot: .05 },
  caisse: { n: 5, pv: 150 },
  baril: { n: 3, contact: .03, portee: 3.5 },              // explosion à moins de 3,5 m du robot : part du blindage maximum (moins de loin)
  famille: { balle: 1, explosif: 3, feu: 1.5, rayon: 1, arc: .5 },
  armes: { minigun: 'balle', flamer: 'feu', laser: 'rayon', rocket: 'explosif', gl: 'explosif', arc: 'arc', railgun: 'rayon' },
  retour: { secousse: .3, vib: 30, son: .07, chiffre: .6 }
};
// Jamais écrasés (règle 2)
const RC_LOURDS = { belier: 1, grappin: 1, mortier: 1, titan: 1, broodmother: 1, behemoth: 1, boss: 1, abomination: 1, colossus: 1 };
const RCH = { monde: null, rue: -1, autos: [], caisses: [], barils: [], jetons: 3, px: -1e9, pd: 0, bloqueT: 0, sonT: 0, perte: 0, perteT: 0, t: 0,
  stats: { ecrases: 0, lourds: 0, autos: 0, caisses: 0, barils: 0, cout: 0, parQuoi: {}, tirsAutos: 0, autosDetruites: 0 } };
const rcRoot = new THREE.Group(); rcRoot.visible = false; scene.add(rcRoot);
const rcV = new THREE.Vector3(), rcV2 = new THREE.Vector3(), rcO = new THREE.Vector3(), rcD = new THREE.Vector3();

/* ---------- Hasard à part (placement des barils et des caisses) ---------- */
let rcG = 1;
const rcH = () => { rcG = rcG * 16807 % 2147483647; return (rcG - 1) / 2147483646; };
const rcHr = (a, b) => a + (b - a) * rcH();

/* ---------- Cibles des tirs : boîte orientée, sans matrice (le décor défile, le simulateur ne dessine pas) ---------- */
// o.rc = { cx, cy, cz, hx, hy, hz, rot } en coordonnées de la scène, tenu à jour par rcBoite
function rcRaycast(raycaster, out){
  const b = this.userData.boite; if (!b || !this.userData.vivant) return;
  const r = raycaster.ray, c = Math.cos(b.rot), s = Math.sin(b.rot);
  const ox = r.origin.x - b.cx, oy = r.origin.y - b.cy, oz = r.origin.z - b.cz;
  const lo = [ox * c - oz * s, oy, ox * s + oz * c], ld = [r.direction.x * c - r.direction.z * s, r.direction.y, r.direction.x * s + r.direction.z * c], h = [b.hx, b.hy, b.hz];
  let t0 = -1e9, t1 = 1e9;
  for (let i = 0; i < 3; i++){
    if (Math.abs(ld[i]) < 1e-9){ if (Math.abs(lo[i]) > h[i]) return; continue; }
    let a = (-h[i] - lo[i]) / ld[i], e = (h[i] - lo[i]) / ld[i]; if (a > e){ const q = a; a = e; e = q; }
    if (a > t0) t0 = a; if (e < t1) t1 = e; if (t0 > t1) return;
  }
  const t = t0 >= 0 ? t0 : t1;
  if (t < raycaster.near || t > raycaster.far) return;
  out.push({ distance: t, point: r.origin.clone().addScaledVector(r.direction, t), object: this });
}
function rcCible(obj){
  const p = new THREE.Object3D(); p.raycast = rcRaycast;
  p.userData.traverse = true; p.userData.vivant = true; p.userData.boite = { cx: 0, cy: 0, cz: 0, hx: 1, hy: 1, hz: 1, rot: 0 }; p.userData.rcObj = obj;
  p.userData.onHit = (pt, dmg) => { try { rcTir(obj, dmg); } catch (e) { errNote(e); } };
  return p;
}
const rcHitOn = p => { if (hitMeshes.indexOf(p) < 0) hitMeshes.push(p); };
const rcHitOff = p => { if (!p) return; p.userData.vivant = false; const i = hitMeshes.indexOf(p); if (i >= 0) hitMeshes.splice(i, 1); };

/* ---------- Barils et caisses du robot : réserve faite une fois (géométries et matériaux de js/23-rue.js) ---------- */
(function rcBuild(){
  for (let i = 0; i < 6; i++){
    const g = new THREE.Group(); g.visible = false; rcRoot.add(g);
    ruePart(g, RUEG.cyl, RUEM.barrel, 1, 1, 1, 0, .575, 0);
    ruePart(g, RUEG.band, RUEM.band, 1, 1, 1, 0, .3, 0); ruePart(g, RUEG.band, RUEM.band, 1, 1, 1, 0, .85, 0);
    ruePart(g, RUEG.box, RUEM.lid, .5, .04, .22, 0, 1.16, 0);
    const b = { sorte: 'baril', g, live: false, fuse: -1, byPlayer: false, x: 0, z: 0, lx: 0, lz: 0 };
    b.body = rcCible(b); RCH.barils.push(b);       // b.body : ce que rueBarrelBlow retire des cibles
  }
  for (let i = 0; i < 10; i++){
    const g = new THREE.Group(); g.visible = false; rcRoot.add(g);
    ruePart(g, RUEG.box, RUEM.crate, 1.1, 1.1, 1.1, 0, .55, 0);
    ruePart(g, RUEG.box, RUEM.crateEdge, 1.16, .14, 1.16, 0, .95, 0); ruePart(g, RUEG.box, RUEM.crateEdge, 1.16, .14, 1.16, 0, .15, 0);
    const c = { sorte: 'caisse', g, live: false, lx: 0, ly: 0, lz: 0, pv: 0, pvMax: 0 };
    c.px = rcCible(c); RCH.caisses.push(c);
  }
})();
const rcZ = () => (world ? world.position.z : 0);      // les objets du robot suivent la rue qui défile

/* ---------- Dessin en instances (dossier 146) : 5 appels au lieu de 27 ---------- */
// Les groupes restent la vérité du jeu (position, rotation, visible) ; leurs morceaux ne sont plus dessinés un par un mais
// par lots (corps, cerclages et couvercles des barils, caisses, rebords), recopiés à chaque image. Visuel seulement, dans tous
// les styles : rien ne change pour les tirs (cibles à part, rcCible), le placement ni le hasard (objets créés avec un hasard à part).
const RC_LOTS = (function(){
  const lots = [], parLot = new Map();
  let gr = 3571; const R = Math.random; Math.random = () => { gr = gr * 16807 % 2147483647; return (gr - 1) / 2147483646; };
  try {
    RCH.barils.concat(RCH.caisses).forEach(o => o.g.children.forEach(m => {
      if (!m.isMesh) return;
      const k = m.geometry.id + ':' + m.material.id; let L = parLot.get(k);
      if (!L){ L = { geo: m.geometry, mat: m.material, parts: [], im: null }; parLot.set(k, L); lots.push(L); }
      m.updateMatrix(); L.parts.push([o, m]); m.visible = false;
    }));
    lots.forEach(L => { const im = new THREE.InstancedMesh(L.geo, L.mat, L.parts.length); im.count = 0; im.visible = false; im.frustumCulled = false; L.im = im; rcRoot.add(im); });
  } finally { Math.random = R; }
  return lots;
})();
const rcLotM = new THREE.Matrix4();
function rcLotsMaj(){
  for (const L of RC_LOTS){
    let n = 0;
    for (const [o, m] of L.parts){
      if (!o.g.visible) continue;
      o.g.updateMatrix(); rcLotM.multiplyMatrices(o.g.matrix, m.matrix); L.im.setMatrixAt(n++, rcLotM);
    }
    L.im.count = n; L.im.visible = n > 0;
    if (n) L.im.instanceMatrix.needsUpdate = true;
  }
}

/* ---------- Une rue : autos du décor, barils et caisses ---------- */
function rcVider(){
  RCH.autos.forEach(a => rcHitOff(a.px)); RCH.autos.length = 0;
  RCH.barils.forEach(b => { b.live = false; b.fuse = -1; b.g.visible = false; rcHitOff(b.body); });
  RCH.caisses.forEach(c => { c.live = false; c.g.visible = false; rcHitOff(c.px); });
  RCH.monde = null; rcRoot.visible = false; RCH.bloqueT = 0; RCH.px = -1e9;
}
function rcRue(){
  rcVider(); if (!world) return;
  RCH.monde = world; RCH.rue = MECH.street; rcRoot.visible = true;
  const pow = MECH.pow || 1, A = RC_REGL.auto;
  world.traverse(o => {
    if (!o.userData || !o.userData.auto || !o.isGroup) return;
    if (Math.abs(o.position.x) > 13.5) return;                 // autos de la barricade du toit, sur les trottoirs : hors d'atteinte
    const burnt = !!o.userData.auto.burnt, pvMax = A.pv * pow * (burnt ? A.pvBrulee : 1);
    const a = { sorte: 'auto', g: o, burnt, pv: pvMax, pvMax, etat: 'intacte', vx: 0, spin: 0, fumT: 0, fumeur: 0, touches: null, carcassePayee: false, sy: o.scale.y };
    a.px = rcCible(a); a.px.userData.boite.hy = A.haut / 2; RCH.autos.push(a); rcHitOn(a.px);
  });
  // Barils et caisses : hasard à part, même placement à chaque fois pour une rue et un tour donnés
  rcG = 1 + ((MECH.street * 7919 + (MECH.tour || 1) * 104729) % 2147483000);
  const pris = RCH.autos.map(a => [a.g.position.x, a.g.position.z, 4.5]);
  ((curLoc && curLoc.fires) || []).forEach(f => pris.push([f[0], f[2], 3]));
  const libre = (x, z, r) => pris.every(p => (p[0] - x) * (p[0] - x) + (p[1] - z) * (p[1] - z) > (p[2] + r) * (p[2] + r));
  const poser = (x, z, r) => { pris.push([x, z, r]); };
  let n = 0;
  for (let k = 0; k < 60 && n < RC_REGL.baril.n; k++){
    const x = rcHr(-8.5, 8.5), z = rcHr(-28, -128); if (!libre(x, z, 2.5)) continue;
    const b = RCH.barils[n++]; poser(x, z, 2.5);
    b.live = true; b.fuse = -1; b.byPlayer = false; b.lx = x; b.lz = z; b.g.position.set(x, 0, z); b.g.rotation.y = rcHr(0, 6.28); b.g.visible = true;
    b.body.userData.vivant = true; const B = b.body.userData.boite; B.hx = B.hz = .44; B.hy = .6; B.rot = 0; rcHitOn(b.body);
  }
  n = 0;
  for (let k = 0; k < 60 && n < RC_REGL.caisse.n; k++){
    const x = rcHr(-8.5, 8.5), z = rcHr(-22, -130); if (!libre(x, z, 2)) continue;
    poser(x, z, 2);
    const tas = Math.min(RC_REGL.caisse.n - n, 1 + Math.floor(rcH() * 3));   // un tas de 1 à 3 caisses
    for (let i = 0; i < tas; i++){
      const c = RCH.caisses[n++], dx = i === 1 ? 1.2 : 0, up = i === 2 ? 1.1 : 0;
      c.live = true; c.lx = x + dx; c.lz = z + (i === 2 ? .3 : 0); c.ly = up; c.pvMax = c.pv = RC_REGL.caisse.pv * pow;
      c.g.position.set(c.lx, up, c.lz); c.g.rotation.y = rcHr(-.4, .4); c.g.visible = true;
      c.px.userData.vivant = true; const B = c.px.userData.boite; B.hx = B.hz = .58; B.hy = .58; B.rot = c.g.rotation.y; rcHitOn(c.px);
    }
  }
}
// Boîtes de tir en coordonnées de la scène, et retour dans hitMeshes (clearZombies le vide à chaque rue)
function rcBoites(){
  const wz = rcZ(); rcRoot.position.z = wz;
  let manque = false;
  for (const a of RCH.autos){
    if (!a.px.userData.vivant) continue;
    const B = a.px.userData.boite, A = RC_REGL.auto;
    B.cx = a.g.position.x; B.cz = a.g.position.z + wz; B.cy = B.hy * a.g.scale.y; B.hx = A.demiX; B.hz = A.demiZ; B.rot = a.g.rotation.y;
    if (!manque && hitMeshes.indexOf(a.px) < 0) manque = true;
  }
  for (const b of RCH.barils){ if (!b.live) continue; const B = b.body.userData.boite; b.x = b.lx; b.z = b.lz + wz; B.cx = b.x; B.cz = b.z; B.cy = .6; if (!manque && hitMeshes.indexOf(b.body) < 0) manque = true; }
  for (const c of RCH.caisses){ if (!c.live) continue; const B = c.px.userData.boite; B.cx = c.lx; B.cz = c.lz + wz; B.cy = c.ly + .55; if (!manque && hitMeshes.indexOf(c.px) < 0) manque = true; }
  if (manque){
    RCH.autos.forEach(a => { if (a.px.userData.vivant) rcHitOn(a.px); });
    RCH.barils.forEach(b => { if (b.live) rcHitOn(b.body); });
    RCH.caisses.forEach(c => { if (c.live) rcHitOn(c.px); });
  }
}

/* ---------- Dégâts : ceux des armes du robot (MECH_W, js/39-robot.js) ---------- */
// Force du robot pour une arme : la même que celle que js/39 donne aux dégâts des zombies
function rcFacteur(id){
  const W = MECH_W[id]; if (!W) return MECH.pow || 1;
  return (MECH.pow || 1) * (W.k || 1) * (1 + .12 * mUp(W.side === 'R' ? 'rdmg' : 'mdmg'));
}
const rcFamille = id => RC_REGL.famille[RC_REGL.armes[id] || 'balle'] || 1;
// Dégâts d'un tir du robot sur un objet (amt : dégâts de l'arme du toit, wDmg)
function rcTir(o, amt){
  if (!RC_REGL.on || !MECH.on || state !== 'mech') return;
  const id = S && S.cur; rcAbime(o, amt * rcFacteur(id) * rcFamille(id), true);
}
function rcAbime(o, d, tir){
  if (!(d > 0)) return;
  if (o.sorte === 'baril'){ rcBarilSaute(o, true); return; }
  if (o.sorte === 'caisse'){ if (!o.live) return; o.pv -= d; if (o.pv <= 0) rcCaisseCasse(o, false); return; }
  if (o.etat !== 'intacte' && o.etat !== 'abimee') return;
  if (tir) RCH.stats.tirsAutos++;
  o.pv -= d;
  if (o.pv <= 0){ rcAutoExplose(o); return; }
  if (o.etat === 'intacte' && o.pv < o.pvMax * RC_REGL.auto.abimee){
    o.etat = 'abimee'; o.fumeur = 1;
    o.g.rotation.z += .05; o.g.scale.y = o.sy * .9;                  // s'affaisse sur ses roues
    const cab = o.g.children[1]; if (cab && cab.isMesh){ cab.scale.y *= .75; cab.position.y -= .08; } // vitres parties, toit enfoncé
    rcAutoPos(o, rcV); burst(rcV.setY(1.3), PMATS.ember ? 'ember' : 'dust', 6, 3);
  }
}
// Centre d'une auto dans la scène
const rcAutoPos = (a, out) => out.set(a.g.position.x, .8, a.g.position.z + rcZ());
// Distance (au sol) d'un point à la boîte d'une auto
function rcDistAuto(a, x, z){
  const A = RC_REGL.auto, c = Math.cos(a.g.rotation.y), s = Math.sin(a.g.rotation.y);
  const ox = x - a.g.position.x, oz = z - (a.g.position.z + rcZ()), lx = ox * c - oz * s, lz = ox * s + oz * c;
  const dx = Math.max(0, Math.abs(lx) - A.demiX), dz = Math.max(0, Math.abs(lz) - A.demiZ);
  return Math.hypot(dx, dz);
}
// Blesser un zombie avec un nombre de dégâts « bruts » : js/39 multiplie tout dégât fait dans le robot par la force de son bras
// gauche, on la retire ici pour que le chiffre soit celui de RC_REGL
function rcDegats(z, amt, pt){
  if (!z || z.dead) return;
  const W = MECH_W[mW('L')], f = MECH.on && state === 'mech' ? (MECH.pow || 1) * ((W && W.k) || 1) * (1 + .12 * mUp('mdmg')) : 1;
  const s0 = MECH.src; MECH.src = null;
  try { damage(z, amt / f, false, pt || armCenter(z, rcV2)); } finally { MECH.src = s0; }
}
// Dégâts qui tuent un zombie ordinaire de vie de base ≤ pv, à la force de sa rue
const rcPV = (z, pv) => pv * (z.maxHp || z.hp || 1) / Math.max(1, (ZTYPES[z.type] || {}).hp || z.maxHp || 1);
// Souffle (explosion d'auto) : zombies, autres objets, robot
function rcSouffle(x, z0, R, pv, robotK, sauf){
  if (pv > 0) for (const z of zombies.slice()){
    if (z.dead || !z.g) continue;
    const d = Math.hypot(z.g.position.x - x, z.g.position.z - z0); if (d > R) continue;
    rcDegats(z, (RC_LOURDS[z.type] ? .05 * (z.maxHp || 0) : rcPV(z, pv)) * (1 - .5 * d / R));
  }
  RCH.barils.forEach(b => { if (b.live && b.fuse < 0 && Math.hypot(b.x - x, b.z - z0) < R){ b.fuse = .18; b.byPlayer = true; } });
  RCH.caisses.forEach(c => { if (c.live && Math.hypot(c.lx - x, c.lz + rcZ() - z0) < R) rcCaisseCasse(c, false); });
  RCH.autos.forEach(a => { if (a !== sauf && (a.etat === 'intacte' || a.etat === 'abimee')){ const d = rcDistAuto(a, x, z0); if (d < R) rcAbime(a, a.pvMax * .35 * (1 - d / R), false); } });
  if (robotK > 0 && S){
    const d = Math.hypot(MECH.x - x, MECH_CAM.z - z0);
    if (d < R) rcBlesse(robotK * S.barMax * (1 - .6 * d / R), 'explosion', 1.6);
  }
}

/* ---------- Ce qui casse ---------- */
function rcAutoExplose(a){
  a.etat = 'detruite'; a.pv = 0; a.fumeur = 1; rcHitOff(a.px); RCH.stats.autosDetruites++;
  rcAutoPos(a, rcV);
  const A = RC_REGL.auto, x = rcV.x, z = rcV.z;
  a.g.scale.y = a.sy * .45; a.g.rotation.x = .06;                    // carcasse : le réservoir a sauté
  burst(rcV.setY(1.2), 'dust', 16, 6); burst(rcV, PMATS.ember ? 'ember' : 'wood', 12, 7); burst(rcV, 'wood', 6, 5);
  shake = Math.max(shake, rcSec() * (.3 + .5 * clamp(1 - Math.hypot(MECH.x - x, MECH_CAM.z - z) / 50, 0, 1)));
  if (typeof Snd === 'object' && Snd.boom) Snd.boom(.9);
  if (typeof vibBoom === 'function') vibBoom(.8, rcV);
  rcSouffle(x, z, A.explR, A.explPV, rcDistAuto(a, MECH.x, MECH_CAM.z) < A.explR * .6 ? A.explRobot : 0, a);
}
function rcCaisseCasse(c, pied){
  if (!c.live) return;
  c.live = false; c.g.visible = false; rcHitOff(c.px); RCH.stats.caisses++;
  rcV.set(c.lx, c.ly + .5, c.lz + rcZ()); burst(rcV, 'wood', 12, pied ? 5 : 4);
  rcSon('caisse', 1);
  // Les caisses du robot sont du décor : rien dedans (les ravitaillements du toit, js/23-rue.js, réparent la barricade, pas le robot)
}
function rcBarilSaute(b, byPlayer){
  if (!b.live || typeof rueBarrelBlow !== 'function') return;
  rcBoites(); RCH.stats.barils++;
  const x = b.x, z = b.z;
  rueBarrelBlow(b, byPlayer);                                         // même fonction, mêmes dégâts aux zombies que sur le toit
  const R = RUE_CFG.barRadius;
  rcSouffle(x, z, R, 0, 0, null);                                     // le souffle prend aussi les autres objets du robot
  const d = Math.hypot(MECH.x - x, MECH_CAM.z - z);
  const P2 = RC_REGL.baril.portee;
  if (S && d < P2) rcBlesse(RC_REGL.baril.contact * S.barMax * (1 - .6 * clamp(d / P2, 0, 1)), 'baril', 2);
}

/* ---------- Le robot paie ---------- */
const rcSec = () => (typeof RS === 'object' && RS) ? (RS.on !== false ? 1 : 0) : (store.get('dt_secousses', true) !== false ? 1 : 0);
function rcBlesse(n, quoi, force){
  if (!(n > 0) || !S) return;
  S.bar = Math.max(0, S.bar - n);
  RCH.stats.cout += n; RCH.stats.parQuoi[quoi] = (RCH.stats.parQuoi[quoi] || 0) + n;
  rcRetour(n, force || 1);
}
// Barre de blindage qui clignote et chiffre discret du blindage perdu
let rcStyleFait = false;
function rcStyle(){
  if (rcStyleFait) return; rcStyleFait = true;
  const s = document.createElement('style');
  s.textContent = '#mkArmor.rc-choc .mk-bar{ box-shadow:0 0 0 2px #ffb040, 0 0 12px #ff7a2a; }'
    + '#rcPerte{ position:absolute; right:-4px; top:100%; font-size:12px; font-weight:700; color:#ffb070; text-shadow:0 1px 2px #000; opacity:0; transition:opacity .5s; pointer-events:none; }'
    + '#rcPerte.on{ opacity:.9; transition:none; }';
  document.head.appendChild(s);
}
function rcRetour(n, force){
  rcStyle();
  const R = RC_REGL.retour, bar = $('mkArmor');
  shake = Math.max(shake, R.secousse * Math.min(2, force) * rcSec());
  if (typeof vib === 'function') vib(Math.round(R.vib * Math.min(2, force)), 3 + force);
  if (bar){
    bar.classList.add('rc-choc'); clearTimeout(rcRetour.t); rcRetour.t = setTimeout(() => bar.classList.remove('rc-choc'), 260);
    let el = $('rcPerte'); if (!el){ el = document.createElement('span'); el.id = 'rcPerte'; bar.appendChild(el); }
    if (RCH.t - RCH.perteT > R.chiffre) RCH.perte = 0;
    RCH.perte += n; RCH.perteT = RCH.t;
    el.textContent = '-' + fmtN(Math.round(RCH.perte)); el.classList.add('on');
    clearTimeout(rcRetour.t2); rcRetour.t2 = setTimeout(() => el.classList.remove('on'), 500);
  }
}
// Sons : outils de js/70-robot-sons.js (voix du budget de Snd), sinon un coup sourd
function rcSon(quoi, k){
  if (RCH.t - RCH.sonT < RC_REGL.retour.son && quoi === 'zombie') return;
  RCH.sonT = RCH.t;
  if (typeof rsnVoix !== 'function' || typeof rsnNz !== 'function'){ if (typeof Snd === 'object' && Snd.thud) Snd.thud(quoi === 'zombie' ? .7 : 1.6); return; }
  try {
    if (quoi === 'zombie') rsnVoix('robot', 1, 0, t => { rsnNz(t, 'lowpass', 420, 1, .14, .28 * k); rsnNz(t + .02, 'bandpass', 1300, 2, .06, .09 * k); rsnOsc(t, 'sine', 90, 40, .12, .12 * k); });
    else if (quoi === 'caisse') rsnVoix('robot', 1, 0, t => { rsnNz(t, 'bandpass', 850, 2, .12, .22); rsnNz(t + .03, 'highpass', 2600, 0, .07, .09); rsnOsc(t, 'triangle', 160, 90, .08, .05); });
    else if (quoi === 'auto'){
      if (typeof rsnCoque === 'function') rsnCoque(2);
      rsnVoix('robot', 2, 0, t => { rsnNz(t, 'bandpass', 2600, 3, .42, .13, null, 700); rsnOsc(t, 'sawtooth', 190, 55, .35, .05); rsnNz(t + .12, 'bandpass', 4200, 6, .05, .06); rsnNz(t + .26, 'bandpass', 3600, 6, .04, .05); });
    } else if (typeof rsnCoque === 'function') rsnCoque(2.4);
  } catch (e) { errNote(e); }
}

/* ---------- Écraser, percuter ---------- */
function rcEcrase(z){
  RCH.jetons -= 1; z.rcT = RCH.t; RCH.stats.ecrases++;
  const cout = RC_REGL.coutZombie * (z.dmg || 0);
  rcV.set(z.g.position.x, .5, z.g.position.z);
  rcDegats(z, rcPV(z, RC_REGL.ecrasePV), rcV);
  burst(rcV, 'blood', 8, 3);
  rcSon('zombie', 1);
  if (cout > 0) rcBlesse(cout, 'zombie', .6); else rcRetour(0, .4);
}
function rcLourd(z){
  z.rcT = RCH.t; RCH.stats.lourds++;
  const L = RC_REGL.lourd;
  rcV.set(z.g.position.x, 1, z.g.position.z);
  rcDegats(z, L.deg * (z.maxHp || 0), rcV);
  burst(rcV, 'dust', 10, 4);
  rcSon('lourd', 1);
  rcBlesse(L.cout * (z.dmg || 0), 'monstre', 2);
  RCH.bloqueT = L.bloque;
  rcRecule(Math.min(L.recul, MECH.dist));
}
// Le robot recule de d (la rue revient vers l'avant) ; ceux qui le frappent de face restent où ils sont, comme dans mechTread
function rcRecule(d){
  if (!(d > 0) || typeof mechTread !== 'function') return;
  const MZ = MECH_CAM.z, fixes = zombies.filter(z => !z.dead && z.st === 'attack' && !z.mechBack && z.g.position.z < MZ);
  mechTread(-d); MECH.dist -= d; RCH.pd = MECH.dist;
  fixes.forEach(z => { z.g.position.z += d; });
}
function rcAutoPercute(a, ux, uz){
  const A = RC_REGL.auto;
  if (a.etat === 'detruite' || a.etat === 'ecrasee' || a.etat === 'projetee'){
    if (!a.carcassePayee){ a.carcassePayee = true; rcBlesse(A.coutCarcasse * S.barMax, 'carcasse', .5); rcSon('caisse', 1); }
    return;
  }
  RCH.stats.autos++; a.carcassePayee = true;                            // déjà payée en l'écrasant
  rcAutoPos(a, rcV);
  const lat = (rcV.x - MECH.x) * uz - (rcV.z - MECH_CAM.z) * ux;           // à gauche ou à droite du sens de la marche
  rcHitOff(a.px); a.fumeur = a.burnt ? 1 : a.fumeur;
  if (Math.abs(lat) >= A.projEcart){
    // Prise par le flanc : projetée de côté
    a.etat = 'projetee'; const sg = lat > 0 ? 1 : -1;
    a.vx = sg * uz * A.projV + ux * 2; a.vz = -sg * ux * A.projV + uz * 2;  // perpendiculaire au sens de la marche, un peu vers l'avant a.spin = sg * 2.5; a.touches = new Set();
    a.g.rotation.z = sg * .15;
  } else {
    a.etat = 'ecrasee'; a.g.scale.y = a.sy * .35; a.g.rotation.z += .04;     // aplatie sous le pied
  }
  burst(rcV.setY(1), 'dust', 12, 4); burst(rcV, PMATS.ember ? 'ember' : 'wood', 6, 4);
  rcSon('auto', 1);
  rcBlesse((a.burnt ? A.coutFeu : A.cout) * S.barMax, a.burnt ? 'auto en feu' : 'auto', 1.8);
}
// Auto projetée : elle glisse, tourne et renverse les zombies sur son chemin
function rcAutoVol(a, dt){
  const A = RC_REGL.auto, g = a.g;
  g.position.x = clamp(g.position.x + a.vx * dt, -14.5, 14.5); g.position.z += (a.vz || 0) * dt;
  g.rotation.y += a.spin * dt;
  const v = Math.hypot(a.vx, a.vz || 0), nv = Math.max(0, v - A.projFrein * dt), k = v > 0 ? nv / v : 0;
  a.vx *= k; a.vz = (a.vz || 0) * k; a.spin *= Math.max(0, 1 - 3 * dt);
  rcAutoPos(a, rcV);
  for (const z of zombies){
    if (z.dead || !z.g || a.touches.has(z) || z.g.position.y > 1.5) continue;
    if (Math.hypot(z.g.position.x - rcV.x, z.g.position.z - rcV.z) > A.projR + .3 * ((ZTYPES[z.type] || {}).scale || 1)) continue;
    a.touches.add(z);
    rcDegats(z, RC_LOURDS[z.type] ? .05 * (z.maxHp || 0) : rcPV(z, A.projPV), armCenter(z, rcV2));
  }
  if (Math.abs(g.position.x) >= 14.5 || nv < .3){ a.etat = 'ecrasee'; a.vx = a.vz = 0; g.scale.y = a.sy * .6; burst(rcV.setY(.6), 'dust', 8, 3); }
}

/* ---------- Chaque pas du robot (fin de mechStep, avant le compte du blindage) ---------- */
function rcPas(dt){
  if (!RC_REGL.on || !MECH.on || state !== 'mech' || !S) return;
  if (RCH.monde !== world) rcRue();
  RCH.t += dt;
  RCH.jetons = Math.min(RC_REGL.jetons.max, RCH.jetons + dt / RC_REGL.jetons.recharge);
  // Déplacement de cette image (rue qui défile et pas de côté) ; rien pendant un fondu entre deux rues
  if (RCH.px < -1e8 || MECH.fade > 0){ RCH.px = MECH.x; RCH.pd = MECH.dist; rcBoites(); return; }
  let dd = MECH.dist - RCH.pd;
  if (RCH.bloqueT > 0){ RCH.bloqueT -= dt; if (dd > 0){ rcRecule(dd); dd = 0; } }   // percuté un monstre : il n'avance plus un instant
  const dx = MECH.x - RCH.px; RCH.px = MECH.x; RCH.pd = MECH.dist;
  rcBoites();
  const MZ = MECH_CAM.z, vx = dx / Math.max(1e-4, dt), vz = -dd / Math.max(1e-4, dt), v = Math.hypot(vx, vz);
  // Objets qui fument, autos projetées, barils qui vont sauter
  for (const a of RCH.autos){
    if (a.etat === 'projetee') rcAutoVol(a, dt);
    if (a.fumeur && (a.etat !== 'intacte')){ a.fumT -= dt; if (a.fumT <= 0){ a.fumT = a.etat === 'abimee' ? .35 : .6; rcAutoPos(a, rcV); rcV.y = 1.4; burst(rcV, 'dust', 1, .6); } }
  }
  for (const b of RCH.barils){ if (b.live && b.fuse >= 0){ b.fuse -= dt; if (b.fuse <= 0) rcBarilSaute(b, b.byPlayer); } }
  // Lance-flammes : son débit sur ce qui est dans son cône (le jeu ne vise que les zombies)
  if (firing && MECH.hot <= 0 && mW('L') === 'flamer' && WEAPONS.flamer) rcFlammes(dt);
  if (v < RC_REGL.zone.vitesse) return;                                // à l'arrêt (ou presque) : rien n'est écrasé
  const ux = vx / v, uz = vz / v, Z = RC_REGL.zone, L = RC_REGL.lourd;
  // Zombies sous les pieds
  for (const z of zombies){
    if (z.dead || !z.g || z.g.position.y > 1) continue;
    const rx = z.g.position.x - MECH.x, rz = z.g.position.z - MZ, al = rx * ux + rz * uz, lat = Math.abs(rx * uz - rz * ux);
    const sc = (ZTYPES[z.type] || {}).scale || 1;
    if (RC_LOURDS[z.type]){
      if (z.mr === 'accroche' || z.mr === 'saut') continue;
      if (al < 0 || al > L.avant + .5 * sc || lat > Z.demi + .4 * sc) continue;
      if (z.rcT != null && RCH.t - z.rcT < L.cd) continue;
      rcLourd(z); if (RCH.bloqueT > 0) break;
      continue;
    }
    if (al < -Z.arriere || al > Z.avant || lat > Z.demi + .3 * sc) continue;
    if (RCH.jetons < 1 || (z.rcT != null && RCH.t - z.rcT < RC_REGL.revoir)) continue;
    rcEcrase(z);
  }
  // Autos, caisses, barils sous les pieds (cercle du robot un peu devant lui, dans le sens de la marche)
  const A = RC_REGL.auto, cx = MECH.x + ux * A.devant, cz = MZ + uz * A.devant;
  for (const a of RCH.autos){ if (a.etat !== 'projetee' && rcDistAuto(a, cx, cz) < A.rayon) rcAutoPercute(a, ux, uz); }
  const wz = rcZ();
  for (const c of RCH.caisses){ if (c.live && Math.hypot(c.lx - cx, c.lz + wz - cz) < A.rayon + .55){ rcCaisseCasse(c, true); RCH.stats.caissesPied = (RCH.stats.caissesPied || 0) + 1; } }
  for (const b of RCH.barils){ if (b.live && b.fuse < 0 && Math.hypot(b.lx - cx, b.lz + wz - cz) < A.rayon + .45) rcBarilSaute(b, true); }
}
function rcFlammes(dt){
  const W = WEAPONS.flamer, range = W.range * accK('flamer', 'range'), cone = W.cone * accK('flamer', 'cone'), minZ = BAR_Z - range;
  const d = wDmg('flamer') * wRate('flamer') * dt * rcFacteur('flamer') * rcFamille('flamer');
  fwd.set(0, 0, -1).applyQuaternion(camera.quaternion);
  const dans = (x, y, z, big) => { if (z < minZ) return false; rcV.set(x, y, z).sub(camera.position); const l = rcV.length(); return l > .5 && rcV.dot(fwd) / l >= Math.cos(cone + Math.atan(big / l)); };
  const wz = rcZ();
  for (const a of RCH.autos){ if ((a.etat === 'intacte' || a.etat === 'abimee') && dans(a.g.position.x, .8, a.g.position.z + wz, 2)) rcAbime(a, d, true); }
  for (const c of RCH.caisses){ if (c.live && dans(c.lx, c.ly + .5, c.lz + wz, .7)) rcAbime(c, d, true); }
  for (const b of RCH.barils){ if (b.live && b.fuse < 0 && dans(b.lx, .6, b.lz + wz, .6)){ b.fuse = .05; b.byPlayer = true; } }
}
// Roquettes et grenades (Jeu.emit('explosion') de js/39-robot.js) : souffle sur le décor
function rcExplosion(pos, id){
  if (!RC_REGL.on || !MECH.on || state !== 'mech' || !pos) return;
  if (RCH.monde !== world) rcRue();
  rcBoites();
  const r = wRadius(id), dmg = wDmg(id) * rcFacteur(id) * rcFamille(id), wz = rcZ();
  for (const a of RCH.autos){
    if (a.etat !== 'intacte' && a.etat !== 'abimee') continue;
    const d = rcDistAuto(a, pos.x, pos.z); if (d > r) continue;
    rcAbime(a, dmg * (1 - .6 * d / r), true);
  }
  for (const c of RCH.caisses){ if (!c.live) continue; const d = Math.hypot(c.lx - pos.x, c.lz + wz - pos.z); if (d <= r) rcAbime(c, dmg * (1 - .6 * d / r), true); }
  for (const b of RCH.barils){ if (b.live && b.fuse < 0 && Math.hypot(b.lx - pos.x, b.lz + wz - pos.z) < r){ b.fuse = .18; b.byPlayer = true; } }
}

/* ---------- Branchements ---------- */
Jeu.on('robotPas', rcPas);
Jeu.on('explosion', rcExplosion);
Jeu.on('image', () => {
  if (!MECH.on){ if (RCH.monde) rcVider(); return; }
  if (RCH.monde && RCH.monde !== world) rcVider();       // rue suivante : refaite au premier pas
  rcRoot.position.z = rcZ();
  if (rcRoot.visible) rcLotsMaj();
});

// Accès pour les tests automatiques
window.__rc = { RCH, RC_REGL, RC_LOURDS, rcRue, rcVider, rcPas, rcExplosion, rcFacteur, rcFamille, rcTir, rcAbime, rcBoites, rcDistAuto, rcPV, rcEcrase, rcLourd, rcRoot, RC_LOTS, rcLotsMaj };
