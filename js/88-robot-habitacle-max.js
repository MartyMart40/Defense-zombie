'use strict';
/* ================= Robot au maximum : habitacle, manettes, bras et jambes en matériaux physiques (dossier 134) ================= */
// Seulement quand styleRobotMax() est vrai (choix « Ultra », ordi, mode robot : js/57). Ce que le pilote voit de près :
//   - mains gantées et manettes détaillées (js/88-robot-mains-max.js) ;
//   - habitacle qui encadre la vue : plafond épais (voyants rouges, vérins, câbles), montants massifs avec boîtiers,
//     interrupteurs et voyants, afficheurs lumineux dans les coins du bas, verre des écrans qui reflète ;
//   - vitre : saletés et rayures légères sur les bords, centre dégagé pour viser ;
//   - bras du robot remontés dans le coin du bas, gros carter détaillé à droite (pochoirs, poignée, tuyaux), canons qui
//     rougissent quand le bras gauche chauffe ; pièces d'origine (habitacle, bras, jambes) en métal usé physique.
// Les pièces d'origine de js/39 et js/40 sont cachées (jamais détruites) et reviennent en quittant le style ; tout ce
// qui est créé ici est libéré en quittant (géométries, matériaux, textures). Lumières à moi dans vmScene (clé chaude,
// remplissage froid, voyants) ; si vmScene.environment existe (js/87, dossier 133), il remplace mon reflet d'ambiance.
// Visuel seulement : tout est créé dans hmCalme (Math.random prêté à mon générateur), aucun chiffre du jeu ne change.

const HMX = {
  on:true,
  carter:.8,          // taille des carters des bras (la place des bras et du tableau de bord : cadrage, js/88-robot-mains-max.js)
  lumiere:{ cle:1.05, remplissage:.3, ciel:.35, contour:.35, ecran:.5, rouge:.7 },
  env:.9,
  avec87:.45          // mes lumières quand js/87 dessine l'habitacle dans l'image HDR (il baisse les appoints)
};
const HM = { pret:false, on:false, neufs:[], caches:[], vus:new Map(), mats:[], geos:[], texs:[], swap:new Map(), lum:[], vmLum:[], t:0, ecrT:0, chaud:0, mains:null, envTex:null };

/* ---------- Hasard à part ---------- */
let hmGr = 1;
const hmRnd = () => { hmGr = (hmGr * 16807) % 2147483647; return (hmGr - 1) / 2147483646; };
function hmCalme(fn){ const R = Math.random; Math.random = hmRnd; try { return fn(); } finally { Math.random = R; } }

/* ---------- Textures dessinées par le code (couleur, rugosité, relief) ---------- */
function hmCanvas(w, h, fn){ const c = document.createElement('canvas'); c.width = w; c.height = h; fn(c.getContext('2d'), w, h); return c; }
function hmTex(cv, rx, ry){
  const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx || 1, ry || 1);
  t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy()); HM.texs.push(t); return t;
}
// Carte de relief (canal rouge = hauteur) vers carte de normales
function hmNormales(hc, force){
  const w = hc.width, h = hc.height, src = hc.getContext('2d').getImageData(0, 0, w, h).data;
  return hmCanvas(w, h, (g) => {
    const img = g.createImageData(w, h), d = img.data, H = (x, y) => src[(((y + h) % h) * w + ((x + w) % w)) * 4] / 255;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++){
      const dx = (H(x + 1, y) - H(x - 1, y)) * force, dy = (H(x, y + 1) - H(x, y - 1)) * force, l = Math.hypot(dx, dy, 1), i = (y * w + x) * 4;
      d[i] = (-dx / l * .5 + .5) * 255; d[i + 1] = (dy / l * .5 + .5) * 255; d[i + 2] = (1 / l * .5 + .5) * 255; d[i + 3] = 255;
    }
    g.putImageData(img, 0, 0);
  });
}
const hmGris = v => { v = Math.round(clamp(v, 0, 255)); return 'rgb(' + v + ',' + v + ',' + v + ')'; };
// Un gris par pixel, dans le même ordre que fillRect pixel par pixel (mêmes valeurs, même suite du hasard), mais d'un seul
// putImageData : 50 à 100 fois plus rapide à l'entrée dans le robot (dossier 146)
function hmPixels(g, w, h, f){
  const im = g.createImageData(w, h), d = im.data;
  for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i += 4){ const v = Math.round(clamp(f(x, y), 0, 255)); d[i] = d[i + 1] = d[i + 2] = v; d[i + 3] = 255; }
  g.putImageData(im, 0, 0);
}
// Gant : tissu croisé (sergé), coutures sur les côtés des doigts (u = .25 et .75), taches d'usure
function hmTexGant(){
  const N = 256;
  const haut = hmCanvas(N, N, (g) => {
    hmPixels(g, N, N, (x, y) => 128 + 34 * Math.sin((x + y) * Math.PI / 3) + 18 * Math.sin(y * Math.PI / 1.5) + (hmRnd() - .5) * 30);
    for (const cx of [64, 192]){ g.fillStyle = hmGris(40); g.fillRect(cx - 2, 0, 4, N); for (let y = 0; y < N; y += 8){ g.fillStyle = hmGris(225); g.fillRect(cx - 1, y, 3, 5); } }
  });
  const coul = hmCanvas(N, N, (g) => {
    g.fillStyle = hmGris(205); g.fillRect(0, 0, N, N);
    for (let i = 0; i < 3000; i++){ g.fillStyle = 'rgba(' + (hmRnd() < .5 ? '255,255,255' : '0,0,0') + ',' + (.05 + hmRnd() * .08) + ')'; g.fillRect(hmRnd() * N, hmRnd() * N, 1 + hmRnd() * 2, 1); }
    for (let i = 0; i < 14; i++){ const x = hmRnd() * N, y = hmRnd() * N, r = 10 + hmRnd() * 30, gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(40,30,20,.25)'); gr.addColorStop(1, 'rgba(40,30,20,0)'); g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); }
    for (const cx of [64, 192]){ g.fillStyle = 'rgba(0,0,0,.45)'; g.fillRect(cx - 2, 0, 4, N); for (let y = 0; y < N; y += 8){ g.fillStyle = 'rgb(232,226,205)'; g.fillRect(cx - 1, y, 2, 5); } }
  });
  const rug = hmCanvas(N, N, (g) => { g.fillStyle = hmGris(215); g.fillRect(0, 0, N, N); for (let i = 0; i < 1500; i++){ g.fillStyle = hmGris(180 + hmRnd() * 75); g.fillRect(hmRnd() * N, hmRnd() * N, 2, 2); } });
  return { map:hmTex(coul, 2, 1), roughnessMap:hmTex(rug, 2, 1), normalMap:hmTex(hmNormales(haut, 2.2), 2, 1) };
}
// Métal peint usé : rayures claires et lisses, coulures sombres, tôle un peu bosselée
function hmTexMetal(){
  const N = 256;
  const coul = hmCanvas(N, N, (g) => {
    g.fillStyle = hmGris(214); g.fillRect(0, 0, N, N);
    for (let i = 0; i < 40; i++){ const x = hmRnd() * N, w = 2 + hmRnd() * 8; const gr = g.createLinearGradient(0, 0, 0, N); gr.addColorStop(0, 'rgba(30,25,20,0)'); gr.addColorStop(.3 + hmRnd() * .4, 'rgba(30,25,20,' + (.08 + hmRnd() * .12) + ')'); gr.addColorStop(1, 'rgba(30,25,20,0)'); g.fillStyle = gr; g.fillRect(x, 0, w, N); }
    for (let i = 0; i < 4000; i++){ g.fillStyle = 'rgba(' + (hmRnd() < .5 ? '255,255,255' : '0,0,0') + ',.06)'; g.fillRect(hmRnd() * N, hmRnd() * N, 1, 1); }
    g.strokeStyle = 'rgba(255,250,240,.5)'; g.lineWidth = 1;
    for (let i = 0; i < 60; i++){ const x = hmRnd() * N, y = hmRnd() * N, a = hmRnd() * 6.3, l = 4 + hmRnd() * 26; g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke(); }
  });
  const rug = hmCanvas(N, N, (g) => {
    g.fillStyle = hmGris(150); g.fillRect(0, 0, N, N);
    for (let i = 0; i < 2500; i++){ g.fillStyle = hmGris(120 + hmRnd() * 80); g.fillRect(hmRnd() * N, hmRnd() * N, 2, 2); }
    g.strokeStyle = hmGris(70); for (let i = 0; i < 60; i++){ const x = hmRnd() * N, y = hmRnd() * N, a = hmRnd() * 6.3, l = 4 + hmRnd() * 26; g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke(); }
  });
  const haut = hmCanvas(N, N, (g) => {
    g.fillStyle = hmGris(128); g.fillRect(0, 0, N, N);
    for (let i = 0; i < 20; i++){ const x = hmRnd() * N, y = hmRnd() * N, r = 10 + hmRnd() * 40, gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(255,255,255,.12)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(x - r, y - r, 2 * r, 2 * r); }
    g.strokeStyle = hmGris(70); for (let i = 0; i < 50; i++){ const x = hmRnd() * N, y = hmRnd() * N, a = hmRnd() * 6.3, l = 4 + hmRnd() * 20; g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke(); }
  });
  return { map:hmTex(coul, 2, 2), roughnessMap:hmTex(rug, 2, 2), normalMap:hmTex(hmNormales(haut, 1.5), 2, 2) };
}
// Caoutchouc et tissu de la manche : grain fin
function hmTexGrain(N, pas, force){
  const haut = hmCanvas(N, N, (g) => hmPixels(g, N, N, (x, y) => 128 + (pas ? 40 * Math.sin(x * Math.PI / pas) * Math.sin(y * Math.PI / pas) : 0) + (hmRnd() - .5) * 60));
  return hmTex(hmNormales(haut, force), 3, 3);
}
// Pochoir et bandes d'avertissement du carter du bras droit
function hmTexPochoir(){
  const cv = hmCanvas(512, 256, (g, w, h) => {
    g.fillStyle = '#3a3d36'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 3000; i++){ g.fillStyle = 'rgba(' + (hmRnd() < .5 ? '255,255,255' : '0,0,0') + ',.07)'; g.fillRect(hmRnd() * w, hmRnd() * h, 2, 1); }
    g.save(); g.beginPath(); g.rect(0, 190, w, 50); g.clip();
    for (let x = -60; x < w + 60; x += 40){ g.fillStyle = '#c8a020'; g.beginPath(); g.moveTo(x, 240); g.lineTo(x + 20, 240); g.lineTo(x + 70, 190); g.lineTo(x + 50, 190); g.fill(); }
    g.restore();
    g.fillStyle = 'rgba(225,220,200,.85)'; g.font = 'bold 64px monospace'; g.fillText('BD-07', 24, 90);
    g.font = 'bold 26px monospace'; g.fillText('CHARGE LOURDE', 24, 140); g.fillText('▲ RECUL', 300, 90);
    g.fillStyle = 'rgba(160,30,20,.9)'; g.fillRect(380, 120, 110, 40); g.fillStyle = 'rgba(240,230,210,.9)'; g.font = 'bold 22px monospace'; g.fillText('DANGER', 392, 148);
    for (let i = 0; i < 80; i++){ g.fillStyle = 'rgba(58,61,54,' + (.4 + hmRnd() * .6) + ')'; g.fillRect(hmRnd() * w, hmRnd() * 180, 2 + hmRnd() * 10, 1 + hmRnd() * 3); }
  });
  return hmTex(cv);
}
// Halo des voyants
function hmTexHalo(){
  return hmTex(hmCanvas(64, 64, (g, w) => { const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(.25, 'rgba(255,255,255,.5)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, w, w); }));
}
// Vitre : rayures fines et poussière vers les bords, centre propre
function hmTexVitre(){
  return hmTex(hmCanvas(512, 256, (g, w, h) => {
    g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
    const bord = (x, y) => Math.min(1, Math.pow(Math.pow(Math.abs(x / w - .5) / .5, 6) + Math.pow(Math.abs(y / h - .45) / .55, 6), 1 / 6));   // rectangle arrondi : jamais de rond (dossier 151)
    for (let i = 0; i < 2500; i++){ const x = hmRnd() * w, y = hmRnd() * h, k = Math.pow(bord(x, y), 3); if (hmRnd() < k){ g.fillStyle = 'rgba(255,240,220,' + (.08 + hmRnd() * .18) + ')'; g.fillRect(x, y, 1 + hmRnd() * 2, 1 + hmRnd() * 2); } }
    for (let i = 0; i < 45; i++){
      const x = hmRnd() * w, y = hmRnd() * h, k = bord(x, y); if (k < .7) continue;
      const a = hmRnd() * 6.3, l = 10 + hmRnd() * 70; g.strokeStyle = 'rgba(255,245,230,' + (.12 + hmRnd() * .25) * k + ')'; g.lineWidth = hmRnd() < .8 ? 1 : 2;
      g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + Math.cos(a) * l * .5 + 6, y + Math.sin(a) * l * .5, x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke();
    }
    const gr = g.createLinearGradient(0, h, 0, h * .6); gr.addColorStop(0, 'rgba(255,230,200,.22)'); gr.addColorStop(1, 'rgba(255,230,200,0)'); g.fillStyle = gr; g.fillRect(0, h * .6, w, h * .4);
  }));
}

// Gouttes sur la vitre (pluie, orage) : petites lentilles claires et quelques coulures, peu au centre
function hmTexGouttes(){
  return hmTex(hmCanvas(512, 256, (g, w, h) => {
    for (let i = 0; i < 420; i++){
      const x = hmRnd() * w, y = hmRnd() * h, k = Math.pow(Math.pow(Math.abs(x / w - .5) / .5, 6) + Math.pow(Math.abs(y / h - .45) / .5, 6), 1 / 6);
      if (hmRnd() > k * k * 1.2) continue;
      const r = 1.5 + hmRnd() * 4.5, gr = g.createRadialGradient(x - r * .3, y - r * .3, 0, x, y, r);
      gr.addColorStop(0, 'rgba(255,255,255,.55)'); gr.addColorStop(.5, 'rgba(190,210,230,.16)'); gr.addColorStop(.85, 'rgba(40,50,60,.28)'); gr.addColorStop(1, 'rgba(40,50,60,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, 6.3); g.fill();
      if (r > 4.5 && hmRnd() < .5){ g.strokeStyle = 'rgba(200,220,240,.18)'; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (hmRnd() - .5) * 4, y + 10 + hmRnd() * 40); g.stroke(); }
    }
  }), 1, 1);
}

/* ---------- Reflet d'ambiance (si js/87 n'en donne pas) ---------- */
function hmEnv(){
  const sc = new THREE.Scene(), sg = new THREE.SphereGeometry(10, 32, 16), col = [], p = sg.attributes.position;
  for (let i = 0; i < p.count; i++){
    const y = p.getY(i) / 10, x = p.getX(i) / 10, z = p.getZ(i) / 10;
    let c = y > 0 ? [.55 + .3 * (1 - y), .62 + .25 * (1 - y), .78] : [.16, .13, .11];
    const sol = Math.max(0, -x * .5 + y * .4 - z * .75); const k = Math.pow(sol, 24) * 3.5;   // soleil bas, chaud
    c = [c[0] + k, c[1] + k * .75, c[2] + k * .45];
    col.push(c[0], c[1], c[2]);
  }
  sg.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  const sm = new THREE.MeshBasicMaterial({ vertexColors:true, side:THREE.BackSide });
  sc.add(new THREE.Mesh(sg, sm));
  const pm = new THREE.PMREMGenerator(renderer), rt = pm.fromScene(sc, .02);
  pm.dispose(); sg.dispose(); sm.dispose();
  HM.envRT = rt; return rt.texture;
}

/* ---------- Matériaux ---------- */
function hmMat(o, cls){ const m = new (cls || THREE.MeshStandardMaterial)(Object.assign({ fog:false }, o)); HM.mats.push(m); return m; }
// Lueur des couleurs « plus fortes que 1 » des pièces d'origine (voyants de js/39 et js/40)
function hmLueur(m){
  m.onBeforeCompile = sh => { sh.fragmentShader = sh.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n#ifdef USE_COLOR\n totalEmissiveRadiance += max(vColor - 1.0, 0.0) * 0.5;\n#endif'); };
  m.customProgramCacheKey = () => 'hmLueur1';
  return m;
}
function hmMateriaux(){
  const tg = hmTexGant(), tm = hmTexMetal(), env = HM.envTex;
  const n1 = hmTexGrain(128, 0, 3), n2 = hmTexGrain(128, 3, 2.5);
  const M = {
    gantDos:[.36, .3, .21], gantPaume:[.075, .07, .065], gantPanneau:[.3, .25, .17],
    gant:hmMat({ vertexColors:true, map:tg.map, roughnessMap:tg.roughnessMap, normalMap:tg.normalMap, normalScale:new THREE.Vector2(.9, .9), roughness:.95, metalness:0, envMap:env, envMapIntensity:.35 }),
    renfort:hmMat({ color:0x1b1c1e, roughness:.42, metalness:.05, normalMap:n1, normalScale:new THREE.Vector2(.4, .4), envMap:env, envMapIntensity:.8 }),
    manche:hmMat({ color:0x3d4330, roughness:1, metalness:0, normalMap:n2, normalScale:new THREE.Vector2(1, 1), envMap:env, envMapIntensity:.25 }),
    caoutchouc:hmMat({ color:0x111113, roughness:.75, metalness:0, normalMap:n1, normalScale:new THREE.Vector2(.6, .6), envMap:env, envMapIntensity:.5 }),
    poignee:hmMat({ color:0x19191b, roughness:.7, metalness:0, normalMap:n1, normalScale:new THREE.Vector2(1.2, 1.2), envMap:env, envMapIntensity:.5 }),
    coque:hmMat({ color:0x2a2c30, roughness:.38, metalness:.25, envMap:env, envMapIntensity:1 }),
    metal:hmMat({ color:0x8d9096, map:tm.map, roughnessMap:tm.roughnessMap, normalMap:tm.normalMap, roughness:.8, metalness:.85, envMap:env, envMapIntensity:1.1 }),
    metalClair:hmMat({ color:0xb8bcc2, roughness:.3, metalness:1, envMap:env, envMapIntensity:1.2 }),
    boutonRouge:hmMat({ color:0x9a140c, emissive:0x5a0804, roughness:.3, metalness:0, envMap:env }),
    // pièces d'origine (couleurs par sommet de js/04, arêtes usées comprises) en métal physique
    vieux:hmLueur(hmMat({ vertexColors:true, color:new THREE.Color(1.1, 1.1, 1.1), map:tm.map, roughnessMap:tm.roughnessMap, normalMap:tm.normalMap, roughness:.85, metalness:.55, envMap:env, envMapIntensity:.55 })),
    bras:hmLueur(hmMat({ vertexColors:true, color:new THREE.Color(.62, .62, .6), map:tm.map, roughnessMap:tm.roughnessMap, normalMap:tm.normalMap, roughness:.75, metalness:.6, envMap:env, envMapIntensity:.7 })),
    jambes:hmLueur(hmMat({ vertexColors:true, color:new THREE.Color(1.6, 1.6, 1.6), map:tm.map, roughnessMap:tm.roughnessMap, normalMap:tm.normalMap, roughness:.8, metalness:.5 })),
    tole:hmMat({ color:0x34373b, map:tm.map, roughnessMap:tm.roughnessMap, normalMap:tm.normalMap, roughness:.85, metalness:.7, envMap:env, envMapIntensity:1 }),
    toleF:hmMat({ color:0x222428, map:tm.map, roughnessMap:tm.roughnessMap, normalMap:tm.normalMap, roughness:.8, metalness:.75, envMap:env, envMapIntensity:1 }),
    pochoir:hmMat({ map:hmTexPochoir(), roughnessMap:tm.roughnessMap, normalMap:tm.normalMap, roughness:.8, metalness:.4, envMap:env, envMapIntensity:.9 }),
    cable:hmMat({ color:0x141416, roughness:.55, metalness:0, envMap:env, envMapIntensity:.6 }),
    cableR:hmMat({ color:0x5a1610, roughness:.5, metalness:0, envMap:env, envMapIntensity:.6 }),
    chrome:hmMat({ color:0xd0d4da, roughness:.12, metalness:1, envMap:env, envMapIntensity:1.4 }),
    rouge:hmMat({ color:0xff2a14 }, THREE.MeshBasicMaterial), ambre:hmMat({ color:0xffa020 }, THREE.MeshBasicMaterial),
    cyan:hmMat({ color:0x30e8ff }, THREE.MeshBasicMaterial), vert:hmMat({ color:0x2aff8a }, THREE.MeshBasicMaterial),
    halo:hmTexHalo()
  };
  M.verre = hmMat({ color:0x000000, roughness:.05, metalness:0, envMap:env, envMapIntensity:1.2, transparent:true, opacity:.35, depthWrite:false });
  return M;
}

/* ---------- Lumières (dans vmScene ; celles de js/04 sont éteintes pendant le maximum) ---------- */
function hmLumieres(){
  const L = HMX.lumiere, add = (l, x, y, z) => { l.userData.base = l.intensity; l.userData.hm = true; if (x != null) l.position.set(x, y, z); vmScene.add(l); HM.lum.push(l); HM.neufs.push(l); return l; };
  add(new THREE.HemisphereLight(0xbcd4ff, 0x2a2018, L.ciel));
  HM.cle = add(new THREE.DirectionalLight(0xffc48a, L.cle), -1.2, 1.4, -1.6);
  add(new THREE.DirectionalLight(0x9fb8ff, L.remplissage), .6, .3, 1.2);
  add(new THREE.DirectionalLight(0xffe2c0, L.contour), 1.5, .8, -.5);
  HM.ecranL = add(new THREE.PointLight(0x2aff8a, L.ecran, .9, 2), 0, -.45, -.62); vmCam.add(HM.ecranL);
  HM.rougeL = [-.42, .42].map(x => { const l = add(new THREE.PointLight(0xff2a14, L.rouge, .9, 2), x, .3, -.8); vmCam.add(l); return l; });
  HM.cyanL = [-1, 1].map(s => { const l = add(new THREE.PointLight(0x30e8ff, .5, .8, 2), s * .6, -.2, -.65); vmCam.add(l); return l; });
}

/* ---------- Pièces de l'habitacle ---------- */
function hmPiece(parent, geo, mat, x, y, z, rx, ry, rz){ const m = new THREE.Mesh(geo, mat); m.position.set(x || 0, y || 0, z || 0); m.rotation.set(rx || 0, ry || 0, rz || 0); parent.add(m); return m; }
// Poutre arrondie d'un point à un autre (montants)
function hmPoutre(parent, a, b, w, d, mat){
  const A = new THREE.Vector3().fromArray(a), B = new THREE.Vector3().fromArray(b), L = A.distanceTo(B);
  const m = new THREE.Mesh(hmBoite(w, L, d, Math.min(w, d) * .2, 4), mat);
  m.position.copy(A).add(B).multiplyScalar(.5); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.clone().sub(A).normalize()); parent.add(m); return m;
}
// Vérin : corps sombre, tige chromée, deux œillets
function hmVerin(parent, a, b, r, M){
  const A = new THREE.Vector3().fromArray(a), B = new THREE.Vector3().fromArray(b), m = A.clone().lerp(B, .55);
  const cyl = (p, q, rr, mat) => { const L = p.distanceTo(q), c = new THREE.Mesh(new THREE.CylinderGeometry(rr, rr, L, 14), mat); c.position.copy(p).add(q).multiplyScalar(.5); c.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), q.clone().sub(p).normalize()); parent.add(c); return c; };
  cyl(A, m, r, M.toleF); cyl(m.clone().lerp(A, .04), B, r * .45, M.chrome);
  for (const p of [A, B]){ const e = new THREE.Mesh(new THREE.SphereGeometry(r * 1.25, 12, 8), M.toleF); e.position.copy(p); parent.add(e); }
}
function hmCable(parent, pts, r, mat){
  const c = new THREE.CatmullRomCurve3(pts.map(p => new THREE.Vector3().fromArray(p)));
  const m = new THREE.Mesh(new THREE.TubeGeometry(c, 40, r, 8, false), mat); parent.add(m); return m;
}
function hmVoyant(parent, mat, x, y, z, t, coul){
  const m = hmPiece(parent, hmBoite(t || .016, t * .6 || .01, t || .016, .003, 2), mat, x, y, z);
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map:HM.M.halo, color:coul || mat.color, blending:THREE.AdditiveBlending, depthWrite:false, transparent:true, opacity:.8, fog:false }));
  HM.mats.push(sp.material); sp.scale.setScalar((t || .016) * 1.8); sp.position.set(x, y, z); parent.add(sp);
  HM.voyants.push({ m, sp, k:HM.voyants.length });
  return m;
}
function hmVis(parent, M, x, y, z, rx){ return hmPiece(parent, new THREE.CylinderGeometry(.006, .006, .004, 6), M.metalClair, x, y, z, rx == null ? Math.PI / 2 : rx); }
function hmHabitacle(M){
  HM.voyants = [];
  // Plafond (caché au cell vertical comme la poutre d'origine)
  const haut = new THREE.Group(); haut.position.y = -.17; hbRoot.add(haut); HM.neufs.push(haut); HM.haut = haut;
  hmPiece(haut, hmBoite(2.3, .2, .42, .03, 4), M.tole, 0, .5, -.88);
  hmPiece(haut, hmBoite(2.2, .05, .1, .015, 3), M.toleF, 0, .38, -1.04);            // lèvre avant
  for (let i = -5; i <= 5; i++) hmPiece(haut, hmBoite(.03, .08, .12, .008, 2), M.toleF, i * .19, .4, -.97);   // nervures
  for (let i = -4; i <= 4; i++) if (i) hmVis(haut, M, i * .2, .377, -1.095);
  // détails (cachés au niveau « intermédiaire ») : boîtiers de voyants rouges, vérins, câbles
  const hd = new THREE.Group(); haut.add(hd); HM.hautDet = hd;
  for (const x of [-.42, .42]){
    hmPiece(hd, hmBoite(.2, .06, .1, .012, 3), M.toleF, x, .37, -.94);
    hmVoyant(hd, M.rouge, x - .05, .34, -.95, .03); hmVoyant(hd, M.rouge, x + .05, .34, -.95, .03);
    hmPiece(hd, hmBoite(.02, .02, .02, .005, 2), M.metalClair, x + .085, .345, -.94);
  }
  hmPiece(hd, hmBoite(.34, .05, .12, .012, 3), M.toleF, 0, .36, -.92);
  [-.1, -.03, .04, .11].forEach((x, i) => hmVoyant(hd, i === 1 ? M.ambre : M.cyan, x, .335, -.94, .018));
  for (const s of [-1, 1]) hmCable(hd, [[s * .2, .44, -.8], [s * .45, .4, -.86], [s * .75, .42, -.9]], .008, s > 0 ? M.cableR : M.cable);   // le long de la poutre
  // rebord du bas de la vitre (sous le tableau de bord, toute la largeur) : la cabine a un bas, le tableau de bord pose dessus
  const rb = new THREE.Group(); hbRoot.add(rb); HM.neufs.push(rb); HM.rebord = rb;
  hmPiece(rb, hmBoite(2.6, .16, .34, .03, 4), M.tole, 0, -.62, -.92);
  hmPiece(rb, hmBoite(2.6, .03, .06, .012, 3), M.toleF, 0, -.535, -1.06);
  for (let i = -6; i <= 6; i++) hmVis(rb, M, i * .19, -.53, -1.092);
  for (const s of [-1, 1]) for (let k = 0; k < 4; k++) hmPiece(rb, hmBoite(.1, .012, .02, .004, 2), M.renfort, s * (.7 + k * .02), -.545, -.9 + k * .05);
  [-.85, .85].forEach(x => hmVoyant(rb, M.ambre, x, -.53, -1.0, .014));
  // Montants massifs et boîtiers de côté
  const cadre = new THREE.Group(); hbRoot.add(cadre); HM.neufs.push(cadre);
  HM.montants = []; HM.boitiers = []; HM.coinG = [];
  for (const s of [-1, 1]){
    const mt = new THREE.Group(); cadre.add(mt); HM.montants.push(mt);
    hmPoutre(mt, [s * .8, .42, -.95], [s * 1.0, -.66, -.82], .16, .14, M.tole);
    hmPoutre(mt, [s * .74, .36, -.99], [s * .93, -.62, -.87], .03, .03, M.toleF);    // joint de la vitre
    for (let i = 0; i < 7; i++){ const k = i / 6; hmVis(mt, M, s * (.79 + .19 * k) - s * .065, .38 - 1.0 * k, -1.03 + .12 * k, 0); }
    // boîtier : écran, interrupteurs, voyants
    const b = new THREE.Group(); b.position.set(s * .74, -.2, -.72); b.rotation.y = -s * .5; cadre.add(b); HM.boitiers.push(b);
    hmPiece(b, hmBoite(.2, .34, .14, .015, 3), M.tole, 0, 0, 0);
    hmPiece(b, hmBoite(.16, .1, .01, .004, 2), M.toleF, 0, .09, .07);
    const ec = hmPiece(b, new THREE.PlaneGeometry(.14, .08), null, 0, .09, .0765); HM.ecrCote = HM.ecrCote || []; HM.ecrCote.push(ec);
    for (let i = 0; i < 3; i++){ hmPiece(b, new THREE.CylinderGeometry(.007, .007, .012, 10), M.metalClair, -.05 + i * .05, -.02, .075, Math.PI / 2); hmPiece(b, hmBoite(.006, .022, .006, .002, 2), M.chrome, -.05 + i * .05, -.012, .088, .5); }
    for (let i = 0; i < 4; i++) hmVoyant(b, i % 2 ? M.cyan : (i === 0 ? M.vert : M.ambre), -.06 + i * .04, -.08, .072, .014);
    hmPiece(b, hmBoite(.14, .03, .03, .008, 2), M.renfort || M.toleF, 0, -.14, .06);
    for (const x of [-.085, .085]) for (const y of [-.155, .155]) hmVis(b, M, x, y, .071);
    hmCable(b, [[-.04 * s, -.17, .02], [-.08 * s, -.28, .06], [-.14 * s, -.38, .12]], .01, M.cable);
  }
  // Afficheurs lumineux des coins du bas
  HM.coin = [-1, 1].map(s => {
    const g = new THREE.Group(); g.position.set(s * .5, -.38, -.74); g.rotation.set(-.55, -s * .45, 0); cadre.add(g); HM.coinG.push(g);
    hmPiece(g, hmBoite(.24, .15, .03, .01, 3), M.toleF, 0, 0, -.016);
    const e = hmPiece(g, new THREE.PlaneGeometry(.21, .12), null, 0, 0, .0005);
    hmPiece(g, new THREE.PlaneGeometry(.21, .12), M.verre, 0, 0, .002);
    return e;
  });
  // Verre sur les écrans du tableau de bord (reflet)
  const vg = new THREE.Group(); vg.position.set(0, -.7, -.88); vg.rotation.x = .5; hbBas.add(vg); HM.neufs.push(vg);
  for (const x of [-.22, .22]) hmPiece(vg, new THREE.PlaneGeometry(.34, .2), M.verre, x, .045, 0, -Math.PI / 2);
  // Tableau de bord : rebord, interrupteurs à garde, boutons lumineux entre les écrans, grilles, vis
  const db = new THREE.Group(); db.position.set(0, -.7, -.88); db.rotation.x = .5; hbBas.add(db); HM.neufs.push(db);
  hmPiece(db, hmBoite(1.0, .05, .05, .015, 3), M.toleF, 0, .035, -.235);
  hmPiece(db, hmBoite(1.0, .035, .04, .012, 3), M.renfort, 0, .03, .2);
  for (let k = 0; k < 8; k++){
    const x = -.35 + k * .1, gx = new THREE.Group(); gx.position.set(x, .05, .165); db.add(gx);
    hmPiece(gx, hmBoite(.03, .012, .03, .004, 2), M.toleF, 0, 0, 0);
    hmPiece(gx, new THREE.CylinderGeometry(.0035, .0045, .03, 8), M.chrome, 0, .014, -.004, -.45 + (k % 3 === 1 ? .9 : 0));
    hmPiece(gx, new THREE.TorusGeometry(.016, .0025, 6, 14, Math.PI), M.metal, 0, .005, 0, 0, Math.PI / 2, 0);
    hmVoyant(db, k % 3 === 1 ? M.ambre : M.vert, x + .025, .046, .15, .008);
  }
  hmPiece(db, hmBoite(.07, .02, .2, .008, 2), M.toleF, 0, .035, 0);
  [M.rouge, M.ambre, M.cyan].forEach((m, k) => hmVoyant(db, m, 0, .05, -.06 + k * .06, .022));
  for (const s of [-1, 1]){
    for (let k = 0; k < 5; k++) hmPiece(db, hmBoite(.05, .008, .012, .003, 2), M.renfort, s * .45, .03, -.12 + k * .05);
    for (const z of [-.19, .19]) hmVis(db, M, s * .46, .03, z, 0);
    hmCable(db, [[s * .3, .0, -.24], [s * .42, -.04, -.28], [s * .5, -.1, -.2]], .009, s > 0 ? M.cableR : M.cable);
  }
  // Vitre : saletés et rayures
  const vt = new THREE.Mesh(new THREE.PlaneGeometry(1.9, .95), hmMat({ map:hmTexVitre(), transparent:true, opacity:.3, blending:THREE.AdditiveBlending, depthWrite:false }, THREE.MeshBasicMaterial));
  vt.position.set(0, -.12, -1.0); vt.userData.hmLibre = true; hbRoot.add(vt); HM.neufs.push(vt); HM.vitre = vt;
  const gt = new THREE.Mesh(new THREE.PlaneGeometry(1.9, .95), hmMat({ map:hmTexGouttes(), transparent:true, opacity:0, depthWrite:false }, THREE.MeshBasicMaterial));
  gt.position.set(0, -.12, -.998); gt.userData.hmLibre = true; gt.visible = false; hbRoot.add(gt); HM.neufs.push(gt); HM.gouttes = gt; HM.pluie = 0;
}
// Écrans des côtés et des coins : une texture redessinée au plus 8 fois par seconde
function hmAfficheurs(){
  const cv = hmCanvas(256, 128, () => {}), t = hmTex(cv);
  t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping; HM.affCv = cv;
  const mk = (u0, u1, v0, v1) => { const m = hmMat({ map:t, transparent:false }, THREE.MeshBasicMaterial); return { m, u:[u0, u1, v0, v1] }; };
  const parts = [mk(0, .5, .5, 1), mk(.5, 1, .5, 1), mk(0, .5, 0, .5), mk(.5, 1, 0, .5)];
  const pose = (mesh, p) => { const uv = mesh.geometry.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, p.u[0] + uv.getX(i) * (p.u[1] - p.u[0]), p.u[2] + uv.getY(i) * (p.u[3] - p.u[2])); mesh.material = p.m; };
  HM.coin.forEach((e, i) => pose(e, parts[i]));
  HM.ecrCote.forEach((e, i) => pose(e, parts[2 + i]));
}
function hmDessinerAff(){
  const g = HM.affCv.getContext('2d'), W = 128, H = 64, t = HM.t;
  const ar = S ? clamp(S.bar / Math.max(1, S.barMax), 0, 1) : 1, heat = clamp(MECH.heat || 0, 0, 1);
  const cy = '#30e8ff', am = '#ffb030', ro = '#ff4a3a', ve = '#2aff8a';
  g.fillStyle = '#021418'; g.fillRect(0, 0, 256, 128);
  g.font = 'bold 10px monospace'; g.textBaseline = 'top';
  // coin gauche : radar qui balaie
  g.save(); g.translate(0, 0);
  g.strokeStyle = cy; g.globalAlpha = .7; for (const r of [10, 20, 28]){ g.beginPath(); g.arc(40, 34, r, 0, 6.3); g.stroke(); }
  g.beginPath(); g.moveTo(12, 34); g.lineTo(68, 34); g.moveTo(40, 6); g.lineTo(40, 62); g.stroke();
  const a = t * 2.2; g.globalAlpha = .9; g.beginPath(); g.moveTo(40, 34); g.lineTo(40 + Math.cos(a) * 28, 34 + Math.sin(a) * 28); g.stroke();
  g.globalAlpha = 1; g.fillStyle = cy; g.fillText('RADAR', 76, 6); g.fillText('RUE ' + MECH.street, 76, 22); g.fillText(Math.max(0, Math.ceil(MECH_LEN - MECH.dist)) + ' m', 76, 38);
  g.restore();
  // coin droit : bras et chaleur
  const hot = MECH.hot > 0, cH = hot ? ro : heat > .7 ? am : cy;
  g.fillStyle = cH; g.fillText(hot ? 'SURCHAUFFE' : 'BRAS G', W + 6, 6);
  for (let i = 0; i < 10; i++){ g.fillStyle = i < Math.round(heat * 10) ? cH : 'rgba(48,232,255,.15)'; g.fillRect(W + 6 + i * 11, 22, 9, 14); }
  g.fillStyle = cy; g.fillText('BRAS D ' + (((MECH_W[mW('R')] || {}).name || '').split(' ')[0].toUpperCase()), W + 6, 44);
  // côtés : blindage et onde
  const cA = ar < .3 ? ro : ar < .6 ? am : ve;
  g.fillStyle = cA; g.fillText('BLINDAGE', 6, H + 4); g.fillRect(6, H + 20, Math.round(116 * ar), 10); g.strokeStyle = cA; g.strokeRect(6, H + 20, 116, 10);
  g.fillText(Math.round(ar * 100) + ' %', 6, H + 38);
  g.strokeStyle = ve; g.beginPath(); for (let x = 0; x < 120; x += 2){ const y = H + 32 + Math.sin(x * .15 + t * 6) * 8 * (.4 + .6 * Math.sin(x * .03 + t)); x ? g.lineTo(W + 4 + x, y) : g.moveTo(W + 4 + x, y); } g.stroke();
  g.fillStyle = ve; g.fillText('MOTEUR', W + 6, H + 4);
  // lignes de balayage
  g.fillStyle = 'rgba(0,0,0,.3)'; for (let y = 0; y < 128; y += 3) g.fillRect(0, y, 256, 1);
  const by = (t * 40) % 128; g.fillStyle = 'rgba(255,255,255,.06)'; g.fillRect(0, by, 256, 6);
  HM.coin[0].material.map.needsUpdate = true;
}

/* ---------- Bras du robot : carters détaillés, canons qui rougissent ---------- */
function hmBras(M){
  HM.carter = [-1, 1].map(s => {
    const g = new THREE.Group(); g.scale.setScalar(HMX.carter); mechCk.add(g); HM.neufs.push(g);
    const lourd = s > 0;
    // gros carter qui enveloppe le corps de l'arme (la bouche de chaque arme dépasse devant)
    const W = lourd ? .6 : .44, H = lourd ? .5 : .38, D = .72, i = -s;   // i : côté tourné vers le pilote
    hmPiece(g, hmBoite(W, H, D, .05, 5), lourd ? M.pochoir : M.tole, 0, 0, 0);
    hmPiece(g, hmBoite(W + .04, .05, D - .06, .02, 3), M.toleF, 0, H / 2 + .02, 0);                       // plaque du dessus
    for (let k = 0; k < 6; k++) hmPiece(g, hmBoite(W - .1, .018, .025, .006, 2), M.toleF, 0, H / 2 + .052, -.27 + k * .11);  // nervures
    hmPiece(g, hmBoite(.05, H - .08, D - .1, .02, 3), M.toleF, i * (W / 2 + .02), 0, 0);                  // blindage du côté
    for (let k = 0; k < 5; k++) hmPiece(g, hmBoite(.02, .03, D - .22, .008, 2), M.renfort, i * (W / 2 + .05), -.12 + k * .06, .02);   // fentes
    for (const y of [-H / 2 + .05, H / 2 - .05]) for (const z of [-.3, -.1, .1, .3]) hmVis(g, M, i * (W / 2 + .047), y, z, 0).rotation.set(0, 0, Math.PI / 2);
    const col = new THREE.Mesh(new THREE.TorusGeometry(lourd ? .2 : .15, .035, 12, 32), M.toleF); col.position.z = -D / 2 - .01; g.add(col);   // collier avant
    for (let k = 0; k < 8; k++){ const t = k / 8 * Math.PI * 2; hmVis(g, M, Math.cos(t) * (lourd ? .2 : .15), Math.sin(t) * (lourd ? .2 : .15), -D / 2 - .05, 0); }
    if (lourd){
      // poignée de transport, vérin, tuyaux, voyants, bande jaune et noire
      const p = new THREE.Mesh(new THREE.TorusGeometry(.13, .02, 10, 24, Math.PI), M.metal); p.position.set(.02, H / 2 + .05, -.02); p.rotation.y = Math.PI / 2; g.add(p);
      hmVerin(g, [i * (W / 2 + .1), -.12, .3], [i * (W / 2 + .08), -.08, -.3], .032, M);
      hmCable(g, [[i * .1, H / 2 + .05, .36], [i * .3, H / 2 - .02, .1], [i * .34, .02, -.2], [i * .22, -.1, -.42]], .024, M.cable);
      hmCable(g, [[i * .05, H / 2 + .04, .36], [i * .36, .1, .05], [i * .3, -.14, -.38]], .017, M.cableR);
      for (let k = 0; k < 3; k++) hmVoyant(g, k < 2 ? M.rouge : M.ambre, i * (W / 2 + .06), .17, -.22 + k * .07, .03);
      hmPiece(g, hmBoite(.12, .07, .1, .015, 3), M.toleF, i * .1, H / 2 + .06, .22);                      // boîtier de visée
      hmPiece(g, new THREE.CylinderGeometry(.025, .025, .1, 16), M.verre, i * .1, H / 2 + .07, .16, Math.PI / 2);
    } else {
      hmCable(g, [[i * .1, H / 2, .36], [i * .3, 0, 0], [i * .2, -.1, -.4]], .02, M.cable);
      hmVerin(g, [i * (W / 2 + .08), -.08, .28], [i * (W / 2 + .06), -.06, -.25], .026, M);
      hmVoyant(g, M.cyan, i * (W / 2 + .06), .1, -.2, .026); hmVoyant(g, M.cyan, i * (W / 2 + .06), .1, -.12, .026);
    }
    return { g, s, x:lourd ? 1.1 : -1.05, y:lourd ? -.88 : -.92, z:-1.28 };
  });
  // canons du minigun : lueur rouge quand le bras chauffe
  HM.chaudMat = hmMat({ color:0x2a2c30, roughness:.5, metalness:.8, emissive:0xff3008, emissiveIntensity:0, envMap:HM.envTex });
}
// En quittant : bras, éclairs et tableau de bord reprennent la place de js/39 et js/40 (js/40 refait les x : HB.aspect = 0)
function hmBrasRemettre(){
  Object.keys(mechArmsG).forEach(id => { const g = mechArmsG[id]; g.position.y = g.position.z = 0; g.scale.setScalar(1); });
  mechFlashL.position.set(mechFlashL.position.x, -.9, -2.62); mechFlashL.scale.set(.5, .5, 1);
  mechFlashR.position.set(mechFlashR.position.x, -.85, -2); mechFlashR.scale.set(.7, .7, 1);
  hbBas.position.set(hbBas.position.x, 0, 0); hbBas.scale.setScalar(1);
  HB.aspect = 0;
}


/* ---------- Lance-roquettes du bras droit, vu du pilote (remplace la boîte d'origine de js/39) ---------- */
// Corps arrière à chanfreins, faisceau de 6 tubes cerclés avec leurs bouches et les nez des roquettes chargées, plaques
// ajourées, rail, charnières, trappe de chargement, poignée, vérin, tuyaux, vis, pochoir, bande jaune et noire peinte,
// voyant d'état qui suit la recharge (vert : prêt ; ambre : recharge ; rouge : vide).
function hmTexBande(){
  return hmTex(hmCanvas(256, 32, (g, w, h) => {
    g.fillStyle = '#16161a'; g.fillRect(0, 0, w, h);
    for (let x = -40; x < w + 40; x += 32){ g.fillStyle = '#c9a224'; g.beginPath(); g.moveTo(x, h); g.lineTo(x + 16, h); g.lineTo(x + 48, 0); g.lineTo(x + 32, 0); g.fill(); }
    for (let i = 0; i < 260; i++){ g.fillStyle = 'rgba(40,38,34,' + (.3 + hmRnd() * .6) + ')'; g.fillRect(hmRnd() * w, hmRnd() * h, 1 + hmRnd() * 5, 1 + hmRnd() * 2); }
  }));
}
function hmTexMarque(){
  return hmTex(hmCanvas(256, 128, (g, w, h) => {
    g.clearRect(0, 0, w, h);
    g.fillStyle = 'rgba(222,216,196,.9)'; g.font = 'bold 44px monospace'; g.fillText('BD-07', 10, 46);
    g.font = 'bold 18px monospace'; g.fillText('ROQ. 6 × 120', 12, 74); g.fillText('▲ ZONE DE SOUFFLE', 12, 100);
    g.globalCompositeOperation = 'destination-out';
    for (let i = 0; i < 160; i++){ g.fillStyle = 'rgba(0,0,0,' + (.4 + hmRnd() * .6) + ')'; g.fillRect(hmRnd() * w, hmRnd() * h, 1 + hmRnd() * 7, 1 + hmRnd() * 2); }
  }));
}
function hmLanceRoquettes(M){
  const g0 = mechArmsG.rocket; if (!g0) return;
  g0.children.forEach(c => { if (c.isMesh) HM.caches.push(c); });
  const lr = new THREE.Group(); lr.position.set(1.1, -.86, -1.38); g0.add(lr); HM.neufs.push(lr);
  const kaki = hmMat({ color:0x5a6342, map:M.tole.map, roughnessMap:M.tole.roughnessMap, normalMap:M.tole.normalMap, roughness:.75, metalness:.35, envMap:HM.envTex, envMapIntensity:.8 });
  const kakiF = hmMat({ color:0x3c4230, map:M.tole.map, roughnessMap:M.tole.roughnessMap, normalMap:M.tole.normalMap, roughness:.7, metalness:.4, envMap:HM.envTex, envMapIntensity:.8 });
  const noir = hmMat({ color:0x060607, roughness:.9, metalness:0 });
  const bande = hmMat({ map:hmTexBande(), roughnessMap:M.tole.roughnessMap, roughness:.7, metalness:.2, envMap:HM.envTex, envMapIntensity:.6 });
  const marque = hmMat({ map:hmTexMarque(), transparent:true, roughness:.8, metalness:0, depthWrite:false, polygonOffset:true, polygonOffsetFactor:-2 });
  const nez = hmMat({ color:0x8c1d12, roughness:.45, metalness:.2, envMap:HM.envTex });
  // corps arrière (en deux tôles chanfreinées) et bande peinte
  hmPiece(lr, hmBoite(.46, .26, .48, .05, 5), kaki, 0, -.04, .13);
  hmPiece(lr, hmBoite(.5, .1, .44, .035, 4), kakiF, 0, -.17, .13);
  hmPiece(lr, hmBoite(.475, .05, .05, .015, 3), bande, 0, .07, -.1);
  // faisceau de tubes
  const T = [];
  for (const y of [.075, -.075]) for (const x of [-.135, 0, .135]) T.push([x, y]);
  const tube = new THREE.CylinderGeometry(.062, .062, .5, 24, 1, true); tube.rotateX(Math.PI / 2);
  const cercle = new THREE.TorusGeometry(.064, .009, 8, 28), levre = new THREE.TorusGeometry(.058, .013, 10, 28);
  const fond = new THREE.CircleGeometry(.056, 24), cone = new THREE.ConeGeometry(.04, .09, 20); cone.rotateX(-Math.PI / 2);
  HM.nez = [];
  T.forEach(([x, y]) => {
    hmPiece(lr, tube, kakiF, x, y, -.37);
    for (const z of [-.22, -.48]) hmPiece(lr, cercle, M.metal, x, y, z);
    hmPiece(lr, levre, M.toleF, x, y, -.62);
    hmPiece(lr, fond, noir, x, y, -.4, 0, Math.PI, 0);
    const n = hmPiece(lr, cone, nez, x, y, -.57); HM.nez.push(n);
  });
  // colliers qui serrent le faisceau (les tubes restent visibles), rail du dessus
  for (const z of [-.2, -.5]){
    for (const y of [-.148, .148]) hmPiece(lr, hmBoite(.44, .024, .05, .01, 3), kaki, 0, y, z);
    for (const x of [-.212, .212]){ hmPiece(lr, hmBoite(.024, .32, .05, .01, 3), kaki, x, 0, z); for (const y of [-.1, .1]) hmVis(lr, M, x * 1.07, y, z, 0).rotation.set(0, 0, Math.PI / 2); }
  }
  hmPiece(lr, hmBoite(.06, .02, .62, .006, 2), M.toleF, 0, .166, -.33);
  for (let k = 0; k < 10; k++) hmPiece(lr, hmBoite(.064, .011, .018, .003, 2), M.metal, 0, .18, -.6 + k * .06);
  // charnières et trappe de chargement sur le corps arrière
  for (const x of [-.13, .13]){ hmPiece(lr, new THREE.CylinderGeometry(.02, .02, .09, 16), M.metal, x, .095, .35, 0, 0, Math.PI / 2); hmPiece(lr, new THREE.CylinderGeometry(.008, .008, .11, 8), M.chrome, x, .095, .35, 0, 0, Math.PI / 2); }
  hmPiece(lr, hmBoite(.34, .02, .26, .012, 3), kakiF, 0, .098, .19);
  hmPiece(lr, hmBoite(.36, .008, .28, .004, 2), noir, 0, .089, .19);
  const poig = new THREE.Mesh(new THREE.TorusGeometry(.035, .007, 8, 16, Math.PI), M.metal); poig.position.set(-.1, .108, .1); poig.rotation.y = Math.PI / 2; lr.add(poig);
  for (const x of [-.15, .15]) for (const z of [.08, .3]) hmVis(lr, M, x, .109, z, 0);
  // poignée de transport
  const anse = new THREE.Mesh(new THREE.TorusGeometry(.1, .016, 12, 28, Math.PI), M.metal); anse.position.set(.07, .17, -.36); anse.rotation.y = Math.PI / 2; lr.add(anse);
  for (const z of [-.46, -.26]) hmPiece(lr, hmBoite(.05, .03, .04, .01, 2), M.toleF, .07, .168, z);
  // vérin, tuyaux, pochoir, voyant d'état
  hmVerin(lr, [-.22, -.21, .34], [-.2, -.17, -.24], .03, M);
  hmCable(lr, [[-.2, .05, .36], [-.3, .03, .15], [-.27, -.04, -.1], [-.2, -.09, -.2]], .02, M.cable);
  hmCable(lr, [[-.18, .08, .32], [-.3, .1, .05], [-.24, .15, -.12], [-.14, .15, -.17]], .014, M.cableR);
  hmPiece(lr, new THREE.PlaneGeometry(.32, .16), marque, -.2315, -.04, .12, 0, -Math.PI / 2, 0);
  HM.etatMat = hmMat({ color:0x2aff8a }, THREE.MeshBasicMaterial);
  hmPiece(lr, hmBoite(.05, .05, .07, .012, 2), M.toleF, -.235, .02, .33);
  HM.etatL = hmPiece(lr, hmBoite(.014, .03, .045, .006, 2), HM.etatMat, -.262, .02, .33);
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map:M.halo, color:0x2aff8a, blending:THREE.AdditiveBlending, depthWrite:false, transparent:true, opacity:.8, fog:false }));
  HM.mats.push(sp.material); sp.scale.setScalar(.06); sp.position.set(-.27, .02, .33); lr.add(sp); HM.etatSp = sp;
  HM.lr = lr;
}
// Chaque image : nez des roquettes chargées et voyant d'état
function hmLanceImage(){
  if (!HM.lr) return;
  const id = mW('R'), droit = id === 'rocket';
  if (HM.carter && HM.carter[1]) HM.carter[1].g.visible = !droit;
  if (!droit) return;
  const WR = MECH_W[id] || {}, ch = WR.ch || 0;
  const k = ch ? clamp((MECH.rch || 0) / ch, 0, 1) : 1 - clamp((MECH.rcd || 0) / Math.max(.05, MECH.rcdMax || .65), 0, 1);
  const n = k >= 1 ? 6 : Math.floor(k * 6);
  if (HM.nezF) HM.nezF.geometry.setDrawRange(0, n * HM.nezN); else HM.nez.forEach((m, i) => { m.visible = i < n; });
  const c = k >= 1 ? 0x2aff8a : k > .02 ? 0xffa020 : 0xff2a14;
  if (HM.etatC !== c){ HM.etatC = c; HM.etatMat.color.setHex(c); HM.etatSp.material.color.setHex(c); }
}

/* ---------- Allumer, éteindre, libérer ---------- */
function hmCacher(o){ if (!HM.vus.has(o)) HM.vus.set(o, o.visible); o.visible = false; }
function hmSwap(root, mat, test){
  root.traverse(o => { if (o.isMesh && test(o.material) && !HM.swap.has(o)){ HM.swap.set(o, o.material); o.material = mat; } });
}
function hmCreer(){
  hmGr = 134;
  hmCalme(() => {
    HM.envTex = hmEnv();
    const M = HM.M = hmMateriaux();
    hmLumieres();
    hmHabitacle(M);
    hmAfficheurs();
    hmBras(M);
    hmLanceRoquettes(M);
    if (typeof hmMainsCreer === 'function') hmMainsCreer(HM, M);
    if (typeof cabFusionnerHabitacle === 'function') cabFusionnerHabitacle(HM);   // pièces fixes fusionnées (dossier 151)
  });
  // lumières de js/04 éteintes, pièces d'origine en matériaux physiques
  vmScene.children.forEach(o => { if (o.isLight && HM.lum.indexOf(o) < 0) hmCacher(o); });
  vmCam.children.forEach(o => { if (o.isLight && HM.lum.indexOf(o) < 0 && o !== vmFlashLight) hmCacher(o); });
  hmCacher(hbHaut); hmCacher(hbVitre);
  hbRoot.children.forEach(o => { if (o.isMesh && o !== hbHaut && o !== hbVitre && HM.neufs.indexOf(o) < 0) hmCacher(o); });   // cadre de js/40 (montants, bords, plancher)
  HM.caches.forEach(hmCacher);
  const vieux = m => m === vmMat;
  hmSwap(hbRoot, HM.M.vieux, vieux); Object.keys(mechArmsG).forEach(id => hmSwap(mechArmsG[id], HM.M.bras, vieux)); hmSwap(mechCk, HM.M.vieux, vieux);
  hmSwap(hbJ, HM.M.jambes, m => m === hbMatJ);
  if (mechBarrels) mechBarrels.traverse(o => { if (o.isMesh && HM.swap.has(o)) o.material = HM.chaudMat; });
  HM.niv = typeof cabNiveau === 'function' ? cabNiveau() : '';
  HM.pret = true; HM.on = true;
}
function hmLiberer(){
  if (typeof hmGlbDetacher === 'function') hmGlbDetacher(HM);
  if (typeof HD !== 'undefined' && HD && HD.tex){ HM.texs.forEach(t => HD.tex.delete(t)); HM.mats.forEach(m => HD.matsEnc.delete(m)); }
  HM.vus.forEach((v, o) => { o.visible = v; }); HM.vus.clear();
  HM.swap.forEach((m, o) => { o.material = m; }); HM.swap.clear();
  if (HM.neufs.length || HM.pret) hmBrasRemettre();
  if (typeof hmCadrageOubli === 'function') hmCadrageOubli();
  if (typeof cabLiberer === 'function') cabLiberer();
  const vu = new Set();
  HM.neufs.forEach(o => {
    if (o.parent) o.parent.remove(o);
    o.traverse(c => { if (c.geometry && !c.isSprite && !vu.has(c.geometry)){ vu.add(c.geometry); c.geometry.dispose(); } if (c.material && c.isSprite) c.material.dispose(); });
  });
  HM.mats.forEach(m => m.dispose()); HM.texs.forEach(t => t.dispose());
  if (HM.envRT) HM.envRT.dispose();
  Object.assign(HM, { pret:false, on:false, neufs:[], caches:[], mats:[], texs:[], lum:[], mains:null, squelettes:[], glbFait:false, glbPret:false, envTex:null, envRT:null, M:null, carter:null, coin:null, ecrCote:null, voyants:null, haut:null, vitre:null, gouttes:null, socX:null, lr:null, nez:null, etatMat:null, etatL:null, etatSp:null, etatC:null, envK:null, nezF:null, nezN:0, haloMat:null, voyMat:null, subst:null, niv:null });
}
// Reflet d'ambiance : celui de js/87 (vmScene.environment) s'il existe, sinon le mien
function hmEnvSuivre(){
  const ext = vmScene.environment || null, k = ext ? 'ext' : 'moi';
  if (HM.envK === k) return; HM.envK = k;
  HM.mats.concat(typeof HMG === 'object' && HMG.gltfs ? HMG.mats : []).forEach(m => { if (m.isMeshStandardMaterial && m !== HM.M.jambes){ m.envMap = ext ? null : HM.envTex; m.needsUpdate = true; } });
}
function hmImage(dt){
  const on = HMX.on && typeof styleRobotMax === 'function' && styleRobotMax() && MECH.on && (state === 'mech' || state === 'mechover');
  if (!on){ if (HM.pret) hmLiberer(); return; }
  if (HM.pret && typeof cabNiveau === 'function' && HM.niv !== cabNiveau()) hmLiberer();   // niveau de puissance changé : refait (dossier 151)
  if (!HM.pret){ try { hmCreer(); } catch (e){ errNote(e); hmLiberer(); HMX.on = false; return; } }
  HM.t += dt;
  hmEnvSuivre();
  hbHaut.visible = false; hbVitre.visible = false;
  if (typeof hmCadrage === 'function') hmCadrage();   // place de chaque pièce selon le format et le niveau de vue
  // voyants qui respirent, rouges du plafond qui clignotent doucement, minigun qui chauffe
  const t = HM.t, alerte = MECH.hot > 0 || (S && S.bar < S.barMax * .3);
  HM.voyants.forEach(v => { v.sp.material.opacity = .3 + .12 * Math.sin(t * (1.3 + (v.k % 5) * .4) + v.k); });
  const k87 = typeof RMX === 'object' && RMX && RMX.vmLum && RMX.vmLum.length ? HMX.avec87 : 1;
  HM.lum.forEach(l => { l.intensity = l.userData.base * k87; });
  HM.rougeL.forEach((l, i) => { l.intensity = k87 * HMX.lumiere.rouge * (alerte ? .6 + .6 * Math.max(0, Math.sin(t * 9 + i * 3)) : .75 + .15 * Math.sin(t * 2 + i)); });
  HM.chaud += (clamp(MECH.heat || 0, 0, 1) - HM.chaud) * Math.min(1, dt * 3);
  HM.chaudMat.emissiveIntensity = Math.pow(HM.chaud, 2) * 2.2;
  HM.ecranL.intensity = k87 * HMX.lumiere.ecran * (.9 + .1 * Math.sin(t * 30));
  HM.cle.intensity = k87 * HMX.lumiere.cle * (1 + (typeof flashT === 'number' && flashT > 0 ? .25 : 0));
  // pluie sur la vitre (WEATHERS et AMB de js/22) : les gouttes glissent lentement
  const Wt = typeof WEATHERS === 'object' && typeof AMB === 'object' ? WEATHERS[AMB.weather] : null;
  HM.pluie += (Math.min(1, Wt && Wt.rain ? Wt.rain : 0) - HM.pluie) * Math.min(1, dt * .5);
  HM.gouttes.visible = HM.pluie > .01; HM.gouttes.material.opacity = HM.pluie * .9;
  if (HM.gouttes.visible) HM.gouttes.material.map.offset.y = (HM.gouttes.material.map.offset.y + dt * .012 * HM.pluie) % 1;
  HM.ecrT -= dt; if (HM.ecrT <= 0){ HM.ecrT = .12; hmDessinerAff(); }
  hmLanceImage();
  if (typeof hmMainsImage === 'function') hmMainsImage(dt, HM);
}
Jeu.on('image', dt => { try { hmImage(dt); } catch (e) { errNote(e); } });

// Accès pour les tests automatiques
window.__habitacleMax = { HMX, HM, hmCreer, hmLiberer, hmImage, hmCalme, hmRnd };
