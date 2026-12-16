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
