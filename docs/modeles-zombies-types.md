# Modèles 3D : zombies spéciaux (costaud, coureur, gonflé)

Essai à part du jeu : rien n'est branché dans `index.html` ni dans `js/`. Même méthode que la main gantée (`docs/modeles.md`) et que le zombie ordinaire (`docs/modeles-zombie.md`, `outils/blender/zombie.py`) : forme décrite en Python par un champ de distance, surface par « marching cubes », maillage léger décimé, textures cuites avec Cycles, squelette et poids calculés, animations calculées pose par pose, export GLB. Les noms des os sont ceux du zombie ordinaire : un même code de branchement peut servir aux quatre modèles.

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/zombies-types.py` | Le script commun : surface, maillages, textures, squelette, poids, animations, export, aperçus |
| `outils/blender/zombies-types-formes.py` | Les trois gabarits (mesures, corps, tête, habits, plaies, couleurs) et les attributs de texture |
| `outils/blender/zombies-types-anims.py` | Les animations de chaque gabarit, et les images clés rendues en aperçu |
| `modeles/zombie-costaud.glb` | Costaud : marche (boucle), frappe, touche, mort |
| `modeles/zombie-coureur.glb` | Coureur : court (boucle), bondit, touche, mort (roulé-boulé) |
| `modeles/zombie-gonfle.glb` | Gonflé (le « bloater » de `js/35-monstres.js`) : marche (boucle), touche, gonfle (juste avant d'éclater) |
| `essais/zombies-types.html` | Page autonome : les trois côte à côte, repère de 1,80 m et règle tous les 50 cm, animations par boutons, niveau loin, vêtements teintés par le masque |

## Relancer
```
python outils/blender/zombies-types.py --gabarit costaud                 # écrit modeles/zombie-costaud.glb
python outils/blender/zombies-types.py --gabarit coureur --apercus DOSSIER   # plus les aperçus Cycles
python outils/blender/zombies-types.py --gabarit gonfle --cache DOSSIER       # garde la surface fine (relance rapide si seules les couleurs changent)
python outils/blender/zombies-types.py --gabarit costaud --voxel 6 --forme DOSSIER   # forme seule en argile, pour régler vite
```
Un seul fil de calcul. Même script, même fichier (graines fixes). Page : servir le dépôt et ouvrir `essais/zombies-types.html` ; paramètres de capture : `?angle=20`, `?seul=costaud`, `?loin=1`, `?fige=frappe:0.5` ou `?fige=costaud:frappe:0.5,coureur:bondit:0.55`.

## Les trois silhouettes (ce qui doit se lire de loin)
- **Costaud** : 2,56 m (échelle 1,5 d'un homme de 1,80 m, comme `ZTYPES.brute.scale` = 1,55). Épaules très larges et basses, trapèzes qui montent jusqu'aux oreilles (cou de taureau), bosse de muscle dans le dos, gros ventre, bras épais qui pendent jusqu'aux genoux, mains énormes, jambes courtes et épaisses, bottes de travail à crampons. Chemise de travail aux manches arrachées, ouverte devant, trop courte (le ventre dépasse), pantalon de travail tenu par des bretelles, genou déchiré, ceinture et boucle. Marche pesante penchée en avant, gros balancement d'un pied sur l'autre. Frappe : les deux bras levés au-dessus de la tête, buste cambré, puis abattus devant. Mort : il titube, tombe à genoux, puis s'écrase face contre terre.
- **Coureur** : 1,71 m (échelle 0,95). Maigre et sec, côtes et vertèbres qui marquent, ventre creux, membres longs, cou long à tendons, cheveux en mèches, mâchoire grande ouverte (26 degrés dans la forme même, gorge creusée). Camisole, short déchiré, espadrilles. Court très penché en avant (plus de 50 degrés), bras tendus devant qui battent, grandes enjambées avec une phase en l'air : environ 3,5 m/s à vitesse de lecture 1 (le coureur du jeu va à 3,4). Bondit : se ramasse, détente, environ 45 cm en l'air jambes repliées et griffes devant, réception accroupie. Mort : trébuche en pleine course, plonge, roulé-boulé par-dessus l'épaule, finit sur le dos bras en croix, 1,4 m plus loin.
- **Gonflé** : 2,02 m (échelle 1,12, comme `ZTYPES.bloater.scale` = 1,15). Corps ordinaire et membres maigres, ventre énorme en poire qui pend, tendu, luisant, veiné de violet, couvert de 26 pustules qui luisent (texture de lueur à part : le jeu peut les faire pulser). Chemise remontée qui craque, boutons sautés. Dandine jambes écartées, penché en arrière pour porter le ventre. Un os « ventre » de plus : l'animation « gonfle » le fait enfler (échelle 1 à 1,45, avec des secousses), cambré sur la pointe des pieds, bras écartés, tête renversée ; la dernière image est la plus grosse, le jeu fait alors l'explosion et cache le modèle.

## Chiffres
- Chaque GLB : 4 600 triangles pour le jeu, 800 pour le niveau loin, 20 os (21 pour le gonflé), 4 os au plus par sommet, 1,38 à 1,44 Mo.
- Surface fine : environ 450 000 sommets (costaud), grille de 3 mm du repère humain.
- Temps du script, un seul fil, machine chargée (une dizaine d'agents sur 4 processeurs) : 12 à 38 minutes par gabarit ; la cuisson de l'occlusion est le plus long. Avec `--cache`, la surface n'est pas refaite.
- Écart entre la cinématique calculée en numpy et Blender : 0,000 mm.
- Page d'essai (rendu logiciel) : les trois modèles, 18 appels de dessin, 14 600 triangles, aucune erreur.

## Textures et teinte
Trois images 1024 en JPEG dans chaque GLB (quatre pour le gonflé) : couleur (avec ombre de cavité cuite), rugosité, normales, et lueur des pustules (gonflé). Comme le zombie ordinaire, le canal R de la texture de rugosité porte le **masque des vêtements** : 1 sur le haut (chemise, camisole), 0,5 sur le bas (pantalon, short), 0 ailleurs (peau, chaussures, ceinture, bretelles). Les habits sont cuits clairs et neutres : le jeu les multiplie par les couleurs de la tenue (`TENUES`, `zTeinte`). Voir `teindre()` dans `essais/zombies-types.html` (6 lignes dans le nuanceur). Le nœud du squelette porte dans `userData` : `gabarit`, `echelle_type` (K) et `hauteur_m`.

## Ce qui marche
- Les trois silhouettes se distinguent au premier coup d'œil, même côte à côte en petit : la masse voûtée du costaud, la ligne penchée et maigre du coureur, la boule du gonflé.
- Les animations tiennent dans les aperçus : marche pesante, frappe à deux bras, chute à genoux puis face au sol ; course penchée bras tendus ; roulé-boulé ; gonflement du ventre par l'os « ventre ».
- Les GLB se chargent tels quels dans Three.js r128 avec textures, peau, animations et teinte par le masque (capture `page-essai.png` dans les aperçus).

## Les limites franches
- **État livré inégal** : seul le coureur est dans sa dernière version. Le costaud et le gonflé commités viennent du premier tour : il leur manque deux corrections déjà écrites dans les scripts mais pas encore relancées (le haut des bras n'est plus couvert par la chemise hors des manches ; des taches beiges venaient d'un calcul des dents et des yeux faux loin de la tête). Le gonflé commité a encore le ventre en boule parfaite, le script donne maintenant une poire qui pend. Relancer : `--gabarit costaud` et `--gabarit gonfle` (environ 15 à 35 minutes chacun).
- Niveau d'un bon jeu indépendant, pas d'un modèle d'artiste : mains ouvertes en moufle (pas de poing pour la frappe du costaud), dépliage UV automatique, relief des plis figé.
- Le gonflé en marche fait encore un peu « boule collée » sur un corps ordinaire ; les jambes et le pantalon se lisent mal en aperçu.
- Pas de spécial du robot de plus (blindé, etc.) : pas eu le temps.

## Brancher dans le jeu (robot au maximum seulement)
Rien de ceci n'est fait. Même voie que pour le zombie ordinaire (`docs/modeles-zombie.md`), à faire dans le même module de dessin des foules :
1. **Quels types** : `brute` → costaud, `runner` → coureur, `bloater` → gonflé. Tous trois sont au sol dans le robot (`MECH_GROUND`, `js/39-robot.js`) ; `runner` et `bloater` sont dans les renforts de côté (`MB_SIDE`, `js/40-robot-monstres.js`), `brute` dans les vagues ordinaires. Le gonflé du jeu est un humanoïde de `buildHumanoid` avec une sphère de ventre et 5 pustules (`ZKINDS.bloater`, `js/35-monstres.js`).
2. **Seul le dessin change** : `z.g`, `z.meshes`, `z.proxy`, `ZBOX`, les points faibles (`userData.weak` des pustules du gonflé) et les vies restent ceux du jeu. On met `z.g.visible = false` (seul `zInstSync` le lit ; les tirs passent par `zProxyRaycast`, qui ne regarde pas la visibilité) et on dessine le modèle à `z.g.position`, `z.g.rotation.y`.
3. **Échelle** : chaque modèle est déjà à la taille de son type (K du gabarit). Le zombie ordinaire de 1,80 m se pose à `1,15 × z.g.scale` ; pour ceux-ci : `1,15 × z.g.scale.x / K`, K lu dans `userData.echelle_type` du squelette. Ainsi la tête tombe dans la boîte de tête du jeu (tête des boîtes à 1,9 à 2,11 m × l'échelle) et `aimY` reste juste.
4. **Animations d'après l'état du jeu** : `z.st === 'walk'` → marche ou court, vitesse de lecture `z.speed / v` (v : 0,73 m/s pour le costaud, 3,5 pour le coureur, environ 0,6 pour le gonflé, multipliée par l'échelle posée) ; `z.st === 'attack'` → frappe en boucle (costaud) ; `z.flashT > 0` → touche, une fois, par-dessus ; `z.dead` → mort accélérée pour finir avant `disposeZombie` (2,8 × crowd s). Gonflé : quand le jeu le fait éclater (`mnExplode`, à la barricade ou sous les tirs), il meurt tout de suite : jouer « gonfle » à vitesse 4 à 6 ou figer sa dernière image une fraction de seconde, puis cacher (le corps n'a pas de mort couchée, c'est voulu). Coureur : « bondit » n'a pas d'état dans le jeu pour le coureur (le sauteur, `jumper`, est un autre type) ; il peut servir quand il arrive près de la barricade, ou au sauteur plus tard.
5. **Teinte** : chemise et pantalon tirés de `z.mats` et de `zTeinte(z.uid)`, vers les deux couleurs du masque.
6. **Lueur du gonflé** : `material.emissiveIntensity` entre 0,6 et 1,6 au rythme de son gargouillis (`z.gurT`), plus fort quand il est proche de la barricade.

**Les pièges**
- Couleurs faites pour une sortie sRGB et ACES (chaîne du robot au maximum, `js/87`). Ne brancher que là.
- `frustumCulled` : la sphère d'un maillage avec squelette vient de la pose au repos ; le roulé-boulé du coureur l'emmène 1,4 m devant, la mort du costaud 0,6 m. Mettre `frustumCulled = false` ou grossir la sphère.
- Le gonflé enfle de 45 % : la boîte de tir du jeu (`ZBOX.bloater`, faite sur les boîtes) ne suit pas, mais il meurt dans la même image ; sans effet sur le jeu.
- L'os « ventre » du gonflé a une échelle animée : un clone avec `SkeletonUtils.clone` la garde ; des poses cuites en instances doivent la cuire aussi.
- Le costaud mesure 2,56 m : dans la carte d'ombre 4096 du robot au maximum, il dessine une grande ombre ; c'est voulu (il doit se voir), mais son ombre coûte comme les autres.
- Chargement au besoin (`lib/three-gltf.js`, les GLB environ 1,4 Mo chacun), comme `lib/three-hd.js` ; les boîtes restent tant que ce n'est pas chargé. Pour le jeu hors ligne, ajouter les GLB à `sw.js`.
