# Ciels HDR rendus par Blender

Cinq panoramas de ciel faits par script, sans aucune image extérieure, pour le robot au maximum (`styleRobotMax()`).
Pas encore branchés dans le jeu : rien dans `index.html` ni dans `js/`.

| Fichier | Rôle |
|---------|------|
| `outils/blender/ciels.py` | Script : scène Cycles, réglages des cinq ciels, calibrage, écriture des EXR et des aperçus |
| `outils/blender/ciel.osl` | Nuanceur OSL du fond du monde : astre, nuages en volume, couche haute, étoiles, brume, ville |
| `hdri/ciel-<nom>.exr` | Fond, 2048 x 1024 |
| `hdri/ciel-<nom>-512.exr` | Lumière d'ambiance, 512 x 256 (même taille que les images de Poly Haven déjà lues par `js/58`) |
| `essais/ciels.html` | Page d'essai : sphère chromée, sphère mate, cube et sol éclairés seulement par l'image |

Noms : `coucher`, `nuit`, `orage`, `automne`, `aube`.

## Lancer

```
<python avec bpy> outils/blender/ciels.py                         # les cinq, rendu final (2048 x 1024, 8 échantillons)
<python avec bpy> outils/blender/ciels.py --ciel orage --apercu --apercus DOSSIER   # réglage : 512 x 256, 4 échantillons, JPG seulement
<python avec bpy> outils/blender/ciels.py --apercu --larg 1024 --ciel coucher --apercus DOSSIER
```

Options : `--larg` (largeur), `--ech` (échantillons), `--fils` (1 par défaut), `--apercus` (JPG tonemappés en ACES),
`--sans-astre` (lumière 512 sans le disque de l'astre).
Le bpy en module n'a pas `oslquery` : le script compile lui-même `ciel.osl` (`_cycles.osl_compile`), pose le code
compilé dans le nœud et crée les prises à la main (liste `PARAMS`, valeurs par défaut lues dans le `.osl`).

## Méthode

- **Ciel physique** : texture Sky de Blender, modèle « Multiple Scattering » (Blender 5), sans disque solaire. Elle est
  lue avec la direction ramenée au-dessus de l'horizon ; sous l'horizon, le nuanceur dessine le sol.
- **Nuanceur OSL** (fond du monde, une caméra panoramique équirectangulaire, Cycles sur processeur) :
  - soleil ou lune dessiné à part (disque assombri au bord, auréole), pour contrôler sa vraie force ;
  - nuages en **volume** dans une couche sphérique (la Terre est ronde, les nuages rejoignent l'horizon) : marche de
    rayon de 32 à 56 pas, ombre vers l'astre en 6 pas, diffusion multiple approchée (trois octaves), lumière qui traverse
    le nuage en se diffusant (bases éclairées), occlusion du ciel par la densité juste au-dessus, effet « poudre » ;
    deux formes : cumulus (base plate, dômes bosselés) et couche (plafond épais) ; érosion des bords par du bruit en bosses ;
    les nuages lointains s'effacent dans l'air ;
  - couche haute mince (cirrus, altostratus) en une seule surface ;
  - trouée dans le plafond, rayons de lumière sous la trouée, rideaux de pluie au loin (orage) ;
  - étoiles (trois grilles, magnitudes et couleurs tirées), voie lactée avec bande sombre, lune gibbeuse avec mers ;
  - brume d'horizon, voile laiteux, lueur orange de ville ;
  - **ville au loin** : trois rangées de silhouettes (tours en gradins, antennes, feu rouge au sommet la nuit, fenêtres
    allumées tirées au hasard), plus brumeuses à mesure qu'elles s'éloignent ; le quartier s'abaisse devant le soleil bas.
- **Calibrage** (dans `faire()`) :
  1. un petit rendu du ciel clair seul (sans nuages, sans astre) donne l'éclairement du ciel E ; l'astre reçoit
     `ratio x E` (éclairement sur une surface face à lui) ; l'ambiance des nuages, la brume et la pluie sont réglées en
     relatif à E / pi ;
  2. un petit rendu complet mesure l'éclairement réel (nuages et astre compris) : le sol et les façades en tirent leur
     couleur (albédo x E / pi) ;
  3. après le rendu final, tout est multiplié pour que le **ciel du haut, astre retiré, ait la clarté moyenne visée**
     (`lum`), proche des images de Poly Haven déjà dans `hdri/` (environ 1 de jour, 0,1 de nuit). L'astre garde sa part.
  4. Écriture en EXR demi-flottant (16 bits, compression DWAB, RGB), comme les images de Poly Haven. Un pixel au-dessus
     de 60 000 (le plafond du 16 bits est 65 504) voit son surplus étalé sur ses voisins : l'énergie du soleil est gardée.
     La version 512 est une moyenne par angle solide de la 2048 (énergie gardée), puis plafonnée de la même façon.
- **Repère** : la colonne u de l'image (0 à gauche) regarde vers la direction Three.js `(x, z) = (-cos 2πu, -sin 2πu)`
  (convention `equirectUv` de r128, la même que `PMREMGenerator.fromEquirectangular` et un fond en
  `EquirectangularReflectionMapping`). Le soleil du jeu (`js/03-scene.js`, position (-30, 25, -120)) tombe à u = 0,21 :
  les quatre ciels de jour ont leur soleil dans cette colonne.

## Les cinq ciels

Directions de l'astre en Three.js (vecteur unitaire, à multiplier par environ 126 pour une position comme celle du jeu) :

| Ciel | Astre | Élévation | Direction Three.js | Clarté visée du haut | Part de l'astre dans l'éclairement du sol |
|------|-------|-----------|--------------------|----------------------|-------------------------------------------|
| coucher | soleil, u 0,21 | 1 degré (nuages éclairés comme à -1,2 degré : par-dessous) | (-0,249 ; 0,017 ; -0,968) | 0,55 | ≈ 2 % (soleil rasant ; 3 x E sur une face tournée vers lui) |
| nuit | lune, u 0,62 | 32 degrés | (0,618 ; 0,530 ; 0,580) | 0,12 | ≈ 12 % |
| orage | soleil dans la trouée, u 0,21 | 26 degrés | (-0,224 ; 0,438 ; -0,871) | 0,32 | ≈ 40 % (seulement par la trouée) |
| automne | soleil, u 0,21 | 38 degrés | (-0,196 ; 0,616 ; -0,763) | 1,0 | ≈ 40 % |
| aube | soleil, u 0,21 | 3 degrés | (-0,248 ; 0,052 ; -0,967) | 0,6 | ≈ 2 % (voilé par la brume) |

Rendu final (2048 x 1024, 8 échantillons, un seul fil, machine très chargée) : 35 min 46 s pour les cinq
(coucher 639 s, orage 533 s, automne 364 s, aube 52 s, nuit environ 9 min). Poids : coucher 1290 + 137 ko,
nuit 1000 + 115 ko, orage 420 + 38 ko, automne 889 + 97 ko, aube 371 + 47 ko : **4,4 Mo en tout**. La page d'essai
charge les cinq sans erreur (captures `page-<nom>.png`).

## Jugement honnête

- **Automne** : le meilleur. Champ de cumulus à l'horizon crédible (bases plates, dômes, ombres propres, recul dans
  l'air), ciel bleu profond, soleil dans une éclaircie. Faiblesse : les nuages juste au-dessus de la tête sont de grandes
  plaques grises un peu lisses (le haut de l'image équirectangulaire les étire en plus).
- **Coucher** : couleurs justes (or près du soleil, saumon puis rouge en s'éloignant, haut bleu profond, ville en ombres
  chinoises avec quelques fenêtres), nuages éclairés par-dessous. Faiblesse : les altocumulus restent un peu « en
  boules » à bords nets, et le soleil est presque caché par la ville et la brume (c'est voulu pour le drame, mais il éclaire
  peu le sol).
- **Aube brumeuse** : douce et juste (bande de brume, ville noyée, voile laiteux, cirrus roses). Peu de nuages bas exprès :
  les essais de stratus bas donnaient des lames à bords nets.
- **Orage** : plafond gris en volume avec du relief, trouée lumineuse où l'on voit le soleil et le bleu, bords de nuages
  éclairés, horizon plus clair sous le plafond. Faiblesses : il fait plus « gros temps couvert » qu'« orage noir », le
  grain de la marche de rayon reste visible dans la zone éclairée, et les rayons de lumière sous la trouée sont à peine
  visibles. Pas d'éclair (le jeu le dessine déjà, `js/81-ciel.js` et `js/22-ambiance.js`).
- **Nuit** : ciel étoilé, voie lactée discrète, lune, lueur orange de la ville et fenêtres. Faiblesse : les quelques nuages
  éclairés par la lune sont des taches grises sans grand intérêt.
- Ce ne sont pas des photos : sans comparaison côte à côte avec une vraie image de Poly Haven, ça passe pour un fond de
  jeu ; de près, le bruit de Perlin se reconnaît.

## Brancher dans le jeu (pas fait)

Aujourd'hui `js/58-graphismes-hd.js` charge une image par **ville** (`HD_CIEL`), la teinte par la couleur du ciel de la ville
(`HD_REGL.teinte`), la filtre (PMREM) et s'en sert **seulement comme lumière d'ambiance et reflets**
(`scene.environment`, `vmScene.environment` dans `js/87`). Le fond reste la sphère de 300 m peinte de `js/03-scene.js`
et `js/36-rendu.js` (et le dôme de `js/81-ciel.js`, absent en Haute définition).

**Choix du ciel selon la météo** (`AMB.weather`, `js/22-ambiance.js`), seulement quand `styleRobotMax()` est vrai :

| Météo | Ciel |
|-------|------|
| soleil, clair, canicule, vent | automne |
| coucher | coucher |
| aube, brouillard, poussiere, cendres, neige | aube |
| nuitClaire, nuit | nuit (pour « Nuit noire », lune et étoiles plus faibles : un 6e rendu ou baisser la lumière) |
| orage, pluie, grele, tornade | orage |

Ce qu'il faudrait changer, sans toucher à la logique :

1. **`js/58`, `styleHDEnv()`** : quand `styleRobotMax()` est vrai, prendre `'ciel-' + CIEL_METEO[AMB.weather] + '-512'` au
   lieu de `HD_CIEL[L.id]`, et mettre la météo dans la clé (`HD.envCle = nom + ':' + L.id + ':' + AMB.weather`) pour que le
   changement de météo refasse la lumière. Ne pas teinter ces ciels (ils ont déjà leur couleur) : `k = 0` pour eux.
   Appeler `styleHDEnv()` quand la météo change (un `Jeu.on` sur le changement de rue du robot suffit : `js/39-robot.js`
   ligne 259 choisit la météo au début de chaque rue).
2. **Fond, dans `js/87`** : charger aussi `ciel-<nom>.exr` (2048), le poser en `scene.background` avec
   `mapping = THREE.EquirectangularReflectionMapping` (r128 le convertit en cube une fois) et cacher la sphère peinte
   (`world.children` : la sphère `BackSide` de `js/03`) pendant le robot au maximum ; la remettre en sortant. Pièges :
   - la passe de brume de `js/87` traite le « ciel » (profondeur au loin) avec `cielK` et `cielSat` (`RMX_REGL.jour`) : ces
     corrections visaient le ciel peint qui brûlait ; sur un vrai HDR il faut `cielK = 1` et `cielSat = 1`, sinon le ciel est
     délavé ou sursaturé ;
   - le soleil du fond vaut des dizaines de milliers : l'éclat (`HD.bloom`) va faire une grosse tache ; baisser la force de
     l'éclat sur le ciel ou plafonner le fond (par exemple multiplier le fond par un facteur et plafonner à 50) ;
   - le brouillard de la scène ne touche pas `scene.background` : l'horizon du fond peut trancher avec la rue
     embrumée ; la passe de brume de `js/87` (qui lit la profondeur) adoucit déjà la jonction ;
   - mémoire : une 2048 x 1024 en demi-flottant devient un cube de 512 de côté, environ 12 Mo de carte graphique
     (ordinateur seulement, comme le robot au maximum).
3. **Double soleil** : ces images contiennent le vrai soleil (ou la lune) avec sa vraie force, alors que le jeu a déjà son
   `DirectionalLight` (ombres). Avec l'ambiance HDR à `HD_REGL.env = 0,55` et le soleil du jeu inchangé, les objets
   recevraient le soleil deux fois. Deux voies : (a) garder le `DirectionalLight` pour les ombres et baisser sa force de la
   part de l'astre (tableau ci-dessus), ou (b) retirer le disque de l'image de lumière : relancer le script avec `--sans-astre`
   (la 512 est alors écrite sans le disque, remplacé par le ciel qui l'entoure ; le fond 2048 le garde). La voie (b) est la
   plus sûre pour commencer.
4. **Direction du soleil** : le `DirectionalLight` du jeu est toujours à (-30, 25, -120) (11,5 degrés). Pour que les ombres
   suivent le ciel, poser `sun.userData.pos0` selon le tableau (même colonne, autre élévation) quand le ciel est choisi ;
   `styleSoleilPlacer` (`js/57`) s'en sert déjà. La lune de la nuit est ailleurs (u 0,62) : la nuit, le jeu éclaire surtout
   par les lampadaires (`HD.nuit`), on peut laisser le soleil où il est.
5. **Teinte des villes** : le jeu teinte la lumière par ville (`L.hemi`). Avec ces ciels par météo, la ville ne change plus
   la lumière ; si on veut garder un peu de la ville, `HD_REGL.teinte` à 0,2 environ pour eux.

## Limites franches

- Le bruit est du Perlin d'OSL : pas de bruit de Worley, donc les cumulus n'ont pas les choux-fleurs très nets des
  ciels de film.
- Le grain de la marche de rayon (décalage par direction) reste visible par endroits, surtout dans l'orage ; plus
  d'échantillons ou de pas le réduisent, au prix du temps.
- Les couleurs sont réglées à l'œil sur des aperçus tonemappés en ACES ; pas vérifié dans le jeu lui-même.
- Le bas de l'image (sol) est un aplat sombre voilé au loin : il sert à la lumière qui remonte, pas à être regardé.
