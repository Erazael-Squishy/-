"""Okno programu (tkinter): lista kroków, nagrywanie, odtwarzanie, edytor kroków."""

from __future__ import annotations

import copy
import json
import logging
import logging.handlers
import math
import os
import queue
import sys
import threading
import time
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__, model, wyglad
from .model import Makro, nowy_krok, normalizuj_krok, opisz_krok
from .silnik import Odtwarzacz, Przerwano, Rejestrator

# ------------------------------------------------------------------ ścieżki i ustawienia
if getattr(sys, "frozen", False):            # spakowane do .exe (PyInstaller)
    KATALOG = os.path.dirname(sys.executable)
else:
    KATALOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _folder_dokumentow() -> str:
    """Prawdziwy folder Dokumenty (także gdy jest przeniesiony do OneDrive)."""
    try:
        import ctypes
        bufor = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, bufor) == 0 and bufor.value:
            return bufor.value
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


if sys.platform == "win32":
    # Dane użytkownika poza folderem programu – nic nie zginie, nawet jeśli program
    # zostanie uruchomiony prosto z archiwum ZIP albo przeniesiony.
    KATALOG_MAKR = os.path.join(_folder_dokumentow(), "Makro")
    PLIK_USTAWIEN = os.path.join(os.environ.get("APPDATA") or KATALOG_MAKR, "Makro", "ustawienia.json")
else:
    KATALOG_MAKR = os.path.join(KATALOG, "makra")
    PLIK_USTAWIEN = os.path.join(KATALOG, "ustawienia.json")
PLIK_DZIENNIKA = os.path.join(os.path.dirname(PLIK_USTAWIEN), "makro.log")

log = logging.getLogger("makro")


def wlacz_dziennik():
    """Zapisuje przebieg pracy i błędy do pliku makro.log (obok ustawień, maks. ~0,5 MB)."""
    if log.handlers:
        return
    try:
        os.makedirs(os.path.dirname(PLIK_DZIENNIKA), exist_ok=True)
        h = logging.handlers.RotatingFileHandler(PLIK_DZIENNIKA, maxBytes=256_000, backupCount=1,
                                                 encoding="utf-8")
    except OSError:
        return
    h.setFormatter(logging.Formatter("%(asctime)s [%(threadName)s] %(levelname)s %(message)s"))
    log.addHandler(h)
    log.setLevel(logging.INFO)

DOMYSLNE = {
    "skrot_nagrywanie": "F8",
    "skrot_odtwarzanie": "F9",
    "skrot_pauza": "F10",
    "dzwieki": True,
    "nagrywaj_klawiature": True,
    "nagrywaj_mysz": True,
    "nagrywaj_pad": True,
    "ruch_myszy": "brak",
    "zawsze_na_wierzchu": False,
    "ostatni_plik": "",
    "motyw": "ciemny",
    "jako_administrator": False,
}

# dopisywany przy ponownym uruchomieniu jako administrator (chroni przed pętlą uruchomień)
ARG_ADMIN = "--jako-administrator"

RUCH_MYSZY = [
    ("brak", "nie nagrywaj"),
    ("wzgledny", "ruch kamery w grach (względny)"),
    ("pozycja", "pozycja kursora (pulpit, programy)"),
]


def wczytaj_ustawienia() -> dict:
    u = dict(DOMYSLNE)
    try:
        with open(PLIK_USTAWIEN, encoding="utf-8") as f:
            u.update(json.load(f))
    except (OSError, ValueError):
        pass
    if u["motyw"] not in wyglad.PALETY:
        u["motyw"] = "ciemny"
    for klucz in ("skrot_nagrywanie", "skrot_odtwarzanie", "skrot_pauza"):
        if u[klucz] not in model.VK_F:
            u[klucz] = DOMYSLNE[klucz]
    if len({u["skrot_nagrywanie"], u["skrot_odtwarzanie"], u["skrot_pauza"]}) < 3:
        for klucz in ("skrot_nagrywanie", "skrot_odtwarzanie", "skrot_pauza"):
            u[klucz] = DOMYSLNE[klucz]
    return u


def zapisz_ustawienia(u: dict):
    try:
        os.makedirs(os.path.dirname(PLIK_USTAWIEN), exist_ok=True)
        with open(PLIK_USTAWIEN, "w", encoding="utf-8") as f:
            json.dump(u, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def liczba_tekst(x: float) -> str:
    return model.liczba_pl(x)


def parsuj_liczbe(tekst: str, nazwa: str, minimum=0.0, maksimum=None) -> float:
    try:
        x = float(tekst.strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{nazwa}: wpisz liczbę (np. 0,5).") from None
    if math.isnan(x) or x < minimum or (maksimum is not None and x > maksimum):
        zakres = f"od {liczba_tekst(minimum)}" + (f" do {liczba_tekst(maksimum)}" if maksimum is not None else "")
        raise ValueError(f"{nazwa}: liczba musi być {zakres}.")
    return x


def parsuj_calkowita(tekst: str, nazwa: str, minimum: int, maksimum: int) -> int:
    try:
        x = int(tekst.strip())
    except ValueError:
        raise ValueError(f"{nazwa}: wpisz liczbę całkowitą.") from None
    if not minimum <= x <= maksimum:
        raise ValueError(f"{nazwa}: liczba musi być od {minimum} do {maksimum}.")
    return x


# ------------------------------------------------------------------ pole "czas stały / losowy"
class PoleZakresu(ttk.Frame):
    """[0,1] s  ☐ losowo, do [0,3] s"""

    def __init__(self, master, zakres, jednostka="s", minimum=0.0, maksimum=None, szerokosc=8):
        super().__init__(master)
        self.jednostka, self.minimum, self.maksimum = jednostka, minimum, maksimum
        self.v_od = tk.StringVar(value=liczba_tekst(zakres[0]))
        self.v_do = tk.StringVar(value=liczba_tekst(zakres[1]))
        self.v_los = tk.BooleanVar(value=zakres[1] > zakres[0])
        self._wlaczone = True
        self.e_od = ttk.Entry(self, textvariable=self.v_od, width=szerokosc, justify="right")
        self.e_od.pack(side="left")
        ttk.Label(self, text=jednostka).pack(side="left", padx=(3, 12))
        self.cb = ttk.Checkbutton(self, text="losowo, do", variable=self.v_los, command=self._odswiez)
        self.cb.pack(side="left")
        self.e_do = ttk.Entry(self, textvariable=self.v_do, width=szerokosc, justify="right")
        self.e_do.pack(side="left", padx=(4, 0))
        ttk.Label(self, text=jednostka).pack(side="left", padx=(3, 0))
        self._odswiez()

    def _odswiez(self):
        self.e_od.configure(state="normal" if self._wlaczone else "disabled")
        self.cb.configure(state="normal" if self._wlaczone else "disabled")
        self.e_do.configure(state="normal" if self._wlaczone and self.v_los.get() else "disabled")

    def wlacz(self, tak: bool):
        self._wlaczone = tak
        self._odswiez()

    def ustaw(self, zakres):
        self.v_od.set(liczba_tekst(zakres[0]))
        self.v_do.set(liczba_tekst(zakres[1]))
        self.v_los.set(zakres[1] > zakres[0])
        self._odswiez()

    def pobierz(self, nazwa: str) -> list[float]:
        a = parsuj_liczbe(self.v_od.get(), nazwa, self.minimum, self.maksimum)
        if not self.v_los.get():
            return [a, a]
        b = parsuj_liczbe(self.v_do.get(), nazwa + " (do)", self.minimum, self.maksimum)
        return [min(a, b), max(a, b)]


# ------------------------------------------------------------------ układ dopasowany do szerokości okna
def podziel_na_wiersze(szerokosci, odstepy, dostepne) -> list[list[int]]:
    """Dzieli elementy na wiersze jak słowa w akapicie: element przechodzi do nowego wiersza,
    gdy w bieżącym zabrakłoby dla niego miejsca. odstepy[i] to odstęp przed i-tym elementem
    (pomijany, gdy element zaczyna wiersz). Zwraca indeksy elementów w kolejnych wierszach."""
    wiersze: list[list[int]] = []
    x = 0
    for i, (szer, odstep) in enumerate(zip(szerokosci, odstepy)):
        if wiersze and x + odstep + szer <= dostepne:
            wiersze[-1].append(i)
            x += odstep + szer
        else:
            wiersze.append([i])
            x = szer
    return wiersze


def _liczby(wartosc) -> list[int]:
    """Liczby z opcji Tk podanej jako liczba, krotka albo tekst "a b" (np. padx, padding)."""
    czesci = wartosc if isinstance(wartosc, (tuple, list)) else str(wartosc).split()
    return [int(float(str(x))) for x in czesci] or [0]


def _suma_par(wartosc) -> int:
    """Łączny padx/pady: "n" znaczy n z obu stron, "a b" – a z jednej i b z drugiej."""
    liczby = _liczby(wartosc)
    return liczby[0] + liczby[-1] if len(liczby) > 1 else 2 * liczby[0]


def _padding(ramka) -> tuple[int, int, int, int]:
    """Wewnętrzny margines ramki ttk jako (lewo, góra, prawo, dół); brakujące jak w Tk."""
    p = _liczby(ramka.cget("padding") or 0)
    lewo = p[0]
    gora = p[1] if len(p) > 1 else lewo
    prawo = p[2] if len(p) > 2 else lewo
    dol = p[3] if len(p) > 3 else gora
    return lewo, gora, prawo, dol


class Zawijany(ttk.Frame):
    """Elementy obok siebie, a gdy okno jest za wąskie – w kilku wierszach (jak tekst).

    Elementy muszą być dziećmi tej ramki. Element dodany z prawy=True stoi zawsze przy prawej
    krawędzi (na całą wysokość), a pozostałe zawijają się na lewo od niego."""

    def __init__(self, master, odstep_wierszy=6, **kw):
        super().__init__(master, **kw)
        self.odstep_wierszy = odstep_wierszy
        self._elementy: list[tuple[tk.Widget, int]] = []
        self._prawy: tuple[tk.Widget, int] | None = None
        self._zaplanowane = False
        self.bind("<Configure>", lambda e: self._zaplanuj(), add="+")

    def dodaj(self, element, odstep=0, prawy=False):
        """odstep – ile pikseli wolnego miejsca przed elementem (gdy nie zaczyna wiersza)."""
        if prawy:
            self._prawy = (element, odstep)
        else:
            self._elementy.append((element, odstep))
        # element może zmienić rozmiar (np. inny tekst) – wtedy trzeba ułożyć wszystko od nowa
        element.bind("<Configure>", lambda e: self._zaplanuj(), add="+")
        self._zaplanuj()
        return element

    def _zaplanuj(self):
        if not self._zaplanowane:
            self._zaplanowane = True
            self.after_idle(self._uloz)

    def _wiersze(self, szer: int) -> list[list[int]]:
        if self._prawy:
            szer -= self._prawy[0].winfo_reqwidth() + self._prawy[1]
        return podziel_na_wiersze([e.winfo_reqwidth() for e, _ in self._elementy],
                                  [o for _, o in self._elementy], szer)

    def _wysokosci_wierszy(self, wiersze) -> list[int]:
        return [max(self._elementy[i][0].winfo_reqheight() for i in w) for w in wiersze]

    def wysokosc_dla(self, szer: int) -> int:
        """Wysokość, jakiej potrzebują elementy przy danej szerokości ramki."""
        wys = self._wysokosci_wierszy(self._wiersze(szer))
        h = sum(wys) + self.odstep_wierszy * max(0, len(wys) - 1)
        return max(h, self._prawy[0].winfo_reqheight()) if self._prawy else h

    def szerokosc_minimalna(self) -> int:
        """Najmniejsza szerokość, przy której nic nie jest ucięte (każdy element w osobnym wierszu)."""
        m = max((e.winfo_reqwidth() for e, _ in self._elementy), default=0)
        return m + (self._prawy[0].winfo_reqwidth() + self._prawy[1] if self._prawy else 0)

    def szerokosc_w_jednym_wierszu(self) -> int:
        s = sum(e.winfo_reqwidth() + o for e, o in self._elementy[1:])
        s += self._elementy[0][0].winfo_reqwidth() if self._elementy else 0
        return s + (self._prawy[0].winfo_reqwidth() + self._prawy[1] if self._prawy else 0)

    def _uloz(self):
        self._zaplanowane = False
        if not self.winfo_exists():
            return
        szer = self.winfo_width()
        if szer <= 1:   # jeszcze niepokazana – na razie jeden wiersz
            szer = self.szerokosc_w_jednym_wierszu()
        wiersze = self._wiersze(szer)
        wysokosci = self._wysokosci_wierszy(wiersze)
        calosc = self.wysokosc_dla(szer)
        # wiersze wyśrodkowane w pionie (gdy prawy element jest wyższy)
        y = (calosc - sum(wysokosci) - self.odstep_wierszy * max(0, len(wiersze) - 1)) // 2
        for wiersz, h in zip(wiersze, wysokosci):
            x = 0
            for n, i in enumerate(wiersz):
                element, odstep = self._elementy[i]
                x += odstep if n else 0
                element.place(x=x, y=y + (h - element.winfo_reqheight()) // 2)
                x += element.winfo_reqwidth()
            y += h + self.odstep_wierszy
        if self._prawy:
            self._prawy[0].place(relx=1.0, y=0, anchor="ne", height=calosc)
        # ramka prosi o szerokość jednego wiersza, a o wysokość – taką, jakiej trzeba teraz
        szer_jeden = self.szerokosc_w_jednym_wierszu()
        if (_liczby(self.cget("width"))[0], _liczby(self.cget("height"))[0]) != (szer_jeden, calosc):
            self.configure(width=szer_jeden, height=calosc)


class ChowanyGdyCiasno:
    """Chowa mniej ważny element poziomego wiersza (pack), gdy wiersz jest dla niego za wąski.

    Bez tego pack obcina w połowie to, co spakowano jako ostatnie (np. przycisk)."""

    def __init__(self, wiersz: ttk.Frame, element: tk.Widget, **opcje_pack):
        self.wiersz, self.element, self.opcje = wiersz, element, opcje_pack
        wiersz.bind("<Configure>", lambda e: self.sprawdz(), add="+")

    def potrzebna_szerokosc(self, z_elementem=True) -> int:
        suma = 0
        for w in self.wiersz.pack_slaves():
            if w is not self.element:
                info = w.pack_info()
                suma += w.winfo_reqwidth() + _suma_par(info.get("padx", 0)) + _suma_par(info.get("ipadx", 0))
        if z_elementem:
            suma += self.element.winfo_reqwidth() + _suma_par(self.opcje.get("padx", 0))
        lewo, _, prawo, _ = _padding(self.wiersz)
        return suma + lewo + prawo

    def sprawdz(self):
        szer = self.wiersz.winfo_width()
        if szer <= 1:
            return
        widoczny = bool(self.element.winfo_manager())
        miesci_sie = szer >= self.potrzebna_szerokosc()
        if miesci_sie and not widoczny:
            self.element.pack(**self.opcje)
        elif not miesci_sie and widoczny:
            self.element.pack_forget()


def zawijaj_do_szerokosci(etykieta: ttk.Label, minimum=200):
    """Tekst etykiety (spakowanej z fill="x") zawija się do jej bieżącej szerokości."""
    etykieta.bind("<Configure>", lambda e: abs(_liczby(etykieta.cget("wraplength") or 0)[0] - e.width) > 4
                  and etykieta.configure(wraplength=max(minimum, e.width)), add="+")


# ------------------------------------------------------------------ edytor kroku
class EdytorKroku(tk.Toplevel):
    def __init__(self, app: "Aplikacja", krok: dict, nowy=False):
        super().__init__(app.root, bg=app.p["tlo"])
        self.app = app
        self.k = copy.deepcopy(krok)
        self.wynik = None
        self.title(("Nowy krok – " if nowy else "Edycja kroku – ") + model.TYPY[krok["typ"]])
        self.transient(app.root)
        self.resizable(False, False)
        app.system.ciemny_pasek(self, app.ust["motyw"] == "ciemny")
        self.f = ttk.Frame(self, padding=(20, 16, 20, 16))
        self.f.pack(fill="both", expand=True)
        self.f.columnconfigure(1, weight=1)
        ttk.Label(self.f, text=f"{SYMBOLE[krok['typ']]}  {model.TYPY[krok['typ']]}",
                  font=app.cz.duza).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        self._nr = 1
        self._radia = []
        getattr(self, "_buduj_" + krok["typ"])()

        self.v_opis = tk.StringVar(value=self.k.get("opis", ""))
        self._wiersz("Opis (opcjonalnie):", ttk.Entry(self.f, textvariable=self.v_opis, width=40))

        przyciski = ttk.Frame(self.f)
        przyciski.grid(row=self._nr, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(przyciski, text="Anuluj", command=self._anuluj, width=12).pack(side="left", padx=(0, 8))
        ttk.Button(przyciski, text="OK", style="Akcent.TButton", command=self._ok, width=12).pack(side="left")
        self.bind("<Escape>", lambda e: self._anuluj())
        self.protocol("WM_DELETE_WINDOW", self._anuluj)
        self._odswiez()

        self.update_idletasks()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - self.winfo_width()) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass
        self.focus_set()
        app.otwarty_dialog = True
        try:
            self.wait_window()
        finally:
            app.otwarty_dialog = False

    # ---- pomocnicze
    def _wiersz(self, etykieta, widget, podpowiedz=None):
        ttk.Label(self.f, text=etykieta).grid(row=self._nr, column=0, sticky="nw", padx=(0, 10), pady=5)
        widget.grid(row=self._nr, column=1, sticky="w", pady=5)
        self._nr += 1
        if podpowiedz:
            ttk.Label(self.f, text=podpowiedz, style="Dim.TLabel", wraplength=430,
                      justify="left").grid(row=self._nr, column=1, sticky="w", pady=(0, 6))
            self._nr += 1

    def _podpowiedz(self, tekst):
        ttk.Label(self.f, text=tekst, style="Dim.TLabel", wraplength=560, justify="left").grid(
            row=self._nr, column=0, columnspan=2, sticky="w", pady=(6, 2))
        self._nr += 1

    def _spinbox(self, wartosc, od, do, szer=8):
        v = tk.StringVar(value=str(wartosc))
        sp = ttk.Spinbox(self.f, from_=od, to=do, textvariable=v, width=szer)
        return v, sp

    def _akcje(self, opcje):
        self.v_akcja = tk.StringVar(value=self.k["akcja"])
        fr = ttk.Frame(self.f)
        for kod, tekst in opcje:
            r = ttk.Radiobutton(fr, text=tekst, value=kod, variable=self.v_akcja, command=self._odswiez)
            r.pack(side="left", padx=(0, 12))
            self._radia.append(r)
        self._wiersz("Akcja:", fr)

    def _buduj_naciskanie(self):
        self._akcje([("nacisnij", "Naciśnij i puść"), ("wcisnij", "Tylko wciśnij (trzymaj)"),
                     ("pusc", "Tylko puść")])
        self.p_czas = PoleZakresu(self.f, self.k["czas"])
        self._wiersz("Trzymaj przez:", self.p_czas)
        self.v_ile, self.sp_ile = self._spinbox(self.k["ile"], 1, 100000)
        self._wiersz("Ile razy:", self.sp_ile)
        self.p_odstep = PoleZakresu(self.f, self.k["odstep"])
        self._wiersz("Odstęp między naciśnięciami:", self.p_odstep)
        self._podpowiedz("Zaznacz „losowo”, aby czas był za każdym razem inny – wylosowany z podanego "
                         "przedziału.\nKombinacje: „Tylko wciśnij” → inne kroki → „Tylko puść” "
                         "(np. trzymaj W i w tym czasie naciskaj Spację).")

    def _odswiez(self):
        if not hasattr(self, "v_akcja"):
            return
        kolko = self.k["typ"] == "mysz" and self._kod_myszy().startswith("kolko")
        if kolko:
            self.v_akcja.set("nacisnij")
        for r in self._radia:
            r.configure(state="disabled" if kolko else "normal")
        nac = self.v_akcja.get() == "nacisnij"
        if hasattr(self, "p_odstep"):
            self.p_czas.wlacz(nac and not kolko)
            self.sp_ile.configure(state="normal" if nac else "disabled")
            self.p_odstep.wlacz(nac)
        elif self.k["typ"] == "galka":
            self.p_czas.wlacz(nac)
            for w in self._xy:
                w.configure(state="disabled" if self.v_akcja.get() == "pusc" else "normal")
            self.cb_kierunek.configure(state="disabled" if self.v_akcja.get() == "pusc" else "readonly")

    def _pobierz_naciskanie(self, krok):
        krok["akcja"] = self.v_akcja.get()
        krok["czas"] = self.p_czas.pobierz("Czas trzymania")
        krok["ile"] = parsuj_calkowita(self.v_ile.get(), "Ile razy", 1, 100000)
        krok["odstep"] = self.p_odstep.pobierz("Odstęp")

    # ---- klawisz
    def _buduj_klawisz(self):
        self._kl = dict(self.k["klawisz"])
        nazwy = [n for n, *_ in model.KLAWISZE]
        if self._kl["nazwa"] not in nazwy:
            nazwy.insert(0, self._kl["nazwa"])
        self.v_klawisz = tk.StringVar(value=self._kl["nazwa"])
        fr = ttk.Frame(self.f)
        self.cb_klawisz = ttk.Combobox(fr, values=nazwy, textvariable=self.v_klawisz, state="readonly",
                                       width=22, height=24)
        self.cb_klawisz.pack(side="left")
        self.cb_klawisz.bind("<<ComboboxSelected>>", self._wybrano_klawisz)
        self.b_wykryj = ttk.Button(fr, text="Wykryj: naciśnij klawisz…", command=self._wykryj)
        self.b_wykryj.pack(side="left", padx=(8, 0))
        self._wiersz("Klawisz:", fr)
        self._buduj_naciskanie()

    def _wybrano_klawisz(self, _e=None):
        try:
            self._kl = model.klawisz(self.v_klawisz.get())
        except KeyError:
            pass   # klawisz spoza listy (wykryty wcześniej) – zostaje jak był

    def _wykryj(self):
        self.b_wykryj.configure(text="Naciśnij teraz dowolny klawisz…")
        self.app.przechwyc_klawisz(self._wykryto, self)

    def _wykryto(self, kl):
        if not self.winfo_exists():
            return
        self.b_wykryj.configure(text="Wykryj: naciśnij klawisz…")
        if kl is None:
            return
        self._kl = kl
        wartosci = list(self.cb_klawisz["values"])
        if kl["nazwa"] not in wartosci:
            self.cb_klawisz["values"] = [kl["nazwa"]] + wartosci
        self.v_klawisz.set(kl["nazwa"])

    # ---- mysz
    def _buduj_mysz(self):
        self.v_mysz = tk.StringVar(value=model.NAZWY_MYSZY[self.k["przycisk"]])
        cb = ttk.Combobox(self.f, values=[o for _, o in model.PRZYCISKI_MYSZY], textvariable=self.v_mysz,
                          state="readonly", width=30)
        cb.bind("<<ComboboxSelected>>", lambda e: self._odswiez())
        self._wiersz("Przycisk:", cb)
        self._buduj_naciskanie()

    def _kod_myszy(self):
        return next(k for k, o in model.PRZYCISKI_MYSZY if o == self.v_mysz.get())

    # ---- przycisk pada
    def _buduj_pad(self):
        self.v_pad = tk.StringVar(value=model.OPISY_PADA[self.k["przycisk"]])
        cb = ttk.Combobox(self.f, values=[o for _, _, o in model.PRZYCISKI_PADA], textvariable=self.v_pad,
                          state="readonly", width=34, height=20)
        self._wiersz("Przycisk pada:", cb)
        self._buduj_naciskanie()

    # ---- gałka
    def _buduj_galka(self):
        self.v_galka = tk.StringVar(value=self.k["galka"])
        fr = ttk.Frame(self.f)
        ttk.Radiobutton(fr, text="Lewa (zwykle: chodzenie)", value="lewa",
                        variable=self.v_galka).pack(side="left", padx=(0, 12))
        ttk.Radiobutton(fr, text="Prawa (zwykle: kamera)", value="prawa",
                        variable=self.v_galka).pack(side="left")
        self._wiersz("Gałka:", fr)
        self.v_kierunek = tk.StringVar()
        self.cb_kierunek = ttk.Combobox(self.f, values=[n for n, _, _ in model.KIERUNKI_GALKI] + ["własny (X, Y)"],
                                        textvariable=self.v_kierunek, state="readonly", width=26)
        self.cb_kierunek.bind("<<ComboboxSelected>>", self._wybrano_kierunek)
        self._wiersz("Kierunek:", self.cb_kierunek)
        fr = ttk.Frame(self.f)
        self.v_x = tk.StringVar(value=str(self.k["x"]))
        self.v_y = tk.StringVar(value=str(self.k["y"]))
        ttk.Label(fr, text="X").pack(side="left")
        sx = ttk.Spinbox(fr, from_=-100, to=100, textvariable=self.v_x, width=6, command=self._zmiana_xy)
        sx.pack(side="left", padx=(4, 14))
        ttk.Label(fr, text="Y").pack(side="left")
        sy = ttk.Spinbox(fr, from_=-100, to=100, textvariable=self.v_y, width=6, command=self._zmiana_xy)
        sy.pack(side="left", padx=(4, 6))
        ttk.Label(fr, text="% wychylenia (X: lewo − / prawo +, Y: tył − / przód +)").pack(side="left")
        sx.bind("<KeyRelease>", lambda e: self._zmiana_xy())
        sy.bind("<KeyRelease>", lambda e: self._zmiana_xy())
        self._xy = [sx, sy]
        self._wiersz("Wychylenie:", fr)
        self._zmiana_xy()
        self._akcje([("nacisnij", "Wychyl na czas, potem puść"), ("wcisnij", "Wychyl i zostaw"),
                     ("pusc", "Puść (wróć do środka)")])
        self.p_czas = PoleZakresu(self.f, self.k["czas"])
        self._wiersz("Przez:", self.p_czas)

    def _wybrano_kierunek(self, _e=None):
        for n, x, y in model.KIERUNKI_GALKI:
            if n == self.v_kierunek.get():
                self.v_x.set(str(x))
                self.v_y.set(str(y))

    def _zmiana_xy(self):
        try:
            x, y = int(self.v_x.get()), int(self.v_y.get())
        except ValueError:
            return
        n = next((n for n, kx, ky in model.KIERUNKI_GALKI if (kx, ky) == (x, y)), "własny (X, Y)")
        self.v_kierunek.set(n)

    # ---- ruch myszy
    def _buduj_ruch_myszy(self):
        self.v_dx, sp = self._spinbox(self.k["dx"], -20000, 20000)
        self._wiersz("W poziomie (− lewo, + prawo):", sp)
        self.v_dy, sp = self._spinbox(self.k["dy"], -20000, 20000)
        self._wiersz("W pionie (− góra, + dół):", sp)
        self.p_czas = PoleZakresu(self.f, self.k["czas"])
        self._wiersz("Rozłóż ruch na:", self.p_czas)
        self._podpowiedz("Ruch względny – w grach obraca kamerę. O ile stopni, zależy od czułości "
                         "myszy w grze, więc dobierz liczby metodą prób (np. 300, potem popraw).")

    # ---- czekaj
    def _buduj_czekaj(self):
        self.p_czas = PoleZakresu(self.f, self.k["czas"])
        self._wiersz("Czekaj:", self.p_czas)
        self._podpowiedz("Zaznacz „losowo”, żeby każde czekanie trwało inaczej – np. od 2 do 3,5 s.")

    # ---- nagranie
    def _buduj_nagranie(self):
        info = (f"{len(self.k['zdarzenia'])} zdarzeń ({model.podsumuj_nagranie(self.k['zdarzenia'])}), "
                f"długość {model.liczba_pl(self.k['dlugosc'], 2)} s")
        self._wiersz("Nagranie:", ttk.Label(self.f, text=info))
        self.p_tempo = PoleZakresu(self.f, self.k["tempo"], jednostka="%", minimum=10, maksimum=1000)
        self._wiersz("Tempo:", self.p_tempo,
                     "100% = jak nagrano, 200% = dwa razy szybciej, 50% = dwa razy wolniej. "
                     "Z „losowo” tempo jest losowane przy każdym odtworzeniu.")
        self.v_los, sp = self._spinbox(liczba_tekst(self.k["losowosc"]), 0, 90)
        self._wiersz("Losowość odstępów (± %):", sp,
                     "Każdy odstęp między zdarzeniami zostanie losowo wydłużony lub skrócony o tyle "
                     "procent – ruchy nie są wtedy idealnie powtarzalne. 0 = dokładnie jak nagrano.")

    # ---- zatwierdzanie
    def _ok(self):
        k = copy.deepcopy(self.k)
        typ = k["typ"]
        try:
            if typ == "klawisz":
                k["klawisz"] = dict(self._kl)
                self._pobierz_naciskanie(k)
            elif typ == "mysz":
                k["przycisk"] = self._kod_myszy()
                self._pobierz_naciskanie(k)
            elif typ == "pad":
                k["przycisk"] = next(kod for kod, _, o in model.PRZYCISKI_PADA if o == self.v_pad.get())
                self._pobierz_naciskanie(k)
            elif typ == "galka":
                k["galka"] = self.v_galka.get()
                k["x"] = parsuj_calkowita(self.v_x.get(), "X", -100, 100)
                k["y"] = parsuj_calkowita(self.v_y.get(), "Y", -100, 100)
                k["akcja"] = self.v_akcja.get()
                k["czas"] = self.p_czas.pobierz("Czas")
                if k["akcja"] != "pusc" and k["x"] == 0 and k["y"] == 0:
                    raise ValueError("Wybierz kierunek wychylenia gałki.")
            elif typ == "ruch_myszy":
                k["dx"] = parsuj_calkowita(self.v_dx.get(), "Ruch w poziomie", -20000, 20000)
                k["dy"] = parsuj_calkowita(self.v_dy.get(), "Ruch w pionie", -20000, 20000)
                k["czas"] = self.p_czas.pobierz("Czas ruchu")
            elif typ == "czekaj":
                k["czas"] = self.p_czas.pobierz("Czas czekania")
            elif typ == "nagranie":
                k["tempo"] = self.p_tempo.pobierz("Tempo")
                k["losowosc"] = parsuj_liczbe(self.v_los.get(), "Losowość", 0, 90)
        except ValueError as e:
            messagebox.showerror("Popraw dane", str(e), parent=self)
            return
        k["opis"] = self.v_opis.get().strip()
        self.wynik = normalizuj_krok(k)
        self._zamknij()

    def _anuluj(self):
        self.wynik = None
        self._zamknij()

    def _zamknij(self):
        self.app.anuluj_przechwytywanie()
        self.grab_release()
        self.destroy()


# ------------------------------------------------------------------ główne okno
# stan: (kolor tła z palety, kolor tekstu z palety lub None = biały, napis)
STANY = {
    "gotowy": ("przycisk", "tekst2", "GOTOWY"),
    "nagrywanie": ("nagr", None, "●  NAGRYWANIE"),
    "odliczanie": ("odtw", None, "▶  ZA CHWILĘ START"),
    "odtwarzanie": ("odtw", None, "▶  ODTWARZANIE"),
    "pauza": ("pauza", None, "‖  PAUZA"),
}

SYMBOLE = {"klawisz": "⌨", "mysz": "◉", "pad": "✜", "galka": "◎", "ruch_myszy": "↔",
           "czekaj": "◷", "nagranie": "●"}

POMOC = """NAGRYWANIE
• Kliknij „● Nagraj” albo naciśnij {nagr} – także w grze. Wykonaj ruchy, potem naciśnij {nagr} ponownie.
• Nagranie pojawi się na liście jako jeden krok (po zaznaczonym kroku albo na końcu).
• Najlepiej startuj i kończ nagrywanie klawiszem {nagr} w grze – wtedy nie nagra się przełączanie okien.
• Kliknięcia w okno tego programu nie są nagrywane.

KROKI RĘCZNE (PRZYCISKI PO PRAWEJ)
• Klawisz / przycisk myszy / przycisk pada: naciśnij na określony czas, kilka razy, z odstępami.
• Każdy czas może być stały albo losowy z przedziału („losowo, do …”).
• „Tylko wciśnij” i „Tylko puść” pozwalają robić kombinacje (np. trzymaj W i skacz).
• Gałka pada: wychyl lewą/prawą gałkę w wybranym kierunku na określony czas.
• Ruch myszy: obrót kamery w grze o podaną liczbę punktów.
• Czekaj: przerwa – stała albo losowa.
• Dwuklik na kroku = edycja. Nagrania też można edytować: tempo i losowość odstępów.

ODTWARZANIE
• Ustaw „Powtórz” (0 = bez końca) i przerwę między powtórzeniami (też może być losowa).
• „▶ Odtwórz” startuje po kilku sekundach („Opóźnienie startu”), żebyś zdążył przełączyć się do gry.
• {odtw} w grze = start od razu, {odtw} ponownie = STOP. {pauza} = pauza / wznowienie.
• Przy zatrzymaniu wszystkie wciśnięte klawisze i przyciski są automatycznie puszczane.

KONTROLER (PAD)
• Nagrywanie działa z padami Xbox (XInput). Pad PlayStation – przez Steam Input lub DS4Windows.
• Odtwarzanie kroków pada wymaga wirtualnego pada: uruchom raz instaluj.bat (moduł vgamepad
  + sterownik ViGEmBus).

Jeśli gra działa jako administrator, ten program też musi być uruchomiony jako administrator."""


class Aplikacja:
    def __init__(self, root: tk.Tk, system):
        self.root = root
        self.system = system
        self.ust = wczytaj_ustawienia()
        self.makro = Makro()
        self.plik: str | None = None
        self.zmiany = False
        self.kolejka: queue.Queue = queue.Queue()
        self.stan = "gotowy"
        self.odtwarzacz: Odtwarzacz | None = None
        self.rejestrator = Rejestrator()
        self.otwarty_dialog = False
        self.przechwytywanie = False
        self._przechwyc_cb = None
        self._przechwyc_okno = None
        self._wcisniete_skroty: dict[int, float] = {}   # vk -> czas ostatniego "wciśnięcia"
        self._ostatni_skrot: dict[str, float] = {}
        self._wlasny_skrot: dict[int, float] = {}
        self._admin = self.system.jestem_administratorem() if self.system.dziala else False
        self._baner_odrzucony = False
        self._pokazane_bledy: set[str] = set()
        self._licznik_petli = 0
        self._aktywny_wiersz = None
        self._ostatnie_odliczanie = None
        self._nagr_klawiatura = True
        self._ruch_myszy = None
        self._ostrzezono_pad = False
        self._watek = None
        self._przedrostek = ""
        self._okno_pomocy = None
        self._t_nagrywania = time.perf_counter()
        self.skroty = {
            model.VK_F[self.ust["skrot_nagrywanie"]]: "nagrywanie",
            model.VK_F[self.ust["skrot_odtwarzanie"]]: "odtwarzanie",
            model.VK_F[self.ust["skrot_pauza"]]: "pauza",
        }

        root.report_callback_exception = lambda typ, wartosc, tb: self._pokaz_blad(
            "".join(traceback.format_exception(typ, wartosc, tb)))
        log.info("Start: Makro %s, Python %s, administrator: %s", __version__,
                 sys.version.split()[0], self._admin)
        self._buduj()
        self._wczytaj_ustawienia_odtwarzania()
        self._odswiez_liste()
        self._ustaw_stan("gotowy")

        try:
            self.system.start(self._zdarzenie_wejscia, tuple(self.skroty))
        except Exception as e:
            messagebox.showerror("Błąd", f"Nie udało się włączyć nasłuchu klawiatury:\n{e}\n\n"
                                         "Skróty klawiszowe i nagrywanie nie będą działać.")

        ostatni = self.ust.get("ostatni_plik")
        if ostatni and os.path.isfile(ostatni):
            self._otworz_plik(ostatni, cicho=True)

        self.root.protocol("WM_DELETE_WINDOW", self.zamknij)
        self._petla_id = self.root.after(30, self._petla)

    # ================================================================== budowa okna
    def _buduj(self):
        r = self.root
        self.cz = wyglad.Czcionki(r)
        self.p = wyglad.zastosuj(r, self.ust["motyw"], self.cz)
        self._skala = skala = max(1.0, r.winfo_fpixels("1i") / 96)
        # Wstępny rozmiar; minimalny (i ewentualnie większy) ustala _ustal_rozmiar_minimalny,
        # gdy już wiadomo, ile miejsca potrzebują elementy okna.
        szer = min(int(1140 * skala), int(r.winfo_screenwidth() * 0.92))
        wys = min(int(740 * skala), int(r.winfo_screenheight() * 0.86))
        r.geometry(f"{szer}x{wys}")
        r.attributes("-topmost", bool(self.ust["zawsze_na_wierzchu"]))
        self._ikona = wyglad.ikona(r)
        r.iconphoto(True, self._ikona)

        n, o, p = self.ust["skrot_nagrywanie"], self.ust["skrot_odtwarzanie"], self.ust["skrot_pauza"]

        # ---- nagłówek (podtytuł znika, gdy okno jest za wąskie)
        nag = ttk.Frame(r, style="Panel.TFrame", padding=(18, 10, 12, 10))
        nag.pack(fill="x")
        tytul = ttk.Label(nag, text="Makro", style="Tytul.TLabel")
        tytul.pack(side="left")
        podtytul = ttk.Label(nag, text="nagrywanie i powtarzanie ruchów", style="PanelDim.TLabel")
        podtytul.pack(side="left", padx=(10, 0), pady=(6, 0))
        for i, (tekst, cmd) in enumerate([("Nowe", self.nowe), ("Otwórz…", self.otworz),
                                          ("Zapisz", self.zapisz), ("Zapisz jako…", self.zapisz_jako)]):
            ttk.Button(nag, text=tekst, style="Panel.TButton", command=cmd).pack(
                side="left", padx=(28 if i == 0 else 0, 0))
        ttk.Button(nag, text="Pomoc", style="Panel.TButton", command=self.pomoc).pack(side="right")
        self.b_motyw = ttk.Button(nag, style="Panel.TButton", command=self.przelacz_motyw)
        self.b_motyw.pack(side="right", padx=(0, 4))
        self._podtytul = ChowanyGdyCiasno(nag, podtytul, side="left", padx=(10, 0), pady=(6, 0),
                                          after=tytul)
        self._sep_naglowka = ttk.Separator(r)
        self._sep_naglowka.pack(fill="x")

        # ---- pasek ostrzeżenia (pokazywany, gdy okno gry działa jako administrator)
        self.f_baner = ttk.Frame(r, style="Baner.TFrame", padding=(16, 8, 10, 8))
        self.v_baner = tk.StringVar()
        ttk.Button(self.f_baner, text="✕", style="Baner.TButton",
                   command=self._ukryj_baner).pack(side="right")
        ttk.Button(self.f_baner, text="Uruchom ponownie jako administrator", style="Akcent.TButton",
                   command=self.uruchom_ponownie_jako_admin).pack(side="right", padx=(12, 4))
        napis = ttk.Label(self.f_baner, textvariable=self.v_baner, style="Baner.TLabel", justify="left")
        napis.pack(side="left", fill="x", expand=True)
        zawijaj_do_szerokosci(napis)   # okno może być węższe lub szersze
        self._baner_widoczny = False

        # ---- główne akcje
        self._akcje = akcje = ttk.Frame(r, padding=(16, 14, 16, 6))
        akcje.pack(fill="x")
        self.b_nagraj = ttk.Button(akcje, style="Nagraj.TButton",
                                   command=lambda: self.przelacz_nagrywanie(z_gry=False))
        self.b_nagraj.pack(side="left", padx=(0, 8))
        self.b_odtworz = ttk.Button(akcje, text=f"▶  Odtwórz   {o}", style="Odtworz.TButton",
                                    command=lambda: self.odtwarzanie_start(z_gry=False))
        self.b_odtworz.pack(side="left", padx=(0, 8))
        self.b_pauza = ttk.Button(akcje, text=f"‖  Pauza   {p}", style="Pauza.TButton", command=self.pauza)
        self.b_pauza.pack(side="left", padx=(0, 8))
        self.b_stop = ttk.Button(akcje, text="■  Stop", style="Stop.TButton", command=self.stop)
        self.b_stop.pack(side="left")
        ttk.Label(akcje, style="Dim.TLabel", justify="right",
                  text=f"Skróty działają też w grze:\n{n} nagrywanie  ·  {o} start / stop  ·  {p} pauza"
                  ).pack(side="right")

        if not self.system.dziala:
            podglad = ttk.Label(r, text="Tryb podglądu: to nie jest Windows – program nie będzie naciskał "
                                        "klawiszy ani nagrywał. Możesz edytować i zapisywać makra.",
                                style="Ostrzezenie.TLabel", padding=(18, 2))
            podglad.pack(fill="x")
            zawijaj_do_szerokosci(podglad)

        # ---- opcje nagrywania (przy wąskim oknie zawijają się na drugi wiersz)
        ramka = ttk.LabelFrame(r, text="  NAGRYWANIE  ", padding=(14, 8, 14, 10))
        ramka.pack(fill="x", padx=16, pady=(8, 4))
        self.z_nagrywanie = z = Zawijany(ramka, odstep_wierszy=2)
        z.pack(fill="x")
        self.v_n_klaw = tk.BooleanVar(value=self.ust["nagrywaj_klawiature"])
        self.v_n_mysz = tk.BooleanVar(value=self.ust["nagrywaj_mysz"])
        self.v_n_pad = tk.BooleanVar(value=self.ust["nagrywaj_pad"])
        for tekst, v in [("Klawiatura", self.v_n_klaw), ("Przyciski i kółko myszy", self.v_n_mysz),
                         ("Kontroler (pad)", self.v_n_pad)]:
            z.dodaj(ttk.Checkbutton(z, text=tekst, variable=v, command=self._zapisz_opcje), odstep=18)
        ruch = ttk.Frame(z)
        ttk.Label(ruch, text="Ruch myszy:").pack(side="left", padx=(0, 6))
        self.v_ruch = tk.StringVar(value=dict(RUCH_MYSZY).get(self.ust["ruch_myszy"], RUCH_MYSZY[0][1]))
        # lista tylko tak szeroka, jak najdłuższa opcja (szerokość podaje się w znakach "0")
        znaki = math.ceil(max(self.cz.zwykla.measure(t) for _, t in RUCH_MYSZY) / self.cz.zwykla.measure("0"))
        cb = ttk.Combobox(ruch, values=[t for _, t in RUCH_MYSZY], textvariable=self.v_ruch,
                          state="readonly", width=znaki + 1)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self._zapisz_opcje())
        z.dodaj(ruch, odstep=24)
        prawa = ttk.Frame(z)
        self.v_top = tk.BooleanVar(value=bool(self.ust["zawsze_na_wierzchu"]))
        ttk.Checkbutton(prawa, text="Okno zawsze na wierzchu", variable=self.v_top,
                        command=self._zmiana_top).pack(anchor="w", expand=True)
        self.v_admin = tk.BooleanVar(value=bool(self.ust["jako_administrator"]))
        if self.system.dziala:
            ttk.Checkbutton(prawa, text="Uruchamiaj jako administrator", variable=self.v_admin,
                            command=self._zmiana_admin).pack(anchor="w", expand=True)
        z.dodaj(prawa, odstep=24, prawy=True)

        # ---- pasek stanu (pakowany przed listą, żeby nie znikał przy małym oknie)
        stan = ttk.Frame(r, style="Panel.TFrame", padding=(14, 8))
        stan.pack(fill="x", side="bottom")
        self.l_stan = tk.Label(stan, width=18, padx=10, pady=4, bd=0, font=self.cz.mala_pogr)
        self.l_stan.pack(side="left")
        # szacunek przed komunikatem: przy wąskim oknie obcinany jest komunikat, nie szacunek
        self.v_szacunek = tk.StringVar()
        ttk.Label(stan, textvariable=self.v_szacunek, style="PanelDim.TLabel").pack(side="right")
        self.v_status = tk.StringVar()
        ttk.Label(stan, textvariable=self.v_status, style="Panel.TLabel",
                  padding=(12, 0)).pack(side="left", fill="x", expand=True)

        # ---- ustawienia odtwarzania (też zawijane)
        dol = ttk.LabelFrame(r, text="  ODTWARZANIE  ", padding=(14, 8, 14, 10))
        dol.pack(fill="x", padx=16, pady=(4, 12), side="bottom")
        self.z_odtwarzanie = z = Zawijany(dol, odstep_wierszy=6)
        z.pack(fill="x")
        grupa = ttk.Frame(z)
        ttk.Label(grupa, text="Powtórz:").pack(side="left")
        self.v_powt = tk.StringVar()
        ttk.Spinbox(grupa, from_=0, to=1000000, textvariable=self.v_powt, width=7).pack(side="left", padx=6)
        ttk.Label(grupa, text="razy  (0 = bez końca)", style="Dim.TLabel").pack(side="left")
        z.dodaj(grupa)
        grupa = ttk.Frame(z)
        ttk.Label(grupa, text="Przerwa między powtórzeniami:").pack(side="left", padx=(0, 6))
        self.p_przerwa = PoleZakresu(grupa, [0, 0], szerokosc=6)
        self.p_przerwa.pack(side="left")
        z.dodaj(grupa, odstep=22)
        grupa = ttk.Frame(z)
        ttk.Label(grupa, text="Opóźnienie startu:").pack(side="left")
        self.v_opozn = tk.StringVar()
        ttk.Spinbox(grupa, from_=0, to=60, textvariable=self.v_opozn, width=4).pack(side="left", padx=6)
        ttk.Label(grupa, text="s").pack(side="left")
        z.dodaj(grupa, odstep=22)
        for v in (self.v_powt, self.v_opozn, self.p_przerwa.v_od, self.p_przerwa.v_do, self.p_przerwa.v_los):
            v.trace_add("write", lambda *_: self._zmiana_ustawien_odtwarzania())

        # ---- lista kroków + przyciski
        self._srodek = srodek = ttk.Frame(r, padding=(16, 6, 16, 4))
        srodek.pack(fill="both", expand=True)
        # Kolumna przycisków pakowana pierwsza: przy wąskim oknie zwęża się lista, nie przyciski.
        self._prawa = prawa = ttk.Frame(srodek, padding=(14, 0, 0, 0))
        prawa.pack(side="right", fill="y")
        lewa = ttk.Frame(srodek)
        lewa.pack(side="left", fill="both", expand=True)
        self._narzedzia = narzedzia = ttk.Frame(lewa, padding=(0, 8, 0, 0))
        narzedzia.pack(side="bottom", fill="x")
        ttk.Label(narzedzia, text="ZAZNACZONY KROK", style="Sekcja.TLabel").pack(side="left", padx=(0, 10))
        for tekst, cmd in [("✎  Edytuj…", self.edytuj), ("⧉  Duplikuj", self.duplikuj),
                           ("✕  Usuń", self.usun), ("▲  W górę", lambda: self.przesun(-1)),
                           ("▼  W dół", lambda: self.przesun(1))]:
            ttk.Button(narzedzia, text=tekst, style="Maly.TButton", command=cmd).pack(side="left", padx=(0, 6))
        dwuklik = ttk.Label(narzedzia, text="dwuklik = edycja", style="Dim.TLabel")
        dwuklik.pack(side="right")
        self._dwuklik = ChowanyGdyCiasno(narzedzia, dwuklik, side="right")
        kolumny = ("nr", "typ", "szczegoly", "czas")
        self.lista = ttk.Treeview(lewa, columns=kolumny, show="headings", selectmode="browse")
        for kol, tekst, szer in [("nr", "#", 44), ("typ", "KROK", 150), ("szczegoly", "CO ROBI", 470),
                                 ("czas", "CZAS", 120)]:
            self.lista.heading(kol, text=tekst, anchor="w")
            self.lista.column(kol, width=int(szer * skala), stretch=False, anchor="w")
        # „Co robi” wypełnia resztę szerokości. Liczone tu, bo rozciąganie kolumn w ttk nie zwęża
        # ich, gdy lista od początku jest węższa niż suma kolumn – wtedy znikałaby kolumna „Czas”.
        self.lista.bind("<Configure>", self._dopasuj_kolumny, add="+")
        self._konfiguruj_tagi()
        przewijak = ttk.Scrollbar(lewa, orient="vertical", command=self.lista.yview)
        self.lista.configure(yscrollcommand=przewijak.set)
        self.lista.pack(side="left", fill="both", expand=True)
        przewijak.pack(side="left", fill="y")
        self._przewijak = przewijak
        self.lista.bind("<Double-1>", lambda e: self.edytuj())
        self.lista.bind("<Return>", lambda e: self.edytuj())
        self.lista.bind("<Delete>", lambda e: self.usun())
        self.pusto = ttk.Label(self.lista, style="Pusto.TLabel", justify="center",
                               text=f"Brak kroków\n\nKliknij  „●  Nagraj”  (albo {n} w grze)\n"
                                    "albo dodaj kroki przyciskami po prawej.")

        ttk.Label(prawa, text="DODAJ KROK", style="Sekcja.TLabel").pack(anchor="w", pady=(0, 6))
        self._przyciski_boczne = []
        for typ in ("klawisz", "mysz", "pad", "galka", "ruch_myszy", "czekaj"):
            tekst = {"mysz": "Przycisk myszy"}.get(typ, model.TYPY[typ])
            b = ttk.Button(prawa, text=f"{SYMBOLE[typ]}   {tekst}", width=20, style="Boczny.TButton",
                           command=lambda t=typ: self.dodaj_krok(t))
            b.pack(fill="x", pady=2)
            self._przyciski_boczne.append(b)
        self._boczne_ciasne = False
        self._boczne_normalne_h = 0   # ustalane niżej, gdy znane są rozmiary
        srodek.bind("<Configure>", lambda e: self._dopasuj_przyciski_boczne(e.height), add="+")

        self._zastosuj_motyw(pierwszy_raz=True)
        r.bind("<Control-s>", lambda e: self.zapisz())
        r.bind("<Control-o>", lambda e: self.otworz())
        r.bind("<Control-n>", lambda e: self.nowe())

        # Wysokość kolumny „Dodaj krok” w zwykłej i w niższej wersji (do rozmiaru minimalnego).
        r.update_idletasks()
        b = self._przyciski_boczne[0]
        wysoki = b.winfo_reqheight()
        b.configure(style="BocznyCiasny.TButton")
        niski = b.winfo_reqheight()
        b.configure(style="Boczny.TButton")
        self._boczne_normalne_h = prawa.winfo_reqheight()
        # niższe przyciski i odstęp 2 zamiast 4 px między nimi
        self._boczne_ciasne_h = self._boczne_normalne_h - len(self._przyciski_boczne) * (wysoki - niski + 2)
        # <Configure> środka mógł przyjść już w update_idletasks, zanim znana była ta wysokość
        self._dopasuj_przyciski_boczne(srodek.winfo_height())
        self._ustal_rozmiar_minimalny()

    # ================================================================== dopasowanie do rozmiaru okna
    def _dopasuj_kolumny(self, e):
        stale = sum(_liczby(self.lista.column(k, "width"))[0] for k in ("nr", "typ", "czas"))
        szer = max(int(120 * self._skala), e.width - stale - 4)   # 4 px na obramowanie listy
        if _liczby(self.lista.column("szczegoly", "width"))[0] != szer:
            self.lista.column("szczegoly", width=szer)

    def _dopasuj_przyciski_boczne(self, wysokosc: int):
        """Gdy okno jest za niskie na kolumnę „Dodaj krok”, jej przyciski robią się niższe."""
        if wysokosc <= 1 or not self._boczne_normalne_h:
            return
        _, gora, _, dol = _padding(self._srodek)
        ciasne = wysokosc - gora - dol < self._boczne_normalne_h
        if ciasne != self._boczne_ciasne:
            self._boczne_ciasne = ciasne
            for b in self._przyciski_boczne:
                b.configure(style="BocznyCiasny.TButton" if ciasne else "Boczny.TButton")
                b.pack_configure(pady=(0, 2) if ciasne else 2)

    def _ustal_rozmiar_minimalny(self):
        """Najmniejszy rozmiar okna, przy którym nic nie jest ucięte.

        Liczony z rozmiarów elementów w najciaśniejszym układzie: bez podtytułu i podpowiedzi
        „dwuklik = edycja”, z opcjami zawiniętymi w kilka wierszy i z niższymi przyciskami
        bocznymi. Nie mniejszy niż 920×580 (razy skala ekranu) i nie większy niż ekran
        (z takim samym zapasem na pasek zadań i belkę tytułu jak rozmiar domyślny)."""
        r, s = self.root, self._skala
        r.update_idletasks()
        # o ile ramka zawijana jest węższa od okna (marginesy i obramowanie jej ramki)
        zawijane = [(z, z.master.winfo_reqwidth() - z.winfo_reqwidth()
                     + _suma_par(z.master.pack_info()["padx"])) for z in (self.z_nagrywanie, self.z_odtwarzanie)]
        stale_kolumny = sum(_liczby(self.lista.column(k, "width"))[0] for k in ("nr", "typ", "czas"))
        lewa = max(self._dwuklik.potrzebna_szerokosc(z_elementem=False),
                   stale_kolumny + int(120 * s) + self._przewijak.winfo_reqwidth())
        lewo, gora, prawo, dol = _padding(self._srodek)
        potrzebna_w = max(self._podtytul.potrzebna_szerokosc(z_elementem=False),
                          self._akcje.winfo_reqwidth(),
                          *(margines + z.szerokosc_minimalna() for z, margines in zawijane),
                          lewo + self._prawa.winfo_reqwidth() + lewa + prawo)
        max_w = min(r.wm_maxsize()[0], int(r.winfo_screenwidth() * 0.92))
        max_h = min(r.wm_maxsize()[1], int(r.winfo_screenheight() * 0.86))
        min_w = min(max(int(920 * s), potrzebna_w), max_w)

        # wysokość przy tej szerokości: zawinięte opcje są wyższe, a środek – najniższy możliwy
        h = r.winfo_reqheight()
        for z, margines in zawijane:
            h += z.wysokosc_dla(min_w - margines) - z.winfo_reqheight()
        wiersz = _liczby(ttk.Style(r).lookup("Treeview", "rowheight") or 0)[0]
        lista_h = self._narzedzia.winfo_reqheight() + 4 * wiersz   # nagłówek + 3 wiersze
        h += gora + max(self._boczne_ciasne_h, lista_h) + dol - self._srodek.winfo_reqheight()
        min_h = min(max(int(580 * s), h), max_h)
        if potrzebna_w > max_w or h > max_h:
            log.warning("Ekran za mały na całe okno: potrzeba %dx%d, mieści się %dx%d",
                        potrzebna_w, h, max_w, max_h)
        if (min_w, min_h) != tuple(r.wm_minsize()):
            log.info("Minimalny rozmiar okna: %dx%d (skala %.2f)", min_w, min_h, s)
            r.minsize(min_w, min_h)   # mniejsze okno Tk sam powiększy

    # ================================================================== motyw
    def _konfiguruj_tagi(self):
        p = self.p
        # Kolejność ma znaczenie: tag utworzony wcześniej ma pierwszeństwo.
        self.lista.tag_configure("aktywny", background=p["aktywny"], foreground=p["aktywny_tekst"])
        self.lista.tag_configure("czekaj", foreground=p["tekst2"])
        self.lista.tag_configure("pasek", background=p["pasek"])

    def _zastosuj_motyw(self, pierwszy_raz=False):
        ciemny = self.ust["motyw"] == "ciemny"
        if not pierwszy_raz:
            self.p = wyglad.zastosuj(self.root, self.ust["motyw"], self.cz)
            self._konfiguruj_tagi()
            if self._okno_pomocy is not None and self._okno_pomocy.winfo_exists():
                self._okno_pomocy.destroy()
        self._odswiez_odznake()
        self.b_motyw.configure(text="☀  Jasny motyw" if ciemny else "☾  Ciemny motyw")
        self.system.ciemny_pasek(self.root, ciemny)
        if not pierwszy_raz:   # napis na przycisku motywu ma inną szerokość
            self._ustal_rozmiar_minimalny()
            self._podtytul.sprawdz()

    def przelacz_motyw(self):
        self.ust["motyw"] = "jasny" if self.ust["motyw"] == "ciemny" else "ciemny"
        zapisz_ustawienia(self.ust)
        self._zastosuj_motyw()

    def _odswiez_odznake(self):
        tlo, kolor, tekst = STANY[self.stan]
        self.l_stan.configure(bg=self.p[tlo], fg=self.p[kolor] if kolor else "#ffffff", text=tekst)

    # ================================================================== zdarzenia z wątków nasłuchu
    def _zdarzenie_wejscia(self, z) -> bool:
        """Wywoływane z wątków nasłuchu – NIE wolno tu dotykać okna (tylko kolejka)."""
        try:
            return self._obsluz_wejscie(z)
        except Exception:
            self.kolejka.put(("blad", traceback.format_exc()))
            return False

    def _obsluz_wejscie(self, z) -> bool:
        r = z[0]
        if r == "s":
            # Skrót zgłoszony przez Windows: hak nie widział tego naciśnięcia (np. okno gry
            # działa jako administrator albo Windows zdjął hak).
            vk = z[1]
            akcja = self.skroty.get(vk)
            if akcja and time.monotonic() - self._wlasny_skrot.get(vk, -9.0) > 0.5:
                self._zglos_skrot(akcja, "Windows")
                self.kolejka.put(("sprawdz_admin",))
            return False
        if r == "k":
            _, scan, ext, vk, wcisniety, wlasne = z
            if self.przechwytywanie and not wlasne:
                if wcisniety:
                    self.przechwytywanie = False
                    self.kolejka.put(("przechwycono", scan, ext, vk))
                return True
            akcja = self.skroty.get(vk)
            if akcja:
                if wlasne:
                    # Klawisz naciśnięty przez samo makro: trafia do gry, nie jest skrótem.
                    if wcisniety:
                        self._wlasny_skrot[vk] = time.monotonic()
                    return False
                teraz = time.monotonic()
                if wcisniety:
                    # Autopowtarzanie trzymanego klawisza przychodzi co najwyżej co ~1 s.
                    # Limit czasu chroni przed "zawieszeniem" skrótu, gdy puszczenie
                    # klawisza umknęło hakowi (np. puszczony w oknie administratora).
                    poprzednie = self._wcisniete_skroty.get(vk)
                    self._wcisniete_skroty[vk] = teraz
                    if poprzednie is None or teraz - poprzednie > 1.5:
                        self._zglos_skrot(akcja, "hak")
                else:
                    self._wcisniete_skroty.pop(vk, None)
                return True
            if (self.rejestrator.aktywny and self._nagr_klawiatura
                    and not self.system.wlasne_okno_aktywne()):
                self.rejestrator.dodaj(("k", scan, ext, vk, wcisniety))
            return False
        if not self.rejestrator.aktywny:
            return False
        if r in ("m", "w", "a"):
            if not self.system.wlasne_okno_aktywne():
                self.rejestrator.dodaj(z[:-1])
        elif r == "r":
            if not self.system.wlasne_okno_aktywne():
                self.rejestrator.dodaj(z)
        elif r == "p":
            self.rejestrator.dodaj(z)
        return False

    def _zglos_skrot(self, akcja, zrodlo):
        """Z wątku haka. Ten sam skrót zgłoszony dwa razy tuż po sobie (przez hak i przez
        Windows) liczy się raz."""
        teraz = time.monotonic()
        if teraz - self._ostatni_skrot.get(akcja, -9.0) < 0.3:
            return
        self._ostatni_skrot[akcja] = teraz
        log.info("Skrót: %s (zgłosił: %s)", akcja, zrodlo)
        self.kolejka.put(("skrot", akcja))

    def przechwyc_klawisz(self, callback, okno):
        self._przechwyc_cb = callback
        if self.system.dziala:
            self.przechwytywanie = True
        else:
            # Bez globalnego haka (tryb podglądu) – łapiemy klawisz w oknie dialogu.
            self._przechwyc_okno = okno
            okno.bind("<KeyPress>", self._klawisz_tk)

    def _klawisz_tk(self, e):
        mapa = {"space": "Spacja", "Return": "Enter", "Escape": "Esc", "Tab": "Tab",
                "BackSpace": "Backspace", "Shift_L": "Lewy Shift", "Shift_R": "Prawy Shift",
                "Control_L": "Lewy Ctrl", "Control_R": "Prawy Ctrl", "Alt_L": "Lewy Alt",
                "Alt_R": "Prawy Alt", "Up": "Strzałka w górę", "Down": "Strzałka w dół",
                "Left": "Strzałka w lewo", "Right": "Strzałka w prawo"}
        nazwa = mapa.get(e.keysym) or (e.keysym.upper() if len(e.keysym) == 1 else e.keysym)
        try:
            kl = model.klawisz(nazwa)
        except KeyError:
            kl = None
        cb = self._przechwyc_cb
        self.anuluj_przechwytywanie()
        if cb:
            cb(kl)
        return "break"

    def anuluj_przechwytywanie(self):
        self.przechwytywanie = False
        self._przechwyc_cb = None
        if self._przechwyc_okno is not None:
            try:
                self._przechwyc_okno.unbind("<KeyPress>")
            except tk.TclError:
                pass
            self._przechwyc_okno = None

    # ================================================================== pętla obsługi kolejki
    def _petla(self):
        try:
            while True:
                self._obsluz(self.kolejka.get_nowait())
        except queue.Empty:
            pass
        except Exception:
            self._pokaz_blad(traceback.format_exc())
        self._licznik_petli += 1
        if self._licznik_petli % 17 == 0 and self.stan != "gotowy":   # ~co pół sekundy
            self._sprawdz_okno_administratora()
        if self.stan == "nagrywanie":
            t = time.perf_counter() - self._t_nagrywania
            self.v_status.set(f"Nagrywam… {t:.0f} s, zdarzeń: {self.rejestrator.liczba()}.   "
                              f"Naciśnij {self.ust['skrot_nagrywanie']}, aby zakończyć.")
        self._petla_id = self.root.after(30, self._petla)

    def _obsluz(self, m):
        rodzaj = m[0]
        if rodzaj == "skrot":
            if self.otwarty_dialog:
                return
            akcja = m[1]
            if akcja == "nagrywanie":
                self.przelacz_nagrywanie(z_gry=True)
            elif akcja == "odtwarzanie":
                if self.stan in ("odtwarzanie", "odliczanie", "pauza"):
                    self.stop()
                elif self.stan == "gotowy":
                    self.odtwarzanie_start(z_gry=True)
            elif akcja == "pauza":
                self.pauza()
        elif rodzaj == "blad":
            self._pokaz_blad(m[1])
        elif rodzaj == "sprawdz_admin":
            self._sprawdz_okno_administratora()
        elif rodzaj == "przechwycono":
            cb = self._przechwyc_cb
            self.anuluj_przechwytywanie()
            if cb:
                cb(model.klawisz_z_kodu(m[1], m[2], m[3]))
        elif rodzaj == "odliczanie":
            self.v_status.set(f"Start za {m[1]} s… przełącz się do gry.")
        elif rodzaj == "status":
            self.v_status.set(m[1])
        elif rodzaj == "start":
            self._ustaw_stan("odtwarzanie")
            self._dzwiek("start")
        elif rodzaj == "postep":
            self._postep(m[1])
        elif rodzaj == "ostrzezenie":
            messagebox.showwarning("Uwaga", m[1])
        elif rodzaj == "koniec":
            self._koniec_odtwarzania(m[1], m[2])

    # ================================================================== nagrywanie
    def przelacz_nagrywanie(self, z_gry: bool):
        if self.stan == "nagrywanie":
            self.nagrywanie_stop(przytnij=not z_gry)
        elif self.stan == "gotowy":
            self.nagrywanie_start()
        else:
            self.v_status.set("Najpierw zatrzymaj odtwarzanie.")

    def nagrywanie_start(self):
        if not self.system.dziala:
            messagebox.showinfo("Tryb podglądu", "Nagrywanie działa tylko w Windows.")
            return
        if not (self.v_n_klaw.get() or self.v_n_mysz.get() or self.v_n_pad.get() or self._kod_ruchu()):
            messagebox.showinfo("Nagrywanie", "Zaznacz, co ma być nagrywane (klawiatura, mysz, pad).")
            return
        self._nagr_klawiatura = self.v_n_klaw.get()
        pad = self.v_n_pad.get()
        self.rejestrator.start()
        try:
            self.system.nagrywanie_start(self._zdarzenie_wejscia, self.v_n_mysz.get(), self._kod_ruchu(), pad)
        except Exception as e:
            self.rejestrator.stop()
            self.system.nagrywanie_stop()
            messagebox.showerror("Błąd", f"Nie udało się rozpocząć nagrywania:\n{e}")
            return
        self._t_nagrywania = time.perf_counter()
        self._ustaw_stan("nagrywanie")
        self._dzwiek("nagrywanie")
        if pad and not self.system.pady() and not self._ostrzezono_pad:
            self._ostrzezono_pad = True
            self.v_status.set("Nie wykryto pada Xbox – jeśli go podłączysz, nagrywanie go wychwyci.")

    def nagrywanie_stop(self, przytnij: bool):
        krok = None
        try:
            try:
                self.system.nagrywanie_stop()
            except Exception:
                self._pokaz_blad(traceback.format_exc())
            krok = self.rejestrator.stop(przytnij_koniec=przytnij)
        finally:
            # cokolwiek by się stało – nagrywanie ma się zakończyć
            self.rejestrator.aktywny = False
            self._ustaw_stan("gotowy")
            self._dzwiek("stop")
        log.info("Koniec nagrywania: %d zdarzeń", len(krok["zdarzenia"]))
        if not krok["zdarzenia"]:
            self.v_status.set("Nic nie nagrano.")
            return
        idx = self._wstaw(krok)
        self.v_status.set(f"Dodano nagranie jako krok {idx + 1}: {len(krok['zdarzenia'])} zdarzeń, "
                          f"{model.liczba_pl(krok['dlugosc'], 1)} s.")

    def _kod_ruchu(self):
        kod = next((k for k, t in RUCH_MYSZY if t == self.v_ruch.get()), "brak")
        return None if kod == "brak" else kod

    # ================================================================== odtwarzanie
    def odtwarzanie_start(self, z_gry: bool):
        if self.stan != "gotowy":
            return
        if not self.makro.kroki:
            self.v_status.set("Makro jest puste – nagraj coś albo dodaj kroki.")
            if not z_gry:
                messagebox.showinfo("Puste makro", "Najpierw nagraj ruchy albo dodaj kroki.")
            return
        if not self._pobierz_ustawienia_odtwarzania(pokaz_blad=not z_gry):
            return
        m = self.makro.kopia()
        opoznienie = 0.0 if z_gry else m.opoznienie
        self.odtwarzacz = Odtwarzacz(self.system.wyjscie)
        self.odtwarzacz.na_postep = lambda **info: self.kolejka.put(("postep", info))
        self.system.wyjscie.zablokowane = False
        self._t_startu = time.perf_counter()
        self._ustaw_stan("odliczanie" if opoznienie > 0 else "odtwarzanie")
        self._watek = threading.Thread(target=self._watek_odtwarzania, args=(self.odtwarzacz, m, opoznienie),
                                       daemon=True)
        self._watek.start()

    def _watek_odtwarzania(self, o: Odtwarzacz, m: Makro, opoznienie: float):
        ukonczono, blad = False, None
        try:
            if opoznienie > 0:
                cel = time.perf_counter() + opoznienie
                while (zostalo := cel - time.perf_counter()) > 0:
                    self.kolejka.put(("odliczanie", math.ceil(zostalo)))
                    o._czekaj(min(zostalo, zostalo - math.ceil(zostalo) + 1))
            if model.uzywa_pada(m.kroki):
                ok, komunikat, nowy = self.system.wyjscie.pad_przygotuj()
                if not ok:
                    o.pad_wlaczony = False
                    self.kolejka.put(("ostrzezenie", komunikat + "\n\nKroki pada zostaną pominięte."))
                elif nowy:
                    self.kolejka.put(("status", "Podłączam wirtualny pad…"))
                    o._czekaj(1.5)   # gra potrzebuje chwili, żeby zauważyć nowy pad
            self.kolejka.put(("start",))
            ukonczono = o.odtworz(m)
        except Przerwano:
            pass
        except Exception:
            blad = traceback.format_exc()
            o.zwolnij_wszystko()
        self.kolejka.put(("koniec", ukonczono, blad))

    def _postep(self, info):
        if self.odtwarzacz is None:
            return
        if "pauza" in info:
            self._ustaw_stan("pauza" if info["pauza"] else "odtwarzanie")
            self.v_status.set(f"Pauza – naciśnij {self.ust['skrot_pauza']}, aby wznowić." if info["pauza"]
                              else "Wznowiono.")
            return
        z = "∞" if info["z"] == 0 else info["z"]
        minelo = model.czas_tekst(time.perf_counter() - self._t_startu)
        idx = info.get("krok")
        if idx is None:
            tekst = f"Powtórzenie {info['powtorzenie']}/{z} – przerwa {model.liczba_pl(info['przerwa'], 1)} s"
            self._podswietl(None)
        else:
            tekst = f"Powtórzenie {info['powtorzenie']}/{z}, krok {idx + 1}/{len(self.makro.kroki)}"
            self._podswietl(idx)
        self.v_status.set(f"{tekst}   (minęło {minelo})   {self.ust['skrot_odtwarzanie']} = stop")

    def _tagi_wiersza(self, i: int) -> tuple:
        tagi = ("pasek",) if i % 2 else ()
        if i < len(self.makro.kroki) and self.makro.kroki[i]["typ"] == "czekaj":
            tagi += ("czekaj",)
        return tagi

    def _podswietl(self, idx):
        if self._aktywny_wiersz is not None and self.lista.exists(self._aktywny_wiersz):
            self.lista.item(self._aktywny_wiersz, tags=self._tagi_wiersza(int(self._aktywny_wiersz)))
        self._aktywny_wiersz = None
        if idx is not None and self.lista.exists(str(idx)):
            self._aktywny_wiersz = str(idx)
            self.lista.item(self._aktywny_wiersz, tags=("aktywny",) + self._tagi_wiersza(idx))
            self.lista.see(self._aktywny_wiersz)

    def _koniec_odtwarzania(self, ukonczono: bool, blad):
        self.odtwarzacz = None
        self._podswietl(None)
        self._ustaw_stan("gotowy")
        self._dzwiek("stop")
        czas = model.czas_tekst(time.perf_counter() - self._t_startu)
        self.v_status.set(("Zakończono" if ukonczono else "Zatrzymano") + f" (czas: {czas}).")
        if blad:
            messagebox.showerror("Błąd odtwarzania", blad)
        elif self.system.wyjscie.zablokowane:
            messagebox.showwarning(
                "Windows zablokował symulowanie wejścia",
                "Część naciśnięć nie dotarła do gry.\n\nNajczęstsza przyczyna: gra (albo jej launcher) działa "
                "jako administrator. Uruchom ten program także jako administrator.")

    def pauza(self):
        if self.odtwarzacz is None or self.stan not in ("odtwarzanie", "pauza", "odliczanie"):
            return
        wstrzymany = self.odtwarzacz.przelacz_pauze()
        self._dzwiek("pauza")
        if self.stan == "odliczanie":
            self.v_status.set("Pauza." if wstrzymany else "Wznowiono.")

    def stop(self):
        if self.stan == "nagrywanie":
            self.nagrywanie_stop(przytnij=True)
        elif self.odtwarzacz is not None:
            self.odtwarzacz.zatrzymaj()
            self.v_status.set("Zatrzymuję…")

    # ================================================================== stan i wygląd
    def _ustaw_stan(self, stan):
        self.stan = stan
        self._odswiez_odznake()
        gotowy = stan == "gotowy"
        n = self.ust["skrot_nagrywanie"]
        self.b_nagraj.configure(text=f"■  Zakończ nagrywanie   {n}" if stan == "nagrywanie" else f"●  Nagraj   {n}",
                                state="normal" if stan in ("gotowy", "nagrywanie") else "disabled")
        self.b_odtworz.configure(state="normal" if gotowy else "disabled")
        self.b_pauza.configure(state="normal" if stan in ("odtwarzanie", "pauza", "odliczanie") else "disabled")
        self.b_stop.configure(state="disabled" if gotowy else "normal")
        self._przedrostek = {"nagrywanie": "● ", "odtwarzanie": "▶ ", "odliczanie": "▶ ",
                             "pauza": "‖ "}.get(stan, "")
        self._tytul()
        if gotowy:
            self.v_status.set("Gotowy.")

    def _tytul(self):
        nazwa = os.path.basename(self.plik) if self.plik else "nowe makro"
        admin = "  (administrator)" if self._admin else ""
        self.root.title(f"{self._przedrostek}Makro – {nazwa}{' *' if self.zmiany else ''}{admin}")

    def _dzwiek(self, rodzaj):
        if self.ust["dzwieki"]:
            self.system.dzwiek(rodzaj)

    def _pokaz_blad(self, tekst: str):
        """Błąd zapisujemy w dzienniku i pokazujemy (każdy rodzaj raz) – bez konsoli
        (plik .pyw) inaczej zniknąłby bez śladu."""
        log.error("Błąd:\n%s", tekst)
        linie = tekst.strip().splitlines()
        klucz = linie[-1] if linie else tekst
        if klucz in self._pokazane_bledy:
            return
        self._pokazane_bledy.add(klucz)
        try:
            messagebox.showerror("Makro – błąd",
                                 "Coś poszło nie tak. Zrób zrzut ekranu tego okna – pomoże znaleźć "
                                 f"przyczynę.\n\n{tekst[-1800:]}\nDziennik: {PLIK_DZIENNIKA}")
        except tk.TclError:
            pass

    # ================================================================== uprawnienia administratora
    def _sprawdz_okno_administratora(self):
        """Gdy gra działa jako administrator, a Makro nie, Windows blokuje nagrywanie
        i symulowanie klawiszy w jej oknie. Wtedy pokazujemy pasek z podpowiedzią."""
        if self._admin or self._baner_odrzucony or self._baner_widoczny or not self.system.dziala:
            return
        tytul = self.system.okno_administratora()
        if not tytul:
            return
        log.warning("Okno administratora na wierzchu: %s", tytul)
        self.v_baner.set(f"⚠  Okno „{tytul}” działa jako administrator, więc Windows nie pozwala "
                         "Makro nagrywać ani naciskać w nim klawiszy. Uruchom Makro jako "
                         "administrator.")
        self.f_baner.pack(fill="x", after=self._sep_naglowka)
        self._baner_widoczny = True
        self._dzwiek("blad")
        # pasek zabiera wysokość liście – okno może potrzebować więcej (po zawinięciu tekstu)
        self.root.after(100, self._ustal_rozmiar_minimalny)

    def _ukryj_baner(self):
        self._baner_odrzucony = True
        self._baner_widoczny = False
        self.f_baner.pack_forget()
        self._ustal_rozmiar_minimalny()

    def _zmiana_admin(self):
        self.ust["jako_administrator"] = self.v_admin.get()
        zapisz_ustawienia(self.ust)
        if self.v_admin.get() and not self._admin:
            if messagebox.askyesno("Administrator",
                                   "Makro będzie się uruchamiać jako administrator – Windows za każdym "
                                   "razem zapyta o zgodę.\n\nUruchomić je ponownie jako administrator teraz?"):
                self.uruchom_ponownie_jako_admin()
        elif not self.v_admin.get() and self._admin:
            self.v_status.set("Następnym razem Makro uruchomi się bez uprawnień administratora.")

    def uruchom_ponownie_jako_admin(self):
        if self._zajety() or not self._czy_porzucic_zmiany():
            return
        self._zapisz_opcje()
        if not self.system.uruchom_jako_administrator():
            messagebox.showinfo("Administrator", "Nie udało się uruchomić Makro jako administrator "
                                                 "(może w oknie Windows kliknięto „Nie”).")
            return
        self._zakoncz()   # nowa kopia programu już startuje

    def _zmiana_top(self):
        self.ust["zawsze_na_wierzchu"] = self.v_top.get()
        self.root.attributes("-topmost", self.v_top.get())
        zapisz_ustawienia(self.ust)

    def _zapisz_opcje(self):
        self.ust["nagrywaj_klawiature"] = self.v_n_klaw.get()
        self.ust["nagrywaj_mysz"] = self.v_n_mysz.get()
        self.ust["nagrywaj_pad"] = self.v_n_pad.get()
        self.ust["ruch_myszy"] = self._kod_ruchu() or "brak"
        zapisz_ustawienia(self.ust)

    def pomoc(self):
        if self._okno_pomocy is not None and self._okno_pomocy.winfo_exists():
            self._okno_pomocy.lift()
            return
        p = self.p
        okno = tk.Toplevel(self.root, bg=p["tlo"])
        self._okno_pomocy = okno
        okno.title("Pomoc – Makro")
        okno.transient(self.root)
        tekst = POMOC.format(nagr=self.ust["skrot_nagrywanie"], odtw=self.ust["skrot_odtwarzanie"],
                             pauza=self.ust["skrot_pauza"])
        t = tk.Text(okno, wrap="word", width=100, height=32, padx=20, pady=16, relief="flat", bd=0,
                    bg=p["pole"], fg=p["tekst"], font=self.cz.zwykla, highlightthickness=0,
                    selectbackground=p["zazn"], selectforeground=p["zazn_tekst"], spacing1=2, spacing3=2)
        t.tag_configure("naglowek", foreground=p["akcent"], font=self.cz.pogrubiona, spacing1=10)
        for linia in tekst.split("\n"):
            t.insert("end", linia + "\n", ("naglowek",) if linia.isupper() else ())
        t.configure(state="disabled")
        t.pack(fill="both", expand=True, padx=1, pady=1)
        ttk.Button(okno, text="Zamknij", style="Akcent.TButton", command=okno.destroy).pack(pady=12)
        self.system.ciemny_pasek(okno, self.ust["motyw"] == "ciemny")

    # ================================================================== lista kroków
    def _odswiez_liste(self, zaznacz=None):
        self._aktywny_wiersz = None
        self.lista.delete(*self.lista.get_children())
        for i, k in enumerate(self.makro.kroki):
            typ, szczegoly, czas = opisz_krok(k)
            self.lista.insert("", "end", iid=str(i), tags=self._tagi_wiersza(i),
                              values=(i + 1, f"{SYMBOLE[k['typ']]}  {typ}", szczegoly, czas))
        if self.makro.kroki:
            self.pusto.place_forget()
        else:
            self.pusto.place(relx=0.5, rely=0.45, anchor="center")
        if zaznacz is not None and 0 <= zaznacz < len(self.makro.kroki):
            self.lista.selection_set(str(zaznacz))
            self.lista.focus(str(zaznacz))
            self.lista.see(str(zaznacz))
        self._odswiez_szacunek()

    def _zaznaczony(self):
        sel = self.lista.selection()
        return int(sel[0]) if sel else None

    def _zajety(self) -> bool:
        if self.stan != "gotowy":
            self.v_status.set("Najpierw zatrzymaj nagrywanie / odtwarzanie.")
            return True
        return False

    def _zmieniono(self):
        self.zmiany = True
        self._tytul()

    def _wstaw(self, krok) -> int:
        idx = self._zaznaczony()
        idx = len(self.makro.kroki) if idx is None else idx + 1
        self.makro.kroki.insert(idx, krok)
        self._zmieniono()
        self._odswiez_liste(zaznacz=idx)
        return idx

    def dodaj_krok(self, typ):
        if self._zajety():
            return
        ed = EdytorKroku(self, nowy_krok(typ), nowy=True)
        if ed.wynik:
            self._wstaw(ed.wynik)

    def edytuj(self):
        idx = self._zaznaczony()
        if idx is None or self._zajety():
            return
        ed = EdytorKroku(self, self.makro.kroki[idx])
        if ed.wynik:
            self.makro.kroki[idx] = ed.wynik
            self._zmieniono()
            self._odswiez_liste(zaznacz=idx)

    def duplikuj(self):
        idx = self._zaznaczony()
        if idx is None or self._zajety():
            return
        self.makro.kroki.insert(idx + 1, copy.deepcopy(self.makro.kroki[idx]))
        self._zmieniono()
        self._odswiez_liste(zaznacz=idx + 1)

    def usun(self):
        idx = self._zaznaczony()
        if idx is None or self._zajety():
            return
        if self.makro.kroki[idx]["typ"] == "nagranie" and not messagebox.askyesno(
                "Usuń nagranie", "Usunąć to nagranie? Tego nie da się cofnąć."):
            return
        del self.makro.kroki[idx]
        self._zmieniono()
        self._odswiez_liste(zaznacz=min(idx, len(self.makro.kroki) - 1))

    def przesun(self, o):
        idx = self._zaznaczony()
        if idx is None or self._zajety():
            return
        nowy = idx + o
        if not 0 <= nowy < len(self.makro.kroki):
            return
        k = self.makro.kroki
        k[idx], k[nowy] = k[nowy], k[idx]
        self._zmieniono()
        self._odswiez_liste(zaznacz=nowy)

    # ================================================================== ustawienia odtwarzania
    def _wczytaj_ustawienia_odtwarzania(self):
        self._laduje = True
        self.v_powt.set(str(self.makro.powtorzenia))
        self.p_przerwa.ustaw(self.makro.przerwa)
        self.v_opozn.set(liczba_tekst(self.makro.opoznienie))
        self._laduje = False
        self._odswiez_szacunek()

    def _pobierz_ustawienia_odtwarzania(self, pokaz_blad=True) -> bool:
        try:
            powt = parsuj_calkowita(self.v_powt.get(), "Powtórz", 0, 1000000)
            przerwa = self.p_przerwa.pobierz("Przerwa między powtórzeniami")
            opozn = parsuj_liczbe(self.v_opozn.get(), "Opóźnienie startu", 0, 600)
        except ValueError as e:
            if pokaz_blad:
                messagebox.showerror("Popraw ustawienia odtwarzania", str(e))
            self.v_status.set(str(e))
            return False
        self.makro.powtorzenia, self.makro.przerwa, self.makro.opoznienie = powt, przerwa, opozn
        return True

    def _zmiana_ustawien_odtwarzania(self):
        if getattr(self, "_laduje", False):
            return
        if self._pobierz_ustawienia_odtwarzania(pokaz_blad=False):
            self._zmieniono()
        self._odswiez_szacunek()

    def _odswiez_szacunek(self):
        jedno = self.makro.sredni_czas()
        if not self.makro.kroki:
            self.v_szacunek.set("")
            return
        tekst = f"Jedno powtórzenie ≈ {model.czas_tekst(jedno)}"
        n = self.makro.powtorzenia
        if n == 0:
            tekst += ", powtarzanie bez końca"
        elif n > 1:
            przerwa = sum(self.makro.przerwa) / 2
            tekst += f", całość ≈ {model.czas_tekst(n * jedno + (n - 1) * przerwa)}"
        self.v_szacunek.set(tekst)

    # ================================================================== pliki
    def _czy_porzucic_zmiany(self) -> bool:
        if not self.zmiany or not self.makro.kroki:
            return True
        odp = messagebox.askyesnocancel("Niezapisane zmiany", "Zapisać zmiany w bieżącym makrze?")
        if odp is None:
            return False
        if odp:
            return self.zapisz()
        return True

    def nowe(self):
        if self._zajety() or not self._czy_porzucic_zmiany():
            return
        self.makro = Makro()
        self.plik = None
        self.zmiany = False
        self._wczytaj_ustawienia_odtwarzania()
        self._odswiez_liste()
        self._tytul()

    def otworz(self):
        if self._zajety() or not self._czy_porzucic_zmiany():
            return
        os.makedirs(KATALOG_MAKR, exist_ok=True)
        sciezka = filedialog.askopenfilename(title="Otwórz makro", initialdir=KATALOG_MAKR,
                                             filetypes=[("Makra", "*.json"), ("Wszystkie pliki", "*.*")])
        if sciezka:
            self._otworz_plik(sciezka)

    def _otworz_plik(self, sciezka, cicho=False):
        try:
            m = Makro.wczytaj(sciezka)
        except Exception as e:
            if not cicho:
                messagebox.showerror("Błąd", f"Nie udało się otworzyć pliku:\n{e}")
            return
        self.makro = m
        self.plik = sciezka
        self.zmiany = False
        self._wczytaj_ustawienia_odtwarzania()
        self.zmiany = False
        self._odswiez_liste()
        self._tytul()
        self.ust["ostatni_plik"] = sciezka
        zapisz_ustawienia(self.ust)
        self.v_status.set(f"Otwarto: {os.path.basename(sciezka)}")

    def zapisz(self) -> bool:
        if not self.plik:
            return self.zapisz_jako()
        return self._zapisz_do(self.plik)

    def zapisz_jako(self) -> bool:
        os.makedirs(KATALOG_MAKR, exist_ok=True)
        sciezka = filedialog.asksaveasfilename(title="Zapisz makro", initialdir=KATALOG_MAKR,
                                               defaultextension=".json",
                                               filetypes=[("Makra", "*.json")])
        if not sciezka:
            return False
        return self._zapisz_do(sciezka)

    def _zapisz_do(self, sciezka) -> bool:
        self._pobierz_ustawienia_odtwarzania(pokaz_blad=False)
        try:
            self.makro.zapisz(sciezka)
        except OSError as e:
            messagebox.showerror("Błąd", f"Nie udało się zapisać:\n{e}")
            return False
        self.plik = sciezka
        self.zmiany = False
        self._tytul()
        self.ust["ostatni_plik"] = sciezka
        zapisz_ustawienia(self.ust)
        self.v_status.set(f"Zapisano: {os.path.basename(sciezka)}")
        return True

    def zamknij(self):
        if self.stan == "nagrywanie":
            self.nagrywanie_stop(przytnij=True)
        if self.odtwarzacz is not None:
            self.odtwarzacz.zatrzymaj()
        if self._watek is not None:
            self._watek.join(2)   # niech puści wciśnięte klawisze przed wyjściem
        if not self._czy_porzucic_zmiany():
            return
        self._zapisz_opcje()
        self._zakoncz()

    def _zakoncz(self):
        try:
            self.root.after_cancel(self._petla_id)
        except (AttributeError, tk.TclError):
            pass
        try:
            self.system.zamknij()
        finally:
            self.root.destroy()


def utworz_system():
    if sys.platform == "win32":
        from .windows import SystemWindows
        return SystemWindows()
    from .atrapa import SystemAtrapa
    return SystemAtrapa()


def main():
    wlacz_dziennik()
    system = utworz_system()   # w Windows przed utworzeniem okna (ustawia skalowanie DPI)
    try:
        if (system.dziala and ARG_ADMIN not in sys.argv
                and wczytaj_ustawienia().get("jako_administrator")
                and not system.jestem_administratorem()
                and system.uruchom_jako_administrator()):
            return   # kopia z uprawnieniami administratora już startuje
        root = tk.Tk()
        Aplikacja(root, system)
        root.mainloop()
    finally:
        try:
            system.zamknij()
        except Exception:
            pass
