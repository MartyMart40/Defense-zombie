'use strict';
/* ================= Robot au maximum, suite : zombies physiques, roquettes, air de la rue (dossier 135) ================= */
// Même interrupteur que js/89-robot-max-fx.js (rxActif). Visuel seulement.
//   Zombies : les lots d'instances (js/07) reçoivent des matériaux physiques (crasse, sang frais qui brille, relief) et portent
//     on ne touche qu'à leur matériau, que le jeu ne relit pas (leurs ombres portées viennent du style, js/57). Remis en sortant.
//   Gros monstres (boss, Titan, monstres à parade) : vapeur qui sort du dos ; yeux qui luisent la nuit (lueur douce).
//   Roquettes : un vrai corps (tube, ogive, ailerons, métal) à la place des boîtes, qui suit la roquette du jeu ; les boîtes
//     d'origine sont cachées (enfants seulement : la visibilité du groupe, que le jeu lit, ne change pas).
//   Air : poussière en suspens dans la lumière autour du robot, cendres, papiers soulevés au passage, autos qui brûlent
//     (feu et colonne de fumée noire) : deux ou trois par rue, choisies sans hasard.

const RX2_REGL = { poussieres: 220, papiers: 18, autos: 3, vapeur: .09, yeuxNuit: .55 };
const RX2 = { mats: new Map(), poses: [], corps: [], caches: [], monde: null, autos: [], papiers: null, air: null, vapT: 0, nuit: 0, linear: -1 };

/* ---------- Zombies : matériaux physiques ---------- */
function rx2Mat(lm, lin){
  const cle = lm.uuid + (lin ? 'L' : 'S');
  let s = RX2.mats.get(cle); if (s) return s;
  const T = rxCalme(() => (typeof zhdTextures === 'function' ? zhdTextures() : null));
  s = rxCalme(() => new THREE.MeshStandardMaterial({ color: lm.color.clone(), map: lm.map || (T && T.col) || null, normalMap: T ? T.nrm : null, roughnessMap: T ? T.rug : null,
    roughness: .82, metalness: 0, envMapIntensity: .6 }));
  if (T) s.normalScale.set(.9, .9);
  if (lin) s.onBeforeCompile = sh => { sh.vertexShader = sh.vertexShader.replace('vColor.xyz *= instanceColor.xyz;', 'vColor.xyz *= pow(instanceColor.xyz, vec3(2.2));'); };
  s.customProgramCacheKey = () => 'rx2-zombies-' + (lin ? 'l' : 's');
  s.userData.zinst = true; s.userData.rx2 = true;
  RX2.mats.set(cle, s);
  return s;
}
function rx2Zombies(on){
  if (typeof zInstRoot === 'undefined') return;
  if (!on){
    RX2.poses.forEach(([im, lm]) => { if (im.material && im.material.userData.rx2) im.material = lm; });
    RX2.poses.length = 0; return;
  }
  const lin = typeof rxLin === 'function' && rxLin();
  if (RX2.linear !== -1 && RX2.linear !== lin){ rx2Zombies(false); }
  RX2.linear = lin;
  // Les ombres portées des foules viennent déjà du style (js/57 : castShadow des lots d'instances) : rien à ajouter ici
  const C = zInstRoot.children;
  for (let i = 0; i < C.length; i++){
    const im = C[i], m = im.material; if (!m || m.userData.rx2 || m.type !== 'MeshLambertMaterial') continue;
    RX2.poses.push([im, m]); im.material = rx2Mat(m, lin);
  }
}

/* ---------- Roquettes : corps en métal ---------- */
rxCalme(() => {
  const metal = new THREE.MeshStandardMaterial({ color: 0x4c5536, roughness: .45, metalness: .6 });
  const ogive = new THREE.MeshStandardMaterial({ color: 0x8a2a1a, roughness: .35, metalness: .5 });
  const tuyere = new THREE.MeshStandardMaterial({ color: 0x1e1c1a, roughness: .5, metalness: .8, emissive: 0xff6a20, emissiveIntensity: .8 });
  const bande = new THREE.MeshStandardMaterial({ color: 0xd8c04a, roughness: .5, metalness: .2 });
  const gT = new THREE.CylinderGeometry(.11, .11, .8, 14); gT.rotateX(Math.PI / 2);
  const gO = new THREE.ConeGeometry(.11, .3, 14); gO.rotateX(-Math.PI / 2); gO.translate(0, 0, -.55);
  const gN = new THREE.CylinderGeometry(.08, .12, .14, 12); gN.rotateX(Math.PI / 2); gN.translate(0, 0, .47);
  const gB = new THREE.CylinderGeometry(.115, .115, .06, 14); gB.rotateX(Math.PI / 2); gB.translate(0, 0, -.25);
  const gA = new THREE.BoxGeometry(.02, .22, .2); gA.translate(0, .14, .3);
  for (let i = 0; i < 8; i++){
    const g = new THREE.Group();
    g.add(new THREE.Mesh(gT, metal), new THREE.Mesh(gO, ogive), new THREE.Mesh(gN, tuyere), new THREE.Mesh(gB, bande));
    for (let k = 0; k < 4; k++){ const a = new THREE.Mesh(gA, metal); a.rotation.z = k * Math.PI / 2 + Math.PI / 4; g.add(a); }
    g.traverse(o => { o.castShadow = true; o.userData.keep = true; });
    g.visible = false; g.userData.keep = true; RX2.corps.push(g);
  }
});
function rx2Roquettes(on){
  if (typeof ARM !== 'object') return;
  ARM.rockets.forEach((o, i) => {
    const c = RX2.corps[i]; if (!c) return;
    if (!on){ if (c.parent) c.parent.remove(c); c.visible = false; return; }
    if (!c.parent) scene.add(c);
    if (!RX2.caches[i]){ RX2.caches[i] = true; o.m.children.forEach((k, j) => { if (j < 2) k.visible = false; }); } // boîtes d'origine
    c.visible = o.m.visible;
    if (c.visible){ c.position.copy(o.m.position); c.quaternion.copy(o.m.quaternion); c.rotateZ(RXX.t * 9); }
  });
  if (!on){ ARM.rockets.forEach((o, i) => { if (RX2.caches[i]) o.m.children.forEach((k, j) => { if (j < 2) k.visible = true; }); }); RX2.caches.length = 0; }
}

/* ---------- Air : poussières en suspens, cendres, papiers ---------- */
const RX2A = (() => {
  const N = RX2_REGL.poussieres, F = () => new Float32Array(N);
  const o = { N, x: F(), y: F(), z: F(), ph: F(), s: F(), cendre: new Uint8Array(N) };
  let g = 7331; const r = () => { g = (g * 16807) % 2147483647; return (g - 1) / 2147483646; };
  for (let i = 0; i < N; i++){ o.x[i] = -14 + r() * 28; o.y[i] = .3 + r() * 11; o.z[i] = -60 + r() * 62; o.ph[i] = r() * 6.28; o.s[i] = .02 + r() * .035; o.cendre[i] = i % 4 === 0 ? 1 : 0; }
  return o;
})();
const RX2Pap = (() => {
  const N = RX2_REGL.papiers, F = () => new Float32Array(N);
  const o = { N, x: F(), y: F(), z: F(), vx: F(), vy: F(), vz: F(), rot: F(), rv: F() };
  let g = 4242; const r = () => { g = (g * 16807) % 2147483647; return (g - 1) / 2147483646; };
  for (let i = 0; i < N; i++){ o.x[i] = -9 + r() * 18; o.y[i] = .04; o.z[i] = -70 + r() * 66; o.rot[i] = r() * 6.28; }
  return o;
})();
const RX2_C = { pouss: [.95, .85, .65], cendre: [.55, .53, .5], papier: [.86, .84, .76], oeil: [1, .25, .08] };
// Écrit l'air dans la géométrie des bouffées (passage des matières non additives puis additives)
function rx2Extra(n, pa, va, ia, ca, ea, N){
  const A = RX2A, cam = camera.position, jour = 1 - RX2.nuit;
  for (let i = 0; i < A.N && n < N; i++){
    const c = A.cendre[i];
    if (!c && jour < .2) continue;
    pa[n * 3] = A.x[i]; pa[n * 3 + 1] = A.y[i]; pa[n * 3 + 2] = A.z[i];
    va[n * 4] = va[n * 4 + 1] = va[n * 4 + 2] = va[n * 4 + 3] = 0;
    const dz = A.z[i] - cam.z, fond = Math.min(1, Math.max(0, (-dz - 1) / 4)) * Math.min(1, (60 + dz) / 15);
    ia[n * 4] = c ? A.s[i] * 1.5 : A.s[i]; ia[n * 4 + 1] = A.ph[i] + RXX.t * (c ? 2 : .3); ia[n * 4 + 2] = c ? 3 : 2; ia[n * 4 + 3] = c ? 0 : 1;
    const col = c ? RX2_C.cendre : RX2_C.pouss, a = c ? .8 * fond : .22 * jour * fond * (.6 + .4 * Math.sin(RXX.t * 1.3 + A.ph[i]));
    ca[n * 4] = col[0] * (c ? 1 : .5); ca[n * 4 + 1] = col[1] * (c ? 1 : .5); ca[n * 4 + 2] = col[2] * (c ? 1 : .5); ca[n * 4 + 3] = a;
    ea[n * 4] = 0; ea[n * 4 + 1] = A.ph[i]; ea[n * 4 + 2] = 0; ea[n * 4 + 3] = 0; n++;
  }
  const P = RX2Pap;
  for (let i = 0; i < P.N && n < N; i++){
    pa[n * 3] = P.x[i]; pa[n * 3 + 1] = P.y[i] + .03; pa[n * 3 + 2] = P.z[i];
    va[n * 4] = va[n * 4 + 1] = va[n * 4 + 2] = va[n * 4 + 3] = 0;
    ia[n * 4] = .13; ia[n * 4 + 1] = P.rot[i]; ia[n * 4 + 2] = 3; ia[n * 4 + 3] = 0;
    const c = RX2_C.papier; ca[n * 4] = c[0]; ca[n * 4 + 1] = c[1]; ca[n * 4 + 2] = c[2]; ca[n * 4 + 3] = 1;
    ea[n * 4] = 0; ea[n * 4 + 1] = 0; ea[n * 4 + 2] = 0; ea[n * 4 + 3] = 0; n++;
  }
  // Yeux qui luisent la nuit : une lueur douce sur la tête de chaque zombie proche
  if (RX2.nuit > .3 && typeof zombies === 'object'){
    for (const z of zombies){
      if (n >= N) break;
      if (z.dead || !z.g || !z.g.visible) continue;
      const p = z.g.position, d = cam.z - p.z; if (d < 2 || d > 70) continue;
      const sc = z.g.scale.y || 1, hy = p.y + (z.aimY != null ? z.aimY : 1.1) * 1.55 * sc;
      pa[n * 3] = p.x; pa[n * 3 + 1] = hy; pa[n * 3 + 2] = p.z + .3 * sc;
      va[n * 4] = va[n * 4 + 1] = va[n * 4 + 2] = va[n * 4 + 3] = 0;
      ia[n * 4] = .28 * sc; ia[n * 4 + 1] = 0; ia[n * 4 + 2] = 2; ia[n * 4 + 3] = 1;
      const c = RX2_C.oeil, a = RX2_REGL.yeuxNuit * RX2.nuit; ca[n * 4] = c[0]; ca[n * 4 + 1] = c[1]; ca[n * 4 + 2] = c[2]; ca[n * 4 + 3] = a;
      ea[n * 4] = 0; ea[n * 4 + 1] = 0; ea[n * 4 + 2] = 0; ea[n * 4 + 3] = 0; n++;
    }
  }
  return n;
}
function rx2Air(dt, dz){
  const A = RX2A, cz = camera.position.z, cx = camera.position.x;
  for (let i = 0; i < A.N; i++){
    A.z[i] += dz; A.ph[i] += dt * .4;
    if (A.cendre[i]){ A.y[i] -= dt * .35; A.x[i] += (Math.sin(A.ph[i] * 2) * .4 + .3) * dt; }
    else { A.y[i] += Math.sin(A.ph[i]) * .05 * dt; A.x[i] += Math.cos(A.ph[i] * .7) * .08 * dt; }
    if (A.z[i] > cz + 1) A.z[i] -= 62; else if (A.z[i] < cz - 61) A.z[i] += 62;
    if (A.x[i] > cx + 14) A.x[i] -= 28; else if (A.x[i] < cx - 14) A.x[i] += 28;
    if (A.y[i] < .2) A.y[i] = 11; else if (A.y[i] > 11.5) A.y[i] = .3;
  }
  const P = RX2Pap, mx = typeof MECH === 'object' ? MECH.x : 0, fz = (typeof MECH_CAM === 'object' ? MECH_CAM.z : -5.5) - 2;
  for (let i = 0; i < P.N; i++){
    P.z[i] += dz;
    const ddx = P.x[i] - mx, ddz = P.z[i] - fz, d = Math.hypot(ddx, ddz);
    if (d < 3.2 && P.y[i] < .1 && Math.abs(dz) > 1e-4){ const k = (3.2 - d) / 3.2; P.vx[i] = ddx / (d + .1) * 4 * k + rxH(-1, 1); P.vy[i] = 3 + 3 * k; P.vz[i] = ddz / (d + .1) * 3 * k; P.rv[i] = rxH(-8, 8); }
    if (P.y[i] > .04 || P.vy[i] > 0){
      P.vy[i] -= 3 * dt; P.vx[i] *= Math.exp(-1.2 * dt); P.vz[i] *= Math.exp(-1.2 * dt);
      P.x[i] += (P.vx[i] + RXX_REGL.vent[0]) * dt; P.y[i] += P.vy[i] * dt; P.z[i] += P.vz[i] * dt; P.rot[i] += P.rv[i] * dt;
      if (P.y[i] <= .04){ P.y[i] = .04; P.vy[i] = 0; P.vx[i] = P.vz[i] = 0; P.rv[i] = 0; }
    }
    if (P.z[i] > cz + 2){ P.z[i] -= 72; P.y[i] = .04; P.vy[i] = 0; }
  }
}

/* ---------- Autos qui brûlent, vapeur des gros monstres ---------- */
const rx2V = new THREE.Vector3();
function rx2Autos(){
  RX2.autos.length = 0; RX2.monde = world;
  if (!world) return;
  const L = []; world.traverse(o => { if (o.userData && o.userData.auto) L.push(o); });
  for (let i = 0; i < L.length && RX2.autos.length < RX2_REGL.autos; i += Math.max(1, Math.floor(L.length / RX2_REGL.autos))) RX2.autos.push(L[i]);
}
function rx2Feux(dt){
  if (RX2.monde !== world) rx2Autos();
  let proche = 1e9;
  for (let i = 0; i < RX2.autos.length; i++){
    const a = RX2.autos[i];
    a.getWorldPosition(rx2V); if (rx2V.z > 5 || rx2V.z < -110) continue;
    // la lumière de réserve (js/89-robot-max-fx.js) va au feu le plus proche quand aucune roquette ne la prend
    const d = Math.abs(rx2V.z - camera.position.z), L = RXB.L[RXL_RES];
    if (d < 45 && d < proche && L.I < 4){ proche = d; L.l.position.set(rx2V.x, 1.6, rx2V.z); L.I = 3 + .8 * Math.sin(RXX.t * 23 + i) * Math.sin(RXX.t * 7.1); }
    if (rxR() < dt * 22) rxP(rx2V.x + rxH(-.8, .8), 1 + rxH(0, .5), rx2V.z + rxH(-1.2, 1.2), 0, rxH(1, 2.4), 0, rxH(.5, .9), 0, rxH(.4, .7), rxH(1, 1.5), RXF_FEU, 1, RXC.jaune, RXC.orange, .9, 0, 1, 1, 0, false, rxH(.9, 1.3));
    if (rxR() < dt * 3.5) rxP(rx2V.x + rxH(-.6, .6), 2, rx2V.z + rxH(-.8, .8), rxH(-.2, .2), rxH(2, 3.5), rxH(-.2, .2), rxH(6, 8), 0, rxH(1, 1.3), rxH(5, 7), RXF_FUMEE, 0, RXC.noir, RXC.gris, rxH(.8, .92), 0, .2, .15, 0, false, .7);
    if (rxR() < dt * 6) rxP(rx2V.x, 1.3, rx2V.z, rxH(-1, 1), rxH(2, 4), rxH(-1, 1), rxH(1.5, 3), 0, .05, .02, RXF_POINT, 1, RXC.braise, RXC.rouge, 1, -.5, .5, 0, 0, false);
  }
}
function rx2Vapeur(dt){
  RX2.vapT -= dt; if (RX2.vapT > 0 || typeof zombies !== 'object') return;
  RX2.vapT = RX2_REGL.vapeur;
  for (const z of zombies){
    if (z.dead || !z.g || !z.g.visible) continue;
    const sc = z.g.scale.y || 1; if (sc < 1.9 && !z.boss && !z.mr) continue;
    const p = z.g.position, h = (z.aimY != null ? z.aimY : 1.1) * 1.6 * Math.max(1, sc);
    rxP(p.x + rxH(-.4, .4) * sc, p.y + h, p.z + rxH(-.2, .3) * sc, rxH(-.3, .3), rxH(1, 2), rxH(-.2, .2), rxH(1.5, 2.6), 0, .2 * sc, rxH(.8, 1.3) * sc, RXF_FUMEE, 0, RXC.vapeur, RXC.grisC, .22, 0, .8, .4, 0, false, 0);
  }
}

/* ---------- Chaque image (appelée par rxImage) ---------- */
function rx2Image(dt, dz){
  rxExtra = rx2Extra;
  const fc = scene.fog ? scene.fog.color : null;
  RX2.nuit = fc ? Math.max(0, Math.min(1, 1 - (fc.r + fc.g + fc.b) / .9)) : 0;
  rx2Zombies(true);
  rx2Roquettes(true);
  rx2Air(dt, Math.abs(dz) < 5 ? dz : 0);
  rx2Feux(dt);
  rx2Vapeur(dt);
}
function rx2Sortir(){
  rx2Zombies(false); rx2Roquettes(false); RX2.autos.length = 0; RX2.monde = null; RX2.linear = -1;
}
window.__robotMaxFx2 = { RX2, RX2_REGL, rx2Zombies, rx2Sortir, rx2Image };
