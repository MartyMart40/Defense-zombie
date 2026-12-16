'use strict';
/* ================= Modèles 3D : foule animée (dossier 136, suite de js/83-modeles.js) ================= */
// mdlFoule(nom, n, options) : n copies animées d'un modèle à squelette (zombies), un appel de dessin par matériau.
// Voie choisie : poses cuites dans une texture d'os. Au premier appel, chaque animation est jouée une fois sur le
// modèle source et les matrices de tous ses os sont écrites, image par image (30 par seconde), dans une texture
// flottante (une ligne par image, 4 texels par os). Chaque instance ne porte plus que trois nombres : ligne de
// l'animation, ligne de l'animation d'avant (fondu) et poids du fondu. Le nuanceur (onBeforeCompile) lit les matrices
// des 4 os de chaque sommet dans la texture et mélange les deux images voisines (mouvement lisse, pas de saut de pose).
// Le processeur ne fait par image qu'avancer un temps et écrire 3 nombres par zombie ; rien n'est réenvoyé à la carte
// sauf ces 3 nombres. Mesures et comparaison avec un mélangeur par zombie : docs/modeles.md, essais/foule.html.

// Morceaux de nuanceur (remplacent les morceaux de peau de Three.js, qui ne servent pas aux InstancedMesh en r128)
const MDL_GLSL = {
  pars:[
    'uniform sampler2D mdlTex; uniform vec2 mdlTaille;',
    'attribute vec4 mdlOs; attribute vec4 mdlPoids; attribute vec3 mdlAnim;',
    'mat4 mdlLire(float r, float e){',
    '  float dx = 1.0 / mdlTaille.x; float x = (e * 4.0 + 0.5) * dx; float y = (r + 0.5) / mdlTaille.y;',
    '  return mat4(texture2D(mdlTex, vec2(x, y)), texture2D(mdlTex, vec2(x + dx, y)), texture2D(mdlTex, vec2(x + 2.0 * dx, y)), texture2D(mdlTex, vec2(x + 3.0 * dx, y)));',
    '}',
    'mat4 mdlPose(float p, float e){ float r = floor(p); float t = p - r; mat4 a = mdlLire(r, e); return t > 0.0001 ? a * (1.0 - t) + mdlLire(r + 1.0, e) * t : a; }',
    'mat4 mdlOsM(float e){ mat4 m = mdlPose(mdlAnim.x, e); return mdlAnim.z > 0.001 ? m * (1.0 - mdlAnim.z) + mdlPose(mdlAnim.y, e) * mdlAnim.z : m; }'
  ].join('\n'),
  base:[
    'mat4 mdlPeau = mdlOsM(mdlOs.x) * mdlPoids.x;',
    'if (mdlPoids.y > 0.0) mdlPeau += mdlOsM(mdlOs.y) * mdlPoids.y;',
    'if (mdlPoids.z > 0.0) mdlPeau += mdlOsM(mdlOs.z) * mdlPoids.z;',
    'if (mdlPoids.w > 0.0) mdlPeau += mdlOsM(mdlOs.w) * mdlPoids.w;'
  ].join('\n'),
  normale:'objectNormal = (mdlPeau * vec4(objectNormal, 0.0)).xyz;\n#ifdef USE_TANGENT\nobjectTangent = (mdlPeau * vec4(objectTangent, 0.0)).xyz;\n#endif',
  sommet:'transformed = (mdlPeau * vec4(transformed, 1.0)).xyz;'
};
const MDL_FOULE_U = new WeakMap();   // matériau → uniformes de sa foule
// Même texte de fonction pour tous les matériaux : Three.js partage le programme (customProgramCacheKey)
function mdlFouleCompile(sh){
  const u = MDL_FOULE_U.get(this); if (!u) return;
  sh.uniforms.mdlTex = u.mdlTex; sh.uniforms.mdlTaille = u.mdlTaille;
  const hab = u.habits && !this.isMeshDepthMaterial && !this.isMeshDistanceMaterial;
  sh.vertexShader = sh.vertexShader
    .replace('#include <skinning_pars_vertex>', MDL_GLSL.pars + (hab ? '\nattribute vec3 mdlChemise; attribute vec3 mdlPantalon; varying vec3 vMdlC; varying vec3 vMdlP;' : ''))
    .replace('#include <begin_vertex>', '#include <begin_vertex>' + (hab ? '\nvMdlC = mdlChemise; vMdlP = mdlPantalon;' : ''))
    .replace('#include <skinbase_vertex>', MDL_GLSL.base)
    .replace('#include <skinnormal_vertex>', MDL_GLSL.normale)
    .replace('#include <skinning_vertex>', MDL_GLSL.sommet);
  if (hab) mdlHabitsFrag(sh);
}
// Le programme dépend des habits : la clé le dit (le texte de mdlFouleCompile est le même pour tous)
function mdlCleFoule(){ return 'mdl-foule'; }
function mdlCleFouleHabits(){ return 'mdl-foule-habits'; }

/* ---------- Cuisson des poses ---------- */
// Ligne 0 : pose de repos. Puis, pour chaque animation, n + 1 lignes (de 0 à la durée comprise).
function mdlCuire(prep, clips){
  if (prep.foule) return prep.foule;
  const E = prep.entrees, nE = E.length, W = nE * 4, lim = MDL_REGL.foule.texMax;
  const lignes = f => 1 + clips.reduce((s, c) => s + Math.max(1, Math.ceil(c.duration * f)) + 1, 0);
  let fps = MDL_REGL.foule.fps;
  while (lignes(fps) > lim && fps > 4) fps = Math.floor(fps * .75);
  const H = lignes(fps), data = new Float32Array(W * H * 4), ligne = W * 4;
  const sauve = [];
  prep.racine.traverse(o => sauve.push([o, o.position.clone(), o.quaternion.clone(), o.scale.clone()]));
  const remettre = () => { sauve.forEach(s => { s[0].position.copy(s[1]); s[0].quaternion.copy(s[2]); s[0].scale.copy(s[3]); }); prep.racine.updateMatrixWorld(true); };
  mdlMatrices(prep, data, 0);
  const info = { repos:{ deb:0, n:0, duree:0 } }, mx = new THREE.AnimationMixer(prep.racine);
  let r = 1;
  clips.forEach(c => {
    if (r + 1 > H) return;
    remettre();
    const n = Math.max(1, Math.ceil(c.duration * fps)), a = mx.clipAction(c);
    a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; a.play();
    for (let k = 0; k <= n; k++){ mx.setTime(c.duration * k / n); mdlMatrices(prep, data, (r + k) * ligne); }
    a.stop(); mx.uncacheAction(c);
    info[c.name] = { deb:r, n, duree:Math.max(c.duration, 1e-3) };
    r += n + 1;
  });
  mx.stopAllAction(); mx.uncacheRoot(prep.racine);
  remettre();
  const tex = new THREE.DataTexture(data, W, H, THREE.RGBAFormat, THREE.FloatType);
  tex.minFilter = tex.magFilter = THREE.NearestFilter; tex.generateMipmaps = false; tex.needsUpdate = true;
  return (prep.foule = { tex, W, H, fps, info, nE });
}

/* ---------- 3. Foule ---------- */
// options : parent, anim (animation de départ, sinon la pose de repos), ombres (vrai), auto (vrai), garde,
//   maillages (noms des maillages pris : ['zombie'] ou ['zombie_loin']), habits (vrai : teinte de la chemise et du pantalon).
// Poignée : en plus de celle des instances (ajouter, poser, matrice, teinter, cacher, montrer, retirer, vider, liberer) :
//   anim(id, nom, { fondu, boucle, vitesse, temps, puis }), fini(id) (animation sans boucle arrivée au bout),
//   habits(id, chemise, pantalon), maj(dt), cuite. « puis » : animation reprise au bout d'une animation sans boucle.
function mdlFoule(nom, n, o){
  o = o || {};
  const gen = MDL.gen;
  return modele(nom).then(g => {
    if (!g || gen !== MDL.gen) return null;
    const rendu = mdlRenduJeu();
    if (rendu && rendu.capabilities && !rendu.capabilities.floatVertexTextures){ console.warn('Foule : textures flottantes absentes dans les nuanceurs'); return null; }
    return mdlCalme(() => {
      const prep = mdlPrep(nom, o.maillages); if (!prep) return null;
      const cuite = mdlCuire(prep, g.animations || []);
      const h = { type:'foule', nom:mdlNom(nom), objet:new THREE.Group(), meshes:[], materiaux:[], geos:[], cuite, libre:false };
      h.objet.name = 'mdl-foule:' + h.nom;
      const N = Math.max(1, n | 0), anim = new THREE.InstancedBufferAttribute(new Float32Array(N * 3), 3);
      anim.setUsage(THREE.DynamicDrawUsage); h.animAttr = anim;
      const par = [{ attr:anim, taille:3 }];
      if (o.habits){
        h.chemise = new THREE.InstancedBufferAttribute(new Float32Array(N * 3).fill(1), 3); h.pantalon = new THREE.InstancedBufferAttribute(new Float32Array(N * 3).fill(1), 3);
        par.push({ attr:h.chemise, taille:3 }, { attr:h.pantalon, taille:3 });
      }
      mdlCases(h, N, par);
      const u = { mdlTex:{ value:cuite.tex }, mdlTaille:{ value:new THREE.Vector2(cuite.W, cuite.H) }, habits:!!o.habits };
      const ombres = o.ombres === undefined ? MDL_REGL.ombres : !!o.ombres, depart = o.anim && cuite.info[o.anim] ? o.anim : 'repos';
      const prof = new THREE.MeshDepthMaterial({ depthPacking:THREE.RGBADepthPacking }), dist = new THREE.MeshDistanceMaterial();
      [prof, dist].forEach(m => { MDL_FOULE_U.set(m, u); m.onBeforeCompile = mdlFouleCompile; m.customProgramCacheKey = mdlCleFoule; h.materiaux.push(m); });
      prep.parts.forEach(p => {
        const geo = new THREE.BufferGeometry();
        Object.keys(p.at).forEach(k => geo.setAttribute(k, p.at[k]));
        geo.setAttribute('mdlAnim', anim); geo.setIndex(p.index);
        if (o.habits){ geo.setAttribute('mdlChemise', h.chemise); geo.setAttribute('mdlPantalon', h.pantalon); }
        geo.boundingSphere = p.fixe.boundingSphere ? p.fixe.boundingSphere.clone() : null;
        const mat = p.mat.clone(); MDL_FOULE_U.set(mat, u); mat.onBeforeCompile = mdlFouleCompile; mat.customProgramCacheKey = o.habits ? mdlCleFouleHabits : mdlCleFoule;
        const m = mdlInstMesh(h, geo, mat, ombres);
        m.customDepthMaterial = prof; m.customDistanceMaterial = dist;
        h.meshes.push(m); h.geos.push(geo); h.materiaux.push(mat); h.objet.add(m);
      });
      // Nouvelle instance : animation de départ, décalée (nombre d'or, pas de hasard) pour que la foule ne marche pas au pas
      h.nouvelle = (c, id) => {
        const ci = cuite.info[depart];
        h.etat[c] = { ci, t:(id * .618034 % 1) * ci.duree, v:1, boucle:true, pi:null, pt:0, pv:1, pb:true, f:0, fd:0, puis:null };
        if (h.chemise){ h.chemise.array.fill(1, c * 3, c * 3 + 3); h.pantalon.array.fill(1, c * 3, c * 3 + 3); }
        h.ecrire(c);
      };
      const pos = (ci, t, boucle) => {
        if (!ci.n) return ci.deb;
        let x = t / ci.duree; x = boucle ? x - Math.floor(x) : Math.min(Math.max(x, 0), 1);
        return ci.deb + x * ci.n;
      };
      h.ecrire = c => {
        const s = h.etat[c], a = anim.array; if (!s) return;
        a[c * 3] = pos(s.ci, s.t, s.boucle);
        if (s.pi && s.f > 0){ a[c * 3 + 1] = pos(s.pi, s.pt, s.pb); a[c * 3 + 2] = s.f / s.fd; }
        else { a[c * 3 + 1] = 0; a[c * 3 + 2] = 0; }
      };
      h.anim = (id, nomA, op) => {
        const c = id >= 0 && id < N ? h.caseDe[id] : -1, ci = cuite.info[nomA]; if (c < 0 || !ci) return false;
        op = op || {};
        const s = h.etat[c], f = op.fondu === undefined ? MDL_REGL.fondu : op.fondu;
        s.puis = op.boucle === false && op.puis && cuite.info[op.puis] ? { nom:op.puis, fondu:f } : null;
        if (s.ci === ci && op.temps === undefined && !(s.boucle === false && s.t >= ci.duree)){ s.v = op.vitesse === undefined ? s.v : op.vitesse; s.boucle = op.boucle !== false; return true; }
        if (f > 0 && s.ci !== cuite.info.repos){ s.pi = s.ci; s.pt = s.t; s.pv = s.v; s.pb = s.boucle; s.f = s.fd = f; } else { s.pi = null; s.f = 0; }
        s.ci = ci; s.t = op.temps || 0; s.v = op.vitesse === undefined ? 1 : op.vitesse; s.boucle = op.boucle !== false;
        h.ecrire(c); anim.needsUpdate = true;
        return true;
      };
      const _hc = new THREE.Color();
      h.habits = (id, chemise, pantalon) => {
        const c = id >= 0 && id < N ? h.caseDe[id] : -1; if (c < 0 || !h.chemise) return;
        mdlLin(chemise, _hc).toArray(h.chemise.array, c * 3); mdlLin(pantalon, _hc).toArray(h.pantalon.array, c * 3);
        h.chemise.needsUpdate = h.pantalon.needsUpdate = true;
      };
      h.fini = id => { const c = id >= 0 && id < N ? h.caseDe[id] : -1, s = c >= 0 ? h.etat[c] : null; return !!s && !s.boucle && s.t >= s.ci.duree; };
      h.maj = dt => {
        dt = dt || 0;
        for (let c = 0; c < h.nVis; c++){
          const s = h.etat[c]; if (!s) continue;
          s.t += dt * s.v;
          if (!s.boucle && s.t > s.ci.duree) s.t = s.ci.duree;
          if (s.f > 0){ s.pt += dt * s.pv; s.f -= dt; if (s.f <= 0){ s.f = 0; s.pi = null; } }
          if (s.puis && s.t >= s.ci.duree){ const p = s.puis; s.puis = null; h.anim(h.idDe[c], p.nom, { fondu:p.fondu }); }
          h.ecrire(c);
        }
        if (h.nVis) anim.needsUpdate = true;
      };
      h.liberer = () => {
        if (h.libre) return; h.libre = true;
        MDL.poignees.delete(h);
        if (h.objet.parent) h.objet.parent.remove(h.objet);
        h.meshes.forEach(m => m.dispose());
        h.geos.forEach(x => x.dispose());
        h.materiaux.forEach(m => { MDL_FOULE_U.delete(m); m.dispose(); });
        h.meshes.length = h.geos.length = h.materiaux.length = 0;
      };
      return mdlPoignee(h, o);
    });
  }).catch(e => { errNote(e); return null; });
}

if (typeof window === 'object' && window.__modeles) Object.assign(window.__modeles, { mdlFoule, mdlCuire, MDL_GLSL });
