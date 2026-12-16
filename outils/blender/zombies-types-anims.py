# Animations des zombies spéciaux : chargé par zombies-types.py (exec dans ses globales, après le squelette).
# Chaque pose : rotations locales (E(x, y, z) en degrés, x > 0 penche vers l'avant), directions des bras dans le repère
# du corps au repos (bras(...) : côté gauche, le droit est mis en miroir), jambes (jambe(...)), puis au_sol().
# Modes de contact : 'pieds' (semelles au sol, plus pose.h de saut), 'pose' (le point le plus bas touche le sol), 'hors'.
import math
import numpy as np

# ================================================================ costaud
def c_marche(ph):
    """Marche pesante : gros balancement d'un pied sur l'autre, buste penché, bras qui pendent jusqu'aux genoux."""
    w = 2 * math.pi * ph
    P = Pose()
    bx = 12 + 2 * math.cos(2 * w)
    P.L['bassin'] = E(x=bx, y=8 * math.sin(w), z=-9 * math.sin(w))
    for c, d in (('g', 0.0), ('d', math.pi)):
        f = 20 * math.sin(w + d); sw = max(0.0, math.cos(w + d - 0.35))
        jambe(P, c, f, 14 + 42 * sw ** 1.5, -4 * sw, 7, bx)
    P.L['colonne'] = E(x=10, y=-3 * math.sin(w), z=4 * math.sin(w))
    P.L['torse'] = E(x=16 + 2 * math.cos(2 * w), y=-4 * math.sin(w), z=9 * math.sin(w))
    P.L['cou'] = E(x=-26, y=2 * math.sin(w))
    P.L['tete'] = E(x=-14 + 3 * math.cos(2 * w), y=-6, z=-6 * math.sin(w))
    P.L['machoire'] = E(x=8 + 5 * math.sin(2 * w + 1))
    for c, d in (('g', math.pi), ('d', 0.0)):
        u = math.sin(w + d)
        bras(P, c, (0.36, -0.18 - 0.22 * u, -0.92), (0.22, -0.34 - 0.25 * u, -0.92), (0.14, -0.3, -0.94), 4, 8, -50, -30)
    return au_sol(P)

def c_frappe():
    """Les deux poings joints levés au-dessus de la tête, puis abattus d'un coup devant (sur la barricade)."""
    P0 = c_marche(0.0)
    P1 = c_marche(0.0)
    P1.L['bassin'] = E(x=6); P1.L['colonne'] = E(x=-6); P1.L['torse'] = E(x=-12, y=3); P1.L['cou'] = E(x=-8); P1.L['tete'] = E(x=-12)
    P1.L['machoire'] = E(x=30)
    bras(P1, 'g', (0.30, -0.12, 0.95), (-0.25, 0.30, 0.92), (-0.4, 0.35, 0.85), -20, 0, -60, -40)
    bras(P1, 'd', (0.30, -0.12, 0.95), (-0.25, 0.30, 0.92), (-0.4, 0.35, 0.85), -20, 0, -60, -40)
    jambe(P1, 'g', 6, 18, 0, 8, 6); jambe(P1, 'd', -10, 14, 0, 8, 6)
    P2 = c_marche(0.0)                                   # le coup
    P2.L['bassin'] = E(x=22); P2.L['colonne'] = E(x=22); P2.L['torse'] = E(x=28, y=3); P2.L['cou'] = E(x=-34); P2.L['tete'] = E(x=-10)
    P2.L['machoire'] = E(x=22)
    bras(P2, 'g', (0.18, -0.85, -0.50), (-0.18, -0.78, -0.60), (-0.3, -0.55, -0.78), 6, 18, -60, -30)
    bras(P2, 'd', (0.18, -0.85, -0.50), (-0.18, -0.78, -0.60), (-0.3, -0.55, -0.78), 6, 18, -60, -30)
    jambe(P2, 'g', 28, 46, 0, 9, 22); jambe(P2, 'd', -6, 36, 0, 9, 22)
    for Pp in (P1, P2): au_sol(Pp)
    return [(0.0, P0, 'doux'), (0.42, P1, 'doux'), (0.56, P2, 'chute'), (0.72, P2, 'lin'), (1.0, P0, 'doux')]

def c_touche():
    P0 = c_marche(0.0)
    P1 = c_marche(0.0)
    P1.L['colonne'] = E(x=2, z=5); P1.L['torse'] = E(x=2, y=-5, z=12); P1.L['cou'] = E(x=-34); P1.L['tete'] = E(x=-24, y=10, z=-10)
    P1.L['machoire'] = E(x=28)
    bras(P1, 'g', (0.6, -0.1, -0.75), (0.5, -0.3, -0.6), (0.4, -0.2, -0.8), -6, 0, -40)
    bras(P1, 'd', (0.55, -0.25, -0.8), (0.4, -0.45, -0.75), (0.3, -0.3, -0.9), -4, 0, -40)
    au_sol(P1)
    P2 = melange(P0, P1, 0.4); au_sol(P2)
    return [(0.0, P0, 'doux'), (0.22, P1, 'freine'), (0.55, P2, 'doux'), (1.0, P0, 'doux')]

def c_mort():
    """Il titube, tombe à genoux, puis s'écrase face contre terre."""
    P0 = c_marche(0.0)
    P1 = c_marche(0.0)                                   # titube en arrière, bras ballants
    P1.L['bassin'] = E(x=2, y=6); P1.L['colonne'] = E(x=0); P1.L['torse'] = E(x=-6, y=8, z=10); P1.L['cou'] = E(x=-20); P1.L['tete'] = E(x=-26, y=12)
    P1.L['machoire'] = E(x=30)
    jambe(P1, 'g', 14, 30, 0, 9, 2); jambe(P1, 'd', -12, 22, 0, 10, 2)
    bras(P1, 'g', (0.55, 0.0, -0.83), (0.5, 0.05, -0.86), (0.4, 0.1, -0.9), -4, 0, -30)
    bras(P1, 'd', (0.5, 0.1, -0.86), (0.45, 0.1, -0.88), (0.35, 0.1, -0.93), -4, 0, -30)
    au_sol(P1)
    P2 = Pose(); P2.L = dict(P1.L)                       # à genoux, buste droit, tête qui tombe
    P2.L['bassin'] = E(x=10); P2.L['colonne'] = E(x=6); P2.L['torse'] = E(x=10); P2.L['cou'] = E(x=10); P2.L['tete'] = E(x=20, y=8)
    jambe(P2, 'g', 4, 96, 38, 9, 10); jambe(P2, 'd', -2, 100, 40, 11, 10)
    bras(P2, 'g', (0.35, -0.05, -0.94), (0.3, -0.05, -0.95), (0.25, 0.0, -0.97), -2, 0, -30)
    bras(P2, 'd', (0.38, 0.0, -0.93), (0.3, 0.0, -0.95), (0.25, 0.0, -0.97), -2, 0, -30)
    P2.dep = np.array([0, 30.0, 0]); P2.mode = 'pose'; au_sol(P2)
    P3 = Pose(); P3.L = dict(P2.L)                       # bascule en avant
    P3.L['bassin'] = E(x=58); P3.L['colonne'] = E(x=6); P3.L['torse'] = E(x=6); P3.L['cou'] = E(x=-10); P3.L['tete'] = E(x=-6, y=6)
    jambe(P3, 'g', -40, 70, 30, 9, 58); jambe(P3, 'd', -44, 74, 30, 11, 58)
    bras(P3, 'g', (0.35, -0.6, -0.72), (0.3, -0.7, -0.65), (0.2, -0.7, -0.7), 0, 10, -30)
    bras(P3, 'd', (0.4, -0.55, -0.73), (0.3, -0.68, -0.67), (0.2, -0.7, -0.7), 0, 10, -30)
    P3.dep = np.array([0, -160.0, 0]); P3.mode = 'pose'; au_sol(P3)
    P4 = Pose(); P4.L = dict(P3.L)                       # face contre terre, à plat
    P4.L['bassin'] = E(x=90, y=4); P4.L['colonne'] = E(x=0); P4.L['torse'] = E(x=0, y=4); P4.L['cou'] = E(x=-6); P4.L['tete'] = E(x=-6, y=8, z=60)
    jambe(P4, 'g', -90, 6, 40, 12, 90); jambe(P4, 'd', -88, 14, 36, 16, 90)
    bras(P4, 'g', (0.75, -0.05, -0.08), (0.45, 0.45, -0.1), (0.3, 0.6, -0.1), 0, 0, -10)
    bras(P4, 'd', (0.55, 0.6, -0.05), (0.35, 0.92, -0.05), (0.3, 0.95, -0.05), 0, 0, 90)
    P4.dep = np.array([0, -420.0, 0]); P4.mode = 'pose'; au_sol(P4)
    P5 = P4.copie(); P5.L['tete'] = E(x=-4, y=10, z=64); P5.L['machoire'] = E(x=24); au_sol(P5)
    return [(0.0, P0, 'doux'), (0.16, P1, 'doux'), (0.42, P2, 'chute'), (0.62, P3, 'chute'), (0.78, P4, 'chute'), (0.86, P4, 'lin'), (1.0, P5, 'doux')]

def anims_costaud():
    L = [('marche', 52, c_marche)]
    for nom_, nf_, k_ in (('frappe', 30, c_frappe()), ('touche', 12, c_touche()), ('mort', 46, c_mort())):
        L.append((nom_, nf_, (lambda K_: (lambda t: cles(K_, t)))(k_)))
    return L

# ================================================================ coureur
def r_court(ph):
    """Course folle : très penché en avant, grandes enjambées, bras tendus devant qui battent, bouche ouverte."""
    w = 2 * math.pi * ph
    P = Pose()
    bx = 26 + 3 * math.cos(2 * w)
    P.L['bassin'] = E(x=bx, y=5 * math.sin(w), z=-12 * math.sin(w))
    for c, d in (('g', 0.0), ('d', math.pi)):
        f = 46 * math.sin(w + d); sw = max(0.0, math.cos(w + d - 0.5))
        jambe(P, c, f, 16 + 100 * sw ** 1.2, 24 * sw - 10, 3, bx)
    P.L['colonne'] = E(x=12, z=6 * math.sin(w))
    P.L['torse'] = E(x=14, y=3, z=14 * math.sin(w))
    P.L['cou'] = E(x=-34)
    P.L['tete'] = E(x=-14 + 6 * math.sin(2 * w), y=-8, z=4 * math.sin(w))
    P.L['machoire'] = E(x=8 + 8 * math.sin(2 * w))
    for c, d in (('g', math.pi), ('d', 0.0)):
        u = math.sin(w + d)
        bras(P, c, (0.22, -0.78 - 0.1 * u, 0.15 + 0.45 * u), (0.08, -0.92, 0.3 + 0.35 * u), (0.0, -0.95, 0.1), 8, 16, -70, -20)
    P.mode = 'pieds'; P.h = 22 * max(0.0, math.sin(2 * w - 0.6))
    return au_sol(P)

def r_bondit():
    """Se ramasse, bondit en avant bras tendus (environ 45 cm de haut), retombe accroupi et repart."""
    P0 = r_court(0.0)
    P1 = Pose()                                          # ramassé
    P1.L['bassin'] = E(x=44); P1.L['colonne'] = E(x=14); P1.L['torse'] = E(x=12); P1.L['cou'] = E(x=-44); P1.L['tete'] = E(x=-20)
    P1.L['machoire'] = E(x=4)
    jambe(P1, 'g', 72, 112, -8, 6, 44); jambe(P1, 'd', 58, 108, -4, 8, 44)
    bras(P1, 'g', (0.3, 0.55, -0.78), (0.2, 0.3, -0.93), (0.1, 0.2, -0.97), 4, 0, -60)
    bras(P1, 'd', (0.3, 0.55, -0.78), (0.2, 0.3, -0.93), (0.1, 0.2, -0.97), 4, 0, -60)
    fige(P1, 'pieds')
    P2 = Pose()                                          # détente : tout le corps tendu, bras qui partent devant
    P2.L['bassin'] = E(x=40); P2.L['colonne'] = E(x=4); P2.L['torse'] = E(x=0); P2.L['cou'] = E(x=-34); P2.L['tete'] = E(x=-12)
    P2.L['machoire'] = E(x=22)
    jambe(P2, 'g', -12, 10, 40, 4, 40); jambe(P2, 'd', -2, 16, 36, 6, 40)
    bras(P2, 'g', (0.25, -0.85, 0.45), (0.12, -0.9, 0.42), (0.05, -0.9, 0.42), -6, 16, -70)
    bras(P2, 'd', (0.25, -0.85, 0.45), (0.12, -0.9, 0.42), (0.05, -0.9, 0.42), -6, 16, -70)
    fige(P2, 'pieds', h=60)
    P3 = Pose()                                          # en l'air : jambes repliées, griffes devant
    P3.L['bassin'] = E(x=30); P3.L['colonne'] = E(x=6); P3.L['torse'] = E(x=4); P3.L['cou'] = E(x=-32); P3.L['tete'] = E(x=-10)
    P3.L['machoire'] = E(x=30)
    jambe(P3, 'g', 70, 100, 10, 6, 30); jambe(P3, 'd', 50, 110, 10, 8, 30)
    bras(P3, 'g', (0.3, -0.9, 0.3), (0.15, -0.95, 0.15), (0.05, -0.9, -0.3), -10, 20, -80)
    bras(P3, 'd', (0.3, -0.9, 0.3), (0.15, -0.95, 0.15), (0.05, -0.9, -0.3), -10, 20, -80)
    fige(P3, 'pieds', h=450)
    P4 = Pose(); P4.L = dict(P1.L)                       # réception accroupie, mains en avant
    bras(P4, 'g', (0.35, -0.7, -0.6), (0.2, -0.6, -0.78), (0.1, -0.5, -0.86), 0, 10, -70)
    bras(P4, 'd', (0.35, -0.7, -0.6), (0.2, -0.6, -0.78), (0.1, -0.5, -0.86), 0, 10, -70)
    P4.L['machoire'] = E(x=26)
    fige(P4, 'pieds')
    return [(0.0, P0, 'doux'), (0.22, P1, 'doux'), (0.34, P2, 'lin'), (0.56, P3, 'freine'), (0.78, P4, 'chute'), (1.0, P0, 'doux')]

def r_touche():
    P0 = r_court(0.0)
    P1 = r_court(0.0)
    P1.L['colonne'] = E(x=0, z=-8); P1.L['torse'] = E(x=-12, y=8, z=-18); P1.L['cou'] = E(x=-40); P1.L['tete'] = E(x=-30, y=-14, z=14)
    P1.L['machoire'] = E(x=30)
    bras(P1, 'g', (0.8, -0.2, 0.3), (0.6, -0.3, 0.55), (0.4, -0.2, 0.8), -12, -6, -40)
    bras(P1, 'd', (0.75, 0.1, -0.2), (0.6, 0.0, 0.3), (0.5, 0.0, 0.6), -8, -6, -40)
    au_sol(P1)
    P2 = melange(P0, P1, 0.35); au_sol(P2)
    return [(0.0, P0, 'doux'), (0.2, P1, 'freine'), (0.5, P2, 'doux'), (1.0, P0, 'doux')]

def r_mort():
    """En pleine course : il trébuche, plonge, fait un roulé-boulé par-dessus l'épaule et finit sur le dos."""
    P0 = r_court(0.0)
    P1 = Pose()                                          # trébuche : buste qui plonge, une jambe derrière
    P1.L['bassin'] = E(x=52, z=6); P1.L['colonne'] = E(x=10); P1.L['torse'] = E(x=8, z=6); P1.L['cou'] = E(x=-30); P1.L['tete'] = E(x=-16)
    P1.L['machoire'] = E(x=30)
    jambe(P1, 'g', 20, 40, 10, 4, 52); jambe(P1, 'd', -48, 40, 30, 6, 52)
    bras(P1, 'g', (0.35, -0.6, -0.72), (0.25, -0.55, -0.8), (0.1, -0.5, -0.86), 0, 10, -60)
    bras(P1, 'd', (0.35, -0.6, -0.72), (0.25, -0.55, -0.8), (0.1, -0.5, -0.86), 0, 10, -60)
    fige(P1, 'pieds', dep=(0, -220, 0))
    P2 = Pose()                                          # plongeon : les mains touchent, tête rentrée
    P2.L['bassin'] = E(x=100, z=10); P2.L['colonne'] = E(x=18); P2.L['torse'] = E(x=18, z=10); P2.L['cou'] = E(x=20); P2.L['tete'] = E(x=20)
    P2.L['machoire'] = E(x=24)
    jambe(P2, 'g', -10, 50, 30, 4, 100); jambe(P2, 'd', -40, 30, 30, 6, 100)
    bras(P2, 'g', (0.3, -0.25, -0.92), (0.2, 0.1, -0.97), (0.1, 0.3, -0.95), 0, 10, -60)
    bras(P2, 'd', (0.3, -0.3, -0.9), (0.2, 0.05, -0.98), (0.1, 0.3, -0.95), 0, 10, -60)
    fige(P2, 'pose', dep=(0, -620, 0))
    P3 = Pose()                                          # sur les épaules, à l'envers, tout ramassé
    P3.L['bassin'] = E(x=178, z=12); P3.L['colonne'] = E(x=26); P3.L['torse'] = E(x=24, z=8); P3.L['cou'] = E(x=30); P3.L['tete'] = E(x=20)
    jambe(P3, 'g', 110, 120, 20, 6, 178); jambe(P3, 'd', 95, 130, 20, 10, 178)
    bras(P3, 'g', (0.6, 0.3, 0.74), (0.5, 0.1, 0.86), (0.3, 0.0, 0.95), 0, 0, -40)
    bras(P3, 'd', (0.65, 0.35, 0.67), (0.5, 0.2, 0.84), (0.35, 0.1, 0.93), 0, 0, -40)
    fige(P3, 'pose', dep=(0, -950, 0))
    P4 = Pose()                                          # passe sur le dos, jambes qui retombent
    P4.L['bassin'] = E(x=238, z=8); P4.L['colonne'] = E(x=14); P4.L['torse'] = E(x=10); P4.L['cou'] = E(x=16); P4.L['tete'] = E(x=4)
    jambe(P4, 'g', 90, 70, 10, 8, 238); jambe(P4, 'd', 70, 60, 10, 12, 238)
    bras(P4, 'g', (0.8, 0.5, 0.35), (0.7, 0.6, 0.38), (0.5, 0.75, 0.4), 0, 0, -20)
    bras(P4, 'd', (0.85, 0.4, 0.34), (0.75, 0.5, 0.42), (0.55, 0.7, 0.45), 0, 0, -20)
    fige(P4, 'pose', dep=(0, -1250, 0))
    P5 = Pose()                                          # à plat sur le dos, bras en croix, tête de côté
    P5.L['bassin'] = E(x=272, y=6, z=8); P5.L['colonne'] = E(x=-2); P5.L['torse'] = E(x=-4, y=4); P5.L['cou'] = E(x=4); P5.L['tete'] = E(x=-8, y=10, z=40)
    P5.L['machoire'] = E(x=34)
    jambe(P5, 'g', 8, 30, -20, 12, 272); jambe(P5, 'd', 2, 8, -30, 18, 272)
    bras(P5, 'g', (0.92, 0.3, 0.2), (0.7, 0.6, 0.2), (0.5, 0.8, 0.2), 0, 0, -10)
    bras(P5, 'd', (0.95, 0.1, 0.25), (0.85, 0.4, 0.3), (0.7, 0.6, 0.3), 0, 0, -10)
    fige(P5, 'pose', dep=(0, -1420, 0))
    P6 = P5.copie(); P6.L['tete'] = E(x=-6, y=12, z=46); jambe(P6, 'g', 4, 20, -24, 14, 272); fige(P6, 'pose')
    return [(0.0, P0, 'doux'), (0.14, P1, 'lin'), (0.3, P2, 'chute'), (0.46, P3, 'lin'), (0.62, P4, 'lin'), (0.78, P5, 'freine'), (1.0, P6, 'doux')]

def anims_coureur():
    L = [('court', 14, r_court)]
    for nom_, nf_, k_ in (('bondit', 26, r_bondit()), ('touche', 10, r_touche()), ('mort', 40, r_mort())):
        L.append((nom_, nf_, (lambda K_: (lambda t: cles(K_, t)))(k_)))
    return L

# ================================================================ gonflé
def g_marche(ph):
    """Dandine : jambes écartées, penché en arrière pour porter le ventre, mains posées sur les côtés du ventre."""
    w = 2 * math.pi * ph
    P = Pose()
    P.L['bassin'] = E(x=-4 + 1.5 * math.cos(2 * w), y=10 * math.sin(w), z=-5 * math.sin(w))
    for c, d in (('g', 0.0), ('d', math.pi)):
        f = 15 * math.sin(w + d); sw = max(0.0, math.cos(w + d - 0.35))
        jambe(P, c, f, 8 + 28 * sw ** 1.5, 0, 10, -4)
    P.L['colonne'] = E(x=-6, y=-5 * math.sin(w))
    P.L['torse'] = E(x=-2, y=-4 * math.sin(w), z=4 * math.sin(w))
    P.L['cou'] = E(x=4)
    P.L['tete'] = E(x=6, y=8 * math.sin(w))
    P.L['machoire'] = E(x=12 + 4 * math.sin(2 * w))
    bras(P, 'g', (0.80, -0.32, -0.50), (0.35, -0.86, -0.36), (0.0, -0.8, -0.6), 0, 4, -30, -40)
    bras(P, 'd', (0.80, -0.32, -0.50), (0.35, -0.86, -0.36), (0.0, -0.8, -0.6), 0, 4, -30, -40)
    P.S['ventre'] = 1.0 + 0.03 * math.sin(2 * w)
    return au_sol(P)

def g_touche():
    P0 = g_marche(0.0)
    P1 = g_marche(0.0)
    P1.L['colonne'] = E(x=-12, z=6); P1.L['torse'] = E(x=-8, z=10); P1.L['cou'] = E(x=-14); P1.L['tete'] = E(x=-20, y=10)
    P1.L['machoire'] = E(x=26)
    P1.S['ventre'] = 1.08; au_sol(P1)
    P2 = melange(P0, P1, 0.3); P2.S['ventre'] = 0.97; au_sol(P2)
    return [(0.0, P0, 'doux'), (0.2, P1, 'freine'), (0.5, P2, 'doux'), (1.0, P0, 'doux')]

def g_gonfle():
    """Avant d'éclater : le ventre enfle et tremble, il se cambre sur la pointe des pieds, bras écartés, tête renversée.
    La dernière image est la plus grosse : le jeu fait l'explosion et cache le modèle."""
    P0 = g_marche(0.0)
    P1 = g_marche(0.0)
    P1.L['colonne'] = E(x=-14); P1.L['torse'] = E(x=-10); P1.L['cou'] = E(x=-18); P1.L['tete'] = E(x=-30)
    P1.L['machoire'] = E(x=36)
    bras(P1, 'g', (0.95, -0.1, 0.25), (0.9, -0.2, 0.38), (0.8, -0.2, 0.55), -14, 0, -40)
    bras(P1, 'd', (0.95, -0.1, 0.25), (0.9, -0.2, 0.38), (0.8, -0.2, 0.55), -14, 0, -40)
    jambe(P1, 'g', 0, 6, -26, 12, -4); jambe(P1, 'd', 0, 6, -26, 12, -4)
    P1.S['ventre'] = 1.25; au_sol(P1)
    P2 = P1.copie(); P2.S['ventre'] = 1.18; P2.L['torse'] = E(x=-6, z=4); au_sol(P2)
    P3 = P1.copie(); P3.S['ventre'] = 1.45; P3.L['tete'] = E(x=-38, y=6); P3.L['colonne'] = E(x=-18); au_sol(P3)
    return [(0.0, P0, 'doux'), (0.35, P1, 'doux'), (0.5, P2, 'lin'), (0.62, P1, 'lin'), (0.72, P2, 'lin'), (1.0, P3, 'chute')]

def anims_gonfle():
    L = [('marche', 48, g_marche)]
    for nom_, nf_, k_ in (('touche', 12, g_touche()), ('gonfle', 36, g_gonfle())):
        L.append((nom_, nf_, (lambda K_: (lambda t: cles(K_, t)))(k_)))
    return L

ANIMATIONS = dict(costaud=anims_costaud, coureur=anims_coureur, gonfle=anims_gonfle)

# images clés rendues en aperçu : (animation, image, caméra, cible) en mètres du repère humain (multipliés par K)
APERCUS_ANIM = dict(
    costaud=[('marche', 13, (2.6, -3.1, 1.2), (0, -0.1, 0.85)), ('frappe', 13, (3.2, -2.4, 1.4), (0, -0.2, 1.0)),
             ('frappe', 18, (3.2, -2.4, 1.2), (0, -0.3, 0.8)), ('mort', 20, (3.4, -1.2, 0.8), (0, 0, 0.5)),
             ('mort', 46, (2.4, -2.6, 1.6), (0, -0.4, 0.2))],
    coureur=[('court', 3, (3.4, -2.0, 1.0), (0, -0.1, 0.8)), ('court', 10, (2.0, -3.4, 1.0), (0, -0.1, 0.8)),
             ('bondit', 14, (3.6, -1.2, 1.2), (0, -0.2, 1.0)), ('mort', 18, (3.6, 0.4, 1.0), (0, -0.9, 0.4)),
             ('mort', 40, (2.6, -0.6, 2.0), (0, -1.3, 0.1))],
    gonfle=[('marche', 12, (2.6, -3.1, 1.2), (0, -0.1, 0.85)), ('gonfle', 36, (2.6, -3.1, 1.2), (0, -0.1, 0.9))],
)
