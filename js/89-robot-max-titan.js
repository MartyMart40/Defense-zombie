'use strict';
/* ================= Robot au maximum : le vrai Titan (dossiers 140 et 148, suite) ================= */
// Seulement quand styleRobotMax() est vrai. Le Titan des boss de carrefour et le Titan roi de la rue 9 (js/40-robot-monstres.js,
// js/40-robot-fin.js) sont dessinés avec le modèle animé modeles/titan.glb (docs/modeles-titan.md) au lieu de ses boîtes.
// Même mécanique que les monstres à parade (js/89-robot-max-monstres.js : chargement par le module js/83 seulement pour la
// rue d'un Titan, boîtes cachées par une liste d'instances vide, tout remis en quittant) : ce fichier ne donne que ses
// animations et ses lueurs. Le fichier pèse 4,4 Mo : il n'est demandé que pour une rue dont la file a un Titan, et pour la
// dernière rue (Titan roi) ; en léger (cell), ses textures de 2048 sont ramenées à 1024 et il ne porte pas d'ombre.
//   marche selon z.speed ; « rugit » à l'arrivée (mbBossIntro) ; « frappe » calée pour que l'impact (1,0 s du clip) tombe sur
//   la frappe au sol du jeu (z.stompT) et, devant le robot, sur chaque coup (z.atkT) ; « touche » mêlé faiblement quand il
//   prend un coup (z.flashT) ; « mort » jusqu'au bout : le jeu retire le corps après 2,8 s (moins dans une foule), le
//   modèle reste à terre le temps de finir (rien du jeu n'est gardé), puis s'enfonce.
//   Plaies et cœur qui battent, plus vite et plus fort quand il est blessé ; le cœur éclate à chaque coup reçu.
//   Couronne : seulement sur le Titan roi (z.finalBoss) ; la couronne en boîtes de js/78 est cachée avec les autres lueurs.
// La boîte de tir ne change pas : le cœur du modèle (5,55 à 5,85 m en marchant) tombe dans la boîte du cœur (4,9 à 6,1 m).
// La massue dépasse à droite de la boîte de tir (tirer dessus ne touche rien, comme avant le modèle).

const RXT_REGL = {
  on:true,
  echelle:1,
  marche:.95,                       // vitesse du Titan à laquelle « marche » joue à sa vitesse
  touche:.4,                        // poids de « touche » par-dessus la marche
  impact:1.0,                       // instant de l'impact dans « frappe » (s)
  // cœur (le point faible) : assez fort pour se lire au premier coup d'œil, comme le carré jaune des boîtes (dossier 148)
  lueur:{ plaies:1.2, plaiesBlesse:3, coeur:4.5, coeurBlesse:7, coeurTouche:11, couronne:3 }
};
const RXT = { coups:0, frappes:0 };

function rxtTitan(o, z, t, dt){
  const R = RXT_REGL, L = R.lueur, D = o.act.frappe ? o.act.frappe.getClip().duration : 2.21;
  const vie = z.maxHp > 0 ? clamp(z.hp / z.maxHp, 0, 1) : 1, blesse = 1 - vie;
  if (o.zInit !== z){ o.zInit = z; o.couronne = o.r.getObjectByName('couronne') || null; o.rugit = !z.dead && o.act.rugit && MECH_CAM.z - z.g.position.z > 60 ? o.act.rugit.getClip().duration : 0; o.flash = 0; o.stomp = z.stompT; o.atk = z.atkT; o.atkA = Math.max(.4, z.atkT || 1); o.apres = 0; }
  if (o.couronne) o.couronne.visible = !!z.finalBoss;
  o.rugit = Math.max(0, o.rugit - dt);
  // Coup reçu : « touche » une fois, mêlé faiblement (pas relancé tant qu'il joue)
  const tc = o.act.touche;
  if (z.flashT > 0 && !(o.flash > 0) && tc && !z.dead && (!tc.isRunning() || tc.time > tc.getClip().duration * .6)){
    tc.reset(); tc.setLoop(THREE.LoopOnce, 1); tc.clampWhenFinished = false; tc.setEffectiveWeight(R.touche); tc.play(); o.coeurK = 1;
  }
  o.flash = z.flashT;
  o.coeurK = Math.max(0, (o.coeurK || 0) - dt * 3);
  // Frappe au sol : le jeu remet z.stompT plus haut au moment du choc
  if (z.stompT > o.stomp + .5){ o.apres = D - R.impact; RXT.frappes++; }
  o.stomp = z.stompT;
  if (z.atkT > o.atk + .1){ o.atkA = Math.max(.4, z.atkT); RXT.coups++; }
  o.atk = z.atkT;
  o.apres = Math.max(0, o.apres - dt);
  const pres = z.g.position.z > z.stopZ - 30;
  if (z.dead){ if (tc) tc.stop(); rxmMortTitan(o); }
  else if (z.st === 'attack'){
    // Devant le robot : un coup toutes les z.atkT s ; le clip entier est joué d'un coup à l'autre, l'impact sur le coup
    const f = ((R.impact + (o.atkA - clamp(z.atkT, 0, o.atkA)) / o.atkA * D) % D) / D;
    rxmJouer(o, 'frappe', 'fixe', f);
  }
  else if (o.apres > 0) rxmJouer(o, 'frappe', 'fixe', (D - o.apres) / D);          // fin de la frappe au sol
  else if (pres && z.stompT > 0 && z.stompT <= R.impact) rxmJouer(o, 'frappe', 'fixe', (R.impact - z.stompT) / D); // il lève la massue
  else if (o.rugit > 0) rxmJouer(o, 'rugit', 'une', 1);
  else rxmJouer(o, 'marche', 'boucle', Math.max(.3, (z.speed || R.marche) / R.marche));
  // Lueurs : battement plus rapide quand il est blessé
  const bat = .5 + .5 * Math.sin(t * (3 + 5 * blesse)), mort = z.dead ? Math.max(0, 1 - (z.deadT || 0) / 2) : 1;
  rxmLueur(o, 'titan_plaies', (L.plaies + (L.plaiesBlesse - L.plaies) * blesse) * (.6 + .4 * bat) * mort);
  rxmLueur(o, 'titan_coeur', Math.max((L.coeur + (L.coeurBlesse - L.coeur) * blesse) * (.55 + .45 * bat), L.coeurTouche * o.coeurK) * mort);
  rxmLueur(o, 'titan_couronne_lueur', L.couronne * (.8 + .2 * bat) * mort);
}
// « mort » à sa vitesse (4 s) : le modèle reste comme cadavre après le retrait du corps par le jeu (genre « cadavre »)
function rxmMortTitan(o){
  if (!o.mort){ o.mort = true; o.mortV = 1; }
  rxmJouer(o, 'mort', 'une', 1);
}
try {
  if (typeof RXM_GENRES === 'object') RXM_GENRES.titan = { glb:'titan', anim:rxtTitan, on:() => RXT_REGL.on, cadavre:true, get echelle(){ return RXT_REGL.echelle; } };
} catch (e) { errNote(e); }

// Accès pour les tests automatiques et les captures
window.__rxt = { RXT, RXT_REGL, rxtTitan };
