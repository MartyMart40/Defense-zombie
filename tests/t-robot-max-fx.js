'use strict';
/* Tests du dossier 135 : robot au maximum, effets de combat (js/89-robot-max-fx.js, js/89-robot-max-fx2.js).
   Seulement avec styleRobotMax() ; rien ne reste en sortant ; aucun tirage dans Math.random, le jeu ne change pas. */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __robotMaxFx === "object" && typeof __robotMaxFx2 === "object" && typeof styleRobotMax === "function"') !== true) ignorer('Effets du robot au maximum absents (js/89-robot-max-fx.js)');
    if (lire('typeof __mech === "object" && typeof __mb === "object" && typeof __style === "object"') !== true) ignorer('Robot absent');
    if (lire('isTouch') === true) ignorer('Ultra : ordi seulement');
  };
  const depart = 'function depart(){ __mech.mechStart(); plan.queue = []; spawnT = 1e9; clearZombies(); __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9;'
    + ' ["walker","runner","brute","walker"].forEach(function(t, i){ spawnZombie(t); var z = zombies[zombies.length - 1]; z.g.position.set(-3 + i * 2, 0, -22 - i * 3); }); }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); visuals(1 / 30); __style.styleSet('actuel'); __robotMaxFx.RXX_REGL.on = true; });

  test('Robot au maximum, effets : éteints hors Ultra, allumés en Ultra (tirs, roquette, explosion, zombies), rien ne reste en sortant', () => {
    exiger(); reset();
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        var F = __robotMaxFx, F2 = __robotMaxFx2, o = {};
        var image = function(n){ for (var i = 0; i < n; i++) visuals(1 / 30); };
        __style.styleSet('ameliore'); depart(); __mech.MECH.mini = true; spin = 1; image(6);
        o.amel = { actif: F.RXX.actif, max: styleRobotMax(), lum: F.lumieres, b: F.bouffees, poses: F2.RX2.poses.length, tir: F.RXX.n.tir };
        __mech.MECH.mini = false; __mech.mechQuit(); visuals(1 / 30);
        __style.styleSet('ultra'); depart(); image(2);
        o.max = styleRobotMax(); o.actif = F.RXX.actif; o.lum = F.lumieres; o.poses = F2.RX2.poses.length;
        var t0 = F.RXX.n.tir, b0 = F.RXX.n.boum, q0 = F.RXX.n.roquette;
        __mech.MECH.mini = true; spin = 1; image(8); __mech.MECH.mini = false;
        o.tirs = F.RXX.n.tir - t0;
        __mech.MECH.rcd = 0; __mech.MECH.rch = 4; __mech.MECH.rocket = true; image(2); __mech.MECH.rocket = false; image(40);
        var mb = F.RXB.mb, g = mb.geometry;
        mb.onBeforeRender(renderer, scene, new THREE.PerspectiveCamera(), g); o.miroir = g.instanceCount;
        mb.onBeforeRender(renderer, scene, camera, g); o.vue = g.instanceCount;
        o.roq = F.RXX.n.roquette - q0; o.boum = F.RXX.n.boum - b0; o.b = F.bouffees; o.m = F.marques;
        __mech.mechQuit(); visuals(1 / 30);
        o.apres = { actif: F.RXX.actif, lum: F.lumieres, b: F.bouffees, m: F.marques, poses: F2.RX2.poses.length,
          mats: zInstRoot.children.filter(function(im){ return im.material && im.material.userData.rx2; }).length,
          corps: F2.RX2.corps.filter(function(c){ return !!c.parent; }).length,
          caches: ARM.rockets.filter(function(o){ return !o.m.children[0].visible || !o.m.children[1].visible; }).length };
        return o;
      } + ')();'));
    } finally { fin(); }
    ok(!r.amel.actif && !r.amel.max && r.amel.lum === 0 && r.amel.b === 0 && r.amel.poses === 0 && r.amel.tir === 0, 'Rien en Amélioré : ' + JSON.stringify(r.amel));
    ok(r.max && r.actif, 'Allumé en Ultra dans le robot');
    egal(r.lum, 3, 'Trois lumières ponctuelles mises dans la scène (nombre fixe)');
    ok(r.miroir === 0 && r.vue > 0, 'Particules dessinées pour la caméra du jeu, pas pour une autre caméra (miroir) : ' + r.vue + ', ' + r.miroir);
    ok(r.poses > 0, 'Zombies en matériaux physiques : ' + r.poses);
    ok(r.tirs > 0, 'Tirs du bras gauche vus : ' + r.tirs);
    ok(r.roq >= 1 && r.boum >= 1, 'Roquette et explosion vues : ' + r.roq + ', ' + r.boum);
    ok(r.b > 50 && r.m > 0, 'Bouffées et marques au sol : ' + r.b + ', ' + r.m);
    const a = r.apres;
    ok(!a.actif && a.lum === 0 && a.b === 0 && a.m === 0 && a.poses === 0 && a.mats === 0 && a.corps === 0 && a.caches === 0, 'Tout est rendu en quittant : ' + JSON.stringify(a));
  });

  test('Robot au maximum, effets : aucun tirage dans Math.random', () => {
    exiger(); reset();
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        var F = __robotMaxFx;
        var partie = function(on){
          F.RXX_REGL.on = on;
          return __t.graine(135, function(){
            var R1 = Math.random, n = 0; Math.random = function(){ var k = new Error().stack || ''; if (k.indexOf('89-robot-max') >= 0) n++; return R1(); };
            try {
              depart(); __mech.MECH.mini = true; spin = 1; __mech.MECH.rocket = true;
              for (var i = 0; i < 45; i++) visuals(1 / 30);
              __mech.MECH.mini = __mech.MECH.rocket = false;
              var pos = zombies.map(function(z){ return z.dead ? 'x' : z.g.position.x.toFixed(4) + ',' + z.g.position.z.toFixed(4) + ',' + Math.round(z.hp); }).join(' ');
              var res = { n: n, kills: __mech.MECH.kills, pos: pos, b: F.bouffees };
              __mech.mechQuit(); visuals(1 / 30);
              return res;
            } finally { Math.random = R1; }
          });
        };
        __style.styleSet('ultra');
        partie(true); // une partie pour rien : ce qui est créé une seule fois (matériaux, textures) est déjà fait
        return { avec: partie(true) };
      } + ')();'));
    } finally { fin(); }
    ok(r.avec.b > 0, 'Les effets ont tourné : ' + r.avec.b + ' bouffées');
    egal(r.avec.n, 0, 'Aucun tirage dans Math.random venu des fichiers 89 (piles d\'appel)');
    // Le reste de la partie n'est pas comparé ici : le jeu lui-même ne refait pas deux fois la même partie dans la page
    // (minuteries) ; l'égalité se vérifie au simulateur du robot (docs/robot.md).
  });
})();
