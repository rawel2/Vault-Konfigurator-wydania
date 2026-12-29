@echo off
rem Naprawa siatek STL biblioteki VAULT usługą Windows (ta sama, której używa Bambu Studio w „Napraw model”).
rem Bez argumentów: biblioteka z ustawienia.json -> folder obok z końcówką _naprawione.
rem Z argumentami:  napraw_stl.bat "D:\Druk_3d\pojemniki\vault2" "D:\Druk_3d\pojemniki\vault3" [--procesy 2] [--wszystkie]
rem Przerwany (Ctrl+C) można uruchomić ponownie – gotowe pliki są pomijane (napraw_stl.json w folderze docelowym).
rem Komunikaty w języku systemu (PL/EN/DE, jezyk.py); opcje też po angielsku (--workers, --all, --only, --skip).
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0" 2>nul

set "PY="
py -3 -c "import numpy" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import numpy" >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Nie znaleziono Pythona 3 z numpy – uruchom najpierw uruchom.bat.
  echo Python 3 with numpy not found – run run.bat first.
  pause
  exit /b 1
)

%PY% "%~dp0tools\napraw_stl.py" %*
set "KOD=%ERRORLEVEL%"
echo.
if "%KOD%"=="0" (echo Zakończono bez błędów. / Finished without errors.) else (echo Zakończono z kodem %KOD% – patrz komunikaty wyżej. / Finished with code %KOD% – see the messages above.)
pause
exit /b %KOD%
