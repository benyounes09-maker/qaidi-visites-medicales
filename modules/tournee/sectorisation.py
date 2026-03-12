"""
modules/tournee/sectorisation.py

Constitution des portefeuilles.

Principe :
- Tous les délégués d'une gamme vivent dans la même ville
- Brique en ville  : aucun médecin Ad dans la brique
- Brique hors-ville: au moins un médecin Ad (potentiel Ad = hors ville résidence)
- Équité réelle = charge visites + coût déplacement équilibrés entre délégués
- Grosses briques découpées en respectant le ratio privé
"""

import math
from collections import defaultdict
from core.logger import log


# ── Géométrie ─────────────────────────────────────────────────────────────────

def haversine(c1, c2):
    if not c1 or not c2:
        return 0
    R = 6371
    lat1, lon1 = math.radians(c1[0]), math.radians(c1[1])
    lat2, lon2 = math.radians(c2[0]), math.radians(c2[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))


def jours_deplacement(distance_km, vitesse_kmh=80):
    """Jours perdus en déplacement AR. Arrondi au 0.5."""
    if distance_km <= 0:
        return 0
    heures_ar = (distance_km * 2) / vitesse_kmh
    jours = heures_ar / 8
    return round(jours * 2) / 2


# ── Clustering hors-ville ─────────────────────────────────────────────────────

def clusters_hors_ville(briques_hv, coords_b, nb_clusters, capacite):
    """
    Regroupe briques hors-ville en clusters géographiquement cohérents.
    Utilisé quand il y a plus de villes hors-ville que de délégués.
    Retourne : [[brique_dict, ...], ...]
    """
    if not briques_hv:
        return [[] for _ in range(nb_clusters)]

    if len(briques_hv) <= nb_clusters:
        result = [[] for _ in range(nb_clusters)]
        for i, b in enumerate(briques_hv):
            result[i].append(b)
        return result

    def coord(b):
        return coords_b.get(b['brique']) or coords_b.get(b['ville']) or (0, 0)

    charges = {b['brique']: b['charge_visites'] for b in briques_hv}
    par_nom = {b['brique']: b for b in briques_hv}
    noms    = [b['brique'] for b in briques_hv]

    medians = [max(noms, key=lambda n: charges[n])]
    for _ in range(nb_clusters - 1):
        reste = [n for n in noms if n not in medians]
        if not reste:
            break
        m = max(reste, key=lambda n: min(
            haversine(coord(par_nom[n]), coord(par_nom[md])) for md in medians
        ))
        medians.append(m)

    clusters = [[] for _ in range(nb_clusters)]
    ch_cl    = [0] * nb_clusters

    for nom in sorted(noms, key=lambda n: charges[n], reverse=True):
        b = par_nom[nom]
        ordre = sorted(range(nb_clusters),
                       key=lambda i: haversine(coord(b), coord(par_nom[medians[i]])))
        assigned = False
        for i in ordre:
            if ch_cl[i] + charges[nom] <= capacite * 1.15:
                clusters[i].append(b)
                ch_cl[i] += charges[nom]
                assigned = True
                break
        if not assigned:
            i = ch_cl.index(min(ch_cl))
            clusters[i].append(b)
            ch_cl[i] += charges[nom]

    return clusters


# ── Découpe d'une grosse brique ───────────────────────────────────────────────

def decouper_brique(brique, nb_parts):
    """
    Découpe les médecins d'une brique en nb_parts tranches.
    Garantit que chaque part respecte le ratio privé/non-privé de la brique.
    Priorité A > B > C dans chaque part.
    """
    meds_prive    = sorted(
        [m for m in brique['medecins'] if m['prive']],
        key=lambda m: {'A': 0, 'Ad': 1, 'B': 2, 'C': 3}.get(m['potentiel'], 9)
    )
    meds_nonprive = sorted(
        [m for m in brique['medecins'] if not m['prive']],
        key=lambda m: {'A': 0, 'Ad': 1, 'B': 2, 'C': 3}.get(m['potentiel'], 9)
    )

    parts = [{'medecins': [], 'charge': 0, 'nb_prive': 0, 'nb_non_prive': 0}
             for _ in range(nb_parts)]

    # Distribuer privés en round-robin par charge
    for m in meds_prive:
        p = min(parts, key=lambda x: x['charge'])
        p['medecins'].append(m)
        p['charge']   += m['frequence']
        p['nb_prive'] += 1

    # Distribuer non-privés en round-robin par charge
    for m in meds_nonprive:
        p = min(parts, key=lambda x: x['charge'])
        p['medecins'].append(m)
        p['charge']       += m['frequence']
        p['nb_non_prive'] += 1

    return [p for p in parts if p['medecins']]


# ── Constitution principale ───────────────────────────────────────────────────

def constituer_portefeuilles(medecins, nb_delegues, capacite,
                              coords=None, seuil_ville_km=30,
                              taux_couverture=0.8, vitesse_kmh=80,
                              visites_jour=12, variante=0):
    """
    Constitue nb_delegues portefeuilles équitables.

    Séparation ville/hors-ville basée sur potentiel Ad (hors_ville=True).
    Équité = charge_effective + jours_deplacement × visites_jour.
    """
    if not medecins or nb_delegues <= 0:
        return []

    # 1. Grouper par brique — une brique est hors-ville si TOUS ses médecins sont Ad
    #    (ou si la majorité — on prend : hors_ville si >50% des médecins sont Ad)
    briques_dict = defaultdict(list)
    for m in medecins:
        briques_dict[m['brique']].append(m)

    infos = {}
    for b, meds in briques_dict.items():
        ch      = sum(m['frequence'] for m in meds)
        pr      = sum(1 for m in meds if m['prive'])
        nb_ad   = sum(1 for m in meds if m['hors_ville'])
        # Brique hors-ville si la majorité des médecins sont Ad
        est_hv  = nb_ad > len(meds) / 2
        infos[b] = {
            'brique':         b,
            'medecins':       meds,
            'charge_visites': ch,
            'nb_total':       len(meds),
            'nb_prive':       pr,
            'nb_non_prive':   len(meds) - pr,
            'ville':          meds[0]['ville'] if meds else '',
            'hors_ville':     est_hv,
        }

    briques_list  = list(infos.values())
    charge_totale = sum(b['charge_visites'] for b in briques_list)
    charge_cible  = charge_totale / nb_delegues

    # 2. Coords pour le clustering hors-ville (optionnel)
    coords_b = {}
    if coords:
        for b in briques_list:
            c = coords.get(b['brique']) or coords.get(b['ville'])
            if c:
                coords_b[b['brique']] = c

    # 3. Séparer ville / hors-ville
    briques_ville  = [b for b in briques_list if not b['hors_ville']]
    briques_hors_v = [b for b in briques_list if b['hors_ville']]

    # Distance hors-ville : depuis coords si dispo, sinon valeur symbolique
    # (sert uniquement à estimer jours déplacement)
    coord_base = None
    if coords and briques_ville:
        # Prendre coords de la première brique en ville trouvée
        for b in briques_ville:
            c = coords_b.get(b['brique'])
            if c:
                coord_base = c
                break

    dist_brique = {}
    for b in briques_hors_v:
        cb = coords_b.get(b['brique'])
        if cb and coord_base:
            dist_brique[b['brique']] = haversine(coord_base, cb)
        else:
            dist_brique[b['brique']] = 100  # valeur par défaut si pas de coords

    # 4. Initialiser portefeuilles
    portfolios = [{
        'delegue':           i + 1,
        'medecins':          [],
        'charge':            0,
        'nb_prive':          0,
        'nb_non_prive':      0,
        'briques':           [],
        'briques_ville':     [],
        'briques_hors_v':    [],
        'distances_hv':      {},
        'jours_deplacement': 0.0,
    } for i in range(nb_delegues)]

    def charge_reelle(p):
        return p['charge'] * taux_couverture + p['jours_deplacement'] * visites_jour

    def ajouter(p, b, meds_subset=None, ville=True):
        meds = meds_subset if meds_subset is not None else b['medecins']
        ch   = sum(m['frequence'] for m in meds)
        pr   = sum(1 for m in meds if m['prive'])
        p['medecins']     += meds
        p['charge']       += ch
        p['nb_prive']     += pr
        p['nb_non_prive'] += len(meds) - pr
        if b['brique'] not in p['briques']:
            p['briques'].append(b['brique'])
        if ville:
            if b['brique'] not in p['briques_ville']:
                p['briques_ville'].append(b['brique'])
        else:
            if b['brique'] not in p['briques_hors_v']:
                p['briques_hors_v'].append(b['brique'])
            d = dist_brique.get(b['brique'], 100)
            if b['brique'] not in p['distances_hv']:
                p['distances_hv'][b['brique']] = d
                p['jours_deplacement'] += jours_deplacement(d, vitesse_kmh)

    # 5. Pré-assigner les briques hors-ville AVANT la ville.
    #    Chaque délégué reçoit au moins une ville HV (si nb_villes >= nb_delegues).
    #    Round-robin par ville triée par charge décroissante : le délégué le moins
    #    chargé prend la ville la plus lourde, puis la suivante, etc.
    #    NB : on ne clustérise plus car le clustering échoue sans coordonnées GPS.
    if briques_hors_v:
        villes_hv = defaultdict(list)
        for b in briques_hors_v:
            villes_hv[b['ville']].append(b)

        villes_triees = sorted(
            villes_hv.items(),
            key=lambda x: sum(b['charge_visites'] for b in x[1]),
            reverse=True
        )

        # Round-robin strict avec décalage `variante` pour permettre
        # des distributions différentes sur demande.
        for idx, (_, bqs) in enumerate(villes_triees):
            p = portfolios[(idx + variante) % nb_delegues]
            for b in bqs:
                ajouter(p, b, ville=False)

    # 6. Distribuer briques ville — découper les grosses.
    #    min(charge_reelle) equilibre naturellement en tenant compte
    #    des jours_deplacement HV deja engages a l'etape 5.
    #    Si certains delegues ont du HV mais aucun medecin en ville,
    #    on force le split de la brique ville principale pour garantir le mix.
    delegues_sans_ville = sum(1 for p in portfolios if not p['briques_ville'] and p['briques_hors_v'])
    forcer_split = nb_delegues > 1 and delegues_sans_ville > 0

    for b in sorted(briques_ville, key=lambda x: x['charge_visites'], reverse=True):
        doit_splitter = (
            (b['charge_visites'] > charge_cible * 1.2 and nb_delegues > 1)
            or forcer_split
        )
        if doit_splitter:
            nb_parts = min(math.ceil(b['charge_visites'] / charge_cible), nb_delegues)
            nb_parts = max(nb_parts, min(nb_delegues, len(b['medecins'])))
            for part in decouper_brique(b, nb_parts):
                p = min(portfolios, key=charge_reelle)
                ajouter(p, b, meds_subset=part['medecins'], ville=True)
            forcer_split = False  # on ne force qu'une fois, sur la plus grosse brique
        else:
            p = min(portfolios, key=charge_reelle)
            ajouter(p, b, ville=True)

    # 7. Stats finales
    for p in portfolios:
        total = p['nb_prive'] + p['nb_non_prive']
        p['ratio_prive']      = round(p['nb_prive'] / total * 100, 1) if total else 0
        p['charge_effective'] = round(p['charge'] * taux_couverture)
        p['charge_reelle']    = round(charge_reelle(p))
        if p['ratio_prive'] < 40:
            p['warning'] = f"Ratio privé faible : {p['ratio_prive']}%"
        elif p['ratio_prive'] < 50:
            p['warning'] = f"Ratio privé limite : {p['ratio_prive']}%"
        else:
            p['warning'] = None

    for p in portfolios:
        log.info(
            f"Portefeuille Del{p['delegue']} — "
            f"{len(p['medecins'])} méd | "
            f"charge_eff={p.get('charge_effective','?')} | "
            f"hv={p['briques_hors_v']} | "
            f"jours_depl={p['jours_deplacement']}"
        )
    return portfolios


# ── API principale ─────────────────────────────────────────────────────────────

def constituer_par_gamme(store, dsm, gammes, nb_del_par_gamme,
                          structures_exclues, capacite,
                          coords=None, seuil_ville_km=30,
                          taux_couverture=0.8, vitesse_kmh=80,
                          visites_jour=12, variante=0):
    """Constitue les portefeuilles pour toutes les gammes d'un DSM."""
    result = {}
    for g in gammes:
        nom    = g['nom']
        specs  = g['specs']
        nb_del = nb_del_par_gamme.get(nom, 0)
        if nb_del <= 0 or not specs:
            continue

        medecins = store.filtrer(dsm=dsm, specs=specs,
                                  structures_exclues=structures_exclues)
        if not medecins:
            continue

        portefeuilles = constituer_portefeuilles(
            medecins, nb_del, capacite,
            coords=coords, seuil_ville_km=seuil_ville_km,
            taux_couverture=taux_couverture, vitesse_kmh=vitesse_kmh,
            visites_jour=visites_jour, variante=variante,
        )

        # Ville de résidence = ville des médecins non-Ad (en ville)
        ville_counts = defaultdict(int)
        for m in medecins:
            if not m['hors_ville']:
                ville_counts[m['ville']] += 1
        ville_res = max(ville_counts, key=ville_counts.get) if ville_counts else ''

        result[nom] = {
            'portefeuilles':   portefeuilles,
            'nb_medecins':     len(medecins),
            'charge_totale':   sum(m['frequence'] for m in medecins),
            'ville_residence': ville_res,
            'specs':           specs,
        }

    return result
