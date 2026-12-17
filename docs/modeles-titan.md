# Titan : modèle 3D fait par script (essai)

**Branché dans le jeu depuis le dossier 148** (voir la fin de la fiche). But de départ : remplacer le géant en boîtes du mode robot (le Titan des boss de carrefour et le Titan roi de la rue 9) par un vrai colosse mort-vivant, quand `styleRobotMax()` est vrai. Même méthode que la main gantée (`docs/modeles.md`).

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/titan.py` | Le script qui bâtit tout, de zéro |
| `modeles/titan.glb` | Corps, squelette de 17 os, poids de peau, 5 animations, couronne, repère « coeur » |
| `essais/titan.html` | Page autonome : charge le GLB à côté d'un homme de 1,80 m et d'une silhouette du robot (habitacle à 5,4 m), boutons des animations, plaies qui battent |

## Relancer
```
<python avec bpy et scikit-image> outils/blender/titan.py                      # écrit modeles/titan.glb (10 min environ)
<python avec bpy et scikit-image> outils/blender/titan.py --apercus DOSSIER    # plus 5 aperçus Cycles (15 min environ)
<python avec bpy et scikit-image> outils/blender/titan.py --rapide --apercus DOSSIER   # forme seulement, grille de 6 cm, sans cuisson (2 à 7 min)
```
Un seul fil du processeur, sans carte graphique. Hasard à graine fixe : même script, même fichier.
Page : servir le dépôt et ouvrir `essais/titan.html` ; pour les captures `?fige=mort:1&angle=70` (animation figée à une fraction de sa durée), `?anim=frappe`, `?pres=1` (la tête), `?sans-couronne`.

## Mesures prises dans le jeu
- `ZTYPES.titan.scale` = 4,2 (`js/40-robot-monstres.js`) sur l'humanoïde de `buildHumanoid` (`js/07-zombies.js`) : hanches à 0,86, épaules à 1,62, tête à 1,9 (haut 2,11) ; donc un géant de 8,9 m, hanches à 3,6 m, épaules à 6,8 m, 4,1 m de large aux bras.
- Point faible « cœur » : boîte de 0,3 au centre du torse (y 1,3, z 0,2), soit 5,5 m de haut, sur le devant de la poitrine.
- La couronne du Titan roi (`mr2Deco`, `js/40-robot-monstres.js` et `js/78-robot-monstres-fx.js`) : une bande et 5 pointes sur la tête, montrée seulement si `z.finalBoss`.
- L'habitacle du robot est à 5,4 m (`MECH_CAM.y`) : la poitrine du Titan est à hauteur des yeux du joueur.

Le modèle : pieds à y = 0, regarde vers +Z (comme les zombies du jeu), environ 8,6 m au sommet de la bosse du dos, 9,4 m tout compris (couronne et barres qui dépassent du dos), 7,2 m de large avec la massue (plus large que la boîte de tir d'origine, voir les pièges), 5,1 m de profondeur. Cœur (nœud vide « coeur ») à 6,1 m de haut et 1,1 m devant, sur la poitrine (mesuré dans la page d'essai).

## La méthode
1. **Forme par champ de distance** en numpy : une soixantaine de formes fondues (ellipsoïdes de muscles et de graisse, membres en cônes arrondis). Bedaine qui pend, bosse des trapèzes qui dépasse la tête, tête petite et enfoncée devant la bosse, arcades en colère, nez écrasé, mâchoire lourde en avant avec deux crocs, bras droit énorme, jambes courtes et larges.
2. **Peau boursouflée** : deux bruits qui gonflent la chair, 70 pustules (dont une douzaine qui luisent), plis de graisse et de muscles creusés seulement près de la surface (sous la bedaine, sous les pectoraux, entre les pectoraux, le long de la colonne, aux coudes).
3. **Détails placés sur la surface** : une première surface grossière (8 cm) donne les points et normales où poser 10 plaques (6 dalles de béton, 4 tôles) à moitié enfoncées, la chair remonte sur leurs bords ; 22 gravats (béton et tôle) autour du poing droit pour la massue ; 10 entailles creusées dans la chair ; une cavité dans la poitrine avec 4 côtes et le cœur lumineux derrière.
4. **Surface fine** à 3 cm, évaluée seulement dans une bande de 22 cm autour de la surface (2,8 millions de points au lieu de 11,6) : 525 000 triangles.
5. **Barres d'armature** : 25 tubes pliés (sortent des dalles, de la massue et de la bosse du dos), en numpy : 12 côtés pour la cuisson, 6 pour le jeu.
6. **Maillage du jeu** : décimé à 21 500 triangles + 1 400 pour les barres, dépliage UV automatique.
7. **Textures cuites** (2048) depuis un matériau Cycles qui lit les attributs calculés (béton, fer, os, plaie, chair à vif, cœur) : couleur (avec ombre de cavité cuite en 1024), rugosité et métal dans une seule image (vert et bleu, comme glTF), normales, lueur.
8. **Squelette** de 17 os : bassin, colonne, torse, tête, mâchoire, bras, avant-bras et mains (gauche et droite ; la main droite porte la massue), cuisses, tibias, pieds. Poids : chaque forme du champ appartient à un os, le poids vient de la distance à chaque os (lissé sur le maillage, 4 os au plus) ; les plaques et gravats suivent leur os, les barres sont rigides.
9. **Animations** écrites clé par clé (rotations sur les axes du corps, puis passées dans le repère de chaque os) : marche lourde, frappe, rugit, touche, mort.
10. **Couronne** : bande de tôle tordue, 6 éclats et 3 bouts d'armature, rivets ; objet séparé attaché à l'os de la tête, texture de rouille faite en numpy (512), bouts des pointes dans un matériau qui luit.

## Ce que contient le GLB
| Élément | Nom | Pour le jeu |
|---------|-----|-------------|
| Corps (maillage avec peau) | `titan_corps` | 3 matériaux sur les mêmes textures |
| Matériau | `titan_chair` | chair, béton, tôle, os, barres |
| Matériau | `titan_plaies` | entailles, yeux, pustules : `emissiveMap` orange, le jeu fait battre `emissiveIntensity` |
| Matériau | `titan_coeur` | le cœur dans la poitrine : émissif à part, peut battre plus fort ou clignoter quand on le touche |
| Couronne | `couronne` (enfant de l'os `tete`) | `visible = !!z.finalBoss` |
| Matériaux | `titan_couronne`, `titan_couronne_lueur` | rouille ; bouts des pointes qui luisent |
| Repère | `coeur` (enfant de l'os `torse`) | position du point faible, suit l'animation |
| Animations | `marche` 2,63 s (boucle), `frappe` 2,21 s (impact à 1,0 s), `rugit` 2,5 s, `touche` 0,71 s, `mort` 4,0 s | |

## Chiffres
- 23 749 triangles en tout (corps 21 500, barres 1 404, couronne 866), 17 os, 4 os au plus par sommet.
- GLB : 4,43 Mo (4 images JPEG 2048 et 2 images 512).
- Page d'essai (rendu logiciel) : 7 appels de dessin pour le Titan seul (corps 3 matériaux, couronne 2, plus les ombres) ; 22 pour toute la scène avec les repères et les ombres.
- Script : 10 min sans aperçus (la cuisson de l'ombre de cavité en prend presque 4), 14 min 30 avec (machine partagée, chiffres variables).

## Jugement honnête
- **Ce qui marche** : de loin et à mi-distance (là où le joueur le voit, 22 à 70 m), on lit un colosse de chair grise et violacée, bossu, avec ses dalles de béton, ses tôles rouillées, ses barres d'armature, sa massue de gravats et ses plaies qui luisent. Le cœur derrière les côtes se voit bien et désigne le point faible. La mort (à genoux puis à plat ventre) et la frappe au sol se lisent.
- **Ce qui reste faible** : la silhouette est encore « en ballons » (formes fondues trop rondes, pas assez de tendons ni d'os sous la peau) ; un artiste aurait des muscles plus secs et un visage plus travaillé. Les dalles des épaules ressemblent à des pavés posés. Les animations sont écrites à la main sans physique : les pieds glissent un peu dans la marche, la mâchoire tire un peu la gorge, le corps couché s'enfonce légèrement dans le sol à la fin de « mort ». Les poids de peau sont calculés, pas peints : les épaules s'étirent quand le bras monte très haut (frappe).
- **Pas vérifié** : la tenue sur une carte graphique réelle (le rendu dans le jeu est vu sur captures en rendu logiciel, dossier 148).

## Comment le brancher dans le jeu (quand `styleRobotMax()` est vrai)
Voie réaliste sans toucher à la logique : **le Titan du jeu reste tel quel (boîte de tir, vie, position, points faibles, onde de choc) ; on cache seulement son dessin et on pose le modèle sur son groupe.** Un seul Titan à la fois à l'écran : un seul exemplaire du modèle suffit (pas besoin de cloner un squelette).

1. **Chargement** : comme `js/88-robot-mains-max.js` (`hmGlbCharger`, `hmGlbParse`) : `lib/three-gltf.js` chargé à la demande, `fetch('modeles/titan.glb' + version)`, et `Math.random` prêté à un générateur à part pendant l'analyse (le chargeur ne doit pas tirer dans le hasard du jeu). Charger à l'allumage du maximum ou au début de la rue d'un boss, pas au moment où il apparaît (4,4 Mo).
2. **Nouveau fichier** (par exemple `js/9x-robot-titan-max.js`) qui écoute `Jeu.on('image')` : pour chaque zombie vivant de type `titan`, si le modèle est prêt et `styleRobotMax()` :
   - cacher ses morceaux en boîtes : `m.visible = false` sur `z.meshes` et les accessoires (`zInstSync` saute les maillages invisibles, et le rayon des tirs touche quand même les maillages cachés : la visée et les points faibles marchent comme avant) ; cacher aussi les repères `mr2Lueur` de la couronne d'origine ;
   - placer le modèle : `position` = `z.g.position`, aucune échelle (il est déjà à la taille de 4,2 ; au besoin `z.g.scale.y / 4.2` pour garder la petite variation de taille) ;
   - couronne : `couronne.visible = !!z.finalBoss` ;
   - animation (`THREE.AnimationMixer`) : `z.st === 'walk'` → `marche` (vitesse ∝ `z.speed / 0.95`) ; quand `z.stompT` vient d'être remis (frappe au sol de `ZKINDS.titan.update`) → `frappe` une fois, calée pour que l'impact (1,0 s) tombe sur la secousse ; `mbBossIntro` → `rugit` ; `z.flashT` qui repasse au-dessus de 0 → `touche` en mélange faible (poids 0,4) par-dessus la marche ; `z.dead` → `mort` une fois, `clampWhenFinished`.
   - plaies : `emissiveIntensity` de `titan_plaies` et `titan_coeur` qui bat (la page d'essai montre la formule) ; plus fort quand le cœur est touché (`onWeak`).
3. **Retirer** le modèle de la scène quand le Titan disparaît (`disposeZombie`), le garder pour le suivant.

Pièges :
- **La mort est plus courte dans le jeu** : un zombie mort est retiré après 2,8 s (`js/07-zombies.js`), et `z.body.rotation.x` le couche en 0,45 s. Jouer `mort` à 4 / 2,8 de vitesse, ou garder le modèle comme cadavre quelques secondes après le retrait (comme le cadavre des boss du toit, `js/82-boss-scene.js`).
- **Boîte de tir** : elle vient du modèle en boîtes (`zBoxFor`, 4,1 m de large) ; la massue du modèle dépasse à droite de 1,5 m environ, et le Titan penché en avant a la tête plus basse et plus en avant que la tête en boîtes. Tirer sur la massue ne touche rien. Si c'est gênant : rapprocher les bras du modèle ou élargir seulement la boîte de ce type, sans toucher à la vie.
- **Point faible** : la boîte « cœur » d'origine est au centre du torse (5,5 m) ; le cœur du modèle est un peu plus haut (environ 6,1 m) et suit l'animation. Soit déplacer la boîte du cœur sur le nœud `coeur` à chaque image (c'est un maillage caché, ça ne change que le dessin du jeu si on ne déplace pas la boîte de tir), soit laisser la boîte et accepter l'écart de 0,6 m.
- **Matériaux** : le modèle n'est pas dans les lots d'instances des zombies ; il ajoute 5 matériaux à part, à ne pas compter dans `__zperf.mats` (`js/27-perf.js`, test qui borne les matériaux des zombies). Mettre `frustumCulled = false` sur le maillage avec peau (sa boîte ne suit pas l'animation).
- **Brouillard et lumière** : les matériaux du GLB reçoivent le brouillard ; donner l'`envMap` HDR du maximum comme pour la main gantée. Les ombres : un seul maillage de 22 000 triangles avec peau, raisonnable pour l'ombre 4096 du soleil.
- **Le Titan des boss de carrefour** est le même type (`titan`) : il aurait aussi le modèle, sans couronne ; c'est voulu.
- **Au cell** : `styleRobotMax()` n'est vrai au cell que par `?ultra=1` (niveau léger, dossier 146) : voir plus bas.

## Branché dans le jeu (dossiers 140 et 148)
`js/89-robot-max-titan.js` (animations et lueurs, réglages `RXT_REGL`) sur la mécanique de `js/89-robot-max-monstres.js` (chargement par le module `js/83-modeles.js`, boîtes cachées, repli). Fiche du mode : `docs/robot.md`, section « Dossiers 140 et 148 ».
- **Quand le fichier est lu** : seulement pour une rue dont la file a un Titan (boss de carrefour) et pour la dernière rue (Titan roi), à l'entrée de la rue ; tant qu'il n'est pas arrivé, le Titan garde ses boîtes.
- **Clone** : `mdlClone('titan', { materiaux:'propres' })` (plaies et cœur réglés par Titan), échelle `z.g.scale.y / 4,2`, couronne montrée seulement sur le Titan roi, cadavre gardé jusqu'à la fin de `mort` puis enfoncé.
- **Cœur** : `titan_coeur` à 4,5 (7 blessé, 11 au coup reçu) : à 2,2 (dossier 140), le point faible se perdait sur les captures. La boîte du cœur du jeu reste où elle était (pas déplacée sur le nœud `coeur`).
- **Au cell, en léger** : sans ombre portée, textures 2048 ramenées à 1024 à la lecture (mémoire des textures d'environ 90 Mo à 25 Mo) ; le fichier de 4,4 Mo n'est téléchargé que pour une rue qui a un Titan.
- **Vu** : captures de jour, de nuit et au coucher (Titan roi), à 22 et 40 m, ordi en complet et cell couché en léger. Le colosse se lit bien mieux que le géant en boîtes. Pas vu : la frappe et la mort en mouvement (seulement des images fixes), une vraie carte graphique.

