# Zombie fait par script (essai)
Deuxième pièce après la main gantée (`docs/modeles.md`, même méthode), pour le robot au maximum : un vrai corps à la place des bonshommes en boîtes. Branché dans le jeu au dossier 150 (robot au maximum seulement) : `js/89-robot-max-foule.js`, voir plus bas et `docs/robot.md`.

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

## Chiffres
- Maillage du jeu : 4 197 triangles ; maillage loin : 794 triangles. 19 os, 4 os au plus par sommet.
- GLB : 1,32 Mo (3 images JPEG 1024 : couleur 0,24 Mo, normales 0,24 Mo, rugosité et masque 0,40 Mo).
- Animations : marche 1,67 s (le pied au sol recule de 1,34 m par cycle : 0,80 m/s à vitesse 1), court 0,67 s (3,0 m/s à vitesse 1), frappe 1,0 s, touche 0,5 s, mort 1,5 s.
- Script : environ 5 min sans aperçus, 7 min 30 à 10 min avec les 11 aperçus selon la charge (un seul fil). La cuisson de l'ombre de cavité est le plus long (près de 2 min).
- Foule de 60 dans la page d'essai (Chromium en rendu logiciel SwiftShader, 4 processeurs partagés avec d'autres agents ; le rendu sur une vraie carte sera bien plus rapide, mais le temps du code JavaScript est comparable) :

| Façon | Appels de dessin | Animation et matrices | Rendu (temps processeur) | Total du code par image |
|-------|------------------|-----------------------|--------------------------|-------------------------|
| (a) clones avec squelette (`SkeletonUtils.clone`, un `AnimationMixer` chacun) | 61 (un par zombie, plus le sol) | 2,1 ms (3,5 ms) | 2,6 ms (16,7 ms) | 4,7 ms (20,2 ms) |
| (b) instances de 12 poses cuites de la marche (`InstancedMesh`, proche et loin) | 25 au plus (12 poses × 2 niveaux, plus le sol), quel que soit le nombre | 0,3 ms (0,2 ms) | 1,2 ms (7,6 ms) | 1,5 ms (7,8 ms) |

Deux séries : machine peu chargée, et entre parenthèses machine très chargée par d'autres agents. Les valeurs absolues bougent beaucoup, le rapport reste : (b) coûte 3 fois moins de temps processeur au total et 10 à 20 fois moins pour l'animation.

Le coût de (a) grandit avec le nombre de zombies (150 : environ 150 appels, 300 avec les ombres, et environ 12 ms de code au même rythme) ; celui de (b) ne grandit presque pas. Mais (b) a ses limites : 12 poses par cycle donnent environ 7 poses par seconde, ça saccade de près ; tous ont la même marche (seule la phase change) ; frapper, sursauter, mourir ou perdre la tête demanderaient d'autres poses cuites.

## Ce qui marche
- Silhouette lisible de loin : maigre, voûté, bras tendus à deux hauteurs, tête de travers, chemise en lambeaux qui pend, une jambe de pantalon déchirée, une jambe qui traîne.
- De près : crâne marqué, orbites noires avec de petits yeux ternes au fond, dents séparées sans lèvres, nez rongé, côtes qui sortent, plaies et sang qui coule de la bouche et des morsures, cheveux en plaques, peau gris vert marbrée.
- Les poids tiennent dans les poses extrêmes regardées : genou plié à 100 degrés (court), bras levés au-dessus de la tête (frappe), torsion du buste, chute sur le dos.
- Teinte des vêtements par zombie dans Three.js : la chemise et le pantalon changent de couleur, la peau, le sang et les chaussures ne bougent pas (capture `page-foule-*.png`).

## Les limites franches
- **Pas au niveau d'un modèle d'artiste.** C'est un bon zombie de jeu indépendant vu à quelques mètres ; le visage en gros plan reste un peu caricatural (bouche large, yeux trop ronds), les mains sont des moufles, les tissus n'ont pas de vrais plis qui bougent, les UV automatiques gaspillent de la place (beaucoup de petits îlots de peau).
- **Les épaules** : la jonction manche et épaule se voit (petit bourrelet) quand le bras est tendu devant.
- **Un seul zombie** : tous ont le même corps et le même visage ; la variété vient seulement de la teinte des vêtements. Pour plus de variété : une deuxième forme (même script, autres mesures et autres déchirures), ou des détails à allumer par zombie (casquette, sac).
- **Les animations sont calculées, pas captées** : lisibles et assez inquiétantes, mais raides par endroits (les pieds glissent un peu si la vitesse du jeu ne colle pas au pas).
- **Aperçus** : la lumière de Blender (AgX) éclaircit la peau ; dans la page (ACES) elle est plus foncée. Juger sur la page.

## Branché (dossier 150)
Fait dans `js/89-robot-max-foule.js` (réglages `ZF_REGL`), avec la foule du module (`mdlFoule`, poses cuites dans une texture d'os) plutôt que le mélange clones et poses proposé plus bas : chaque zombie a toutes les animations, interpolées, avec fondus. Marcheur, coureur (`zombie-coureur.glb`) et costaud (`zombie-costaud.glb`) ; le gonflé garde ses boîtes (points faibles du jeu). Ce qui a été retenu de la voie ci-dessous : échelle (hauteur posée 2,07 m × l'échelle du zombie, soit 1,15 pour ce modèle de 1,80 m ; la tête bat entre 1,47 et 1,56 m au pas avant l'échelle, elle reste dans la boîte de tête du jeu), lecture de la marche à vitesse ÷ (0,80 × échelle), frappe, touche, mort accélérée, teinte depuis la tenue du jeu. Ce qui a changé : l'ancien dessin n'est pas caché par `z.g.visible` (lu aussi par les yeux qui luisent de js/89-robot-max-fx2) mais en aplatissant ses copies dans les lots d'instances après `zInstSync`, comme js/86. Pas fait : la tête emportée (la foule ne sait pas cacher un os). Au cell (niveau léger) : maillage `zombie_loin`, 40 au plus, sans ombre.

Costaud et gonflé : le costaud commité (premier tour, sans les deux corrections écrites dans le script) a été regardé sur `essais/zombies-types.html` et dans le jeu : les manches courtes qui couvrent le haut des bras se lisent comme une chemise sans défaut gênant, il est branché ; le gonflé a encore le ventre en boule parfaite et ses pustules ne sont pas les points faibles du jeu : pas branché.

## Brancher dans le jeu (la voie proposée avant le dossier 150)
Ce qui suit était la voie que je croyais réaliste, après lecture de `js/07-zombies.js`, `js/27-perf.js`, `js/39-robot.js` et `js/90-branchements.js`. Un autre dossier bâtit le module de dessin des foules (`js/83-modeles.js`).

**Principe : seul le dessin change.** Les zombies restent ceux du jeu (`z.g`, `z.meshes`, la boîte de tir `z.proxy`, `ZBOX`) : on cache leurs boîtes et on dessine le modèle à la même place.
1. **Cacher les boîtes sans toucher au jeu** : `zInstSync` (07) saute un zombie dont `z.g.visible` est faux, et rien d'autre dans le jeu ne lit `z.g.visible` des zombies (vérifié par recherche) ; les tirs passent par `zProxyRaycast`, qui ne regarde pas la visibilité. Donc, pour les zombies ordinaires (`walker`, et plus tard `runner`, `brute`), mettre `z.g.visible = false` dans un écouteur `Jeu.on('image')` (il passe après `zInstSync`, donc une image de boîtes à l'apparition, ou rappeler `zInstSync()` une fois), et tout remettre en sortant du robot au maximum.
2. **Dessiner** au même endroit : position `z.g.position`, rotation `z.g.rotation.y` (le robot les retourne de 180 degrés quand ils sont passés derrière, `js/39-robot.js`), échelle `1,15 × z.g.scale` (le modèle mesure 1,80 m ; la boîte de tête du jeu monte à 2,11 m × l'échelle : à 1,15 la tête du modèle tombe dans la boîte de tête et `aimY` reste juste).
3. **Choisir l'animation d'après l'état du jeu** : `z.st === 'walk'` → marche (court pour `runner` ou si `z.speed` dépasse 2,2), vitesse de lecture `z.speed / (0,80 × échelle)` pour que les pieds ne glissent pas ; `z.st === 'attack'` → frappe en boucle ; `z.flashT > 0` → touche par-dessus, une fois ; `z.dead` → mort, accélérée pour finir avant que le jeu retire le corps (`disposeZombie` à `2,8 × crowd` s, soit 0,84 s dans une grosse foule : vitesse de lecture environ 2) ; `z.headGone` → échelle 0 sur les os `tete` et `machoire` (façon a seulement).
4. **Teinte** : couleurs de `z.mats` (chemise, pantalon) et la nuance de `zTeinte(z.uid)` vers les deux couleurs du masque (voir la fonction `teindre` dans `essais/zombie.html` : 6 lignes dans le nuanceur).
5. **Quelle façon** : pour jusqu'à 150 zombies sur un ordi de jeu, un mélange : (a) des clones avec squelette pour les 20 à 30 plus proches (ce sont eux qui frappent, sursautent, meurent et perdent la tête, et c'est de près que la saccade se verrait), (b) des poses cuites en instances pour tous les autres, avec le maillage loin au-delà de 22 m. Une réserve fixe de clones créée au chargement (jamais de `clone` en partie). Plus tard, la vraie solution d'une foule : une texture d'animation (toutes les poses de toutes les animations dans une texture, interpolées dans le nuanceur) : un appel de dessin par niveau, fluide, chaque zombie à sa propre image de sa propre animation.

**Les pièges**
- Couleurs : les textures sont faites pour une sortie sRGB et ACES (la chaîne du robot au maximum, `js/87`) ; en style Actuel, sortie linéaire, elles seraient délavées. Ne brancher que là.
- Ombres : avec `castShadow`, chaque clone est dessiné une deuxième fois dans la carte d'ombre 4096 du robot au maximum. Les instances aussi, mais une fois par lot.
- `frustumCulled` : la sphère d'un maillage avec squelette vient de la pose au repos ; la mort recule le corps de 60 cm. Mettre `frustumCulled = false` ou grossir la sphère.
- Chargement : le GLB (1,3 Mo), `lib/three-gltf.js` et `lib/three-squelette.js` se chargent au besoin, comme `lib/three-hd.js` ; d'ici là les boîtes restent. Pour le jeu hors ligne, ajouter le GLB à la liste de `sw.js`.
- `js/89-robot-max-fx2.js` change le matériau des lots d'instances des zombies ; les zombies cachés n'y sont plus, rien à faire, mais les autres types (sauteur, volant, cracheur, monstres) restent en boîtes à côté de vrais corps : le contraste se verra.
- Matériau par clone pour la teinte : les programmes restent partagés (`customProgramCacheKey`), mais pas de nouveau matériau par apparition : un par clone de la réserve.
- La pose de la mort du jeu (`z.body.rotation.x`) ne sert plus au dessin : ne pas la recopier sur le modèle.
