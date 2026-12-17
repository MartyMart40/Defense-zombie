'use strict';
/* Tests des dossiers 139, 141 et 149 : vrais modèles de la rue du robot au maximum (js/87-robot-max-decor.js,
   js/87-robot-max-immeubles.js, js/87-robot-max-arbres.js). Rien hors du maximum, repli tant que le modèle n'est pas là et
   s'il échoue, cibles et chocs du jeu inchangés, autos qui suivent les états de js/75, refait à chaque rue sans fuite, tout
   remis en quittant, aucun tirage, niveau « léger » (seulement les immeubles, allégés).
   Chaque test a 15 s : les deux premiers chargent les 6 fichiers (18 Mo) une fois, une poignée « gardienne » (garde:null)
   garde le cache du module entre les tests, libérée par le dernier. Si les fichiers ne sont pas prêts, les tests sont ignorés. */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const NOMS = ['immeubles', 'auto', 'auto-brulee', 'camionnette', 'mobilier', 'arbres'];
  const exiger = () => {
    if (lire('typeof __rmxd === "object" && typeof __rmxi === "object" && typeof __rmxa === "object" && typeof __modeles === "object" && typeof __style === "object" && typeof __styleHD === "object"') !== true) ignorer('Modèles de la rue du maximum absents (js/87-robot-max-decor.js)');
    if (lire('typeof __mech === "object" && typeof __rmxp === "object"') !== true) ignorer('Robot ou niveaux de puissance absents');
    if (lire('typeof isTouch !== "undefined" && !isTouch') !== true) ignorer('Robot au maximum : ordi seulement');
  };
  const charges = () => {
    exiger(); if (lire('window.__rmxdCharges === true') !== true) ignorer('Modèles de la rue pas encore chargés (machine chargée)');
    // Les mains de js/88 se rechargent à chaque entrée au maximum ; sur la machine de test, leur analyse (Math.random prêté)
    // bloquait la page de 10 à 20 s. Pendant nos tests elles restent en code (HMG.etat « casse »), remis par le dernier test.
    J(function(){ if (typeof HMG === 'object' && HMG.etat === 'rien'){ HMG.etat = 'casse'; window.__rmxdHmg = true; } });
    // La boucle du jeu (requestAnimationFrame) dessine entre nos appels : en rendu logiciel, la première image après la pose
    // compile des dizaines de nuanceurs (10 à 20 s). Elle est mise en attente pendant nos tests et relancée par le dernier.
    J(function(){ if (window.__rmxdRaf) return; var raf = window.requestAnimationFrame; window.__rmxdRaf = raf; window.__rmxdRafCb = null;
      window.requestAnimationFrame = function(cb){ window.__rmxdRafCb = cb; return 0; }; });
  };
  const depart = 'function depart(rue){ __mech.mechStart(); if (rue > 1){ __mech.MECH.street = rue; S.wave = rue; __mech.MECH.route = null; __mech.mechStreet(false); } plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); if (typeof __rmxp === 'object') __rmxp.rmxpChoisir('auto'); __style.styleSet('actuel'); visuals(1 / 30); });
  const pause = ms => new Promise(f => setTimeout(f, ms));
  // Images jusqu'à ce que toutes les parties voulues soient posées ou cassées (ou le délai)
  let trace = [];
  const attendre = async (ms) => {
    const t0 = Date.now(); trace = [];
    while (Date.now() - t0 < ms){
      // Seulement notre code et la rue chargée (js/87-robot-max-rue), pas une image entière du jeu : sur la machine de test,
      // l'analyse des mains de js/88 (relancée à chaque entrée) prête Math.random, et chaque tirage du jeu lit alors sa pile
      // (une image entière prend des secondes).
      const q = J(function(){ var a = performance.now(); if (typeof __rmxr === 'object') __rmxr.rmxrMaj(); __rmxd.rmxdImage(1 / 30); return [__rmxd.fini(), Math.round(performance.now() - a), __modeles.MDL.prets, (typeof HMG === 'object' ? HMG.etat : '?'), __rmxd.etat().replace(/[a-z]+:/g, '').replace(/ /g, '')]; });
      trace.push((Date.now() - t0) + '/' + q.slice(1).join('/'));
      if (q[0] === true) return true;
      await pause(100);
    }
    return false;
  };
  // Entre les tests du dossier, on reste en Ultra (hors du robot) : les mains de js/88 restent chargées. Sinon elles se
  // rechargent à chaque entrée, et pendant leur analyse Math.random est prêté (chaque tirage lit sa pile) : une image prend
  // alors des secondes sur la machine de test. Le dernier test remet le style Actuel.
  const finUltra = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); __rmxp.rmxpChoisir('auto'); visuals(1 / 30); });
  const calme = async (ms) => { const t0 = Date.now(); while (Date.now() - t0 < ms && lire('__modeles.MDL.prets > 0') === true) await pause(150); return lire('__modeles.MDL.prets') === 0; };
  const hd = async () => { J(function(){ __styleHD.styleHDCharger(); }); const t0 = Date.now(); while (Date.now() - t0 < 6000 && lire('__styleHD.HD.pret || __styleHD.HD.casse') !== true) await pause(100); if (lire('__styleHD.HD.pret') !== true) ignorer('Haute définition pas prête (lib/three-hd.js)'); };
  const diag = () => trace.join(' ') + ' | ' + lire('__rmxd.etat() + " veut=" + __rmxd.rmxdVeut() + " fini=" + (function(){ try { return __rmxd.fini(); } catch (e) { return e.message; } })() + " fams=" + __rmxd.RMXD.fams.map(function(F){ return F.nom + (F.veut() ? 1 : 0) + (F.fait ? 1 : 0) + (F.casse ? 1 : 0); }).join(",") + " rmxr=" + (__rmxr.RMXR.monde === world) + " lots=" + JSON.stringify(Array.from(__rmxd.RMXD.fams.filter(function(F){ return F.nom === "mobilier"; })[0].lots.values()).map(function(L){ return L.cle + (L.pret ? "+" : L.casse ? "x" : "-") + L.cap; }))');
  const chargerSuite = async (ms) => {
    const t0 = Date.now();
    while (Date.now() - t0 < ms && lire('window.__rmxdCharges === true || window.__rmxdCharges === "casse"') !== true) await pause(150);
    return lire('window.__rmxdCharges');
  };

  test('Rue du maximum, modèles : rien hors du maximum, aucun fichier demandé ; les 6 fichiers se chargent', async () => {
    exiger(); reset();
    let r;
    J(function(){ var f = window.fetch; window.__rmxdLus = []; window.__rmxdF = f; window.fetch = function(u){ if (String(u).indexOf('.glb') >= 0) window.__rmxdLus.push(String(u).replace(/^.*\//, '')); return f.apply(this, arguments); }; });
    try {
      r = J(new Function(depart + '; return (' + function(){
        var o = {}, k;
        __style.styleSet('ameliore'); __mech.MECH.route = null; depart(2);
        for (k = 0; k < 6; k++) visuals(1 / 4);
        o.racine = !!__rmxd.RMXD.racine; o.lus = window.__rmxdLus.filter(function(n){ return /(immeubles|auto|camionnette|mobilier|arbres)/.test(n); }).length;
        __mech.mechQuit(); return o;
      } + ')();'));
    } finally { J(function(){ window.fetch = window.__rmxdF; }); fin(); }
    ok(!r.racine && r.lus === 0, 'Robot en Amélioré : aucun modèle, aucun fichier demandé (' + r.lus + ')');
    // Chargement des 6 fichiers, un à la fois (analyse plus longue permise : machine de test chargée), puis la gardienne
    J(function(noms){
      if (window.__rmxdCharges) return;
      window.__rmxdAnalyse = __modeles.MDL_REGL.analyse; __modeles.MDL_REGL.analyse = 120000;
      window.__rmxdCharges = 'charge';
      noms.reduce(function(p, n){ return p.then(function(){ return __modeles.modele(n); }); }, Promise.resolve())
        .then(function(){ return __modeles.mdlInstances('immeubles', null, 1, { garde:null }); })
        .then(function(h){ window.__rmxdGarde = h; window.__rmxdCharges = noms.every(function(n){ return !!__modeles.mdlDeja(n); }) ? true : 'casse'; })
        .catch(function(){ window.__rmxdCharges = 'casse'; });
    }, NOMS);
    const e = await chargerSuite(12000);
    ok(e === true || e === 'charge', 'Chargement en cours ou fini (' + e + ')');
  });

  test('Rue du maximum, modèles : chargement (suite)', async () => {
    exiger();
    const e = await chargerSuite(13500);
    if (e === 'charge') ignorer('Modèles encore en chargement après 26 s');
    egal(e, true, 'Les 6 fichiers de la rue lus et analysés');
    // Géométries réunies par maillage préparées d'avance (gardées dans le cache du module) : les rues se posent vite ensuite
    const n = J(function(noms){ var k = 0; noms.forEach(function(nom){ var g = __modeles.mdlDeja(nom); if (g) g.scene.traverse(function(o){ if (o.isMesh && __modeles.mdlPrep(nom, [o.name])) k++; }); }); return k; }, NOMS);
    ok(n > 80, 'Maillages préparés : ' + n);
  });

  test('Rue du maximum, modèles : repli tant que le modèle manque et s\'il a échoué', async () => {
    charges(); await hd();   // sans reset() : il remet le style Actuel, et les mains de js/88 se rechargeraient en pleine course
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        var o = {}, k, M = __modeles.MDL, cachees = function(){ var n = 0; world.traverse(function(x){ if ((x.userData.auto || (x.isMesh && x.geometry && x.geometry.type === 'BoxGeometry' && x.geometry.parameters.height > 3.5)) && !x.visible) n++; }); return n; };
        // Le module coupé : modele() rend null, rien n'arrive, l'ancien dessin reste
        __modeles.MDL_REGL.on = false; var garde = new Map(M.cache); M.cache.clear();
        try {
          __rmxp.rmxpChoisir('complet'); __style.styleSet('ultra'); __mech.MECH.route = null; depart(2);
          for (k = 0; k < 8; k++) visuals(1 / 30);
          o.attente = { cachees:cachees(), fait:__rmxd.RMXD.fams.filter(function(F){ return F.fait; }).length };
          // Le fichier des immeubles a échoué (marqué cassé par le module) : les boîtes restent
          M.cache.set('immeubles', { nom:'immeubles', buf:null, gltf:null, preps:new Map(), prom:Promise.resolve(null), casse:true });
          for (k = 0; k < 4; k++) visuals(1 / 30);
          var F = __rmxi.RMXI.F; o.casse = { casse:F.casse, fait:F.fait, boites:__rmxi.RMXI.bats.length };
        } finally { M.cache.clear(); garde.forEach(function(v, k2){ M.cache.set(k2, v); }); __modeles.MDL_REGL.on = true; }
        return o;
      } + ')();'));
    } finally { finUltra(); }
    ok(r.attente.cachees === 0 && r.attente.fait === 0, 'Modèle pas encore là : rien de caché, rien de posé ' + JSON.stringify(r.attente));
    ok(r.casse.casse && !r.casse.fait && r.casse.boites === 0, 'Fichier en échec : immeubles laissés en boîtes ' + JSON.stringify(r.casse));
  });

  test('Rue du maximum, modèles : rue posée, cibles et chocs inchangés, aucun tirage, budget de dessin', async () => {
    charges(); await hd();   // sans reset() : il remet le style Actuel, et les mains de js/88 se rechargeraient en pleine course
    let r, tir;
    try {
      J(new Function(depart + '; __rmxp.rmxpChoisir("complet"); __style.styleSet("ultra"); __mech.MECH.route = null; depart(2);'));
      if (!(await attendre(11000))) ignorer('Rue pas posée en 11 s : ' + diag());
      r = J(function(){
        var o = {}, D = __rmxd.RMXD;
        o.etat = __rmxd.etat(); o.stats = JSON.parse(JSON.stringify(__rmxi.RMXI.stats)); o.compte = __rmxd.rmxdCompte();
        var autos = world.children.filter(function(g){ return g.userData && g.userData.auto && g.isGroup; });
        o.autosCachees = autos.filter(function(g){ return !g.visible; }).length; o.autos = autos.length;
        var F = D.fams.filter(function(f){ return f.nom === 'autos'; })[0], n = 0;
        F.lots.forEach(function(L){ n += L.n; }); o.autosDessinees = n;
        o.racineHorsMonde = !!D.racine && D.racine.parent === scene;
        o.pasCibles = true; D.racine.traverse(function(x){ if (hitMeshes.indexOf(x) >= 0) o.pasCibles = false; });
        o.keep = true; D.racine.traverse(function(x){ if (x.isMesh && !(x.material.userData.keep || x.material.userData.mdl)) o.keep = false; });
        o.vitrine = __rmxr.RMXR_REGL.vitrine;
        o.cibles = typeof RCH === 'object' ? RCH.autos.filter(function(a){ return a.px && hitMeshes.indexOf(a.px) >= 0; }).length : -1;
        o.rch = typeof RCH === 'object' ? RCH.autos.length : -1;
        // Aucun module sur la chaussée (le robot va de x = -9 à 9, bras compris jusqu'à 11,1) ; boîtes cachées seulement sous un modèle
        var min = 1e9, m = new THREE.Matrix4(), v = new THREE.Vector3(), R = __rmxi.RMXI;
        R.F.lots.forEach(function(L){ L.parts.forEach(function(p){ for (var i = 0; i < p.h.nVis; i++){ m.fromArray(p.h.mat.array, i * 16); v.setFromMatrixPosition(m); min = Math.min(min, Math.abs(v.x)); } }); });
        o.xMin = min;
        o.boites = R.bats.every(function(b){ return b.o.parent === world && b.o.visible === !b.vu && hitMeshes.indexOf(b.o) < 0; });
        o.releve = __rmxr.rmxrBatiments().length;
        return o;
      });
      // Tirages : familles vidées puis reposées (lots gardés) pendant qu'on compte ; seulement notre code, pas les images du jeu
      tir = J(function(){
        var mr = Math.random, n = 0; Math.random = function(){ n++; return mr(); };
        try {
          __rmxd.RMXD.fams.forEach(function(F){ F.lots.forEach(function(L){ L.parts.forEach(function(p){ p.h.vider(); }); L.n = 0; }); F.caches.forEach(function(c){ c.visible = true; }); F.caches = []; F.fait = false; F.monde = null; });
          for (var k = 0; k < 4; k++) __rmxd.rmxdImage(1 / 30);
        } finally { Math.random = mr; }
        return { n:n, fini:__rmxd.fini() };
      });
    } finally { finUltra(); }
    ok(/immeubles:posé/.test(r.etat) && /autos:posé/.test(r.etat) && /mobilier:posé/.test(r.etat), 'Parties posées : ' + r.etat);
    ok(r.stats.immeubles > 10 && r.stats.vus > 0, 'Val-des-Cendres : immeubles assemblés ' + JSON.stringify(r.stats));
    ok(r.autos > 0 && r.autosCachees === r.autos && r.autosDessinees === r.autos, 'Autos : ' + r.autosDessinees + ' dessinées pour ' + r.autos + ' groupes du jeu cachés');
    ok(r.racineHorsMonde && r.pasCibles, 'Modèles hors de world, aucun dans hitMeshes');
    ok(r.keep, 'Matériaux des modèles laissés tranquilles par les styles (keep ou mdl)');
    egal(r.vitrine, 0, 'Vitrines de js/87-robot-max-rue.js coupées tant que les façades sont là');
    if (r.rch >= 0) egal(r.cibles, r.rch, 'Cibles des autos (js/75) toujours dans hitMeshes');
    ok(r.xMin > 13, 'Aucun module sur la chaussée (|x| le plus petit : ' + r.xMin.toFixed(2) + ')');
    ok(r.boites, 'Boîtes d\'origine dans la scène, cachées seulement sous un modèle, aucune cible');
    ok(r.releve >= r.stats.immeubles - 1, 'Relevé des immeubles de js/87-robot-max-rue inchangé : ' + r.releve);
    ok(r.compte.appels > 20 && r.compte.appels < 150, 'Appels de dessin des modèles (vue du joueur) : ' + JSON.stringify(r.compte));
    egal(tir.n, 0, 'Aucun tirage dans Math.random en reposant la rue');
    ok(tir.fini, 'Rue reposée avec les mêmes lots');
  });

  test('Rue du maximum, modèles : maisons à Saint-Clou (toits cachés), les autos suivent js/75', async () => {
    charges(); await hd();   // sans reset() : il remet le style Actuel, et les mains de js/88 se rechargeraient en pleine course
    let r;
    try {
      J(new Function(depart + '; __rmxp.rmxpChoisir("complet"); __style.styleSet("ultra"); __mech.MECH.route = null; depart(1);'));
      if (!(await attendre(11000))) ignorer('Rue pas posée en 11 s : ' + diag());
      r = J(function(){
        var o = {}, R = __rmxi.RMXI, toits = R.caches.filter(function(x){ return x.userData.fusion; });
        o.ville = R.ville; o.maisons = R.stats.maisons; o.toits = toits.length; o.toitsCaches = toits.every(function(t){ return !t.visible && t.parent === world; });
        if (typeof RCH !== 'object') return o;
        var F = __rmxd.RMXD.fams.filter(function(f){ return f.nom === 'autos'; })[0];
        var a = RCH.autos.filter(function(x){ return x.etat === 'intacte' && !x.burnt; })[0]; if (!a) return o;
        var br = function(){ var L1 = F.lots.get('brulee:auto'), L2 = F.lots.get('brulee:auto_loin'); return (L1 ? L1.n : 0) + (L2 ? L2.n : 0); };
        o.avant = br();
        a.g.position.x += 1.5; __rmxd.rmxdImage(1 / 30);   // projetée : le modèle suit le groupe
        var trouve = false, m = new THREE.Matrix4(), v = new THREE.Vector3();
        F.lots.forEach(function(L){ L.parts.forEach(function(p){ for (var i = 0; i < p.h.nVis; i++){ m.fromArray(p.h.mat.array, i * 16); v.setFromMatrixPosition(m); if (Math.abs(v.x - a.g.position.x) < 1e-3 && Math.abs(v.z - a.g.position.z) < 1e-3) trouve = true; } }); });
        o.suit = trouve;
        a.etat = 'detruite'; a.g.scale.y = a.sy * .45; __rmxd.rmxdImage(1 / 30);   // détruite : carcasse brûlée
        o.apres = br(); o.auto = true;
        return o;
      });
    } finally { finUltra(); }
    egal(r.ville, 'village', 'Rue 1 : Saint-Clou');
    ok(r.maisons > 6 && r.toits > 0 && r.toitsCaches, 'Maisons du modèle, toits d\'origine cachés ' + JSON.stringify([r.maisons, r.toits]));
    if (!r.auto) return;
    ok(r.suit, 'Auto projetée : le modèle suit le groupe du jeu');
    egal(r.apres, r.avant + 1, 'Auto détruite : dessinée en carcasse brûlée');
  });

  test('Rue du maximum, modèles : refait à chaque rue sans fuite, tout remis en quittant', async () => {
    charges(); await hd();   // sans reset() : il remet le style Actuel, et les mains de js/88 se rechargeraient en pleine course
    let r, m1, m2;
    try {
      J(new Function(depart + '; __rmxp.rmxpChoisir("complet"); __style.styleSet("ultra"); __mech.MECH.route = null; depart(3);'));
      if (!(await attendre(6500))) ignorer('Rue pas posée en 6,5 s');
      const rue = async (n) => { J(new Function('__mech.MECH.street = ' + n + '; S.wave = ' + n + '; __mech.MECH.route = null; __mech.mechStreet(false);')); return attendre(3200); };
      // Chaque visite refait la rue avec le hasard du jeu (autre disposition) : une sorte de module ou d'arbre absente avant
      // peut demander un lot de plus, une fois. Les réserves grandissent donc jusqu'à un plafond (une par nœud de modèle),
      // pas d'une rue à l'autre sans fin. On vérifie ce qui ferait une vraie fuite : aucune poignée, aucun maillage ni aucune
      // copie de matériau qui ne soit tenu par un lot, et le nombre de lots sous le plafond, après chaque changement de rue.
      const compter = function(){
        var D = __rmxd.RMXD, parts = new Set(), mats = new Set(), lots = 0, max = 0, orph = 0, im = 0;
        D.fams.forEach(function(F){ lots += F.lots.size; F.lots.forEach(function(L){ L.parts.forEach(function(p){ parts.add(p.h); mats.add(p.mesh.material); }); }); max += F.glbs.reduce(function(n, g){ var x = __modeles.mdlDeja(g); return n + (x ? x.scene.children.length : 0); }, 0); });
        __modeles.MDL.poignees.forEach(function(h){ if (h.objet && h.objet.parent === D.racine && !parts.has(h)) orph++; });
        D.racine.traverse(function(o){ if (o.isInstancedMesh && o.name !== 'rmxi:corps'){ im++; if (!mats.has(o.material)) orph++; } });
        D.mats.forEach(function(m){ if (!mats.has(m) && !(__rmxi.RMXI.mats && __rmxi.RMXI.mats.vitre_allumee === m)) orph++; });
        return { lots:lots, plafond:max, maillages:im, parts:parts.size, copies:D.mats.length, orphelins:orph };
      };
      const cycles = [];
      for (let c = 0; c < 3; c++){
        if (!(await rue(2)) || !(await rue(3))) ignorer('Rues pas posées à temps');
        cycles.push(J(compter));
      }
      m1 = cycles[0]; m2 = cycles;
      r = J(function(){
        var o = {}, boites = __rmxi.RMXI.caches.slice();
        __mech.mechQuit(); for (var k = 0; k < 3; k++) visuals(1 / 4);
        o.racine = !!__rmxd.RMXD.racine; o.boites = boites.length > 0 && boites.every(function(b){ return b.visible; });
        o.vitrine = __rmxr.RMXR_REGL.vitrine; o.fen = __rmxi.RMXI.fen; o.copies = __rmxd.RMXD.mats.length;
        o.lots = 0; __rmxd.RMXD.fams.forEach(function(F){ o.lots += F.lots.size + F.caches.length; });
        o.poignees = __modeles.MDL.poignees.size - (window.__rmxdGarde && !window.__rmxdGarde.libre ? 1 : 0);
        return o;
      });
    } finally { finUltra(); }
    ok(m2.every(function(m){ return m.orphelins === 0 && m.maillages === m.parts && m.lots <= m.plafond; }), 'Trois allers-retours entre deux rues : rien hors des lots, lots sous le plafond ' + JSON.stringify(m2));
    ok(!r.racine && r.boites && r.fen === null && r.copies === 0 && r.lots === 0, 'En quittant : tout retiré, boîtes remontrées ' + JSON.stringify(r));
    ok(r.vitrine > 0, 'Vitrines de js/87-robot-max-rue.js remises');
    egal(r.poignees, 0, 'Aucune poignée de modèle ne reste');
  });

  test('Rue du maximum, modèles : en léger, seulement les immeubles, allégés ; gardienne libérée', async () => {
    charges(); await hd();   // sans reset() : il remet le style Actuel, et les mains de js/88 se rechargeraient en pleine course
    let r;
    J(function(){ window.__rmxdModele = window.modele; window.__rmxdDemandes = []; window.modele = function(n){ window.__rmxdDemandes.push(String(n)); return window.__rmxdModele.apply(this, arguments); }; });
    try {
      J(new Function(depart + '; __rmxp.rmxpChoisir("leger"); __style.styleSet("ultra"); __mech.MECH.route = null; depart(2);'));
      if (!(await attendre(11000))) ignorer('Rue pas posée en 11 s : ' + diag());
      r = J(function(){
        var o = { demandes:window.__rmxdDemandes.filter(function(n, i, t){ return t.indexOf(n) === i; }).sort().join(','), etat:__rmxd.etat() }, F = __rmxi.RMXI.F;
        o.details = F.lots.has('coin_etage_d') || F.lots.has('coin_rdc_d') || F.lots.has('cheminee');
        o.ombres = 0; F.lots.forEach(function(L){ L.parts.forEach(function(p){ if (p.mesh.castShadow) o.ombres++; }); });
        var m = __rmxi.RMXI.mats && __rmxi.RMXI.mats.mur; o.tex = m && m.map && m.map.image ? m.map.image.width : 0;
        return o;
      });
    } finally {
      J(function(){ window.modele = window.__rmxdModele; });
      fin();
      // Fin des tests du dossier : gardienne libérée, délai d'analyse remis, cache vidé
      J(function(){ if (window.__rmxdRaf){ window.requestAnimationFrame = window.__rmxdRaf; window.__rmxdRaf = null; if (window.__rmxdRafCb) window.requestAnimationFrame(window.__rmxdRafCb); window.__rmxdRafCb = null; }
        if (window.__rmxdHmg && typeof HMG === 'object' && HMG.etat === 'casse') HMG.etat = 'rien'; window.__rmxdHmg = false; if (window.__rmxdGarde) window.__rmxdGarde.liberer(); window.__rmxdGarde = null; if (window.__rmxdAnalyse) __modeles.MDL_REGL.analyse = window.__rmxdAnalyse; __modeles.mdlLiberer(); });
    }
    ok(r.demandes === '' || r.demandes === 'immeubles', 'Léger : seul le fichier des immeubles est demandé (' + r.demandes + ')');
    ok(/immeubles:posé/.test(r.etat) && /autos:coupé/.test(r.etat) && /arbres:coupé/.test(r.etat) && /mobilier:coupé/.test(r.etat), 'Léger : ' + r.etat);
    ok(!r.details, 'Léger : pas de chaînages, de cheminées ni de cage d\'escalier');
    egal(r.ombres, 0, 'Léger : aucune ombre portée des modules (seul le corps plein)');
    ok(r.tex > 0 && r.tex <= 1024, 'Léger : images du modèle ramenées à 1024 (' + r.tex + ')');
  });
})();
