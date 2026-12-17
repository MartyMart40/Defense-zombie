# Modèles 3D faits par script (essai)

Essai de méthode, à part du jeu : rien n'est branché dans `index.html`. Question posée : est-ce que Blender, piloté seulement par des scripts (sans interface, sans artiste, sans modèle téléchargé), peut produire de vrais modèles GLB que Three.js r128 charge ? Pièce d'essai : une main droite gantée, avec squelette, qui serre une poignée.

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/main-gantee.py` | Le script qui bâtit tout, de zéro |
| `modeles/main-gantee.glb` | Le résultat : maillage, textures, squelette, poids, 2 animations, repère de la poignée |
| `lib/three-gltf.js` | Chargeur GLTF de Three.js r128 (copie, ne pas modifier) |
| `essais/modele.html` | Page autonome : charge le GLB, le pose sur une poignée, l'éclaire et joue les animations |

## Relancer
Il faut Blender en module Python (`pip install bpy`, Python 3.13) et scikit-image (`pip install scikit-image`).

```
python outils/blender/main-gantee.py                      # écrit modeles/main-gantee.glb (1 min 35 environ)
python outils/blender/main-gantee.py --apercus /un/dossier  # plus 5 aperçus rendus avec Cycles (2 min 40 environ)
```
Tout tourne sur un seul fil du processeur, sans carte graphique. Même script, même fichier (le hasard a une graine fixe).

Pour voir la page : servir le dépôt (`python3 -m http.server`) et ouvrir `essais/modele.html`. Paramètres pour les captures : `?fige=serre:1&angle=215&haut=0.1` (pose figée, angle de vue en degrés, hauteur de la caméra en mètres).

## La méthode
1. **Forme par champ de distance.** La main est décrite en numpy comme une somme de formes simples fondues ensemble (« union douce ») : cônes arrondis à section ovale pour les phalanges et les métacarpiens, ovoïdes pour le creux de la paume, les coussinets et les éminences, un cône pour l'avant-bras. Les mesures sont celles d'une main d'homme adulte (paume 80 mm de large, majeur 95 mm, main 19 cm), gant compris. Les pièces du gant sont des formes de plus : manchette (néoprène), bande de serrage et sa languette, coque rigide des jointures avec ses rainures, petits coussins sur les premières phalanges.
2. **Surface.** Le champ est échantillonné sur une grille de 0,7 mm (10 millions de points) et la surface sort par « marching cubes » : 340 000 triangles, lisses, sans trou.
3. **Maillage du jeu.** Copie décimée à 16 000 triangles, dépliée en UV automatiquement (Smart UV Project).
4. **Textures cuites.** Le maillage fin porte des attributs calculés en numpy (côté cuir ou tissu, pièces rigides, bande, plis des jointures). Un matériau Cycles en tire couleur, rugosité et relief (fibres du tissu, grain du cuir, coutures en pointillés, sillons, plis), puis tout est cuit sur le maillage léger : couleur (avec une ombre de cavité), rugosité, normales. Trois images 1024, en JPEG dans le GLB.
5. **Squelette et poids.** 17 os : avant-bras, main (paume), 3 phalanges par doigt, 3 os au pouce (métacarpien et 2 phalanges). Les poids ne viennent pas du calcul automatique de Blender : chaque sommet sait de quel doigt il vient (la forme la plus proche dans le champ) et sa position le long du doigt ; les poids passent d'un os à l'autre sur quelques millimètres autour de chaque jointure, puis sont lissés. Pas de déchirure quand un doigt plie.
6. **La prise est calculée, pas posée à la main.** Pour chaque doigt, le script cherche les 3 angles qui collent la face du doigt sur une poignée de 3,5 cm sans y entrer et sans que le bout s'enfonce dans la paume. Le pouce (5 angles, dont la rotation propre qui le met en opposition) est cherché au hasard puis affiné pour venir se poser sur l'index et le majeur. Le script vérifie que son calcul des poses donne le même résultat que Blender (écart 0,000 mm).
7. **Animations.** « serre » (ouverte vers serre, 0,67 s) et « presse » (l'index appuie puis le pouce appuie, 1,08 s, en boucle). Un nœud vide « poignee » marque l'axe de la poignée (axe Z local dans Three.js).

## Chiffres
- 16 000 triangles, 17 os, 4 os au plus par sommet.
- GLB : 1,1 Mo (dont 3 images JPEG 1024).
- Script : environ 95 s sans aperçus, 160 s avec les 5 aperçus (un seul fil).

## Ce qui marche
- La main ouverte ressemble à une main gantée : proportions justes, jointures, paume en cuir clair, dos en tissu olive, coutures, bout des doigts renforcés, coque des jointures, manchette et bande.
- La prise ressemble à un poing serré sur une barre, les plis du dos des doigts se lisent, les jointures plient sans casser.
- Le GLB se charge tel quel dans Three.js r128 (`THREE.GLTFLoader`), avec ses textures, sa peau et ses deux animations (captures `page-*.png`).

## Les limites franches
- **Face à un modèle d'artiste** : on est au niveau d'un bon modèle de jeu indépendant, pas d'un jeu AAA. Il manque les vrais plis du tissu qui se forment en pliant (ici le relief est fixe), les jointures internes fines (le dessous des doigts s'écrase un peu au pli), une texture peinte à la main (usure, saleté placée avec intention) et le dépliage UV propre d'un artiste (le dépliage automatique gaspille environ un tiers de l'image).
- **Le pouce** est le point faible : sa position dans la prise est plausible mais un peu basse, il ne recouvre pas l'index comme une vraie main.
- **La poignée est une barre en biais sous la paume** ; pour une vraie manette du robot, il faudra refaire la recherche de prise sur la forme exacte de la manette.
- **Ce qui a été dur** : l'opposition du pouce (il fallait lui donner une rotation propre) et la place de la poignée (trop loin de la base du pouce au début, le pouce ne pouvait pas faire le tour).
- **Temps passé** : une séance de l'agent, 6 tours de script et d'aperçus regardés un par un.

## Pour faire pareil ailleurs
- **Habitacle** : surtout des formes dures (panneaux, écrans, leviers). Même méthode de champ de distance avec des boîtes arrondies et des découpes, ou maillage direct en `bmesh` avec biseaux ; cuisson des textures pareille (métal usé, peinture écaillée, vis). C'est le cas le plus facile : pas de squelette.
- **Arme** : formes dures aussi, plus de précision (canon, culasse, viseurs). Champ de distance à 0,3 mm ou maillage direct, et des os seulement pour les pièces qui bougent (culasse, gâchette, chargeur).
- **Monstre** : la méthode de la main convient (formes organiques fondues, poids par membre), mais il faut un squelette plus grand (colonne, cou, mâchoire), des animations de marche et d'attaque (à calculer ou à écrire clé par clé) et plus de détails de peau. C'est le plus long.
- Brancher dans le jeu : charger `lib/three-gltf.js` au besoin (comme `lib/three-hd.js`), et mettre la main sur les manettes du robot seulement en Haute définition ou Ultra, sur ordi.

## Le module du jeu (dossier 136)
`js/83-modeles.js` et `js/83-modeles-foule.js` : tout ce qu'il faut pour brancher un modèle `modeles/<nom>.glb` dans le jeu. Le module ne fait rien tant que personne ne l'appelle. Réglages : `MDL_REGL` en haut de `js/83-modeles.js` (`on` coupe tout). Tests : `tests/t-modeles-glb.js`. Page d'essai : `essais/foule.html`.

### Brancher un modèle (ce qu'un prochain agent appelle)
```js
modele('zombie')                                   // promesse du GLB analysé une seule fois (null si absent : garder les boîtes)
mdlClone('titan', { parent:world, anim:'marche' }) // copie à soi (squelette, mélangeur) : boss, monstre, arme, habitacle
  h.jouer('frappe', { fondu:.2, boucle:false }); h.fini(); h.os('main_d'); h.figer('serre', .6); h.liberer();
mdlInstances('auto', world, 40)                    // décor sans animation : un InstancedMesh par matériau
  const id = h.ajouter(); h.poser(id, x, 0, z, ry, 1); h.teinter(id, 0x884422); h.cacher(id); h.retirer(id);
mdlFoule('zombie', 150, { parent:world, anim:'marche', maillages:['zombie'], habits:true })   // foule animée :
  const id = h.ajouter(); h.poser(id, x, 0, z, ry, 1.15); h.habits(id, chemise, pantalon);
  h.anim(id, 'touche', { fondu:.1, boucle:false, puis:'marche' }); h.anim(id, 'mort', { boucle:false }); h.fini(id); h.retirer(id);
mdlLiberer()                                       // retire et libère tout (aussi fait seul en quittant le maximum)
```
- `maillages` : noms des maillages pris (le zombie a `zombie`, 4 197 triangles, et `zombie_loin`, 794 : sans ce choix, les deux seraient dessinés l'un sur l'autre). Une copie cache les autres ; une foule ne réunit que ceux-là (deux foules pour deux niveaux de détail).
- `habits:true` : chemise et pantalon teints par zombie, d'après le masque du rouge de la texture de rugosité (1 chemise, 0,5 pantalon, 0 peau) ; couleurs données en sRGB comme dans le jeu. Copie : `h.habits(chemise, pantalon)` (matériau à soi, programme partagé) ; foule : `h.habits(id, chemise, pantalon)` (deux attributs d'instance).
- `puis` : animation reprise avec fondu au bout d'une animation sans boucle (touche ou frappe, puis marche). Toutes les animations du GLB sont cuites, donc frappe, touche et mort marchent aussi dans la foule, pour chaque zombie.
- Toutes les fonctions rendent une promesse de poignée, ou `null` si le modèle manque ou si tout a été libéré pendant le chargement.
- `h.objet` est l'objet à placer (déjà ajouté à `parent` si donné). Les animations avancent seules à chaque image (`Jeu.on('image')`, arrêtées pendant la pause) ; `auto:false` pour appeler `h.maj(dt)` soi-même.
- Vie : par défaut une poignée vit tant que `styleRobotMax()` est vrai ; dès que c'est faux (quitter le robot, changer de style), elle est libérée, puis le cache aussi quand il ne reste rien. `garde:null` à la création pour la garder (on la libère alors soi-même), ou `garde:() => ...` pour une autre règle.
- Chemins : tout part du dossier du script (`js/`), donc juste depuis le jeu, `tests/` et `essais/`. `lib/three-gltf.js` et `lib/three-squelette.js` (SkeletonUtils de r128) sont chargés à la demande, jamais par `index.html`.

### Hasard
Three.js tire 4 nombres de `Math.random` pour chaque objet créé. Toute création synchrone du module passe par `mdlCalme` (générateur à part). Pendant l'analyse asynchrone d'un fichier, `Math.random` est prêté (`mdlPretFn`) : seuls les appels dont la pile passe par `three-gltf`, `three-squelette` ou `83-modeles` vont au générateur à part, le jeu tire comme avant. Ce prêt est commun à toutes les analyses de GLB, celles du module comme celles des mains gantées de `js/88-robot-mains-max.js` (`mdlAnalyserGlb`, dossier 147) : un compteur, une chaîne jamais cassée (un prêt fini sous un autre devient un simple relais, retiré dès qu'il revient au sommet), et le prêt dure jusqu'au vrai rappel du chargeur (la minuterie de `MDL_REGL.analyse` ne fait que rejeter la promesse ; `MDL_REGL.analyseMax` rend le prêt si le chargeur ne rappelle jamais). La minuterie ne compte que le temps où la page est libre (dossier 150 : par pas d'une seconde, un pas en retard compte pour 1,5 s), sinon un fil bloqué par de longues images déclarait le modèle cassé ; à `MDL_REGL.analyseMax` (temps réel), le prêt est rendu et la promesse rejetée si le chargeur n'a pas rappelé. Avant, deux prêts à part qui finissaient dans le désordre laissaient `Math.random` détourné pour de bon, et la minuterie de 8 s de `js/88` rendait le vrai pendant que les textures arrivaient encore. La texture d'os de chaque copie est créée tout de suite (Three.js la créerait au premier dessin, en tirant). Test : chargement, 50 copies, instances, foule et premier dessin sans un seul tirage dans le `Math.random` du jeu.

### Lumière et couleurs (chaîne du maximum, `js/87-robot-max.js`)
- Le jeu garde ses couleurs en sRGB et la Haute définition les passe en linéaire juste avant chaque image (`styleHDAvant`). Les couleurs d'un GLB sont déjà linéaires : le module les remet en sRGB une fois au chargement (couleur et émission), sinon elles seraient converties deux fois (trop sombres).
- Les textures de couleur du GLB sont en sRGB (le chargeur les marque) : justes dans la chaîne linéaire du maximum. Hors Haute définition (sortie non linéaire), elles sortiraient un peu sombres : le module vise le maximum.
- Reflets : `envMapIntensity = HD_REGL.env × 1,3`, comme le décor de la rue du maximum ; la lumière HDR vient de `scene.environment`. Ombres projetées et reçues partout (`ombres:false` pour couper) ; la foule a ses matériaux de profondeur (soleil et lampes ; pas encore essayée avec les ombres douces VSM d'Ultra).

### Foule : la voie choisie, poses cuites dans une texture d'os
Au premier `mdlFoule`, chaque animation est jouée une fois sur le modèle source et les matrices de tous ses os sont écrites, 30 images par seconde, dans une texture flottante (une ligne par image, 4 texels par os ; ligne 0 = pose de repos). Chaque zombie ne porte que 3 nombres : où il en est dans son animation, où il en était dans celle d'avant, et le poids du fondu. Le nuanceur (`onBeforeCompile` sur une copie du matériau du GLB) lit les 4 os de chaque sommet et mêle les deux images voisines : mouvement lisse, fondus entre animations. Les maillages rigides d'un modèle suivent leur propre nœud (une « entrée » de plus), animé ou non.

Écartées :
- **Un squelette et un mélangeur par zombie** (`mdlClone` × 150) : un appel de dessin par zombie et par matériau, 150 mélangeurs et 150 textures d'os renvoyées à chaque image.
- **Instances avec texture d'os calculée à chaque image** : il faut toujours 150 mélangeurs sur le processeur (le plus cher), seule la partie dessin baisse.
- **Poses cuites en géométries** (N maillages par animation, la pose la plus proche) : un appel de dessin par pose affichée, pas de fondu, saut d'une pose à l'autre, mémoire N fois le maillage.

Mesures (`essais/foule.html`, 150 mains gantées de 16 000 triangles, Chromium sans carte graphique sur une machine très chargée) :

| | Foule (poses cuites) | Copies à squelette |
|---|---|---|
| Appels de dessin avec l'ombre du soleil (sol compris) | 3 | 301 |
| Appels de dessin sans ombres (sol compris) | 2 | 151 |
| Code d'animation par image : animer 150 | 0,011 ms (`maj`) | 7,3 ms (mélangeurs) + 4,9 ms (squelettes) |
| Code d'animation par image : poser 150 | 0,09 ms | (dans le graphe de scène) |
| Page d'essai, poser + animer, moyenne sur 30 images | 0,44 ms | 13,6 ms |
| `render()` côté processeur, avec ombres | 29 ms | 93 ms |

Avec le vrai zombie (`modeles/zombie.glb`, maillage proche de 4 197 triangles, 19 os, 5 animations, habits teints, échelle 1,15) :

| 150 zombies, ombre du soleil | Foule (poses cuites) | Copies à squelette |
|---|---|---|
| Appels de dessin (sol compris) | 3 | 301 |
| Page d'essai, poser + animer, moyenne sur 30 images | 0,33 ms | 9,7 ms |
| `render()` côté processeur | 16 ms | 70 ms |

Texture des poses du zombie : 80 × 167 texels (20 os, 5 animations à 30 images par seconde), 214 Ko. La fiche `docs/modeles-zombie.md` proposait un mélange (squelettes pour les proches, poses cuites pour les autres) parce que ses poses cuites étaient 12 géométries de la marche seule : ici chaque zombie de la foule a toutes les animations, interpolées entre deux images à 30 par seconde, avec fondus ; le mélange n'est plus nécessaire pour frapper, sursauter et mourir. Il reste utile seulement pour ce que la foule ne sait pas faire : perdre la tête ou un bras, ou suivre un os précis (mains d'un grappin).

Les mesures de `render()` comprennent le dessin par le processeur (pas de carte graphique dans le banc) : seul l'écart compte. Le dessin de 150 × 16 000 triangles est lent sans carte graphique ; un zombie de jeu aura moins de triangles. La texture des poses de la main : 68 × 57 texels (17 os, 2 animations à 30 images par seconde), 62 Ko.

### Limites connues de la foule
- Ombres de contact (SSAO de la Haute définition) : la passe des normales dessine la scène avec un matériau unique (`overrideMaterial`), sans le nuanceur de la foule : la foule y est dans sa pose de repos. Petit défaut d'ombre de contact possible autour des membres qui bougent ; non vu à l'image.
- `frustumCulled` coupé : toutes les instances visibles sont envoyées à la carte, même hors de l'écran (le coût est dans les sommets, pas dans les appels).
- Pas d'accès à un os précis par zombie (arme dans la main, tête qui tombe) : pour ça, une copie `mdlClone`.
- Pas essayé avec les ombres douces VSM d'Ultra (matériau de profondeur fourni, comme Three.js le fait).

### Libération
`mdlLiberer()` : toutes les poignées (copies : squelettes, mélangeurs, matériaux propres ; instances et foules : maillages, géométries, matériaux et attributs d'instance), puis le cache (géométries, matériaux, textures et images, squelettes, texture des poses). Les octets du fichier restent gardés pour ne pas le relire (`mdlLiberer({ tout:true })` les oublie aussi). Test : trois allers-retours, `renderer.info.memory` et le nombre de programmes reviennent au départ.

### Plus tard : les mains de `js/88-robot-mains-max.js`
`hmGlbCharger` et `hmGlbParse` peuvent devenir `mdlClone('main-gantee', { parent:o.mir, brume:false, garde:null })` deux fois ; `hmGlbPoser` garde son calcul de pose sur `h.objet`, `h.figer('serre', duree)` remplace l'action figée, et `h.melangeur.clipAction(h.clip('presse'))` donne l'action mêlée au tir ; `h.liberer()` dans `hmLiberer` remplace la liste des squelettes et textures.
