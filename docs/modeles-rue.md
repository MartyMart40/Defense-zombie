# Modèles de la rue : autos abandonnées (essai)

Suite de `docs/modeles.md` (main gantée), même idée : Blender piloté seulement par script, sans interface ni modèle téléchargé. Ici des objets durs : une berline abandonnée, sa variante brûlée et une petite camionnette. Rien n'est branché dans le jeu ni dans `index.html`.

## Fichiers
| Fichier | Quoi |
|---------|------|
| `outils/blender/auto.py` | Le script qui bâtit les trois véhicules, de zéro |
| `modeles/auto.glb` | Berline abandonnée : nœuds `auto` (proche) et `auto_loin` (niveau éloigné) |
| `modeles/auto-brulee.glb` | Même forme, brûlée : tôle noircie et tordue, sans vitres, sur les jantes |
| `modeles/camionnette.glb` | Petite camionnette à cabine simple et benne ouverte, mêmes nœuds |
| `essais/rue.html` | Page autonome : 20 véhicules sur un sol mouillé, soir ou nuit, appels de dessin affichés |

## Relancer
Même Python que la main (bpy 5.3, numpy). Un seul fil de calcul.
```
python outils/blender/auto.py                      # modeles/auto.glb
python outils/blender/auto.py --brulee             # modeles/auto-brulee.glb
python outils/blender/auto.py --camionnette        # modeles/camionnette.glb
python outils/blender/auto.py --apercus /un/dossier   # plus des aperçus Cycles 640 x 480 (VUES=avant,arriere,... pour en choisir)
python outils/blender/auto.py --forme --apercus D     # sans cuisson : aperçus avec le matériau procédural, pour régler la forme vite
```
Page : servir le dépôt et ouvrir `essais/rue.html`. Paramètres : `?angle=30` (vue fixe), `?nuit`, `?gros` (caméra proche), `?masque` (montre en blanc où la peinture prend la teinte).

## La méthode
1. **Carrosserie « en sections ».** Pour chaque station le long de l'auto (52 stations, plus serrées aux bouts), le script calcule une coupe transversale de 22 points par côté : dessous, flanc rentré en bas avec une ligne de caisse, rebord sous les vitres, bande des vitres qui penche vers l'intérieur, arrondi du toit, toit bombé. Les hauteurs viennent de trois profils lissés (dessus, ligne de ceinture, dessous) ; la largeur suit un coin arrondi en superellipse vers les bouts, si bien que la caisse se ferme seule à l'avant et à l'arrière. Les points clés (bas et haut du pare-brise, montant central, lunette) tombent exactement sur des stations : les vitres et les montants sont des rangées de faces, sans dents de scie.
2. **Zones.** Chaque face sait sa station et sa rangée : pare-brise, lunette et vitres de côté passent au matériau `vitres`, le montant central et le joint autour des vitres au noir.
3. **Dégâts dans la forme.** Bosses gaussiennes (coin avant enfoncé, portière, toit écrasé, coffre, arrière) ; passages de roue par booléens (solveur exact) avec un fond noir ; portière avant gauche découpée dans la caisse, épaissie (panneau intérieur), ouverte de 27 degrés sur sa charnière, et le bord du trou replié vers l'intérieur (cadre de porte) ; vitre arrière droite absente ; pneu arrière droit à plat (bas écrasé, flancs gonflés) et caisse qui penche un peu de ce côté.
4. **Détails conformés.** Phares, feux, calandre et plaques sont des petites grilles posées sur la carrosserie par lancer de rayons, avec un rebord qui rentre dans la tôle. Pare-chocs : profil balayé le long du contour de la caisse (rayons en éventail). Rétroviseurs, poignées, essieux, échappement : boîtes biseautées. Roues : pneu et jante par révolution d'un profil. Habitacle : copie rétrécie et retournée de la caisse, sièges, banquette, tableau de bord, volant (on le voit par les vitres et la portière).
5. **Textures procédurales, puis cuites.** Les motifs suivent la position d'origine de chaque sommet (gardée avant d'ouvrir la portière, donc les motifs ne glissent pas). Carrosserie : peinture farinée au soleil, joints des panneaux en creux, rouille par le bas, autour des roues et le long des joints (avec auréole brune et piqûres), éclats de peinture (apprêt, métal nu), poussière sur le dessus, coulures sous les vitres, boue en bas. Pièces : pneus à blocs, jantes à 5 ouvertures et écrous, calandre à lattes, plaque à « caractères » en blocs (aucun texte réel), tissu taché, chrome piqué. Vitres : saleté, trois impacts en étoile avec fêlures. Phares : deux réflecteurs ronds sous une glace jaunie (un phare fêlé) ; feux rouges à côtes, clignotant orange, recul blanc. Cycles cuit couleur, rugosité, métal, alpha, normales et occlusion (multipliée dans la couleur).
6. **Brûlée** (`--brulee`) : même script, tôle gondolée par un bruit et toit affaissé, deux bosses de plus, plus de vitres, pneus fondus (la caisse descend de 10 cm sur les jantes), suie, cendre sur le dessus, tôle rouillée par la chaleur, restes de peinture en bas.
7. **Camionnette** (`--camionnette`) : mêmes fonctions, autres profils (capot plus haut, cabine courte, dos de cabine presque vertical avec sa lunette) ; le dessus de la benne est retiré, le bord replié et un caisson retourné fait le fond et les parois ; une seule portière par côté, pas de banquette arrière, roues un peu plus grandes, pare-chocs plus hauts.
8. **Niveau éloigné** : copie sans l'intérieur ni les petites pièces, décimée à 1 500 triangles, mêmes matériaux et mêmes textures.

## Ce que le jeu reçoit
- Repère : origine au sol au centre, avant vers +Z (comme les autos de `js/03-scene.js`), mètres.
- Dimensions hors tout : 4,30 m de long (comme le jeu), 1,86 m de large (2,06 m avec les rétroviseurs ; le jeu : 2,0 m), 1,45 m de haut pour la berline, 1,61 m pour la camionnette (le jeu : 1,7 m, des boîtes). Roues à ±1,40 m comme le jeu.
- Quatre matériaux par véhicule, donc quatre appels de dessin par auto (ou par lot d'instances) :
  - `carrosserie` : gris clair neutre, la rouille et la saleté dans la texture. **Teinte** : `material.color` multiplie tout (la rouille aussi) ; mieux, la teinte seulement là où la texture est grise (voir `teinter()` dans `essais/rue.html` : une couleur d'instance, un masque calculé dans le nuanceur à partir de la saturation, aucune donnée de plus). La brûlée s'appelle `carrosserie_brulee` et ne se teinte pas.
  - `vitres` : transparent (PNG avec alpha), à dessiner avec `depthWrite = false`.
  - `pieces` (`pieces_brulees`) : pneus, jantes, plastiques, chrome, intérieur, plaque, calandre, dessous.
  - `phares` : phares et feux. Pour les allumer : `mat.emissiveMap = mat.map; mat.emissive.setHex(0xffffff)` (les feux deviennent rouges, les phares blancs).
- Textures : couleur, ORM (vert = rugosité, bleu = métal, rouge inutilisé) et normales ; 2048 pour la carrosserie, 1024 pour les pièces, 512 pour vitres et phares. JPEG sauf les vitres.

## Chiffres
| | Proche | Éloigné | GLB |
|--|--|--|--|
| Berline | 10 224 triangles | 1 500 | 2,2 Mo |
| Brûlée | 9 098 triangles | 1 500 | 2,4 Mo |
| Camionnette | 9 512 triangles | 1 500 | 2,2 Mo |

- Temps du script : 5 à 6 minutes sur un fil quand le processeur est libre (la moitié pour l'occlusion), sans les aperçus ; jusqu'à 17 minutes quand d'autres agents chargent les 4 processeurs. `--forme` : 5 secondes plus les aperçus.
- Page d'essai (20 véhicules en instances, rendu logiciel SwiftShader, 1000 x 640) : 20 à 31 appels de dessin pour toute la scène (sol, trottoirs, lampadaires et ombres compris), 100 000 à 190 000 triangles selon la caméra, 13 à 14 images par seconde en logiciel (pas de carte graphique ici : le chiffre ne dit rien d'un ordi de jeu).

## Ce qui marche
- De loin et de près, ça se lit comme une vraie berline des années 90 abandonnée : proportions, capot, pare-brise incliné, montants, lunette, coffre, roues bien dans les passages, vitres qui suivent la carrosserie, portière entrouverte avec son épaisseur, pneu à plat, rouille aux bons endroits, pare-brise étoilé.
- La brûlée se lit comme une carcasse : noire, rouillée, posée sur les jantes, sans vitres.
- La camionnette est venue presque sans retouche : la méthode en sections se prête bien à d'autres carrosseries.
- Vingt véhicules en instances : environ 20 à 30 appels de dessin pour toute la rue de la page d'essai, peu importe le nombre d'autos.

## Les limites franches
- **Face à un modèle d'artiste** : bon modèle de jeu indépendant, pas AAA. La caisse est lisse partout (pas d'arêtes vives de pliage de tôle, pas de feuillures autour des portes : les joints sont seulement dans la texture et les normales), le dessous est une plaque, l'intérieur est grossier (on ne le voit que par les vitres).
- Les bosses sont des creux doux ; une vraie tôle froissée a des plis vifs. La tôle « tordue » de la brûlée est un bruit, pas une déformation par la chaleur.
- La portière ouverte n'a pas de charnière ni de serrure ; le cadre de porte est une bande repliée simple.
- Le masque de teinte se trompe un peu : l'apprêt gris des éclats prend aussi la teinte, et la peinture sous une poussière épaisse la perd (le dessus est plus pâle que les côtés, ce qui est d'ailleurs plausible pour une auto abandonnée).
- Le dépliage UV est automatique (Smart UV Project) : une partie de l'image est perdue, les joints entre îlots peuvent se voir de très près.
- La cuisson de l'occlusion est l'étape lente (environ 3 à 4 minutes sur un fil, plus si le processeur est partagé).

## Brancher l'auto dans le jeu (robot au maximum)
Ce qu'il y a aujourd'hui :
- `js/03-scene.js`, `car(x, z, rot, mat, burnt)` : un groupe (`userData.auto = { burnt }`) avec deux boîtes de carrosserie (enfants 0 et 1, matériau Lambert de `carMats`) et quatre roues marquées `fixe()`. Les autos garées sont posées dans `buildWorld`, les carcasses brûlées viennent de `L.fires` (avec un feu `makeFire` à côté).
- `js/03-scene-fusion.js` : les 4 roues de chaque auto deviennent un seul maillage, mis à la place de l'enfant 2 ; le reste du décor `fixe()` est fusionné par matériau dans `world`. Les autos ne sont pas fusionnées entre elles (elles gardent leur groupe).
- `js/59-graphismes-decor.js` (Haute définition et robot au maximum) : parcourt `world` à la recherche de `userData.auto`, cache les enfants 2 à 5, ajoute pneus, jantes, vitres, phares, pare-chocs, rétroviseurs ; retire tout en quittant le style (`DECOR.caches`, `DECOR.objets`).
- `js/89-robot-max-fx2.js` (`rx2Autos`) : choisit trois autos de `world` et fait sortir feu, fumée et braises de leur position chaque image.
- `js/19-boss.js` : les autos lancées par le boss sont un autre jeu de boîtes (`bossCars`, réserve de 3), avec une boîte invisible de cible dans `hitMeshes` pendant le vol.

Voie réaliste, seulement quand `styleRobotMax()` est vrai (Ultra, ordi, robot) :
1. Charger `lib/three-gltf.js` au besoin (comme `lib/three-hd.js`), puis les trois GLB une fois (environ 7 Mo en tout, à mettre en cache par `sw.js`) ; garder le jeu tel quel tant qu'ils ne sont pas prêts.
2. Dans un nouveau fichier (par exemple `js/9x-robot-max-autos.js`), sur `Jeu.on('monde')` après `js/59` : pour chaque groupe `userData.auto`, cacher **tous** ses enfants (les remettre en quittant, comme `DECOR.caches`) et noter sa position, sa rotation et sa couleur (`ch[0].material.color`) ; ne pas retirer le groupe : `rx2Autos`, les tests et `js/59` le retrouvent par `userData.auto`.
3. Dessiner les vraies autos en **instances** (un `InstancedMesh` par matériau et par modèle, comme `essais/rue.html`) : berline, camionnette, brûlée selon `userData.auto.burnt`, une couleur d'instance par auto tirée de son matériau d'origine. Moins de 20 appels de dessin pour toute la rue. Niveau éloigné au-delà de 25 à 30 m.
4. Ombres : `castShadow` sur la carrosserie et les pièces seulement (pas les vitres) ; avec les ombres 4096 de `js/87`, c'est le poste le plus cher.
5. Phares : `emissiveMap = map` sur le matériau `phares` et `emissive` allumé la nuit (le soir dans `js/58`).

Les pièges :
- **Fusion** : ne jamais marquer les GLB `fixe()` ; la fusion se fait avant `Jeu.emit('monde')`, les instances viennent après et restent hors de `world` (ou dans un groupe à part retiré en quittant le style). Les roues fusionnées de chaque auto sont l'enfant 2 : `js/59` les cache déjà, il faut aussi cacher les boîtes 0 et 1.
- **Hasard** : charger et placer les autos sans tirer dans `Math.random` (tests à graine et simulateur) ; si une variante est choisie au hasard, la tirer de la position.
- **Autos lancées par le boss** (`bossCars`) : elles bougent et tournent ; garder leurs boîtes ou mettre un GLB par auto lancée (trois clones simples, pas d'instances), en gardant la boîte invisible de cible.
- **Autos qui brûlent** : `rx2Autos` lit seulement la position du groupe ; la hauteur des flammes (1 à 1,5 m) va avec la brûlée posée sur ses jantes. Les carcasses de `L.fires` doivent prendre `auto-brulee.glb`.
- **Tirs** : les autos ne sont pas dans `hitMeshes` (les balles les traversent) ; rien à changer, mais ne pas les y ajouter (10 000 triangles chacune pour le lancer de rayons).
- **Vitres transparentes** : dessinées après l'opaque ; avec la rue mouillée en `Reflector` de `js/61`, elles passent aussi dans le reflet (un appel de plus par lot).
- **Taille** : les autos du jeu font 2 m de large et 1,7 m de haut ; les modèles sont plus bas et un peu plus étroits. Si un décor compte sur la hauteur (le robot marche-t-il dessus ? les zombies grimpent-ils ?), vérifier avant de remplacer.
