"""Ustawienia wspólne dla skryptów konfiguratora: katalog biblioteki VAULT (pliki STL/PDF) i katalog wyjściowy.

Zapisywane w ustawienia.json obok skryptów. Bez pliku ustawień przyjmowane są wartości domyślne:
biblioteka = ..\\vault (jeśli istnieje, inaczej katalog nadrzędny), wyjście = ..\\do_druku.
"zeskanowano" = katalog, z którego skanuj.py zrobił katalog.js (brak, póki nie było skanu na tym komputerze).
"dane_ussa" = plik ussa_print_data.json (dane USSA Design, nie ma ich w repo) – opcjonalnie, patrz plik_danych_ussa().
"aktualizacje" = false wyłącza sprawdzanie nowszej wersji (aktualizacja.py); brak klucza = włączone.
"""
import json
from pathlib import Path

from jezyk import tr

TU = Path(__file__).resolve().parent
PLIK = TU / "ustawienia.json"


def _domyslna_biblioteka():
    vault = TU.parent / "vault"
    return vault if vault.is_dir() else TU.parent


def wczytaj():
    """-> dict(biblioteka: Path, wyjscie: Path, zeskanowano: Path | None)"""
    d = {}
    if PLIK.exists():
        try:
            d = json.loads(PLIK.read_text(encoding="utf-8-sig"))  # -sig: plik po edycji w Notatniku może mieć BOM
        except (OSError, json.JSONDecodeError):
            d = {}
    return {
        "biblioteka": Path(d.get("biblioteka") or _domyslna_biblioteka()).resolve(),
        "wyjscie": Path(d.get("wyjscie") or TU.parent / "do_druku").resolve(),
        "zeskanowano": Path(d["zeskanowano"]).resolve() if d.get("zeskanowano") else None,
        "dane_ussa": Path(d["dane_ussa"]).resolve() if d.get("dane_ussa") else None,
        "aktualizacje": d.get("aktualizacje") is not False,
    }


def zapisz(biblioteka=None, wyjscie=None, zeskanowano=None, aktualizacje=None):
    u = wczytaj()
    if biblioteka:
        u["biblioteka"] = Path(biblioteka).resolve()
    if wyjscie:
        u["wyjscie"] = Path(wyjscie).resolve()
    if zeskanowano:
        u["zeskanowano"] = Path(zeskanowano).resolve()
    if aktualizacje is not None:
        u["aktualizacje"] = bool(aktualizacje)
    d = {k: str(v) for k, v in u.items() if v and k != "aktualizacje"}
    if not u["aktualizacje"]:
        d["aktualizacje"] = False  # zapisywane tylko wyłączenie – domyślnie sprawdzanie jest włączone
    PLIK.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return u


def plik_danych_ussa():
    """-> Path | None. Czasy i gramy druku USSA: "dane_ussa" z ustawień, inaczej ussa_print_data.json
    w katalogu biblioteki, inaczej dane/ussa_print_data.json obok skryptów (układ z wydania rawel2)."""
    u = wczytaj()
    for p in (u["dane_ussa"], u["biblioteka"] / "ussa_print_data.json", TU / "dane" / "ussa_print_data.json"):
        if p and p.is_file():
            return p
    return None


def sprawdz_wyjscie(sciezka):
    """-> (ok, komunikat). Folder na gotowe wydruki: pełna ścieżka, poza biblioteką (skan wziąłby kopie STL za części)
    i poza folderem programu; brakujący folder jest tworzony."""
    p = Path(sciezka)
    if not p.is_absolute():
        return False, tr("Podaj pełną ścieżkę folderu, np. D:\\VAULT\\do_druku.")
    p = p.resolve()
    if p.parent == p or p == Path.home().resolve():  # „Wyczyść” działa na podfolderach – nie na całym dysku
        return False, tr("Folder na wydruki nie może być korzeniem dysku ani folderem domowym – wybierz podfolder, np. {dir}.",
                         dir=p / "do_druku")
    bib = wczytaj()["biblioteka"]
    if p == bib or bib in p.parents:
        return False, tr("Folder na wydruki nie może leżeć w bibliotece plików VAULT ({dir}) – skanowanie wzięłoby kopie STL za części.", dir=bib)
    if p == TU or TU in p.parents:
        return False, tr("Folder na wydruki nie może leżeć w folderze programu.")
    try:
        p.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        return False, tr("Nie można utworzyć folderu {dir}: {err}", dir=p, err=e.strerror or e)
    return True, ""


def sprawdz_biblioteke(sciezka):
    """-> (ok, komunikat). Sprawdza, czy katalog wygląda na bibliotekę VAULT."""
    p = Path(sciezka)
    if not p.is_dir():
        return False, tr("Katalog nie istnieje: {p}", p=p)
    if p.resolve() == TU or TU in p.resolve().parents:
        return False, tr("To jest katalog konfiguratora, a nie biblioteka plików.")
    brakuje = [k for k in ("01. DRAWERS", "02. SUSTAINERS", "03. MODIFICATIONS") if not (p / k).is_dir()]
    if len(brakuje) == 3:
        return False, tr("W katalogu {p} nie ma folderów 01. DRAWERS / 02. SUSTAINERS / 03. MODIFICATIONS.", p=p)
    if brakuje:
        return True, tr("Brakuje folderów: {list}", list=", ".join(brakuje))
    return True, ""
