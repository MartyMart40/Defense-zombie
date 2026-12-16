# Modèle 3D : habitacle du robot vu par le pilote

Modèle bâti de zéro par script Blender (même méthode que la main gantée, `docs/modeles.md`), à part du jeu : rien n'est branché dans `index.html` ni dans `js/`. But : remplacer l'habitacle « maximum » assemblé en code (`js/88-robot-habitacle-max.js`) par un vrai décor modelé, dense, qui encadre toute la vue comme dans un jeu moderne de robots de combat, sans jamais gêner la visée.

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/habitacle.py` | Le script principal : mesures du jeu, toute la forme, export GLB |
| `outils/blender/habitacle_cuisson.py` | Dépliage UV, cuisson des textures, pochoirs (lu par le script principal) |
| `outils/blender/habitacle_apercus.py` | Aperçus Cycles depuis la caméra du pilote (lu par le script principal) |
| `modeles/habitacle.glb` | Le résultat |
| `essais/habitacle.html` | Page autonome : la même caméra que `vmCam`, un fond de rue, les écrans du jeu posés sur leurs repères |
| `essais/habitacle-fond.jpg` | Capture du jeu (vue dégagée) qui sert de fond à la page d'essai et aux aperçus |

## Relancer
```
python outils/blender/habitacle.py                        # modeles/habitacle.glb, textures 2048
python outils/blender/habitacle.py --rapide               # même forme, une couleur unie par pièce, 3 s (pour regarder vite)
python outils/blender/habitacle.py --tex 1024             # textures 1024 (essais)
python outils/blender/habitacle.py --apercus /un/dossier  # plus 4 aperçus Cycles et les textures en PNG
python outils/blender/habitacle.py --sortie autre.glb     # écrire ailleurs
```
Page d'essai : servir le dépôt et ouvrir `essais/habitacle.html`. Paramètres : `?tangage=-0.2` (regard en radians : -0.2 au départ d'une rue, 0.45 tout en haut, -1.3 tout en bas), `?fige=1`, `?fond=0`, `?ecrans=0`, `?soir=1`, `?glb=habitacle-rapide` (un autre fichier de `modeles/`). Boutons : lever ou baisser les yeux, alerte (rouges qui clignotent), jour ou soir.

## Repère et mesures (prises dans le code)
- **Repère de `hbRoot`** (`js/40-robot-habitacle.js`) : la caméra du pilote est à l'origine, x à droite, y en haut, le pilote regarde vers -z. Le GLB donne exactement ces coordonnées (le script modèle dans ce repère, tourne de 90 degrés autour de x à l'export, et l'exportateur glTF remet y en haut).
- **Caméra** (`vmCam`, `js/04-arme-en-main.js`) : champ vertical 55 degrés, plans .01 et 10. `hbRoot.rotation.x = -pitch` : l'habitacle tient au torse et ne suit pas le regard qui monte ou descend. Au départ d'une rue `pitch = -0.2` ; il va de -1.3 à 0.45 (`js/39-robot.js`). Comme la caméra est au centre de cette rotation, une face tournée dos à l'origine n'est jamais vue : le script les retire toutes (sauf la vitre).
- **Tableau de bord** : repère de `js/40` (`hbBas`) monté de `HMX.basY = .06` (`js/88`) : origine (0, -.64, -.88), penché de .5 radian autour de x. Les deux écrans du jeu (`hbEcr`) : centres (±.22, .042, 0) dans ce repère, .34 sur .20.
- **Manettes** : pivot des socles à (±.225, -.45, -.47) (ordi 16:9 : `hbDisposer` de `js/40`, puis `HMX.manettes = .8` de `js/88`).
- **Lumières rouges du plafond** de `js/88` en (±.42, .3, -.8) : les boîtiers rouges du modèle sont à x = ±.42.

## Contenu du GLB
| Objet | Matériau | Rôle |
|-------|----------|------|
| `structure` | `structure` | Tout le dur : arceau du plafond, montants, tableau de bord, consoles, plancher, câbles, vérins |
| `socle_gauche`, `socle_droit` | `structure` | Socles des manettes (sans manette ni main), à part pour suivre la largeur de l'écran |
| `aiguille_gauche`, `aiguille_droite` | `structure` | Aiguilles des deux jauges du tableau : origine sur le pivot, tournent autour de leur z local |
| `voyants_rouges`, `voyants_cyan`, `voyants_ambre`, `voyants_verts` | `voyant_rouge`, `voyant_cyan`, `voyant_ambre`, `voyant_vert` | Lentilles émissives (le jeu peut les faire clignoter : `emissiveIntensity`) ; `voyant_ambre` porte aussi le plafonnier et les lampes de cabine |
| `vitre` | `vitre` | Grande vitre bombée, vitre du plancher, verres des jauges (transparent, alpha .12) |
| vides `ecran_gauche`, `ecran_droit` | | Centre et orientation des écrans du jeu (normale = y local), `largeur` et `hauteur` dans les extras |
| vides `manette_gauche`, `manette_droite` | | Pivot des manettes |
| vides `vitre_centre`, `camera_pilote` | | Centre de la grande vitre (gouttes, fissures), caméra du pilote (origine) |

Ce qui est modelé (pas seulement peint) : arceau épais à profil biseauté avec tôles vissées et nervures, trois boîtiers de voyants pendus sous l'arceau (rouges aux coins, rangée cyan et ambre au centre avec molettes et bascules), deux vérins hydrauliques avec chapes, tige chromée et flexible, faisceaux de câbles gainés en botte (noirs, rouge, orange) avec colliers, poignées de maintien, panneau du plafond (8 interrupteurs à garde, voyants, 4 molettes) et plafonnier en cage, boîtes de jonction ; montants massifs à six pans avec grand biseau, trois tôles de blindage vissées, joint de vitre en caoutchouc, trappe d'accès à charnières et loquet, grille d'aération, boîtier à voyants et bascules, poignée verticale, deux conduits rigides à brides, bande jaune et noir ; goussets des coins ; tableau de bord : dalle, capot bas (jamais au-dessus du tiers bas de l'image), cadres des deux écrans façon afficheur multifonction (touches dessus et dessous, bascules sur les côtés, vis), colonne centrale (voyants rouge, ambre, cyan, clé), rangée de 7 interrupteurs à garde (dont 2 capots rouges) avec voyants, deux jauges tournées vers le pilote (cadran noir, traits, chiffres, zone rouge, aiguille, verre bombé), molettes crantées, grilles de haut-parleur ; consoles de côté tournées vers le pilote (4 interrupteurs, 2 jauges, voyants, molette, trappe de fusibles sur la face intérieure), cloisons avant avec grilles ; plancher à caillebotis autour d'une vitre (on voit les jambes du robot), pédales sur rail ; socles des manettes avec soufflet de caoutchouc à plis. Étiquettes au pochoir en français (texte inventé) cuites dans la texture : ARCEAU 2 CHARGE MAX 4 T, ZONE DE TÊTE, HYDR. 210 BAR, TRAPPE 3, NE PAS OUVRIR EN MARCHE, SORTIE DE SECOURS, BLINDAGE 40 MM, VISIÈRE AVANT, NE PAS MARCHER, ACCÈS FUSIBLES, AIR CABINE, JONCTION 24 V, noms des interrupteurs, etc.

Le centre de la vue reste vide : au regard de départ, la vitre libre va d'environ 19 % sous le haut de l'image jusqu'au capot du tableau (à 30 % du bas) et les montants restent dans les 15 % de chaque bord (en haut, moins plus bas). Rien ne passe devant les rectangles des écrans ni au-dessus des pivots des manettes.

## La méthode
1. **Forme en maillage direct.** Chaque pièce est une primitive `bmesh` (boîte biseautée, prisme entre deux sections, profil tiré le long de x, cylindre, tube le long d'une courbe de Catmull-Rom, sphère) placée dans un repère local. Des repères posés sur les surfaces (pente de l'arceau, biseau du montant, dessus des consoles, repère du tableau de bord du jeu, repère « face au pilote ») permettent d'accrocher les détails. Les biseaux sont faits par `bmesh.ops.bevel` sur les arêtes vives ; les normales sont lissées dans les biseaux et vives aux vrais angles (`set_sharp_from_angle`, 38 degrés). Chaque face garde son « genre » (peinture olive, anthracite, acier nu, caoutchouc, bandes jaune et noir, panneau sable, plastique noir, gaines rouge et orange, verre noir, laiton, cadran).
2. **Dépliage UV commun** (`smart_project`) pour la structure, les socles et les aiguilles : une seule image. Avant l'emballage, chaque îlot est agrandi ou réduit selon sa distance au pilote (près : plus de pixels) et selon ce qu'il est (plancher, plafond arrière, caoutchouc presque uni : moins).
3. **Textures cuites avec Cycles** depuis un matériau procédural : couleur par genre, variations de la peinture, coulures verticales, éraflures, usure des arêtes (écart entre la normale du nœud Biseau et la vraie normale) qui montre le métal nu, crasse dans les creux (occlusion ambiante), poussière sur les faces du dessus, bandes jaune et noir en diagonale. Rugosité et métal dans une image (canaux vert et bleu, comme glTF), normales (biseaux arrondis, bosses de la tôle, éraflures en creux).
4. **Pochoirs** : chaque étiquette est un objet texte Blender (police intégrée) posé à 1 mm de sa face ; une cuisson « de la plus proche » (selected to active) les projette sur la texture en une passe (rouge = masque, vert = numéro de couleur), puis numpy les mélange à la couleur, rongés par un bruit pour l'usure. Les traits des cadrans sont faits pareil. Aucun triangle de texte dans le modèle.

## Chiffres
- 43 400 triangles (structure 38 300, socles 2 × 1 000, vitre 1 360, voyants 1 700, aiguilles 60).
- 10 objets, 10 appels de dessin dans la page d'essai (structure, 2 socles, 2 aiguilles, 4 voyants, vitre).
- Textures : 3 images 2048 (couleur, rugosité et métal, normales), en JPEG dans le GLB.
- GLB : 5,5 Mo. Script : environ 27 minutes avec la cuisson 2048 sur un fil (machine très chargée), 3 s en `--rapide`.

## Brancher dans le jeu (quand `styleRobotMax()` est vrai)
La voie réaliste, sans toucher à la logique, passe entièrement par `js/88-robot-habitacle-max.js` (et un petit fichier à côté si besoin) :
1. **Charger** `modeles/habitacle.glb` comme `js/88-robot-mains-max.js` charge la main (`lib/three-gltf.js` à la demande, `fetch`, `GLTFLoader().parse` avec `Math.random` prêté à `hmRnd`), une seule fois, quand le maximum s'allume.
2. **Poser** `gltf.scene` dans `hbRoot` (pas dans `hbBas`) : le modèle est déjà dans le repère de `hbRoot` avec la disposition « ordi » du maximum (`hbBas` monté de .06, sans rotation ni décalage). Le maximum n'existe qu'à l'ordi, donc les dispositions du cell ne comptent pas.
3. **Cacher** (avec `hmCacher`, rendu en quittant) : le plafond `HM.haut`, le groupe des montants et boîtiers (`cadre` dans `hmHabitacle`), le groupe du tableau `db` et le verre des écrans `vg`, et le tableau d'origine dans `hbBas` (le maillage `c` de `hbBuild`). **Garder** les écrans du jeu (`hbEcr` : ils tombent pile dans les cadres, sur les repères `ecran_gauche` et `ecran_droit`), la vitre rayée et les gouttes (`HM.vitre`, `HM.gouttes`), les mains et les manettes. Les afficheurs des coins (`HM.coin`, radar et chaleur) tombent sur les joues du tableau : soit les cacher (le tableau dit déjà tout), soit les reposer sur les consoles de côté (centre des panneaux vers (±.80, -.50, -.68), face tournée vers le pilote).
4. **Socles** : le modèle les place pour un écran 16:9 (x = ±.225). À chaque image : `socle.position.x = hbMG.socle.position.x + .225` (et `hbMD... - .225`) pour suivre `hbDisposer`.
5. **Matériaux** : donner à tous `vmScene.environment` ou `HM.envTex` comme `envMap` (comme `hmEnvSuivre`), `fog:false`. Voyants : `toneMapped = false` et `emissiveIntensity` autour de 1,5 ; en alerte, faire battre `voyant_rouge` (tous les rouges ensemble : un seul matériau). Vitre : `transparent`, `depthWrite = false`.
6. **Aiguilles** : garder leur quaternion de départ `q0`, puis `aiguille.quaternion.copy(q0).multiply(rotationZ(a))`. Le cadran va de 225 degrés (0) à -45 degrés (300, zone rouge) dans le plan de la jauge ; l'aiguille est dessinée à 140 degrés, donc `a = (225 - 270 * v) - 140` en degrés pour une valeur v de 0 à 1 (par exemple la chaleur du bras gauche à droite, le blindage à gauche).

Pièges :
- **Les carters des bras du robot** (`HM.carter`, remontés et rentrés par `HMX.brasY`, `brasX`, `brasZ`) entrent dans la cabine par les coins du bas et traversent les consoles et le bas des montants du modèle. Il faudra soit les ressortir (z plus loin, y plus bas), soit ne garder que les canons. À régler en regardant le jeu.
- **Lumières** : le modèle est fait pour la lumière de `hmLumieres` (clé chaude par la gauche, remplissage froid, rouges du plafond, lueur verte des écrans) ; la page d'essai reprend les mêmes.
- **Ordre de dessin** : la vitre est transparente et grande ; elle doit être dessinée après le reste (Three.js le fait pour les matériaux transparents).
- **Champ plus large** (écran 21:9) : les montants restent visibles, mais on voit plus loin sur les côtés, où le modèle s'arrête (il est fait pour 16:9 et 16:10).

## Limites franches
- Allure : vu du pilote, l'ensemble se lit comme un vrai habitacle (cadre épais, boîtiers, vérins, câbles, usure), au niveau d'un bon jeu indépendant, pas d'un jeu AAA. Les petites étiquettes vues de biais deviennent des taches claires illisibles.
- L'image n'est remplie qu'à environ 45 % : le plafond arrière et des milliers de petits îlots (vis, interrupteurs) gaspillent la place, donc la texture est plus floue qu'elle pourrait l'être. Un tour suivant (non cuit, non vérifié) est gardé à part : retirer les faces jamais dans le champ, superposer les UV des petites pièces dans un coin, détails sur les joues du tableau.
- Pas branché dans le jeu, pas vu avec les vraies mains, les carters des bras ni la lumière du jeu.
