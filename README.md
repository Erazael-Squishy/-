# Makro – nagrywanie i powtarzanie klawiatury, myszy i kontrolera

Prosty program dla Windows w stylu TinyTask, ale z dodatkami:

- **nagrywa** klawiaturę, przyciski i kółko myszy, ruch myszy (także obracanie kamery w grach)
  oraz **kontroler (pad Xbox)**,
- pozwala **układać makro z pojedynczych kroków**, np. „naciśnij E na 0,1 s”, „trzymaj W”,
  „czekaj 2–3,5 s”, „wychyl lewą gałkę do przodu na 1 s”,
- każdy czas może być **stały albo losowy z przedziału** (od–do), więc ruchy nie są identyczne,
- nagrania można **przyspieszać, zwalniać i „rozmywać”** (losowe odstępy ±%),
- **powtarza makro** podaną liczbę razy albo bez końca, z (losową) przerwą między powtórzeniami,
- działa ze **skrótami z poziomu gry**: F8 nagrywanie, F9 start/stop, F10 pauza.
- ma **ciemny motyw** (domyślnie); przycisk w prawym górnym rogu przełącza na jasny.

![Okno programu z przykładowym makrem](przyklady/okno.png)

## Instalacja

1. Zainstaluj **Python 3.9 lub nowszy** z <https://www.python.org/downloads/>.
   W instalatorze zaznacz **„Add python.exe to PATH”**.
2. Pobierz program i **rozpakuj ZIP** (prawy przycisk → „Wyodrębnij wszystkie…”).
   Nie uruchamiaj go z wnętrza archiwum.
3. *(Opcjonalnie, tylko do odtwarzania kroków kontrolera)* uruchom **`instaluj.bat`**.
   Zainstaluje on moduł `vgamepad` i sterownik ViGEmBus (wirtualny pad Xbox 360).
   Jeśli pojawi się okno instalatora sterownika, zaakceptuj je.

Uruchamianie: **dwuklik na `Makro.pyw`**.
Jeśli okno się nie pojawi, uruchom `uruchom_z_konsola.bat`, który pokaże komunikat błędu.

## Jak używać

### Nagrywanie (jak w TinyTask)

1. Wybierz w ramce „Nagrywanie”, co ma być nagrywane:
   - **klawiatura**, **przyciski i kółko myszy**, **kontroler (pad)**,
   - **ruch myszy**: do wyboru *ruch kamery w grach* albo *pozycja kursora* (na pulpicie).
2. Przejdź do gry i naciśnij **F8**, a potem wykonaj ruchy.
3. Naciśnij **F8** jeszcze raz. Nagranie pojawi się na liście jako jeden krok.

Kliknięcia w oknie samego programu nie są nagrywane. Alt+Tab (przełączanie okien) też nie.

### Kroki ręczne i losowość

Przyciski po prawej dodają pojedyncze kroki:

| Krok | Co robi |
|---|---|
| **Klawisz** | naciśnij klawisz na określony czas, kilka razy, z odstępami; albo tylko wciśnij / tylko puść |
| **Przycisk myszy** | lewy, prawy, środkowy, boczne, przewijanie kółkiem |
| **Przycisk pada** | A/B/X/Y, LB/RB, LT/RT (spusty), Start, Back, L3/R3, krzyżak |
| **Gałka pada** | wychyl lewą lub prawą gałkę w danym kierunku na określony czas |
| **Ruch myszy** | obróć kamerę o podaną liczbę punktów (płynnie, w podanym czasie) |
| **Czekaj** | przerwa |

Przy każdym czasie jest pole **„losowo, do”**. Zaznacz je, a czas będzie za każdym razem losowany
z przedziału, np. *trzymaj W od 1,5 do 2 s*, *czekaj od 2 do 3,5 s*.

**Kombinacje klawiszy** (np. bieg i skok) tworzysz tak: krok „Tylko wciśnij W”, potem kroki,
które mają się dziać w trakcie, a na końcu „Tylko puść W”.

**Dwuklik na kroku** otwiera edycję. W nagraniu możesz ustawić:

- **tempo** (100% = jak nagrano, może też być losowe, np. 95–105%),
- **losowość odstępów** ±% (każda przerwa między zdarzeniami trochę się zmienia).

Nagrania i kroki ręczne można dowolnie mieszać. Nowe nagranie trafia za zaznaczony krok.

### Odtwarzanie

Na dole okna ustaw:

- **Powtórz**: liczba powtórzeń, *0* = bez końca,
- **Przerwa między powtórzeniami**: stała albo losowa,
- **Opóźnienie startu**: ile sekund masz na przełączenie się do gry po kliknięciu „▶ Odtwórz”.

Skróty, które działają także w grze:

| Klawisz | Działanie |
|---|---|
| **F8** | start / koniec nagrywania |
| **F9** | start odtwarzania (od razu); ponownie = **STOP** |
| **F10** | pauza / wznowienie |

Przy zatrzymaniu lub pauzie program **puszcza wszystkie wciśnięte klawisze i przyciski**,
więc postać nie zostanie z „wciśniętym W”. Program wydaje krótkie sygnały dźwiękowe przy
starcie i końcu.

Skróty można zmienić w pliku `%APPDATA%\Makro\ustawienia.json` (tworzy się po pierwszym
uruchomieniu; dozwolone F1–F12).

## Kontroler (pad)

- **Nagrywanie** działa z padami zgodnymi z Xbox (XInput): Xbox 360, Xbox One / Series i wiele innych.
  Pad PlayStation nagrasz przez Steam Input albo DS4Windows (oba pokazują go grze jako pad Xbox).
- **Odtwarzanie** kroków pada tworzy **wirtualny pad Xbox 360**. Wymaga to jednorazowego
  uruchomienia `instaluj.bat`. Jeśli sterownika brakuje, program to zgłosi i odtworzy resztę
  makra bez kroków pada.

## Porady do gier (np. Elden Ring)

- Gry odczytują klawisze „sprzętowo”. Ten program wysyła je właśnie w taki sposób
  (kody skanowania), więc działa w grach DirectX.
- Do nagrywania obrotu kamery myszą wybierz *„ruch kamery w grach (względny)”*. Prościej i pewniej
  działa obracanie kamery prawą gałką pada albo klawiszami kamery.
- Ekrany ładowania trwają różnie długo. Dodaj krok **Czekaj** z zapasem albo przerwę między
  powtórzeniami.
- Przed długim farmieniem sprawdź makro na kilku powtórzeniach. Drobne różnice w pozycji postaci
  potrafią się kumulować. Najlepiej, jeśli każde powtórzenie zaczyna się w tym samym miejscu
  (np. od odpoczynku przy miejscu łaski).
- Używanie makr w trybie online może łamać zasady gry. Bezpieczniej uruchomić grę w trybie offline
  (w Elden Ring: Sieć → Ustawienia uruchamiania → Rozpocznij w trybie offline).

## Rozwiązywanie problemów

| Problem | Rozwiązanie |
|---|---|
| Gra nie reaguje na makro | Jeśli gra lub jej launcher działa jako administrator, uruchom Makro też jako administrator (program sam podpowie, gdy Windows zablokuje naciśnięcia). |
| Skróty F8/F9/F10 nie działają w grze | To samo co wyżej: uruchom jako administrator. |
| Odtwarzanie kroków pada nie działa | Uruchom `instaluj.bat`, zaakceptuj instalację ViGEmBus, zrestartuj komputer. |
| Nie nagrywa pada | Pad musi działać jako Xbox/XInput (pad PlayStation przez Steam Input lub DS4Windows). |
| „No module named 'makro'” albo „brakuje folderu makro” | Program uruchomiono z wnętrza ZIP-a. Rozpakuj go (prawy przycisk → „Wyodrębnij wszystkie…”) albo użyj wersji w jednym pliku. |
| Antywirus ostrzega | Programy nagrywające klawisze bywają oznaczane „profilaktycznie”. Kod jest w całości w tym folderze. |

## Pliki

Makra zapisują się domyślnie w folderze **Dokumenty\Makro** jako pliki `.json`.
Przykłady są w folderze `przyklady/`.

```text
Makro.pyw               uruchomienie programu (dwuklik)
makro/gui.py            okno programu i edytor kroków
makro/silnik.py         odtwarzanie i nagrywanie (losowanie czasów, pauza, puszczanie klawiszy)
makro/model.py          kroki makra, lista klawiszy i przycisków, zapis/odczyt
makro/windows.py        współpraca z Windows: symulowanie wejścia, nasłuch, XInput, wirtualny pad
makro/wyglad.py         kolory i style (motyw ciemny i jasny)
makro/atrapa.py         tryb podglądu na innych systemach (nic nie naciska)
tests/                  testy silnika
narzedzia/              zbuduj_jeden_plik.py – składa cały program w jeden plik dist/Makro.pyw
```

### Plik .exe (opcjonalnie)

`zbuduj_exe.bat` tworzy `dist\Makro.exe`. Ten plik działa na komputerach bez Pythona
(sterownik ViGEmBus nadal jest potrzebny do kroków pada).

### Testy

```bash
python -m pip install pytest
```

```bash
python -m pytest tests
```
