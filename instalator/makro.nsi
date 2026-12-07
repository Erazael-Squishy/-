; Instalator programu Makro (NSIS 3).
;
; Nie buduj tego pliku ręcznie – zrób to skryptem, który przygotuje pliki i wywoła makensis:
;     python narzedzia/zbuduj_instalator.py
;
; Co robi instalator:
;   - kopiuje program do %LOCALAPPDATA%\Programs\Makro (bez uprawnień administratora),
;   - tworzy skrót w menu Start i (opcjonalnie) na pulpicie,
;   - kopiuje przykładowe makra do Dokumenty\Makro\przyklady,
;   - dołącza moduł vgamepad (wirtualny pad), więc nie trzeba niczego doinstalowywać przez pip,
;   - (opcjonalnie) instaluje sterownik ViGEmBus, jeśli go jeszcze nie ma,
;   - rejestruje deinstalator w „Aplikacje i funkcje”.

Unicode true
ManifestDPIAware true
SetCompressor /SOLID lzma

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "Sections.nsh"
!include "FileFunc.nsh"
!include "x64.nsh"

!ifndef PLIKI
  !error "Brak -DPLIKI=<katalog z plikami>. Zbuduj instalator skryptem narzedzia/zbuduj_instalator.py"
!endif
!ifndef WERSJA
  !define WERSJA "1.0.0"
!endif
!ifndef WYJSCIE
  !define WYJSCIE "Makro_instalator.exe"
!endif

!define KLUCZ_ODINST "Software\Microsoft\Windows\CurrentVersion\Uninstall\Makro"
!define OPIS "Nagrywanie i powtarzanie klawiatury, myszy i kontrolera"

Name "Makro"
OutFile "${WYJSCIE}"
InstallDir "$LOCALAPPDATA\Programs\Makro"
RequestExecutionLevel user
ShowInstDetails show
ShowUninstDetails show
BrandingText "Makro ${WERSJA}"

Var Uruchamiacz   ; pyw.exe (program uruchamiający Pythona) albo pusty
Var PythonJest    ; "1" gdy Python jest zainstalowany

; ------------------------------------------------------------------ wygląd i strony
!define MUI_ICON "makro.ico"
!define MUI_UNICON "makro.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "powitanie.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "powitanie.bmp"
!define MUI_ABORTWARNING
!define MUI_COMPONENTSPAGE_SMALLDESC

!define MUI_WELCOMEPAGE_TITLE "Instalacja programu Makro"
!define MUI_WELCOMEPAGE_TEXT "Makro nagrywa i powtarza naciśnięcia klawiatury, myszy i kontrolera – np. do farmienia w grach.$\r$\n$\r$\nInstalator doda skrót do programu na pulpicie i w menu Start. Uprawnienia administratora nie są potrzebne (Windows zapyta o nie tylko przy sterowniku pada).$\r$\n$\r$\nJeśli Makro jest teraz uruchomione, zamknij je przed instalacją.$\r$\n$\r$\nKliknij Dalej, aby kontynuować."
!insertmacro MUI_PAGE_WELCOME

!define MUI_COMPONENTSPAGE_TEXT_TOP "Wybierz, co zainstalować. Kliknij Zainstaluj, aby rozpocząć."
!insertmacro MUI_PAGE_COMPONENTS

!insertmacro MUI_PAGE_INSTFILES

!define MUI_FINISHPAGE_TITLE "Makro jest zainstalowane"
!define MUI_FINISHPAGE_TEXT "Program uruchomisz skrótem „Makro” na pulpicie albo w menu Start.$\r$\n$\r$\nTwoje makra zapisują się w folderze Dokumenty\Makro.$\r$\n$\r$\nSkróty w grze: F8 – nagrywanie, F9 – odtwarzanie / stop, F10 – pauza."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Uruchom Makro teraz"
!define MUI_FINISHPAGE_RUN_FUNCTION UruchomMakro
!insertmacro MUI_PAGE_FINISH

!define MUI_UNCONFIRMPAGE_TEXT_TOP "Makro zostanie usunięte z tego komputera.$\r$\nTwoje makra w folderze Dokumenty\Makro zostaną zachowane."
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "Polish"

VIProductVersion "${WERSJA}.0"
VIAddVersionKey /LANG=${LANG_POLISH} "ProductName" "Makro"
VIAddVersionKey /LANG=${LANG_POLISH} "ProductVersion" "${WERSJA}"
VIAddVersionKey /LANG=${LANG_POLISH} "FileVersion" "${WERSJA}"
VIAddVersionKey /LANG=${LANG_POLISH} "FileDescription" "Instalator programu Makro"
VIAddVersionKey /LANG=${LANG_POLISH} "LegalCopyright" ""

; ------------------------------------------------------------------ pomocnicze
!macro UtworzSkrot PLIK
  SetOutPath "$INSTDIR"   ; katalog roboczy skrótu
  ${If} $Uruchamiacz != ""
    CreateShortcut "${PLIK}" "$Uruchamiacz" '"$INSTDIR\Makro.pyw"' "$INSTDIR\makro.ico" 0 SW_SHOWNORMAL "" "${OPIS}"
  ${Else}
    ; bez pyw.exe skrót otwiera sam plik .pyw (tak jak dwuklik)
    CreateShortcut "${PLIK}" "$INSTDIR\Makro.pyw" "" "$INSTDIR\makro.ico" 0 SW_SHOWNORMAL "" "${OPIS}"
  ${EndIf}
!macroend

; ------------------------------------------------------------------ sekcje
Section "Makro (program)" SekProgram
  SectionIn RO

  SetOutPath "$INSTDIR"
  SetOverwrite on
  File "${PLIKI}\Makro.pyw"
  File "makro.ico"
  File "${PLIKI}\README.md"
  File "${PLIKI}\uruchom_z_konsola.bat"

  ; vgamepad: moduł wirtualnego pada (Makro dopisuje ten folder do ścieżki importu).
  ; ifdiff: nie nadpisuj identycznej biblioteki DLL, gdyby była właśnie w użyciu.
  SetOverwrite ifdiff
  SetOutPath "$INSTDIR\biblioteki"
  File /r "${PLIKI}\biblioteki\*.*"
  SetOverwrite on

  ; przykłady do folderu z makrami – bez nadpisywania, gdyby ktoś je zmienił
  SetOutPath "$DOCUMENTS\Makro\przyklady"
  SetOverwrite off
  File "${PLIKI}\przyklady\*.json"
  SetOverwrite on

  !insertmacro UtworzSkrot "$SMPROGRAMS\Makro.lnk"

  WriteUninstaller "$INSTDIR\Odinstaluj.exe"
  WriteRegStr HKCU "${KLUCZ_ODINST}" "DisplayName" "Makro"
  WriteRegStr HKCU "${KLUCZ_ODINST}" "DisplayVersion" "${WERSJA}"
  WriteRegStr HKCU "${KLUCZ_ODINST}" "DisplayIcon" "$INSTDIR\makro.ico"
  WriteRegStr HKCU "${KLUCZ_ODINST}" "Comments" "${OPIS}"
  WriteRegStr HKCU "${KLUCZ_ODINST}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KLUCZ_ODINST}" "UninstallString" '"$INSTDIR\Odinstaluj.exe"'
  WriteRegStr HKCU "${KLUCZ_ODINST}" "QuietUninstallString" '"$INSTDIR\Odinstaluj.exe" /S'
  WriteRegDWORD HKCU "${KLUCZ_ODINST}" "NoModify" 1
  WriteRegDWORD HKCU "${KLUCZ_ODINST}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${KLUCZ_ODINST}" "EstimatedSize" "$0"

  ${If} $PythonJest != "1"
    DetailPrint "UWAGA: nie znaleziono Pythona – zainstaluj go z python.org przed uruchomieniem Makro."
  ${EndIf}
SectionEnd

Section "Skrót na pulpicie" SekPulpit
  !insertmacro UtworzSkrot "$DESKTOP\Makro.lnk"
SectionEnd

Section "Sterownik wirtualnego pada (ViGEmBus)" SekPad
  Call SterownikPadaJest
  Pop $0
  ${If} $0 == "1"
    DetailPrint "Sterownik ViGEmBus jest już zainstalowany."
    Return
  ${EndIf}

  InitPluginsDir
  ${If} ${RunningX64}
    File "/oname=$PLUGINSDIR\ViGEmBusSetup.msi" "${PLIKI}\sterownik\ViGEmBusSetup_x64.msi"
  ${Else}
    File "/oname=$PLUGINSDIR\ViGEmBusSetup.msi" "${PLIKI}\sterownik\ViGEmBusSetup_x86.msi"
  ${EndIf}

  DetailPrint "Instaluję sterownik ViGEmBus – Windows poprosi o zgodę administratora..."
  ${If} ${RunningX64}
    ${DisableX64FSRedirection}
  ${EndIf}
  ClearErrors
  ExecWait '"$SYSDIR\msiexec.exe" /i "$PLUGINSDIR\ViGEmBusSetup.msi" /passive /norestart' $1
  ${If} ${RunningX64}
    ${EnableX64FSRedirection}
  ${EndIf}

  ${If} ${Errors}
    DetailPrint "Nie udało się uruchomić instalatora sterownika."
    MessageBox MB_ICONEXCLAMATION|MB_OK "Nie udało się uruchomić instalatora sterownika pada.$\r$\n$\r$\nKlawiatura i mysz działają bez niego. Możesz spróbować ponownie, uruchamiając ten instalator jeszcze raz." /SD IDOK
  ${ElseIf} $1 == 0
    DetailPrint "Sterownik pada zainstalowany."
  ${ElseIf} $1 == 3010
    DetailPrint "Sterownik pada zainstalowany – potrzebne ponowne uruchomienie komputera."
    SetRebootFlag true
  ${ElseIf} $1 == 1602
    DetailPrint "Instalację sterownika pada anulowano."
    MessageBox MB_ICONINFORMATION|MB_OK "Sterownik pada nie został zainstalowany (anulowano).$\r$\n$\r$\nKlawiatura i mysz działają bez niego. Jeśli zechcesz odtwarzać kroki kontrolera, uruchom ten instalator ponownie." /SD IDOK
  ${Else}
    DetailPrint "Instalacja sterownika pada nie powiodła się (kod $1)."
    MessageBox MB_ICONEXCLAMATION|MB_OK "Instalacja sterownika pada nie powiodła się (kod $1).$\r$\n$\r$\nKlawiatura i mysz działają bez niego. Spróbuj ponownie po ponownym uruchomieniu komputera." /SD IDOK
  ${EndIf}
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SekProgram} "Sam program i skrót w menu Start. Makra zapisują się w folderze Dokumenty\Makro."
  !insertmacro MUI_DESCRIPTION_TEXT ${SekPulpit} "Skrót „Makro” na pulpicie."
  !insertmacro MUI_DESCRIPTION_TEXT ${SekPad} "Wirtualny pad Xbox 360 – potrzebny tylko wtedy, gdy makro ma naciskać przyciski kontrolera. Nagrywanie pada działa bez niego. Windows poprosi o zgodę administratora."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ------------------------------------------------------------------ funkcje
Function .onInit
  Call ZnajdzPythona

  Call SterownikPadaJest
  Pop $0
  ${If} $0 == "1"
    SectionSetText ${SekPad} "Sterownik wirtualnego pada (już zainstalowany)"
    !insertmacro UnselectSection ${SekPad}
    !insertmacro SetSectionFlag ${SekPad} ${SF_RO}
  ${EndIf}

  ${If} $PythonJest != "1"
  ${AndIfNot} ${Silent}
    MessageBox MB_ICONEXCLAMATION|MB_YESNO "Do działania Makro potrzebny jest Python 3.9 lub nowszy (bezpłatny), a nie znalazłem go na tym komputerze.$\r$\n$\r$\nKliknąć Tak, aby otworzyć stronę python.org i pobrać Pythona?$\r$\n$\r$\nInstalacja Makro będzie kontynuowana – wystarczy, że zainstalujesz Pythona przed pierwszym uruchomieniem." IDNO +2
    ExecShell "open" "https://www.python.org/downloads/"
  ${EndIf}
FunctionEnd

; Szuka Pythona: najpierw programu uruchamiającego pyw.exe (z nim skrót można przypiąć do paska
; zadań), potem skojarzenia plików .pyw (wtedy skrót otwiera sam plik, jak dwuklik).
Function ZnajdzPythona
  StrCpy $Uruchamiacz ""
  ${If} ${FileExists} "$WINDIR\pyw.exe"
    StrCpy $Uruchamiacz "$WINDIR\pyw.exe"
  ${ElseIf} ${FileExists} "$LOCALAPPDATA\Programs\Python\Launcher\pyw.exe"
    StrCpy $Uruchamiacz "$LOCALAPPDATA\Programs\Python\Launcher\pyw.exe"
  ${ElseIf} ${FileExists} "$LOCALAPPDATA\Microsoft\WindowsApps\pyw.exe"
    StrCpy $Uruchamiacz "$LOCALAPPDATA\Microsoft\WindowsApps\pyw.exe"
  ${EndIf}

  StrCpy $PythonJest "0"
  ${If} $Uruchamiacz != ""
    StrCpy $PythonJest "1"
  ${Else}
    ReadRegStr $0 HKCR ".pyw" ""
    ClearErrors
    EnumRegValue $1 HKCR ".pyw\OpenWithProgids" 0
    ${If} $0 != ""
    ${OrIf} $1 != ""
      StrCpy $PythonJest "1"
    ${EndIf}
  ${EndIf}
FunctionEnd

; Zostawia na stosie "1", jeśli sterownik ViGEmBus jest zainstalowany, inaczej "0".
Function SterownikPadaJest
  Push $0
  ClearErrors
  ReadRegDWORD $0 HKLM "SYSTEM\CurrentControlSet\Services\ViGEmBus" "Start"
  ${If} ${Errors}
    StrCpy $0 "0"
  ${Else}
    StrCpy $0 "1"
  ${EndIf}
  Exch $0
FunctionEnd

Function UruchomMakro
  ${If} $PythonJest != "1"
    MessageBox MB_ICONINFORMATION|MB_OK "Najpierw zainstaluj Pythona ze strony python.org, potem uruchom Makro skrótem na pulpicie lub w menu Start."
    Return
  ${EndIf}
  ; otwiera skrót z menu Start – dokładnie tak, jak zrobi to później użytkownik
  ExecShell "open" "$SMPROGRAMS\Makro.lnk"
FunctionEnd

; ------------------------------------------------------------------ deinstalacja
Section "Uninstall"
  Delete "$DESKTOP\Makro.lnk"
  Delete "$SMPROGRAMS\Makro.lnk"

  ; usuwamy tylko własne pliki – na wypadek, gdyby w folderze było coś jeszcze
  Delete "$INSTDIR\Makro.pyw"
  Delete "$INSTDIR\makro.ico"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\uruchom_z_konsola.bat"
  Delete "$INSTDIR\makro_blad.txt"
  RMDir /r "$INSTDIR\biblioteki"
  Delete "$INSTDIR\Odinstaluj.exe"
  RMDir "$INSTDIR"

  DeleteRegKey HKCU "${KLUCZ_ODINST}"
  ; Makra (Dokumenty\Makro), ustawienia (%APPDATA%\Makro) i sterownik pada zostają.
SectionEnd
