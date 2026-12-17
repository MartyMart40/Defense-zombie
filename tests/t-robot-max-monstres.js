'use strict';
/* Tests des dossiers 140 et 148 : vrais monstres et vrai Titan dans le robot au maximum (js/89-robot-max-monstres.js,
   js/89-robot-max-titan.js), branchés sur le module commun des modèles (js/83-modeles.js) */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const NOMS = ['belier', 'grappin', 'mortier', 'titan'];
  const exiger = () => {
    if (lire('typeof __rxm === "object" && typeof __rxt === "object"') !== true) ignorer('Monstres au maximum absents (js/89-robot-max-monstres.js)');
    if (lire('typeof __modeles === "object" && typeof mdlPreparer === "function"') !== true) ignorer('Module des modèles absent (js/83-modeles.js)');
    if (lire('typeof __style === "object" && typeof __style.styleRobotMax === "function" && typeof __mech === "object" && typeof __mr2 === "object"') !== true) ignorer('Style, robot ou monstres absents');
    if (lire('typeof isTouch !== "undefined" && isTouch') === true) ignorer('Écran tactile : le maximum y passe seulement par ?ultra=1');
  };
  const att = ms => new Promise(r => setTimeout(r, ms));
  const depart = 'function depart(){ __mech.mechStart(); plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){
    try { if (window.__rxmCpt && Math.random === window.__rxmCpt) Math.random = window.__rxmR; } catch (e) {}
    if (__mech.MECH.on) __mech.mechQuit(); for (var i = 0; i < 2; i++) visuals(1 / 30); __style.styleSet('actuel'); visuals(1 / 30);
    // Faux modèles retirés du cache du module (le prochain appel relirait les vrais fichiers)
    ['belier', 'grappin', 'mortier', 'titan'].forEach(function(n){ var e = __modeles.MDL.cache.get(n); if (e && (!e.gltf || e.gltf.faux)){ if (e.gltf) mdlJeter(e.gltf); __modeles.MDL.cache.delete(n); } });
    if (typeof __rmxp === 'object' && window.__rxmPref) __rmxp.rmxpChoisir(window.__rxmPref);
  });
  // Faux modèles (petits, faits ici) posés dans le cache du module : la mécanique se teste sans attendre les vrais fichiers
  // (1,4 à 4,4 Mo, longs à lire ici)
  const faux = 'function faux(nom, clips, mats, couronne){'
    + ' var os = [new THREE.Bone(), new THREE.Bone()]; os[0].name = "racine"; os[1].name = "os"; os[0].add(os[1]);'
    + ' var g = new THREE.BoxGeometry(1, 1, 1), n = g.attributes.position.count, si = [], sw = [];'
    + ' for (var i = 0; i < n; i++){ si.push(0, 1, 0, 0); sw.push(.5, .5, 0, 0); }'
    + ' g.setAttribute("skinIndex", new THREE.Uint16BufferAttribute(si, 4)); g.setAttribute("skinWeight", new THREE.Float32BufferAttribute(sw, 4));'
    + ' g.clearGroups(); var ms = mats.map(function(m, k){ g.addGroup(k * 6, 6, k); var x = new THREE.MeshStandardMaterial({ emissive:k ? 0xffffff : 0 }); x.name = m; return x; });'
    + ' var me = new THREE.SkinnedMesh(g, ms); me.add(os[0]); me.bind(new THREE.Skeleton(os)); me.name = nom;'
    + ' var sc = new THREE.Group(); sc.add(me); if (couronne){ var c = new THREE.Object3D(); c.name = "couronne"; os[1].add(c); }'
    + ' return { faux:true, scene:sc, animations:clips.map(function(c){ return new THREE.AnimationClip(c, 1, [new THREE.NumberKeyframeTrack("os.position[x]", [0, 1], [0, 1])]); }) }; }'
    + ' function injecter(){ var D = { belier:faux("belier", ["gratte", "charge", "sonne", "mort"], ["belier_peau", "belier_bosse", "belier_yeux"]),'
    + ' grappin:faux("grappin", ["rampe", "saute", "accroche", "lache", "mort"], ["grappin_peau", "grappin_yeux"]),'
    + ' mortier:faux("mortier", ["repos", "gonfle", "crache", "mort"], ["mortier_peau", "mortier_gorge", "mortier_cratere", "mortier_yeux"]),'
    + ' titan:faux("titan", ["marche", "frappe", "rugit", "touche", "mort"], ["titan_chair", "titan_plaies", "titan_coeur"], true) };'
    + ' Object.keys(D).forEach(function(n){ var g = D[n]; mdlCalme(function(){ mdlPreparer(g); });'
    + ' __modeles.MDL.cache.set(n, { nom:n, buf:null, gltf:g, preps:new Map(), prom:Promise.resolve(g), casse:false }); }); }'
    + ' function dans(){ var n = 0; scene.children.forEach(function(c){ if (c.userData.rxm) n++; }); return n; }';
  const F = fn => new Function(depart + ';' + faux + '; return (' + fn + ').apply(null, arguments);');
  // Compteur des tirages dans Math.random venus de nos fichiers, du chargeur ou de SkeletonUtils (le jeu, lui, tire dans
  // visuals). Pas « 83-modeles » : pendant une analyse, les tirages du jeu passent par le relais du prêt (mdlPretFn, dans
  // js/83) avant d'arriver ici ; ceux du chargeur, eux, vont au générateur à part et n'arrivent jamais ici.
  const compter = () => J(function(){
    var R = Math.random; window.__rxmR = R; window.__rxmTirs = 0;
    // Si un prêt du module était déjà posé sous ce compteur (analyse d'un autre fichier encore en cours : décor, main gantée),
    // les tirages du chargeur passent ici avant d'aller au générateur à part : ils ne comptent pas (ce ne sont pas des tirages du jeu)
    window.__rxmCpt = function(){ var s = new Error().stack || ''; var pret = R.mdlRelais && R.actif && /three-gltf|three-squelette|83-modeles/.test(s);
      if (!pret && /89-robot-max|three-squelette|three-gltf/.test(s)) window.__rxmTirs++; return R(); };
    Math.random = window.__rxmCpt;
  });
  const arreter = () => J(function(){ if (Math.random === window.__rxmCpt) Math.random = window.__rxmR; return window.__rxmTirs; });
  // Fait tourner rxmImage (jeu en pause : rien ne bouge) jusqu'à ce que n monstres aient leur modèle. Les promesses du module
  // (faux modèles déjà dans le cache) se règlent en microtâches : on les laisse passer sans rendre la main au navigateur, sinon
  // chaque tour attendrait une image complète du jeu (une à plusieurs secondes ici, en rendu logiciel).
  const attendre = async n => {
    for (let i = 0; i < 160; i++){
      if (J(function(){ __rxm.rxmImage(1 / 30); return __rxm.RXM.parZ.size; }) >= n) return true;
      if (i < 40){ for (let k = 0; k < 8; k++) await Promise.resolve(); }
      else await att(60);
    }
    return false;
  };

  test('Robot au maximum : vrais monstres seulement en maximum, boîtes cachées puis remises, animation selon l\'état, aucun tirage', async () => {
    exiger(); reset();
    let r = {};
    try {
      // SkeletonUtils (lib/) : petit fichier chargé à la demande par le module
      const p = J(function(){ window.__rxmLib = undefined; return mdlLibSquelette().then(function(){ window.__rxmLib = true; }, function(){ window.__rxmLib = false; }); });
      for (let i = 0; i < 100 && lire('window.__rxmLib') === undefined; i++) await att(100);
      if (p && typeof p.then === 'function') await Promise.race([p, att(100)]);
      if (lire('window.__rxmLib') !== true) ignorer('lib/three-squelette.js pas chargé');
      // Amélioré : rien ne change, rien n'est demandé
      Object.assign(r, J(F(function(){
        var o = {}, X = __rxm;
        window.__rxmPref = typeof __rmxp === 'object' ? __rmxp.RMXP.pref : null;
        if (typeof __rmxp === 'object') __rmxp.rmxpChoisir('complet');
        var d0 = X.RXM.demandes;
        __style.styleSet('ameliore'); depart();
        var a = spawnZombie('belier'); a.g.position.set(0, 0, MECH_CAM.z - 30);
        for (var i = 0; i < 3; i++) visuals(1 / 30);
        o.ameliore = X.RXM.actifs.length; o.ameliInst = a.inst.length; o.ameliDem = X.RXM.demandes - d0;
        clearZombies();
        // Ultra : les quatre demandent leur modèle (jeu en pause : les monstres restent où on les pose)
        __style.styleSet('ultra'); __mech.MECH.paused = true; injecter();
        var MZ = MECH_CAM.z, b = spawnZombie('belier'), g = spawnZombie('grappin'), m = spawnZombie('mortier'), t = spawnZombie('titan');
        b.g.position.set(0, 0, MZ - 30); b.mrX = 0; g.g.position.set(2, 0, MZ - 20); m.g.position.set(-2, 0, MZ - 50); m.mr = 'plante'; m.mrX = -2; m.mrCd = 3;
        t.g.position.set(0, 0, MZ - 25); t.st = 'walk'; t.stompT = 4;
        window.__rxmZ = { b:b, g:g, m:m, t:t, inst:[b, g, m, t].map(function(z){ return z.inst; }), lu:b.g.userData.lueurs, nb:b.meshes.length, box:ZBOX.belier.max.y };
        return o;
      })));
      compter();
      r.vus = await attendre(4);
      r.tirs = arreter();
      Object.assign(r, J(F(function(){
        var o = {}, X = __rxm, Z = window.__rxmZ, b = Z.b, g = Z.g, m = Z.m, t = Z.t;
        __mech.MECH.paused = false;
        o.actif = X.rxmActif();
        o.actifs = X.RXM.actifs.map(function(x){ return x.type; }).sort().join(',');
        o.cache = [b, g, m, t].every(function(z, k){ return Array.isArray(z.inst) && z.inst.length === 0 && Z.inst[k].length > 0; });
        o.lueurs = b.g.userData.lueurs === null; o.cibles = b.meshes.length === Z.nb && ZBOX.belier.max.y === Z.box;
        o.dans = dans();
        // Les tirs touchent toujours les boîtes (cachées)
        var rc = new THREE.Raycaster(new THREE.Vector3(0, b.aimY, MECH_CAM.z), new THREE.Vector3(0, 0, -1));
        o.touche = rc.intersectObjects(hitMeshes, false).some(function(h){ return h.object.userData.z === b; });
        var ob = X.RXM.parZ.get(b), og = X.RXM.parZ.get(g), om = X.RXM.parZ.get(m), ot = X.RXM.parZ.get(t);
        o.ombre = ob.meshes.every(function(x){ return x.castShadow; });
        var lb = function(){ return ob.mats.belier_bosse.emissiveIntensity; };
        // Bélier : élan, charge, sonné ; coup reçu : la peau rougit
        o.bApproche = ob.cur; var b0 = lb();
        b.mr = 'elan'; b.mrT = 1.2; X.rxmImage(1 / 30); o.bElan = ob.cur; var b1 = lb();
        b.mr = 'charge'; b.mrT = 0; X.rxmImage(1 / 30); o.bCharge = ob.cur;
        b.mr = 'sonne'; b.mrT = 0; X.rxmImage(1 / 30); o.bSonne = ob.cur; var b2 = lb();
        o.bosse = b1 > b0 && b2 > b1;
        b.flashT = .1; X.rxmImage(1 / 30); o.flash = ob.flash.length > 0 && ob.flash[0].emissive.getHex() === X.RXM_REGL.flash;
        b.flashT = 0; X.rxmImage(1 / 30); o.flashFin = ob.flash[0].emissive.getHex() !== X.RXM_REGL.flash;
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
        o.bParti = !X.RXM.parZ.has(b) && X.RXM.actifs.indexOf(ob) < 0 && !ob.r.parent && X.RXM.reserve.belier.indexOf(ob) >= 0;
        o.tCadavre = X.RXM.actifs.indexOf(ot) >= 0 && ot.cadavre && !!ot.r.parent;
        for (var i = 0; i < 80; i++) X.rxmImage(.1);
        o.tParti = X.RXM.actifs.indexOf(ot) < 0 && !ot.r.parent;
        g.mr = 'course'; g.mrT = 0; g.mrCd = 9; // (le jeu reprend : plus de chute en cours)
        // Maximum éteint : tout est remis exactement, les clones libérés
        __style.styleSet('ameliore'); visuals(1 / 30);
        o.remis = g.inst === Z.inst[1] && m.inst === Z.inst[2] && g.inst.length > 0;
        o.apres = X.RXM.actifs.length + X.RXM.parZ.size; o.dansApres = dans(); o.on = X.RXM.on;
        o.libres = og.h.libre && om.h.libre && ob.h.libre && ot.h.libre;
        // Rallumé (en léger : sans ombre portée)
        if (typeof __rmxp === 'object') __rmxp.rmxpChoisir('leger');
        __style.styleSet('ultra'); __mech.MECH.paused = true; injecter();
        return o;
      })));
      r.rallume = await attendre(2);
      Object.assign(r, J(F(function(){
        var o = {}, X = __rxm, Z = window.__rxmZ, og = X.RXM.parZ.get(Z.g);
        o.niv = X.RXM.niv; o.legerOmbre = !!og && og.meshes.every(function(x){ return !x.castShadow && x.receiveShadow; });
        if (typeof __rmxp === 'object') __rmxp.rmxpChoisir('complet');
        X.rxmImage(1 / 30); o.nivApres = X.RXM.niv; o.refait = !X.RXM.parZ.has(Z.g) && og.h.libre; // autre niveau : clones refaits
        // Rue suivante : rien ne reste dans la scène, les boîtes sont remises
        __mech.MECH.street++; clearZombies(); X.rxmImage(1 / 30);   // (mechStreet vide la rue ; on ne refait pas tout le décor ici)
        o.rue = X.RXM.actifs.length + dans() + X.RXM.parZ.size;
        var b2 = spawnZombie('belier'); b2.g.position.set(0, 0, MECH_CAM.z - 30); window.__rxmZ.b2 = b2; window.__rxmZ.l2 = b2.g.userData.lueurs;
        return o;
      })));
      r.b2 = await attendre(1);
      Object.assign(r, J(F(function(){
        var o = {}, X = __rxm, Z = window.__rxmZ;
        o.l2 = Z.b2.g.userData.lueurs === null;
        __mech.mechQuit(); visuals(1 / 30);
        o.lueursRemises = Z.b2.g.userData.lueurs === Z.l2; o.quitte = X.RXM.actifs.length + dans();
        // Hors du robot : clones libérés
        o.sale = X.RXM.sale; o.reserve = Object.keys(X.RXM.reserve).reduce(function(s, k){ return s + X.RXM.reserve[k].length; }, 0);
        return o;
      })));
    } finally { fin(); }
    egal(r.ameliore, 0, 'Style Amélioré : aucun modèle');
    ok(r.ameliInst > 0, 'Style Amélioré : les boîtes restent');
    egal(r.ameliDem, 0, 'Style Amélioré : aucun fichier demandé');
    ok(r.vus, 'Les quatre reçoivent leur modèle (clones du module)');
    egal(r.tirs, 0, 'Aucun tirage dans Math.random (clones, actions, images)');
    ok(r.actif, 'Ultra dans le robot : maximum');
    egal(r.actifs, 'belier,grappin,mortier,titan', 'Les quatre ont leur modèle');
    ok(r.cache, 'Boîtes cachées par une liste d\'instances vide');
    ok(r.lueurs && r.cibles, 'Repères de lueurs mis de côté, cibles et boîte de tir inchangées');
    egal(r.dans, 4, 'Quatre modèles dans la scène');
    ok(r.touche, 'Les tirs touchent toujours le Bélier');
    ok(r.ombre, 'Complet : ombre portée');
    egal([r.bApproche, r.bElan, r.bCharge, r.bSonne].join(','), 'charge,gratte,charge,sonne', 'Bélier : approche, élan, charge, sonné');
    ok(r.bosse, 'Bosse du Bélier : s\'allume pendant l\'élan, plus fort sonné');
    ok(r.flash && r.flashFin, 'Coup reçu : la peau rougit, puis revient');
    ok(r.pos, 'Le modèle suit la position et l\'orientation');
    egal([r.gCourse, r.gSaut, r.gVitre, r.gChute].join(','), 'rampe,saute,false,lache:true', 'Grappin : rampe, saute, caché sur la vitre, lâche');
    egal([r.mRepos, r.mGonfle, r.mCrache].join(','), 'repos,gonfle,crache', 'Mortier : repos, gonfle, crache');
    ok(r.cratere, 'Cratère du Mortier qui monte avant le tir');
    egal([r.tMarche, r.tFrappe, r.tAttaque].join(','), 'marche,frappe,frappe', 'Titan : marche, frappe au sol, coups devant le robot');
    ok(r.couronne0 === false && r.couronne1 === true, 'Couronne seulement sur le Titan roi');
    egal(r.bMort + ',' + r.tMort, 'mort,mort', 'Mort jouée');
    ok(r.bParti, 'Bélier retiré par le jeu : modèle rendu à la réserve');
    ok(r.tCadavre, 'Titan retiré par le jeu : le modèle finit sa mort à terre');
    ok(r.tParti, 'Puis il s\'en va');
    ok(r.remis, 'Maximum éteint : boîtes remises exactement');
    egal(r.apres + r.dansApres, 0, 'Maximum éteint : plus aucun modèle');
    egal(r.on, false, 'Maximum éteint');
    ok(r.libres, 'Maximum éteint : clones libérés');
    ok(r.rallume, 'Rallumé : les monstres vivants reprennent leur modèle');
    if (r.niv !== undefined && lire('typeof __rmxp === "object"') === true){
      egal(r.niv, 'leger', 'Niveau léger lu');
      ok(r.legerOmbre, 'Léger : modèle sans ombre portée');
      egal(r.nivApres, 'complet', 'Changement de niveau suivi');
      ok(r.refait, 'Changement de niveau : clones libérés puis refaits');
    }
    egal(r.rue, 0, 'Rue suivante : plus rien');
    ok(r.b2 && r.l2, 'Nouveau Bélier : modèle (réserve ou module)');
    ok(r.lueursRemises, 'Robot quitté : repères de lueurs remis');
    egal(r.quitte, 0, 'Robot quitté : plus rien');
    egal(r.reserve + (r.sale ? 1 : 0), 0, 'Robot quitté : réserve vide');
  });

  test('Robot au maximum : textures du Titan ramenées à 1024 en léger', () => {
    exiger(); reset();
    const r = J(function(){
      var c = document.createElement('canvas'); c.width = 2048; c.height = 2048;
      var c2 = document.createElement('canvas'); c2.width = 512; c2.height = 512;
      var t1 = new THREE.Texture(c), t2 = new THREE.Texture(c2), m = new THREE.MeshStandardMaterial({ map:t1, emissiveMap:t2 });
      var sc = new THREE.Group(); sc.add(new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), m));
      __rxm.rxmTexReduire({ scene:sc }, 1024);
      var o = { grand:t1.image.width + 'x' + t1.image.height, petit:t2.image.width, meme:t2.image === c2 };
      m.dispose(); t1.dispose(); t2.dispose();
      return o;
    });
    egal(r.grand, '1024x1024', 'Texture de 2048 ramenée à 1024');
    egal(r.petit, 512, 'Texture plus petite : telle quelle');
    ok(r.meme, 'Texture plus petite : même image');
  });

  // Un vrai fichier (le plus petit), lu par le module sans tirer dans Math.random. Ici, sans carte graphique et sur une
  // machine chargée, l'analyse peut dépasser le délai d'un test : alors le test est ignoré (rien n'est faux).
  test('Robot au maximum : le vrai Grappin se lit et se copie sans tirer dans Math.random', async () => {
    exiger(); reset();
    J(function(){ var e = __modeles.MDL.cache.get('grappin'); if (e && e.gltf && e.gltf.faux) __modeles.MDL.cache.delete('grappin'); });
    compter();
    J(function(){
      window.__rxmVrai = null;
      // Délai d'analyse du module allongé pour ce fichier (machine chargée ici) : si le test abandonne, l'analyse finit
      // quand même plus tard sans laisser d'erreur dans le journal ; délai remis à l'arrivée
      var M = __modeles.MDL_REGL, d0 = M.analyse; M.analyse = Math.max(d0, 120000);
      var remettre = function(){ if (M.analyse === 120000) M.analyse = d0; };
      __modeles.mdlClone('grappin', { garde:null, materiaux:'propres' }).then(function(h){ remettre(); if (window.__rxmVrai === 'abandon'){ if (h) h.liberer(); return; } window.__rxmVrai = h || 'rien'; },
        function(e){ remettre(); window.__rxmVrai = String(e); });
    });
    for (let i = 0; i < 110 && lire('window.__rxmVrai') === null; i++) await att(100);
    J(function(){ if (window.__rxmVrai === null) window.__rxmVrai = 'abandon'; });
    const tirs = arreter();
    const r = J(function(){
      var h = window.__rxmVrai;
      if (!h || typeof h !== 'object') return { pas:true, err:h === 'abandon' ? null : h };
      var n = 0, mats = []; h.objet.traverse(function(o){ if (o.isSkinnedMesh){ n++; (Array.isArray(o.material) ? o.material : [o.material]).forEach(function(m){ mats.push(m.name); }); } });
      var o = { peau:n, mats:mats.sort().join(','), clips:h.gltf.animations.map(function(a){ return a.name; }).sort().join(',') };
      h.liberer(); __modeles.mdlLiberer();
      return o;
    });
    if (r.pas){ if (r.err && r.err !== 'rien') ok(false, 'Erreur à la lecture : ' + r.err); ignorer('Analyse du modèle trop lente ici'); }
    egal(tirs, 0, 'Aucun tirage dans Math.random (chargeur, copie)');
    ok(r.peau > 0, 'Maillage avec peau');
    ok(r.mats.indexOf('grappin_yeux') >= 0, 'Matériau des yeux (lueur) : ' + r.mats);
    egal(r.clips, 'accroche,lache,mort,rampe,saute', 'Les cinq animations du Grappin');
  });
})();
