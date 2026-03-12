"""
modules/gammes/ui.py — Constructeur de Gammes (PyQt5).
"""
import os

try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QSplitter, QScrollArea,
    QGroupBox, QLabel, QLineEdit, QPushButton, QComboBox,
    QFrame, QGridLayout, QFileDialog, QMessageBox,
    QButtonGroup, QAbstractItemView, QSizePolicy,
    QListWidget, QListWidgetItem, QCheckBox
)
from PyQt5.QtCore  import Qt, QMimeData
from PyQt5.QtGui   import QColor, QBrush, QFont, QDrag

from core.config import COLOR_PRIMARY, COLOR_BG, COLOR_ACCENT, COLORS_GAMME
from core.data   import store
from core.logger import log

from modules.gammes.calcul import (
    proposer_repartition, calculer_cibles_gamme,
    trier_produits_gamme, get_cibles,
    STATUT_LABELS, STATUT_ORDRE
)

# ── Couleurs ───────────────────────────────────────────────────────────────────

STATUT_COLORS = {
    "star":       {"bg": "#FFF8E7", "fg": "#B8860B", "badge": "#F59E0B"},
    "vache":      {"bg": "#F0FFF4", "fg": "#276749", "badge": "#10B981"},
    "complement": {"bg": "#F5F3FF", "fg": "#4C1D95", "badge": "#6366F1"},
}
GAMME_COLORS    = ["#1F4E79", "#375623", "#7B3F00", "#4B2770", "#C00000"]
NB_OPTIONS      = [2, 3, 4, 5]


# ── Helpers ────────────────────────────────────────────────────────────────────

def _btn(text, color, callback, height=32):
    b = QPushButton(text)
    b.setFixedHeight(height)
    b.setStyleSheet(
        f"QPushButton {{ background:{color}; color:white; border:none; border-radius:5px;"
        f" padding:4px 10px; font-weight:700; font-size:9pt; }}"
        f"QPushButton:hover {{ background:{_dk(color)}; }}"
    )
    b.clicked.connect(callback)
    return b


def _dk(h, amt=20):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"#{max(0,r-amt):02x}{max(0,g-amt):02x}{max(0,b-amt):02x}"


# ── Classe principale ──────────────────────────────────────────────────────────

class GammesUI(QWidget):

    def __init__(self, parent=None, dim_ui=None):
        super().__init__(parent)
        self.dim_ui    = dim_ui
        self.produits  = []
        self.gammes    = []
        self.nb_gammes = 4
        self._tabs_ref = None
        self._build_ui()

    def set_tabs(self, tabs):
        """Référence vers le QTabWidget principal pour navigation."""
        self._tabs_ref = tabs

    # ── Build UI ───────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        hdr = QLabel("  Constructeur de Gammes")
        hdr.setFixedHeight(40)
        hdr.setStyleSheet(
            f"background:{COLOR_PRIMARY}; color:white; font-size:11pt; font-weight:700;"
        )
        root.addWidget(hdr)

        # Splitter
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(3)
        root.addWidget(splitter, 1)

        # ── Panneau gauche ─────────────────────────────────────────────────────
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFixedWidth(335)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_w = QWidget()
        left_l = QVBoxLayout(left_w)
        left_l.setContentsMargins(6, 6, 6, 6)
        left_l.setSpacing(6)
        left_scroll.setWidget(left_w)

        self._build_left(left_l)
        left_l.addStretch()
        splitter.addWidget(left_scroll)

        # ── Panneau droit ──────────────────────────────────────────────────────
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        self._right_w = QWidget()
        self._right_l = QVBoxLayout(self._right_w)
        self._right_l.setContentsMargins(6, 6, 6, 6)
        self._right_l.setSpacing(8)
        right_scroll.setWidget(self._right_w)
        splitter.addWidget(right_scroll)
        splitter.setSizes([335, 900])

        # Status
        self.status = QLabel("  Chargez un fichier Excel de portefeuille produit")
        self.status.setStyleSheet(
            f"background:{COLOR_PRIMARY}; color:white; padding:5px 10px; font-size:9pt;"
        )
        self.status.setFixedHeight(26)
        root.addWidget(self.status)

    def _build_left(self, layout):
        # ── Fichier ────────────────────────────────────────────────────────────
        grp_file = QGroupBox(" Portefeuille Produit ")
        gf_l = QVBoxLayout(grp_file)
        self.lbl_file = QLabel("Aucun fichier chargé")
        self.lbl_file.setStyleSheet("color:gray; font-size:8pt; background:transparent;")
        self.lbl_file.setWordWrap(True)
        gf_l.addWidget(self.lbl_file)
        btn_row = QWidget()
        br_l = QHBoxLayout(btn_row)
        br_l.setContentsMargins(0, 0, 0, 0)
        br_l.addWidget(_btn("📂 Parcourir", "#2E75B6", self._charger_fichier, 28))
        br_l.addWidget(_btn("Demo Galenica", "#375623", self._charger_demo, 28))
        gf_l.addWidget(btn_row)
        layout.addWidget(grp_file)

        # ── Sync / Send ────────────────────────────────────────────────────────
        layout.addWidget(_btn("🔄 Sync depuis Dimensionnement", "#1F4E79", self._sync_depuis_dim))
        layout.addWidget(_btn("→ Envoyer vers Dimensionnement", "#4B2770", self._envoyer_vers_dim))

        # ── Nombre de gammes ────────────────────────────────────────────────────
        grp_nb = QGroupBox(" Nombre de Gammes ")
        nb_l   = QHBoxLayout(grp_nb)
        self._nb_btns = {}
        for n in NB_OPTIONS:
            btn = QPushButton(str(n))
            btn.setFixedSize(40, 40)
            btn.setFont(QFont("Segoe UI", 12, QFont.Bold))
            btn.clicked.connect(lambda _, x=n: self._set_nb_gammes(x))
            self._nb_btns[n] = btn
            nb_l.addWidget(btn)
        nb_l.addStretch()
        self._update_nb_btns()
        layout.addWidget(grp_nb)

        # ── Produits ─────────────────────────────────────────────────────────────
        grp_prod = QGroupBox(" Produits — Statut & Pondération ")
        gp_l = QVBoxLayout(grp_prod)
        info = QLabel("⭐ Star  🐄 Vache  ➕ Compl.  |  % = pondération visite")
        info.setStyleSheet(
            "background:#2A2210; color:#FB8C00; font-size:7pt; font-style:italic;"
            " padding:3px 5px; border-radius:3px;"
        )
        gp_l.addWidget(info)

        self._prod_scroll = QScrollArea()
        self._prod_scroll.setWidgetResizable(True)
        self._prod_scroll.setMinimumHeight(300)
        self._prod_inner = QWidget()
        self._prod_inner.setLayout(QVBoxLayout())
        self._prod_inner.layout().setContentsMargins(2, 2, 2, 2)
        self._prod_inner.layout().setSpacing(3)
        self._prod_inner.layout().addStretch()
        self._prod_scroll.setWidget(self._prod_inner)
        gp_l.addWidget(self._prod_scroll)
        layout.addWidget(grp_prod)

    # ── Données ────────────────────────────────────────────────────────────────

    def _charger_demo(self):
        self.produits = [
            {"nom":"AZ",           "dci":"Azithromycine",                   "statut":"star",       "gamme_idx":None,"pct":100,"exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"BIOTIC PLUS",  "dci":"Amoxicilline/Acide Clavulanique", "statut":"star",       "gamme_idx":None,"pct":100,"exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"CLARIL",       "dci":"Clarithromycine",                 "statut":"complement", "gamme_idx":None,"pct":40, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"METROZAL",     "dci":"Métronidazole",                   "statut":"complement", "gamme_idx":None,"pct":40, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"NEOMOX",       "dci":"Amoxicilline",                    "statut":"vache",      "gamme_idx":None,"pct":70, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"PROFLOX",      "dci":"Ciprofloxacine",                  "statut":"star",       "gamme_idx":None,"pct":100,"exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"CODAMOL PLUS", "dci":"Paracétamol+Caféine+Codéine",    "statut":"vache",      "gamme_idx":None,"pct":70, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"DIFAL",        "dci":"Diclofénac",                      "statut":"star",       "gamme_idx":None,"pct":100,"exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"PRODOL",       "dci":"Ibuprofène",                      "statut":"vache",      "gamme_idx":None,"pct":70, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"BEVIRAN",      "dci":"Mébévérine",                      "statut":"vache",      "gamme_idx":None,"pct":70, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"COLISPASM",    "dci":"Phloroglucinol",                   "statut":"vache",      "gamme_idx":None,"pct":70, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"IPP",          "dci":"Oméprazole",                      "statut":"vache",      "gamme_idx":None,"pct":70, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"PYROSIX",      "dci":"Alginate de Sodium",              "statut":"complement", "gamme_idx":None,"pct":40, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"BUTAMYL",      "dci":"Salbutamol",                      "statut":"complement", "gamme_idx":None,"pct":40, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"ERGIC",        "dci":"Desloratadine",                   "statut":"complement", "gamme_idx":None,"pct":40, "exclu":False,"coprom":False,"coprom_gamme":None},
            {"nom":"NEOPRED",      "dci":"Prednisolone",                    "statut":"complement", "gamme_idx":None,"pct":40, "exclu":False,"coprom":False,"coprom_gamme":None},
        ]
        self._appliquer_repartition()
        self.lbl_file.setText("Données démonstration Galenica (16 produits)")
        self.lbl_file.setStyleSheet("color:#375623; font-size:8pt; background:transparent;")
        self.status.setText(f"  ✔ 16 produits chargés | {self.nb_gammes} gammes proposées")

    def _charger_fichier(self):
        if not HAS_OPENPYXL:
            QMessageBox.critical(self, "Erreur", "openpyxl non installé\npip install openpyxl")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Ouvrir", "", "Excel (*.xlsx *.xls)")
        if not path: return
        try:
            wb   = openpyxl.load_workbook(path)
            ws   = wb.active
            rows = list(ws.iter_rows(values_only=True))
            if not rows: raise ValueError("Fichier vide")
            header_idx = col_nom = col_dci = -1
            for ri, row in enumerate(rows):
                header = [str(h).strip().lower() if h else "" for h in row]
                for i, h in enumerate(header):
                    if "nom" in h: col_nom = i
                    if "dci" in h: col_dci = i
                if col_nom >= 0 and col_dci >= 0:
                    header_idx = ri; break
            if col_nom < 0 or col_dci < 0:
                raise ValueError('Colonnes "Nom" et "DCI" introuvables')
            self.produits = []
            for row in rows[header_idx + 1:]:
                nom = str(row[col_nom]).strip() if row[col_nom] else ""
                dci = str(row[col_dci]).strip() if row[col_dci] else ""
                if nom and dci and nom.lower() != "none":
                    self.produits.append({
                        "nom":nom,"dci":dci,"statut":"vache",
                        "gamme_idx":None,"pct":70,"exclu":False,
                        "coprom":False,"coprom_gamme":None
                    })
            if not self.produits: raise ValueError("Aucun produit trouvé")
            self._appliquer_repartition()
            self.lbl_file.setText(os.path.basename(path))
            self.lbl_file.setStyleSheet("color:#375623; font-size:8pt; background:transparent;")
            self.status.setText(f"  ✔ {len(self.produits)} produits | {self.nb_gammes} gammes")
        except Exception as e:
            QMessageBox.critical(self, "Erreur", str(e))

    def _appliquer_repartition(self):
        actifs = [p for p in self.produits if not p["exclu"]]
        self.gammes = proposer_repartition(actifs, self.nb_gammes)
        self._render_all()

    # ── Sync ────────────────────────────────────────────────────────────────────

    def _sync_depuis_dim(self):
        if not self.dim_ui:
            QMessageBox.critical(self, "Erreur", "Dimensionnement non disponible"); return
        gammes_dim = self.dim_ui.get_gammes()
        if not gammes_dim:
            QMessageBox.warning(self, "Vide", "Configurez d'abord les gammes dans Dimensionnement"); return
        nb   = len(gammes_dim)
        noms = [g["nom"] for g in gammes_dim]
        self.nb_gammes = nb
        if self.gammes:
            anciens = {i: g["produits"][:] for i, g in enumerate(self.gammes)}
            self.gammes = []
            for i, nom in enumerate(noms):
                self.gammes.append({"nom": nom, "produits": anciens.get(i, [])})
            for i in range(nb, len(anciens)):
                for p in anciens.get(i, []):
                    if p not in self.gammes[0]["produits"]:
                        self.gammes[0]["produits"].append(p)
        else:
            self.gammes = [{"nom": nom, "produits": []} for nom in noms]
        for p in self.produits:
            if p.get("gamme_idx") is not None and p["gamme_idx"] >= nb: p["gamme_idx"] = 0
            if p.get("coprom_gamme") is not None and p["coprom_gamme"] >= nb:
                p["coprom_gamme"] = None; p["coprom"] = False
        self._update_nb_btns()
        if self.produits: self._render_all()
        self.status.setText(f"  ✔ Sync OK — {nb} gammes : {' | '.join(noms)}")

    def _envoyer_vers_dim(self):
        if not self.gammes:
            QMessageBox.warning(self, "Aucune gamme", "Construisez d'abord vos gammes"); return
        if not self.dim_ui:
            QMessageBox.critical(self, "Erreur", "Dimensionnement non disponible"); return
        gammes_dim = []
        for g in self.gammes:
            prods = [p for p in self.produits if p["nom"] in g["produits"] and not p["exclu"]]
            specs = set()
            for p in prods:
                for cible in get_cibles(p["dci"]):
                    specs.add(cible)
            gammes_dim.append({"nom": g["nom"], "specs_cibles": specs})
        self.dim_ui.recevoir_gammes(gammes_dim)
        if self._tabs_ref:
            for i in range(self._tabs_ref.count()):
                if "Dimensionnement" in self._tabs_ref.tabText(i):
                    self._tabs_ref.setCurrentIndex(i); break
        self.status.setText(f"  ✔ {len(gammes_dim)} gammes envoyées vers Dimensionnement")

    # ── Actions ─────────────────────────────────────────────────────────────────

    def _set_nb_gammes(self, n):
        self.nb_gammes = n
        self._update_nb_btns()
        if self.produits: self._appliquer_repartition()

    def _update_nb_btns(self):
        for n, btn in self._nb_btns.items():
            if n == self.nb_gammes:
                btn.setStyleSheet(
                    f"background:{COLOR_PRIMARY}; color:white; border-radius:5px;"
                    f" font-size:12pt; font-weight:700;"
                )
            else:
                btn.setStyleSheet(
                    "background:#243347; color:#E8F0FE; border-radius:5px;"
                    " font-size:12pt; font-weight:700;"
                )

    def _set_statut(self, nom, statut):
        p = next((x for x in self.produits if x["nom"] == nom), None)
        if p: p["statut"] = statut; self._render_all()

    def _set_pct(self, nom, value):
        p = next((x for x in self.produits if x["nom"] == nom), None)
        if p:
            try: p["pct"] = max(0, min(100, int(value)))
            except ValueError: pass

    def _exclure(self, nom):
        p = next((x for x in self.produits if x["nom"] == nom), None)
        if p:
            p["exclu"] = True
            for g in self.gammes:
                if nom in g["produits"]: g["produits"].remove(nom)
            self._render_all()

    def _reaffecter(self, nom):
        p = next((x for x in self.produits if x["nom"] == nom), None)
        if p:
            p["exclu"] = False; p["gamme_idx"] = 0
            if self.gammes and nom not in self.gammes[0]["produits"]:
                self.gammes[0]["produits"].append(nom)
            self._render_all()

    def _deplacer_vers(self, nom, idx_dest):
        for g in self.gammes:
            if nom in g["produits"]: g["produits"].remove(nom)
        p = next((x for x in self.produits if x["nom"] == nom), None)
        if p and 0 <= idx_dest < len(self.gammes):
            p["gamme_idx"] = idx_dest
            self.gammes[idx_dest]["produits"].append(nom)
        self._render_all()

    def _move_up(self, gamme_idx, prod_nom):
        g = self.gammes[gamme_idx]
        i = g["produits"].index(prod_nom)
        if i > 0:
            g["produits"][i], g["produits"][i-1] = g["produits"][i-1], g["produits"][i]
            self._render_gammes()

    def _move_down(self, gamme_idx, prod_nom):
        g = self.gammes[gamme_idx]
        i = g["produits"].index(prod_nom)
        if i < len(g["produits"]) - 1:
            g["produits"][i], g["produits"][i+1] = g["produits"][i+1], g["produits"][i]
            self._render_gammes()

    def _toggle_coprom(self, nom):
        p = next((x for x in self.produits if x["nom"] == nom), None)
        if not p: return
        p["coprom"] = not p.get("coprom", False)
        if not p["coprom"]:
            old = p.get("coprom_gamme")
            if old is not None and old < len(self.gammes):
                g_old = self.gammes[old]
                if nom in g_old["produits"] and old != p.get("gamme_idx"):
                    g_old["produits"].remove(nom)
            p["coprom_gamme"] = None
        elif self.gammes:
            idx_actuel = p.get("gamme_idx") or 0
            for i, g in enumerate(self.gammes):
                if i != idx_actuel:
                    p["coprom_gamme"] = i
                    if nom not in g["produits"]: g["produits"].append(nom)
                    break
        self._render_all()

    def _renommer_gamme(self, idx, edit):
        if 0 <= idx < len(self.gammes):
            self.gammes[idx]["nom"] = edit.text()

    # ── Render ──────────────────────────────────────────────────────────────────

    def _render_all(self):
        self._render_produits_list()
        self._render_gammes()

    def _render_produits_list(self):
        layout = self._prod_inner.layout()
        while layout.count():
            it = layout.takeAt(0)
            if it.widget(): it.widget().deleteLater()

        actifs = [p for p in self.produits if not p["exclu"]]
        if not actifs:
            lbl = QLabel("Aucun produit actif")
            lbl.setStyleSheet("color:gray; font-style:italic; background:transparent;")
            layout.addWidget(lbl)
            layout.addStretch()
            return

        for p in actifs:
            self._render_produit_row(p)
        layout.addStretch()

    def _render_produit_row(self, p):
        card = QFrame()
        card.setFrameShape(QFrame.Box)
        col = STATUT_COLORS[p.get("statut", "complement")]
        card.setStyleSheet(
            f"QFrame {{ background:{col['bg']}; border:1px solid #CBD5E0; border-radius:5px; }}"
        )
        c_l = QVBoxLayout(card)
        c_l.setContentsMargins(8, 6, 8, 6)
        c_l.setSpacing(4)

        # Ligne 1 : nom + DCI
        row1 = QWidget()
        row1.setStyleSheet("background:transparent;")
        r1l  = QHBoxLayout(row1)
        r1l.setContentsMargins(0,0,0,0)
        nom_lbl = QLabel(p["nom"])
        nom_lbl.setStyleSheet(f"font-weight:700; font-size:9pt; color:#E8F0FE; background:transparent;")
        dci_lbl = QLabel(p["dci"])
        dci_lbl.setStyleSheet("font-size:7pt; color:#90A4AE; background:transparent;")
        r1l.addWidget(nom_lbl)
        r1l.addWidget(dci_lbl, 1)
        c_l.addWidget(row1)

        # Ligne 2 : statuts + % + exclure
        row2 = QWidget()
        row2.setStyleSheet("background:transparent;")
        r2l  = QHBoxLayout(row2)
        r2l.setContentsMargins(0,0,0,0)
        r2l.setSpacing(4)
        for statut in ["star", "vache", "complement"]:
            sc     = STATUT_COLORS[statut]
            label  = {"star":"⭐","vache":"🐄","complement":"➕"}[statut]
            is_sel = p["statut"] == statut
            btn    = QPushButton(label)
            btn.setFixedSize(30, 22)
            bg_b   = sc["badge"] if is_sel else "#E2E8F0"
            fg_b   = "white"     if is_sel else "#374151"
            btn.setStyleSheet(
                f"background:{bg_b}; color:{fg_b}; border:none; border-radius:3px;"
                f" font-size:9pt;"
            )
            btn.clicked.connect(lambda _, n=p["nom"], s=statut: self._set_statut(n, s))
            r2l.addWidget(btn)

        pct_lbl = QLabel("%")
        pct_lbl.setStyleSheet("font-size:8pt; color:#90A4AE; background:transparent;")
        r2l.addWidget(pct_lbl)
        pct_edit = QLineEdit(str(p["pct"]))
        pct_edit.setFixedWidth(40)
        pct_edit.setFixedHeight(22)
        pct_edit.textChanged.connect(lambda v, n=p["nom"]: self._set_pct(n, v))
        r2l.addWidget(pct_edit)
        r2l.addStretch()

        del_btn = QPushButton("✕")
        del_btn.setFixedSize(24, 22)
        del_btn.setStyleSheet(
            "background:#FED7D7; color:#C53030; border:none; border-radius:3px;"
            " font-weight:700;"
        )
        del_btn.clicked.connect(lambda _, n=p["nom"]: self._exclure(n))
        r2l.addWidget(del_btn)
        c_l.addWidget(row2)

        # Ligne 3 : co-promotion
        row3 = QWidget()
        row3.setStyleSheet("background:transparent;")
        r3l  = QHBoxLayout(row3)
        r3l.setContentsMargins(0,0,0,0)
        r3l.setSpacing(6)
        is_cop = p.get("coprom", False)
        cop_btn = QPushButton("⚡ Co-promu")
        cop_btn.setFixedHeight(22)
        cop_btn.setStyleSheet(
            f"background:{'#7C3AED' if is_cop else '#E2E8F0'};"
            f" color:{'white' if is_cop else '#374151'}; border:none; border-radius:3px;"
            f" font-size:7pt; font-weight:700; padding:0 5px;"
        )
        cop_btn.clicked.connect(lambda _, n=p["nom"]: self._toggle_coprom(n))
        r3l.addWidget(cop_btn)

        if is_cop and len(self.gammes) > 1:
            cop_cb = QComboBox()
            cop_cb.setFixedHeight(22)
            for i, g in enumerate(self.gammes):
                cop_cb.addItem(f"{i}: {g['nom']}", i)
            if p.get("coprom_gamme") is not None:
                cop_cb.setCurrentIndex(p["coprom_gamme"])
            cop_cb.currentIndexChanged.connect(
                lambda _, n=p["nom"], cb=cop_cb: self._set_coprom_gamme_cb(n, cb)
            )
            r3l.addWidget(cop_cb)
        r3l.addStretch()
        c_l.addWidget(row3)

        self._prod_inner.layout().addWidget(card)

    def _set_coprom_gamme_cb(self, nom, cb):
        p = next((x for x in self.produits if x["nom"] == nom), None)
        if not p: return
        idx_dest = cb.currentData()
        old = p.get("coprom_gamme")
        if old is not None and old < len(self.gammes):
            g_old = self.gammes[old]
            if nom in g_old["produits"] and old != p.get("gamme_idx"):
                g_old["produits"].remove(nom)
        p["coprom_gamme"] = idx_dest
        if idx_dest < len(self.gammes) and nom not in self.gammes[idx_dest]["produits"]:
            self.gammes[idx_dest]["produits"].append(nom)
        self._render_gammes()

    def _render_gammes(self):
        while self._right_l.count():
            it = self._right_l.takeAt(0)
            if it.widget(): it.widget().deleteLater()

        if not self.gammes:
            lbl = QLabel("Chargez un portefeuille pour commencer")
            lbl.setStyleSheet("color:gray; font-style:italic; font-size:10pt; background:transparent;")
            lbl.setAlignment(Qt.AlignCenter)
            self._right_l.addWidget(lbl)
            self._right_l.addStretch()
            return

        nb_cols = 2 if len(self.gammes) >= 3 else 1
        grid_w  = QWidget()
        grid_l  = QGridLayout(grid_w)
        grid_l.setSpacing(8)

        for gi, g in enumerate(self.gammes):
            col = gi % nb_cols
            row = gi // nb_cols
            self._render_gamme_card(grid_l, gi, g, row, col)

        self._right_l.addWidget(grid_w)

        # Produits exclus en bas
        exclus = [p for p in self.produits if p["exclu"]]
        if exclus:
            na_grp = QGroupBox(" 🚫 Produits non affectés ")
            na_grp.setStyleSheet(
                "QGroupBox { background:#2A2210; border:1px solid #F59E0B; border-radius:5px;"
                " margin-top:8px; padding-top:8px; }"
                "QGroupBox::title { color:#FB8C00; font-weight:700; }"
            )
            na_l = QHBoxLayout(na_grp)
            na_l.setSpacing(6)
            for p in exclus:
                chip = QFrame()
                chip.setStyleSheet(
                    "background:#3A2A10; border:1px solid #F59E0B; border-radius:4px;"
                )
                ch_l = QHBoxLayout(chip)
                ch_l.setContentsMargins(6, 3, 6, 3)
                ch_l.addWidget(QLabel(p["nom"]))
                re_btn = QPushButton("+")
                re_btn.setFixedSize(20, 20)
                re_btn.setStyleSheet(
                    "background:#38A169; color:white; border:none; border-radius:3px; font-weight:700;"
                )
                re_btn.clicked.connect(lambda _, n=p["nom"]: self._reaffecter(n))
                ch_l.addWidget(re_btn)
                na_l.addWidget(chip)
            na_l.addStretch()
            self._right_l.addWidget(na_grp)

        self._right_l.addStretch()

    def _render_gamme_card(self, parent, gi, g, row_idx, col_idx):
        color = GAMME_COLORS[gi % len(GAMME_COLORS)]

        card = QFrame()
        card.setStyleSheet(
            f"QFrame {{ border:2px solid {color}; border-radius:6px; background:#1E2D40; }}"
        )
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        c_l = QVBoxLayout(card)
        c_l.setContentsMargins(0, 0, 0, 6)
        c_l.setSpacing(4)

        # Header
        hdr = QWidget()
        hdr.setStyleSheet(f"background:{color}; border-radius:4px 4px 0 0;")
        hdr_l = QHBoxLayout(hdr)
        hdr_l.setContentsMargins(10, 6, 10, 6)
        name_edit = QLineEdit(g["nom"])
        name_edit.setStyleSheet(
            f"background:transparent; color:white; border:none; font-size:10pt; font-weight:700;"
        )
        name_edit.setFixedWidth(160)
        name_edit.editingFinished.connect(
            lambda i=gi, e=name_edit: self._renommer_gamme(i, e)
        )
        hdr_l.addWidget(name_edit)

        prods_g = [p for p in self.produits if not p["exclu"] and p["nom"] in g["produits"]]
        count_lbl = QLabel(f"{len(prods_g)} produits")
        count_lbl.setStyleSheet("color:white; font-size:8pt; background:transparent;")
        hdr_l.addWidget(count_lbl)
        hdr_l.addStretch()
        c_l.addWidget(hdr)

        # Cibles
        cibles = calculer_cibles_gamme(prods_g, store.specialites, store.medecins)
        if cibles:
            cib_lbl = QLabel("🎯 " + "  ·  ".join(
                f"{c} ({nb})" if nb > 0 else c for c, nb in cibles[:4]
            ))
            cib_lbl.setStyleSheet(
                "background:#1A2535; color:#1E88E5; font-size:7pt; padding:3px 8px; background:transparent;"
            )
            cib_lbl.setWordWrap(True)
            c_l.addWidget(cib_lbl)

        # Corps produits
        body = QWidget()
        body.setStyleSheet("background:transparent;")
        body_l = QVBoxLayout(body)
        body_l.setContentsMargins(6, 2, 6, 2)
        body_l.setSpacing(3)

        prods_ord = []
        for nom in g["produits"]:
            p = next((x for x in self.produits if x["nom"] == nom and not x["exclu"]), None)
            if p: prods_ord.append(p)

        if not prods_ord:
            empty_lbl = QLabel("Aucun produit — déplacez-en ici")
            empty_lbl.setStyleSheet("color:gray; font-size:8pt; font-style:italic; background:transparent;")
            body_l.addWidget(empty_lbl)
        else:
            for idx_p, p in enumerate(prods_ord):
                self._render_produit_dans_gamme(body_l, p, gi, idx_p, len(prods_ord), g)

        c_l.addWidget(body)
        parent.addWidget(card, row_idx, col_idx)
        parent.setColumnStretch(col_idx, 1)

    def _render_produit_dans_gamme(self, layout, p, gi, idx_p, total, g):
        statut = p.get("statut", "complement")
        col    = STATUT_COLORS[statut]
        pct    = p.get("pct", 50)

        row = QFrame()
        row.setStyleSheet(
            f"QFrame {{ background:{col['bg']}; border:1px solid #E2E8F0; border-radius:4px; }}"
        )
        r_l = QHBoxLayout(row)
        r_l.setContentsMargins(6, 4, 6, 4)
        r_l.setSpacing(6)

        # Numéro ordre
        num = QLabel(f"{idx_p+1:02d}")
        num.setStyleSheet(
            f"font-size:10pt; font-weight:700; color:{col['fg']}; background:transparent; min-width:20px;"
        )
        r_l.addWidget(num)

        # Info
        info_w = QWidget()
        info_w.setStyleSheet("background:transparent;")
        info_l = QVBoxLayout(info_w)
        info_l.setContentsMargins(0,0,0,0)
        info_l.setSpacing(1)
        nom_l = QLabel(p["nom"])
        nom_l.setStyleSheet("font-weight:700; font-size:9pt; color:#E8F0FE; background:transparent;")
        dci_l = QLabel(p["dci"])
        dci_l.setStyleSheet("font-size:7pt; color:#90A4AE; background:transparent;")
        info_l.addWidget(nom_l)
        info_l.addWidget(dci_l)
        r_l.addWidget(info_w, 1)

        # Badge statut
        badge = QLabel(STATUT_LABELS[statut])
        badge.setStyleSheet(
            f"background:{col['badge']}; color:white; padding:2px 6px; border-radius:3px;"
            f" font-size:7pt; font-weight:700;"
        )
        r_l.addWidget(badge)

        # Co-promu badge
        if p.get("coprom"):
            cop = QLabel("⚡")
            cop.setStyleSheet(
                "background:#7C3AED; color:white; padding:2px 5px; border-radius:3px; font-size:7pt;"
            )
            r_l.addWidget(cop)

        # % pondération
        pct_lbl = QLabel(f"{pct}%")
        pct_lbl.setStyleSheet(
            f"font-size:9pt; font-weight:700; color:{col['fg']}; background:transparent; min-width:35px;"
        )
        r_l.addWidget(pct_lbl)

        # Boutons ordre ↑ ↓
        nav = QWidget()
        nav.setStyleSheet("background:transparent;")
        nav_l = QVBoxLayout(nav)
        nav_l.setContentsMargins(0,0,0,0)
        nav_l.setSpacing(2)
        if idx_p > 0:
            up = QPushButton("↑")
            up.setFixedSize(22, 16)
            up.setStyleSheet(
                "background:#243347; color:#E8F0FE; border:none; border-radius:2px; font-size:8pt;"
            )
            up.clicked.connect(lambda _, n=p["nom"], i=gi: self._move_up(i, n))
            nav_l.addWidget(up)
        if idx_p < total - 1:
            dn = QPushButton("↓")
            dn.setFixedSize(22, 16)
            dn.setStyleSheet(
                "background:#243347; color:#E8F0FE; border:none; border-radius:2px; font-size:8pt;"
            )
            dn.clicked.connect(lambda _, n=p["nom"], i=gi: self._move_down(i, n))
            nav_l.addWidget(dn)
        r_l.addWidget(nav)

        # Déplacer vers
        autres = [(i, g2["nom"]) for i, g2 in enumerate(self.gammes) if i != gi]
        if autres:
            dest_cb = QComboBox()
            dest_cb.setFixedHeight(22)
            dest_cb.setFixedWidth(110)
            dest_cb.addItem("→ Déplacer", -1)
            for i, nom in autres:
                dest_cb.addItem(f"Gamme {nom}", i)
            dest_cb.currentIndexChanged.connect(
                lambda _, n=p["nom"], cb=dest_cb: self._on_deplacer(n, cb)
            )
            r_l.addWidget(dest_cb)

        layout.addWidget(row)

    def _on_deplacer(self, nom, cb):
        idx = cb.currentData()
        if idx is not None and idx >= 0:
            self._deplacer_vers(nom, idx)
            cb.setCurrentIndex(0)
