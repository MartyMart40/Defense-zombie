'use strict';
/* ================= Robot au maximum : mains gantées du pilote et manettes (dossier 134) ================= */
// Martin : « Plus intense encore, comme si ce serait des vraies mains d'humain avec des gants. » Seulement quand
// styleRobotMax() est vrai (js/57) ; le reste (création, matériaux, lumières, allumage) est dans js/88-robot-habitacle-max.js.
//   Main : paume arrondie, cinq doigts à trois phalanges (formes tournées, normales lisses), pouce opposé, poignet, manche.
//   Gant tactique : dos en tissu coyote, paume en cuir sombre, coutures, coque des jointures, renforts des doigts, sangle.
//   Les doigts s'enroulent vraiment autour de la poignée : chaque phalange est posée sur l'ellipse de la poignée (la
//   poignée traverse la paume en biais, comme une vraie prise). Le pouce se pose sur le bouton du dessus.
//   Animation : les mains suivent les manettes d'origine (groupes hbMG.piv et hbMD.piv de js/40) ; l'index presse la
//   gâchette, le pouce le bouton, petit tremblement au tir, doigts qui se resserrent en courant.
// Visuel seulement : aucun tirage dans Math.random (tout est créé dans hmCalme), rien du jeu ne change.

// Réglages (mètres, dans le repère de la main : doigts vers -z, dos vers +y, pouce vers -x pour la main droite)
const HMM = {
  echelle:1.18,          // taille de la main par rapport au socle de la manette (le socle est à .85)
  R:.021,                // rayon de la poignée
  gamma:.42,             // biais de la poignée dans la paume (rad)
  hautPoignee:.2,        // centre de la prise au-dessus du pivot de la manette
  inclinaison:-.12,      // la manette penche vers l'avant
  doigts:[ // x, y, z de la jointure, rayon, longueurs des 3 phalanges
    { x:-.0285, y:-.001, z:-.091, r:.0099, L:[.042, .026, .021] },
    { x:-.0095, y:.000,  z:-.095, r:.0102, L:[.046, .029, .022] },
    { x:.0095,  y:-.001, z:-.092, r:.0097, L:[.043, .027, .021] },
    { x:.0275,  y:-.003, z:-.083, r:.0087, L:[.034, .021, .019] }
  ],
  psi:-.5,               // la main tourne autour de la poignée : le dos vers le pilote
  penche:.22,            // la poignée penche vers l'intérieur
  serre:.07,             // flexion de plus en courant (rad par jointure)
  pouce:[0, .045, .012, 0, .02, .006, 0, -.002, .002],   // décalages du pouce (le long de l'axe, vers le poignet, vers le dos)
  tir:.28                // flexion de l'index qui presse la gâchette
};

/* ---------- Géométries ---------- */
// Phalange : forme tournée (deux demi-sphères reliées), de 0 à -L sur z, dos vers +y, un peu aplatie
function hmCapsule(r0, r1, L, seg){
  const pts = [], n = 6;
  for (let i = 0; i <= n; i++){ const a = -Math.PI / 2 + i / n * Math.PI / 2; pts.push(new THREE.Vector2(Math.max(1e-4, r0 * Math.cos(a)), r0 * Math.sin(a))); }
  for (let i = 0; i <= n; i++){ const a = i / n * Math.PI / 2; pts.push(new THREE.Vector2(Math.max(1e-4, r1 * Math.cos(a)), L + r1 * Math.sin(a))); }
  const g = new THREE.LatheGeometry(pts, seg || 18);
  g.rotateY(Math.PI); g.rotateX(-Math.PI / 2);
  return g;
}
// Boîte arrondie à normales lisses (calculées depuis le cœur de la boîte)
function hmBoite(w, h, d, r, seg){
  const g = new THREE.BoxGeometry(w, h, d, seg || 6, seg || 6, seg || 6), p = g.attributes.position, n = g.attributes.normal;
  const hx = w / 2 - r, hy = h / 2 - r, hz = d / 2 - r, v = new THREE.Vector3(), c = new THREE.Vector3();
  for (let i = 0; i < p.count; i++){
    v.fromBufferAttribute(p, i);
    c.set(clamp(v.x, -hx, hx), clamp(v.y, -hy, hy), clamp(v.z, -hz, hz));
    v.sub(c); if (v.lengthSq() < 1e-12) v.set(0, 1, 0); v.normalize();
    n.setXYZ(i, v.x, v.y, v.z); v.multiplyScalar(r).add(c); p.setXYZ(i, v.x, v.y, v.z);
  }
  return g;
}
// Couleurs par sommet selon la normale (dos clair, paume sombre) : un seul matériau pour tout le gant
function hmTeinte(g, dos, paume, bord){
  const n = g.attributes.normal, col = new Float32Array(n.count * 3);
  for (let i = 0; i < n.count; i++){
    const t = clamp((n.getY(i) - (bord || -.15)) * 2.6 + .5, 0, 1), k = t * t * (3 - 2 * t);
    for (let j = 0; j < 3; j++) col[i * 3 + j] = paume[j] + (dos[j] - paume[j]) * k;
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  return g;
}
// Courbe de fermeture : chaque jointure se pose sur l'ellipse de la poignée (plan y-z du doigt)
function hmEnrouler(y0, z0, Ls, cy, cz, rho, ez, th0){
  let th = th0 || 0, y = y0, z = z0; const out = [];
  for (const L of Ls){
    const rk = Math.sqrt(rho * rho + L * L / 4 * .55);
    const f = t => { const dy = (y - L * Math.sin(t) - cy) / rk, dz = (z - L * Math.cos(t) - cz) * ez / rk; return dy * dy + dz * dz - 1; };
    let t = th, prev = th, best = th, bv = Infinity, trouve = false;
    if (f(th) > 0){
      for (t = th; t < th + 2.4; t += .02){
        const v = f(t); if (v < bv){ bv = v; best = t; }
        if (v <= 0){ let a = prev, b = t; for (let k = 0; k < 20; k++){ const m = (a + b) / 2; if (f(m) > 0) a = m; else b = m; } t = (a + b) / 2; trouve = true; break; }
        prev = t;
      }
      if (!trouve) t = best;
    } else t = th + .25;
    out.push(t - th); y -= L * Math.sin(t); z -= L * Math.cos(t); th = t;
  }
  return out;
}

/* ---------- Une main gantée sur sa manette ---------- */
// s = -1 (gauche, miroir) ou 1 (droite). Rend { racine, doigts, pouce, gach, bouton }.
function hmMainCreer(s, M){
  const C = HMM, racine = new THREE.Group(), inc = new THREE.Group();
  racine.scale.setScalar(C.echelle); racine.add(inc); inc.rotation.set(C.inclinaison, 0, -s * C.penche);
  const mir = new THREE.Group(); mir.scale.x = s; inc.add(mir);   // miroir pour la main gauche
  const dos = M.gantDos, paume = M.gantPaume;
  // --- Manette : soufflet, tige, poignée, tête, boutons (repère vertical, pivot en 0)
  const R = C.R, yb = C.hautPoignee - .055, yh = C.hautPoignee + .05;
  const souf = []; for (let i = 0; i <= 10; i++) souf.push(new THREE.Vector2(.046 - i * .0016 + (i % 2 ? -.006 : 0), -.012 + i * .0055));
  souf.push(new THREE.Vector2(.012, .045));
  mir.add(new THREE.Mesh(new THREE.LatheGeometry(souf, 28), M.caoutchouc));
  const tige = new THREE.Mesh(new THREE.CylinderGeometry(.011, .013, yb - .03, 16), M.metal); tige.position.y = .03 + (yb - .03) / 2; mir.add(tige);
  const pp = [[.006, yb - .012], [.028, yb - .008], [.03, yb + .002], [R + .002, yb + .01]];
  for (let i = 0; i <= 8; i++) pp.push([R + .0012 * Math.sin(i / 8 * Math.PI * 4) + .001, yb + .012 + i / 8 * (yh - yb - .02)]);
  pp.push([R - .001, yh - .004], [.012, yh]);
  mir.add(new THREE.Mesh(new THREE.LatheGeometry(pp.map(p => new THREE.Vector2(p[0], p[1])), 32), M.poignee));
  // tête : coque penchée vers l'avant, bague métal
  const tete = new THREE.Group(); tete.position.y = yh - .004; mir.add(tete);
  const bague = new THREE.Mesh(new THREE.CylinderGeometry(R + .002, R + .002, .006, 32), M.metalClair); tete.add(bague);
  const coque = new THREE.Mesh(hmBoite(.044, .022, .05, .009, 5), M.coque); coque.position.set(0, .012, -.006); coque.rotation.x = .18; tete.add(coque);
  const vis = new THREE.CylinderGeometry(.0022, .0022, .002, 10);
  for (const x of [-.016, .016]) { const v = new THREE.Mesh(vis, M.metalClair); v.position.set(x, .019, .015); v.rotation.x = .18; tete.add(v); }
  const o = { racine, s, doigts:[], pouce:[] };
  // bouton du dessus (rouge à droite, chapeau à 4 voies à gauche)
  o.bouton = new THREE.Group(); o.bouton.position.set(0, .024, -.016); o.bouton.rotation.x = .18; tete.add(o.bouton);
  if (s > 0){
    o.bouton.add(new THREE.Mesh(new THREE.CylinderGeometry(.0085, .0095, .006, 20), M.boutonRouge));
    const garde = new THREE.Mesh(new THREE.TorusGeometry(.0105, .0016, 8, 24), M.metalClair); garde.rotation.x = Math.PI / 2; garde.position.y = -.001; o.bouton.add(garde);
  } else {
    const ch = new THREE.Mesh(new THREE.CylinderGeometry(.007, .008, .006, 12), M.coque); o.bouton.add(ch);
    for (let i = 0; i < 4; i++){ const b = new THREE.Mesh(hmBoite(.004, .004, .007, .0015, 2), M.metalClair); b.rotation.y = i * Math.PI / 2; b.position.set(Math.sin(i * Math.PI / 2) * .007, .002, Math.cos(i * Math.PI / 2) * .007); o.bouton.add(b); }
  }
  // repose-auriculaire
  const rep = new THREE.Mesh(new THREE.TorusGeometry(R + .004, .004, 10, 32), M.coque); rep.rotation.x = Math.PI / 2; rep.position.y = yb + .004; mir.add(rep);

  // --- Main (repère de la main), placée pour que l'axe de la poignée soit vertical
  const tour = new THREE.Group(); tour.rotation.y = C.psi; mir.add(tour);
  const main = new THREE.Group(); tour.add(main); o.main = main;
  const g = C.gamma, a = new THREE.Vector3(Math.cos(g), 0, Math.sin(g)), ny = new THREE.Vector3(0, 1, 0), c3 = new THREE.Vector3().crossVectors(a, ny);
  const Mh = new THREE.Matrix4().makeBasis(a, ny, c3), Mp = new THREE.Matrix4().makeBasis(new THREE.Vector3(0, -1, 0), new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 0, 1));
  const Rm = Mp.clone().multiply(Mh.clone().transpose());
  main.quaternion.setFromRotationMatrix(Rm);
  const pal = .0145, cy = -(pal + R) + .001, cz0 = -.064, C0 = new THREE.Vector3(0, cy, cz0);
  main.position.set(0, C.hautPoignee, 0).sub(C0.clone().applyMatrix4(Rm));
  // paume : boîte arrondie, plus étroite au poignet, voûte transversale
  const pg = hmBoite(.086, pal * 2, .1, .0115, 8), p = pg.attributes.position;
  for (let i = 0; i < p.count; i++){
    let x = p.getX(i), y = p.getY(i), z = p.getZ(i); const t = clamp(z / .05, -1, 1);   // -1 vers les doigts, 1 au poignet
    x *= 1 - .1 * Math.max(0, t) + .03 * Math.max(0, -t); y += -1.4 * x * x + (y > 0 ? .002 * (1 - t * t) : 0);
    if (y < 0 && x < -.01 && z > -.02) y -= .006 * (1 - Math.abs(z + .005) / .05);       // base du pouce, plus charnue
    p.setXYZ(i, x, y, z);
  }
  pg.computeVertexNormals(); hmTeinte(pg, dos, paume);
  const pm = new THREE.Mesh(pg, M.gant); pm.position.z = -.048; main.add(pm);
  // éminence du pouce et talon de la main (côté paume)
  const sph = new THREE.SphereGeometry(1, 20, 14);
  const th = new THREE.Mesh(hmTeinte(sph.clone(), dos, paume, .3), M.gant); th.scale.set(.016, .011, .026); th.position.set(-.026, -.008, -.026); main.add(th);
  // coque des jointures : plaque moulée et quatre bosses
  const coq = new THREE.Mesh(hmBoite(.078, .009, .024, .0042, 5), M.renfort); coq.position.set(0, pal + .003, -.084); coq.rotation.x = -.12; main.add(coq);
  C.doigts.forEach(d => { const b = new THREE.Mesh(hmBoite(.016, .007, .015, .0032, 4), M.renfort); b.position.set(d.x, pal + .008, d.z + .006); main.add(b); });
  // panneau du dos (tissu matelassé un peu plus clair)
  const pan = new THREE.Mesh(hmTeinte(hmBoite(.06, .004, .05, .0018, 3), M.gantPanneau, M.gantPanneau), M.gant); pan.position.set(.002, pal + .0005, -.045); main.add(pan);
  // doigts : trois phalanges enroulées sur la poignée
  const ez = Math.cos(g);
  C.doigts.forEach((d, i) => {
    const rho = R + d.r * .92 + (s > 0 && i === 0 ? .009 : 0);   // l'index droit s'ouvre un peu sur la gâchette
    const czx = cz0 + d.x * Math.tan(g);
    const ang = hmEnrouler(d.y, d.z, d.L, cy, czx, rho, ez);
    const base = new THREE.Group(); base.position.set(d.x, d.y, d.z); main.add(base);
    let parent = base; const j = [];
    d.L.forEach((L, k) => {
      const grp = new THREE.Group(); grp.rotation.x = -ang[k];
      if (k) grp.position.z = -d.L[k - 1];
      parent.add(grp);
      const r0 = d.r * (1 - k * .06), r1 = d.r * (1 - (k + 1) * .06) * (k === 2 ? .92 : 1);
      const m = new THREE.Mesh(hmTeinte(hmCapsule(r0, r1, L, 18), dos, paume), M.gant); m.scale.set(1.05, .93, 1); grp.add(m);
      if (k < 2){ const pad = new THREE.Mesh(hmBoite(r0 * 1.5, .0042, L * .55, .0018, 3), M.renfort); pad.position.set(0, r0 * .9, -L * .5); grp.add(pad); }
      j.push({ g:grp, rx:-ang[k] });
      parent = grp;
    });
    o.doigts.push(j);
  });
  // poignet : sangle et manchette, puis la manche de la combinaison (vers le pilote : +z)
  const lath = (pts, seg) => new THREE.LatheGeometry(pts.map(q => new THREE.Vector2(q[0], q[1])), seg || 28);
  const cuff = lath([[.03, -.006], [.0345, -.002], [.035, .022], [.032, .028]]); cuff.rotateX(Math.PI / 2);
  const cm = new THREE.Mesh(hmTeinte(cuff, dos, dos), M.gant); cm.scale.set(1.38, .78, 1); cm.position.z = -.004; main.add(cm);
  const sangle = new THREE.Mesh(hmBoite(.03, .006, .02, .0025, 3), M.renfort); sangle.position.set(.018, .028 * .78 + .002, .012); sangle.rotation.z = -.25; main.add(sangle);
  const anneau = new THREE.Mesh(new THREE.TorusGeometry(.0055, .0012, 6, 14), M.metalClair); anneau.position.set(-.004, .024, .012); anneau.rotation.x = Math.PI / 2; main.add(anneau);
  const manche = lath([[.031, .02], [.036, .03], [.039, .08], [.045, .2], [.05, .34], [.05, .4]], 24); manche.rotateX(Math.PI / 2);
  const mm = new THREE.Mesh(manche, M.manche); mm.scale.set(1.25, .82, 1); main.add(mm);
  const rev = lath([[.0355, .02], [.038, .022], [.0385, .04], [.036, .043]], 24); rev.rotateX(Math.PI / 2);
  const rm = new THREE.Mesh(rev, M.manche); rm.scale.set(1.28, .84, 1); main.add(rm);
  // pouce : métacarpe, phalange, phalange du bout, du bas de la paume jusqu'au bouton du dessus
  // repère de la poignée dans la main : K(t) = point de l'axe (t < 0 vers le haut), c3 vers le poignet
  const K = (t, dc, dy) => C0.clone().addScaledVector(a, t).addScaledVector(c3, dc).add(new THREE.Vector3(0, dy, 0));
  const P0 = new THREE.Vector3(-.03, -.011, -.02);
  const pose = (k) => [P0, K(-.05 + HMM.pouce[0], HMM.pouce[1], HMM.pouce[2]), K(-.072 + HMM.pouce[3] + k * .002, HMM.pouce[4], HMM.pouce[5]), K(-.083 + HMM.pouce[6] + k * .006, HMM.pouce[7], HMM.pouce[8])];
  o.pouceRepos = pose(0); o.pouceAppui = pose(1);
  const rp = [.0128, .0118, .0108, .0095];
  for (let k = 0; k < 3; k++){
    const L = o.pouceRepos[k].distanceTo(o.pouceRepos[k + 1]);
    const m = new THREE.Mesh(hmTeinte(hmCapsule(rp[k], rp[k + 1], L, 18), dos, paume), M.gant); m.scale.set(1.08, .92, 1);
    const grp = new THREE.Group(); grp.add(m); main.add(grp); o.pouce.push({ g:grp, m, L });
  }
  hmPouce(o, 0);
  // gâchette (main droite) : lame courbe sous l'index
  if (s > 0){
    racine.updateMatrixWorld(true);
    const idx = o.doigts[0], v = new THREE.Vector3(0, -HMM.doigts[0].r * .9, -HMM.doigts[0].L[1] * .55);
    idx[1].g.localToWorld(v); mir.worldToLocal(v);
    o.gach = new THREE.Group(); o.gach.position.set(v.x * .55, v.y - .002, Math.min(v.z, -R - .004)); mir.add(o.gach);
    const lame = new THREE.Mesh(hmBoite(.014, .03, .008, .003, 3), M.metal); lame.position.set(0, -.012, -.002); lame.rotation.x = .25; o.gach.add(lame);
    const garde = new THREE.Mesh(new THREE.TorusGeometry(.017, .0022, 8, 20, Math.PI), M.coque); garde.position.set(0, -.012, .004); garde.rotation.set(0, Math.PI / 2, Math.PI / 2); o.gach.add(garde);
  }
  return o;
}
// Pouce : k = 0 (repos) à 1 (appuie sur le bouton)
const _hmUp = new THREE.Vector3(), _hmA = new THREE.Vector3(), _hmB = new THREE.Vector3(), _hmM = new THREE.Matrix4();
function hmPouce(o, k){
  for (let i = 0; i < 3; i++){
    _hmA.lerpVectors(o.pouceRepos[i], o.pouceAppui[i], k); _hmB.lerpVectors(o.pouceRepos[i + 1], o.pouceAppui[i + 1], k);
    const P = o.pouce[i];
    _hmUp.set(-.35, 1, .15).normalize();
    _hmM.lookAt(_hmA, _hmB, _hmUp); P.g.quaternion.setFromRotationMatrix(_hmM); P.g.position.copy(_hmA);
    const L = _hmA.distanceTo(_hmB); P.m.scale.z = L / P.L;
  }
}

/* ---------- Chaque image : doigts, gâchette, pouce, tremblement ---------- */
function hmMainsImage(dt, H){
  if (!H || !H.mains) return;
  const t = typeof time === 'number' ? time : 0, serre = HB.m * HMM.serre;
  H.mains.forEach(o => {
    const droite = o.s > 0, tir = droite ? HB.trig : (firing ? .5 : 0);
    o.doigts.forEach((j, i) => j.forEach((J, k) => {
      let f = serre * (k ? 1 : .5);
      if (droite && i === 0) f += HB.trig * HMM.tir * (k === 0 ? .6 : 1);
      J.g.rotation.x = J.rx - f;
    }));
    if (o.gach) o.gach.rotation.x = HB.trig * .32;
    o.bouton.position.y = .024 - (droite ? HB.btn : 0) * .003;
    hmPouce(o, droite ? HB.btn : HB.m * .3);
    // tremblement au tir (sinus mélangés, pas de hasard)
    const a = tir * .006;
    o.racine.rotation.set(a * Math.sin(t * 71 + o.s), a * .6 * Math.sin(t * 53), a * Math.sin(t * 89 + 2 * o.s));
  });
}

// Place les mains sur les manettes d'origine (une fois) ; rend la liste à cacher et à remettre
function hmMainsCreer(H, M){
  H.mains = [];
  [[hbMG, -1], [hbMD, 1]].forEach(([mg, s]) => {
    const o = hmMainCreer(s, M);
    mg.piv.add(o.racine); H.neufs.push(o.racine);
    // pièces d'origine cachées : manette et main fusionnées, gâchette et bouton, socle
    mg.piv.children.forEach(c => { if (c !== o.racine) H.caches.push(c); });
    mg.socle.children.forEach(c => { if (c !== mg.piv) H.caches.push(c); });
    H.mains.push(o);
  });
}

// Accès pour les tests automatiques
window.__mainsMax = { HMM, hmCapsule, hmBoite, hmEnrouler, hmMainCreer, hmMainsImage };
