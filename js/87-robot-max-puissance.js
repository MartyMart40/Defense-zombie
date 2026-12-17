'use strict';
/* ================= Robot au maximum : niveaux de puissance (dossier 146) ================= */
// Le maximum du robot (styleRobotMax, js/57) a trois niveaux, réglés ici seulement (RMX_PUISS) ; les autres fichiers lisent
// rmxPuiss() et gardent leurs changements petits :
//   complet   : l'image des dossiers 133 à 145, telle quelle (l'ordi part de là) ;
//   équilibré : moins de pixels, ombres de 2048, ombres de contact plus petites, miroir de la rue à demi-taille, pas de flou ;
//   léger     : le cell part de là. On coupe d'abord ce qui coûte le plus par pixel : pas d'ombres de contact (la brume lit
//               la profondeur de l'image elle-même), pas de miroir (un sol mouillé brillant le remplace), pas de rayons, de flou
//               ni de lentille, ombres du soleil de 1024 redessinées une image sur deux, 2 rangées de lampadaires sans ombres,
//               moins de fumée et de gravats. Matériaux physiques, lumière HDR, éclat, néons et fumée restent.
// Réglage gardé : dt_ultra_puiss (auto, complet, equilibre, leger), bouton dans la Pause du robot, visible au maximum seulement.
// Auto : léger au cell (isTouch), complet à l'ordi ; si l'image reste lente même au plus petit rapport de pixels, on descend
// d'un niveau, jamais on ne remonte tout seul (pas de va-et-vient), même d'une course à l'autre.
// Visuel seulement : aucun tirage dans Math.random (objets créés avec styleCalme, js/57).

const RMX_PUISS = {
  // pr, prMax, pixelsMax, prMin : rapport de pixels (js/87) ; ombre : carte du soleil ; ombreTous : redessinée toutes les n images ;
  // ao : division de la taille des ombres de contact (0 : coupées) ; miroir : fois la taille du miroir de js/61 (0 : sol brillant) ;
  // fx : fois les bouffées de js/89 ; gros : fois les grosses bouffées vivantes ; lumFx : lumières de js/89 (sur 3) ;
  // rue : fois les gravats, blocs, cônes et fissures de js/87-robot-max-rue ; fils : fois les étincelles de js/89-robot-max-fils ;
  // lumFils : la lumière bleue de l'éclair ; lampes : rangées de lampadaires qui éclairent (sur 4), lampesOmbre : celles qui font
  // des ombres, carteLampe : taille de leur carte (0 : celle de js/58) ; tex : taille du relief des façades (js/58) ;
  // cable : fois l'épaisseur des câbles de js/87-robot-max-rue (en basse résolution, un câble trop fin devient un pointillé).
  complet:   { pr:1.25, prMax:2,   pixelsMax:8.3e6, prMin:.6,  ombre:4096, ombreTous:1, ao:2, miroir:1,  rayons:true,  flou:true,  lentille:true,
    fx:1,   gros:1,   lumFx:3, rue:1,   fils:1,  lumFils:true,  lampes:4, lampesOmbre:2, carteLampe:0, tex:1, cable:1 },
  equilibre: { pr:1,    prMax:1.5, pixelsMax:2.5e6, prMin:.5,  ombre:2048, ombreTous:1, ao:3, miroir:.5, rayons:true,  flou:false, lentille:true,
    fx:.75, gros:.7,  lumFx:3, rue:.75, fils:.75, lumFils:true, lampes:4, lampesOmbre:1, carteLampe:512, tex:1, cable:1 },
  leger:     { pr:.6,   prMax:1,   pixelsMax:1.2e6, prMin:.35, ombre:1024, ombreTous:2, ao:0, miroir:0,  rayons:false, flou:false, lentille:false,
    fx:.5,  gros:.5,  lumFx:1, rue:.5,  fils:.5, lumFils:false, lampes:2, lampesOmbre:0, carteLampe:512, tex:.5, cable:1.8 }
};
const RMXP_NIVS = ['complet', 'equilibre', 'leger'];
const RMXP_NOM = { auto:'auto', complet:'complet', equilibre:'équilibré', leger:'léger' };
const RMXP_REGL = { on:true, tBas:3, calme:5, sol:{ couleur:0x0b0c0e, rugo:.12, env:1.25, force:.45, pluie:.35, loin:[45, 100], nuit:.06 } };
const RMXP = { pref:'auto', autoNiv:isTouch ? 'leger' : 'complet', niv:'', actif:false, tBas:0, tCalme:0, dtW:1 / 60, mur:0, n:0, descentes:0,
  sol:null, solTex:null, soleil:null };
(function(){ const p = store.get('dt_ultra_puiss', 'auto'); RMXP.pref = p === 'auto' || RMXP_NIVS.indexOf(p) >= 0 ? p : 'auto'; })();

// Le niveau voulu (choix du joueur, ou celui de l'auto) ; rmxPuiss() : ses réglages au maximum, « complet » ailleurs
const rmxPuissNiveau = () => RMXP_NIVS.indexOf(RMXP.pref) >= 0 ? RMXP.pref : RMXP.autoNiv;
const rmxPuissOn = () => RMXP_REGL.on && typeof styleRobotMax === 'function' && styleRobotMax();
function rmxPuiss(){ return RMX_PUISS[rmxPuissOn() ? rmxPuissNiveau() : 'complet']; }

/* ---------- Appliquer un niveau ---------- */
function rmxpPixels(P){
  if (typeof RMX_REGL === 'undefined') return;
  RMX_REGL.pr = P.pr; RMX_REGL.prMax = P.prMax; RMX_REGL.pixelsMax = P.pixelsMax; RMX_REGL.prMin = P.prMin; RMX_REGL.aoDiv = P.ao || 2;
}
function rmxpAppliquer(niv){
  if (RMXP.niv === niv) return;
  const avant = RMXP.niv; RMXP.niv = niv;
  rmxpPixels(RMX_PUISS[niv]);
  if (!avant || !rmxPuissOn()) { rmxpBtn(); return; } // au chargement ou hors du maximum : rien à refaire (tout est posé au niveau voulu en entrant)
  if (typeof RMX !== 'undefined') RMX.autoK = 1;
  if (typeof ULT !== 'undefined' && ULT.refl && typeof ultraRefletRetirer === 'function') ultraRefletRetirer(); // reposé à la bonne taille (js/61)
  if (typeof HD !== 'undefined' && typeof styleHDNuit === 'function') styleCalme(styleHDNuit);                 // lampadaires refaits (js/58)
  if (typeof STY !== 'undefined' && STY.orig.length && typeof styleOmbreSoleil === 'function') styleOmbreSoleil(true); // carte du soleil (js/57)
  rmxpBtn();
}
rmxpAppliquer(rmxPuissNiveau());

/* ---------- Sol mouillé brillant (remplace le miroir de la rue en léger) ---------- */
// Même tache d'eau que le miroir de js/61, en matériau physique très lisse : il reflète la lumière HDR du ciel et les lampes.
function rmxpSolPoser(){
  if (RMXP.sol || !world || typeof ultraMasque !== 'function') return;
  const S_ = RMXP_REGL.sol, t = ultraMasque().clone(); t.repeat.set(2, 14); t.needsUpdate = true; RMXP.solTex = t;
  const m = new THREE.MeshStandardMaterial({ color:S_.couleur, roughness:S_.rugo, metalness:0, envMapIntensity:S_.env, alphaMap:t, transparent:true, depthWrite:false,
    polygonOffset:true, polygonOffsetFactor:-1, polygonOffsetUnits:-2 });
  // Comme le miroir : l'eau s'efface au loin (sinon toute la rue brille jusqu'au fond)
  m.onBeforeCompile = sh => { sh.fragmentShader = sh.fragmentShader.replace('#include <alphamap_fragment>',
    '#include <alphamap_fragment>\n\tdiffuseColor.a *= 1.0 - smoothstep(' + S_.loin[0].toFixed(1) + ', ' + S_.loin[1].toFixed(1) + ', length(vViewPosition));'); };
  m.customProgramCacheKey = () => 'rmxpSol';
  const s = new THREE.Mesh(new THREE.PlaneGeometry(19, 130), m);
  s.rotation.x = -Math.PI / 2; s.position.set(0, .03, -75); // dessiné avant les lueurs au sol (plus loin, tri de l'arrière vers l'avant) : elles restent visibles s.castShadow = false; s.receiveShadow = true;
  RMXP.sol = s;
}
function rmxpSolRetirer(){
  const s = RMXP.sol; if (!s) return;
  if (s.parent) s.parent.remove(s);
  s.geometry.dispose(); s.material.dispose(); if (RMXP.solTex) RMXP.solTex.dispose();
  if (typeof styleHDOublier === 'function'){ styleHDOublier(s.material); styleHDOublier(RMXP.solTex); }
  RMXP.sol = null; RMXP.solTex = null;
}
function rmxpSol(veut){
  if (!veut){ if (RMXP.sol && RMXP.sol.parent) RMXP.sol.parent.remove(RMXP.sol); return; }
  if (!RMXP.sol) styleCalme(rmxpSolPoser);
  const s = RMXP.sol; if (!s) return;
  if (s.parent !== world) world.add(s);
  s.position.z = camera.position.z - world.position.z - 60; // comme le miroir (js/87) : les 125 m devant le robot
  const S_ = RMXP_REGL.sol, pl = typeof ultraPluie === 'function' ? ultraPluie() : 0;
  s.material.opacity = Math.min(1, S_.force + S_.pluie * pl);
  // La lumière HDR est celle de la ville, pas de la météo : de nuit, le ciel qu'elle reflète est trop clair. On la règle sur la
  // clarté de la brume (comme la fumée de js/89), le miroir de js/61 reflétant le vrai ciel.
  const fc = scene.fog ? scene.fog.color : null, cl = fc ? (fc.r * .3 + fc.g * .59 + fc.b * .11) : .5;
  s.material.envMapIntensity = S_.env * clamp(cl * 2.2, S_.nuit, 1);
}

/* ---------- Descente automatique ---------- */
// Lente au plancher : le rapport de pixels de js/87 est déjà au plus bas (RMX.autoK ou prMin) et l'image reste lente.
// Le temps compté est le plus petit du dt du jeu et du temps réel (les tests appellent visuals avec un grand dt sans attendre).
function rmxpAuto(dt){
  const t = performance.now(), mur = RMXP.mur ? (t - RMXP.mur) / 1000 : dt; RMXP.mur = t;
  if (RMXP.pref !== 'auto' || typeof RMX === 'undefined' || !RMX.actif) { RMXP.tBas = 0; return; }
  if (typeof MECH !== 'object' || MECH.paused || state !== 'mech' || !(dt > 0)) { RMXP.tBas = 0; return; }
  RMXP.dtW += (Math.min(dt, Math.max(0, mur)) - RMXP.dtW) * .05;
  if (RMXP.tCalme > 0){ RMXP.tCalme -= dt; RMXP.tBas = 0; return; }
  const i = RMXP_NIVS.indexOf(RMXP.autoNiv); if (i < 0 || i >= RMXP_NIVS.length - 1) return;
  const plancher = RMX.autoK <= .41 || (typeof rmxPixelsCible === 'function' && rmxPixelsCible() <= RMX_REGL.prMin + 1e-6);
  if (plancher && RMXP.dtW > RMX_REGL.auto.lent){
    RMXP.tBas += dt;
    if (RMXP.tBas > RMXP_REGL.tBas){ RMXP.tBas = 0; RMXP.tCalme = RMXP_REGL.calme; RMXP.descentes++; RMXP.autoNiv = RMXP_NIVS[i + 1]; }
  } else RMXP.tBas = 0;
}

/* ---------- Chaque image (après js/61 et js/87) ---------- */
function rmxpImage(dt){
  rmxpAuto(dt);
  const niv = rmxPuissNiveau(); rmxpAppliquer(niv);
  const on = rmxPuissOn() && typeof RMX !== 'undefined' && RMX.actif;
  if (on !== RMXP.actif){
    RMXP.actif = on;
    // En entrant : les lampadaires du maximum sont posés tout de suite (sinon ils arrivent une image plus tard et tous les
    // nuanceurs sont compilés deux fois : nombre de lumières changé)
    if (on && typeof styleHDNuit === 'function') styleCalme(styleHDNuit);
    if (!on){ rmxpSol(false); rmxpSolRetirer(); if (RMXP.soleil){ RMXP.soleil.shadow.autoUpdate = true; RMXP.soleil = null; } }
  }
  if (!on) return;
  const P = RMX_PUISS[niv];
  if (!P.rayons && typeof ULT !== 'undefined' && ULT.rayons) ULT.rayons.enabled = false;
  if (!P.flou && RMX.flou) RMX.flou.enabled = false;
  if (!P.lentille && RMX.lentille) RMX.lentille.enabled = false;
  rmxpSol(P.miroir <= 0 && typeof ultraActif === 'function' && ultraActif());
  // Ombres du soleil redessinées une image sur n (la zone suit le robot ; la carte et sa matrice restent d'accord entre elles)
  const sun = RMX.sol;
  if (RMXP.soleil && RMXP.soleil !== sun){ RMXP.soleil.shadow.autoUpdate = true; RMXP.soleil = null; }
  if (sun && sun.shadow){
    RMXP.soleil = sun; RMXP.n++;
    if (P.ombreTous > 1){ sun.shadow.autoUpdate = false; if (!sun.shadow.map || RMXP.n % P.ombreTous === 0) sun.shadow.needsUpdate = true; }
    else sun.shadow.autoUpdate = true;
  }
}
Jeu.on('image', dt => { try { rmxpImage(dt || 0); } catch (e) { errNote(e); } });

/* ---------- Réglage dans la Pause du robot (juste avant le bouton « Style »), au maximum seulement ---------- */
const rmxpTexte = () => 'Puissance : ' + RMXP_NOM[RMXP.pref] + (RMXP.pref === 'auto' ? ' (' + RMXP_NOM[RMXP.autoNiv] + ')' : '');
function rmxpBtn(){ const b = $('mkPuiss'); if (b){ b.textContent = rmxpTexte(); b.style.display = rmxPuissOn() ? '' : 'none'; } }
function rmxpChoisir(p){
  if (p !== 'auto' && RMXP_NIVS.indexOf(p) < 0) p = 'auto';
  RMXP.pref = p; store.set('dt_ultra_puiss', p);
  if (p === 'auto') RMXP.autoNiv = isTouch ? 'leger' : 'complet'; // le joueur relance l'auto : départ selon l'appareil
  RMXP.tBas = 0; RMXP.tCalme = RMXP_REGL.calme;
  rmxpAppliquer(rmxPuissNiveau()); rmxpBtn();
}
function rmxpSuivant(){ const L = ['auto'].concat(RMXP_NIVS); rmxpChoisir(L[(L.indexOf(RMXP.pref) + 1) % L.length]); }
function rmxpBouton(){
  if (typeof MECH === 'undefined' || !MECH.paused || typeof mechPanel === 'undefined' || mechPanel.classList.contains('hide')) return;
  let b = $('mkPuiss');
  if (!b){
    const st = $('mkStyle'); if (!st || !st.parentNode) return;
    b = document.createElement('button'); b.type = 'button'; b.className = 'ghost'; b.id = 'mkPuiss';
    b.addEventListener('click', rmxpSuivant);
    st.parentNode.insertBefore(b, st); // juste avant « Style » (qui reste juste avant « Quitter le robot »)
  }
  rmxpBtn();
}
Jeu.on('image', () => { try { rmxpBouton(); } catch (e) { errNote(e); } });

// Accès pour les tests automatiques et les mesures
window.__rmxp = { RMXP, RMX_PUISS, RMXP_REGL, rmxPuiss, rmxPuissNiveau, rmxpChoisir, rmxpSuivant, rmxpAuto, rmxpImage, rmxpTexte, niveau:() => rmxPuissOn() ? rmxPuissNiveau() : '-' };
