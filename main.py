"""
main.py — Point d'entrée Qaidi (PyQt5).
"""
import sys
from PyQt5.QtWidgets import QApplication, QMainWindow, QTabWidget, QWidget, QLabel, QVBoxLayout, QHBoxLayout
from PyQt5.QtCore    import Qt
from PyQt5.QtGui     import QFont

from core.licence import check_licence
from core.config  import APP_NAME, APP_VERSION
from core.styles  import APP_STYLE, BG_DARK, BG_PANEL, HEADER_BG, ACCENT_BLUE, TEXT_PRIMARY, TEXT_SECOND

from modules.dimensionnement.ui import DimensionnementUI
from modules.tournee.ui          import TourneeUI
from modules.gammes.ui           import GammesUI


class QaidiApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME}  v{APP_VERSION}")
        self.setMinimumSize(1100, 700)
        self._build_ui()
        self.showMaximized()   # plein écran au démarrage

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── Bannière titre ────────────────────────────────────────────────────
        banner = QWidget()
        banner.setFixedHeight(52)
        banner.setStyleSheet(f"background-color: {HEADER_BG}; border-bottom: 2px solid {ACCENT_BLUE};")
        banner_l = QHBoxLayout(banner)
        banner_l.setContentsMargins(18, 0, 18, 0)

        # Logo carré coloré
        logo = QLabel("Q")
        logo.setFixedSize(34, 34)
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet(
            f"background:{ACCENT_BLUE}; color:white; font-size:16pt; font-weight:900;"
            f" border-radius:6px;"
        )
        banner_l.addWidget(logo)

        title = QLabel(f"  {APP_NAME}")
        title.setStyleSheet(
            f"color:{TEXT_PRIMARY}; font-size:14pt; font-weight:700; background:transparent;"
        )
        banner_l.addWidget(title)
        banner_l.addStretch()

        ver = QLabel(f"v{APP_VERSION}")
        ver.setStyleSheet(
            f"color:{TEXT_SECOND}; font-size:9pt; background:transparent;"
        )
        banner_l.addWidget(ver)
        layout.addWidget(banner)

        # ── Onglets ───────────────────────────────────────────────────────────
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setStyleSheet(
            f"""
            QTabBar::tab {{ min-width: 160px; padding: 11px 24px; }}
            """
        )
        layout.addWidget(self.tabs)

        self.dim_ui     = DimensionnementUI()
        self.tournee_ui = TourneeUI(dim_ui=self.dim_ui)
        self.gammes_ui  = GammesUI(dim_ui=self.dim_ui)

        self.tabs.addTab(self.dim_ui,     "  📊  Dimensionnement  ")
        self.tabs.addTab(self.tournee_ui, "  🗺️  Plan de Tournée  ")
        self.tabs.addTab(self.gammes_ui,  "  💊  Gammes  ")

        self.gammes_ui.set_tabs(self.tabs)


if __name__ == "__main__":
    check_licence()
    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLE)
    app.setFont(QFont("Segoe UI", 10))
    window = QaidiApp()
    sys.exit(app.exec_())
