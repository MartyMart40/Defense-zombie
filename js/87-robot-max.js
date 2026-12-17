'use strict';
/* ================= Robot au maximum : l'image (dossier 133) ================= */
// Quand styleRobotMax() est vrai (choix « Ultra », ordi, mode robot), la chaîne Haute définition et Ultra du toit
// (js/58 à 61) tourne aussi dans la rue du robot, et on pousse plus loin :
//   - rapport de pixels de l'écran complet, et même un peu plus (suréchantillonnage), carte d'ombre du soleil de 4096 ;
//   - brume de hauteur : l'air près du sol s'épaissit avec la distance et s'éclaire du côté du soleil (profondeur) ;
//   - flou de mouvement discret quand le robot tourne (seulement la rue, jamais l'habitacle) ;
//   - l'habitacle (vmScene) est dessiné DANS l'image : même lumière d'ambiance HDR (vmScene.environment), un soleil
//     placé comme celui de la rue, mêmes couleurs linéaires, même éclat et même courbe ACES ; il reste sombre et métallique ;
//   - couleurs plus denses (exposition, contraste, éclat fort sur les feux et les voyants), lentille : légère
//     aberration sur les bords, coins assombris, grain ;
//   - la rue mouillée (Reflector d'Ultra) et les lampadaires de nuit suivent le robot qui avance.
// Le décor chargé de la rue est dans js/87-robot-max-rue.js. Visuel seulement : aucun tirage dans Math.random
// (les objets sont créés avec styleCalme, js/57). Tout est rendu et libéré en quittant le robot ou en changeant de style.

const RMX_REGL = {
  on:true,
  pr:1.25, prMax:2,                                   // rapport de pixels : écran × 1,25 (au plus 2)
  pixelsMax:8.3e6, prMin:.6,                          // au plus 8,3 millions de pixels dessinés (un écran 4K à 1)
  auto:{ on:true, lent:1 / 40, vite:1 / 55, pas:.85, tLent:2, tVite:6 }, // baisse des pixels par paliers si l'image est lente
  aoDemi:true,                                        // ombres de contact à demi-résolution (Ultra du toit : pleine)
  grade:{ expo:1.0, con:1.22, sat:1.08, vig:.2, grain:.012 },
  bloom:[.6, .5, .9],                                 // force, rayon, seuil (le toit : .5, .5, .92)
  brume:{ dens:.005, haut:6, ciel:.08, soleil:.3, max:.45, teinte:.75 }, rayons:.4,
  // Plein jour (tout sauf nuit, aube et coucher) : le ciel clair, multiplié pour le toit (HD_REGL.sansOmbre), finissait dans
  // l'épaule de la courbe ACES (blanc gris) ; l'éclat (seuil .9) et les rayons y ajoutaient un voile laiteux sur toute la rue.
  jour:{ cielK:.55, cielSat:1.6, bloom:[.5, .5, 1.7], rayons:.18 },
  flou:{ force:1.2, max:.012 }, halos:.35,
  lentille:{ aber:.0028, vig:.34, grain:.03 },
  vm:{ remplir:.3, soleil:1.6, env:.9 }                // habitacle : lumières d'appoint baissées, soleil de la rue, reflets HDR
};
// Démonstration au cell (dt_ultra_cell, js/57) : résolution très basse, sinon le téléphone ne suit pas
if (isTouch){ RMX_REGL.pr = .6; RMX_REGL.prMax = 1; RMX_REGL.pixelsMax = 1.2e6; RMX_REGL.prMin = .35; }
const RMX = { actif:false, pr:0, prof:false, profTex:false, autoK:1, dtL:1 / 60, tLent:0, tVite:0, faux:[], fauxSur:false, cielMat:null, sol:null, solMonde:null, passes:[], vmPass:null, brume:null, flou:null, lentille:null, vmFait:false, sauve:null,
  vmLum:[], vmSoleil:null, yaw:0, vit:0, rangs:-1, v:new THREE.Vector3(), v2:new THREE.Vector3() };
const rmxActif = () => RMX_REGL.on && typeof styleRobotMax === 'function' && styleRobotMax() && typeof HD !== 'undefined' && HD.pret && !HD.casse;
// Lumières d'origine de l'habitacle (js/04) : les seules qu'on baisse (celles de js/88, chargé après, sont à lui)
const RMX_VM_ORIG = typeof vmScene !== 'undefined' ? vmScene.children.filter(o => o.isLight) : [];
// La boucle (js/15-boucle.js) demande si l'habitacle est déjà dessiné dans l'image de cette image-ci
function rmxVmFait(){ const f = RMX.vmFait; RMX.vmFait = false; return f; }

/* ---------- Brume de hauteur ---------- */
const RMX_BRUME = {
  uniforms:{ tDiffuse:{ value:null }, tDepth:{ value:null }, invProj:{ value:new THREE.Matrix4() }, camMonde:{ value:new THREE.Matrix4() },
    camY:{ value:5 }, fmax:{ value:.55 }, dens:{ value:.016 }, haut:{ value:7 }, ciel:{ value:.35 }, couleur:{ value:new THREE.Color() }, soleilCol:{ value:new THREE.Color() },
    soleilDir:{ value:new THREE.Vector3(0, .3, -1) }, soleilF:{ value:.9 } },
  vertexShader:'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader:[
    'uniform sampler2D tDiffuse, tDepth; uniform mat4 invProj, camMonde; uniform float camY, fmax, dens, haut, ciel, soleilF; uniform vec3 couleur, soleilCol, soleilDir; varying vec2 vUv;',
    'void main(){',
    '  vec4 c = texture2D(tDiffuse, vUv); float z = texture2D(tDepth, vUv).x;',
    '  vec4 p = invProj * vec4(vUv * 2.0 - 1.0, z * 2.0 - 1.0, 1.0); p /= p.w;',
    '  vec3 dirV = normalize(p.xyz); vec3 dir = normalize((camMonde * vec4(dirV, 0.0)).xyz);',
    '  float sol = pow(max(dot(dir, soleilDir), 0.0), 12.0);',
    '  vec3 air = couleur + soleilCol * sol * soleilF;',
    '  float f;',
    '  if (z >= .99999) f = ciel * (1.0 - smoothstep(0.0, .22, dir.y)) * step(-.02, dir.y);', // le ciel s'efface à l'horizon (pas ce qui est sous l'horizon : feux, lueurs)
    '  else {',
    '    float d = length(p.xyz); float y = camY + dir.y * d;',
    '    float h = max(.5 * (camY + y), 0.0);',
    '    f = 1.0 - exp(-d * dens * exp(-h / haut));',
    '  }',
    '  gl_FragColor = vec4(mix(c.rgb, air, clamp(f, 0.0, fmax)), c.a);',
    '}'].join('\n')
};

/* ---------- Flou de mouvement en tournant (la rue seulement) ---------- */
const RMX_FLOU = {
  uniforms:{ tDiffuse:{ value:null }, dx:{ value:0 } },
  vertexShader:'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader:[
    'uniform sampler2D tDiffuse; uniform float dx; varying vec2 vUv;',
    'void main(){',
    '  float bord = smoothstep(.08, .5, abs(vUv.x - .5)) * .85 + .15;', // le centre (la visée) reste plus net
    '  vec4 s = vec4(0.0);',
    '  for (int i = 0; i < 9; i++){ float k = float(i) / 8.0 - .5; s += texture2D(tDiffuse, vUv + vec2(dx * bord * k, 0.0)); }',
    '  gl_FragColor = s / 9.0;',
    '}'].join('\n')
};

/* ---------- Lentille : aberration sur les bords, coins assombris, grain ---------- */
const RMX_LENTILLE = {
  uniforms:{ tDiffuse:{ value:null }, aber:{ value:.0028 }, vig:{ value:.34 }, grain:{ value:.03 }, t:{ value:0 } },
  vertexShader:'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader:[
    'uniform sampler2D tDiffuse; uniform float aber, vig, grain, t; varying vec2 vUv;',
    'void main(){',
    '  vec2 d = vUv - .5; float r2 = dot(d, d);',
    '  vec2 o = d * aber * r2 * 4.0;',
    '  vec3 c = vec3(texture2D(tDiffuse, vUv - o).r, texture2D(tDiffuse, vUv).g, texture2D(tDiffuse, vUv + o).b);',
    '  c *= 1.0 - vig * smoothstep(.12, .62, r2 * 2.0);',
    '  float n = fract(sin(dot(vUv * 1000.0 + t, vec2(12.9898, 78.233))) * 43758.5453);',
    '  float l = dot(c, vec3(.299, .587, .114));',
    '  c += (n - .5) * grain * (1.0 - l * .6);', // le grain se voit surtout dans les ombres, comme sur un vrai capteur
    '  gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);',
    '}'].join('\n')
};

/* ---------- L'habitacle dessiné dans l'image ---------- */
// Couleurs de l'habitacle passées en linéaire, comme la rue (js/58 styleHDAvant) ; styleHDApres les remet après l'image
function rmxVmLineaire(){
  vmScene.traverseVisible(o => {
    if (o.isLight){ styleHDCouleur(o.color); if (o.groundColor) styleHDCouleur(o.groundColor); return; }
    const mm = o.material; if (!mm) return;
    (Array.isArray(mm) ? mm : [mm]).forEach(m => {
      if (!m || HD.mVus.has(m) || m.isShaderMaterial) return;
      HD.mVus.add(m);
      if (styleHDCouleur(m.color) && (m.isMeshBasicMaterial || m.isSpriteMaterial || m.isPointsMaterial))
        m.color.multiplyScalar(m.blending === THREE.AdditiveBlending ? HD_REGL.sansOmbre[1] : HD_REGL.sansOmbre[2]);
      if (m.emissive) styleHDCouleur(m.emissive);
      styleHDTex(m.map, m); styleHDTex(m.emissiveMap, m);
    });
  });
}
function rmxVmPasse(){
  const p = new THREE.Pass(); p.needsSwap = false;
  p.setSize = () => {};
  p.render = function(r, ecrire, lire){
    rmxVmLineaire();
    const ac = r.autoClear; r.autoClear = false;
    r.setRenderTarget(lire); r.clearDepth();
    r.render(vmScene, vmCam);
    r.autoClear = ac; RMX.vmFait = true;
  };
  return p;
}
// Lumières de l'habitacle : les appoints (js/04) baissés pour garder l'habitacle sombre, plus un soleil placé comme celui de la rue
function rmxVmLumiere(on){
  if (typeof vmScene === 'undefined') return;
  if (on && !RMX.vmLum.length){
    RMX_VM_ORIG.forEach(o => { if (o.parent === vmScene && !o.userData.rmx && !o.userData.hm){ RMX.vmLum.push([o, o.intensity]); o.intensity *= RMX_REGL.vm.remplir; } });
    const s = new THREE.DirectionalLight(0xffffff, 0); s.userData.rmx = true; vmScene.add(s); vmScene.add(s.target); RMX.vmSoleil = s;
  }
  if (!on && RMX.vmLum.length){
    RMX.vmLum.forEach(([o, i]) => { o.intensity = i; }); RMX.vmLum = [];
    if (RMX.vmSoleil){ vmScene.remove(RMX.vmSoleil); vmScene.remove(RMX.vmSoleil.target); RMX.vmSoleil.dispose && RMX.vmSoleil.dispose(); RMX.vmSoleil = null; }
  }
  if (on){
    if (vmScene.environment !== HD.env) vmScene.environment = HD.env;
  } else if (vmScene.environment && vmScene.environment === HD.env) vmScene.environment = null;
}
function rmxVmSoleil(sun){
  const s = RMX.vmSoleil; if (!s) return;
  if (!sun){ s.intensity = 0; return; }
  // Direction du soleil vue de la caméra (l'habitacle est attaché à la caméra de l'arme en main, qui ne tourne pas)
  const d = RMX.v.copy(sun.position).sub(sun.target.position).normalize();
  d.transformDirection(camera.matrixWorldInverse);
  s.position.copy(d).multiplyScalar(5); s.target.position.set(0, 0, 0);
  s.color.copy(sun.color); s.intensity = sun.intensity * RMX_REGL.vm.soleil;
}

/* ---------- Ordre des passes ---------- */
// Toit : [rendu, ssao, éclat, rayons, (flou de visée), couleurs, lissage] comme avant (nos passes coupées).
// Robot au maximum : [rendu, ssao, brume, flou, rayons, habitacle, éclat, ..., couleurs, lissage, lentille].
function rmxDeplacer(P, p, apres){
  if (!p) return; const i = P.indexOf(p); if (i >= 0) P.splice(i, 1);
  const j = apres ? P.indexOf(apres) : -1; P.splice(j + 1, 0, p);
}
function rmxOrdre(on){
  const c = HD.comp, P = c.passes, base = HD.ssao, ray = typeof ULT !== 'undefined' ? ULT.rayons : null;
  if (on){
    rmxDeplacer(P, RMX.brume, base); rmxDeplacer(P, RMX.flou, RMX.brume);
    if (ray) rmxDeplacer(P, ray, RMX.flou);
    rmxDeplacer(P, RMX.vmPass, ray || RMX.flou); rmxDeplacer(P, HD.bloom, RMX.vmPass);
    const i = P.indexOf(RMX.lentille); if (i !== P.length - 1){ if (i >= 0) P.splice(i, 1); P.push(RMX.lentille); }
  } else {
    rmxDeplacer(P, HD.bloom, base); if (ray) rmxDeplacer(P, ray, HD.bloom);
  }
}
function rmxPasses(){
  if (RMX.vmPass || !HD.comp || !HD.ssao) return !!RMX.vmPass;
  const c = HD.comp;
  RMX.brume = new THREE.ShaderPass(RMX_BRUME); RMX.flou = new THREE.ShaderPass(RMX_FLOU); RMX.lentille = new THREE.ShaderPass(RMX_LENTILLE);
  RMX.vmPass = rmxVmPasse();
  // Sans ombres de contact (niveau léger, js/87-robot-max-puissance) : la brume lit la profondeur de l'image elle-même
  const br = RMX.brume.render;
  RMX.brume.render = function(r, ecrire, lire, dt, masque){ if (RMX.profTex && lire && lire.depthTexture) this.uniforms.tDepth.value = lire.depthTexture; return br.call(this, r, ecrire, lire, dt, masque); };
  RMX.passes = [RMX.brume, RMX.flou, RMX.vmPass, RMX.lentille];
  RMX.passes.forEach(p => { p.enabled = false; c.addPass(p); });
  return true;
}

/* ---------- Réglages de l'image (gardés pour les remettre au toit) ---------- */
function rmxReglages(on){
  if (on && !RMX.sauve){
    const u = HD.grade.uniforms, b = HD.bloom;
    RMX.sauve = { expo:u.expo.value, con:u.con.value, sat:u.sat.value, vig:u.vig.value, grain:u.grain.value, b:[b.strength, b.radius, b.threshold] };
    const G = RMX_REGL.grade; u.expo.value = G.expo; u.con.value = G.con; u.sat.value = G.sat; u.vig.value = G.vig; u.grain.value = G.grain;
    b.strength = RMX_REGL.bloom[0]; b.radius = RMX_REGL.bloom[1]; b.threshold = RMX_REGL.bloom[2];
  } else if (!on && RMX.sauve){
    const u = HD.grade.uniforms, s = RMX.sauve, b = HD.bloom;
    u.expo.value = s.expo; u.con.value = s.con; u.sat.value = s.sat; u.vig.value = s.vig; u.grain.value = s.grain;
    b.strength = s.b[0]; b.radius = s.b[1]; b.threshold = s.b[2];
    RMX.sauve = null;
  }
}
// Rapport de pixels : l'écran complet, un peu suréchantillonné ; remis par le réglage Graphismes en sortant
// Plafond : au plus RMX_REGL.pixelsMax pixels, et baisse automatique par paliers (RMX.autoK) si l'image est lente.
function rmxPixelsCible(){
  const R = RMX_REGL, dpr = window.devicePixelRatio || 1, aire = Math.max(1, innerWidth * innerHeight);
  const pr = Math.min(R.prMax, Math.max(1, dpr * R.pr), Math.sqrt(R.pixelsMax / aire)) * RMX.autoK;
  return Math.max(R.prMin, Math.round(pr * 20) / 20); // par pas de 0,05 : pas de redimensionnement à chaque image
}
function rmxPixels(on){
  if (on){
    const pr = rmxPixelsCible();
    if (RMX.pr !== pr || renderer.getPixelRatio() !== pr){
      RMX.pr = pr; renderer.setPixelRatio(pr); if (typeof resize === 'function') resize();
      if (typeof ultraRefletRetirer === 'function' && typeof ULT !== 'undefined' && ULT.refl) ultraRefletRetirer(); // reposé à la bonne taille (js/61)
    }
  } else if (RMX.pr){ // en sortant : le réglage Graphismes d'aujourd'hui (comme gfxApply, js/36)
    RMX.pr = 0;
    const Q = typeof gfxQ === 'function' ? gfxQ() : null, dpr = window.devicePixelRatio || 1;
    renderer.setPixelRatio(Q ? Math.min(dpr, Q.pr, isTouch ? 1.5 : 2) : 1); if (typeof resize === 'function') resize();
  }
}
// Temps d'image lissé : trop lent 2 s de suite, on baisse d'un palier ; assez rapide 6 s de suite, on remonte
function rmxAuto(dt){
  const A = RMX_REGL.auto; if (!A.on || !(dt > 0)) return;
  RMX.dtL += (dt - RMX.dtL) * .05;
  if (RMX.dtL > A.lent){ RMX.tLent += dt; RMX.tVite = 0; if (RMX.tLent > A.tLent){ RMX.tLent = 0; RMX.autoK = Math.max(.4, RMX.autoK * A.pas); } }
  else if (RMX.dtL < A.vite && RMX.autoK < 1){ RMX.tVite += dt; RMX.tLent = 0; if (RMX.tVite > A.tVite){ RMX.tVite = 0; RMX.autoK = Math.min(1, RMX.autoK / A.pas); } }
  else { RMX.tLent = 0; RMX.tVite = 0; }
}

/* ---------- Ciel de plein jour (dans le nuanceur du ciel, pas après coup : feux et fumée devant le ciel restent intacts) ---------- */
const RMX_CIEL_U = { rmxCielK:{ value:1 }, rmxCielSat:{ value:1 } };
const rmxCielCle = () => 'rmxCiel';
function rmxCielAvant(sh){
  sh.uniforms.rmxCielK = RMX_CIEL_U.rmxCielK; sh.uniforms.rmxCielSat = RMX_CIEL_U.rmxCielSat;
  sh.fragmentShader = 'uniform float rmxCielK, rmxCielSat;\n' + sh.fragmentShader.replace('#include <dithering_fragment>',
    '{ float l = dot(gl_FragColor.rgb, vec3(.2126, .7152, .0722)); gl_FragColor.rgb = max(mix(vec3(l), gl_FragColor.rgb, rmxCielSat), 0.0) * rmxCielK; }\n#include <dithering_fragment>');
}
function rmxCiel(on){
  if (on && RMX.cielMonde === world) return; RMX.cielMonde = on ? world : null;
  const vieux = RMX.cielMat;
  let m = null;
  if (on && world){ const c = world.children.find(o => o.isMesh && o.geometry && o.geometry.type === 'SphereGeometry' && o.material && o.material.side === THREE.BackSide); m = c ? c.material : null; }
  if (vieux === m) return;
  if (vieux){ delete vieux.onBeforeCompile; delete vieux.customProgramCacheKey; vieux.needsUpdate = true; } // celui de THREE.Material revient
  if (m){ m.onBeforeCompile = rmxCielAvant; m.customProgramCacheKey = rmxCielCle; m.needsUpdate = true; }
  RMX.cielMat = m;
}

/* ---------- Nombre de lumières constant (pas de recompilation quand la nuit tombe d'une rue à l'autre) ---------- */
// Les lampes rondes de la nuit (js/22, 4 à l'ordi) : remplacées le jour par 4 lumières éteintes dans la scène
function rmxFaux(on){
  const n = isTouch ? 2 : 4;
  if (on && !RMX.faux.length) for (let i = 0; i < n; i++){ const l = new THREE.PointLight(0xffc870, 0, 1, 2); l.userData.rmx = true; RMX.faux.push(l); }
  const veut = on && !(typeof AMB !== 'undefined' && AMB.lamps.length);
  if (veut !== RMX.fauxSur){ RMX.faux.forEach(l => { if (veut) scene.add(l); else if (l.parent) l.parent.remove(l); }); RMX.fauxSur = veut; }
  if (!on && RMX.faux.length){ RMX.faux.forEach(l => { if (l.parent) l.parent.remove(l); l.dispose && l.dispose(); }); RMX.faux = []; RMX.fauxSur = false; }
}

// Profondeur sur 24 bits pour les cibles de rendu (16 par défaut : les enseignes et vitrines, à quelques centimètres
// des murs, scintillaient au loin). Remises comme avant en quittant (le toit reste identique).
function rmxProfondeur(on){
  if (RMX.prof === on || !HD.comp || !HD.ssao) return;
  RMX.prof = on;
  [HD.comp.renderTarget1, HD.comp.renderTarget2, HD.ssao.beautyRenderTarget].forEach(rt => { if (rt && rt.stencilBuffer !== on){ rt.stencilBuffer = on; rt.dispose(); } });
}

// Niveau léger (js/87-robot-max-puissance) : les ombres de contact sont coupées, et leur profondeur avec ; les deux cibles
// de l'image reçoivent leur propre texture de profondeur (24 bits) pour la brume. Retirées en quittant ou en remontant de niveau.
const rmxProfondeurOk = () => renderer.capabilities.isWebGL2 || !!renderer.extensions.get('WEBGL_depth_texture');
function rmxProfTex(on){
  if (!HD.comp || RMX.profTex === on) return;
  RMX.profTex = on;
  [HD.comp.renderTarget1, HD.comp.renderTarget2].forEach(rt => {
    if (!rt) return;
    if (rt.depthTexture){ rt.depthTexture.dispose(); rt.depthTexture = null; }
    if (on){ const d = new THREE.DepthTexture(); d.format = THREE.DepthStencilFormat; d.type = THREE.UnsignedInt248Type; rt.depthTexture = d; }
    rt.dispose();
  });
}

/* ---------- Ce qui suit le robot qui avance ---------- */
const rmxCamZ = () => camera.position.z - (world ? world.position.z : 0); // la caméra dans le repère de la rue
function rmxSuivre(){
  // Rue mouillée : le miroir couvre toujours les 125 m devant le robot
  if (typeof ULT !== 'undefined' && ULT.refl && ULT.refl.parent === world) ULT.refl.position.z = rmxCamZ() - 60;
  // Lampadaires de nuit (js/58) : les 4 rangées de projecteurs vont aux 4 rangées de lampadaires devant le robot
  const N = HD.nuit; if (!N.lum.length) { RMX.rangs = -1; return; }
  const cz = rmxCamZ(); let n0 = 0;
  while (n0 < 5 && -20 - 26 * n0 > cz + 8) n0++;
  RMX.rangs = n0;
  for (let k = 0; k < HD_NUIT.zs.length; k++){
    const n = n0 + k, z = -20 - 26 * n, la = n <= 5 && N.allume !== false; // le jour (js/58) : posés mais éteints
    [0, 1].forEach(s => {
      const l = N.lum[k * 2 + s], c = N.cones[k * 2 + s]; if (!l) return;
      l.position.z = z; l.target.position.z = z - 1.5; l.intensity = la ? HD_NUIT.force : 0;
      if (c){ c.position.z = z - .6; c.visible = la; }
    });
  }
}
function rmxLampesRemettre(){
  const N = HD.nuit; if (RMX.rangs < 0 || !N.lum.length) { RMX.rangs = -1; return; }
  HD_NUIT.zs.forEach((z, k) => [0, 1].forEach(s => {
    const l = N.lum[k * 2 + s], c = N.cones[k * 2 + s]; if (!l) return;
    l.position.z = z; l.target.position.z = z - 1.5; l.intensity = HD_NUIT.force; if (c){ c.position.z = z - .6; c.visible = true; }
  }));
  RMX.rangs = -1;
}

/* ---------- Chaque image ---------- */
function rmxAllumer(){ rmxReglages(true); rmxVmLumiere(true); rmxProfondeur(true); rmxCiel(true); rmxFaux(true); }
function rmxImage(dt){
  const on = rmxActif() && !!HD.comp && !!HD.ssao;
  if (on !== RMX.actif){
    RMX.actif = on;
    if (!on){ rmxReglages(false); rmxVmLumiere(false); rmxLampesRemettre(); if (RMX.prof) rmxProfondeur(false); rmxProfTex(false); rmxCiel(false); rmxFaux(false); RMX.autoK = 1; }
  }
  if (!on) RMX.vmFait = false; // jamais de reste : au toit, la boucle dessine toujours l'arme en main
  if (on) rmxAuto(dt);
  rmxPixels(rmxActif());
  if (!HD.comp || !HD.ssao || (!on && !RMX.vmPass)) return; // le toit n'a jamais nos passes
  if (!styleCalme(rmxPasses)) return;
  const P = RMX.passes; for (let i = 0; i < P.length; i++) P[i].enabled = on;
  if (on) styleCalme(() => rmxProfTex(typeof rmxPuiss === 'function' && !rmxPuiss().ao && rmxProfondeurOk()));
  if (RMX.brume) RMX.brume.enabled = on && (HD.ssao.enabled || !!RMX.profTex); // sans ombres de contact (Graphismes bas), pas de profondeur à lire
  rmxOrdre(on);
  if (!on) return;
  styleCalme(rmxAllumer);
  if (RMX.solMonde !== world){ RMX.solMonde = world; RMX.sol = world ? world.children.find(o => o.isDirectionalLight) || null : null; }
  const sun = RMX.sol;
  rmxVmSoleil(sun);
  rmxSuivre();
  if (typeof gfxHaloMat !== 'undefined') gfxHaloMat.opacity *= RMX_REGL.halos; // halos des lampes (js/36) : la vraie lumière et l'éclat les remplacent
  const met = typeof AMB !== 'undefined' ? AMB.weather : '', Wm = typeof WEATHERS !== 'undefined' && WEATHERS[met];
  const jour = !(Wm && Wm.night) && met !== 'coucher' && met !== 'aube', J = RMX_REGL.jour, BL = jour ? J.bloom : RMX_REGL.bloom;
  if (typeof ULT !== 'undefined' && ULT.rayons) ULT.rayons.uniforms.force.value *= jour ? J.rayons : RMX_REGL.rayons; // rayons de js/61 plus discrets (le robot regarde vers le soleil)
  HD.bloom.strength = BL[0]; HD.bloom.radius = BL[1]; HD.bloom.threshold = BL[2]; // remis comme au toit en sortant (rmxReglages)
  // Brume : couleur de la brume de la ville, soleil de la rue
  const u = RMX.brume.uniforms, B = RMX_REGL.brume, ss = HD.ssao;
  u.tDepth.value = ss.normalRenderTarget.depthTexture;
  u.invProj.value.copy(camera.projectionMatrixInverse); u.camMonde.value.copy(camera.matrixWorld);
  u.camY.value = camera.getWorldPosition(RMX.v2).y;
  const nuit = typeof AMB !== 'undefined' && typeof WEATHERS !== 'undefined' && WEATHERS[AMB.weather] && WEATHERS[AMB.weather].night;
  u.dens.value = B.dens * (scene.fog ? clamp(60 / Math.max(20, scene.fog.far - scene.fog.near), .6, 2.2) : 1);
  u.haut.value = B.haut; u.ciel.value = B.ciel; u.fmax.value = B.max; RMX_CIEL_U.rmxCielK.value = jour ? J.cielK : 1; RMX_CIEL_U.rmxCielSat.value = jour ? J.cielSat : 1;
  if (scene.fog) u.couleur.value.copy(scene.fog.color).convertSRGBToLinear().multiplyScalar(nuit ? .5 : B.teinte);
  if (sun){ u.soleilCol.value.copy(sun.color).convertSRGBToLinear().multiplyScalar(Math.min(1.5, sun.intensity) * .5); u.soleilDir.value.copy(sun.position).sub(sun.target.position).normalize(); }
  u.soleilF.value = nuit ? .2 : B.soleil;
  // Flou en tournant : vitesse du regard (lissée), discret
  const dyaw = yaw - RMX.yaw; RMX.yaw = yaw;
  const vit = dt > 0 ? dyaw / dt : 0; RMX.vit += (vit - RMX.vit) * Math.min(1, (dt || 0) * 12);
  const fx = clamp(RMX.vit * RMX_REGL.flou.force * .01, -RMX_REGL.flou.max, RMX_REGL.flou.max);
  RMX.flou.uniforms.dx.value = fx; RMX.flou.enabled = Math.abs(fx) > .0015;
  const L = RMX.lentille.uniforms; L.aber.value = RMX_REGL.lentille.aber; L.vig.value = RMX_REGL.lentille.vig; L.grain.value = RMX_REGL.lentille.grain; L.t.value = STY.t % 100;
}
Jeu.on('image', dt => { try { rmxImage(dt || 0); } catch (e) { errNote(e); } });
// Carte graphique à bout (contexte WebGL perdu) : on le garde récupérable, on le dit, et on revient au style Amélioré
try {
  renderer.domElement.addEventListener('webglcontextlost', e => {
    e.preventDefault();
    try { if (typeof styleRobotMax === 'function' && styleRobotMax()){ errNote(new Error('Contexte WebGL perdu au maximum du robot : retour au style Amélioré')); if (typeof banner === 'function') banner('Carte graphique à bout', 'Style Amélioré', 2500); styleSet('ameliore'); } } catch (e2) { errNote(e2); }
  });
} catch (e) { errNote(e); }

// Accès pour les tests automatiques
window.__rmx = { RMX, RMX_REGL, RMX_CIEL_U, rmxActif, rmxVmFait, rmxImage, rmxOrdre, rmxAuto, rmxPixelsCible };
