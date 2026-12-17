# Mode robot : « Robot de combat »

## Concept
On pilote un mech à deux pattes, vue du cockpit : minigun au bras gauche, lance-roquettes au bras droit. Le robot marche de rue en rue (les villes à la suite) et des bibites arrivent du bout de la rue et des ruelles, jamais de derrière (dossier 105). Ouvert dès le départ (avant : débloqué en tombant au mode infini ; changé à la demande de Martin le 2026-11-04).

**Une fin qu'on peut gagner (dossier 102, décidé avec Martin).** Une course = 9 rues. Au bout de chaque rue, un carrefour fait choisir la rue suivante. Au milieu de la rue 9 arrive le boss final, le « Titan roi » ; le bout de la rue reste fermé tant qu'il vit. Le battre : écran « Course réussie » (rues, zombies abattus, temps, prime de victoire, ferraille) avec « Tour suivant » et « Retour au garage ». Chaque victoire débloque le tour suivant : mêmes 9 rues, zombies plus forts, plus de ferraille. On choisit son tour au garage (◀ Tour N ▶, parmi ceux débloqués). Pendant la course : « Rue 4 sur 9 · Tour 1 » en haut à gauche. Le but après la dixième course : monter de tour.

## Fichiers
| Fichier | Contenu |
|---------|---------|
| `js/39-robot.js` | Robot, cockpit, armes, surchauffe, garage (améliorations permanentes en ferraille), rues, commandes ordi et cell, inscription du mode (`Jeu.mode('robot')`) |
| `js/40-robot-monstres.js` | Bibites monstrueuses (rôdeur, araignée, abomination), 3 boss avec barre de vie, vagues du bout de la rue et des ruelles, carrefours pour choisir la rue suivante |
| `js/40-robot-fin.js` | Course de 9 rues : boss final, victoire, tours (force, ferraille, prime), choix du tour au garage, progression affichée (`MECH_FIN`, profil `P.mechFin`) |
| `js/40-robot-habitacle.js` | Habitacle complet (vitre, tableau de bord, écrans, manettes et mains du pilote), jambes qui marchent, balancement des pas, réglage « Habitacle » de la Pause (dossier 105). Seulement visuel |
| `js/67-robot-style.js` | Style graphique Amélioré dans le robot (dossier 114) : ombres des jambes, bouton « Style » dans la Pause du robot. Le reste est dans `js/57-graphismes.js`. Seulement visuel |
| `js/70-robot-sons.js` | Sons de la machine (dossier 116) : pas sur le vrai pied, fond du moteur, armes vues de l'intérieur, tableau de bord, moments. Seulement sonore |
| `js/70-robot-sons-monstres.js` | Sons des trois monstres à parade (dossier 121), coupés de `js/70-robot-sons.js` au dossier 125 sans changer un son |
| `js/73-robot-monstres2.js` | Trois monstres à la taille du robot, chacun avec sa parade (dossier 119) : Bélier, Grappin, Mortier vivant ; annonce à la première rencontre (`P.mr2Vus`), alertes sans son, monstre de la rue suivante au carrefour, « Monstres rencontrés » au garage ; détails des modèles (dossier 125, `mr2Deco`) |
| `js/78-robot-monstres-fx.js` | Effets des trois monstres à parade (dossier 125) : poussière, briques, traînées, fissures et bave sur la vitre, acide, anneau qui se resserre sur le cercle de l'obus. Seulement visuel |
| `js/50-robot-sauvegarde.js` | Course gardée au début de chaque rue ; « ▶ Continuer le robot » sur l'écran titre reprend au début de la rue |
| `js/75-robot-choc.js` | Dossier 145 : le robot écrase les zombies et percute les gros au prix de son blindage ; autos, caisses et barils cassent sous ses pieds et sous ses tirs (`RC_REGL`) |
| `tests/t-robot.js`, `tests/t-robot2.js`, `tests/t-robot-sauvegarde.js`, `tests/t-robot-fin.js`, `tests/t-robot-habitacle.js`, `tests/t-robot-style.js`, `tests/t-robot-sons.js`, `tests/t-robot-monstres2.js`, `tests/t-robot-monstres-fx.js`, `tests/t-robot-choc.js` | Tests |

## Chiffres actuels
- Rue de 140 m (`MECH_LEN`). Course de 9 rues. Boss aux rues 3 et 6, boss final à la rue 9.
- Blindage 1 500, +250 et réparation à chaque rue.
- Courbe (dossier 102, `MECH_COURBE` dans `js/39-robot.js`) : la force d'une rue suit un indice e = 3 + 0,7 × (rue - 1) qui remplace le numéro de la rue dans tous les calculs (nombre et sorties des zombies, vie, dégâts, force des armes, ferraille). La rue 1 vaut l'ancienne rue 3, la rue 9 l'ancienne rue 8,6. Avant : e = rue (rues 1 à 3 sans aucun dégât, puis un mur ×7 à la rue 6).
- Armes ×2,4, puis +16 % par point de e ; zombies +22 % de vie et +12 % de dégâts par point de e, fois la montée `MECH_RAMPE` (1,2 à e = 1, +0,2 par point, 2,6 à partir de e = 8 ; entre deux points, la valeur entre les deux).
- Tours (`MECH_FIN`, `js/40-robot-fin.js`) : vie des zombies ×1,35 et dégâts ×1,2 par tour (tour 3 : ×1,82 et ×1,44) ; ferraille +15 % par tour ; prime de victoire 1 000 ⚙ × tour. Toute la ferraille du robot ×0,8 (`ferBase`).
- Boss final : un Titan de la rue 9 (même vie, dégâts ×1,2, ×3 de récompense) ; il apparaît à 45 % de la rue, 70 m devant, s'arrête à 22 m et frappe le sol de là (onde de choc, 35 % de ses dégâts toutes les 5 s environ). À mi-vie, il appelle une vague. Pendant le combat, la horde est réduite de moitié (en vie à la fois et sorties) et ne devient plus plus forte (pas de renfort de plus). Mesuré avant ces deux règles : au corps à corps, le Titan enlevait 400 de blindage par seconde et la horde complète tuait le robot en 13 s, même avec 20 000 ⚙ au garage.
- Carrefour (réparé au dossier 102) : la fin de rue de `js/39-robot.js` ne lance plus le fondu quand `js/40-robot-monstres.js` est là ; c'est le carrefour qui le lance après le choix. Ferraille des rues : ruelles ×1,5 (×2 avant), nid et orage ×1,25 (×1,5 avant). Si le verrouillage de la souris arrive après l'ouverture d'un panneau du robot, il est relâché (sinon les boutons ne recevaient pas les clics).
- Sauvegarde : `P.mechFin = { tour, wins, choix }` (meilleur tour réussi, courses réussies, tour choisi ; une vieille sauvegarde donne 0, 0, 1). La course en cours (`dt_mech_partie`) garde aussi `tour` et `temps` (sans eux : tour 1).
- La ville tirée au carrefour n'est que le décor : elle ne change plus la force des zombies ni la ferraille (2026-11-12 ; avant, une rue au Port frappait 5 fois plus fort qu'une rue à Saint-Clou, au hasard).
- Renforts (2026-11-12) : quand la horde d'une rue est épuisée, elle se reforme 35 % plus forte (vie et dégâts) à chaque fois ; à partir du 2e renfort, elle ne rapporte plus ni ferraille ni expérience. Mesuré avant : rester au début de la rue 1 tuait 1 400 zombies en 6 minutes sans perdre de blindage.
- Crachats (2026-11-12) : un cracheur vise le robot là où il est ; un pas de côté de plus de 2,6 m l'esquive (`SPIT_ESQUIVE`, `js/18-zombies-types.js`). Avant, chaque crachat touchait à coup sûr, peu importe où était le robot : c'était sa plus grosse source de dégâts.
- Les armes du robot gardent leurs dégâts d'avant le renforcement des armes du toit (facteur `k` dans `MECH_W`). Le canon électromagnétique a gagné son onde de choc en couloir (comme sur le toit).
- Vagues toutes les 18 s (28 avant le dossier 105), du bout de la rue et des ruelles.
- Garage : 9 améliorations permanentes (blindage, dégâts et refroidissement de la minigun, dégâts, cadence et salve des roquettes, jambes, réparation, nanorobots) et 5 armes de plus (lance-flammes lourd, laser lourd, lance-grenades, arc électrique, canon électromagnétique).

## Essai de Martin (2026-11-13)
« Les zombies nous apparaissent dessus et beaucoup trop proche. Juste à tirer sur le plancher avec les roquettes en avançant et on clenche les premières maps. Les petits zombies sont chiants à tirer avec le cellulaire, sur ordinateur c'est mieux. »
- (Remplacé au dossier 105 : plus rien derrière.) Vagues de tous les côtés : derrière à 34 à 50 m, ruelles à 30 à 55 m devant (`MB_LOIN`, `js/40-robot-monstres.js`). Avant : 16 à 30 m derrière, 10 à 32 m devant.
- Bras droit : chargeur qui se refait (`ch`, `rg` dans `MECH_W`). Roquettes : 4, une aux 1,6 s. Lance-grenades : 8, une aux 0,6 s. La jauge du bas montre le chargeur (rouge quand il est vide). L'amélioration de cadence raccourcit aussi la recharge.
- Aide à la visée au cell seulement (`MECH_ASSIST` = 0,075 radian, environ 4 degrés) : le tir part vers le zombie le plus près du réticule, la vue ne bouge pas. Rien à la souris.
- Premières rues : `MECH_RAMPE` commence à 1,2 (1 avant) et les zombies sortent plus serrés (0,42 s moins 0,04 par rue ; 0,55 avant).
- Les tourelles du toit ne s'affichent plus dans la rue du robot (ni dans le RTS) : `defSurToit`, `js/17-defenses.js`.

## Simulateur (2026-11-13, tâche 95)
`node outils/simulateur.js robot [joueurs] [graine]` fait jouer un robot-joueur (`outils/sim-bot-robot.js`) par les vraies commandes du robot : profil neuf par niveau, banc du garage à ferraille égale, progression course après course. Le banc complet prend environ 1 h 30. Mesures à 3 graines par ligne : le hasard d’une course reste d’environ une rue.
- Profil neuf : rues 1 à 3 sans dégâts (26 s chacune), mur à la rue 5 ou 6 (142 zombies en vie, renforts sans fin, Béhémoth). Dégâts par rue du joueur moyen : 0, 0, 16, 147, 607, puis 4 100. Le joueur tombe vers la rue 5 quel que soit son niveau : c’est le garage qui fait progresser, pas l’adresse.
- Une course rapporte 1 500 à 2 300 ⚙ au début, puis 7 000 à 15 000 avec du garage. Le décollage arrive vers la course 4 ou 5 (environ 8 000 ⚙ dépensés). Tout le garage (59 428 ⚙) est payé en 9 ou 10 courses ; ensuite la ferraille s’empile sans rien à acheter.
- Garage : aucune ligne seule ne passe le mur (4,9 à 6 rues à n’importe quel budget) ; le mélange des améliorations, si (9,5 rues à 7 500 ⚙, 13,9 à 20 000 ⚙).
- Surchauffe : 0,011 par balle (0,0065 avant). La minigun surchauffe après environ 12 s de tir sans arrêt, jamais avec le refroidissement au niveau 8. Avant, elle surchauffait après 55 s et le refroidissement ne servait à rien. Coût : un profil neuf perd environ une rue (5,8 à 4,9). Pour adoucir : essayer 0,009.
- Canon électromagnétique : un tir aux 1,9 s (1,3 avant). Il menait à 14 rues à 7 500 ⚙ contre 9 pour le reste. Arc électrique : un tir aux 0,18 s (0,35 avant).
- Bogue trouvé (corrigé au dossier 102) : le carrefour n’apparaît jamais. `mechStep` (js/39) lance le fondu dans la même image où le robot passe le bout de la rue, donc le crochet de js/40 ne voit jamais la fin de rue. Avec le carrefour (ruelles à ferraille ×2), le joueur moyen gagne 3 809 ⚙ par course au lieu de 1 540. À corriger dans le dossier « fin gagnable ».
- À équilibrer : lance-flammes lourd (k 1,2 mesuré : 10,1 rues à 7 500 ⚙ ; il faut changer `tests/t-equilibrage.js` en même temps), lance-grenades et arc encore sous « toujours le moins cher » ; canon très fort une fois tout le garage acheté (23 à 27 rues contre 15,7) ; blindage et nanorobots valent peu seuls ; un but après la course 10.

## Fin gagnable : mesures (dossier 102, 2026-11-13)
Simulateur, 3 graines par ligne, mêmes graines avant et après.
- Lance-flammes lourd : k 1,2 (0,76 avant), mesuré au dossier 95 : un vrai choix au garage.
- Profil neuf, joueur moyen : tombe à la rue 5,5 (5 à 5,9) ; avant 5,8 sur une course sans fin. Dégâts par rue : 11, 76, 961, 760, 2 052, 2 057 (avant : 0, 0, 16, 147, 607, puis 4 100). Débutant : 3,6 rues ; bon : 4,2 (le robot-joueur « bon » ne fait pas mieux que le moyen sur un profil neuf).
- Garage de 7 500 ⚙ : le moyen gagne le tour 1 deux fois sur trois ; 20 000 ⚙ : toujours.
- Course après course (12 courses, garage « toujours le moins cher ») : le moyen gagne le tour 1 à la course 4 (4, 4, 4), le tour 2 à la course 5, le tour 3 aux courses 6 à 8, le tour 4 à la course 10 (2 graines sur 3). Le bon : tour 1 aux courses 3 ou 4, tour 4 aux courses 6 à 8. Améliorations toutes au maximum aux courses 7 à 9 (avant : 7 à 9 aussi). Une course rapporte 1 400 à 3 500 ⚙ au début, 9 000 à 12 500 au moment des victoires.
- Plafond avec tout le garage : moyen tour 2,7 (minigun et roquettes) ou 4,3 (minigun et canon) ; bon 3,7 ou 4 ; débutant 2 ou 3,7.
- Avant (course sans fin, même joueur) : 9 rues atteintes pour la première fois aux courses 4 à 6, puis 13 à 27 rues ; rien à viser une fois le garage payé.
- Ce qui ne marche pas encore : l'adresse compte peu (dossier 119 : trois monstres à parade, voir plus bas) (le bon dépasse le moyen d'environ un tour au mieux, le débutant suit à un tour) ; le boss final est le principal mur (beaucoup de défaites à 8,99 rues) ; le canon électromagnétique reste l'arme la plus forte une fois le garage payé.

## Dossier 105 (2026-11-13) : tout vient de devant, habitacle, jambes
Martin : « Le robot dans la ville a encore des zombies qui spawn en arrière, il faut que ça vienne de la zone opposée. Aussi ce même robot j'aimerais des jambes visibles et un habitat complet avec joystick qui bouge à mesure que tu bouges. »

**Apparitions.** Plus aucun zombie n'apparaît derrière le robot. « Derrière » se compte dans le sens de la marche dans la rue (z plus grand que le robot, `mbDerriere`), pas selon le regard. Un zombie déjà dépassé reste derrière et revient vers le robot comme avant. Source par source :
- File de la rue, renforts, règles du carrefour (nid, ruelles) : `spawnZombie` les pose au bout de la rue, 95 à 113 m devant (inchangé).
- Vagues (`mbWave`, `MB_LOIN`) : 50 % au bout de la rue (55 à 90 m devant), 50 % dans les ruelles de côté (30 à 55 m devant, x = ±13). Avant : 50 % au bout (65 à 105 m), 30 % derrière (34 à 50 m), 20 % dans les ruelles.
- Appel de la horde du Titan roi à mi-vie : une vague, donc devant.
- Boss final : 70 m devant (inchangé). Boss des rues et chefs de meute : au bout de la rue (inchangé).
- Mère pondeuse et abomination : passées derrière le robot, elles ne pondent plus et rien ne sort de l'abomination tuée ; devant, comme avant.
- Test : `tests/t-robot-habitacle.js` fait sortir des centaines de zombies par chaque source et vérifie qu'aucun n'est derrière.

**Rééquilibrage (simulateur, joueur moyen, mêmes graines).** Tout devant rendait le robot plus facile à tenir : profil neuf, rue où l'on tombe (6 graines) 3,3 avant, 4,9 après. Donc vagues toutes les 18 s (28 avant) et bout de la rue plus proche (55 à 90 m) : 3,7. Garage de 7 500 ⚙ : 3 courses gagnées sur 6 avant, 3 sur 6 après ; 20 000 ⚙ : 5 sur 6 avant, 6 sur 6 après. Course après course (3 graines, « toujours le moins cher ») : première victoire aux courses 3, 3, 5 avant, 3, 3, 4 après ; tour 3 gagné aux courses 6 à 7 dans les deux cas.

**Habitacle (vue par défaut).** Dans la scène de l'arme en main, fixé au torse : il tourne avec la visée de côté mais pas quand on lève ou baisse les yeux (on voit le plancher vitré et les jambes en regardant en bas). Montants et toit vitré, vitre à reflets légers (additifs), tableau de bord avec deux écrans redessinés au plus 10 fois par seconde (blindage, rue et mètres restants, chaleur du bras gauche, chargeur du bras droit), voyants, bords, jambes du pilote. Deux manettes avec les mains du pilote : la gauche penche selon le déplacement (touches ou manette tactile), la droite selon la vitesse de la visée ; gâchette (bras gauche) et bouton du pouce (bras droit) qui s'enfoncent au tir. Au cell vertical, les manettes se rapprochent du centre et restent au-dessus des boutons tactiles ; les bras du robot se rapprochent aussi.
- Réglage dans la Pause : « Habitacle : complet » ou « dégagé » (l'ancienne vue, les bras seulement), gardé dans `dt_mech_vue`. Il n'y avait pas de vue de l'extérieur ; il n'y en a toujours pas.

**Jambes.** Dans la scène de la rue (pas dans `world`, qui défile) : bassin, cuisses, tibias, pieds, placés par cinématique inverse (genou vers l'avant). Le pied posé reste collé à la rue ; l'autre fait son pas vers l'endroit où il doit se poser selon la vitesse et la direction (avant, arrière, de côté) ; en tournant sur place, petits pas ; à l'arrêt, le pas en cours se finit et les pieds se remettent sous le robot. Foulée : 4,2 m par pas à pleine vitesse (`HB_J`). Le bruit et la secousse de pas (`mechStomp`) partent quand un pied se pose (`MECH.pasJambes`), plus avec `MECH.step`. Balancement de l'habitacle à chaque pas (`HB_BAL`) ; avec « Secousses » coupé (`dt_secousses`) : balancement réduit au tiers, sans roulis ni secousse.

**Retouches (tâche 107).** Selon la forme de l'écran (`HB_DISPO`, `js/40-robot-habitacle.js`) :
- Cell vertical : la poutre et le toit vitré (qui barraient le ciel) sont cachés ; le tableau de bord remonte (0,12 rad), décalé pour que l'écran du blindage soit au centre entre les deux manettes, au-dessus des boutons tactiles.
- Cell couché : tableau de bord remonté (0,1 rad), manettes entre la manette virtuelle et les boutons de tir ; le bouton Minigun se pousse vers le bord (110 px du bord droit, 16 px du bas).
- Au cell (les deux sens), en habitacle complet : les barres du bas (bras gauche, bras droit, prochaine rue) montent sous le blindage ; la barre du boss descend à 100 px. Tout revient comme avant en vue dégagée ou en quittant le robot.
- Regard vers le bas : plancher ouvert (plus de jambes du pilote, de bande du milieu ni de lèvre avant), bassin étroit et en arrière, hanches plus écartées (1,5 m), pieds 1,8 m de côté et 1,1 m devant l'œil : on voit cuisses, genoux, tibias et pieds, et le pas qui bouge.
- Test : `tests/t-robot-habitacle.js` vérifie, pour chaque forme d'écran, où se voient le haut des manettes et l'écran du blindage.

**Coût.** Appels de dessin à l'ordi (rue 1, à l'arrêt) : 175 avant, 180 après (186 au tir) ; en regardant en bas : 98 avant, 53 à 125 après. 9 objets dans l'habitacle, 7 pour les jambes, matériau de l'arme en main partagé (une copie pour la rue), une texture d'écrans, aucune lumière de plus.

## Dossier 114 (2026-11-18) : style Amélioré dans le robot
Le réglage « Style » (`dt_style`) marche maintenant dans le robot : textures de la rue et des façades, vraies ombres du soleil, éclat, couleurs, comme sur le toit. Haute définition et Ultra donnent Amélioré dans le robot ; le bouton « Style » est aussi dans la Pause du robot et le dit (« Style : Haute définition (Amélioré dans le robot) »). Actuel : rien ne change. Aucun chiffre de jeu ne change.
- La zone d'ombre du soleil suit la caméra pendant que la rue défile (140 m), recalée sur les texels (pas de scintillement).
- Les jambes projettent et reçoivent des ombres. L'habitacle, les manettes et les bras sont dessinés par-dessus, sans effets.
- Pas de fuite : textures et géométries stables sur 6 rues de suite (`tests/t-robot-style.js`).
- Coût (rendu logiciel swiftshader, une vague d'environ 100 zombies devant, Actuel et Amélioré en alternance ; les temps bougent beaucoup, d'autres programmes tournaient) :
  | | Appels de dessin Actuel → Amélioré | Temps par image Actuel → Amélioré (médiane) |
  |---|---|---|
  | Robot, cell 915 x 412 | 205 → 412 | 133 → 267 ms (+133) ; autre passage 133 → 300 |
  | Toit, cell 915 x 412 | 245 → 470 | 67 → 200 ms (+133) ; autre passage 50 → 150 |
  | Robot, ordi 1280 x 720 | 209 → 412 | 617 → 1 150 ms (+533) |
  | Toit, ordi 1280 x 720 | 75 → 300 | 300 → 800 ms (+500) |
  Amélioré ajoute environ 200 appels (le dessin de la carte d'ombre) dans le robot comme sur le toit, et à peu près le même temps. Rien n'a été allégé de plus. Une zone d'ombre plus courte derrière le robot a été essayée : aucun appel de moins, donc pas gardée. À mesurer pour de vrai sur le cell de Martin.

## Dossier 116 (2026-11-18) : les sons du robot
But : qu'on se sente dans une machine lourde. Seulement sonore (aucun chiffre de jeu, aucun visuel ne change), musique inchangée. Tout est dans `js/70-robot-sons.js`, branché par `Jeu.on('image')` qui lit l'état du robot ; un seul appel direct : le pas, dans `mechStomp` (`js/39-robot.js`). `js/01-son.js` et `js/37-bruitages.js` ne sont pas modifiés : le fichier se sert de `Snd._voix` (budget de 10 voix et priorités), `Snd._nz`, `Snd._osc` et des bus (`robot` pour la machine, `arme`, `ui`), et enveloppe `Snd.shot`, `Snd.mgTick` et `Snd.thud` comme le fait déjà `js/34-arsenal.js` (hors du robot, ces enveloppes laissent passer le son du toit).
- **Pas** : un coup sourd et lourd à chaque pied qui se pose (le vrai pied des jambes : `J.poses`, `js/40-robot-habitacle.js`), panoramique léger (pied gauche à gauche, droit à droite, ±0,28), plus fort en marchant vite ou en reculant vite (force 0,6 à 1,1). Grincement de vérin au milieu de chaque pas (7 fois sur 10). L'ancien bruit de pas de `mechStomp` ne joue plus quand ce fichier est là.
- **Machine** : fond fait une seule fois en entrant (moteur grave à 38 Hz et son octave, turbine en bruit bouclé, servomoteur), dont on règle les gains : il monte un peu en marchant ; les servos sifflent quand le torse tourne vite. Arrêté net en pause, en quittant le robot et à la fin de la course (à la mort, le moteur descend en 2 s). Au carrefour, il tourne au ralenti.
- **Armes** (à la place du son du toit, jamais par-dessus) : roquettes en salve (un départ par tube, 75 ms entre deux, la salve du garage compte), lance-grenades (« toump » et barillet), canon électromagnétique (claque métallique et décharge, puis sifflement de recharge pendant l'attente), lance-flammes lourd, laser lourd, arc électrique plus graves. Minigun : moteur plus grave et plus lent à lancer et à ralentir, rafale plus sourde (lecture du tampon à 0,84). Bras gauche à gauche, bras droit à droite.
- **Tableau de bord** : surchauffe, alarme au passage de 75 % de chaleur (une fois, réarmée sous 50 %) puis bips qui accélèrent (0,42 s à 0,11 s) et montent jusqu'à la coupure ; coupure : relais et vapeur ; déclic quand le bras revient. Blindage sous 30 % : alerte (trois coups de sirène) une fois, puis bip lent « bip-bop » clair (1,7 s à 1,05 s), différent du cœur grave du toit ; réarmée au-dessus de 40 %. Coup reçu : la coque sonne (métal, plus grave et plus long pour un gros coup, boulons qui tremblent), au plus un toutes les 70 ms sauf plus gros. Crachat qui touche la vitre : éclaboussure, petit coup sur le verre, acide qui grésille. Bras droit de nouveau prêt après un chargeur vide, canon rechargé : déclic et deux notes.
- **Moments** : démarrage (moteur qui s'allume) et début de rue (trois notes qui montent ; rue 9 : trois notes graves) ; carrefour (vérins qui soufflent, deux échos de radar) ; choix de rue ; « Renforts ! » (corne grave, deux coups) ; Titan roi : cor très grave en trois coups (55, 55, 41 Hz) qu'on reconnaît, frappe au sol qui fait trembler l'habitacle, hurlement à mi-vie ; course réussie (vapeur, moteur au ralenti, carillon doux, la fanfare de `js/40-robot-fin.js` joue aussi) ; robot détruit (extinction : moteur qui descend, relais qui lâchent, étincelles, dernier choc).
- Réglages en haut du fichier : `RSN_REGL` (pas, grincement, fond, seuils et rythmes des alarmes, niveau de chaque famille dans `niv`).
- Repères sans son : la surchauffe a déjà la bannière « Surchauffe ! », la barre rouge et l'écran SURCHAUFFE du tableau de bord ; le blindage bas, la barre rouge et les écrans rouges. Rien à ajouter.

**Niveaux mesurés** (hors ligne, OfflineAudioContext, après 0,5 s de chauffe du limiteur, comme la table de `js/01-son.js`, en dBFS ; « Court » : RMS le plus fort sur 50 ms ; « Moyen » : RMS pendant le son ; « Cell » : le court après un passe-haut à 300 Hz). Le hasard fait bouger les chiffres de 1 à 2 dB.

| Son | Crête | Court | Moyen | Cell |
|-----|-------|-------|-------|------|
| Pas, marche lente / course | -13 / -10 | -23 / -19 | -31 / -28 | -39 / -35 |
| Grincement de vérin | -40 | -53 | -57 | -53 |
| Fond à l'arrêt / en marche / torse qui tourne | -30 / -25 / -26 | -36 / -30 / -33 | -37 / -32 / -35 | -55 / -49 / -45 |
| Minigun du robot (continu) | -9 | -16 | -18 | -25 |
| Roquette / salve de 3 | -7 / -7 | -17 / -18 | -29 / -25 | -31 / -28 |
| Lance-grenades | -10 | -21 | -28 | -34 |
| Canon électromagnétique (coup et recharge) | -9 | -17 | -30 | -29 |
| Lance-flammes lourd (15 par seconde), laser, arc | -26 / -24 / -28 | -36 / -35 / -36 | -38 / -41 / -43 | -44 / -42 / -46 |
| Surchauffe : bip / coupure | -20 / -18 | -33 / -27 | -38 / -36 | -33 / -29 |
| Blindage bas : alerte / bip | -18 / -20 | -28 / -32 | -35 / -37 | -29 / -32 |
| Coque : petit coup (0,9) / gros coup (2,4) | -14 / -7 | -22 / -14 | -31 / -24 | -30 / -26 |
| Crachat sur la vitre, bras droit prêt | -19 / -24 | -33 / -37 | -40 / -41 | -33 / -37 |
| Début de rue, démarrage, choix, renforts | -19 / -19 / -20 / -16 | -29 / -29 / -32 / -27 | -35 / -37 / -39 / -34 | -29 / -29 / -33 / -31 |
| Carrefour | -16 | -23 | -34 | -31 |
| Titan roi : arrivée / appel | -8 / -14 | -17 / -26 | -21 / -28 | -28 / -27 |
| Titan : frappe seule / avec le boom qui existait | -12 / -1 | -18 / -10 | -27 / -20 | -33 / -21 |
| Course réussie / robot détruit | -19 / -13 | -28 / -19 | -37 / -34 | -29 / -34 |
| Toit, pour comparer : pompe, coup sur la barricade (marcheur), alarme, cœur, minigun | -3 / -14 / -18 / -9 / -9 | -14 / -21 / -27 / -20 / -15 | -28 / -29 / -32 / -28 / -17 | -25 / -30 / -27 / -34 / -25 |
| Pire cas : fond en marche, minigun, 4 pas, 3 alarmes, 6 gros coups, salve, canon, frappe, 2 explosions, Titan, renforts, 40 zombies | -0,7 (limiteur) | -9 | -15 | -21 |

Pire cas sans budget de voix : crête -0,6 dB, jamais au-dessus de 0,95 (limiteur et écrêtage doux de `js/01-son.js`). Test : `tests/t-robot-sons.js`.

**Coût** : 60 s simulées (marche, minigun qui surchauffe, blindage bas) : fond fait une fois, au plus 10 voix à la fois, environ 24 nœuds audio créés par seconde (pas, grincements, bips ; chacun s'arrête seul à la fin de son son). Son coupé : aucun nœud créé.

**À écouter en jouant** : le volume des pas au casque (un peu forts en courant ?) et au cell (ils passent surtout par le médium) ; le bip du blindage bas sur la durée ; le cor du Titan roi.

## Dossier 119 (2026-11-18) : trois monstres qui demandent un geste
Diagnostic : l'adresse comptait peu (le robot-joueur « bon » ne faisait pas mieux que le « moyen »), tout se réglait en tirant dans le tas. Trois monstres propres au robot, chacun avec une parade qui se sert du déplacement, du torse ou du choix de l'arme. Tout est dans `js/73-robot-monstres2.js` (réglages en haut : `MR2_BEL`, `MR2_GRA`, `MR2_MOR`, `MR2_PLAN`). Crochets : `mechPlan` et `damage` (calcul, comme js/40 et js/63), le reste par `Jeu.on('image')` et `Jeu.on('tue')`. Aucun autre fichier du jeu n'est modifié (une ligne dans `index.html`).

| Monstre | Vie, vitesse, dégâts (avant la force de la rue) | Ferraille, argent, XP | Ce qu'il fait | Parade |
|---|---|---|---|---|
| Bélier (masse brune, plaque frontale grise, cornes) | 900, 2,2, 45 | 8, 140, 40 | À 34 à 46 m, il gratte le sol 1,5 s (bande rouge pâle au sol qui suit le robot à 3 m/s), puis charge à 18 m/s, bande pleine. À 10 m du robot : robot dans la bande (2,6 m de rayon) = coup de 2 × ses dégâts, il recule et recommence 6 s plus tard ; hors de la bande = il dévie et s'écrase contre la façade de son côté, sonné 4 s, la bosse du dos luit | Un pas de côté quand il fonce, puis tirer pendant qu'il est sonné. De face (pas sonné), il ne prend que 20 % des dégâts ; sonné, 100 % et le dos ×3 |
| Grappin (petit, jaune, deux bras à crochets levés) | 140, 7, 10 | 1,5, 30, 8 | Il court en zigzag ; à 13 m, bond en cloche de 0,75 s sur la vitre. Accroché : visible de l'intérieur (habitacle complet et vue dégagée), il cache une partie de la vue, intouchable par les armes, ronge 0,75 × ses dégâts toutes les 0,5 s, lâche seul au bout de 10 s. Un seul accroché à la fois (les autres griffent les jambes) | Secouer le torse : 3 demi-tours rapides (au moins 0,4 rad en moins de 0,5 s, chacun à l'inverse du précédent ; le mouvement d'une image est plafonné, un saut de visée ne compte pas) ; ou 0,8 s de lance-flammes. Décroché, il tombe à côté, perd la moitié de sa vie, reste 2 s au sol. Ou l'abattre en plein saut |
| Mortier vivant (gros sac violet sur des racines, tube orange qui luit) | 650, 0,9, 40 | 6, 100, 30 | Il s'enracine à 55 à 72 m devant le robot, puis tire toutes les 4,5 s (pas plus près que 8 m, pas derrière le robot, 2 obus en vol au plus pour tous) : obus en cloche de 2 s vers l'endroit où est le robot au départ du tir, cercle rouge de 3,2 m au sol pendant tout le vol (collé à la rue qui défile). Touché : 2 × ses dégâts | Ne pas rester planté : avancer, reculer ou un pas de côté. Roquettes ou canon pour l'abattre de loin |

- Au cell (ou `MECH.assist`), fenêtres plus généreuses : élan 1,8 s, charge à 15 m/s, bande de 2,3 m, sonné 5 s ; 2 secousses suffisent, d'au moins 0,3 rad × la sensibilité si elle est sous 1 (`ampT`, dossier 121 : un glissé d'au moins 60 px), sonné 2,5 s au sol ; obus en vol 2,3 s, cercle de 2,9 m.
- Où ils sortent (`MR2_PLAN`, nombre dans la file de la rue : Bélier, Grappin, Mortier) : tour 1, rues 1 à 3 : aucun (début de course inchangé) ; rue 4 : 2 Béliers ; rue 5 : 4 Grappins ; rue 6 : 2 Mortiers ; rue 7 : 2, 3, 1 ; rue 8 : 2, 3, 2 ; rue 9 : 1, 2, 1. Tour 2 : rue 2 : 0, 1, 0 ; rue 3 : 1, 1, 0 ; rue 4 : 2, 1, 0 ; rue 5 : 1, 4, 0 ; rue 6 : 1, 1, 2 ; rue 7 : 2, 3, 1 ; rue 8 : 2, 3, 2 ; rue 9 : 1, 3, 1. Tours 3 et plus : +25 % par tour. Ils remplacent des marcheurs (au plus la moitié) : le total de la rue ne change pas. Les renforts en ont autant ; la horde qui se reforme pendant le combat contre le Titan roi n'en a pas. Ni le toit, ni le RTS.
- Repères sans son : bande et cercle au sol, alerte au centre de l'écran avec une barre de temps (élan, charge, sonné, Grappin avec le compte des secousses, obus), bords rouges sous un obus. Moments : `Jeu.emit('monstre', quoi, z)` avec `elan`, `charge`, `sonne`, `saut`, `accroche`, `decroche`, `tir`, `impact` (js/29 et js/37 n'y répondent que sur le toit).
- Annonce à la première rencontre (à 80 m) : bandeau qui dit la parade, une fois par profil (`P.mr2Vus`, `{}` par défaut). Carrefour : « ⚠ Rue 5 : des Grappins (secoue le torse s'ils s'accrochent). » Garage : « Monstres rencontrés », avec leur parade.
- Sons : chacun son propre son dans `js/70-robot-sons.js` (dossier 121, plus bas). Les sons d'emprunt de `Snd` (tone, boom, _nz, rugissement des bibites) ne jouent plus que si ce fichier est absent ; seul le coup du Bélier sur le robot garde son boom (la coque sonne aussi).
- Coût : 2 bandes, 3 obus, 3 cercles et 3 disques réservés au départ (aucun créé en jeu), un objet dans l'habitacle ; les monstres passent par le rendu par instances (matériaux `zmat`).

**Robot-joueur** (`outils/sim-bot-robot.js`) : nouveau champ `parade` (débutant 0,2, moyen 0,5, bon 0,9), une décision par charge, par Grappin accroché et par obus. Il sort de la bande ou du cercle (et s'arrête d'avancer le temps du pas de côté), ne s'y remet pas en se recentrant, secoue le torse (5 rad/s, demi-tour toutes les 0,16 s), vise en priorité le Bélier sonné, le Grappin en plein saut et les Mortiers, et ne gaspille plus ses tirs sur un Grappin accroché.

**Mesures** (simulateur, graines 1, 2, 3, mêmes graines avant et après ; « avant » : le jeu sans ce fichier ; « après » : le jeu et le robot-joueur qui pare) :

| | Avant | Après |
|---|---|---|
| Débutant, profil neuf : rues traversées | 2,85 · 3,7 · 2,91 (3,15) | 2,85 · 3,72 · 2,91 (3,16) |
| Moyen, profil neuf | 3,94 · 3,83 · 2,99 (3,59) | 5,74 · 3 · 4,62 (4,45) |
| Bon, profil neuf | 4,68 · 3,91 · 3,81 (4,13) | 4,99 · 4,57 · 3,6 (4,39) |
| Garage de 7 500 ⚙ : débutant, moyen, bon | 7,72 · 8,99 · ✔ ; 8,99 × 3 ; ✔ × 3 | 8,99 × 3 ; ✔ · 8,99 · ✔ ; 7,92 · ✔ · ✔ |
| Moyen, 12 courses : tour 1 gagné à la course | 3, 5, 3 | 4, 4, 4 |
| Moyen : tour 2, tour 3 gagnés à la course | 4, 6, 4 ; 5, 10, 5 | 5, 5, 5 ; 8, 8, 10 |
| Moyen : meilleur tour après 12 courses | 4, 3, 4 | 3, 3, 3 |
| Bon, 12 courses : tour 1 gagné à la course | 4, 3, 4 | 3, 4, 3 |
| Bon : tour 2, tour 3 gagnés à la course | 5, 4, 5 ; 7, 5, 6 | 4, 5, 4 ; 5, 6, 6 |
| Bon : tour 4 gagné à la course ; meilleur tour après 12 | 8, 7, 7 ; 4, 4, 4 | 9, -, 10 ; 4, 3, 4 |

Lecture : le moyen gagne le tour 1 à une course près comme avant ; le débutant ne bouge pas (les rues 1 à 3 sont les mêmes). L'écart grandit : avant, le bon arrivait au tour 3 à la même course que le moyen (6 contre 6,7 en moyenne) ; après, 5,7 contre 8,7. Le moyen monte plus lentement à partir du tour 2 (meilleur tour après 12 courses : 3 au lieu de 3,7). Deux premiers réglages essayés et écartés : charge à 24 m/s depuis 30 à 42 m avec un coup de 3 × (le bon encaissait presque autant que le moyen : moins d'une seconde pour réagir et faire 2,6 m de côté) ; puis tableau du tour 2 plus chargé (dès la rue 1, +30 % par tour) avec coups de 2,5 × : le moyen ne gagnait plus le tour 3 en 12 courses sur une graine sur trois.
- À regarder en jouant : vu au dossier 121 (bande et cercle bien visibles de nuit, Grappin replacé selon l'écran, geste au doigt mesuré).

## Dossier 121 (2026-11-18) : finitions des dossiers 116 et 119
Aucun chiffre de jeu ne change, sauf la fenêtre du geste au doigt contre le Grappin (au cell seulement). Simulateur du robot (`SIM_ROBOT=neuf SIM_COURSES=2 node outils/simulateur.js robot moyen`) : rapport identique avant et après (profil neuf 4,63 et 3 rues ; garage 7 500 ⚙ : ✔ et 7,92 ; 20 000 ⚙ : ✔ ✔).

**Sons des trois monstres** (`js/70-robot-sons.js`, section 6, `Jeu.on('monstre')`). Placés à gauche ou à droite selon le monstre par rapport au regard (±0,7), plus doux de loin (entier jusqu'à 12 m, 40 % à 75 m et plus) ; Grappin : du côté de la vitre où il est. Hasard propre (`rsnHasard`). Élan et charge ont la priorité la plus haute dans le budget de voix (ce sont les signaux de la parade). Réglages : `RSN_REGL.mons` (distances, grattement, sifflement) et `RSN_REGL.niv.mons`.
- Bélier : élan = sabot qui racle l'asphalte 3 à 4 fois et souffle rauque des naseaux, pendant tout l'élan ; charge = galop lourd « ta-tam » qui se rapproche et enfle jusqu'au robot ; sonné = fracas de tôle, briques qui tombent, puis râle qui tremble.
- Grappin : saut = cri aigu qui monte et tremble ; accroché = choc sur la vitre (verre qui sonne, crochets) ; tant qu'il est accroché, grattement et crissement en boucle (fait une fois par accroche, coupé net quand il lâche, en pause, au carrefour et en quittant ; refait à la reprise s'il est encore là) ; décroché = couinement puis sa chute au sol. Il lâche seul : la boucle s'arrête, sans couinement.
- Mortier vivant : tir = « toump » lointain et sourd ; pendant le vol, sifflement qui descend (2 700 à 700 Hz) et monte en volume, plus fort (×4) tant que le robot est dans le cercle, refait à la reprise après une pause ; impact = coup mou, éclaboussure, acide qui grésille et bouillonne, placé là où l'obus tombe.
- Sons en double retirés : l'explosion de `js/40-robot-monstres.js` à chaque frappe du Titan (seul le son de frappe reste ; visuel et dégâts inchangés) ; le petit souffle de `js/18-zombies-types.js` quand un crachat touche le robot (le toit le garde).

| Son (dossier 121) | Crête | Court | Moyen | Cell |
|-----|-------|-------|-------|------|
| Bélier : élan à 40 m / à 15 m | -8 / -6 | -18 / -16 | -26 / -24 | -26 / -24 |
| Bélier : charge (de 40 m), sonné (façade à 30 m) | -9 / -7 | -18 / -15 | -25 / -28 | -30 / -24 |
| Grappin : saut (13 m), choc sur la vitre, décroché | -17 / -11 / -14 | -22 / -22 / -24 | -26 / -29 / -35 | -22 / -29 / -29 |
| Grappin : grattement en boucle | -21 | -33 | -37 | -33 |
| Mortier : tir (60 m), impact sur le robot | -15 / -7 | -22 / -14 | -30 / -25 | -35 / -29 |
| Mortier : sifflement, obus qui vise le robot / qui tombe ailleurs | -23 / -36 | -26 / -39 | -31 / -44 | -26 / -39 |

Même méthode que la table du dossier 116 (les sons de référence redonnent ses chiffres à 1 dB près : pas en courant -9 / -19, petit coup sur la coque -13 / -22, crachat -19 / -33). Pire cas avec les monstres (le pire cas du dossier 116 plus le fracas du Bélier, un impact, un élan et le grattement) : crête 0,92 (-0,7 dB, limiteur), 10 voix au plus. Test : `tests/t-robot-sons.js`.

**Grappin sur la vitre** (`MR2_VITRE`, `js/73-robot-monstres2.js`, purement visuel). Avant : même place et même taille partout ; au cell vertical, il débordait de l'écran à gauche ou à droite et en couvrait près de la moitié. Maintenant, selon la forme de l'écran, centre à une part de la demi-largeur visible (ordi 0,45, couché 0,3, vertical 0,56), largeur au plus 26 %, 20 % et 38 % de l'écran, un peu plus bas que le milieu à l'ordi et couché (sous l'alerte « secoue le torse »), à mi-hauteur au cell vertical. Mesuré (boîte à l'écran, habitacle complet et dégagé) : 4 à 5 % de l'écran au cell vertical, 6 % couché, 8 à 9 % à l'ordi ; jamais sur le viseur, l'alerte, la manette virtuelle ni les boutons de tir (au plus quelques pixels du coin de sa boîte près du bouton Minigun en vue dégagée couchée).

**De nuit** (Banlieue Nord, météo « Nuit noire ») : la bande du Bélier et le cercle du Mortier se voient très bien (matériaux sans éclairage ni brouillard) : rien à changer.

**Secouer le torse avec un doigt** (test `tests/t-robot-monstres2.js`, vrais événements `touch` sur la zone de visée `#mkAim`, un aller-retour d'un quart de la largeur de l'écran en 0,3 s par sens). Le doigt tourne le torse de 0,005 rad par pixel × la sensibilité (`dt_sens`, de 0,3 à 2,5, 1 par défaut).
- Avant (0,4 rad par secousse au cell comme à la souris) : sensibilité 1 : décroché (0,52 rad au cell vertical, 1,14 couché) ; sensibilité 0,3 : jamais (0,15 rad au cell vertical, 0,34 couché).
- Après (`ampT` = 0,3 rad × la sensibilité si elle est sous 1) : décroché dans les 4 cas. La souris ne change pas (0,4 rad : des va-et-vient de 0,3 rad ne le décrochent pas, de 0,45 rad oui).

**Enrobage retiré** : `js/71-centrale.js` ne réaffecte plus `mbRoutes`. Une seule constante, `MECH_VILLES = 5` (`js/39-robot.js`) : la rue du robot (`LOCS[(rue - 1) % MECH_VILLES]`) et le tirage des carrefours (`LOCS.slice(0, MECH_VILLES)` dans `mbRoutes`), même tirage qu'avant.

## Dossier 125 (2026-11-18) : l'image des monstres du robot
Seulement visuel : aucun chiffre de jeu (vie, dégâts, vitesses, temps des parades, rayon de l'obus, boîtes de tir, hasard) ne change. Simulateur du robot (`SIM_ROBOT=neuf SIM_COURSES=2 node outils/simulateur.js robot moyen`) : rapport identique avant et après (profil neuf 4,63 et 3 rues ; garage 7 500 ⚙ : ✔ et 7,92 ; 20 000 ⚙ : ✔ ✔).

**Ce qui clochait** (captures depuis l'habitacle, Actuel et Amélioré, ordi 1600 x 900, cell couché 915 x 412 et vertical 412 x 915, de jour et de nuit à Banlieue Nord) :
- Bélier : son bouclier gris foncé couvrait tout l'avant ; de face, une boîte sombre avec deux points rouges, un carré noir la nuit.
- Mortier vivant : planté à 55 à 72 m, il disparaissait dans la brume de jour et dans le noir la nuit (seule une petite lueur au bout du tube).
- Obus : un petit point orange ; il sort de la vue par le haut peu après le départ, sa traînée (une braise toutes les 0,06 s) ne se voyait pas.
- Cercle de l'obus : il est sous le robot (là où il était au départ du tir) ; depuis l'habitacle, le tableau de bord le cache tant qu'on ne regarde pas vers le bas. L'alerte « Obus : bouge ! » et les bords rouges le disaient déjà.
- Grappin en plein saut : petit, sans traînée, dur à suivre sur le ciel et la nuit.
- Rien de propre à Amélioré : les monstres projettent leur ombre comme sur le toit (pas d'ombre reçue, comme les zombies du toit), bande et cercle (matériaux sans éclairage) ne sont ni délavés ni brûlés par l'éclat, le Grappin de la vitre est dans la scène de l'habitacle (sans effets d'image). Rien ne clignote ni ne se traverse. `js/57-graphismes.js` n'est pas modifié.

**Ajouté** (`js/73-robot-monstres2.js` pour les modèles, `js/78-robot-monstres-fx.js` pour les effets) :
- Bélier : plaque d'os sur le bouclier sombre, fente de visière et yeux qui luisent en orange (on le voit la nuit), épaules massives au-dessus du bouclier, cornes de bélier qui partent de côté puis pointent vers l'avant ; la bosse du dos qui luit quand il est sonné ne change pas. Poussière sous le sabot qui gratte pendant l'élan, nuage derrière lui pendant la charge ; éclats de briques et poussière quand il s'écrase contre la façade.
- Grappin : trois griffes à chaque crochet, ergots aux pieds, deux pattes arrière d'insecte qui bougent en courant, épines du dos ; traînée qui luit pendant le saut. Sur la vitre : fissures en étoile qui s'étendent et bave qui coule, dans le cadre du Grappin (même place et même taille, `MR2_VITRE` inchangé : il ne cache pas plus d'écran) ; morceaux qui glissent sur la vitre quand on le décroche.
- Mortier vivant : bouche du tube plus large (lueur sans brouillard : on le voit la nuit au bout de la rue), gorge sous le tube qui gonfle et s'allume en orange pendant les 0,6 s avant le tir ; lueur et fumée au départ ; traînée de l'obus (lueur sans brouillard et fumée claire) ; éclaboussure d'acide à l'impact (gouttes et flaque verte qui s'efface en 1,6 s). Anneau orange qui se resserre sur le cercle rouge pendant le vol : 1,7 × le rayon au départ, exactement le rayon (la zone touchée) à l'impact ; le cercle rouge et le disque qui se remplit ne changent pas. Il ne règle pas le cercle caché sous le robot : même à 1,7 × le rayon (4,9 m), il reste sous le tableau de bord en regardant devant (vérifié en capture) ; on le voit en regardant vers le bas ou quand on s'est écarté du cercle.
- Titan roi : couronne qui luit (le Titan des rues n'en a pas).

**Règles suivies pour le hasard et les boîtes de tir** (à garder pour tout futur détail sur un zombie) :
- Les détails sont ajoutés après le calcul de la boîte de tir (`zBoxFor`, appelé par `mr2Deco` avant les ajouts) et ne sont jamais dans `parts` : boîtes de tir identiques (test qui compare les boîtes avec et sans les détails, `MR2_DECO.on`).
- Three.js tire 4 nombres de `Math.random` par objet créé : les détails sont créés par `mr2Calme` (hasard à part, comme `fusionCalme`). Ils ont leurs propres géométries (`MR2G`) et aucun matériau de plus (`__zperf.mats` de `js/27` borne les matériaux de zombies à 40, et la suite y était déjà : des pustules d'acide qui luisaient et des couleurs de plus ont été retirées). Les lueurs (yeux du Bélier, gorge du Mortier, couronne du Titan roi) sont de simples repères dans le modèle (`mr2Lueur`), dessinés par `js/78` avec sa propre matière orange sans brouillard (deux instances, un appel de dessin chacune quand une lueur se voit) et donc leurs propres lots d'instances, faits au chargement à 256 places : un premier essai les mettait dans les lots communs des zombies, qui grandissaient alors à d'autres moments (un lot agrandi en jeu crée un objet) et le rapport du simulateur changeait (garage 7 500 ⚙ : 8 et 8,99 au lieu de ✔ et 7,92).
- Effets : réserves de taille fixe créées au chargement (poussière et fumée translucides, briques et gouttes, lueur additive sans brouillard, morceaux sur la vitre), hasard propre (`mfxHasard`), rien de créé en jeu. `burst` de `js/05-particules.js` tire dans `Math.random` : il n'est pas utilisé pour les nouveaux effets.

**Coût** (appels de dessin, rue 3 avec un Bélier, un Grappin, un Mortier et 60 zombies, robot à l'arrêt, rendu logiciel) : cell couché Actuel 117 → 120 (+2,6 %), Amélioré 246 → 251 (+2 %) ; ordi Actuel 120 → 123, Amélioré 246 → 251. Deux lots d'instances de plus pour les détails et un pour les lueurs (et leur ombre en Amélioré) ; pendant un effet, un à trois de plus le temps qu'il dure.

**Coupe de `js/70-robot-sons.js`** (712 lignes) : la section 6 (sons des monstres à parade) passe dans `js/70-robot-sons-monstres.js` (200 lignes), chargé juste après ; `js/70-robot-sons.js` garde la base, les pas, le fond, les armes, le tableau de bord et les moments (522 lignes). Aucun son ne change : même code, même ordre des écouteurs ; `tests/t-robot-sons.js` passe tel quel (`window.__rsn` garde les mêmes noms).

**Test** : `tests/t-robot-monstres-fx.js` (boîtes de tir et tirages du hasard avec et sans les détails, effets de chaque monstre, anneau exactement sur le cercle à l'impact, couronne du Titan roi, rien de créé en jeu). `tests/t-robot-monstres2.js`, « rien ne fuit » : les objets de chaque météo sont faits avant de compter (une météo tirée pour la première fois pendant les 5 rues comptait comme une fuite, avant comme après ce dossier).

**Pas réglé** : le cercle sous le robot reste caché par le tableau de bord en regardant devant (l'alerte et les bords rouges le disent). Le montrer demanderait un autre repère (à décider avec Martin).

**À regarder en jouant** : la poussière de la charge (discrète, surtout derrière lui), la taille de l'anneau qui se resserre, le Mortier de nuit quand il ne tire pas (seule la bouche du tube luit).

## Dossier 133 (2026-12-16) : robot au maximum, l'image et la rue
- Quand : `styleRobotMax()` (style « Ultra » choisi, ordi, dans le robot). Haute définition seule dans le robot reste Amélioré. Le bouton « Style » de la Pause du robot dit « Style : Ultra : maximum dans le robot ».
- La chaîne du toit tourne dans le robot : `styleHD()` et `styleUltra()` (js/57) valent vrai aussi en maximum ; `styleHDIci()` = le toit ou le robot au maximum, utilisé par js/58 (lampadaires de nuit, couleurs linéaires), js/59 (autos détaillées, fils, débris sur toute la rue, 3 fois plus) et js/61 (rue mouillée, rayons de soleil, ombres douces). Les zombies HD (js/60) restent au toit : ceux du robot sont au dossier 135.
- Hasard : tout objet créé par cette chaîne dans le robot passe par `styleCalme` (js/57), qui prête un hasard à part à Math.random le temps de la création (aussi les cartes d'ombre créées au rendu). Hors du robot au maximum, `styleCalme` n'y touche pas : le toit tire comme avant.
- `js/87-robot-max.js` (l'image) : rapport de pixels de l'écran × 1,25 (au plus 2), carte d'ombre du soleil de 4096 ; passes ajoutées au rendu HD : brume de hauteur (lit la profondeur du SSAO, plus épaisse au sol, éclairée du côté du soleil), flou de mouvement discret en tournant (la rue seulement), l'habitacle (`vmScene`) dessiné dans l'image avant l'éclat (couleurs linéaires, `vmScene.environment` = lumière HDR, appoints de js/04 baissés à 30 %, un soleil placé comme celui de la rue), puis éclat plus fort, couleurs plus denses, lentille (aberration sur les bords, coins, grain). La boucle (js/15) ne redessine pas l'habitacle quand il est déjà dans l'image (`rmxVmFait`). La rue mouillée et les 4 rangées de projecteurs de nuit suivent le robot qui avance. Les rayons de soleil (js/61) sont à 40 % (le robot regarde vers le soleil) et les halos ronds des lampes (js/36) à 35 % : la vraie lumière et l'éclat les remplacent. Plein jour (toute météo sauf nuit, aube et coucher) : le ciel, multiplié par 1,8 pour le toit (`HD_REGL.sansOmbre`), finissait blanc gris dans l'épaule de la courbe ACES, et l'éclat (seuil 0,9) avec les rayons posaient un voile laiteux sur la rue ; dans le robot au maximum, le ciel est ramené à 55 % et saturé (×1,6) dans la passe de brume, l'éclat ne prend que ce qui dépasse 1,7 et les rayons sont à 18 % (`RMX_REGL.jour`). La nuit et le coucher ne changent pas. Profondeur sur 24 bits pour les cibles de rendu (sur 16, les enseignes et vitrines scintillaient au loin), remise comme avant en quittant. Réglages : `RMX_REGL`.
- `js/87-robot-max-rue.js` (la rue chargée, refaite à chaque rue) : enseignes au néon, la moitié en drapeau perpendiculaire au mur pour se voir en avançant (un quart grésille), vitrines, auvents, climatiseurs, escaliers de secours, gouttières, réservoirs et antennes sur les toits, gravats, blocs de béton, cônes, bornes-fontaines, plaques d'égout, fissures, feux de circulation, câbles. Tout en instances, rien n'est touché par les tirs. Réglages : `RMXR_REGL`.
- Ordre des passes : au toit, celui d'avant (nos passes coupées). Au maximum : rendu, SSAO, brume, flou, rayons, habitacle, éclat, couleurs, lissage, lentille.
- Rien ne change dans le jeu : simulateur du robot (`SIM_ROBOT=neuf SIM_COURSES=2 node outils/simulateur.js robot moyen`) identique avant et après (profil neuf 4,63 et 3 rues ; garage 7 500 ⚙ : ✔ et 7,92 ; 20 000 ⚙ : ✔ ✔). Toit en Ultra : capture identique avant et après (sauf nuages et pluie, qui bougent avec l'heure).
- Jamais vu sur une vraie carte graphique : en rendu logiciel, une image prend 20 à 35 s. Pour les captures en rendu logiciel, Chromium a besoin de `--disable-gpu-watchdog` (sinon il coupe une image trop longue).

## Dossier 135 (2026-12-16) : robot au maximum, tirs, explosions, fumée et zombies
Seulement quand `styleRobotMax()` est vrai (style Ultra, ordi, mode robot) : `js/89-robot-max-fx.js` et `js/89-robot-max-fx2.js`.
Visuel seulement, aucun crochet réaffecté : `Jeu.on('image')` lit ce que le jeu a fait (balles du bras gauche dans `S.ammo`, que
le robot remet pleines au début de chaque image ; roquettes, explosions et flammes dans `ARM`), `Jeu.on('tue')` et
`Jeu.on('monstre')` donnent les morts, l'obus du Mortier (point d'impact dans `mr2V`) et le Bélier contre la façade.
- Tout ce qui vole est dans une seule géométrie par instances (4 200 bouffées), tout ce qui est au sol dans une deuxième (260
  marques). Fumée et feu : bruit fractal dans le nuanceur, la fumée a son ombre propre, le soleil et la lueur du feu dedans ; les
  couleurs du feu passent au-dessus de 1 (`RXX_REGL.feu`) pour que l'éclat les prenne. Tout suit le tapis roulant de la rue.
- Tirs : étoile à la bouche (placée à l'écran au même endroit que la flamme de l'habitacle), fumée des canons, traçantes,
  impacts (étincelles, poussière, éclats, trous au sol, sang sur les zombies). Le point d'impact est recalculé à part (même
  dispersion, autre hasard) : il ne sert qu'à l'image.
- Roquettes : vrai corps en métal qui suit la roquette du jeu (les boîtes d'origine, enfants du groupe, sont cachées ; le
  groupe, que le jeu lit, ne change pas), flamme, traînée de fumée épaisse qui reste 4 à 7 s et dérive au vent.
- Explosions : éclair, boule de feu en lobes, fumée noire en colonne puis grise et basse qui cache la rue (6 à 14 s), étincelles,
  débris qui rebondissent (certains fument ou brûlent), braises, poussière soufflée, onde, trace brûlée avec braises (26 s).
- 3 lumières ponctuelles en nombre fixe (bouches, explosion la plus récente, réserve pour la roquette ou l'auto en feu la plus
  proche), mises dans la scène seulement en entrant, retirées en sortant (ajouter une lumière recompile les matériaux : une fois).
- Coût (relecture du 2026-12-16) : bouffées en fondu à moins de 3 m de la caméra, jamais plus grandes que l'écran ; au plus
  300 grosses bouffées de fumée vivantes (au-delà, elles vieillissent plus vite, en fondu) ; images lentes : les bouffées déjà
  là vieillissent aussi plus vite ; 1 à 3 octaves de bruit selon la taille à l'écran ; rien n'est dessiné dans le miroir de la
  rue mouillée ni dans les passes à matériau imposé (`onBeforeRender` met le nombre d'instances à 0 pour une autre caméra) ;
  un seul lancer de rayon par image pour les balles ; seule la partie vivante des attributs est envoyée à la carte.
- Couleurs : en linéaire quand la chaîne Haute définition du robot au maximum est active (`rxLin`, d'après `rmxActif` de
  `js/87`), pas d'après `outputEncoding`, que le jeu ne change pas. Les ombres des foules viennent du style (`js/57`).
- Pas du robot : poussière et fissures. Morts : brume et gouttes de sang, morceaux, flaque. Gros monstres : vapeur du dos.
- Zombies : matériaux physiques (textures de `js/60`) et ombres portées ; nuit : lueur des yeux. Air : poussières en suspens,
  cendres, papiers soulevés au passage, trois autos qui brûlent par rue (choisies sans hasard).
- Hasard propre (`rxR`), objets créés dans `rxCalme`. Interrupteur `RXX_REGL.on`. Tests : `tests/t-robot-max-fx.js`.

## Dossier 134 (2026-12-16) : habitacle, mains et bras au maximum
Seulement quand `styleRobotMax()` est vrai (style « Ultra », ordi, mode robot). Fichiers : `js/88-robot-habitacle-max.js` (habitacle, lumières, bras, allumage) et `js/88-robot-mains-max.js` (mains et manettes). Visuel seulement, rien ne change dans le combat.
- **Mains** : la main gantée de `modeles/main-gantee.glb` (docs/modeles.md), avec `lib/three-gltf.js` chargé à la demande. Le fichier est chargé et analysé **une fois par session**, hors combat dès que le style Ultra est choisi à l'ordi ; les deux scènes (une par main) sont gardées d'une course à l'autre et libérées en quittant Ultra. Main droite telle quelle, main gauche par le miroir du groupe de la manette ; le nœud « poignee » est posé sur l'axe de chaque manette (poignée de 3,5 cm), l'avant-bras descend vers le pilote, une manche prolonge l'avant-bras coupé du modèle. Pose « serre » figée, « presse » mêlée au tir (index puis pouce). Pendant le chargement, ou s'il échoue (noté avec `errNote`), des mains gantées en code servent de repli. Réglages : `HMG` (angle autour de la poignée), `HMM` (taille, inclinaison, mains en code).
- **Manettes** : soufflet en caoutchouc, tige, poignée striée, tête avec bouton rouge (droite) ou chapeau à 4 voies (gauche), gâchette ; elles suivent les manettes d'origine (`hbMG.piv`, `hbMD.piv` de js/40) et se rapprochent du centre (`HMX.manettes`).
- **Habitacle qui encadre la vue** : plafond épais (voyants rouges qui clignotent en alerte, voyants cyan et ambre, vérins, câbles), montants massifs avec joints et vis, boîtiers de côté (écran, interrupteurs, voyants), afficheurs lumineux dans les coins du bas (radar, chaleur du bras gauche, blindage, moteur ; lignes de balayage), interrupteurs à garde et boutons sur le tableau de bord, verre qui reflète sur les écrans, vitre avec rayures et poussière sur les bords (centre propre).
- **Bras du robot** : remontés et rapprochés dans les coins du bas (`HMX.brasY`, `brasX`, `brasZ`), gros carter par bras, canons du minigun qui rougissent avec la chaleur. Le lance-roquettes de droite est remplacé par un vrai modèle : corps arrière chanfreiné, faisceau de 6 tubes cerclés avec leurs bouches et les nez des roquettes chargées (ils disparaissent au tir et reviennent avec la recharge), colliers, rail, charnières, trappe de chargement, anse, vérin, tuyaux, vis, pochoir « BD-07 », bande jaune et noire peinte, voyant d'état (vert prêt, ambre recharge, rouge vide). Pièces d'origine (habitacle, bras, jambes) en métal physique usé.
- **Lumière** : mes lumières dans `vmScene` (clé chaude, remplissage froid, contour, voyants rouges et cyan, lueur verte des écrans), marquées `userData.hm` (js/87 ne les baisse pas) et réglées à `HMX.avec87` quand js/87 dessine l'habitacle dans l'image HDR ; celles de js/04 sont éteintes pendant le maximum. Reflet d'ambiance à moi, remplacé par `vmScene.environment` s'il existe (js/87). Halos des voyants petits : l'éclat de js/87 fait le reste.
- Rien n'est détruit : les pièces d'origine sont cachées puis remises, tout ce qui est créé est libéré en quittant le robot ou le style. Aucun tirage dans `Math.random` (création dans `hmCalme` ; pendant l'analyse du GLB, seuls les appels venus de `lib/three-gltf.js` reçoivent mon générateur). Test : `tests/t-robot-habitacle-max.js`.

## Dossier 143 (2026-12-16) : l'habitacle encadre, il ne bouche plus la vue
Martin au cell : « les armes passent par-dessus le dash et il reste à peine de vision pour voir les zombies ; il manque un entre-deux ». Seulement au maximum (`styleRobotMax()`) ; hors du maximum, rien ne change.
- **Cadrage selon le format** (`js/88-robot-mains-max.js`, `HMC`) : chaque bloc (plafond, rebord du bas, montant et boîtier de chaque côté, bas = tableau de bord, manettes et mains, arme de chaque bras) est projeté avec `vmCam` et rapetissé ou déplacé pour tenir dans son rectangle d'écran, recalculé à chaque changement de format, de rotation, de niveau, d'arme ou quand les mains du modèle arrivent. La zone centrale (60 % de la largeur, de 30 % à 85 % de la hauteur depuis le bas) reste toujours libre.
- **Trois niveaux** (réglage `dt_mech_vue`, bouton de la Pause) : « complet » (au plus 30 % de la hauteur en bas, 10 % en haut, 8 % de la largeur par côté, boîtiers), « intermédiaire » (par défaut : tableau de bord bas, plafond mince, montants fins, pas de boîtiers ; au plus 22 % en bas), « dégagé » (mains, écrans qui vivent et armes ; au plus 20 % en bas). Changement minimal dans `js/40-robot-habitacle.js` : la valeur `milieu` (par défaut), qui se comporte comme « complet » hors du maximum ; le bouton fait trois crans au maximum, deux sinon.
- **Armes des bras** : sorties des coins du bas, à côté du tableau de bord, jamais devant lui ni devant le centre ; on voit leurs canons et leur éclair.
- **Mains** : manettes un peu plus bas et à côté du tableau de bord ; au cell vertical, tableau de bord centré et resserré, manettes juste à côté ; manches cachées hors de « complet » et au cell vertical (avant-bras courts).
- Test : `tests/t-robot-habitacle-max.js` (zone centrale libre, bas et armes à leur place, pour 16:9, 20:9 et 9:20 et les trois niveaux). Mesure des captures : `__cadrage.mesure()` (part de l'écran couverte, rendu à part de l'habitacle).

## Dossier 145 (2026-12-16) : le robot percute et écrase, au prix de son blindage ; le décor casse sous les tirs
Martin : « Même les voitures et les caisses etc., même les zombies en fait, faudrait être capable de faire du dégât au coût de l'armure du robot. » Puis : « Faudrait aussi être capable de détruire ces mêmes éléments-là avec les armes, juste avec des dégâts différents d'une arme à l'autre. Genre la mitraillette prend plus de temps que les rockets. »

Changement de jeu, dans tous les styles graphiques, au cell comme à l'ordi. Tout est dans `js/75-robot-choc.js`, réglages en haut dans `RC_REGL` (interrupteur `on`). Crochets : `Jeu.emit('robotPas', dt)` à la fin de `mechStep` (avant le compte du blindage) et `Jeu.emit('explosion', pos, id)` dans l'enveloppe d'`armExplode` déjà présente dans `js/39-robot.js` ; une ligne dans `fire()` (`js/08-tir.js`) : une cible marquée `userData.traverse` est abîmée et la balle continue. Les poteaux et le mobilier ne sont pas touchés (le fichier `js/89-robot-max-fils.js` d'un autre dossier arrache les fils, visuel seulement).

**Règles et chiffres** (`RC_REGL`) :
- **Zombies ordinaires** : quand le robot marche (plus de 1,2 m/s, dans n'importe quel sens), ceux qui sont dans la zone devant ses pieds (5,2 m devant, 0,5 m derrière, 2,4 m de chaque côté plus la moitié de leur largeur, au sol) sont écrasés : 200 « points de vie de base » de dégâts, à la force de la rue (`ecrasePV`, comparé à `ZTYPES[type].hp`). Un coup tue marcheur, coureur, rampant, araignée, cracheur, gonflé, bouclier ; le costaud (380) et le rôdeur (260) demandent deux pas. Mort par `damage` et `kill` (récompense, compteur, `Jeu.emit('tue')`). Coût : 0,35 × les dégâts d'un coup du zombie (`coutZombie`). Au plus 3 d'un coup, un de plus toutes les 0,25 s (`jetons`) ; un même zombie pas deux fois en 0,5 s. À l'arrêt : rien.
- **Monstres à parade, boss, Titan, abomination, colosse** (`RC_LOURDS`) : jamais écrasés. Les percuter en marchant (3,6 m devant plus la moitié de leur taille) : 5 % de leur vie (`lourd.deg`, la plaque du Bélier en prend encore 80 %), coût 2 × leurs dégâts (`lourd.cout`), le robot recule de 1,2 m et ne peut plus avancer pendant 0,7 s ; une fois par monstre toutes les 1,2 s. Leurs états (`z.mr`) ne sont pas touchés ; le Grappin accroché ou en plein saut est ignoré.
- **Autos du décor** (`userData.auto`, 3 par rue plus les épaves en feu ; celles de la barricade du toit, sur les trottoirs, sont hors d'atteinte ; les autos lancées par le boss, `bossCars`, ne changent pas) : marcher dessus (cercle de 2 m, 1 m devant le robot) l'écrase (carcasse aplatie à 35 %) ; prise par le flanc (centre à plus de 1,1 m de côté), elle est projetée de côté (9 m/s, freinée de 14 m/s²) et tout zombie ordinaire qu'elle touche prend 200 points de vie de base (5 % pour les gros). Coût : 4 % du blindage maximum, 8 % pour une épave en feu, 0,5 % une seule fois pour une carcasse déjà détruite.
- **Caisses** (5 par rue, en tas de 1 à 3) : cassent sous le pied sans coût ; rien dedans (les ravitaillements de `js/23-rue.js` réparent la barricade du toit, pas le robot). **Barils** (3 par rue) : marcher dessus ou leur tirer dessus les fait sauter par `rueBarrelBlow` (`js/23-rue.js`, même fonction et mêmes dégâts aux zombies que sur le toit, à la force du robot) ; le souffle fait aussi sauter les barils voisins et casse caisses et autos proches ; le robot à moins de 3,5 m perd jusqu'à 3 % de son blindage maximum. Barils et caisses sont placés à chaque rue par un hasard à part (graine : rue et tour), jamais sur une auto ni un feu : ni `Math.random`, ni simulateur dérangés.
- **Tirs sur le décor** : autos 2 200 points de vie, épaves en feu 1 100, caisses 150, tous × la force des armes de la rue (`MECH.pow`) : les temps ne changent pas d'une rue à l'autre, seulement avec le garage. Dégâts : ceux de l'arme du robot, comme sur les zombies (`wDmg` × `MECH.pow` × `k` de `MECH_W` × amélioration de dégâts du bras), fois la famille (`famille`) : balles 1, explosifs 3, feu 1,5, rayons 1, arc 0,5. Balles, laser, canon et arc : la balle abîme et continue (un zombie devant l'auto prend le tir en premier, une auto ne cache jamais un zombie derrière elle). Roquettes et grenades : elles s'arrêtent sur l'auto et le souffle compte (40 % de moins au bord). Lance-flammes : son débit dans son cône. Sous 50 % : l'auto fume, s'affaisse, toit enfoncé. À 0 : le réservoir saute (zombies à moins de 5,5 m : 300 points de vie de base, moins au bord ; le robot collé dessus : jusqu'à 5 % de son blindage maximum), carcasse aplatie à 45 % qui fume. Une auto détruite par les tirs ne coûte presque plus rien à traverser (0,5 %) : on choisit de dégager le chemin au canon ou de passer en force.
- **Retour au joueur** : secousse (rien avec « Secousses » coupé), vibration, son (outils de `js/70-robot-sons.js` : écrasement mou, tôle froissée et coque, bois qui casse, gros choc ; un coup sourd si ce fichier manque), la barre de blindage s'allume en orange un instant et un petit « -N » du blindage perdu (cumulé sur 0,6 s) s'affiche sous elle ; sang, poussière, éclats et braises de `js/05-particules.js`. En maximum, `js/89` ajoute ses morts comme avant.
- Sauvegarde : rien de neuf.

**Temps pour détruire, par arme** (garage vide ; chaque amélioration de dégâts du bras raccourcit de 12 % par niveau ; toutes les balles au but) :

| Arme | Dégât sur le décor | Auto (2 200) | Caisse (150) |
|---|---|---|---|
| Minigun | 24 par balle, 20 balles/s | 4,6 s | 0,3 s (7 balles) |
| Lance-flammes lourd | 23,4 par souffle, 15/s (feu ×1,5) | 6,2 s | 0,4 s |
| Laser lourd | 60 par trait, 12/s | 3,1 s | 0,25 s |
| Roquettes | 2 400 (explosif ×3, souffle plein) | une roquette | une roquette |
| Lance-grenades | 900 par grenade, 3,3/s | 3 grenades, 0,6 s | une grenade |
| Arc électrique | 130 par tir (arc ×0,5), 5,6/s | 3 s | 2 tirs |
| Canon électromagnétique | 1 300 par tir, un tir aux 1,9 s | 2 tirs, 1,9 s | un tir |

(Chiffres en « force 1 » : tous les dégâts et tous les points de vie sont multipliés par `MECH.pow`, 3,2 à la rue 1 du tour 1.)

**Équilibre.** Trois réglages essayés, mesurés avec le banc `node outils/mesure-robot-choc.js` (profil neuf, joueur moyen, chocs coupés puis branchés, même graine) et le simulateur :
- Coût de 2,3 coups par zombie écrasé (la cible de départ : ce que le zombie infligerait en 2 à 3 s) : 5,14 rues sans les chocs, 2,83 avec (graines 1 et 2). Le robot pousse devant lui ceux qui l'attaquent de face (`mechTread`) : dès qu'il marche, ils sont sous ses pieds. Le robot-joueur, comme un vrai joueur, avance en tirant : il en écrasait 16 à 20 par course et y perdait 1 000 de blindage, plus que ce que ces zombies lui auraient fait (un zombie de face est abattu en moins d'une seconde, souvent avant son premier coup).
- 1 coup : 4,29 rues (5,14 sans) ; 0,5 coup : 4,15 rues sur 4 graines (4,22 sans).
- Gardé : 0,35 coup par zombie. Écraser reste un geste de brute qui coûte, mais ne punit pas celui qui avance en tirant.

| Simulateur (`SIM_ROBOT=neuf SIM_COURSES=4 node outils/simulateur.js robot moyen`) | Avant | Après |
|---|---|---|
| Profil neuf (graines 1 à 4) | 4,63 · 3 · 4,99 · 5,71 (4,58) | 3 · 4 · 3,88 · 4,81 (3,92) |
| Garage 7 500 ⚙ | ✔ · 7,92 · 8,99 · 8,99 (8,73) | 7,96 · ✔ · 8,99 · 8,99 (8,74) |
| Garage 20 000 ⚙ | ✔ ✔ ✔ ✔ | ✔ ✔ ✔ ✔ |
| Débutant (graines 1 et 2, coût 0,5) : neuf ; 7 500 ; 20 000 | 2,87 2,97 ; 7,89 7,84 ; 8,99 ✔ | 2,95 2,79 ; 7,91 7,87 ; ✔ ✔ |
| Bon (graines 1 et 2, coût 0,5) : neuf ; 7 500 ; 20 000 | 3,9 5,89 ; ✔ 8 ; ✔ ✔ | 5,75 4,57 ; ✔ ✔ ; ✔ ✔ |

Banc sur 8 graines (`node outils/mesure-robot-choc.js http://localhost:8765/ 1,2,3,4,5,6,7,8 normal`, coût gardé) : **4,27 rues sans les chocs, 4,43 avec** (+4 %). Par course : 22 à 55 zombies écrasés pour 180 à 720 de blindage, 6 à 10 barils sautés (70 à 130 de blindage), 0 ou 1 monstre percuté (289), aucune auto percutée (le robot-joueur reste au milieu de la rue), 8 à 77 tirs qui ont traversé une auto (sans rien enlever aux zombies derrière) et 0 à 3 autos détruites sans le vouloir, qui ne lui ont rien coûté. Le simulateur sur 4 graines donne plus bas (3,92 contre 4,58), le banc sur 8 graines un peu plus haut : d'une course à l'autre, le hasard fait bouger le résultat de 2 rues ; les garages, eux, ne bougent pas.

**Foncer sans tirer** (style `brute` du robot-joueur, `outils/sim-bot-robot.js` : il avance tout le temps et ne tire jamais ; coût 0,5) : 0,77 rue sans les chocs, 0,95 avec (4 graines) : il écrase 35 à 49 zombies, mais meurt dans la première rue. Tirer reste la seule façon d'avancer.

**À juger en jouant** : la taille de la zone d'écrasement (5,2 m devant : elle prend ceux qui frappent de face) ; le coût (0,35 coup par zombie, 4 % par auto) ; le recul contre les gros ; le temps du minigun sur une auto (4,6 s) ; les barils au milieu de la rue (le robot-joueur marche dedans, environ 3 % du blindage chaque fois) ; le petit « -N » sous la barre ; la carcasse aplatie (simple mise à l'échelle) et la fumée en particules simples dans tous les styles.

## Dossier 144 (2026-12-16) : le robot arrache les fils et les poteaux en passant
Demande de Martin : « Je vois des fils de téléphone, poteau électrique, ce serait bien qu'en passant proche ils arrachent :D ». Seulement quand `styleRobotMax()` est vrai (style Ultra, ordi, mode robot), Haute définition prête : `js/89-robot-max-fils.js`, réglages `RXF_REGL`, interrupteur `RXF_REGL.on`. Visuel seulement : les fils, câbles, poteaux, feux et cônes ne sont ni des obstacles ni des cibles (rien dans `hitMeshes`, la vitesse et les dégâts du robot ne changent pas).
- Le robot, pour ce fichier : une boîte de 2 × 4,2 m de large (`largeur`, épaules et bras autour de `MECH.x`) et 8,4 m de haut (`haut`, toit et mât), dont l'avant est 1,6 m devant la caméra (`avant`). Comme le robot va de x = -9 à 9, il touche les lampadaires (bras et tête à 12,4 m de l'axe) seulement collé au trottoir (x au-delà de 8,2) : au milieu de la rue, aucun lampadaire ne tombe.
- **Câbles qui traversent la rue** (js/87, 9 par rue, et les 2 fils qui traversent de js/59) : un câble plus bas que le toit du robot est pris quand l'avant du robot l'atteint (pas avant). Il se tend 0,42 s (`tension`), poussé devant l'habitacle et couché à la hauteur du haut de la vitre (`vitre`, 5,6 m : la caméra est à 5,4 m), puis casse au plus près du robot : gerbe d'étincelles bleu-blanc qui tournent à l'orange en refroidissant, éclair (gros halo bref et vraie lumière bleue), gerbes aux deux attaches, étincelles qui glissent sur la vitre, à-coup dans l'habitacle (`HB.dip` de js/40, dosé par « Secousses »). Les deux moitiés fouettent vers leur attache et retombent en pendant le long des façades jusqu'au trottoir (cordes à la Verlet, 10 passes, sol et mur).
- **Lampadaires** (js/03, fusionnés par js/03-scene-fusion) : frôlé, le poteau crache des étincelles chaudes à la lampe, s'éteint (halo de js/36 coupé), puis se couche vers l'avant et le trottoir en glissant un peu au pied (deux sur trois), ou penche de 0,42 radian et reste plié (un sur trois) ; gerbe au sol quand la tête touche. Ses fils (js/59) restent accrochés au poteau qui tombe et se détendent ; les fils de la portée suivante pendent 6 % plus bas et se balancent (`poteau.mou`). Le poteau d'origine est dans le décor fusionné : ses triangles (poteau, bras, tête) sont écrasés en un point, copie gardée et remise.
- **Feux de circulation sur potence** (js/87, 2 par rue) : quand le robot passe sous le bras, la potence tourne d'environ 70 degrés vers l'avant (ressort amorti) et penche un peu ; les feux restent accrochés en se balançant, sauf ceux que le robot touche : ils tombent, rebondissent, clignotent puis s'éteignent. **Cônes** (js/87) : bottés vers l'avant par les pieds du robot (1,9 m de chaque côté).
- Laissé : enseignes en drapeau (à 17,4 m de l'axe), auvents, bornes-fontaines (trottoir à 13,6 m) : hors de portée du robot, qui ne va pas au-delà de x = 9. Pas de son (rien d'obligatoire ; à ajouter avec sa propre réserve de voix si Martin le veut).
- Pièces d'origine cachées puis remises : maillage du câble (`visible`), instances des feux et des cônes (matrice à zéro, matrice d'origine gardée), triangles du lampadaire fusionné. Tout repart de zéro à chaque rue (et si js/59 ou js/87 refont leur décor), tout est remis et libéré en quittant le robot, en changeant de style ou en coupant `RXF_REGL.on`.
- Coût : réserves fixes faites au chargement (48 cordes de 24 points, 900 étincelles, 24 débris), objets Three.js créés en entrant dans le maximum et libérés en sortant, rien d'alloué par image. Au plus 7 appels de dessin, chacun seulement s'il a quelque chose à montrer : cordes, métal (poteaux, potences, feux), verre (têtes éteintes), feux allumés, cônes, têtes d'étincelles, traînées ; une lumière ponctuelle de plus, mise dans la scène en entrant (même image que les 3 de js/89). Étincelles et traînées : couleurs au-dessus de 1 (`eclat`) pour l'éclat, jamais dans le miroir de la rue mouillée ni dans les passes à matériau imposé (`onBeforeRender` met le nombre à dessiner à 0 pour une autre caméra).
- Hasard propre (`rxfR`), objets créés dans `rxfCalme` : aucun tirage dans Math.random. Simulateur du robot (`SIM_ROBOT=neuf SIM_COURSES=2 node outils/simulateur.js robot moyen`) identique avant et après : profil neuf 4,63 et 3 rues ; garage 7 500 ⚙ : ✔ et 7,92 ; 20 000 ⚙ : ✔ ✔. Tests : `tests/t-robot-max-fils.js`.
- Jamais vu en mouvement sur une vraie carte graphique (captures en rendu logiciel seulement).

## Dossier 146 (2026-12-17) : niveaux de puissance du maximum, optimisé pour le cell
Martin, sur son cell par `?ultra=1` : « lent à charger mais ensuite ça joue » ; sur un ordi de bureau faible : injouable. Demande : « optimise le pour le cellulaire ». Seulement au maximum (`styleRobotMax()`) ; hors du maximum, rien ne change, et à l'ordi en « complet » l'image est celle d'avant (même graine : identique à la nuit et au coucher, 0,02 % des pixels changent de jour, au bord des barils et des caisses passés en instances).

**Trois niveaux**, réglés à un seul endroit : `RMX_PUISS` dans `js/87-robot-max-puissance.js`. Les autres fichiers lisent `rmxPuiss()` (complet si le fichier manque ou hors du maximum).

| | Complet | Équilibré | Léger |
|---|---|---|---|
| Rapport de pixels (fois l'écran, plafond, pixels au plus, plancher) | 1,25 ; 2 ; 8,3 M ; 0,6 | 1 ; 1,5 ; 2,5 M ; 0,5 | 0,6 ; 1 ; 1,2 M ; 0,35 |
| Ombre du soleil | 4096, chaque image | 2048, chaque image | 1024, une image sur deux |
| Ombres de contact (SSAO) | demi-résolution | tiers de résolution | coupées : la brume lit la profondeur de l'image elle-même |
| Rue mouillée (miroir de js/61) | demi-écran | quart d'écran | coupée : sol mouillé brillant (même tache d'eau, matériau physique lisse, s'efface au loin, reflet réglé sur la clarté du ciel) |
| Rayons de soleil, flou en tournant, lentille | oui, oui, oui | oui, non, oui | non, non, non |
| Lampadaires de nuit (js/58) | 4 rangées, 2 avec ombres (1024) | 4 rangées, 1 avec ombres (512) | 2 rangées, sans ombres |
| Fumée et effets (js/89) : bouffées, grosses bouffées, lumières | 100 %, 300, 3 | 75 %, 210, 3 | 50 %, 150, 1 (les bouches) |
| Rue chargée (js/87-robot-max-rue) : gravats, blocs, cônes, fissures | 100 % | 75 % | 50 % (câbles 1,8 fois plus épais : en basse résolution, un câble fin devient un pointillé) |
| Fils arrachés (js/89-robot-max-fils) : étincelles, éclair bleu | 100 %, oui | 75 %, oui | 50 %, non |
| Relief des façades (js/58) | 256 × 512 | 256 × 512 | 128 × 256 |

Léger garde ce qui se voit : matériaux physiques, lumière HDR, courbe ACES, éclat, brume, néons, feu et fumée en volume, habitacle au complet.

**Choix** : réglage `dt_ultra_puiss` (auto, complet, equilibre, leger), bouton « Puissance : … » dans la Pause du robot, juste avant « Style », visible seulement au maximum ; un clic passe au suivant. **Auto** : léger au cell (`isTouch`), complet à l'ordi. Quand la baisse des pixels de js/87 (`RMX_REGL.auto`) est au plancher et que l'image reste lente 3 s (`RMXP_REGL.tBas`), on descend d'un niveau, puis 5 s de calme ; jamais on ne remonte tout seul, même à la course suivante (pas de va-et-vient). Le temps compté est le plus petit du dt du jeu et du temps réel. Changer de niveau recompile les nuanceurs une fois (nombre de lumières changé).

**Barils et caisses** (dossier 145, tous les styles) : dessinés en 5 lots d'instances (corps, cerclages, couvercles, caisses, rebords) au lieu de 27 morceaux ; les groupes du jeu restent la vérité (place, visible), recopiés à chaque image ; cibles, points de vie, placement et hasard inchangés.

**Chargement** : les lampadaires du maximum sont posés dès l'entrée (avant : une image plus tard, et tous les nuanceurs étaient compilés deux fois) ; textures du gant et du caoutchouc de l'habitacle (js/88) écrites d'un bloc au lieu d'un pixel à la fois (mêmes pixels, même hasard) ; relief des façades à demi-taille en léger.

**Mesures** (rendu logiciel, sans carte graphique : seules les comparaisons comptent ; en combat, rue 1 de jour et rue 2 de nuit ; « avant » = la version du dossier 145, qui au cell baissait déjà la résolution) :

| Cell couché (Pixel 7, 863 × 360) | Avant | Léger | Équilibré | Complet |
|---|---|---|---|---|
| Image dessinée | 863 × 360 | 863 × 360 | 1294 × 540 | 1726 × 720 |
| Appels de dessin, jour / nuit | 1555 / 2750 | 800 / 844 | 1497 / 2164 | 1500 / 2696 |
| dont ombres / miroir / SSAO / habitacle (jour) | 557 / 252 / 210 / 256 | 287 (une image sur deux) / 0 / 0 / 256 | 557 / 232 / 190 / 256 | 559 / 232 / 191 / 256 |
| Triangles, jour / nuit | 385 k / 935 k | 181 k / 194 k | 379 k / 647 k | 397 k / 942 k |
| Passes plein écran | 22 | 16 | 22 | 22 |
| Pixels dessinés par image (toutes cibles) | 3,8 M | 2,2 M | 8,1 M | 15,1 M |
| Texels d'ombre redessinés par image | 50 M | 1,6 M | 12,6 M | 50 M |
| Programmes compilés | 81 | 63 | 68 | 68 |
| Mémoire des cibles de rendu | 288 Mo | 31 Mo | 104 Mo | 334 Mo |

| Ordi 1280 × 720 | Avant | Léger | Équilibré | Complet |
|---|---|---|---|---|
| Image dessinée | 1600 × 900 | 1280 × 720 | 1280 × 720 | 1600 × 900 |
| Appels de dessin, jour / nuit | 1547 / 2732 | 786 / 830 | 1481 / 2181 | 1450 / 2626 |
| Pixels dessinés par image | 17,5 M | 6,6 M | 10,7 M | 17,5 M |
| Texels d'ombre redessinés | 50 à 63 M | 1,6 M | 12,6 à 14,2 M | 50 à 63 M |
| Mémoire des cibles | 392 Mo | 59 Mo | 113 Mo | 392 Mo |

| Chargement à l'entrée (cell, ms, rendu logiciel) | Avant | Léger |
|---|---|---|
| `mechStart` (rue, Amélioré, matériaux physiques) | 470 à 560 | 455 à 470 |
| dont relief des façades (js/58), rue 1 | 155 | 73 |
| Habitacle (js/88, `hmCreer`) | 230 à 270 | 155 à 200 (textures : 155 à 180 → 50 à 80) |
| 1re image (compilation) | 2 300 à 2 650 | 2 480 à 2 750 |
| 2e image (compilation) | 4 040 à 4 550 | 1 210 à 1 340 |
| Compilation en tout | 6,3 à 7,2 s | 3,7 à 4,1 s |

À l'ordi, compilation : 7,9 s avant, 5,3 s en complet, 3,8 s en léger.

**Pas fait, à savoir** : l'habitacle du maximum coûte 256 appels dans tous les niveaux (361 objets, 46 matériaux, js/88) : c'est le prochain levier au cell, à fusionner par matériau avec soin (pièces animées). Huit nuanceurs se compilent encore à la 2e image (objets vus plus tard) ; la compilation de toute la scène d'avance reste coupée (elle plantait le rendu logiciel). La façade d'Amélioré (js/57, 140 ms par rue) n'est pas touchée (tous les styles). Jamais vu sur un vrai cell ni sur une vraie carte graphique. Tests : `tests/t-robot-max-puissance.js`. Simulateur du robot (`SIM_ROBOT=neuf SIM_COURSES=2 node outils/simulateur.js robot moyen`) identique avant et après : profil neuf 3 et 4 rues ; garage 7 500 ⚙ : 7,96 et ✔ ; 20 000 ⚙ : ✔ ✔.

## Dossier 150 (2026-12-17) : vrais zombies 3D dans la foule du maximum
Martin : « branche les vrais modèles dans le robot ». Seulement au maximum (`styleRobotMax()`) ; hors du maximum rien ne change et rien n'est chargé. Fichier : `js/89-robot-max-foule.js` (réglages `ZF_REGL`, interrupteur `on`, livré allumé). Tests : `tests/t-robot-max-foule.js`.

**Ce qui se voit** : les zombies ordinaires (marcheur, coureur, costaud) sont dessinés par les modèles GLB (`modeles/zombie.glb`, `zombie-coureur.glb`, `zombie-costaud.glb`, fiches `docs/modeles-zombie.md` et `docs/modeles-zombies-types.md`) en foule animée (`mdlFoule`, poses cuites dans une texture d'os, un appel de dessin par type). Chaque zombie : marche (ou course pour un marcheur à plus de 2,2 m/s) calée sur sa vitesse réelle (pieds qui ne glissent pas : lecture = vitesse ÷ pas du modèle × échelle), frappe en boucle quand il attaque (le coureur bondit), sursaut au coup reçu avec l'éclair rouge des boîtes, chute à la mort accélérée pour finir avant que le jeu retire le corps (même règle de foule que `updateZombies`). Écrasé par le robot (js/75) : il est tout de suite couché. Il se tourne vers le robot (lissé), garde la tenue du jeu (couleurs de la chemise et du pantalon de `TENUES`, nuance de `zTeinte`, petite variation tirée du numéro du zombie). Taille : la tête du modèle posé tombe dans la boîte de tête du jeu (hauteur du modèle à 2,07 m × l'échelle du zombie), y compris penché en marchant.

**Le jeu ne change pas** : position, vitesse, vie, boîte de tir (`z.proxy`, `z.meshes`), `aimY`, barres, `kill` et récompenses. L'ancien dessin est caché comme dans js/86 : après la copie des poses (`zInstSync`), l'écouteur refait le même parcours, retrouve les places de chaque zombie dessiné par le modèle dans les lots d'instances et aplatit ses copies à rien. `z.g.visible` n'est jamais touché (les yeux qui luisent la nuit de js/89-robot-max-fx2 restent), rien n'est retiré de `hitMeshes`. Si le compte ne tombe pas juste une image, rien n'est aplati cette image-là (`ZF.decale`). En quittant, rien à remettre : `zInstSync` réécrit tout.

**Pas remplacés** : le gonflé (ses pustules sont des points faibles du jeu, `userData.weak`, et celles du modèle ne sont pas aux mêmes places ; son modèle a encore le ventre en boule), les autres types, monstres et boss. Tête emportée (`z.headGone`) : la foule ne sait pas cacher un os, le corps qui tombe garde sa tête (limite connue).

**Repli** : tant que les modèles ne sont pas là (chargement en tâche de fond), les boîtes restent ; si un fichier manque ou que l'analyse échoue, ce type garde ses boîtes (erreur notée une fois par le module). Si quelqu'un appelle `mdlLiberer()`, les foules sont refaites 3 s plus tard.

**Plafond et niveaux** (`ZF_REGL.niv`, suit `rmxPuiss`) : au-delà du plafond, les plus lointains gardent leurs boîtes ; un zombie sans modèle prend la place du plus lointain vivant s'il est plus près d'au moins 4 m (une fois par image).

| | Complet | Équilibré | Léger (cell) |
|---|---|---|---|
| Zombies dessinés par le modèle, au plus | 150 | 90 | 40 |
| Distance au plus | 95 m | 75 m | 45 m |
| Maillage | proche : 4 197 (marcheur), 4 600 (coureur, costaud) triangles | proche | simple : 794 à 800 triangles |
| Ombres portées | oui | oui | non |
| Appels de dessin | 3 (+ 3 dans la carte d'ombre) | 3 (+ 3) | 3 |
| Triangles au plus | environ 660 k (+ autant dans l'ombre) | environ 400 k (+ autant) | environ 32 k |
| Téléchargé (une fois, puis cache du navigateur) | 4,08 Mo (1,32 + 1,38 + 1,38) | pareil | pareil |
| Textures | 9 images 1024 (environ 50 Mo en mémoire de la carte avec les mipmaps) et 3 textures de poses (80 × 119 à 80 × 182, 150 à 233 Ko) | pareil | pareil |
| Code par image (rendu logiciel, machine chargée) | 0,23 ms pour 150, 0,06 ms pour 40 ; animation par le module 0,01 à 0,05 ms | | |

Léger : décidé sur captures au cell couché. Le marcheur seul (premier essai) mêlait de vrais corps minces et sombres à de gros blocs pâles (coureurs et costauds) : pire que tout en boîtes. Les trois types en maillage simple se lisent bien à la taille d'un écran de cell et coûtent peu (3 appels, 32 k triangles, sans ombre) ; le prix est le téléchargement de 4 Mo et environ 50 Mo de textures. Pour revenir aux boîtes au cell : `ZF_REGL.niv.leger.max = 0`.

**Captures** (rendues hors du dépôt) : ordi complet, rue 1 de jour, rue 3 de nuit, rue 2 au loin, de près, avant et après ; cell couché léger, de jour et de nuit, avant et après. Plus réaliste que les boîtes, échelle juste contre les autos, ils font face au robot, pieds au sol (reflets dans la rue mouillée). Les zombies modèles sont plus minces que les boîtes (la boîte de tir, elle, ne change pas). La nuit, la lueur des yeux de js/89-robot-max-fx2, faite pour les boîtes, couvre la tête des modèles.

**Pas vérifié** : jamais vu sur une vraie carte graphique ni sur un vrai cell ; la mémoire après plusieurs rues n'a pas pu être mesurée (le rendu logiciel plante au changement de rue sur cette machine partagée) : les foules ne sont pas refaites par rue, seulement libérées en quittant (test). Module corrigé au plus juste (`js/83-modeles.js`, `mdlAnalyserGlb`) : la minuterie de 20 s de l'analyse d'un GLB ne compte plus que le temps où la page est libre (pas d'une seconde, un pas en retard compte pour 1,5 s) ; avant, dans la suite de tests (images du maximum de plusieurs dizaines de secondes en rendu logiciel), les modèles chargés à l'entrée du robot par les autres tests étaient déclarés cassés et l'erreur allait au journal. Si l'analyse échoue quand même, ce type garde ses boîtes. Les GLB ne sont pas dans la liste de `sw.js` (hors ligne : boîtes). Simulateur du robot (`SIM_ROBOT=neuf SIM_COURSES=2 node outils/simulateur.js robot moyen`) identique : profil neuf 3 et 4 rues ; garage 7 500 ⚙ : 7,96 et ✔ ; 20 000 ⚙ : ✔ ✔.

## Dossiers 140 et 148 (2026-12-17) : vrais monstres et vrai Titan au maximum
Seulement quand `styleRobotMax()` est vrai. Le Bélier, le Grappin, le Mortier vivant (`js/89-robot-max-monstres.js`, réglages `RXM_REGL`) et le Titan (boss de carrefour et Titan roi, `js/89-robot-max-titan.js`, réglages `RXT_REGL`) sont dessinés avec les modèles animés de `modeles/` (`docs/modeles-monstres.md`, `docs/modeles-titan.md`). Le dossier 140 avait écrit la mécanique sans jamais la voir à l'écran ; le dossier 148 l'a rebranchée sur le module commun, vue sur captures et allumée.
- **Chargement** (148) : tout passe par le module `js/83-modeles.js` (`modele`, `mdlClone` avec matériaux à soi) : une analyse par fichier, le prêt commun du hasard (`mdlAnalyserGlb`), couleurs remises en sRGB pour la chaîne du maximum, libération par le module. Le chargeur à part du dossier 140 (son propre prêt de `Math.random`, son attente des mains de `js/88`) est retiré. Un fichier n'est demandé que pour une rue qui en a besoin : file de la rue (`plan.queue`), monstres présents, Titan roi de la dernière rue ; regardé à l'entrée de chaque rue puis chaque seconde. Tant qu'il n'est pas arrivé (ou s'il manque, ou si l'analyse dépasse la minuterie du module, 90 s), le monstre garde ses boîtes ; l'échec est noté une fois par le module et le fichier n'est pas redemandé.
- **Clones** : demandés au module (ils arrivent une image plus tard), puis gardés dans une petite réserve par type pour le monstre suivant (3, 2, 1 selon le niveau) ; garde du module : le maximum. Deux rues de suite : mêmes clones, aucune nouvelle copie ; robot quitté : poignées et cache du module à zéro (mesuré).
- **Boîtes cachées** : `z.inst` devient une liste vide (`zInstSync` saute le monstre), les repères `z.g.userData.lueurs` de `js/78` sont mis de côté ; `visible`, `z.meshes`, `ZBOX` et la logique ne changent pas : les tirs touchent les mêmes boîtes. Tout est remis en éteignant le maximum, à la rue suivante, en changeant de niveau et en quittant.
- **Animations selon l'état** : Bélier `charge` lente à l'approche, `gratte` sur toute la durée de l'élan, `charge`, `sonne`, `mort` ; Grappin `rampe`, `saute` calé sur le saut, `lache`, `mort` (caché sur la vitre comme ses boîtes) ; Mortier `repos`, `gonfle` sur les 0,6 s avant le tir, `crache`, `mort` ; Titan `rugit` à l'arrivée, `marche`, `frappe` avec l'impact calé sur la frappe au sol et sur ses coups, `touche` mêlé, `mort` jouée jusqu'au bout (le modèle reste à terre après le retrait du corps, puis s'enfonce).
- **Lisibilité** (148, vue sur captures) : bosse du Bélier (élan puis sonné), gorge et cratère du Mortier qui montent avant le tir, cœur du Titan plus fort que dans le 140 (4,5 ; 7 blessé ; 11 touché : il désigne le point faible comme le carré jaune des boîtes), couronne seulement sur le Titan roi. La peau luit un peu de la couleur du jeu (`RXM_REGL.peau`), surtout la nuit : sans ça, le Grappin, fin et sombre, disparaissait dans la rue de nuit (yeux du Grappin aussi plus forts). Coup reçu : la peau rougit comme les boîtes. Bande rouge, cercle et anneau de l'obus, alertes et effets de `js/78` inchangés.
- **Niveaux** (`rmxPuiss`, dossier 146), même choix pour les quatre (peu nombreux à l'écran) : complet et équilibré : modèle avec ombre portée ; léger (cell) : modèle sans ombre portée, réserve de 1, textures du Titan ramenées de 2048 à 1024 à la lecture. Passer de léger à complet en cours de route garde les textures réduites jusqu'à la sortie du maximum (le cache du module est commun).
- **Coût** (rendu logiciel, une image complète, mêmes scènes avant et après) : ordi complet, Bélier + Grappin + Mortier : 1 424 appels (1 471 avec les boîtes), 481 k triangles (366 k) ; Titan roi : 1 493 appels (1 546), 548 k triangles (420 k). Cell couché en léger, les trois : 729 appels (790), 221 k triangles (166 k) ; Titan : 730 (806), 221 k (166 k). Les appels baissent un peu (les boîtes et leurs lueurs coûtaient des lots à part) ; chaque modèle coûte un appel par matériau et par passe (Bélier 3, Grappin 2, Mortier 4, Titan 3, plus 2 de couronne pour le roi). Triangles : Bélier 8 k, Grappin 7 k, Mortier 8,5 k, Titan 23,7 k. Mémoire des textures : 3 images 1024 par monstre (environ 17 Mo chacun, partagées par tous ses clones) ; Titan 4 images 2048 et 2 de 512 (environ 90 Mo ; 25 Mo en léger). Téléchargé seulement pour la rue qui en a : 1,41, 1,35, 1,36 et 4,43 Mo.
- **Couper** : un monstre : `RXM_REGL.types.mortier = false` (il reste en boîtes) ; le Titan : `RXT_REGL.on = false` ; tout : `RXM_REGL.on = false`.
- **Pas fait** : le Grappin sur la vitre de l'habitacle reste en boîtes (un second clone dans `mr2Vitre` serait possible) ; la passe des ombres de contact (SSAO) voit les modèles dans leur pose de repos (limite du module) : pas vu de défaut à l'image.
- Tests : `tests/t-robot-max-monstres.js` (faux modèles posés dans le cache du module pour la mécanique, réduction des textures, plus la lecture et la copie du vrai `grappin.glb`). Simulateur du robot (`SIM_ROBOT=neuf SIM_COURSES=2 node outils/simulateur.js robot moyen`) identique à celui du dossier 146 : profil neuf 3 et 4 rues ; garage 7 500 ⚙ : 7,96 et ✔ ; 20 000 ⚙ : ✔ ✔. Jamais vu sur une vraie carte graphique ni sur un vrai cell.
## Dossier 149 (2026-12-17) : les vrais modèles 3D de la rue au maximum (immeubles, autos, arbres, mobilier)
Martin : « branche les vrais modèles dans le robot ». Reprend les premiers jets des dossiers 139 (immeubles) et 141 (autos, mobilier, arbres), écrits sur une machine saturée et jamais passés dans la suite, adaptés au module des modèles (dossier 147), aux niveaux de puissance (146), aux chocs (145) et aux fils arrachés (144). Seulement quand `styleRobotMax()` est vrai ; hors du maximum, rien n'est chargé ni changé.

**Fichiers** : `js/87-robot-max-decor.js` (cœur commun, autos, mobilier ; réglages `RMXD_REGL`), `js/87-robot-max-immeubles.js` (`RMXI_REGL`), `js/87-robot-max-arbres.js` (`RMXA_REGL`), tests `tests/t-robot-max-decor.js` (remplace `t-robot-max-immeubles.js`). Changement minimal de `js/03-scene.js` : `tree()` note dans `TREES` ce qu'il a déjà tiré (place, taille, espèce, couleur) et marque ses deux maillages (`userData.arbres`) ; aucun tirage de plus (duel du simulateur identique).

**Cœur commun (lots)** : chaque maillage d'un nœud d'un modèle est une poignée `mdlInstances` (un appel de dessin par matériau), réserve de taille fixe gardée d'une rue à l'autre (agrandie seulement si une rue en demande plus). Chargement par `modele()`, un fichier à la fois (six analyses en même temps dépassaient le délai du module), seulement après 6 s passées au maximum (`attente` : un passage bref ne télécharge pas 18 Mo) et jamais pendant une autre analyse (mains de js/88), délai d'analyse porté à 90 s pendant nos chargements (`RMXD_REGL.analyse`). Les objets du jeu restent dans `world` (cibles, chocs, js/59, js/89 les retrouvent), seulement cachés et remis à chaque rue, en changeant de niveau et en quittant. Tant qu'un fichier manque, ou s'il échoue, l'ancien dessin reste. Passes : une part peut être sautée dans le miroir de la rue mouillée ou dans la passe des ombres de contact (`onBeforeRender` remet le nombre d'instances avant chaque dessin). La nuit, la lumière d'ambiance HDR des modèles est ramenée à 22 % (`nuitEnv` : l'image HDR de js/58 est choisie par ville, pas par heure). Couleurs de sommets des arbres et du mobilier ramenées entre 0 et 1 (la géométrie réunie par le module les recopiait brutes : objets blancs ou noirs, à corriger un jour dans `mdlFusion` de js/83).

**Immeubles** (`RMXI_REGL.on`, allumé) : chaque boîte de `buildWorld` devient une façade de modules (rez-de-chaussée, étages, couronnement, pignons là où le côté se voit, chaînages d'angle, cheminées, cage d'escalier) devant un corps plein en retrait (seul à faire de l'ombre). Maisons complètes à Saint-Clou et Banlieue Nord (toits d'origine cachés), entrepôts au Port, la Centrale et l'église laissées telles quelles. Tout tient dans l'emprise de la boîte (aucun module à moins de 13 m de l'axe ; le robot va de -9 à 9). Budget : modèle pour les immeubles à moins de 75 m devant (`loin`), boîte peinte au-delà (la brume la couvre), reposé quand le robot avance ; chaînages, cheminées et cages d'escalier à moins de 55 m (`detail`) ; dans le miroir seulement les rez-de-chaussée et les maisons ; dans les ombres de contact seulement les rez-de-chaussée et les maisons (le corps plein, 1,25 m derrière, donne la profondeur). Vitrines de js/87-robot-max-rue coupées tant que les façades sont là, climatiseurs posés dans une vraie fenêtre, vitres lumineuses de js/68 aplaties sous les modèles.

**Autos** (`RMXD_REGL.autos.on`, allumé à l'ordi) : berline ou camionnette (choisie par la place), teinte de la boîte d'origine seulement là où la texture est grise, carcasse brûlée pour les épaves en feu et pour toute auto détruite par js/75. Le groupe du jeu reste la vérité : place, rotation et aplatissement recopiés quand ils changent (projetée : le modèle glisse avec ; écrasée : aplatissement adouci, au moins 45 %, un modèle aplati à 35 % ne se lit plus comme une auto). Niveau éloigné au-delà de 30 m, phares allumés la nuit. Cibles et boîtes de choc de js/75 inchangées.

**Mobilier** (`RMXD_REGL.mobilier.on`, allumé à l'ordi) : bornes-fontaines et blocs de béton de js/87-robot-max-rue (leur nombre suit déjà le niveau), barils des feux de la rue, et sur les trottoirs seulement (|x| de 13,6 à 18,4) bennes, poubelles renversées, bancs, palettes, panneaux tordus, sacs de sable, barricades, tas de gravats, semés par un hasard à part qui évite autos, lampadaires, arbres, barils et caisses. Pas remplacés : lampadaires, feux de circulation et cônes (js/89-robot-max-fils les arrache et les botte) ; rien d'ajouté ne ressemble à un objet cassable du jeu (barils et caisses de js/75).

**Arbres** (`RMXD_REGL.arbres.on`, allumé à l'ordi) : sapins et feuillus du modèle aux places, tailles et couleurs de `tree()`, arbre mort de temps en temps, buisson et touffes d'herbe au pied ; niveaux éloignés au-delà de 38 m ; brise dans le nuanceur ; feuillage redessiné avec sa découpe dans la passe des ombres de contact (sans les ombres du soleil refaites).

**Niveaux** : complet et équilibré : tout. Léger (cell) : seulement les immeubles, sans chaînages, cheminées ni cages d'escalier, sans ombre des modules, images du modèle ramenées à 1024 ; autos, mobilier et arbres à l'ancien dessin, leurs fichiers ne sont pas téléchargés.

| Coût | Complet (ordi) | Léger (cell) |
|---|---|---|
| Téléchargé | 18,4 Mo (immeubles 4,3, berline 2,2, brûlée 2,4, camionnette 2,2, mobilier 3,5, arbres 3,8) | 4,3 Mo (immeubles) |
| Appels de dessin, image entière, même rue avec et sans (jour ; ordi 800 × 450, cell Pixel 7 couché) | 388 à 445 de moins (rues 1, 2, 4, 5) | 28 de moins à 19 de plus |
| Triangles, image entière (toutes les passes), même rue avec et sans, jour | +416 k (Port), +579 k (Val-des-Cendres), +604 k (Saint-Clou), +635 k (Centre-ville) ; la nuit +1,08 M (mesure bruitée : feux et fumée changent d'une image à l'autre ; nos modèles eux-mêmes restent à 460 k) | +80 k (Saint-Clou), +104 k (Val-des-Cendres) |
| Mémoire des images des modèles (avec les mipmaps) | 387 à 477 Mo (39 à 56 images, surtout les autos : 2048 pour la carrosserie) | 16 Mo (3 images 1024) |
| Nos modèles seuls, Val-des-Cendres, par image | vue 94 appels, 269 k triangles (ombres comprises) ; miroir 67 k ; ombres de contact 133 k | 47 appels, 106 k |

Les appels de dessin baissent : les boîtes, vitrines et arbres fusionnés remplacés coûtaient plus d'appels (une boîte par immeuble dans chaque passe) que les lots par matériau.

**Simulateurs** : `node outils/simulateur.js duel`, « Empreinte du duel » identique avant et après (5/23,0/15,0/18 ; ... ; 84221/27,12762/14,7969/33 ; ...). `SIM_ROBOT=neuf SIM_COURSES=2 node outils/simulateur.js robot moyen` identique : profil neuf 3 et 4 ; garage 7 500 ⚙ : 7,96 et ✔ ; 20 000 ⚙ : ✔ ✔.

**Pas vérifié, à savoir** : jamais vu sur une vraie carte graphique ni sur un vrai cell (captures en rendu logiciel seulement, jour et nuit, rues 1, 2 et 5). Les façades restent un peu claires la nuit. Le passage boîte peinte vers modèle à 75 m se voit peut-être en avançant (brume au maximum à cette distance). Les immeubles de la Centrale et l'église ne sont pas habillés.

## Dossier 151 (2026-12-17) : cabine fermée au maximum, le « gros rond », pièces fixes fusionnées
Martin : « On voit un gros rond dans l'écran, j'aimerais plus un genre de cab fermée avec une vitre. Qu'on se sente assis dans le mech mais qu'on voie partout avec les armes à chaque bord. » Seulement quand `styleRobotMax()` est vrai ; hors du maximum, rien ne change. Visuel seulement. Fichier : `js/88-robot-cabine-max.js` (réglages `CAB_REGL`, interrupteur `on`), plus de petits changements dans `js/88-robot-habitacle-max.js`, `js/88-robot-mains-max.js` et une ligne dans `js/40-robot-habitacle.js` (texte du bouton).
- **Le gros rond** : le halo du soleil (sprite additif de `js/03-scene.js`, 80 × 1,3 unités), que l'éclat HDR du maximum gonfle en disque blanc juste au-dessus de l'horizon, au milieu de l'écran (vu au cell : en léger, la lentille de `js/87` est coupée, ce n'était donc pas son vignettage). La nuit, les halos des lampadaires (`js/36`) faisaient de gros ronds rouges. Au maximum : halo du soleil à 38 % de sa taille et 60 % de sa force (`CAB_REGL.soleil`), halos des lampadaires à 45 % de leur taille et de leur force (`CAB_REGL.halos`), remis en sortant. Le vignettage de la lentille (×0,2) et de la courbe de couleurs (×0,35) est baissé quand la cabine se voit : c'est le cadre qui assombrit les bords (valeurs multipliées après `js/87`, qui les repose à chaque image ; `js/87` n'est pas modifié). La poussière de l'ancienne vitre et des gouttes suivait un rond autour du centre : rectangle arrondi maintenant.
- **Cabine** (niveau « Habitacle : cabine fermée », valeur `complet` de `dt_mech_vue`, la vue par défaut quand rien n'est gardé ; « intermédiaire » et « dégagé » restent comme avant, les préférences gardées ne changent pas) : deux montants fins qui montent en s'écartant, joint de vitre, câbles et colliers, goussets au toit, traverse, arceau du toit avec bande jaune, toit sombre à nervures, jambes de force vers les vitres de côté, seuils des vitres de côté, console de toit (écran du cap et du moteur, deux cadrans à aiguille : chaleur du minigun, allure), écrans accrochés aux montants dans les coins du haut (radar des zombies proches et rue ; blindage), consoles basses dans les coins du bas (chaleur du minigun ; roquettes chargées), accoudoirs du siège sous les manettes, genoux du pilote, vitre avec poussière le long du cadre, rayures et reflets en bandes obliques (jamais de rond). Chaque pièce est posée à une place de l'écran selon le format (`CAB_REGL.formes` : ordi, couché, vertical), refaite quand le format change. Au cell couché, pas de console de toit (la barre du blindage passe là). Au cell vertical : montants, traverse, arceau et console de toit seulement.
- **Armes** : dehors, par les vitres de côté, à côté des montants (jamais derrière), au-dessus des seuils (`HMC.niveaux.complet.armes` : x 0,69, haut à −0,24) ; jamais devant les écrans.
- **Part de l'écran couverte** (rendu à part de l'habitacle, `__cadrage.mesure(w, sansArmes)`, rue 1, mains du modèle) : ordi 16:9 : 32,8 % la cabine seule, 36,7 % avec les armes ; cell couché (Pixel 7, 2,22) : 31,5 % et 35,3 % ; cell vertical : 21,3 % et 23,1 %. Avant (intermédiaire) : 21 %, 20,2 %, 23,7 % ; ancien complet à l'ordi : 36,3 %. Case du milieu (tiers central en largeur et en hauteur) : 0 % couverte dans les trois formats ; zone centrale de `HMC.centre` libre (test triangle par triangle pour les pièces fusionnées).
- **Appels de dessin** (scène de l'habitacle, rue 1 à l'arrêt, mains du modèle) : les pièces fixes de chaque bloc (plafond, rebord, montants, boîtiers, tableau de bord, verre, carters, lance-roquettes, manettes) sont fusionnées par matériau à la création, les halos des voyants d'un bloc ne font qu'un objet (couleur par sommet qui respire), les nez des roquettes un seul objet (part dessinée selon la recharge) ; mains, doigts, gâchette, bouton, aiguilles et voyant d'état restent à part. En léger, moins de matériaux (petits métaux, pièces sombres, voyants d'une seule couleur par sommet) ; l'habitacle est refait si le niveau de puissance change. Ordi (complet) : cabine 70 (ancien complet 274), intermédiaire 69 (188), dégagé 52 (128). Cell couché (léger) : cabine 45 (ancien complet 276), intermédiaire 52 (192), dégagé 36 (128) ; cell vertical : cabine 51 (intermédiaire avant : 198).
- Aucun tirage dans `Math.random` (création dans `hmCalme`) ; tout est libéré en quittant le robot, en changeant de style ou de niveau ; rien ne reste d'une rue à l'autre. Tests : `tests/t-robot-cabine-max.js` (cabine seulement au maximum, rien ne reste, part couverte et tiers central pour 16:9, 20:9 et 9:20, armes à côté des montants, appels de dessin sans les mains : la main gantée du modèle demande près d'une minute d'analyse en rendu logiciel). Simulateur du robot identique : profil neuf 3 et 4 rues ; garage 7 500 ⚙ : 7,96 et ✔ ; 20 000 ⚙ : ✔ ✔.
- **Pas vérifié** : jamais vu sur un vrai cell ni une vraie carte graphique ; les écrans des coins sont petits à l'ordi (texte lisible de près seulement) ; au cell, les boutons tactiles couvrent toujours une partie des armes (interface HTML non touchée, comme avant).

## Succès
Briseur de rues (5, 15, 30 rues en une course) et Broyeur (500, 5 000, 25 000 zombies), cachés tant que le robot est verrouillé (`js/51-succes-modes.js`). Dossier 102 : Course réussie (1, 5, 20 courses) et Grimpeur de tours (tours 3, 6, 10), repris de `P.mechFin` au chargement.

## À équilibrer en jouant
Longueur des rues, blindage, croissance des armes et des zombies. Dossier 145 : zone et coût de l'écrasement (0,35 coup par zombie), coût des autos (4 %, 8 % en feu), recul contre les gros, points de vie des autos (temps du minigun : 4,6 s), barils au milieu de la rue.
