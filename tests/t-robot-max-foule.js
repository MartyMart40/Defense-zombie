'use strict';
/* Tests du dossier 150 : vrais zombies 3D dans la foule du robot au maximum (js/89-robot-max-foule.js).
   Rien hors du maximum, repli sur les boîtes tant que le modèle n'est pas là, cibles du jeu inchangées, gonflé laissé en
   boîtes, sursaut et chute, libération en quittant, aucun tirage dans Math.random, niveau « léger ». */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __zf === "object" && typeof __modeles === "object" && typeof __style === "object" && typeof __styleHD === "object"') !== true) ignorer('Foule du maximum absente (js/89-robot-max-foule.js)');
    if (lire('typeof __mech === "object"') !== true) ignorer('Robot absent (js/39)');
  };
  const depart = 'function depart(){ __mech.mechStart(); plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }'
    + ' function semer(){ var cz = MECH_CAM.z, L = []; ["walker","walker","walker","walker","runner","runner","brute","bloater"].forEach(function(t, i){'
    + ' var z = spawnZombie(t); z.g.position.x = MECH.x - 6 + i * 1.7; z.g.position.z = cz - 12 - (i % 3) * 4; z.stopZ = 1e6; L.push(z); }); return L; }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); if (typeof __rmxp === 'object') __rmxp.rmxpChoisir('auto'); __style.styleSet('actuel'); visuals(1 / 30); });
  const sansScene = 'function compteFoule(){ var n = 0; scene.traverse(function(o){ if (/^zf-foule|^mdl-foule:zombie/.test(o.name || "")) n++; }); return n; }';

  test('Foule du maximum (modèles GLB) : rien hors du maximum (Amélioré dans le robot)', async () => {
    exiger(); reset();
    let r;
    try {
      r = J(new Function(depart + sansScene + '; return (' + function(){
        __style.styleSet('ameliore'); depart(); semer();
        for (var i = 0; i < 4; i++) visuals(1 / 30);
        return { actif: __zf.ZF.actif, dessines: __zf.ZF.dessines, foule: compteFoule(), charge: !!__modeles.mdlDeja('zombie') };
      } + ')();'));
    } finally { fin(); }
    egal(JSON.stringify(r), JSON.stringify({ actif: false, dessines: 0, foule: 0, charge: false }), 'Hors du maximum : pas de foule, rien chargé');
  });

  // Dans la page de tests, la boucle du jeu dessine le robot au maximum à chaque image : en rendu logiciel, une image prend
  // des dizaines de secondes et bloque tout. Les modèles sont donc lus et analysés avant d'entrer dans le robot (rapide, hors du
  // maximum le module ne garde que son cache), puis tout se fait sans rendre la main à la boucle, sauf des micro-tâches.
  const pret = () => J(function(){ var Z = __zf.ZF; return ['walker', 'runner', 'brute'].every(function(t){ return Z.h[t] || Z.casse[t]; }); });
  const microAttendre = async () => { for (let i = 0; i < 200; i++){ if (pret()) return true; await Promise.resolve(); } return pret(); };

  test('Foule du maximum (modèles GLB) : repli, vrais zombies, cibles inchangées, gonflé en boîtes, sursaut, chute, libération, aucun tirage', async () => {
    exiger(); reset();
    if (lire('isTouch') === true) ignorer('Robot au maximum au cell : seulement par ?ultra=1');
    const lus = await J(function(){ __modeles.mdlLiberer(); return Promise.all(['zombie', 'zombie-coureur', 'zombie-costaud'].map(function(n){ return __modeles.modele(n); })).then(function(g){ return g.every(Boolean); }); });
    if (!lus) ignorer('Modèles des zombies absents');
    J(function(){ __style.styleSet('ultra'); __styleHD.styleHDCharger(); if (typeof __rmxp === 'object') __rmxp.rmxpChoisir('complet'); });
    for (let i = 0; i < 50 && lire('__styleHD.HD.pret || __styleHD.HD.casse') !== true; i++) await new Promise(f => setTimeout(f, 100));
    if (lire('__styleHD.HD.pret') !== true){ fin(); ignorer('Haute définition pas prête (lib/three-hd.js)'); }
    // Encore là juste avant d'entrer (une poignée d'un test d'avant qui arrive en retard peut faire vider le cache) : sinon relus
    const relus = await J(function(){ return Promise.all(['zombie', 'zombie-coureur', 'zombie-costaud'].map(function(n){ return __modeles.modele(n); })).then(function(g){ return g.every(Boolean); }); });
    if (!relus){ fin(); ignorer('Modèles des zombies pas relus'); }
    let r0, r;
    try {
      // Première image : la foule n'est pas encore faite (promesse), les boîtes restent
      r0 = J(new Function(depart + '; return (' + function(){
        depart(); window.__zfL = semer(); visuals(1 / 30);
        return { max: styleRobotMax(), actif: __zf.ZF.actif, dessines: __zf.ZF.dessines, aplatis: __zf.ZF.aplatis };
      } + ')();'));
      if (!(await microAttendre())) ignorer('Foules des zombies pas prêtes');
      r = J(new Function(depart + sansScene + '; return (' + function(){
        var L = window.__zfL, Z = __zf.ZF, o = {};
        // Une image du robot au maximum coûte cher en rendu logiciel : seulement la copie des poses et notre écouteur
        var img = function(){ zInstSync(); __zf.zfImage(1 / 30); };
        var aimY = L.map(function(z){ return z.aimY; }).join(','), avant = hitMeshes.length;
        visuals(1 / 30); img();
        o.dessines = Z.dessines; o.aplatis = Z.aplatis > 0; o.types = Object.keys(Z.h).sort().join(','); o.casse = JSON.stringify(Z.casse) + ' ' + JOURNAL.slice(-3).join(' | ').slice(0, 300);
        if (o.types !== 'brute,runner,walker' || !Z.st.get(L[0])) return o;
        o.gonfle = !(Z.st.get(L[7]) && Z.st.get(L[7]).id >= 0);
        o.cibles = L.every(function(z){ return hitMeshes.indexOf(z.proxy) >= 0 && z.g.visible; }) && hitMeshes.length === avant && aimY === L.map(function(z){ return z.aimY; }).join(',');
        // Les copies des boîtes d'un marcheur dessiné par le modèle sont aplaties ; celles du gonflé non
        var st = Z.st.get(L[0]), vide = true, I = L[0].inst;
        for (var k = 0; k < I.length; k++){ var v = Z.slots[st.s0 + k]; if (v < 0) continue; var b = (v / 1048576) | 0, s = v - b * 1048576, a = zbList[b].im.instanceMatrix.array; for (var j = 0; j < 16; j++) if (a[s * 16 + j] !== 0) vide = false; }
        o.aplati = vide;
        o.foule = compteFoule() > 0;
        // Aucun tirage dans Math.random par notre code (le jeu, lui, tire dans visuals)
        var mr = Math.random, n = 0; Math.random = function(){ n++; return mr(); };
        try { for (var q = 0; q < 5; q++) __zf.zfImage(1 / 30); } finally { Math.random = mr; }
        o.tirages = n;
        // Coup reçu : sursaut ; mort : chute, puis il est lâché quand le jeu retire le corps
        damage(L[1], 1, false, L[1].g.position.clone()); img();
        o.touche = Z.st.get(L[1]).anim;
        kill(L[2], false, L[2].g.position.clone()); img();
        o.mort = Z.st.get(L[2]).anim; o.mortDessine = Z.st.get(L[2]).id >= 0;
        for (var i = 0; i < 100; i++) updateZombies(1 / 30); img();   // le corps est retiré à 2,8 s (petite foule)
        o.lache = [zombies.indexOf(L[2]) < 0, Z.st.get(L[2]).id < 0, Z.dessines, o.dessines - 1].join(',');
        // Ombres portées en complet
        o.ombres = Z.h.walker.meshes.every(function(m){ return m.castShadow; });
        // Léger : seulement le marcheur, au plus 40, sans ombre portée
        if (typeof __rmxp === 'object'){
          __rmxp.rmxpChoisir('leger'); img();
          o.legerNiv = Z.niv; o.legerTypes = __zf.ZF_REGL.niv.leger.types.join(','); o.legerMax = __zf.ZF_REGL.niv.leger.max;
          o.legerVieux = !Object.keys(Z.h).length; o.legerSimple = __zf.ZF_REGL.niv.leger.simple && !__zf.ZF_REGL.niv.leger.ombres;
        }
        // On quitte : tout est libéré, plus rien dans la scène
        __mech.mechQuit(); visuals(1 / 30); visuals(1 / 30);
        o.apres = { actif: Z.actif, h: Object.keys(Z.h).length, n: Z.nAct, foule: compteFoule() };
        return o;
      } + ')();'));
    } finally { fin(); J(function(){ delete window.__zfL; }); }
    ok(r0.max && r0.actif, 'Robot au maximum, foule active ' + JSON.stringify(r0));
    ok(r0.dessines === 0 && r0.aplatis === 0, 'Repli : tant que le modèle n\'est pas là, les boîtes restent');
    egal(r.types, 'brute,runner,walker', 'Trois types branchés en complet (' + r.casse + ')');
    if (r.tirages === undefined) return;
    egal(r.dessines, 7, 'Sept zombies dessinés par le modèle (le gonflé garde ses boîtes)');
    ok(r.gonfle, 'Gonflé : pas de modèle (ses pustules sont des points faibles du jeu)');
    ok(r.aplatis && r.aplati, 'Les copies des boîtes des zombies dessinés sont aplaties');
    ok(r.cibles, 'Cibles des tirs, visibilité des groupes et hauteur visée inchangées');
    ok(r.foule, 'Foule dans la scène');
    egal(r.tirages, 0, 'Aucun tirage dans Math.random');
    egal(r.touche, 'touche', 'Coup reçu : sursaut');
    egal(r.mort, 'mort', 'Mort : chute'); ok(r.mortDessine, 'Le mort reste dessiné par le modèle pendant sa chute');
    egal(r.lache, 'true,true,' + (r.dessines - 1) + ',' + (r.dessines - 1), 'Corps retiré par le jeu : le modèle le lâche');
    ok(r.ombres, 'Ombres portées en complet');
    if (r.legerNiv !== undefined){
      egal(r.legerNiv, 'leger', 'Niveau léger suivi');
      egal(r.legerTypes + '/' + r.legerMax, 'walker,runner,brute/40', 'Léger : les trois types, au plus 40');
      ok(r.legerVieux, 'Léger : les foules du niveau d\'avant libérées (refaites au niveau léger)'); ok(r.legerSimple, 'Léger : maillage simple, sans ombre portée');
    }
    egal(JSON.stringify(r.apres), JSON.stringify({ actif: false, h: 0, n: 0, foule: 0 }), 'Tout est libéré en quittant le robot');
  });
})();
