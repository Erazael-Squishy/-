@echo off
rem Uruchamia Makro z oknem konsoli - przydatne, gdy cos nie dziala (widac bledy).
cd /d "%~dp0"
py -3 Makro.pyw
if errorlevel 9009 python Makro.pyw
pause
