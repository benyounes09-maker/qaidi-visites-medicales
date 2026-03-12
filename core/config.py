"""
core/config.py — Constantes globales de l'application.
Aucune valeur métier hardcodée ici — uniquement UI et defaults ajustables.
"""

# ── Identité ──────────────────────────────────────────────────────────────────
APP_NAME    = "Qaidi - Visites Médicales"
APP_VERSION = "3.3.0"

# ── Couleurs UI ───────────────────────────────────────────────────────────────
COLOR_PRIMARY = "#1F4E79"
COLOR_BG      = "#F5F7FA"
COLOR_ACCENT  = "#E8F0FE"
COLORS_HEADER = "#2E75B6"

COLORS_GAMME = [
    "#2E75B6", "#375623", "#7B3F00", "#843C0C",
    "#4B2770", "#C00000", "#0070C0", "#1F4E79",
]

LETTRES_GAMME = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")

# ── Structures ────────────────────────────────────────────────────────────────
# Structures exclues par défaut du planning tournée
STRUCTURES_EXCLUES_DEFAULT = {"CHU", "Militaire", "Gendarmerie Royale"}

# Structures privées (rendement normal : 1 médecin = 1 slot visite)
STRUCTURES_PRIVEES = {"Cabinet Privé", "Clinique"}

# Structures non-privées incluses (rendement groupé)
STRUCTURES_NON_PRIVEES = {"Hôpital", "Centre de Santé", "C.N.S.S"}

# Coefficient rendement non-privé : 1 passage = X médecins visités
# Ex: 0.17 → un passage hôpital de 2h dans une journée de 8h visite ~12 médecins
COEFF_NON_PRIVE_DEFAULT = 6  # 1 slot non-privé = 6 médecins visités

# ── Potentiels ────────────────────────────────────────────────────────────────
POTENTIELS = ("A", "Ad", "B", "C")

# Niveaux C pour scénarios dimensionnement
NIVEAUX_C = [50, 60, 70, 80, 90, 100]

# ── Paramètres Dimensionnement — defaults ─────────────────────────────────────
DEFAULT_PCT_A_2V    = 20    # % médecins A visités 2x par cycle
DEFAULT_PCT_C       = 50    # % médecins C ciblés
DEFAULT_VISITES_JOUR = 12   # visites par jour
DEFAULT_NB_SEMAINES  = 6    # semaines par cycle
DEFAULT_JOURS_SEMAINE= 5    # jours ouvrés par semaine
DEFAULT_TAUX_GLOBAL  = 100  # taux couverture global %


# ── Paramètres Tournée — defaults ─────────────────────────────────────────────
DEFAULT_RATIO_PRIVE    = 60  # % minimum de médecins privés dans le portefeuille

# ── Paramètres Planning ────────────────────────────────────────────────────────
MAX_PCT_A_PAR_JOUR = 0.30   # max 30% de médecins A par journée
