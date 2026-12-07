"""Buduje instalator dla Windows: dist/Makro_instalator.exe.

Potrzebne:
- NSIS 3 z programem makensis (Windows: https://nsis.sourceforge.io, Linux: apt install nsis),
- internet przy pierwszym budowaniu: pobiera vgamepad 0.2.0 z PyPI (suma SHA-256 jest sprawdzana).

Uruchom:  python narzedzia/zbuduj_instalator.py
"""

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KORZEN, "narzedzia"))
import zbuduj_jeden_plik  # noqa: E402

DIST = os.path.join(KORZEN, "dist")
ROBOCZY = os.path.join(DIST, "instalator")
PLIKI = os.path.join(ROBOCZY, "pliki")

VGAMEPAD = "vgamepad-0.2.0"
VGAMEPAD_URL = f"https://files.pythonhosted.org/packages/source/v/vgamepad/{VGAMEPAD}.tar.gz"
VGAMEPAD_SHA256 = "6ac247e6441e194a0277b46f6f9abc02d7995de5ed8dc495b67eddd214364a88"

# Z paczki vgamepad bierzemy tylko część dla Windows (ścieżki względem katalogu paczki).
VGAMEPAD_PLIKI = {
    "vgamepad/__init__.py": "biblioteki/vgamepad/__init__.py",
    "vgamepad/api.py": "biblioteki/vgamepad/api.py",
    "vgamepad/win/__init__.py": "biblioteki/vgamepad/win/__init__.py",
    "vgamepad/win/virtual_gamepad.py": "biblioteki/vgamepad/win/virtual_gamepad.py",
    "vgamepad/win/vigem_client.py": "biblioteki/vgamepad/win/vigem_client.py",
    "vgamepad/win/vigem/client/x64/ViGEmClient.dll": "biblioteki/vgamepad/win/vigem/client/x64/ViGEmClient.dll",
    "vgamepad/win/vigem/client/x86/ViGEmClient.dll": "biblioteki/vgamepad/win/vigem/client/x86/ViGEmClient.dll",
    "LICENSE": "biblioteki/vgamepad/LICENSE.txt",
    "vgamepad/win/vigem/install/x64/ViGEmBusSetup_x64.msi": "sterownik/ViGEmBusSetup_x64.msi",
    "vgamepad/win/vigem/install/x86/ViGEmBusSetup_x86.msi": "sterownik/ViGEmBusSetup_x86.msi",
}


def wersja() -> str:
    with open(os.path.join(KORZEN, "makro", "__init__.py"), encoding="utf-8") as f:
        return re.search(r'__version__\s*=\s*"([\d.]+)"', f.read()).group(1)


def pobierz_vgamepad() -> str:
    cel = os.path.join(DIST, "pobrane", VGAMEPAD + ".tar.gz")
    if not os.path.isfile(cel):
        os.makedirs(os.path.dirname(cel), exist_ok=True)
        print("Pobieram", VGAMEPAD_URL)
        with urllib.request.urlopen(VGAMEPAD_URL, timeout=60) as r, open(cel + ".tmp", "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(cel + ".tmp", cel)
    with open(cel, "rb") as f:
        suma = hashlib.sha256(f.read()).hexdigest()
    if suma != VGAMEPAD_SHA256:
        os.remove(cel)
        raise SystemExit(f"Zła suma SHA-256 pobranego {VGAMEPAD}: {suma}")
    return cel


def rozpakuj_vgamepad(archiwum: str):
    with tarfile.open(archiwum) as tar:
        for nazwa, cel in VGAMEPAD_PLIKI.items():
            dane = tar.extractfile(f"{VGAMEPAD}/{nazwa}").read()
            sciezka = os.path.join(PLIKI, *cel.split("/"))
            os.makedirs(os.path.dirname(sciezka), exist_ok=True)
            with open(sciezka, "wb") as f:
                f.write(dane)


def kopiuj(zrodlo: str, cel: str):
    sciezka = os.path.join(PLIKI, *cel.split("/"))
    os.makedirs(os.path.dirname(sciezka), exist_ok=True)
    shutil.copyfile(os.path.join(KORZEN, *zrodlo.split("/")), sciezka)


def makensis() -> str:
    for kandydat in (shutil.which("makensis"),
                     r"C:\Program Files (x86)\NSIS\makensis.exe",
                     r"C:\Program Files\NSIS\makensis.exe"):
        if kandydat and os.path.isfile(kandydat):
            return kandydat
    raise SystemExit("Nie znaleziono makensis. Zainstaluj NSIS 3: https://nsis.sourceforge.io")


def main():
    shutil.rmtree(ROBOCZY, ignore_errors=True)
    os.makedirs(PLIKI)

    zbuduj_jeden_plik.zbuduj(os.path.join(PLIKI, "Makro.pyw"))
    kopiuj("README.md", "README.md")
    kopiuj("uruchom_z_konsola.bat", "uruchom_z_konsola.bat")
    for nazwa in sorted(os.listdir(os.path.join(KORZEN, "przyklady"))):
        if nazwa.endswith(".json"):
            kopiuj(f"przyklady/{nazwa}", f"przyklady/{nazwa}")
    rozpakuj_vgamepad(pobierz_vgamepad())

    wyjscie = os.path.join(DIST, "Makro_instalator.exe")
    polecenie = [makensis(), "-INPUTCHARSET", "UTF8", "-WX", "-V2",
                 f"-DWERSJA={wersja()}", f"-DPLIKI={PLIKI}", f"-DWYJSCIE={wyjscie}",
                 os.path.join(KORZEN, "instalator", "makro.nsi")]
    subprocess.run(polecenie, check=True)
    print("Gotowe:", wyjscie)


if __name__ == "__main__":
    main()
