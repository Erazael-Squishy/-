@echo off
rem Buduje jeden plik dist\Makro.exe (do uruchamiania bez instalowania Pythona).
cd /d "%~dp0"
py -3 -m pip install --upgrade pyinstaller vgamepad
py -3 -m PyInstaller --noconfirm --onefile --windowed --name Makro --collect-all vgamepad Makro.pyw
echo.
echo Gotowe: dist\Makro.exe
pause
