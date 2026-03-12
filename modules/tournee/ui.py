"""
modules/tournee/ui.py — Interface Plan de Tournée (PyQt5).
"""
import os
from collections import defaultdict

from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QSplitter, QScrollArea,
    QGroupBox, QLabel, QLineEdit, QPushButton, QComboBox,
    QTableWidget, QTableWidgetItem, QTabWidget, QProgressBar,
    QFileDialog, QMessageBox, QFormLayout, QAbstractItemView,
    QDialog, QDialogButtonBox, QGridLayout, QFrame
)
from PyQt5.QtCore  import Qt, QThread, pyqtSignal
from PyQt5.QtGui   import QColor, QBrush

from core.config import (
    COLOR_PRIMARY, COLOR_BG, COLORS_GAMME,
    DEFAULT_VISITES_JOUR, DEFAULT_NB_SEMAINES,
    STRUCTURES_EXCLUES_DEFAULT,
)
from core.data import store
from core.logger import log
from modules.tournee.geodata       import geocoder_secteurs
from modules.tournee.sectorisation import constituer_par_gamme


# ── Utilitaires ───────────────────────────────────────────────────────────────

def _btn(text, color, callback):
    b = QPushButton(text)
    b.setStyleSheet(
        f"QPushButton {{ background:{color}; color:white; border:none; border-radius:5px;"
        f" padding:7px 12px; font-weight:700; font-size:9pt; }}"
        f"QPushButton:hover {{ background:{_dk(color)}; }}"
    )
    b.clicked.connect(callback)
    return b


def _dk(h, amt=20):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"#{max(0,r-amt):02x}{max(0,g-amt):02x}{max(0,b-amt):02x}"


def _table(cols, widths):
    t = QTableWidget(0, len(cols))
    t.setHorizontalHeaderLabels(cols)
    t.setAlternatingRowColors(True)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setStretchLastSection(True)
    for i, w in enumerate(widths):
        t.setColumnWidth(i, w)
    return t


def _item(text, bg=None, bold=False, align=Qt.AlignCenter):
    it = QTableWidgetItem(str(text))
    it.setTextAlignment(align)
    if bg:
        it.setBackground(QBrush(QColor(bg)))
    if bold:
        f = it.font(); f.setBold(True); it.setFont(f)
    return it


# ── Thread géocodage ──────────────────────────────────────────────────────────

class GeoThread(QThread):
    progress_signal = pyqtSignal(int, str)
    done_signal     = pyqtSignal(dict, int)

    def __init__(self, a_geocoder, pays="Maroc"):
        super().__init__()
        self.a_geocoder = a_geocoder
        self.pays       = pays

    def run(self):
        total  = len(self.a_geocoder)
        coords = {}

        def callback(v, idx, t):
            self.progress_signal.emit(int(idx / t * 100), f"{v} ({idx}/{t})")

        coords = geocoder_secteurs(self.a_geocoder, pays=self.pays, callback=callback)
        trouves = sum(1 for v in coords.values() if v is not None)
        self.done_signal.emit(coords, trouves)


# ── Thread sectorisation tous DSM ─────────────────────────────────────────────

class AllDsmThread(QThread):
    progress_signal = pyqtSignal(int, str)
    done_signal     = pyqtSignal(list)   # erreurs

    def __init__(self, dsms, params, coords, dossier):
        super().__init__()
        self.dsms    = dsms
        self.params  = params
        self.coords  = coords
        self.dossier = dossier

    def run(self):
        from modules.tournee.export   import exporter_planning_excel
        from modules.tournee.planning import planifier_toutes_gammes

        erreurs = []
        total   = len(self.dsms)

        for idx, dsm in enumerate(self.dsms):
            self.progress_signal.emit(int(idx / total * 100), f"DSM {dsm} ({idx+1}/{total})")
            try:
                r      = store.results_dim[dsm]
                gammes = r.get("gammes_def", [])
                nb_del = {g["nom"]: r["gammes"][i]["del_ceil"]
                          for i, g in enumerate(gammes) if i < len(r["gammes"])}
                nb_sem = r.get("nb_semaines", 6)
                vpj    = r.get("visites_jour", 12)
                exclus = r.get("structures_exclues", set())
                cap    = r.get("capacite", 360)

                pfs = constituer_par_gamme(
                    store, dsm, gammes, nb_del, exclus, cap,
                    coords          = self.coords,
                    seuil_ville_km  = self.params["seuil_ville"],
                    taux_couverture = self.params["taux_couverture"],
                    vitesse_kmh     = self.params["vitesse_kmh"],
                    visites_jour    = vpj,
                    variante        = 0,
                )
                plannings = planifier_toutes_gammes(pfs, vpj, nb_sem)
                path = os.path.join(self.dossier, f"Planning_{dsm.replace(' ','_')}.xlsx")
                exporter_planning_excel(
                    plannings, pfs, dsm,
                    {"nb_semaines": nb_sem, "visites_jour": vpj},
                    path
                )
            except Exception as e:
                erreurs.append(f"{dsm} : {e}")
                log.error(f"Export DSM {dsm} : {e}", exc_info=True)

        self.progress_signal.emit(100, "")
        self.done_signal.emit(erreurs)

class TourneeUI(QWidget):

    def __init__(self, parent=None, dim_ui=None):
        super().__init__(parent)
        self.dim_ui        = dim_ui
        self.coords        = {}
        self.portefeuilles = {}
        self._dsm_actif    = None
        self._capacite     = 0
        self._variante     = 0
        self._geo_thread   = None
        self._all_thread   = None
        self._build_ui()

    # ── Build UI ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        hdr = QLabel("  Plan de Tournée")
        hdr.setFixedHeight(40)
        hdr.setStyleSheet(
            f"background:{COLOR_PRIMARY}; color:white; font-size:11pt; font-weight:700;"
        )
        root.addWidget(hdr)

        # Splitter
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(3)
        root.addWidget(splitter, 1)

        # ── Panneau gauche ────────────────────────────────────────────────────
        left = QWidget()
        left.setFixedWidth(310)
        left_l = QVBoxLayout(left)
        left_l.setContentsMargins(8, 8, 8, 8)
        left_l.setSpacing(8)

        self._build_params_panel(left_l)
        self._build_actions_panel(left_l)
        left_l.addStretch()
        splitter.addWidget(left)

        # ── Panneau droit ─────────────────────────────────────────────────────
        right = QWidget()
        right_l = QVBoxLayout(right)
        right_l.setContentsMargins(4, 4, 4, 0)
        self.notebook = QTabWidget()
        self._tab_pf  = QWidget()
        self._tab_pf.setLayout(QVBoxLayout())
        self._tab_pf.layout().setContentsMargins(4, 4, 4, 4)
        self.notebook.addTab(self._tab_pf, "  Portefeuilles  ")
        right_l.addWidget(self.notebook)
        splitter.addWidget(right)
        splitter.setSizes([310, 900])

        # Status
        self.status = QLabel("  Calculez d'abord le Dimensionnement")
        self.status.setStyleSheet(
            f"background:{COLOR_PRIMARY}; color:white; padding:5px 10px; font-size:9pt;"
        )
        self.status.setFixedHeight(26)
        root.addWidget(self.status)

    def _build_params_panel(self, layout):
        grp = QGroupBox(" Paramètres ")
        form = QFormLayout()
        form.setSpacing(6)
        self.param_edits = {}
        for label, key, default in [
            ("Nombre de semaines :", "nb_semaines",     6),
            ("Seuil ville (km) :",   "seuil_ville",    30),
            ("Couverture cible % :", "taux_couverture", 80),
            ("Vitesse moy (km/h) :", "vitesse_kmh",    80),
        ]:
            e = QLineEdit(str(default))
            e.setFixedWidth(65)
            self.param_edits[key] = e
            form.addRow(QLabel(label), e)

        form.addRow(QLabel("DSM :"), QWidget())  # placeholder
        grp.setLayout(form)

        # DSM combobox
        self._dsm_cb = QComboBox()
        self._dsm_cb.setEnabled(False)
        self._dsm_cb.currentTextChanged.connect(self._maj_info)
        form.addRow(QLabel("DSM :"), self._dsm_cb)

        self._lbl_info = QLabel("Actualisez depuis le Dimensionnement")
        self._lbl_info.setStyleSheet(
            "background:#2A2210; color:#FB8C00; font-size:8pt; font-style:italic;"
            " padding:5px; border-radius:3px;"
        )
        self._lbl_info.setWordWrap(True)
        grp.layout().addRow(self._lbl_info)
        layout.addWidget(grp)

    def _build_actions_panel(self, layout):
        grp = QGroupBox(" Actions ")
        g_l = QVBoxLayout(grp)
        g_l.setSpacing(5)

        for text, cmd, color in [
            ("🔄  Actualiser depuis Dimensionnement", self._actualiser,          "#2E75B6"),
            ("⚙️  Constituer les portefeuilles",      self._sectoriser,          COLOR_PRIMARY),
            ("🔀  Autre variante",                    self._autre_variante,      "#5B4A72"),
            ("📥  Exporter Excel (DSM actif)",        self._exporter,            "#7B3F00"),
            ("📦  Exporter tous les DSM",             self._exporter_tous_dsm,   "#1F4E79"),
        ]:
            g_l.addWidget(_btn(text, color, cmd))

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(14)
        g_l.addWidget(self.progress_bar)

        self.lbl_prog = QLabel("")
        self.lbl_prog.setStyleSheet("font-size:8pt; color:gray; background:transparent;")
        g_l.addWidget(self.lbl_prog)

        layout.addWidget(grp)

    # ── Actualiser ────────────────────────────────────────────────────────────

    def _actualiser(self):
        if not store.medecins:
            QMessageBox.warning(self, "Données", "Chargez data.xlsx dans le Dimensionnement")
            return
        if not store.results_dim:
            QMessageBox.warning(self, "Calcul", "Lancez d'abord le calcul Dimensionnement")
            return
        self._dsm_cb.blockSignals(True)
        self._dsm_cb.clear()
        self._dsm_cb.addItems(store.dsms)
        self._dsm_cb.setEnabled(True)
        self._dsm_cb.blockSignals(False)
        if store.dsms:
            self._dsm_cb.setCurrentIndex(0)
        self._maj_info()
        self.status.setText(f"  ✔ Actualisé — {len(store.dsms)} DSMs")

    def _maj_info(self):
        dsm = self._dsm_cb.currentText()
        if dsm not in store.results_dim:
            return
        r      = store.results_dim[dsm]
        gammes = r.get("gammes_def", [])
        cap    = r.get("capacite", 0)
        lines  = [f"Capacité : {cap} visites/délégué"]
        for i, g in enumerate(r["gammes"]):
            specs = gammes[i]["specs"] if i < len(gammes) else set()
            lines.append(f"Gamme {g['nom']} : {g['del_ceil']} délégués | {len(specs)} spéc.")
        self._lbl_info.setText("\n".join(lines))
        self._lbl_info.setStyleSheet(
            "background:#E8F4F1; color:#375623; font-size:8pt; padding:5px; border-radius:3px;"
        )
        self._capacite = cap
        nb_sem = r.get("nb_semaines")
        if nb_sem:
            self.param_edits["nb_semaines"].setText(str(nb_sem))

    def _get_params(self):
        try:
            return {
                "nb_semaines":     int(self.param_edits["nb_semaines"].text()),
                "seuil_ville":     int(self.param_edits["seuil_ville"].text()),
                "taux_couverture": int(self.param_edits["taux_couverture"].text()) / 100,
                "vitesse_kmh":     int(self.param_edits["vitesse_kmh"].text()),
            }
        except ValueError as e:
            QMessageBox.critical(self, "Paramètre invalide", str(e))
            return None

    def _get_context(self):
        dsm = self._dsm_cb.currentText()
        if dsm not in store.results_dim:
            QMessageBox.warning(self, "DSM", "Sélectionnez un DSM valide")
            return None, None, None, None, None
        r      = store.results_dim[dsm]
        gammes = r.get("gammes_def", [])
        nb_del = {g["nom"]: r["gammes"][i]["del_ceil"]
                  for i, g in enumerate(gammes) if i < len(r["gammes"])}
        cap    = r.get("capacite", self._capacite)
        exclus = self.dim_ui.get_structures_exclues() if self.dim_ui else STRUCTURES_EXCLUES_DEFAULT
        return dsm, gammes, nb_del, cap, exclus

    # ── Sectorisation ─────────────────────────────────────────────────────────

    def _sectoriser(self, reset_variante=True):
        if not store.results_dim:
            QMessageBox.warning(self, "Calcul", "Lancez d'abord le Dimensionnement")
            return
        dsm, gammes, nb_del, cap, exclus = self._get_context()
        if not dsm: return
        if reset_variante: self._variante = 0
        self._dsm_actif = dsm
        self._capacite  = cap
        params = self._get_params()
        if not params: return
        r_dsm = store.results_dim.get(dsm, {})
        vpj   = r_dsm.get("visites_jour", 12)
        try:
            log.info(f"Sectorisation — DSM={dsm} variante={self._variante}")
            self.portefeuilles = constituer_par_gamme(
                store, dsm, gammes, nb_del, exclus, cap,
                coords          = self.coords,
                seuil_ville_km  = params["seuil_ville"],
                taux_couverture = params["taux_couverture"],
                vitesse_kmh     = params["vitesse_kmh"],
                visites_jour    = vpj,
                variante        = self._variante,
            )
            self._afficher_portefeuilles()
            extra = f" — variante {self._variante}" if self._variante > 0 else ""
            self.status.setText(
                f"  ✔ Portefeuilles constitués — DSM {dsm} — {len(self.portefeuilles)} gammes{extra}"
            )
        except Exception as e:
            log.error(f"Erreur sectorisation : {e}", exc_info=True)
            QMessageBox.critical(self, "Erreur sectorisation", f"{e}\n\nConsultez app.log.")

    def _autre_variante(self):
        if not self.portefeuilles:
            QMessageBox.warning(self, "Portefeuilles", "Constituez d'abord les portefeuilles")
            return
        self._variante += 1
        self._sectoriser(reset_variante=False)

    # ── Affichage portefeuilles ───────────────────────────────────────────────

    def _afficher_portefeuilles(self):
        for i in reversed(range(self._tab_pf.layout().count())):
            w = self._tab_pf.layout().itemAt(i).widget()
            if w: w.deleteLater()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        cv_l = QVBoxLayout(content)
        cv_l.setSpacing(10)
        scroll.setWidget(content)
        self._tab_pf.layout().addWidget(scroll)

        for g_idx, (gnom, gdata) in enumerate(self.portefeuilles.items()):
            color = COLORS_GAMME[g_idx % len(COLORS_GAMME)]
            nb    = gdata["nb_medecins"]
            ct    = gdata["charge_totale"]

            grp = QGroupBox(f" Gamme {gnom} — {nb} médecins | Charge totale : {ct} visites ")
            grp.setStyleSheet(
                f"QGroupBox {{ border:2px solid {color}; border-radius:5px; margin-top:10px; padding-top:8px; }}"
                f"QGroupBox::title {{ color:{color}; font-weight:700; }}"
            )
            g_l = QVBoxLayout(grp)

            cols   = ["Délégué", "Nb méd.", "Charge brute", "Charge eff.",
                      "Jours dép.", "Charge réelle", "Privé %", "Briques IMS"]
            widths = [90, 80, 100, 90, 80, 100, 80, 350]
            t = _table(cols, widths)
            t.setSortingEnabled(False)
            t.setMaximumHeight(len(gdata["portefeuilles"]) * 32 + 60)
            t.itemDoubleClicked.connect(lambda item, tbl=t, g=gnom: self._detail_from_table(tbl, g))

            for p in gdata["portefeuilles"]:
                if p["warning"] is None:             bg = "#E8F4FD"
                elif "faible" in (p["warning"] or ""): bg = "#FFE0E0"
                else:                                   bg = "#FFF2CC"
                jd  = p.get("jours_deplacement", 0)
                row = t.rowCount(); t.insertRow(row)
                vals = [
                    f"Délégué {p['delegue']}", len(p["medecins"]),
                    p["charge"], p.get("charge_effective","—"),
                    f"{jd:.1f}j" if jd else "0j",
                    p.get("charge_reelle","—"),
                    f"{p['ratio_prive']}%" + (" ⚠" if p["warning"] else " ✓"),
                    ", ".join(p["briques"]),
                ]
                for ci, v in enumerate(vals):
                    al = Qt.AlignLeft if ci in (0, 7) else Qt.AlignCenter
                    t.setItem(row, ci, _item(v, bg, align=al))

            t.resizeColumnsToContents()
            t.horizontalHeader().setStretchLastSection(True)
            g_l.addWidget(t)
            cv_l.addWidget(grp)
        cv_l.addStretch()
        self.notebook.setCurrentWidget(self._tab_pf)

    def _detail_from_table(self, table, gamme_nom):
        row = table.currentRow()
        if row < 0: return
        del_txt = table.item(row, 0)
        if not del_txt: return
        try:
            del_num = int(del_txt.text().split()[-1])
        except:
            return
        if gamme_nom not in self.portefeuilles: return
        pf = next((p for p in self.portefeuilles[gamme_nom]["portefeuilles"]
                   if p["delegue"] == del_num), None)
        if not pf: return
        self._show_detail_dialog(gamme_nom, del_num, pf)

    def _show_detail_dialog(self, gamme_nom, del_num, pf):
        g_idx = list(self.portefeuilles.keys()).index(gamme_nom)
        color = COLORS_GAMME[g_idx % len(COLORS_GAMME)]

        dlg = QDialog(self)
        dlg.setWindowTitle(f"Portefeuille — Gamme {gamme_nom} — Délégué {del_num}")
        dlg.resize(980, 600)
        layout = QVBoxLayout(dlg)

        hdr = QLabel(
            f"  Gamme {gamme_nom} — Délégué {del_num} — {len(pf['medecins'])} médecins"
            f"  |  Charge : {pf['charge']}  |  Ratio privé : {pf['ratio_prive']}%"
        )
        hdr.setStyleSheet(
            f"background:{color}; color:white; padding:8px 12px; font-weight:700; font-size:10pt;"
        )
        layout.addWidget(hdr)

        tabs = QTabWidget()
        layout.addWidget(tabs)

        # ── Tab Récap Briques ─────────────────────────────────────────────────
        tab_recap = QWidget()
        tab_recap.setLayout(QVBoxLayout())
        tabs.addTab(tab_recap, "  📊  Récap Briques  ")

        briques_stats = defaultdict(lambda: {
            "total":0,"freq2":0,"r":0,"hr":0,
            "A":0,"B":0,"C":0,"specs":set(),"villes":set(),"visites":0
        })
        for m in pf["medecins"]:
            b  = m["brique"] or "N/A"
            bs = briques_stats[b]
            bs["total"]   += 1
            bs["visites"] += m["frequence"]
            if m["frequence"] >= 2:                 bs["freq2"] += 1
            if m.get("residence","R") == "R":       bs["r"]     += 1
            else:                                   bs["hr"]    += 1
            pot = str(m.get("potentiel","")).strip()
            if pot == "A":    bs["A"] += 1
            elif pot == "B":  bs["B"] += 1
            elif pot == "C":  bs["C"] += 1
            bs["specs"].add(m["specialite"])
            if m["ville"]: bs["villes"].add(m["ville"])

        cols_b = ["Brique IMS","Total","Fréq≥2","R","HR","A","B","C","Spéc.","Visites/cycle","Villes"]
        t_r = _table(cols_b, [140,55,60,45,45,40,40,40,50,100,300])
        t_r.setSortingEnabled(False)
        for brique, bs in sorted(briques_stats.items(), key=lambda x: x[1]["total"], reverse=True):
            flag  = bs["total"] < 5
            bg    = "#FFE0E0" if flag else ("#F0FFF4" if bs["hr"] == 0 else "#FFF8E1")
            row_i = t_r.rowCount(); t_r.insertRow(row_i)
            for ci, v in enumerate([brique, bs["total"], bs["freq2"], bs["r"], bs["hr"],
                                     bs["A"], bs["B"], bs["C"], len(bs["specs"]),
                                     bs["visites"], ", ".join(sorted(bs["villes"]))]):
                al = Qt.AlignLeft if ci in (0, 10) else Qt.AlignCenter
                t_r.setItem(row_i, ci, _item(v, bg, align=al))
        t_r.setSortingEnabled(True)
        t_r.resizeColumnsToContents()
        tab_recap.layout().addWidget(t_r)

        # Légende
        leg = QWidget()
        leg_l = QHBoxLayout(leg)
        for txt, col in [("🟢 Tout R", "#F0FFF4"), ("🟡 Mixte", "#FFF8E1"), ("🔴 < 5 méd.", "#FFE0E0")]:
            lbl = QLabel(txt)
            lbl.setStyleSheet(
                f"background:{col}; color:#1A202C; padding:3px 8px; border-radius:3px; font-size:9pt;"
            )
            leg_l.addWidget(lbl)
        leg_l.addStretch()
        tab_recap.layout().addWidget(leg)

        # ── Tab Liste médecins ────────────────────────────────────────────────
        tab_liste = QWidget()
        tab_liste.setLayout(QVBoxLayout())
        tabs.addTab(tab_liste, "  👤  Liste médecins  ")

        cols_m = ["Nom","Spécialité","Structure","Potentiel","Fréquence","Brique IMS","Ville"]
        t_m    = _table(cols_m, [200,150,120,70,70,140,130])
        t_m.setSortingEnabled(False)
        for m in sorted(pf["medecins"], key=lambda x: (x["brique"], x["nom"])):
            bg    = "#E8F4FD" if m["prive"] else "#FFF8E1"
            row_i = t_m.rowCount(); t_m.insertRow(row_i)
            for ci, v in enumerate([m["nom"], m["specialite"], m["structure"],
                                     m["potentiel"], m["frequence"], m["brique"], m["ville"]]):
                al = Qt.AlignLeft if ci in (0,1,2,5,6) else Qt.AlignCenter
                t_m.setItem(row_i, ci, _item(v, bg, align=al))
        t_m.setSortingEnabled(True)
        t_m.resizeColumnsToContents()
        tab_liste.layout().addWidget(t_m)

        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(dlg.reject)
        layout.addWidget(bb)
        dlg.exec_()

    # ── Export ────────────────────────────────────────────────────────────────

    def _exporter(self):
        if not self.portefeuilles:
            QMessageBox.warning(self, "Portefeuilles", "Constituez d'abord les portefeuilles")
            return
        dsm    = self._dsm_actif or self._dsm_cb.currentText()
        params = self._get_params()
        if not params: return
        path, _ = QFileDialog.getSaveFileName(
            self, "Enregistrer", f"Planning_{dsm.replace(' ','_')}.xlsx",
            "Excel (*.xlsx)"
        )
        if not path: return
        try:
            from modules.tournee.export   import exporter_planning_excel
            from modules.tournee.planning import planifier_toutes_gammes
            r      = store.results_dim.get(dsm, {})
            nb_sem = r.get("nb_semaines", params["nb_semaines"])
            vpj    = r.get("visites_jour", 12)
            plannings = planifier_toutes_gammes(self.portefeuilles, vpj, nb_sem)
            exporter_planning_excel(
                plannings, self.portefeuilles, dsm,
                {"nb_semaines": nb_sem, "visites_jour": vpj},
                path
            )
            QMessageBox.information(self, "Export réussi", f"Sauvegardé :\n{path}")
            self.status.setText(f"  ✔ Export : {os.path.basename(path)}")
        except Exception as e:
            log.error(f"Erreur export DSM {dsm} : {e}", exc_info=True)
            QMessageBox.critical(self, "Erreur export", str(e))

    def _exporter_tous_dsm(self):
        if not store.results_dim:
            QMessageBox.warning(self, "Calcul", "Lancez d'abord le Dimensionnement")
            return
        params = self._get_params()
        if not params: return
        dossier = QFileDialog.getExistingDirectory(self, "Choisir le dossier de destination")
        if not dossier: return
        dossier_export = os.path.join(dossier, "Planning Galenica")
        os.makedirs(dossier_export, exist_ok=True)
        dsms = list(store.results_dim.keys())
        self.status.setText(f"  ⏳ Export de {len(dsms)} DSM(s)...")
        self.progress_bar.setValue(0)

        self._all_thread = AllDsmThread(dsms, params, self.coords, dossier_export)
        self._all_thread.progress_signal.connect(self._on_all_progress)
        self._all_thread.done_signal.connect(self._on_all_done)
        self._all_thread.start()

    def _on_all_progress(self, pct, msg):
        self.progress_bar.setValue(pct)
        self.lbl_prog.setText(msg)

    def _on_all_done(self, erreurs):
        self.progress_bar.setValue(100)
        self.lbl_prog.setText("")
        if erreurs:
            self.status.setText(f"  ⚠ Export terminé avec {len(erreurs)} erreur(s)")
            QMessageBox.warning(self, "Erreurs export", "\n".join(erreurs))
        else:
            total = len(store.results_dim)
            self.status.setText(f"  ✔ {total} fichiers exportés")
            QMessageBox.information(self, "Export terminé", f"{total} fichiers créés ✔")
