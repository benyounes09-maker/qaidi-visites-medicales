"""
core/data.py — Source unique de données.

Lit data.xlsx une seule fois.
Colonnes attendues (détectées dynamiquement) :
  submissionNumber | nom-prenom | Specialite | Secteur | Structure |
  Potentiel | Frequence | Ville | BriqueIMS | DSM
"""

import openpyxl
from core.config    import POTENTIELS, STRUCTURES_PRIVEES
from core.logger    import log
from core.validator import valider_fichier

# Mapping clé interne → variantes possibles dans le fichier (insensible casse/espaces)
_COL_NAMES = {
    'submission': ['submissionnumber', 'submission_number', 'submission'],
    'nom':        ['nom-prenom', 'nom_prenom', 'nomprenom'],
    'specialite': ['specialite'],
    'secteur':    ['secteur'],
    'structure':  ['structure'],
    'potentiel':  ['potentiel'],
    'frequence':  ['frequence'],
    'residence':  ['residence'],
    'ville':      ['ville'],
    'brique':     ['briqueims', 'brique_ims', 'brique'],
    'dsm':        ['dsm'],
}


class DataStore:
    """Singleton de données — tout lu dynamiquement depuis data.xlsx."""

    def __init__(self):
        self.path        = None
        self.medecins    = []
        self.dsms        = []
        self.specialites = []
        self.structures  = []
        self.results_dim = {}   # résultats Dimensionnement stockés ici pour partage
        self._cols       = {}

    def charger(self, path):
        log.info(f"Chargement fichier : {path}")

        # ── Validation préalable ──────────────────────────────────────────────
        rapport = valider_fichier(path)
        for w in rapport['warnings']:
            log.warning(f"Import | {w}")
        for e in rapport['bloquant']:
            log.error(f"Import BLOQUANT | {e}")

        if not rapport['ok']:
            raise ValueError(rapport['resume'])

        if rapport['warnings']:
            # On stocke les warnings pour que l'UI puisse les afficher
            self._warnings_import = rapport['warnings']
        else:
            self._warnings_import = []

        wb   = openpyxl.load_workbook(path)
        ws   = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            raise ValueError("Fichier vide")

        header    = rows[0]
        self._cols = {}
        for i, h in enumerate(header):
            if h:
                h_norm = str(h).strip().lower().replace('-', '').replace('_', '').replace(' ', '')
                for key, variants in _COL_NAMES.items():
                    for v in variants:
                        if h_norm == v.lower().replace('-', '').replace('_', '').replace(' ', ''):
                            self._cols[key] = i
                            break

        required = ['nom', 'specialite', 'structure', 'potentiel', 'brique', 'dsm']
        missing  = [k for k in required if k not in self._cols]
        if missing:
            raise ValueError(f"Colonnes manquantes dans data.xlsx : {missing}")

        self.path        = path
        self.medecins    = []
        self.results_dim = {}

        for row_idx, r in enumerate(rows[1:]):
            dsm  = self._val(r, 'dsm')
            nom  = self._val(r, 'nom')
            spec = self._val(r, 'specialite')
            pot  = self._val(r, 'potentiel')
            if not all([dsm, nom, spec, pot]):
                continue

            freq = self._val(r, 'frequence')
            try:
                freq = int(freq) if freq else 1
            except (ValueError, TypeError):
                freq = 1

            structure = self._val(r, 'structure') or ''

            submission = self._val(r, 'submission')
            med_id = submission if submission else str(row_idx)

            residence = (self._val(r, 'residence') or 'R').strip().upper()
            if residence not in ('R', 'HR'):
                residence = 'R'

            self.medecins.append({
                '_id':        med_id,
                'id_medecin': med_id,
                'nom':        nom,
                'specialite': spec,
                'potentiel':  pot,
                'secteur':    self._val(r, 'secteur') or '',
                'structure':  structure,
                'ville':      self._val(r, 'ville') or '',
                'brique':     self._val(r, 'brique') or '',
                'dsm':        dsm,
                'frequence':  freq,
                'residence':  residence,
                'prive':      structure in STRUCTURES_PRIVEES,
                'hors_ville': residence == 'HR',
            })

        self.dsms        = sorted(set(m['dsm']        for m in self.medecins))
        self.specialites = sorted(set(m['specialite'] for m in self.medecins))
        self.structures  = sorted(set(m['structure']  for m in self.medecins))

        log.info(
            f"Chargement OK — {len(self.medecins)} médecins valides | "
            f"{len(self.dsms)} DSM(s) | {len(self.specialites)} spécialité(s)"
        )

    def _val(self, row, key):
        idx = self._cols.get(key)
        if idx is None or idx >= len(row):
            return None
        v = row[idx]
        return str(v).strip() if v is not None else None

    # ── Filtrage ──────────────────────────────────────────────────────────────
    def filtrer(self, dsm=None, specs=None, structures_exclues=None, potentiels=None):
        exclus = structures_exclues or set()
        result = []
        for m in self.medecins:
            if dsm        and m['dsm']        != dsm:            continue
            if specs      and m['specialite'] not in specs:      continue
            if exclus     and m['structure']  in exclus:         continue
            if potentiels and m['potentiel']  not in potentiels: continue
            result.append(m)
        return result

    # ── Agrégation Dimensionnement ────────────────────────────────────────────
    def agreger(self, specs_filtre=None, structures_exclues=None):
        """
        {dsm: {potentiel: {specialite: nb_visites_cycle}}}
        Poids = fréquence individuelle du médecin.
        """
        exclus = structures_exclues or set()
        result = {}
        for m in self.medecins:
            if specs_filtre and m['specialite'] not in specs_filtre: continue
            if exclus       and m['structure']  in exclus:           continue
            dsm  = m['dsm']
            pot  = m['potentiel']
            spec = m['specialite']
            if dsm not in result:
                result[dsm] = {p: {} for p in POTENTIELS}
            if pot not in result[dsm]:
                result[dsm][pot] = {}
            result[dsm][pot][spec] = result[dsm][pot].get(spec, 0) + m['frequence']
        return result

    # ── Briques IMS pour Tournée ──────────────────────────────────────────────
    def briques_par_dsm(self, dsm, specs=None, structures_exclues=None):
        """
        [{brique, medecins[], nb_total, nb_prive, nb_non_prive, charge_visites, ville}]
        charge_visites = somme des fréquences = charge réelle de travail.
        """
        med    = self.filtrer(dsm=dsm, specs=specs, structures_exclues=structures_exclues)
        briques = {}
        for m in med:
            b = m['brique']
            if not b:
                continue
            if b not in briques:
                briques[b] = {
                    'brique':         b,
                    'medecins':       [],
                    'nb_total':       0,
                    'nb_prive':       0,
                    'nb_non_prive':   0,
                    'charge_visites': 0,
                    'ville':          m['ville'],
                }
            briques[b]['medecins'].append(m)
            briques[b]['nb_total']       += 1
            briques[b]['charge_visites'] += m['frequence']
            if m['prive']:
                briques[b]['nb_prive']     += 1
            else:
                briques[b]['nb_non_prive'] += 1

        return list(briques.values())


# Instance globale partagée entre tous les modules
store = DataStore()