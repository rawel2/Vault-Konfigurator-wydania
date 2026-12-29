@echo off
rem Konfigurator VAULT – start serwera i przeglądarki. Sam szuka Pythona i doinstalowuje numpy.
chcp 65001 >nul
setlocal EnableExtensions
rem na udziale sieciowym (\\serwer\...) cd nie dziala – wtedy serwer.py wywolywany jest pelna sciezka
cd /d "%~dp0" 2>nul

rem Python 3.9+, który ma numpy, pip albo ensurepip: launcher py, python z PATH (atrapa ze Sklepu Microsoft
rem nie przejdzie testu), a na koniec typowe miejsce instalacji (świeżo zainstalowany Python nie jest jeszcze
rem w PATH tego okna). Python bez pip (np. dołączony do innego programu) jest pomijany.
set "PY="
set "BEZ_PIP="
call :sprawdz_python py -3
call :sprawdz_python python
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do call :sprawdz_python "%%D\python.exe"
if defined PY goto :python_ok
echo.
echo Nie znaleziono Pythona 3.9+ z pip.  /  Python 3.9+ with pip not found.
if defined BEZ_PIP echo Pominięty Python bez pip i ensurepip  /  skipped Python without pip and ensurepip:
if defined BEZ_PIP %BEZ_PIP% -c "import sys; print('  ' + sys.executable)"
echo Uruchom instaluj.bat albo zainstaluj Pythona: https://www.python.org/downloads/
echo Run install.bat or install Python: https://www.python.org/downloads/
echo.
pause
exit /b 1

:python_ok
%PY% -c "import numpy" >nul 2>&1 && goto :start
echo Instaluję bibliotekę numpy...  /  Installing numpy...
rem w środowisku wirtualnym bez --user (pip go tam odrzuca)
set "UZYTK=--user"
%PY% -c "import sys; sys.exit(sys.prefix != sys.base_prefix)" >nul 2>&1 || set "UZYTK="
%PY% -m pip --version >nul 2>&1 && goto :numpy_pip
echo Brak pip – instaluję go przez ensurepip...  /  pip missing – installing it with ensurepip...
%PY% -m ensurepip --upgrade %UZYTK% >nul 2>&1
:numpy_pip
%PY% -m pip install %UZYTK% --disable-pip-version-check "numpy>=1.21,<3"
%PY% -c "import numpy" >nul 2>&1 && goto :start
echo Nie udało się zainstalować numpy.  /  Could not install numpy.
%PY% -c "import sys; print('Python: ' + sys.executable)"
pause
exit /b 1

:start
rem manifold3d – bryły pojemników gridfinity; bez niej zakładka pojemników jest wyłączona, reszta programu działa.
rem Próba przy każdym starcie, z krótkim czasem oczekiwania (komputer bez internetu startuje po kilku sekundach).
rem fonttools – litery z czcionki na etykietach (bez niej czcionka kreskowa, same wielkie litery).
rem Przedziały wersji (2026-11-09): nowa główna wersja pakietu nie wejdzie bez sprawdzenia – te same w run.sh,
rem instalatorach, Dockerfile i testy.yml.
%PY% -c "import manifold3d, fontTools" >nul 2>&1 && goto :serwer
echo Instaluję biblioteki manifold3d i fonttools – pojemniki i etykiety...  /  Installing manifold3d and fonttools – bins and labels...
set "UZYTK=--user"
%PY% -c "import sys; sys.exit(sys.prefix != sys.base_prefix)" >nul 2>&1 || set "UZYTK="
%PY% -m pip install %UZYTK% --disable-pip-version-check -q --timeout 10 --retries 0 "manifold3d>=3,<4" "fonttools>=4.40,<5"
%PY% -c "import manifold3d" >nul 2>&1 && goto :serwer
echo Nie udało się – zakładka „Pojemniki gridfinity” będzie wyłączona.  /  Failed – the Gridfinity bins tab will be disabled.
:serwer
rem argumenty (np. --bez-przegladarki) trafiaja do serwera
%PY% "%~dp0serwer.py" %*
rem kod 3: aktualizacja z programu – instalator działa w nowym oknie, a to okno się zamyka
if errorlevel 3 exit
pause
exit /b 0

:sprawdz_python
if defined PY exit /b 0
%* -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1 || exit /b 0
%* -c "import sys, importlib.util as u; sys.exit(not any(u.find_spec(m) for m in ('numpy', 'pip', 'ensurepip')))" >nul 2>&1 && set "PY=%*" && exit /b 0
if not defined BEZ_PIP set "BEZ_PIP=%*"
exit /b 0
