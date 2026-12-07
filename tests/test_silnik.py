"""Testy silnika (działają na każdym systemie – bez prawdziwego wysyłania klawiszy).

Uruchom:  python -m pytest tests
"""

import os
import random
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from makro.model import (Makro, PAD_NEUTRALNY, klawisz, normalizuj_krok, nowy_krok,  # noqa: E402
                         opisz_krok, sredni_czas_kroku)
from makro.silnik import Odtwarzacz, Rejestrator  # noqa: E402


class Zegar:
    """Udawany zegar: spanie przesuwa czas zamiast naprawdę czekać."""

    def __init__(self):
        self.t = 100.0
        self.na_spanie = None

    def __call__(self):
        return self.t

    def spij(self, s):
        self.t += max(s, 0.0005)
        if self.na_spanie:
            self.na_spanie(self.t)


class Wyjscie:
    def __init__(self, zegar):
        self.zegar = zegar
        self.log = []

    def klawisz(self, scan, ext, vk, w):
        self.log.append((round(self.zegar(), 4), "k", scan, ext, w))

    def mysz_przycisk(self, p, w):
        self.log.append((round(self.zegar(), 4), "m", p, w))

    def mysz_kolko(self, d, h):
        self.log.append((round(self.zegar(), 4), "w", d))

    def mysz_ruch(self, dx, dy):
        self.log.append((round(self.zegar(), 4), "r", dx, dy))

    def mysz_pozycja(self, x, y):
        self.log.append((round(self.zegar(), 4), "a", x, y))

    def pad(self, stan):
        self.log.append((round(self.zegar(), 4), "p", tuple(stan)))


def odtwarzacz(seed=1):
    z = Zegar()
    wy = Wyjscie(z)
    o = Odtwarzacz(wy, zegar=z, spij=z.spij, rng=random.Random(seed))
    return o, wy, z


def makro(*kroki, powtorzenia=1, przerwa=(0, 0)):
    m = Makro()
    m.kroki = [normalizuj_krok(k) for k in kroki]
    m.powtorzenia = powtorzenia
    m.przerwa = list(przerwa)
    return m


def krok(typ, **pola):
    k = nowy_krok(typ)
    k.update(pola)
    return k


def test_nacisniecie_klawisza_ze_stalym_czasem():
    o, wy, z = odtwarzacz()
    k = krok("klawisz", klawisz=klawisz("W"), czas=[1.5, 1.5])
    assert o.odtworz(makro(k)) is True
    (t1, _, scan, ext, w1), (t2, *_rest, w2) = wy.log
    assert scan == 0x11 and ext is False and w1 is True and w2 is False
    assert abs((t2 - t1) - 1.5) < 0.003


def test_losowy_czas_w_zakresie_i_wiele_nacisniec():
    o, wy, z = odtwarzacz(seed=7)
    k = krok("klawisz", klawisz=klawisz("E"), czas=[0.1, 0.3], ile=20, odstep=[0.5, 1.0])
    o.odtworz(makro(k))
    assert len(wy.log) == 40
    trzymania = [wy.log[i + 1][0] - wy.log[i][0] for i in range(0, 40, 2)]
    odstepy = [wy.log[i + 1][0] - wy.log[i][0] for i in range(1, 39, 2)]
    assert all(0.099 <= t <= 0.303 for t in trzymania)
    assert all(0.499 <= t <= 1.003 for t in odstepy)
    assert max(trzymania) - min(trzymania) > 0.05, "czasy powinny być losowe"


def test_powtorzenia_i_przerwa():
    o, wy, z = odtwarzacz()
    m = makro(krok("mysz", przycisk="lewy", czas=[0.1, 0.1]), powtorzenia=3, przerwa=(2, 2))
    o.odtworz(m)
    wcisniecia = [t for t, r, p, w in wy.log if w]
    assert len(wcisniecia) == 3
    assert abs((wcisniecia[1] - wcisniecia[0]) - 2.1) < 0.005


def test_przycisk_pada_i_spust():
    o, wy, z = odtwarzacz()
    o.odtworz(makro(krok("pad", przycisk="A"), krok("pad", przycisk="RT")))
    stany = [s for *_x, s in wy.log]
    assert stany == [(0x1000, 0, 0, 0, 0, 0, 0), PAD_NEUTRALNY,
                     (0, 0, 255, 0, 0, 0, 0), PAD_NEUTRALNY]


def test_galka_wychylona_na_czas():
    o, wy, z = odtwarzacz()
    o.odtworz(makro(krok("galka", galka="lewa", x=0, y=100, czas=[2, 2])))
    (t1, _, s1), (t2, _, s2) = wy.log
    assert s1 == (0, 0, 0, 0, 32767, 0, 0)
    assert s2 == PAD_NEUTRALNY
    assert abs(t2 - t1 - 2) < 0.003


def test_wcisnij_bez_puszczenia_jest_puszczany_na_koncu():
    o, wy, z = odtwarzacz()
    o.odtworz(makro(krok("klawisz", klawisz=klawisz("W"), akcja="wcisnij"),
                    krok("czekaj", czas=[1, 1])))
    assert [w for *_x, w in wy.log] == [True, False]
    assert o.klawisze == {}


def test_ruch_myszy_rozlozony_w_czasie_sumuje_sie():
    o, wy, z = odtwarzacz()
    o.odtworz(makro(krok("ruch_myszy", dx=301, dy=-77, czas=[0.5, 0.5])))
    assert sum(e[2] for e in wy.log) == 301
    assert sum(e[3] for e in wy.log) == -77
    assert len(wy.log) > 10


def test_nagranie_zachowuje_odstepy_i_tempo():
    zd = [["k", 0.0, 0x11, 0, 0x57, 1], ["k", 1.0, 0x11, 0, 0x57, 0], ["m", 1.5, "lewy", 1],
          ["m", 1.6, "lewy", 0]]
    k = krok("nagranie", zdarzenia=zd, dlugosc=3.0)
    o, wy, z = odtwarzacz()
    start = z()
    o.odtworz(makro(k))
    czasy = [round(e[0] - start, 2) for e in wy.log]
    assert czasy == [0.0, 1.0, 1.5, 1.6]
    assert z() - start >= 3.0

    k2 = krok("nagranie", zdarzenia=zd, dlugosc=3.0, tempo=[200, 200])
    o, wy, z = odtwarzacz()
    start = z()
    o.odtworz(makro(k2))
    assert [round(e[0] - start, 2) for e in wy.log] == [0.0, 0.5, 0.75, 0.8]


def test_nagranie_z_losowoscia_nie_zmienia_kolejnosci():
    zd = [["k", i * 0.01, 0x11, 0, 0x57, i % 2 == 0] for i in range(200)]
    k = krok("nagranie", zdarzenia=zd, dlugosc=2.0, losowosc=50)
    o, wy, z = odtwarzacz(seed=3)
    o.odtworz(makro(k))
    assert [e[4] for e in wy.log] == [bool(z[5]) for z in zd]
    czasy = [e[0] for e in wy.log]
    assert czasy == sorted(czasy)


def test_zatrzymanie_puszcza_wcisniete_klawisze():
    o, wy, z = odtwarzacz()
    z.na_spanie = lambda t: o.zatrzymaj() if t > 100.5 else None
    m = makro(krok("klawisz", klawisz=klawisz("W"), czas=[10, 10]),
              krok("pad", przycisk="B", czas=[10, 10]), powtorzenia=0)
    assert o.odtworz(m) is False
    assert wy.log[0][4] is True and wy.log[-1][4] is False
    assert o.klawisze == {}


def test_pauza_puszcza_i_przywraca_klawisze():
    o, wy, z = odtwarzacz()
    stan = {"etap": 0}

    def na_spanie(t):
        if stan["etap"] == 0 and t > 100.5:
            o.przelacz_pauze()
            stan["etap"] = 1
        elif stan["etap"] == 1 and t > 105:
            o.przelacz_pauze()
            stan["etap"] = 2

    z.na_spanie = na_spanie
    o.odtworz(makro(krok("klawisz", klawisz=klawisz("W"), czas=[1, 1])))
    w = [(round(t, 1), x) for t, _r, _s, _e, x in wy.log]
    # wciśnięcie, puszczenie na pauzę, ponowne wciśnięcie po wznowieniu, puszczenie na końcu
    assert [x for _, x in w] == [True, False, True, False]
    assert w[1][0] == 100.5
    # po pauzie klawisz trzymany jest jeszcze przez pozostałe ~0.5 s
    assert 0.45 < w[3][0] - w[2][0] < 0.56


def test_rejestrator_autopowtarzanie_i_klawisze_sprzed_nagrania():
    z = Zegar()
    r = Rejestrator(zegar=z)
    r.start()
    r.dodaj(("k", 0x1E, False, 0x41, False))       # puszczenie klawisza sprzed nagrania
    z.t += 1
    r.dodaj(("k", 0x11, False, 0x57, True))
    z.t += 0.03
    r.dodaj(("k", 0x11, False, 0x57, True))        # autopowtarzanie
    z.t += 0.5
    r.dodaj(("k", 0x11, False, 0x57, False))
    z.t += 0.2
    r.dodaj(("k", 0x20, False, 0x44, True))        # D trzymane do końca
    z.t += 2
    k = r.stop()
    assert [(e[1], e[2], e[5]) for e in k["zdarzenia"]] == [
        (0.0, 0x11, 1), (0.53, 0x11, 0), (0.73, 0x20, 1), (2.73, 0x20, 0)]
    assert k["dlugosc"] == 2.73


def test_rejestrator_pomija_alt_tab_i_laczy_ruchy():
    z = Zegar()
    r = Rejestrator(zegar=z)
    r.start()
    r.dodaj(("k", 0x11, False, 0x57, True))
    z.t += 0.1
    r.dodaj(("k", 0x38, False, 0xA4, True))
    r.dodaj(("k", 0x0F, False, 0x09, True))
    r.dodaj(("k", 0x0F, False, 0x09, False))
    r.dodaj(("k", 0x38, False, 0xA4, False))
    for _ in range(10):
        z.t += 0.001
        r.dodaj(("r", 3, -1))
    r.dodaj(("p", 0x1000, 0, 0, 0, 0, 0, 0))
    r.dodaj(("p", 0x1000, 0, 0, 0, 0, 0, 0))       # bez zmian – pomijane
    k = r.stop(przytnij_koniec=True)
    rodzaje = [e[0] for e in k["zdarzenia"]]
    assert rodzaje == ["k", "r", "r", "p", "k", "p"]
    ruch = [e for e in k["zdarzenia"] if e[0] == "r"]
    assert sum(e[2] for e in ruch) == 30 and sum(e[3] for e in ruch) == -10
    # klawisz W i pad zostały automatycznie puszczone na końcu
    assert k["zdarzenia"][-2][5] == 0 and k["zdarzenia"][-1][2:] == list(PAD_NEUTRALNY)


def test_rejestrator_wielowatkowy():
    r = Rejestrator()
    r.start()

    def pisz(n):
        for i in range(500):
            r.dodaj(("w", 120, False))

    w = [threading.Thread(target=pisz, args=(i,)) for i in range(4)]
    for x in w:
        x.start()
    for x in w:
        x.join()
    assert len(r.stop()["zdarzenia"]) == 2000


def test_zapis_i_odczyt(tmp_path):
    m = makro(krok("klawisz", klawisz=klawisz("Spacja"), czas=[0.1, 0.4], ile=3),
              krok("czekaj", czas=[2, 5]),
              krok("nagranie", zdarzenia=[["k", 0.0, 0x11, 0, 0x57, 1], ["k", 0.5, 0x11, 0, 0x57, 0]],
                   dlugosc=1.0, tempo=[90, 110], losowosc=15),
              powtorzenia=0, przerwa=(1, 3))
    p = tmp_path / "test.json"
    m.zapisz(str(p))
    m2 = Makro.wczytaj(str(p))
    assert m2.do_slownika() == m.do_slownika()


def test_normalizacja_zakresow_i_opisy():
    k = normalizuj_krok({"typ": "czekaj", "czas": [5, 2]})
    assert k["czas"] == [2.0, 5.0]
    assert opisz_krok(k) == ("Czekaj", "", "2–5 s")
    k = normalizuj_krok(krok("klawisz", klawisz=klawisz("W"), czas=[0.1, 0.3], ile=3, odstep=[1, 1]))
    assert opisz_krok(k)[1] == "Naciśnij: W  ×3  (odstęp 1 s)"
    assert abs(sredni_czas_kroku(k) - (3 * 0.2 + 2 * 1)) < 1e-9
