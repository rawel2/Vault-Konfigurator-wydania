#!/usr/bin/env bash
# Naprawa siatek STL biblioteki VAULT na macOS i Linuksie (odpowiednik napraw_stl.bat) – metoda numpy.
# Repair the STL meshes of the VAULT library on macOS and Linux (counterpart of napraw_stl.bat) – numpy method.
#
#   ./napraw_stl.sh                                  – biblioteka z ustawienia.json -> folder obok z końcówką _naprawione
#   ./napraw_stl.sh ~/VAULT/vault ~/VAULT/vault_ok   – wskazane foldery / given folders
#   ./napraw_stl.sh --procesy 2 --pomin XL           – opcje jak w tools/napraw_stl.py (też --workers, --skip, --only, --all)
#
# Przerwany (Ctrl+C) można uruchomić ponownie – gotowe pliki są pomijane. / Can be restarted – finished files are skipped.
cd "$(dirname "$0")" || exit 1

case "${LANG:-}${LC_ALL:-}" in pl*|*pl_PL*) PL=1 ;; *) PL= ;; esac
msg() { if [ -n "$PL" ]; then echo "$1"; else echo "$2"; fi; }

# ten sam Python co run.sh: prywatne .venv, a bez niego python3 z numpy
PY=
if [ -x .venv/bin/python ] && .venv/bin/python -c 'import numpy' >/dev/null 2>&1; then
  PY=.venv/bin/python
else
  for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import numpy' >/dev/null 2>&1; then PY="$c"; break; fi
  done
fi
if [ -z "$PY" ]; then
  msg "Nie znaleziono Pythona z numpy – uruchom najpierw ./run.sh." "Python with numpy not found – run ./run.sh first."
  exit 1
fi

"$PY" tools/napraw_stl.py "$@"
KOD=$?
echo
if [ "$KOD" -eq 0 ]; then
  msg "Zakończono bez błędów." "Finished without errors."
else
  msg "Zakończono z kodem $KOD – patrz komunikaty wyżej." "Finished with code $KOD – see the messages above."
fi
exit "$KOD"
