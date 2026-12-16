# Zombie fait par script (essai)
Deuxième pièce après la main gantée (`docs/modeles.md`, même méthode), pour le robot au maximum : un vrai corps à la place des bonshommes en boîtes. Toujours à part du jeu : rien dans `index.html` ni dans `js/`.

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/zombie.py` | Le script qui bâtit tout, de zéro (forme, maillages, textures, squelette, poids, 5 animations, export) |
| `modeles/zombie.glb` | Le résultat : deux maillages (proche et loin) sur le même squelette, un matériau, 3 images, 5 animations |
| `lib/three-squelette.js` | SkeletonUtils de Three.js r128 (copie, ne pas modifier) : cloner un modèle avec squelette |
| `essais/zombie.html` | Page autonome : un zombie et ses animations, ou une foule de 60 qui marche, de deux façons, avec les mesures |

## Relancer
```
python outils/blender/zombie.py                          # écrit modeles/zombie.glb (5 min environ)
python outils/blender/zombie.py --apercus /un/dossier     # plus 11 aperçus Cycles (8 min environ)
python outils/blender/zombie.py --voxel 6 --forme /un/dossier   # forme seule en argile, 1 min : pour régler la forme
```
Un seul fil du processeur, sans carte graphique, hasard à graine fixe. Page : `essais/zombie.html`, paramètres `?foule=clones|instances&n=60&poses=12`, `?anim=court`, `?fige=mort:1&angle=60`, `?pres=1` (gros plan du visage), `?loin=1` (maillage loin).

## La méthode (la même que la main, en plus grand)
1. **Forme par champ de distance**, en millimètres, pose en A (bras écartés de 37 degrés : les bras ne se collent pas au corps, ni dans la surface ni dans les poids). Homme maigre de 1,80 m : cage thoracique, ventre creusé, bassin, omoplates et vertèbres qui saillent, clavicules, trapèzes, os des hanches ; bras maigres, coude pointu, mains en moufle avec quatre doigts suggérés un peu crochus et un pouce ; cuisses, rotules, mollets maigres ; tête en crâne (arcades, orbites creuses avec de petits yeux au fond, pommettes, joues creuses, nez rongé, bouche sans lèvres, dents, mâchoire à part, oreilles dont une déchirée, tempe enfoncée), cou à tendons, pomme d'Adam. Côtes qui sortent sous la chemise arrachée (devant, côté gauche), 6 plaies en creux (morsures à l'épaule et au cou, cuisse, tibia, tempe, dos), cheveux clairsemés en plaques.
2. **Vêtements modelés dans le même champ** : chemise qui tombe droit (pas cintrée), plis, col, bas en lanières, manche gauche déchirée à mi-avant-bras, manche droite arrachée, deux trous (côtes, dos) ; pantalon avec plis, jambe gauche longue, jambe droite déchirée au genou, trou à la cuisse ; ceinture et boucle ; chaussures avec semelle. Les bords déchirés ont l'épaisseur du tissu.
3. **Surface en bande étroite** : grille grossière à 12 mm, puis seulement les points près de la surface sur la grille fine de 3 mm (3 millions de points au lieu de 47). Marching cubes : environ 550 000 triangles.
4. **Maillage du jeu** décimé à 4 200 triangles, **maillage loin** décimé de celui-ci à 800 (mêmes UV, même matériau, mêmes poids). Dépliage automatique avec la tête agrandie au dépliage : elle reçoit environ 4 fois plus de pixels par centimètre que le corps.
5. **Textures cuites** du maillage fin vers le maillage du jeu : couleur (avec ombre de cavité), rugosité, normales, 1024. Les zones (peau, chemise, pantalon, chaussures, ceinture, os, chair, dents, yeux, plaies, sang, saleté, cheveux, coins sombres des orbites et de la bouche) sont calculées en numpy sur chaque sommet du maillage fin ; les détails fins (pores, veines, marbrures, trame du tissu, crasse) viennent des nœuds de Cycles.
6. **Masque des vêtements** : canal rouge de la texture de rugosité (1 = chemise, 0,5 = pantalon, 0 = peau, chaussures, ceinture). Le vert est la rugosité, le bleu le métal (0). L'exportateur glTF de Blender refait cette image (il met le rouge à 1) : le script remet la sienne dans le GLB après l'export (JPEG sans sous-échantillonnage des couleurs, pour garder le rouge propre). Les tissus sont cuits en tons neutres clairs : le jeu les multiplie par la teinte qu'il veut.
7. **Squelette de 19 os** : bassin (racine), colonne, torse, cou, tête, mâchoire ; épaule, bras, avant-bras, main ; cuisse, tibia, pied (de chaque côté). **Poids** calculés comme pour la main : chaque sommet sait de quelle région du corps il est le plus près (tronc, cou, tête, mâchoire, chaque bras, chaque jambe), puis sa position le long du membre ; passage d'un os à l'autre sur 5 à 7 cm autour des jointures ; 3 passes de lissage, 4 os au plus.
8. **Animations calculées** (cinématique en numpy, vérifiée contre Blender : écart 0,000 mm), les pieds posés au sol à chaque image : « marche » (1,67 s en boucle : buste penché et tordu, tête de travers, bras tendus devant à deux hauteurs, mâchoire qui bat, jambe droite qui traîne pied tourné), « court » (0,67 s en boucle), « frappe » (1,0 s : bras levés puis abattus), « touche » (0,5 s : sursaut en arrière), « mort » (1,5 s : genoux qui lâchent, chute sur le dos, rebond, tête qui roule). Racine immobile : le jeu déplace l'objet.
