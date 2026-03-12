"""
core/licence.py — Vérification de licence par clé HMAC.
"""
import os
import sys
import hmac
import hashlib
import datetime
import uuid
import socket
import tkinter as tk

# ── Clé secrète partagée avec le générateur ───────────────────────────────────
_SECRET = b"QaidiVisitesMedicales@2026#Benyounes"


def _lic_path():
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(sys.argv[0])))
    return os.path.join(base, "licence.lic")


def get_machine_id() -> str:
    mac  = str(uuid.getnode())
    host = socket.gethostname()
    raw  = f"{mac}-{host}".encode()
    return hashlib.sha256(raw).hexdigest()[:16].upper()


def _hmac_sign(machine_id: str, expiration: str) -> str:
    msg = f"{machine_id}|{expiration}".encode()
    return hmac.new(_SECRET, msg, hashlib.sha256).hexdigest()


def _verifier() -> tuple[bool, str]:
    path = _lic_path()
    if not os.path.exists(path):
        return False, "Fichier licence introuvable."
    try:
        with open(path, "r") as f:
            contenu = f.read().strip()
        parts = contenu.split("|")
        if len(parts) != 3:
            raise ValueError
        machine_id, expiration, sig = parts
    except Exception:
        return False, "Fichier licence corrompu."

    if not hmac.compare_digest(_hmac_sign(machine_id, expiration), sig):
        return False, "Signature invalide."

    if machine_id != get_machine_id():
        return False, "Licence non valide pour cette machine."

    if expiration != "9999-12-31":
        try:
            exp_date = datetime.date.fromisoformat(expiration)
        except ValueError:
            return False, "Date d'expiration invalide."
        today = datetime.date.today()
        if today > exp_date:
            return False, f"Licence expirée depuis {(today - exp_date).days} jour(s).\nExpiration : {expiration}"

    return True, ""


def _activer_depuis_cle(cle: str) -> tuple[bool, str]:
    cle = cle.strip()
    parts = cle.split("|")
    if len(parts) != 3:
        return False, "Format de clé invalide."
    machine_id, expiration, sig = parts
    if not hmac.compare_digest(_hmac_sign(machine_id, expiration), sig):
        return False, "Clé incorrecte (signature invalide)."
    if machine_id != get_machine_id():
        return False, "Cette clé n'est pas pour cette machine."
    try:
        with open(_lic_path(), "w") as f:
            f.write(cle)
    except Exception:
        return False, "Impossible d'écrire le fichier licence."
    return True, ""


def _show_dialog(message: str, machine_id: str):

    BG       = "#1e1e2e"
    BG2      = "#2a2a3e"
    FG       = "#cdd6f4"
    RED      = "#f38ba8"
    ACCENT   = "#89b4fa"
    GREEN    = "#a6e3a1"
    GRAY     = "#585b70"
    ENTRY_BG = "#313244"
    FONT     = ("Segoe UI", 10)
    FONT_B   = ("Segoe UI", 10, "bold")
    FONT_S   = ("Segoe UI", 9)

    root = tk.Tk()
    root.title("Licence invalide")
    root.configure(bg=BG)
    root.resizable(False, False)
    root.lift()
    root.attributes("-topmost", True)

    # ── Icône + titre ─────────────────────────────────────────────────────────
    top = tk.Frame(root, bg=BG, padx=24, pady=18)
    top.pack(fill="x")

    tk.Label(top, text="✕", bg=RED, fg="white",
             font=("Segoe UI", 13, "bold"),
             width=2, height=1).pack(side="left", anchor="n")

    right = tk.Frame(top, bg=BG, padx=14)
    right.pack(side="left", fill="x", expand=True)

    tk.Label(right, text="Licence invalide", bg=BG, fg=RED,
             font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x")
    tk.Label(right, text=message, bg=BG, fg=FG,
             font=FONT, anchor="w", justify="left").pack(fill="x", pady=(4, 0))

    # ── Séparateur ────────────────────────────────────────────────────────────
    tk.Frame(root, bg=BG2, height=1).pack(fill="x", padx=24)

    # ── ID Machine ────────────────────────────────────────────────────────────
    mid_frame = tk.Frame(root, bg=BG, padx=24, pady=12)
    mid_frame.pack(fill="x")

    tk.Label(mid_frame, text="ID Machine :", bg=BG, fg=GRAY, font=FONT_S).pack(anchor="w")

    mid_row = tk.Frame(mid_frame, bg=BG)
    mid_row.pack(fill="x", pady=(4, 0))

    mid_val = tk.Entry(mid_row, bg=ENTRY_BG, fg=ACCENT,
                       font=("Courier New", 11, "bold"),
                       relief="flat", bd=6, readonlybackground=ENTRY_BG)
    mid_val.insert(0, machine_id)
    mid_val.config(state="readonly")
    mid_val.pack(side="left", fill="x", expand=True)

    def copier_id():
        root.clipboard_clear()
        root.clipboard_append(machine_id)
        btn_copy.config(text="✓ Copié")
        root.after(1500, lambda: btn_copy.config(text="📋 Copier"))

    btn_copy = tk.Button(mid_row, text="📋 Copier", command=copier_id,
                         bg=BG2, fg=FG, font=FONT_S, relief="flat",
                         padx=8, pady=4, cursor="hand2", bd=0)
    btn_copy.pack(side="left", padx=(8, 0))

    # ── Contact ───────────────────────────────────────────────────────────────
    tk.Frame(root, bg=BG2, height=1).pack(fill="x", padx=24)

    contact = tk.Frame(root, bg=BG, padx=24, pady=10)
    contact.pack(fill="x")

    tk.Label(contact, text="Pour acquérir une licence :", bg=BG, fg=GRAY, font=FONT_S).pack(anchor="w")
    tk.Label(contact, text="Qaidi Benyounes  ·  0661 911 266  ·  benyounes09@gmail.com",
             bg=BG, fg=FG, font=FONT_S).pack(anchor="w", pady=(3, 0))

    # ── Zone activation ───────────────────────────────────────────────────────
    tk.Frame(root, bg=BG2, height=1).pack(fill="x", padx=24)

    act_frame = tk.Frame(root, bg=BG, padx=24, pady=14)
    act_frame.pack(fill="x")

    tk.Label(act_frame, text="Coller la clé de licence :", bg=BG, fg=GRAY, font=FONT_S).pack(anchor="w")

    entry_cle = tk.Text(act_frame, height=3, bg=ENTRY_BG, fg=GREEN,
                        font=("Courier New", 8), relief="flat", bd=6,
                        insertbackground=GREEN, wrap="word")
    entry_cle.pack(fill="x", pady=(6, 8))

    lbl_status = tk.Label(act_frame, text="", bg=BG, font=FONT_S)
    lbl_status.pack(anchor="w")

    def activer():
        cle = entry_cle.get("1.0", tk.END).strip()
        ok, err = _activer_depuis_cle(cle)
        if ok:
            lbl_status.config(text="✓ Licence activée — relancez l'application.", fg=GREEN)
            btn_activer.config(state="disabled")
            root.after(2000, lambda: (root.destroy(), sys.exit(0)))
        else:
            lbl_status.config(text=f"✗  {err}", fg=RED)

    btn_activer = tk.Button(act_frame, text="  Activer  ", command=activer,
                            bg=ACCENT, fg="#1e1e2e", font=FONT_B,
                            relief="flat", padx=12, pady=6, cursor="hand2")
    btn_activer.pack(anchor="e")

    # ── Bouton Quitter ────────────────────────────────────────────────────────
    tk.Frame(root, bg=BG2, height=1).pack(fill="x", padx=24)
    tk.Button(root, text="Quitter", command=lambda: (root.destroy(), sys.exit(1)),
              bg=BG, fg=GRAY, font=FONT_S, relief="flat",
              padx=12, pady=8, cursor="hand2", bd=0).pack(anchor="e", padx=24, pady=10)

    # Centrer
    root.update_idletasks()
    w, h = root.winfo_width(), root.winfo_height()
    x = (root.winfo_screenwidth()  - w) // 2
    y = (root.winfo_screenheight() - h) // 2
    root.geometry(f"+{x}+{y}")

    root.mainloop()


def check_licence():
    valide, msg = _verifier()
    if not valide:
        _show_dialog(msg, get_machine_id())