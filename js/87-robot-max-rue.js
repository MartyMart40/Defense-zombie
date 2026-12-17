'use strict';
/* ================= Robot au maximum : une rue chargée (dossier 133) ================= */
// Seulement quand styleRobotMax() est vrai, et une fois la Haute définition prête (js/58). Chaque nouvelle rue du robot
// (buildWorld) reçoit, jusqu'au fond de la rue :
//   - sur les façades : enseignes lumineuses (néon, quelques-unes grésillent), vitrines, auvents rayés, climatiseurs,
//     escaliers de secours, gouttières, réservoirs d'eau et antennes sur les toits ;
//   - dans la rue : gravats au pied des murs et en tas, blocs de béton, cônes, bornes-fontaines, plaques d'égout,
//     fissures et rapiéçages, feux de circulation (le rouge brille), câbles qui traversent la rue.
// Tout est en instances (peu d'appels de dessin), en matériaux physiques avec les textures d'Amélioré (js/57) et leurs
// cartes de relief (js/58). Hasard à part (rmxR), objets créés avec styleCalme : aucun tirage dans Math.random.
// Rien n'est touché par les tirs (le décor n'est pas dans hitMeshes). Retiré et libéré à chaque rue et en quittant.

const RMXR_REGL = { on:true, prechauffe:false, // préchauffage coupé : en rendu logiciel, la compilation de toute la scène fait planter la page
  enseigne:.6, auvent:.45, vitrine:.75, clim:.5, secours:.35, gravats:420, blocs:16, cones:22, fissures:70, egouts:8, bornes:10 };
const RMXR = { monde:null, objets:[], geos:[], mats:[], texs:[], neons:[], t:0, tEns:{} };
const RMXR_TEXTES = ['PHARMACIE', 'HÔTEL', 'BAR', 'GARAGE', 'ÉPICERIE', 'DÉPANNEUR', 'CAFÉ', 'MOTEL', 'PIZZA', 'BANQUE', 'CINÉMA', 'QUINCAILLERIE', 'TAVERNE', 'BUANDERIE'];
const RMXR_NEONS = ['#ff3a2a', '#2ae8ff', '#ffb02a', '#5aff6a', '#ff4ab8', '#f4f0e0'];
let rmxGr = 1;
const rmxR = () => { rmxGr = (rmxGr * 16807) % 2147483647; return (rmxGr - 1) / 2147483646; };
const rmxE = (a, b) => a + rmxR() * (b - a);
// Niveau de puissance du maximum (js/87-robot-max-puissance) : fois les gravats, blocs, cônes et fissures
const rmxrK = () => typeof rmxPuiss === 'function' ? rmxPuiss().rue : 1;

/* ---------- Matériaux et formes ---------- */
function rmxrMat(o){ const m = new THREE.MeshStandardMaterial(Object.assign({ envMapIntensity:typeof HD_REGL !== 'undefined' ? HD_REGL.env * 1.3 : .7 }, o)); RMXR.mats.push(m); return m; }
function rmxrTexMat(nom, o){
  const c = typeof styleHDCartes === 'function' ? styleHDCartes(nom) : null;
  return rmxrMat(Object.assign({ map:styleTex(nom), normalMap:c ? c.n : null, roughnessMap:c ? c.r : null, roughness:1 }, o));
}
function rmxrGeo(g){ RMXR.geos.push(g); return g; }
function rmxrTex(t){ RMXR.texs.push(t); return t; }
function rmxrAjout(o, ombre){ o.castShadow = ombre !== false; o.receiveShadow = true; world.add(o); RMXR.objets.push(o); return o; }
// Instances : on accumule des matrices par sorte, puis un seul InstancedMesh par sorte
const rmxrO = new THREE.Object3D();
function rmxrLot(){ return []; }
function rmxrPose(lot, x, y, z, sx, sy, sz, ry, rx, rz){
  rmxrO.position.set(x, y, z); rmxrO.rotation.set(rx || 0, ry || 0, rz || 0); rmxrO.scale.set(sx, sy, sz); rmxrO.updateMatrix();
  lot.push(rmxrO.matrix.clone());
}
function rmxrInstances(geo, mat, lot, ombre){
  if (!lot.length) return null;
  const im = new THREE.InstancedMesh(rmxrGeo(geo), mat, lot.length);
  lot.forEach((m, i) => im.setMatrixAt(i, m)); im.instanceMatrix.needsUpdate = true;
  return rmxrAjout(im, ombre);
}

/* ---------- Textures dessinées ---------- */
function rmxrEnseigne(txt, col){
  const cle = txt + col; if (RMXR.tEns[cle]) return RMXR.tEns[cle];
  const t = canvasTex(512, 96, (g, w, h) => {
    g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
    g.globalAlpha = .3; g.fillStyle = col; g.fillRect(8, 8, w - 16, h - 16); g.globalAlpha = 1; // caisson éclairé : se voit de loin
    g.font = 'bold 64px Arial, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.shadowColor = col; g.shadowBlur = 18; g.fillStyle = col; g.fillText(txt, w / 2, h / 2 + 3, w - 30);
    g.shadowBlur = 0; g.fillStyle = 'rgba(255,255,255,.7)'; g.fillText(txt, w / 2, h / 2 + 3, w - 30); // cœur du tube plus blanc
    g.strokeStyle = col; g.lineWidth = 4; g.strokeRect(6, 6, w - 12, h - 12);
  });
  return (RMXR.tEns[cle] = rmxrTex(t));
}
function rmxrRayures(){
  if (RMXR.tRay) return RMXR.tRay;
  return (RMXR.tRay = rmxrTex(canvasTex(128, 32, (g, w, h) => {
    for (let x = 0; x < w; x += 16){ g.fillStyle = (x / 16) % 2 ? '#e8e0d0' : '#a02a22'; g.fillRect(x, 0, 16, h); }
    g.fillStyle = 'rgba(30,20,10,.35)'; g.fillRect(0, h - 6, w, 6);
  })));
}
function rmxrFissures(){
  if (RMXR.tFis) return RMXR.tFis;
  const g0 = rmxGr; rmxGr = 9091;
  const t = canvasTex(256, 256, (g, w, h) => {
    g.clearRect(0, 0, w, h);
    g.fillStyle = 'rgba(20,18,16,.5)'; g.beginPath(); g.ellipse(w / 2, h / 2, 70, 55, .3, 0, 6.3); g.fill(); // rapiéçage
    g.strokeStyle = 'rgba(8,6,5,.95)'; g.lineCap = 'round';
    for (let i = 0; i < 7; i++){
      let x = w / 2 + rmxE(-30, 30), y = h / 2 + rmxE(-30, 30), a = rmxR() * 6.3; g.lineWidth = rmxE(1.5, 3.5); g.beginPath(); g.moveTo(x, y);
      for (let k = 0; k < 9; k++){ a += rmxE(-.7, .7); x += Math.cos(a) * 12; y += Math.sin(a) * 12; g.lineTo(x, y); } g.stroke();
    }
  });
  rmxGr = g0;
  return (RMXR.tFis = rmxrTex(t));
}

/* ---------- Façades ---------- */
// Les bâtiments de buildWorld : boîtes posées au sol, de chaque côté de la rue (|x| >= 17)
function rmxrBatiments(){
  const L = [];
  world.children.forEach(o => {
    const g = o.geometry, p = g && g.parameters;
    if (!o.isMesh || !g || g.type !== 'BoxGeometry' || !p) return;
    if (p.width < 5 || p.height < 3.5 || p.depth < 5 || Math.abs(o.position.x) < 17 || o.position.z > -2) return;
    if (Math.abs(o.position.y - p.height / 2) > .3) return;
    const sg = Math.sign(o.position.x);
    L.push({ sg, fx:o.position.x - sg * p.width / 2, z0:o.position.z + p.depth / 2, z1:o.position.z - p.depth / 2, d:p.depth, h:p.height, x:o.position.x, w:p.width });
  });
  return L;
}
function rmxrFacades(L, maisons, lots){
  const B = rmxrBatiments();
  B.forEach((b, i) => {
    rmxGr = 17 + i * 977 + (L.id || '').length * 131;
    const cz = (b.z0 + b.z1) / 2, sg = b.sg, rot = sg > 0 ? -Math.PI / 2 : Math.PI / 2, ext = (k) => b.fx - sg * k; // ext : vers la rue
    // Vitrine au rez-de-chaussée (verre sombre qui reflète, intérieur faiblement éclairé) et son cadre
    if (!maisons && rmxR() < RMXR_REGL.vitrine){
      const lw = Math.min(b.d * .75, 12);
      rmxrPose(lots.vitre, ext(.06), 1.45, cz, .08, 2.3, lw);
      rmxrPose(lots.cadre, ext(.1), 2.7, cz, .2, .22, lw + .4); rmxrPose(lots.cadre, ext(.1), .2, cz, .25, .4, lw + .4);
    }
    // Enseigne lumineuse au-dessus de la vitrine
    if (rmxR() < RMXR_REGL.enseigne * (maisons ? .3 : 1)){
      const txt = RMXR_TEXTES[Math.floor(rmxR() * RMXR_TEXTES.length)], col = RMXR_NEONS[Math.floor(rmxR() * RMXR_NEONS.length)];
      const lw = Math.min(b.d * .6, 7.5), ht = lw * 96 / 512 * 1.4;
      const m = rmxrMat({ color:0x111111, roughness:.4, metalness:.2, emissive:0xffffff, emissiveMap:rmxrEnseigne(txt, col), emissiveIntensity:4, polygonOffset:true, polygonOffsetFactor:-2, polygonOffsetUnits:-8 }); // devant son caisson, sans scintiller
      if (rmxR() < .55){ // enseigne en drapeau, perpendiculaire au mur : on la voit en avançant dans la rue
        const y = rmxE(4.3, Math.max(4.4, Math.min(b.h - 1.2, 8.5)));
        m.side = THREE.DoubleSide;
        const pl = rmxrAjout(new THREE.Mesh(rmxrGeo(new THREE.PlaneGeometry(2.8, .56)), m), false);
        pl.position.set(ext(1.6), y, cz);
        rmxrPose(lots.metal, ext(1.6), y, cz - .08, 2.95, .7, .1);          // caisson
        rmxrPose(lots.metal, ext(.1), y + .45, cz, .2, .06, .06); rmxrPose(lots.metal, ext(.8), y + .45, cz, 1.6, .05, .05); // potence
      } else {
        const pl = rmxrAjout(new THREE.Mesh(rmxrGeo(new THREE.PlaneGeometry(lw, ht)), m), false);
        pl.position.set(ext(.24), 3.35, cz); pl.rotation.y = rot;
        rmxrPose(lots.metal, ext(.12), 3.35, cz, .2, ht + .15, lw + .15);
      }
      RMXR.neons.push({ m, base:4, gr:rmxR() < .25 ? rmxE(3, 40) : 0, ph:rmxR() * 10 }); // un quart grésille
    }
    // Auvent rayé
    if (rmxR() < RMXR_REGL.auvent){
      const lw = Math.min(b.d * .7, 9);
      rmxrPose(lots.auvent, ext(.8), 2.95, cz + rmxE(-1, 1), 1.7, .06, lw, 0, 0, sg * -.32);
    }
    // Climatiseurs aux fenêtres
    const etages = Math.max(1, Math.floor((b.h - 4) / 3.2));
    for (let e = 0; e < etages; e++) for (let k = 0; k < 3; k++) if (rmxR() < RMXR_REGL.clim * .35)
      rmxrPose(lots.clim, ext(.35), 4.6 + e * 3.2, b.z0 - rmxE(1.2, b.d - 1.2), .7, .55, .85, rmxE(-.05, .05));
    // Escalier de secours (immeubles hauts)
    if (!maisons && b.h > 10 && rmxR() < RMXR_REGL.secours){
      const zc = b.z0 - rmxE(2.5, Math.max(2.6, b.d - 2.5)), lw = 3.4;
      for (let y = 4; y < b.h - 2; y += 3.2){
        rmxrPose(lots.fer, ext(.65), y, zc, 1.2, .06, lw);                       // palier
        rmxrPose(lots.fer, ext(1.22), y + .5, zc, .04, .05, lw);                 // rampe
        rmxrPose(lots.fer, ext(1.22), y + .25, zc, .03, .5, .03); rmxrPose(lots.fer, ext(1.22), y + .25, zc - lw / 2, .03, .5, .03); rmxrPose(lots.fer, ext(1.22), y + .25, zc + lw / 2, .03, .5, .03);
        rmxrPose(lots.fer, ext(.65), y + 1.6, zc, .5, .05, 3.8, 0, .78);          // échelle en biais
      }
    }
    // Gouttière au coin
    rmxrPose(lots.tuyau, ext(.12), b.h / 2, b.z0 - .25, 1, b.h, 1);
    // Sur le toit : réservoir d'eau ou antennes
    if (!maisons){
      const r = rmxR();
      if (r < .3){ rmxrPose(lots.reserv, b.x + rmxE(-1, 1), b.h + 1.9, cz, 1, 1, 1); for (let k = 0; k < 4; k++) rmxrPose(lots.fer, b.x + (k % 2 ? .8 : -.8), b.h + .5, cz + (k < 2 ? .8 : -.8), .1, 1, .1); }
      else if (r < .65){ const n = 1 + Math.floor(rmxR() * 3); for (let k = 0; k < n; k++) rmxrPose(lots.fer, b.x + rmxE(-2, 2), b.h + 2, cz + rmxE(-2, 2), .06, 4 + rmxR() * 3, .06); }
      else rmxrPose(lots.beton, b.x + rmxE(-2, 2), b.h + .6, cz + rmxE(-2, 2), 2.2, 1.2, 1.8); // cage d'escalier ou de machinerie
    }
    // Gravats au pied du mur
    const n = Math.round((3 + Math.floor(rmxR() * 6)) * rmxrK());
    for (let k = 0; k < n; k++){ const s = rmxE(.08, .35); rmxrPose(lots.gravats, ext(rmxE(.2, 2.2)), s * .25, b.z0 - rmxR() * b.d, s * 1.4, s * .6, s * 1.1, rmxR() * 6.3, rmxR() * 3, rmxR() * 3); }
  });
  return B;
}

/* ---------- Rue ---------- */
function rmxrRue(L, lots){
  rmxGr = 5 + (L.id || '').length * 7919;
  // Tas de gravats et morceaux épars
  for (let t = 0; t < 9; t++){ // tas surtout sur les bords de la rue (effondrements)
    const cx = (rmxR() < .5 ? -1 : 1) * rmxE(6, 12), cz = rmxE(-170, -16), n = 14 + Math.floor(rmxR() * 16);
    for (let k = 0; k < n; k++){ const s = rmxE(.06, .38) * (k < 4 ? 1.5 : 1), a = rmxR() * 6.3, r = Math.sqrt(rmxR()) * 2.6; rmxrPose(lots.gravats, cx + Math.cos(a) * r, s * .25 + (2.6 - r) * .1, cz + Math.sin(a) * r * 1.4, s * 1.6, s * .6, s * 1.2, rmxR() * 6.3, rmxR() * 3, rmxR() * 3); }
  }
  for (let k = 0; k < RMXR_REGL.gravats * .4 * rmxrK(); k++){ const s = rmxE(.05, .22); rmxrPose(lots.gravats, rmxE(-12.5, 12.5), s * .3, rmxE(-172, -10), s * 1.3, s, s, rmxR() * 6.3, rmxR() * 3, rmxR() * 3); }
  // Blocs de béton (en travers, renversés)
  for (let k = 0; k < RMXR_REGL.blocs * rmxrK(); k++){
    const x = rmxE(-9, 9), z = rmxE(-165, -18), ry = rmxE(-.6, .6) + (rmxR() < .5 ? 0 : 1.57), tombe = rmxR() < .2;
    rmxrPose(lots.bloc, x, tombe ? .32 : 0, z, 1, 1, 1, ry, 0, tombe ? 1.45 : 0);
    if (rmxR() < .5) rmxrPose(lots.bloc, x + Math.cos(ry) * 3.1, 0, z - Math.sin(ry) * 3.1, 1, 1, 1, ry + rmxE(-.15, .15));
  }
  // Cônes
  for (let k = 0; k < RMXR_REGL.cones * rmxrK(); k++){ const tombe = rmxR() < .3; rmxrPose(lots.cone, rmxE(-11, 11), tombe ? .14 : .36, rmxE(-168, -14), 1, 1, 1, rmxR() * 6.3, tombe ? 1.57 : 0); }
  // Bornes-fontaines sur les trottoirs
  for (let k = 0; k < RMXR_REGL.bornes; k++) rmxrPose(lots.borne, (rmxR() < .5 ? -1 : 1) * 13.6, .55, -14 - k * 16 - rmxR() * 6, 1, 1, 1);
  // Plaques d'égout, fissures et rapiéçages (au sol, sans ombre)
  for (let k = 0; k < RMXR_REGL.egouts; k++) rmxrPose(lots.egout, rmxE(-6, 6), .012, -16 - k * 20 - rmxR() * 8, 1, 1, 1, 0, -Math.PI / 2);
  for (let k = 0; k < RMXR_REGL.fissures * rmxrK(); k++){ const s = rmxE(1.5, 4.5); rmxrPose(lots.fissure, rmxE(-10, 10), .02 + k * .0002, rmxE(-172, -8), s, s, 1, 0, -Math.PI / 2, rmxR() * 6.3); }
}
// Feux de circulation au-dessus de la rue : poteau, bras, boîtier, feu rouge qui brille
function rmxrFeux(lots){
  [-58, -124].forEach((z, i) => {
    const sd = i ? -1 : 1, x0 = sd * 12.6;
    rmxrPose(lots.fer, x0, 3.6, z, .22, 7.2, .22);
    rmxrPose(lots.fer, x0 - sd * 4.2, 7.1, z, 8.4, .16, .16);
    [x0 - sd * 3, x0 - sd * 7.2].forEach(x => {
      rmxrPose(lots.boitier, x, 6.3, z, .45, 1.4, .4);
      rmxrPose(lots.rouge, x, 6.75, z + .21, 1, 1, 1);
    });
  });
}
// Câbles qui traversent la rue, d'une façade à l'autre
function rmxrCables(B){
  const mat = rmxrMat({ color:0x0a0a0a, roughness:.6, metalness:.3 }), V = THREE.Vector3;
  const g = B.filter(b => b.sg < 0), d = B.filter(b => b.sg > 0);
  for (let k = 0; k < 9; k++){
    const a = g[Math.floor(rmxR() * g.length)], b = d[Math.floor(rmxR() * d.length)]; if (!a || !b) return;
    const za = a.z0 - rmxR() * a.d, zb = Math.max(b.z1, Math.min(b.z0, za + rmxE(-6, 6)));
    const ya = Math.min(a.h - .5, rmxE(6, 11)), yb = Math.min(b.h - .5, rmxE(6, 11));
    const p0 = new V(a.fx, ya, za), p1 = new V(b.fx, yb, zb), mid = p0.clone().lerp(p1, .5); mid.y -= rmxE(.8, 2.2);
    const m = new THREE.Mesh(rmxrGeo(new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(p0, mid, p1), 20, .025 * (typeof rmxPuiss === 'function' ? rmxPuiss().cable : 1), 4, false)), mat);
    rmxrAjout(m).receiveShadow = false;
  }
}

/* ---------- Poser, retirer ---------- */
// Les textures dessinées (enseignes, rayures, fissures) restent d'une rue à l'autre : libérées seulement en quittant
// le maximum (tout). styleHDOublier (js/58) : la Haute définition ne garde plus de référence à ce qui est libéré.
const rmxrOublier = o => { if (typeof styleHDOublier === 'function') styleHDOublier(o); };
function rmxrRetirer(tout){
  RMXR.objets.forEach(o => { if (o.parent) o.parent.remove(o); if (o.isInstancedMesh && o.dispose) o.dispose(); });
  RMXR.geos.forEach(g => g.dispose()); RMXR.mats.forEach(m => { rmxrOublier(m); m.dispose(); });
  RMXR.objets = []; RMXR.geos = []; RMXR.mats = []; RMXR.neons = []; RMXR.monde = null;
  if (tout){ RMXR.texs.forEach(t => { rmxrOublier(t); t.dispose(); }); RMXR.texs = []; RMXR.tEns = {}; RMXR.tRay = null; RMXR.tFis = null; }
}
function rmxrPoser(){
  const L = STY.L; if (!L || !world) return;
  const maisons = L.style === 'houses';
  const lots = {}; ['vitre', 'cadre', 'metal', 'auvent', 'clim', 'fer', 'tuyau', 'reserv', 'beton', 'gravats', 'bloc', 'cone', 'borne', 'egout', 'fissure', 'boitier', 'rouge'].forEach(k => { lots[k] = rmxrLot(); });
  const B = rmxrFacades(L, maisons, lots);
  rmxrRue(L, lots); rmxrFeux(lots); rmxrCables(B);
  const box = () => new THREE.BoxGeometry(1, 1, 1);
  // Bloc de béton « New Jersey » : profil évasé à la base
  const pr = new THREE.Shape(); pr.moveTo(-.3, 0); pr.lineTo(.3, 0); pr.lineTo(.3, .08); pr.lineTo(.12, .3); pr.lineTo(.1, .82); pr.lineTo(-.1, .82); pr.lineTo(-.12, .3); pr.lineTo(-.3, .08); pr.closePath();
  const bloc = new THREE.ExtrudeGeometry(pr, { depth:3, bevelEnabled:false }); bloc.translate(0, 0, -1.5); bloc.rotateY(Math.PI / 2);
  const reserv = new THREE.CylinderGeometry(1.2, 1.2, 2.6, 16); const toitR = new THREE.ConeGeometry(1.3, .7, 16); toitR.translate(0, 1.65, 0);
  const res = typeof THREE.BufferGeometryUtils === 'object' && THREE.BufferGeometryUtils.mergeBufferGeometries ? THREE.BufferGeometryUtils.mergeBufferGeometries([reserv, toitR]) : reserv;
  if (res !== reserv){ reserv.dispose(); toitR.dispose(); } else toitR.dispose();
  const cone = new THREE.ConeGeometry(.2, .72, 12); const borne = new THREE.CylinderGeometry(.16, .2, 1.1, 10);
  const beton = rmxrTexMat('crasse', { color:0x8c8880 }), fer = rmxrTexMat('crasse', { color:0x2a2c2e, metalness:.75, roughness:1 });
  rmxrInstances(box(), rmxrMat({ color:0x05080b, roughness:.05, metalness:.6, emissive:0x2a1a0a, emissiveIntensity:.6, polygonOffset:true, polygonOffsetFactor:-1, polygonOffsetUnits:-4 }), lots.vitre, false);
  rmxrInstances(box(), fer, lots.cadre); rmxrInstances(box(), fer, lots.metal); rmxrInstances(box(), fer, lots.fer); rmxrInstances(box(), fer, lots.boitier);
  rmxrInstances(box(), rmxrMat({ map:rmxrRayures(), roughness:.85, side:THREE.DoubleSide }), lots.auvent);
  rmxrInstances(box(), rmxrTexMat('crasse', { color:0x9a9a94, metalness:.5 }), lots.clim);
  rmxrInstances(new THREE.CylinderGeometry(.07, .07, 1, 6), fer, lots.tuyau);
  rmxrInstances(res, rmxrTexMat('bois', { color:0x6a5040 }), lots.reserv);
  rmxrInstances(box(), beton, lots.beton);
  rmxrInstances(new THREE.DodecahedronGeometry(1, 0), rmxrTexMat('crasse', { color:0x5e5852 }), lots.gravats);
  rmxrInstances(bloc, beton, lots.bloc);
  rmxrInstances(cone, rmxrMat({ color:0xff5a10, roughness:.5, emissive:0x200800 }), lots.cone);
  rmxrInstances(borne, rmxrMat({ color:0xb01a12, roughness:.45, metalness:.3 }), lots.borne);
  rmxrInstances(new THREE.CircleGeometry(.6, 20), rmxrMat({ color:0x1a1a1a, roughness:.4, metalness:.85, polygonOffset:true, polygonOffsetFactor:-2 }), lots.egout, false);
  rmxrInstances(new THREE.PlaneGeometry(1, 1), rmxrMat({ map:rmxrFissures(), transparent:true, depthWrite:false, roughness:.9, polygonOffset:true, polygonOffsetFactor:-1 }), lots.fissure, false);
  rmxrInstances(new THREE.CircleGeometry(.14, 16), rmxrMat({ color:0x200000, emissive:0xff2010, emissiveIntensity:5 }), lots.rouge, false);
  RMXR.monde = world;
}
const rmxrVeut = () => RMXR_REGL.on && typeof styleRobotMax === 'function' && styleRobotMax() && typeof HD !== 'undefined' && HD.pret && !HD.casse && STY.orig.length > 0;
function rmxrMaj(){
  if (!rmxrVeut()){ if (RMXR.monde || RMXR.texs.length) rmxrRetirer(true); return; }
  if (RMXR.monde !== world) rmxrRetirer(false);
  if (!RMXR.monde){
    styleCalme(rmxrPoser);
    // Préchauffage pendant la bannière de la rue : les nuanceurs des nouveaux matériaux sont compilés ici, pas en plein combat
    if (RMXR_REGL.prechauffe) try { styleCalme(() => renderer.compile(scene, camera)); } catch (e) { errNote(e); }
  }
}
Jeu.on('image', dt => {
  try {
    RMXR.t -= dt || 0;
    if (RMXR.t <= 0){ RMXR.t = .25; rmxrMaj(); }
    // Néons qui grésillent (calculé, pas tiré au hasard)
    const t = STY.t, N = RMXR.neons;
    for (let i = 0; i < N.length; i++){ const n = N[i]; n.m.emissiveIntensity = n.gr ? n.base * (Math.sin(t * n.gr + n.ph) > -.6 ? 1 : .08) * (Math.sin(t * 1.7 + n.ph) > -.85 ? 1 : .1) : n.base; }
  } catch (e) { errNote(e); rmxrRetirer(true); }
});

// Accès pour les tests automatiques
window.__rmxr = { RMXR, RMXR_REGL, rmxrMaj, rmxrRetirer, rmxrBatiments };
