'use strict';
/* Tests du dossier 133 : robot au maximum, l'image et la rue (js/87-robot-max.js, js/87-robot-max-rue.js) */
(function(){
  if (typeof test !== 'function' || typeof TESTS === 'undefined') return;
  const exiger = () => {
    if (lire('typeof __rmx === "object" && typeof __rmxr === "object" && typeof __style === "object" && typeof __style.styleRobotMax === "function"') !== true) ignorer('Robot au maximum absent (js/87)');
    if (lire('typeof __mech === "object"') !== true) ignorer('Robot absent (js/39)');
    if (lire('typeof isTouch !== "undefined" && !isTouch') !== true) ignorer('Robot au maximum : ordi seulement');
  };
  const depart = 'function depart(){ __mech.mechStart(); plan.queue = []; spawnT = 1e9; clearZombies(); if (typeof __mb === "object") __mb.MB.waveT = 1e9; S.bar = S.barMax = 1e9; }';
  const fin = () => J(function(){ if (__mech.MECH.on) __mech.mechQuit(); __style.styleSet('actuel'); visuals(1 / 30); });

  // Sans Haute définition prête (le chargement de lib/three-hd.js et de l'image HDR est asynchrone), on force le prêt
  // en appelant le chargement puis en attendant ; si rien n'est prêt, le test est ignoré.
  test('Robot au maximum : seulement avec Ultra dans le robot ; tout est retiré en quittant ; aucun tirage', async () => {
    exiger(); reset();
    J(function(){ __style.styleSet('ultra'); __styleHD.styleHDCharger(); });
    for (let i = 0; i < 40 && lire('__styleHD.HD.pret || __styleHD.HD.casse') !== true; i++) await new Promise(r => setTimeout(r, 100));
    if (lire('__styleHD.HD.pret') !== true) { fin(); ignorer('Haute définition pas prête (lib/three-hd.js)'); }
    // La lumière HDR (image hdri/) arrive aussi plus tard : on l'attend pour juger l'habitacle
    J(function(){ visuals(1 / 30); __style.styleRendu(); });
    for (let i = 0; i < 60 && lire('!!__styleHD.HD.env') !== true; i++) await new Promise(r => setTimeout(r, 100));
    let r;
    try {
      r = J(new Function(depart + '; return (' + function(){
        var o = {};
        // Hors du robot (le toit en Ultra) : rien du maximum
        visuals(1 / 30); __style.styleRendu();
        o.toitMax = __style.styleRobotMax(); o.toitRmx = __rmx.RMX.actif; o.toitObj = __rmxr.RMXR.objets.length;
        // Amélioré dans le robot : rien non plus
        __style.styleSet('ameliore'); depart();
        for (var i = 0; i < 3; i++){ visuals(1 / 4); __style.styleRendu(); }
        o.amMax = __style.styleRobotMax(); o.amObj = __rmxr.RMXR.objets.length;
        __mech.mechQuit();
        // Ultra dans le robot : le maximum, sans un seul tirage dans Math.random
        __style.styleSet('ultra'); depart();
        for (var k = 0; k < 6; k++){ visuals(1 / 4); __style.styleRendu(); }
        // Le jeu lui-même tire (feux, secousses) : on ne compte que le maximum, refait de zéro
        __rmxr.rmxrRetirer(); if (typeof __decor === 'object') __decor.decorRetirer();
        var mr = Math.random, n = 0;
        Math.random = function(){ n++; return mr(); };
        try {
          __rmxr.rmxrMaj(); __rmx.rmxImage(1 / 4); __style.styleRendu();
          if (typeof __decor === 'object') __style.styleCalme(__decor.decorMaj);
          __style.styleCalme(__styleHD.styleHDNuit);
        } finally { Math.random = mr; }
        o.tirages = n;
        o.max = __style.styleRobotMax(); o.hd = __style.styleHD(); o.rmx = __rmx.RMX.actif;
        o.obj = __rmxr.RMXR.objets.length; o.mats = __styleHD.HD.mats.length;
        o.env = vmScene.environment !== null; o.vmPasse = !!(__rmx.RMX.vmPass && __rmx.RMX.vmPass.enabled);
        o.fait = __rmx.RMX.vmFait || __rmx.RMX.vmPass && __rmx.RMX.vmPass.enabled;
        mechPause(); visuals(1 / 30); var b = document.getElementById('mkStyle'); o.btn = b ? b.textContent : ''; mechResume();
        // Rue suivante : le décor est refait pour la nouvelle rue
        var vieux = __rmxr.RMXR.objets[0];
        __mech.MECH.street++; S.wave = __mech.MECH.street; __mech.mechStreet(false);
        for (k = 0; k < 3; k++){ visuals(1 / 4); __style.styleRendu(); }
        o.neuf = __rmxr.RMXR.objets.length > 0 && __rmxr.RMXR.objets[0] !== vieux && !vieux.parent;
        // On quitte : tout est retiré
        __mech.mechQuit();
        for (k = 0; k < 3; k++){ visuals(1 / 4); __style.styleRendu(); }
        o.apres = { obj:__rmxr.RMXR.objets.length, rmx:__rmx.RMX.actif, env:vmScene.environment, vm:__rmx.RMX.vmPass ? __rmx.RMX.vmPass.enabled : false,
          pr:__rmx.RMX.pr, sauve:__rmx.RMX.sauve, lum:__rmx.RMX.vmLum.length, prof:__rmx.RMX.prof, texs:__rmxr.RMXR.texs.length, faux:__rmx.RMX.faux.length, ciel:!!__rmx.RMX.cielMat };
        o.toitHD = __style.styleHD(); o.btnToit = document.getElementById('btnStyle').textContent;
        return o;
      } + ')();'));
    } finally { fin(); }
    ok(!r.toitMax && !r.toitRmx && r.toitObj === 0, 'Toit en Ultra : rien du maximum du robot ' + JSON.stringify([r.toitMax, r.toitRmx, r.toitObj]));
    ok(!r.amMax && r.amObj === 0, 'Robot en Amélioré : rien du maximum');
    ok(r.max && r.hd && r.rmx, 'Robot en Ultra : maximum actif, chaîne Haute définition comprise ' + JSON.stringify([r.max, r.hd, r.rmx]));
    ok(r.obj > 10 && r.mats > 20, 'Rue chargée et matériaux physiques : ' + r.obj + ' objets, ' + r.mats + ' matériaux');
    ok(r.env && r.vmPasse, 'Habitacle dans l\'image, avec la lumière HDR ' + JSON.stringify([r.env, r.vmPasse]));
    egal(r.tirages, 0, 'Aucun tirage dans Math.random par le rendu du maximum');
    ok(/maximum dans le robot/.test(r.btn), 'Bouton Style de la Pause du robot : ' + r.btn);
    ok(r.neuf, 'Nouvelle rue : décor refait, l\'ancien retiré');
    egal(JSON.stringify(r.apres), JSON.stringify({ obj:0, rmx:false, env:null, vm:false, pr:0, sauve:null, lum:0, prof:false, texs:0, faux:0, ciel:false }), 'Tout est retiré en quittant le robot');
    ok(r.toitHD && r.btnToit === 'Style : Ultra', 'De retour au toit : Ultra, bouton sans mention du robot (' + r.btnToit + ')');
  });
})();
