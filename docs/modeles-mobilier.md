# Modèle 3D : mobilier de rue et gravats (essai, pas branché)

Fait à part du jeu, par script Blender, comme la main gantée (`docs/modeles.md`). Rien n'est branché dans `index.html` ni dans `js/`.

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/mobilier.py` | Le script qui bâtit tout, de zéro : atlas, formes, ombre de cavité, export, aperçus |
| `modeles/mobilier.glb` | Le résultat : 19 objets nommés, un atlas 2048 partagé, 5 matériaux |
| `essais/mobilier.html` | Page autonome : une rue de nuit avec tout le mobilier posé en instances, lampadaires et feux allumés, appels de dessin affichés |

## Relancer
```
python outils/blender/mobilier.py                       # écrit modeles/mobilier.glb (environ 1 min, un fil)
python outils/blender/mobilier.py --apercus /un/dossier   # plus l'atlas en PNG et 9 aperçus Cycles (environ 8 min)
python outils/blender/mobilier.py --apercus /un/dossier --atlas-seul   # l'atlas seulement (20 s)
```
Il faut Blender en module Python (bpy), numpy, scipy et scikit-image. Hasard à graine fixe : même script, même fichier.
Page : servir le dépôt et ouvrir `essais/mobilier.html` (`?vue=0..3`, `&soir` pour la lumière de soir, `&nb=2` pour doubler le mobilier).

## Les objets
Chaque objet est à l'origine, posé au sol (y = 0 dans Three.js), en mètres. Tailles calées sur le jeu quand l'objet y existe.

| Nom | Triangles | Taille | Calé sur |
|-----|-----------|--------|----------|
| `lampadaire` | 1 114 | mât 7 m, lanterne à 1,36 m du mât vers +X, 6,9 m de haut | `js/03-scene.js` (mât 7 m, tête à 1,3 m et 6,9 m) |
| `baril` | 1 612 | r 0,42, haut 1,15 ; étiquette de danger vers +Z | `js/23-rue.js` (cylindre 0,42 x 1,15) |
| `baril_eventre` | 1 964 | même baril, ouvert vers +Z, pétales, couvercle bombé, suie | idem |
| `bloc_beton` | 780 | 3 m le long de X, base 0,6, haut 0,82, passages, anneaux de levage | `js/87-robot-max-rue.js` (même profil) |
| `bloc_beton_casse` | 994 | 1,9 m, bout cassé vers +X, 5 fers tordus, 3 morceaux tombés | idem |
| `gravats_briques` | 1 576 | tas de 2,5 x 2 m, 0,42 m de haut : 26 briques, 3 pans liés, une planche | gravats de `js/87` (en tas) |
| `gravats_beton` | 884 | tas de 2,7 x 2,2 m : blocs, 2 dalles et leurs fers | idem |
| `gravats_ferraille` | 1 514 | tas de 2,6 x 2,4 m : poutre en I pliée, tuyaux, tôle froissée, fers, jante | idem |
| `feu_circulation` | 1 884 | poteau 7,2 m, bras 8,4 m vers +X à 7,1 m, 2 têtes à 3 et 7,2 m centrées à 6,3 m, feux vers +Z | `js/87-robot-max-rue.js` (`rmxrFeux`) |
| `borne_fontaine` | 1 036 | r 0,2 à la base, haut 1,08 ; grosse sortie vers +Z | `js/87` (cylindre 0,16 à 0,2 x 1,1) |
| `cone` | 412 | base 0,4, haut 0,72, deux bandes blanches | `js/87` (cône 0,2 x 0,72) |
| `benne` | 1 332 | 1,9 x 1,2 m, 1,25 m derrière, un couvercle ouvert, sacs dedans | pas dans le jeu |
| `poubelle_renversee` | 1 474 | poubelle de métal couchée, couvercle à côté, sacs et papiers vers +Z | pas dans le jeu |
| `palette` | 924 | 1,2 x 0,8 x 0,144 m, une planche cassée | pas dans le jeu |
| `caisse` | 1 232 | cube de 1,1 m, planches et cadre | `js/23-rue.js` (caisse en parachute 1,1 m) |
| `panneau_tordu` | 388 | poteau plié vers +X (2,8 m), losange de 0,6 m, silhouette inventée, trous de balles | pas dans le jeu |
| `banc` | 688 | 1,8 m, pieds de fonte, 8 lattes, dossier vers -Z | pas dans le jeu |
| `sacs_sable` | 1 536 | muret de 8 sacs, 2,6 m le long de X ; sac de 0,72 x 0,4 x 0,2 | `js/03-scene.js` (sac 0,72 x 0,26 x 0,4) |
| `barricade` | 1 918 | 3,5 m le long de X, poteaux, 2 tôles ondulées, planche à rayures, pneus, barbelé en spirale | `js/03-scene.js` (planches de 3,6 m, poteaux de 1,6 m) |

Total : 23 262 triangles pour les 19 objets, chacun entre 388 et 1 964.

## Matériaux
- `mobilier` : un seul matériau pour tout ce qui ne s'allume pas. Couleur, rugosité et métal (une image : vert = rugosité, bleu = métal), normales : trois images 2048 en JPEG.
- `lanterne_verre` (verre du lampadaire), `feu_rouge`, `feu_jaune`, `feu_vert` : même atlas, plus `emissiveMap` = l'atlas (les cases des lentilles sont déjà de la bonne couleur). Le jeu allume ou éteint avec `emissiveIntensity` (la page met 6 au verre la nuit, 8 au rouge, 0,25 au jaune et au vert).
- Ombre de cavité cuite par Cycles dans les couleurs de sommets (`COLOR_0`, de 0,42 à 1) : Three.js la multiplie à la couleur (`vertexColors` est mis tout seul par le chargeur). Le baril éventré et le bout du bloc cassé ont en plus de la suie dans ces couleurs.
- Atlas : 16 cases de 512 (peinture rouge du baril, béton, brique, bois, acier peint, rouille, caoutchouc, plastique orange, toile de sac, zinc, peinture verte, peinture jaune, étiquette et bandes, pictogramme du panneau, lentilles et verre de lanterne, plastique noir). Tout est calculé en numpy (bruits, éclats de peinture, rayures, coulures de rouille, grain du bois, tissage), sans image téléchargée. L'étiquette (une flamme stylisée dans un losange) et le pictogramme (un mort-vivant qui marche, bras tendus) sont inventés, sans texte.

## Chiffres
- GLB : 3,55 Mo (dont les 3 images 2048 en JPEG à 90).
- Script : 55 s sans aperçus, environ 8 min avec les 9 aperçus (un seul fil).
- Page d'essai (Chromium en rendu logiciel, 1000 x 640) : 139 instances, 127 000 triangles posés, 66 appels de dessin en tout (rendu, ombres de la lune et éclat compris). Un objet coûte un appel par matériau : 1 pour presque tous, 2 pour le lampadaire, 4 pour le feu.

## Méthode
1. **Atlas d'abord.** Chaque case est une matière, à une échelle réelle fixe (par exemple 2,7 m de peinture de baril par case) : un objet prend un morceau de la case à la bonne densité, à une place tirée au hasard, donc deux pièces de la même matière ne montrent pas la même tache. Les pièces trop grandes pour la case sont rétrécies.
2. **Formes dures en bmesh.** Profils tournés (baril, borne, cône, poubelle, poteaux, pneus), profils extrudés (bloc de béton, poutre en I, pieds du banc), boîtes biseautées (planches, briques, boîtiers), tubes le long d'un chemin (crosse du lampadaire, fers d'armature, tuyaux, barbelé), plaques déformées (tôle froissée, panneau plié, tôles ondulées). Un booléen exact pour les passages du bloc de béton. Une épaisseur faite à la main (décalage le long des normales) parce que le solidify de bmesh fait des pointes aux plis vifs.
3. **Détails modelés.** Cerclages et rebords du baril, bosses, bonde ; trappe et boulons du lampadaire ; visières et lentilles bombées du feu ; boulons, sorties et bouchons de la borne ; poches de fourche, nervures et roulettes de la benne ; bout cassé piqué et bosselé du bloc ; bouts noués et cousus des sacs.
4. **UV calculées par le script** (projection en boîte, cylindrique ou plane selon la pièce), placées dans la case de la matière. L'étiquette du baril et le pictogramme du panneau remplissent leur case exactement.
5. **Ombre de cavité** cuite par Cycles (AO, 48 échantillons, portée 0,6 m) dans les couleurs de sommets, chaque objet seul sur un sol.

## Ce qui marche
- Le baril, la borne-fontaine, le cône, la caisse, la palette, le lampadaire et le feu de circulation se lisent du premier coup, de jour comme de nuit (aperçus `petits`, `bois`, `lampe-pres`, `feu-pres`).
- Le bloc de béton et sa version cassée avec fers, la barricade (tôles, rayures, pneus, barbelé) et la benne tiennent la route à la distance du robot.
- Le tout charge tel quel dans Three.js r128 (`THREE.GLTFLoader`) et s'instancie sans rien changer.

## Les limites franches
- **Les tas de gravats** sont crédibles de loin, moins de près : les briques sont des boîtes biseautées tombées au hasard, sans vrai empilement physique, et le monticule de poussière est une simple bosse.
- **Le baril éventré** se lit comme un baril ouvert, mais les pétales restent anguleux (peu de sommets pour rester sous 2 000 triangles).
- **Les sacs de sable** ont le bon volume mais pas de couture visible ni de pli de toile marqué.
- **L'ombre de cavité par sommet** est grossière sur les grandes faces plates (côtés de la benne, faces de la caisse) : pas de dégradé là où il n'y a que 4 sommets.
- **Une seule couleur par objet** : pas de variantes de teinte (baril bleu, benne rouge). Le jeu peut teinter par instance (`InstancedMesh.setColorAt`), mais la couleur multiplie aussi les parties d'une autre matière.
- Les tôles ondulées sont en zigzag (2 sommets par onde) : de près, l'ondulation fait des arêtes.
- Pas de niveaux de détail : à 150 m, on dessine encore 1 000 à 2 000 triangles par objet.

## Brancher dans le jeu (quand `styleRobotMax()` est vrai)
La voie réaliste, sans toucher à la logique : **remplacer seulement le dessin des lots d'instances de `js/87-robot-max-rue.js`**, et ajouter des lots pour les objets nouveaux.

1. **Charger** comme `js/88-robot-mains-max.js` le fait pour la main : `lib/three-gltf.js` à la demande, puis `fetch('modeles/mobilier.glb' + version)` et `GLTFLoader.parse`. Prêter `Math.random` pendant l'analyse (le chargeur en tire pour les identifiants : la règle du jeu interdit ces tirages). Garder les géométries et matériaux en mémoire, une fois.
2. **Prendre les pièces par nom** : `gltf.scene.getObjectByName('cone')` ; un objet à plusieurs matériaux arrive comme un groupe de maillages (un par matériau). Pour chaque maillage, un `InstancedMesh(m.geometry, m.material, lot.length)` avec les matrices déjà calculées par `rmxrPose` (multipliées par `m.matrixWorld`, l'identité ici).
3. **Correspondances** dans `rmxrPoser` :
   - `lots.bloc` donne `bloc_beton` (même profil, même axe X, origine au sol : rien à changer) ; un sur quatre en `bloc_beton_casse`.
   - `lots.cone` donne `cone`, `lots.borne` donne `borne_fontaine` : **piège**, `js/87` pose le centre de ses formes (y = 0,36 pour le cône, 0,55 pour la borne) ; le modèle a son origine au sol, il faut retirer ces hauteurs (le cône renversé est à refaire : couché, son centre est à 0,2 m).
   - Les 9 tas de `rmxrRue` donnent un `gravats_*` chacun (tourné et un peu mis à l'échelle), à la place des 14 à 30 cailloux en dodécaèdres ; garder les petits cailloux épars.
   - `rmxrFeux` donne `feu_circulation`. **Piège** : le feu de droite (bras vers -X) doit rester tourné vers la caméra. Une rotation de 180 degrés le fait regarder ailleurs ; il faut un miroir (échelle x = -1). Un `InstancedMesh` ne corrige pas le sens des faces d'une matrice miroir : faire une copie de la géométrie retournée (`geometry.clone().scale(-1, 1, 1)` puis inverser l'ordre des indices).
   - Lampadaires : ils sont fusionnés par `js/03-scene-fusion.js` (un maillage par matériau). Les matériaux `poleMat` et `headMat` de `buildWorld` ne servent qu'aux lampadaires : cacher ces deux maillages fusionnés et poser `lampadaire` en instances aux positions de `world.userData.tetes` (mât en `tete.x + 1,3 x signe`, rotation 0 à gauche, 180 degrés à droite). Allumer `lanterne_verre` avec `emissiveIntensity` quand `L.lampGlow` est vrai.
   - Nouveaux lots à semer avec `rmxR` (jamais `Math.random`) : `benne`, `poubelle_renversee`, `banc`, `palette`, `caisse`, `panneau_tordu`, `sacs_sable`, `barricade`, `baril`, `baril_eventre`.
4. **Matériaux** : `envMapIntensity` comme les autres matériaux de `js/87` (`HD_REGL.env`), et ajouter les 5 matériaux à `RMXR.mats` pour les libérer avec la rue. Les géométries du GLB, elles, sont gardées d'une rue à l'autre (ne pas les mettre dans `RMXR.geos`, sinon `rmxrRetirer` les libère).
5. **Rien de touchable** : le décor de `js/87` n'est pas dans `hitMeshes` ; le modèle non plus. Les barils explosifs du toit (`js/23-rue.js`) sont une autre affaire : là, garder le cylindre `body` pour le tir (le rendre invisible avec `material.visible = false` ; le lancer de rayons de Three le touche encore) et accrocher une copie du modèle au groupe `b.g`.
6. **Coût** : par sorte d'objet, un appel de dessin par matériau, plus autant pour les ombres. Avec tout le mobilier, compter environ 25 appels de plus par passe, et 100 000 à 150 000 triangles pour une rue chargée : correct sur l'ordi de jeu, à éviter au cell (le maximum est déjà réservé à l'ordi).

## Pas vérifié
- Rien n'a été essayé dans le jeu lui-même : seulement dans la page d'essai et dans les aperçus Cycles.
- La page tourne en rendu logiciel dans les captures : les images par seconde réelles sur une carte graphique ne sont pas mesurées.
