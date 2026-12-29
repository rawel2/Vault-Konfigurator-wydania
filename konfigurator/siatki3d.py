"""Uproszczone siatki części VAULT dla okna Wizualizacja 3D.

Pliki STL modułów mają ~1 mln trójkątów (50–80 MB), więc przeglądarka dostaje wersję uproszczoną metodą skupiania
wierzchołków (vertex clustering): wierzchołki w tej samej komórce siatki zlewają się w jeden (średnia), trójkąty
zdegenerowane i powtórzone znikają. Komórka jest dobierana do budżetu trójkątów: drobne części i fronty dostają
gęstą siatkę (gładkie otwory), duże moduły – ok. 2 mm.

Fronty dostają też opis (meta): pogłębienia śrub (r 5 mm, w nie wchodzą zaślepki Facade Cap) i wnękę etykiety –
okno 3D wstawia w nie zaślepki i etykietę.

Pamięć podręczna: siatki_cache/ w folderze programu (klucz: wersja + ścieżka względem biblioteki + rozmiar pliku).
To pochodne plików USSA (licencja osobista) – nie trafiają do gita, wydania ani kopii (.gitignore, wydanie.py, kopia.py).

Format odpowiedzi (little endian): b"VSM2", liczba wierzchołków, liczba trójkątów, długość opisu (uint32),
opis JSON (UTF-8, dopełniony spacjami do wielokrotności 4), wierzchołki float32 × 3, indeksy uint32 × 3 –
współrzędne jak w pliku STL (mm).
"""
import hashlib
import json
import re
import struct
import threading
from pathlib import Path

import numpy as np

import druk

TU = Path(__file__).resolve().parent
CACHE = TU / "siatki_cache"
WERSJA = 5           # zmiana algorytmu = nowa wersja (stare pliki w pamięci są pomijane)
BUDZET = 120_000     # trójkątów na część (najwyżej)
BUDZET_DUZE = 300_000  # części ponad 250 mm (moduły i dachy L, XL) – żebra ścian bocznych bez szarpania
KOMORKA_MIN = 0.35   # mm – najgęstsza siatka (drobne części, fronty)
R_SRUBY = 5.0        # promień pogłębienia śruby frontu = zaślepka Facade Cap (Ø 9,8 mm)


def uprosc(trojkaty, kom):
    """(N, 3, 3) float32, bok komórki [mm] -> (wierzchołki (V, 3) float32, indeksy (T, 3) uint32)."""
    v = trojkaty.reshape(-1, 3).astype(np.float64)
    lo = v.min(axis=0)
    q = np.floor((v - lo) / kom).astype(np.int64)
    n = q.max(axis=0) + 1
    klucz = (q[:, 0] * n[1] + q[:, 1]) * n[2] + q[:, 2]
    _, inv = np.unique(klucz, return_inverse=True)
    inv = inv.ravel()
    licz = np.bincount(inv).astype(np.float64)
    wierz = np.stack([np.bincount(inv, weights=v[:, k]) / licz for k in range(3)], axis=1)
    t = inv.reshape(-1, 3)
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    # ten sam trójkąt z obu stron (cienkie ścianki zlane w jedną) albo powtórzony – zostaje jeden
    _, pierwsze = np.unique(np.sort(t, axis=1), axis=0, return_index=True)
    t = t[np.sort(pierwsze)]
    # wierzchołki bez trójkątów out, numeracja od nowa
    uzyte, nowe = np.unique(t, return_inverse=True)
    return wierz[uzyte].astype(np.float32), nowe.reshape(-1, 3).astype(np.uint32)


def uprosc_budzet(trojkaty, budzet=None):
    """Najgęstsza siatka, która mieści się w budżecie trójkątów. Duże części (moduły L, XL – ponad 250 mm) dostają
    większy budżet, a części leżące w pliku pod kątem (L i L² pod 45°, XL pod 42,8°) są upraszczane po wyprostowaniu:
    siatka komórek wzdłuż osi pliku tnie ukośne ściany w schodki (zgłoszenie użytkownika 2026-10-27, obudowy L 2F/4F)."""
    rozmiar = float(np.ptp(trojkaty.reshape(-1, 3), axis=0).max())
    if budzet is None:
        budzet = BUDZET_DUZE if rozmiar > 250 else BUDZET
    kat = _prostowanie(trojkaty.reshape(-1, 3)[:, :2].astype(np.float64)) if len(trojkaty) > budzet else 0.0
    if abs(np.degrees(kat)) > 0.5:
        sr = trojkaty.reshape(-1, 3)[:, :2].astype(np.float64).mean(axis=0)
        c, s = np.cos(-kat), np.sin(-kat)
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        t = (trojkaty.reshape(-1, 3).astype(np.float64) - [sr[0], sr[1], 0]) @ R.T
        w, i = _uprosc_budzet(t.reshape(-1, 3, 3), budzet, rozmiar)
        w = w.astype(np.float64) @ R + [sr[0], sr[1], 0]  # z powrotem do układu pliku (R ortogonalna: R⁻¹ = Rᵀ)
        return w.astype(np.float32), i
    return _uprosc_budzet(trojkaty, budzet, rozmiar)


def _uprosc_budzet(trojkaty, budzet, rozmiar):
    if len(trojkaty) <= budzet:
        kom = KOMORKA_MIN
    else:  # punkt startowy z proporcji: liczba trójkątów maleje mniej więcej z kwadratem komórki
        kom = max(KOMORKA_MIN, rozmiar / 400)
    while True:
        w, i = uprosc(trojkaty, kom)
        if len(i) <= budzet:
            return w, i
        kom *= max(1.15, (len(i) / budzet) ** 0.5 * 1.05)  # liczba trójkątów ~ 1 / komórka²


def opis_frontu(trojkaty):
    """Pogłębienia śrub (r 5 mm) poza wnęką etykiety i sama wnęka – w układzie pliku STL.
    Zewnętrzna strona frontu to Z max (tam są pogłębienia), wnęka etykiety ma dno ~2 mm pod nią."""
    t = trojkaty.astype(np.float64)
    hi = t.reshape(-1, 3).max(axis=0)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    pole = np.linalg.norm(n, axis=1) / 2
    n /= np.maximum(2 * pole[:, None], 1e-12)
    c = t.mean(axis=1)
    # ściany otworów przy zewnętrznej powierzchni: normalna pozioma wskazuje oś otworu – głosowanie na środki
    m = (np.abs(n[:, 2]) < 0.3) & (c[:, 2] > hi[2] - 4.5)
    nxy = n[m, :2] / np.maximum(np.linalg.norm(n[m, :2], axis=1, keepdims=True), 1e-9)
    q = np.round((c[m, :2] + R_SRUBY * nxy) / 0.5).astype(int)
    klucz, odw = np.unique(q, axis=0, return_inverse=True)
    glosy = np.bincount(odw.ravel(), weights=pole[m])
    otwory = []
    for k in np.argsort(-glosy):
        if glosy[k] < 0.3 * 2 * np.pi * R_SRUBY * 3.5 * 0.35:  # ~1/3 ściany pogłębienia
            break
        p = klucz[k] * 0.5
        if all(np.hypot(*(p - o)) > 4 for o in otwory):
            otwory.append(p)
    d = (n[:, 2] > 0.9) & (c[:, 2] < hi[2] - 1.5) & (c[:, 2] > hi[2] - 2.6)
    wneka = None
    if pole[d].sum() > 300:
        pd = c[d]
        wneka = [float(pd[:, 0].min()), float(pd[:, 1].min()), float(pd[:, 0].max()), float(pd[:, 1].max())]
    pod = lambda p: wneka and wneka[0] - 1 <= p[0] <= wneka[2] + 1 and wneka[1] - 1 <= p[1] <= wneka[3] + 1
    # wycięcia w krawędzi Y min (front skrzynki: miejsce zamka; w oknie 3D front jest obrócony, więc to góra):
    # paski X po 1 mm, w których materiał zaczyna się wyżej niż 3 mm nad krawędzią
    lo = t.reshape(-1, 3).min(axis=0)
    pk = np.concatenate([t.reshape(-1, 3), c])
    x = np.floor(pk[:, 0] - lo[0]).astype(int)
    dol = np.full(x.max() + 1, np.inf)
    np.minimum.at(dol, x, pk[:, 1] - lo[1])
    wyc, s = [], None
    for i, m_ in enumerate(list(dol > 3) + [False]):
        if m_ and s is None:
            s = i
        if not m_ and s is not None:
            if i - s >= 15:
                wyc.append([float(lo[0] + (s + i) / 2), float(lo[1])])
            s = None
    return {"z": float(hi[2]), "zaslepki": [[float(p[0]), float(p[1])] for p in otwory if not pod(p)], "etykieta": wneka,
            "zamki": wyc}


def _prostowanie(xy, wys=None):
    """Kąt obrotu w XY, który kładzie przekrój części prosto: najmniejszy prostokąt otaczający; z dwóch ułożeń
    (θ, θ+90°) to, którego wysokość jest bliższa wys (mm), a bez wys – szersze."""
    p = xy[:: max(1, len(xy) // 20000)]
    p = p - p.mean(axis=0)

    def wym(a):
        c, s = np.cos(-a), np.sin(-a)
        x, y = p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c
        return np.ptp(x), np.ptp(y)
    katy = np.radians(np.arange(0, 90, 1.0))
    best = katy[np.argmin([np.prod(wym(a)) for a in katy])]
    drobne = best + np.radians(np.arange(-1, 1.0001, 0.05))
    best = drobne[np.argmin([np.prod(wym(a)) for a in drobne])]
    norm = lambda a: (a + np.pi / 2) % np.pi - np.pi / 2
    kand = [norm(best), norm(best + np.pi / 2)]
    if wys:
        return min(kand, key=lambda a: abs(wym(a)[1] - wys))
    return max(kand, key=lambda a: wym(a)[0] / max(wym(a)[1], 1e-6))


def szczeliny_modulu(trojkaty, wys, krok=0.5):
    """Szczeliny 8 × 18 mm na blokady prowadnic (Runner Stopper) w ścianach bocznych modułu szuflad.
    Zwraca środki szczelin na zewnętrznej powierzchni ściany – w układzie pliku STL."""
    from collections import deque
    t = trojkaty.astype(np.float64)
    m = t.reshape(-1, 3)[:, :2].mean(axis=0)
    th = _prostowanie(t.reshape(-1, 3)[:, :2], wys)
    c, s = np.cos(-th), np.sin(-th)
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    T = (t - [m[0], m[1], 0]) @ R.T
    lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    pole = np.linalg.norm(n, axis=1) / 2
    n /= np.maximum(2 * pole[:, None], 1e-12)
    rng = np.random.default_rng(0)
    wynik = []
    for strona, gr in ((-1, lo[0]), (1, hi[0])):
        sel = (n[:, 0] * strona > 0.9) & (np.abs(T[:, :, 0].mean(1) - gr) < 1.5)
        tr, a = T[sel], pole[sel]
        if not len(tr):
            continue
        # pokrycie ściany: punkty losowane na trójkątach (~16 na mm²) + wierzchołki, siatka krok × krok
        ile = np.clip((a / (krok / 2) ** 2).astype(int), 3, 4000)
        pts = [tr.reshape(-1, 3)]
        for k in np.unique(ile):
            g = tr[ile == k]
            r = rng.random((len(g), k, 2))
            r = np.where(r.sum(-1, keepdims=True) > 1, 1 - r, r)
            pts.append((g[:, None, 0] + r[..., :1] * (g[:, None, 1] - g[:, None, 0]) + r[..., 1:] * (g[:, None, 2] - g[:, None, 0])).reshape(-1, 3))
        pts = np.concatenate(pts)
        ij = np.floor((pts[:, 1:] - lo[1:]) / krok).astype(int)
        H, W = int((hi[1] - lo[1]) / krok) + 2, int((hi[2] - lo[2]) / krok) + 2
        pok = np.zeros((H, W), bool)
        pok[ij[:, 0], ij[:, 1]] = True
        # dziury = puste komórki niepołączone z brzegiem
        zew = np.zeros_like(pok)
        q = deque([(i, j) for i in range(H) for j in (0, W - 1)] + [(i, j) for j in range(W) for i in (0, H - 1)])
        while q:
            i, j = q.popleft()
            if 0 <= i < H and 0 <= j < W and not pok[i, j] and not zew[i, j]:
                zew[i, j] = True
                q.extend(((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)))
        dz = ~pok & ~zew
        odw = np.zeros_like(dz)
        for i0, j0 in zip(*np.nonzero(dz)):
            if odw[i0, j0]:
                continue
            kom, q = [], deque([(i0, j0)])
            odw[i0, j0] = True
            while q:
                i, j = q.popleft()
                kom.append((i, j))
                for i2, j2 in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                    if 0 <= i2 < H and 0 <= j2 < W and dz[i2, j2] and not odw[i2, j2]:
                        odw[i2, j2] = True
                        q.append((i2, j2))
            kom = np.array(kom)
            wy, wz = (np.ptp(kom[:, 0]) + 1) * krok, (np.ptp(kom[:, 1]) + 1) * krok
            if 4 < wy < 12 and 12 < wz < 24:  # szczelina pozioma 8 × 18 mm
                p = np.array([gr, kom[:, 0].mean() * krok + lo[1], kom[:, 1].mean() * krok + lo[2]])
                raw = R.T @ p + [m[0], m[1], 0]  # z powrotem do układu pliku
                wynik.append([round(float(x), 2) for x in raw])
    return wynik


def _plik_cache(rel, rozmiar):
    h = hashlib.sha1(f"{WERSJA}|{rel}|{rozmiar}".encode("utf-8")).hexdigest()[:20]
    return CACHE / f"v{WERSJA}_{h}.vsm"


_posprzatane = False


def _sprzataj():
    """Usuwa z pamięci podręcznej siatki starszych wersji algorytmu (raz na uruchomienie serwera)."""
    global _posprzatane
    if _posprzatane:
        return
    _posprzatane = True
    for f in CACHE.glob("*.vsm"):
        if not f.name.startswith(f"v{WERSJA}_"):
            f.unlink(missing_ok=True)


def opis(rel, trojkaty):
    """Opis części dla okna 3D: fronty – zaślepki, etykieta, zamki; moduły szuflad – szczeliny na blokady prowadnic."""
    if re.search(r"facade(?! cap)", rel, re.I):
        return opis_frontu(trojkaty)
    m = re.search(r"^01\. DRAWERS/.*module (\d)f ?\.stl$", rel, re.I)
    if m:
        return {"stopery": szczeliny_modulu(trojkaty, 48 * int(m.group(1)) + 9)}
    return {}


_LICZENIE = threading.Lock()  # przeglądarka prosi o kilka plików naraz – upraszczanie po jednym (pamięć, komputer nie zamiera)


def siatka(rel):
    """Bajty uproszczonej siatki pliku rel (ścieżka względem biblioteki); liczy przy pierwszym użyciu."""
    p = druk.plik_w_korzeniu(rel)
    cel = _plik_cache(rel, p.stat().st_size)
    if cel.is_file():
        return cel.read_bytes()
    with _LICZENIE:
        return _policz(rel, p, cel)


def _policz(rel, p, cel):
    if cel.is_file():
        return cel.read_bytes()
    trojkaty = druk.wczytaj_stl(p)
    wierz, idx = uprosc_budzet(trojkaty)
    meta = opis(rel, trojkaty)
    mb = json.dumps(meta).encode("utf-8")
    mb += b" " * (-len(mb) % 4)
    dane = b"VSM2" + struct.pack("<III", len(wierz), len(idx), len(mb)) + mb + wierz.tobytes() + idx.tobytes()
    CACHE.mkdir(exist_ok=True)
    _sprzataj()
    tymczasowy = cel.with_suffix(".tmp")
    tymczasowy.write_bytes(dane)
    tymczasowy.replace(cel)
    return dane


if __name__ == "__main__":  # python siatki3d.py "01. DRAWERS/.../S4 Module 1f.stl" – próba upraszczania
    import sys
    import time
    sys.stdout.reconfigure(encoding="utf-8")
    for rel in sys.argv[1:]:
        t0 = time.time()
        tr_ = druk.wczytaj_stl(druk.plik_w_korzeniu(rel))
        w, i = uprosc_budzet(tr_)
        meta = opis(rel, tr_)
        print(f"{rel}: {len(tr_)} -> {len(i)} trójkątów, {time.time() - t0:.1f} s, {meta}")
