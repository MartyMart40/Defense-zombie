# Modèles 3D des trois monstres du robot (essai)

Modèles à part du jeu : rien n'est branché dans `index.html` ni dans `js/`. But : remplacer, quand `styleRobotMax()` est vrai, les assemblages de boîtes du Bélier, du Grappin et du Mortier vivant (`js/73-robot-monstres2.js`, détails dans `js/78-robot-monstres-fx.js`) par de vrais modèles animés. Même méthode que la main gantée (`docs/modeles.md`).

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/monstres.py` | Le script qui bâtit les trois, de zéro (`--quoi belier`, `grappin` ou `mortier`) |
| `modeles/belier.glb` | Bélier : maillage, 3 textures 1024, 21 os, 4 animations |
| `modeles/grappin.glb` | Grappin : maillage, 3 textures 1024, 19 os, 5 animations |
| `modeles/mortier.glb` | Mortier vivant : maillage, 3 textures 1024, 20 os, 4 animations |
| `essais/monstres.html` | Page autonome : les trois, lumière de soir, ACES, reflets, ombres, chaque animation |

## Relancer
Blender en module Python (bpy 5.3), numpy, scipy et scikit-image.
```
python outils/blender/monstres.py --quoi belier                 # écrit modeles/belier.glb (4 min 25 environ, un seul fil)
python outils/blender/monstres.py --quoi grappin                # 3 min
python outils/blender/monstres.py --quoi mortier                # 4 min
python outils/blender/monstres.py --quoi belier --vox 0.045 --forme /tmp/f.glb   # essai rapide de la forme : 10 s, maillage brut coloré par matière
python outils/blender/monstres.py --quoi belier --apercus /un/dossier             # plus des aperçus rendus avec Cycles
```
Même script, même fichier (hasard à graine fixe). Page : servir le dépôt et ouvrir `essais/monstres.html`. Paramètres des captures : `?vue=belier&anim=charge:0.3&angle=30&haut=0.3` (vue : `belier`, `grappin`, `mortier` ou `tous` ; anim figée à une fraction de sa durée ; angle de vue en degrés, 0 = de face) ; `env=0` enlève les reflets du ciel.

## La méthode
1. **Forme par champ de distance.** Chaque monstre est une somme de formes simples (ovoïdes, cônes arrondis, boîtes arrondies, tubes le long d'une courbe) fondues ensemble, plus des creux (fentes des yeux, gueules, cratère, cage ouverte). Chaque forme porte une matière (peau, os, corne, tôle, chair, lueur) et un os (ou une chaîne d'os le long de la colonne). La peau reçoit un relief de muscles, de plis ou de rides tiré d'un bruit 3D. Chaque forme ne se calcule que dans sa boîte : la grille de 6 à 11 millions de points se fait en 15 à 50 s.
2. **Surface** par marching cubes (2,8 cm pour le Bélier, 7,5 mm pour le Grappin, 4 cm pour le Mortier), lissée, puis copie décimée pour le jeu, dépliée en UV automatiquement.
3. **Matières et occlusion.** Sur le maillage fin, chaque sommet reçoit le poids de chaque matière (la forme la plus proche) et une occlusion ambiante calculée dans le champ lui-même (5 pas le long de la normale) : plus de cuisson AO de Cycles, qui prenait 7 min sur un seul fil.
4. **Textures cuites** avec Cycles : couleur (avec l'ombre de cavité), rugosité et métal dans une seule image (vert et bleu, comme le veut glTF), normales. Motifs par matière : peau en petites écailles et rides, os fissuré, corne annelée (les anneaux suivent la longueur de la corne), tôle rouillée, chair veinée ; boue en bas des pattes.
5. **Matériaux séparés** par face pour ce que le jeu doit allumer : yeux, bosse du Bélier, gorge et cratère du Mortier. Ils partagent les mêmes images ; leur lueur reprend l'image de couleur (`emissiveMap`), le jeu n'a qu'à régler `emissiveIntensity`.
6. **Squelette et poids.** Les poids viennent des formes (chaque forme sait son os), adoucis sur quelques centimètres puis lissés sur le maillage, 4 os au plus par sommet.
7. **Animations** écrites en Python image par image (rotations dans les axes du jeu, converties dans le repère de chaque os), 24 images par seconde.

## Dimensions et repère
Repère du jeu : mètres, Y en haut, le monstre regarde vers +Z (vers le robot), origine au sol sous lui. **Taille finale** : l'échelle `T.scale` du jeu (2, 0,95 et 2,5) est déjà comprise. Côtés des os : `_G` = +X (sa gauche), `_D` = -X.
| Monstre | Taille du modèle | Boîtes du jeu (après l'échelle) |
|---|---|---|
| Bélier | 3,95 m de large, 4,9 m de haut (pointes du dos), de -2,4 à +3,2 m en Z | 3,9 m (épaules), 4,8 m (cornes), de -2,1 à +4,6 m |
| Grappin | 1,6 m de large au repos (bras écartés vers l'avant), 1,55 m de haut (tête), de -0,35 à +1 m en Z, bras de 1,5 m | 0,9 m, 1,65 m (bras levés) |
| Mortier vivant | 6,2 m de large (pattes et racines plantées), 7,9 m de haut (bord du cratère) | 4 m, 8,25 m (départ de l'obus : 3,3 × 2,5) |

## Chiffres
| | Triangles | Os | Matériaux | Poids du GLB | Script |
|---|---|---|---|---|---|
| Bélier | 7 981 | 21 | `belier_peau`, `belier_bosse`, `belier_yeux` | 1,41 Mo | 4 min 25 |
| Grappin | 6 993 | 19 | `grappin_peau`, `grappin_yeux` | 1,35 Mo | 3 min |
| Mortier | 8 496 | 20 | `mortier_peau`, `mortier_gorge`, `mortier_cratere`, `mortier_yeux` | 1,36 Mo | 3 min 50 |

Animations (durées) :
- Bélier : `gratte` 1,54 s en boucle (le poing droit racle le sol deux fois, tête baissée : l'élan), `charge` 0,71 s en boucle (galop, plaque devant), `sonne` 1,63 s en boucle (tête pendante, il tangue, la bosse palpite), `mort` 2 s (il fléchit puis roule sur le flanc).
- Grappin : `rampe` 0,63 s en boucle (course pliée, les bras aident), `saute` 0,79 s (il se ramasse, se détend, vole bras ouverts), `accroche` 0,54 s en boucle (bras écartés, crochets plantés, secoué, il ronge), `lache` 0,63 s (crochets ouverts, il bascule en arrière), `mort` 1,2 s (genoux qui lâchent, tombe sur le ventre).
- Mortier : `repos` 2 s en boucle (respire, le cratère palpite), `gonfle` 0,63 s (ventre et gorge qui gonflent, cratère qui s'ouvre : les 0,6 s du jeu avant le tir), `crache` 0,54 s (contraction, recul du cratère, la gorge se vide), `mort` 2 s (se dégonfle, la bosse s'affaisse sur le côté).

Page d'essai (les trois à l'écran, Chromium en rendu logiciel) : 10 appels de dessin, 23 472 triangles (le compte de Three.js, sans les passes d'ombre).

## Ce qui marche
- Les trois se chargent tels quels dans Three.js r128 (`THREE.GLTFLoader`) avec textures, peau et animations (captures `page-*.png`).
- **Bélier** : la meilleure des trois. Bête de 5 m en appui sur les poings, bouclier d'os fissuré avec quille et plaques de tôle rivetées, fentes des yeux qui luisent, cornes de bélier annelées en spirale, échine hérissée d'os et de fers, bosse orange qui luit au dos, bracelets de tôle, sabots fendus. Le galop et la mort se lisent bien.
- **Grappin** : silhouette maigre et inquiétante, bras démesurés à trois crochets, cage thoracique ouverte (les côtes font le tour et s'écartent sur une cavité rouge), crâne allongé à dents en aiguilles, épines du dos. Peau jaune moutarde marbrée (la couleur du jeu).
- **Mortier** : gros corps ventru violacé, carapace d'os en anneaux sur la bosse, cratère qui luit, gorge veinée qui gonfle et luit avant le tir, pustules qui luisent, pattes courtes griffues, racines plantées dans le sol.

## Les limites franches
- **Niveau** : bon jeu indépendant, pas un jeu AAA. Pas de sculpture fine (pores, cicatrices placées), dépliage UV automatique (environ un tiers de l'image perdue), textures 1024.
- **Mortier** : de face, la bosse et le cratère font une silhouette de bouteille ou de cheminée ; de profil, ça se lit (un tube planté dans le dos). C'est le moins réussi des trois.
- **Bouclier du Bélier** : un peu plat et clair ; il ressemble plus à de la terre cuite fissurée qu'à de l'os.
- **Grappin** : les griffes des mains sont fines (2 à 3 cm) ; de loin, on voit surtout les bras. Les poses `rampe` et `accroche` sont lisibles mais pas fines (pas de cinématique inverse : les mains ne collent pas à une vraie vitre).
- **Animations** écrites à la main par des sinus et des courbes : correctes, mais sans le poids d'une vraie capture.
- **Non vérifié** : le rendu sur une vraie carte graphique (seulement Chromium en rendu logiciel), le coût dans le jeu avec plusieurs monstres et les ombres de 4096, les aperçus Cycles (pas rendus, pour épargner le processeur partagé).

## Brancher dans le jeu (quand `styleRobotMax()` est vrai)
Voie réaliste, sans toucher à la logique : le monstre du jeu reste tel quel (positions, vies, boîtes de tir, points faibles, états `z.mr`), seul son dessin change. Un nouveau fichier, par exemple `js/91-robot-monstres-max.js` (après `78` et `89`), qui écoute `Jeu.on('image')`, `Jeu.on('monstre')` et `Jeu.on('tue')`.

1. **Chargement** : comme `js/88-robot-mains-max.js` (`hmGlb`) : `lib/three-gltf.js` chargé à la demande, les trois GLB lus une fois quand le maximum s'allume, avec `Math.random` prêté à un générateur à part (le chargeur et chaque `Object3D` créé tirent des nombres pour leurs uuid).
2. **Un clone par monstre** à son apparition (premier passage dans `Jeu.on('image')` pour un `z.type` de `MR2_TYPES` sans `z.modele`). Un maillage avec peau ne se clone pas par `scene.clone()` (le squelette resterait celui du modèle) : il faut le petit clone de `SkeletonUtils` (absent de `three.min.js` r128 ; 30 lignes à recopier : cloner, puis relier chaque `SkinnedMesh` aux os clonés par leur nom et refaire `bind`). Géométries et textures partagées ; matériaux partagés par type, sauf ceux qui s'allument pour un seul monstre (`belier_bosse`, `mortier_gorge`), clonés par monstre. Ajouter le clone à la scène, `frustumCulled = false` (la boîte d'un maillage avec peau ne suit pas l'animation), ombres portées.
3. **Cacher les boîtes sans les enlever** : les monstres passent par les lots d'instances de `js/07` (`zInstSync`, qui saute un zombie dont `z.inst` est vide). Mettre `z.inst = []` (et non `null` : `removeZombie` retirerait alors `z.g` de la scène) : plus rien n'est dessiné, mais `z.meshes` reste la cible des tirs (`zProxyRaycast` appelle `raycast` des boîtes, visibles ou non). Ne pas toucher à `visible` des boîtes : le jeu s'en sert (bosse du Bélier, `z.g.visible` du Grappin accroché). Cacher aussi les repères `z.g.userData.lueurs` que `js/78` dessine (les yeux et la gorge du modèle les remplacent).
4. **Suivre** chaque image : `modele.position.copy(z.g.position)`, `modele.rotation.y = z.g.rotation.y` (le Bélier se tourne quand il rate et quand il repart), échelle 1 (le modèle est à la taille finale), `modele.visible = z.g.visible`.
5. **Animations selon l'état** (`AnimationMixer` par monstre, fondus de 0,15 s) :
   - Bélier : `approche` et `repli` : `charge` ralentie (`timeScale` 0,3 : il n'a pas de marche à lui) ; `elan` : `gratte` ; `charge` et `rate` : `charge` ; `recul` : `charge` à l'envers ; `sonne` : `sonne` et `belier_bosse.emissiveIntensity` monté à 2 ou 3 (0,3 sinon) ; `tue` : `mort` une fois, garder la dernière pose.
   - Grappin : `course` : `rampe` (vitesse selon `z.speed`) ; `saut` : `saute` calé sur `z.mrT / MR2_GRA.saut` (temps fixé à la main, pas joué) ; `accroche` : rien dans la rue (`z.g.visible` est faux) ; `chute` : `lache` ; `sonne` : dernière pose de `lache`, puis `rampe` ; `tue` : `mort`.
   - Mortier : `marche` et entre deux tirs : `repos` ; avant le tir, `gonfle` calé sur le même `k` que `mr2Mortier` (`action.time = k × durée`, `mortier_gorge.emissiveIntensity` de 0,3 à 2) ; `Jeu.on('monstre', 'tir')` : `crache` une fois ; `tue` : `mort` et `mortier_cratere.emissiveIntensity` qui baisse à 0.
6. **Grappin sur la vitre** (`mr2Vitre` dans `vmCam`, `js/73`) : le même modèle en pose `accroche`, vu de face, peut remplacer les boîtes de `mr2VitreM` (un second clone dans `mr2Vitre`, à l'échelle du cadre `MR2_VITRE`, sous la lumière de l'habitacle de `js/88`). À essayer : il est à 1 m de la caméra, les textures 1024 y seront juste assez.
7. **Fin** : à la mort, quand `js/07` enlève le monstre (`removeZombie`), retirer le clone et défaire son `AnimationMixer` (ne pas libérer les géométries partagées). Vider tout en quittant le maximum ou le robot.

Pièges : `Math.random` (chargeur et clones) ; un clone fait par `scene.clone()` ne bouge pas avec ses os ; la boîte de tir ne grandit pas avec le modèle (les cornes du Bélier et les crochets du Grappin dépassent un peu des boîtes : c'est voulu, les tirs gardent les mêmes cibles) ; coût : 2 à 4 appels de dessin par monstre plus les ombres, soit environ 25 à 40 de plus dans une rue chargée (rues 7 et 8 : jusqu'à 7 monstres à parade), à mesurer avec `outils/mesure-perf.js`.
