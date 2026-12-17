# Règles pour les agents qui travaillent sur Dernier toit

Lire ce fichier au complet avant de toucher au code. Pour un gros ajout, lire aussi `docs/architecture.md`.

## Le jeu
Jeu de tir défensif 3D en navigateur (Three.js r128, copie locale dans `lib/`), en ligne sur GitHub Pages : https://martymart40.github.io/Defense-zombie/
Trois modes : le toit (campagne de 6 villes et mode infini), le robot de combat, et le RTS « Guerre des robots ».

## Documentation
| Fichier | Quoi |
|---------|------|
| `docs/architecture.md` | Comment le code est bâti : ordre des fichiers, plages de numéros, registre des modes, ajouter un mode |
| `docs/conception.md` | Concept et décisions de Martin pour le toit |
| `docs/robot.md`, `docs/rts.md` | Une fiche par mode : concept, fichiers, chiffres, décisions, à équilibrer |
| `docs/graphismes.md` | Niveaux de style graphique (Actuel, Amélioré, Haute définition, Ultra) : feuille de route |
| `TACHES.md` | En cours, à faire, à valider par Martin, dernières tâches faites |
| `docs/historique.md` | Toutes les tâches faites plus anciennes |
| `tests/LISEZMOI.md` | Comment marchent les tests |
| `docs/equilibrage.md` | Dernier rapport du simulateur d'équilibrage (`node outils/simulateur.js`) |

## Carte du code
- `index.html` : écrans, HUD, boutons et la liste des scripts, dans l'ordre. `css/style.css` : tout le style.
- `lib/three.min.js` : Three.js r128 (ne pas modifier ; secours sur cdnjs si absent). `lib/three-effets.js` : effets d'image de r128 (éclat, FXAA), ne pas modifier. `lib/three-hd.js` : EXRLoader, SSAO et Reflector de r128 pour la Haute définition et Ultra, ne pas modifier. `hdri/` : images HDR (Poly Haven, CC0).
- `manifest.webmanifest`, `sw.js`, `icones/` : application installable. `sw.js` sert la copie en cache seulement sans réseau.
- `outils/` : `lancer-tests.js` (toute la suite dans Chromium), `version.sh` (change les ?v= avant une mise en ligne), `simulateur.js` et `sim-bot.js` (simulateur d'équilibrage, rapport dans `docs/equilibrage.md` ; `sim-page.js` et `sim-horloge.js` isolent chaque page et fixent l'heure et le hasard : même graine, même résultat), `mesure-perf.js` (appels de dessin, temps de la boucle, allocations, captures comparées pixel à pixel). `.github/workflows/tests.yml` lance les tests sur GitHub à chaque push.
- `js/NN-nom.js`, chargés dans l'ordre du numéro :

| Fichiers | Rôle |
|----------|------|
| 00 base | Outils (`$`, `store`, `fmt`, `rand`, `clamp`), journal des erreurs cachées (`errNote`, `JOURNAL`), registre des modes `Jeu` |
| 01 son | Sons et musique (`Snd`) |
| 02 villes | Les 6 villes (`LOCS`) ; la 6e, la Centrale, depuis le dossier 117 |
| 03 scène | Scène, caméra, rendu, décor de la rue (`buildWorld`) ; `03-scene-fusion` : décor fixe fusionné, un appel de dessin par matériau (`fixe(m)`, `docs/architecture.md`) |
| 04 arme en main, modèles, anim | Arme tenue : base et mains (`04-arme-en-main`), les modèles (`04-arme-modeles` : pistolet, pompe, assaut, sniper ; `04-arme-modeles2` : arbalète, lance-flammes, minigun, lance-roquettes, canon électromagnétique, arc), douilles et animations (`04-arme-anim`) |
| 05 particules | Particules |
| 06 données | Armes, améliorations, difficulté (`WEAPONS`, `WUPG`, `CITY_SCALE`) |
| 07 zombies | Zombies de base, apparition, `damage`, `kill` |
| 08 tir | `fire()` |
| 09 vagues | Vagues, écrans, fin de partie |
| 10 boutique | Boutique entre les vagues |
| 11 HUD, 12 souris, 13 tactile, 14 menus | Interface et entrées |
| 15 boucle | Boucle du jeu (`update`, `visuals`) |
| 16 atelier, 17 défenses | Ferraille et défenses automatiques |
| 18 types, 19 boss, 35 monstres | Zombies spéciaux, boss, monstres |
| 20 armes, 34 arsenal | Armes spéciales, armes lourdes et accessoires |
| 21 pouvoirs | Grenade, molotov, frappe aérienne |
| 22 ambiance, 36 rendu | Météo, musique, qualité graphique |
| 23 rue, 23 survivants, 24 compagnon | Barils, caisses, civils (`23-rue`) ; survivants tireurs (`23-survivants`) ; compagnons |
| 25 défi, 26 combos, 28 infini, 30 missions | Défi du jour, combos, mode infini, succès et missions |
| 27 perf | Rendu des foules, images par seconde |
| 29 repères, 31 punch, 33 écritures | Repères sans son, ralenti et chiffres, textes à gauche |
| 32 sauvegarde | Sauvegarde dans un fichier |
| 37 bruitages, 38 vibrations | Sons placés, vibrations du cell |
| 39 à 40 | Mode robot (`docs/robot.md`) : 39 robot, 40-robot-monstres vagues et carrefour, 40-robot-fin course de 9 rues et tours, 40-robot-habitacle habitacle, manettes et jambes (réglage dt_mech_vue) |
| 41 à 44 | Mode RTS (`docs/rts.md`) : 41 données et vallée, 42 unités et partie, 42-rts-combat zombies, IA et boucle, 43 pilotage, 44 interface |
| 45 sauvegarde RTS | Partie RTS en cours gardée (dt_rts_partie), bouton « Continuer la guerre » |
| 46 application | Jeu installable (avec `manifest.webmanifest`, `sw.js`, `icones/`) : plein écran, marche sans réseau |
| 47 astuces RTS | Bulles d'astuces des premières parties RTS, une fois chacune (dt_rts_astuces) |
| 48 liste RTS | Choisir les unités une par une (rangée « Unités » repliable, dt_rts_liste ; Tab, double-clic) |
| 49 commandement RTS | Mini-carte, point de ralliement, alerte « Base attaquée », Tenir la position, mode photo |
| 50 sauvegarde robot | Course du robot gardée au début de chaque rue (dt_mech_partie), « Continuer le robot » |
| 51 succès des modes | Succès du robot et du RTS (ajoutés à ACH) |
| 52 statistiques | Écran « 📊 Statistiques » : temps par mode, combat, records, arme préférée (P.vie) |
| 53 tutoriel | Tutoriel du toit facultatif : proposé une fois à un nouveau joueur, 6 bulles, « Passer », « Revoir » dans Comment jouer (P.tuto) |
| 54 postes RTS | Postes de pilotage des véhicules (tank, Apache, chasseur, AC-130 à 3 postes), munitions des avions, 2 avions par aérodrome |
| 55 niveaux RTS | Les armes des véhicules embellissent avec leurs améliorations : traînée, son, explosion, recul, éclair, détails du modèle (3 paliers) |
| 55 effets RTS | Effets de tir de toutes les armes du RTS dès le niveau 0 (`js/55-rts-effets.js`) : traçantes, obus, roquettes avec corps, traînée et explosion, rayons, éclairs, flammes, crachats ; réserves de taille fixe, plafonds plus bas au cell ; les paliers de 55-rts-niveaux ajoutent par-dessus |
| 56 postes des robots | Poste de pilotage des petits robots : visière et bras avec l'arme de chaque robot, détails selon les améliorations |
| 57 graphismes | Style graphique (Pause, dt_style) : Actuel, Amélioré (textures, vraies ombres, éclat, couleurs), Haute définition ou Ultra sur le toit (`docs/graphismes.md`) |
| 58 graphismes HD | Style Haute définition : matériaux physiques, lumière HDR (`hdri/`), couleurs linéaires, ACES, SSAO, lampadaires de nuit qui éclairent (`lib/three-hd.js` chargé au besoin) |
| 59 décor HD | Haute définition : autos détaillées (roues, vitres, phares), fils électriques, débris dans la rue (autos marquées dans `03-scene` : `userData.auto`) |
| 60 zombies HD | Haute définition : zombies en matériaux physiques (crasse, sang, relief), sang au sol, flou de profondeur en visant |
| 61 ultra | Style Ultra (ordi seulement) : rue mouillée qui reflète (Reflector), rayons de soleil, ombres douces (VSM), ombres de contact pleines |
| 62 ressenti | Ressenti du tir sur le toit : coup de caméra et recul dosés par arme, sang et poussière aux impacts, marqueur tête et tué, sursaut et mort poussée des zombies, sons tête et tué, gel sur un gros coup ; réglage « Secousses » (dt_secousses). Seulement visuel et sonore |
| 63 monstres du toit | Hurleur, fouisseur, revenant : 3 monstres du toit avec chacun sa parade (`docs/conception.md`) |
| 64 crise | Moments de crise sur le toit : assauts annoncés (paquet serré puis creux, total de la vague inchangé), brèche (dernier souffle une fois par partie, rechargé par boss en infini), danger sous 30 % (bord rouge, barre qui clignote, cœur). Réglages : `CRISE` en haut du fichier ; mesure : `node outils/mesure-crise.js` |
| 65 Ruche RTS | But du RTS et danger qui monte : la Ruche (8 nids détruits la font sortir, la détruire libère la vallée), vallées (P.rtsVallee, P.rtsLib), sièges annoncés ; réglages dans `RTS_REGL` (`js/41-rts.js`) |
| 66 visée | Visée du toit : zoom selon l'optique (mires, point rouge, lunette ×4, lunette du sniper), cadre de lunette pour toute lunette ; réglages dans `VISEE` (`docs/conception.md`) |
| 67 style du robot | Style Amélioré dans le robot : bouton « Style » de la Pause du robot, ombres des jambes ; le gros du travail est dans `js/57-graphismes.js` (`styleIci`, `styleRobot`, `styleSoleilPlacer`) |
| 68 décor du toit | Décor vivant du toit : fenêtres qui s'allument et s'éteignent (une seule géométrie), bord du toit (sacs, caisse, cheminée), état visible de la barricade ; réglages `TD_REGL` ; les fenêtres allumées ne sont plus peintes par `03-scene` (`LIT = 0`) |
| 69 sons du RTS | Un son par famille d'arme du RTS, placé selon la distance, plafond de voix, moments (siège, Ruche, base attaquée), moteur en pilotant ; mesure : `node outils/mesure-sons-rts.js` |
| 70 sons du robot | Pas calés sur les vrais pieds, fond de machine, armes vues de l'habitacle, alarmes de surchauffe et de blindage, Titan roi ; réglages `RSN_REGL` |
| 70 sons des monstres du robot | Sons du Bélier, du Grappin et du Mortier vivant (`js/70-robot-sons-monstres.js`, chargé juste après `70-robot-sons`) ; réglages `RSN_REGL.mons` |
| 71 Centrale | La 6e ville du toit (dossier 117) : irradié (flaque qui ronge la barricade), boss « le Cœur » et ses 3 transformateurs, gyrophares, vapeur, cendres, lueur ; réglages `CTR`. Décor : `centraleRue` et `centraleFond` dans `03-scene` ; robot, défi et déblocage de l'infini restent sur les 5 premières villes (`docs/conception.md`) |
| 72 style du RTS | Style Amélioré dans le RTS (Haute définition et Ultra y donnent Amélioré) : sol texturé de la vallée, dalle de la base, usure des machines, ombres du soleil, éclat des tirs, bouton « Style » de la Pause du RTS ; mesure : `node outils/mesure-style-rts.js` (`docs/graphismes.md`) |
| 73 monstres du robot | Bélier (pas de côté), Grappin (secouer le torse), Mortier vivant (bouger) : 3 monstres du robot à parade, dès la rue 4 du tour 1 ; réglages `MR2_BEL`, `MR2_GRA`, `MR2_MOR`, `MR2_PLAN` (`docs/robot.md`) |
| 74 monstres du RTS | Sapeur (court sur les tourelles : mitrailleurs ou barricade devant), Pilonneur (crache de loin sur les bâtiments : tireur d'élite ou troupe envoyée), Carapace (balles à 12 % : explosifs, feu, Tesla) : 3 monstres du RTS à parade, après 10 minutes en vallée 1 ; réglages `RM_REGL` ; banc : `node outils/mesure-monstres-rts.js` (`docs/rts.md`) |
| 75 chocs du robot | Changement de jeu du robot, dans tous les styles : le robot qui marche écrase les zombies ordinaires et percute monstres, autos, caisses et barils au prix du blindage ; ce décor a des points de vie et se détruit aux armes selon l'arme (`MECH_W`) ; barils et caisses posés à chaque rue par un hasard à part ; écoute `Jeu.on('robotPas')` et `Jeu.on('explosion')` émis par `js/39-robot.js` ; réglages `RC_REGL` (interrupteur `on`) ; banc : `node outils/mesure-robot-choc.js` (`docs/robot.md`) |
| 76 sons de la Centrale | Fond électrique du lieu, compteur Geiger de l'irradié, grésillement de la flaque, tous les moments du Cœur (tir absorbé, transformateur détruit, bouclier qui tombe), alarme aux vagues de boss ; seulement à la Centrale ; réglages `CTS_REGL` ; mesure : `node outils/mesure-sons-centrale.js` |
| 77 variété des zombies | Foule moins pareille sur le toit, visuel seulement : palette de la tenue civile par ville, cheveux ou tuque, taches, bedaine ; zombies ordinaires seulement, pas dans le robot ni le RTS ; aucun tirage dans `Math.random` ; réglages `ZV_REGL`, `ZV_VILLES` (`docs/graphismes.md`) |
| 78 effets des monstres du robot | Visuel seulement : détails des modèles du Bélier, du Grappin et du Mortier vivant, poussière, briques, traînées, fissures sur la vitre, anneau qui se resserre sur le cercle de l'obus, couronne du Titan roi ; réserves fixes, hasard à part (`docs/robot.md`) |
| 79 vallée du RTS | Vallée vivante, visuel seulement : décor fixe semé par vallée (rochers, buissons, épaves, poteaux), cratères, flaques d'acide et traces de chenilles en réserve fixe, carcasses, fumée et flammes des bâtiments abîmés, poussière, lueur des nids, drapeau du QG ; aucun tirage dans `Math.random` ; réglages `RV_REGL` (`docs/rts.md`) |
| 81 ciel | Ciel et météo du toit en Actuel et Amélioré, visuel seulement : dôme du ciel (nuages en deux couches, étoiles, voie lactée, lune avec sa phase), ciel couvert par mauvais temps, rideaux de pluie au loin, éclair dessiné dans le ciel, pluie en traits et éclaboussures ; remplace les nuages en sprites de `36-rendu` ; pas en Haute définition, Ultra, robot ni RTS ; réglages `CIEL_REGL` (`docs/graphismes.md`) |
| 82 mise en scène des boss | Boss du toit, visuel et sonore seulement : lueur et gerbe à l'arrivée, sous-titre de menace, cri par boss, paliers à 50 % et 25 %, grondement à l'approche, chute vers l'arrière et cadavre (`js/82-boss-scene.js`, `js/82-boss-sons.js`) ; version abrégée en infini ; pas le Cœur, pas le robot ni le RTS ; aucun tirage dans `Math.random` ; réglages `BS_REGL`, `BSS_REGL` ; mesure : `node outils/mesure-boss-scene.js` (`docs/conception.md`) |
| 83 modèles 3D | Module commun des modèles GLB bâtis par script Blender : chargement à la demande, une analyse par fichier, copies avec squelette (`mdlClone`), instances (`mdlInstances`), foule animée par texture d'os (`mdlFoule`, `js/83-modeles-foule.js`), libération (`mdlLiberer`) ; ne fait rien tant que personne ne l'appelle ; aucun tirage dans `Math.random` ; réglages `MDL_REGL` (`docs/modeles.md`) |
| 84 animations du RTS | Unités et bâtiments qui vivent, visuel seulement : jambes et torse des robots, tourelle du tank qui suit la cible, Apache qui penche, recul au tir, fumée sous 30 % de vie, sortie d'usine, morts, construction dans un échafaudage, porte de l'usine, radar du QG, écroulement (`js/84-rts-anim.js`, `js/84-rts-anim-bat.js`) ; tout passe par `Jeu.on('image')`, aucun tirage dans `Math.random` ; réglages `RA_REGL`, `RA_BAT` (`docs/rts.md`) |
| 85 explosions | Explosions et pouvoirs du toit, visuel et sonore seulement : boule de feu, fumée, débris, onde de choc, trace brûlée, feu vivant du molotov, annonce et passage de la frappe, impact du canon électromagnétique (`js/85-explosions.js`), sons placés avec leur propre réserve de voix, jamais `Snd.voix` (`js/85-explosions-sons.js`) ; lit les réserves du jeu à chaque image, aucun crochet ; aucun tirage dans `Math.random` ; réglages `EX_REGL`, `EXS_REGL` ; mesure : `node outils/mesure-explosions.js` (`docs/conception.md`) |
| 86 zombies du RTS | Zombies, nids et Ruche qui vivent, visuel seulement : allure par type, frappe, sursaut, sortie de terre, morts selon l'arme (balle, explosif, feu, Tesla), nids qui respirent, pondent, s'abîment et crèvent, Ruche qui sort de terre (`js/86-rts-zombies-anim.js`, `js/86-rts-nids-anim.js`) ; corrige seulement les copies des lots d'instances après `zInstSync`, nids dessinés par une copie ; plafond de zombies corrigés par image (`RZ_REGL.max`) ; aucun tirage dans `Math.random` (`docs/rts.md`) |
| 87 image du robot au maximum | Seulement quand `styleRobotMax()` est vrai : la chaîne Haute définition et Ultra tourne dans le robot (`styleHDIci`, `styleCalme` dans `js/57`), ombres 4096, rue mouillée qui suit le robot, brume de hauteur, flou en tournant, lentille, habitacle dessiné dans l'image avec la même lumière (`js/87-robot-max.js`) ; rue chargée en instances, refaite à chaque rue : néons, vitrines, escaliers de secours, gravats, feux, câbles (`js/87-robot-max-rue.js`) ; réglages `RMX_REGL` (`docs/robot.md`) |
| 87 puissance du robot au maximum | Niveaux de puissance du maximum (`js/87-robot-max-puissance.js`) : complet, équilibré, léger, réglés dans `RMX_PUISS` et lus par `rmxPuiss()` dans `js/57`, `58`, `61`, `87`, `88`, `89` ; choix automatique (léger au cell, complet à l'ordi, descente d'un niveau si l'image reste lente, jamais de remontée seule), réglage `dt_ultra_puiss`, bouton « Puissance » de la Pause du robot (`docs/robot.md`) |
| 87 décor en modèles du robot au maximum | Seulement quand `styleRobotMax()` est vrai, visuel seulement : immeubles en modules et maisons (`js/87-robot-max-immeubles.js`, `RMXI_REGL`), autos qui suivent les chocs de `js/75`, mobilier des trottoirs (`js/87-robot-max-decor.js`, `RMXD_REGL`), arbres aux places de `tree()` (`js/87-robot-max-arbres.js`, liste `TREES` de `js/03-scene`) ; lots d'instances par matériau (`mdlInstances` de `js/83`), fichiers chargés un à la fois, objets d'origine cachés puis remis à chaque rue et en quittant, ancien dessin sans le modèle ; en léger, immeubles allégés seulement ; aucun tirage dans `Math.random` (`docs/robot.md`) |
| 88 habitacle du robot au maximum | Seulement quand `styleRobotMax()` est vrai : habitacle qui encadre la vue (plafond, montants, boîtiers, afficheurs, vitre), manettes détaillées, bras remontés, métal physique (`js/88-robot-habitacle-max.js`) ; place de chaque bloc calculée selon le format de l'écran, centre toujours libre, trois niveaux de vue (intermédiaire, dégagé, complet ; `dt_mech_vue`, réglages `HMC`) ; mains gantées du modèle `modeles/main-gantee.glb` chargé à la demande, gauche par miroir, repli en code (`js/88-robot-mains-max.js`) ; cache les pièces de `js/39` et `js/40` et les remet en quittant (`docs/robot.md`, `docs/modeles.md`) |
| 88 cabine du robot au maximum | Seulement quand `styleRobotMax()` est vrai, visuel seulement : cabine fermée du niveau de vue « complet » (montants de verrière, traverse, arceau, console de toit, écrans dans les coins avec de vraies valeurs, consoles basses, accoudoirs, genoux, vitre), posée selon le format de l’écran par le cadrage de `js/88-robot-mains-max.js`, centre toujours libre, armes visibles de chaque côté ; fusion des pièces fixes de l’habitacle par bloc et par matériau ; réduit le halo du soleil, les halos des lampadaires et le vignettage au maximum et les remet en sortant (`js/88-robot-cabine-max.js`) ; aucun tirage dans `Math.random` ; réglages `CAB_REGL` (interrupteur `on`) (`docs/robot.md`) |
| 89 effets du robot au maximum | Seulement quand `styleRobotMax()` est vrai (style Ultra, ordi, robot ; prédicat dans `js/57`) : explosions, fumée et feu en volume par nuanceur, flamme de bouche, traçantes, roquettes avec corps et traînée, impacts, sang, zombies en matériaux physiques, yeux qui luisent, poussière, autos qui brûlent, 3 lumières fixes (`js/89-robot-max-fx.js`, `js/89-robot-max-fx2.js`) ; visuel seulement, aucun tirage dans `Math.random` ; réglages `RXX_REGL` (`docs/robot.md`). Modèles 3D bâtis par script Blender : `docs/modeles.md` et une fiche par modèle `docs/modeles-*.md`, scripts dans `outils/blender/`, fichiers GLB dans `modeles/`, ciels dans `hdri/ciel-*.exr`, pages d'essai dans `essais/`, chargeurs `lib/three-gltf.js` et `lib/three-squelette.js` (chargés à la demande, pas dans `index.html`) |
| 89 fils arrachés du robot au maximum | Seulement quand `styleRobotMax()` est vrai, visuel seulement : câbles pris par le robot qui se tendent et cassent (éclair, étincelles, cordes qui pendent), lampadaires frôlés qui tombent, feux sur potence, cônes bottés (`js/89-robot-max-fils.js`) ; cache les pièces de `js/87`, `js/59` et du décor fusionné et les remet à chaque rue et en quittant ; réserves fixes, aucun tirage dans `Math.random` ; réglages `RXF_REGL` (`docs/robot.md`) |
| 89 foule du robot au maximum | Seulement quand `styleRobotMax()` est vrai, visuel seulement : marcheur, coureur et costaud dessinés par leur modèle animé en foule (`mdlFoule` de `js/83`, un appel de dessin par type), marche calée sur la vraie vitesse, frappe, sursaut, chute ; boîtes de tir et jeu inchangés, l'ancien dessin aplati après `zInstSync` ; repli sur les boîtes sans le modèle ; plafonds par niveau de puissance ; aucun tirage dans `Math.random` (`js/89-robot-max-foule.js`) ; réglages `ZF_REGL` (interrupteur `on`) (`docs/robot.md`, `docs/modeles-zombie.md`) |
| 89 monstres du robot au maximum | Seulement quand `styleRobotMax()` est vrai, visuel seulement : Bélier, Grappin, Mortier vivant (`js/89-robot-max-monstres.js`) et Titan (`js/89-robot-max-titan.js`) dessinés par leur modèle animé (`mdlClone` de `js/83`), chargés seulement pour une rue qui en a besoin, animations calées sur l'état du jeu ; boîtes de tir et repères inchangés, repli sur les boîtes sans le modèle ; réserve de clones par type, libérée en quittant ; aucun tirage dans `Math.random` ; réglages `RXM_REGL` (`docs/robot.md`, `docs/modeles-titan.md`) |
| 90 branchements | Branche le registre `Jeu` sur le jeu commun ; toujours le dernier |

Les const, let et function de haut niveau sont partagés entre tous les fichiers (portée globale). Un fichier peut appeler une fonction d'un fichier plus loin **seulement à l'intérieur d'une fonction**, jamais au chargement. Chaque fichier commence par `'use strict';`.

## Travail à plusieurs dossiers (décidé avec Martin le 2026-11-13)
Martin parle à une seule conversation, le chef de chantier. Lui seul fusionne et met en ligne.
- Un seul chef de chantier à la fois. La nuit du 12 au 13 novembre 2026, deux conversations ont dirigé le chantier en même temps sans le savoir : un dossier (le feeling du tir) a été fait en double et jeté. Avant d'ouvrir un dossier : `git fetch`, puis lire « En cours » dans `TACHES.md` sur `origin/main`. Si un commit de main ne vient pas de toi, quelqu'un d'autre pousse : arrête-toi et dis-le à Martin avant de continuer.
- Si deux conversations doivent quand même pousser sur main : fusionner `origin/main` dans sa branche, relancer toute la suite, puis pousser en avance rapide seulement, jamais de push forcé ; chacun ajoute ses lignes dans `TACHES.md` sans réécrire celles de l'autre.
- Un dossier = un sous-agent sur Opus (`model: opus`), dans sa propre copie du dépôt (`isolation: worktree`). Trois dossiers à la fois au plus (4 processeurs, chaque agent lance les tests).
- Des dossiers qui touchent des fichiers différents : un par mode (toit, robot, RTS) va bien ; jamais deux dossiers sur le même mode en même temps.
- Les sous-agents ne touchent pas à `TACHES.md`, `docs/historique.md`, `index.html`, ni au numéro de version, et ne poussent rien. Ils rendent : ce qui est fait, les fichiers touchés, le résultat des tests, ce qui n'est pas vérifié.
- Chaque sous-agent sert le jeu sur son propre port (8766, 8767, 8768) : `python3 -m http.server 8766` dans sa copie, puis `node outils/lancer-tests.js http://localhost:8766/`.
- Le chef de chantier écrit la consigne (but, fichiers, ce qui est déjà écarté, comment vérifier), relit le résultat, fusionne un dossier à la fois, relance toute la suite, met `TACHES.md` et la fiche du mode à jour, puis met en ligne.
- Dossier flou (« trouve ce qui cloche ») : le chef de chantier fait d'abord le diagnostic lui-même avec le simulateur, puis délègue l'exécution.
- Pour juger un chiffre : `node outils/simulateur.js duel` (armes du toit) et les bancs décrits dans `docs/rts.md`, `docs/robot.md` et `docs/conception.md`. Les campagnes complètes varient trop d'une partie à l'autre.

## Règles
1. Touche d'abord les fichiers de ta tâche. Si tu dois en toucher un autre, garde le changement minimal et dis-le dans ton rapport.
2. Nouveau système = nouveau fichier `js/NN-nom.js`, ajouté au bon endroit dans `index.html`. Nouveau gros mode = une dizaine libre (50 à 59, puis 60 à 69...). Couper un fichier qui dépasse environ 700 lignes.
3. Un mode s'inscrit avec `Jeu.mode(...)` et écoute avec `Jeu.on(...)` (voir `docs/architecture.md`). Pas de nouveau crochet par réaffectation de `visuals`, `kill` ou `ambMusicState`.
4. Français partout dans l'interface et la documentation, sans tiret quadratin.
5. Sauvegarde : `store.get` / `store.set` (localStorage, avec try/catch). Le profil permanent est `P`, sauvé par `saveP()`. Ne casse pas les sauvegardes existantes : ajoute des champs avec une valeur par défaut.
6. Doit marcher sur cell (tactile, vertical et horizontal) et sur ordi (souris).
7. Un `try` qui protège un crochet finit par `catch (e) { errNote(e); }`, jamais `catch (e) {}` : l'erreur est gardée dans `JOURNAL` et le test `tests/t-journal.js` (chargé en dernier) échoue s'il en reste.
8. Vérifie la syntaxe : `cat js/*.js > /tmp/all.js && node --check /tmp/all.js`.
9. Tests : `tests/` (page en ligne /tests/, résultat dans window.RESULTATS). Ajoute des tests pour ce que tu bâtis, de façon défensive (typeof). Lance toute la suite avant de pousser : `python3 -m http.server 8765` puis `node outils/lancer-tests.js`.
10. Mise en ligne : seulement si Martin l'a autorisé dans la session (il le fait d'habitude). Avant le commit, `bash outils/version.sh` (sinon les navigateurs gardent les vieux fichiers). Puis push sur la branche de travail, puis sur main (GitHub Pages). Les tests roulent aussi sur GitHub (onglet Actions) : vérifie qu'ils sont verts. Ne lis pas et ne copie pas `.github-token`.
11. Chaque tâche faite est ajoutée en haut de la table « Fait » de `TACHES.md`, avec un numéro qui suit. Quand la table dépasse 10 lignes, déplace les plus vieilles dans `docs/historique.md`. Mets aussi à jour la fiche du mode touché (`docs/*.md`) si des chiffres ou des décisions changent.
12. Termine par un rapport court, en français simple : ce qui est fait, ce qui n'est pas vérifié.
