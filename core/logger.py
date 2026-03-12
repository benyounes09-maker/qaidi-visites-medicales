"""
core/logger.py — Logging centralisé de l'application.

Écrit dans app.log (même dossier que main.py) et dans la console.
Usage :
    from core.logger import log
    log.info("Fichier chargé : 1200 médecins")
    log.warning("Potentiel inconnu 'X' — ligne 42 ignorée")
    log.error("Colonne DSM manquante", exc_info=True)
"""

import logging
import os
import sys
from datetime import datetime

# ── Chemin du fichier log ──────────────────────────────────────────────────────
_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_LOG_PATH = os.path.join(_BASE, "app.log")

# ── Format ────────────────────────────────────────────────────────────────────
_FMT  = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATEFMT = "%Y-%m-%d %H:%M:%S"

# ── Création du logger root de l'application ──────────────────────────────────
log = logging.getLogger("BQ")
log.setLevel(logging.DEBUG)

if not log.handlers:
    # Fichier — tout (DEBUG+)
    fh = logging.FileHandler(_LOG_PATH, encoding="utf-8", mode="a")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(_FMT, _DATEFMT))
    log.addHandler(fh)

    # Console — WARNING+ seulement (ne pas polluer stdout en prod)
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.WARNING)
    ch.setFormatter(logging.Formatter(_FMT, _DATEFMT))
    log.addHandler(ch)

log.info("=" * 60)
log.info(f"Session démarrée — BQ Visites Médicales")
log.info("=" * 60)
