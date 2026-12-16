# Armes des bras du robot en modèles 3D (essai)

Essai à part du jeu : rien n'est branché dans `index.html` ni dans `js/`. Les armes montées sur les bras du robot, vues de l'habitacle, sont refaites en vrais modèles GLB, bâtis de zéro par un script Blender (formes dures), pour remplacer les boîtes de `mechBuild()` (`js/39-robot.js`) quand `styleRobotMax()` est vrai. Méthode générale : `docs/modeles.md`.

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/armes-robot.py` | Le script : une fonction par arme, pièces communes (berceau, vérin, vis, pochoirs), cuisson, export |
| `modeles/arme-minigun.glb` | Minigun lourd à six canons (bras gauche) |
| `modeles/arme-roquettes.glb` | Nacelle de six roquettes (bras droit) |
| `modeles/arme-<id>.glb` | Les autres armes de `MECH_W` si elles ont été produites (voir « État » plus bas) |
| `essais/armes-robot.html` | Page autonome : charge un GLB dans Three.js r128, vue tournante ou vue du pilote, canons qui tournent, bouton « Tirer » qui cache les ogives |

## Relancer
Blender en module Python (`pip install bpy`, Python 3.13) et Pillow (vient avec scikit-image).
```
python outils/blender/armes-robot.py --arme minigun                    # écrit modeles/arme-minigun.glb
python outils/blender/armes-robot.py --arme roquettes --apercus DOSSIER # plus 5 aperçus Cycles
python outils/blender/armes-robot.py --arme laser --tex 1024            # textures plus petites (essais rapides)
python outils/blender/armes-robot.py --arme gl --compte                 # compte les triangles par pièce, sans cuire
```
Noms d'armes : ceux de `MECH_W` (`minigun`, `flamer`, `laser`, `rocket` s'appelle ici `roquettes`, `gl`, `arc`, `railgun`). Un seul fil de calcul, pas de carte graphique. Même script, même fichier (aucun hasard).

Page d'essai : servir le dépôt (`python3 -m http.server`), ouvrir `essais/armes-robot.html?arme=minigun` ; `&vue=pilote` met la caméra du jeu (champ de 55 degrés) là où est le pilote au maximum ; `&angle=40&fige=1` fige la vue tournante et les canons.

## Repère : le même que le jeu
Chaque GLB est bâti dans le repère du groupe de l'arme (`mechArmsG[id]`, enfant de `mechCk`) : les pièces sont déjà à la place des boîtes du jeu. Blender (x, y, z) = jeu (x, −z, y) ; l'export glTF remet l'axe y en haut, donc dans Three.js le GLB a exactement les coordonnées du code (axe de tir vers −z). On l'ajoute tel quel au groupe, sans décalage, sans rotation, échelle 1.

| Arme | Mesures du jeu reprises | Nœuds nommés |
|------|-------------------------|--------------|
| Minigun | boîtier 0,32 × 0,26 × 0,6 centré (−1,05 ; −0,92 ; −1,25), carter avant r 0,16, canons de −1,72 à −2,62 sur un cercle de 0,09 | `canons` (pivot sur l'axe, en (−1,05 ; −0,9 ; −1,72), comme `mechBarrels`), `bouche` (−1,05 ; −0,9 ; −2,62), `corps` |
| Roquettes | caisson 0,5 × 0,42 × 0,8 centré (1,1 ; −0,88 ; −1,4), 6 tubes en x 0,96 / 1,10 / 1,24, y −0,8 / −0,95 | `ogive_1` à `ogive_6` (une par tube, même ordre que le jeu : rangée du haut de gauche à droite, puis celle du bas), `bouche_1` à `bouche_6`, `voyant` (lentille émissive à part), `corps` |
| Lance-flammes | boîtier comme le minigun, réservoir dessus, buse vers −2,26 | `bouche`, `corps` |
| Laser lourd | boîtier 0,34 × 0,28 × 0,7, canon conique de −1,7 à −2,2 | `lueur` (bandes et lentille émissives), `bouche`, `corps` |
| Lance-grenades | boîtier 0,46 × 0,36 × 0,6, barillet r 0,24 en (1,1 ; −0,85 ; −1,55) | `barillet` (pivot sur son axe), `grenade_1` à `grenade_6`, `bouche`, `corps` |
| Arc électrique | tige de −1,35 à −2,15, 7 bobines, boule en −2,24 | `lueur` (boule émissive), `bouche`, `corps` |
| Canon électromagnétique | deux rails de 1,2 m en x 1,0 et 1,2, 4 bobines | `lueur` (noyau entre les rails), `bouche`, `corps` |

Matériaux : `arme` (corps), `canons` (minigun), `barillet` (lance-grenades), `ogives` (roquettes et grenades) partagent les trois mêmes images mais sont des matériaux à part, pour que le jeu puisse en allumer un (canons qui rougissent) sans toucher au reste. `voyant` et `lueur` sont émissifs, sans texture.

## La méthode
1. **Formes dures en `bmesh`** : boîtes biseautées (1 à 3 segments), cylindres biseautés aux bouts, tubes creux, solides de révolution (ogives, cartouches, bouches, bobines, isolateurs), tuyaux par courbe NURBS, vis à six pans. Un seul booléen (la face avant percée de la nacelle). Les pièces sont fusionnées par objet (corps, canons, ogives), avec normales pondérées par l'aire des faces et arêtes vives au delà de 38 degrés.
2. **Zones** : chaque face porte une matière de base (peinture, peinture d'accent, acier, acier bruni, laiton, caoutchouc, rayures jaunes et noires, cuivre, intérieur noir, chrome, peinture des ogives). Par face, jamais par sommet : sinon les matières se mélangent au bord.
3. **Dépliage** : Smart UV Project sur tous les objets à la fois, puis les faces intérieures noires (âmes des canons, fonds des tubes, fentes) sont réduites à 12 % avant le rangement : elles prenaient le quart de l'image.
4. **Matériau procédural cuit** (Cycles) : usure des arêtes (écart entre la normale arrondie du nœud Bevel et la vraie normale, mêlé à du bruit), éclats de peinture qui montrent l'acier, rayures fines, crasse dans les creux (occlusion locale), coulures verticales, rayures jaunes et noires en diagonale, bleuissement de chaleur au bout des canons, et **pochoirs** : des textes dessinés avec Pillow (police DejaVu Sans Bold), projetés par un objet vide (coordonnées de l'objet) seulement sur les faces tournées vers lui, puis un peu effacés. Le relief (épaisseur de la peinture au bord des éclats, rayures creuses, grain) passe dans la carte de normales.
5. **Images** (2048, JPEG dans le GLB) : couleur (avec l'ombre de cavité cuite), rugosité en vert et métal en bleu dans la même image (format glTF), normales en espace tangent.

## Chiffres
| Arme | Triangles | Appels de dessin | GLB | Temps du script (sans aperçus) |
|------|-----------|------------------|-----|---------------------------------|
| Minigun | 11 908 | 2 | voir rapport | environ 20 min sur une machine chargée |
| Roquettes | 8 608 | 9 (corps, 6 ogives, voyant, et un de plus si ombre) | voir rapport | environ 18 min |
| Autres | 4 800 à 6 700 | 2 à 8 | | |

Le gros du temps est la cuisson, sur un seul fil : couleur (bevel et occlusion dans le nuanceur) puis normales (le relief appelle trois fois le nuanceur).

## Brancher dans le jeu (voie proposée, rien n'est fait)
Seulement quand `styleRobotMax()` est vrai, dans un nouveau fichier `js/88-robot-armes-max.js` (ou dans `hmBras` de `js/88-robot-habitacle-max.js`), sans toucher à la logique :
1. **Chargement** : comme la main gantée (`hmGlbCharger` dans `js/88-robot-mains-max.js`) : `lib/three-gltf.js` à la demande, `fetch` du GLB avec le `?v=`, analyse pendant que `Math.random` est prêté à `hmRnd` (le chargeur tire des identifiants au hasard). Ne charger que les deux armes équipées (`mW('L')`, `mW('R')`), les autres au changement d'arme au garage.
2. **Pose** : `mechArmsG[id].add(gltf.scene)` tel quel (même repère). Cacher (sans détruire) les maillages en boîtes du groupe, sauf `mechBarrels` pour le minigun ; les remettre en quittant le maximum (`hmCacher` et `HM.vus` le font déjà). Le placement « bras remontés » de `hmBrasPlacer` déplace le groupe : le modèle suit tout seul.
3. **Canons du minigun** : le nœud `canons` a son pivot exactement à la position de `mechBarrels` (−1,05 ; −0,9 ; −1,72). Le plus simple : `mechBarrels.add(canons)` puis `canons.position.set(0, 0, 0)` ; il tourne alors avec `mechBarrels.rotation.z` (js/39 ligne 415 et le RTS, js/42 ligne 535) sans une ligne de plus. Cacher seulement le maillage en boîtes de `mechBarrels` (son premier enfant).
4. **Canons qui rougissent** : au lieu de `HM.chaudMat`, régler sur le matériau `canons` `emissive` (0xff3008) et `emissiveIntensity` (même valeur que `HM.chaud`).
5. **Ogives** : `ogive_i` visible si `i < Math.round(6 * MECH.rch / ch)` (chargeur du bras droit, `MECH_W.rocket.ch`) ; même idée pour `grenade_i` du lance-grenades.
6. **Éclair de bouche** : `mechFlashL` et `mechFlashR` sont posés à la main dans `hmBrasPlacer` ; les nœuds `bouche` donnent la vraie bouche de chaque arme. Attention : pour les armes du bras droit, le jeu met l'éclair en z −2 quelle que soit l'arme, alors que les bouches vont de −1,88 (roquettes, au bout des tubes) à −2,46 (canon électromagnétique).
7. **Lumière** : les matériaux sont des `MeshStandardMaterial` ; leur donner `envMap = HM.envTex` (ou laisser `vmScene.environment` de js/87) et `fog = false`, comme la main gantée. Le rendu doit être en `sRGBEncoding` (c'est le cas au maximum) sinon la couleur sort délavée.

### Pièges
- **Le gros carter de `hmBras`** (`HM.carter`, js/88) enveloppe le corps de chaque arme : il cacherait le modèle. Le cacher pour le bras dont l'arme a un modèle.
- **Mémoire** : 3 images de 2048 par arme, environ 50 Mo de mémoire vidéo par arme avec les mipmaps. Deux armes à la fois : correct sur un ordi de jeu, pas pour le cell (de toute façon `styleRobotMax()` est faux au cell).
- **Ombres** : `castShadow` sur le corps seulement ; les ogives au fond des tubes n'en ont pas besoin.
- **Câbles et vérin** descendent jusqu'à 0,45 sous l'axe : au maximum ils passent derrière le tableau de bord, mais en vue normale (bras non remontés) ils peuvent dépasser sous la vitre.
- **Les RTS** (`js/42-rts-combat.js`) montrent aussi `mechArmsG.minigun` et `.rocket` en pilotant un robot : la voie ci-dessus ne s'applique qu'au robot au maximum, le RTS garde les boîtes.

## État et limites franches
- **Minigun** : `modeles/arme-minigun.glb`, 11 908 triangles, textures 2048, 2,59 Mo, cuisson 16 min sur machine chargée. Allure crédible : usure, pochoirs lisibles, canons percés, couloir à maillons. Faible : ailettes du moteur un peu bruitées, câbles parfois devant la vue.
- **Roquettes** : `modeles/arme-roquettes.glb` est la version en textures **1024** (0,96 Mo, 8 608 triangles) d’avant les dernières retouches du script (câbles qui pendaient sous la nacelle, place des pochoirs du flanc et de la trappe). La cuisson 2048 avec ces retouches a été arrêtée en cours (clôture de la séance) : relancer `--arme roquettes`.
- **Cinq autres armes** (flamer, laser, gl, arc, railgun) : écrites dans le script et vérifiées seulement par le compte des triangles (4 800 à 6 700), jamais cuites ni regardées.
- Rien n’est branché dans le jeu.
