"""Rysuje grafiki instalatora: instalator/makro.ico i instalator/powitanie.bmp.

Wzór ikony jest ten sam co w oknie programu (makro/wyglad.py: ikona):
czerwona kropka „nagrywania” w niebieskim pierścieniu na ciemnym kółku.

Potrzebny Pillow:  python -m pip install pillow
Uruchom:           python narzedzia/zbuduj_grafiki.py
"""

import os

from PIL import Image, ImageDraw, ImageFont

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEL = os.path.join(KORZEN, "instalator")

TLO = "#16181d"
PANEL = "#1d2026"
KOLO = "#262a33"
PIERSCIEN = "#5b8def"
KROPKA = "#ec5a5f"
TEKST = "#e7e9ee"
TEKST2 = "#9299a6"


def rysuj_ikone(rozmiar: int) -> Image.Image:
    """Ikona wygładzona: rysowana 8× większa i zmniejszana."""
    s = rozmiar * 8
    j = s / 32   # jednostka: wzór jest zaprojektowany na siatce 32×32
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = s / 2

    def kolo(r, kolor):
        d.ellipse((c - r * j, c - r * j, c + r * j, c + r * j), fill=kolor)

    kolo(16, KOLO)
    kolo(13.5, PIERSCIEN)
    kolo(11.5, KOLO)
    kolo(7.5, KROPKA)
    return img.resize((rozmiar, rozmiar), Image.LANCZOS)


def czcionka(rozmiar: int, gruba: bool = False):
    kandydaci = (["segoeuib.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"] if gruba
                 else ["segoeui.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"])
    katalogi = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
                "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/truetype/liberation"]
    for nazwa in kandydaci:
        for k in katalogi:
            sciezka = os.path.join(k, nazwa)
            if os.path.isfile(sciezka):
                return ImageFont.truetype(sciezka, rozmiar)
    return ImageFont.load_default(rozmiar)


def wysrodkuj(d, y, tekst, font, kolor, szer):
    x0, _, x1, _ = d.textbbox((0, 0), tekst, font=font)
    d.text(((szer - (x1 - x0)) / 2 - x0, y), tekst, font=font, fill=kolor)


def rysuj_powitanie() -> Image.Image:
    """Pasek z lewej strony stron „Witamy” i „Zakończono” (MUI2: 164×314)."""
    szer, wys = 164, 314
    img = Image.new("RGB", (szer, wys), TLO)
    d = ImageDraw.Draw(img)
    # delikatny pionowy gradient TLO → PANEL
    a, b = Image.new("RGB", (1, 1), TLO).getpixel((0, 0)), Image.new("RGB", (1, 1), PANEL).getpixel((0, 0))
    for y in range(wys):
        t = y / (wys - 1)
        d.line([(0, y), (szer, y)], fill=tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)))
    ikona = rysuj_ikone(88)
    img.paste(ikona, ((szer - 88) // 2, 58), ikona)
    wysrodkuj(d, 162, "Makro", czcionka(26, gruba=True), TEKST, szer)
    maly = czcionka(11)
    for i, linia in enumerate(["nagrywanie i powtarzanie", "klawiatury, myszy", "i kontrolera"]):
        wysrodkuj(d, 204 + i * 16, linia, maly, TEKST2, szer)
    d.line([(52, 268), (112, 268)], fill=PIERSCIEN, width=2)
    return img


def main():
    os.makedirs(CEL, exist_ok=True)
    rozmiary = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    duza = rysuj_ikone(256)
    duza.save(os.path.join(CEL, "makro.ico"), format="ICO",
              sizes=[(r, r) for r in rozmiary],
              append_images=[rysuj_ikone(r) for r in rozmiary if r != 256])
    rysuj_powitanie().save(os.path.join(CEL, "powitanie.bmp"), format="BMP")
    print("Zapisano grafiki w", CEL)


if __name__ == "__main__":
    main()
