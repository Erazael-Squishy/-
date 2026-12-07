"""Skleja cały program w jeden plik: dist/Makro.pyw.

Jeden plik trudniej "zgubić" niż folder: działa nawet wtedy, gdy ktoś uruchomi go
prosto z archiwum ZIP albo skopiuje tylko sam plik.

Uruchom:  python narzedzia/zbuduj_jeden_plik.py
"""

import os
import sys

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULY = ["__init__", "model", "silnik", "wyglad", "atrapa", "windows", "gui"]

SZABLON = '''"""Makro – nagrywanie i powtarzanie klawiatury, myszy i kontrolera (Windows).

Cały program w jednym pliku – uruchom dwuklikiem (potrzebny Python 3.9+ z python.org).
Plik wygenerowany skryptem narzedzia/zbuduj_jeden_plik.py z folderu makro/.
"""

import importlib.abc
import importlib.util
import linecache
import os
import sys
import traceback

KATALOG = os.path.dirname(os.path.abspath(__file__))
# moduły dołączane przez instalator (vgamepad – wirtualny pad); pip-owe wersje mają pierwszeństwo
sys.path.append(os.path.join(KATALOG, "biblioteki"))

ZRODLA = {}
@@ZRODLA@@


class _Ladowacz(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Importuje moduły pakietu `makro` z tekstów zapisanych powyżej."""

    def find_spec(self, nazwa, sciezka=None, cel=None):
        if nazwa in ZRODLA:
            return importlib.util.spec_from_loader(nazwa, self, is_package=(nazwa == "makro"))
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, modul):
        nazwa = modul.__name__
        if nazwa == "makro":
            plik = os.path.join(KATALOG, "makro", "__init__.py")
        else:
            plik = os.path.join(KATALOG, *nazwa.split(".")) + ".py"
        modul.__file__ = plik
        zrodlo = ZRODLA[nazwa]
        linecache.cache[plik] = (len(zrodlo), None, zrodlo.splitlines(True), plik)
        exec(compile(zrodlo, plik, "exec"), modul.__dict__)


sys.meta_path.insert(0, _Ladowacz())

try:
    from makro.gui import main
    main()
except Exception:
    blad = traceback.format_exc()
    try:
        with open(os.path.join(KATALOG, "makro_blad.txt"), "w", encoding="utf-8") as f:
            f.write(blad)
    except OSError:
        pass
    try:
        import tkinter
        from tkinter import messagebox
        okno = tkinter.Tk()
        okno.withdraw()
        messagebox.showerror("Makro – błąd", blad)
    except Exception:
        print(blad)
    sys.exit(1)
'''


def zbuduj(wyjscie: str) -> str:
    linie = []
    for m in MODULY:
        with open(os.path.join(KORZEN, "makro", m + ".py"), encoding="utf-8") as f:
            zrodlo = f.read()
        nazwa = "makro" if m == "__init__" else "makro." + m
        linie.append(f"ZRODLA[{nazwa!r}] = {zrodlo!r}")
    tekst = SZABLON.replace("@@ZRODLA@@", "\n".join(linie))
    compile(tekst, wyjscie, "exec")   # sprawdzenie składni przed zapisem
    os.makedirs(os.path.dirname(wyjscie), exist_ok=True)
    with open(wyjscie, "w", encoding="utf-8", newline="\n") as f:
        f.write(tekst)
    return wyjscie


if __name__ == "__main__":
    cel = sys.argv[1] if len(sys.argv) > 1 else os.path.join(KORZEN, "dist", "Makro.pyw")
    print("Zapisano:", zbuduj(cel))
