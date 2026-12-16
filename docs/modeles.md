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

## Zombie
Deuxième pièce, pour le robot au maximum : un vrai corps à la place des bonshommes en boîtes. Toujours à part du jeu : rien dans `index.html` ni dans `js/`.

### Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/zombie.py` | Le script qui bâtit tout, de zéro (forme, maillages, textures, squelette, poids, 5 animations, export) |
| `modeles/zombie.glb` | Le résultat : deux maillages (proche et loin) sur le même squelette, un matériau, 3 images, 5 animations |
| `lib/three-skeleton.js` | SkeletonUtils de Three.js r128 (copie, ne pas modifier) : cloner un modèle avec squelette |
| `essais/zombie.html` | Page autonome : un zombie et ses animations, ou une foule de 60 qui marche, de deux façons, avec les mesures |

### Relancer
```
python outils/blender/zombie.py                          # écrit modeles/zombie.glb (5 min environ)
python outils/blender/zombie.py --apercus /un/dossier     # plus 11 aperçus Cycles (8 min environ)
python outils/blender/zombie.py --voxel 6 --forme /un/dossier   # forme seule en argile, 1 min : pour régler la forme
```
Un seul fil du processeur, sans carte graphique, hasard à graine fixe. Page : `essais/zombie.html`, paramètres `?foule=clones|instances&n=60&poses=12`, `?anim=court`, `?fige=mort:1&angle=60`, `?pres=1` (gros plan du visage), `?loin=1` (maillage loin).

### La méthode (la même que la main, en plus grand)
1. **Forme par champ de distance**, en millimètres, pose en A (bras écartés de 37 degrés : les bras ne se collent pas au corps, ni dans la surface ni dans les poids). Homme maigre de 1,80 m : cage thoracique, ventre creusé, bassin, omoplates et vertèbres qui saillent, clavicules, trapèzes, os des hanches ; bras maigres, coude pointu, mains en moufle avec quatre doigts suggérés un peu crochus et un pouce ; cuisses, rotules, mollets maigres ; tête en crâne (arcades, orbites creuses avec de petits yeux au fond, pommettes, joues creuses, nez rongé, bouche sans lèvres, dents, mâchoire à part, oreilles dont une déchirée, tempe enfoncée), cou à tendons, pomme d'Adam. Côtes qui sortent sous la chemise arrachée (devant, côté gauche), 6 plaies en creux (morsures à l'épaule et au cou, cuisse, tibia, tempe, dos), cheveux clairsemés en plaques.
2. **Vêtements modelés dans le même champ** : chemise qui tombe droit (pas cintrée), plis, col, bas en lanières, manche gauche déchirée à mi-avant-bras, manche droite arrachée, deux trous (côtes, dos) ; pantalon avec plis, jambe gauche longue, jambe droite déchirée au genou, trou à la cuisse ; ceinture et boucle ; chaussures avec semelle. Les bords déchirés ont l'épaisseur du tissu.
3. **Surface en bande étroite** : grille grossière à 12 mm, puis seulement les points près de la surface sur la grille fine de 3 mm (3 millions de points au lieu de 47). Marching cubes : environ 550 000 triangles.
4. **Maillage du jeu** décimé à 4 200 triangles, **maillage loin** décimé de celui-ci à 800 (mêmes UV, même matériau, mêmes poids). Dépliage automatique avec la tête agrandie au dépliage : elle reçoit environ 4 fois plus de pixels par centimètre que le corps.
5. **Textures cuites** du maillage fin vers le maillage du jeu : couleur (avec ombre de cavité), rugosité, normales, 1024. Les zones (peau, chemise, pantalon, chaussures, ceinture, os, chair, dents, yeux, plaies, sang, saleté, cheveux, coins sombres des orbites et de la bouche) sont calculées en numpy sur chaque sommet du maillage fin ; les détails fins (pores, veines, marbrures, trame du tissu, crasse) viennent des nœuds de Cycles.
6. **Masque des vêtements** : canal rouge de la texture de rugosité (1 = chemise, 0,5 = pantalon, 0 = peau, chaussures, ceinture). Le vert est la rugosité, le bleu le métal (0). L'exportateur glTF de Blender refait cette image (il met le rouge à 1) : le script remet la sienne dans le GLB après l'export (JPEG sans sous-échantillonnage des couleurs, pour garder le rouge propre). Les tissus sont cuits en tons neutres clairs : le jeu les multiplie par la teinte qu'il veut.
7. **Squelette de 19 os** : bassin (racine), colonne, torse, cou, tête, mâchoire ; épaule, bras, avant-bras, main ; cuisse, tibia, pied (de chaque côté). **Poids** calculés comme pour la main : chaque sommet sait de quelle région du corps il est le plus près (tronc, cou, tête, mâchoire, chaque bras, chaque jambe), puis sa position le long du membre ; passage d'un os à l'autre sur 5 à 7 cm autour des jointures ; 3 passes de lissage, 4 os au plus.
8. **Animations calculées** (cinématique en numpy, vérifiée contre Blender : écart 0,000 mm), les pieds posés au sol à chaque image : « marche » (1,67 s en boucle : buste penché et tordu, tête de travers, bras tendus devant à deux hauteurs, mâchoire qui bat, jambe droite qui traîne pied tourné), « court » (0,67 s en boucle), « frappe » (1,0 s : bras levés puis abattus), « touche » (0,5 s : sursaut en arrière), « mort » (1,5 s : genoux qui lâchent, chute sur le dos, rebond, tête qui roule). Racine immobile : le jeu déplace l'objet.
