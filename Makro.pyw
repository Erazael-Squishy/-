"""Makro – uruchom dwuklikiem (Windows, Python 3.9+).

Ta wersja potrzebuje folderu `makro` obok siebie. Wersję w jednym pliku
tworzy skrypt narzedzia/zbuduj_jeden_plik.py.
"""

import os
import sys
import traceback

KATALOG = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KATALOG)


def pokaz_blad(tytul, tekst):
    try:
        import tkinter
        from tkinter import messagebox
        okno = tkinter.Tk()
        okno.withdraw()
        messagebox.showerror(tytul, tekst)
    except Exception:
        print(tekst)


if not os.path.isfile(os.path.join(KATALOG, "makro", "gui.py")):
    pokaz_blad("Makro – brakuje plików",
               "Obok pliku Makro.pyw brakuje folderu „makro” z resztą programu.\n\n"
               "Najczęściej to znaczy, że program został uruchomiony prosto z archiwum ZIP.\n"
               "Kliknij ZIP prawym przyciskiem → „Wyodrębnij wszystkie…”, a potem uruchom "
               "Makro.pyw z rozpakowanego folderu.")
    sys.exit(1)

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
    pokaz_blad("Makro – błąd", blad)
    sys.exit(1)
