'use strict';
/* ================= Robot au maximum : cabine fermée, pièces fixes fusionnées (dossier 151) ================= */
// Martin : « On voit un gros rond dans l'écran, j'aimerais plus un genre de cab fermée avec une vitre. Qu'on se sente assis
// dans le mech mais qu'on voie partout avec les armes à chaque bord. » Seulement quand styleRobotMax() est vrai (js/57).
//   Cabine (niveau « cabine » du réglage dt_mech_vue, valeur « complet », la vue par défaut au maximum) : verrière à deux
//     montants fins qui montent en s'écartant, traverse et arceau du toit, toit sombre, jambes de force vers les vitres de
//     côté, seuils des vitres de côté, console de toit (cadrans, voyants), écrans accrochés aux montants dans les coins du
//     haut, consoles basses dans les coins du bas, siège (accoudoirs sous les manettes) et genoux du pilote en bas au centre.
//     Chaque pièce est posée à une place de l'écran (coordonnées de -1 à 1) selon le format : le centre et une large bande
//     de chaque côté restent libres ; les armes des bras se voient dehors, par les vitres de côté, au-dessus des seuils.
//   Vitre : poussière le long des montants et des seuils, rayures, reflet en bandes obliques ; jamais de rond, centre propre.
//   Écrans : vraies valeurs du jeu (blindage, rue et distance, zombies proches sur le radar, chaleur du minigun, roquettes,
//     cap du torse), une seule texture redessinée au plus 8 fois par seconde.
//   Le « gros rond » : le halo du soleil (sprite additif de js/03, 80 × 1,3 unités) que l'éclat HDR du maximum gonfle en
//     disque blanc au-dessus de l'horizon ; au maximum il est ramené à un petit halo (CAB_REGL.soleil). Le vignettage de la
//     lentille (js/87) et de la courbe de couleurs (js/58) est baissé quand la cabine est là : c'est le cadre qui assombrit
//     les bords. Les valeurs de js/87 sont reposées par js/87 à chaque image ; ici on ne fait que les multiplier.
//   Appels de dessin : les pièces fixes de l'habitacle (js/88-robot-habitacle-max.js, js/88-robot-mains-max.js) et de la
//     cabine sont fusionnées par bloc et par matériau ; les halos des voyants d'un bloc ne font qu'un objet ; les pièces qui
//     bougent (mains, doigts, gâchette, bouton, aiguilles, nez des roquettes, voyant d'état) restent à part.
// Visuel seulement : rien du jeu ne change ; création dans hmCalme (aucun tirage dans Math.random) ; tout est libéré en
// quittant le robot, le style ou en changeant de format (la cabine est refaite pour le nouveau format).

const CAB_REGL = {
  on:true,
  fusion:true,                                   // pièces fixes fusionnées par bloc et par matériau
  vig:{ lentille:.2, grade:.35 },                // vignettage gardé quand la cabine se voit (fois les réglages de js/87)
  soleil:{ on:true, taille:.38, force:.6 },      // halo du soleil de js/03 au maximum (le « gros rond »)
  halos:{ force:.45, taille:.45 },               // halos ronds des lampadaires (js/36) la nuit, déjà baissés par js/87 : plus petits
  vitre:{ jour:.5, nuit:.16 },                   // force de la poussière et des reflets de la vitre
  ecrans:8,                                      // redessins des écrans par seconde
  // Places dans l'écran (x, y de -1 à 1, d : distance devant l'œil), par format. pb, ph : bas et haut du montant ;
  // traverse, arceau : hauteur ; jambe : de y sur le montant vers le bord ; seuil : du bas du montant vers le bord ;
  // ecranH : écran du coin du haut (centre, largeur en part de la hauteur de l'écran) ; consBas : console basse ;
  // toit : console de toit ; genoux ; larg : largeur des montants en part de la hauteur de l'écran.
  formes:{
    ordi:    { pb:[.61, -.78, .74], ph:[.80, 1.1, 1.0], larg:.034, traverse:.80, arceau:.95, jambe:{ y:.16, bord:[1.12, .40] },
               seuil:{ bord:[1.12, -.84] }, ecranH:{ x:.83, y:.6, l:.14 }, consBas:{ x:.84, y:-.89, l:.19 }, toit:{ y:.86, l:.36 },
               genoux:{ x:.43, y:-1.02, d:.6 } },
    couche:  { pb:[.615, -.80, .74], ph:[.78, 1.1, 1.0], larg:.038, traverse:.80, arceau:.93, jambe:{ y:.14, bord:[1.12, .38] },
               seuil:{ bord:[1.12, -.86] }, ecranH:{ x:.84, y:.58, l:.16 }, consBas:{ x:.86, y:-.89, l:.2 }, toit:null,   // couché : la barre du blindage (HTML) passe là-haut
               genoux:{ x:.4, y:-1.02, d:.6 } },
    vertical:{ pb:[.65, -.66, .74], ph:[.72, 1.1, 1.0], larg:.016, traverse:.86, arceau:.955, jambe:null,
               seuil:null, ecranH:null, consBas:null, toit:{ y:.91, l:.18 },
               genoux:null }
  }
};
const CAB = { g:null, cle:'', mats:[], geos:[], texs:[], ecrCv:null, ecrTex:null, ecrT:0, vitreTex:null, vitreMat:null, aig:[], halos:[], solK:null, vu:false };

/* ---------- Fusion : une géométrie par matériau ---------- */
// Retourne les triangles (miroir dans la matrice : sinon ils seraient vus de dos)
function cabRetourner(g){
  Object.keys(g.attributes).forEach(k => {
    const a = g.attributes[k], n = a.itemSize, ar = a.array;
    for (let i = 0; i + 2 < a.count; i += 3) for (let j = 0; j < n; j++){ const t = ar[(i + 1) * n + j]; ar[(i + 1) * n + j] = ar[(i + 2) * n + j]; ar[(i + 2) * n + j] = t; }
  });
}
const cabAvecUv = m => !!(m.map || m.normalMap || m.roughnessMap || m.metalnessMap || m.alphaMap || m.emissiveMap || m.aoMap);
// liste : [{ g:géométrie, m:Matrix4 }] ; rend une géométrie sans index (position, normale, uv et couleur selon le matériau)
function cabFusionGeo(liste, mat){
  const uv = cabAvecUv(mat), col = !!mat.vertexColors;
  let n = 0;
  const parts = liste.map(e => {
    const q = e.g.index ? e.g.toNonIndexed() : e.g.clone();
    if (!q.attributes.normal) q.computeVertexNormals();
    q.applyMatrix4(e.m); if (e.m.determinant() < 0) cabRetourner(q);
    if (e.col) q.userData.col = e.col;
    n += q.attributes.position.count; return q;
  });
  const P = new Float32Array(n * 3), N = new Float32Array(n * 3), U = uv ? new Float32Array(n * 2) : null, C = col ? new Float32Array(n * 3).fill(1) : null;
  let o = 0;
  parts.forEach(q => {
    const c = q.attributes.position.count;
    P.set(q.attributes.position.array, o * 3); N.set(q.attributes.normal.array, o * 3);
    if (U && q.attributes.uv) U.set(q.attributes.uv.array, o * 2);
    const qc = q.attributes.color;
    if (C && qc){ if (qc.itemSize === 3) C.set(qc.array, o * 3); else for (let i = 0; i < c; i++){ C[(o + i) * 3] = qc.getX(i); C[(o + i) * 3 + 1] = qc.getY(i); C[(o + i) * 3 + 2] = qc.getZ(i); } }
    else if (C && q.userData.col){ const k = q.userData.col; for (let i = 0; i < c; i++){ C[(o + i) * 3] = k.r; C[(o + i) * 3 + 1] = k.g; C[(o + i) * 3 + 2] = k.b; } }
    o += c; q.dispose();
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.BufferAttribute(N, 3));
  if (U) g.setAttribute('uv', new THREE.BufferAttribute(U, 2)); if (C) g.setAttribute('color', new THREE.BufferAttribute(C, 3));
  g.computeBoundingBox(); g.computeBoundingSphere();
  return g;
}
// Halos des voyants d'un bloc : un seul objet (carrés face à l'œil, couleur par sommet mise à jour à chaque image)
function cabHalos(bloc, sprites, inv, mat, phase){
  const cam = new THREE.Matrix4().multiplyMatrices(inv, vmCam.matrixWorld), R = new THREE.Vector3(), U = new THREE.Vector3(), Z = new THREE.Vector3();
  cam.extractBasis(R, U, Z); R.normalize(); U.normalize();
  const n = sprites.length, P = new Float32Array(n * 18), T = new Float32Array(n * 12), C = new Float32Array(n * 18);
  const m = new THREE.Matrix4(), c = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3(), v = new THREE.Vector3();
  const coins = [[-1, -1, 0, 0], [1, -1, 1, 0], [1, 1, 1, 1], [-1, -1, 0, 0], [1, 1, 1, 1], [-1, 1, 0, 1]];
  const liste = sprites.map((sp, i) => {
    m.multiplyMatrices(inv, sp.matrixWorld); m.decompose(c, q, s);
    coins.forEach((k, j) => { v.copy(c).addScaledVector(R, k[0] * s.x / 2).addScaledVector(U, k[1] * s.y / 2); P.set([v.x, v.y, v.z], (i * 6 + j) * 3); T.set([k[2], k[3]], (i * 6 + j) * 2); });
    return { col:sp.material.color.clone(), k:phase.has(sp) ? phase.get(sp) : i, op:sp.material.opacity };
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.BufferAttribute(T, 2));
  g.setAttribute('color', new THREE.BufferAttribute(C, 3)); g.computeBoundingBox(); g.computeBoundingSphere();
  const me = new THREE.Mesh(g, mat); me.userData.hmTri = true; me.userData.cabHalo = true; me.renderOrder = 2; bloc.add(me);
  CAB.halos.push({ me, liste });
  return me;
}
// Niveau « léger » (cell, rmxPuiss de js/87-robot-max-puissance.js) : moins de matériaux (petites pièces de métal, pièces
// sombres, voyants d'une seule couleur par sommet), donc moins d'appels de dessin. Refait si le niveau change.
function cabNiveau(){ return typeof rmxPuiss === 'function' && typeof RMX_PUISS === 'object' && rmxPuiss() === RMX_PUISS.leger ? 'leger' : 'plein'; }
function cabSubstituts(H){
  const M = H.M, S = new Map(); if (cabNiveau() !== 'leger') return S;
  if (!H.voyMat) H.voyMat = hmMat({ vertexColors:true }, THREE.MeshBasicMaterial);
  [[M.metalClair, M.metal], [M.chrome, M.metal], [M.renfort, M.toleF], [M.cable, M.toleF], [M.cableR, M.toleF]].forEach(p => S.set(p[0], { m:p[1] }));
  if (CAB.M) S.set(CAB.M.joint, { m:M.toleF });
  [M.rouge, M.ambre, M.cyan, M.vert].forEach(m => S.set(m, { m:H.voyMat, col:m.color.clone().convertSRGBToLinear() }));
  return S;
}
// Fusionne les pièces fixes d'un bloc (dans le repère du bloc) ; opt.exclure : sous-arbres à laisser tels quels
function cabFusion(bloc, opt){
  if (!bloc || !CAB_REGL.fusion) return 0;
  opt = opt || {};
  const ex = opt.exclure || [], inv = new THREE.Matrix4();
  bloc.updateMatrixWorld(true); inv.copy(bloc.matrixWorld).invert();
  const seaux = new Map(), sprites = [];
  (function visite(o){
    if (o !== bloc){
      if (!o.visible || ex.indexOf(o) >= 0 || o.userData.hmLibre || o.userData.hmManche || o.userData.cabMobile || o.userData.cabFusion) return;
      if (o.isSprite){ if (!o.children.length) sprites.push(o); return; }
      if (o.isMesh && !o.isSkinnedMesh && !o.children.length && o.material && !Array.isArray(o.material) && o.geometry && o.geometry.attributes.position){
        const sb = HM.subst && HM.subst.get(o.material), mt = sb ? sb.m : o.material;
        let s = seaux.get(mt); if (!s) seaux.set(mt, s = []); s.push({ o, col:sb && sb.col }); return;
      }
    }
    o.children.forEach(visite);
  })(bloc);
  let n = 0;
  seaux.forEach((liste, mat) => {
    if (liste.length < 2 && liste[0].o.material === mat) return;
    const geo = cabFusionGeo(liste.map(e => ({ g:e.o.geometry, m:new THREE.Matrix4().multiplyMatrices(inv, e.o.matrixWorld), col:e.col })), mat);
    const me = new THREE.Mesh(geo, mat); me.userData.hmTri = true; me.userData.cabFusion = true;
    bloc.add(me); liste.forEach(e => { e.o.visible = false; }); n += liste.length - 1;
  });
  if (sprites.length > 1 && opt.haloMat){ cabHalos(bloc, sprites, inv, opt.haloMat, opt.phase || new Map()); sprites.forEach(sp => { sp.visible = false; }); n += sprites.length - 1; }
  return n;
}
// Les halos fusionnés respirent comme les voyants d'avant (js/88-robot-habitacle-max.js) ; couleurs en linéaire quand js/87
// dessine l'habitacle dans l'image HDR (les couleurs par sommet ne passent pas par styleHDCouleur)
const _cabC = new THREE.Color();
function cabHalosImage(t){
  const lin = typeof RMX === 'object' && RMX && RMX.actif;
  CAB.halos.forEach(h => {
    if (!h.me.parent || !h.me.visible) return;
    const a = h.me.geometry.attributes.color, ar = a.array;
    h.liste.forEach((e, i) => {
      const k = .3 + .12 * Math.sin(t * (1.3 + (e.k % 5) * .4) + e.k);
      _cabC.copy(e.col); if (lin) _cabC.convertSRGBToLinear(); _cabC.multiplyScalar(k);
      for (let j = 0; j < 6; j++){ const o = (i * 6 + j) * 3; ar[o] = _cabC.r; ar[o + 1] = _cabC.g; ar[o + 2] = _cabC.b; }
    });
    a.needsUpdate = true;
  });
}
// Les blocs de l'habitacle du maximum (appelé une fois à la création, dans hmCalme)
function cabFusionnerHabitacle(H){
  if (!CAB_REGL.fusion) return;
  const M = H.M;
  H.subst = cabSubstituts(H);
  H.haloMat = hmMat({ map:M.halo, vertexColors:true, blending:THREE.AdditiveBlending, depthWrite:false, transparent:true, fog:false }, THREE.MeshBasicMaterial);
  const phase = new Map(); (H.voyants || []).forEach(v => phase.set(v.sp, v.k));
  const o = { haloMat:H.haloMat, phase };
  if (H.etatSp) H.etatSp.userData.cabMobile = true;
  if (H.etatL) H.etatL.userData.cabMobile = true;
  // nez des roquettes : un seul objet, la part visible suit la recharge (setDrawRange)
  if (H.nez && H.nez.length && H.lr){
    H.lr.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(H.lr.matrixWorld).invert();
    const geo = cabFusionGeo(H.nez.map(m => ({ g:m.geometry, m:new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld) })), H.nez[0].material);
    const me = new THREE.Mesh(geo, H.nez[0].material); me.userData.hmTri = true; me.userData.cabFusion = true; H.lr.add(me);
    H.nez.forEach(m => { m.visible = false; m.userData.cabMobile = true; });
    H.nezF = me; H.nezN = geo.attributes.position.count / H.nez.length;
  }
  const blocs = [];
  if (H.haut){ blocs.push([H.haut, [H.hautDet]]); blocs.push([H.hautDet]); }
  if (H.rebord) blocs.push([H.rebord]);
  (H.montants || []).forEach(m => blocs.push([m])); (H.boitiers || []).forEach(b => blocs.push([b])); (H.coinG || []).forEach(b => blocs.push([b]));
  hbBas.children.forEach(c => { if (H.neufs.indexOf(c) >= 0) blocs.push([c]); });   // tableau de bord et verre des écrans
  (H.carter || []).forEach(c => blocs.push([c.g]));
  if (H.lr) blocs.push([H.lr]);
  (H.mains || []).forEach(m => blocs.push([m.mir, [m.tour, m.bouton, m.gach].filter(Boolean)]));
  blocs.forEach(b => cabFusion(b[0], Object.assign({ exclure:b[1] || [] }, o)));
}

/* ---------- Matériaux et textures de la cabine ---------- */
function cabMat(o, cls){ const m = new (cls || THREE.MeshStandardMaterial)(Object.assign({ fog:false }, o)); CAB.mats.push(m); return m; }
function cabTex(cv){ const t = new THREE.CanvasTexture(cv); t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy()); CAB.texs.push(t); return t; }
function cabMateriaux(M){
  if (CAB.M) return CAB.M;
  const env = HM.envTex, t = M.tole;
  CAB.ecrCv = hmCanvas(512, 256, () => {}); CAB.ecrTex = cabTex(CAB.ecrCv);
  CAB.M = {
    cadre:cabMat({ color:0x464a50, map:t.map, roughnessMap:t.roughnessMap, normalMap:t.normalMap, roughness:.75, metalness:.75, envMap:env, envMapIntensity:1 }),
    panneau:cabMat({ color:0x4a5238, map:t.map, roughnessMap:t.roughnessMap, normalMap:t.normalMap, roughness:.8, metalness:.35, envMap:env, envMapIntensity:.8 }),
    toit:cabMat({ color:0x17181b, map:t.map, roughnessMap:t.roughnessMap, normalMap:t.normalMap, roughness:.9, metalness:.5, envMap:env, envMapIntensity:.6 }),
    joint:cabMat({ color:0x0c0c0d, roughness:.6, metalness:0, envMap:env, envMapIntensity:.5 }),
    jaune:cabMat({ color:0xb8901e, roughness:.55, metalness:.3, envMap:env, envMapIntensity:.8 }),
    tissu:cabMat({ color:0x3b4130, roughness:1, metalness:0, normalMap:M.manche.normalMap, normalScale:new THREE.Vector2(1, 1), envMap:env, envMapIntensity:.25 }),
    cuir:cabMat({ color:0x231d18, roughness:.62, metalness:0, normalMap:M.caoutchouc.normalMap, envMap:env, envMapIntensity:.5 }),
    ecran:cabMat({ map:CAB.ecrTex }, THREE.MeshBasicMaterial),
    aiguille:cabMat({ color:0xff5a2a }, THREE.MeshBasicMaterial)
  };
  if (HM.subst && HM.subst.size) HM.subst.set(CAB.M.joint, { m:M.toleF });
  return CAB.M;
}

/* ---------- Pose dans l'écran ---------- */
// x, y : place dans l'écran (de -1 à 1) ; d : distance devant l'œil (repère de vmCam au repos)
function cabP(x, y, d){ const ty = Math.tan(vmCam.fov * Math.PI / 360), tx = ty * vmCam.aspect; return new THREE.Vector3(x * tx * d, y * ty * d, -d); }
const cabH = (f, d) => f * 2 * Math.tan(vmCam.fov * Math.PI / 360) * d;   // part de la hauteur de l'écran vers des mètres à la distance d
// Base tournée vers l'œil (z vers l'œil, y le long de l'axe donné ou vers le haut)
function cabBase(c, axe){
  const Z = c.clone().negate().normalize(), Y = axe ? axe.clone().normalize() : new THREE.Vector3(0, 1, 0);
  Z.addScaledVector(Y, -Z.dot(Y)).normalize();
  const X = new THREE.Vector3().crossVectors(Y, Z);
  return new THREE.Matrix4().makeBasis(X, Y, Z).setPosition(c);
}
// Atelier : pièces rangées par matériau, fusionnées à la fin (une géométrie par matériau)
function cabAtelier(){
  const seaux = new Map();
  return {
    add(geo, mat, m4){ const sb = HM.subst && HM.subst.get(mat), mt = sb ? sb.m : mat; let s = seaux.get(mt); if (!s) seaux.set(mt, s = []); s.push({ g:geo, m:m4, col:sb && sb.col }); return geo; },
    finir(parent){
      seaux.forEach((liste, mat) => {
        const g = cabFusionGeo(liste, mat); liste.forEach(e => e.g.dispose());
        const me = new THREE.Mesh(g, mat); me.userData.hmTri = true; me.userData.cabFusion = true; parent.add(me);
      });
    }
  };
}
// Poutre de A à B : face large vers l'œil (l : largeur, e : épaisseur)
function cabPoutre(A, B, l, e, mat, at, r){
  const L = A.distanceTo(B), c = A.clone().add(B).multiplyScalar(.5);
  return at.add(hmBoite(l, L, e, r == null ? Math.min(l, e) * .25 : r, 3), mat, cabBase(c, B.clone().sub(A)));
}
// Boîte posée face à l'œil, penchée (rx autour de son x, ry autour de son y)
function cabBoite(c, l, h, e, mat, at, rx, ry, rz, r){
  const m = cabBase(c).multiply(new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(rx || 0, ry || 0, rz || 0)));
  at.add(hmBoite(l, h, e, r == null ? Math.min(l, h, e) * .2 : r, 3), mat, m); return m;
}
// Plan d'écran : coin de la texture des écrans [u0, v0, u1, v1]
function cabEcran(m4, l, h, z, uv, at){
  const g = new THREE.PlaneGeometry(l, h), a = g.attributes.uv;
  for (let i = 0; i < a.count; i++) a.setXY(i, uv[0] + a.getX(i) * (uv[2] - uv[0]), uv[1] + a.getY(i) * (uv[3] - uv[1]));
  at.add(g, CAB.M.ecran, m4.clone().multiply(new THREE.Matrix4().makeTranslation(0, 0, z)));
}
// Petite pièce dans le repère d'une autre (x, y, z locaux)
const cabDans = (m4, x, y, z, rx, ry, rz) => m4.clone().multiply(new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(rx || 0, ry || 0, rz || 0)).setPosition(x, y, z));

/* ---------- La cabine ---------- */
// Coins de la texture des écrans : radar (haut gauche), blindage (haut droit), toit, minigun (bas gauche), roquettes (bas droit)
const CAB_UV = { radar:[0, .5, .5, 1], blindage:[.5, .5, 1, 1], toit:[0, 0, .5, .5], gauche:[.5, 0, .75, .5], droite:[.75, 0, 1, .5] };
function cabConstruire(H, forme){
  const F = CAB_REGL.formes[forme] || CAB_REGL.formes.ordi, M = H.M, C = cabMateriaux(M), at = cabAtelier();
  const g = new THREE.Group(); g.rotation.x = -HMC.repos; g.userData.cab = true;   // repère de l'œil au repos (hbRoot tourne de HMC.repos)
  CAB.aig = []; CAB.lignes = [];
  const P = cabP, haut = cabH;
  for (const s of [-1, 1]){
    const A = P(s * F.pb[0], F.pb[1], F.pb[2]), B = P(s * F.ph[0], F.ph[1], F.ph[2]);
    const l = haut(F.larg, (F.pb[2] + F.ph[2]) / 2);
    // montant : corps, joint de vitre du côté intérieur, nervure, vis
    cabPoutre(A, B, l, l * 1.5, C.cadre, at);
    const dI = new THREE.Vector3(-s, 0, 0).multiplyScalar(l * .55);
    cabPoutre(A.clone().add(dI).setZ(A.z - .01), B.clone().add(dI).setZ(B.z - .01), l * .22, l * .5, C.joint, at);
    cabPoutre(A.clone().lerp(B, .04).add(new THREE.Vector3(0, 0, l * .45)), A.clone().lerp(B, .96).add(new THREE.Vector3(0, 0, l * .45)), l * .3, l * .4, M.toleF, at);
    for (let i = 1; i < 9; i++){ const p = A.clone().lerp(B, i / 9), m = cabBase(p, B.clone().sub(A)); at.add(new THREE.CylinderGeometry(l * .09, l * .09, l * .08, 6), M.metalClair, cabDans(m, s * l * .32, 0, l * .76, Math.PI / 2)); }
    CAB.lignes.push([s * F.pb[0], F.pb[1], s * F.ph[0], F.ph[1]]);
    // câbles qui longent le montant (côté vitre de côté), colliers
    {
      const o = new THREE.Vector3(s * l * .6, 0, l * .2), pts = [.06, .3, .55, .8, .97].map((k, i) => A.clone().lerp(B, k).add(o).add(new THREE.Vector3(s * l * .12 * Math.sin(i * 1.7), 0, 0)));
      at.add(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 24, l * .13, 6, false), M.cable, new THREE.Matrix4());
      for (const k of [.3, .62]){ const cm = cabBase(A.clone().lerp(B, k).add(o), B.clone().sub(A)); at.add(hmBoite(l * .5, l * .14, l * .5, l * .04, 2), M.toleF, cm); }
    }
    // goussets : plaque en coin là où le montant rejoint l'arceau du toit, boulons
    {
      const yk = F.arceau - .1, k = (yk - F.pb[1]) / (F.ph[1] - F.pb[1]), xm = F.pb[0] + (F.ph[0] - F.pb[0]) * k, dm = F.pb[2] + (F.ph[2] - F.pb[2]) * k;
      const G0 = P(s * xm, yk, dm), G1 = P(s * (xm - .06), F.arceau - .02, .95), G2 = P(s * (xm + .05), F.arceau - .02, .96);
      cabPoutre(G0, G1, l * .9, l * .5, C.cadre, at); cabPoutre(G0, G2, l * .9, l * .5, C.cadre, at);
      const gm = cabBase(G0.clone().lerp(G1, .5)); at.add(new THREE.CylinderGeometry(l * .12, l * .12, l * .1, 6), M.metalClair, cabDans(gm, 0, 0, l * .3, Math.PI / 2));
    }
    // jambe de force vers la vitre de côté, seuil de la vitre de côté
    const surM = y => { const k = (y - F.pb[1]) / (F.ph[1] - F.pb[1]); return [s * (F.pb[0] + (F.ph[0] - F.pb[0]) * k), y, F.pb[2] + (F.ph[2] - F.pb[2]) * k]; };
    if (F.jambe){
      const j0 = surM(F.jambe.y), J0 = P(j0[0], j0[1], j0[2]), J1 = P(s * F.jambe.bord[0], F.jambe.bord[1], .95);
      cabPoutre(J0, J1, l * .7, l, C.cadre, at); cabPoutre(J0.clone().add(new THREE.Vector3(0, -l * .36, -.005)), J1.clone().add(new THREE.Vector3(0, -l * .36, -.005)), l * .16, l * .4, C.joint, at);
      CAB.lignes.push([j0[0], j0[1], s * F.jambe.bord[0], F.jambe.bord[1]]);
    }
    if (F.seuil){
      const S0 = P(s * F.pb[0], F.pb[1], F.pb[2]), S1 = P(s * F.seuil.bord[0], F.seuil.bord[1], .86);
      cabPoutre(S0, S1, l * 1.6, l * 1.4, C.cadre, at);
      cabPoutre(S0.clone().add(new THREE.Vector3(0, l * .85, -.01)), S1.clone().add(new THREE.Vector3(0, l * .85, -.01)), l * .2, l * .5, C.joint, at);
      // bande jaune et noire peinte sur le seuil
      cabPoutre(S0.clone().lerp(S1, .25).add(new THREE.Vector3(0, -l * .1, l * .72)), S0.clone().lerp(S1, .8).add(new THREE.Vector3(0, -l * .1, l * .72)), l * .5, l * .05, C.jaune, at, 0);
      CAB.lignes.push([s * F.pb[0], F.pb[1], s * F.seuil.bord[0], F.seuil.bord[1]]);
    }
    // écran du coin du haut, accroché au montant par une patte
    if (F.ecranH){
      const E = F.ecranH, d = .8, c = P(s * E.x, E.y, d), lw = haut(E.l, d), lh = lw * .72;
      const m = cabBoite(c, lw * 1.12, lh * 1.16, lw * .22, C.cadre, at, .1, -s * .22, s * .04);
      at.add(hmBoite(lw * .96, lh * .9, lw * .03, lw * .02, 2), M.toleF, cabDans(m, 0, 0, lw * .11));
      cabEcran(m, lw * .9, lh * .8, lw * .128, s < 0 ? CAB_UV.radar : CAB_UV.blindage, at);
      for (let i = 0; i < 4; i++) at.add(hmBoite(lw * .06, lw * .035, lw * .03, lw * .01, 2), i % 2 ? M.ambre : M.vert, cabDans(m, -lw * .38 + i * lw * .08, -lh * .52, lw * .1));
      const pat = surM(E.y + .02), Pm = P(pat[0], pat[1], pat[2]);
      cabPoutre(Pm, c.clone().lerp(Pm, .3), lw * .12, lw * .12, M.toleF, at);
      CAB.ecrH = CAB.ecrH || []; CAB.ecrH.push(m);
    }
    // console basse du coin : boîtier penché vers le pilote, écran, interrupteurs à garde
    if (F.consBas){
      const E = F.consBas, d = .7, c = P(s * E.x, E.y, d), lw = haut(E.l, d), lh = lw * .55;
      const m = cabBoite(c, lw * 1.2, lh * 1.5, lw * .5, C.panneau, at, -.5, -s * .3, 0);
      at.add(hmBoite(lw * .82, lh * .78, lw * .03, lw * .02, 2), M.toleF, cabDans(m, -s * lw * .1, lh * .18, lw * .25));
      cabEcran(m, lw * .76, lh * .7, lw * .268, s < 0 ? CAB_UV.gauche : CAB_UV.droite, at);
      for (let i = 0; i < 3; i++){
        at.add(hmBoite(lw * .07, lw * .03, lw * .07, lw * .01, 2), M.toleF, cabDans(m, s * lw * .42, lh * .3 - i * lh * .32, lw * .26));
        at.add(new THREE.CylinderGeometry(lw * .012, lw * .015, lw * .07, 6), M.chrome, cabDans(m, s * lw * .42, lh * .3 - i * lh * .32 + lw * .02, lw * .3, -.6));
        at.add(hmBoite(lw * .05, lw * .03, lw * .03, lw * .01, 2), i === 1 ? M.rouge : M.cyan, cabDans(m, -s * lw * .46 + s * i * lw * .1, -lh * .62, lw * .26));
      }
    }
    // siège : accoudoir sous la manette (cuir, coutures)
    if (F.genoux){
      const d = .55, c = P(s * .56, -1.02, d), lw = haut(.3, d);
      const m = cabBoite(c, lw * .5, lw * .26, lw * 1.2, C.cuir, at, -.25, 0, 0);
      at.add(hmBoite(lw * .52, lw * .05, lw * 1.1, lw * .02, 2), M.renfort, cabDans(m, 0, -lw * .14, 0));
    }
  }
  // traverse et arceau du toit, toit sombre, nervures du toit
  const tl = (y) => { const k = (y - F.pb[1]) / (F.ph[1] - F.pb[1]); return F.pb[0] + (F.ph[0] - F.pb[0]) * k; };
  const xt = tl(F.traverse), dt = F.pb[2] + (F.ph[2] - F.pb[2]) * (F.traverse - F.pb[1]) / (F.ph[1] - F.pb[1]);
  const T0 = P(-xt, F.traverse, dt), T1 = P(xt, F.traverse, dt), lT = haut(F.larg * .62, dt);
  cabPoutre(T0, T1, lT, lT * 1.4, C.cadre, at); cabPoutre(T0.clone().add(new THREE.Vector3(0, -lT * .55, -.008)), T1.clone().add(new THREE.Vector3(0, -lT * .55, -.008)), lT * .2, lT * .4, C.joint, at);
  CAB.lignes.push([-xt, F.traverse, xt, F.traverse]);
  const ar = P(-1.3, F.arceau, .96), ar1 = P(1.3, F.arceau, .96), lA = haut(.055, .96);
  cabPoutre(ar, ar1, lA, lA, C.cadre, at);
  cabPoutre(ar.clone().add(new THREE.Vector3(0, -lA * .52, .01)), ar1.clone().add(new THREE.Vector3(0, -lA * .52, .01)), lA * .18, lA * .5, C.jaune, at, 0);
  CAB.lignes.push([-1.2, F.arceau, 1.2, F.arceau]);
  // toit : plaque qui revient vers le pilote, au-dessus de l'arceau
  const R0 = P(0, F.arceau + .02, .95), R1 = P(0, 1.6, .55), lR = cabH(1, .8) * vmCam.aspect * 1.6;
  cabPoutre(R0, R1, lR, .02, C.toit, at, .004);
  for (let i = -4; i <= 4; i++){ const x = i * .3; cabPoutre(P(x, F.arceau + .03, .93), P(x * 1.05, 1.5, .58), lA * .35, lA * .5, M.toleF, at); }
  // console de toit : boîtier suspendu, deux écrans, cadrans, voyants
  if (F.toit){
    const E = F.toit, d = .72, c = P(0, E.y, d), lw = haut(E.l, d), lh = lw * .3;
    const m = cabBoite(c, lw, lh, lw * .3, C.panneau, at, .35, 0, 0);
    at.add(hmBoite(lw * 1.04, lh * .18, lw * .32, lw * .01, 2), M.toleF, cabDans(m, 0, lh * .5, 0));
    cabPoutre(P(-E.l * .3, F.arceau, .9), c.clone().add(new THREE.Vector3(-lw * .3, lh * .4, 0)), lw * .04, lw * .04, M.toleF, at);
    cabPoutre(P(E.l * .3, F.arceau, .9), c.clone().add(new THREE.Vector3(lw * .3, lh * .4, 0)), lw * .04, lw * .04, M.toleF, at);
    at.add(hmBoite(lw * .42, lh * .72, lw * .02, lw * .01, 2), M.toleF, cabDans(m, 0, 0, lw * .15));
    cabEcran(m, lw * .38, lh * .62, lw * .162, CAB_UV.toit, at);
    for (const sx of [-1, 1]){
      // cadran rond (cadran, bague, aiguille qui bouge)
      const cx = sx * lw * .33, r = lh * .3;
      at.add(new THREE.CylinderGeometry(r, r, lw * .02, 20), M.toleF, cabDans(m, cx, 0, lw * .15, Math.PI / 2));
      at.add(new THREE.TorusGeometry(r, r * .1, 6, 20), M.metalClair, cabDans(m, cx, 0, lw * .162));
      at.add(new THREE.CircleGeometry(r * .88, 20), sx < 0 ? M.cyan : M.ambre, cabDans(m, cx, 0, lw * .1605));
      const ai = new THREE.Mesh(new THREE.PlaneGeometry(r * .1, r * .8), C.aiguille); ai.geometry.translate(0, r * .35, 0);
      ai.matrixAutoUpdate = false; ai.userData.base = cabDans(m, cx, 0, lw * .164); ai.matrix.copy(ai.userData.base);
      g.add(ai); CAB.geos.push(ai.geometry); CAB.aig.push({ m:ai, s:sx });
      for (let i = 0; i < 3; i++) at.add(hmBoite(lw * .03, lw * .02, lw * .02, lw * .006, 2), i === 1 ? M.rouge : M.vert, cabDans(m, cx - lw * .05 + i * lw * .05, -lh * .42, lw * .152));
    }
  }
  // genoux du pilote (combinaison, genouillères) en bas au centre
  if (F.genoux){
    const G = F.genoux;
    for (const s of [-1, 1]){
      const c = P(s * G.x, G.y, G.d), r = cabH(.07, G.d);
      const m = cabBase(c).multiply(new THREE.Matrix4().makeRotationX(-.9));
      at.add(new THREE.SphereGeometry(r, 16, 10), C.tissu, cabDans(m, 0, 0, 0).scale(new THREE.Vector3(1.1, 1.5, .9)));
      at.add(hmBoite(r * 1.3, r * 1.4, r * .5, r * .2, 3), M.renfort, cabDans(m, 0, r * .2, r * .72, -.2));
    }
  }
  at.finir(g);
  // vitre : poussière, rayures et reflets dessinés pour ce format
  cabVitre(F, g);
  return g;
}

/* ---------- Vitre de la cabine : texture à la place de l'écran ---------- */
function cabDistSeg(px, py, s){ const [ax, ay, bx, by] = s, dx = bx - ax, dy = by - ay, k = clamp(((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy || 1), 0, 1); return Math.hypot(px - ax - k * dx, py - ay - k * dy); }
function cabVitre(F, g){
  const W = 512, Hh = 256, X = x => (x + 1) / 2 * W, Y = y => (1 - (y + 1) / 2) * Hh;
  const cv = hmCanvas(W, Hh, (c) => {
    c.fillStyle = '#000'; c.fillRect(0, 0, W, Hh);
    const segs = CAB.lignes.concat([[-1.2, -.95, 1.2, -.95]]);
    // poussière en bandes douces le long des montants et des seuils
    c.lineCap = 'round';
    segs.forEach(s => { [[26, .035], [12, .05], [5, .06]].forEach(([w, a]) => { c.strokeStyle = 'rgba(255,238,215,' + a + ')'; c.lineWidth = w; c.beginPath(); c.moveTo(X(s[0]), Y(s[1])); c.lineTo(X(s[2]), Y(s[3])); c.stroke(); }); });
    // grains : plus nombreux près du cadre et dans les vitres de côté
    for (let i = 0; i < 5000; i++){
      const x = hmRnd() * 2 - 1, y = hmRnd() * 2 - 1;
      let d = 9; segs.forEach(s => { d = Math.min(d, cabDistSeg(x * vmCam.aspect, y, [s[0] * vmCam.aspect, s[1], s[2] * vmCam.aspect, s[3]])); });
      const cote = Math.abs(x) > F.pb[0] ? .25 : 0, k = Math.max(Math.exp(-d / .06), cote);
      if (hmRnd() < k * .85){ c.fillStyle = 'rgba(255,240,220,' + (.08 + hmRnd() * .2) + ')'; c.fillRect(X(x), Y(y), 1 + hmRnd() * 1.6, 1 + hmRnd() * 1.6); }
    }
    // rayures fines, surtout près du cadre
    for (let i = 0; i < 60; i++){
      const x = hmRnd() * 2 - 1, y = hmRnd() * 2 - 1, cote = Math.abs(x) > F.pb[0] - .05 || y < -.6 || y > .7;
      if (!cote && hmRnd() < .85) continue;
      const a = hmRnd() * 6.3, l = 8 + hmRnd() * 50;
      c.strokeStyle = 'rgba(255,245,230,' + (.1 + hmRnd() * .22) + ')'; c.lineWidth = hmRnd() < .8 ? 1 : 1.6;
      c.beginPath(); c.moveTo(X(x), Y(y)); c.quadraticCurveTo(X(x) + Math.cos(a) * l * .5 + 5, Y(y) + Math.sin(a) * l * .5, X(x) + Math.cos(a) * l, Y(y) + Math.sin(a) * l); c.stroke();
    }
    // reflets : bandes obliques dans chaque vitre de côté et une très légère dans le pare-brise, parallèles aux montants
    const bande = (x0, y0, x1, y1, w, a) => { c.save(); const gr = c.createLinearGradient(X(x0) - w, 0, X(x0) + w, 0); gr.addColorStop(0, 'rgba(210,230,255,0)'); gr.addColorStop(.5, 'rgba(210,230,255,' + a + ')'); gr.addColorStop(1, 'rgba(210,230,255,0)'); c.strokeStyle = gr; c.lineWidth = w; c.beginPath(); c.moveTo(X(x0), Y(y0)); c.lineTo(X(x1), Y(y1)); c.stroke(); c.restore(); };
    for (const s of [-1, 1]){
      bande(s * (F.pb[0] + .2), -.7, s * (F.ph[0] + .22), .95, 26, .08);
      bande(s * (F.pb[0] + .32), -.7, s * (F.ph[0] + .34), .95, 8, .06);
      bande(s * (F.pb[0] - .14), -.5, s * (F.ph[0] - .16), .75, 18, .025);
    }
    // bas de la vitre : reflet du tableau de bord (dégradé, pas de forme)
    const gr = c.createLinearGradient(0, Hh, 0, Hh * .72); gr.addColorStop(0, 'rgba(255,230,200,.12)'); gr.addColorStop(1, 'rgba(255,230,200,0)'); c.fillStyle = gr; c.fillRect(0, Hh * .72, W, Hh * .28);
  });
  if (CAB.vitreTex){ CAB.texs.splice(CAB.texs.indexOf(CAB.vitreTex), 1); CAB.vitreTex.dispose(); }
  CAB.vitreTex = cabTex(cv); CAB.vitreTex.wrapS = CAB.vitreTex.wrapT = THREE.ClampToEdgeWrapping;
  if (!CAB.vitreMat) CAB.vitreMat = cabMat({ transparent:true, opacity:CAB_REGL.vitre.jour, blending:THREE.AdditiveBlending, depthWrite:false }, THREE.MeshBasicMaterial);
  CAB.vitreMat.map = CAB.vitreTex; CAB.vitreMat.needsUpdate = true;
  const d = 1.02, ty = Math.tan(vmCam.fov * Math.PI / 360), geo = new THREE.PlaneGeometry(2 * ty * vmCam.aspect * d, 2 * ty * d);
  const v = new THREE.Mesh(geo, CAB.vitreMat); v.position.set(0, 0, -d); v.userData.hmLibre = true; v.renderOrder = 1; g.add(v); CAB.vitre = v;
}

/* ---------- Écrans de la cabine : vraies valeurs ---------- */
function cabEcrans(){
  const c = CAB.ecrCv.getContext('2d'), t = HM.t, cy = '#30e8ff', am = '#ffb030', ro = '#ff4a3a', ve = '#2aff8a';
  const ar = S ? clamp(S.bar / Math.max(1, S.barMax), 0, 1) : 1, heat = clamp(MECH.heat || 0, 0, 1), hot = MECH.hot > 0;
  c.fillStyle = '#021418'; c.fillRect(0, 0, 512, 256); c.textBaseline = 'top';
  // radar (haut gauche) : zombies à moins de 60 m, vus du dessus, devant en haut
  c.save(); c.translate(0, 0);
  c.strokeStyle = cy; c.globalAlpha = .55; for (const r of [18, 36, 54]){ c.beginPath(); c.arc(64, 64, r, Math.PI, 0); c.stroke(); }
  c.beginPath(); c.moveTo(4, 64); c.lineTo(124, 64); c.moveTo(64, 64); c.lineTo(64, 6); c.stroke();
  const a = -Math.PI / 2 + Math.sin(t * 1.4) * 1.2; c.globalAlpha = .9; c.beginPath(); c.moveTo(64, 64); c.lineTo(64 + Math.cos(a) * 56, 64 + Math.sin(a) * 56); c.stroke();
  c.globalAlpha = 1; let n = 0;
  const cx = camera.position.x, cz = camera.position.z, sy = Math.sin(yaw), co = Math.cos(yaw);
  c.fillStyle = ro;
  for (let i = 0; i < zombies.length && i < 80; i++){
    const z = zombies[i]; if (!z || !z.g || z.dead) continue;
    const dx = z.g.position.x - cx, dz = z.g.position.z - cz, fx = dx * co - dz * sy, fz = -(dx * sy + dz * co);
    if (fz < -4 || Math.hypot(fx, fz) > 60) continue;
    n++; c.fillRect(64 + fx * .9 - 2, 64 - fz * .9 - 2, 4, 4);
  }
  c.fillStyle = cy; c.font = 'bold 15px monospace'; c.fillText('RADAR', 134, 10); c.font = 'bold 13px monospace';
  c.fillText('RUE ' + MECH.street, 134, 34); c.fillText(Math.max(0, Math.ceil(MECH_LEN - MECH.dist)) + ' m', 134, 54);
  c.fillStyle = n > 8 ? ro : n > 3 ? am : ve; c.fillText(n + ' CIBLES', 134, 80);
  c.restore();
  // blindage (haut droit)
  const cA = ar < .3 ? ro : ar < .6 ? am : ve;
  c.fillStyle = cA; c.font = 'bold 15px monospace'; c.fillText('BLINDAGE', 268, 10);
  c.font = 'bold 34px monospace'; c.fillText(Math.round(ar * 100) + '%', 268, 36);
  for (let i = 0; i < 12; i++){ c.fillStyle = i < Math.round(ar * 12) ? cA : 'rgba(42,255,138,.15)'; c.fillRect(268 + i * 19, 86, 15, 26); }
  // toit : cap du torse, moteur
  c.fillStyle = ve; c.font = 'bold 15px monospace'; c.fillText('CAP', 10, 138);
  const cap = ((-yaw * 180 / Math.PI) % 360 + 360) % 360;
  c.font = 'bold 26px monospace'; c.fillText(String(Math.round(cap)).padStart(3, '0') + '°', 10, 160);
  c.strokeStyle = ve; c.lineWidth = 2; c.beginPath();
  for (let x = 0; x < 110; x += 2){ const y = 214 + Math.sin(x * .15 + t * 6) * 14 * (.4 + .6 * Math.sin(x * .03 + t)); x ? c.lineTo(130 + x, y) : c.moveTo(130 + x, y); }
  c.stroke(); c.font = 'bold 13px monospace'; c.fillText('MOTEUR', 140, 138); c.lineWidth = 1;
  // minigun (bas gauche) : chaleur
  const cH = hot ? ro : heat > .7 ? am : cy;
  c.fillStyle = cH; c.font = 'bold 14px monospace'; c.fillText(hot ? 'SURCHAUFFE' : (((MECH_W[mW('L')] || {}).name || 'GAUCHE').split(' ')[0].toUpperCase()), 262, 138);
  for (let i = 0; i < 8; i++){ c.fillStyle = i < Math.round(heat * 8) ? cH : 'rgba(48,232,255,.15)'; c.fillRect(262 + i * 14, 236 - i * 8, 11, 8 + i * 8); }
  // roquettes (bas droit) : chargées
  const WR = MECH_W[mW('R')] || {}, ch = WR.ch || 0, rch = ch ? clamp(MECH.rch || 0, 0, ch) : 1 - clamp((MECH.rcd || 0) / Math.max(.05, MECH.rcdMax || .65), 0, 1);
  const cR = ch && rch < 1 ? ro : ve;
  c.fillStyle = cR; c.fillText(((WR.name || 'DROIT').split(' ')[0]).toUpperCase(), 390, 138);
  const nR = ch ? Math.min(ch, 6) : 6, pleins = ch ? Math.floor(rch * nR / ch) : Math.round(rch * nR);
  for (let i = 0; i < nR; i++){ const x = 392 + (i % 3) * 38, y = 164 + Math.floor(i / 3) * 44; c.strokeStyle = cR; c.strokeRect(x, y, 30, 36); if (i < pleins){ c.fillStyle = cR; c.fillRect(x + 4, y + 4, 22, 28); } }
  // lignes de balayage
  c.fillStyle = 'rgba(0,0,0,.28)'; for (let y = 0; y < 256; y += 3) c.fillRect(0, y, 512, 1);
  c.fillStyle = 'rgba(255,255,255,.05)'; c.fillRect(0, (t * 50) % 256, 512, 6);
  CAB.ecrTex.needsUpdate = true;
}

/* ---------- Placer, montrer, libérer ---------- */
// Appelé par le cadrage (js/88-robot-mains-max.js) quand le format ou le niveau change
function cabPlacer(L, forme){
  if (!CAB_REGL.on || !HM.pret) return;
  const cle = [vmCam.aspect.toFixed(3), vmCam.fov.toFixed(2), forme].join();
  if (L.cabine && CAB.cle !== cle){
    cabRetirer();
    hmGr = 151;
    CAB.g = hmCalme(() => cabConstruire(HM, forme));
    hbRoot.add(CAB.g); CAB.cle = cle; CAB.ecrT = 0;
  }
  if (CAB.g) CAB.g.visible = !!L.cabine;
  if (HM.vitre) HM.vitre.visible = !L.cabine;
}
function cabRetirer(){
  if (!CAB.g) return;
  if (CAB.g.parent) CAB.g.parent.remove(CAB.g);
  CAB.g.traverse(o => { if (o.geometry && CAB.geos.indexOf(o.geometry) < 0) o.geometry.dispose(); });
  CAB.geos.forEach(x => x.dispose()); CAB.geos = []; CAB.g = null; CAB.cle = ''; CAB.aig = []; CAB.ecrH = null;
}
function cabLiberer(){
  cabRetirer();
  if (typeof HD !== 'undefined' && HD && HD.tex){ CAB.texs.forEach(t => HD.tex.delete(t)); CAB.mats.forEach(m => HD.matsEnc.delete(m)); }
  CAB.mats.forEach(m => m.dispose()); CAB.texs.forEach(t => t.dispose());
  CAB.mats = []; CAB.texs = []; CAB.M = null; CAB.ecrCv = null; CAB.ecrTex = null; CAB.vitreTex = null; CAB.vitreMat = null; CAB.halos = [];
  cabSoleil(false);
}
// Halo du soleil de js/03 (le « gros rond ») : plus petit et plus doux au maximum, remis en sortant
function cabSoleil(on){
  const B = typeof AMB === 'object' && AMB.base && AMB.base.spr, W = B && typeof WEATHERS === 'object' ? WEATHERS[AMB.weather] || {} : null;
  if (!B || !W) return;
  const R = CAB_REGL.soleil, k = on && R.on ? R : { taille:1, force:1 };
  if (!on && CAB.solK == null) return;
  B.o.material.opacity = B.op * (W.sun != null ? W.sun : 1) * k.force;
  const sc = B.sc * (W.sunSize || 1) * k.taille; B.o.scale.set(sc, sc, 1);
  CAB.solK = on ? 1 : null;
}
// Chaque image (après js/87 et js/88-robot-habitacle-max.js)
function cabImage(dt){
  const max = typeof styleRobotMax === 'function' && styleRobotMax() && MECH.on && (state === 'mech' || state === 'mechover');
  if (!max){ if (CAB.M || CAB.solK != null) cabLiberer(); return; }
  cabSoleil(true);
  const vu = !!(CAB.g && CAB.g.visible && hbRoot.visible);
  // vignettage : le cadre assombrit les bords, pas un rond (valeurs reposées par js/87 à chaque image)
  if (vu && typeof RMX === 'object' && RMX && RMX.actif){
    if (RMX.lentille) RMX.lentille.uniforms.vig.value = RMX_REGL.lentille.vig * CAB_REGL.vig.lentille;
    if (HD && HD.grade) HD.grade.uniforms.vig.value = RMX_REGL.grade.vig * CAB_REGL.vig.grade;
  } else if (typeof RMX === 'object' && RMX && RMX.actif && HD && HD.grade) HD.grade.uniforms.vig.value = RMX_REGL.grade.vig;
  if (HM.pret) cabHalosImage(HM.t);
  // halos des lampadaires de js/36 (des ronds rouges sur l'image HDR de nuit) : reposés par js/36 à chaque image
  if (typeof gfxHaloMat !== 'undefined' && typeof gfxHalos !== 'undefined'){ gfxHaloMat.opacity *= CAB_REGL.halos.force; gfxHalos.forEach(h => { if (h.visible) h.scale.multiplyScalar(CAB_REGL.halos.taille); }); }
  if (!vu) return;
  const t = HM.t;
  CAB.ecrT -= dt; if (CAB.ecrT <= 0){ CAB.ecrT = 1 / CAB_REGL.ecrans; cabEcrans(); }
  // aiguilles : chaleur du minigun et allure du robot
  CAB.aig.forEach(a => {
    const v = a.s < 0 ? clamp(MECH.heat || 0, 0, 1) : clamp(HB.m || 0, 0, 1);
    const ang = 1.2 - v * 2.4 + Math.sin(t * 23 + a.s) * .02;
    a.m.matrix.copy(a.m.userData.base).multiply(_cabRot.makeRotationZ(ang));
  });
  // vitre : moins forte la nuit (la poussière ne brille pas dans le noir)
  const Wt = typeof WEATHERS === 'object' && typeof AMB === 'object' ? WEATHERS[AMB.weather] : null;
  CAB.vitreMat.opacity = Wt && Wt.night ? CAB_REGL.vitre.nuit : CAB_REGL.vitre.jour;
}
const _cabRot = new THREE.Matrix4();
Jeu.on('image', dt => { try { cabImage(dt); } catch (e) { errNote(e); } });

// La cabine est la vue par défaut au maximum : sans préférence gardée, « complet » (dt_mech_vue n'est pas écrit)
try { if (typeof HB === 'object' && store.get('dt_mech_vue', null) == null) HB.vue = 'complet'; } catch (e) { errNote(e); }

// Accès pour les tests automatiques
window.__cabine = { CAB, CAB_REGL, cabFusion, cabFusionGeo, cabPlacer, cabLiberer, cabEcrans, cabSoleil, cabP };
