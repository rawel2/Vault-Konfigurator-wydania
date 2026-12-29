#!/usr/bin/env bash
# ==========================================================================================
#  Instalator konfiguratora VAULT dla macOS i Linuxa  /  VAULT configurator installer for macOS and Linux
#  (odpowiednik instaluj.bat / install.bat; język komunikatów wg ustawień systemu – polski albo angielski)
#
#    bash install.sh
#    curl -fsSL https://github.com/rawel2/Vault-Konfigurator-wydania/releases/latest/download/install.sh | bash
#
#  1. sprawdza Pythona 3.9+ (w razie braku podpowiada, jak go zainstalować),
#  2. pobiera program z GitHuba (najnowsze wydanie, plik vault-konfigurator.zip),
#  3. rozpakowuje do <folder>/konfigurator (ustawienia.json zostaje – tak też się aktualizuje),
#  4. przygotowuje numpy (w razie potrzeby prywatne środowisko .venv), tworzy skrót i uruchamia program.
#  Pliki STL/PDF VAULT nie są częścią programu (licencja USSA Design) – program poprosi o ich folder.
#
#  Do testów (bez pytań): VAULT_ZIP=<plik.zip lub adres> VAULT_DIR=<folder> VAULT_AUTO=1 VAULT_NOSTART=1 bash install.sh
# ==========================================================================================
set -u
REPO="rawel2/Vault-Konfigurator-wydania"
ZIP_URL="${VAULT_ZIP:-https://github.com/$REPO/releases/latest/download/vault-konfigurator.zip}"

case "${LANG:-}${LC_ALL:-}" in pl*|*pl_PL*) PL=1 ;; *) PL= ;; esac
msg() { if [ -n "$PL" ]; then echo "$1"; else echo "$2"; fi; }
# pytanie działa też przy „curl … | bash” (odpowiedź z terminala, nie ze strumienia skryptu)
zapytaj() {
  local odp=""
  if [ -z "${VAULT_AUTO:-}" ] && [ -r /dev/tty ]; then read -r -p "$1" odp </dev/tty || odp=""; fi
  echo "$odp"
}
koniec() { echo; msg "$1" "$2"; exit "${3:-1}"; }

SYSTEM="$(uname)"
echo
echo " ============================================================"
msg  "   Konfigurator VAULT – instalacja ($SYSTEM)" "   VAULT configurator – installation ($SYSTEM)"
echo " ============================================================"
echo

# ---------- 1. Python ----------
msg "[1/5] Sprawdzam Pythona..." "[1/5] Checking Python..."
PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
    PY="$c"; break
  fi
done
if [ -z "$PY" ]; then
  msg "  Nie znaleziono Pythona 3.9 lub nowszego." "  Python 3.9+ not found."
  if [ "$SYSTEM" = "Darwin" ]; then
    [ -z "${VAULT_AUTO:-}" ] && open "https://www.python.org/downloads/macos/" 2>/dev/null
    koniec "  Zainstaluj Pythona ze strony python.org (otworzyłem ją) i uruchom instalator ponownie." \
           "  Install Python from python.org (the page is open now) and run the installer again."
  fi
  if command -v apt-get >/dev/null 2>&1; then CMD="sudo apt-get install -y python3 python3-venv python3-tk"
  elif command -v dnf >/dev/null 2>&1; then CMD="sudo dnf install -y python3 python3-tkinter"
  elif command -v pacman >/dev/null 2>&1; then CMD="sudo pacman -S --needed python tk"
  elif command -v zypper >/dev/null 2>&1; then CMD="sudo zypper install -y python3 python3-tk"
  else CMD=""; fi
  [ -z "$CMD" ] && koniec "  Zainstaluj Pythona 3.9+ menedżerem pakietów i uruchom instalator ponownie." \
                          "  Install Python 3.9+ with your package manager and run the installer again."
  ODP=$(zapytaj "$(msg "  Uruchomić: $CMD ? [T/n] " "  Run: $CMD ? [Y/n] ")")
  case "$ODP" in [nN]*) koniec "  Uruchom ręcznie: $CMD" "  Run it yourself: $CMD" ;; esac
  [ -n "${VAULT_AUTO:-}" ] && koniec "  Uruchom ręcznie: $CMD" "  Run it yourself: $CMD"
  $CMD || koniec "  Instalacja Pythona nie powiodła się." "  Python installation failed."
  PY=python3
fi
"$PY" -c 'import sys; print("  OK: Python " + sys.version.split()[0])'

# ---------- 2. Folder ----------
echo
CEL="${VAULT_DIR:-$HOME/VAULT}"
if [ -z "${VAULT_AUTO:-}" ]; then
  msg "[2/5] Folder instalacji" "[2/5] Install folder"
  msg "  Program trafi do .../konfigurator, obok powstaną foldery vault (pliki STL) i do_druku." \
      "  The program goes to .../konfigurator, next to it: vault (STL files) and do_druku (output)."
  ODP=$(zapytaj "  Enter = $CEL  > ")
  [ -n "$ODP" ] && CEL="$ODP"
fi
case "$CEL" in "~"*) CEL="$HOME${CEL#\~}" ;; esac
mkdir -p "$CEL" || koniec "  Nie mogę utworzyć folderu $CEL" "  Cannot create the folder $CEL"
CEL="$(cd "$CEL" && pwd)"
PROG="$CEL/konfigurator"
echo "  Folder: $CEL"

# ---------- 3. Pobranie i rozpakowanie ----------
echo
msg "[3/5] Pobieram program..." "[3/5] Downloading the program..."
TMPD="$(mktemp -d "${TMPDIR:-/tmp}/vault_instalacja.XXXXXX")"
trap 'rm -rf "$TMPD"' EXIT
ZIP="$TMPD/vault-konfigurator.zip"
if [ -f "$ZIP_URL" ]; then
  cp "$ZIP_URL" "$ZIP"
elif command -v curl >/dev/null 2>&1; then
  curl -fsSL -o "$ZIP" "$ZIP_URL"
elif command -v wget >/dev/null 2>&1; then
  wget -q -O "$ZIP" "$ZIP_URL"
else
  "$PY" -c 'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])' "$ZIP_URL" "$ZIP"
fi
# rozpakowanie Pythonem – działa wszędzie (unzip bywa niezainstalowany)
"$PY" -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$ZIP" "$TMPD/pliki" 2>/dev/null
[ -f "$TMPD/pliki/serwer.py" ] || koniec \
  "  Nie udało się pobrać lub rozpakować programu z: $ZIP_URL
  Sprawdź połączenie z internetem albo pobierz wydanie ręcznie: https://github.com/$REPO/releases" \
  "  Could not download or unpack: $ZIP_URL
  Check your internet connection or download the release manually: https://github.com/$REPO/releases" 2
mkdir -p "$PROG"
# kopiowanie nowych plików – ustawienia.json, pamięć geometrii i .venv z poprzedniej instalacji zostają
cp -R "$TMPD/pliki/." "$PROG/" || koniec "  Nie udało się skopiować plików do $PROG" "  Could not copy files to $PROG" 3
chmod +x "$PROG/run.sh" "$PROG/install.sh" "$PROG/napraw_stl.sh" "$PROG/repair_stl.sh" 2>/dev/null
mkdir -p "$CEL/vault" "$CEL/do_druku"
WERSJA="$(cat "$PROG/wersja.txt" 2>/dev/null)"
echo "  OK: $PROG  $WERSJA"

# ---------- 4. numpy ----------
echo
msg "[4/5] Przygotowuję numpy..." "[4/5] Preparing numpy..."
if ! "$PROG/run.sh" --przygotuj; then
  msg "  Program spróbuje ponownie przy starcie." "  The program will retry on start."
fi

# ---------- 5. Skrót i start ----------
echo
[ -n "${VAULT_NOSTART:-}" ] && { msg " Gotowe." " Done."; exit 0; }
msg "[5/5] Skrót i uruchomienie..." "[5/5] Shortcut and start..."
NAZWA="$(msg "Konfigurator VAULT" "VAULT Configurator")"
if [ "$SYSTEM" = "Darwin" ]; then
  # plik .command na pulpicie – dwuklik otwiera Terminal i uruchamia program
  SKROT="$HOME/Desktop/$NAZWA.command"
  printf '#!/bin/bash\nexec "%s/run.sh"\n' "$PROG" > "$SKROT" && chmod +x "$SKROT"
  msg "  Skrót: „${NAZWA}” na pulpicie" "  Shortcut: \"$NAZWA\" on the desktop"
else
  # wpis w menu aplikacji (+ kopia na pulpicie, jeśli jest)
  APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  mkdir -p "$APPS"
  DESK="$APPS/vault-konfigurator.desktop"
  printf '[Desktop Entry]\nType=Application\nName=%s\nComment=VAULT (USSA Design) storage tower configurator\nExec="%s/run.sh"\nPath=%s\nTerminal=true\nCategories=Utility;\n' \
    "$NAZWA" "$PROG" "$PROG" > "$DESK"
  chmod +x "$DESK"
  PULPIT="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
  if [ -d "$PULPIT" ]; then
    cp "$DESK" "$PULPIT/" && chmod +x "$PULPIT/vault-konfigurator.desktop"
    gio set "$PULPIT/vault-konfigurator.desktop" metadata::trusted true >/dev/null 2>&1
  fi
  msg "  Skrót: „${NAZWA}” w menu aplikacji i na pulpicie" "  Shortcut: \"$NAZWA\" in the applications menu and on the desktop"
fi
echo
msg "  Pliki STL VAULT rozpakuj do $CEL/vault albo wskaż ich folder w programie." \
    "  Unpack the VAULT STL files to $CEL/vault or point the program to their folder."
msg "  Program działa, dopóki to okno jest otwarte." "  The program runs while this window is open."
echo
trap - EXIT
rm -rf "$TMPD"
exec "$PROG/run.sh"
