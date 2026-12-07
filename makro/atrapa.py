"""Zastępcza warstwa systemowa dla innych systemów niż Windows.

Pozwala uruchomić okno programu (np. żeby obejrzeć i edytować makra), ale nic
naprawdę nie naciska i niczego nie nagrywa.
"""

import os


class WyjscieAtrapa:
    def __init__(self):
        self.zablokowane = False
        self.log = []
        self._pisz = bool(os.environ.get("MAKRO_DEBUG"))

    def _zapisz(self, *z):
        self.log.append(z)
        del self.log[:-1000]
        if self._pisz:
            print("[atrapa]", *z)

    def klawisz(self, scan, ext, vk, wcisniety):
        self._zapisz("klawisz", scan, ext, wcisniety)

    def mysz_przycisk(self, przycisk, wcisniety):
        self._zapisz("mysz", przycisk, wcisniety)

    def mysz_kolko(self, delta, poziome=False):
        self._zapisz("kolko", delta, poziome)

    def mysz_ruch(self, dx, dy):
        self._zapisz("ruch", dx, dy)

    def mysz_pozycja(self, x, y):
        self._zapisz("pozycja", x, y)

    def pad_przygotuj(self):
        return True, "", False

    def pad(self, stan):
        self._zapisz("pad", tuple(stan))


class SystemAtrapa:
    nazwa = "tryb podglądu"
    dziala = False

    def __init__(self):
        self.wyjscie = WyjscieAtrapa()

    def start(self, na_zdarzenie, skroty=()):
        pass

    def nagrywanie_start(self, na_zdarzenie, przyciski_myszy, ruch, pad):
        pass

    def nagrywanie_stop(self):
        pass

    def zamknij(self):
        pass

    def wlasne_okno_aktywne(self):
        return False

    def pady(self):
        return []

    def dzwiek(self, rodzaj):
        pass

    def ciemny_pasek(self, okno, ciemny):
        pass

    def jestem_administratorem(self):
        return False

    def okno_administratora(self):
        return None

    def uruchom_jako_administrator(self):
        return False
