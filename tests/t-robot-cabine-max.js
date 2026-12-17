'use strict';
/* Tests du dossier 151 : cabine fermée du robot au maximum, pièces fixes fusionnées (js/88-robot-cabine-max.js) */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __cabine === "object" && typeof __habitacleMax === "object" && typeof __cadrage === "object"') !== true) ignorer('Cabine du maximum absente (js/88-robot-cabine-max.js)');
    if (lire('typeof __style === "object" && typeof __style.styleRobotMax === "function" && typeof __mech === "object" && typeof __habitacle === "object"') !== true) ignorer('Style ou robot absent');
    if (lire('typeof isTouch !== "undefined" && isTouch') === true) ignorer('Écran tactile : le maximum est réservé à l\'ordi');
  };
  const depart = 'function depart(){ __mech.mechStart(); plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){
    if (__mech.MECH.on) __mech.mechQuit(); for (var i = 0; i < 2; i++) visuals(1 / 30);
    if (typeof __rmxp === 'object' && window.__cabPref) __rmxp.rmxpChoisir(window.__cabPref);
    __habitacle.vue('milieu'); __style.styleSet('actuel');
  });
  const F = fn => new Function(depart + '; return (' + fn + ')();');

  test('Robot au maximum : cabine fermée seulement avec styleRobotMax, sans hasard, tout rendu en quittant', () => {
    exiger(); reset();
    let r;
    try {
      r = J(F(function(){
        var o = {}, CAB = __cabine.CAB, HM = __habitacleMax.HM;
        var compte = function(){ var n = 0; vmScene.traverse(function(){ n++; }); return n; };
        window.__cabPref = typeof __rmxp === 'object' ? __rmxp.RMXP.pref : null;
        if (typeof __rmxp === 'object') __rmxp.rmxpChoisir('complet');
        __habitacle.vue('complet');
        // Amélioré : pas de cabine
        __style.styleSet('ameliore'); depart();
        for (var i = 0; i < 3; i++) visuals(1 / 30);
        o.ameliore = !!CAB.g; o.n0 = compte();
        __mech.mechQuit(); visuals(1 / 30);
        // Ultra : la cabine est là, créée sans tirage dans Math.random
        __style.styleSet('ultra'); depart();
        visuals(1 / 30);
        var spr = AMB.base && AMB.base.spr, Wt = WEATHERS[AMB.weather] || {}, sc0 = spr ? spr.sc * (Wt.sunSize || 1) : 0;
        __habitacleMax.hmLiberer();
        var R = Math.random, tirs = 0; Math.random = function(){ tirs++; return R(); };
        try { __habitacleMax.hmCreer(); __cadrage.HMCS.cle = ''; __cadrage.hmCadrage(); __cabine.cabEcrans(); } finally { Math.random = R; }
        for (i = 0; i < 3; i++) visuals(1 / 30);
        o.tirs = tirs;
        o.cab = !!CAB.g && CAB.g.visible && CAB.g.parent === hbRoot;
        o.vieuxCadre = HM.haut.visible === false && HM.montants.every(function(m){ return !m.visible; }) && HM.vitre.visible === false;
        o.fusion = 0; vmScene.traverse(function(x){ if (x.userData.cabFusion) o.fusion++; });
        o.soleil = spr ? spr.o.scale.x < sc0 * .8 : true;
        o.label = __habitacle.vue('complet') === 'complet' && /cabine/.test(document.getElementById('mkVue') ? document.getElementById('mkVue').textContent : 'cabine');
        // Niveaux intermédiaire et dégagé : plus de cabine, l'ancien cadre revient selon le niveau
        __habitacle.vue('milieu'); visuals(1 / 30);
        o.milieu = CAB.g ? CAB.g.visible : false; o.milieuMontants = HM.montants.some(function(m){ return m.visible; });
        __habitacle.vue('complet'); visuals(1 / 30);
        // Sortir du maximum en restant dans le robot (style Amélioré) : halo du soleil remis
        __style.styleSet('ameliore'); visuals(1 / 30);
        o.soleilRemis = spr && spr === AMB.base.spr ? Math.abs(spr.o.scale.x - sc0) < 1e-6 : true;
        o.cabAmeliore = !!CAB.g;
        __style.styleSet('ultra'); visuals(1 / 30);
        // Quitter : tout revient, rien ne reste
        __mech.mechQuit(); visuals(1 / 30);
        o.apres = !!CAB.g || CAB.mats.length > 0 || CAB.texs.length > 0; o.n1 = compte();
        return o;
      }));
    } finally { fin(); }
    egal(r.ameliore, false, 'Style Amélioré : pas de cabine');
    ok(r.cab, 'Ultra dans le robot, vue complète : cabine fermée');
    ok(r.vieuxCadre, 'Ancien plafond, montants et vitre cachés dans la cabine');
    ok(r.fusion > 10, 'Pièces fixes fusionnées : ' + r.fusion + ' objets');
    egal(r.tirs, 0, 'Aucun tirage dans Math.random à la création');
    ok(r.soleil, 'Halo du soleil plus petit au maximum');
    egal(r.milieu, false, 'Vue intermédiaire : pas de cabine');
    ok(r.milieuMontants, 'Vue intermédiaire : l\'ancien cadre revient');
    egal(r.apres, false, 'Cabine libérée en quittant');
    egal(r.n1, r.n0, 'Plus rien de neuf dans la scène de l\'habitacle');
    ok(r.soleilRemis, 'Halo du soleil remis en sortant du maximum');
    egal(r.cabAmeliore, false, 'Style Amélioré dans le robot : cabine libérée');
  });

  test('Robot au maximum : cabine qui laisse voir dehors (part couverte, tiers central, armes par les vitres de côté) pour trois formats', () => {
    exiger(); reset();
    if (lire('typeof __cadrage.mesure === "function" && typeof __cadrage.dansCentre === "function"') !== true) ignorer('Mesure du cadrage absente');
    let r;
    try {
      r = J(F(function(){
        var o = { fautes:[], parts:[] }, a0 = vmCam.aspect, f0, C = __cadrage, B = {};
        window.__cabPref = typeof __rmxp === 'object' ? __rmxp.RMXP.pref : null;
        __style.styleSet('ultra'); __habitacle.vue('complet'); depart();
        for (var i = 0; i < 6; i++) visuals(1 / 30);
        f0 = vmCam.fov;
        [16 / 9, 20 / 9, 9 / 20].forEach(function(a){
          var pose = function(){ vmCam.aspect = a; vmCam.fov = a < 1 ? 78 : 55; vmCam.updateProjectionMatrix(); };
          pose(); visuals(1 / 30); pose(); visuals(1 / 30); pose();
          var nom = a.toFixed(2);
          var dans = C.dansCentre(); if (dans.length) o.fautes.push(nom + ' : centre pris par ' + dans.slice(0, 3).join(' ; '));
          hbRoot.rotation.x = C.HMC.repos; hbRoot.position.y = 0; vmScene.updateMatrixWorld(true);
          var m = C.mesure(160, true), t = C.mesure(160);
          o.parts.push(nom + ' cabine ' + m.total + ' %, avec les armes ' + t.total + ' %, tiers central ' + m.tiers + ' %');
          if (m.tiers > 10) o.fautes.push(nom + ' : tiers central couvert à ' + m.tiers + ' %');
          if (m.total > 36 || m.total < (a < 1 ? 12 : 22)) o.fautes.push(nom + ' : part couverte ' + m.total + ' %');
          // armes : dehors, à côté des montants (jamais derrière)
          var Fm = __cabine.CAB_REGL.formes[hbForme()];
          ['L', 'R'].forEach(function(sd){
            var g = mechArmsG[__mech.mW(sd)]; if (!g) return;
            C.hmProj([g], B); if (!B.n) return;
            var s = sd === 'R' ? 1 : -1, xin = s > 0 ? B.x0 : -B.x1, y = Math.min(B.y1, 1);
            var k = (y - Fm.pb[1]) / (Fm.ph[1] - Fm.pb[1]), xm = Fm.pb[0] + (Fm.ph[0] - Fm.pb[0]) * k;
            if (xin < xm - .01) o.fautes.push(nom + ' : arme ' + sd + ' derrière le montant (' + xin.toFixed(2) + ' < ' + xm.toFixed(2) + ')');
            if (B.y1 < -.75) o.fautes.push(nom + ' : arme ' + sd + ' trop basse (' + B.y1.toFixed(2) + ')');
          });
        });
        vmCam.aspect = a0; vmCam.fov = f0; vmCam.updateProjectionMatrix();
        return o;
      }));
    } finally { fin(); }
    egal(r.fautes.length, 0, 'Cabine : ' + r.fautes.slice(0, 4).join(' | ') + ' (' + r.parts.join(' ; ') + ')');
  });

  // Les mains gantées du modèle (modeles/main-gantee.glb) demandent près d'une minute d'analyse en rendu logiciel : on compte
  // ici sans les mains (en code, ce n'est qu'un repli) ; les mains du modèle ajoutent environ 6 appels (mesuré sur les captures)
  test('Robot au maximum : appels de dessin de l\'habitacle et de la cabine sans les mains (léger sous 54, complet sous 114), refait au changement de niveau', () => {
    exiger();
    if (lire('typeof __rmxp === "object"') !== true) ignorer('Niveaux de puissance absents');
    reset();
    let r;
    try {
      r = J(F(function(){
        var o = {}, HM = __habitacleMax.HM;
        window.__cabPref = __rmxp.RMXP.pref;
        var compte = function(){ var n = 0; vmScene.traverse(function(){ n++; }); return n; };
        var appels = function(){
          var mains = (HM.mains || []).map(function(m){ var v = [m.tour.visible, m.glb ? m.glb.visible : null]; m.tour.visible = false; if (m.glb) m.glb.visible = false; return v; });
          var rt = new THREE.WebGLRenderTarget(32, 32), ar = renderer.info.autoReset; renderer.info.autoReset = false; renderer.info.reset();
          hbRoot.rotation.x = __cadrage.HMC.repos; renderer.setRenderTarget(rt); renderer.render(vmScene, vmCam); renderer.setRenderTarget(null);
          var n = renderer.info.render.calls; renderer.info.autoReset = ar; rt.dispose();
          (HM.mains || []).forEach(function(m, i){ m.tour.visible = mains[i][0]; if (m.glb) m.glb.visible = mains[i][1]; });
          return n;
        };
        __style.styleSet('ultra'); __habitacle.vue('complet');
        __rmxp.rmxpChoisir('complet'); depart();
        for (var i = 0; i < 4; i++) visuals(1 / 30);
        o.complet = appels(); o.n1 = compte();
        __rmxp.rmxpChoisir('leger'); for (i = 0; i < 3; i++) visuals(1 / 30);
        o.leger = appels(); o.nivL = HM.niv;
        __rmxp.rmxpChoisir('complet'); for (i = 0; i < 3; i++) visuals(1 / 30);
        o.complet2 = appels(); o.n2 = compte(); o.nivC = HM.niv;
        return o;
      }));
    } finally { fin(); }
    ok(r.complet > 0 && r.complet < 114, 'Complet : ' + r.complet + ' appels (avant : 256 à 274)');
    ok(r.leger > 0 && r.leger < 54, 'Léger : ' + r.leger + ' appels');
    egal(r.nivL + ',' + r.nivC, 'leger,plein', 'Habitacle refait au changement de niveau');
    egal(r.n2, r.n1, 'Même nombre d\'objets après un aller-retour de niveau (pas de fuite)');
    ok(Math.abs(r.complet2 - r.complet) <= 6, 'Presque les mêmes appels après un aller-retour de niveau (objets vus selon le cadrage) : ' + r.complet + ' puis ' + r.complet2);
  });
})();
