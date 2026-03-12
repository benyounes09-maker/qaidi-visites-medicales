"""
core/styles.py — Thème sombre professionnel (Dark Navy).
"""

BG_DARK    = "#0F1923"
BG_PANEL   = "#1A2535"
BG_CARD    = "#1E2D40"
BG_INPUT   = "#243347"
BORDER     = "#2E4060"
ACCENT_BLUE   = "#1E88E5"
ACCENT_TEAL   = "#00ACC1"
ACCENT_GREEN  = "#43A047"
ACCENT_AMBER  = "#FB8C00"
ACCENT_RED    = "#E53935"
ACCENT_PURPLE = "#7E57C2"
TEXT_PRIMARY  = "#E8F0FE"
TEXT_SECOND   = "#90A4AE"
TEXT_MUTED    = "#546E7A"
HOVER_DARK    = "#263548"
SEL_BG        = "#1E4976"
HEADER_BG     = "#0D1520"

APP_STYLE = """
QMainWindow, QDialog { background-color: #0F1923; }
QWidget { font-family: "Segoe UI", Arial, sans-serif; font-size: 10pt; color: #E8F0FE; background-color: #0F1923; }

QTabWidget::pane { border: 1px solid #2E4060; background: #1A2535; }
QTabBar::tab { background: #1A2535; color: #90A4AE; padding: 10px 22px; border: none; border-bottom: 3px solid transparent; font-size: 10pt; font-weight: 600; min-width: 150px; }
QTabBar::tab:selected { color: #E8F0FE; border-bottom: 3px solid #1E88E5; background: #0F1923; font-weight: 700; }
QTabBar::tab:hover:!selected { color: #E8F0FE; background: #263548; border-bottom: 3px solid #2E4060; }
QTabWidget > QWidget { background: #1A2535; }

QGroupBox { font-weight: 700; font-size: 9pt; color: #1E88E5; border: 1px solid #2E4060; border-radius: 6px; margin-top: 12px; padding-top: 10px; background: #1E2D40; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 6px; background: #1E2D40; color: #1E88E5; }

QPushButton { background-color: #1E88E5; color: white; border: none; border-radius: 5px; padding: 8px 16px; font-weight: 700; font-size: 10pt; }
QPushButton:hover { background-color: #1976D2; }
QPushButton:pressed { background-color: #1565C0; }
QPushButton:disabled { background-color: #546E7A; color: #2E4060; }

QLineEdit, QSpinBox { border: 1px solid #2E4060; border-radius: 4px; padding: 5px 8px; background: #243347; color: #E8F0FE; }
QLineEdit:focus, QSpinBox:focus { border: 1px solid #1E88E5; background: #1A2535; }

QComboBox { border: 1px solid #2E4060; border-radius: 4px; padding: 5px 8px; background: #243347; color: #E8F0FE; }
QComboBox:focus { border: 1px solid #1E88E5; }
QComboBox QAbstractItemView { border: 1px solid #2E4060; background: #1A2535; color: #E8F0FE; selection-background-color: #1E4976; outline: none; }

QCheckBox { spacing: 6px; font-size: 9pt; color: #90A4AE; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid #2E4060; border-radius: 3px; background: #243347; }
QCheckBox::indicator:checked { background-color: #1E88E5; border-color: #1E88E5; }
QCheckBox:hover { color: #E8F0FE; }

QTableWidget { gridline-color: #2E4060; background: #1E2D40; border: 1px solid #2E4060; border-radius: 4px; alternate-background-color: #1A2535; selection-background-color: #1E4976; selection-color: #E8F0FE; color: #E8F0FE; }
QTableWidget::item { padding: 5px 8px; border: none; }
QTableWidget::item:selected { background-color: #1E4976; color: #E8F0FE; }
QHeaderView::section { background-color: #0D1520; color: #1E88E5; padding: 8px; border: none; border-right: 1px solid #2E4060; border-bottom: 2px solid #1E88E5; font-weight: 700; font-size: 9pt; }

QScrollBar:vertical { width: 6px; background: #0F1923; border-radius: 3px; }
QScrollBar::handle:vertical { background: #2E4060; border-radius: 3px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #1E88E5; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { height: 6px; background: #0F1923; border-radius: 3px; }
QScrollBar::handle:horizontal { background: #2E4060; border-radius: 3px; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background: #1E88E5; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }

QProgressBar { border: 1px solid #2E4060; border-radius: 4px; background: #243347; text-align: center; color: #E8F0FE; font-size: 8pt; font-weight: 700; height: 12px; }
QProgressBar::chunk { background: #1E88E5; border-radius: 3px; }

QLabel { background: transparent; color: #E8F0FE; }
QSplitter::handle { background: #2E4060; }
QSplitter::handle:horizontal { width: 2px; }
QSplitter::handle:hover { background: #1E88E5; }
QToolTip { background-color: #1A2535; color: #E8F0FE; border: 1px solid #1E88E5; padding: 5px 8px; border-radius: 4px; }
QFrame { background: transparent; }
QFrame[frameShape="4"], QFrame[frameShape="5"] { color: #2E4060; }
QListWidget { border: 1px solid #2E4060; border-radius: 4px; background: #1E2D40; color: #E8F0FE; alternate-background-color: #1A2535; }
QListWidget::item { padding: 6px; border-bottom: 1px solid #2E4060; }
QListWidget::item:selected { background-color: #1E4976; }
QListWidget::item:hover { background-color: #263548; }
QDialogButtonBox QPushButton { min-width: 80px; padding: 6px 14px; }
"""

C_BG     = BG_DARK
C_PANEL  = BG_PANEL
C_CARD   = BG_CARD
C_INPUT  = BG_INPUT
C_BORDER = BORDER
C_BLUE   = ACCENT_BLUE
C_GREEN  = ACCENT_GREEN
C_AMBER  = ACCENT_AMBER
C_RED    = ACCENT_RED
C_PURPLE = ACCENT_PURPLE
C_TEXT   = TEXT_PRIMARY
C_TEXT2  = TEXT_SECOND
C_MUTED  = TEXT_MUTED
C_HEADER = HEADER_BG
C_SEL    = SEL_BG
