"""
core/validator.py — Validation du fichier data.xlsx avant chargement.

Retourne un rapport détaillé : erreurs bloquantes + avertissements.
Usage :
    from core.validator import valider_fichier
    rapport = valider_fichier(path)
    if rapport['bloquant']:
        raise ValueError(rapport['resume'])
"""

import openpyxl
from core.config import POTENTIELS

# Colonnes obligatoires
COLONNES_REQUISES = ['nom', 'specialite', 'structure', 'potentiel', 'brique', 'dsm']
COLONNES_OPTIONNELLES = ['frequence', 'ville', 'secteur']

# Mapping colonnes (même logique que data.py)
_COL_NAMES = {
    'nom':        ['nom-prenom', 'nom_prenom', 'nomprenom'],
    'specialite': ['specialite'],
    'secteur':    ['secteur'],
    'structure':  ['structure'],
    'potentiel':  ['potentiel'],
    'frequence':  ['frequence'],
    'ville':      ['ville'],
    'brique':     ['briqueims', 'brique_ims', 'brique'],
    'dsm':        ['dsm'],
}

POTENTIELS_VALIDES = set(POTENTIELS)  # {'A', 'Ad', 'B', 'C'}


def _detecter_colonnes(header):
    cols = {}
    for i, h in enumerate(header):
        if h:
            h_norm = str(h).strip().lower().replace('-', '').replace('_', '').replace(' ', '')
            for key, variants in _COL_NAMES.items():
                for v in variants:
                    if h_norm == v.lower().replace('-', '').replace('_', '').replace(' ', ''):
                        cols[key] = i
                        break
    return cols


def valider_fichier(path):
    """
    Valide le fichier data.xlsx.
    Retourne un dict :
      {
        'ok':         bool,        # False si erreur bloquante
        'bloquant':   [str],       # erreurs qui empêchent le chargement
        'warnings':   [str],       # anomalies non bloquantes
        'stats':      dict,        # nb lignes, nb ignorées, nb médecins valides...
        'resume':     str,         # message synthétique
      }
    """
    rapport = {
        'ok':       True,
        'bloquant': [],
        'warnings': [],
        'stats':    {},
        'resume':   '',
    }

    # ── 1. Ouverture du fichier ───────────────────────────────────────────────
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as e:
        rapport['bloquant'].append(f"Impossible d'ouvrir le fichier : {e}")
        rapport['ok'] = False
        rapport['resume'] = rapport['bloquant'][0]
        return rapport

    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    if not rows:
        rapport['bloquant'].append("Le fichier est vide.")
        rapport['ok'] = False
        rapport['resume'] = rapport['bloquant'][0]
        return rapport

    # ── 2. En-tête ────────────────────────────────────────────────────────────
    header = rows[0]
    cols   = _detecter_colonnes(header)

    manquantes = [c for c in COLONNES_REQUISES if c not in cols]
    if manquantes:
        rapport['bloquant'].append(
            f"Colonnes obligatoires manquantes : {manquantes}\n"
            f"Colonnes détectées : {list(cols.keys())}"
        )
        rapport['ok'] = False
        rapport['resume'] = rapport['bloquant'][0]
        return rapport

    if 'frequence' not in cols:
        rapport['warnings'].append("Colonne 'frequence' absente — valeur par défaut 1 utilisée pour tous les médecins.")
    if 'ville' not in cols:
        rapport['warnings'].append("Colonne 'ville' absente — la sectorisation géographique sera limitée.")

    # ── 3. Analyse ligne par ligne ────────────────────────────────────────────
    nb_total    = len(rows) - 1
    nb_ignores  = 0
    nb_valides  = 0
    potentiels_inconnus  = {}   # {valeur: nb_occurrences}
    frequences_invalides = 0
    briques_vides        = 0
    villes_vides         = 0
    dsms_trouves         = set()

    def val(row, key):
        idx = cols.get(key)
        if idx is None or idx >= len(row):
            return None
        v = row[idx]
        return str(v).strip() if v is not None else None

    for i, r in enumerate(rows[1:], start=2):
        dsm  = val(r, 'dsm')
        nom  = val(r, 'nom')
        spec = val(r, 'specialite')
        pot  = val(r, 'potentiel')

        # Ligne ignorée si champs critiques vides
        if not all([dsm, nom, spec, pot]):
            nb_ignores += 1
            continue

        nb_valides += 1
        dsms_trouves.add(dsm)

        # Potentiel inconnu
        if pot not in POTENTIELS_VALIDES:
            potentiels_inconnus[pot] = potentiels_inconnus.get(pot, 0) + 1

        # Fréquence
        freq_raw = val(r, 'frequence')
        if freq_raw:
            try:
                f = int(freq_raw)
                if f <= 0:
                    frequences_invalides += 1
            except (ValueError, TypeError):
                frequences_invalides += 1

        # Brique vide
        brique = val(r, 'brique')
        if not brique:
            briques_vides += 1

        # Ville vide
        if 'ville' in cols:
            ville = val(r, 'ville')
            if not ville:
                villes_vides += 1

    # ── 4. Vérifications globales ─────────────────────────────────────────────
    if nb_valides == 0:
        rapport['bloquant'].append(
            f"Aucune ligne valide trouvée sur {nb_total} lignes de données. "
            "Vérifiez que les colonnes DSM, Nom, Spécialité et Potentiel sont renseignées."
        )
        rapport['ok'] = False

    if potentiels_inconnus:
        detail = ", ".join(f"'{k}' ({v} fois)" for k, v in sorted(potentiels_inconnus.items()))
        rapport['warnings'].append(
            f"Potentiels non reconnus (attendu : A, Ad, B, C) : {detail}. "
            "Ces médecins seront inclus mais mal classifiés."
        )

    if frequences_invalides > 0:
        rapport['warnings'].append(
            f"{frequences_invalides} fréquence(s) invalide(s) ou ≤ 0 — valeur 1 appliquée."
        )

    if briques_vides > 0:
        pct = round(briques_vides / nb_valides * 100, 1) if nb_valides else 0
        msg = f"{briques_vides} médecin(s) sans Brique IMS ({pct}%)."
        if pct > 20:
            rapport['bloquant'].append(
                msg + " Taux trop élevé — la sectorisation sera incorrecte. "
                "Complétez les briques IMS avant de continuer."
            )
            rapport['ok'] = False
        else:
            rapport['warnings'].append(msg + " Ces médecins seront ignorés dans la sectorisation.")

    if nb_ignores > 0:
        pct = round(nb_ignores / nb_total * 100, 1) if nb_total else 0
        rapport['warnings'].append(
            f"{nb_ignores} ligne(s) ignorée(s) sur {nb_total} ({pct}%) — "
            "champs obligatoires manquants (DSM, Nom, Spécialité ou Potentiel)."
        )

    if villes_vides > 0:
        rapport['warnings'].append(
            f"{villes_vides} médecin(s) sans ville renseignée — "
            "impact possible sur la sectorisation hors-ville."
        )

    # ── 5. Stats ──────────────────────────────────────────────────────────────
    rapport['stats'] = {
        'nb_total':   nb_total,
        'nb_valides': nb_valides,
        'nb_ignores': nb_ignores,
        'nb_dsms':    len(dsms_trouves),
        'dsms':       sorted(dsms_trouves),
    }

    # ── 6. Résumé ─────────────────────────────────────────────────────────────
    if rapport['bloquant']:
        rapport['resume'] = "ERREUR BLOQUANTE :\n" + "\n".join(rapport['bloquant'])
    elif rapport['warnings']:
        rapport['resume'] = (
            f"Fichier chargeable avec {len(rapport['warnings'])} avertissement(s).\n"
            + "\n".join(f"⚠ {w}" for w in rapport['warnings'])
        )
    else:
        rapport['resume'] = (
            f"Fichier valide — {nb_valides} médecins, "
            f"{len(dsms_trouves)} DSM(s)."
        )

    return rapport
