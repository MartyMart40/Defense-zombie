'use strict';
/* Tests du dossier 146 : niveaux de puissance du robot au maximum (js/87-robot-max-puissance.js).
   Niveaux, choix automatique selon l'appareil, descente sans va-et-vient, ce que « léger » coupe et remplace, remise en
   quittant, aucun tirage dans Math.random, rien hors du maximum ; barils et caisses du robot dessinés en instances (js/75). */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __rmxp === "object" && typeof __rmx === "object" && typeof __style === "object" && typeof __styleHD === "object"') !== true) ignorer('Niveaux de puissance absents (js/87-robot-max-puissance.js)');
    if (lire('typeof __mech === "object"') !== true) ignorer('Robot absent (js/39)');
  };
  const depart = 'function depart(){ __mech.mechStart(); plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); __rmxp.rmxpChoisir('auto'); __style.styleSet('actuel'); visuals(1 / 30); });

  test('Puissance du maximum : niveaux, départ selon l\'appareil, descente sans va-et-vient, réglage gardé', async () => {
    exiger(); reset();
    let r;
    try {
      r = J(function(){
        var X = __rmxp, o = {};
        o.niveaux = Object.keys(X.RMX_PUISS).join(',');
        var C = X.RMX_PUISS.complet, L = X.RMX_PUISS.leger;
        o.complet = [C.pr, C.prMax, C.pixelsMax, C.prMin, C.ombre, C.ao, C.miroir, C.rayons, C.flou, C.lentille, C.fx, C.rue].join(',');
        o.leger = [L.ombre, L.ao, L.miroir, L.rayons, L.flou, L.lentille].join(',');
        o.ordre = C.pixelsMax > X.RMX_PUISS.equilibre.pixelsMax && X.RMX_PUISS.equilibre.pixelsMax > L.pixelsMax && C.ombre > X.RMX_PUISS.equilibre.ombre && X.RMX_PUISS.equilibre.ombre > L.ombre;
        // Hors du maximum : « complet » (rien ne change ailleurs)
        o.dehors = X.rmxPuiss() === C && X.niveau() === '-';
        // Départ automatique : léger au cell, complet à l'ordi
        X.rmxpChoisir('auto'); o.auto = X.RMXP.autoNiv; o.touch = isTouch;
        // Choix gardés
        X.rmxpChoisir('equilibre'); o.garde = store.get('dt_ultra_puiss'); o.texte = X.rmxpTexte();
        X.rmxpChoisir('bidon'); o.bidon = X.RMXP.pref;
        return o;
      });
    } finally { fin(); }
    egal(r.niveaux, 'complet,equilibre,leger', 'Trois niveaux');
    egal(r.complet, '1.25,2,8300000,0.6,4096,2,1,true,true,true,1,1', 'Complet : l\'image des dossiers 133 à 145 (pixels, ombres 4096, ombres de contact à demi, miroir, rayons, flou, lentille)');
    egal(r.leger, '1024,0,0,false,false,false', 'Léger : ombres 1024, sans ombres de contact, miroir, rayons, flou ni lentille');
    ok(r.ordre, 'Chaque niveau coûte moins que le précédent');
    ok(r.dehors, 'Hors du maximum : réglages complets, aucun niveau');
    egal(r.auto, r.touch ? 'leger' : 'complet', 'Départ automatique selon l\'appareil (tactile : léger ; ordi : complet)');
    egal(r.garde, 'equilibre', 'Choix gardé dans dt_ultra_puiss'); ok(/équilibré/.test(r.texte), 'Texte du bouton : ' + r.texte);
    egal(r.bidon, 'auto', 'Valeur inconnue : auto');
  });

  test('Puissance du maximum : léger coupe et remplace, descente sans va-et-vient, tout est remis en quittant, aucun tirage', async () => {
    exiger(); reset();
    if (lire('isTouch') === true) ignorer('Robot au maximum au cell : seulement par ?ultra=1');
    J(function(){ __style.styleSet('ultra'); __styleHD.styleHDCharger(); });
    for (let i = 0; i < 50 && lire('__styleHD.HD.pret || __styleHD.HD.casse') !== true; i++) await new Promise(r => setTimeout(r, 100));
    if (lire('__styleHD.HD.pret') !== true){ fin(); ignorer('Haute définition pas prête (lib/three-hd.js)'); }
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        var X = __rmxp, P = X.RMXP, o = {}, R = __rmx.RMX;
        var image = function(n, rendu){ for (var i = 0; i < n; i++){ visuals(1 / 30); if (rendu) __style.styleRendu(); } };
        // Ultra au toit : aucun niveau, la rue mouillée a sa taille d'avant
        X.rmxpChoisir('leger'); image(2);
        o.toit = { niv: X.niveau(), puiss: X.rmxPuiss() === X.RMX_PUISS.complet, sol: !!P.sol };
        // Dans le robot, en léger
        depart(); image(6, false); image(2, true);
        var sun = world.children.find(function(l){ return l.isDirectionalLight; });
        var spots = 0, spotsOmbre = 0; scene.traverse(function(l){ if (l.isSpotLight){ spots++; if (l.castShadow) spotsOmbre++; } });
        o.leger = { niv: X.niveau(), actif: R.actif, refl: !!(typeof ULT === 'object' && ULT.refl), sol: !!(P.sol && P.sol.parent === world), ao: __styleHD.HD.ssao ? __styleHD.HD.ssao.enabled : null,
          brume: !!(R.brume && R.brume.enabled), prof: R.profTex, flou: !!(R.flou && R.flou.enabled), lentille: !!(R.lentille && R.lentille.enabled),
          rayons: !!(typeof ULT === 'object' && ULT.rayons && ULT.rayons.enabled), carte: sun ? sun.shadow.mapSize.x : 0, ombreAuto: sun ? sun.shadow.autoUpdate : null, spots: spots, spotsOmbre: spotsOmbre };
        // Passer en complet : tout revient, sans un seul tirage dans Math.random (le jeu lui-même tire dans visuals : on ne compte
        // que le changement de niveau, nos images et le rendu)
        var mr = Math.random, n = 0, compte = function(){ n++; return mr(); };
        Math.random = compte;
        try {
          X.rmxpChoisir('complet');
          for (var k = 0; k < 3; k++){ Math.random = mr; visuals(1 / 30); Math.random = compte; __rmx.rmxImage(1 / 30); X.rmxpImage(1 / 30); __style.styleCalme(__styleHD.styleHDNuit); __style.styleRendu(); }
        } finally { Math.random = mr; }
        o.tirages = n;
        spots = 0; spotsOmbre = 0; scene.traverse(function(l){ if (l.isSpotLight){ spots++; if (l.castShadow) spotsOmbre++; } });
        sun = world.children.find(function(l){ return l.isDirectionalLight; });
        o.complet = { refl: !!(typeof ULT === 'object' && ULT.refl), sol: !!(P.sol && P.sol.parent), ao: __styleHD.HD.ssao.enabled, prof: R.profTex, lentille: !!R.lentille.enabled,
          carte: sun ? sun.shadow.mapSize.x : 0, ombreAuto: sun ? sun.shadow.autoUpdate : null, spots: spots, spotsOmbre: spotsOmbre };
        // Descente automatique : lente au plus petit rapport de pixels, on descend d'un niveau à la fois ; jamais on ne remonte
        X.rmxpChoisir('auto'); P.autoNiv = 'complet'; P.tCalme = 0;
        var lent = function(k){ for (var i = 0; i < k; i++){ R.autoK = .4; P.mur = performance.now() - 100; X.rmxpAuto(1 / 10); } };
        lent(5); o.d0 = P.autoNiv;                               // pas assez longtemps : rien
        lent(60); o.d1 = P.autoNiv;                              // complet -> équilibré (puis calme)
        lent(120); o.d2 = P.autoNiv;                             // équilibré -> léger
        for (var i = 0; i < 300; i++){ R.autoK = 1; P.mur = performance.now() - 5; X.rmxpAuto(1 / 60); }
        o.d3 = P.autoNiv;                                        // vite : reste léger
        // Les tests appellent visuals avec un grand dt sans attendre : le temps réel court ne fait pas descendre
        P.autoNiv = 'complet'; P.tCalme = 0; P.dtW = 1 / 60;
        for (i = 0; i < 200; i++){ R.autoK = .4; P.mur = performance.now(); X.rmxpAuto(1 / 4); }
        o.d4 = P.autoNiv;
        // Bouton de la Pause, à côté de « Style »
        X.rmxpChoisir('leger'); image(2);
        mechPause(); visuals(1 / 30); var b = document.getElementById('mkPuiss'), st = document.getElementById('mkStyle');
        o.btn = b ? b.textContent : ''; o.btnVu = !!b && b.style.display !== 'none'; o.btnPlace = !!(b && st && b.nextSibling === st); mechResume();
        // On quitte : tout est remis
        __mech.mechQuit(); image(3);
        o.apres = { niv: X.niveau(), sol: !!P.sol, prof: R.profTex, soleil: !!P.soleil, rt: !!(__styleHD.HD.comp && __styleHD.HD.comp.renderTarget1.depthTexture) };
        return o;
      } + ')();'));
    } finally { fin(); }
    egal(JSON.stringify(r.toit), JSON.stringify({ niv: '-', puiss: true, sol: false }), 'Ultra au toit : aucun niveau, rien de posé');
    const L = r.leger;
    ok(L.niv === 'leger' && L.actif, 'Léger dans le robot au maximum ' + JSON.stringify([L.niv, L.actif]));
    ok(!L.refl && L.sol, 'Léger : pas de miroir, un sol mouillé brillant à la place ' + JSON.stringify([L.refl, L.sol]));
    ok(L.ao === false && L.prof && L.brume, 'Léger : pas d\'ombres de contact, la brume lit la profondeur de l\'image ' + JSON.stringify([L.ao, L.prof, L.brume]));
    ok(!L.flou && !L.lentille && !L.rayons, 'Léger : ni flou, ni lentille, ni rayons');
    ok(L.carte === 1024 && L.ombreAuto === false, 'Léger : ombres du soleil de 1024, redessinées une image sur deux ' + JSON.stringify([L.carte, L.ombreAuto]));
    ok(L.spots === 4 && L.spotsOmbre === 0, 'Léger : 2 rangées de lampadaires, sans ombres ' + JSON.stringify([L.spots, L.spotsOmbre]));
    egal(r.tirages, 0, 'Changer de niveau ne tire pas dans Math.random');
    egal(JSON.stringify(r.complet), JSON.stringify({ refl: true, sol: false, ao: true, prof: false, lentille: true, carte: 4096, ombreAuto: true, spots: 8, spotsOmbre: 4 }), 'Complet : l\'image d\'avant revient');
    egal([r.d0, r.d1, r.d2, r.d3].join(','), 'complet,equilibre,leger,leger', 'Descente d\'un niveau à la fois, jamais de remontée');
    egal(r.d4, 'complet', 'Grand dt sans temps réel (tests) : pas de descente');
    ok(/Puissance : léger/.test(r.btn) && r.btnVu && r.btnPlace, 'Bouton de la Pause à côté de « Style » : ' + r.btn);
    egal(JSON.stringify(r.apres), JSON.stringify({ niv: '-', sol: false, prof: false, soleil: false, rt: false }), 'Tout est remis en quittant le robot');
  });

  test('Robot : barils et caisses dessinés en instances, mêmes places', async () => {
    exiger(); reset();
    if (lire('typeof __rc === "object" && Array.isArray(__rc.RC_LOTS)') !== true) ignorer('Chocs du robot absents (js/75)');
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        __style.styleSet('actuel'); depart(); var o = {};
        for (var i = 0; i < 3; i++){ __rc.rcPas(1 / 30); visuals(1 / 30); }
        var C = __rc.RCH, lots = __rc.RC_LOTS;
        var vus = C.barils.filter(function(b){ return b.g.visible; }).length, cv = C.caisses.filter(function(c){ return c.g.visible; }).length;
        o.lots = lots.length; o.vus = vus; o.cv = cv;
        o.compte = lots.map(function(L){ return L.im.count; }).join(',');
        o.morceaux = C.barils.concat(C.caisses).every(function(x){ return x.g.children.every(function(m){ return !m.isMesh || !m.visible; }); });
        // Le premier corps de baril est à la place de son groupe
        var b = C.barils.filter(function(x){ return x.g.visible; })[0], L = lots[0], m = new THREE.Matrix4(), p = new THREE.Vector3();
        if (b && L.im.count){ L.im.getMatrixAt(0, m); p.setFromMatrixPosition(m); o.place = Math.abs(p.x - b.g.position.x) < 1e-3 && Math.abs(p.z - b.g.position.z) < 1e-3; } else o.place = true;
        // Une caisse cassée disparaît du lot
        var c = C.caisses.filter(function(x){ return x.live; })[0], avant = lots[3] ? lots[3].im.count : 0;
        if (c){ c.live = true; c.g.visible = false; visuals(1 / 30); o.moins = lots[3].im.count === avant - 1; } else o.moins = true;
        return o;
      } + ')();'));
    } finally { fin(); }
    egal(r.lots, 5, 'Cinq lots (corps, cerclages, couvercles, caisses, rebords)');
    ok(r.vus > 0 && r.cv > 0, 'Barils et caisses posés : ' + r.vus + ' et ' + r.cv);
    egal(r.compte, [r.vus, r.vus * 2, r.vus, r.cv, r.cv * 2].join(','), 'Une instance par morceau visible');
    ok(r.morceaux, 'Les morceaux d\'origine ne sont plus dessinés un par un');
    ok(r.place, 'Même place que le groupe du jeu');
    ok(r.moins, 'Une caisse cachée sort du lot');
  });
})();
