@echo off
rem Instaluje modul vgamepad (wirtualny pad Xbox 360) razem ze sterownikiem ViGEmBus.
rem Potrzebne tylko do ODTWARZANIA krokow kontrolera. Klawiatura i mysz dzialaja bez tego.
cd /d "%~dp0"
echo Instaluje modul vgamepad...
py -3 -m pip install --upgrade vgamepad
if errorlevel 1 python -m pip install --upgrade vgamepad
echo.
echo Jesli pojawilo sie okno instalatora ViGEmBus - zaakceptuj je i dokoncz instalacje.
echo Po instalacji sterownika moze byc potrzebny restart komputera.
pause
