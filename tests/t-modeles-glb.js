'use strict';
/* Tests du dossier 136 : module commun des modèles 3D (js/83-modeles.js, js/83-modeles-foule.js).
   Modèle d'essai : modeles/main-gantee.glb (squelette de 17 os, animations « serre » et « presse »). */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const NOM = 'main-gantee';
  const exiger = () => {
    if (lire('typeof __modeles === "object" && typeof __modeles.mdlFoule === "function"') !== true) ignorer('Module des modèles absent (js/83-modeles.js)');
  };
  // Départ propre : rien de créé, cache vidé ; une scène et une petite image à part pour dessiner
  const propre = () => J(function(){ __modeles.mdlLiberer({ tout:true }); });
  const BANC = 'function banc(){ if (!window.__mdlBanc){ var s = new THREE.Scene(), c = new THREE.PerspectiveCamera(50, 1, .05, 100);'
    + ' c.position.set(0, .3, 1.2); c.lookAt(0, .1, 0); s.add(new THREE.HemisphereLight(0xffffff, 0x444444, 1));'
    + ' window.__mdlBanc = { s:s, c:c, rt:new THREE.WebGLRenderTarget(48, 48) }; } return window.__mdlBanc; }'
    + ' function dessiner(){ var b = banc(), rt0 = renderer.getRenderTarget(), ac = renderer.info.autoReset; renderer.info.autoReset = false; renderer.info.reset();'
    + ' renderer.setRenderTarget(b.rt); renderer.render(b.s, b.c); renderer.setRenderTarget(rt0); var n = renderer.info.render.calls; renderer.info.autoReset = ac; return n; }'
    + ' function pixels(){ var b = banc(), p = new Uint8Array(48 * 48 * 4); renderer.readRenderTargetPixels(b.rt, 0, 0, 48, 48, p); return p; }';
  const dans = fn => new Function(BANC + '; return (' + fn + ')();');
  // Retire du journal les erreurs voulues (fichier absent) pour que t-journal reste propre
  // Attend qu'aucune analyse de GLB ne tourne plus (dossier 147) : une analyse lancée par un test d'avant (mains gantées
  // de js/88, chargées en tâche de fond dès que le style Ultra passe) finit parfois pendant ce fichier. Le prêt commun
  // (mdlAnalyserGlb) la protège, mais un compteur posé PAR-DESSUS ce prêt verrait passer ses tirages avant lui.
  const calme = async (max) => {
    const t0 = Date.now();
    while (Date.now() - t0 < (max || 30000)){
      if (J(function(){ return __modeles.MDL.prets === 0 && !(Math.random && Math.random.mdlRelais); })) return true;
      await new Promise(f => setTimeout(f, 50));
    }
    return false;
  };
  const nettoyerJournal = mot => J(function(m){ for (var i = JOURNAL.length - 1; i >= 0; i--) if (JOURNAL[i].indexOf(m) >= 0) JOURNAL.splice(i, 1); }, mot);

  test('Modèles GLB : chemin juste depuis les tests, fichier lu et analysé une seule fois, échec rendu null', async () => {
    exiger(); propre();
    const chemin = J('mdlChemin("modeles/x.glb")');
    ok(/\/modeles\/x\.glb$/.test(chemin) && chemin.indexOf('/tests/') < 0, 'Chemin du modèle : ' + chemin);
    J(function(){ var f = window.fetch; window.__mdlLus = 0; window.__mdlFetch = f; window.fetch = function(u){ if (String(u).indexOf('.glb') >= 0) window.__mdlLus++; return f.apply(this, arguments); }; });
    let r;
    try {
      r = await J(function(){
        var p1 = __modeles.modele('main-gantee'), p2 = __modeles.modele('main-gantee'), p3 = __modeles.modele('main-gantee.glb');
        var meme = p1 === p2 && p2 === p3;
        return Promise.all([p1, p2, p3, __modeles.modele('absent-essai-136')]).then(function(g){
          return { meme:meme, g:!!g[0] && g[0] === g[1] && g[1] === g[2], anims:g[0] ? g[0].animations.map(function(a){ return a.name; }).sort().join(',') : '',
            absent:g[3], deja:__modeles.mdlDeja('main-gantee') === g[0], lus:window.__mdlLus };
        });
      });
    } finally { J(function(){ window.fetch = window.__mdlFetch; }); nettoyerJournal('absent-essai-136'); }
    ok(r.meme, 'Une seule promesse par modèle');
    ok(r.g, 'Même GLB analysé pour toutes les demandes');
    egal(r.anims, 'presse,serre', 'Animations du modèle');
    egal(r.absent, null, 'Fichier absent : null (le jeu garde ses boîtes)');
    ok(r.deja, 'mdlDeja rend le modèle sans attendre');
    egal(r.lus, 2, 'Un seul fichier lu par modèle (plus l\'absent)');
  });

  test('Modèles GLB : aucun tirage dans Math.random (chargement, 50 copies, instances, foule, premier dessin)', async () => {
    exiger(); propre();
    ok(await calme(), 'Aucune analyse de GLB en cours avant de compter');
    J(function(){
      var R = Math.random, pile = /three-gltf|three-squelette|83-modeles/;
      window.__mdlR = R; window.__mdlTirs = { pile:0, tout:0, compter:false }; window.__mdlGr0 = mdlGr;
      Math.random = window.__mdlT = function(){ var t = window.__mdlTirs; if (t.fini) return R(); if (t.compter) t.tout++; if (pile.test(String(new Error().stack || '').split('\n').filter(function(l){ return l.indexOf('mdlPretFn') < 0; }).join('\n'))) t.pile++; return R(); };
    });
    let r;
    try {
      r = await J(dans(function(){
        return __modeles.modele('main-gantee').then(function(g){
          var ps = [];
          for (var i = 0; i < 50; i++) ps.push(__modeles.mdlClone('main-gantee', { garde:null, anim:'presse' }));
          ps.push(__modeles.mdlInstances('main-gantee', null, 20, { garde:null }));
          ps.push(__modeles.mdlFoule('main-gantee', 20, { garde:null, anim:'serre' }));
          return Promise.all(ps).then(function(hs){
            // Premier dessin de quelques copies, des instances et de la foule : tout est compté, même hors pile
            var b = banc(), t = window.__mdlTirs, avec = 0;
            hs.forEach(function(h){ if (h && h.squelettes && h.squelettes.every(function(s){ return !!s.boneTexture; })) avec++; });
            t.compter = true;
            for (var i = 0; i < 4; i++){ hs[i].objet.position.x = i * .2 - .3; b.s.add(hs[i].objet); hs[i].maj(.1); }
            var hi = hs[50], hf = hs[51];
            hi.poser(hi.ajouter(), 0, 0, -1, 0, 1); hf.poser(hf.ajouter(), .3, 0, -1, 0, 1); hf.maj(.1);
            b.s.add(hi.objet); b.s.add(hf.objet);
            dessiner();
            t.compter = false;
            hs.forEach(function(h){ if (h && h.objet.parent) h.objet.parent.remove(h.objet); });
            return { copies:hs.slice(0, 50).filter(Boolean).length, inst:!!hi, foule:!!hf, avecTex:avec, pile:t.pile, tout:t.tout, detourne:mdlGr !== window.__mdlGr0 };
          });
        });
      }));
    } finally {
      // Compteur retiré seulement quand il est au sommet (sinon il reste un simple relais) : la chaîne n'est jamais cassée
      J(function(){ window.__mdlTirs.fini = true; __modeles.mdlLiberer(); });
      await calme();
      J(function(){ if (Math.random === window.__mdlT) Math.random = window.__mdlR; });
    }
    egal(r.copies, 50, '50 copies créées');
    ok(r.inst && r.foule, 'Instances et foule créées');
    egal(r.avecTex, 50, 'Texture d\'os de chaque copie créée hors du dessin');
    ok(r.detourne, 'Les tirages du chargeur passent bien par le générateur à part');
    egal(r.pile, 0, 'Tirages venus du chargeur ou du module dans le Math.random du jeu');
    egal(r.tout, 0, 'Tirages pendant le premier dessin');
  });

  test('Modèles GLB : analyses de js/88 et du module mêlées, aucun tirage ne fuit et Math.random revient tel quel', async () => {
    exiger(); propre();
    if (lire('typeof __mainsMax === "object" && typeof __mainsMax.hmGlbParse === "function"') !== true) ignorer('Mains gantées absentes (js/88)');
    ok(await calme(), 'Aucune analyse de GLB en cours avant de compter');
    let r;
    try {
      r = await J(function(){
        var O = Math.random, pile = /three-gltf|three-squelette/, t = { pile:0, apres:0, fini:false };
        window.__mdlR2 = O;
        // Le vrai Math.random du jeu, vu d'en dessous de tout prêt : chaque appel du chargeur qui arrive ici est une fuite
        var T = window.__mdlT2 = function(){ if (!t.fini && pile.test(String(new Error().stack || '').split('\n').filter(function(l){ return l.indexOf('mdlPretFn') < 0; }).join('\n'))) t.pile++; return O.apply(this, arguments); };
        Math.random = T;
        return __modeles.modele('main-gantee').then(function(){
          return fetch(__modeles.mdlChemin('modeles/main-gantee.glb')).then(function(x){ return x.arrayBuffer(); });
        }).then(function(buf){
          __modeles.mdlLiberer({ tout:true });
          // Ordre du dossier 147 : analyse de js/88 d'abord, puis le module par-dessus, puis encore js/88 ; elles finissent dans le désordre
          var a = __mainsMax.hmGlbParse(buf.slice(0)), b = __modeles.modele('main-gantee');
          var c = new Promise(function(f){ setTimeout(f, 5); }).then(function(){ return __mainsMax.hmGlbParse(buf.slice(0)); });
          return Promise.all([a, b, c]).then(function(gs){
            var o = { pile:t.pile, gltf:!!(gs[0] && gs[0].scene && gs[1] && gs[2] && gs[2].scene), prets:__modeles.MDL.prets };
            // Un tirage du jeu juste après : le Math.random du jeu est de nouveau le vrai (plus aucun relais actif)
            var n0 = t.pile; Math.random(); o.sommet = Math.random === T || (Math.random.mdlRelais && !Math.random.actif);
            Math.random(); o.sommet2 = Math.random === T; o.pile2 = t.pile - n0;
            [gs[0], gs[2]].forEach(function(g){ g.scene.traverse(function(x){ if (x.geometry) x.geometry.dispose(); if (x.material) x.material.dispose(); }); });
            return o;
          });
        });
      });
    } finally { J(function(){ if (Math.random === window.__mdlT2) Math.random = window.__mdlR2; __modeles.mdlLiberer(); }); }
    egal(r.pile, 0, 'Tirages du chargeur arrivés au vrai Math.random');
    ok(r.gltf, 'Les trois analyses ont abouti');
    egal(r.prets, 0, 'Prêt rendu après la dernière analyse');
    ok(r.sommet && r.sommet2, 'Math.random du jeu remis tel quel (aucun prêt resté en place)');
  });

  test('Modèles GLB : copie avec son propre squelette, animations par nom avec fondu', async () => {
    exiger(); propre();
    let r;
    try {
      r = await J(function(){
        return Promise.all([__modeles.mdlClone('main-gantee', { garde:null }), __modeles.mdlClone('main-gantee', { garde:null })]).then(function(hs){
          var a = hs[0], b = hs[1], o = {};
          var os = function(h){ return h.os('index_2').quaternion.clone(); };
          o.osDiff = a.os('index_2') !== b.os('index_2');
          var q0 = os(b);
          a.jouer('serre', { boucle:false, fondu:0 }); a.maj(.3); a.maj(.5);
          o.bouge = os(a).angleTo(q0) > .05; o.bImmobile = os(b).angleTo(q0) < 1e-6;
          o.finiSerre = a.fini();
          var act = a.jouer('presse', { fondu:.4 }); a.maj(.1);
          o.poidsMilieu = act.getEffectiveWeight();
          a.maj(.5);
          o.poidsFin = act.getEffectiveWeight();
          o.serreArretee = !a.melangeur.existingAction(a.clip('serre')).isRunning() || a.melangeur.existingAction(a.clip('serre')).getEffectiveWeight() < 1e-6;
          o.inconnue = a.jouer('vole');
          o.ombres = true; a.objet.traverse(function(c){ if (c.isMesh && !(c.castShadow && c.receiveShadow)) o.ombres = false; });
          o.peau = 0; a.objet.traverse(function(c){ if (c.isSkinnedMesh) o.peau++; });
          a.liberer(); b.liberer();
          o.reste = __modeles.MDL.poignees.size;
          return o;
        });
      });
    } finally { J(function(){ __modeles.mdlLiberer(); }); }
    ok(r.osDiff, 'Chaque copie a ses propres os');
    ok(r.bouge && r.bImmobile, 'L\'animation d\'une copie ne bouge pas l\'autre');
    ok(r.finiSerre, 'Animation sans boucle arrivée au bout');
    ok(r.poidsMilieu > .05 && r.poidsMilieu < .95, 'Fondu en cours : poids ' + r.poidsMilieu);
    ok(r.poidsFin > .99 && r.serreArretee, 'Fondu fini : poids ' + r.poidsFin);
    egal(r.inconnue, null, 'Animation inconnue : null');
    ok(r.ombres && r.peau >= 1, 'Ombres projetées et reçues, maillage à peau');
    egal(r.reste, 0, 'Copies libérées');
  });

  test('Modèles GLB : instances posées, cachées, retirées et teintées, un appel de dessin par matériau', async () => {
    exiger(); propre();
    let r;
    try {
      r = await J(dans(function(){
        return __modeles.mdlInstances('main-gantee', banc().s, 10, { garde:null }).then(function(h){
          var o = { mats:h.meshes.length }, ids = [];
          for (var i = 0; i < 6; i++){ var id = h.ajouter(); ids.push(id); h.poser(id, i * .1 - .25, 0, -1, i * .3, 1); }
          o.plein = (function(){ var x = []; for (var i = 0; i < 6; i++) x.push(h.ajouter()); return x.filter(function(v){ return v < 0; }).length; })();
          o.appels6 = dessiner(); o.count6 = h.meshes[0].count;
          h.teinter(ids[2], 0xff0000);
          h.cacher(ids[1]); h.retirer(ids[3]);
          o.count = h.meshes[0].count; o.vis1 = h.visible(ids[1]); o.vis2 = h.visible(ids[2]);
          // la case de ids[4] a bougé : sa matrice et sa teinte la suivent
          var c4 = h.caseDe[ids[4]], c2 = h.caseDe[ids[2]];
          o.x4 = h.mat.array[c4 * 16 + 12]; o.rouge = [h.col.array[c2 * 3], h.col.array[c2 * 3 + 1]];
          h.montrer(ids[1]); o.count2 = h.meshes[0].count;
          o.nouvel = h.ajouter(); o.countNouvel = h.meshes[0].count;
          h.vider(); o.vide = h.meshes[0].count; o.appels0 = dessiner();
          o.inst = h.meshes.every(function(m){ return m.isInstancedMesh && m.instanceColor === h.col && m.instanceMatrix === h.mat; });
          h.liberer(); o.parti = !h.objet.parent;
          return o;
        });
      }));
    } finally { J(function(){ __modeles.mdlLiberer(); }); }
    ok(r.mats >= 1 && r.inst, 'Un InstancedMesh par matériau, matrices et teintes partagées');
    egal(r.plein, 2, 'Pas plus que n instances');
    egal(r.count6, 6, 'Six instances posées');
    egal(r.appels6, r.mats, 'Un appel de dessin par matériau');
    egal(r.count, 4, 'Une cachée et une retirée');
    ok(!r.vis1 && r.vis2, 'Cachée invisible, les autres restent');
    ok(Math.abs(r.x4 - .15) < 1e-6, 'Matrice suivie après le rangement : ' + r.x4);
    ok(r.rouge[0] === 1 && r.rouge[1] === 0, 'Teinte suivie après le rangement');
    egal(r.count2, 5, 'Remontrée');
    ok(r.nouvel >= 0 && r.countNouvel === 5, 'Nouvelle instance cachée tant qu\'elle n\'est pas posée');
    egal(r.vide, 0, 'Tout retiré');
    egal(r.appels0, 0, 'Rien à dessiner');
    ok(r.parti, 'Retirée de la scène');
  });

  test('Modèles GLB : foule de 150, poses cuites fidèles au squelette, nuanceur, peu d\'appels', async () => {
    exiger(); propre();
    let r;
    try {
      r = await J(dans(function(){
        return Promise.all([__modeles.mdlFoule('main-gantee', 150, { garde:null }), __modeles.mdlClone('main-gantee', { garde:null })]).then(function(hs){
          var f = hs[0], c = hs[1], o = { mats:f.meshes.length }, cu = f.cuite;
          o.cuite = cu.info.serre && cu.info.presse && cu.W === cu.nE * 4 && cu.tex.image.height === cu.H;
          // Matrices cuites de la dernière image de « serre » = matrices du vrai squelette dans la même pose
          c.figer('serre', c.clip('serre').duration);
          var M = __modeles.mdlMatrices({ racine:c.objet, entrees:__modeles.mdlPrep('main-gantee').entrees.map(function(e){
            return e.os ? { os:c.os(e.os.name), inv:e.inv } : { noeud:c.os(e.noeud.name) }; }) });
          var d = cu.tex.image.data, ligne = (cu.info.serre.deb + cu.info.serre.n) * cu.W * 4, ecart = 0;
          for (var i = 0; i < M.length; i++) ecart = Math.max(ecart, Math.abs(M[i] - d[ligne + i]));
          o.ecart = ecart;
          // 150 zombies posés en grille, animations mêlées
          for (var i = 0; i < 150; i++){ var id = f.ajouter(); f.poser(id, (i % 15) * .5 - 3.5, 0, -2 - Math.floor(i / 15) * .5, i, 1.5); f.anim(id, i % 2 ? 'presse' : 'serre', { fondu:0 }); }
          f.anim(4, 'presse', { fondu:.3 }); f.maj(.1);
          o.fondu = f.animAttr.array[f.caseDe[4] * 3 + 2];
          var t0 = performance.now(); for (var k = 0; k < 200; k++) f.maj(1 / 60); o.ms = (performance.now() - t0) / 200;
          o.count = f.meshes[0].count;
          o.finiBoucle = f.fini(0);
          f.anim(0, 'serre', { boucle:false, fondu:0 }); f.maj(5); o.finiSerre = f.fini(0);
          // Peu d'appels de dessin : un par matériau pour les 150
          var b = banc(); b.s.add(f.objet);
          o.appels = dessiner();
          var gl = renderer.getContext(); o.glErr = gl.getError();
          o.progOk = renderer.info.programs.filter(function(p){ return String(p.cacheKey).indexOf('mdl-foule') >= 0; }).every(function(p){ return !p.diagnostics || p.diagnostics.runnable; });
          o.progs = renderer.info.programs.filter(function(p){ return String(p.cacheKey).indexOf('mdl-foule') >= 0; }).length;
          // Le nuanceur lit bien la pose : au repos puis serrée, l'image change ; serrée, elle est celle de la copie à squelette
          f.vider(); var id1 = f.ajouter(); f.poser(id1, 0, 0, 0, 0, 2); b.c.position.set(1.1, .3, -.1); b.c.lookAt(0, 0, -.1);
          var diffs = function(a, z){ var n = 0; for (var i = 0; i < a.length; i += 4) if ((a[i + 3] > 0) !== (z[i + 3] > 0) || Math.abs(a[i] - z[i]) + Math.abs(a[i + 1] - z[i + 1]) + Math.abs(a[i + 2] - z[i + 2]) > 30) n++; return n; };
          f.anim(id1, 'repos', { fondu:0 }); f.maj(0); dessiner(); var p1 = pixels();
          f.anim(id1, 'serre', { fondu:0, boucle:false, temps:99 }); f.maj(0); dessiner(); var p2 = pixels();
          b.s.remove(f.objet); c.objet.scale.setScalar(2); b.s.add(c.objet); dessiner(); var p3 = pixels(); b.s.remove(c.objet);
          var plein = 0; for (var i = 0; i < p1.length; i += 4) if (p1[i + 3] > 0) plein++;
          o.plein = plein; o.diff = diffs(p1, p2); o.diffCopie = diffs(p2, p3);
          b.c.position.set(0, .3, 1.2); b.c.lookAt(0, .1, 0);
          o.ombre = f.meshes.every(function(m){ return m.customDepthMaterial && m.customDistanceMaterial && m.castShadow; });
          f.liberer(); c.liberer();
          return o;
        });
      }));
    } finally { J(function(){ __modeles.mdlLiberer(); }); }
    ok(r.cuite, 'Texture des poses cuite pour chaque animation');
    ok(r.ecart < 1e-4, 'Poses cuites = vrai squelette (écart ' + r.ecart + ')');
    egal(r.count, 150, '150 dans la foule');
    ok(r.fondu > .3 && r.fondu < 1, 'Fondu entre deux animations : ' + r.fondu);
    ok(!r.finiBoucle && r.finiSerre, 'fini() seulement pour une animation sans boucle arrivée au bout');
    egal(r.appels, r.mats, 'Un appel de dessin par matériau pour 150');
    egal(r.glErr, 0, 'Aucune erreur WebGL');
    ok(r.progs >= 1 && r.progOk, 'Nuanceur de la foule compilé');
    ok(r.plein > 50 && r.diff > 10, 'La pose change l\'image (' + r.diff + ' pixels sur ' + r.plein + ')');
    ok(r.diffCopie <= Math.max(4, r.diff / 10), 'Même image que la copie à squelette (' + r.diffCopie + ' pixels différents)');
    ok(r.ombre, 'Ombres de la foule (matériaux de profondeur)');
    ok(r.ms < 2, 'Temps du code par image pour 150 : ' + r.ms.toFixed(3) + ' ms');
  });

  test('Modèles GLB : tout libéré en un appel, sans fuite sur plusieurs allers-retours', async () => {
    exiger(); propre();
    let r;
    try {
      r = await J(dans(function(){
        var b = banc(); dessiner();
        var mem = function(){ return { g:renderer.info.memory.geometries, t:renderer.info.memory.textures, p:renderer.info.programs.length, n:b.s.children.length }; };
        var base = mem(), tours = [];
        var tour = function(){
          return Promise.all([__modeles.mdlClone('main-gantee', { garde:null, parent:b.s, materiaux:'propres' }), __modeles.mdlClone('main-gantee', { garde:null, parent:b.s }),
            __modeles.mdlInstances('main-gantee', b.s, 5, { garde:null }), __modeles.mdlFoule('main-gantee', 30, { garde:null, parent:b.s, anim:'presse' })]).then(function(hs){
            hs[2].poser(hs[2].ajouter(), .2, 0, 0, 0, 1);
            for (var i = 0; i < 30; i++) hs[3].poser(hs[3].ajouter(), i * .05 - .7, 0, -1, 0, 1);
            hs[0].maj(.1); hs[3].maj(.1);
            dessiner();
            var pendant = mem();
            __modeles.mdlLiberer();
            dessiner();
            var apres = mem(); apres.pendant = pendant; apres.poignees = __modeles.MDL.poignees.size;
            apres.cache = Array.from(__modeles.MDL.cache.values()).filter(function(e){ return e.gltf || e.prep; }).length;
            tours.push(apres);
          });
        };
        return tour().then(tour).then(tour).then(function(){ return { base:base, tours:tours }; });
      }));
    } finally { J(function(){ __modeles.mdlLiberer(); }); }
    r.tours.forEach((t, i) => {
      ok(t.pendant.g > r.base.g && t.pendant.t > r.base.t, 'Tour ' + (i + 1) + ' : rien n\'a été dessiné');
      egal(t.g, r.base.g, 'Tour ' + (i + 1) + ' : géométries');
      egal(t.t, r.base.t, 'Tour ' + (i + 1) + ' : textures');
      egal(t.p, r.base.p, 'Tour ' + (i + 1) + ' : programmes');
      egal(t.n, r.base.n, 'Tour ' + (i + 1) + ' : objets dans la scène');
      egal(t.poignees, 0, 'Tour ' + (i + 1) + ' : poignées');
      egal(t.cache, 0, 'Tour ' + (i + 1) + ' : cache vidé');
    });
  });

  test('Modèles GLB : garde (quitter le robot, changer de style) et couleurs accordées à la Haute définition', async () => {
    exiger(); propre();
    let r;
    try {
      r = await J(function(){
        window.__mdlGarde = true;
        var g = function(){ return window.__mdlGarde; };
        var R0 = __modeles.MDL_REGL.garde; __modeles.MDL_REGL.garde = g;
        return Promise.all([__modeles.mdlClone('main-gantee', { garde:g }), __modeles.mdlFoule('main-gantee', 5, { garde:g })]).then(function(hs){
          var o = {};
          __modeles.mdlImage(1 / 60); o.vivant = __modeles.MDL.poignees.size;
          window.__mdlGarde = false;
          __modeles.mdlImage(1 / 60);
          o.apres = __modeles.MDL.poignees.size; o.libre = hs[0].libre && hs[1].libre;
          o.cache = Array.from(__modeles.MDL.cache.values()).filter(function(e){ return e.gltf; }).length;
          __modeles.MDL_REGL.garde = R0;
          // Couleurs du GLB (linéaires) remises en sRGB comme toutes celles du jeu ; reflets ; texture de couleur en sRGB
          var m = new THREE.MeshStandardMaterial({ color:new THREE.Color(.5, .5, .5), emissive:new THREE.Color(.2, 0, 0) }), s = new THREE.Group();
          s.add(new THREE.Mesh(new THREE.BufferGeometry(), m));
          mdlPreparer({ scene:s });
          o.r = m.color.r; o.e = m.emissive.r; o.env = m.envMapIntensity;
          o.envAttendu = (typeof HD_REGL !== 'undefined' ? HD_REGL.env : .55) * __modeles.MDL_REGL.env;
          m.dispose();
          return __modeles.modele('main-gantee').then(function(gl){
            var mat = null; gl.scene.traverse(function(c){ if (c.isMesh) mat = c.material; });
            o.srgb = mat.map && mat.map.encoding === THREE.sRGBEncoding; o.marque = !!mat.userData.mdl;
            return o;
          });
        });
      });
    } finally { J(function(){ __modeles.mdlLiberer(); }); }
    egal(r.vivant, 2, 'Gardées tant que la garde est vraie');
    ok(r.apres === 0 && r.libre, 'Libérées dès que la garde devient fausse');
    egal(r.cache, 0, 'Cache vidé quand il ne reste rien');
    ok(Math.abs(r.r - .7354) < .002 && Math.abs(r.e - .4845) < .002, 'Couleurs passées en sRGB : ' + r.r + ', ' + r.e);
    ok(Math.abs(r.env - r.envAttendu) < 1e-9, 'Reflets : envMapIntensity ' + r.env);
    ok(r.srgb && r.marque, 'Texture de couleur en sRGB, matériau marqué');
  });
  test('Modèles GLB : foule de 150 zombies (maillage proche, habits teints, frappe, touche puis marche, mort)', async () => {
    exiger(); propre();
    const la = await J(function(){ return fetch('modeles/zombie.glb', { method:'HEAD' }).then(function(r){ return r.ok; }, function(){ return false; }); });
    if (!la) ignorer('modeles/zombie.glb absent');
    let r;
    try {
      r = await J(dans(function(){
        return Promise.all([__modeles.mdlFoule('zombie', 150, { garde:null, maillages:['zombie'], habits:true, anim:'marche' }),
          __modeles.mdlClone('zombie', { garde:null, maillages:['zombie'], habits:true, anim:'marche' })]).then(function(hs){
          var f = hs[0], c = hs[1], o = {}, cu = f.cuite;
          o.anims = Object.keys(cu.info).sort().join(',');
          o.tris = f.meshes.reduce(function(n, m){ return n + m.geometry.index.count / 3; }, 0);
          o.mats = f.meshes.length;
          for (var i = 0; i < 150; i++){ var id = f.ajouter(); f.poser(id, (i % 15) * .8 - 6, 0, -3 - Math.floor(i / 15) * .8, 0, 1.15); f.habits(id, i % 2 ? 0x883322 : 0x223388, 0x333333); }
          var cas = f.caseDe[7];
          o.chemise = [f.chemise.array[cas * 3], f.chemise.array[cas * 3 + 2]];
          // Proches : frappe, touche puis reprise de la marche, mort qui reste au sol
          f.anim(1, 'frappe', { boucle:false, puis:'marche' });
          f.anim(2, 'touche', { boucle:false, puis:'marche', fondu:.1 });
          f.anim(3, 'mort', { boucle:false, fondu:.2 });
          for (var k = 0; k < 40; k++) f.maj(1 / 20);
          var s2 = f.etat[f.caseDe[2]], s1 = f.etat[f.caseDe[1]];
          o.reprise = s2.ci === cu.info.marche && s1.ci === cu.info.marche;
          o.mort = f.fini(3) && f.etat[f.caseDe[3]].ci === cu.info.mort;
          var b = banc(); b.s.add(f.objet);
          o.appels = dessiner(); o.glErr = renderer.getContext().getError();
          o.progs = renderer.info.programs.filter(function(p){ return String(p.cacheKey).indexOf('mdl-foule-habits') >= 0; }).every(function(p){ return !p.diagnostics || p.diagnostics.runnable; });
          // Habits : un seul zombie, chemise claire puis rouge, de face
          f.vider(); var z = f.ajouter(); f.poser(z, 0, -1.6, -1.2, 0, 1.15); b.c.position.set(0, .3, 1.2); b.c.lookAt(0, -.2, -1.2);
          f.anim(z, 'repos', { fondu:0 }); f.maj(0);
          f.habits(z, 0xffffff, 0xffffff); dessiner(); var p1 = pixels();
          f.habits(z, 0xff0000, 0xffffff); dessiner(); var p2 = pixels();
          var plein = 0, rouge = 0; for (var i = 0; i < p1.length; i += 4){ if (p1[i + 3] > 0) plein++; if (p1[i + 1] - p2[i + 1] > 15 && p2[i] >= p2[i + 1]) rouge++; }
          o.plein = plein; o.rouge = rouge;
          b.c.position.set(0, .3, 1.2); b.c.lookAt(0, .1, 0);
          // Copie : maillage loin caché, habits par uniformes, touche puis marche
          var vis = []; c.objet.traverse(function(m){ if (m.isMesh) vis.push(m.name + ':' + m.visible); });
          o.copieVis = vis.sort().join(',');
          c.habits(0xff0000, 0x00ff00);
          var mat = null; c.objet.traverse(function(m){ if (m.isMesh && m.visible) mat = m.material; });
          o.copieHab = mat.customProgramCacheKey() === 'mdl-habits';
          c.jouer('touche', { boucle:false, puis:'marche', fondu:.1 }); for (var k = 0; k < 20; k++) c.maj(1 / 20);
          o.copieReprise = c.actuelle === c.melangeur.existingAction(c.clip('marche'));
          f.liberer(); c.liberer();
          return o;
        });
      }));
    } finally { J(function(){ __modeles.mdlLiberer(); }); }
    egal(r.anims, 'court,frappe,marche,mort,repos,touche', 'Animations cuites');
    ok(r.tris > 4000 && r.tris < 4400, 'Maillage proche seulement : ' + r.tris + ' triangles');
    ok(Math.abs(r.chemise[0] - .2462) < .01 && Math.abs(r.chemise[1] - .016) < .005, 'Chemise en linéaire : ' + r.chemise);
    ok(r.reprise, 'Frappe et touche, puis la marche reprend');
    ok(r.mort, 'Mort : reste au bout');
    egal(r.appels, r.mats, 'Un appel de dessin par matériau pour 150 zombies');
    egal(r.glErr, 0, 'Aucune erreur WebGL');
    ok(r.progs, 'Nuanceur des habits compilé');
    ok(r.plein > 100 && r.rouge > 20, 'Chemise teinte en rouge (' + r.rouge + ' pixels sur ' + r.plein + ')');
    egal(r.copieVis, 'zombie:true,zombie_loin:false', 'Copie : maillage loin caché');
    ok(r.copieHab, 'Copie : habits par son matériau');
    ok(r.copieReprise, 'Copie : touche puis marche');
  });
})();
