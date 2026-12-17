'use strict';
/* Tests du dossier 139 : vrais immeubles dans la rue du robot au maximum (js/87-robot-max-immeubles.js) */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __rmxi === "object" && typeof __rmxr === "object" && typeof __style === "object" && typeof __style.styleRobotMax === "function"') !== true) ignorer('Immeubles du robot au maximum absents (js/87)');
    if (lire('typeof __mech === "object"') !== true) ignorer('Robot absent (js/39)');
    if (lire('typeof isTouch !== "undefined" && !isTouch') !== true) ignorer('Robot au maximum : ordi seulement');
  };
  const depart = 'function depart(){ __mech.mechStart(); plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); __style.styleSet('actuel'); visuals(1 / 30); });
  const attendre = async (expr, ms) => { const t0 = Date.now(); while (Date.now() - t0 < ms && lire(expr) !== true) await new Promise(r => setTimeout(r, 100)); return lire(expr) === true; };

  // Le modèle (lib/three-gltf.js et modeles/immeubles.glb) arrive plus tard : un test pour le charger
  test('Immeubles du robot au maximum : le modèle se charge', async () => {
    exiger();
    J(function(){ __style.styleSet('ultra'); __styleHD.styleHDCharger(); __rmxi.rmxiCharger(); });
    // Machine chargée : le fichier de 4 Mo peut prendre plus de 12 s ; le test est alors ignoré (et les suivants aussi)
    await attendre('(__styleHD.HD.pret || __styleHD.HD.casse) && (__rmxi.RMXI.etat === "pret" || __rmxi.RMXI.etat === "casse")', 12000);
    J(function(){ __style.styleSet('actuel'); });
    if (lire('__styleHD.HD.pret') !== true) ignorer('Haute définition pas prête (lib/three-hd.js)');
    if (lire('__rmxi.RMXI.etat') === 'charge') ignorer('Modèle des immeubles encore en chargement après 12 s');
    egal(lire('__rmxi.RMXI.etat'), 'pret', 'modeles/immeubles.glb chargé et analysé');
    ok(lire('Object.keys(__rmxi.RMXI.tpl).length') >= 18, 'Les 18 modules : ' + lire('Object.keys(__rmxi.RMXI.tpl).join(" ")'));
  });
  const pret = () => { exiger(); if (lire('__rmxi.RMXI_REGL.on') !== true) ignorer('Immeubles coupés (RMXI_REGL.on)'); if (lire('__styleHD.HD.pret === true && __rmxi.RMXI.etat === "pret"') !== true) ignorer('Haute définition ou modèle pas prêts'); };

  test('Immeubles du robot au maximum : seulement en maximum, maisons et immeubles, aucun tirage, rien n\'est une cible', () => {
    pret(); reset();
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        var o = {}, k;
        var cachees = function(){ var n = 0; world.children.forEach(function(c){ if (c.isMesh && c.geometry && c.geometry.type === 'BoxGeometry' && !c.visible && __rmxi.RMXI.caches.indexOf(c) >= 0) n++; }); return n; };
        // Amélioré dans le robot : rien
        __style.styleSet('ameliore'); __mech.MECH.route = null; depart();
        for (k = 0; k < 2; k++) visuals(1 / 4);
        o.amObj = __rmxi.RMXI.objets.length; o.amCaches = __rmxi.RMXI.caches.length;
        __mech.mechQuit();
        // Ultra dans le robot, rue 1 (Saint-Clou : maisons), puis rue 2 (Val-des-Cendres : immeubles)
        __style.styleSet('ultra'); __mech.MECH.route = null; depart();
        for (k = 0; k < 3; k++) visuals(1 / 4);
        o.maisons = JSON.parse(JSON.stringify(__rmxi.RMXI.stats)); o.toits = __rmxi.RMXI.toits.length;
        o.toitsCaches = __rmxi.RMXI.toits.every(function(t){ return !t.visible && t.parent === world; });
        __mech.MECH.street++; S.wave = __mech.MECH.street; __mech.MECH.route = null; __mech.mechStreet(false);
        for (k = 0; k < 3; k++) visuals(1 / 4);
        o.ville = __rmxi.RMXI.ville; o.stats = JSON.parse(JSON.stringify(__rmxi.RMXI.stats));
        // Refait de zéro en comptant les tirages dans Math.random
        __rmxi.rmxiRetirer(false);
        var mr = Math.random, n = 0;
        Math.random = function(){ n++; return mr(); };
        try { __rmxi.rmxiMaj(); __style.styleRendu(); } finally { Math.random = mr; }
        o.tirages = n;
        o.obj = __rmxi.RMXI.objets.length; o.nCaches = __rmxi.RMXI.caches.length; o.cachees = cachees();
        o.dansMonde = __rmxi.RMXI.caches.every(function(c){ return c.parent === world; });
        o.pasCibles = __rmxi.RMXI.caches.every(function(c){ return hitMeshes.indexOf(c) < 0; }) && __rmxi.RMXI.objets.every(function(c){ return hitMeshes.indexOf(c) < 0; });
        o.keep = __rmxi.RMXI.objets.every(function(c){ return c.material.userData.keep === true; });
        o.vitrine = __rmxr.RMXR_REGL.vitrine;
        o.clim = !!__rmxi.RMXI.clim || !__rmxr.RMXR.objets.length;
        o.releve = __rmxr.rmxrBatiments().length; // les boîtes cachées sont toujours lues comme avant
        return o;
      } + ')();'));
    } finally { fin(); }
    ok(r.amObj === 0 && r.amCaches === 0, 'Robot en Amélioré : aucun immeuble du modèle');
    ok(r.maisons.maisons > 6 && r.maisons.immeubles <= 1 && r.toits > 0 && r.toitsCaches, 'Saint-Clou : maisons du modèle, toits d\'origine cachés ' + JSON.stringify([r.maisons, r.toits]));
    egal(r.ville, 'ville', 'Rue 2 : Val-des-Cendres');
    ok(r.stats.immeubles > 10 && r.stats.maillages > 20 && r.stats.maillages < 90, 'Immeubles assemblés en instances : ' + JSON.stringify(r.stats));
    egal(r.tirages, 0, 'Aucun tirage dans Math.random');
    ok(r.obj > 20 && r.nCaches === r.cachees && r.nCaches > 10, 'Boîtes d\'origine cachées : ' + r.cachees + ' sur ' + r.nCaches);
    ok(r.dansMonde && r.pasCibles, 'Boîtes toujours dans la scène, rien n\'est une cible');
    ok(r.keep, 'Matériaux marqués userData.keep (les styles n\'y touchent pas)');
    ok(r.releve >= r.nCaches - 1, 'Relevé des immeubles inchangé : ' + r.releve);
    egal(r.vitrine, 0, 'Vitrines de js/87-robot-max-rue.js coupées tant que les immeubles sont là');
    ok(r.clim, 'Climatiseurs posés dans les fenêtres');
  });

  test('Immeubles du robot au maximum : refaits à chaque rue, tout retiré en changeant de style ou en quittant', () => {
    pret(); reset();
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        var o = {}, k;
        __style.styleSet('ultra'); __mech.MECH.route = null; depart();
        __mech.MECH.street++; S.wave = __mech.MECH.street; __mech.MECH.route = null; __mech.mechStreet(false);
        for (k = 0; k < 3; k++) visuals(1 / 4);
        var vieux = __rmxi.RMXI.objets[0]; o.avant = __rmxi.RMXI.objets.length;
        __mech.MECH.street++; S.wave = __mech.MECH.street; __mech.MECH.route = null; __mech.mechStreet(false);
        for (k = 0; k < 3; k++) visuals(1 / 4);
        o.neuf = __rmxi.RMXI.objets.length > 0 && !!vieux && __rmxi.RMXI.objets[0] !== vieux && !vieux.parent;
        o.villeNeuve = __rmxi.RMXI.ville;
        // Style changé dans le robot (Amélioré) : tout est retiré, les boîtes remontrées
        var boites = __rmxi.RMXI.caches.slice();
        __style.styleSet('ameliore');
        for (k = 0; k < 2; k++) visuals(1 / 4);
        o.apresStyle = { obj:__rmxi.RMXI.objets.length, caches:__rmxi.RMXI.caches.length, visibles:boites.length > 0 && boites.every(function(c){ return c.visible; }), vitrine:__rmxr.RMXR_REGL.vitrine, gpu:__rmxi.RMXI.gpu };
        // On revient en Ultra, puis on quitte le robot : tout est retiré
        __style.styleSet('ultra');
        for (k = 0; k < 3; k++) visuals(1 / 4);
        o.retour = __rmxi.RMXI.objets.length;
        __mech.mechQuit();
        for (k = 0; k < 2; k++) visuals(1 / 4);
        o.apres = { obj:__rmxi.RMXI.objets.length, caches:__rmxi.RMXI.caches.length, toits:__rmxi.RMXI.toits.length, vitrine:__rmxr.RMXR_REGL.vitrine, fen:__rmxi.RMXI.fen, monde:__rmxi.RMXI.monde };
        return o;
      } + ')();'));
    } finally { fin(); }
    ok(r.avant > 20 && r.neuf, 'Nouvelle rue : immeubles refaits, les anciens retirés (' + r.villeNeuve + ')');
    ok(r.apresStyle.obj === 0 && r.apresStyle.caches === 0 && r.apresStyle.visibles && r.apresStyle.vitrine > 0 && !r.apresStyle.gpu, 'Style changé : tout retiré, boîtes remontrées, vitrines remises ' + JSON.stringify(r.apresStyle));
    ok(r.retour > 20, 'De retour en Ultra : immeubles reposés (' + r.retour + ')');
    ok(r.apres.obj === 0 && r.apres.caches === 0 && r.apres.toits === 0 && r.apres.vitrine > 0 && r.apres.fen === null && r.apres.monde === null, 'Tout est retiré en quittant le robot ' + JSON.stringify(r.apres));
  });
})();
