"""
modules/dimensionnement/export.py
Export Excel du dimensionnement.
Repris de bq.py — adapté pour le nouveau calcul avec CHU.
"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils  import get_column_letter

from core.config import POTENTIELS


def exporter_excel(results, params, data, specialites, path):
    wb     = openpyxl.Workbook()
    gammes = params['gammes']

    def hdr(cell, color="1F4E79"):
        cell.font      = Font(bold=True, color="FFFFFF", name="Arial", size=10)
        cell.fill      = PatternFill("solid", start_color=color)
        cell.alignment = Alignment(horizontal="center", vertical="center")

    def brd():
        s = Side(style="thin", color="CCCCCC")
        return Border(left=s, right=s, top=s, bottom=s)

    COLORS = ["1F4E79","2E75B6","375623","7B3F00","843C0C","4B2770","C00000","0070C0"]

    # ── Feuille 1 : Résumé ────────────────────────────────────────────────────
    ws = wb.active
    ws.title = "Résumé"
    nb_cols = 1 + len(gammes) + 3  # DSM + del par gamme + Total + CHU + Couv
    ws.merge_cells(f"A1:{get_column_letter(nb_cols)}1")
    ws["A1"] = "Dimensionnement des Délégués Médicaux"
    ws["A1"].font      = Font(bold=True, size=14, color="1F4E79", name="Arial")
    ws["A1"].alignment = Alignment(horizontal="center")

    ws["A3"] = "Paramètres"
    ws["A3"].font = Font(bold=True, name="Arial")
    for i, (k, v) in enumerate([
        ("% Médecins A visités 2x", f"{params['pct_a_2v']}%"),
        ("% Médecins C ciblés",     f"{params['pct_c']}%"),
        ("Visites / jour",          params['visites_jour']),
        ("Jours / cycle",           params['nb_semaines'] * params.get('jours_semaine', 5)),
        ("Capacité / délégué",      f"{params['visites_jour'] * params['nb_semaines'] * params.get('jours_semaine', 5)} visites"),
        ("Structures exclues",      ", ".join(sorted(params.get('structures_exclues', set())))),
    ]):
        ws[f"A{4+i}"] = k
        ws[f"A{4+i}"].font = Font(name="Arial", size=9)
        ws[f"B{4+i}"] = v
        ws[f"B{4+i}"].font = Font(name="Arial", size=9, bold=True)

    r0 = 13
    headers_row = ["DSM"] + [f"Délég. {g['nom']}" for g in gammes] + ["Total terrain", "CHU proposé", "Total + CHU", "Couverture"]
    for col, h in enumerate(headers_row, 1):
        c = ws.cell(row=r0, column=col, value=h)
        hdr(c, COLORS[0])
        c.border = brd()

    all_r = list(results.values())
    avg   = sum(r['total_ceil'] for r in all_r) / len(all_r) if all_r else 0

    for i, (dsm, r) in enumerate(results.items()):
        row  = r0 + 1 + i
        vals = [dsm] + [r['gammes'][gi]['del_ceil'] for gi in range(len(gammes))]
        vals += [r['total_ceil'],
                 r['nb_del_chu'] if r['proposer_chu'] else 0,
                 r['total_avec_chu']]
        for col, v in enumerate(vals, 1):
            c = ws.cell(row=row, column=col, value=v)
            c.font      = Font(name="Arial", size=9)
            c.border    = brd()
            c.alignment = Alignment(horizontal="left" if col == 1 else "center")
            if col == len(vals) - 1 and r['total_ceil'] > avg * 1.2:
                c.fill = PatternFill("solid", start_color="FFE0E0")
            if r['proposer_chu'] and col == len(vals) - 1:
                c.fill = PatternFill("solid", start_color="FFF2CC")

        cov = ws.cell(row=row, column=len(vals) + 1, value=r['taux_couverture'] / 100)
        cov.number_format = '0.0%'
        cov.font          = Font(name="Arial", size=9)
        cov.alignment     = Alignment(horizontal="center")
        cov.border        = brd()

    # Ligne total
    rt = r0 + 1 + len(results)
    ws.cell(rt, 1, "TOTAL").font = Font(bold=True, name="Arial")
    for gi in range(len(gammes)):
        val = sum(r['gammes'][gi]['del_ceil'] for r in results.values())
        c   = ws.cell(rt, 2 + gi, val)
        c.font = Font(bold=True, name="Arial")
        c.fill = PatternFill("solid", start_color="D6E4F0")
        c.border = brd()
        c.alignment = Alignment(horizontal="center")
    for ci, val in enumerate([
        sum(r['total_ceil']    for r in results.values()),
        sum(r['nb_del_chu']    for r in results.values()),
        sum(r['total_avec_chu'] for r in results.values()),
    ], 2 + len(gammes)):
        c = ws.cell(rt, ci, val)
        c.font = Font(bold=True, name="Arial")
        c.fill = PatternFill("solid", start_color="D6E4F0")
        c.border = brd()
        c.alignment = Alignment(horizontal="center")

    tmv = sum(r['med_visites'] for r in results.values())
    tmt = sum(r['med_total']   for r in results.values())
    cov = ws.cell(rt, 2 + len(gammes) + 3, tmv / tmt if tmt else 0)
    cov.number_format = '0.0%'
    cov.font  = Font(bold=True, name="Arial")
    cov.fill  = PatternFill("solid", start_color="D6E4F0")
    cov.border = brd()
    cov.alignment = Alignment(horizontal="center")

    ws.column_dimensions['A'].width = 28
    for ci in range(2, 2 + len(gammes) + 5):
        ws.column_dimensions[get_column_letter(ci)].width = 15

    # ── Feuille 2 : Analyse Potentiel ─────────────────────────────────────────
    ws2 = wb.create_sheet("Analyse par Potentiel")
    ws2["A1"] = "Répartition des Médecins par Potentiel"
    ws2["A1"].font = Font(bold=True, size=13, color="1F4E79", name="Arial")

    cols_pot = ["DSM", "Total", "A", "Ad", "B", "C", "% A", "% Ad", "% B", "% C"]
    pot_colors = ["1F4E79","1F4E79","2E75B6","375623","7B3F00","843C0C",
                  "2E75B6","375623","7B3F00","843C0C"]
    for ci, (h, col) in enumerate(zip(cols_pot, pot_colors), 1):
        c = ws2.cell(3, ci, h)
        hdr(c, col)
        c.border = brd()

    for i, (dsm, r) in enumerate(results.items()):
        row = 4 + i
        a, ad, b, c_ = (r['potentiel'].get(p, 0) for p in POTENTIELS)
        tot = a + ad + b + c_
        vals = [dsm, tot, a, ad, b, c_,
                a/tot if tot else 0, ad/tot if tot else 0,
                b/tot if tot else 0, c_/tot if tot else 0]
        for ci, v in enumerate(vals, 1):
            cell = ws2.cell(row, ci, v)
            cell.font      = Font(name="Arial", size=9)
            cell.border    = brd()
            cell.alignment = Alignment(horizontal="left" if ci == 1 else "center")
            if ci >= 7:
                cell.number_format = '0.0%'

    ws2.column_dimensions['A'].width = 28
    for ci in range(2, 11):
        ws2.column_dimensions[get_column_letter(ci)].width = 12

    # ── Feuille 3 : Détail par DSM ────────────────────────────────────────────
    ws3    = wb.create_sheet("Détail par DSM")
    ws3["A1"] = "Détail par DSM et par Potentiel"
    ws3["A1"].font = Font(bold=True, size=13, color="1F4E79", name="Arial")

    pct_c_val = params['pct_c'] / 100
    pct_a_2v  = params['pct_a_2v'] / 100
    coeffs    = {
        'A':  f"{int(pct_a_2v*100)}%×2+{int((1-pct_a_2v)*100)}%×1",
        'Ad': "1", 'B': "1",
        'C':  f"{int(pct_c_val*100)}%×1",
    }
    nb_spec = len(specialites)
    row     = 3

    for dsm, r in results.items():
        gammes_str = "  |  ".join(f"{gd['nom']} : {gd['del_ceil']} délég." for gd in r['gammes'])
        chu_str    = f"  |  CHU : {r['nb_del_chu']} délégué(s)" if r['proposer_chu'] else ""
        ws3.merge_cells(f"A{row}:{get_column_letter(3+nb_spec)}{row}")
        c = ws3.cell(row, 1, f"  {dsm}  —  {gammes_str}{chu_str}  |  Couverture : {r['taux_couverture']}%")
        c.font = Font(bold=True, color="FFFFFF", name="Arial", size=10)
        c.fill = PatternFill("solid", start_color="2E75B6")
        row += 1
        for ci, h in enumerate(["Potentiel", "Coeff"] + specialites + ["Total"], 1):
            c2 = ws3.cell(row, ci, h)
            hdr(c2, "4472C4")
            c2.border = brd()
        row += 1
        for pot in POTENTIELS:
            ws3.cell(row, 1, pot).font = Font(bold=True, name="Arial", size=9)
            ws3.cell(row, 2, coeffs[pot]).font = Font(italic=True, name="Arial", size=9)
            total_m = 0
            for j, spec in enumerate(specialites):
                nb  = data.get(dsm, {}).get(pot, {}).get(spec, 0)
                c3  = ws3.cell(row, 3 + j, nb if nb else None)
                c3.font = Font(name="Arial", size=9)
                c3.alignment = Alignment(horizontal="center")
                c3.border = brd()
                total_m += nb
            ws3.cell(row, 3 + nb_spec, total_m).font = Font(bold=True, name="Arial", size=9)
            ws3.cell(row, 1).border = brd()
            ws3.cell(row, 2).border = brd()
            row += 1
        row += 1

    ws3.column_dimensions['A'].width = 12
    ws3.column_dimensions['B'].width = 22
    for i in range(nb_spec + 1):
        ws3.column_dimensions[get_column_letter(3 + i)].width = 15

    wb.save(path)
