'use strict';
/* Tests du dossier 149 : vrais modèles de la rue du robot au maximum (js/87-robot-max-decor.js, js/87-robot-max-immeubles.js,
   js/87-robot-max-arbres.js). Rien hors du maximum, repli tant que le modèle n'est pas là et s'il échoue, cibles et chocs du jeu
   inchangés, autos qui suivent les états de js/75, refait à chaque rue sans fuite, tout remis en quittant, aucun tirage,
   niveau « léger » (seulement les immeubles, allégés). */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __rmxd === "object" && typeof __rmxi === "object" && typeof __rmxa === "object" && typeof __modeles === "object" && typeof __style === "object" && typeof __styleHD === "object"') !== true) ignorer('Modèles de la rue du maximum absents (js/87-robot-max-decor.js)');
    if (lire('typeof __mech === "object" && typeof __rmxp === "object"') !== true) ignorer('Robot ou niveaux de puissance absents');
    if (lire('typeof isTouch !== "undefined" && !isTouch') !== true) ignorer('Robot au maximum : ordi seulement');
  };
  const depart = 'function depart(rue){ __mech.mechStart(); if (rue > 1){ __mech.MECH.street = rue; S.wave = rue; __mech.MECH.route = null; __mech.mechStreet(false); } plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); if (typeof __rmxp === 'object') __rmxp.rmxpChoisir('auto'); __style.styleSet('actuel'); visuals(1 / 30); });
  const pause = ms => new Promise(f => setTimeout(f, ms));
  // Fait tourner les images jusqu'à ce que la rue des modèles soit posée (ou le délai)
  const attendre = async (ms) => {
    const t0 = Date.now();
    while (Date.now() - t0 < ms){
      if (J(function(){ visuals(1 / 30); return __rmxd.pret(); }) === true) return true;
      await pause(150);
    }
    return false;
  };
  const nettoyerJournal = mot => J(function(m){ for (var i = JOURNAL.length - 1; i >= 0; i--) if (String(JOURNAL[i]).indexOf(m) >= 0) JOURNAL.splice(i, 1); }, mot);
  const hd = async () => { J(function(){ __styleHD.styleHDCharger(); }); const t0 = Date.now(); while (Date.now() - t0 < 15000 && lire('__styleHD.HD.pret || __styleHD.HD.casse') !== true) await pause(100); if (lire('__styleHD.HD.pret') !== true) ignorer('Haute définition pas prête (lib/three-hd.js)'); };

  test('Rue du maximum, modèles : rien hors du maximum, aucun fichier demandé ; repli si le chargement échoue', async () => {
    exiger(); reset();
    J(function(){ var f = window.fetch; window.__rmxdLus = []; window.__rmxdF = f; window.fetch = function(u){ if (String(u).indexOf('.glb') >= 0) window.__rmxdLus.push(String(u).replace(/^.*\//, '')); return f.apply(this, arguments); }; });
    let r;
    try {
      // Amélioré dans le robot : rien
      r = J(new Function(depart + '; return (' + function(){
        var o = {}, k; __modeles.mdlLiberer({ tout:true });
        __style.styleSet('ameliore'); __mech.MECH.route = null; depart(2);
        for (k = 0; k < 6; k++) visuals(1 / 4);
        o.racine = !!__rmxd.RMXD.racine; o.lus = window.__rmxdLus.length;
        __mech.mechQuit(); return o;
      } + ')();'));
      ok(!r.racine && r.lus === 0, 'Robot en Amélioré : aucun modèle, aucun fichier demandé (' + r.lus + ')');
      // Ultra, mais les fichiers manquent : les boîtes, autos et arbres d'origine restent, une erreur notée par fichier
      await hd();
      J(function(){ window.fetch = function(u){ if (/(immeubles|auto|auto-brulee|camionnette|mobilier|arbres)\.glb/.test(String(u))) return Promise.resolve(new Response('', { status:404 })); return window.__rmxdF.apply(this, arguments); }; });
      J(new Function(depart + '; __modeles.mdlLiberer({ tout:true }); __style.styleSet("ultra"); __mech.MECH.route = null; depart(2);'));
      await attendre(8000);
      r = J(function(){
        var cachees = 0; world.traverse(function(o){ if ((o.userData.auto || (o.isMesh && o.geometry && o.geometry.type === 'BoxGeometry' && o.geometry.parameters.height > 3.5)) && !o.visible) cachees++; });
        return { cachees:cachees, fait:__rmxd.RMXD.fams.filter(function(F){ return F.fait; }).map(function(F){ return F.nom; }).join(','), erreurs:JOURNAL.filter(function(e){ return /(immeubles|auto|auto-brulee|camionnette|mobilier|arbres)\.glb/.test(String(e)); }).length };
      });
      egal(r.cachees, 0, 'Fichiers absents : rien n\'est caché, l\'ancien dessin reste');
      egal(r.fait, '', 'Aucune partie posée sans son modèle');
      ok(r.erreurs >= 1 && r.erreurs <= 6, 'Échec noté dans le journal, une fois par fichier (' + r.erreurs + ')');
    } finally {
      J(function(){ window.fetch = window.__rmxdF; __modeles.mdlLiberer({ tout:true }); });
      ['immeubles.glb', 'auto.glb', 'auto-brulee.glb', 'camionnette.glb', 'mobilier.glb', 'arbres.glb'].forEach(nettoyerJournal); fin();
    }
  });

  test('Rue du maximum, modèles : immeubles, autos, mobilier et arbres posés ; cibles et chocs inchangés ; aucun tirage', async () => {
    exiger(); reset(); await hd();
    let r;
    try {
      J(new Function(depart + '; __rmxp.rmxpChoisir("complet"); __style.styleSet("ultra"); __mech.MECH.route = null; depart(2);'));
      if (!(await attendre(90000))) ignorer('Modèles encore en chargement après 90 s (machine chargée)');
      r = J(function(){
        var o = {}, D = __rmxd.RMXD;
        o.etat = __rmxd.etat(); o.stats = JSON.parse(JSON.stringify(__rmxi.RMXI.stats)); o.compte = __rmxd.rmxdCompte();
        var autos = world.children.filter(function(g){ return g.userData && g.userData.auto && g.isGroup; });
        o.autosCachees = autos.filter(function(g){ return !g.visible; }).length; o.autos = autos.length;
        var F = D.fams.filter(function(f){ return f.nom === 'autos'; })[0], n = 0;
        F.lots.forEach(function(L){ if (/:auto$|:auto_loin$/.test(L.cle)) n += L.n; }); o.autosDessinees = n;
        o.racineHorsMonde = !!D.racine && D.racine.parent === scene;
        o.pasCibles = true; D.racine.traverse(function(x){ if (hitMeshes.indexOf(x) >= 0) o.pasCibles = false; });
        o.keep = true; D.racine.traverse(function(x){ if (x.isMesh && !(x.material.userData.keep || x.material.userData.mdl)) o.keep = false; });
        o.vitrine = __rmxr.RMXR_REGL.vitrine;
        // Cibles du jeu (js/75 : une boîte invisible par auto) toujours là
        o.cibles = typeof RCH === 'object' ? RCH.autos.filter(function(a){ return a.px && hitMeshes.indexOf(a.px) >= 0; }).length : -1;
        o.rch = typeof RCH === 'object' ? RCH.autos.length : -1;
        return o;
      });
      // Tirages : on vide les familles, puis on repose (lots gardés), pendant qu'on compte
      const tir = await J(function(){
        var mr = Math.random, n = 0; Math.random = function(){ n++; return mr(); };
        try {
          __rmxd.RMXD.fams.forEach(function(F){ F.lots.forEach(function(L){ L.parts.forEach(function(p){ p.h.vider(); }); }); F.caches.forEach(function(c){ c.visible = true; }); F.caches = []; F.fait = false; F.monde = null; });
          for (var k = 0; k < 4; k++) __rmxd.rmxdImage(1 / 30);
        } finally { Math.random = mr; }
        return { n:n, pret:__rmxd.pret() };
      });
      ok(/immeubles:pose/.test(r.etat) && /autos:posé/.test(r.etat) && /mobilier:posé/.test(r.etat), 'Parties posées : ' + r.etat);
      ok(r.stats.immeubles > 10 && r.stats.maillages > 20, 'Val-des-Cendres : immeubles assemblés ' + JSON.stringify(r.stats));
      ok(r.autos > 0 && r.autosCachees === r.autos && r.autosDessinees === r.autos, 'Autos : ' + r.autosDessinees + ' dessinées pour ' + r.autos + ' groupes du jeu cachés');
      ok(r.racineHorsMonde && r.pasCibles, 'Modèles hors de world, aucun dans hitMeshes');
      ok(r.keep, 'Matériaux des modèles laissés tranquilles par les styles (keep ou mdl)');
      egal(r.vitrine, 0, 'Vitrines de js/87-robot-max-rue.js coupées tant que les façades sont là');
      if (r.rch >= 0) egal(r.cibles, r.rch, 'Cibles des autos (js/75) toujours dans hitMeshes');
      ok(r.compte.appels > 20 && r.compte.appels < 160, 'Appels de dessin des modèles : ' + JSON.stringify(r.compte));
      egal(tir.n, 0, 'Aucun tirage dans Math.random en reposant la rue');
      ok(tir.pret, 'Rue reposée avec les mêmes lots');
    } finally { fin(); }
  });

  test('Rue du maximum, modèles : les autos suivent js/75 (projetée, détruite = carcasse brûlée)', async () => {
    exiger(); reset(); await hd();
    if (lire('typeof RCH === "object" && typeof RC_REGL === "object" && RC_REGL.on') !== true) ignorer('Chocs du robot absents (js/75)');
    let r;
    try {
      J(new Function(depart + '; __rmxp.rmxpChoisir("complet"); __style.styleSet("ultra"); __mech.MECH.route = null; depart(2); for (var k = 0; k < 3; k++) visuals(1 / 30);'));
      if (!(await attendre(90000))) ignorer('Modèles encore en chargement après 90 s');
      r = J(function(){
        var o = {}, F = __rmxd.RMXD.fams.filter(function(f){ return f.nom === 'autos'; })[0];
        var a = RCH.autos.filter(function(x){ return x.etat === 'intacte' && !x.burnt; })[0]; if (!a) return null;
        var br = function(){ var L1 = F.lots.get('brulee:auto'), L2 = F.lots.get('brulee:auto_loin'); return (L1 ? L1.n : 0) + (L2 ? L2.n : 0); };
        o.avant = br();
        // Projetée : la place du groupe change, l'instance suit
        a.g.position.x += 1.5; __rmxd.rmxdImage(1 / 30);
        var trouve = false;
        F.lots.forEach(function(L){ L.parts.forEach(function(p){ var m = new THREE.Matrix4(), v = new THREE.Vector3(); for (var i = 0; i < p.h.nVis; i++){ m.fromArray(p.h.mat.array, i * 16); v.setFromMatrixPosition(m); if (Math.abs(v.x - a.g.position.x) < 1e-3 && Math.abs(v.z - a.g.position.z) < 1e-3) trouve = true; } }); });
        o.suit = trouve;
        // Détruite : la carcasse brûlée prend sa place
        a.etat = 'detruite'; a.g.scale.y = a.sy * .45; __rmxd.rmxdImage(1 / 30);
        o.apres = br();
        o.cible = hitMeshes.indexOf(a.px) < 0; // détruite : plus une cible (js/75), on n'y touche pas
        return o;
      });
    } finally { fin(); }
    if (!r) ignorer('Aucune auto intacte dans cette rue');
    ok(r.suit, 'Auto projetée : le modèle suit le groupe du jeu');
    egal(r.apres, r.avant + 1, 'Auto détruite : dessinée en carcasse brûlée');
  });

  test('Rue du maximum, modèles : refait à chaque rue sans fuite, tout remis en quittant', async () => {
    exiger(); reset(); await hd();
    let r;
    try {
      J(new Function(depart + '; __rmxp.rmxpChoisir("complet"); __style.styleSet("ultra"); __mech.MECH.route = null; depart(2);'));
      if (!(await attendre(90000))) ignorer('Modèles encore en chargement après 90 s');
      const rue = async (n) => { J(new Function('__mech.MECH.street = ' + n + '; S.wave = ' + n + '; __mech.MECH.route = null; __mech.mechStreet(false); for (var k = 0; k < 3; k++) visuals(1 / 30);')); return attendre(60000); };
      await rue(3); J(function(){ styleCalme(function(){ __style.styleRendu(); }); });
      const m1 = J(function(){ var lots = []; __rmxd.RMXD.fams.forEach(function(F){ F.lots.forEach(function(L){ lots.push(L); }); }); window.__rmxdLots = lots; return { geo:renderer.info.memory.geometries, tex:renderer.info.memory.textures, ville:curLoc.id }; });
      await rue(4); await rue(3); J(function(){ styleCalme(function(){ __style.styleRendu(); }); });
      const m2 = J(function(){ var memes = 0; __rmxd.RMXD.fams.forEach(function(F){ F.lots.forEach(function(L){ if (window.__rmxdLots.indexOf(L) >= 0) memes++; }); }); return { geo:renderer.info.memory.geometries, tex:renderer.info.memory.textures, memes:memes }; });
      r = J(function(){
        var o = {}, boites = __rmxi.RMXI.caches.slice();
        __mech.mechQuit(); for (var k = 0; k < 3; k++) visuals(1 / 4);
        o.racine = !!__rmxd.RMXD.racine; o.boites = boites.length > 0 && boites.every(function(b){ return b.visible; });
        o.vitrine = __rmxr.RMXR_REGL.vitrine; o.fen = __rmxi.RMXI.fen; o.copies = __rmxd.RMXD.mats.length;
        o.lots = 0; __rmxd.RMXD.fams.forEach(function(F){ o.lots += F.lots.size + F.caches.length; });
        o.poignees = __modeles.MDL.poignees.size;
        return o;
      });
      ok(m2.geo <= m1.geo + 2 && m2.tex <= m1.tex + 1, 'Même rue après deux changements : mémoire de la carte au même point ' + JSON.stringify([m1, m2]));
      ok(!r.racine && r.boites && r.fen === null && r.copies === 0 && r.lots === 0, 'En quittant : tout retiré, boîtes remontrées ' + JSON.stringify(r));
      ok(r.vitrine > 0, 'Vitrines de js/87-robot-max-rue.js remises');
      egal(r.poignees, 0, 'Aucune poignée de modèle ne reste');
    } finally { fin(); }
  });

  test('Rue du maximum, modèles : en léger, seulement les immeubles, allégés, sans charger autos, mobilier ni arbres', async () => {
    exiger(); reset(); await hd();
    J(function(){ var f = window.fetch; window.__rmxdLus = []; window.__rmxdF = f; window.fetch = function(u){ if (String(u).indexOf('.glb') >= 0) window.__rmxdLus.push(String(u).replace(/^.*\//, '').replace(/\?.*$/, '')); return f.apply(this, arguments); }; });
    let r;
    try {
      J(new Function(depart + '; __modeles.mdlLiberer({ tout:true }); __rmxp.rmxpChoisir("leger"); __style.styleSet("ultra"); __mech.MECH.route = null; depart(2);'));
      if (!(await attendre(90000))) ignorer('Modèle des immeubles encore en chargement après 90 s');
      r = J(function(){
        var o = { lus:window.__rmxdLus.slice().sort().join(','), etat:__rmxd.etat() }, F = __rmxi.RMXI.F;
        o.coins = F.lots.has('coin_etage_d') || F.lots.has('coin_rdc_d') || F.lots.has('cheminee');
        o.ombres = 0; F.lots.forEach(function(L){ L.parts.forEach(function(p){ if (p.mesh.castShadow) o.ombres++; }); });
        o.tex = 0; var m = __rmxi.RMXI.mats && __rmxi.RMXI.mats.mur; if (m && m.map && m.map.image) o.tex = m.map.image.width;
        return o;
      });
    } finally { J(function(){ window.fetch = window.__rmxdF; }); fin(); }
    egal(r.lus, 'immeubles.glb', 'Léger : un seul fichier, les immeubles');
    ok(/immeubles:pose/.test(r.etat) && /autos:coupé/.test(r.etat) && /arbres:coupé/.test(r.etat) && /mobilier:coupé/.test(r.etat), 'Léger : ' + r.etat);
    ok(!r.coins, 'Léger : pas de chaînages, de cheminées ni de cage d\'escalier');
    egal(r.ombres, 0, 'Léger : aucune ombre portée des modules (seul le corps plein)');
    ok(r.tex > 0 && r.tex <= 1024, 'Léger : images du modèle ramenées à 1024 (' + r.tex + ')');
  });
})();
