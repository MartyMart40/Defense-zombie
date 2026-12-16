# Modèle 3D : façades modulaires des immeubles (essai)

À part du jeu : rien n'est branché dans `index.html` ni dans `js/`. But : remplacer, quand `styleRobotMax()` est vrai, les boîtes à fenêtres peintes de `buildWorld` (`js/03-scene.js`) par de vraies façades en relief, répétées en instances le long des 140 m de la rue du robot.

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/immeubles.py` | Le script qui bâtit tout, de zéro (géométrie, atlas, export, retouche du GLB) |
| `modeles/immeubles.glb` | 18 modules nommés, tous posés à l'origine, et l'atlas partagé (3 images 2048 en JPEG) |
| `essais/immeubles.html` | Page autonome : une rue de 140 m assemblée par code, deux rangées de 8 immeubles, tout en instances |

## Relancer
```
python outils/blender/immeubles.py                      # écrit modeles/immeubles.glb (environ 35 à 60 s, un fil)
python outils/blender/immeubles.py --apercus /un/dossier  # plus l'atlas en PNG et bilan.json (triangles par module)
```
Même script, même fichier (graine fixe). Page : servir le dépôt, ouvrir `essais/immeubles.html`. Paramètres : `?nuit`, `?robot` (caméra à 5,2 m), `?maisons` (rangées de maisons au lieu des immeubles), `?x= &z= &angle= &tilt=` (place et direction de la caméra), `?capture` (une image toutes les 2,5 s, pour le rendu logiciel).

## Mesures prises dans le jeu
- `js/03-scene.js`, style `town` (Val-des-Cendres, Centre-ville) : boîtes de 10 à 18 m le long de la rue, façade à |x| = 19, hauteur 10 à 22 m (ville) et 28 à 60 m (centre). La façade peinte met une fenêtre tous les 1,9 m et un étage tous les 2 m (trop bas pour un vrai étage).
- `js/87-robot-max-rue.js` place déjà ses climatiseurs tous les 3,2 m à partir de 4,6 m : j'ai gardé 3,2 m.
- Maisons (`house`) : 7 à 10 m le long de la rue, 7 à 13 m de profondeur, murs de 3,5 à 7,5 m, toit en pente de 2 à 3,2 m.

D'où : **module de 4 m de large** (2 fenêtres), **rez-de-chaussée de 4,2 m**, **étage de 3,2 m**, couronnement de 1,56 m au-dessus du dernier étage. Une boîte de 10 à 18 m prend 3 ou 4 modules (voir le branchement).

## Repère et origine
Module de façade : X le long de la façade (de -2 à +2), origine au pied, au milieu, sur le plan du mur. Dans Three.js le mur regarde **+Z**, le bâtiment est vers **-Z** (les fenêtres rentrent de 0,16 m, une fenêtre brisée montre une pièce sombre de 1,1 m de fond). Le sol du module est le dessus du trottoir (0,2 m dans le jeu). Les coins dépassent de 3,5 cm sur le côté.

## Les modules (triangles)
| Nom | Triangles | Quoi |
|-----|-----------|------|
| `rdc_a` | 404 | Vitrine allumée (boutique) avec cadre et imposte, porte en retrait de 0,9 m, marche |
| `rdc_b` | 628 | Rideau de fer baissé (lames en relief), coffre, coulisses, cadenas, seuil |
| `rdc_c` | 1 176 | Entrée d'immeuble : double porte à panneaux en retrait, entourage de pierre et clé, deux marches, imposte du hall, deux petites fenêtres à barreaux |
| `etage_a` | 252 | Deux fenêtres à guillotine : une allumée (rideaux), une sombre |
| `etage_b` | 284 | Une fenêtre brisée (pièce sombre, éclats, rideau qui pend dehors, traverse tordue), une sombre |
| `etage_c` | 304 | Une fenêtre condamnée par 4 planches clouées, une allumée (store) |
| `couronnement` | 292 | Frise, 16 denticules, 2 consoles, corniche moulurée, acrotère et chaperon |
| `couronnement_simple` | 60 | Acrotère simple, bandeau, couvertine de métal (immeubles bas) |
| `cheminee` | 264 | Souche de brique, corbeau, chapeau de béton, 2 mitrons |
| `edicule` | 318 | Cage d'escalier sur le toit : porte de métal, grille, dalle, ventilation |
| `pignon`, `pignon_rdc` | 64, 70 | Mur aveugle de brique (3,2 et 4,2 m) avec ancres de tirants |
| `coin_etage_d`, `_g` | 1 324 | Chaînage d'angle en pierre (10 blocs alternés, biseautés) |
| `coin_rdc_d`, `_g` | 250 | Pilastre d'angle du rez-de-chaussée, socle et chapiteau |
| `maison_a` | 3 457 | Maison complète, faîte le long de la rue, galerie couverte avec garde-corps et marches, volets, cheminée qui traverse le toit, lucarnes d'aération |
| `maison_b` | 4 321 | Maison de 2 étages, pignon sur rue, perron de béton avec rampes, auvent sur consoles, fenêtre brisée et fenêtre condamnée à l'étage, cheminée extérieure |

Tous les modules de façade sont entre 60 et 1 324 triangles ; les deux maisons complètes (quatre murs, toit, galerie) dépassent le budget de 1 500 : 3 457 et 4 321.

## Matériaux (11, partagent les 3 images)
`mur` (brique, **teinte du jeu**), `crepi`, `beton`, `toiture` (bardeaux), `bois` (planches), `bardage` (même case que le bois, **teinte du jeu** pour les maisons), `metal`, `cadre` (case du métal, peint en blanc cassé, sans métal), `vitre` (sombre), `vitre_allumee` (**émissive** : le jeu règle `emissiveIntensity`, 0 le jour, 2 à 3 la nuit), `interieur` (fond des pièces brisées).
- La texture du mur et du bardage est **neutre** (gris chaud) ; la couleur brique est le `baseColorFactor` (`[0.62, 0.30, 0.20]`). Le jeu peut changer `material.color`, ou, mieux, donner une teinte par immeuble avec `InstancedMesh.setColorAt` (r128 le gère : la page s'en sert). Limite : le mortier prend aussi la teinte.
- Les vitres portent un intérieur dessiné (rideaux, store, pièce bleutée d'écran, boutique) : le jour on le devine derrière le reflet, la nuit il s'allume. Quelles fenêtres sont allumées dépend du module (`etage_a` à gauche, `etage_c` à droite) : pour varier, tirer les étages au hasard (la page le fait).

## Atlas 2048 (couleur, rugosité et métal, normales)
Brique 1024² (période 4 × 3,2 m, un module), crépi 1024² (4 × 4,2 m), béton 1024 × 512 (2 × 1 m), bardeaux 1024 × 512 (4 × 2 m), bois 1024 × 512 (4 × 2 m), métal 512² (2 × 2 m), intérieurs 512² (4 vignettes). Chaque case a une marge de 12 pixels qui prolonge le motif (pas de fuite au filtrage).
Tout est **calculé en numpy** (bruits périodiques par transformée de Fourier, motifs de briques en appareil, joints de mortier en creux, briques ébréchées et brûlées, coulures, bossages du crépi, pores du béton, bardeaux décalés avec mousse, planches à clin avec joints et clous, peinture écaillée, rouille et rayures) : couleur avec ombre de cavité, rugosité (canal vert), métal (canal bleu), normales tirées du relief.
**Raccords invisibles** : les UV sont posées en mètres et chaque face est coupée aux bords de sa case (`uv_atlas`), donc briques, joints et planches continuent d'un module à l'autre, et d'un étage à l'autre. Le GLB est retouché après l'export : facteurs de couleur et d'émission, une seule texture par image (le chargeur ne décode que 3 images), faces d'un seul côté.

## Chiffres
- GLB : 4,3 Mo (3 images JPEG 2048, qualité 90) pour 18 modules et environ 15 000 triangles en tout.
- Script : 35 à 60 s sur un fil (atlas 13 s, découpe et UV 10 s, export 11 s, retouche).
- Page, rue d'immeubles : 2 888 instances de modules, 54 maillages instanciés, **61 à 87 appels de dessin par image ombres comprises**, 0,33 M triangles. Rangées de maisons : 154 instances, 44 appels, 0,06 M triangles.

## Ce qui marche (captures `page-*.png` du dossier d'aperçus)
- De près, ça ressemble à une vraie rue de briques : fenêtres en retrait avec appuis, linteaux, dormants et deux châssis ; planches clouées ; pièces sombres derrière les vitres brisées ; rideaux de fer ; entrées à double porte ; corniches à denticules ; chaînages d'angle ; cheminées.
- La nuit, les fenêtres allumées (rideaux, stores) donnent tout de suite la profondeur qu'il manquait aux boîtes.
- Rien ne se voit aux raccords : ni joint de brique coupé, ni changement de teinte.

## Les limites franches
- **Répétition** : 3 variantes d'étage seulement ; sur un mur de 6 étages on finit par voir les mêmes paires de fenêtres. Il faudrait plus de variantes (balcons, fenêtres doubles, climatiseurs, enseignes peintes) ou un tirage d'intérieurs par instance (attribut d'instance lu par un petit bout de nuanceur).
- **Aucune salissure placée** (suie au-dessus des fenêtres brisées, coulures sous les appuis, tags) : la texture est la même partout. Un artiste ajouterait des décalcomanies.
- **Le mortier prend la teinte** du mur (une seule couleur multipliée).
- **Les maisons** dépassent le budget (3 457 et 4 321 triangles) ; le bardage est un relief de texture, pas de vraies planches. Les garnitures blanches (`cadre`) utilisent la case du métal : un peu de rouille apparaît sur du bois peint.
- **Pas de rendu Cycles** : les aperçus sont les captures de la page (Chromium en rendu logiciel). Pas de vérification sur une vraie carte graphique.
- Normales et couleurs en JPEG : un peu de bruit de compression de près.

## Comment brancher dans le jeu (quand `styleRobotMax()` est vrai)
Voie réaliste, sans toucher à la logique : un nouveau fichier (par exemple `js/87-robot-max-immeubles.js`, chargé après `js/87-robot-max-rue.js`) qui suit exactement le modèle de `rmxrMaj` : sur `Jeu.on('image')`, si `rmxrVeut()` et que `world` a changé, poser ; sinon retirer et libérer.
1. **Chargement** : comme `js/88-robot-mains-max.js` (`hmGlbCharger`) : `lib/three-gltf.js` à la demande, `fetch('modeles/immeubles.glb' + version)`, analyse avec `Math.random` prêté (sinon les identifiants de Three.js décalent le hasard du jeu). Garder le GLB analysé une fois pour toutes ; seules les instances changent à chaque rue.
2. **Lire les immeubles** avec `rmxrBatiments()` (déjà exposé) : pour chaque boîte, `fx` (plan de façade), `z0`, `z1`, `d`, `h`, `sg` (côté). Nombre de modules `nm = max(2, round(d / 4))` et échelle le long de la rue `d / (4 nm)` (0,8 à 1,25 : les briques s'étirent un peu, ça ne se voit pas) ; étages `ne = max(1, round((h - 4.2 - 1.56) / 3.2))` et échelle verticale des étages pour retomber pile sur `h` (les réservoirs et antennes de `js/87-robot-max-rue.js` restent posés sur `b.h`). Rotation : -90° (côté droit, `sg > 0`) ou +90° (côté gauche) autour de Y ; matrice de module = matrice de l'immeuble × position locale, comme `poser()` dans la page.
3. **La boîte d'origine** : la cacher (`visible = false`) et poser un corps plein en retrait de 1,25 m derrière la façade (voir `corps` dans la page) : sans lui, la lumière traverse les fenêtres et les fenêtres brisées montrent le vide. Ne pas la retirer ni changer sa géométrie : `rmxrBatiments`, `js/57` et `js/68` la retrouvent par sa géométrie. La remettre visible en retirant les modules.
4. **Pièges** :
   - `js/87-robot-max-rue.js` pose ses propres vitrines et cadres au rez-de-chaussée (`RMXR_REGL.vitrine`) : les couper quand les modules sont là (sinon deux vitrines l'une sur l'autre). Enseignes, auvents, climatiseurs, escaliers de secours et gouttières vont bien par-dessus (à 0,06 à 1,6 m devant le mur), mais les climatiseurs à 4,6 m tombent un peu sous les appuis (5,0 m) : les monter à `4.2 + 0.6 + e × 3.2`.
   - Les styles (`js/57`, `js/58`) remplacent les matériaux en cherchant leurs cartes : ne pas laisser les matériaux du GLB dans `STY.orig`. Les marquer (`userData.keep`) et régler soi-même `envMap` (`HD.envTex`), `envMapIntensity` et le brouillard, comme `hmGlbPoser`.
   - Allumer `vitre_allumee` selon l'heure de la ville (`emissiveIntensity` 0 au soleil, 2 à 3 la nuit ou au crépuscule, par exemple d'après `L.lit` ou la couleur du ciel). Les néons de `js/87` restent la source de lumière forte.
   - Maisons (`L.style === 'houses'`) : cacher la boîte et le toit (`roof()` : groupe à cône posé à `h`), poser `maison_a` ou `maison_b` avec l'échelle `d / 8,6` (ou `7,6`) le long de la rue, `w / 8,6` (ou `9,6`) en profondeur, `h / 3,8` (ou `6,1`) en hauteur ; au-delà de ±25 % les fenêtres se déforment, mieux vaut alors deux maisons ou une maison plus un terrain vide.
   - Port (`style 'port'`, entrepôts) : seulement `rdc_b` (rideaux de fer), `pignon` et `couronnement_simple` conviennent ; les fenêtres d'appartement n'y ont pas leur place.
   - Ombres : 54 maillages instanciés, plus le passage d'ombre ; le corps plein suffit pour les ombres portées (on peut couper `castShadow` sur les vitres, les cadres et les petits modules).
   - Rien de tout ça n'est une cible : ne rien ajouter à `hitMeshes`.
