# Modèle 3D : la végétation de la rue (essai, à part du jeu)

Les arbres du décor (`tree()` dans `js/03-scene.js`) sont des cônes et des boules à facettes colorées par sommet, fusionnés en un seul objet. Ce dossier bâtit, par script Blender et sans rien télécharger, de vrais arbres de jeu : sapins, feuillus d'automne, arbre mort, buisson, herbes hautes, souche, chacun avec une version proche et une version éloignée. Rien n'est branché dans `index.html`.

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/arbres.py` | Le script : textures, maillages, images des versions éloignées, export |
| `modeles/arbres.glb` | Le résultat (3,8 Mo) : 14 objets nommés, 11 matériaux, 5 images |
| `essais/arbres.html` | Page autonome : allée de 40 arbres en instances, deux niveaux de détail, brise, jour ou coucher du soleil |

## Relancer
```
python outils/blender/arbres.py                      # écrit modeles/arbres.glb (environ 3 min 35, un seul fil)
python outils/blender/arbres.py --apercus /un/dossier  # plus les textures en PNG et un aperçu Cycles (environ 4 min 30)
```
Même graine, même fichier. Page : servir le dépôt et ouvrir `essais/arbres.html`. Paramètres pour les captures : `?moment=jour|coucher`, `&fige=1` (temps arrêté), `&arbre=feuillu_a` (vue rapprochée sur le premier arbre de ce nom, `&recul=10`), `&loin=0` (tout en version éloignée), `&vue=proche|haut`.

## Ce que contient le GLB
Origine de chaque objet au pied du tronc, au sol ; hauteurs calées sur `tree()` à `sc = 1`.

| Objet | Hauteur | Triangles | Matériaux |
|-------|---------|-----------|-----------|
| `sapin_a` / `sapin_a_loin` | 6,9 m | 2 718 / 200 | `ecorce_sapin`, `aiguilles` / `loin` |
| `sapin_b` / `sapin_b_loin` | 7,6 m | 2 648 / 200 | idem |
| `feuillu_a` / `feuillu_a_loin` | 5,6 m | 2 286 / 208 | `ecorce`, `feuilles` / `ecorce`, `loin_feuilles` |
| `feuillu_b` / `feuillu_b_loin` | 5,1 m | 2 106 / 192 | idem |
| `arbre_mort` / `arbre_mort_loin` | 5,4 m | 1 174 / 192 | `ecorce`, `brindilles` / `loin` |
| `buisson` / `buisson_loin` | 1,2 m | 216 / 24 | `ecorce`, `feuillage_buisson` / `loin_buisson` |
| `herbes` | 0,75 m | 42 | `herbes` |
| `souche` | 0,45 m | 188 | `ecorce`, `souche_coupe` |

Dans le jeu, `tree()` donne au sapin une hauteur de `rand(5.5, 7.5) * sc + 0.75 * sc` environ (6,75 à 8,25 m à `sc = 1`) et au feuillu un tronc de `rand(2.4, 3.2) * sc` avec un houppier jusqu'à environ `h + 2.6 * sc` (5 à 5,8 m). Échelle à donner à une instance : hauteur voulue divisée par la hauteur du tableau.

Images (toutes en 1024 sauf la coupe de la souche en 512) : écorce (couleur, normales, rugosité ; raccordable, un carreau couvre 0,7 m), atlas du feuillage 2 × 2 (aiguilles, feuilles, herbes, brindilles ; couleur avec alpha en PNG, normales), atlas des versions éloignées (PNG avec alpha), coupe de la souche (couleur et normales). Les matériaux qui partagent une image la partagent aussi dans le fichier.

## La méthode
1. **Textures dessinées en numpy, pas peintes.** L'écorce sort de bruits raccordables (filtrés dans l'espace de Fourier, donc périodiques) : longues fissures verticales qui serpentent (passages à zéro d'un bruit étiré), plaques cassées en travers, grain fin, lichen sur les plaques ; la hauteur donne la carte de normales, l'ombre de cavité est mise dans la couleur. Le feuillage est dessiné à 2048 puis réduit à 1024 (anticrénelage) : un rameau de sapin (tige, 12 rameaux secondaires, environ 2 500 aiguilles, pousses plus claires au bout), une grappe de 25 feuilles lobées à dents, nervures et taches, 70 brins d'herbe qui sèchent vers la pointe, des brindilles nues qui se ramifient. Chaque élément a sa hauteur (dôme de la feuille, aiguille ronde) d'où sortent les normales. La couleur est prolongée sous les zones transparentes pour éviter le liseré noir des mips.
2. **Le bois en tubes.** Un tube suit un chemin avec des repères transportés le long de la courbe ; le rayon reçoit des bosses, et le bas du tronc s'évase en contreforts (5 lobes). Les feuillus et l'arbre mort poussent par récursion : tronc, 3 ou 4 charpentières, puis 2 ou 3 rameaux par branche sur 3 niveaux, qui se redressent vers le ciel ; 10 côtés au tronc, 3 aux rameaux.
3. **Le feuillage en cartes.** Une carte est une bande de 2 à 4 triangles qui suit sa direction et se plie un peu vers le bas. Sapin : un étage de 5 ou 6 branches tous les 35 cm environ, plus court vers le haut, qui tombent et se relèvent au bout ; chaque branche porte une carte à plat, deux cartes en toit et (dans le bas) deux rameaux qui pendent, pour que la silhouette reste pleine vue de côté. Feuillu : 300 cartes semées dans la coquille d'un ellipsoïde (plus denses vers le bord), chacune dirigée depuis le bout de bois le plus proche.
4. **Normales du feuillage tournées vers l'extérieur.** Les normales des cartes sont remplacées (normales propres au sommet, exportées telles quelles) par la direction qui sort du houppier, un peu mêlée à celle de la carte : le houppier s'éclaire comme un volume, pas comme 300 cartes plates. La couleur par sommet (COLOR_0) porte une ombre d'intérieur : plus sombre au cœur et en bas du houppier, plus une petite variation de ton par carte.
5. **Teinte du feuillu modifiable.** L'image des feuilles est presque blanche (léger ton chaud, taches plus mûres) : la teinte vient du facteur de couleur du matériau (orange par défaut) ou, mieux, de la couleur par instance (`InstancedMesh.setColorAt`). La page d'essai donne à chaque feuillu une teinte parmi orange, roux, vert, jaune et rouge brun, dans un seul appel de dessin. Les aiguilles, les herbes et les brindilles ont leur couleur dans l'image.
6. **Version éloignée en plans croisés.** Cycles rend chaque arbre en vue orthographique de face et de côté (fond transparent, ciel blanc uniforme et un peu de lumière du haut, sans direction de soleil marquée), dans un atlas 1024. Deux plans croisés, découpés en grille (pour la brise et la lumière), avec des normales qui sortent du centre : 200 triangles environ. Pour les feuillus, l'écorce est rendue invisible dans l'image (le houppier seul, en teinte neutre) et un petit tronc en tubes avec ses charpentières est ajouté en écorce : la teinte par instance ne colore ainsi que le feuillage.
7. **Matériaux de découpe.** Le feuillage est exporté en `alphaMode: MASK` (nœud Arrondi devant l'alpha dans Blender), à double face ; aucune transparence triée.

## Page d'essai
- 40 arbres tirés à graine fixe dans 5 sortes, plus 34 buissons, 120 touffes d'herbe et 6 souches. Une `InstancedMesh` par sorte et par matériau, une pour la version proche et une pour l'éloignée ; toutes les 8 images, chaque arbre passe dans l'une ou l'autre selon sa distance (38 m).
- **Appels de dessin : 28 en tout, ombres comprises** (14 arbres proches, 60 éloignés, 30 000 triangles) ; 16 quand tout est en éloigné (16 000 triangles). Sans les ombres, environ la moitié.
- 20 à 22 images par seconde en rendu logiciel (SwiftShader, sans carte graphique) ; rien de mesuré sur une vraie carte.
- Captures : `page-jour.png`, `page-coucher.png`, `page-feuillu.png`, `page-coucher-feuillu.png`, `page-eloigne.png` (dossier d'aperçus du chantier).

### La brise, et comment elle est faite
Par `onBeforeCompile` sur les matériaux du modèle (écorce comprise) et sur leurs matériaux d'ombre (`customDepthMaterial`), après `#include <begin_vertex>` :
- **balancement** : décalage horizontal proportionnel au carré de la hauteur du sommet dans l'arbre (`0.0032 * y²`, soit 15 cm au sommet d'un sapin de 7 m, presque rien au pied), somme de deux sinus lents ; la phase vient de la position de l'instance (`instanceMatrix[3]`), donc les arbres ne bougent pas ensemble. Le bois et les feuilles reçoivent le même balancement : les branches et leurs cartes restent collées ;
- **frémissement** : sur le feuillage seulement, petit décalage le long de la normale (3 cm), plus rapide, avec une phase tirée de la position du sommet.
Aucun attribut de plus dans le fichier : tout se calcule depuis la position. Les ombres bougent avec les arbres puisque le matériau d'ombre a le même ajout.

### Les autres retouches du nuanceur (feuillage seulement)
- les deux faces d'une carte gardent la même normale (on enlève `normal = normal * faceDirection;` de `normal_fragment_begin`), sinon le dos des cartes devient noir avec des normales tournées vers l'extérieur ;
- une carte vue par la tranche s'efface (`diffuseColor.a *= smoothstep(0.06, 0.32, |n_géométrique · vue|)`, normale tirée de `dFdx`/`dFdy`, extension `derivatives`) : plus de traînées étirées dans les houppiers ;
- reflet direct réduit à 20 % (un soleil rasant blanchissait les plans éloignés) ;
- lumière à travers les feuilles quand on regarde vers le soleil (terme simple en `pow(dot(vue, soleil), 8)`), surtout visible au coucher.

## Jugement sur l'allure
- **À la distance du jeu (10 à 60 m), c'est crédible** : silhouettes de sapins pleines et étagées, houppiers d'automne en masse ronde avec des trous et des feuilles qui se lisent, écorce avec relief, ombres découpées au sol. Au coucher, le contre-jour sur les sapins et la lueur dans les feuilles fonctionnent bien. Un net saut par rapport aux cônes à facettes.
- **De très près (moins de 5 m)**, on voit encore que les feuilles sont des cartes : feuilles un peu grosses et rondes, quelques cartes en biais. Pas au niveau d'un arbre SpeedTree, plutôt d'un bon jeu indépendant.
- **La version éloignée** se tient à plus de 40 m ; plus près, les deux plans se voient quand on tourne autour, et son ton ne colle pas parfaitement à la version proche (saut de lumière au changement, sans fondu).
- L'arbre mort est correct mais simple (tubes nets, pas de nœuds ni d'écorce arrachée).

## Limites franches
- Pas de fondu entre les deux niveaux de détail (changement net à 38 m ; un fondu par tramage serait à ajouter dans le jeu).
- Avec les mips, la découpe alpha amincit le feuillage au loin ; corrigé en partie (alpha un peu gonflé dans l'image), et la version éloignée prend le relais.
- La lumière de l'image éloignée est cuite (un peu de lumière du haut) : elle ne suit pas l'heure du jeu.
- Une seule espèce de feuille (lobée, comme l'érable) pour les deux feuillus et le buisson.
- Non vérifié sur une vraie carte graphique ni sur cell ; non vérifié avec les ombres VSM d'Ultra.

## Brancher dans le jeu (quand `styleRobotMax()` est vrai)
Les arbres ne sont pas des cibles : ils ne sont pas dans `hitMeshes`, n'ont ni vie ni boîte de tir. Seul le dessin change, donc la voie est simple.

1. **Garder où sont les arbres.** Aujourd'hui `tree(x, z, sc)` tire l'espèce, la hauteur et la couleur puis fond tout dans une seule géométrie : la liste est perdue. Changement minimal dans `js/03-scene.js` : à chaque appel, pousser `{ x, z, sc, ry, sapin, h, col }` dans un tableau `TREES` (vidé dans `treeStart`), et marquer le maillage fusionné et celui des ombres rondes (`userData.arbres = true`). Aucun tirage de plus dans `Math.random` (on garde les valeurs déjà tirées), donc rien ne change pour les tests à graine fixe.
2. **Un fichier à part**, par exemple `js/91-robot-max-arbres.js` (ou dans `js/87-robot-max-rue.js`, qui fait déjà « une rue chargée en instances, refaite à chaque rue ») : sur `Jeu.on('image')`, quand `rmxrVeut()` est vrai et que `world` a changé, cacher le maillage `userData.arbres` (`visible = false`, pas le supprimer), puis poser une `InstancedMesh` par sorte et par matériau depuis `TREES` : sapin vers `sapin_a` ou `sapin_b` (selon un hachage de la position), feuillu vers `feuillu_a` ou `feuillu_b`, teinte par instance tirée de `col` (la palette `TREE_PAL.leaf` donne déjà vert, olive, orange) ; échelle = hauteur du jeu divisée par celle du modèle. En quittant le maximum ou à la rue suivante : retirer les instances et remettre `visible = true`.
3. **Charger le GLB à la demande**, exactement comme `js/88-robot-mains-max.js` charge `modeles/main-gantee.glb` (script `lib/three-gltf.js` ajouté au besoin, `fetch` avec le numéro de version, hasard prêté au chargeur pour ne pas toucher `Math.random`). 3,8 Mo, une fois.
4. **Matériaux** : passer les matériaux du GLB en matériaux physiques du jeu (`envMapIntensity` de `HD_REGL`), `alphaTest` 0,45 et `DoubleSide` pour le feuillage, et reprendre tel quel l'ajout de nuanceur de la page d'essai (`avecVent`) : brise, normales des deux faces, fondu par la tranche, reflet réduit, lumière à travers les feuilles (direction du soleil prise sur la lumière de `js/57`).
5. **Ombres** : `castShadow` sur les instances, avec un `customDepthMaterial` qui a la même découpe et la même brise.

### Pièges
- **Ombres VSM d'Ultra** (`js/61-graphismes-ultra.js`) : la page d'essai utilise des ombres PCF. Avec VSM, vérifier que le matériau d'ombre personnalisé est bien pris et que la découpe alpha y passe ; sinon les cartes jettent des ombres pleines (rectangles).
- **SSAO** (`js/58`) : la passe des normales remplace tous les matériaux (`overrideMaterial`) et ignore donc la découpe alpha. Les cartes y deviennent des rectangles pleins : halos sombres carrés autour des houppiers. Il faudra exclure le feuillage de la passe (calque) ou accepter une SSAO faible sur les arbres. À vérifier en premier.
- **Brume de hauteur et flou** (`js/87-robot-max.js`) lisent la profondeur : la découpe alpha écrit une profondeur correcte, rien à faire, mais à regarder.
- **Le hasard** : ne rien tirer dans `Math.random` pour poser les arbres (règle des fichiers 77 et suivants) ; la sorte a ou b se choisit par hachage de la position.
- **Coût** : 14 arbres proches ajoutent environ 30 000 triangles et une douzaine d'appels de dessin (une vingtaine avec les ombres). C'est léger pour un ordi de jeu ; à ne pas activer au cell.
- La version éloignée a sa lumière cuite : de nuit (Banlieue) elle sera trop claire. Baisser sa couleur selon la ville (facteur du matériau) ou garder les arbres en version proche la nuit.
