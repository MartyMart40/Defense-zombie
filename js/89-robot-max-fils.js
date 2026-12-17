'use strict';
/* ================= Robot au maximum : le robot arrache les fils et les poteaux en passant (dossier 144) ================= */
// Seulement quand styleRobotMax() est vrai (style Ultra, ordi, mode robot) et la Haute définition prête. Visuel seulement :
// les fils, câbles, poteaux et feux ne sont ni des obstacles ni des cibles (rien dans hitMeshes, rien que le jeu relit).
//   - Câbles qui traversent la rue (js/87-robot-max-rue.js) et fils qui traversent (js/59-graphismes-decor.js) : quand le
//     robot arrive dessus (plus bas que son toit), le câble se tend sur l'avant de l'habitacle, puis casse : éclair bleu,
//     gerbes d'étincelles au point de rupture et aux attaches, étincelles qui glissent sur la vitre, à-coup dans l'habitacle
//     (dosé par « Secousses »). Les deux moitiés fouettent puis pendent le long des façades (cordes à la Verlet).
//   - Lampadaires (js/03-scene.js, fusionnés par js/03-scene-fusion.js) : si le robot frôle le bord de la rue, le poteau
//     penche ou se couche, sa lampe crache des étincelles et s'éteint ; ses fils (js/59) se détendent et entraînent ceux des
//     portées voisines, qui pendent plus bas et se balancent. Au milieu de la rue, rien ne casse.
//   - Feux de circulation sur potence (js/87) : la potence tourne sous le choc, les feux touchés tombent, rebondissent et
//     s'éteignent. Cônes (js/87) : bottés par les pieds du robot.
// Les pièces d'origine sont cachées (maillage du câble, triangles du lampadaire dans le décor fusionné, instances des feux
// et des cônes) et remises à la rue suivante, en quittant le robot ou en changeant de style. Réserves de taille fixe,
// rien d'alloué par image (sauf au début d'une rue). Hasard à part (rxfR), objets créés dans rxfCalme : aucun tirage dans
// Math.random. Appels de dessin : au plus 7 (cordes, métal, verre, feux allumés, cônes, étincelles, traînées), chacun
// seulement s'il a quelque chose à dessiner. Étincelles hors du miroir de la rue mouillée et des passes à matériau imposé.

const RXF_REGL = {
  on: true,            // interrupteur général (tests, captures avant et après)
  largeur: 4.2,        // demi-largeur du robot à la hauteur des épaules et du toit (m), autour de MECH.x
  haut: 8.4,           // haut du robot (toit de l'habitacle, mât) : un câble plus bas est pris
  vitre: 5.6,          // hauteur où le câble pris se couche sur l'avant de l'habitacle (haut de la vitre, vu de la caméra à 5,4 m)
  avant: 1.6,          // l'avant du robot, devant la caméra (m)
  pieds: 1.9,          // demi-largeur des pieds : un cône plus près est botté
  tension: .42,        // durée de la tension avant la rupture (s)
  cordes: 48, points: 24, iter: 10, amorti: .99, gravite: 9.8,
  poteau: { pousse: .7, couche: 1.45, penche: .42, glisse: .3, mou: 1.06 },
  feu: { tourne: 1.2, penche: .1 },
  pieces: 96, verres: 48, allumes: 16, cones: 24, debris: 24, etincelles: 900,
  coup: 1.6,           // à-coup de l'habitacle à la rupture (fois le coup d'un pas, js/40)
  lumiere: true, lum: 40, // éclair : vraie lumière bleue (une seule, ajoutée en entrant)
  eclat: 5             // force des couleurs des étincelles (au-dessus de 1 : l'éclat les prend)
};

/* ---------- Hasard propre (Park et Miller) ---------- */
let rxfG = 14409;
const rxfR = () => { rxfG = (rxfG * 16807) % 2147483647; return (rxfG - 1) / 2147483646; };
const rxfH = (a, b) => a + (b - a) * rxfR();
function rxfCalme(fn){ const R = Math.random; Math.random = rxfR; try { return fn(); } finally { Math.random = R; } }

const RXF = { actif: false, monde: null, refR: null, refD: null, wz: 0, t: 0, lumI: 0,
  cables: [], fils: [], poteaux: [], feux: [], cones: [], caches: [], tris: [], inst: [], halos: [],
  M: null, n: { cable: 0, poteau: 0, feu: 0, cone: 0 } };

/* ---------- Réserves (faites au chargement, sans objet Three.js) ---------- */
const rxfEp = () => ({ t: 0, x: 0, y: 0, z: 0, p: null, ox: 0, oy: 0, oz: 0 }); // épingle : 0 libre, 1 fixe, 2 sur un poteau
const RXF_C = (() => {
  const L = [], P = RXF_REGL.points, F = () => new Float32Array(P);
  for (let i = 0; i < RXF_REGL.cordes; i++) L.push({ on: 0, n: 0, x: F(), y: F(), z: F(), px: F(), py: F(), pz: F(), rest: 1, a: rxfEp(), b: rxfEp(), tens: -1, src: null, faceA: 0, faceB: 0 });
  return L;
})();
const RXF_E = (() => {
  const N = RXF_REGL.etincelles, F = () => new Float32Array(N);
  return { N, x: F(), y: F(), z: F(), vx: F(), vy: F(), vz: F(), age: F(), vie: F(), s: F(), sorte: new Uint8Array(N), vitre: new Uint8Array(N), on: new Uint8Array(N), k: 0 };
})();
const RXF_D = (() => {
  const L = [];
  for (let i = 0; i < RXF_REGL.debris; i++) L.push({ on: 0, k: 0, x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, q: new THREE.Quaternion(), qa: new THREE.Quaternion(), w: new THREE.Vector3(), sol: .21, allume: 0, repos: 0, verre: 0 });
  return L;
})();
const _xV = new THREE.Vector3(), _xV2 = new THREE.Vector3(), _xP = new THREE.Vector3(), _xS = new THREE.Vector3(), _xQ = new THREE.Quaternion(), _xQ2 = new THREE.Quaternion();
const _xM = new THREE.Matrix4(), _xHaut = new THREE.Vector3(0, 1, 0), _xX = new THREE.Vector3(1, 0, 0), _xZero = new THREE.Matrix4().makeScale(0, 0, 0);

/* ---------- Objets Three.js : créés en entrant, libérés en sortant ---------- */
const RXF_VS = `attribute vec4 aCol; attribute float aSize; uniform float uEch; varying vec4 vC;
void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * mv;
  gl_PointSize = clamp(aSize * uEch / max(.1, -mv.z), 1.0, 300.0); vC = aCol; }`;
const RXF_FS = `varying vec4 vC; void main(){ vec2 d = gl_PointCoord - .5; float r = dot(d, d) * 4.0; if (r > 1.0) discard;
  float a = exp(-r * 3.5) * (1.0 - r); gl_FragColor = vec4(vC.rgb * a * vC.a, 0.0); }`;
const RXF_VSL = 'attribute vec4 aCol; varying vec4 vC; void main(){ gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); vC = aCol; }';
const RXF_FSL = 'varying vec4 vC; void main(){ gl_FragColor = vec4(vC.rgb * vC.a, 0.0); }';
function rxfMatAdd(vs, fs, u){
  return new THREE.ShaderMaterial({ uniforms: u || {}, vertexShader: vs, fragmentShader: fs, transparent: true, depthWrite: false, depthTest: true,
    blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, toneMapped: false, fog: false });
}
function rxfCreer(){
  const R = RXF_REGL, env = typeof HD_REGL !== 'undefined' ? HD_REGL.env * 1.3 : .7;
  const std = o => new THREE.MeshStandardMaterial(Object.assign({ envMapIntensity: env }, o));
  const corde = new THREE.CylinderGeometry(.026, .026, 1, 5, 1, true), boite = new THREE.BoxGeometry(1, 1, 1);
  const rond = new THREE.CircleGeometry(.14, 14), cone = new THREE.ConeGeometry(.2, .72, 12);
  const M = { geos: [corde, boite, rond, cone], mats: [] };
  const inst = (geo, mat, n, ombre) => {
    const im = new THREE.InstancedMesh(geo, mat, n); im.count = 0; im.visible = false; im.frustumCulled = false;
    im.castShadow = ombre; im.receiveShadow = true; im.userData.keep = true; M.mats.push(mat); scene.add(im); return im;
  };
  M.corde = inst(corde, std({ color: 0x0b0b0b, roughness: .6, metalness: .3 }), R.cordes * (R.points - 1), true);
  M.metal = inst(boite, std({ color: 0x2a2c2e, roughness: .55, metalness: .7 }), R.pieces, true);
  M.verre = inst(boite, std({ color: 0x1a1512, roughness: .35, metalness: .2 }), R.verres, true);
  M.rouge = inst(rond, std({ color: 0x200000, emissive: 0xff2010, emissiveIntensity: 5 }), R.allumes, false);
  M.cone = inst(cone, std({ color: 0xff5a10, roughness: .5, emissive: 0x200800 }), R.cones, true);
  // Étincelles : une tête ronde (points) et une traînée (segments), en couleurs fortes, ajoutées à l'image
  const N = R.etincelles, attr = (k, n) => { const a = new THREE.BufferAttribute(new Float32Array(n * k), k); a.setUsage(THREE.DynamicDrawUsage); return a; };
  const gp = new THREE.BufferGeometry(); gp.setAttribute('position', attr(3, N)); gp.setAttribute('aCol', attr(4, N)); gp.setAttribute('aSize', attr(1, N)); gp.setDrawRange(0, 0);
  const gl = new THREE.BufferGeometry(); gl.setAttribute('position', attr(3, N * 2)); gl.setAttribute('aCol', attr(4, N * 2)); gl.setDrawRange(0, 0);
  M.geos.push(gp, gl);
  const mp = rxfMatAdd(RXF_VS, RXF_FS, { uEch: { value: 400 } }), ml = rxfMatAdd(RXF_VSL, RXF_FSL);
  M.mats.push(mp, ml);
  M.pts = new THREE.Points(gp, mp); M.lig = new THREE.LineSegments(gl, ml); M.nE = 0;
  [M.pts, M.lig].forEach(o => {
    o.frustumCulled = false; o.visible = false; o.renderOrder = 5; o.userData.keep = true; scene.add(o);
    // Seulement dans l'image de la caméra du jeu : ni le miroir de la rue mouillée (js/61), ni les passes à matériau imposé
    o.onBeforeRender = (r, sc, cam, g) => { g.setDrawRange(0, cam === camera && !sc.overrideMaterial ? (o === M.lig ? M.nE * 2 : M.nE) : 0); };
  });
  M.lum = R.lumiere && rxfPuiss().lumFils ? new THREE.PointLight(0xa8ccff, 0, 34, 2) : null;
  if (M.lum){ M.lum.userData.keep = true; scene.add(M.lum); }
  return M;
}
function rxfDetruire(){
  const M = RXF.M; if (!M) return;
  [M.corde, M.metal, M.verre, M.rouge, M.cone, M.pts, M.lig, M.lum].forEach(o => { if (o && o.parent) o.parent.remove(o); if (o && o.isInstancedMesh && o.dispose) o.dispose(); });
  M.geos.forEach(g => g.dispose()); M.mats.forEach(m => m.dispose());
  RXF.M = null;
}

/* ---------- Trouver les fils, câbles, poteaux, feux et cônes de la rue ---------- */
const rxfTube = o => o && o.isMesh && o.geometry && o.geometry.type === 'TubeGeometry' && o.geometry.parameters && o.geometry.parameters.path && o.geometry.parameters.path.v2;
const rxfPres = (a, b, e) => Math.abs(a - b) < (e || .02);
function rxfScanner(){
  RXF.monde = world; RXF.wz = world.position.z;
  RXF.refR = typeof RMXR === 'object' ? RMXR.objets : null; RXF.refD = typeof DECOR === 'object' ? DECOR.objets : null;
  RXF.cables = []; RXF.fils = []; RXF.poteaux = []; RXF.feux = []; RXF.cones = [];
  const cable = (o, src) => { const c = o.geometry.parameters.path; return { o, src, v0: c.v0, v1: c.v1, v2: c.v2, etat: 0, corde: null }; };
  (RXF.refR || []).forEach(o => { if (rxfTube(o)) RXF.cables.push(cable(o, 87)); });
  (RXF.refD || []).forEach(o => {
    if (!rxfTube(o)) return;
    const e = cable(o, 59);
    if (Math.sign(e.v0.x) !== Math.sign(e.v2.x)) RXF.cables.push(e); else { e.sd = Math.sign(e.v0.x); RXF.fils.push(e); }
  });
  // Lampadaires : poteau à x = ±14, bras et tête vers la rue (js/03-scene.js) ; tetes garde la position de chaque tête
  (world.userData.tetes || []).forEach((p, i) => {
    const sd = Math.sign(p[0]) || 1;
    RXF.poteaux.push({ i, sd, x: sd * 14, z: p[2], etat: 0, th: 0, om: 0, max: 0, dx: 0, dz: 0, ax: 0, az: 0, base: 0, q: new THREE.Quaternion(), sol: 0 });
  });
  // Feux de circulation et cônes de js/87 : retrouvés dans les lots d'instances par leurs dimensions
  const poles = [], bras = [], boites = [], lentilles = [];
  (RXF.refR || []).forEach(o => {
    if (!o.isInstancedMesh || !o.geometry) return;
    const t = o.geometry.type, p = o.geometry.parameters || {};
    for (let i = 0; i < o.count; i++){
      o.getMatrixAt(i, _xM); _xM.decompose(_xP, _xQ, _xS);
      const ref = { im: o, i, mat: _xM.clone(), x: _xP.x, y: _xP.y, z: _xP.z };
      if (t === 'ConeGeometry' && rxfPres(p.radius, .2) && rxfPres(p.height, .72)) RXF.cones.push(Object.assign(ref, { etat: 0 }));
      else if (t === 'CircleGeometry' && rxfPres(p.radius, .14)) lentilles.push(ref);
      else if (t === 'BoxGeometry'){
        if (rxfPres(_xS.x, .22) && rxfPres(_xS.y, 7.2) && rxfPres(_xS.z, .22)) poles.push(ref);
        else if (rxfPres(_xS.x, 8.4) && rxfPres(_xS.y, .16) && rxfPres(_xS.z, .16)) bras.push(ref);
        else if (rxfPres(_xS.x, .45) && rxfPres(_xS.y, 1.4) && rxfPres(_xS.z, .4)) boites.push(ref);
      }
    }
  });
  poles.forEach(pl => {
    const sd = Math.sign(pl.x) || 1, arm = bras.find(b => rxfPres(b.z, pl.z, .1));
    if (!arm) return;
    const F = { sd, x0: pl.x, z: pl.z, pole: pl, bras: arm, etat: 0, yaw: 0, yawV: 0, lean: 0, q: new THREE.Quaternion(), boites: [] };
    boites.filter(b => rxfPres(b.z, pl.z, .1)).forEach(b => {
      const l = lentilles.find(r => rxfPres(r.z, b.z + .21, .1) && rxfPres(r.x, b.x, .1)) || null;
      F.boites.push({ ref: b, lens: l, d: Math.abs(b.x - pl.x), att: 1, phi: 0, phiV: 0 });
    });
    RXF.feux.push(F);
  });
}

/* ---------- Cacher et remettre les pièces d'origine ---------- */
function rxfCacher(o){ if (o && o.visible){ o.visible = false; RXF.caches.push(o); } }
function rxfCacherInst(ref){
  if (!ref || ref.cache) return;
  ref.cache = true; ref.im.setMatrixAt(ref.i, _xZero); ref.im.instanceMatrix.needsUpdate = true; RXF.inst.push(ref);
}
// Lampadaire fusionné : les triangles dont les trois sommets sont dans la boîte du poteau, du bras et de la tête sont
// écrasés en un point (copie gardée pour les remettre)
function rxfCacherPoteau(p){
  const x0 = Math.min(p.sd * 12.3, p.sd * 14.2), x1 = Math.max(p.sd * 12.3, p.sd * 14.2), z0 = p.z - .26, z1 = p.z + .26;
  const dans = (a, j, o) => { const x = a[j] + o.x, y = a[j + 1] + o.y, z = a[j + 2] + o.z; return x >= x0 && x <= x1 && y >= -.02 && y <= 7.12 && z >= z0 && z <= z1; };
  let n = 0;
  world.children.forEach(m => {
    if (!m.isMesh || !m.userData.fusion || !m.geometry || !m.geometry.attributes.position || m.geometry.index) return;
    const P = m.geometry.attributes.position, a = P.array, o = m.position, idx = [];
    for (let j = 0; j + 8 < a.length; j += 9) if (dans(a, j, o) && dans(a, j + 3, o) && dans(a, j + 6, o)) idx.push(j);
    if (!idx.length) return;
    const sauve = new Float32Array(idx.length * 9);
    idx.forEach((j, k) => { for (let c = 0; c < 9; c++) sauve[k * 9 + c] = a[j + c]; for (let c = 3; c < 9; c++) a[j + c] = a[j + c % 3]; });
    P.needsUpdate = true; RXF.tris.push({ m, idx, sauve }); n += idx.length;
  });
  return n;
}
function rxfRemettre(){
  const meme = RXF.monde && RXF.monde === world;
  RXF.caches.forEach(o => { o.visible = true; });
  RXF.inst.forEach(r => { r.cache = false; if (r.im.parent){ r.im.setMatrixAt(r.i, r.mat); r.im.instanceMatrix.needsUpdate = true; } });
  if (meme) RXF.tris.forEach(t => { const a = t.m.geometry.attributes.position.array; t.idx.forEach((j, k) => { for (let c = 0; c < 9; c++) a[j + c] = t.sauve[k * 9 + c]; }); t.m.geometry.attributes.position.needsUpdate = true; });
  if (typeof gfxHalos !== 'undefined') RXF.halos.forEach(i => { if (gfxHalos[i]) gfxHalos[i].userData.on = true; });
  RXF.caches = []; RXF.inst = []; RXF.tris = []; RXF.halos = [];
}
function rxfVider(){
  rxfRemettre();
  RXF_C.forEach(c => { c.on = 0; c.src = null; c.a.p = c.b.p = null; });
  RXF_D.forEach(d => { d.on = 0; });
  RXF_E.on.fill(0);
  RXF.cables = []; RXF.fils = []; RXF.poteaux = []; RXF.feux = []; RXF.cones = [];
  RXF.monde = null; RXF.refR = RXF.refD = null; RXF.lumI = 0;
}

/* ---------- Étincelles ---------- */
// sorte : 0 bleu-blanc, 1 blanc chaud, 2 éclair (gros halo bref), 3 lampe qui court-circuite (chaude)
function rxfEtin(x, y, z, vx, vy, vz, vie, s, sorte, vitre){
  const E = RXF_E, N = E.N; let i = -1;
  for (let k = 0; k < 48; k++){ const j = (E.k + k) % N; if (!E.on[j]){ i = j; break; } }
  if (i < 0) i = E.k;
  E.k = (i + 1) % N;
  E.on[i] = 1; E.x[i] = x; E.y[i] = y; E.z[i] = z; E.vx[i] = vx; E.vy[i] = vy; E.vz[i] = vz; E.age[i] = 0; E.vie[i] = vie; E.s[i] = s; E.sorte[i] = sorte; E.vitre[i] = vitre ? 1 : 0;
}
// Niveau de puissance du maximum (js/87-robot-max-puissance) : complet si le fichier manque
const rxfPuiss = () => typeof rmxPuiss === 'function' ? rmxPuiss() : { fils:1, lumFils:true };
function rxfGerbe(x, y, z, n, f, sorte){
  n = Math.round(n * rxfPuiss().fils);
  for (let k = 0; k < n; k++){
    const a = rxfR() * 6.283, u = rxfH(-.4, 1), r = Math.sqrt(1 - u * u), v = rxfH(2, 9) * f;
    rxfEtin(x, y, z, Math.cos(a) * r * v, u * v + 1.5, Math.sin(a) * r * v, rxfH(.35, 1.1), rxfH(.022, .05), rxfR() < .35 ? 1 : sorte, false);
  }
  rxfEtin(x, y, z, 0, 0, 0, .22, 2.2 * f, 2, false); rxfEtin(x, y, z, 0, 0, 0, .08, .9 * f, 1, false);
}
function rxfEclair(x, y, z, I){
  RXF.lumI = Math.max(RXF.lumI, I); const L = RXF.M && RXF.M.lum; if (L) L.position.set(x, y, z + world.position.z);
}
function rxfVitre(X, n){
  const zc = MECH_CAM.z - world.position.z - 1.05;
  for (let k = 0; k < n; k++) rxfEtin(X + rxfH(-1.1, 1.1), rxfH(4.9, 5.8), zc, rxfH(-.5, .5), rxfH(-2.6, -.6), 0, rxfH(.4, 1), rxfH(.012, .025), rxfR() < .5 ? 0 : 1, true);
}
function rxfCoup(k){
  if (typeof HB !== 'object' || !HB || typeof HB_BAL !== 'object') return;
  const sec = typeof hbSec === 'function' ? hbSec() : true;
  HB.dip = Math.max(HB.dip || 0, (sec ? HB_BAL.on : HB_BAL.off).coup * RXF_REGL.coup * (k || 1));
}

/* ---------- Cordes (Verlet) ---------- */
function rxfCorde(){ for (let i = 0; i < RXF_C.length; i++) if (!RXF_C[i].on) return RXF_C[i]; return null; }
const rxfBez = (e, t, k) => { const u = 1 - t; return u * u * e.v0[k] + 2 * u * t * e.v1[k] + t * t * e.v2[k]; };
// Une corde qui prend la place exacte d'un fil d'origine (courbe de Bézier), épinglée à ses deux bouts
function rxfCordeDe(e, n){
  const c = rxfCorde(); if (!c) return null;
  n = Math.min(RXF_REGL.points, n);
  c.on = 1; c.n = n; c.tens = -1; c.src = e; c.mou = 0; let L = 0;
  for (let i = 0; i < n; i++){
    const t = i / (n - 1);
    c.x[i] = c.px[i] = rxfBez(e, t, 'x'); c.y[i] = c.py[i] = rxfBez(e, t, 'y'); c.z[i] = c.pz[i] = rxfBez(e, t, 'z');
    if (i) L += Math.hypot(c.x[i] - c.x[i - 1], c.y[i] - c.y[i - 1], c.z[i] - c.z[i - 1]);
  }
  c.rest = L / (n - 1);
  const ep = (P, v) => { P.t = 1; P.x = v.x; P.y = v.y; P.z = v.z; P.p = null; };
  ep(c.a, e.v0); ep(c.b, e.v2);
  c.faceA = Math.abs(e.v0.x) > 16 ? e.v0.x : 0; c.faceB = Math.abs(e.v2.x) > 16 ? e.v2.x : 0;
  rxfCacher(e.o); e.corde = c;
  return c;
}
// Position d'un point attaché à un poteau couché ou penché (ox, oy, oz : dans le repère du poteau debout)
function rxfSurPoteau(p, ox, oy, oz, out){
  out.set(ox, oy, oz).applyQuaternion(p.q);
  out.x += p.x - p.dx * p.base; out.z += p.z - p.dz * p.base;
  return out;
}
function rxfEpingles(c){
  for (let k = 0; k < 2; k++){
    const P = k ? c.b : c.a; if (!P.t) continue;
    const i = k ? c.n - 1 : 0;
    if (P.t === 2 && P.p){ rxfSurPoteau(P.p, P.ox, P.oy, P.oz, _xV); c.x[i] = _xV.x; c.y[i] = _xV.y; c.z[i] = _xV.z; }
    else { c.x[i] = P.x; c.y[i] = P.y; c.z[i] = P.z; }
  }
}
function rxfCordePas(c, dt, X, W, zF){
  const n = c.n, g = RXF_REGL.gravite * dt * dt, am = RXF_REGL.amorti, X0 = c.x, Y0 = c.y, Z0 = c.z;
  for (let i = 0; i < n; i++){
    const vx = (X0[i] - c.px[i]) * am, vy = (Y0[i] - c.py[i]) * am, vz = (Z0[i] - c.pz[i]) * am;
    c.px[i] = X0[i]; c.py[i] = Y0[i]; c.pz[i] = Z0[i];
    X0[i] += vx; Y0[i] += vy - g; Z0[i] += vz;
  }
  const pa = c.a.t ? 0 : 1, pb = c.b.t ? 0 : 1, tire = c.tens >= 0, yv = RXF_REGL.vitre, ht = RXF_REGL.haut + .5;
  for (let it = 0; it < RXF_REGL.iter; it++){
    rxfEpingles(c);
    for (let i = 0; i < n - 1; i++){
      const fa = i === 0 ? pa : 1, fb = i + 1 === n - 1 ? pb : 1, s = fa + fb; if (!s) continue;
      const dx = X0[i + 1] - X0[i], dy = Y0[i + 1] - Y0[i], dz = Z0[i + 1] - Z0[i], d = Math.sqrt(dx * dx + dy * dy + dz * dz) || 1e-6;
      const f = (d - c.rest) / d / s;
      if (fa){ X0[i] += dx * f; Y0[i] += dy * f; Z0[i] += dz * f; }
      if (fb){ X0[i + 1] -= dx * f; Y0[i + 1] -= dy * f; Z0[i + 1] -= dz * f; }
    }
    // Câble pris par le robot : poussé devant l'habitacle et couché sur le haut de la vitre
    if (tire) for (let i = 1; i < n - 1; i++) if (Math.abs(X0[i] - X) < W + .3 && Y0[i] < ht){
      if (Z0[i] > zF) Z0[i] = zF;
      Y0[i] += (yv - Y0[i]) * Math.min(1, dt * 9); // couché sur l'avant de l'habitacle, à la hauteur du haut de la vitre
    }
  }
  rxfEpingles(c);
  // Sol (frottement) et façades (les moitiés pendent le long du mur)
  for (let i = 0; i < n; i++){
    if (Y0[i] < .03){ Y0[i] = .03; c.px[i] = X0[i] - (X0[i] - c.px[i]) * .6; c.pz[i] = Z0[i] - (Z0[i] - c.pz[i]) * .6; }
    const f = X0[i] < 0 ? c.faceA < 0 ? c.faceA : c.faceB < 0 ? c.faceB : 0 : c.faceB > 0 ? c.faceB : c.faceA > 0 ? c.faceA : 0;
    if (f && Math.abs(X0[i]) > Math.abs(f) - .05) X0[i] = f - Math.sign(f) * .05;
  }
}
// Rupture : la corde se coupe au plus près du robot, les deux moitiés fouettent vers leur attache
function rxfRompre(c, X){
  const n = c.n; let k = 2, best = 1e9;
  for (let i = 2; i < n - 3; i++){ const d = Math.abs(c.x[i] - X); if (d < best){ best = d; k = i; } }
  const bx = c.x[k], by = c.y[k], bz = c.z[k];
  const c2 = rxfCorde();
  if (c2){
    const m = n - k - 1;
    c2.on = 1; c2.n = m; c2.tens = -1; c2.src = c.src; c2.rest = c.rest; c2.mou = c.mou;
    for (let i = 0; i < m; i++){ c2.x[i] = c.x[k + 1 + i]; c2.y[i] = c.y[k + 1 + i]; c2.z[i] = c.z[k + 1 + i]; c2.px[i] = c.px[k + 1 + i]; c2.py[i] = c.py[k + 1 + i]; c2.pz[i] = c.pz[k + 1 + i]; }
    c2.a.t = 0; c2.a.p = null; Object.assign(c2.b, c.b); c2.faceA = 0; c2.faceB = c.faceB;
    rxfFouet(c2, 0, 1);
  }
  c.n = k + 1; c.tens = -1; c.b.t = 0; c.b.p = null; c.faceB = 0;
  rxfFouet(c, k, -1);
  return [bx, by, bz];
}
function rxfFouet(c, i0, sens){
  // i0 : bout libre ; sens : vers l'attache (+1 index croissants, -1 décroissants)
  const ia = sens > 0 ? c.n - 1 : 0, ax = c.x[ia] - c.x[i0], az = c.z[ia] - c.z[i0], l = Math.hypot(ax, az) || 1, dt = 1 / 60;
  for (let j = 0; j < 5; j++){
    const i = i0 + j * sens; if (i < 0 || i >= c.n) break;
    const f = (1 - j / 5) * rxfH(6, 10);
    c.px[i] = c.x[i] - (ax / l * f) * dt; c.py[i] = c.y[i] - rxfH(2.5, 5) * (1 - j / 5) * dt; c.pz[i] = c.z[i] - (az / l * f + rxfH(-1, 1)) * dt;
  }
}

/* ---------- Les contacts ---------- */
function rxfCables(dt, X, W, zF, zR){
  const H = RXF_REGL.haut;
  for (let k = 0; k < RXF.cables.length; k++){
    const e = RXF.cables[k];
    if (e.etat === 0){
      const dxs = e.v2.x - e.v0.x; if (Math.abs(dxs) < 1) continue;
      const tc = Math.min(1, Math.max(0, (X - e.v0.x) / dxs)), zc = rxfBez(e, tc, 'z');
      if (zc < zF || zc > zR + 1) continue; // pas encore atteint (ou déjà derrière)
      let ymin = rxfBez(e, tc, 'y');
      for (let s = -1; s <= 1; s += 2){ const t = Math.min(1, Math.max(0, (X + s * W - e.v0.x) / dxs)); ymin = Math.min(ymin, rxfBez(e, t, 'y')); }
      if (ymin >= H) continue;
      const c = rxfCordeDe(e, e.src === 87 ? 22 : 18); if (!c) continue;
      e.etat = 1; c.tens = 0; RXF.n.cable++;
      const y = Math.min(ymin, RXF_REGL.vitre);
      for (let j = 0; j < 10; j++) rxfEtin(X + rxfH(-W, W) * .5, y, zF, rxfH(-2, 2), rxfH(0, 3), rxfH(-1, 2), rxfH(.2, .5), rxfH(.02, .04), 0, false);
      rxfVitre(X, 6); rxfCoup(.4);
    } else if (e.etat === 1 && e.corde){
      const c = e.corde; c.tens += dt;
      if (c.tens >= RXF_REGL.tension){
        const p = rxfRompre(c, X); e.etat = 2;
        rxfGerbe(p[0], p[1], p[2], 70, 1.2, 0); rxfVitre(X, 26);
        [e.v0, e.v2].forEach(v => rxfGerbe(v.x, v.y, v.z, 26, .8, 0));
        rxfEclair(p[0], p[1], p[2] + .5, RXF_REGL.lum); rxfCoup(1);
      }
    }
  }
}
function rxfFilCorde(w){ return w.corde && w.corde.on && w.corde.src === w ? w.corde : rxfCordeDe(w, 14); }
const rxfBout = (w, p) => rxfPres(w.v0.z, p.z, .15) && Math.sign(w.v0.x) === p.sd ? 'a' : rxfPres(w.v2.z, p.z, .15) && Math.sign(w.v2.x) === p.sd ? 'b' : null;
function rxfPoteauCasse(p, X){
  p.etat = 1; RXF.n.poteau++;
  rxfCacherPoteau(p);
  if (typeof gfxHalos !== 'undefined' && gfxHalos[p.i]){ gfxHalos[p.i].userData.on = false; RXF.halos.push(p.i); }
  const P = RXF_REGL.poteau, couche = p.i % 3 !== 1;
  p.max = couche ? P.couche : P.penche; p.om = P.pousse * rxfH(.85, 1.2); p.th = 0; p.base = 0;
  let dx = p.sd * rxfH(.35, .6), dz = -1; const l = Math.hypot(dx, dz); dx /= l; dz /= l;
  p.dx = dx; p.dz = dz; p.ax = dz; p.az = -dx; // axe : haut × direction de la chute
  p.q.identity();
  rxfGerbe(p.x - p.sd * 1.3, 6.9, p.z, 34, .9, 3); rxfGerbe(p.x - p.sd * .8, 7, p.z, 16, .7, 0);
  rxfEclair(p.x - p.sd * 1.3, 6.6, p.z, RXF_REGL.lum * .7); rxfCoup(.6);
  // Fil qui traverse la rue depuis ce poteau (js/59) : son bout suit le poteau (intact, il devient une corde détendue)
  RXF.cables.forEach(e => {
    if (e.src !== 59) return;
    [e.v0, e.v2].forEach(v => {
      if (Math.sign(v.x) !== p.sd || !rxfPres(v.z, p.z, .15) || Math.abs(Math.abs(v.x) - 14) > .3) return;
      if (e.etat === 0 && rxfCordeDe(e, 18)) e.etat = 3;
      RXF_C.forEach(c => {
        if (!c.on || c.src !== e) return;
        [c.a, c.b].forEach(E => { if (E.t === 1 && rxfPres(E.x, v.x) && rxfPres(E.z, v.z)){ E.t = 2; E.p = p; E.ox = v.x - p.x; E.oy = v.y; E.oz = 0; } });
      });
    });
  });
  // Fils de ce poteau : l'attache suit le poteau ; portées suivantes : elles pendent plus bas et se balancent
  RXF.fils.forEach(w => {
    const bout = rxfBout(w, p); if (!bout) return;
    const c = rxfFilCorde(w); if (!c) return;
    const E = c[bout], v = bout === 'a' ? w.v0 : w.v2;
    E.t = 2; E.p = p; E.ox = v.x - p.x; E.oy = v.y; E.oz = 0;
    const loin = bout === 'a' ? w.v2.z : w.v0.z;
    RXF.fils.forEach(w2 => {
      if (w2 === w || w2.sd !== p.sd || !(rxPresZ(w2, loin)) || rxfBout(w2, p)) return;
      const c2 = rxfFilCorde(w2); if (!c2 || c2.mou) return;
      c2.mou = 1; c2.rest *= P.mou;
      for (let i = 1; i < c2.n - 1; i++){ const s = Math.sin(Math.PI * i / (c2.n - 1)); c2.px[i] -= p.sd * s * .05; c2.pz[i] += s * .02; }
    });
  });
}
const rxPresZ = (w, z) => rxfPres(w.v0.z, z, .15) || rxfPres(w.v2.z, z, .15);
function rxfPoteaux(dt, X, W, zF, zR){
  for (let k = 0; k < RXF.poteaux.length; k++){
    const p = RXF.poteaux[k];
    if (p.etat === 0){
      const reach = p.sd > 0 ? X + W : -(X - W);
      if (reach >= 12.4 && p.z >= zF && p.z <= zR + 1.5) rxfPoteauCasse(p, X);
      continue;
    }
    if (p.etat !== 1) continue;
    const P = RXF_REGL.poteau;
    if (p.max < 1){ p.om += ((p.max - p.th) * 26 - p.om * 6) * dt; if (Math.abs(p.max - p.th) < .004 && Math.abs(p.om) < .02) p.etat = 2; }
    else {
      p.om += 2.1 * Math.sin(Math.max(.06, p.th)) * dt; p.base = Math.min(P.glisse, p.base + dt * .8);
      if (p.th + p.om * dt >= p.max){
        if (p.om > .5 && !p.sol){ p.sol = 1; rxfSurPoteau(p, -p.sd * 1.3, 6.9, 0, _xV2); rxfGerbe(_xV2.x, Math.max(.2, _xV2.y), _xV2.z, 22, .7, 3); rxfCoup(.35); }
        p.th = p.max; p.om = -p.om * .22; if (Math.abs(p.om) < .12){ p.om = 0; p.etat = 2; }
      }
    }
    p.th += p.om * dt;
    p.q.setFromAxisAngle(_xV.set(p.ax, 0, p.az), p.th);
  }
}
function rxfFeux(dt, X, W, zF, zR){
  const R = RXF_REGL.feu;
  for (let k = 0; k < RXF.feux.length; k++){
    const F = RXF.feux[k], ar = F.sd > 0 ? [F.x0 - 8.4, F.x0] : [F.x0, F.x0 + 8.4];
    if (F.etat === 0 && RXF_REGL.haut > 7.02 && X + W > ar[0] && X - W < ar[1] && F.z >= zF && F.z <= zR + 1.5){
      F.etat = 1; RXF.n.feu++;
      F.yawV = -F.sd * 3.2; rxfCacherInst(F.pole); rxfCacherInst(F.bras);
      F.boites.forEach(b => { rxfCacherInst(b.ref); rxfCacherInst(b.lens); b.phiV = rxfH(-3, -1.5); });
      const xc = Math.max(ar[0], Math.min(ar[1], X));
      rxfGerbe(xc, 7.1, F.z, 30, .9, 0); rxfEclair(xc, 7, F.z, RXF_REGL.lum * .6); rxfCoup(.7);
    }
    if (F.etat === 0) continue;
    // Potence qui tourne sous le choc (ressort amorti) et penche un peu
    F.yawV += ((-F.sd * R.tourne - F.yaw) * 9 - F.yawV * 2.6) * dt; F.yaw += F.yawV * dt;
    F.lean += (R.penche - F.lean) * Math.min(1, dt * 3);
    _xQ.setFromAxisAngle(_xHaut, F.yaw); _xQ2.setFromAxisAngle(_xV.set(-1, 0, -F.sd * .3).normalize(), F.lean); F.q.multiplyQuaternions(_xQ2, _xQ);
    F.boites.forEach(b => {
      if (!b.att) return;
      b.phiV += (-b.phi * 14 - b.phiV * 1.2 - F.yawV * .2) * dt; b.phi += b.phiV * dt;
      rxfFeuBoite(F, b, _xP, _xQ);
      if (Math.abs(_xP.x - X) < W + .23 && _xP.z >= zF && _xP.z <= zR + 1.5) rxfFeuTombe(F, b, _xP, _xQ);
    });
  }
}
// Position et orientation d'un feu accroché au bras (balancé de phi autour du bras)
function rxfFeuBoite(F, b, pos, q){
  _xQ2.setFromAxisAngle(_xX, b.phi); q.multiplyQuaternions(F.q, _xQ2);
  pos.set(0, -.7, 0).applyQuaternion(_xQ2); pos.x += -F.sd * b.d; pos.y += 7.0;
  pos.applyQuaternion(F.q); pos.x += F.x0; pos.z += F.z;
  return pos;
}
function rxfDebris(){ for (let i = 0; i < RXF_D.length; i++) if (!RXF_D[i].on) return RXF_D[i]; return null; }
function rxfFeuTombe(F, b, pos, q){
  b.att = 0; const d = rxfDebris(); if (!d) return;
  d.on = 1; d.k = 0; d.x = pos.x; d.y = pos.y; d.z = pos.z; d.vx = rxfH(-1.5, 1.5); d.vy = rxfH(.5, 2); d.vz = rxfH(-4, -2); d.q.copy(q);
  d.w.set(rxfH(-5, 5), rxfH(-2, 2), rxfH(-5, 5)); d.sol = .21; d.allume = rxfH(.5, .9); d.repos = 0; d.verre = b.lens ? 1 : 0;
  d.qa.setFromAxisAngle(_xV.set(0, 0, 1), Math.PI / 2).premultiply(_xQ2.setFromAxisAngle(_xHaut, rxfH(0, 6.28)));
  rxfGerbe(pos.x, pos.y + .7, pos.z, 18, .7, 0);
}
function rxfCones(X, zR){
  const pf = RXF_REGL.pieds;
  for (let k = 0; k < RXF.cones.length; k++){
    const c = RXF.cones[k]; if (c.etat || Math.abs(c.x - X) > pf || c.z < zR - 1.2 || c.z > zR + .6) continue;
    c.etat = 1; RXF.n.cone++; rxfCacherInst(c);
    const d = rxfDebris(); if (!d) continue;
    c.mat.decompose(_xP, _xQ, _xS);
    d.on = 1; d.k = 1; d.x = c.x; d.y = Math.max(.36, c.y); d.z = c.z; d.vx = Math.sign(c.x - X || 1) * rxfH(1, 3.5); d.vy = rxfH(2.5, 5); d.vz = rxfH(-9, -5);
    d.q.copy(_xQ); d.w.set(rxfH(-12, 12), rxfH(-4, 4), rxfH(-12, 12)); d.sol = .2; d.allume = 0; d.repos = 0; d.verre = 0;
    d.qa.setFromAxisAngle(_xV.set(1, 0, 0), Math.PI / 2).premultiply(_xQ2.setFromAxisAngle(_xHaut, rxfH(0, 6.28)));
  }
}
function rxfDebrisPas(dt){
  for (let i = 0; i < RXF_D.length; i++){
    const d = RXF_D[i]; if (!d.on || d.repos) continue;
    d.vy -= 9.8 * dt; d.x += d.vx * dt; d.y += d.vy * dt; d.z += d.vz * dt;
    if (d.allume > 0) d.allume -= dt;
    if (d.y <= d.sol){
      d.y = d.sol;
      if (d.vy < -1.5){ d.vy = -d.vy * .32; d.vx *= .6; d.vz *= .6; d.w.multiplyScalar(.5); if (d.k === 0) rxfGerbe(d.x, d.y + .2, d.z, 6, .4, 1); }
      else { d.vy = 0; d.vx *= Math.exp(-6 * dt); d.vz *= Math.exp(-6 * dt); d.q.slerp(d.qa, Math.min(1, dt * 8)); d.w.multiplyScalar(Math.exp(-8 * dt)); if (Math.abs(d.vx) + Math.abs(d.vz) < .05) d.repos = 1; }
    }
    const wl = d.w.length();
    if (wl > 1e-3){ _xQ.setFromAxisAngle(_xV.copy(d.w).multiplyScalar(1 / wl), wl * dt); d.q.premultiply(_xQ); }
  }
}

/* ---------- Écrire ce qui est dessiné ---------- */
function rxfPiece(im, n, px, py, pz, q, sx, sy, sz){
  if (n >= im.instanceMatrix.count) return n;
  _xS.set(sx, sy, sz); _xV.set(px, py, pz); _xM.compose(_xV, q, _xS); im.setMatrixAt(n, _xM); return n + 1;
}
function rxfEcrire(lin){
  const M = RXF.M, wz = world.position.z;
  [M.corde, M.metal, M.verre, M.rouge, M.cone, M.pts, M.lig].forEach(o => { o.position.z = wz; });
  // Cordes : un cylindre par segment
  let n = 0; const cap = M.corde.instanceMatrix.count;
  for (let k = 0; k < RXF_C.length; k++){
    const c = RXF_C[k]; if (!c.on) continue;
    for (let i = 0; i < c.n - 1 && n < cap; i++){
      _xV.set(c.x[i + 1] - c.x[i], c.y[i + 1] - c.y[i], c.z[i + 1] - c.z[i]); const l = _xV.length(); if (l < 1e-4) continue;
      _xV.multiplyScalar(1 / l); _xQ.setFromUnitVectors(_xHaut, _xV);
      _xP.set((c.x[i] + c.x[i + 1]) / 2, (c.y[i] + c.y[i + 1]) / 2, (c.z[i] + c.z[i + 1]) / 2); _xS.set(1, l + .02, 1);
      _xM.compose(_xP, _xQ, _xS); M.corde.setMatrixAt(n++, _xM);
    }
  }
  rxfMaj(M.corde, n);
  // Poteaux, potences, feux, cônes
  let nm = 0, nv = 0, nr = 0, nc = 0;
  for (let k = 0; k < RXF.poteaux.length; k++){
    const p = RXF.poteaux[k]; if (!p.etat) continue;
    rxfSurPoteau(p, 0, 3.5, 0, _xP); nm = rxfPiece(M.metal, nm, _xP.x, _xP.y, _xP.z, p.q, .2, 7, .2);
    rxfSurPoteau(p, -p.sd * .7, 7, 0, _xP); nm = rxfPiece(M.metal, nm, _xP.x, _xP.y, _xP.z, p.q, 1.6, .15, .3);
    rxfSurPoteau(p, -p.sd * 1.3, 6.9, 0, _xP); nv = rxfPiece(M.verre, nv, _xP.x, _xP.y, _xP.z, p.q, .6, .15, .4);
  }
  for (let k = 0; k < RXF.feux.length; k++){
    const F = RXF.feux[k]; if (!F.etat) continue;
    _xP.set(0, 3.6, 0).applyQuaternion(F.q); nm = rxfPiece(M.metal, nm, _xP.x + F.x0, _xP.y, _xP.z + F.z, F.q, .22, 7.2, .22);
    _xP.set(-F.sd * 4.2, 7.1, 0).applyQuaternion(F.q); nm = rxfPiece(M.metal, nm, _xP.x + F.x0, _xP.y, _xP.z + F.z, F.q, 8.4, .16, .16);
    F.boites.forEach(b => {
      if (!b.att) return;
      rxfFeuBoite(F, b, _xP2, _xQ); nm = rxfPiece(M.metal, nm, _xP2.x, _xP2.y, _xP2.z, _xQ, .45, 1.4, .4);
      if (b.lens){ _xV2.set(0, .45, .21).applyQuaternion(_xQ).add(_xP2); nr = rxfPiece(M.rouge, nr, _xV2.x, _xV2.y, _xV2.z, _xQ, 1, 1, 1); }
    });
  }
  for (let i = 0; i < RXF_D.length; i++){
    const d = RXF_D[i]; if (!d.on) continue;
    if (d.k === 1){ nc = rxfPiece(M.cone, nc, d.x, d.y, d.z, d.q, 1, 1, 1); continue; }
    nm = rxfPiece(M.metal, nm, d.x, d.y, d.z, d.q, .45, 1.4, .4);
    if (d.verre){
      _xV2.set(0, .45, .21).applyQuaternion(d.q); _xV2.x += d.x; _xV2.y += d.y; _xV2.z += d.z;
      // Le feu clignote en tombant, puis s'éteint
      if (d.allume > 0 && Math.sin(RXF.t * 40 + i) > -.3) nr = rxfPiece(M.rouge, nr, _xV2.x, _xV2.y, _xV2.z, d.q, 1, 1, 1);
      else nv = rxfPiece(M.verre, nv, _xV2.x, _xV2.y, _xV2.z, d.q, .26, .26, .02);
    }
  }
  rxfMaj(M.metal, nm); rxfMaj(M.verre, nv); rxfMaj(M.rouge, nr); rxfMaj(M.cone, nc);
  // Étincelles : tête et traînée ; bleu-blanc qui tourne à l'orange en refroidissant
  const E = RXF_E, P = M.pts.geometry.attributes, Lg = M.lig.geometry.attributes, g = RXF_REGL.eclat, cv = v => lin ? Math.pow(v, 2.2) : v;
  let ne = 0;
  for (let i = 0; i < E.N; i++){
    if (!E.on[i]) continue;
    const a = E.age[i] / E.vie[i], so = E.sorte[i];
    let r, gg, b, al = so === 2 ? (1 - a) * (1 - a) : 1 - a * a;
    if (so === 2){ r = .75; gg = .88; b = 1; al *= 1.6; }
    else if (so === 3){ r = 1; gg = .72 - a * .3; b = .35 - a * .25; }
    else { const h = Math.max(0, a - .45) * 1.8, w = so === 1 ? .8 : .42; r = w + (1 - w) * h; gg = (so === 1 ? .9 : .72) - h * .3; b = 1 - h * .85; } // bleu-blanc, puis orange en refroidissant
    r = cv(r) * g; gg = cv(gg) * g; b = cv(b) * g;
    P.position.setXYZ(ne, E.x[i], E.y[i], E.z[i]); P.aCol.setXYZW(ne, r, gg, b, al); P.aSize.setX(ne, E.s[i] * (so === 2 ? 1 - a * .5 : 1.2 - a * .7));
    const kq = so === 2 ? 0 : .06;
    Lg.position.setXYZ(ne * 2, E.x[i], E.y[i], E.z[i]); Lg.position.setXYZ(ne * 2 + 1, E.x[i] - E.vx[i] * kq, E.y[i] - E.vy[i] * kq, E.z[i] - E.vz[i] * kq);
    Lg.aCol.setXYZW(ne * 2, r, gg, b, so === 2 ? 0 : al); Lg.aCol.setXYZW(ne * 2 + 1, 0, 0, 0, 0);
    ne++;
  }
  M.nE = ne; M.pts.visible = M.lig.visible = ne > 0;
  if (ne){
    P.position.updateRange.count = ne * 3; P.aCol.updateRange.count = ne * 4; P.aSize.updateRange.count = ne;
    Lg.position.updateRange.count = ne * 6; Lg.aCol.updateRange.count = ne * 8;
    [P.position, P.aCol, P.aSize, Lg.position, Lg.aCol].forEach(at => { at.updateRange.offset = 0; at.needsUpdate = true; });
    const h = renderer.domElement.height || 720;
    M.pts.material.uniforms.uEch.value = h / (2 * Math.tan(camera.fov * Math.PI / 360));
  }
  if (M.lum) M.lum.intensity = RXF.lumI;
}
const _xP2 = new THREE.Vector3();
function rxfMaj(im, n){ im.count = n; im.visible = n > 0; if (n){ const A = im.instanceMatrix; A.updateRange.offset = 0; A.updateRange.count = n * 16; A.needsUpdate = true; } }
function rxfEtinPas(dt, dz){
  const E = RXF_E;
  for (let i = 0; i < E.N; i++){
    if (!E.on[i]) continue;
    E.age[i] += dt; if (E.age[i] >= E.vie[i]){ E.on[i] = 0; continue; }
    if (E.vitre[i]){ E.z[i] -= dz; E.x[i] += E.vx[i] * dt; E.y[i] += E.vy[i] * dt; E.vy[i] -= 1.2 * dt; continue; } // collées à la vitre : suivent le robot
    if (E.sorte[i] === 2) continue;
    const fr = Math.exp(-1.8 * dt);
    E.vx[i] *= fr; E.vz[i] *= fr; E.vy[i] = E.vy[i] * fr - 9.8 * dt;
    E.x[i] += E.vx[i] * dt; E.y[i] += E.vy[i] * dt; E.z[i] += E.vz[i] * dt;
    if (E.y[i] < .02){ E.y[i] = .02; E.vy[i] *= -.3; E.vx[i] *= .5; E.vz[i] *= .5; }
  }
}

/* ---------- Chaque image ---------- */
function rxfActif(){
  return RXF_REGL.on && typeof styleRobotMax === 'function' && !!styleRobotMax() && typeof MECH === 'object' && MECH.on && !!world
    && typeof HD !== 'undefined' && !!HD.pret && !HD.casse;
}
function rxfPret(){
  const d59 = typeof DECOR !== 'object' || DECOR.monde === world;
  const d87 = typeof RMXR !== 'object' || typeof rmxrVeut !== 'function' || !rmxrVeut() || RMXR.monde === world;
  return d59 && d87;
}
function rxfSortir(){ rxfVider(); rxfDetruire(); RXF.actif = false; }
function rxfImage(dt){
  dt = Math.min(.05, dt || 0);
  if (!rxfActif()){ if (RXF.actif) rxfSortir(); return; }
  if (!RXF.actif){ RXF.actif = true; RXF.M = rxfCalme(rxfCreer); }
  // Nouvelle rue, ou décor d'origine refait : tout est remis et repris de zéro
  if (RXF.monde && (RXF.monde !== world || RXF.refR !== (typeof RMXR === 'object' ? RMXR.objets : null) || RXF.refD !== (typeof DECOR === 'object' ? DECOR.objets : null))) rxfVider();
  if (!RXF.monde && rxfPret()) rxfScanner();
  if (!RXF.monde){ rxfEcrire(false); return; }
  const lin = typeof rxLin === 'function' && rxLin();
  const wz = world.position.z, dz = wz - RXF.wz; RXF.wz = wz;
  const pause = MECH.paused || state !== 'mech' || dt <= 0;
  if (!pause){
    RXF.t += dt;
    const X = MECH.x, W = RXF_REGL.largeur, zR = MECH_CAM.z - wz, zF = zR - RXF_REGL.avant;
    rxfCables(dt, X, W, zF, zR); rxfPoteaux(dt, X, W, zF, zR); rxfFeux(dt, X, W, zF, zR); rxfCones(X, zR);
    for (let k = 0; k < RXF_C.length; k++) if (RXF_C[k].on) rxfCordePas(RXF_C[k], dt, X, W, zF);
    rxfDebrisPas(dt); rxfEtinPas(dt, Math.abs(dz) < 5 ? dz : 0);
    RXF.lumI *= Math.exp(-11 * dt); if (RXF.lumI < .05) RXF.lumI = 0;
  }
  rxfEcrire(lin);
}
Jeu.on('image', dt => { try { rxfImage(dt); } catch (e) { errNote(e); try { rxfSortir(); } catch (e2) { errNote(e2); } } });

// Accès pour les tests automatiques et les captures
window.__robotMaxFils = { RXF, RXF_REGL, RXF_C, RXF_E, RXF_D, rxfImage, rxfVider, rxfSortir, rxfActif, rxfScanner, rxfBez,
  get cordes(){ return RXF_C.filter(c => c.on).length; }, get etincelles(){ let n = 0; for (let i = 0; i < RXF_E.N; i++) if (RXF_E.on[i]) n++; return n; },
  get appels(){ const M = RXF.M; return M ? [M.corde, M.metal, M.verre, M.rouge, M.cone, M.pts, M.lig].filter(o => o.visible).length : 0; } };
