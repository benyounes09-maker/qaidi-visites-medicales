"""
modules/tournee/planning.py

Règles métier :
1. Mix potentiel par jour — max MAX_PCT_A de médecins A par journée
2. Passage 1 → première moitié du cycle
   Passage 2 → deuxième moitié du cycle
3. Places restantes → 2ème passage bonus par priorité A > B > C (fréq=1)
   pour remplir les 6 semaines et maximiser % A visités 2x
4. Anti-chevauchement inter-gammes
"""

from collections import defaultdict
import math
from core.config import MAX_PCT_A_PAR_JOUR as MAX_PCT_A


# ── Helpers ───────────────────────────────────────────────────────────────────

def _visite(m, passage, semaines_interdites=None, bonus=False):
    return {
        'nom':                 m['nom'],
        'specialite':          m['specialite'],
        'structure':           m['structure'],
        'potentiel':           m['potentiel'],
        'brique':              m['brique'],
        'ville':               m['ville'],
        'prive':               m['prive'],
        'passage':             passage,
        'freq_total':          m['frequence'],
        '_id':                 m.get('_id', id(m)),
        'semaines_interdites': semaines_interdites or set(),
        'bonus':               bonus,
    }


def _grille_vide(nb_semaines, jours_semaine):
    return {f"S{s}": {f"J{j}": [] for j in range(1, jours_semaine + 1)}
            for s in range(1, nb_semaines + 1)}


def _split(visites):
    """Sépare en A et non-A, triés par brique puis nom."""
    ordre = {'A': 0, 'Ad': 1, 'B': 2, 'C': 3}
    a     = sorted([v for v in visites if v['potentiel'] == 'A'],
                   key=lambda v: (v['brique'], v['nom']))
    other = sorted([v for v in visites if v['potentiel'] != 'A'],
                   key=lambda v: (v['brique'], ordre.get(v['potentiel'], 9), v['nom']))
    return a, other


# ── Remplissage avec mix ──────────────────────────────────────────────────────

def _remplir(grille, visites_a, visites_other,
             nb_semaines, jours_semaine, visites_jour,
             debut, fin, max_a_jour):
    """
    Parcourt les jours [debut..fin] et remplit chaque jour :
    - D'abord les A dans la limite max_a_jour
    - Puis les non-A pour compléter jusqu'à visites_jour
    Retourne les index non consommés.
    """
    nb_jours = nb_semaines * jours_semaine
    fin      = min(fin, nb_jours)
    ia = 0
    io = 0

    for jour_g in range(debut, fin + 1):
        s     = (jour_g - 1) // jours_semaine + 1
        j     = (jour_g - 1) %  jours_semaine + 1
        cle_s = f"S{s}"
        cle_j = f"J{j}"

        places = visites_jour - len(grille[cle_s][cle_j])
        if places <= 0:
            continue

        # Quota A
        nb_a_deja = sum(1 for v in grille[cle_s][cle_j] if v['potentiel'] == 'A')
        quota_a   = max(0, max_a_jour - nb_a_deja)

        # A
        ajout = 0
        while ajout < quota_a and ia < len(visites_a) and places > 0:
            v = visites_a[ia]; ia += 1
            if s in v['semaines_interdites']:
                continue
            grille[cle_s][cle_j].append(v)
            ajout += 1; places -= 1

        # non-A
        while io < len(visites_other) and places > 0:
            v = visites_other[io]; io += 1
            if s in v['semaines_interdites']:
                continue
            grille[cle_s][cle_j].append(v)
            places -= 1

    return ia, io


# ── Bonus : compléter places restantes ───────────────────────────────────────

def _completer_bonus(grille, portefeuille, nb_semaines, jours_semaine, visites_jour, max_a_jour):
    """
    Après avoir planifié tous les passages normaux,
    remplit les places restantes avec des 2èmes passages bonus.
    Priorité : A fréq=1 > B fréq=1 > C fréq=1 > A fréq=2 > ...
    """
    ordre_bonus = {'A': 0, 'B': 1, 'C': 2, 'Ad': 3}

    candidats = sorted(
        portefeuille['medecins'],
        key=lambda m: (ordre_bonus.get(m['potentiel'], 9), m['nom'])
    )

    bonus = [_visite(m, 2, set(), bonus=True) for m in candidats]
    bonus_a     = [v for v in bonus if v['potentiel'] == 'A']
    bonus_other = [v for v in bonus if v['potentiel'] != 'A']

    _remplir(grille, bonus_a, bonus_other,
             nb_semaines, jours_semaine, visites_jour,
             debut=1, fin=nb_semaines * jours_semaine, max_a_jour=max_a_jour)


# ── Planification d'un délégué ────────────────────────────────────────────────

def planifier_portefeuille_avec_contrainte(portefeuille, visites_jour,
                                            nb_semaines, jours_semaine,
                                            semaines_par_medecin):
    nb_jours = nb_semaines * jours_semaine
    mi       = nb_jours // 2
    max_a_j  = max(1, math.floor(visites_jour * MAX_PCT_A))

    # Construire toutes les visites normales
    all_v = []
    for m in portefeuille['medecins']:
        sem_int = semaines_par_medecin.get(m.get('_id', id(m)), set())
        for p in range(m['frequence']):
            all_v.append(_visite(m, p + 1, sem_int))

    p1 = [v for v in all_v if v['passage'] == 1]
    p2 = [v for v in all_v if v['passage'] == 2]

    grille = _grille_vide(nb_semaines, jours_semaine)

    # Passage 1 : première moitié
    a1, o1 = _split(p1)
    _remplir(grille, a1, o1, nb_semaines, jours_semaine, visites_jour,
             debut=1, fin=mi, max_a_jour=max_a_j)

    # Passage 2 : deuxième moitié
    a2, o2 = _split(p2)
    _remplir(grille, a2, o2, nb_semaines, jours_semaine, visites_jour,
             debut=mi + 1, fin=nb_jours, max_a_jour=max_a_j)

    # Compléter toutes les places restantes avec bonus
    _completer_bonus(grille, portefeuille, nb_semaines, jours_semaine, visites_jour, max_a_j)

    nb_jours_util = sum(
        1 for s in range(1, nb_semaines + 1)
        for j in range(1, jours_semaine + 1)
        if grille[f"S{s}"][f"J{j}"]
    )

    return {
        'delegue':  portefeuille['delegue'],
        'semaines': grille,
        'stats': {
            'nb_medecins':       len(portefeuille['medecins']),
            'charge_totale':     portefeuille['charge'],
            'nb_jours_utilises': nb_jours_util,
            'nb_prive':          portefeuille['nb_prive'],
            'nb_non_prive':      portefeuille['nb_non_prive'],
            'ratio_prive':       portefeuille['ratio_prive'],
            'warning':           portefeuille['warning'],
            'briques':           portefeuille['briques'],
        }
    }


# ── API principale ────────────────────────────────────────────────────────────

def planifier_toutes_gammes(portefeuilles_par_gamme, visites_jour,
                             nb_semaines, jours_semaine=5):
    plannings            = {}
    semaines_par_medecin = defaultdict(set)

    for gamme_nom, gdata in portefeuilles_par_gamme.items():
        plannings_gamme = []
        for pf in gdata['portefeuilles']:
            planning = planifier_portefeuille_avec_contrainte(
                pf, visites_jour, nb_semaines, jours_semaine,
                semaines_par_medecin
            )
            plannings_gamme.append(planning)
            for s in range(1, nb_semaines + 1):
                for j in range(1, jours_semaine + 1):
                    for v in planning['semaines'][f"S{s}"][f"J{j}"]:
                        semaines_par_medecin[v['_id']].add(s)
        plannings[gamme_nom] = plannings_gamme

    return plannings
