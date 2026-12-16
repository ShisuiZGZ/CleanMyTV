"""Aspecto moderno: tema oscuro (sv-ttk si está instalado) y barra lateral en vez de pestañas."""
import tkinter as tk
from tkinter import ttk

DARK = False
BG = "#f3f3f3"
FG = "#1a1a1a"
FIELD = "#ffffff"
SELECT = "#2f6fb5"
MUTED = "#666666"
ACCENT = "#57c8ff"
GOOD = "#3fb27f"
BAD = "#e5534b"

_DARK_PALETTE = dict(BG="#1c1c1c", FG="#fafafa", FIELD="#2b2b2b", SELECT="#2f6fb5", MUTED="#8b94a8")


def apply_theme(root):
    """Aplica el tema. Devuelve True si se pudo poner el oscuro moderno."""
    global DARK, BG, FG, FIELD, SELECT, MUTED
    style = ttk.Style(root)
    try:
        import sv_ttk

        sv_ttk.set_theme("dark")
        DARK = True
        BG, FG, FIELD, SELECT, MUTED = (_DARK_PALETTE[k] for k in ("BG", "FG", "FIELD", "SELECT", "MUTED"))
    except Exception:  # noqa: BLE001 - sin sv-ttk se ve el tema clásico
        DARK = False
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

    root.configure(bg=BG)
    # Widgets de tk "clásicos" (listas, cuadros de texto, lienzos) que ttk no pinta
    for pattern, value in (
        ("*Listbox.background", FIELD), ("*Listbox.foreground", FG), ("*Listbox.selectBackground", SELECT),
        ("*Listbox.selectForeground", "#ffffff"), ("*Listbox.highlightThickness", 0), ("*Listbox.relief", "flat"),
        ("*Text.background", FIELD), ("*Text.foreground", FG), ("*Text.insertBackground", FG),
        ("*Text.selectBackground", SELECT), ("*Text.highlightThickness", 0), ("*Text.relief", "flat"),
        ("*Canvas.background", BG), ("*Toplevel.background", BG),
    ):
        root.option_add(pattern, value)

    style.configure("Header.TLabel", font=("Segoe UI", 20, "bold"))
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Section.TLabel", foreground=MUTED, font=("Segoe UI", 8, "bold"))
    style.configure("Side.TButton", anchor="w", padding=(16, 9))
    if DARK:
        style.configure("SideSel.Accent.TButton", anchor="w", padding=(16, 9))
    else:
        style.configure("SideSel.TButton", anchor="w", padding=(16, 9), font=("Segoe UI", 9, "bold"))
        style.map("SideSel.TButton", background=[("!disabled", ACCENT)], foreground=[("!disabled", "#04202b")])
    return DARK


class SideNotebook(ttk.Frame):
    """Sustituye a ttk.Notebook: botones a la izquierda y la pestaña elegida a la derecha.

    Usa la misma interfaz que se necesita aquí: add(tab, text=...) y select(tab).
    Los widgets de cada pestaña se crean con este widget como padre, igual que con Notebook.
    """

    def __init__(self, master, **kw):
        super().__init__(master, **kw)
        self.side = ttk.Frame(self, padding=(10, 6))
        self.side.pack(side="left", fill="y")
        self.content = ttk.Frame(self)
        self.content.pack(side="left", fill="both", expand=True)
        self._tabs = []
        self._buttons = {}
        self._current = None

    def section(self, title):
        ttk.Label(self.side, text=title.upper(), style="Section.TLabel").pack(anchor="w", padx=6, pady=(14, 2))

    def add(self, tab, text="", **_kw):
        btn = ttk.Button(self.side, text=text, style="Side.TButton", width=14, command=lambda t=tab: self.select(t))
        btn.pack(fill="x", pady=1)
        self._tabs.append(tab)
        self._buttons[tab] = btn
        if self._current is None:
            self.select(tab)

    def select(self, tab):
        if tab not in self._buttons:
            return
        if self._current is not None:
            self._current.place_forget()
            self._buttons[self._current].configure(style=self._style(False))
        self._current = tab
        tab.place(in_=self.content, x=0, y=0, relwidth=1, relheight=1)
        tab.lift()
        self._buttons[tab].configure(style=self._style(True))

    @staticmethod
    def _style(selected):
        if not selected:
            return "Side.TButton"
        return "SideSel.Accent.TButton" if DARK else "SideSel.TButton"
