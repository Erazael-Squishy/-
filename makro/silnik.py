"""Silnik: odtwarzanie kroków makra i nagrywanie zdarzeń.

Ta część nie zależy od systemu – samo wysyłanie klawiszy / ruchów myszy / stanu
pada robi obiekt "wyjście" (patrz windows.py). Dzięki temu silnik da się
testować na dowolnym komputerze.

Obiekt wyjścia musi mieć metody:
    klawisz(scan, ext, vk, wcisniety)
    mysz_przycisk(nazwa, wcisniety)     # 'lewy', 'prawy', 'srodkowy', 'x1', 'x2'
    mysz_kolko(delta, poziome)          # 120 = jeden "ząbek" w górę
    mysz_ruch(dx, dy)                   # ruch względny (kamera w grach)
    mysz_pozycja(x, y)                  # ustawienie kursora (piksele ekranu)
    pad(stan)                           # (przyciski, LT, RT, LX, LY, PX, PY)

Zdarzenia nagrania (listy, żeby plik był zwięzły), t = sekundy od początku:
    ["k", t, scan, ext, vk, wcisniety]
    ["m", t, przycisk, wcisniety]
    ["w", t, delta, poziome]
    ["r", t, dx, dy]
    ["a", t, x, y]
    ["p", t, przyciski, lt, rt, lx, ly, px, py]
"""

from __future__ import annotations

import random
import threading
import time

from .model import MASKI_PADA, PAD_NEUTRALNY, losuj, nowy_krok

SCAN_TAB = 0x0F
SCAN_ALT = 0x38


class Przerwano(Exception):
    """Odtwarzanie zatrzymane przez użytkownika."""


class Odtwarzacz:
    def __init__(self, wyjscie, zegar=time.perf_counter, spij=time.sleep, rng=None):
        self.wy = wyjscie
        self.zegar = zegar
        self.spij = spij
        self.rng = rng or random.Random()
        self.na_postep = None          # funkcja(**info) wywoływana przy zmianie kroku
        self.pad_wlaczony = True       # False = pomijaj zdarzenia pada (brak sterownika)
        self._stop = threading.Event()
        self._pauza = threading.Event()
        self.klawisze: dict[tuple[int, bool], int] = {}   # wciśnięte klawisze
        self.mysz: set[str] = set()                       # wciśnięte przyciski myszy
        self.pad = list(PAD_NEUTRALNY)

    # ---------------------------------------------------------------- sterowanie
    def zatrzymaj(self):
        self._stop.set()

    def przelacz_pauze(self) -> bool:
        if self._pauza.is_set():
            self._pauza.clear()
            return False
        self._pauza.set()
        return True

    @property
    def wstrzymany(self) -> bool:
        return self._pauza.is_set()

    # ---------------------------------------------------------------- główna pętla
    def odtworz(self, makro) -> bool:
        """Odtwarza makro. Zwraca True, jeśli doszło do końca, False – jeśli przerwano."""
        powt = makro.powtorzenia
        i = 0
        try:
            while powt == 0 or i < powt:
                i += 1
                poczatek = self.zegar()
                for idx, krok in enumerate(makro.kroki):
                    self._sprawdz()
                    self._postep(powtorzenie=i, z=powt, krok=idx)
                    self._wykonaj(krok)
                if powt == 0 or i < powt:
                    p = losuj(makro.przerwa, self.rng)
                    # Zabezpieczenie przed "pustą" pętlą, która zajęłaby 100% procesora.
                    p = max(p, 0.05 - (self.zegar() - poczatek))
                    if p > 0:
                        self._postep(powtorzenie=i, z=powt, krok=None, przerwa=p)
                        self._czekaj(p)
            return True
        except Przerwano:
            return False
        finally:
            self.zwolnij_wszystko()

    def _postep(self, **info):
        if self.na_postep:
            try:
                self.na_postep(**info)
            except Exception:
                pass

    def _sprawdz(self):
        if self._stop.is_set():
            raise Przerwano
        if self._pauza.is_set():
            self._pauzuj()

    # ---------------------------------------------------------------- czekanie
    def _czekaj(self, sekundy: float):
        self._czekaj_do(self.zegar() + sekundy)

    def _czekaj_do(self, cel: float) -> float:
        """Czeka do chwili `cel`. Zwraca cel przesunięty o czas ewentualnej pauzy."""
        while True:
            if self._stop.is_set():
                raise Przerwano
            if self._pauza.is_set():
                cel += self._pauzuj()
                continue
            zostalo = cel - self.zegar()
            if zostalo <= 0:
                return cel
            if zostalo > 0.003:
                self.spij(min(zostalo - 0.0015, 0.02))
            else:
                self.spij(0)

    def _pauzuj(self) -> float:
        """Pauza: puszcza wszystko, czeka na wznowienie i przywraca wciśnięte klawisze."""
        start = self.zegar()
        klawisze, mysz, pad = dict(self.klawisze), set(self.mysz), list(self.pad)
        self.zwolnij_wszystko()
        self._postep(pauza=True)
        while self._pauza.is_set():
            if self._stop.is_set():
                raise Przerwano
            self.spij(0.02)
        for (scan, ext), vk in klawisze.items():
            self._klawisz(scan, ext, vk, True)
        for p in mysz:
            self._mysz(p, True)
        if pad != list(PAD_NEUTRALNY):
            self._pad_ustaw(pad)
        self._postep(pauza=False)
        return self.zegar() - start

    # ---------------------------------------------------------------- wyjście z pamięcią stanu
    def _klawisz(self, scan, ext, vk, wcisniety):
        ext = bool(ext)
        self.wy.klawisz(scan, ext, vk, wcisniety)
        if wcisniety:
            self.klawisze[(scan, ext)] = vk
        else:
            self.klawisze.pop((scan, ext), None)

    def _mysz(self, przycisk, wcisniety):
        self.wy.mysz_przycisk(przycisk, wcisniety)
        if wcisniety:
            self.mysz.add(przycisk)
        else:
            self.mysz.discard(przycisk)

    def _pad_ustaw(self, stan):
        stan = [int(v) for v in stan]
        if self.pad_wlaczony:
            self.wy.pad(tuple(stan))
        self.pad = stan

    def _pad_przycisk(self, nazwa, wcisniety):
        stan = list(self.pad)
        if nazwa == "LT":
            stan[1] = 255 if wcisniety else 0
        elif nazwa == "RT":
            stan[2] = 255 if wcisniety else 0
        else:
            maska = MASKI_PADA[nazwa]
            stan[0] = (stan[0] | maska) if wcisniety else (stan[0] & ~maska)
        self._pad_ustaw(stan)

    def _galka(self, ktora, x, y):
        stan = list(self.pad)
        i = 3 if ktora == "lewa" else 5
        stan[i] = round(x / 100 * 32767)
        stan[i + 1] = round(y / 100 * 32767)
        self._pad_ustaw(stan)

    def zwolnij_wszystko(self):
        """Puszcza wszystkie wciśnięte klawisze i przyciski, centruje pad."""
        for (scan, ext), vk in list(self.klawisze.items()):
            try:
                self.wy.klawisz(scan, ext, vk, False)
            except Exception:
                pass
        self.klawisze.clear()
        for p in list(self.mysz):
            try:
                self.wy.mysz_przycisk(p, False)
            except Exception:
                pass
        self.mysz.clear()
        if self.pad != list(PAD_NEUTRALNY):
            try:
                if self.pad_wlaczony:
                    self.wy.pad(PAD_NEUTRALNY)
            except Exception:
                pass
            self.pad = list(PAD_NEUTRALNY)

    # ---------------------------------------------------------------- kroki
    def _wykonaj(self, krok):
        typ = krok["typ"]
        if typ == "klawisz":
            k = krok["klawisz"]
            self._naciskanie(krok,
                             lambda: self._klawisz(k["scan"], k["ext"], k["vk"], True),
                             lambda: self._klawisz(k["scan"], k["ext"], k["vk"], False))
        elif typ == "mysz":
            p = krok["przycisk"]
            if p.startswith("kolko"):
                delta = 120 if p == "kolko_gora" else -120
                for r in range(krok["ile"]):
                    if r:
                        self._czekaj(losuj(krok["odstep"], self.rng))
                    self.wy.mysz_kolko(delta, False)
            else:
                self._naciskanie(krok, lambda: self._mysz(p, True), lambda: self._mysz(p, False))
        elif typ == "pad":
            p = krok["przycisk"]
            self._naciskanie(krok, lambda: self._pad_przycisk(p, True),
                             lambda: self._pad_przycisk(p, False))
        elif typ == "galka":
            g = krok["galka"]
            if krok["akcja"] == "pusc":
                self._galka(g, 0, 0)
            else:
                self._galka(g, krok["x"], krok["y"])
                if krok["akcja"] == "nacisnij":
                    self._czekaj(losuj(krok["czas"], self.rng))
                    self._galka(g, 0, 0)
        elif typ == "ruch_myszy":
            self._ruch_myszy(krok["dx"], krok["dy"], losuj(krok["czas"], self.rng))
        elif typ == "czekaj":
            self._czekaj(losuj(krok["czas"], self.rng))
        elif typ == "nagranie":
            self._nagranie(krok)

    def _naciskanie(self, krok, wcisnij, pusc):
        akcja = krok["akcja"]
        if akcja == "wcisnij":
            wcisnij()
            return
        if akcja == "pusc":
            pusc()
            return
        for r in range(krok["ile"]):
            if r:
                self._czekaj(losuj(krok["odstep"], self.rng))
            wcisnij()
            self._czekaj(losuj(krok["czas"], self.rng))
            pusc()

    def _ruch_myszy(self, dx, dy, czas):
        if czas <= 0.0:
            self.wy.mysz_ruch(dx, dy)
            return
        n = max(1, int(czas / 0.01))   # mały ruch co ~10 ms – płynny obrót kamery
        co_ile = czas / n
        cel = self.zegar()
        wx = wy = 0
        for i in range(1, n + 1):
            cel = self._czekaj_do(cel + co_ile)
            tx, ty = round(dx * i / n), round(dy * i / n)
            if tx != wx or ty != wy:
                self.wy.mysz_ruch(tx - wx, ty - wy)
                wx, wy = tx, ty

    def _nagranie(self, krok):
        tempo = losuj(krok["tempo"], self.rng) / 100.0
        j = krok["losowosc"] / 100.0
        cel = self.zegar()
        poprz = 0.0
        for z in krok["zdarzenia"]:
            odstep = (z[1] - poprz) / tempo
            if j and odstep > 0:
                odstep *= 1 + self.rng.uniform(-j, j)
            poprz = z[1]
            cel = self._czekaj_do(cel + odstep)
            self._zdarzenie(z)
        reszta = (krok["dlugosc"] - poprz) / tempo
        if reszta > 0:
            if j:
                reszta *= 1 + self.rng.uniform(-j, j)
            self._czekaj_do(cel + reszta)

    def _zdarzenie(self, z):
        r = z[0]
        if r == "k":
            self._klawisz(z[2], bool(z[3]), z[4], bool(z[5]))
        elif r == "m":
            self._mysz(z[2], bool(z[3]))
        elif r == "w":
            self.wy.mysz_kolko(z[2], bool(z[3]))
        elif r == "r":
            self.wy.mysz_ruch(z[2], z[3])
        elif r == "a":
            self.wy.mysz_pozycja(z[2], z[3])
        elif r == "p":
            self._pad_ustaw(z[2:9])


class Rejestrator:
    """Zbiera zdarzenia wejścia w trakcie nagrywania (wywoływany z wątków nasłuchu)."""

    SCALANIE = 0.008   # ruchy myszy bliżej niż 8 ms łączymy w jedno zdarzenie

    def __init__(self, zegar=time.perf_counter):
        self.zegar = zegar
        self._lock = threading.Lock()
        self.aktywny = False
        self.zdarzenia: list[list] = []

    def start(self):
        with self._lock:
            self.t0 = self.zegar()
            self.zdarzenia = []
            self.klawisze: dict[tuple[int, bool], int] = {}
            self.mysz: set[str] = set()
            self.pad = PAD_NEUTRALNY
            self.pominiete: set[tuple[int, bool]] = set()
            self.aktywny = True

    def liczba(self) -> int:
        return len(self.zdarzenia)

    def dodaj(self, z):
        """z – zdarzenie bez czasu, np. ("k", scan, ext, vk, wcisniety)."""
        with self._lock:
            if not self.aktywny:
                return
            t = round(self.zegar() - self.t0, 4)
            r = z[0]
            zd = self.zdarzenia
            if r == "k":
                _, scan, ext, vk, wcisniety = z
                klucz = (scan, bool(ext))
                if wcisniety:
                    if klucz in self.klawisze or klucz in self.pominiete:
                        return  # autopowtarzanie trzymanego klawisza
                    if scan == SCAN_TAB and any(s == SCAN_ALT for s, _ in self.klawisze):
                        self._usun_alt_tab()
                        self.pominiete.add(klucz)
                        return
                    self.klawisze[klucz] = vk
                else:
                    if klucz in self.pominiete:
                        self.pominiete.discard(klucz)
                        return
                    if klucz not in self.klawisze:
                        return  # klawisz był wciśnięty jeszcze przed nagrywaniem
                    del self.klawisze[klucz]
                zd.append(["k", t, scan, int(bool(ext)), vk, int(wcisniety)])
            elif r == "m":
                _, przycisk, wcisniety = z
                if wcisniety:
                    if przycisk in self.mysz:
                        return
                    self.mysz.add(przycisk)
                else:
                    if przycisk not in self.mysz:
                        return
                    self.mysz.discard(przycisk)
                zd.append(["m", t, przycisk, int(wcisniety)])
            elif r == "w":
                zd.append(["w", t, int(z[1]), int(bool(z[2]))])
            elif r == "r":
                _, dx, dy = z
                if dx == 0 and dy == 0:
                    return
                if zd and zd[-1][0] == "r" and t - zd[-1][1] < self.SCALANIE:
                    zd[-1][2] += dx
                    zd[-1][3] += dy
                else:
                    zd.append(["r", t, dx, dy])
            elif r == "a":
                _, x, y = z
                if zd and zd[-1][0] == "a" and t - zd[-1][1] < self.SCALANIE:
                    zd[-1][2], zd[-1][3] = x, y
                else:
                    zd.append(["a", t, x, y])
            elif r == "p":
                stan = tuple(int(v) for v in z[1:8])
                if stan == self.pad:
                    return
                self.pad = stan
                zd.append(["p", t, *stan])

    def _usun_alt_tab(self):
        """Alt+Tab (przełączanie okien) nie powinien trafić do nagrania."""
        for klucz in [k for k in self.klawisze if k[0] == SCAN_ALT]:
            del self.klawisze[klucz]
            self.pominiete.add(klucz)
            for i in range(len(self.zdarzenia) - 1, -1, -1):
                z = self.zdarzenia[i]
                if z[0] == "k" and z[2] == klucz[0] and bool(z[3]) == klucz[1] and z[5]:
                    del self.zdarzenia[i]
                    break

    def stop(self, przytnij_koniec=False) -> dict:
        """Kończy nagrywanie i zwraca gotowy krok typu "nagranie".

        przytnij_koniec=True – nagranie kończy się zaraz po ostatnim zdarzeniu
        (gdy zatrzymano je przyciskiem w oknie programu, a nie skrótem z gry).
        """
        with self._lock:
            self.aktywny = False
            koniec = round(self.zegar() - self.t0, 4)
            zd = self.zdarzenia
            if przytnij_koniec and zd:
                koniec = round(zd[-1][1] + 0.05, 4)
            for (scan, ext), vk in self.klawisze.items():
                zd.append(["k", koniec, scan, int(ext), vk, 0])
            for p in sorted(self.mysz):
                zd.append(["m", koniec, p, 0])
            if self.pad != PAD_NEUTRALNY:
                zd.append(["p", koniec, *PAD_NEUTRALNY])
            self.klawisze, self.mysz, self.pad = {}, set(), PAD_NEUTRALNY
        krok = nowy_krok("nagranie")
        if zd:
            # Cisza na początku jest zbędna – nagranie zaczyna się od pierwszej akcji.
            t0 = zd[0][1]
            for z in zd:
                z[1] = round(z[1] - t0, 4)
            krok["dlugosc"] = round(max(koniec - t0, zd[-1][1]), 4)
        krok["zdarzenia"] = zd
        return krok
