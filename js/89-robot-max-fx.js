'use strict';
/* ================= Robot au maximum : tirs, explosions, fumée, sang, air de la rue (dossier 135) ================= */
// Seulement quand styleRobotMax() est vrai (style Ultra, ordi, mode robot). Visuel seulement : aucun chiffre du jeu ne change.
// Rien n'est réaffecté : Jeu.on('image') lit à chaque image ce que le jeu a fait (balles tirées par le bras gauche dans S.ammo,
// roquettes et explosions dans ARM, flammes), Jeu.on('tue') et Jeu.on('monstre') donnent les morts et les moments des monstres.
// Ce qui est dessiné (une seule géométrie par instances pour tout ce qui vole, une deuxième pour ce qui est posé au sol) :
//   tirs : flamme de bouche en étoile, fumée des canons, traçantes, impacts (étincelles, poussière, éclats, traces au sol,
//          sang sur les zombies), vraie lumière qui éclaire la rue un instant ;
//   roquettes : flamme, lumière qui suit, traînée de fumée épaisse qui reste et se défait au vent ;
//   explosions : éclair, boule de feu en lobes, fumée noire puis grise éclairée de l'intérieur qui monte et traîne longtemps,
//          poussière soufflée, débris qui rebondissent (certains fument ou brûlent), braises, onde de choc, trace brûlée ;
//   pas du robot : poussière et fissures ; morts : sang, morceaux, flaque ; gros monstres : vapeur.
// Fumée et feu : bruit fractal dans le nuanceur (aucune image), éclairage du soleil et lueur du feu à l'intérieur.
// Réserves de taille fixe faites au chargement ; lumières ponctuelles en nombre fixe, mises dans la scène seulement en entrant.
// Hasard propre (rxR) : jamais Math.random ; objets créés dans rxCalme (Three.js tire 4 nombres par objet créé).
// La suite (zombies en matériaux physiques, corps des roquettes, air de la rue) : js/89-robot-max-fx2.js.

const RXX_REGL = {
  on: true,                       // interrupteur général (tests, captures avant et après)
  bouffees: 4200,                 // bouffées à la fois (feu, fumée, étincelles, débris, sang)
  sol: 260,                       // marques au sol à la fois
  feu: 2.2,                       // force des couleurs du feu (au-dessus de 1 : l'éclat les prend)
  vent: [.7, 0, -.25],            // vent (m/s) : la fumée dérive
  boum: { R: 1.15, feu: 22, noire: 22, grise: 16, etin: 56, debris: 26, braises: 34, pouss: 18, lum: 26, dist: 60 },
  tir: { trace: 260, fumee: .5, lum: 7, mur: 12.4 },
  roquette: { pas: .1, vie: [4, 7], lum: 9 },
  pas: { pouss: 12, fissure: 7 },
  // Surdessin (relecture du robot au maximum) : grosses bouffées de fumée vivantes au plus, fondu près de la caméra, taille à l'écran
  gros: 300, grosTaille: 2, pres: [1.2, 3.2], ecran: .55
};

/* ---------- Hasard propre (Park et Miller) ---------- */
let rxG = 90135;
const rxR = () => { rxG = (rxG * 16807) % 2147483647; return (rxG - 1) / 2147483646; };
const rxH = (a, b) => a + (b - a) * rxR();
function rxCalme(fn){ const R = Math.random; Math.random = rxR; try { return fn(); } finally { Math.random = R; } }

const RXX = { actif: false, t: 0, dist: 0, vus: 0, solVus: 0, n: { tir: 0, trace: 0, roquette: 0, boum: 0, tue: 0, pas: 0, impact: 0 },
  step: 0, rue: -1, rayon: -1, rayonQ: 0, gros: 0, rq: [], bm: [], lums: [], dansScene: false, ema: 1 / 60, q: 1 };

/* ---------- Couleurs (constantes) ---------- */
const RXC = {
  blanc: [1, .96, .86], jaune: [1, .78, .36], orange: [1, .42, .1], rouge: [.6, .1, .02],
  noir: [.05, .045, .04], gris: [.34, .33, .32], grisC: [.62, .61, .6], blancF: [.8, .79, .77], pouss: [.5, .45, .38], poussC: [.66, .61, .54],
  etin0: [1, .9, .55], etin1: [1, .38, .06], trace: [1, .86, .5], braise: [1, .38, .06], deb: [.12, .11, .1], debC: [.3, .28, .26],
  sang: [.36, .02, .02], sangF: [.22, .01, .01], chair: [.42, .12, .1], vert: [.55, 1, .2], vertS: [.3, .42, .12], vapeur: [.82, .84, .86],
  brule: [.04, .035, .03], lueur: [1, .45, .15], onde: [1, .85, .6], fissure: [.06, .055, .05], trou: [.05, .045, .04]
};
const RXF_FEU = 0, RXF_FUMEE = 1, RXF_POINT = 2, RXF_DEBRIS = 3, RXF_FLASH = 4, RXF_GOUTTE = 5; // formes des bouffées
const RXS_BRULE = 0, RXS_ANNEAU = 1, RXS_LUEUR = 2, RXS_FISSURE = 3, RXS_TROU = 4, RXS_SANG = 5;  // formes au sol

/* ---------- Nuanceurs ---------- */
const RXX_BRUIT = `
float rh(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float rn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(rh(i), rh(i + vec2(1.0, 0.0)), f.x), mix(rh(i + vec2(0.0, 1.0)), rh(i + vec2(1.0, 1.0)), f.x), f.y); }
float rf(vec2 p){ float s = 0.0, a = .5; for (int i = 0; i < 4; i++){ s += a * rn(p); p = p * 2.03 + vec2(1.7, 9.2); a *= .5; } return s; }
float rfo(vec2 p, float o){ float s = 0.0, a = .5, t = 0.0; for (int i = 0; i < 4; i++){ if (float(i) >= o) break; s += a * rn(p); t += a; p = p * 2.03 + vec2(1.7, 9.2); a *= .5; } return s / t * .9375; }`;
const RXX_VS_FOG = 'uniform float fogNear; uniform float fogFar; varying float vFog;';
const RXX_VS_B = `
attribute vec2 coin; attribute vec3 iPos; attribute vec4 iVel; attribute vec4 iInfo; attribute vec4 iCol; attribute vec4 iExt;
uniform vec3 uPres;
varying vec2 vUv; varying vec2 vScr; varying vec4 vCol; varying vec2 vInfo; varying vec4 vExt; varying float vOct; ${RXX_VS_FOG}
void main(){
  vec4 mv = modelViewMatrix * vec4(iPos, 1.0);
  float pz = max(-mv.z, .05), r = iInfo.y, cs = cos(r), sn = sin(r);
  float s = iInfo.w > .5 ? iInfo.x : min(iInfo.x, pz * uPres.z);   // une bouffée ne remplit jamais l'écran
  float ecr = s / pz;                                              // taille à l'écran (environ, en demi-hauteurs)
  vOct = ecr > .25 ? 3.0 : ecr > .06 ? 2.0 : 1.0;
  vec2 off;
  if (iVel.w > 0.0){
    vec2 dv = (modelViewMatrix * vec4(iVel.xyz, 0.0)).xy; float L = length(dv);
    vec2 ax = L > 1e-4 ? dv / L : vec2(1.0, 0.0), ay = vec2(-ax.y, ax.x); float l = L * iVel.w;
    off = ax * (coin.x * (s + l * .5) - l * .5) + ay * coin.y * s;
    vScr = coin;
  } else { off = vec2(coin.x * cs - coin.y * sn, coin.x * sn + coin.y * cs) * s; vScr = off / max(s, 1e-4); }
  mv.xy += off;
  gl_Position = projectionMatrix * mv;
  vUv = coin; vCol = iCol; vInfo = vec2(iInfo.z, iInfo.w); vExt = iExt;
  vCol.a *= smoothstep(uPres.x, uPres.y, pz);                    // fondu à l'approche de la caméra
  vFog = smoothstep(fogNear, fogFar, -mv.z);
  if (vCol.a < .004) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);    // effacée : hors de l'écran
}`;
const RXX_FS_B = `
uniform vec3 fogColor; uniform float uLin; uniform float uFeu; uniform vec3 uSol; uniform float uAmb;
varying vec2 vUv; varying vec2 vScr; varying vec4 vCol; varying vec2 vInfo; varying vec4 vExt; varying float vFog; varying float vOct;
${RXX_BRUIT}
void main(){
  float f = vInfo.x; vec2 p = vUv; float d = length(p); float al; vec3 col = vCol.rgb; float add = vInfo.y;
  float heat = vExt.x, seed = vExt.y * 17.0, age = vExt.z;
  if (f < .5){                       // feu : lobes qui bouillonnent, du blanc au rouge sombre
    float n = rfo(p * 1.6 + vec2(seed, seed * .7) + vec2(0.0, -age * 2.5), vOct + 1.0);
    float dens = (1.0 - smoothstep(.35, 1.0, d + (n - .5) * .95)) * (1.0 - smoothstep(.55, 1.0, d));
    if (dens < .01) discard;
    float n2 = rn(p * 5.0 + seed * 3.0 - vec2(0.0, age * 4.0));
    float t = clamp(dens * (.25 + n * 1.1 + (n2 - .5) * .35) * heat, 0.0, 1.0);
    vec3 c = mix(vec3(.16, .035, .015), col, smoothstep(.18, .5, t));
    c = mix(c, vec3(1.0, .9, .62), smoothstep(.72, 1.0, t));
    col = c * uFeu * (.45 + .75 * t);
    al = dens * vCol.a;
    if (uLin > .5) col = pow(col, vec3(2.2));
    gl_FragColor = vec4(col * al * (1.0 - vFog * .8), al * (.8 - .6 * t));
    return;
  } else if (f < 1.5){               // fumée en volume : bruit, ombre propre, soleil, lueur du feu dedans
    vec2 q = p * 1.25 + vec2(seed, -seed * .6);
    float n = rfo(q + vec2(age * .35, -age * .8), vOct), n2 = rfo(q * 2.3 + vec2(-age * .5, 0.0), max(1.0, vOct - 1.0));
    float dens = (1.0 - smoothstep(.3, 1.0, d + (n - .5) * .85)) * (.65 + .6 * n2) * (1.0 - smoothstep(.5, 1.0, d));
    if (dens < .01) discard;
    vec3 N = normalize(vec3(vScr * 1.1 + (vec2(n2, n) - .5) * 1.4, .55));
    float lit = clamp(dot(N, uSol), 0.0, 1.0);
    col = col * (uAmb * .55 + lit * (.45 + .55 * uAmb)) * (.8 + .35 * n2);
    col += vec3(1.0, .38, .08) * heat * uFeu * pow(clamp(1.0 - d, 0.0, 1.0), 1.5) * (.5 + n);
    al = clamp(dens, 0.0, 1.0) * vCol.a;
  } else if (f < 2.5){               // point lumineux, étincelle ou traçante (étirée par le nuanceur de sommets)
    if (d > 1.0) discard;
    al = pow(1.0 - d, 2.0) * vCol.a; col *= uFeu * (1.0 + 1.5 * pow(1.0 - d, 6.0));
  } else if (f < 3.5){               // débris anguleux éclairés
    vec2 q = abs(p); float m = max(q.x * 1.15 + q.y * .4, q.y * 1.05 + q.x * .3);
    if (m > .85) discard;
    float lit = clamp(dot(normalize(vec3(vScr * .8, .6)), uSol), 0.0, 1.0);
    col *= (uAmb * .6 + lit * .8); col += vec3(1.0, .35, .05) * heat * uFeu;
    al = vCol.a;
  } else if (f < 4.5){               // flamme de bouche : étoile à branches et cœur blanc
    float th = atan(p.y, p.x);
    float rays = pow(abs(cos(th * 2.5 + seed)), 10.0) * (1.0 - smoothstep(0.0, 1.0, d)) + pow(abs(cos(th * 4.0 + seed * 2.0)), 18.0) * (1.0 - smoothstep(0.0, .7, d)) * .7;
    float core = pow(clamp(1.0 - d * 1.6, 0.0, 1.0), 2.0);
    float a = clamp(rays + core * 1.4, 0.0, 1.0);
    if (a < .01) discard;
    col = mix(col, vec3(1.0, .97, .85), core) * uFeu * 1.3;
    al = a * vCol.a;
  } else {                           // goutte de sang ou morceau rond, luisant
    if (d > 1.0) discard;
    float lit = clamp(dot(normalize(vec3(p, .5)), uSol), 0.0, 1.0);
    col *= .55 + .6 * lit; col += vec3(.9) * pow(lit, 24.0) * .7;
    al = vCol.a;
  }
  if (al < .004) discard;
  if (uLin > .5) col = pow(col, vec3(2.2));
  if (add > .5) gl_FragColor = vec4(col * al * (1.0 - vFog * .85), 0.0);
  else gl_FragColor = vec4(mix(col, fogColor, vFog) * al, al);
}`;
const RXX_VS_S = `
attribute vec2 coin; attribute vec3 iPos; attribute vec4 iInfo; attribute vec4 iCol; attribute vec4 iExt;
varying vec2 vUv; varying vec4 vCol; varying vec2 vInfo; varying vec4 vExt; ${RXX_VS_FOG}
void main(){
  float s = iInfo.x, r = iInfo.y, cs = cos(r), sn = sin(r);
  vec3 w = iPos + vec3(coin.x * cs - coin.y * sn, 0.0, coin.x * sn + coin.y * cs) * s;
  vec4 mv = modelViewMatrix * vec4(w, 1.0);
  gl_Position = projectionMatrix * mv;
  vUv = coin; vCol = iCol; vInfo = vec2(iInfo.z, iInfo.w); vExt = iExt;
  vFog = smoothstep(fogNear, fogFar, -mv.z);
}`;
const RXX_FS_S = `
uniform vec3 fogColor; uniform float uLin; uniform float uFeu;
varying vec2 vUv; varying vec4 vCol; varying vec2 vInfo; varying vec4 vExt; varying float vFog;
${RXX_BRUIT}
void main(){
  float f = vInfo.x, d = length(vUv), a; vec3 col = vCol.rgb; float seed = vExt.y * 13.0, heat = vExt.x;
  if (d > 1.0) discard;
  float th = atan(vUv.y, vUv.x);
  if (f < .5){                         // trace brûlée, braises qui luisent au début
    float n = rf(vUv * 3.0 + seed);
    a = 1.0 - smoothstep(.35, 1.0, d + (n - .5) * .7);
    float em = heat * smoothstep(.55, .8, rf(vUv * 7.0 + seed * 2.0)) * (1.0 - d);
    col = mix(col, vec3(1.0, .35, .05) * uFeu, clamp(em * 2.0, 0.0, 1.0));
  } else if (f < 1.5) a = smoothstep(.72, .92, d) * (1.0 - smoothstep(.93, 1.0, d));
  else if (f < 2.5) a = pow(1.0 - d, 2.0);
  else if (f < 3.5){                   // fissures en étoile
    float n = rf(vec2(th * 3.0, d * 4.0) + seed);
    float br = abs(fract((th + n * .35) * 1.27 + seed) - .5);
    float w = .045 * (1.0 - d * .7);
    a = (1.0 - smoothstep(w * .5, w, br)) * (1.0 - smoothstep(.7, 1.0, d)) * step(.12, d);
    a = max(a, (1.0 - smoothstep(.1, .2, d)) * .8);
  } else if (f < 4.5){                 // trou de balle : point sombre et traînées
    float r = pow(abs(cos(th * 3.0 + seed)), 6.0) * .5;
    a = max(1.0 - smoothstep(.15, .35, d), (1.0 - smoothstep(.2, .6 + r, d)) * .5);
  } else {                             // flaque de sang, bords en gouttes, reflet
    float n = rf(vUv * 2.5 + seed);
    a = 1.0 - smoothstep(.45, .75, d + (n - .5) * .6);
    col += vec3(.25, .05, .05) * smoothstep(.6, .9, rf(vUv * 6.0 + seed));
  }
  float al = a * vCol.a; if (al < .004) discard;
  if (uLin > .5) col = pow(col, vec3(2.2));
  if (vInfo.y > .5) gl_FragColor = vec4(col * al * (1.0 - vFog * .85), 0.0);
  else gl_FragColor = vec4(mix(col, fogColor, vFog) * al, al);
}`;
function rxMat(vs, fs, sol){
  return new THREE.ShaderMaterial({
    uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, { uLin: { value: 0 }, uFeu: { value: RXX_REGL.feu }, uSol: { value: new THREE.Vector3(0, 1, 0) }, uAmb: { value: 1 },
      uPres: { value: new THREE.Vector3(RXX_REGL.pres[0], RXX_REGL.pres[1], RXX_REGL.ecran) } }]),
    vertexShader: vs, fragmentShader: fs, fog: true, transparent: true, depthWrite: false, depthTest: true,
    blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    toneMapped: false, side: THREE.DoubleSide, polygonOffset: !!sol, polygonOffsetFactor: sol ? -2 : 0, polygonOffsetUnits: sol ? -4 : 0
  });
}
function rxGeo(N, vel){
  const g = new THREE.InstancedBufferGeometry();
  g.setAttribute('coin', new THREE.BufferAttribute(new Float32Array([-1, -1, 1, -1, 1, 1, -1, 1]), 2));
  g.setIndex([0, 1, 2, 0, 2, 3]);
  const at = (nom, k) => { const a = new THREE.InstancedBufferAttribute(new Float32Array(N * k), k); a.setUsage(THREE.DynamicDrawUsage); g.setAttribute(nom, a); return a; };
  const o = { g, pos: at('iPos', 3), info: at('iInfo', 4), col: at('iCol', 4), ext: at('iExt', 4), vel: vel ? at('iVel', 4) : null };
  g.instanceCount = 0;
  return o;
}
const RXB = rxCalme(() => {
  const b = rxGeo(RXX_REGL.bouffees, true), s = rxGeo(RXX_REGL.sol, false);
  const mb = new THREE.Mesh(b.g, rxMat(RXX_VS_B, RXX_FS_B, false)), ms = new THREE.Mesh(s.g, rxMat(RXX_VS_S, RXX_FS_S, true));
  [mb, ms].forEach(m => { m.frustumCulled = false; m.visible = false; m.matrixAutoUpdate = false; m.userData.keep = true; scene.add(m); });
  // Seulement dans l'image vue par la caméra du jeu : ni le miroir de la rue mouillée (js/61, autre caméra), ni les passes qui
  // imposent un matériau (profondeur et normales de l'occlusion) ; le nombre d'instances est remis à zéro le temps de ces rendus
  mb.onBeforeRender = (r, sc, cam, g) => { g.instanceCount = cam === camera && !sc.overrideMaterial ? RXX.vus : 0; };
  ms.onBeforeRender = (r, sc, cam, g) => { g.instanceCount = cam === camera && !sc.overrideMaterial ? RXX.solVus : 0; };
  ms.renderOrder = 2; mb.renderOrder = 4;
  // Lumières : 3 (bouches, explosion la plus récente, roquette ou feu le plus proche), dans la scène tant que dure le mode
  const L = [];
  for (let i = 0; i < 3; i++){ const l = new THREE.PointLight(i === 0 ? 0xffc070 : 0xff8a32, 0, i === 0 ? 28 : 60, 2); l.userData.keep = true; L.push({ l, I: 0, k: i === 0 ? 22 : i === 1 ? 3.2 : 14 }); }
  return { b, s, mb, ms, L };
});

/* ---------- Réserve des bouffées ---------- */
const RXP = (() => {
  const N = RXX_REGL.bouffees, F = () => new Float32Array(N);
  return { N, x: F(), y: F(), z: F(), vx: F(), vy: F(), vz: F(), age: F(), vie: F(), ret: F(), s0: F(), s1: F(), rot: F(), rv: F(),
    forme: new Uint8Array(N), add: new Uint8Array(N), c0: new Array(N).fill(RXC.blanc), c1: new Array(N).fill(RXC.blanc),
    a0: F(), grav: F(), frein: F(), monte: F(), tr: F(), sol: new Uint8Array(N), heat: F(), seed: F(), trn: new Uint8Array(N), vent: new Uint8Array(N),
    on: new Uint8Array(N), k: 0 };
})();
// trn : 1 = le débris laisse de la fumée, 2 = il brûle en tombant
function rxP(x, y, z, vx, vy, vz, vie, ret, s0, s1, forme, add, c0, c1, a0, grav, frein, monte, tr, sol, heat, trn){
  const P = RXP, N = P.N; let i = -1;
  for (let k = 0; k < 64; k++){ const j = (P.k + k) % N; if (!P.on[j]){ i = j; break; } }
  if (i < 0) i = P.k; // réserve pleine : la place suivante est reprise
  P.k = (i + 1) % N;
  P.on[i] = 1; P.x[i] = x; P.y[i] = y; P.z[i] = z; P.vx[i] = vx; P.vy[i] = vy; P.vz[i] = vz;
  P.age[i] = 0; P.vie[i] = vie; P.ret[i] = ret; P.s0[i] = s0; P.s1[i] = s1; P.rot[i] = rxH(0, 6.283); P.rv[i] = forme === RXF_DEBRIS ? rxH(-10, 10) : rxH(-.5, .5);
  P.forme[i] = forme; P.add[i] = add; P.c0[i] = c0; P.c1[i] = c1; P.a0[i] = a0; P.grav[i] = grav; P.frein[i] = frein; P.monte[i] = monte; P.tr[i] = tr;
  P.sol[i] = sol ? 1 : 0; P.heat[i] = heat || 0; P.seed[i] = rxR(); P.trn[i] = trn || 0; P.vent[i] = forme === RXF_FUMEE ? 1 : 0;
  return i;
}
/* ---------- Réserve des marques au sol ---------- */
const RXS = (() => {
  const N = RXX_REGL.sol, F = () => new Float32Array(N);
  return { N, x: F(), y: F(), z: F(), age: F(), vie: F(), s0: F(), s1: F(), rot: F(), forme: new Uint8Array(N), add: new Uint8Array(N),
    c: new Array(N).fill(RXC.brule), a0: F(), heat: F(), seed: F(), on: new Uint8Array(N), k: 0 };
})();
function rxSol(x, z, vie, s0, s1, forme, add, c, a0, heat){
  const S_ = RXS, N = S_.N; let i = -1, vieux = 0, va = -1;
  for (let k = 0; k < N; k++){ const j = (S_.k + k) % N; if (!S_.on[j]){ i = j; break; } const r = S_.age[j] / S_.vie[j]; if (r > va){ va = r; vieux = j; } }
  if (i < 0) i = vieux;
  S_.k = (i + 1) % N;
  S_.on[i] = 1; S_.x[i] = x; S_.z[i] = z; S_.y[i] = .03 + (i % 9) * .0025; S_.age[i] = 0; S_.vie[i] = vie;
  S_.s0[i] = s0; S_.s1[i] = s1; S_.rot[i] = rxH(0, 6.283); S_.forme[i] = forme; S_.add[i] = add; S_.c[i] = c; S_.a0[i] = a0; S_.heat[i] = heat || 0; S_.seed[i] = rxR();
}
const rxN = n => { const v = n * RXX.q; const b = Math.floor(v); return b + (rxR() < v - b ? 1 : 0); };

/* ---------- Lumières ---------- */
// 0 : bouches (gauche ou droite) ; 1 : l'explosion la plus récente ; 2 : la roquette ou le feu le plus proche
const RXL_BOUCHE = 0, RXL_BOUM = 1, RXL_RES = 2;
function rxLum(i, x, y, z, I){ const o = RXB.L[i]; if (I < o.I * .6) return; o.l.position.set(x, y, z); o.I = Math.max(o.I, I); }
function rxLumBoum(x, y, z, I){ const o = RXB.L[RXL_BOUM]; o.l.position.set(x, y, z); o.I = I; }
function rxLumPas(dt){
  for (let i = 0; i < RXB.L.length; i++){
    const o = RXB.L[i];
    o.I *= Math.exp(-o.k * dt); if (o.I < .02) o.I = 0;
    if (i === RXL_BOUM && o.I > 0) o.l.color.setRGB(1, .45 + .15 * Math.min(1, o.I / 20), .14);
    o.l.intensity = o.I * (i === RXL_BOUM ? .85 + .15 * Math.sin(RXX.t * 37) : 1);
  }
}
// Niveau de puissance du maximum (js/87-robot-max-puissance) : complet si le fichier manque
const rxPuiss = () => typeof rmxPuiss === 'function' ? rmxPuiss() : { fx:1, gros:1, lumFx:3 };
function rxLumScene(on){
  const n = on ? Math.min(RXB.L.length, rxPuiss().lumFx) : 0; // léger : la lumière des bouches seulement (moins de lumières dans chaque nuanceur)
  if (RXX.dansScene === on && RXX.nLum === n) return; RXX.dansScene = on; RXX.nLum = n;
  for (let i = 0; i < RXB.L.length; i++){ const o = RXB.L[i]; o.I = 0; o.l.intensity = 0; if (i < n) scene.add(o.l); else if (o.l.parent) o.l.parent.remove(o.l); }
}

/* ---------- Recettes ---------- */
// Explosion : x, y, z, rayon de dégâts du jeu (pour la taille), k : force (1 roquette, .7 grenade, 1.6 gros)
function rxBoum(x, y, z, r, k){
  const B = RXX_REGL.boum; RXX.n.boum++;
  k = k || 1;
  const R = Math.max(1.6, r * B.R * k * .55), air = y > 2.2, y0 = Math.max(air ? y : .5, .4);
  // éclair et cœur blanc
  rxP(x, y0 + R * .3, z, 0, 0, 0, .14, 0, R * .9, R * 2.1, RXF_FLASH, 1, RXC.blanc, RXC.jaune, 1, 0, 0, 0, 0, false, 1);
  rxP(x, y0 + R * .3, z, 0, 0, 0, .35, 0, R * .8, R * 1.6, RXF_FEU, 1, RXC.blanc, RXC.jaune, 1, 0, 0, 0, 0, false, 1.4);
  // boule de feu en lobes, en deux temps (vague qui gonfle, puis lobes qui roulent et montent)
  for (let i = 0, n = rxN(B.feu * k); i < n; i++){
    const a = rxH(0, 6.283), up = air ? rxH(-.7, 1) : rxH(.1, 1), h = Math.sqrt(1 - up * up), v = R * rxH(1.4, 3.2);
    rxP(x, y0 + R * .25, z, Math.cos(a) * h * v, up * v, Math.sin(a) * h * v, rxH(.7, 1.3), i * .014, R * rxH(.35, .55), R * rxH(.9, 1.35),
      RXF_FEU, 1, RXC.jaune, RXC.orange, 1, 0, 3.6, 2.4 + rxH(0, 2), 0, false, rxH(1, 1.5));
  }
  // deuxième temps : lobes qui éclatent plus haut, un peu après
  for (let i = 0, n = rxN(B.feu * .5 * k); i < n; i++){
    const a = rxH(0, 6.283), d = R * rxH(.3, .9);
    rxP(x + Math.cos(a) * d, y0 + R * rxH(.6, 1.4), z + Math.sin(a) * d, Math.cos(a) * R * .6, R * rxH(.8, 1.8), Math.sin(a) * R * .6, rxH(.6, 1), rxH(.12, .4), R * rxH(.3, .45), R * rxH(.8, 1.1),
      RXF_FEU, 1, RXC.jaune, RXC.orange, 1, 0, 3, 2, 0, false, rxH(.9, 1.3));
  }
  // fumée noire, épaisse, éclairée par le feu au début, qui monte en colonne
  for (let i = 0, n = rxN(B.noire * k); i < n; i++){
    const a = rxH(0, 6.283), d = R * rxH(.1, .6);
    rxP(x + Math.cos(a) * d, y0 + R * rxH(.2, .9), z + Math.sin(a) * d, Math.cos(a) * rxH(.4, 1.6), rxH(1.6, 4.2), Math.sin(a) * rxH(.4, 1.6),
      rxH(6, 11), rxH(.08, .4), R * rxH(.6, .85), R * rxH(2, 3.2), RXF_FUMEE, 0, RXC.noir, RXC.gris, rxH(.78, .95), 0, .45, .35, 0, false, rxH(.8, 1.3));
  }
  // fumée grise et blanche basse, large, qui cache la rue un moment
  for (let i = 0, n = rxN(B.grise * k); i < n; i++){
    const a = rxH(0, 6.283), v = R * rxH(.8, 2);
    rxP(x + Math.cos(a) * R * .4, y0 + rxH(0, R * .5), z + Math.sin(a) * R * .4, Math.cos(a) * v, rxH(.3, 1.4), Math.sin(a) * v,
      rxH(8, 14), rxH(.15, .6), R * rxH(.7, 1), R * rxH(2.4, 3.6), RXF_FUMEE, 0, RXC.gris, RXC.blancF, rxH(.55, .8), 0, .9, .12, 0, false, rxH(.2, .5));
  }
  // étincelles en traits
  for (let i = 0, n = rxN(B.etin * k); i < n; i++){
    const a = rxH(0, 6.283), up = air ? rxH(-.6, 1) : rxH(.05, .95), h = Math.sqrt(1 - up * up), v = rxH(12, 30) * Math.min(1.3, R / 3);
    rxP(x, y0 + .4, z, Math.cos(a) * h * v, up * v, Math.sin(a) * h * v, rxH(.4, 1.1), 0, rxH(.05, .1), .03, RXF_POINT, 1, RXC.etin0, RXC.etin1, 1, 14, .5, 0, .05, true);
  }
  // débris qui retombent et rebondissent ; certains fument ou brûlent
  for (let i = 0, n = rxN(B.debris * k); i < n; i++){
    const a = rxH(0, 6.283), v = rxH(4, 14) * Math.min(1.3, R / 3), sz = rxH(.08, .26), t = i % 5 === 0 ? 2 : i % 3 === 0 ? 1 : 0;
    rxP(x, y0 + .5, z, Math.cos(a) * v, rxH(6, 17), Math.sin(a) * v, rxH(2.4, 4), 0, sz, sz, RXF_DEBRIS, 0, i % 2 ? RXC.deb : RXC.debC, RXC.deb, 1, 20, .25, 0, 0, true, t === 2 ? .8 : 0, t);
  }
  // braises qui montent et dansent longtemps
  for (let i = 0, n = rxN(B.braises * k); i < n; i++){
    const a = rxH(0, 6.283), d = R * rxH(0, .9);
    rxP(x + Math.cos(a) * d, y0 + rxH(0, R), z + Math.sin(a) * d, rxH(-1.5, 1.5), rxH(1, 4), rxH(-1.5, 1.5), rxH(2, 5), rxH(0, .6), rxH(.035, .07), .02, RXF_POINT, 1, RXC.braise, RXC.rouge, 1, -.4, .6, 0, 0, false);
  }
  if (air && y > 6){ rxSol(x, z, .6, R * 2.4, R * 3.2, RXS_LUEUR, 1, RXC.lueur, .4 * k); return; }
  // poussière soufflée au ras du sol
  for (let i = 0, n = rxN(B.pouss * k); i < n; i++){
    const a = i / B.pouss * 6.283 + rxH(-.2, .2), v = rxH(8, 14) * Math.min(1.3, R / 3);
    rxP(x + Math.cos(a) * .8, .5, z + Math.sin(a) * .8, Math.cos(a) * v, rxH(.3, 1.2), Math.sin(a) * v, rxH(2, 3.5), .02, R * .25, R * rxH(.9, 1.3),
      RXF_FUMEE, 0, RXC.pouss, RXC.poussC, .5, 0, 2.6, .25, 0, false, 0);
  }
  rxSol(x, z, .5, R * .3, R * 3.2, RXS_ANNEAU, 1, RXC.onde, .55);
  rxSol(x, z, .9, R * 2.4, R * 3.4, RXS_LUEUR, 1, RXC.lueur, .7 * k);
  rxSol(x, z, 26, R * rxH(.9, 1.15), R * 1.15, RXS_BRULE, 0, RXC.brule, .85, 1);
  rxLumBoum(x, y0 + R * .6, z, B.lum * k);
}
// Coup de feu du bras gauche : flamme de bouche, fumée, traçante et impact (le point d'impact est calculé à part : aucun effet
// sur le jeu, qui a déjà tiré ses propres balles)
const rxV = new THREE.Vector3(), rxV2 = new THREE.Vector3(), rxV3 = new THREE.Vector3(), rxFwd = new THREE.Vector3(), rxRay = new THREE.Raycaster();
const rxBouche = [new THREE.Vector3(), new THREE.Vector3()], rxTouches = [];
function rxBoucheCalc(i, src){
  // Position à l'écran de la flamme de l'habitacle (scène de l'arme en main), reportée dans la rue à 4,5 m de l'œil
  const o = rxBouche[i];
  if (!src || typeof vmCam !== 'object'){ o.copy(camera.position); return o; }
  src.updateWorldMatrix(true, false); rxV.setFromMatrixPosition(src.matrixWorld);
  vmCam.updateMatrixWorld(); rxV.applyMatrix4(vmCam.matrixWorldInverse).applyMatrix4(vmCam.projectionMatrix);
  rxV.z = .5; rxV.unproject(camera); rxV.sub(camera.position).normalize();
  return o.copy(camera.position).addScaledVector(rxV, 4.5);
}
function rxTir(id){
  RXX.n.tir++;
  const m = rxBouche[0], W = typeof WEAPONS === 'object' ? WEAPONS[id] : null, sp = W && W.spread != null ? W.spread : .02;
  // flamme de bouche et lumière
  rxFwd.set(0, 0, -1).applyQuaternion(camera.quaternion);
  rxP(m.x + rxFwd.x * .4, m.y + rxFwd.y * .4, m.z + rxFwd.z * .4, rxFwd.x * 3, rxFwd.y * 3, rxFwd.z * 3, .05, 0, rxH(.45, .75), rxH(.8, 1.1), RXF_FLASH, 1, RXC.jaune, RXC.orange, 1, 0, 0, 0, 0, false, 1);
  rxP(m.x + rxFwd.x * .6, m.y + rxFwd.y * .6, m.z + rxFwd.z * .6, rxFwd.x * 14, rxFwd.y * 14, rxFwd.z * 14, .07, 0, rxH(.25, .35), rxH(.55, .8), RXF_FEU, 1, RXC.blanc, RXC.orange, 1, 0, 6, 0, 0, false, 1.5);
  for (let i = 0; i < 2; i++){ const v = rxH(10, 18); rxP(m.x + rxFwd.x * .5, m.y + rxFwd.y * .5, m.z + rxFwd.z * .5, (rxFwd.x + rxH(-.35, .35)) * v, (rxFwd.y + rxH(-.2, .4)) * v, (rxFwd.z + rxH(-.35, .35)) * v, rxH(.06, .14), 0, .03, .015, RXF_POINT, 1, RXC.etin0, RXC.etin1, 1, 8, 1, 0, .025, false); }
  rxLum(RXL_BOUCHE, m.x + rxFwd.x * 1.5, m.y + .3, m.z + rxFwd.z * 1.5, RXX_REGL.tir.lum * rxH(.8, 1.2));
  if (rxR() < RXX_REGL.tir.fumee) rxP(m.x + rxFwd.x * .8, m.y, m.z + rxFwd.z * .8, rxFwd.x * 2 + rxH(-.3, .3), rxH(.3, .9), rxFwd.z * 2, rxH(1.2, 2.2), 0, .12, rxH(.7, 1.1), RXF_FUMEE, 0, RXC.grisC, RXC.blancF, .28, 0, 1.6, .25, 0, false, 0);
  // direction de la balle (même dispersion que l'arme)
  rxFwd.set(rxH(-1, 1) * sp, rxH(-1, 1) * sp, -1).normalize().applyQuaternion(camera.quaternion);
  rxRay.set(camera.position, rxFwd); rxRay.far = 240;
  let dist = 240, quoi = 0; // 0 rien, 1 zombie, 2 sol, 3 mur
  if (RXX.rayon < 0 && typeof hitMeshes === 'object'){ // un seul lancer de rayon par image ; les balles suivantes de l'image le reprennent
    RXX.rayon = 240; RXX.rayonQ = 0; rxTouches.length = 0;
    rxRay.intersectObjects(hitMeshes, false, rxTouches);
    for (let i = 0; i < rxTouches.length; i++){ const h = rxTouches[i], z = h.object.userData.z; if ((z && !z.dead) || h.object.userData.onHit){ RXX.rayon = h.distance; RXX.rayonQ = z ? 1 : 3; break; } }
    rxTouches.length = 0;
  }
  if (RXX.rayonQ){ dist = RXX.rayon; quoi = RXX.rayonQ; }
  if (quoi === 0 && rxFwd.y < -.003){ const t = -camera.position.y / rxFwd.y; if (t < dist){ dist = t; quoi = 2; } }
  const mur = RXX_REGL.tir.mur;
  if (Math.abs(rxFwd.x) > 1e-3){ const t = ((rxFwd.x > 0 ? mur : -mur) - camera.position.x) / rxFwd.x; if (t > 0 && t < dist){ dist = t; quoi = 3; } }
  rxV3.copy(camera.position).addScaledVector(rxFwd, dist); // point d'impact
  rxV2.copy(rxV3).sub(m); const L = rxV2.length(); rxV2.normalize();
  const vit = RXX_REGL.tir.trace, vol = L / vit;
  RXX.n.trace++;
  rxP(m.x + rxV2.x, m.y + rxV2.y, m.z + rxV2.z, rxV2.x * vit, rxV2.y * vit, rxV2.z * vit, Math.max(.02, vol - 1 / vit), 0, .07, .06, RXF_POINT, 1, RXC.trace, RXC.etin1, 1, 0, 0, 0, .045, false);
  if (quoi) rxImpact(rxV3.x, rxV3.y, rxV3.z, quoi, vol);
}
function rxImpact(x, y, z, quoi, ret){
  RXX.n.impact++;
  if (quoi === 1){ // zombie : brume et gouttes de sang
    for (let i = 0; i < 3; i++) rxP(x, y, z, rxH(-1, 1), rxH(-.3, 1), rxH(-.5, 1.5), rxH(.3, .6), ret, .1, rxH(.4, .7), RXF_FUMEE, 0, RXC.sang, RXC.sangF, .7, 0, 2, 0, 0, false, 0);
    for (let i = 0; i < 5; i++) rxP(x, y, z, rxH(-2.5, 2.5), rxH(0, 3.5), rxH(-1, 3), rxH(.6, 1.2), ret, rxH(.025, .05), .03, RXF_GOUTTE, 0, RXC.sang, RXC.sangF, 1, 14, 0, 0, 0, true);
    return;
  }
  // sol ou mur : étincelles, poussière, éclats, trou
  const nx = quoi === 3 ? -Math.sign(x) : 0, ny = quoi === 2 ? 1 : 0;
  for (let i = 0; i < 4; i++){ const v = rxH(5, 12); rxP(x, y, z, (nx + rxH(-.7, .7)) * v, (ny + rxH(0, .9)) * v, rxH(-.7, .7) * v, rxH(.15, .35), ret, .04, .02, RXF_POINT, 1, RXC.etin0, RXC.etin1, 1, 12, .5, 0, .03, true); }
  rxP(x, y, z, nx * 1.5, ny * 1 + rxH(.3, 1), rxH(-.5, .5), rxH(.8, 1.4), ret, .15, rxH(.6, 1), RXF_FUMEE, 0, RXC.pouss, RXC.poussC, .55, 0, 2, .2, 0, false, 0);
  for (let i = 0; i < 2; i++) rxP(x, y, z, (nx + rxH(-.6, .6)) * 4, rxH(2, 5), rxH(-2, 2), rxH(.6, 1.1), ret, rxH(.03, .06), .04, RXF_DEBRIS, 0, RXC.debC, RXC.deb, 1, 18, .2, 0, 0, true);
  if (quoi === 2 && rxR() < .5) rxSol(x, z, 9, .14, .18, RXS_TROU, 0, RXC.trou, .85);
}
// Roquette en vol : flamme, lumière, fumée épaisse posée le long du trajet
function rxRoquette(o, px, py, pz, dt){
  const p = o.m.position, v = o.v, sp = v.length() || 1, R = RXX_REGL.roquette;
  const bx = p.x - v.x / sp * .7, by = p.y - v.y / sp * .7, bz = p.z - v.z / sp * .7;
  rxP(bx, by, bz, -v.x * .05, -v.y * .05, -v.z * .05, .07, 0, rxH(.35, .55), .25, RXF_FEU, 1, RXC.blanc, RXC.jaune, 1, 0, 0, 0, 0, false, 1.5);
  rxP(bx, by, bz, -v.x * .3, -v.y * .3, -v.z * .3, .06, 0, .09, .05, RXF_POINT, 1, RXC.jaune, RXC.orange, 1, 0, 0, 0, .02, false);
  const dx = p.x - px, dy = p.y - py, dz = p.z - pz, L = Math.sqrt(dx * dx + dy * dy + dz * dz), n = Math.min(14, Math.ceil(L / R.pas));
  for (let i = 0; i < n; i++){
    const f = i / n;
    rxP(px + dx * f - v.x / sp * .9, py + dy * f - v.y / sp * .9, pz + dz * f - v.z / sp * .9, rxH(-.4, .4), rxH(.1, .6), rxH(-.4, .4),
      rxH(R.vie[0], R.vie[1]), 0, rxH(.22, .32), rxH(1.4, 2.4), RXF_FUMEE, 0, RXC.grisC, RXC.blancF, rxH(.55, .75), 0, .6, .15, 0, false, i === 0 ? .6 : .15);
  }
}
// Départ d'une roquette : souffle de fumée au bras droit
function rxDepart(o){
  RXX.n.roquette++;
  const m = rxBoucheCalc(1, typeof mechFlashR === 'object' ? mechFlashR : null);
  rxFwd.set(0, 0, -1).applyQuaternion(camera.quaternion);
  for (let i = 0; i < 9; i++) rxP(m.x, m.y, m.z, rxFwd.x * rxH(-3, 6) + rxH(-1.5, 1.5), rxH(0, 1.5), rxFwd.z * rxH(-3, 6) + rxH(-1.5, 1.5), rxH(1.6, 3), 0, .3, rxH(1.2, 2), RXF_FUMEE, 0, RXC.grisC, RXC.blancF, .6, 0, 1.4, .2, 0, false, .4);
  rxP(m.x + rxFwd.x, m.y + rxFwd.y, m.z + rxFwd.z, 0, 0, 0, .08, 0, 1, 1.6, RXF_FLASH, 1, RXC.jaune, RXC.orange, 1, 0, 0, 0, 0, false, 1);
  rxLum(RXL_BOUCHE, m.x + rxFwd.x * 2, m.y + .3, m.z + rxFwd.z * 2, RXX_REGL.tir.lum * 1.6);
}
// Pas du robot : poussière et fissures sous le pied
function rxPas(cote){
  RXX.n.pas++;
  const P = RXX_REGL.pas, x = (typeof MECH === 'object' ? MECH.x : 0) + cote * 1.5, z = (typeof MECH_CAM === 'object' ? MECH_CAM.z : -5.5) - 2.2;
  for (let i = 0; i < P.pouss; i++){ const a = i / P.pouss * 6.283 + rxH(-.2, .2), v = rxH(2, 4.5); rxP(x + Math.cos(a) * .7, .25, z + Math.sin(a) * .7, Math.cos(a) * v, rxH(.2, .9), Math.sin(a) * v, rxH(1.4, 2.4), 0, .3, rxH(1, 1.6), RXF_FUMEE, 0, RXC.pouss, RXC.poussC, .5, 0, 2.4, .2, 0, false, 0); }
  for (let i = 0; i < 6; i++) rxP(x, .2, z, rxH(-3, 3), rxH(2, 5), rxH(-3, 3), rxH(.8, 1.4), 0, rxH(.03, .07), .05, RXF_DEBRIS, 0, RXC.debC, RXC.deb, 1, 18, .2, 0, 0, true);
  rxSol(x, z, P.fissure, 1.6, 1.9, RXS_FISSURE, 0, RXC.fissure, .8);
}
// Mort : gerbe de sang, morceaux, flaque (plus gros pour les gros)
function rxTue(z){
  if (!z || !z.g) return;
  RXX.n.tue++;
  const p = z.g.position, sc = Math.max(.7, z.g.scale.y || 1), y = p.y + (z.aimY != null ? z.aimY : 1.1) * sc * .9, n = Math.min(3, sc);
  for (let i = 0; i < 6 * n; i++) rxP(p.x, y, p.z, rxH(-2, 2), rxH(0, 2), rxH(-2, 2), rxH(.5, .9), 0, .2 * sc, rxH(.8, 1.3) * sc, RXF_FUMEE, 0, RXC.sang, RXC.sangF, .75, 0, 2.2, 0, 0, false, 0);
  for (let i = 0; i < 14 * n; i++) rxP(p.x, y, p.z, rxH(-4, 4), rxH(1, 6), rxH(-4, 4), rxH(.8, 1.6), 0, rxH(.03, .07) * sc, .04, RXF_GOUTTE, 0, RXC.sang, RXC.sangF, 1, 16, 0, 0, 0, true);
  for (let i = 0; i < 5 * n; i++) rxP(p.x, y, p.z, rxH(-4, 4), rxH(2, 7), rxH(-4, 4), rxH(2, 3.5), 0, rxH(.07, .15) * sc, .1, i % 2 ? RXF_GOUTTE : RXF_DEBRIS, 0, RXC.chair, RXC.sangF, 1, 18, .2, 0, 0, true);
  rxSol(p.x, p.z, 22, .6 * sc, rxH(1.4, 2) * sc, RXS_SANG, 0, RXC.sangF, .92);
}

/* ---------- Avancer et remplir les deux géométries ---------- */
function rxPas1(dt, dz){
  const P = RXX_REGL.vent, Pp = RXP, G = RXX_REGL.grosTaille;
  // Trop de grosses bouffées vivantes, ou images trop lentes : elles vieillissent plus vite (fondu, pas de coupure)
  const trop = Math.max(0, RXX.gros / (RXX_REGL.gros * rxPuiss().gros) - 1), vite = 1 + trop * 4 + (1 - RXX.q) * 3;
  let gros = 0;
  for (let i = 0; i < Pp.N; i++){
    if (!Pp.on[i]) continue;
    Pp.z[i] += dz;
    if (Pp.ret[i] > 0){ Pp.ret[i] -= dt; continue; }
    const g = Pp.forme[i] === RXF_FUMEE && Pp.s1[i] > G; if (g) gros++;
    Pp.age[i] += g || (Pp.forme[i] === RXF_FUMEE && vite > 1.5) ? dt * vite : dt; if (Pp.age[i] >= Pp.vie[i]){ Pp.on[i] = 0; continue; }
    const fr = Math.exp(-Pp.frein[i] * dt);
    Pp.vx[i] *= fr; Pp.vz[i] *= fr; Pp.vy[i] = Pp.vy[i] * fr + (Pp.monte[i] - Pp.grav[i]) * dt;
    Pp.x[i] += Pp.vx[i] * dt; Pp.y[i] += Pp.vy[i] * dt; Pp.z[i] += Pp.vz[i] * dt;
    if (Pp.vent[i]){ const u = Math.min(1, Pp.age[i] / 2); Pp.x[i] += P[0] * u * dt; Pp.z[i] += P[2] * u * dt; }
    Pp.rot[i] += Pp.rv[i] * dt;
    if (Pp.sol[i] && Pp.y[i] < .05){
      Pp.y[i] = .05;
      if (Pp.vy[i] < -2){ Pp.vy[i] *= -.3; Pp.vx[i] *= .55; Pp.vz[i] *= .55; } else { Pp.vy[i] = 0; Pp.vx[i] *= .6; Pp.vz[i] *= .6; Pp.rv[i] *= .6; }
      if (Pp.forme[i] === RXF_GOUTTE && Pp.c0[i] === RXC.sang && rxR() < .08) rxSol(Pp.x[i], Pp.z[i], 14, .08, .14, RXS_SANG, 0, RXC.sangF, .9);
    } else if (Pp.y[i] < .1 && Pp.forme[i] === RXF_FUMEE){ Pp.y[i] = .1; if (Pp.vy[i] < 0) Pp.vy[i] = 0; }
    if (Pp.trn[i] && Pp.y[i] > .2 && rxR() < dt * (Pp.trn[i] === 2 ? 30 : 16)){
      const b = Pp.trn[i] === 2;
      rxP(Pp.x[i], Pp.y[i], Pp.z[i], 0, .4, 0, b ? .25 : rxH(1.4, 2.4), 0, b ? .14 : .22, b ? .3 : rxH(.9, 1.4), b ? RXF_FEU : RXF_FUMEE, b ? 1 : 0, b ? RXC.jaune : RXC.gris, b ? RXC.orange : RXC.grisC, b ? 1 : .32, 0, 1, .2, 0, false, b ? 1.2 : .1);
    }
    if (Pp.heat[i] > 0 && Pp.forme[i] !== RXF_FEU) Pp.heat[i] = Math.max(0, Pp.heat[i] - dt * (Pp.forme[i] === RXF_FUMEE ? 1.1 : .4));
  }
  RXX.gros = gros;
  const S_ = RXS;
  for (let i = 0; i < S_.N; i++){ if (!S_.on[i]) continue; S_.z[i] += dz; S_.age[i] += dt; if (S_.age[i] >= S_.vie[i] || S_.z[i] > 30) S_.on[i] = 0; }
}
function rxEcrire(extra){
  const P = RXP, B = RXB.b, pa = B.pos.array, va = B.vel.array, ia = B.info.array, ca = B.col.array, ea = B.ext.array;
  let n = 0;
  for (let pass = 0; pass < 2; pass++){ // fumée, débris et sang d'abord, puis le feu et les lueurs par-dessus
    for (let i = 0; i < P.N; i++){
      if (!P.on[i] || P.ret[i] > 0 || P.add[i] !== pass) continue;
      const u = P.age[i] / P.vie[i], f = P.forme[i];
      let s, a;
      if (f === RXF_FUMEE){ s = P.s0[i] + (P.s1[i] - P.s0[i]) * (1 - Math.pow(1 - u, 2.2)); a = Math.min(1, u / .06) * Math.pow(1 - u, 1.1); }
      else if (f === RXF_DEBRIS || f === RXF_GOUTTE){ s = P.s0[i]; a = u > .85 ? (1 - u) / .15 : 1; }
      else if (f === RXF_POINT){ s = P.s0[i] + (P.s1[i] - P.s0[i]) * u; a = (1 - u * u) * (P.grav[i] < 0 ? .6 + .4 * Math.sin(RXX.t * 20 + i) : 1); }
      else if (f === RXF_FLASH){ s = P.s0[i] + (P.s1[i] - P.s0[i]) * u; a = 1 - u; }
      else { s = P.s0[i] + (P.s1[i] - P.s0[i]) * (1 - (1 - u) * (1 - u)); a = Math.pow(1 - u, .9); }
      const c0 = P.c0[i], c1 = P.c1[i], k = f === RXF_FUMEE ? u : Math.min(1, u * 1.3);
      pa[n * 3] = P.x[i]; pa[n * 3 + 1] = P.y[i]; pa[n * 3 + 2] = P.z[i];
      if (P.tr[i] > 0){ va[n * 4] = P.vx[i]; va[n * 4 + 1] = P.vy[i]; va[n * 4 + 2] = P.vz[i]; va[n * 4 + 3] = P.tr[i]; }
      else { va[n * 4] = va[n * 4 + 1] = va[n * 4 + 2] = 0; va[n * 4 + 3] = 0; }
      ia[n * 4] = s; ia[n * 4 + 1] = P.rot[i]; ia[n * 4 + 2] = f; ia[n * 4 + 3] = P.add[i];
      ca[n * 4] = c0[0] + (c1[0] - c0[0]) * k; ca[n * 4 + 1] = c0[1] + (c1[1] - c0[1]) * k; ca[n * 4 + 2] = c0[2] + (c1[2] - c0[2]) * k; ca[n * 4 + 3] = P.a0[i] * a;
      ea[n * 4] = f === RXF_FEU ? P.heat[i] * (1 - u * .8) : P.heat[i]; ea[n * 4 + 1] = P.seed[i]; ea[n * 4 + 2] = P.age[i]; ea[n * 4 + 3] = 0;
      n++;
    }
    if (pass === 0 && extra) n = extra(n, pa, va, ia, ca, ea, P.N);
  }
  B.g.instanceCount = n; RXB.mb.visible = n > 0; RXX.vus = n;
  if (n){ rxEnvoi(B.pos, n, 3); rxEnvoi(B.vel, n, 4); rxEnvoi(B.info, n, 4); rxEnvoi(B.col, n, 4); rxEnvoi(B.ext, n, 4); }
  const G = RXB.s, S_ = RXS, gp = G.pos.array, gi = G.info.array, gc = G.col.array, ge = G.ext.array;
  let m = 0;
  for (let pass = 0; pass < 2; pass++){
    for (let i = 0; i < S_.N; i++){
      if (!S_.on[i] || S_.add[i] !== pass) continue;
      const u = S_.age[i] / S_.vie[i], f = S_.forme[i], grow = f === RXS_BRULE || f === RXS_FISSURE || f === RXS_TROU ? Math.min(1, u * 40) : f === RXS_SANG ? Math.min(1, u * 6) : 1 - (1 - u) * (1 - u);
      const s = S_.s0[i] + (S_.s1[i] - S_.s0[i]) * grow;
      let a;
      if (f === RXS_ANNEAU) a = 1 - u; else if (f === RXS_LUEUR) a = Math.pow(1 - u, 1.6);
      else { const rest = S_.vie[i] - S_.age[i]; a = Math.min(1, S_.age[i] / .1) * Math.min(1, rest / Math.min(5, S_.vie[i] * .4)); }
      gp[m * 3] = S_.x[i]; gp[m * 3 + 1] = S_.y[i]; gp[m * 3 + 2] = S_.z[i];
      gi[m * 4] = s; gi[m * 4 + 1] = S_.rot[i]; gi[m * 4 + 2] = f; gi[m * 4 + 3] = S_.add[i];
      const c = S_.c[i]; gc[m * 4] = c[0]; gc[m * 4 + 1] = c[1]; gc[m * 4 + 2] = c[2]; gc[m * 4 + 3] = S_.a0[i] * a;
      ge[m * 4] = f === RXS_BRULE ? Math.max(0, 1 - S_.age[i] / 6) : 0; ge[m * 4 + 1] = S_.seed[i]; ge[m * 4 + 2] = 0; ge[m * 4 + 3] = 0;
      m++;
    }
  }
  G.g.instanceCount = m; RXB.ms.visible = m > 0; RXX.solVus = m;
  if (m){ rxEnvoi(G.pos, m, 3); rxEnvoi(G.info, m, 4); rxEnvoi(G.col, m, 4); rxEnvoi(G.ext, m, 4); }
}
// N'envoyer à la carte que la partie vivante d'un attribut
function rxEnvoi(a, n, k){ a.updateRange.offset = 0; a.updateRange.count = n * k; a.needsUpdate = true; }
function rxVider(){
  RXP.on.fill(0); RXS.on.fill(0);
  RXB.b.g.instanceCount = 0; RXB.s.g.instanceCount = 0; RXB.mb.visible = RXB.ms.visible = false; RXX.vus = RXX.solVus = 0;
  RXX.rq.length = 0; RXX.bm.length = 0;
}

/* ---------- Lire le jeu à chaque image ---------- */
function rxLire(dt){
  // Balles du bras gauche : le robot remet le chargeur plein au début de chaque image (js/39), ce qui manque a été tiré
  const wl = typeof mW === 'function' ? mW('L') : 'minigun';
  if (state === 'mech' && !MECH.paused && typeof magSize === 'function' && S && S.ammo && typeof WEAPONS === 'object' && WEAPONS[wl] && !WEAPONS[wl].kind){
    const n = Math.min(6, Math.max(0, magSize(wl) - S.ammo[wl]));
    if (n) rxBoucheCalc(0, typeof mechFlashL === 'object' ? mechFlashL : null);
    RXX.rayon = -1;
    for (let i = 0; i < n; i++) rxTir(wl);
  }
  if (typeof ARM !== 'object') return;
  // Roquettes et grenades : départ, vol
  let proche = 1e9;
  for (let i = 0; i < ARM.rockets.length; i++){
    const o = ARM.rockets[i], pr = RXX.rq[i] || (RXX.rq[i] = { vis: false, life: 0, x: 0, y: 0, z: 0 });
    const p = o.m.position;
    if (o.m.visible){
      if (!pr.vis || o.life < pr.life){ rxDepart(o); pr.x = p.x; pr.y = p.y; pr.z = p.z; }
      rxRoquette(o, pr.x, pr.y, pr.z, dt);
      const d = Math.abs(p.z - camera.position.z); // la plus proche garde la lumière de réserve
      if (d < proche){ proche = d; RXB.L[RXL_RES].l.position.copy(p); RXB.L[RXL_RES].I = Math.max(RXB.L[RXL_RES].I, RXX_REGL.roquette.lum * rxH(.85, 1.1)); }
    }
    pr.vis = o.m.visible; pr.life = o.life; pr.x = p.x; pr.y = p.y; pr.z = p.z;
  }
  // Explosions (js/20) : une neuve quand une boule naît ou repart à neuf
  for (let i = 0; i < ARM.booms.length; i++){
    const b = ARM.booms[i], pr = RXX.bm[i] || (RXX.bm[i] = { vis: false, life: 0 });
    if (b.m.visible && (!pr.vis || b.life > pr.life + 1e-6)){
      const p = b.m.position, r = b.size / 2.4;
      rxBoum(p.x, p.y < 1.2 ? 0 : p.y, p.z, r, typeof mW === 'function' && mW('R') === 'gl' ? .65 : 1);
    }
    pr.vis = b.m.visible; pr.life = b.life;
  }
  // Flammes du lance-flammes lourd : feu en volume et lueur
  let fl = null;
  for (let i = 0; i < ARM.flames.length; i++){
    const f = ARM.flames[i];
    if (!f.m.visible) continue; if (!fl) fl = f;
    if (rxR() < .5) rxP(f.m.position.x, f.m.position.y, f.m.position.z, f.v.x * .3, f.v.y * .3 + .5, f.v.z * .3, rxH(.25, .45), 0, .4 * f.size, 1.6 * f.size, RXF_FEU, 1, RXC.jaune, RXC.orange, .9, 0, 1, 1.5, 0, false, 1.2);
    if (rxR() < .15) rxP(f.m.position.x, f.m.position.y + .5, f.m.position.z, 0, 1.2, 0, rxH(1.5, 2.5), .2, .5, 2, RXF_FUMEE, 0, RXC.noir, RXC.gris, .6, 0, .6, .4, 0, false, .8);
  }
  if (fl) rxLum(RXL_BOUCHE, fl.m.position.x, fl.m.position.y + 1, fl.m.position.z, 6);
}
// Pas : même moment que le jeu (sinus du pas qui change de signe, js/39)
function rxPasLire(){
  if (typeof MECH !== 'object') return;
  const was = Math.sin(RXX.step), now = Math.sin(MECH.step);
  if (MECH.step !== RXX.step && (was > 0) !== (now > 0) && state === 'mech') rxPas(now > 0 ? 1 : -1);
  RXX.step = MECH.step;
}
// Moments des monstres du robot (js/73) : explosion d'acide du Mortier, mur qui s'écroule sous le Bélier
function rxMonstre(quoi, z){
  if (!RXX.actif || !z || !z.g) return;
  if (quoi === 'impact'){
    const p = typeof mr2V === 'object' ? mr2V : z.g.position, x = p.x, zz = p.z; // mr2V : point d'impact de l'obus (js/73)
    rxBoum(x, 0, zz, 3, .7);
    for (let i = 0; i < 12; i++) rxP(x, .4, zz, rxH(-1, 1), rxH(.4, 1.5), rxH(-1, 1), rxH(2, 4), rxH(0, .3), .5, rxH(1.8, 3), RXF_FUMEE, 0, RXC.vertS, RXC.gris, .6, 0, .6, .3, 0, false, 0);
  } else if (quoi === 'sonne'){
    const s = z.mrSide || Math.sign(z.g.position.x) || 1, p = z.g.position;
    for (let i = 0; i < 14; i++) rxP(s * 12, rxH(.5, 4), p.z + rxH(-2, 2), -s * rxH(1, 4), rxH(0, 1.5), rxH(-1, 1), rxH(2.5, 4.5), 0, .6, rxH(2, 3.4), RXF_FUMEE, 0, RXC.pouss, RXC.poussC, .7, 0, 1, .15, 0, false, 0);
  }
}

/* ---------- Chaque image ---------- */
const rxSoleil = new THREE.Vector3(), rxSolMonde = new THREE.Vector3(.35, .85, .4).normalize();
let rxExtra = null; // js/89-robot-max-fx2.js : bouffées écrites directement (air, vapeur, yeux)
// Couleurs linéaires : la chaîne Haute définition du robot au maximum (js/58, js/87) calcule en linéaire et convertit à la fin
// dans sa passe de couleurs (outputEncoding reste celui de départ) : on suit donc la chaîne active, pas outputEncoding
function rxLin(){ return typeof HD !== 'undefined' && !!HD.pret && !HD.casse && (typeof rmxActif === 'function' ? !!rmxActif() : typeof styleHD === 'function' && !!styleHD()); }
function rxActif(){ return RXX_REGL.on && typeof styleRobotMax === 'function' && !!styleRobotMax() && typeof MECH === 'object' && MECH.on; }
function rxImage(dt){
  dt = Math.min(.1, dt || 0);
  if (!rxActif()){
    if (RXX.actif){ rxVider(); RXX.actif = false; RXX.rue = -1; rxLumScene(false); if (typeof rx2Sortir === 'function') rx2Sortir(); }
    return;
  }
  if (!RXX.actif){ RXX.actif = true; RXX.dist = MECH.dist; RXX.step = MECH.step; rxLumScene(true);
    if (typeof ARM === 'object'){
      ARM.rockets.forEach((o, i) => { RXX.rq[i] = { vis: o.m.visible, life: o.life, x: o.m.position.x, y: o.m.position.y, z: o.m.position.z }; });
      ARM.booms.forEach((b, i) => { RXX.bm[i] = { vis: b.m.visible, life: b.life }; }); } }
  if (RXX.dansScene && RXX.nLum !== Math.min(RXB.L.length, rxPuiss().lumFx)) rxLumScene(true); // niveau changé
  if (RXX.rue !== MECH.street){ if (RXX.rue !== -1) rxVider(); RXX.rue = MECH.street; } // nouvelle rue : sol propre
  const pause = MECH.paused || state !== 'mech';
  const dz = MECH.dist - RXX.dist; RXX.dist = MECH.dist;
  const lin = rxLin() ? 1 : 0;
  // Éclairage de la fumée : soleil vu de la caméra, ambiance tirée de la couleur du brouillard (nuit : sombre)
  rxSoleil.copy(rxSolMonde).transformDirection(camera.matrixWorldInverse);
  const fc = scene.fog ? scene.fog.color : null, amb = fc ? Math.min(1, Math.max(.25, (fc.r + fc.g + fc.b) / 1.3)) : 1;
  for (let k = 0; k < 2; k++){ const u = (k ? RXB.ms : RXB.mb).material.uniforms; u.uLin.value = lin; u.uSol.value.copy(rxSoleil); u.uAmb.value = amb; }
  if (pause || dt <= 0){ rxEcrire(rxExtra); return; }
  RXX.t += dt;
  RXX.ema += (dt - RXX.ema) * .05;
  RXX.q = (RXX.ema > 1 / 25 ? .6 : RXX.ema > 1 / 40 ? .85 : 1) * rxPuiss().fx; // niveau de puissance (js/87-robot-max-puissance)
  rxLire(dt);
  rxPasLire();
  rxPas1(dt, Math.abs(dz) < 5 ? dz : 0);
  if (typeof rx2Image === 'function') rx2Image(dt, dz);
  rxLumPas(dt);
  rxEcrire(rxExtra);
}
Jeu.on('image', dt => { try { rxImage(dt); } catch (e) { errNote(e); } });
Jeu.on('tue', (z, was) => { try { if (was && RXX.actif) rxTue(z); } catch (e) { errNote(e); } });
Jeu.on('monstre', (quoi, z) => { try { rxMonstre(quoi, z); } catch (e) { errNote(e); } });

// Accès pour les tests automatiques et les captures
window.__robotMaxFx = { RXX, RXX_REGL, RXP, RXS, RXB, rxBoum, rxTir, rxTue, rxPas, rxVider, rxImage, rxActif,
  get bouffees(){ let n = 0; for (let i = 0; i < RXP.N; i++) if (RXP.on[i]) n++; return n; },
  get marques(){ let n = 0; for (let i = 0; i < RXS.N; i++) if (RXS.on[i]) n++; return n; },
  get lumieres(){ return RXB.L.filter(o => o.l.parent).length; }, rxLin };
