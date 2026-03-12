"""
modules/dimensionnement/ui.py — Interface Dimensionnement (PyQt5).
"""
import os
import math
from collections import defaultdict

import matplotlib
matplotlib.use("Qt5Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg

from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QSplitter, QScrollArea,
    QGroupBox, QLabel, QLineEdit, QPushButton, QCheckBox, QComboBox,
    QTableWidget, QTableWidgetItem, QTabWidget, QFrame, QHeaderView,
    QFileDialog, QMessageBox, QFormLayout, QGridLayout, QAbstractItemView,
    QSizePolicy, QDialog, QDialogButtonBox
)
from PyQt5.QtCore  import Qt, QThread, pyqtSignal
from PyQt5.QtGui   import QColor, QFont, QBrush

from core.config import (
    LETTRES_GAMME, COLORS_GAMME, COLOR_PRIMARY, COLOR_BG, COLOR_ACCENT,
    DEFAULT_PCT_A_2V, DEFAULT_PCT_C, DEFAULT_VISITES_JOUR, DEFAULT_NB_SEMAINES,
    DEFAULT_JOURS_SEMAINE, DEFAULT_TAUX_GLOBAL, POTENTIELS,
    STRUCTURES_EXCLUES_DEFAULT,
)
from core.data   import store
from core.logger import log
from modules.dimensionnement.calcul import calculer
from modules.dimensionnement.export import exporter_excel


# ── Utilitaires UI ────────────────────────────────────────────────────────────

def _btn(text, color, callback, cls=""):
    b = QPushButton(text)
    b.setStyleSheet(
        f"QPushButton {{ background:{color}; color:white; border:none; border-radius:5px;"
        f" padding:7px 12px; font-weight:700; }}"
        f"QPushButton:hover {{ background:{_darken(color)}; }}"
    )
    b.clicked.connect(callback)
    return b


def _darken(hex_color, amt=20):
    hex_color = hex_color.lstrip("#")
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    r = max(0, r - amt); g = max(0, g - amt); b = max(0, b - amt)
    return f"#{r:02x}{g:02x}{b:02x}"


def _table(cols, widths, height_rows=12):
    t = QTableWidget(0, len(cols))
    t.setHorizontalHeaderLabels(cols)
    t.setAlternatingRowColors(True)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setStretchLastSection(True)
    t.setSortingEnabled(False)   # activé APRÈS insertion — évite corruption Qt au tri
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


def _group(title):
    g = QGroupBox(title)
    g.setLayout(QVBoxLayout())
    g.layout().setContentsMargins(8, 12, 8, 8)
    g.layout().setSpacing(4)
    return g


def _separator():
    sep = QFrame()
    sep.setFrameShape(QFrame.HLine)
    sep.setStyleSheet("color:#CBD5E0;")
    return sep


# ── Classe principale ─────────────────────────────────────────────────────────

class DimensionnementUI(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.results         = None
        self._last_params    = {}
        self.gammes_ui       = []        # [{nom, frame, spec_checks}]
        self._spec_pct_edits = {}
        self._struct_checks  = {}
        self._build_ui()

    # ── Build UI ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Splitter gauche / droite
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(3)
        root.addWidget(splitter, 1)

        # ── Panneau gauche scrollable ─────────────────────────────────────────
        self._left_scroll = QScrollArea()
        self._left_scroll.setWidgetResizable(True)
        self._left_scroll.setFixedWidth(305)
        self._left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        left_container = QWidget()
        self._left_layout = QVBoxLayout(left_container)
        self._left_layout.setContentsMargins(6, 6, 6, 6)
        self._left_layout.setSpacing(6)
        self._left_scroll.setWidget(left_container)

        # Boutons actions (hors scroll)
        btn_panel = QWidget()
        btn_panel.setFixedWidth(305)
        btn_layout = QVBoxLayout(btn_panel)
        btn_layout.setContentsMargins(6, 6, 6, 0)
        btn_layout.setSpacing(4)
        btn_layout.addWidget(_btn("▶  Calculer", "#1F4E79", self._calculer))
        btn_layout.addWidget(_btn("📊  Analyser portefeuille", "#375623", self._analyser_portefeuille))
        btn_layout.addWidget(_btn("📥  Exporter Excel", "#7B3F00", self._exporter))

        left_wrapper = QWidget()
        left_wrapper.setFixedWidth(305)
        lw_layout = QVBoxLayout(left_wrapper)
        lw_layout.setContentsMargins(0, 0, 0, 0)
        lw_layout.setSpacing(0)
        lw_layout.addWidget(btn_panel)
        lw_layout.addWidget(self._left_scroll)

        self._build_fichier()
        self._build_params()
        self._build_structures()
        self._build_spec()
        self._build_gammes()
        self._left_layout.addStretch()

        splitter.addWidget(left_wrapper)

        # ── Panneau droit ────────────────────────────────────────────────────
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(6, 6, 6, 0)
        right_layout.setSpacing(6)

        # Stats bar
        self.stats_bar = QWidget()
        self.stats_bar.setFixedHeight(52)
        self._stats_layout = QHBoxLayout(self.stats_bar)
        self._stats_layout.setContentsMargins(0, 0, 0, 0)
        self._stats_layout.setSpacing(8)
        self._stats_layout.addStretch()
        right_layout.addWidget(self.stats_bar)

        # Notebook
        self.notebook = QTabWidget()
        self._tab4 = QWidget()
        self._tab1 = QWidget()
        self._tab2 = QWidget()
        self._tab3 = QWidget()
        self.notebook.addTab(self._tab4, "  📊 Analyse Portefeuille  ")
        self.notebook.addTab(self._tab1, "  Résultats par DSM  ")
        self.notebook.addTab(self._tab2, "  Analyse Potentiel  ")
        self.notebook.addTab(self._tab3, "  Mix par Gamme  ")
        for tab in [self._tab1, self._tab2, self._tab3, self._tab4]:
            tab.setLayout(QVBoxLayout())
            tab.layout().setContentsMargins(4, 4, 4, 4)
        right_layout.addWidget(self.notebook, 1)

        splitter.addWidget(right)
        splitter.setSizes([305, 900])

        # ── Barre statut ─────────────────────────────────────────────────────
        self.status = QLabel("  Chargez data.xlsx pour commencer")
        self.status.setStyleSheet(
            f"background:{COLOR_PRIMARY}; color:white; padding:5px 10px; font-size:9pt;"
        )
        self.status.setFixedHeight(26)
        root.addWidget(self.status)

    # ── Sections panneau gauche ───────────────────────────────────────────────

    def _build_fichier(self):
        grp = _group(" Fichier ")
        self.lbl_file = QLabel("Aucun fichier chargé")
        self.lbl_file.setStyleSheet("color:gray; font-size:8pt; background:transparent;")
        self.lbl_file.setWordWrap(True)
        grp.layout().addWidget(self.lbl_file)
        btn = _btn("Parcourir…", "#2E75B6", self._charger_fichier)
        btn.setFixedHeight(28)
        grp.layout().addWidget(btn, 0, Qt.AlignRight)
        self._left_layout.addWidget(grp)

    def _build_params(self):
        grp = _group(" Paramètres ")
        form = QFormLayout()
        form.setSpacing(6)
        self.param_edits = {}
        for label, key, default in [
            ("% Médecins C ciblés :", "pct_c",        DEFAULT_PCT_C),
            ("Visites / jour :",      "visites_jour",  DEFAULT_VISITES_JOUR),
            ("Nb semaines / cycle :", "nb_semaines",   DEFAULT_NB_SEMAINES),
        ]:
            e = QLineEdit(str(default))
            e.setFixedWidth(60)
            self.param_edits[key] = e
            form.addRow(QLabel(label), e)
        grp.layout().addLayout(form)

        self.lbl_cap = QLabel()
        self.lbl_cap.setStyleSheet(
            "background:#1E2D40; color:#1E88E5; padding:5px 8px; border-radius:4px;"
            " font-weight:700; font-size:9pt;"
        )
        self._update_cap()
        grp.layout().addWidget(self.lbl_cap)
        self.param_edits["visites_jour"].textChanged.connect(self._update_cap)
        self.param_edits["nb_semaines"].textChanged.connect(self._update_cap)
        self._left_layout.addWidget(grp)

    def _build_structures(self):
        self._struct_grp = _group(" Structures exclues ")
        info = QLabel("Chargez data.xlsx pour voir les structures")
        info.setStyleSheet(
            "background:#2A2210; color:#FB8C00; font-size:8pt; font-style:italic;"
            " padding:4px 6px; border-radius:3px;"
        )
        self._struct_grp.layout().addWidget(info)
        self._struct_inner = QWidget()
        self._struct_inner.setLayout(QVBoxLayout())
        self._struct_inner.layout().setContentsMargins(0, 0, 0, 0)
        self._struct_inner.layout().setSpacing(2)
        self._struct_grp.layout().addWidget(self._struct_inner)
        self._left_layout.addWidget(self._struct_grp)

    def _build_spec(self):
        grp = _group(" Couverture par Spécialité ")
        info = QLabel("% couverture : 100 = tous les médecins de cette spécialité ciblés")
        info.setStyleSheet(
            "background:#2A2210; color:#FB8C00; font-size:7pt; font-style:italic;"
            " padding:3px 5px; border-radius:3px;"
        )
        info.setWordWrap(True)
        grp.layout().addWidget(info)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(150)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._spec_inner = QWidget()
        self._spec_inner.setLayout(QFormLayout())
        self._spec_inner.layout().setSpacing(3)
        self._spec_inner.layout().setContentsMargins(4, 4, 4, 4)
        scroll.setWidget(self._spec_inner)
        grp.layout().addWidget(scroll)
        self._left_layout.addWidget(grp)

    def _build_gammes(self):
        self._gammes_grp = _group(" Gammes ")
        add_btn = _btn("+ Ajouter une gamme", "#2E75B6", self._ajouter_gamme)
        add_btn.setFixedHeight(32)
        self._gammes_grp.layout().addWidget(add_btn)

        self._gammes_inner = QWidget()
        self._gammes_inner.setLayout(QVBoxLayout())
        self._gammes_inner.layout().setContentsMargins(0, 0, 0, 0)
        self._gammes_inner.layout().setSpacing(4)

        self._msg_gamme = QLabel("Chargez d'abord data.xlsx\npour configurer les gammes")
        self._msg_gamme.setStyleSheet(
            "background:#2A2210; color:#FB8C00; font-size:8pt; font-style:italic;"
            " padding:6px; border-radius:3px;"
        )
        self._gammes_inner.layout().addWidget(self._msg_gamme)
        self._gammes_grp.layout().addWidget(self._gammes_inner)
        self._left_layout.addWidget(self._gammes_grp)

    # ── Init dynamique ────────────────────────────────────────────────────────

    def _init_structures(self):
        # Vider
        layout = self._struct_inner.layout()
        while layout.count():
            w = layout.takeAt(0).widget()
            if w: w.deleteLater()
        self._struct_checks = {}
        # Retirer le label info si présent
        for i in range(self._struct_grp.layout().count()):
            item = self._struct_grp.layout().itemAt(i)
            if item and item.widget():
                if isinstance(item.widget(), QLabel) and "Chargez" in item.widget().text():
                    item.widget().hide()
        for struct in store.structures:
            cb = QCheckBox(struct)
            cb.setChecked(struct in STRUCTURES_EXCLUES_DEFAULT)
            self._struct_checks[struct] = cb
            layout.addWidget(cb)

    def _init_spec_pct(self):
        layout = self._spec_inner.layout()
        while layout.count():
            item = layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        self._spec_pct_edits = {}
        for spec in store.specialites:
            e = QLineEdit("100")
            e.setFixedWidth(50)
            self._spec_pct_edits[spec] = e
            lbl = QLabel(spec)
            lbl.setStyleSheet("font-size:8pt; background:transparent;")
            layout.addRow(lbl, e)

    def _init_gammes(self):
        for g in self.gammes_ui:
            w = g.get("widget")
            if w: w.deleteLater()
        self.gammes_ui = []
        if self._msg_gamme:
            self._msg_gamme.hide()
        self._ajouter_gamme()
        self._ajouter_gamme()

    # ── Fichier ───────────────────────────────────────────────────────────────

    def _charger_fichier(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Ouvrir data.xlsx", "", "Excel (*.xlsx *.xls)"
        )
        if not path:
            return
        try:
            store.charger(path)
            self.lbl_file.setText(os.path.basename(path))
            self.lbl_file.setStyleSheet("color:#43A047; font-size:8pt; background:transparent;")
            self._init_structures()
            self._init_spec_pct()
            self._init_gammes()
            self.status.setText(
                f"  ✔ {len(store.dsms)} DSM | {len(store.specialites)} spécialités"
                f" | {len(store.medecins)} médecins"
            )
            if getattr(store, "_warnings_import", []):
                QMessageBox.warning(self, "Avertissements import",
                                    "\n".join(store._warnings_import))
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Impossible de lire le fichier :\n{e}")

    # ── Paramètres ────────────────────────────────────────────────────────────

    def _update_cap(self):
        try:
            v = int(self.param_edits["visites_jour"].text())
            s = int(self.param_edits["nb_semaines"].text())
            self.lbl_cap.setText(f"Capacité : {v * s * 5} visites / délégué")
        except:
            pass

    def _get_params(self):
        try:
            spec_pct = {}
            for spec, e in self._spec_pct_edits.items():
                try:
                    spec_pct[spec] = max(0, min(100, float(e.text()))) / 100
                except ValueError:
                    spec_pct[spec] = 1.0
            return {
                "pct_a_2v":           0,
                "pct_c":              float(self.param_edits["pct_c"].text() or DEFAULT_PCT_C),
                "visites_jour":       int(self.param_edits["visites_jour"].text() or DEFAULT_VISITES_JOUR),
                "nb_semaines":        int(self.param_edits["nb_semaines"].text() or DEFAULT_NB_SEMAINES),
                "jours_semaine":      5,
                "taux_global":        1.0,
                "spec_pct":           spec_pct,
                "gammes":             self.get_gammes(),
                "structures_exclues": self.get_structures_exclues(),
            }
        except ValueError as e:
            QMessageBox.critical(self, "Paramètre invalide", str(e))
            return None

    # ── Gammes ────────────────────────────────────────────────────────────────

    def _ajouter_gamme(self):
        if not store.specialites:
            QMessageBox.warning(self, "Fichier manquant", "Chargez d'abord data.xlsx")
            return
        idx   = len(self.gammes_ui)
        nom   = LETTRES_GAMME[idx] if idx < len(LETTRES_GAMME) else f"G{idx+1}"
        color = COLORS_GAMME[idx % len(COLORS_GAMME)]

        grp = QGroupBox(f" Gamme {nom} ")
        grp.setStyleSheet(
            f"QGroupBox {{ border:2px solid {color}; border-radius:5px; margin-top:10px; padding-top:8px; }}"
            f"QGroupBox::title {{ color:{color}; font-weight:700; padding:0 4px; }}"
        )
        g_layout = QVBoxLayout(grp)
        g_layout.setContentsMargins(6, 8, 6, 6)
        g_layout.setSpacing(3)

        # Header
        hdr = QWidget()
        hdr_l = QHBoxLayout(hdr)
        hdr_l.setContentsMargins(0, 0, 0, 0)
        lbl_hint = QLabel("Cochez les spécialités ciblées :")
        lbl_hint.setStyleSheet("font-size:8pt; color:gray; background:transparent;")
        hdr_l.addWidget(lbl_hint)
        del_btn = QPushButton("✕")
        del_btn.setFixedSize(20, 20)
        del_btn.setStyleSheet(
            "background:#C00000; color:white; border:none; border-radius:3px;"
            " font-size:9pt; font-weight:700;"
        )
        del_btn.clicked.connect(lambda _, g=grp: self._supprimer_gamme(g))
        hdr_l.addWidget(del_btn)
        g_layout.addWidget(hdr)

        # Checkboxes spécialités
        spec_checks = {}
        for spec in store.specialites:
            cb = QCheckBox(spec)
            cb.setStyleSheet("font-size:8pt;")
            spec_checks[spec] = cb
            g_layout.addWidget(cb)

        self._gammes_inner.layout().addWidget(grp)
        self.gammes_ui.append({"nom": nom, "widget": grp, "spec_checks": spec_checks})

    def _supprimer_gamme(self, widget):
        if len(self.gammes_ui) <= 1:
            QMessageBox.warning(self, "Attention", "Il faut au moins une gamme")
            return
        self.gammes_ui = [g for g in self.gammes_ui if g["widget"] is not widget]
        widget.deleteLater()
        # Renommer
        for i, g in enumerate(self.gammes_ui):
            nom   = LETTRES_GAMME[i] if i < len(LETTRES_GAMME) else f"G{i+1}"
            color = COLORS_GAMME[i % len(COLORS_GAMME)]
            g["nom"] = nom
            g["widget"].setTitle(f" Gamme {nom} ")
            g["widget"].setStyleSheet(
                f"QGroupBox {{ border:2px solid {color}; border-radius:5px; margin-top:10px; padding-top:8px; }}"
                f"QGroupBox::title {{ color:{color}; font-weight:700; padding:0 4px; }}"
            )

    def get_specs_selectionnees(self):
        specs = set()
        for g in self.gammes_ui:
            for s, cb in g["spec_checks"].items():
                if cb.isChecked():
                    specs.add(s)
        return specs

    def get_gammes(self):
        return [
            {"nom": g["nom"], "specs": {s for s, cb in g["spec_checks"].items() if cb.isChecked()}}
            for g in self.gammes_ui
        ]

    def get_structures_exclues(self):
        return {s for s, cb in self._struct_checks.items() if cb.isChecked()}

    def recevoir_gammes(self, gammes_dim):
        if not store.specialites:
            QMessageBox.warning(
                self, "Fichier manquant",
                "Chargez d'abord data.xlsx dans l'onglet Dimensionnement."
            )
            return
        for g in self.gammes_ui:
            g["widget"].deleteLater()
        self.gammes_ui = []
        if self._msg_gamme:
            self._msg_gamme.hide()

        for gi, gd in enumerate(gammes_dim):
            idx   = len(self.gammes_ui)
            nom   = gd["nom"]
            color = COLORS_GAMME[idx % len(COLORS_GAMME)]
            grp = QGroupBox(f" Gamme {nom} ")
            grp.setStyleSheet(
                f"QGroupBox {{ border:2px solid {color}; border-radius:5px; margin-top:10px; padding-top:8px; }}"
                f"QGroupBox::title {{ color:{color}; font-weight:700; padding:0 4px; }}"
            )
            g_layout = QVBoxLayout(grp)
            g_layout.setContentsMargins(6, 8, 6, 6)
            g_layout.setSpacing(3)

            hdr = QWidget()
            hdr_l = QHBoxLayout(hdr)
            hdr_l.setContentsMargins(0, 0, 0, 0)
            lbl_hint = QLabel("Cochez les spécialités ciblées :")
            lbl_hint.setStyleSheet("font-size:8pt; color:gray; background:transparent;")
            hdr_l.addWidget(lbl_hint)
            del_btn = QPushButton("✕")
            del_btn.setFixedSize(20, 20)
            del_btn.setStyleSheet(
                "background:#C00000; color:white; border:none; border-radius:3px;"
                " font-size:9pt; font-weight:700;"
            )
            del_btn.clicked.connect(lambda _, g=grp: self._supprimer_gamme(g))
            hdr_l.addWidget(del_btn)
            g_layout.addWidget(hdr)

            specs_cibles = gd.get("specs_cibles", set())
            spec_checks = {}
            for spec in store.specialites:
                cb = QCheckBox(spec)
                cb.setStyleSheet("font-size:8pt;")
                cocher = any(
                    cible.lower() in spec.lower() or spec.lower() in cible.lower()
                    for cible in specs_cibles
                )
                cb.setChecked(cocher)
                spec_checks[spec] = cb
                g_layout.addWidget(cb)

            self._gammes_inner.layout().addWidget(grp)
            self.gammes_ui.append({"nom": nom, "widget": grp, "spec_checks": spec_checks})

        nb_coches = sum(1 for g in self.gammes_ui for cb in g["spec_checks"].values() if cb.isChecked())
        self.status.setText(
            f"  ✔ {len(gammes_dim)} gammes reçues | {nb_coches} spécialités cochées"
        )

    # ── Calcul ────────────────────────────────────────────────────────────────

    def _calculer(self):
        if not store.medecins:
            QMessageBox.warning(self, "Fichier manquant", "Chargez d'abord data.xlsx")
            return
        params = self._get_params()
        if not params:
            return
        if sum(len(g["specs"]) for g in params["gammes"]) == 0:
            QMessageBox.warning(self, "Spécialités", "Cochez au moins une spécialité")
            return
        try:
            log.info("Lancement calcul dimensionnement")
            self.results      = calculer(store, params)
            self._last_params = params
            self._afficher_resultats(params)
            self._afficher_analyse_potentiel()
            self._afficher_mix_par_gamme(params)
        except Exception as e:
            log.error(f"Erreur calcul dimensionnement : {e}", exc_info=True)
            QMessageBox.critical(self, "Erreur de calcul", f"Erreur :\n{e}\n\nConsultez app.log.")

    # ── Analyse Portefeuille ──────────────────────────────────────────────────

    def _analyser_portefeuille(self):
        if not store.medecins:
            QMessageBox.warning(self, "Fichier manquant", "Chargez d'abord data.xlsx")
            return
        gammes = [g for g in self.get_gammes() if g["specs"]]
        if not gammes:
            QMessageBox.warning(self, "Spécialités", "Cochez au moins une spécialité")
            return
        exclus = self.get_structures_exclues()
        try:
            vpj    = int(self.param_edits["visites_jour"].text())
            nb_sem = int(self.param_edits["nb_semaines"].text())
        except:
            vpj, nb_sem = 12, 6
        capacite = vpj * 5 * nb_sem

        gamme_data = {}
        for g in gammes:
            gnom = g["nom"]
            gamme_data[gnom] = defaultdict(lambda: defaultdict(lambda: {
                "total": 0, "r": 0, "hr": 0, "freq1": 0, "freq2": 0,
                "visites": 0, "prive": 0, "mg": 0
            }))
            for m in store.medecins:
                if m["specialite"] in g["specs"] and m["structure"] not in exclus:
                    dsm    = m["dsm"]
                    brique = m["brique"] or "N/A"
                    s      = gamme_data[gnom][dsm][brique]
                    s["total"]   += 1
                    s["visites"] += m["frequence"]
                    if m.get("residence", "R") == "R": s["r"]  += 1
                    else:                               s["hr"] += 1
                    if m["frequence"] == 1:             s["freq1"] += 1
                    elif m["frequence"] >= 2:           s["freq2"] += 1
                    if m["prive"]:                      s["prive"] += 1
                    if "Généraliste" in m["specialite"]: s["mg"] += 1

        # ── Construire l'onglet ───────────────────────────────────────────────
        tab = self._tab4
        for i in reversed(range(tab.layout().count())):
            w = tab.layout().itemAt(i).widget()
            if w: w.deleteLater()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        cv_layout = QVBoxLayout(content)
        cv_layout.setSpacing(10)
        scroll.setWidget(content)
        tab.layout().addWidget(scroll)

        total_med_global = 0
        for g_idx, g in enumerate(gammes):
            gnom  = g["nom"]
            color = COLORS_GAMME[g_idx % len(COLORS_GAMME)]
            gdata = gamme_data[gnom]
            tot_med = sum(gdata[d][b]["total"]  for d in gdata for b in gdata[d])
            tot_vis = sum(gdata[d][b]["visites"] for d in gdata for b in gdata[d])
            total_med_global += tot_med

            grp = QGroupBox(
                f" Gamme {gnom} — {tot_med} médecins | {tot_vis} visites/cycle "
            )
            grp.setStyleSheet(
                f"QGroupBox {{ border:2px solid {color}; border-radius:5px; margin-top:10px; padding-top:8px; }}"
                f"QGroupBox::title {{ color:{color}; font-weight:700; }}"
            )
            grp_l = QVBoxLayout(grp)

            # Table DSM
            cols_r = ["DSM", "Médecins", "R", "HR", "Visites/cycle", "Nb délégués"]
            t = _table(cols_r, [220, 90, 70, 70, 110, 110])
            t.setMaximumHeight(min(8, len(gdata)) * 32 + 50)
            for dsm in sorted(gdata):
                med  = sum(gdata[dsm][b]["total"]  for b in gdata[dsm])
                vis  = sum(gdata[dsm][b]["visites"] for b in gdata[dsm])
                r    = sum(gdata[dsm][b]["r"]       for b in gdata[dsm])
                hr   = sum(gdata[dsm][b]["hr"]      for b in gdata[dsm])
                ndel = math.ceil(vis / capacite) if capacite > 0 else "-"
                bg   = "#FFF3CD" if isinstance(ndel, int) and ndel > 5 else "#EBF5FB"
                row  = t.rowCount(); t.insertRow(row)
                for ci, val in enumerate([dsm, med, r, hr, vis, f"{ndel} dél."]):
                    it = _item(val, bg, align=Qt.AlignLeft if ci == 0 else Qt.AlignCenter)
                    t.setItem(row, ci, it)
            t.setSortingEnabled(True)
            grp_l.addWidget(t)
            cv_layout.addWidget(grp)

        # Légende
        leg = QWidget()
        leg_l = QHBoxLayout(leg)
        leg_l.setContentsMargins(8, 0, 8, 0)
        for txt, col in [("🟢 Tout local (R)", "#D4EDDA"),
                         ("🟡 Tout déplacement (HR)", "#FFF3CD"),
                         ("🔵 Mixte R+HR", "#E8F4FD")]:
            lbl = QLabel(txt)
            lbl.setStyleSheet(
                f"background:{col}; color:#E8F0FE; padding:4px 8px; border-radius:3px; font-size:8pt;"
            )
            leg_l.addWidget(lbl)
        leg_l.addStretch()
        cv_layout.addWidget(leg)
        cv_layout.addStretch()

        self.notebook.setCurrentWidget(self._tab4)
        self.status.setText(
            f"  ✔ Analyse — {total_med_global} médecins | {len(gammes)} gammes"
            f" | capacité {capacite} vis./dél."
        )

    # ── Tab 1 : Résultats ─────────────────────────────────────────────────────

    def _afficher_resultats(self, params):
        # Vider tab
        for i in reversed(range(self._tab1.layout().count())):
            w = self._tab1.layout().itemAt(i).widget()
            if w: w.deleteLater()
        # Vider stats bar
        while self._stats_layout.count():
            it = self._stats_layout.takeAt(0)
            if it.widget(): it.widget().deleteLater()

        gammes = params["gammes"]
        all_r  = list(self.results.values())
        avg    = sum(r["total_ceil"] for r in all_r) / len(all_r) if all_r else 0
        tot    = sum(r["total_ceil"] for r in all_r)
        taux   = sum(r["med_visites"] for r in all_r) / max(1, sum(r["med_total"] for r in all_r)) * 100

        # Stats boxes
        for label, val, color in [
            ("Total délégués", str(tot), COLOR_PRIMARY),
            ("Couverture",     f"{taux:.0f}%", "#4B2770"),
        ]:
            box = QLabel(f"{val}\n{label}")
            box.setStyleSheet(
                f"background:{color}; color:white; padding:8px 14px; border-radius:6px;"
                f" font-weight:700; font-size:12pt; qproperty-alignment:AlignCenter;"
            )
            box.setAlignment(Qt.AlignCenter)
            self._stats_layout.addWidget(box)
        self._stats_layout.addStretch()

        # Table
        cols = ["DSM"] + [f"Délég. {g['nom']}" for g in gammes] + ["Total délégués", "Couverture %"]
        widths = [200] + [90] * len(gammes) + [110, 100]
        t = _table(cols, widths)
        t.itemDoubleClicked.connect(lambda item: self._detail_dsm(t))

        for dsm, r in self.results.items():
            bg  = "#FFE0E0" if r["total_ceil"] > avg * 1.2 else None
            row = t.rowCount(); t.insertRow(row)
            vals = [dsm] + [r["gammes"][i]["del_ceil"] for i in range(len(gammes))] + \
                   [r["total_ceil"], f"{r['taux_couverture']}%"]
            for ci, v in enumerate(vals):
                al = Qt.AlignLeft if ci == 0 else Qt.AlignCenter
                t.setItem(row, ci, _item(v, bg, align=al))

        # Ligne TOTAL
        row = t.rowCount(); t.insertRow(row)
        tot_vals = ["TOTAL"] + \
                   [sum(r["gammes"][i]["del_ceil"] for r in self.results.values()) for i in range(len(gammes))] + \
                   [tot, f"{taux:.1f}%"]
        for ci, v in enumerate(tot_vals):
            al = Qt.AlignLeft if ci == 0 else Qt.AlignCenter
            t.setItem(row, ci, _item(v, "#D6E4F0", bold=True, align=al))

        t.setSortingEnabled(True)
        self._tab1.layout().addWidget(t)
        cap = params["visites_jour"] * params["nb_semaines"] * 5
        self.status.setText(
            f"  ✔ Calcul OK — {len(self.results)} DSM | {len(gammes)} gammes"
            f" | Capacité {cap} vis./délégué"
        )

    def _detail_dsm(self, table):
        row = table.currentRow()
        if row < 0: return
        dsm = table.item(row, 0).text()
        if dsm == "TOTAL" or dsm not in self.results: return
        r   = self.results[dsm]
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Détail — {dsm}")
        dlg.resize(820, 440)
        layout = QVBoxLayout(dlg)

        hdr = QLabel(f"  {dsm}")
        hdr.setStyleSheet(
            f"background:{COLOR_PRIMARY}; color:white; padding:8px 12px;"
            f" font-size:11pt; font-weight:700;"
        )
        layout.addWidget(hdr)

        info = QWidget()
        info_l = QHBoxLayout(info)
        for i, gd in enumerate(r["gammes"]):
            col = COLORS_GAMME[i % len(COLORS_GAMME)]
            lbl = QLabel(f"Gamme {gd['nom']} : {gd['del_exact']} → {gd['del_ceil']} dél.")
            lbl.setStyleSheet(
                f"background:{col}; color:white; padding:6px 10px; border-radius:4px;"
                f" font-weight:700; font-size:9pt;"
            )
            info_l.addWidget(lbl)
        cov_lbl = QLabel(f"Couverture : {r['taux_couverture']}%")
        cov_lbl.setStyleSheet(
            "background:#7E57C2; color:white; padding:6px 10px; border-radius:4px;"
            " font-weight:700; font-size:9pt;"
        )
        info_l.addWidget(cov_lbl)
        info_l.addStretch()
        layout.addWidget(info)

        last_params = self._last_params
        data_agg = store.agreger(structures_exclues=last_params.get("structures_exclues", set()))
        dd   = data_agg.get(dsm, {p: {} for p in POTENTIELS})
        cols = ["Potentiel"] + store.specialites + ["Total"]
        t    = _table(cols, [75] + [80] * len(store.specialites) + [70])
        for pot in POTENTIELS:
            row_idx = t.rowCount(); t.insertRow(row_idx)
            tot = 0
            t.setItem(row_idx, 0, _item(pot))
            for ci, spec in enumerate(store.specialites, 1):
                nb = dd.get(pot, {}).get(spec, 0)
                t.setItem(row_idx, ci, _item(nb if nb else "", align=Qt.AlignCenter))
                tot += nb
            t.setItem(row_idx, len(store.specialites) + 1, _item(tot, bold=True))
        t.setSortingEnabled(True)
        layout.addWidget(t)

        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(dlg.reject)
        layout.addWidget(bb)
        dlg.exec_()

    # ── Tab 2 : Analyse Potentiel ─────────────────────────────────────────────

    def _afficher_analyse_potentiel(self):
        for i in reversed(range(self._tab2.layout().count())):
            w = self._tab2.layout().itemAt(i).widget()
            if w: w.deleteLater()
        cols = ["DSM", "Total", "A", "Ad", "B", "C", "% A", "% Ad", "% B", "% C"]
        t    = _table(cols, [200, 75, 60, 60, 60, 60, 70, 70, 70, 70])
        ta = tb = tc = td = 0
        for dsm, r in self.results.items():
            a, ad, b, c = (r["potentiel"]["A"], r["potentiel"]["Ad"],
                           r["potentiel"]["B"], r["potentiel"]["C"])
            tot = a + ad + b + c
            ta += a; tb += ad; tc += b; td += c
            row = t.rowCount(); t.insertRow(row)
            for ci, v in enumerate([dsm, tot, a, ad, b, c,
                                     f"{a/tot*100:.1f}%" if tot else "0%",
                                     f"{ad/tot*100:.1f}%" if tot else "0%",
                                     f"{b/tot*100:.1f}%" if tot else "0%",
                                     f"{c/tot*100:.1f}%" if tot else "0%"]):
                t.setItem(row, ci, _item(v, align=Qt.AlignLeft if ci == 0 else Qt.AlignCenter))
        tg = ta + tb + tc + td
        if tg:
            row = t.rowCount(); t.insertRow(row)
            for ci, v in enumerate(["TOTAL", tg, ta, tb, tc, td,
                                     f"{ta/tg*100:.1f}%", f"{tb/tg*100:.1f}%",
                                     f"{tc/tg*100:.1f}%", f"{td/tg*100:.1f}%"]):
                t.setItem(row, ci, _item(v, "#D6E4F0", bold=True,
                                         align=Qt.AlignLeft if ci == 0 else Qt.AlignCenter))
        t.setSortingEnabled(True)
        self._tab2.layout().addWidget(t)

    # ── Tab 3 : Mix par Gamme ─────────────────────────────────────────────────

    def _afficher_mix_par_gamme(self, params):
        for i in reversed(range(self._tab3.layout().count())):
            w = self._tab3.layout().itemAt(i).widget()
            if w: w.deleteLater()

        capacite = params["visites_jour"] * params["nb_semaines"] * 5
        PALETTE  = ["#1F4E79", "#2E75B6", "#375623", "#7B3F00",
                    "#843C0C", "#4B2770", "#C00000", "#0070C0", "#FF6600", "#70AD47"]

        # Sélecteur DSM
        sel_bar = QWidget()
        sel_l   = QHBoxLayout(sel_bar)
        sel_l.setContentsMargins(6, 4, 6, 4)
        sel_l.addWidget(QLabel("DSM :"))
        self._dsm_mix_cb = QComboBox()
        self._dsm_mix_cb.addItems(["— Tous —"] + store.dsms)
        sel_l.addWidget(self._dsm_mix_cb)
        sel_l.addStretch()
        self._tab3.layout().addWidget(sel_bar)

        # Zone scrollable
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._mix_content = QWidget()
        self._mix_content.setLayout(QVBoxLayout())
        self._mix_content.layout().setContentsMargins(6, 6, 6, 6)
        self._mix_content.layout().setSpacing(10)
        scroll.setWidget(self._mix_content)
        self._tab3.layout().addWidget(scroll)

        self._mix_params = params
        self._mix_cap    = capacite
        self._mix_pal    = PALETTE
        self._dsm_mix_cb.currentIndexChanged.connect(self._draw_mix)
        self._draw_mix()

    def _draw_mix(self):
        while self._mix_content.layout().count():
            it = self._mix_content.layout().takeAt(0)
            if it.widget(): it.widget().deleteLater()

        params   = self._mix_params
        capacite = self._mix_cap
        PALETTE  = self._mix_pal
        data_agg = store.agreger(structures_exclues=params.get("structures_exclues", set()))
        val = self._dsm_mix_cb.currentText()
        dsm_filter = None if val == "— Tous —" else val
        dsms_list  = [dsm_filter] if dsm_filter else list(data_agg.keys())

        for g_i, g in enumerate(params["gammes"]):
            if not g["specs"]: continue
            spec_vis = {}
            for dsm in dsms_list:
                dd = data_agg.get(dsm, {})
                for spec in g["specs"]:
                    sp    = params["spec_pct"].get(spec, 1.0) * params["taux_global"]
                    pct_c = params["pct_c"] / 100
                    v     = dd.get("A", {}).get(spec, 0) * sp
                    v    += dd.get("Ad",{}).get(spec, 0) * sp
                    v    += dd.get("B", {}).get(spec, 0) * sp
                    v    += dd.get("C", {}).get(spec, 0) * pct_c * sp
                    spec_vis[spec] = spec_vis.get(spec, 0) + v

            total_v = sum(spec_vis.values())
            if total_v == 0: continue

            color = COLORS_GAMME[g_i % len(COLORS_GAMME)]
            grp   = QGroupBox(f" Gamme {g['nom']} ")
            grp.setStyleSheet(
                f"QGroupBox {{ border:2px solid {color}; border-radius:5px;"
                f" margin-top:10px; padding-top:8px; }}"
                f"QGroupBox::title {{ color:{color}; font-weight:700; }}"
            )
            g_l = QVBoxLayout(grp)

            header_lbl = QLabel(
                f"Total visites : {int(total_v):,}  |  Délégués : {math.ceil(total_v/capacite)}"
            )
            header_lbl.setStyleSheet(
                "background:#1E2D40; color:#1E88E5; padding:5px 8px; border-radius:4px;"
                " font-weight:700; font-size:9pt;"
            )
            g_l.addWidget(header_lbl)

            # Barre matplotlib
            specs_s = sorted(spec_vis, key=lambda s: spec_vis[s], reverse=True)
            pcts    = [spec_vis[s] / total_v * 100 for s in specs_s]

            fig = Figure(figsize=(8, 0.9), dpi=96, facecolor="#F5F7FA")
            ax  = fig.add_subplot(111)
            ax.set_facecolor("#F5F7FA")
            fig.subplots_adjust(left=0.01, right=0.99, top=0.7, bottom=0.3)
            left = 0
            for i, (sp, pct) in enumerate(zip(specs_s, pcts)):
                c = PALETTE[i % len(PALETTE)]
                ax.barh(0, pct, left=left, color=c, height=0.6,
                        edgecolor="white", linewidth=0.5)
                if pct >= 4:
                    ax.text(left + pct / 2, 0, f"{pct:.0f}%",
                            ha="center", va="center", fontsize=7,
                            color="white", fontweight="bold")
                left += pct
            ax.set_xlim(0, 100); ax.set_ylim(-0.5, 0.5); ax.axis("off")
            canvas = FigureCanvasQTAgg(fig)
            canvas.setFixedHeight(90)
            g_l.addWidget(canvas)

            # Légende
            leg_w = QWidget()
            leg_l = QGridLayout(leg_w)
            leg_l.setSpacing(4)
            for i, (sp, pct) in enumerate(zip(specs_s, pcts)):
                c    = PALETTE[i % len(PALETTE)]
                cell = QLabel(f"■  {sp} — {pct:.1f}% ({int(spec_vis[sp]):,})")
                cell.setStyleSheet(f"color:{c}; font-size:8pt; background:transparent;")
                leg_l.addWidget(cell, i // 3, i % 3)
            g_l.addWidget(leg_w)
            self._mix_content.layout().addWidget(grp)
        self._mix_content.layout().addStretch()

    # ── Export ────────────────────────────────────────────────────────────────

    def _exporter(self):
        if not self.results:
            QMessageBox.warning(self, "Aucun résultat", "Lancez d'abord le calcul")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Enregistrer", "Dimensionnement_Delegues.xlsx", "Excel (*.xlsx)"
        )
        if not path: return
        params   = self._get_params()
        data_agg = store.agreger(structures_exclues=params.get("structures_exclues", set()))
        try:
            exporter_excel(self.results, params, data_agg, store.specialites, path)
            QMessageBox.information(self, "Export réussi", f"Fichier sauvegardé :\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Erreur export", str(e))