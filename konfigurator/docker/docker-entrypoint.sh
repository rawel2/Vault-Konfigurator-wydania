#!/usr/bin/env bash
# Start konfiguratora VAULT w kontenerze (patrz Dockerfile).
#   /opt/vault-konfigurator  – program z obrazu (wydanie pobrane przy budowaniu)
#   /vault/konfigurator      – wolumen: kopia programu + ustawienia.json, geometria_cache.json, siatki_cache, katalog.js
#   /vault/vault2            – wolumen: biblioteka STL/PDF USSA (tylko do odczytu)
#   /vault/do_druku          – wolumen: wyniki (kopie STL, płyty 3MF)
# Program jest kopiowany do wolumenu przy pierwszym starcie i gdy obraz ma nowszą wersję (jak instalator:
# ustawienia i pamięci podręczne zostają). Aktualizacja z programu (pasek „Dostępna nowa wersja”) też działa –
# podmienia pliki w wolumenie, a nowszy obraz ich potem nie cofa.
set -e
OBRAZ=${VAULT_OBRAZ:-/opt/vault-konfigurator}
DANE=${VAULT_DANE:-/vault}
PROG=$DANE/konfigurator

umask 000  # pliki w wolumenach dostępne dla każdego użytkownika NAS-a (serwer działa jako root)
mkdir -p "$PROG" "$DANE/do_druku"

# "1.1.18 (e69ce07)" -> 1.1.18; brak pliku -> pusto (return 0: pod set -e nieudane podstawienie zakończyłoby skrypt)
wersja() { [ -f "$1" ] && sed -nE '1s/^([0-9]+(\.[0-9]+)*).*/\1/p' "$1"; return 0; }
nowa=$(wersja "$OBRAZ/wersja.txt")
stara=$(wersja "$PROG/wersja.txt")
if [ -z "$stara" ] || [ "$(printf '%s\n%s\n' "$stara" "$nowa" | sort -V | tail -n 1)" != "$stara" ]; then
  echo "Konfigurator VAULT: kopia programu ${nowa:-?} do $PROG (poprzednio: ${stara:-brak})"
  cp -a "$OBRAZ/." "$PROG/"
  chmod -R a+rwX "$PROG"
fi

if [ ! -f "$PROG/ustawienia.json" ]; then
  printf '{\n "biblioteka": "%s",\n "wyjscie": "%s"\n}\n' "$DANE/vault2" "$DANE/do_druku" > "$PROG/ustawienia.json"
fi

cd "$PROG"
exec bash run.sh --bez-przegladarki "$@"
