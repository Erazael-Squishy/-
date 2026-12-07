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

Makro potrzebuje **Pythona 3.9 lub nowszego** z <https://www.python.org/downloads/>
(bezpłatny). Jeśli go nie masz, zainstaluj go najpierw. W instalatorze Pythona zaznacz
**„Add python.exe to PATH”**, jeśli jest taka opcja.

### Sposób 1: instalator (zalecany)

1. Uruchom **`Makro_instalator.exe`**.
   - Windows może pokazać okno „System Windows ochronił ten komputer”, bo instalator nie ma
     płatnego podpisu cyfrowego. Kliknij **„Więcej informacji” → „Uruchom mimo to”**.
2. Wybierz, co zainstalować:
   - **Makro** (zawsze): program i skrót w menu Start,
   - **Skrót na pulpicie**,
   - **Sterownik wirtualnego pada (ViGEmBus)**: potrzebny tylko do *odtwarzania* kroków
     kontrolera. Windows zapyta wtedy o zgodę administratora. Jeśli sterownik już jest
     (np. po DS4Windows), instalator go pominie.
3. Gotowe. Program uruchamiasz **skrótem „Makro”** na pulpicie albo w menu Start.

Instalator nie potrzebuje uprawnień administratora. Program trafia do
`%LOCALAPPDATA%\Programs\Makro`. Jeśli nie ma Pythona, instalator o tym powie
i zaproponuje otwarcie strony python.org.

**Aktualizacja:** uruchom nowszy instalator, a nadpisze on program. Makra i ustawienia zostają.
**Odinstalowanie:** Ustawienia → Aplikacje → **Makro** → Odinstaluj. Makra w `Dokumenty\Makro`
zostają. Sterownik pada usuwa się osobno („Nefarius Virtual Gamepad Emulation Bus Driver”).

### Sposób 2: ZIP (bez instalowania)

1. **Rozpakuj ZIP** (prawy przycisk → „Wyodrębnij wszystkie…”).
   Nie uruchamiaj programu z wnętrza archiwum.
2. *(Opcjonalnie, tylko do odtwarzania kroków kontrolera)* uruchom **`instaluj.bat`**.
   Zainstaluje on moduł `vgamepad` i sterownik ViGEmBus (wirtualny pad Xbox 360).
   Jeśli pojawi się okno instalatora sterownika, zaakceptuj je.
3. Uruchom program **dwuklikiem na `Makro.pyw`**.

Jeśli okno się nie pojawi, uruchom `uruchom_z_konsola.bat`, który pokaże komunikat błędu.
Ten plik jest też w folderze programu po instalacji.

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

Skróty działają na dwa sposoby naraz. Pierwszy to nasłuch klawiatury, który „zjada” klawisz,
więc ten nie trafia do gry. Drugi to skrót zarejestrowany w Windows, na wypadek gdyby nasłuch
nie zobaczył naciśnięcia, np. nad oknem gry uruchomionej jako administrator.

## Kontroler (pad)

- **Nagrywanie** działa z padami zgodnymi z Xbox (XInput): Xbox 360, Xbox One / Series i wiele innych.
  Pad PlayStation nagrasz przez Steam Input albo DS4Windows (oba pokazują go grze jako pad Xbox).
- **Odtwarzanie** kroków pada tworzy **wirtualny pad Xbox 360**. Potrzebny jest do tego sterownik
  ViGEmBus: zaznacz go w instalatorze (w wersji ZIP uruchom `instaluj.bat`). Jeśli sterownika
  brakuje, program to zgłosi i odtworzy resztę makra bez kroków pada.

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
| Gra nie reaguje na makro albo nagranie jest puste | Gra (lub jej launcher, np. z EasyAntiCheat) działa jako administrator. Windows nie pozwala wtedy zwykłym programom nagrywać ani naciskać klawiszy w jej oknie. Makro to wykrywa i pokazuje żółty pasek z przyciskiem **„Uruchom ponownie jako administrator”**. Żeby robić tak zawsze, zaznacz w ramce „Nagrywanie” opcję **„Uruchamiaj jako administrator”**. |
| Skróty F8/F9/F10 nie działają w grze | Skróty działają na dwa sposoby naraz, więc powinny działać także nad oknem administratora. Jeśli nie, uruchom Makro jako administrator (jak wyżej) albo sprawdź, czy klawisze F nie wymagają **Fn** (laptopy). |
| Pojawiło się okno „Makro – błąd” | Zrób zrzut ekranu i wyślij go temu, kto pomaga Ci z programem. Szczegóły zapisują się też w pliku `%APPDATA%\Makro\makro.log`. |
| „System Windows ochronił ten komputer” przy instalatorze | Kliknij „Więcej informacji” → „Uruchom mimo to”. Instalator nie ma płatnego podpisu cyfrowego. |
| Skrót „Makro” nic nie robi | Brakuje Pythona: zainstaluj go z python.org, potem uruchom instalator Makro jeszcze raz (poprawi skróty). |
| Odtwarzanie kroków pada nie działa | Uruchom instalator ponownie i zaznacz „Sterownik wirtualnego pada” (wersja ZIP: `instaluj.bat`). Zaakceptuj instalację ViGEmBus i zrestartuj komputer. |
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
instalator/             skrypt instalatora (NSIS), ikona i grafika
narzedzia/              zbuduj_jeden_plik.py  – składa cały program w jeden plik dist/Makro.pyw
                        zbuduj_instalator.py  – buduje dist/Makro_instalator.exe
                        zbuduj_grafiki.py     – rysuje ikonę i grafikę instalatora
```

### Budowanie instalatora

Potrzebny jest [NSIS 3](https://nsis.sourceforge.io) (na Linuksie: `apt install nsis`).
Przy pierwszym budowaniu skrypt pobiera z PyPI moduł `vgamepad` 0.2.0 i sprawdza jego sumę SHA-256.

```bash
python narzedzia/zbuduj_instalator.py
```

### Samodzielny plik .exe (opcjonalnie)

`zbuduj_exe.bat` tworzy `dist\Makro.exe`. Ten plik działa na komputerach bez Pythona
(sterownik ViGEmBus nadal jest potrzebny do kroków pada).

### Testy

```bash
python -m pip install pytest
```

```bash
python -m pytest tests
```
