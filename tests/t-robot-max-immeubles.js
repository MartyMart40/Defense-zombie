'use strict';
/* Tests des dossiers 139 et 149 : vrais immeubles dans la rue du robot au maximum (js/87-robot-max-immeubles.js).
   Le reste (repli, tirages, rues, léger) est dans tests/t-robot-max-decor.js. */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __rmxi === "object" && typeof __rmxd === "object" && typeof __rmxr === "object" && typeof __style === "object" && typeof __styleHD === "object"') !== true) ignorer('Immeubles du robot au maximum absents (js/87)');
    if (lire('typeof __mech === "object" && typeof __rmxp === "object"') !== true) ignorer('Robot absent (js/39)');
    if (lire('typeof isTouch !== "undefined" && !isTouch') !== true) ignorer('Robot au maximum : ordi seulement');
    if (lire('__rmxi.RMXI_REGL.on') !== true) ignorer('Immeubles coupés (RMXI_REGL.on)');
  };
  const depart = 'function depart(rue){ __mech.mechStart(); if (rue > 1){ __mech.MECH.street = rue; S.wave = rue; __mech.MECH.route = null; __mech.mechStreet(false); } plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); __rmxp.rmxpChoisir('auto'); __style.styleSet('actuel'); visuals(1 / 30); });
  const pause = ms => new Promise(f => setTimeout(f, ms));
  const attendre = async (ms) => {
    const t0 = Date.now();
    while (Date.now() - t0 < ms){ if (J(function(){ visuals(1 / 30); return __rmxi.etat === 'pose'; }) === true) return true; await pause(150); }
    return false;
  };

  test('Immeubles du robot au maximum : maisons à Saint-Clou (toits cachés), façades en ville, fenêtres et climatiseurs accordés', async () => {
    exiger(); reset();
    J(function(){ __styleHD.styleHDCharger(); });
    { const t0 = Date.now(); while (Date.now() - t0 < 15000 && lire('__styleHD.HD.pret || __styleHD.HD.casse') !== true) await pause(100); }
    if (lire('__styleHD.HD.pret') !== true) ignorer('Haute définition pas prête');
    let a, b;
    try {
      J(new Function(depart + '; __rmxp.rmxpChoisir("complet"); __style.styleSet("ultra"); __mech.MECH.route = null; depart(1);'));
      if (!(await attendre(90000))) ignorer('Modèle des immeubles encore en chargement après 90 s');
      a = J(function(){
        var R = __rmxi.RMXI, toits = R.caches.filter(function(o){ return o.userData.fusion; });
        return { ville:R.ville, stats:JSON.parse(JSON.stringify(R.stats)), toits:toits.length, toitsDansMonde:toits.every(function(t){ return !t.visible && t.parent === world; }) };
      });
      J('__mech.MECH.street = 2; S.wave = 2; __mech.MECH.route = null; __mech.mechStreet(false);');
      if (!(await attendre(60000))) ignorer('Rue 2 pas posée');
      b = J(function(){
        var R = __rmxi.RMXI, o = { ville:R.ville, stats:JSON.parse(JSON.stringify(R.stats)) };
        o.boites = R.caches.filter(function(c){ return c.geometry && c.geometry.type === 'BoxGeometry'; });
        o.dansMonde = o.boites.every(function(c){ return c.parent === world && !c.visible && hitMeshes.indexOf(c) < 0; });
        o.nBoites = o.boites.length; delete o.boites;
        o.releve = __rmxr.rmxrBatiments().length; // les boîtes cachées sont toujours lues comme avant
        o.clim = !!R.clim || !__rmxr.RMXR.objets.length;
        o.fen = typeof TD !== 'object' || !TD.fen || R.fen === TD.fen;
        // Aucun module ne déborde sur la chaussée (le robot va de x = -9 à 9, bras compris jusqu'à 11,1)
        var min = 1e9, m = new THREE.Matrix4(), v = new THREE.Vector3();
        R.F.lots.forEach(function(L){ L.parts.forEach(function(p){ for (var i = 0; i < p.h.nVis; i++){ m.fromArray(p.h.mat.array, i * 16); v.setFromMatrixPosition(m); min = Math.min(min, Math.abs(v.x)); } }); });
        o.xMin = min;
        return o;
      });
    } finally { fin(); }
    egal(a.ville, 'village', 'Rue 1 : Saint-Clou');
    ok(a.stats.maisons > 6 && a.stats.immeubles <= 1 && a.toits > 0 && a.toitsDansMonde, 'Saint-Clou : maisons du modèle, toits d\'origine cachés ' + JSON.stringify([a.stats, a.toits]));
    egal(b.ville, 'ville', 'Rue 2 : Val-des-Cendres');
    ok(b.stats.immeubles > 10 && b.nBoites >= b.stats.immeubles && b.dansMonde, 'Boîtes d\'origine cachées, toujours dans la scène, aucune cible ' + JSON.stringify(b.stats));
    ok(b.releve >= b.nBoites - 1, 'Relevé des immeubles de js/87-robot-max-rue inchangé : ' + b.releve);
    ok(b.clim && b.fen, 'Climatiseurs posés dans les fenêtres, vitres de js/68 aplaties');
    ok(b.xMin > 13, 'Aucun module sur la chaussée (|x| le plus petit : ' + b.xMin.toFixed(2) + ')');
  });
})();
