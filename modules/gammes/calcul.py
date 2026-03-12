"""
modules/gammes/calcul.py
Calculs utilitaires pour le constructeur de gammes.
"""

# Mapping DCI → spécialités cibles (basé données réelles + terrain)
DCI_CIBLES = {
    'azithromycine':                          ['Médecin Généraliste', 'Pneumologue', 'Pédiatre', 'ORL'],
    'clarithromycine':                        ['Médecin Généraliste', 'Pneumologue', 'ORL', 'Infectiologue'],
    'amoxicilline':                           ['Médecin Généraliste', 'Pédiatre', 'ORL', 'Stomatologue'],
    'amoxicilline/acide clavulanique':        ['Médecin Généraliste', 'Pédiatre', 'ORL', 'Infectiologue'],
    'amoxicilline acide clavulanique':        ['Médecin Généraliste', 'Pédiatre', 'ORL', 'Infectiologue'],
    'ciprofloxacine':                         ['Médecin Généraliste', 'Urologue', 'Infectiologue', 'Interniste'],
    'métronidazole':                          ['Médecin Généraliste', 'Gastro-entérologue', 'Gynécologue', 'Infectiologue'],
    'metronidazole':                          ['Médecin Généraliste', 'Gastro-entérologue', 'Gynécologue', 'Infectiologue'],
    'diclofénac':                             ['Médecin Généraliste', 'Rhumatologue', 'Orthopédiste', 'Interniste'],
    'diclofenac':                             ['Médecin Généraliste', 'Rhumatologue', 'Orthopédiste', 'Interniste'],
    'ibuprofène':                             ['Médecin Généraliste', 'Pédiatre', 'Rhumatologue', 'ORL'],
    'ibuprofene':                             ['Médecin Généraliste', 'Pédiatre', 'Rhumatologue', 'ORL'],
    'paracétamol':                            ['Médecin Généraliste', 'Pédiatre', 'Urgentiste', 'Orthopédiste'],
    'paracetamol':                            ['Médecin Généraliste', 'Pédiatre', 'Urgentiste', 'Orthopédiste'],
    'prednisolone':                           ['Médecin Généraliste', 'Rhumatologue', 'Allergologue', 'Interniste'],
    'oméprazole':                             ['Médecin Généraliste', 'Gastro-entérologue', 'Interniste'],
    'omeprazole':                             ['Médecin Généraliste', 'Gastro-entérologue', 'Interniste'],
    'mébévérine':                             ['Médecin Généraliste', 'Gastro-entérologue', 'Interniste'],
    'mebeverine':                             ['Médecin Généraliste', 'Gastro-entérologue', 'Interniste'],
    'phloroglucinol':                         ['Médecin Généraliste', 'Gastro-entérologue', 'Gynécologue', 'Urologue'],
    'alginate de sodium':                     ['Médecin Généraliste', 'Gastro-entérologue'],
    'alginate':                               ['Médecin Généraliste', 'Gastro-entérologue'],
    'salbutamol':                             ['Médecin Généraliste', 'Pneumologue', 'Pédiatre', 'Urgentiste'],
    'desloratadine':                          ['Médecin Généraliste', 'Allergologue', 'ORL', 'Dermatologue'],
    'caféine':                                ['Médecin Généraliste', 'Urgentiste'],
    'codéine':                                ['Médecin Généraliste', 'Urgentiste', 'Orthopédiste'],
}

# Familles thérapeutiques pour clustering auto
DCI_FAMILLE = {
    'azithromycine':                    'Anti-infectieux',
    'clarithromycine':                  'Anti-infectieux',
    'amoxicilline':                     'Anti-infectieux',
    'amoxicilline/acide clavulanique':  'Anti-infectieux',
    'amoxicilline acide clavulanique':  'Anti-infectieux',
    'ciprofloxacine':                   'Anti-infectieux',
    'métronidazole':                    'Anti-infectieux',
    'metronidazole':                    'Anti-infectieux',
    'diclofénac':                       'Douleur & Inflammation',
    'diclofenac':                       'Douleur & Inflammation',
    'ibuprofène':                       'Douleur & Inflammation',
    'ibuprofene':                       'Douleur & Inflammation',
    'paracétamol':                      'Douleur & Inflammation',
    'paracetamol':                      'Douleur & Inflammation',
    'prednisolone':                     'Douleur & Inflammation',
    'oméprazole':                       'Digestif',
    'omeprazole':                       'Digestif',
    'mébévérine':                       'Digestif',
    'mebeverine':                       'Digestif',
    'phloroglucinol':                   'Digestif',
    'alginate de sodium':               'Digestif',
    'alginate':                         'Digestif',
    'salbutamol':                       'Respiratoire',
    'desloratadine':                    'Allergie',
    'codéine':                          'Douleur & Inflammation',
    'caféine':                          'Douleur & Inflammation',
}

STATUT_ORDRE = {'star': 0, 'vache': 1, 'complement': 2}
STATUT_LABELS = {'star': '⭐ Star', 'vache': '🐄 Vache à lait', 'complement': '➕ Complément'}


def get_famille(dci):
    d = dci.lower().strip()
    for key, famille in DCI_FAMILLE.items():
        if key in d:
            return famille
    return 'Autre'


def get_cibles(dci):
    d = dci.lower().strip()
    for key, cibles in DCI_CIBLES.items():
        if key in d:
            return cibles
    return ['Médecin Généraliste']


def proposer_repartition(produits, nb_gammes):
    """
    Repartit automatiquement les produits par famille thérapeutique.
    Retourne liste de gammes avec leurs produits.
    """
    # Grouper par famille
    familles_map = {}
    for p in produits:
        f = get_famille(p['dci'])
        if f not in familles_map:
            familles_map[f] = []
        familles_map[f].append(p['nom'])

    familles = list(familles_map.keys())

    gammes = []
    for i in range(nb_gammes):
        nom = familles[i] if i < len(familles) else f'Gamme {i+1}'
        gammes.append({'nom': nom, 'produits': []})

    # Affecter chaque produit à sa gamme
    for p in produits:
        f = get_famille(p['dci'])
        idx = familles.index(f) if f in familles else 0
        idx = min(idx, nb_gammes - 1)
        gammes[idx]['produits'].append(p['nom'])
        p['gamme_idx'] = idx

    return gammes


def calculer_cibles_gamme(produits_gamme, store_specialites, store_medecins):
    """
    Calcule les spécialités cibles d'une gamme avec leur poids réel
    basé sur les effectifs de data.xlsx.
    Le MG sera naturellement dominant car il est le plus nombreux.
    """
    # Collecter toutes les cibles des produits de la gamme
    toutes_cibles = set()
    for p in produits_gamme:
        for c in get_cibles(p['dci']):
            toutes_cibles.add(c)

    if not store_medecins:
        return [(c, 0) for c in sorted(toutes_cibles)]

    # Compter les médecins par spécialité dans store
    # Normaliser les noms pour matcher
    nb_par_spec = {}
    for m in store_medecins:
        spec = m['specialite'].strip()
        nb_par_spec[spec] = nb_par_spec.get(spec, 0) + 1

    # Matcher cibles DCI avec spécialités réelles du store
    cibles_poids = []
    for cible in toutes_cibles:
        # Chercher correspondance approximative
        nb = 0
        cible_lower = cible.lower()
        for spec, count in nb_par_spec.items():
            spec_lower = spec.lower()
            # Match si l'un contient l'autre ou partage des mots clés
            if (cible_lower in spec_lower or spec_lower in cible_lower or
                    any(mot in spec_lower for mot in cible_lower.split() if len(mot) > 4)):
                nb += count
        cibles_poids.append((cible, nb))

    # Trier par poids décroissant
    cibles_poids.sort(key=lambda x: x[1], reverse=True)
    return cibles_poids


def trier_produits_gamme(produits_gamme):
    """Trie les produits par statut : Star → Vache → Complément."""
    return sorted(produits_gamme, key=lambda p: STATUT_ORDRE.get(p.get('statut', 'complement'), 2))
