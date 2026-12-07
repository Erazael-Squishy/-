"""Makro – uruchom dwuklikiem (Windows, Python 3.9+)."""

import os
import sys
import traceback

KATALOG = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KATALOG)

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
