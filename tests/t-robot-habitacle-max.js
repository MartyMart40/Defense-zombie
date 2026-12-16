'use strict';
/* Tests du dossier 134 : habitacle, mains gantées et bras du robot au maximum (js/88-robot-habitacle-max.js, js/88-robot-mains-max.js) */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __habitacleMax === "object" && typeof __mainsMax === "object"') !== true) ignorer('Habitacle au maximum absent (js/88)');
    if (lire('typeof __style === "object" && typeof __style.styleRobotMax === "function" && typeof __mech === "object" && typeof __habitacle === "object"') !== true) ignorer('Style ou robot absent');
    if (lire('typeof isTouch !== "undefined" && isTouch') === true) ignorer('Écran tactile : le maximum est réservé à l\'ordi');
  };
  const depart = 'function depart(){ __mech.mechStart(); plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); for (var i = 0; i < 2; i++) visuals(1 / 30); __style.styleSet('actuel'); });

  test('Robot au maximum : habitacle et mains gantées seulement avec styleRobotMax, sans hasard, tout rendu en quittant', () => {
    exiger(); reset();
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        var o = {}, HM = __habitacleMax.HM, H = __habitacle;
        var compte = function(){ var n = 0; vmScene.traverse(function(){ n++; }); return n; };
        // Amélioré : rien ne s'allume
        __style.styleSet('ameliore'); depart();
        for (var i = 0; i < 3; i++) visuals(1 / 30);
        o.ameliore = HM.pret; o.n0 = compte(); o.vieux0 = H.hbMD.piv.children[0].visible;
        __mech.mechQuit(); visuals(1 / 30);
        // Ultra : tout s'allume (aucun tirage dans Math.random pendant la création)
        __style.styleSet('ultra'); depart();
        visuals(1 / 30);
        // recréé à part : aucun tirage dans Math.random pendant la création
        __habitacleMax.hmLiberer();
        var R = Math.random, tirs = 0; Math.random = function(){ tirs++; return R(); };
        try { __habitacleMax.hmCreer(); } finally { Math.random = R; }
        visuals(1 / 30);
        o.tirs = tirs;
        o.max = __style.styleRobotMax(); o.pret = HM.pret;
        o.mains = HM.mains ? HM.mains.length : 0;
        o.doigts = HM.mains ? HM.mains[0].doigts.map(function(d){ return d.length; }).join(',') : '';
        o.pouce = HM.mains ? HM.mains[0].pouce.length : 0;
        o.vieuxCache = H.hbMD.piv.children[0].visible === false && H.hbHaut.visible === false;
        o.lum = HM.lum.length;
        o.plus = compte() - o.n0;
        o.mats = HM.mats.every(function(m){ return m.isMeshStandardMaterial || m.isMeshBasicMaterial || m.isSpriteMaterial; });
        // Quitter : tout revient, rien ne reste
        __mech.mechQuit(); visuals(1 / 30);
        o.apres = HM.pret; o.n1 = compte(); o.vieux1 = H.hbMD.piv.children[0].visible; o.haut = H.hbHaut.visible;
        o.matOrig = H.hbMD.piv.children[0].material === vmMat;
        return o;
      } + ')();'));
    } finally { fin(); }
    egal(r.ameliore, false, 'Style Amélioré : rien du maximum');
    ok(r.max && r.pret, 'Ultra dans le robot : maximum allumé');
    egal(r.mains, 2, 'Deux mains gantées');
    egal(r.doigts, '3,3,3,3', 'Quatre doigts à trois phalanges');
    egal(r.pouce, 3, 'Pouce en trois morceaux');
    ok(r.vieuxCache, 'Pièces d\'origine cachées pendant le maximum');
    ok(r.lum >= 4 && r.plus > 100, 'Lumières et pièces ajoutées : ' + r.lum + ' lumières, ' + r.plus + ' objets');
    ok(r.mats, 'Matériaux physiques');
    egal(r.tirs, 0, 'Aucun tirage dans Math.random à la création');
    egal(r.apres, false, 'Maximum éteint en quittant');
    egal(r.n1, r.n0, 'Plus rien de neuf dans la scène de l\'habitacle');
    ok(r.vieux1 && r.matOrig, 'Pièces d\'origine revenues avec leur matériau');
  });
})();
