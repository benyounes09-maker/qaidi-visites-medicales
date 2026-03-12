"""
modules/tournee/export.py
Export Excel professionnel des plannings de tournée.

Structure :
- "Récapitulatif"       : synthèse globale tous délégués toutes gammes
- "Synthese_GA" ...     : synthèse chiffrée par gamme
- "Pf_GA_D1" ...        : portefeuille nominatif par délégué
- "Plan_GA_D1" ...      : planning 6 semaines (liste médecins par semaine)
"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from core.config import COLORS_GAMME


# ── Styles ────────────────────────────────────────────────────────────────────

def _border(color="CCCCCC"):
    s = Side(style="thin", color=color)
    return Border(left=s, right=s, top=s, bottom=s)

def _fill(hex_color):
    return PatternFill("solid", fgColor=hex_color.replace("#", ""))

def _style(cell, bold=False, fg="000000", bg=None, size=9,
           h="left", wrap=False, italic=False, border=True, v="center"):
    cell.font      = Font(bold=bold, color=fg.replace("#", ""), size=size, italic=italic)
    cell.alignment = Alignment(horizontal=h, vertical=v, wrap_text=wrap)
    if bg:
        cell.fill  = _fill(bg)
    if border:
        cell.border = _border()


# ── Couleurs ──────────────────────────────────────────────────────────────────
C_DARK  = "1F4E79"
C_MED   = "2E75B6"
C_LIGHT = "D6E4F0"
C_PRIVE = "E8F8F0"
C_NPRIV = "EEF2FF"
C_VIDE  = "F8F8F8"
C_WARN  = "FFF2CC"
C_A     = "FFE0B2"
C_B     = "E3F2FD"
C_C     = "F3E5F5"
C_AD    = "FCE4EC"
C_WHITE = "FFFFFF"
C_ZEBRA = "F5F9FF"
C_GREEN = "E2EFDA"

COULEUR_POT = {'A': C_A, 'Ad': C_AD, 'B': C_B, 'C': C_C}


# ── Helper : agrégation semaine ───────────────────────────────────────────────

def _visites_semaine(planning, s, nb_jours=5):
    """Retourne la liste agrégée de toutes les visites de la semaine s."""
    visites = []
    for j in range(1, nb_jours + 1):
        visites += planning['semaines'].get(f"S{s}", {}).get(f"J{j}", [])
    return visites


# ── Récapitulatif global ───────────────────────────────────────────────────────

def _feuille_recap(wb, plannings_par_gamme, portefeuilles_par_gamme, dsm, nb_semaines):
    ws = wb.create_sheet(title="Récapitulatif", index=0)

    # Titre
    ws.merge_cells("A1:K1")
    c = ws.cell(1, 1, f"Récapitulatif Plan de Tournée — DSM : {dsm}")
    _style(c, bold=True, fg=C_WHITE, bg=C_DARK, size=12, h="center", border=False)
    ws.row_dimensions[1].height = 24

    # En-têtes
    headers = ["Gamme", "Délégué", "Briques en ville", "Briques hors-ville",
               "Nb médecins", "Charge brute", "Charge eff.",
               "Visites/sem. moy.", "Ratio privé %", "Jours dép.", "Avert."]
    for col, h in enumerate(headers, 1):
        c = ws.cell(2, col, h)
        _style(c, bold=True, fg=C_WHITE, bg=C_MED, size=9, h="center")
    ws.row_dimensions[2].height = 16

    row = 3
    totaux = {'medecins': 0, 'charge_brute': 0, 'charge_eff': 0, 'visites': 0}

    for g_idx, (gamme_nom, plannings) in enumerate(plannings_par_gamme.items()):
        gdata         = portefeuilles_par_gamme.get(gamme_nom, {})
        portefeuilles = gdata.get('portefeuilles', [])

        for planning in plannings:
            del_num = planning['delegue']
            stats   = planning.get('stats', {})
            pf      = next((p for p in portefeuilles if p['delegue'] == del_num), {})
            warning = pf.get('warning')
            bg_row  = C_WARN if warning else (C_WHITE if row % 2 == 0 else C_ZEBRA)

            nb_vis_total = sum(len(_visites_semaine(planning, s)) for s in range(1, nb_semaines + 1))
            vis_sem_moy  = round(nb_vis_total / nb_semaines, 1) if nb_semaines else 0

            totaux['medecins']     += stats.get('nb_medecins', 0)
            totaux['charge_brute'] += pf.get('charge', 0)
            totaux['charge_eff']   += pf.get('charge_effective', 0)
            totaux['visites']      += nb_vis_total

            vals = [
                f"Gamme {gamme_nom}",
                f"Délégué {del_num}",
                ", ".join(pf.get('briques_ville', [])),
                ", ".join(pf.get('briques_hors_v', [])),
                stats.get('nb_medecins', 0),
                pf.get('charge', 0),
                pf.get('charge_effective', 0),
                vis_sem_moy,
                f"{pf.get('ratio_prive', 0)}%",
                f"{pf.get('jours_deplacement', 0)}j",
                "⚠" if warning else "",
            ]
            for col, val in enumerate(vals, 1):
                c = ws.cell(row, col, val)
                _style(c, bg=bg_row, h="center" if col > 4 else "left")
                if warning and col == 11:
                    c.font = Font(bold=True, color="C00000", size=9)
            row += 1

    # Ligne totaux
    ws.cell(row, 1, "TOTAL").font = Font(bold=True, size=9)
    ws.cell(row, 1).fill = _fill(C_LIGHT)
    for col, val in [(5, totaux['medecins']), (6, totaux['charge_brute']),
                     (7, totaux['charge_eff']),
                     (8, round(totaux['visites'] / nb_semaines, 1) if nb_semaines else 0)]:
        c = ws.cell(row, col, val)
        _style(c, bold=True, bg=C_LIGHT, h="center")

    for col, w in enumerate([14, 12, 32, 32, 12, 12, 12, 14, 12, 10, 8], 1):
        ws.column_dimensions[get_column_letter(col)].width = w


# ── Synthèse par gamme ────────────────────────────────────────────────────────

def _feuille_synthese_gamme(wb, gamme_nom, plannings, portefeuilles, dsm, nb_semaines, g_idx):
    gc      = COLORS_GAMME[g_idx % len(COLORS_GAMME)].replace("#", "")
    ws_name = f"Synthese_G{gamme_nom}"[:31]
    ws      = wb.create_sheet(title=ws_name)

    # Titre
    ws.merge_cells(f"A1:{get_column_letter(3 + nb_semaines)}1")
    c = ws.cell(1, 1, f"Synthèse Gamme {gamme_nom} — DSM : {dsm}")
    _style(c, bold=True, fg=C_WHITE, bg=gc, size=12, h="center", border=False)
    ws.row_dimensions[1].height = 24

    # En-têtes
    sem_headers = [f"S{s} visites" for s in range(1, nb_semaines + 1)]
    headers = ["Délégué", "Nb médecins", "Charge eff.", "Ratio privé %"] + sem_headers + ["Total visites"]
    for col, h in enumerate(headers, 1):
        c = ws.cell(2, col, h)
        _style(c, bold=True, fg=C_WHITE, bg=gc, size=9, h="center")
    ws.row_dimensions[2].height = 16

    totaux_sem = [0] * nb_semaines
    row = 3

    for planning in plannings:
        del_num  = planning['delegue']
        stats    = planning.get('stats', {})
        pf       = next((p for p in portefeuilles if p['delegue'] == del_num), {})
        bg_row   = C_WHITE if row % 2 == 0 else C_ZEBRA

        vis_par_sem = [len(_visites_semaine(planning, s)) for s in range(1, nb_semaines + 1)]
        for i, v in enumerate(vis_par_sem):
            totaux_sem[i] += v

        vals = [
            f"Délégué {del_num}",
            stats.get('nb_medecins', 0),
            pf.get('charge_effective', 0),
            f"{pf.get('ratio_prive', 0)}%",
        ] + vis_par_sem + [sum(vis_par_sem)]

        for col, val in enumerate(vals, 1):
            c = ws.cell(row, col, val)
            _style(c, bg=bg_row, h="center" if col > 1 else "left")
        row += 1

    # Ligne totaux gamme
    ws.cell(row, 1, f"TOTAL Gamme {gamme_nom}").font = Font(bold=True, size=9)
    ws.cell(row, 1).fill = _fill(C_LIGHT)
    for i, val in enumerate(totaux_sem):
        c = ws.cell(row, 5 + i, val)
        _style(c, bold=True, bg=C_LIGHT, h="center")
    c = ws.cell(row, 5 + nb_semaines, sum(totaux_sem))
    _style(c, bold=True, bg=C_LIGHT, h="center")

    # Largeurs
    ws.column_dimensions["A"].width = 14
    for col in range(2, 5 + nb_semaines + 1):
        ws.column_dimensions[get_column_letter(col)].width = 13


# ── Portefeuille nominatif ────────────────────────────────────────────────────

def _feuille_portefeuille(wb, gamme_nom, planning, portefeuille, dsm, g_idx):
    del_num = planning['delegue']
    ws_name = f"Pf_G{gamme_nom}_D{del_num}"[:31]
    ws      = wb.create_sheet(title=ws_name)
    gc      = COLORS_GAMME[g_idx % len(COLORS_GAMME)].replace("#", "")

    ws.merge_cells("A1:G1")
    c = ws.cell(1, 1, f"Portefeuille — DSM {dsm} — Gamme {gamme_nom} — Délégué {del_num}")
    _style(c, bold=True, fg=C_WHITE, bg=gc, size=11, h="center", border=False)
    ws.row_dimensions[1].height = 22

    nb_med   = len(portefeuille.get('medecins', []))
    pf_stats = (
        f"Médecins : {nb_med}   |   "
        f"Privés : {portefeuille.get('nb_prive', 0)} ({portefeuille.get('ratio_prive', 0)}%)   |   "
        f"Charge brute : {portefeuille.get('charge', 0)}   |   "
        f"Charge effective : {portefeuille.get('charge_effective', 0)}   |   "
        f"Jours déplacement : {portefeuille.get('jours_deplacement', 0)}j"
    )
    ws.merge_cells("A2:G2")
    c = ws.cell(2, 1, pf_stats)
    _style(c, italic=True, fg="375623", size=9, border=False)
    ws.row_dimensions[2].height = 16

    headers = ["Nom", "Spécialité", "Structure", "Potentiel", "Fréquence", "Brique IMS", "Ville"]
    for col, h in enumerate(headers, 1):
        c = ws.cell(3, col, h)
        _style(c, bold=True, fg=C_WHITE, bg=C_MED, h="center")
    ws.row_dimensions[3].height = 16

    ordre_pot = {'A': 0, 'Ad': 1, 'B': 2, 'C': 3}
    medecins  = sorted(portefeuille.get('medecins', []),
                       key=lambda m: (ordre_pot.get(m['potentiel'], 9), m['nom']))

    for row_idx, m in enumerate(medecins, 4):
        bg   = COULEUR_POT.get(m['potentiel'], C_WHITE)
        vals = [m['nom'], m['specialite'], m['structure'],
                m['potentiel'], m['frequence'], m['brique'], m['ville']]
        for col, val in enumerate(vals, 1):
            c = ws.cell(row_idx, col, val)
            _style(c, bg=bg)

    for col, w in enumerate([32, 22, 18, 10, 10, 22, 18], 1):
        ws.column_dimensions[get_column_letter(col)].width = w


# ── Planning par semaine ──────────────────────────────────────────────────────

def _feuille_planning_semaine(wb, gamme_nom, planning, portefeuille, dsm, nb_semaines, g_idx):
    """
    Une feuille par délégué.
    Colonnes fixes : Nom | Spécialité | Potentiel | Brique | Ville | Passage
    Une ligne par visite, groupées par semaine avec en-tête de section.
    """
    del_num = planning['delegue']
    ws_name = f"Plan_G{gamme_nom}_D{del_num}"[:31]
    ws      = wb.create_sheet(title=ws_name)
    gc      = COLORS_GAMME[g_idx % len(COLORS_GAMME)].replace("#", "")

    # Titre
    ws.merge_cells("A1:F1")
    c = ws.cell(1, 1, f"Planning Semaines — DSM {dsm} — Gamme {gamme_nom} — Délégué {del_num}")
    _style(c, bold=True, fg=C_WHITE, bg=gc, size=11, h="center", border=False)
    ws.row_dimensions[1].height = 22

    # Stats résumé
    nb_vis_total = sum(len(_visites_semaine(planning, s)) for s in range(1, nb_semaines + 1))
    ws.merge_cells("A2:F2")
    c = ws.cell(2, 1,
        f"Médecins : {planning['stats'].get('nb_medecins', 0)}   |   "
        f"Total visites cycle : {nb_vis_total}   |   "
        f"Moy./semaine : {round(nb_vis_total / nb_semaines, 1) if nb_semaines else 0}   |   "
        f"Ratio privé : {portefeuille.get('ratio_prive', 0)}%   |   "
        f"Jours dépl. : {portefeuille.get('jours_deplacement', 0)}j"
    )
    _style(c, italic=True, fg=C_DARK, size=9, border=False)
    ws.row_dimensions[2].height = 14

    # Colonnes fixes
    col_headers = ["Nom", "Spécialité", "Potentiel", "Brique IMS", "Ville", "Passage"]
    col_widths   = [32, 22, 10, 22, 18, 10]

    row = 3
    for s in range(1, nb_semaines + 1):
        visites = _visites_semaine(planning, s)
        nb_v    = len(visites)
        nb_p    = sum(1 for v in visites if v.get('prive'))
        nb_a    = sum(1 for v in visites if v.get('potentiel') == 'A')

        # En-tête semaine
        ws.merge_cells(f"A{row}:F{row}")
        c = ws.cell(row, 1,
            f"Semaine {s}  —  {nb_v} visites  |  {nb_a} A  |  {nb_p} privés / {nb_v - nb_p} non privés"
        )
        _style(c, bold=True, fg=C_WHITE, bg=C_DARK, size=10, h="left", border=False)
        ws.row_dimensions[row].height = 18
        row += 1

        if not visites:
            ws.merge_cells(f"A{row}:F{row}")
            c = ws.cell(row, 1, "— Aucune visite planifiée —")
            _style(c, italic=True, fg="888888", bg=C_VIDE, h="center")
            row += 1
            continue

        # En-têtes colonnes
        for col, h in enumerate(col_headers, 1):
            c = ws.cell(row, col, h)
            _style(c, bold=True, fg=C_WHITE, bg=C_MED, h="center", size=9)
        ws.row_dimensions[row].height = 15
        row += 1

        # Trier : A → Ad → B → C, puis brique, puis nom
        ordre_pot = {'A': 0, 'Ad': 1, 'B': 2, 'C': 3}
        visites_triees = sorted(visites,
            key=lambda v: (ordre_pot.get(v.get('potentiel', 'C'), 9),
                           v.get('brique', ''), v.get('nom', '')))

        for v in visites_triees:
            pot    = v.get('potentiel', '')
            bg_row = COULEUR_POT.get(pot, C_WHITE)
            # Alterner légèrement pour lisibilité dans le même potentiel
            vals   = [
                v.get('nom', ''),
                v.get('specialite', ''),
                pot,
                v.get('brique', ''),
                v.get('ville', ''),
                f"P{v.get('passage', 1)}{'  ★bonus' if v.get('bonus') else ''}",
            ]
            for col, val in enumerate(vals, 1):
                c = ws.cell(row, col, val)
                _style(c, bg=bg_row, h="center" if col in (3, 6) else "left", size=9)
            row += 1

        # Ligne vide entre semaines
        row += 1

    # Largeurs colonnes
    for col, w in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(col)].width = w


# ── Point d'entrée ────────────────────────────────────────────────────────────

def exporter_planning_excel(plannings_par_gamme, portefeuilles_par_gamme,
                             dsm, params, path):
    """
    plannings_par_gamme     : {gamme: [planning_del, ...]}   — depuis planning.py
    portefeuilles_par_gamme : {gamme: {portefeuilles: [...]}} — depuis sectorisation.py
    dsm                     : str
    params                  : dict avec nb_semaines, visites_jour
    path                    : chemin fichier .xlsx
    """
    wb          = openpyxl.Workbook()
    nb_semaines = params.get('nb_semaines', 6)
    wb.remove(wb.active)

    # 1. Récapitulatif global
    _feuille_recap(wb, plannings_par_gamme, portefeuilles_par_gamme, dsm, nb_semaines)

    # 2. Par gamme : synthèse gamme + portefeuille + planning semaine par délégué
    for g_idx, (gamme_nom, plannings) in enumerate(plannings_par_gamme.items()):
        gdata         = portefeuilles_par_gamme.get(gamme_nom, {})
        portefeuilles = gdata.get('portefeuilles', [])

        _feuille_synthese_gamme(wb, gamme_nom, plannings, portefeuilles,
                                dsm, nb_semaines, g_idx)

        for planning in plannings:
            del_num = planning['delegue']
            pf      = next((p for p in portefeuilles if p['delegue'] == del_num), {})
            _feuille_portefeuille(wb, gamme_nom, planning, pf, dsm, g_idx)
            _feuille_planning_semaine(wb, gamme_nom, planning, pf, dsm, nb_semaines, g_idx)

    wb.save(path)
