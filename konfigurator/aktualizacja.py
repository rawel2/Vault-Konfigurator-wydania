"""Sprawdzanie nowszej wersji programu i aktualizacja jednym kliknięciem.

Sprawdzanie: jedno zapytanie do GitHuba (najnowsze wydanie w publicznym repozytorium WYDANIA) przy pierwszym
otwarciu konfiguratora po starcie serwera, potem najwyżej raz na dobę. Wyłączane w panelu Biblioteka
("aktualizacje": false w ustawienia.json). Program nie wysyła żadnych danych – tylko pobiera opis wydania.

Aktualizacja = instalator z najnowszego wydania uruchomiony bez pytań w folderze nadrzędnym programu
(ustawienia.json, pamięć geometrii i .venv zostają, tak jak przy ręcznej aktualizacji):
  Windows       – instaluj.bat / install.bat w nowym oknie konsoli z VAULT_UPDATE=1; serwer kończy pracę kodem 3
                  (uruchom.bat zamyka wtedy swoje okno), instalator czeka na zwolnienie portu, kopiuje pliki
                  i uruchamia nową wersję.
  macOS, Linux  – install.sh jako zadanie w tle (VAULT_NOSTART=1), potem serwer zastępuje się nową wersją
                  (exec run.sh) w tym samym oknie Terminala.

Sumy kontrolne (2026-11-09, decyzja użytkownika – lista „zatrzymane tematy”): instalator i paczka programu są pobierane
z konkretnego wydania (adres z opisu wydania w API GitHuba, tylko releases/download w repozytorium WYDANIA) i porównywane
z sumą SHA-256, którą GitHub podaje przy każdym pliku wydania („digest”). Niezgodna albo brakująca suma – aktualizacja
przerwana (plik usunięty), bez uruchamiania instalatora. Paczkę dostaje instalator jako lokalny plik (VAULT_ZIP), więc
sam niczego już nie pobiera. Chroni przed uszkodzonym albo podmienionym plikiem w drodze i w pamięci podręcznej; nie
chroni przed przejęciem konta GitHub (do tego potrzebny byłby podpis kluczem spoza GitHuba).

Do testów: VAULT_AKTUALIZACJA_API = adres (także file://) opisu wydania zamiast GitHuba (tylko sprawdzanie wersji),
VAULT_INSTALATOR = lokalny instalator zamiast pobieranego (bez sum); VAULT_ZIP przechodzi do instalatora.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import jezyk
from jezyk import tr
import ustawienia

TU = Path(__file__).resolve().parent
WYDANIA = "rawel2/Vault-Konfigurator-wydania"  # to samo co REPO w instalatorach i WYDANIA w tools/wydanie.py
API = os.environ.get("VAULT_AKTUALIZACJA_API") or f"https://api.github.com/repos/{WYDANIA}/releases/latest"
API_GITHUB = f"https://api.github.com/repos/{WYDANIA}/releases/latest"  # pliki aktualizacji – zawsze z GitHuba
POBIERZ = f"https://github.com/{WYDANIA}/releases/download/"
PACZKA = "vault-konfigurator.zip"
DOBA = 24 * 3600
KOD_AKTUALIZACJI = 3  # kod wyjścia serwera, po którym uruchom.bat zamyka okno (instalator uruchomi nową wersję)
_PAMIEC = {"czas": 0, "wynik": None}


def _wersja_txt():
    p = TU / "wersja.txt"
    return p.read_text(encoding="utf-8").strip() if p.exists() else "dev"


def _numer(tekst):
    """'1.1.4 (e5a6d95)' / 'v1.1.4' -> (1, 1, 4); brak numeru -> None"""
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", tekst or "")
    return tuple(int(x) for x in m.groups()) if m else None


def mozna_aktualizowac():
    """Tylko kopia z instalatora: wersja.txt i folder konfigurator (instalator zawsze kopiuje do <folder>/konfigurator)."""
    return _numer(_wersja_txt()) is not None and TU.name == "konfigurator"


def _pobierz_json(adres):
    zad = urllib.request.Request(adres, headers={"User-Agent": "vault-konfigurator", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(zad, timeout=8) as r:
        return json.loads(r.read().decode("utf-8"))


def notatki_wydania(body, lang):
    """Lista zmian z opisu wydania w języku lang. Od 1.1.41 notatki mają sekcje „## What's new in X (EN)” i „## Co nowego
    w X (PL)” rozdzielone liniami --- (najpierw angielska – prośba użytkownika 2026-11-07), potem stały opis programu.
    Polski – sekcja (PL), inne języki – (EN); starsze wydania bez sekcji – tekst sprzed pierwszej linii ---."""
    czesci = [c.strip() for c in re.split(r"\n-{3,}\s*\n", body or "")]
    sekcje = {}
    for c in czesci:
        m = re.match(r"##[^\n]*\((PL|EN)\)\s*$", c.split("\n", 1)[0])
        if not m:
            break
        sekcje[m.group(1)] = c
    return sekcje.get("PL" if lang == "pl" else "EN") or sekcje.get("EN") or (czesci[0] if czesci else "")


def sprawdz(wymus=False):
    """-> {wlaczone, wersja, najnowsza, nowa, notatki, url, mozna, blad}. Wynik z GitHuba trzymany przez dobę."""
    wlaczone = ustawienia.wczytaj()["aktualizacje"]
    wynik = {"wlaczone": wlaczone, "wersja": _wersja_txt(), "najnowsza": None, "nowa": False, "notatki": "",
             "url": None, "mozna": mozna_aktualizowac(), "blad": None}
    if not wymus and (not wlaczone or _numer(wynik["wersja"]) is None):
        return wynik  # wyłączone albo kopia deweloperska (bez wersja.txt) – bez łączenia z internetem
    if wymus or not _PAMIEC["wynik"] or time.time() - _PAMIEC["czas"] > DOBA:
        try:
            dane = _pobierz_json(API)
            _PAMIEC.update(czas=time.time(), wynik={"najnowsza": (dane.get("tag_name") or "").lstrip("v"),
                                                   "body": dane.get("body") or "", "url": dane.get("html_url")})
        except Exception as e:  # brak internetu, limit GitHuba itp. – program działa dalej
            wynik["blad"] = tr("Nie udało się sprawdzić aktualizacji: {err}", err=e)
            return wynik
    wynik.update({k: v for k, v in _PAMIEC["wynik"].items() if k != "body"})
    wynik["notatki"] = notatki_wydania(_PAMIEC["wynik"].get("body", ""), jezyk.biezacy())
    nowa, obecna = _numer(wynik["najnowsza"]), _numer(wynik["wersja"])
    wynik["nowa"] = bool(nowa and obecna and nowa > obecna)
    return wynik


def _pobierz_sprawdzony(nazwa, katalog, pliki):
    """Plik wydania -> ścieżka; adres tylko z releases/download repozytorium WYDANIA, suma SHA-256 = „digest” z API."""
    url, digest = pliki.get(nazwa, (None, None))
    if not url or not url.startswith(POBIERZ) or not str(digest or "").startswith("sha256:"):
        raise RuntimeError(tr("Wydanie nie ma pliku {name} z sumą kontrolną – zaktualizuj ręcznie ze strony wydań.", name=nazwa))
    cel = Path(katalog) / nazwa
    h = hashlib.sha256()
    zad = urllib.request.Request(url, headers={"User-Agent": "vault-konfigurator"})
    with urllib.request.urlopen(zad, timeout=60) as r, open(cel, "wb") as f:
        for kawalek in iter(lambda: r.read(1 << 20), b""):
            h.update(kawalek)
            f.write(kawalek)
    if h.hexdigest() != digest.split(":", 1)[1].lower():
        cel.unlink(missing_ok=True)
        raise RuntimeError(tr("Suma kontrolna pliku {name} się nie zgadza – aktualizacja przerwana (spróbuj ponownie albo zaktualizuj ręcznie).", name=nazwa))
    return cel


def _instalator(nazwa, katalog):
    """Instalator i paczka programu z najnowszego wydania, sprawdzone sumą SHA-256 -> (instalator, dodatkowe zmienne
    środowiska: VAULT_ZIP = sprawdzona paczka). VAULT_INSTALATOR (testy) – kopia lokalnego pliku, bez sum."""
    lokalny = os.environ.get("VAULT_INSTALATOR")
    if lokalny:
        cel = Path(katalog) / nazwa
        shutil.copyfile(lokalny, cel)
        return cel, {}
    dane = _pobierz_json(API_GITHUB)
    pliki = {a.get("name"): (a.get("browser_download_url") or "", a.get("digest")) for a in dane.get("assets") or []}
    cel = _pobierz_sprawdzony(nazwa, katalog, pliki)
    return cel, {"VAULT_ZIP": str(_pobierz_sprawdzony(PACZKA, katalog, pliki))}


def _srodowisko(**dodatkowe):
    env = dict(os.environ, VAULT_DIR=str(TU.parent), **dodatkowe)
    env.pop("VAULT_AKTUALIZACJA_API", None)
    return env


def uruchom_windows():
    """Pobiera instalator i startuje go w nowym oknie konsoli. Serwer kończy pracę zaraz potem (kod 3)."""
    nazwa = "instaluj.bat" if jezyk.biezacy() == "pl" else "install.bat"
    plik, dod = _instalator(nazwa, tempfile.mkdtemp(prefix="vault_aktualizacja_"))
    subprocess.Popen(["cmd.exe", "/c", str(plik)], cwd=str(plik.parent), env=_srodowisko(VAULT_UPDATE="1", **dod),
                     creationflags=subprocess.CREATE_NEW_CONSOLE)


def zadanie_unix(postep):
    """Zadanie w tle (macOS/Linux): install.sh bez pytań i bez startu; restart robi serwer po zakończeniu."""
    katalog = tempfile.mkdtemp(prefix="vault_aktualizacja_")
    postep(tr("Pobieram instalator…"))
    plik, dod = _instalator("install.sh", katalog)
    proc = subprocess.Popen(["bash", str(plik)], cwd=katalog, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env=_srodowisko(VAULT_AUTO="1", VAULT_NOSTART="1", **dod,
                                            LANG="pl_PL.UTF-8" if jezyk.biezacy() == "pl" else "en_US.UTF-8"))
    for linia in proc.stdout:
        linia = linia.decode("utf-8", "replace").strip()
        if linia:
            postep(linia)
    if proc.wait() != 0:
        raise RuntimeError(tr("Instalator zakończył się błędem (kod {code}).", code=proc.returncode))
    shutil.rmtree(katalog, ignore_errors=True)
    return {"restart": True, "wersja": _wersja_txt()}
