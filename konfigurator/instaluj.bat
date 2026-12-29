@echo off
rem ==========================================================================================
rem  Instalator konfiguratora VAULT  /  VAULT configurator installer
rem  Wersja angielska: install.bat – ta sama logika, przy zmianach popraw oba pliki.
rem  1. sprawdza Pythona 3.9+ (w razie braku proponuje instalację przez winget),
rem  2. pobiera program z GitHuba (najnowsze wydanie, plik vault-konfigurator.zip),
rem  3. rozpakowuje do <folder>\konfigurator (ustawienia.json zostaje – można tak aktualizować),
rem  4. instaluje numpy, tworzy skrót na pulpicie i uruchamia program.
rem  Pliki STL/PDF VAULT nie są częścią programu (licencja USSA) – program poprosi o ich folder.
rem
rem  Do testów (bez pytań):  set VAULT_ZIP=plik.zip lub adres ^& set VAULT_DIR=folder ^& set VAULT_AUTO=1
rem                         set VAULT_NOSTART=1 – bez skrótu i bez uruchamiania
rem  Aktualizacja z programu (aktualizacja.py): VAULT_UPDATE=1 i VAULT_DIR – bez pytań, czeka na zamknięcie
rem  starego serwera, bez skrótu, na końcu uruchamia nową wersję bez otwierania przeglądarki.
rem ==========================================================================================
chcp 65001 >nul
setlocal EnableExtensions
title Instalator konfiguratora VAULT
rem publiczne repozytorium tylko z wydaniami (kod źródłowy jest w prywatnym rawel2/Vault-Konfigurator)
set "REPO=rawel2/Vault-Konfigurator-wydania"
set "ZIP_URL=https://github.com/%REPO%/releases/latest/download/vault-konfigurator.zip"
if defined VAULT_ZIP set "ZIP_URL=%VAULT_ZIP%"

echo.
echo  ============================================================
echo    Konfigurator VAULT – instalacja  /  installation
echo  ============================================================
echo.

rem ---------- 1. Python ----------
echo [1/5] Sprawdzam Pythona...  /  Checking Python...
rem (bez bloków w nawiasach: zmienne z set /p byłyby w nich podstawione przed odpowiedzią)
call :znajdz_python
if defined PY goto :python_ok
echo   Nie znaleziono Pythona 3.9+ z pip.  /  Python 3.9+ with pip not found.
if defined BEZ_PIP echo   Pominięty Python bez pip i ensurepip  /  skipped Python without pip and ensurepip:
if defined BEZ_PIP %BEZ_PIP% -c "import sys; print('    ' + sys.executable)"
where winget >nul 2>&1 || goto :python_recznie
if defined VAULT_AUTO goto :python_recznie
set "ODP="
set /p "ODP=  Zainstalować Pythona 3.12 przez winget? / Install Python 3.12 with winget? [T/n] "
if /i "%ODP%"=="n" goto :python_recznie
winget install -e --id Python.Python.3.12 --scope user --accept-source-agreements --accept-package-agreements
call :znajdz_python
if not defined PY goto :python_recznie
:python_ok
%PY% -c "import sys; print('  OK: Python ' + sys.version.split()[0] + '  ' + sys.executable)"

rem ---------- 2. Folder ----------
echo.
set "CEL=%USERPROFILE%\VAULT"
if defined VAULT_DIR set "CEL=%VAULT_DIR%"
if defined VAULT_AUTO goto :folder_ok
if defined VAULT_UPDATE goto :folder_ok
echo [2/5] Folder instalacji  /  Install folder
echo   Program trafi do ...\konfigurator, obok powstaną foldery vault (pliki STL) i do_druku.
echo   The program goes to ...\konfigurator, next to it: vault (STL files) and do_druku (output).
set /p "CEL=  Enter = %CEL%  > "
:folder_ok
for %%F in ("%CEL%") do set "CEL=%%~fF"
set "PROG=%CEL%\konfigurator"
echo   Folder: %CEL%

rem ---------- 3. Pobranie i rozpakowanie ----------
echo.
echo [3/5] Pobieram program...  /  Downloading the program...
set "TMPD=%TEMP%\vault_instalacja_%RANDOM%"
mkdir "%TMPD%" >nul 2>&1
set "ZIP=%TMPD%\vault-konfigurator.zip"
if exist "%ZIP_URL%" (
  copy /y "%ZIP_URL%" "%ZIP%" >nul
) else (
  curl.exe -L --fail --silent --show-error -o "%ZIP%" "%ZIP_URL%"
  if errorlevel 1 powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -UseBasicParsing -Uri '%ZIP_URL%' -OutFile '%ZIP%'" 2>nul
)
if not exist "%ZIP%" goto :blad_pobierania
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -Force -LiteralPath '%ZIP%' -DestinationPath '%TMPD%\pliki'"
if not exist "%TMPD%\pliki\serwer.py" goto :blad_pobierania
if defined VAULT_UPDATE call :czekaj_na_serwer
rem robocopy: kopiuje nowe pliki, nie usuwa ustawień (ustawienia.json) ani pamięci geometrii z poprzedniej instalacji
robocopy "%TMPD%\pliki" "%PROG%" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :blad_kopiowania
if not exist "%CEL%\vault" mkdir "%CEL%\vault"
if not exist "%CEL%\do_druku" mkdir "%CEL%\do_druku"
rmdir /s /q "%TMPD%" >nul 2>&1
set "WERSJA="
if exist "%PROG%\wersja.txt" set /p WERSJA=<"%PROG%\wersja.txt"
echo   OK: %PROG%  %WERSJA%

rem ---------- 4. numpy ----------
echo.
echo [4/5] Instaluję numpy...  /  Installing numpy...
call :numpy
if errorlevel 1 (
  echo   Nie udało się zainstalować numpy – program spróbuje ponownie przy starcie.
  echo   Could not install numpy – the program will retry on start.
) else (
  echo   OK: numpy
)

rem ---------- 5. Skrót i start ----------
echo.
if defined VAULT_NOSTART goto :koniec
if not defined VAULT_UPDATE goto :skrot
rem aktualizacja z programu: bez skrótu, karta przeglądarki sama się przeładuje
echo [5/5] Uruchamiam nową wersję...  /  Starting the new version...
start "Konfigurator VAULT" "%PROG%\uruchom.bat" --bez-przegladarki
exit /b 0
:skrot
echo [5/5] Skrót na pulpicie i uruchomienie...  /  Desktop shortcut and start...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([IO.Path]::Combine([Environment]::GetFolderPath('Desktop'),'Konfigurator VAULT.lnk')); $s.TargetPath='%PROG%\uruchom.bat'; $s.WorkingDirectory='%PROG%'; $s.IconLocation='%SystemRoot%\System32\imageres.dll,165'; $s.Save()" >nul 2>&1
echo   Skrót: „Konfigurator VAULT” na pulpicie  /  shortcut: "Konfigurator VAULT" on the desktop
echo.
echo   Pliki STL VAULT rozpakuj do %CEL%\vault albo wskaż ich folder w programie.
echo   Unpack the VAULT STL files to %CEL%\vault or point the program to their folder.
echo.
start "Konfigurator VAULT" "%PROG%\uruchom.bat"
:koniec
echo  Gotowe.  /  Done.
if not defined VAULT_AUTO pause
exit /b 0

rem ---------- procedury ----------
rem Python 3.9+, który ma numpy, pip albo ensurepip: launcher py, python z PATH (atrapa ze Sklepu Microsoft
rem nie przejdzie testu), typowe miejsce instalacji. Python bez pip (np. dołączony do innego programu: KiCad,
rem Blender, ESP-IDF) jest pomijany i zapamiętany w BEZ_PIP, żeby go pokazać.
:znajdz_python
set "PY="
set "BEZ_PIP="
call :sprawdz_python py -3
call :sprawdz_python python
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do call :sprawdz_python "%%D\python.exe"
exit /b 0

:sprawdz_python
if defined PY exit /b 0
%* -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1 || exit /b 0
%* -c "import sys, importlib.util as u; sys.exit(not any(u.find_spec(m) for m in ('numpy', 'pip', 'ensurepip')))" >nul 2>&1 && set "PY=%*" && exit /b 0
if not defined BEZ_PIP set "BEZ_PIP=%*"
exit /b 0

rem Aktualizacja z programu: stary serwer kończy pracę, a pliki kopiujemy dopiero po zwolnieniu portu
rem (uruchom.bat musi zamknąć swoje okno, zanim zmieni się jego plik). Bez curl – tylko krótka pauza.
:czekaj_na_serwer
echo   Czekam na zamknięcie starej wersji...  /  Waiting for the old version to close...
for /l %%I in (1,1,30) do (
  curl.exe -s -o nul --max-time 1 http://127.0.0.1:8766/api/ping || goto :serwer_zamkniety
  ping -n 2 127.0.0.1 >nul
)
:serwer_zamkniety
ping -n 3 127.0.0.1 >nul
exit /b 0

rem numpy; gdy brakuje pip, najpierw ensurepip. W środowisku wirtualnym bez --user (pip go tam odrzuca).
:numpy
%PY% -c "import numpy" >nul 2>&1 && exit /b 0
set "UZYTK=--user"
%PY% -c "import sys; sys.exit(sys.prefix != sys.base_prefix)" >nul 2>&1 || set "UZYTK="
%PY% -m pip --version >nul 2>&1 && goto :numpy_pip
echo   Brak pip – instaluję go przez ensurepip...  /  pip missing – installing it with ensurepip...
%PY% -m ensurepip --upgrade %UZYTK% >nul 2>&1
:numpy_pip
%PY% -m pip install %UZYTK% --disable-pip-version-check "numpy>=1.21,<3"
%PY% -c "import numpy" >nul 2>&1 && exit /b 0
%PY% -c "import sys; print('  Python: ' + sys.executable)"
exit /b 1

:python_recznie
echo.
echo   Zainstaluj Pythona 3.9+ ze strony python.org (zaznacz „Add python.exe to PATH”)
echo   i uruchom instalator ponownie.
echo   Install Python 3.9+ from python.org (tick "Add python.exe to PATH") and run the installer again.
if not defined VAULT_AUTO start "" "https://www.python.org/downloads/"
if not defined VAULT_AUTO pause
exit /b 1

:blad_pobierania
echo.
echo   Nie udało się pobrać lub rozpakować programu z:  /  Could not download or unpack:
echo   %ZIP_URL%
echo   Sprawdź połączenie z internetem albo pobierz wydanie ręcznie: https://github.com/%REPO%/releases
echo   Check your internet connection or download the release manually.
if not defined VAULT_AUTO pause
exit /b 2

:blad_kopiowania
echo.
echo   Nie udało się skopiować plików do %PROG%  /  Could not copy files to %PROG%
if not defined VAULT_AUTO pause
exit /b 3
