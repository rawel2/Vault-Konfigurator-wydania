"""Naprawia siatki STL biblioteki VAULT i zapisuje kopię biblioteki z naprawionymi plikami. Pozostałe pliki (PDF itd.)
są kopiowane bez zmian. Dwie metody (--metoda):
  windows – usługa Windows „3D Model Repair” (API Windows.Graphics.Printing3D), ta sama, której używa Bambu Studio
            w „Napraw model” (Windows 10/11, Netfabb firmy Microsoft); domyślna w Windows,
  numpy   – własna naprawa samym numpy (tools/napraw_numpy.py), dużo szybsza; domyślna w macOS i Linuksie.

    python tools/napraw_stl.py                            – z biblioteki w ustawieniach do folderu obok (<biblioteka>_naprawione)
    python tools/napraw_stl.py "D:\\...\\vault2" "D:\\...\\vault3"  – wskazane foldery
    python tools/napraw_stl.py --wszystkie                – naprawiaj też pliki bez wykrytych błędów (domyślnie kopiowane 1:1)
    python tools/napraw_stl.py --procesy 1                – liczba równoległych procesów (domyślnie 2; duże pliki zajmują kilka GB)
    python tools/napraw_stl.py --tylko "S1F Facade"       – tylko pliki, których ścieżka zawiera tekst (można kilka razy)
    python tools/napraw_stl.py --pomin XL                 – pomiń pliki STL z tekstem w ścieżce (moduły XL: 7 mln trójkątów,
                                                            i ~1,5 h naprawy każdy usługą Windows – gdy nie drukujesz XL)
    python tools/napraw_stl.py --metoda numpy             – metoda naprawy: auto (domyślnie), windows albo numpy

Metoda windows: tylko Windows 10/11, wymaga pakietów: pip install winrt-runtime winrt-Windows.Graphics.Printing3D winrt-Windows.Foundation
winrt-Windows.Foundation.Collections winrt-Windows.Storage.Streams (instalowane same przy pierwszym uruchomieniu).

Przebieg dla każdego STL: sprawdzenie siatki jak w sprawdz_stl.py (otwarte / nierozmaitościowe krawędzie, odwrócone ściany);
plik bez błędów jest kopiowany bez zmian, plik z błędami jest zapisywany jako 3MF w pamięci, wczytywany przez
Printing3D3MFPackage, naprawiany (`Printing3DModel.RepairAsync`) i zapisywany jako binarny STL (normalne liczone na nowo).
Naprawa zbudowanej w pamięci siatki (bez pakietu 3MF) kończy się błędem E_INVALIDARG/E_FAIL – stąd droga przez 3MF,
tak samo jak w PrusaSlicer/Bambu Studio (FixModelByWin10.cpp).
Wynik usługi jest poprawny po indeksach, ale w dużych plikach (moduły XL, 7 mln trójkątów) zostawia kilkadziesiąt par
wierzchołków o identycznym położeniu pod różnymi indeksami; STL nie ma indeksów, więc po zapisie zlewałyby się w jeden
i dawały krawędzie nierozmaitościowe (to te „nadal błędy”, które pokazuje też Bambu Studio). `rozsun()` odsuwa takie
wierzchołki o ≤ 0,002 mm w stronę sąsiadów przed zapisem – siatka zostaje zamknięta, kształt bez zmian.

Wynik: <cel>\\napraw_stl.csv (plik, trójkąty przed/po, błędy przed/po, czas) i napraw_stl.json (pamięć: ścieżka + rozmiar,
więc ponowne uruchomienie pomija gotowe pliki). Pliki naprawione mają w nagłówku STL „VAULT naprawione (Windows Printing3D)”
albo „VAULT naprawione (numpy)”. Przed naprawą każdego pliku z błędami pojawia się wiersz „naprawiam: …”.
"""
import argparse
import asyncio
import csv
import io
import json
import shutil
import subprocess
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

# na poziomie modułu, nie w main(): procesy robocze (spawn) importują moduł bez main(), a wyjście
# przekierowane do pliku ma w Windows cp1250 – „²” w nazwie pliku przerywało naprawę (2026-11-24)
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ustawienia  # noqa: E402
from jezyk import biezacy, tr  # noqa: E402
from sprawdz_stl import TRI, ma_bledy, sprawdz, wczytaj_trojkaty  # noqa: E402

# przedział wersji: nowa główna wersja pywinrt nie wejdzie bez sprawdzenia (2026-11-09; sprawdzone 4.0.3)
PAKIETY = [p + ">=2,<5" for p in ("winrt-runtime", "winrt-Windows.Graphics.Printing3D", "winrt-Windows.Foundation",
                                  "winrt-Windows.Foundation.Collections", "winrt-Windows.Storage.Streams")]
NAGLOWKI = {"windows": b"VAULT naprawione (Windows Printing3D)", "numpy": b"VAULT naprawione (numpy)"}
LOG = "napraw_stl.json"
CSV = "napraw_stl.csv"

CT = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
RELS = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')


def zainstaluj_winrt():
    try:
        import winrt.windows.graphics.printing3d  # noqa: F401
        import winrt.windows.storage.streams  # noqa: F401
        return True
    except ImportError:
        pass
    print(tr("Instaluję pakiety winrt ({pakiety})…", pakiety=", ".join(PAKIETY)), flush=True)
    kod = subprocess.call([sys.executable, "-m", "pip", "install", "--quiet", *PAKIETY])
    if kod:
        print(tr("Nie udało się zainstalować pakietów winrt – zainstaluj ręcznie: {polecenie}",
                 polecenie="pip install " + " ".join(f"\"{p}\"" for p in PAKIETY)))
        return False
    return True


def indeksuj(v):
    """Trójkąty (n,3,3) → unikalne wierzchołki (m,3) i indeksy (n,3); łączenie przy dokładnie równych współrzędnych."""
    pkt = np.ascontiguousarray(v.reshape(-1, 3) + np.float32(0))  # +0 zamienia -0.0 na 0.0
    klucze = pkt.view(np.dtype((np.void, 12))).ravel()
    uniq, idx = np.unique(klucze, return_inverse=True)
    wierz = np.ascontiguousarray(uniq.view(np.float32).reshape(-1, 3))
    return wierz, np.ascontiguousarray(idx.reshape(-1, 3).astype(np.uint32))


def xml_modelu(wierz, tri):
    czesci = ['<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
              'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources><object id="1" type="model"><mesh><vertices>\n']
    w = io.StringIO()
    np.savetxt(w, wierz, fmt='<vertex x="%.9g" y="%.9g" z="%.9g"/>')
    czesci.append(w.getvalue())
    czesci.append("</vertices><triangles>\n")
    w = io.StringIO()
    np.savetxt(w, tri, fmt='<triangle v1="%d" v2="%d" v3="%d"/>')
    czesci.append(w.getvalue())
    czesci.append('</triangles></mesh></object></resources><build><item objectid="1"/></build></model>')
    return "".join(czesci)


def paczka_3mf(wierz, tri):
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("_rels/.rels", RELS)
        z.writestr("3D/3dmodel.model", xml_modelu(wierz, tri))
    return bio.getvalue()


def z_siatki(m):
    """Siatka Printing3DMesh po wczytaniu z pakietu: położenia double ×3, indeksy uint32 ×3 (jak w FixModelByWin10.cpp)."""
    import winrt.windows.graphics.printing3d as p3

    d1, d2 = m.vertex_positions_description, m.triangle_indices_description
    if d1.format != p3.Printing3DBufferFormat.PRINTING_3D_DOUBLE or d1.stride != 3:
        raise RuntimeError("nieobsługiwany format wierzchołków %s/%s" % (d1.format, d1.stride))
    if d2.format != p3.Printing3DBufferFormat.PRINTING_3D_UINT or d2.stride != 3:
        raise RuntimeError("nieobsługiwany format trójkątów %s/%s" % (d2.format, d2.stride))
    nw, nt = m.vertex_count, m.index_count
    wierz = np.frombuffer(bytes(memoryview(m.get_vertex_positions()).cast("B")), dtype=np.float64)[: nw * 3].reshape(-1, 3)
    tri = np.frombuffer(bytes(memoryview(m.get_triangle_indices()).cast("B")), dtype=np.uint32)[: nt * 3].reshape(-1, 3)
    return wierz.copy(), tri.astype(np.int64)


async def napraw_async(dane):
    import winrt.windows.graphics.printing3d as p3
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    strumien = InMemoryRandomAccessStream()
    dw = DataWriter(strumien)
    dw.write_bytes(dane)
    await dw.store_async()
    await dw.flush_async()
    dw.detach_stream()
    strumien.seek(0)
    pakiet = await p3.Printing3D3MFPackage.load_async(strumien)
    model = await pakiet.load_model_from_package_async(strumien)
    await model.repair_async()
    siatki = [z_siatki(m) for m in model.meshes]
    wierz = np.concatenate([s[0] for s in siatki])
    off = np.cumsum([0] + [len(s[0]) for s in siatki[:-1]])
    tri = np.concatenate([s[1] + o for s, o in zip(siatki, off)])
    return wierz, tri


def rozsun(wierz, tri, delta=0.002, przebiegi=6):
    """Wierzchołki o identycznym położeniu (po zaokrągleniu do float32), ale różnych indeksach, odsuwa o ≤ `delta` mm
    w stronę środka sąsiadów, żeby po zapisie do STL (bez indeksów) nie zlały się w jeden wierzchołek (XL5²: 48 par →
    49 krawędzi nierozmaitościowych). Powtarza z mniejszym krokiem, gdy przesunięty wierzchołek trafi na inny (zupa
    mikrotrójkątów – sąsiedzi co 0,001 mm). Zwraca (wierzchołki float64, liczba przesuniętych)."""
    razem = 0
    for k in range(przebiegi):
        wierz, n = _rozsun_raz(wierz, tri, delta / 2 ** k)
        razem += n
        if n == 0:
            break
    return wierz, razem


def _rozsun_raz(wierz, tri, delta):
    _, inv, cnt = np.unique(wierz.astype(np.float32), axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    zbiezne = np.nonzero(cnt[inv] > 1)[0]
    if not len(zbiezne):
        return wierz, 0
    w = wierz.copy()
    tk = tri[np.isin(tri, zbiezne).any(1)]  # tylko trójkąty zbieżnych wierzchołków (kilkadziesiąt z milionów)
    for i in zbiezne:
        wiersze = tk[(tk == i).any(1)]
        sasiedzi = np.unique(wiersze[wiersze != i])
        sasiedzi = sasiedzi[inv[sasiedzi] != inv[i]]  # bez bliźniaków w tym samym miejscu
        if not len(sasiedzi):
            continue
        odleglosci = np.linalg.norm(wierz[sasiedzi] - wierz[i], axis=1)
        d = wierz[sasiedzi].mean(0) - wierz[i]
        if np.linalg.norm(d) < odleglosci.min() / 10:  # symetryczny wachlarz – środek sąsiadów wypada w wierzchołku
            d = wierz[sasiedzi[odleglosci.argmax()]] - wierz[i]
        dl = np.linalg.norm(d)
        if dl == 0:
            continue
        w[i] = wierz[i] + d / dl * min(delta, odleglosci.min() / 3)
    return w, len(zbiezne)


def oczysc(wierz, tri):
    """Po zaokrągleniu do float32: łączy identyczne wierzchołki, usuwa trójkąty zdegenerowane i zdublowane."""
    wierz, tri = indeksuj(wierz[tri])
    f = tri.astype(np.int64)
    ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    klucz = np.ascontiguousarray(np.sort(f, axis=1)).view(np.dtype((np.void, 24))).ravel()
    _, pierwszy = np.unique(klucz, return_index=True)
    zostaw = np.zeros(len(f), bool)
    zostaw[pierwszy] = True
    return wierz, f[zostaw & ok]


def zapisz_stl(p, wierz, tri, naglowek=NAGLOWKI["windows"]):
    v = wierz[tri]  # (n,3,3)
    a = (v[:, 1] - v[:, 0]).astype(np.float64)
    b = (v[:, 2] - v[:, 0]).astype(np.float64)
    n = np.cross(a, b)
    dl = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, dl, out=np.zeros_like(n), where=dl > 0)
    dane = np.zeros(len(tri), dtype=TRI)
    dane["n"] = n
    dane["v"] = v
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "wb") as f:
        f.write(naglowek.ljust(80, b"\0"))
        f.write(len(tri).to_bytes(4, "little"))
        f.write(dane.tobytes())
    tmp.replace(p)


def _bez_zmian(src, dst, przed, t0, powod):
    """Naprawa się nie udała – w celu zostaje oryginał (status „nadal błędy”, powód w dzienniku)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return {"status": "nadal błędy", "przed": przed, "po": przed, "metoda": "numpy", "pominieto": powod,
            "s": round(time.time() - t0, 1)}


def napraw_plik(src, dst, wszystkie, metoda="windows"):
    """Jeden plik STL: sprawdzenie, ewentualna naprawa, zapis. Zwraca słownik do dziennika."""
    t0 = time.time()
    try:
        przed = sprawdz(src)
        if not wszystkie and not ma_bledy(przed):
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            return {"status": "kopia", "przed": przed, "po": przed, "s": round(time.time() - t0, 1)}
        # wynik pliku pojawia się dopiero po naprawie (XL usługą Windows ~1,5 h) – bez tego licznik długo stoi na 0
        print("    " + tr("naprawiam: {plik} ({trojkaty} trójkątów, {bledy})", plik=src.name, trojkaty=przed["trojkaty"],
                          bledy=bledy_txt(przed)), flush=True)
        wierz, tri = indeksuj(wczytaj_trojkaty(src))
        # Pliki USSA leżą 1–28 m od początku układu (eksport z dużej sceny), a float32 ma tam krok 0,001–0,002 mm –
        # mikrotrójkąty z naprawy zlewałyby się przy zapisie STL (XL5²: 51 nowych złych krawędzi). Naprawiony plik
        # jest więc zapisywany ze środkiem bryły otaczającej w (0,0,0); wymiary i kształt bez zmian.
        srodek = (wierz.min(0).astype(np.float64) + wierz.max(0).astype(np.float64)) / 2
        if metoda == "numpy":
            import napraw_numpy
            bryla = wierz.max(0).astype(np.float64) - wierz.min(0)
            try:
                wierz, tri = napraw_numpy.napraw(wierz.astype(np.float64) - srodek, tri.astype(np.int64), log=lambda t: None)
            except napraw_numpy.ZaDuzoWad as e:
                return _bez_zmian(src, dst, przed, t0, str(e))
        else:
            dane = paczka_3mf(wierz.astype(np.float64) - srodek, tri)
            del wierz, tri
            wierz, tri = asyncio.run(napraw_async(dane))
            del dane
        wierz, rozsuniete = rozsun(wierz, tri)
        wierz, tri = oczysc(wierz.astype(np.float32), tri)
        # metoda numpy: w zupie mikrotrójkątów (krawędzie 0,00001 mm – M4 4F, skrzynka S6 4F) zaokrąglenie do float32
        # potrafi zlać albo odwrócić kilka trójkątów – wtedy jeszcze raz naprawa już zaokrąglonej siatki
        for _ in range(3 if metoda == "numpy" else 0):
            if napraw_numpy.bledy(tri.astype(np.int64)) == (0, 0):
                break
            wierz, tri = napraw_numpy.napraw(wierz.astype(np.float64), tri.astype(np.int64), log=lambda t: None)
            wierz, n = rozsun(wierz, tri)
            rozsuniete += n
            wierz, tri = oczysc(wierz.astype(np.float32), tri)
        # metoda numpy nie może dać pliku gorszego od oryginału: wynik z błędami albo o innych wymiarach → oryginał bez zmian
        if metoda == "numpy" and np.abs((wierz.max(0) - wierz.min(0)).astype(np.float64) - bryla).max() > 0.01:
            return _bez_zmian(src, dst, przed, t0, "wymiary bryły zmieniłyby się")
        zapisz_stl(dst, wierz, tri, NAGLOWKI[metoda])
        del wierz, tri
        po = sprawdz(dst)
        if metoda == "numpy" and ma_bledy(po):
            return _bez_zmian(src, dst, przed, t0, bledy_txt(po))
        return {"status": "naprawiono" if not ma_bledy(po) else "nadal błędy", "przed": przed, "po": po,
                "metoda": metoda, "przesuniecie": [round(float(x), 3) for x in srodek], "rozsuniete": rozsuniete,
                "s": round(time.time() - t0, 1)}
    except Exception as e:  # noqa: BLE001
        return {"status": "błąd", "blad": "%s: %s" % (type(e).__name__, e), "s": round(time.time() - t0, 1)}


def _zadanie(args):
    src, dst, wszystkie, metoda = args
    return src, napraw_plik(src, dst, wszystkie, metoda)


def status_txt(s):
    """Status z dziennika (zawsze po polsku – po nim działa wznawianie) w języku konsoli."""
    return {"naprawiono": tr("naprawiono"), "kopia": tr("kopia"), "nadal błędy": tr("nadal błędy"), "błąd": tr("błąd")}.get(s, s)


def bledy_txt(r):
    if not r:
        return ""
    return tr("otw {o}, nierozm {n}, odwr {r}", o=r["otwarte"], n=r["nierozmaitosciowe"], r=r["odwrocone"])


def main():
    # opcje po polsku i po angielsku (jak w vault_stl_repair.py) – stąd dest
    ap = argparse.ArgumentParser(description=tr("Naprawa siatek STL biblioteki VAULT"))
    ap.add_argument("zrodlo", nargs="?", help=tr("folder biblioteki (domyślnie z ustawienia.json)"))
    ap.add_argument("cel", nargs="?", help=tr("folder docelowy (domyślnie <biblioteka>_naprawione)"))
    ap.add_argument("--wszystkie", "--all", dest="wszystkie", action="store_true", help=tr("naprawiaj też pliki bez wykrytych błędów"))
    ap.add_argument("--procesy", "--workers", dest="procesy", type=int, default=2,
                    help=tr("liczba równoległych procesów (domyślnie 2; duże pliki zajmują kilka GB)"))
    ap.add_argument("--tylko", "--only", dest="tylko", action="append", default=[], help=tr("tylko ścieżki zawierające tekst"))
    ap.add_argument("--pomin", "--skip", dest="pomin", action="append", default=[],
                    help=tr("pomiń pliki STL, których ścieżka zawiera tekst (np. --pomin XL)"))
    ap.add_argument("--metoda", "--method", dest="metoda", choices=["auto", "windows", "numpy"], default="auto",
                    help=tr("metoda naprawy: windows (usługa Windows 10/11), numpy (własna, każdy system); "
                            "auto = windows w Windows, numpy w innych systemach"))
    a = ap.parse_args()
    metoda = a.metoda if a.metoda != "auto" else ("windows" if sys.platform == "win32" else "numpy")
    if metoda == "windows":
        if sys.platform != "win32":
            print(tr("Metoda windows działa tylko w Windows 10/11 (usługa naprawy siatek jest częścią systemu) – użyj --metoda numpy."))
            return 2
        if not zainstaluj_winrt():
            return 2
    zrodlo = Path(a.zrodlo or ustawienia.wczytaj()["biblioteka"]).resolve()
    cel = Path(a.cel).resolve() if a.cel else zrodlo.with_name(zrodlo.name + "_naprawione")
    if not zrodlo.is_dir():
        print(tr("Brak folderu źródłowego: {folder}", folder=zrodlo))
        return 2
    if cel == zrodlo or zrodlo in cel.parents:
        print(tr("Folder docelowy nie może być biblioteką ani leżeć w niej: {folder}", folder=cel))
        return 2
    cel.mkdir(parents=True, exist_ok=True)
    log_p = cel / LOG
    log = json.loads(log_p.read_text(encoding="utf-8")) if log_p.exists() else {}

    pliki = sorted(p for p in zrodlo.rglob("*") if p.is_file())
    if a.tylko:
        pliki = [p for p in pliki if any(t.lower() in p.relative_to(zrodlo).as_posix().lower() for t in a.tylko)]
    stl, inne = [], []
    for p in pliki:
        (stl if p.suffix.lower() == ".stl" else inne).append(p)
    if a.pomin:  # pominięte pliki STL nie trafiają do celu wcale (np. moduły XL, które nie mieszczą się na stole)
        stl = [p for p in stl if not any(t.lower() in p.relative_to(zrodlo).as_posix().lower() for t in a.pomin)]
    for p in inne:
        d = cel / p.relative_to(zrodlo)
        if not d.exists() or d.stat().st_size != p.stat().st_size:
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, d)
    print(tr("Źródło: {folder}", folder=zrodlo))
    print(tr("Cel:    {folder}", folder=cel))
    print(tr("Metoda: {metoda}", metoda=metoda))
    print(tr("Plików STL: {stl}, innych skopiowano: {inne}", stl=len(stl), inne=len(inne)), flush=True)

    do_zrobienia = []
    for p in stl:
        klucz = p.relative_to(zrodlo).as_posix()
        d = cel / p.relative_to(zrodlo)
        wpis = log.get(klucz)
        if wpis and wpis.get("rozmiar") == p.stat().st_size and d.exists() and wpis.get("status") in ("kopia", "naprawiono") \
                and (wpis["status"] == "naprawiono" or not a.wszystkie):
            continue
        do_zrobienia.append((p, d, a.wszystkie, metoda))
    do_zrobienia.sort(key=lambda x: -x[0].stat().st_size)  # największe najpierw – lepiej wypełniają procesy
    print(tr("Do zrobienia: {n} (pominięte gotowe: {gotowe})", n=len(do_zrobienia), gotowe=len(stl) - len(do_zrobienia)), flush=True)

    t0 = time.time()
    nr = 0
    bajty_razem = sum(z[0].stat().st_size for z in do_zrobienia)
    bajty_zrobione = 0
    procesy = max(1, min(a.procesy, len(do_zrobienia) or 1))

    def czas_txt(s):
        s = int(s)
        return "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60)

    def zapisz_log():
        log_p.write_text(json.dumps(log, ensure_ascii=False, indent=0), encoding="utf-8")

    def odnotuj(src, r):
        nonlocal nr, bajty_zrobione
        nr += 1
        klucz = src.relative_to(zrodlo).as_posix()
        r["rozmiar"] = src.stat().st_size
        bajty_zrobione += r["rozmiar"]
        log[klucz] = r
        zapisz_log()
        if r["status"] == "błąd":
            opis = r["blad"]
        elif r["status"] == "kopia":
            opis = tr("bez błędów, skopiowano")
        else:
            opis = tr("{przed} -> {po}, trójkąty {a} -> {b}", przed=bledy_txt(r["przed"]), po=bledy_txt(r["po"]),
                      a=r["przed"]["trojkaty"], b=r["po"]["trojkaty"])
        minelo = time.time() - t0
        # szacunek po bajtach: duże pliki idą pierwsze, więc pod koniec szacunek raczej zawyża niż zaniża
        zostalo = minelo * (bajty_razem - bajty_zrobione) / bajty_zrobione if bajty_zrobione else 0
        print("[%d/%d] %s: %s (%s, %.0f s)" % (nr, len(do_zrobienia), klucz, status_txt(r["status"]), opis, r["s"]), flush=True)
        print("    " + tr("zrobione {nr}, zostało {n} ({proc}% danych), minęło {minelo}, zostało ok. {zostalo}",
                          nr=nr, n=len(do_zrobienia) - nr, proc="%.0f" % (100 * bajty_zrobione / max(bajty_razem, 1)),
                          minelo=czas_txt(minelo), zostalo=czas_txt(zostalo)), flush=True)

    if procesy == 1:
        for src, dst, w, m in do_zrobienia:
            odnotuj(src, napraw_plik(src, dst, w, m))
    else:
        with ProcessPoolExecutor(procesy) as ex:
            for fut in as_completed([ex.submit(_zadanie, z) for z in do_zrobienia]):
                odnotuj(*fut.result())

    # CSV jak lista części: po angielsku przecinek, po polsku i niemiecku średnik (statusy w dzienniku zostają po polsku)
    with open(cel / CSV, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter="," if biezacy() in ("en", "zh") else ";")
        w.writerow([tr("plik"), tr("status"), tr("trójkąty przed"), tr("trójkąty po"), tr("otwarte przed"), tr("nierozm. przed"),
                    tr("odwrócone przed"), tr("otwarte po"), tr("nierozm. po"), tr("odwrócone po"), tr("czas s"), tr("błąd")])
        for klucz in sorted(log):
            r = log[klucz]
            pz, po = r.get("przed") or {}, r.get("po") or {}
            w.writerow([klucz, status_txt(r["status"]), pz.get("trojkaty", ""), po.get("trojkaty", ""), pz.get("otwarte", ""),
                        pz.get("nierozmaitosciowe", ""), pz.get("odwrocone", ""), po.get("otwarte", ""),
                        po.get("nierozmaitosciowe", ""), po.get("odwrocone", ""), r.get("s", ""), r.get("blad", "")])
    statusy = {}
    for r in log.values():
        statusy[r["status"]] = statusy.get(r["status"], 0) + 1
    print(tr("Gotowe w {s} s: {statusy}. Raport: {plik}", s="%.0f" % (time.time() - t0),
             statusy=", ".join("%s %d" % (status_txt(k), v) for k, v in sorted(statusy.items())), plik=cel / CSV))
    # zgoda USSA Design na pochodne tworzone lokalnie – pod warunkiem użytku osobistego
    print(tr("Naprawione pliki są tylko na Twój własny użytek – nie udostępniaj ich ani nie sprzedawaj (licencja USSA Design)."))
    return 1 if statusy.get("błąd") else 0


if __name__ == "__main__":
    sys.exit(main())
