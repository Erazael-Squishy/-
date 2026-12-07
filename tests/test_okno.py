"""Testy układu okna: przy każdym dozwolonym rozmiarze nic nie może być ucięte.

Potrzebują tkintera i ekranu (w Linuksie np. Xvfb: `xvfb-run python -m pytest tests`);
bez nich są pomijane.
"""

import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

tk = pytest.importorskip("tkinter")
from tkinter import ttk  # noqa: E402

from makro import gui  # noqa: E402
from makro.atrapa import SystemAtrapa  # noqa: E402

PRZYKLAD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "przyklady", "przyklad_klawiatura_i_mysz.json")


def test_podziel_na_wiersze():
    # wszystko się mieści – jeden wiersz
    assert gui.podziel_na_wiersze([100, 50, 30], [0, 10, 10], 200) == [[0, 1, 2]]
    # 200 px to dokładnie na styk; o piksel mniej i ostatni element przechodzi niżej
    assert gui.podziel_na_wiersze([100, 50, 30], [0, 10, 10], 199) == [[0, 1], [2]]
    # odstęp nie liczy się na początku wiersza
    assert gui.podziel_na_wiersze([100, 100, 100], [50, 50, 50], 100) == [[0], [1], [2]]
    # element szerszy niż miejsce i tak dostaje własny wiersz
    assert gui.podziel_na_wiersze([300, 20], [0, 5], 100) == [[0], [1]]
    assert gui.podziel_na_wiersze([], [], 100) == []


@pytest.fixture
def okno(tmp_path, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("brak ekranu dla tkintera")
    monkeypatch.setattr(gui, "PLIK_USTAWIEN", str(tmp_path / "ustawienia.json"))

    class System(SystemAtrapa):
        dziala = True   # jak w Windows: z opcją „Uruchamiaj jako administrator”, bez paska podglądu

    app = gui.Aplikacja(root, System())
    app._otworz_plik(PRZYKLAD, cicho=True)
    yield root, app
    app._zakoncz()


def ustaw_rozmiar(root, szer, wys):
    root.geometry(f"{szer}x{wys}+0+0")
    for _ in range(6):
        root.update()
        time.sleep(0.03)


def uciete(root, app) -> list[str]:
    """Widżety ucięte (węższe/niższe, niż potrzebują) albo wystające poza rodzica lub okno."""
    wyniki = []

    def sprawdz(w):
        if isinstance(w, tk.Toplevel) and w is not root:
            return
        if w is not root and w.winfo_ismapped() and not isinstance(w, ttk.Treeview):
            x, y, sz, wy = w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height()
            kontener = w.winfo_class() in ("TFrame", "TLabelframe", "Frame")
            r = w.nametowidget(w.winfo_parent())
            opis = f"{w.winfo_class()} {w}"
            if not kontener and (sz < w.winfo_reqwidth() - 1 or wy < w.winfo_reqheight() - 1):
                wyniki.append(f"{opis}: {sz}x{wy} < {w.winfo_reqwidth()}x{w.winfo_reqheight()}")
            if (x < r.winfo_rootx() - 1 or y < r.winfo_rooty() - 1
                    or x + sz > r.winfo_rootx() + r.winfo_width() + 1
                    or y + wy > r.winfo_rooty() + r.winfo_height() + 1):
                wyniki.append(f"{opis}: poza rodzicem")
        if not isinstance(w, ttk.Treeview):
            for d in w.winfo_children():
                sprawdz(d)

    sprawdz(root)
    kolumny = sum(int(app.lista.column(k, "width")) for k in app.lista["columns"])
    if kolumny > app.lista.winfo_width():
        wyniki.append(f"kolumny listy ({kolumny} px) szersze niż lista ({app.lista.winfo_width()} px)")
    return wyniki


@pytest.mark.parametrize("motyw", ["ciemny", "jasny"])
def test_nic_nie_jest_uciete(okno, motyw):
    root, app = okno
    if app.ust["motyw"] != motyw:
        app.przelacz_motyw()
    min_w, min_h = root.wm_minsize()
    s = app._skala
    # nie mniej niż 920×580 (razy skala), chyba że ekran jest mniejszy
    ekran_w, ekran_h = int(root.winfo_screenwidth() * 0.92), int(root.winfo_screenheight() * 0.86)
    assert min(int(920 * s), ekran_w) <= min_w <= ekran_w
    assert min(int(580 * s), ekran_h) <= min_h <= ekran_h

    ustaw_rozmiar(root, min_w, min_h)
    assert (root.winfo_width(), root.winfo_height()) == (min_w, min_h)
    assert uciete(root, app) == []

    ustaw_rozmiar(root, int(1140 * s), int(720 * s))
    assert uciete(root, app) == []
    if root.winfo_width() >= int(1140 * s) and root.winfo_height() >= int(720 * s):
        # szerokie okno: opcje w jednym wierszu, pełne przyciski boczne
        assert len(app.z_nagrywanie._wiersze(app.z_nagrywanie.winfo_width())) == 1
        assert len(app.z_odtwarzanie._wiersze(app.z_odtwarzanie.winfo_width())) == 1
        assert not app._boczne_ciasne

    # i z powrotem do minimum (układ musi się dać zawinąć ponownie)
    ustaw_rozmiar(root, min_w, min_h)
    assert uciete(root, app) == []


def test_zmiana_motywu_przy_waskim_oknie(okno):
    root, app = okno
    ustaw_rozmiar(root, *root.wm_minsize())
    for _ in range(2):
        app.przelacz_motyw()
        ustaw_rozmiar(root, *root.wm_minsize())
        assert uciete(root, app) == []
