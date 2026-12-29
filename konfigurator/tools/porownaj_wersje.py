"""Porównanie dwóch wersji biblioteki VAULT (np. stara vault2 i nowa paczka USSA z poprawkami).

    python tools/porownaj_wersje.py <stara> <nowa> [--geometria] [--raport <folder>]

<stara> i <nowa> to foldery albo ZIP-y prosto od USSA (ZIP-a nie trzeba rozpakowywać: nazwy z macOS są poprawiane
jak przy rozpakowaniu – cp437 → UTF-8, bez __MACOSX, ._*, .DS_Store i bez wspólnego folderu głównego).

Wynik (na ekranie i w <raport>\\porownanie_<stara>_<nowa>.txt + .csv; domyślnie folder wyników z ustawień):
  1. pliki: bez zmian / zmienione / usunięte / dodane / przeniesione (ta sama zawartość pod inną ścieżką) /
     prawdopodobne zmiany nazwy (podobna nazwa w tym samym folderze, inna zawartość). Zawartość porównywana sumą
     CRC32 (z ZIP-a – z jego spisu, z folderu – liczona, pamięć podręczna obok raportu);
  2. zmienione pliki o TYM SAMYM rozmiarze – skanuj.py ich nie przeliczy (pamięć geometrii jest kluczowana
     rozmiarem), trzeba usunąć ich wpisy z geometria_cache.json;
  3. reguły konfiguratora (Node + tools/reguly_wersji.js, wszystkie kombinacje jak test_macierz.js): części,
     dla których w nowej wersji nie ma pliku (konfigurator się „rozjedzie”), i nowe pliki, których nie używa;
  4. z --geometria: dla zmienionych STL objętość, wymiary bryły i błędy siatek przed/po (czy USSA naprawiło pliki).
"""
import argparse
import csv
import difflib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

PROG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROG))
sys.path.insert(0, str(PROG / "tools"))

POMIN = re.compile(r"(^|/)(__MACOSX/|\._|\.DS_Store$|Thumbs\.db$)")
# pliki dopisywane do biblioteki przez nasze narzędzia – nie są częścią wersji USSA
NASZE = {"napraw_stl.json", "napraw_stl.csv", "odchylki_stl.csv", "vault_stl_repair.json", "vault_stl_repair.csv",
         "bledy_stl.json", "bledy_stl.csv", "porownaj_wersje_cache.json"}


def norm(p):
    """Jak norm() w index.html/kalibruj.py: wielkość liter, apostrofy, spacje, spacja przed .stl."""
    p = p.lower().replace("'", "").replace("’", "")
    p = re.sub(r"\s+", " ", p).replace(" /", "/")
    return re.sub(r" \.stl$", ".stl", p)


def nazwa_zip(i):
    n = i.filename
    if not i.flag_bits & 0x800:
        try:
            n = n.encode("cp437").decode("utf-8")
        except UnicodeError:
            pass
    return n.replace("\\", "/")


def bez_korzenia(sciezki):
    """Wspólny folder główny (paczka USSA ma wszystko w jednym folderze) – obcinany."""
    korzenie = {s.split("/", 1)[0] for s in sciezki}
    if len(korzenie) == 1 and all("/" in s for s in sciezki):
        return {s: s.split("/", 1)[1] for s in sciezki}
    return {s: s for s in sciezki}


class Wersja:
    """Spis plików wersji: ścieżka względna → (rozmiar, crc32)."""

    def __init__(self, zrodlo, cache):
        self.zrodlo = Path(zrodlo)
        self.zip = self.zrodlo.suffix.lower() == ".zip"
        self.pliki, self._wpisy = {}, {}
        if self.zip:
            z = zipfile.ZipFile(self.zrodlo)
            wpisy = {nazwa_zip(i): i for i in z.infolist() if not i.is_dir()}
            wpisy = {n: i for n, i in wpisy.items() if not POMIN.search(n)}
            for pelna, rel in bez_korzenia(list(wpisy)).items():
                if rel.rsplit("/", 1)[-1] in NASZE:
                    continue
                i = wpisy[pelna]
                self.pliki[rel] = (i.file_size, i.CRC)
                self._wpisy[rel] = i
            self._z = z
        else:
            klucz = str(self.zrodlo.resolve())
            pam = cache.setdefault(klucz, {})
            pliki = [p for p in self.zrodlo.rglob("*") if p.is_file()]
            nowe = 0
            for p in pliki:
                rel = p.relative_to(self.zrodlo).as_posix()
                if POMIN.search(rel) or p.name in NASZE:
                    continue
                st = p.stat()
                z = pam.get(rel)
                if not z or z[0] != st.st_size or z[1] != st.st_mtime_ns:
                    if nowe == 0:
                        print("  liczę sumy kontrolne: %s" % self.zrodlo)
                    crc = 0
                    with open(p, "rb") as f:
                        while blok := f.read(1 << 22):
                            crc = zlib.crc32(blok, crc)
                    z = pam[rel] = [st.st_size, st.st_mtime_ns, crc]
                    nowe += 1
                self.pliki[rel] = (z[0], z[2])

    def stl(self):
        return sorted(p for p in self.pliki if p.lower().endswith(".stl"))

    def wypakuj(self, rel, cel):
        """Ścieżka do pliku na dysku (z ZIP-a – kopia w folderze tymczasowym)."""
        if not self.zip:
            return self.zrodlo / rel
        p = Path(cel) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        with self._z.open(self._wpisy[rel]) as s, open(p, "wb") as d:
            shutil.copyfileobj(s, d, 1 << 22)
        return p


def porownaj(a, b):
    wspolne = sorted(set(a.pliki) & set(b.pliki))
    bez_zmian = [p for p in wspolne if a.pliki[p] == b.pliki[p]]
    zmienione = [p for p in wspolne if a.pliki[p] != b.pliki[p]]
    usuniete = sorted(set(a.pliki) - set(b.pliki))
    dodane = sorted(set(b.pliki) - set(a.pliki))
    # ta sama zawartość pod inną ścieżką
    po_crc = {}
    for p in dodane:
        po_crc.setdefault(b.pliki[p], []).append(p)
    przeniesione = []
    for p in usuniete:
        kand = po_crc.get(a.pliki[p])
        if kand:
            przeniesione.append((p, kand.pop(0)))
    zajete = {x for p in przeniesione for x in p}
    usuniete = [p for p in usuniete if p not in zajete]
    dodane = [p for p in dodane if p not in zajete]
    # podobna nazwa w tym samym folderze głównym (np. literówka poprawiona, „Runner Guides” → „Runner Guide”)
    podobne = []
    for p in list(usuniete):
        top = p.split("/", 1)[0]
        kand = [q for q in dodane if q.split("/", 1)[0] == top and q.rsplit(".", 1)[-1].lower() == p.rsplit(".", 1)[-1].lower()]
        if not kand:
            continue
        ocena = [(difflib.SequenceMatcher(None, norm(p), norm(q)).ratio(), q) for q in kand]
        r, q = max(ocena)
        if r >= 0.85:
            podobne.append((p, q, r))
            usuniete.remove(p)
            dodane.remove(q)
    return dict(bez_zmian=bez_zmian, zmienione=zmienione, usuniete=usuniete, dodane=dodane,
                przeniesione=przeniesione, podobne=podobne)


def reguly(pliki_stl, tmp):
    """Wynik tools/reguly_wersji.js dla listy plików albo None (brak Node)."""
    node = shutil.which("node")
    if not node:
        return None
    lista = Path(tmp) / ("lista_%d.json" % len(list(Path(tmp).glob("lista_*"))))
    lista.write_text(json.dumps(pliki_stl), encoding="utf-8")
    r = subprocess.run([node, str(PROG / "tools" / "reguly_wersji.js"), str(lista)], capture_output=True, text=True,
                       encoding="utf-8")
    if r.returncode:
        print("  reguly_wersji.js: błąd\n" + r.stderr[-2000:])
        return None
    return json.loads(r.stdout)


def geometria(p):
    import numpy as np
    from skanuj import geometria_trojkatow
    from sprawdz_stl import sprawdz, wczytaj_trojkaty
    v = wczytaj_trojkaty(p)
    vol, _, lo, hi = geometria_trojkatow(v)
    del v
    s = sprawdz(p)
    return {"trojkaty": s["trojkaty"], "cm3": round(abs(vol) / 1000, 3),
            "wymiary": [round(float(x), 2) for x in np.asarray(hi) - np.asarray(lo)],
            "bledy": s["otwarte"] + s["nierozmaitosciowe"] + s["odwrocone"]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stara")
    ap.add_argument("nowa")
    ap.add_argument("--geometria", action="store_true", help="objętość, wymiary i błędy siatek zmienionych STL")
    ap.add_argument("--raport", help="folder raportu (domyślnie folder wyników z ustawień)")
    arg = ap.parse_args()

    if arg.raport:
        raport = Path(arg.raport)
    else:
        import ustawienia
        raport = ustawienia.wczytaj()["wyjscie"]
    raport.mkdir(parents=True, exist_ok=True)
    plik_cache = raport / "porownaj_wersje_cache.json"
    cache = json.loads(plik_cache.read_text(encoding="utf-8")) if plik_cache.exists() else {}
    a, b = Wersja(arg.stara, cache), Wersja(arg.nowa, cache)
    plik_cache.write_text(json.dumps(cache), encoding="utf-8")
    w = porownaj(a, b)

    linie, wiersze = [], []
    out = lambda s="": (print(s), linie.append(s))
    nazwa = lambda p: Path(p).stem if Path(p).suffix.lower() == ".zip" else Path(p).name
    out("Porównanie wersji biblioteki VAULT: %s → %s" % (a.zrodlo, b.zrodlo))
    out("  plików: %d → %d (STL %d → %d)" % (len(a.pliki), len(b.pliki), len(a.stl()), len(b.stl())))
    out("  bez zmian %d, zmienione %d, usunięte %d, dodane %d, przeniesione %d, prawdopodobna zmiana nazwy %d" % (
        len(w["bez_zmian"]), len(w["zmienione"]), len(w["usuniete"]), len(w["dodane"]), len(w["przeniesione"]),
        len(w["podobne"])))

    def sekcja(tytul, elementy, fmt, status):
        if not elementy:
            return
        out()
        out("%s (%d):" % (tytul, len(elementy)))
        for e in elementy:
            out("  " + fmt(e))
            wiersze.append([status, *(e if isinstance(e, tuple) else (e,))])

    rozm = lambda p, v: "%.1f MB" % (v.pliki[p][0] / 1e6)
    sekcja("Zmienione", w["zmienione"], lambda p: "%s  (%s → %s)" % (p, rozm(p, a), rozm(p, b)), "zmieniony")
    sekcja("Usunięte", w["usuniete"], lambda p: p, "usunięty")
    sekcja("Dodane", w["dodane"], lambda p: p, "dodany")
    sekcja("Przeniesione / zmieniona nazwa (ta sama zawartość)", w["przeniesione"], lambda e: "%s\n    → %s" % e,
           "przeniesiony")
    sekcja("Prawdopodobna zmiana nazwy (inna zawartość)", [(p, q) for p, q, _ in w["podobne"]],
           lambda e: "%s\n    → %s" % e, "zmiana nazwy?")

    ten_sam = [p for p in w["zmienione"] if p.lower().endswith(".stl") and a.pliki[p][0] == b.pliki[p][0]]
    if ten_sam:
        out()
        out("UWAGA – zmienione STL o tym samym rozmiarze (%d): skanuj.py ich nie przeliczy, usuń ich wpisy"
            " z geometria_cache.json przed skanem:" % len(ten_sam))
        for p in ten_sam:
            out("  " + p)

    with tempfile.TemporaryDirectory() as tmp:
        ra, rb = reguly(a.stl(), tmp), reguly(b.stl(), tmp)
        out()
        if ra is None or rb is None:
            out("Reguły konfiguratora: pominięte (brak Node – https://nodejs.org – albo błąd skryptu).")
        else:
            out("Reguły konfiguratora (%d kombinacji):" % rb["combos"])
            nowe_braki = [m for m in rb["missing"] if m[0] not in dict(ra["missing"])]
            if rb["errors"]:
                out("  BŁĘDY w nowej wersji: %s" % "; ".join(rb["errors"]))
            if nowe_braki:
                out("  BRAKUJĄCE PLIKI w nowej wersji (%d) – części bez pliku, do poprawy reguły w index.html:"
                    % len(nowe_braki))
                for f, n in nowe_braki:
                    out("    %s  (w %d kombinacjach)" % (f, n))
                    wiersze.append(["brak dla konfiguratora", f, n])
            else:
                out("  wszystkie części konfiguratora mają plik w nowej wersji")
            stare_nieuzywane = set(map(norm, ra["unused"])) | set(map(norm, a.stl()))
            nowe_nieuzywane = [f for f in rb["unused"] if norm(f) not in stare_nieuzywane]
            if nowe_nieuzywane:
                out("  nowe pliki, których konfigurator nie używa (%d) – sprawdź, czy to nowe części:"
                    % len(nowe_nieuzywane))
                for f in nowe_nieuzywane:
                    out("    " + f)
                    wiersze.append(["nowy nieużywany", f])
            uzywane_a = set(ra["used"])
            zmienione_uzywane = [p for p in w["zmienione"] if p in uzywane_a]
            out("  zmienione pliki używane przez konfigurator: %d z %d" % (len(zmienione_uzywane), len(w["zmienione"])))

        if arg.geometria:
            stl = [(p, p) for p in w["zmienione"] if p.lower().endswith(".stl")]
            stl += [(p, q) for p, q, _ in w["podobne"] if p.lower().endswith(".stl")]
            if stl:
                out()
                out("Geometria zmienionych STL (objętość cm3, wymiary bryły mm, błędy siatki: otwarte+nierozm.+odwr.):")
            for i, (p, q) in enumerate(stl, 1):
                try:
                    ga = geometria(a.wypakuj(p, Path(tmp) / "a"))
                    gb = geometria(b.wypakuj(q, Path(tmp) / "b"))
                except Exception as e:  # uszkodzony albo pusty STL nie zatrzymuje raportu
                    out("  [%d/%d] %s\n      nieczytelny: %s" % (i, len(stl), q, e))
                    continue
                zm = max(abs(x - y) for x, y in zip(ga["wymiary"], gb["wymiary"]))
                out("  [%d/%d] %s\n      %.3f → %.3f cm3 (%+.2f %%), wymiary %s → %s (max %.2f mm), błędy %d → %d,"
                    " trójkąty %d → %d" % (i, len(stl), q, ga["cm3"], gb["cm3"],
                                           100 * (gb["cm3"] - ga["cm3"]) / ga["cm3"] if ga["cm3"] else 0,
                                           ga["wymiary"], gb["wymiary"], zm, ga["bledy"], gb["bledy"],
                                           ga["trojkaty"], gb["trojkaty"]))
                wiersze.append(["geometria", q, ga["cm3"], gb["cm3"], round(zm, 3), ga["bledy"], gb["bledy"]])
                shutil.rmtree(Path(tmp) / "a", ignore_errors=True)
                shutil.rmtree(Path(tmp) / "b", ignore_errors=True)

    baza = raport / ("porownanie_%s_%s" % (nazwa(arg.stara), nazwa(arg.nowa)))
    Path(str(baza) + ".txt").write_text("\n".join(linie) + "\n", encoding="utf-8")
    with open(Path(str(baza) + ".csv"), "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f, delimiter=";").writerows([["status", "plik", "nowy plik / dane"]] + wiersze)
    print("\nRaport: %s (.txt, .csv)" % baza)


if __name__ == "__main__":
    main()
