#!/usr/bin/env bash
# Konfigurator VAULT – start na macOS i Linuxie (odpowiednik uruchom.bat / run.bat).
# VAULT configurator – start on macOS and Linux (counterpart of uruchom.bat / run.bat).
#
#   ./run.sh                      – serwer + przeglądarka / server + browser
#   ./run.sh --bez-przegladarki   – bez otwierania przeglądarki / without opening the browser
#   ./run.sh --przygotuj          – tylko Python i numpy (używa instalator) / only Python and numpy (used by install.sh)
#
# Python 3.9+: najpierw prywatne środowisko .venv w tym folderze, potem python3 z systemu.
# Gdy brakuje numpy, a systemowy Python nie pozwala instalować pakietów (Homebrew, Debian/Ubuntu – PEP 668),
# tworzy .venv i instaluje numpy tylko dla konfiguratora.
cd "$(dirname "$0")" || exit 1

case "${LANG:-}${LC_ALL:-}" in pl*|*pl_PL*) PL=1 ;; *) PL= ;; esac
msg() { if [ -n "$PL" ]; then echo "$1"; else echo "$2"; fi; }

dobry() { "$@" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; }
ma_numpy() { "$@" -c 'import numpy' >/dev/null 2>&1; }

# Kandydaci: domyślny python3, potem konkretne wersje. Python 3.14+ (niezależnie od nazwy polecenia) na końcu – z Homebrew
# bywa uszkodzony (pyexpat bez symboli z systemowego libexpat → nie działa pip ani venv, zgłoszenie nr 8). Bez powtórzeń (realpath).
KANDYDACI=()
NOWE=()
widziane=" "
for c in python3 python python3.13 python3.12 python3.11 python3.10 python3.9 python3.14 python3.15; do
  command -v "$c" >/dev/null 2>&1 && dobry "$c" || continue
  r="$("$c" -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$(command -v "$c")" 2>/dev/null)"
  case "$widziane" in *" $r "*) continue ;; esac
  widziane="$widziane$r "
  if "$c" -c 'import sys; sys.exit(sys.version_info >= (3, 14))' >/dev/null 2>&1; then KANDYDACI+=("$c"); else NOWE+=("$c"); fi
done
if [ ${#NOWE[@]} -gt 0 ]; then KANDYDACI+=("${NOWE[@]}"); fi

PY=()
if [ -x .venv/bin/python ] && dobry .venv/bin/python; then
  PY=(.venv/bin/python)
elif [ ${#KANDYDACI[@]} -gt 0 ]; then
  PY=("${KANDYDACI[0]}")
  # gdy domyślny Python nie ma numpy, a inny zainstalowany ma – bierzemy ten drugi
  if ! ma_numpy "${PY[@]}"; then
    for c in "${KANDYDACI[@]}"; do
      if ma_numpy "$c"; then PY=("$c"); break; fi
    done
  fi
fi
if [ ${#PY[@]} -eq 0 ]; then
  msg "Nie znaleziono Pythona 3.9 lub nowszego." "Python 3.9+ not found."
  if [ "$(uname)" = "Darwin" ]; then
    msg "Zainstaluj go ze strony https://www.python.org/downloads/ i uruchom program ponownie." \
        "Install it from https://www.python.org/downloads/ and start the program again."
  else
    msg "Zainstaluj go menedżerem pakietów, np.: sudo apt install python3 python3-venv python3-tk" \
        "Install it with your package manager, e.g.: sudo apt install python3 python3-venv python3-tk"
  fi
  exit 1
fi

if ! ma_numpy "${PY[@]}"; then
  msg "Instaluję bibliotekę numpy (prywatne środowisko .venv)..." "Installing numpy (private environment .venv)..."
  # wyjście venv i pip trafia do dziennika – przy niepowodzeniu pokazujemy jego koniec
  LOG="$PWD/numpy_instalacja.log"
  : > "$LOG"
  ok=
  # najpierw istniejące .venv, potem nowe .venv z kolejnych wersji Pythona
  if [ "${PY[0]}" = ".venv/bin/python" ]; then
    echo "### .venv/bin/python -m pip install numpy" >> "$LOG"
    if .venv/bin/python -m pip install --disable-pip-version-check -q 'numpy>=1.21,<3' >> "$LOG" 2>&1; then ok=1; fi
  fi
  if [ -z "$ok" ]; then
    for c in "${KANDYDACI[@]}"; do
      wer="$("$c" -c 'import sys; print(sys.version.split()[0])' 2>/dev/null)"
      msg "  Próbuję: $c ($wer)" "  Trying: $c ($wer)"
      rm -rf .venv
      echo "### $c ($wer): -m venv .venv + pip install numpy" >> "$LOG"
      if "$c" -m venv .venv >> "$LOG" 2>&1 \
         && .venv/bin/python -m pip install --disable-pip-version-check -q 'numpy>=1.21,<3' >> "$LOG" 2>&1 \
         && ma_numpy .venv/bin/python; then
        ok=1; break
      fi
    done
  fi
  if [ -n "$ok" ]; then
    PY=(.venv/bin/python)
    rm -f "$LOG"
  else
    rm -rf .venv
    msg "Nie udało się zainstalować numpy. Koniec dziennika ($LOG):" "Could not install numpy. End of the log ($LOG):"
    tail -n 15 "$LOG" | sed 's/^/    /'
    if [ "$(uname)" = "Darwin" ]; then
      msg "Na macOS: zainstaluj Pythona 3.13 ze strony https://www.python.org/downloads/macos/ (albo: brew install python@3.13) i uruchom ponownie." \
          "On macOS: install Python 3.13 from https://www.python.org/downloads/macos/ (or: brew install python@3.13) and start again."
    else
      msg "Na Debianie/Ubuntu: sudo apt install python3-venv (albo python3-numpy) i uruchom ponownie." \
          "On Debian/Ubuntu: sudo apt install python3-venv (or python3-numpy) and start again."
    fi
    exit 1
  fi
fi

# manifold3d – bryły pojemników gridfinity; bez niej zakładka pojemników jest wyłączona, reszta programu działa.
# fonttools – litery z czcionki na etykietach (bez niej czcionka kreskowa, same wielkie litery)
if ! "${PY[@]}" -c 'import manifold3d, fontTools' >/dev/null 2>&1; then
  msg "Instaluję biblioteki manifold3d i fonttools (pojemniki i etykiety)..." "Installing manifold3d and fonttools (bins and labels)..."
  if [ "${PY[0]}" = ".venv/bin/python" ]; then
    .venv/bin/python -m pip install --disable-pip-version-check -q --timeout 10 --retries 0 'manifold3d>=3,<4' 'fonttools>=4.40,<5' >/dev/null 2>&1 || true
  else
    "${PY[@]}" -m pip install --user --disable-pip-version-check -q --timeout 10 --retries 0 'manifold3d>=3,<4' 'fonttools>=4.40,<5' >/dev/null 2>&1 || true
  fi
  if ! "${PY[@]}" -c 'import manifold3d' >/dev/null 2>&1; then
    msg "Nie udało się – zakładka „Pojemniki gridfinity” będzie wyłączona (ręcznie: pip install manifold3d)." \
        "Failed – the Gridfinity bins tab will be disabled (manually: pip install manifold3d)."
  fi
fi

# Linux bez zenity i bez tkinter: przycisk „Wybierz folder…” jest niedostępny (macOS używa AppleScript). Bez ekranu
# (kontener Dockera, NAS, SSH) okna i tak nie ma, a serwer ukrywa przycisk – wtedy bez komunikatu (zgłoszenie
# użytkownika 2026-11-02: mylący komunikat przy aktualizacji na Synology)
if [ "$(uname)" != "Darwin" ] && { [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; } \
   && ! command -v zenity >/dev/null 2>&1 && ! "${PY[@]}" -c 'import tkinter' >/dev/null 2>&1; then
  msg "Uwaga: brak tkinter i zenity – okno wyboru folderu jest niedostępne, ścieżkę wpisz ręcznie (albo: sudo apt install python3-tk)." \
      "Note: tkinter and zenity are missing – the folder picker is unavailable, type the path instead (or: sudo apt install python3-tk)."
fi

if [ "${1:-}" = "--przygotuj" ]; then
  "${PY[@]}" -c 'import sys, numpy; print("  OK: Python " + sys.version.split()[0] + ", numpy " + numpy.__version__)'
  exit 0
fi
exec "${PY[@]}" serwer.py "$@"
