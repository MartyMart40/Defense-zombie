'use strict';
/* ================= Robot au maximum : les vrais arbres et la brise (dossier 141) ================= */
// Seulement quand styleRobotMax() est vrai : les arbres en cônes et en boules de tree() (js/03-scene.js) sont remplacés à
// l'écran par ceux de modeles/arbres.glb (docs/modeles-arbres.md). tree() garde ce qu'il a déjà tiré dans TREES (position,
// taille, espèce, couleur : aucun tirage de plus) et marque ses deux maillages (userData.arbres), cachés ici et remis en
// quittant. Sapin vers sapin_a ou sapin_b, feuillu vers feuillu_a, feuillu_b ou (rarement) arbre_mort, choisis par la
// position ; échelle = hauteur du jeu / hauteur du modèle ; feuillage teinté par instance d'après TREE_PAL.leaf.
// Plus un buisson et des touffes d'herbe au pied de certains arbres. Versions éloignées au-delà de RMXA_REGL.loin, refaites
// avec le défilement de la rue (cœur commun de js/87-robot-max-decor.js : famille « arbres », lots mdlInstances, matériaux
// copiés pour ne pas toucher ceux du module). Interrupteur : RMXD_REGL.arbres (coupé en léger : 3,8 Mo pour quelques arbres).
// Brise et lumière à travers les feuilles : ajout au nuanceur (comme essais/arbres.html), aussi dans le matériau d'ombre.
// SSAO (js/58) : sa passe des normales remplace tous les matériaux et ignorerait la découpe des feuilles (halos carrés) ;
// pendant le maximum, le feuillage y est retiré puis redessiné seul avec sa découpe (RMXA.ssao, remis en quittant).
// Visuel seulement ; aucun tirage dans Math.random (création dans styleCalme, choix par hachage de la position).

const RMXA_REGL = { loin:38, buisson:.45, herbes:2, mort:.08, vent:1, clair:1.9, nuitLoin:.4, translucide:.12 };
const RMXA = { U:{ uTemps:{ value:0 }, uVent:{ value:1 }, uSoleilVue:{ value:new THREE.Vector3(0, .3, -1) }, uSoleilCoul:{ value:new THREE.Color() } },
  feuilles:[], profs:[], vars:[], ssao:null, couche:7, nuit:null, v:new THREE.Vector3() };
const RMXA_H = { sapin_a:6.9, sapin_b:7.6, feuillu_a:5.6, feuillu_b:5.1, arbre_mort:5.4, buisson:1.2, herbes:.75 };

/* ---------- Brise (nuanceur) ---------- */
const RMXA_VENT = [
  '#include <begin_vertex>',
  '{',
  '  vec3 bI = vec3(0.0);',
  '  #ifdef USE_INSTANCING',
  '    bI = vec3(instanceMatrix[3][0], instanceMatrix[3][1], instanceMatrix[3][2]);',
  '  #endif',
  '  float hV = max(position.y, 0.0);',
  '  float wV = hV * hV * 0.0032 * uVent;',
  '  float ph = bI.x * 0.21 + bI.z * 0.17;',
  '  float sV = sin(uTemps * 1.15 + ph) * 0.65 + sin(uTemps * 2.05 + ph * 1.6) * 0.35;',
  '  transformed.x += sV * wV;',
  '  transformed.z += sin(uTemps * 0.83 + ph * 1.3) * wV * 0.45;',
  '  #ifdef FEUILLAGE',
  '    float fl = sin(uTemps * 6.5 + dot(position, vec3(4.1, 3.3, 5.7)) + ph) * 0.03 * uVent * clamp(hV * 0.5, 0.0, 1.0);',
  '    transformed += normal * fl;',
  '  #endif',
  '}'].join('\n');
// sorte : 'c' couleur, 'p' profondeur (ombres), 'n' normales (passe de la SSAO)
function rmxaVent(mat, feuillage, sorte){
  const U = RMXA.U;
  mat.onBeforeCompile = function(sh){
    sh.uniforms.uTemps = U.uTemps; sh.uniforms.uVent = U.uVent;
    sh.vertexShader = (feuillage ? '#define FEUILLAGE\n' : '') + 'uniform float uTemps;\nuniform float uVent;\n' + sh.vertexShader.replace('#include <begin_vertex>', RMXA_VENT);
    if (sorte === 'n'){
      sh.fragmentShader = sh.fragmentShader.replace('#include <dithering_fragment>', '#include <dithering_fragment>\n  gl_FragColor = vec4(normalize(normal) * 0.5 + 0.5, 1.0);');
    } else if (feuillage && sorte === 'c'){
      sh.uniforms.uSoleilVue = U.uSoleilVue; sh.uniforms.uSoleilCoul = U.uSoleilCoul;
      sh.fragmentShader = 'uniform vec3 uSoleilVue;\nuniform vec3 uSoleilCoul;\n' + sh.fragmentShader
        .replace('#include <alphatest_fragment>',
          '{ vec3 nG = normalize(cross(dFdx(vViewPosition), dFdy(vViewPosition)));\n' +
          '  diffuseColor.a *= smoothstep(0.06, 0.32, abs(dot(nG, normalize(vViewPosition)))); }\n#include <alphatest_fragment>')
        .replace('#include <normal_fragment_begin>', THREE.ShaderChunk.normal_fragment_begin.replace('normal = normal * faceDirection;', ''))
        .replace('#include <aomap_fragment>', 'reflectedLight.directSpecular *= 0.2; reflectedLight.indirectSpecular *= 0.4;\n#include <aomap_fragment>')
        .replace('#include <tonemapping_fragment>',
          '{ float tr = pow(max(dot(normalize(-vViewPosition), uSoleilVue), 0.0), 8.0);\n' +
          '  gl_FragColor.rgb += diffuseColor.rgb * uSoleilCoul * tr; }\n#include <tonemapping_fragment>');
    }
  };
  if (feuillage && sorte === 'c') mat.extensions = Object.assign(mat.extensions || {}, { derivatives:true });
  mat.customProgramCacheKey = () => 'rmxa-' + (feuillage ? 'f' : 'b') + sorte;
  mat.needsUpdate = true;
}
// Une fois par matériau du modèle : découpe, deux faces, brise ; matériau d'ombre et variante « normales »
// État par matériau gardé à part (pas dans userData : Material.clone recopie userData par JSON, et un matériau qu'on y
// mettrait serait sérialisé avec ses images à chaque copie)
const RMXA_ETAT = new WeakMap(), RMXA_NORM = new WeakMap(), RMXA_MAT = new WeakMap();
function rmxaPreparer(mat){
  let u = RMXA_ETAT.get(mat); if (!u){ u = {}; RMXA_ETAT.set(mat, u); }
  if (!u.rmxa){
    u.rmxa = true;
    u.feuillage = mat.alphaTest > 0 || (!!mat.map && !/^(ecorce|ecorce_sapin|souche_coupe)$/.test(mat.name));
    if (u.feuillage){ mat.alphaTest = .45; mat.transparent = false; mat.side = THREE.DoubleSide; }
    if (mat.name === 'feuilles' || mat.name === 'loin_feuilles') mat.color.setRGB(1, 1, 1); // teinte par instance
    if (/^loin/.test(mat.name)) u.base = mat.color.clone();
    rmxaVent(mat, u.feuillage, 'c');
  }
  if (!u.prof){
    u.prof = new THREE.MeshDepthMaterial({ depthPacking:THREE.RGBADepthPacking, map:u.feuillage ? mat.map : null, alphaTest:u.feuillage ? .45 : 0 });
    u.prof.userData.keep = true; rmxaVent(u.prof, u.feuillage, 'p'); RMXA.profs.push(mat);
  }
  if (u.feuillage && !u.norm){ u.norm = mat.clone(); u.norm.userData = { keep:true }; rmxaVent(u.norm, true, 'n'); RMXA.vars.push(mat); }
  return u;
}
// Feuillage : couleur du jeu (sombre, faite pour des formes sans texture) rendue plus claire pour l'image presque blanche
const rmxaHsl = {};
function rmxaTeinte(hex){
  const c = new THREE.Color(hex); c.getHSL(rmxaHsl);
  c.setHSL(rmxaHsl.h, Math.min(1, rmxaHsl.s * 1.1), Math.min(.62, rmxaHsl.l * RMXA_REGL.clair));
  return c.convertSRGBToLinear();
}

/* ---------- Pose ---------- */
const RMXA_SORTES = ['sapin_a', 'sapin_b', 'feuillu_a', 'feuillu_b', 'arbre_mort', 'buisson', 'herbes'];
function rmxaPrep(part){
  const c = rmxdCopie(part.mat); part.mesh.material = c;
  const u = rmxaPreparer(c);
  part.mesh.customDepthMaterial = u.prof;
  if (u.feuillage){ RMXA_NORM.set(part.mesh, u.norm); RMXA.feuilles.push(part.mesh); }
}
function rmxaPoser(F){
  const T = typeof TREES !== 'undefined' ? TREES : [];
  if (!T.length){ world.children.forEach(o => { if (o.userData && o.userData.arbres) rmxdCacher(F, o); }); F.items = []; return; }
  const S = {}, blanc = new THREE.Color(1, 1, 1); RMXA_SORTES.forEach(n => { S[n] = []; });
  T.forEach(t => {
    const h = rmxdHache(t.x, t.z), h2 = rmxdHache(t.z * 1.7, t.x * .9);
    let sorte, ht;
    if (t.sapin){ sorte = h < .5 ? 'sapin_a' : 'sapin_b'; ht = t.h + .75 * t.sc; }
    else { sorte = h < RMXA_REGL.mort ? 'arbre_mort' : h < .55 ? 'feuillu_a' : 'feuillu_b'; ht = t.h + 2.6 * t.sc; }
    S[sorte].push({ x:t.x, z:t.z, ry:t.ry, s:ht / RMXA_H[sorte], col:t.sapin ? blanc : rmxaTeinte(t.col) });
    // Au pied : un buisson (une fois sur deux environ) et des touffes d'herbe, hors de la rue
    const sd = Math.sign(t.x) || 1;
    if (h2 < RMXA_REGL.buisson) S.buisson.push({ x:t.x + sd * (.8 + h2), z:t.z + (h2 - .2) * 5, ry:h2 * 40, s:.8 + h2, col:blanc });
    for (let k = 0; k < RMXA_REGL.herbes; k++){ const a = (h + k * .37) * 6.28; S.herbes.push({ x:t.x + Math.cos(a) * 1.3 + sd * .4, z:t.z + Math.sin(a) * 1.6, ry:a * 3, s:.8 + ((h2 + k * .3) % .6), col:blanc }); }
  });
  const teinte = m => m.name === 'feuilles' || m.name === 'loin_feuilles', besoins = [];
  RMXA_SORTES.forEach(n => { if (!S[n].length) return;
    besoins.push({ cle:n, nom:'arbres', noeud:n, n:S[n].length, opt:{ teinte, prep:rmxaPrep, miroir:() => n !== 'herbes' && n !== 'buisson' } });
    if (n !== 'herbes') besoins.push({ cle:n + '_loin', nom:'arbres', noeud:n + '_loin', n:S[n].length, opt:{ teinte, prep:rmxaPrep } }); });
  if (!rmxdLots(F, besoins)) return false;
  world.children.forEach(o => { if (o.userData && o.userData.arbres) rmxdCacher(F, o); });
  F.items = [];
  RMXA_SORTES.forEach(n => S[n].forEach(it => { it.sorte = n; it.M = rmxdMat(it.x, 0, it.z, it.ry, it.s); it.loin = null; F.items.push(it); }));
  rmxaLod(F, true);
  RMXA.nuit = null;
}
// Proches et éloignés selon la distance à la caméra ; reposés seulement si un arbre change de lot
function rmxaLod(F, force){
  if (!F.items || !F.items.length) return;
  camera.getWorldPosition(RMXD.cam);
  const wz = world.position.z, wx = world.position.x, D = RMXA_REGL.loin * RMXA_REGL.loin;
  let change = !!force;
  for (let i = 0; i < F.items.length; i++){
    const it = F.items[i], dz = it.z + wz - RMXD.cam.z, dx = it.x + wx - RMXD.cam.x;
    const loin = dz > 14 ? 2 : dx * dx + dz * dz > D ? 1 : 0;   // 2 : derrière le robot, plus dessiné
    if (loin !== it.loin){ it.loin = loin; change = true; }
  }
  if (!change) return;
  F.lots.forEach(rmxdLotVider);
  F.items.forEach(it => {
    if (it.loin === 2) return;
    let L = it.loin ? F.lots.get(it.sorte + '_loin') : null;
    if (it.loin && (!L || !L.pret)) return;                     // herbes : rien au loin
    if (!L) L = F.lots.get(it.sorte);
    rmxdLotPoser(L, it.M, it.col);
  });
}
function rmxaRetirerFam(){
  RMXA.feuilles = []; rmxaSsao(false);
  RMXA.profs.forEach(m => { const u = RMXA_ETAT.get(m); if (!u) return; if (u.prof) u.prof.dispose(); if (u.norm) u.norm.dispose(); u.prof = u.norm = null; });
  RMXA.profs = []; RMXA.vars = [];
}

/* ---------- SSAO : le feuillage redessiné seul, avec sa découpe, dans la passe des normales ---------- */
function rmxaSsao(on){
  const p = on ? (typeof HD !== 'undefined' && HD.ssao) : RMXA.ssao;
  if (!p) return;
  if (on && !RMXA.ssao && typeof p.renderOverride === 'function'){
    const orig = p.renderOverride; RMXA.ssao = p; RMXA.ssaoOrig = orig; RMXA.ssaoPropre = Object.prototype.hasOwnProperty.call(p, 'renderOverride');
    p.renderOverride = function(r, om, rt, cc, ca){
      const L = om === this.normalMaterial ? RMXA.feuilles.filter(im => im.visible && im.count > 0) : null;
      if (!L || !L.length) return orig.call(this, r, om, rt, cc, ca);
      L.forEach(im => { im.visible = false; });
      try { orig.call(this, r, om, rt, cc, ca); } finally { L.forEach(im => { im.visible = true; }); }
      try { rmxaNormales(r, rt, L); } catch (e) { errNote(e); }
    };
  } else if (!on && RMXA.ssao){
    if (RMXA.ssaoPropre) RMXA.ssao.renderOverride = RMXA.ssaoOrig; else delete RMXA.ssao.renderOverride; // retour à la méthode d'avant
    RMXA.ssao = null; RMXA.ssaoOrig = null;
  }
}
function rmxaNormales(r, rt, L){
  const bg = scene.background, cm = camera.layers.mask, ac = r.autoClear, c = RMXA.couche, om = r.shadowMap.autoUpdate;
  scene.background = null; r.setRenderTarget(rt); r.autoClear = false; r.shadowMap.autoUpdate = false; // les ombres sont déjà faites pour cette image
  L.forEach(im => { RMXA_MAT.set(im, im.material); im.material = RMXA_NORM.get(im) || im.material; im.layers.enable(c); });
  camera.layers.set(c);
  try { r.render(scene, camera); }
  finally { camera.layers.mask = cm; L.forEach(im => { im.material = RMXA_MAT.get(im) || im.material; im.layers.disable(c); }); scene.background = bg; r.autoClear = ac; r.shadowMap.autoUpdate = om; }
}

/* ---------- Chaque image : brise, soleil dans les feuilles, éloignés plus sombres la nuit ---------- */
function rmxaImage(F, dt, lod){
  if (lod) rmxaLod(F, false);
  const U = RMXA.U;
  U.uTemps.value = (U.uTemps.value + (dt || 0)) % 1000; U.uVent.value = RMXA_REGL.vent;
  if (RMXA.feuilles.length && !RMXA.ssao) rmxaSsao(true);
  const sun = STY.soleilOmbre;
  if (sun && sun.target){
    RMXA.v.copy(sun.position).sub(sun.target.position).normalize();
    camera.updateMatrixWorld(); U.uSoleilVue.value.copy(RMXA.v).transformDirection(camera.matrixWorldInverse);
    U.uSoleilCoul.value.copy(sun.color).convertSRGBToLinear().multiplyScalar(sun.intensity * RMXA_REGL.translucide);
  }
  const nuit = !!RMXD.nuit;
  if (nuit !== RMXA.nuit){
    RMXA.nuit = nuit;
    F.lots.forEach(L => L.parts.forEach(p => { const m = p.mesh.material, u = RMXA_ETAT.get(m); if (u && u.base) m.color.copy(u.base).multiplyScalar(nuit ? RMXA_REGL.nuitLoin : 1); }));
  }
}

rmxdFamille({ nom:'arbres', glbs:['arbres'], veut:() => rmxdPartie(RMXD_REGL.arbres), poser:rmxaPoser, image:rmxaImage,
  vider:F => { F.items = null; RMXA.feuilles = RMXA.feuilles.filter(m => m.parent); }, retirer:rmxaRetirerFam,
  cle:() => (typeof TREES !== 'undefined' ? TREES.length : 0) });

// Accès pour les tests automatiques
window.__rmxa = { RMXA, RMXA_REGL, rmxaSsao };
