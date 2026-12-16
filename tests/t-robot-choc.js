'use strict';
/* Tests du dossier 145 (js/75-robot-choc.js) : le robot écrase et percute au prix de son blindage ; autos, caisses et barils cassent */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => { if (lire('typeof __rc === "object" && typeof __mech === "object" && typeof __mb === "object"') !== true) ignorer('Chocs du robot absents (js/75-robot-choc.js)'); };
  const fin = () => J(function(){ __rc.RC_REGL.on = true; if (MECH.on) mechQuit(); if (typeof __mechSave === 'object') __mechSave.mechSaveClear(); });
  // Dans le jeu : départ du robot sans zombies ni vagues, blindage connu ; pas(n) fait n images ; viser(x, y, z) tourne la vue
  const PREP = 'window.__rct = { prep:function(){ mechStart(); __mb.MB.waveT = 1e9; clearZombies(); plan.queue = []; spawnT = 1e9; S.bar = S.barMax = 1e6; this.pas(2); },'
    + ' pas:function(n){ for (var i = 0; i < n; i++){ spawnT = 1e9; plan.queue = [\'walker\']; __mb.MB.waveT = 1e9; visuals(1 / 30); } },'
    + ' viser:function(x, y, z){ var dx = x - MECH.x, dy = y - MECH_CAM.y, dz = z - MECH_CAM.z; yaw = Math.atan2(-dx, -dz); pitch = Math.atan2(dy, Math.hypot(dx, dz)); camera.position.set(MECH.x, MECH_CAM.y, MECH_CAM.z); camera.rotation.set(pitch, yaw, 0); camera.updateMatrixWorld(true); },'
    + ' auto:function(dz){ var a = __rc.RCH.autos.filter(function(x){ return !x.burnt; })[0]; a.g.position.set(MECH.x, 0, MECH_CAM.z - dz - world.position.z); a.g.rotation.set(0, 0, 0); a.pv = a.pvMax; a.etat = \'intacte\'; a.g.scale.y = a.sy; a.carcassePayee = false; a.px.userData.vivant = true; if (hitMeshes.indexOf(a.px) < 0) hitMeshes.push(a.px); __rc.rcBoites(); return a; } };';

  test('Robot choc : un zombie devant un robot qui avance est écrasé, le blindage baisse du montant prévu', () => {
    exiger(); reset(); J(PREP);
    const r = J(function(){
      var T = __rct; T.prep();
      var z = spawnZombie('walker'); z.g.position.set(MECH.x, 0, MECH_CAM.z - 4.6); z.st = 'attack'; z.stopZ = z.g.position.z; z.atkT = 99;
      var b0 = S.bar, k0 = MECH.kills, n0 = __rc.RCH.stats.ecrases, attendu = __rc.RC_REGL.coutZombie * z.dmg;
      MECH.mv.f = 1; T.pas(12); MECH.mv.f = 0;
      var o = { mort: z.dead, perte: b0 - S.bar, attendu: attendu, tues: MECH.kills - k0, n: __rc.RCH.stats.ecrases - n0 };
      // Un costaud encaisse le premier pas
      var c = spawnZombie('brute'); c.g.position.set(MECH.x, 0, MECH_CAM.z - 4.6); c.st = 'attack'; c.stopZ = c.g.position.z; c.atkT = 99;
      var hp = c.hp; __rc.rcEcrase(c);
      o.costaudVivant = !c.dead; o.costaudPart = (hp - c.hp) / c.maxHp;
      mechQuit(); return o;
    });
    fin();
    ok(r.mort, 'Le marcheur est écrasé');
    egal(r.n, 1, 'Un écrasement compté'); egal(r.tues, 1, 'Compté comme un zombie abattu');
    ok(Math.abs(r.perte - r.attendu) < .01 * r.attendu + .01, 'Blindage perdu : ' + r.perte.toFixed(1) + ' (attendu ' + r.attendu.toFixed(1) + ')');
    ok(r.costaudVivant && r.costaudPart > .4 && r.costaudPart < .7, 'Le costaud encaisse un pas (' + Math.round(r.costaudPart * 100) + ' % de sa vie)');
  });

  test('Robot choc : à l’arrêt, rien n’est écrasé ; un monstre à parade est percuté, jamais écrasé', () => {
    exiger(); reset(); J(PREP);
    const r = J(function(){
      var T = __rct; T.prep(); MECH.street = 4; mechStreet(false); clearZombies(); plan.queue = []; S.bar = S.barMax = 1e6; T.pas(2);
      var z = spawnZombie('walker'); z.g.position.set(MECH.x, 0, MECH_CAM.z - 4); z.st = 'attack'; z.stopZ = z.g.position.z; z.atkT = 99;
      var c0 = __rc.RCH.stats.cout; T.pas(20);
      var o = { arretVivant: !z.dead, arretCout: __rc.RCH.stats.cout - c0 };
      z.hp = 0; kill(z); T.pas(1);
      var b = spawnZombie('mortier'); b.g.position.set(MECH.x, 0, MECH_CAM.z - 3); b.mr = 'plante'; b.mrT = 0; b.mrX = MECH.x; b.mrCd = 1e9; // Mortier vivant enraciné : il ne bouge pas
      var mr = b.mr, hp = b.hp, b0 = S.bar, d0 = MECH.dist, l0 = __rc.RCH.stats.lourds;
      MECH.mv.f = 1; for (var i = 0; i < 3; i++){ if (!b.dead) b.g.position.set(MECH.x, 0, MECH_CAM.z - 3); T.pas(1); }  // il s'écarte seul en approchant : on le remet devant
      o.lourds = __rc.RCH.stats.lourds - l0; o.belierVivant = !b.dead; o.part = (hp - b.hp) / b.maxHp; o.perte = b0 - S.bar; o.attendu = __rc.RC_REGL.lourd.cout * b.dmg;
      o.recule = MECH.dist < d0 + .01; o.bloque = __rc.RCH.bloqueT > 0; o.mrPareil = b.mr === mr || b.mr == null;
      MECH.mv.f = 0; mechQuit(); return o;
    });
    fin();
    ok(r.arretVivant, 'À l’arrêt, le zombie devant n’est pas écrasé'); egal(r.arretCout, 0, 'À l’arrêt, aucun blindage perdu par un choc');
    egal(r.lourds, 1, 'Le Mortier vivant est percuté une fois'); ok(r.belierVivant, 'Le Mortier vivant n’est pas écrasé');
    ok(r.part > 0 && r.part <= .16, 'Dégât modeste au Mortier vivant (' + (r.part * 100).toFixed(1) + ' % de sa vie)');
    ok(r.perte >= r.attendu * .99, 'Le choc coûte cher : ' + Math.round(r.perte) + ' (au moins ' + Math.round(r.attendu) + ')');
    ok(r.recule && r.bloque, 'Le robot recule et reste bloqué un instant'); ok(r.mrPareil, 'L’état du Mortier vivant n’est pas touché');
  });

  test('Robot choc : un baril percuté explose (mêmes dégâts que sur le toit) et blesse le robot ; une caisse casse sans coût', () => {
    exiger(); reset(); J(PREP);
    const r = J(function(){
      var T = __rct; T.prep();
      var b = __rc.RCH.barils.filter(function(x){ return x.live; })[0], wz = world.position.z;
      b.lx = MECH.x; b.lz = MECH_CAM.z - 2.6 - wz; b.g.position.set(b.lx, 0, b.lz); __rc.rcBoites();
      var z = spawnZombie('walker'); z.g.position.set(MECH.x + 3.2, 0, MECH_CAM.z - 4); z.atkT = 99; z.st = 'attack'; z.stopZ = z.g.position.z;
      var n0 = __rc.RCH.stats.barils, b0 = S.bar, appel = 0, _rb = rueBarrelBlow;
      rueBarrelBlow = function(){ appel++; return _rb.apply(this, arguments); };
      MECH.mv.f = 1; T.pas(6); MECH.mv.f = 0;
      rueBarrelBlow = _rb;
      var o = { saute: !b.live, n: __rc.RCH.stats.barils - n0, appel: appel, perte: b0 - S.bar, zombie: z.dead, cible: hitMeshes.indexOf(b.body) };
      // Caisse sous le pied : aucun blindage perdu
      var c = __rc.RCH.caisses.filter(function(x){ return x.live; })[0]; wz = world.position.z;
      c.lx = MECH.x; c.ly = 0; c.lz = MECH_CAM.z - 2 - wz; c.g.position.set(c.lx, 0, c.lz); __rc.rcBoites();
      var c0 = __rc.RCH.stats.cout; MECH.mv.f = 1; T.pas(4); MECH.mv.f = 0;
      o.caisse = !c.live; o.caisseCout = __rc.RCH.stats.cout - c0;
      mechQuit(); return o;
    });
    fin();
    ok(r.saute && r.n === 1, 'Le baril explose'); egal(r.appel, 1, 'Par rueBarrelBlow (js/23-rue.js)');
    ok(r.zombie, 'Le marcheur à côté est tué par l’explosion'); ok(r.perte > 0, 'Le robot est blessé (' + Math.round(r.perte) + ')');
    egal(r.cible, -1, 'Le baril n’est plus une cible');
    ok(r.caisse, 'La caisse casse sous le pied'); egal(r.caisseCout, 0, 'Sans coût');
  });

  test('Robot choc : marcher sur une auto l’écrase et coûte du blindage ; une carcasse presque rien', () => {
    exiger(); reset(); J(PREP);
    const r = J(function(){
      var T = __rct; T.prep();
      var a = T.auto(2.5), b0 = S.bar;
      MECH.mv.f = 1; T.pas(3); MECH.mv.f = 0;
      var o = { etat: a.etat, perte: b0 - S.bar, attendu: __rc.RC_REGL.auto.cout * S.barMax, plat: a.g.scale.y < .5 };
      var b1 = S.bar; MECH.mv.f = 1; T.pas(15); MECH.mv.f = 0; o.carcasse = b1 - S.bar;
      mechQuit(); return o;
    });
    fin();
    egal(r.etat, 'ecrasee', 'Auto écrasée'); ok(r.plat, 'Carcasse aplatie');
    ok(Math.abs(r.perte - r.attendu) < 1, 'Coût : ' + Math.round(r.perte) + ' (attendu ' + Math.round(r.attendu) + ')');
    ok(r.carcasse <= __coutCarcasse(), 'Repasser sur la carcasse ne coûte presque rien (' + Math.round(r.carcasse) + ')');
  });
  function __coutCarcasse(){ return J('__rc.RC_REGL.auto.coutCarcasse * 1e6 + 1'); }

  test('Robot choc : une auto perd ses points de vie sous chaque arme du robot, la roquette la détruit d’un coup', () => {
    exiger(); reset(); J(PREP);
    const r = J(function(){
      var T = __rct, o = {}; T.prep();
      ['minigun', 'flamer', 'laser', 'rocket', 'gl', 'arc', 'railgun'].forEach(function(id){
        P.mech.own[id] = true; var W = MECH_W[id]; P.mech[W.side] = id; mechArms(); clearZombies(); MECH.rch = 99; MECH.rcd = 0; MECH.heat = 0; MECH.hot = 0;
        var a = T.auto(id === 'flamer' ? 12 : 22), n = 0;
        for (var i = 0; i < 20; i++){
          T.viser(a.g.position.x, .8, a.g.position.z + world.position.z);
          if (W.side === 'L'){ MECH.mini = true; spin = 1; } else MECH.rocket = i === 0;
          T.pas(1); n++;
          if (a.etat === 'detruite') break;
        }
        MECH.mini = MECH.rocket = false; T.pas(30);
        o[id] = { part: 1 - Math.max(0, a.pv) / a.pvMax, etat: a.etat };
      });
      P.mech.L = 'minigun'; P.mech.R = 'rocket'; mechArms();
      mechQuit(); return o;
    });
    fin();
    Object.keys(r).forEach(id => ok(r[id].part > 0, id + ' : l’auto perd des points de vie (' + Math.round(r[id].part * 100) + ' %)'));
    egal(r.rocket.etat, 'detruite', 'Une roquette détruit l’auto');
    ok(r.minigun.part < .5, 'Le minigun met plusieurs secondes (20 images : ' + Math.round(r.minigun.part * 100) + ' %)');
  });

  test('Robot choc : un zombie devant une auto reste touché ; une auto ne cache pas un zombie', () => {
    exiger(); reset(); J(PREP);
    const r = J(function(){
      var T = __rct, o = {}; T.prep(); S.cur = 'arc';
      var a = T.auto(30), cz = a.g.position.z + world.position.z;
      var z = spawnZombie('walker'); z.g.position.set(MECH.x, 0, cz + 3); z.st = 'attack'; z.atkT = 99; z.stopZ = z.g.position.z; z.hp = z.maxHp = 1e9; z.g.updateMatrixWorld(true); zFrame++;
      T.viser(MECH.x, 1.1, cz + 3); var h = z.hp, pv = a.pv; fire();
      o.devantTouche = z.hp < h; o.autoIntacte = a.pv === pv;
      // Zombie derrière l'auto : la balle abîme l'auto et le touche quand même
      z.g.position.set(MECH.x, 0, cz - 6); z.stopZ = z.g.position.z; z.g.updateMatrixWorld(true); zFrame++;
      T.viser(MECH.x, 1.05, cz - 6); h = z.hp; pv = a.pv; fire();
      o.derriereTouche = z.hp < h; o.autoTouchee = a.pv < pv;
      mechQuit(); return o;
    });
    fin();
    ok(r.devantTouche && r.autoIntacte, 'Le zombie devant l’auto prend le tir, l’auto rien');
    ok(r.derriereTouche && r.autoTouchee, 'Derrière l’auto : l’auto est abîmée et le zombie touché quand même');
  });

  test('Robot choc : interrupteur coupé, le jeu d’avant ; rien hors du robot', () => {
    exiger(); reset(); J(PREP);
    const r = J(function(){
      var T = __rct, o = {}; __rc.RC_REGL.on = false; T.prep();
      var z = spawnZombie('walker'); z.g.position.set(MECH.x, 0, MECH_CAM.z - 4.6); z.st = 'attack'; z.stopZ = z.g.position.z; z.atkT = 99;
      MECH.mv.f = 1; T.pas(12); MECH.mv.f = 0;
      o.vivant = !z.dead; o.cibles = hitMeshes.filter(function(m){ return m.userData.rcObj; }).length; o.ecrases = __rc.RCH.stats.ecrases;
      __rc.RC_REGL.on = true; mechQuit();
      // Toit
      startLocation(0); visuals(1 / 30);
      o.toitCibles = hitMeshes.filter(function(m){ return m.userData.rcObj; }).length; o.toitRacine = __rc.rcRoot.visible; o.toitMonde = __rc.RCH.monde;
      return o;
    });
    fin();
    ok(r.vivant, 'Coupé : le zombie n’est pas écrasé'); egal(r.cibles, 0, 'Coupé : aucune cible de décor');
    egal(r.toitCibles, 0, 'Toit : aucune cible du robot'); egal(r.toitRacine, false, 'Toit : rien du robot affiché'); egal(r.toitMonde, null, 'Toit : rien de gardé');
  });
})();
