'use strict';
/* Tests du dossier 144 : le robot au maximum arrache les fils, les câbles et les poteaux en passant (js/89-robot-max-fils.js).
   Seulement en maximum ; un câble sur le chemin casse quand le robot l'atteint et pas avant ; un poteau loin de la trajectoire
   reste debout ; tout est remis à la rue suivante et en quittant ; aucun tirage dans Math.random. */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __robotMaxFils === "object" && typeof __style === "object" && typeof __styleHD === "object" && typeof styleRobotMax === "function"') !== true) ignorer('Fils du robot au maximum absents (js/89-robot-max-fils.js)');
    if (lire('typeof __mech === "object" && typeof __mb === "object"') !== true) ignorer('Robot absent');
    if (lire('isTouch') === true) ignorer('Ultra : ordi seulement');
  };
  const depart = 'function depart(){ __mech.mechStart(); plan.queue = []; spawnT = 1e9; clearZombies(); __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); visuals(1 / 30); __style.styleSet('actuel'); __robotMaxFils.RXF_REGL.on = true; });
  const pretHD = async () => {
    J(function(){ __style.styleSet('ultra'); __styleHD.styleHDCharger(); });
    for (let i = 0; i < 50 && lire('__styleHD.HD.pret || __styleHD.HD.casse') !== true; i++) await new Promise(r => setTimeout(r, 100));
    if (lire('__styleHD.HD.pret') !== true){ fin(); ignorer('Haute définition pas prête (lib/three-hd.js)'); }
  };

  test('Robot au maximum, fils : éteint hors maximum ; un câble casse quand le robot l\'atteint et pas avant ; poteaux ; tout est remis', async () => {
    exiger(); reset();
    await pretHD();
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        var F = __robotMaxFils, R = F.RXF, M = __mech.MECH, o = {};
        var image = function(n){ for (var i = 0; i < n; i++) visuals(1 / 30); };
        var zF = function(){ return MECH_CAM.z - world.position.z - F.RXF_REGL.avant; };
        // Amélioré dans le robot : rien
        __style.styleSet('ameliore'); depart(); image(4);
        o.amel = { actif: R.actif, M: !!R.M, cordes: F.cordes };
        __mech.mechQuit(); visuals(1 / 30);
        // Ultra dans le robot : la rue est lue
        __style.styleSet('ultra'); depart(); M.x = 0;
        for (var i = 0; i < 8; i++) visuals(1 / 4);
        o.actif = R.actif; o.monde = R.monde === world; o.cables = R.cables.length; o.poteaux = R.poteaux.length; o.fils = R.fils.length;
        // Le câble le plus proche sur le chemin du robot (au milieu de la rue)
        var X = 0, c = null, zc = 0;
        R.cables.forEach(function(e){
          var t = Math.min(1, Math.max(0, (X - e.v0.x) / (e.v2.x - e.v0.x))), z = F.rxfBez(e, t, 'z'), y = F.rxfBez(e, t, 'y');
          if (y < F.RXF_REGL.haut - .6 && z < zF() - 3 && (!c || z > zc)){ c = e; zc = z; }
        });
        o.trouve = !!c;
        if (c){
          // Juste avant : intact
          while (zc < zF() - .4){ mechTread(.1); image(1); }
          o.avant = { etat: c.etat, vu: c.o.visible, cordes: F.cordes };
          // On l'atteint : il se tend (maillage d'origine caché, corde à la place)
          var n = 0; while (c.etat === 0 && n++ < 20){ mechTread(.1); image(1); }
          o.tension = { etat: c.etat, vu: c.o.visible, corde: !!(c.corde && c.corde.on), tens: c.corde ? c.corde.tens >= 0 : false };
          // Puis il casse : deux moitiés, étincelles
          n = 0; while (c.etat === 1 && n++ < 60) image(1);
          var c0 = F.cordes; o.casse = { etat: c.etat, cordes: c0, etin: F.etincelles, appels: F.appels };
          // Les moitiés tombent (aucune n'est sous le sol)
          image(60);
          var bas = 1e9; F.RXF_C.forEach(function(k){ if (k.on) for (var j = 0; j < k.n; j++) bas = Math.min(bas, k.y[j]); });
          o.bas = bas;
          // Étincelles : rien dans le miroir ni dans les passes à matériau imposé
          F.RXF_E.on[0] = 1; F.RXF_E.vie[0] = 9; F.RXF_E.age[0] = 0; image(1);
          var pts = R.M.pts, g = pts.geometry;
          pts.onBeforeRender(renderer, scene, new THREE.PerspectiveCamera(), g); o.miroir = g.drawRange.count;
          pts.onBeforeRender(renderer, scene, camera, g); o.vue = g.drawRange.count;
        }
        // Au milieu de la rue, aucun lampadaire ne tombe (rue entière)
        for (i = 0; i < 700; i++){ mechTread(.25); if (i % 3 === 0) image(1); }
        o.milieu = R.poteaux.filter(function(p){ return p.etat; }).length;
        // Rue suivante : tout est remis
        var caches = R.caches.slice();
        M.street++; S.wave = M.street; __mech.mechStreet(false);
        for (i = 0; i < 8; i++) visuals(1 / 4);
        o.neuf = { cordes: F.cordes, casses: R.cables.filter(function(e){ return e.etat; }).length, poteaux: R.poteaux.filter(function(p){ return p.etat; }).length, vieux: caches.length, monde: R.monde === world };
        // Le long du trottoir de droite : le premier lampadaire de droite tombe, celui d'en face reste debout
        M.x = 9;
        var pd = R.poteaux.filter(function(p){ return p.sd > 0 && p.z < zF() - 2; })[0], pg = pd && R.poteaux.filter(function(p){ return p.sd < 0 && Math.abs(p.z - pd.z) < .1; })[0];
        if (pd){
          while (pd.z < zF() - .3){ mechTread(.1); image(1); }
          o.poteauAvant = pd.etat;
          n = 0; while (pd.etat === 0 && n++ < 20){ mechTread(.1); image(1); }
          image(90);
          o.poteau = { droit: pd.etat, th: pd.th, gauche: pg ? pg.etat : -1, tris: R.tris.length, cordes: F.cordes, halo: typeof gfxHalos !== 'undefined' && gfxHalos[pd.i] ? gfxHalos[pd.i].userData.on : null };
          // Remis à l'identique si on coupe le maximum dans la même rue (triangles du décor fusionné, fils d'origine)
          var t0 = R.tris[0], m0 = t0 ? t0.m : null, j0 = t0 ? t0.idx[0] : 0, sauve = t0 ? Array.prototype.slice.call(t0.sauve, 0, 9) : null;
          F.RXF_REGL.on = false; image(1);
          o.remis = { actif: R.actif, M: !!R.M, tris: m0 ? Array.prototype.slice.call(m0.geometry.attributes.position.array, j0, j0 + 9).join() === sauve.join() : null,
            fils: R.fils.length === 0 && (typeof DECOR === 'object' ? DECOR.objets.filter(function(x){ return x.isMesh && !x.visible && x.geometry && x.geometry.type === 'TubeGeometry'; }).length : 0),
            halo: typeof gfxHalos !== 'undefined' && gfxHalos[pd.i] ? gfxHalos[pd.i].userData.on : null };
          F.RXF_REGL.on = true; image(2);
        }
        // On quitte : tout est retiré
        __mech.mechQuit(); visuals(1 / 30);
        o.apres = { actif: R.actif, M: !!R.M, cordes: F.cordes, etin: F.etincelles, scene: scene.children.filter(function(x){ return (x.isPoints && x.material && x.material.uniforms && x.material.uniforms.uEch) || (x.isInstancedMesh && x.userData.keep && x.geometry && x.geometry.type === 'CylinderGeometry' && x.geometry.parameters.radiusTop === .026); }).length };
        return o;
      } + ')();'));
    } finally { fin(); }
    ok(!r.amel.actif && !r.amel.M && r.amel.cordes === 0, 'Rien en Amélioré : ' + JSON.stringify(r.amel));
    ok(r.actif && r.monde && r.cables > 0 && r.poteaux > 0 && r.fils > 0, 'Rue lue en Ultra : ' + [r.cables, r.poteaux, r.fils].join(', '));
    ok(r.trouve, 'Un câble sur le chemin du robot');
    if (r.trouve){
      ok(r.avant.etat === 0 && r.avant.vu && r.avant.cordes === 0, 'Juste avant le contact : câble intact ' + JSON.stringify(r.avant));
      ok(r.tension.etat === 1 && !r.tension.vu && r.tension.corde && r.tension.tens, 'Au contact : le câble se tend ' + JSON.stringify(r.tension));
      ok(r.casse.etat === 2 && r.casse.cordes >= 2 && r.casse.etin > 20 && r.casse.appels >= 3, 'Puis il casse : deux moitiés, étincelles ' + JSON.stringify(r.casse));
      ok(r.bas >= .02, 'Les moitiés restent au-dessus du sol : ' + r.bas);
      ok(r.miroir === 0 && r.vue > 0, 'Étincelles pour la caméra du jeu seulement : ' + r.vue + ', ' + r.miroir);
    }
    egal(r.milieu, 0, 'Au milieu de la rue, aucun lampadaire ne tombe');
    ok(r.neuf.cordes === 0 && r.neuf.casses === 0 && r.neuf.poteaux === 0 && r.neuf.monde, 'Rue suivante : tout repart de zéro ' + JSON.stringify(r.neuf));
    if (r.poteau){
      ok(r.poteauAvant === 0 && r.poteau.droit >= 1 && r.poteau.th > .3 && r.poteau.gauche === 0, 'Le long du trottoir : le lampadaire frôlé tombe, celui d\'en face reste debout ' + JSON.stringify(r.poteau));
      ok(r.poteau.tris > 0 && r.poteau.cordes > 0 && r.poteau.halo === false, 'Poteau d\'origine caché, fils entraînés, halo éteint');
      ok(!r.remis.actif && !r.remis.M && r.remis.tris === true && r.remis.fils === 0 && r.remis.halo === true, 'Maximum coupé : tout est remis ' + JSON.stringify(r.remis));
    }
    egal(JSON.stringify(r.apres), JSON.stringify({ actif: false, M: false, cordes: 0, etin: 0, scene: 0 }), 'Tout est retiré en quittant le robot');
  });

  test('Robot au maximum, fils : aucun tirage dans Math.random', async () => {
    exiger(); reset();
    await pretHD();
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        var F = __robotMaxFils, R = F.RXF;
        depart(); __mech.MECH.x = 9;
        for (var i = 0; i < 8; i++) visuals(1 / 4);
        // On ne compte que ce fichier : ses images, la création de ses objets, les ruptures (câbles, poteaux, feux, cônes)
        var mr = Math.random, n = 0; Math.random = function(){ n++; return mr(); };
        try {
          F.rxfSortir(); F.rxfImage(1 / 30); // repart de zéro : la création des objets est comptée aussi
          for (i = 0; i < 600; i++){ mechTread(.25); F.rxfImage(1 / 30); }
        } finally { Math.random = mr; }
        var o = { n: n, casses: R.n.cable + R.n.poteau + R.n.feu + R.n.cone };
        __mech.mechQuit(); visuals(1 / 30);
        return o;
      } + ')();'));
    } finally { fin(); }
    ok(r.casses > 3, 'Des choses ont cassé : ' + r.casses);
    egal(r.n, 0, 'Aucun tirage dans Math.random');
  });
})();
