"""Wygląd: palety kolorów (ciemna / jasna) i style ttk oparte na motywie "clam"."""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

CIEMNY = {
    "tlo": "#16181d", "panel": "#1d2026", "pole": "#22252c", "pole_wyl": "#1b1d22",
    "pasek": "#262a32", "ramka": "#323640", "ramka_jasna": "#454b57",
    "tekst": "#e7e9ee", "tekst2": "#9299a6", "wyl": "#5a606c",
    "przycisk": "#2a2e37", "przycisk_hover": "#343945", "przycisk_wcisn": "#3e4452",
    "akcent": "#5b8def", "akcent_hover": "#77a2f4", "akcent_wcisn": "#4a7ad8", "akcent_tekst": "#ffffff",
    "zazn": "#2d4a80", "zazn_tekst": "#ffffff",
    "aktywny": "#5a4712", "aktywny_tekst": "#ffe7a3",
    "nagr": "#e0484d", "nagr_hover": "#ec6569",
    "odtw": "#2b9a5f", "odtw_hover": "#36b371",
    "pauza": "#d4951c", "pauza_hover": "#e4a935",
    "ostrzezenie": "#f0b44c",
}

JASNY = {
    "tlo": "#f1f2f5", "panel": "#ffffff", "pole": "#ffffff", "pole_wyl": "#eceef2",
    "pasek": "#f6f7f9", "ramka": "#d6dae1", "ramka_jasna": "#b9bfc9",
    "tekst": "#1c1f25", "tekst2": "#626a77", "wyl": "#a3a9b3",
    "przycisk": "#ffffff", "przycisk_hover": "#eef1f6", "przycisk_wcisn": "#e1e6ee",
    "akcent": "#2f6fe4", "akcent_hover": "#4a84ec", "akcent_wcisn": "#255fcc", "akcent_tekst": "#ffffff",
    "zazn": "#d3e2ff", "zazn_tekst": "#0f1f40",
    "aktywny": "#ffe39a", "aktywny_tekst": "#3a2c00",
    "nagr": "#d63a40", "nagr_hover": "#e25a5f",
    "odtw": "#21864d", "odtw_hover": "#2c9e5f",
    "pauza": "#c5820e", "pauza_hover": "#d99620",
    "ostrzezenie": "#a35b00",
}

PALETY = {"ciemny": CIEMNY, "jasny": JASNY}


class Czcionki:
    def __init__(self, root: tk.Misc):
        domyslna = tkfont.nametofont("TkDefaultFont")
        if sys.platform == "win32":
            domyslna.configure(family="Segoe UI", size=10)
        else:
            domyslna.configure(size=10)
        for nazwa in ("TkTextFont", "TkMenuFont", "TkHeadingFont"):
            tkfont.nametofont(nazwa).configure(family=domyslna.cget("family"), size=10)
        self.zwykla = domyslna
        self.pogrubiona = domyslna.copy()
        self.pogrubiona.configure(weight="bold")
        self.mala = domyslna.copy()
        self.mala.configure(size=9)
        self.mala_pogr = domyslna.copy()
        self.mala_pogr.configure(size=9, weight="bold")
        self.tytul = domyslna.copy()
        self.tytul.configure(size=15, weight="bold")
        self.duza = domyslna.copy()
        self.duza.configure(size=11, weight="bold")


def zastosuj(root: tk.Tk, motyw: str, cz: Czcionki) -> dict:
    p = PALETY.get(motyw, CIEMNY)
    st = ttk.Style(root)
    st.theme_use("clam")
    root.configure(background=p["tlo"])

    st.configure(".", background=p["tlo"], foreground=p["tekst"], fieldbackground=p["pole"],
                 bordercolor=p["ramka"], lightcolor=p["tlo"], darkcolor=p["tlo"],
                 troughcolor=p["pole"], selectbackground=p["zazn"], selectforeground=p["zazn_tekst"],
                 insertcolor=p["tekst"], focuscolor=p["akcent"], arrowcolor=p["tekst2"],
                 font=cz.zwykla)
    st.map(".", foreground=[("disabled", p["wyl"])])

    # ---- ramki i napisy
    st.configure("TFrame", background=p["tlo"])
    st.configure("Panel.TFrame", background=p["panel"])
    st.configure("TLabel", background=p["tlo"], foreground=p["tekst"])
    st.configure("Dim.TLabel", foreground=p["tekst2"])
    st.configure("Ostrzezenie.TLabel", foreground=p["ostrzezenie"])
    st.configure("Sekcja.TLabel", foreground=p["tekst2"], font=cz.mala_pogr)
    st.configure("Panel.TLabel", background=p["panel"], foreground=p["tekst"])
    st.configure("PanelDim.TLabel", background=p["panel"], foreground=p["tekst2"])
    st.configure("Tytul.TLabel", background=p["panel"], foreground=p["tekst"], font=cz.tytul)
    st.configure("Pusto.TLabel", background=p["pole"], foreground=p["tekst2"], font=cz.zwykla)
    st.configure("TLabelframe", background=p["tlo"], bordercolor=p["ramka"],
                 lightcolor=p["tlo"], darkcolor=p["tlo"])
    st.configure("TLabelframe.Label", background=p["tlo"], foreground=p["tekst2"], font=cz.mala_pogr)
    st.configure("TSeparator", background=p["ramka"])

    # ---- przyciski
    def przycisk(styl, tlo, hover, wcisn, tekst, ramka, czcionka=None, padding=(12, 6), anchor="center"):
        st.configure(styl, background=tlo, foreground=tekst, bordercolor=ramka, lightcolor=tlo,
                     darkcolor=tlo, focuscolor=tlo, padding=padding, anchor=anchor,
                     font=czcionka or cz.zwykla)
        stany = [("disabled", p["pole_wyl"]), ("pressed", wcisn), ("active", hover)]
        st.map(styl, background=stany, lightcolor=stany, darkcolor=stany, focuscolor=stany,
               foreground=[("disabled", p["wyl"])],
               bordercolor=[("disabled", p["ramka"]), ("pressed", wcisn), ("active", hover)])

    przycisk("TButton", p["przycisk"], p["przycisk_hover"], p["przycisk_wcisn"], p["tekst"], p["ramka"])
    przycisk("Boczny.TButton", p["przycisk"], p["przycisk_hover"], p["przycisk_wcisn"], p["tekst"],
             p["ramka"], padding=(12, 6), anchor="w")
    # niższa wersja przycisków bocznych – gdy okno jest za niskie na pełną kolumnę
    przycisk("BocznyCiasny.TButton", p["przycisk"], p["przycisk_hover"], p["przycisk_wcisn"], p["tekst"],
             p["ramka"], padding=(12, 2), anchor="w")
    przycisk("Panel.TButton", p["panel"], p["przycisk_hover"], p["przycisk_wcisn"], p["tekst"],
             p["panel"], padding=(12, 6))
    przycisk("Maly.TButton", p["przycisk"], p["przycisk_hover"], p["przycisk_wcisn"], p["tekst"],
             p["ramka"], padding=(10, 4))
    for styl in ("Panel.TButton", "Maly.TButton", "Nagraj.TButton", "Odtworz.TButton", "Pauza.TButton",
                 "Stop.TButton"):
        st.configure(styl, width=-1)   # bez sztucznej minimalnej szerokości z motywu clam
    przycisk("Akcent.TButton", p["akcent"], p["akcent_hover"], p["akcent_wcisn"], p["akcent_tekst"],
             p["akcent"])
    przycisk("Nagraj.TButton", p["nagr"], p["nagr_hover"], p["nagr"], "#ffffff", p["nagr"],
             cz.duza, (16, 8))
    przycisk("Odtworz.TButton", p["odtw"], p["odtw_hover"], p["odtw"], "#ffffff", p["odtw"],
             cz.duza, (16, 8))
    przycisk("Pauza.TButton", p["przycisk"], p["przycisk_hover"], p["przycisk_wcisn"], p["pauza"],
             p["ramka"], cz.duza, (16, 8))
    przycisk("Stop.TButton", p["przycisk"], p["przycisk_hover"], p["przycisk_wcisn"], p["tekst"],
             p["ramka"], cz.duza, (16, 8))

    # ---- pasek ostrzeżenia (np. gra uruchomiona jako administrator)
    st.configure("Baner.TFrame", background=p["aktywny"])
    st.configure("Baner.TLabel", background=p["aktywny"], foreground=p["aktywny_tekst"])
    przycisk("Baner.TButton", p["aktywny"], p["przycisk_hover"], p["przycisk_wcisn"], p["aktywny_tekst"],
             p["aktywny"], padding=(8, 2))
    st.configure("Baner.TButton", width=-1)

    # ---- pola wyboru
    for styl, tlo in (("TCheckbutton", p["tlo"]), ("TRadiobutton", p["tlo"])):
        st.configure(styl, background=tlo, foreground=p["tekst"], indicatorbackground=p["pole"],
                     indicatorforeground=p["akcent_tekst"], upperbordercolor=p["ramka_jasna"],
                     lowerbordercolor=p["ramka_jasna"], indicatormargin=(0, 0, 6, 0), padding=(0, 2),
                     focuscolor=tlo)
        st.map(styl, background=[("active", tlo)],
               indicatorbackground=[("disabled", p["pole_wyl"]), ("selected", p["akcent"]),
                                    ("pressed", p["przycisk_wcisn"]), ("active", p["przycisk_hover"])],
               indicatorforeground=[("disabled", p["wyl"]), ("selected", p["akcent_tekst"])],
               upperbordercolor=[("disabled", p["ramka"]), ("selected", p["akcent"])],
               lowerbordercolor=[("disabled", p["ramka"]), ("selected", p["akcent"])],
               foreground=[("disabled", p["wyl"])])

    # ---- pola tekstowe
    for styl in ("TEntry", "TSpinbox", "TCombobox"):
        st.configure(styl, fieldbackground=p["pole"], foreground=p["tekst"], bordercolor=p["ramka"],
                     lightcolor=p["pole"], darkcolor=p["pole"], insertcolor=p["tekst"], padding=(6, 4),
                     background=p["przycisk"], arrowcolor=p["tekst2"])
        st.map(styl,
               fieldbackground=[("disabled", p["pole_wyl"]), ("readonly", p["pole"])],
               foreground=[("disabled", p["wyl"])],
               bordercolor=[("focus", p["akcent"]), ("hover", p["ramka_jasna"])],
               lightcolor=[("focus", p["pole"])],
               background=[("disabled", p["pole_wyl"]), ("pressed", p["przycisk_wcisn"]),
                           ("active", p["przycisk_hover"])],
               arrowcolor=[("disabled", p["wyl"])])
    st.configure("TSpinbox", arrowsize=12)
    st.map("TCombobox", selectbackground=[("readonly", p["pole"])],
           selectforeground=[("readonly", p["tekst"])])
    root.option_add("*TCombobox*Listbox.background", p["pole"])
    root.option_add("*TCombobox*Listbox.foreground", p["tekst"])
    root.option_add("*TCombobox*Listbox.selectBackground", p["akcent"])
    root.option_add("*TCombobox*Listbox.selectForeground", p["akcent_tekst"])
    root.option_add("*TCombobox*Listbox.borderWidth", 0)
    root.option_add("*TCombobox*Listbox.font", cz.zwykla)

    # ---- lista kroków
    wiersz = cz.zwykla.metrics("linespace") + 12
    st.configure("Treeview", background=p["pole"], fieldbackground=p["pole"], foreground=p["tekst"],
                 bordercolor=p["ramka"], lightcolor=p["pole"], darkcolor=p["pole"], rowheight=wiersz)
    st.map("Treeview", background=[("selected", p["zazn"])], foreground=[("selected", p["zazn_tekst"])])
    st.configure("Treeview.Heading", background=p["panel"], foreground=p["tekst2"], bordercolor=p["ramka"],
                 lightcolor=p["panel"], darkcolor=p["panel"], relief="flat", padding=(8, 6),
                 font=cz.mala_pogr)
    st.map("Treeview.Heading", background=[("active", p["przycisk_hover"])])

    # ---- suwak
    for styl in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        st.configure(styl, background=p["przycisk"], troughcolor=p["pole"], bordercolor=p["pole"],
                     lightcolor=p["przycisk"], darkcolor=p["przycisk"], arrowcolor=p["tekst2"],
                     gripcount=0, arrowsize=14)
        st.map(styl, background=[("pressed", p["przycisk_wcisn"]), ("active", p["przycisk_hover"])],
               lightcolor=[("pressed", p["przycisk_wcisn"]), ("active", p["przycisk_hover"])],
               darkcolor=[("pressed", p["przycisk_wcisn"]), ("active", p["przycisk_hover"])])
    return p


def ikona(root: tk.Misc) -> tk.PhotoImage:
    """Ikona okna rysowana w kodzie: czerwona kropka "nagrywania" na ciemnym kółku."""
    rozmiar = 32
    img = tk.PhotoImage(master=root, width=rozmiar, height=rozmiar)
    srodek = (rozmiar - 1) / 2
    for y in range(rozmiar):
        for x in range(rozmiar):
            d = ((x - srodek) ** 2 + (y - srodek) ** 2) ** 0.5
            if d <= 7.5:
                kolor = "#ec5a5f"
            elif d <= 15.5:
                kolor = "#262a33" if d > 13.5 or d < 11.5 else "#5b8def"
            else:
                continue
            img.put(kolor, (x, y))
    return img
