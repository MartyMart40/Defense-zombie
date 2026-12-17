'use strict';
/* Tests du dossier 140 : vrais monstres et vrai Titan dans le robot au maximum (js/89-robot-max-monstres.js, js/89-robot-max-titan.js) */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __rxm === "object" && typeof __rxt === "object"') !== true) ignorer('Monstres au maximum absents (js/89-robot-max-monstres.js)');
    if (lire('typeof __style === "object" && typeof __style.styleRobotMax === "function" && typeof __mech === "object" && typeof __mr2 === "object"') !== true) ignorer('Style, robot ou monstres absents');
    if (lire('typeof isTouch !== "undefined" && isTouch') === true) ignorer('Écran tactile : le maximum est réservé à l\'ordi');
  };
  const depart = 'function depart(){ __mech.mechStart(); plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); for (var i = 0; i < 2; i++) visuals(1 / 30); __style.styleSet('actuel'); visuals(1 / 30); });
  // Faux modèles (petits, faits ici) : la mécanique se teste sans attendre les vrais fichiers (4 à 9 Mo, longs à lire ici)
  const faux = 'function faux(nom, clips, mats, couronne){'
    + ' var os = [new THREE.Bone(), new THREE.Bone()]; os[0].name = "racine"; os[1].name = "os"; os[0].add(os[1]);'
    + ' var g = new THREE.BoxGeometry(1, 1, 1), n = g.attributes.position.count, si = [], sw = [];'
    + ' for (var i = 0; i < n; i++){ si.push(0, 1, 0, 0); sw.push(.5, .5, 0, 0); }'
    + ' g.setAttribute("skinIndex", new THREE.Uint16BufferAttribute(si, 4)); g.setAttribute("skinWeight", new THREE.Float32BufferAttribute(sw, 4));'
    + ' g.clearGroups(); var ms = mats.map(function(m, k){ g.addGroup(k * 6, 6, k); var x = new THREE.MeshStandardMaterial({ emissive:0xffffff }); x.name = m; return x; });'
    + ' var me = new THREE.SkinnedMesh(g, ms); me.add(os[0]); me.bind(new THREE.Skeleton(os)); me.name = nom;'
    + ' var sc = new THREE.Group(); sc.add(me); if (couronne){ var c = new THREE.Object3D(); c.name = "couronne"; os[1].add(c); }'
    + ' return { scene:sc, animations:clips.map(function(c){ return new THREE.AnimationClip(c, 1, [new THREE.NumberKeyframeTrack("os.position[x]", [0, 1], [0, 1])]); }) }; }'
    + ' function fauxTous(){ var X = __rxm, D = { belier:faux("belier", ["gratte", "charge", "sonne", "mort"], ["belier_peau", "belier_bosse", "belier_yeux"]),'
    + ' grappin:faux("grappin", ["rampe", "saute", "accroche", "lache", "mort"], ["grappin_peau", "grappin_yeux"]),'
    + ' mortier:faux("mortier", ["repos", "gonfle", "crache", "mort"], ["mortier_peau", "mortier_gorge", "mortier_cratere", "mortier_yeux"]),'
    + ' titan:faux("titan", ["marche", "frappe", "rugit", "touche", "mort"], ["titan_chair", "titan_plaies", "titan_coeur"], true) };'
    + ' var sauve = { glb:Object.assign({}, X.RXM.glb), etat:Object.assign({}, X.RXM.etat), prom:Object.assign({}, X.RXM.prom) };'
    + ' Object.keys(D).forEach(function(t){ X.RXM.glb[t] = X.rxmPreparer(D[t]); X.RXM.etat[t] = "pret"; X.RXM.prom[t] = Promise.resolve(X.RXM.glb[t]); });'
    + ' return sauve; }'
    + ' function remettre(s){ var X = __rxm; X.rxmLiberer(); ["glb", "etat", "prom"].forEach(function(k){ Object.keys(X.RXM[k]).forEach(function(t){ delete X.RXM[k][t]; }); Object.assign(X.RXM[k], s[k]); }); }';

  test('Robot au maximum : vrais monstres seulement en maximum, boîtes cachées puis remises, animation selon l\'état, aucun tirage', async () => {
    exiger(); reset();
    // SkeletonUtils et le chargeur (lib/) : petits fichiers chargés à la demande
    const p = J(function(){ return __rxm.rxmLibs().then(function(){ window.__rxmLibsOk = true; }, function(){ window.__rxmLibsOk = false; }); });
    for (let i = 0; i < 120 && lire('window.__rxmLibsOk') === undefined; i++) await new Promise(r => setTimeout(r, 100));
    if (p && typeof p.then === 'function') await Promise.race([p, new Promise(r => setTimeout(r, 100))]);
    if (lire('window.__rxmLibsOk') !== true) ignorer('lib/three-squelette.js pas chargé');
    let r;
    try {
      r = J(new Function(depart + ';' + faux + '; return (' + function(){
        var o = {}, X = __rxm, M2 = __mr2, MZ;
        var s = fauxTous();
        try {
          var dans = function(){ var n = 0; scene.children.forEach(function(c){ if (c.userData.rxm) n++; }); return n; };
          // Amélioré : rien ne change
          __style.styleSet('ameliore'); depart(); MZ = MECH_CAM.z;
          var a = spawnZombie('belier'); a.g.position.set(0, 0, MZ - 30);
          for (var i = 0; i < 3; i++) visuals(1 / 30);
          o.ameliore = X.RXM.actifs.length; o.ameliInst = a.inst.length;
          __mech.mechQuit(); visuals(1 / 30);
          // Ultra : les quatre prennent leur modèle, sans un seul tirage dans Math.random
          __style.styleSet('ultra'); depart(); MZ = MECH_CAM.z;
          var b = spawnZombie('belier'), g = spawnZombie('grappin'), m = spawnZombie('mortier'), t = spawnZombie('titan');
          b.g.position.set(0, 0, MZ - 30); b.mrX = 0; g.g.position.set(2, 0, MZ - 20); m.g.position.set(-2, 0, MZ - 50); m.mr = 'plante'; m.mrX = -2; m.mrCd = 3;
          t.g.position.set(0, 0, MZ - 25); t.st = 'walk'; t.stompT = 4;
          var inst = [b, g, m, t].map(function(z){ return z.inst; }), lu = b.g.userData.lueurs, nb = b.meshes.length, box = ZBOX.belier.max.y;
          var R = Math.random, tirs = 0; Math.random = function(){ tirs++; return R(); };
          try { X.rxmImage(1 / 30); } finally { Math.random = R; }
          o.tirs = tirs; o.actif = X.rxmActif();
          o.actifs = X.RXM.actifs.map(function(x){ return x.type; }).sort().join(',');
          o.cache = [b, g, m, t].every(function(z, k){ return Array.isArray(z.inst) && z.inst.length === 0 && inst[k].length > 0; });
          o.lueurs = b.g.userData.lueurs === null; o.cibles = b.meshes.length === nb && ZBOX.belier.max.y === box;
          o.dans = dans();
          // Les tirs touchent toujours les boîtes (cachées)
          var rc = new THREE.Raycaster(new THREE.Vector3(0, b.aimY, MZ), new THREE.Vector3(0, 0, -1));
          o.touche = rc.intersectObjects(hitMeshes, false).some(function(h){ return h.object.userData.z === b; });
          var ob = X.RXM.parZ.get(b), og = X.RXM.parZ.get(g), om = X.RXM.parZ.get(m), ot = X.RXM.parZ.get(t);
          var lb = function(){ return ob.mats.belier_bosse.emissiveIntensity; };
          // Bélier : élan, charge, sonné
          o.bApproche = ob.cur; var b0 = lb();
          b.mr = 'elan'; b.mrT = 1.2; X.rxmImage(1 / 30); o.bElan = ob.cur; var b1 = lb();
          b.mr = 'charge'; b.mrT = 0; X.rxmImage(1 / 30); o.bCharge = ob.cur;
          b.mr = 'sonne'; b.mrT = 0; X.rxmImage(1 / 30); o.bSonne = ob.cur; var b2 = lb();
          o.bosse = b1 > b0 && b2 > b1;
          o.pos = ob.r.position.distanceTo(b.g.position) < 1e-6 && Math.abs(ob.r.rotation.y - b.g.rotation.y) < 1e-6;
          // Grappin : course, saut, sur la vitre (caché comme ses boîtes), chute
          o.gCourse = og.cur;
          g.mr = 'saut'; g.mrT = .3; X.rxmImage(1 / 30); o.gSaut = og.cur;
          g.mr = 'accroche'; g.g.visible = false; X.rxmImage(1 / 30); o.gVitre = og.r.visible;
          g.mr = 'chute'; g.mrT = .2; g.g.visible = true; X.rxmImage(1 / 30); o.gChute = og.cur + ':' + og.r.visible;
          // Mortier : repos, gonfle pendant les 0,6 s avant le tir, crache au tir
          o.mRepos = om.cur; var c0 = om.mats.mortier_cratere.emissiveIntensity;
          m.mrCd = .15; X.rxmImage(1 / 30); o.mGonfle = om.cur; o.cratere = om.mats.mortier_cratere.emissiveIntensity > c0;
          m.mrCd = 3; Jeu.emit('monstre', 'tir', m); X.rxmImage(1 / 30); o.mCrache = om.cur;
          // Titan : marche, frappe au sol, devant le robot, couronne du Titan roi
          o.tMarche = ot.cur;
          t.stompT = .5; X.rxmImage(1 / 30); o.tFrappe = ot.cur;
          t.stompT = 4; t.st = 'attack'; t.atkT = .8; X.rxmImage(1 / 30); o.tAttaque = ot.cur;
          o.couronne0 = ot.couronne && ot.couronne.visible; t.finalBoss = true; X.rxmImage(1 / 30); o.couronne1 = ot.couronne && ot.couronne.visible;
          // Mort : « mort », puis retiré par le jeu ; le Titan reste à terre le temps de finir, puis s'en va
          kill(b, false, b.g.position.clone()); X.rxmImage(1 / 30); o.bMort = ob.cur;
          t.finalBoss = false; kill(t, false, t.g.position.clone()); X.rxmImage(1 / 30); o.tMort = ot.cur;
          [b, t].forEach(function(z){ disposeZombie(z); zombies.splice(zombies.indexOf(z), 1); });
          X.rxmImage(1 / 30);
          o.bParti = !X.RXM.parZ.has(b) && X.RXM.actifs.indexOf(ob) < 0 && !ob.r.parent; o.tCadavre = X.RXM.actifs.indexOf(ot) >= 0 && ot.cadavre && !!ot.r.parent;
          for (i = 0; i < 80; i++) X.rxmImage(.1);
          o.tParti = X.RXM.actifs.indexOf(ot) < 0 && !ot.r.parent;
          g.mr = 'course'; g.mrT = 0; g.mrCd = 9; // (le jeu reprend : plus de chute en cours)
          // Maximum éteint : tout est remis exactement
          __style.styleSet('ameliore'); visuals(1 / 30);
          o.remis = g.inst === inst[1] && m.inst === inst[2] && g.inst.length > 0;
          o.apres = X.RXM.actifs.length + X.RXM.parZ.size; o.dansApres = dans(); o.on = X.RXM.on;
          // Rue suivante en maximum : rien ne reste
          __style.styleSet('ultra'); visuals(1 / 30); o.rallume = X.RXM.actifs.length;
          __mech.MECH.street++; S.wave = __mech.MECH.street; __mech.mechStreet(false); visuals(1 / 30);
          o.rue = X.RXM.actifs.length + dans();
          // Un monstre vivant garde ses repères : lueurs du Bélier remises
          var b2z = spawnZombie('belier'); b2z.g.position.set(0, 0, MECH_CAM.z - 30); X.rxmImage(1 / 30); var l2 = X.RXM.parZ.get(b2z) && X.RXM.parZ.get(b2z).lueurs;
          __mech.mechQuit(); visuals(1 / 30); o.lueursRemises = !!l2 && b2z.g.userData.lueurs === l2; o.quitte = X.RXM.actifs.length + dans();
        } finally { remettre(s); }
        return o;
      } + ')();'));
    } finally { fin(); }
    egal(r.ameliore, 0, 'Style Amélioré : aucun modèle');
    ok(r.ameliInst > 0, 'Style Amélioré : les boîtes restent');
    ok(r.actif, 'Ultra dans le robot : maximum');
    egal(r.actifs, 'belier,grappin,mortier,titan', 'Les quatre ont leur modèle');
    egal(r.tirs, 0, 'Aucun tirage dans Math.random (clones, mélangeurs)');
    ok(r.cache, 'Boîtes cachées par une liste d\'instances vide');
    ok(r.lueurs && r.cibles, 'Repères de lueurs mis de côté, cibles et boîte de tir inchangées');
    egal(r.dans, 4, 'Quatre modèles dans la scène');
    ok(r.touche, 'Les tirs touchent toujours le Bélier');
    egal([r.bApproche, r.bElan, r.bCharge, r.bSonne].join(','), 'charge,gratte,charge,sonne', 'Bélier : approche, élan, charge, sonné');
    ok(r.bosse, 'Bosse du Bélier : s\'allume pendant l\'élan, plus fort sonné');
    ok(r.pos, 'Le modèle suit la position et l\'orientation');
    egal([r.gCourse, r.gSaut, r.gVitre, r.gChute].join(','), 'rampe,saute,false,lache:true', 'Grappin : rampe, saute, caché sur la vitre, lâche');
    egal([r.mRepos, r.mGonfle, r.mCrache].join(','), 'repos,gonfle,crache', 'Mortier : repos, gonfle, crache');
    ok(r.cratere, 'Cratère du Mortier qui monte avant le tir');
    egal([r.tMarche, r.tFrappe, r.tAttaque].join(','), 'marche,frappe,frappe', 'Titan : marche, frappe au sol, coups devant le robot');
    ok(r.couronne0 === false && r.couronne1 === true, 'Couronne seulement sur le Titan roi');
    egal(r.bMort + ',' + r.tMort, 'mort,mort', 'Mort jouée');
    ok(r.bParti, 'Bélier retiré par le jeu : modèle rendu');
    ok(r.tCadavre, 'Titan retiré par le jeu : le modèle finit sa mort à terre');
    ok(r.tParti, 'Puis il s\'en va');
    ok(r.remis, 'Maximum éteint : boîtes remises exactement');
    egal(r.apres + r.dansApres, 0, 'Maximum éteint : plus aucun modèle');
    egal(r.on, false, 'Maximum éteint');
    ok(r.rallume >= 2, 'Rallumé : les monstres vivants reprennent leur modèle');
    egal(r.rue, 0, 'Rue suivante : plus rien');
    ok(r.lueursRemises, 'Robot quitté : repères de lueurs remis');
    egal(r.quitte, 0, 'Robot quitté : plus rien');
  });

  // Un vrai fichier (le plus petit), analysé sans tirer dans Math.random. Ici, sans carte graphique et sur une machine
  // chargée, l'analyse peut dépasser le délai d'un test : alors le test est ignoré (rien n'est faux).
  test('Robot au maximum : un vrai modèle se lit sans tirer dans Math.random', async () => {
    exiger(); reset();
    J(function(){
      window.__rxmVrai = null; window.__rxmTirs = 0; window.__rxmFiniC = false;
      var R = Math.random, C = function(){ if (!window.__rxmFiniC && (new Error().stack || '').indexOf('three-gltf') >= 0) window.__rxmTirs++; return R(); };
      window.__rxmR = R; window.__rxmC = C; Math.random = C;
      __rxm.rxmLibs().then(function(){ return fetch('modeles/grappin.glb'); }).then(function(x){ return x.arrayBuffer(); })
        .then(function(b){ return __rxm.rxmParse(b); }).then(function(g){ window.__rxmVrai = g; }, function(e){ window.__rxmVrai = String(e); });
    });
    for (let i = 0; i < 130 && lire('window.__rxmVrai') === null; i++) await new Promise(r => setTimeout(r, 100));
    const r = J(function(){
      // compteur rendu inerte (si l'analyse court encore, il reste sous le prêt du chargeur, sans rien compter)
      window.__rxmFiniC = true; if (Math.random === window.__rxmC) Math.random = window.__rxmR;
      var g = window.__rxmVrai;
      if (!g || typeof g !== 'object') return { pas:true, err:g };
      var n = 0; g.scene.traverse(function(o){ if (o.isSkinnedMesh) n++; });
      return { tirs:window.__rxmTirs, peau:n, clips:g.animations.map(function(a){ return a.name; }).sort().join(',') };
    });
    if (r.pas){ if (r.err) ok(false, 'Erreur à la lecture : ' + r.err); ignorer('Analyse du modèle trop lente ici'); }
    egal(r.tirs, 0, 'Aucun tirage du chargeur dans Math.random');
    ok(r.peau > 0, 'Maillage avec peau');
    egal(r.clips, 'accroche,lache,mort,rampe,saute', 'Les cinq animations du Grappin');
  });
})();
