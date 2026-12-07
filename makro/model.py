"""Model danych: kroki makra, tabele klawiszy / przycisków, zapis i odczyt plików.

Makro to lista kroków wykonywanych po kolei. Każdy krok to zwykły słownik
(łatwo zapisać go do JSON-a). Czasy podajemy jako zakres [od, do] w sekundach –
jeśli od == do, czas jest stały, w przeciwnym razie za każdym razem losowany.
"""

from __future__ import annotations

import copy
import json
import random

FORMAT = "makro"
WERSJA = 1

# --------------------------------------------------------------------------
# Klawisze: (nazwa, kod skanowania, rozszerzony?, kod wirtualny VK)
# Kody skanowania (scan codes) są tym, co rozumieją gry (DirectInput / Raw Input).
# --------------------------------------------------------------------------
KLAWISZE: list[tuple[str, int, bool, int]] = []


def _dodaj(nazwa, scan, ext, vk):
    KLAWISZE.append((nazwa, scan, ext, vk))


for _i, _lit in enumerate("QWERTYUIOP"):
    _dodaj(_lit, 0x10 + _i, False, ord(_lit))
for _i, _lit in enumerate("ASDFGHJKL"):
    _dodaj(_lit, 0x1E + _i, False, ord(_lit))
for _i, _lit in enumerate("ZXCVBNM"):
    _dodaj(_lit, 0x2C + _i, False, ord(_lit))
for _i, _cyfra in enumerate("1234567890"):
    _dodaj(_cyfra, 0x02 + _i, False, ord(_cyfra))
for _i in range(10):
    _dodaj(f"F{_i + 1}", 0x3B + _i, False, 0x70 + _i)
_dodaj("F11", 0x57, False, 0x7A)
_dodaj("F12", 0x58, False, 0x7B)

for _n, _s, _e, _v in [
    ("Spacja", 0x39, False, 0x20),
    ("Enter", 0x1C, False, 0x0D),
    ("Esc", 0x01, False, 0x1B),
    ("Tab", 0x0F, False, 0x09),
    ("Backspace", 0x0E, False, 0x08),
    ("Lewy Shift", 0x2A, False, 0xA0),
    ("Prawy Shift", 0x36, False, 0xA1),
    ("Lewy Ctrl", 0x1D, False, 0xA2),
    ("Prawy Ctrl", 0x1D, True, 0xA3),
    ("Lewy Alt", 0x38, False, 0xA4),
    ("Prawy Alt", 0x38, True, 0xA5),
    ("Caps Lock", 0x3A, False, 0x14),
    ("Strzałka w górę", 0x48, True, 0x26),
    ("Strzałka w dół", 0x50, True, 0x28),
    ("Strzałka w lewo", 0x4B, True, 0x25),
    ("Strzałka w prawo", 0x4D, True, 0x27),
    ("Insert", 0x52, True, 0x2D),
    ("Delete", 0x53, True, 0x2E),
    ("Home", 0x47, True, 0x24),
    ("End", 0x4F, True, 0x23),
    ("Page Up", 0x49, True, 0x21),
    ("Page Down", 0x51, True, 0x22),
    ("` (tylda)", 0x29, False, 0xC0),
    ("-", 0x0C, False, 0xBD),
    ("=", 0x0D, False, 0xBB),
    ("[", 0x1A, False, 0xDB),
    ("]", 0x1B, False, 0xDD),
    ("\\", 0x2B, False, 0xDC),
    (";", 0x27, False, 0xBA),
    ("'", 0x28, False, 0xDE),
    (",", 0x33, False, 0xBC),
    (".", 0x34, False, 0xBE),
    ("/", 0x35, False, 0xBF),
    ("Num 0", 0x52, False, 0x60),
    ("Num 1", 0x4F, False, 0x61),
    ("Num 2", 0x50, False, 0x62),
    ("Num 3", 0x51, False, 0x63),
    ("Num 4", 0x4B, False, 0x64),
    ("Num 5", 0x4C, False, 0x65),
    ("Num 6", 0x4D, False, 0x66),
    ("Num 7", 0x47, False, 0x67),
    ("Num 8", 0x48, False, 0x68),
    ("Num 9", 0x49, False, 0x69),
    ("Num *", 0x37, False, 0x6A),
    ("Num +", 0x4E, False, 0x6B),
    ("Num -", 0x4A, False, 0x6D),
    ("Num .", 0x53, False, 0x6E),
    ("Num /", 0x35, True, 0x6F),
    ("Num Enter", 0x1C, True, 0x0D),
    ("Lewy Windows", 0x5B, True, 0x5B),
    ("Prawy Windows", 0x5C, True, 0x5C),
    ("Menu", 0x5D, True, 0x5D),
]:
    _dodaj(_n, _s, _e, _v)

_PO_NAZWIE = {n.lower(): (n, s, e, v) for n, s, e, v in KLAWISZE}
_PO_SCAN = {}
for _n, _s, _e, _v in KLAWISZE:
    _PO_SCAN.setdefault((_s, _e), _n)

# Kody VK klawiszy funkcyjnych – używane do skrótów globalnych.
VK_F = {f"F{i + 1}": 0x70 + i for i in range(12)}

# Dodatkowa funkcja nazywająca klawisze spoza tabeli (ustawiana przez warstwę Windows).
nazwa_systemowa = None


def klawisz(nazwa: str) -> dict:
    """Zwraca opis klawisza po nazwie z tabeli (np. 'W', 'Spacja')."""
    n, s, e, v = _PO_NAZWIE[nazwa.lower()]
    return {"nazwa": n, "scan": s, "ext": e, "vk": v}


def nazwa_klawisza(scan: int, ext: bool, vk: int = 0) -> str:
    n = _PO_SCAN.get((scan, bool(ext)))
    if n:
        return n
    if nazwa_systemowa is not None:
        try:
            n = nazwa_systemowa(scan, ext)
        except Exception:
            n = None
        if n:
            return n
    return f"kod {scan:#04x}{' (E)' if ext else ''}"


def klawisz_z_kodu(scan: int, ext: bool, vk: int) -> dict:
    return {"nazwa": nazwa_klawisza(scan, ext, vk), "scan": int(scan), "ext": bool(ext), "vk": int(vk)}


# --------------------------------------------------------------------------
# Mysz
# --------------------------------------------------------------------------
PRZYCISKI_MYSZY = [
    ("lewy", "Lewy przycisk"),
    ("prawy", "Prawy przycisk"),
    ("srodkowy", "Środkowy przycisk (kółko)"),
    ("x1", "Boczny przycisk 1 (wstecz)"),
    ("x2", "Boczny przycisk 2 (dalej)"),
    ("kolko_gora", "Kółko w górę"),
    ("kolko_dol", "Kółko w dół"),
]
NAZWY_MYSZY = dict(PRZYCISKI_MYSZY)

# --------------------------------------------------------------------------
# Kontroler (Xbox / XInput). Wartości = maski bitowe XInput.
# LT i RT to spusty analogowe – jako "przycisk" wciskamy je do końca.
# --------------------------------------------------------------------------
PRZYCISKI_PADA = [
    ("A", 0x1000, "A  (PlayStation: ✕)"),
    ("B", 0x2000, "B  (PlayStation: ○)"),
    ("X", 0x4000, "X  (PlayStation: □)"),
    ("Y", 0x8000, "Y  (PlayStation: △)"),
    ("LB", 0x0100, "LB  (PlayStation: L1)"),
    ("RB", 0x0200, "RB  (PlayStation: R1)"),
    ("LT", 0, "LT – spust  (PlayStation: L2)"),
    ("RT", 0, "RT – spust  (PlayStation: R2)"),
    ("L3", 0x0040, "L3 – wciśnięcie lewej gałki"),
    ("R3", 0x0080, "R3 – wciśnięcie prawej gałki"),
    ("Start", 0x0010, "Start / Menu  (PlayStation: Options)"),
    ("Back", 0x0020, "Back / View  (PlayStation: Share)"),
    ("Góra", 0x0001, "Krzyżak ↑"),
    ("Dół", 0x0002, "Krzyżak ↓"),
    ("Lewo", 0x0004, "Krzyżak ←"),
    ("Prawo", 0x0008, "Krzyżak →"),
]
MASKI_PADA = {k: m for k, m, _ in PRZYCISKI_PADA}
OPISY_PADA = {k: o for k, _, o in PRZYCISKI_PADA}

# Stan pada: (przyciski, LT, RT, LX, LY, PX, PY)
PAD_NEUTRALNY = (0, 0, 0, 0, 0, 0, 0)

KIERUNKI_GALKI = [
    ("↑ do przodu / w górę", 0, 100),
    ("↓ do tyłu / w dół", 0, -100),
    ("← w lewo", -100, 0),
    ("→ w prawo", 100, 0),
    ("↖ przód-lewo", -71, 71),
    ("↗ przód-prawo", 71, 71),
    ("↙ tył-lewo", -71, -71),
    ("↘ tył-prawo", 71, -71),
]

# --------------------------------------------------------------------------
# Kroki
# --------------------------------------------------------------------------
TYPY = {
    "klawisz": "Klawisz",
    "mysz": "Mysz",
    "pad": "Przycisk pada",
    "galka": "Gałka pada",
    "ruch_myszy": "Ruch myszy",
    "czekaj": "Czekaj",
    "nagranie": "Nagranie",
}

AKCJE = {
    "nacisnij": "Naciśnij",
    "wcisnij": "Wciśnij (trzymaj)",
    "pusc": "Puść",
}


def nowy_krok(typ: str) -> dict:
    if typ == "klawisz":
        return {"typ": "klawisz", "klawisz": klawisz("E"), "akcja": "nacisnij",
                "czas": [0.1, 0.1], "ile": 1, "odstep": [0.2, 0.2], "opis": ""}
    if typ == "mysz":
        return {"typ": "mysz", "przycisk": "lewy", "akcja": "nacisnij",
                "czas": [0.1, 0.1], "ile": 1, "odstep": [0.2, 0.2], "opis": ""}
    if typ == "pad":
        return {"typ": "pad", "przycisk": "A", "akcja": "nacisnij",
                "czas": [0.1, 0.1], "ile": 1, "odstep": [0.2, 0.2], "opis": ""}
    if typ == "galka":
        return {"typ": "galka", "galka": "lewa", "x": 0, "y": 100, "akcja": "nacisnij",
                "czas": [1.0, 1.0], "opis": ""}
    if typ == "ruch_myszy":
        return {"typ": "ruch_myszy", "dx": 300, "dy": 0, "czas": [0.2, 0.2], "opis": ""}
    if typ == "czekaj":
        return {"typ": "czekaj", "czas": [1.0, 1.0], "opis": ""}
    if typ == "nagranie":
        return {"typ": "nagranie", "zdarzenia": [], "dlugosc": 0.0,
                "tempo": [100, 100], "losowosc": 0, "opis": ""}
    raise ValueError(f"Nieznany typ kroku: {typ}")


def _zakres(z, domyslny):
    try:
        if isinstance(z, (int, float)):
            a = b = float(z)
        else:
            a, b = float(z[0]), float(z[1])
    except (TypeError, ValueError, IndexError):
        a, b = domyslny
    a, b = max(0.0, a), max(0.0, b)
    if b < a:
        a, b = b, a
    return [a, b]


def normalizuj_krok(k: dict) -> dict:
    """Uzupełnia brakujące pola wartościami domyślnymi i poprawia zakresy."""
    typ = k.get("typ")
    wynik = nowy_krok(typ)
    wynik.update({kl: w for kl, w in k.items() if kl in wynik})
    for pole in ("czas", "odstep"):
        if pole in wynik:
            wynik[pole] = _zakres(wynik[pole], nowy_krok(typ)[pole])
    if "ile" in wynik:
        wynik["ile"] = max(1, int(wynik["ile"]))
    if "akcja" in wynik and wynik["akcja"] not in AKCJE:
        wynik["akcja"] = "nacisnij"
    if typ == "nagranie":
        wynik["tempo"] = _zakres(wynik["tempo"], (100, 100))
        wynik["tempo"] = [max(1.0, wynik["tempo"][0]), max(1.0, wynik["tempo"][1])]
        wynik["losowosc"] = min(90.0, max(0.0, float(wynik["losowosc"])))
        wynik["dlugosc"] = float(wynik["dlugosc"])
    if typ == "galka":
        wynik["x"] = min(100, max(-100, int(wynik["x"])))
        wynik["y"] = min(100, max(-100, int(wynik["y"])))
    if typ == "klawisz":
        kl = wynik["klawisz"]
        wynik["klawisz"] = {"nazwa": kl.get("nazwa") or nazwa_klawisza(kl["scan"], kl.get("ext", False)),
                            "scan": int(kl["scan"]), "ext": bool(kl.get("ext", False)),
                            "vk": int(kl.get("vk", 0))}
    return wynik


def losuj(zakres, rng: random.Random | None = None) -> float:
    a, b = zakres
    if b <= a:
        return a
    return (rng or random).uniform(a, b)


def zakres_tekst(z, jednostka=" s") -> str:
    a, b = z
    if abs(b - a) < 1e-9:
        return f"{liczba_pl(a)}{jednostka}"
    return f"{liczba_pl(a)}–{liczba_pl(b)}{jednostka}"


def _liczba(x: float) -> str:
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    return f"{x:.3f}".rstrip("0").rstrip(".")


def liczba_pl(x: float, miejsca: int | None = None) -> str:
    """Liczba z polskim przecinkiem dziesiętnym (1,5 zamiast 1.5)."""
    tekst = _liczba(x) if miejsca is None else f"{x:.{miejsca}f}"
    return tekst.replace(".", ",")


def sredni_czas_kroku(k: dict) -> float:
    """Przybliżony (średni) czas trwania kroku – do szacowania długości makra."""
    sr = lambda z: (z[0] + z[1]) / 2  # noqa: E731
    typ = k["typ"]
    if typ in ("klawisz", "mysz", "pad"):
        if k["akcja"] != "nacisnij":
            return 0.0
        if typ == "mysz" and k["przycisk"].startswith("kolko"):
            return (k["ile"] - 1) * sr(k["odstep"])
        return k["ile"] * sr(k["czas"]) + (k["ile"] - 1) * sr(k["odstep"])
    if typ == "galka":
        return sr(k["czas"]) if k["akcja"] == "nacisnij" else 0.0
    if typ in ("ruch_myszy", "czekaj"):
        return sr(k["czas"])
    if typ == "nagranie":
        return k["dlugosc"] / (sr(k["tempo"]) / 100.0)
    return 0.0


def czas_tekst(sekundy: float) -> str:
    sekundy = max(0.0, sekundy)
    if sekundy < 60:
        return f"{liczba_pl(sekundy, 1)} s"
    m, s = divmod(int(round(sekundy)), 60)
    if m < 60:
        return f"{m} min {s:02d} s"
    g, m = divmod(m, 60)
    return f"{g} h {m:02d} min"


def podsumuj_nagranie(zdarzenia) -> str:
    rodzaje = set()
    for z in zdarzenia:
        rodzaje.add({"k": "klawiatura", "m": "mysz", "w": "mysz", "r": "ruch myszy",
                     "a": "ruch myszy", "p": "kontroler"}.get(z[0], "?"))
    kolej = ["klawiatura", "mysz", "ruch myszy", "kontroler"]
    return ", ".join(r for r in kolej if r in rodzaje) or "puste"


def opisz_krok(k: dict) -> tuple[str, str, str]:
    """Zwraca (typ, szczegóły, czas) do wyświetlenia w tabeli kroków."""
    typ = k["typ"]
    nazwa_typu = TYPY.get(typ, typ)
    szczegoly = ""
    czas = ""
    if typ in ("klawisz", "mysz", "pad"):
        if typ == "klawisz":
            co = k["klawisz"]["nazwa"]
        elif typ == "mysz":
            co = NAZWY_MYSZY.get(k["przycisk"], k["przycisk"])
        else:
            co = k["przycisk"]
        kolko = typ == "mysz" and k["przycisk"].startswith("kolko")
        akcja = "Przewiń" if kolko else AKCJE[k["akcja"]]
        szczegoly = f"{akcja}: {co}"
        if k["akcja"] == "nacisnij" or kolko:
            if k["ile"] > 1:
                szczegoly += f"  ×{k['ile']}  (odstęp {zakres_tekst(k['odstep'])})"
            if not kolko:
                czas = zakres_tekst(k["czas"])
    elif typ == "galka":
        g = "Lewa" if k["galka"] == "lewa" else "Prawa"
        if k["akcja"] == "pusc":
            szczegoly = f"{g} gałka: puść (do środka)"
        else:
            kier = next((n for n, x, y in KIERUNKI_GALKI if x == k["x"] and y == k["y"]),
                        f"x {k['x']}%, y {k['y']}%")
            szczegoly = f"{g} gałka: {kier}"
            if k["akcja"] == "wcisnij":
                szczegoly += " (zostaw)"
            else:
                czas = zakres_tekst(k["czas"])
    elif typ == "ruch_myszy":
        szczegoly = f"o {k['dx']} w poziomie, {k['dy']} w pionie"
        czas = zakres_tekst(k["czas"])
    elif typ == "czekaj":
        czas = zakres_tekst(k["czas"])
    elif typ == "nagranie":
        n = len(k["zdarzenia"])
        szczegoly = f"{n} zdarzeń ({podsumuj_nagranie(k['zdarzenia'])})"
        if k["tempo"] != [100, 100]:
            szczegoly += f", tempo {zakres_tekst(k['tempo'], '%')}"
        if k["losowosc"]:
            szczegoly += f", losowość ±{liczba_pl(k['losowosc'])}%"
        czas = f"{liczba_pl(k['dlugosc'], 2)} s"
    if k.get("opis"):
        szczegoly = f"{k['opis']}  —  {szczegoly}" if szczegoly else k["opis"]
    return nazwa_typu, szczegoly, czas


def uzywa_pada(kroki) -> bool:
    for k in kroki:
        if k["typ"] in ("pad", "galka"):
            return True
        if k["typ"] == "nagranie" and any(z[0] == "p" for z in k["zdarzenia"]):
            return True
    return False


# --------------------------------------------------------------------------
# Całe makro
# --------------------------------------------------------------------------
class Makro:
    def __init__(self):
        self.kroki: list[dict] = []
        self.powtorzenia = 1          # 0 = bez końca
        self.przerwa = [0.0, 0.0]     # przerwa między powtórzeniami (s)
        self.opoznienie = 3.0         # opóźnienie startu po kliknięciu "Odtwórz" (s)

    def kopia(self) -> "Makro":
        return copy.deepcopy(self)

    def sredni_czas(self) -> float:
        return sum(sredni_czas_kroku(k) for k in self.kroki)

    def do_slownika(self) -> dict:
        return {
            "format": FORMAT,
            "wersja": WERSJA,
            "powtorzenia": self.powtorzenia,
            "przerwa": self.przerwa,
            "opoznienie": self.opoznienie,
            "kroki": self.kroki,
        }

    @classmethod
    def ze_slownika(cls, d: dict) -> "Makro":
        if d.get("format") != FORMAT:
            raise ValueError("To nie jest plik makra.")
        m = cls()
        m.powtorzenia = max(0, int(d.get("powtorzenia", 1)))
        m.przerwa = _zakres(d.get("przerwa", [0, 0]), (0.0, 0.0))
        m.opoznienie = max(0.0, float(d.get("opoznienie", 3.0)))
        m.kroki = [normalizuj_krok(k) for k in d.get("kroki", [])]
        return m

    def zapisz(self, sciezka: str):
        with open(sciezka, "w", encoding="utf-8") as f:
            # Kroki zapisujemy po jednym w linii – plik jest czytelny, a nagrania nie
            # rozdmuchują go na tysiące linii.
            d = self.do_slownika()
            kroki = d.pop("kroki")
            tekst = json.dumps(d, ensure_ascii=False, indent=1)[:-2]
            linie = ",\n  ".join(json.dumps(k, ensure_ascii=False, separators=(",", ":")) for k in kroki)
            f.write(tekst + ',\n "kroki": [\n  ' + linie + "\n ]\n}\n")

    @classmethod
    def wczytaj(cls, sciezka: str) -> "Makro":
        with open(sciezka, encoding="utf-8") as f:
            return cls.ze_slownika(json.load(f))
