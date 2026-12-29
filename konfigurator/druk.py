"""Przygotowanie wydruku: kopiowanie wybranych plików STL i układanie ich na płytach w plikach 3MF.

Użycie z wiersza poleceń (zlecenie pobrane z konfiguratora):
    python druk.py vault-zlecenie.json

Zwykle wywoływane przez serwer.py po kliknięciu „Przygotuj do druku” w konfiguratorze.
"""
import json
import math
import re
import shutil
import sys
import time
import uuid
import zipfile
from pathlib import Path

import numpy as np

import ustawienia
from jezyk import biezacy as biezacy_jezyk
from jezyk import tr

TU = Path(__file__).resolve().parent
_u = ustawienia.wczytaj()
KORZEN = _u["biblioteka"]  # biblioteka VAULT – ścieżki plików w zleceniu są względem niej
WYJSCIE = _u["wyjscie"]
MAKS_SZTUK = 20_000  # sztuk w jednym zleceniu (duży projekt: kilka tysięcy)
TRI = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])

# Definicje drukarek (obszar dyszy, wysokość, strefy wykluczone) – wspólne z konfiguratorem.
_tekst = (TU / "drukarki.js").read_text(encoding="utf-8")
DRUKARKI = json.loads(_tekst[_tekst.index("{"):_tekst.rindex("}") + 1])


def drukarka(opts):
    """Definicja drukarki ze zlecenia: znany klucz albo własny stół [w, d, h]."""
    if opts.get("printer") in DRUKARKI:
        return DRUKARKI[opts["printer"]]
    w, d, h = (float(x) for x in opts.get("bed", (256, 256, 256)))
    return {"name": f"własna {w:.0f}×{d:.0f}×{h:.0f} mm", "bed": [w, d], "area": [0, 0, w, d], "h": h, "exclude": [], "wrap": []}


def srodek(dr, obszar):
    """Punkt, na którym ląduje środek układu płyty. Zwykły 3MF: środek stołu (slicer centruje import).
    Projekt Bambu Studio (dr["projekt"]) nie jest centrowany, więc środek obszaru układania."""
    if dr.get("projekt"):
        return (obszar[0] + obszar[2]) / 2, (obszar[1] + obszar[3]) / 2
    return dr["bed"][0] / 2, dr["bed"][1] / 2


def obszar_symetryczny(dr, obszar=None):
    """Część obszaru dyszy symetryczna względem środka układu (srodek()).
    Slicer centruje importowaną grupę na środku stołu, więc tylko taki obszar jest pewny."""
    obszar = obszar or dr["area"]
    cx, cy = srodek(dr, obszar)
    x0, y0, x1, y1 = obszar
    hw, hh = min(cx - x0, x1 - cx), min(cy - y0, y1 - cy)
    return [cx - hw, cy - hh, cx + hw, cy + hh]


# ---------------------------------------------------------------- pomocnicze

def bezpieczna_nazwa(s, dl=80):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s).strip(" .")
    return (s or "projekt")[:dl]


def plik_w_korzeniu(rel):
    """Ścieżka względna z konfiguratora -> pełna ścieżka; odrzuca wyjście poza folder projektu."""
    p = (KORZEN / rel).resolve()
    if KORZEN not in p.parents or p.suffix.lower() != ".stl" or not p.is_file():
        raise ValueError(tr("Nieprawidłowy plik: {rel}", rel=rel))
    return p


def wczytaj_stl(p):
    """Zwraca tablicę trójkątów (N, 3, 3) float32."""
    rozmiar = p.stat().st_size
    with open(p, "rb") as f:
        naglowek = f.read(84)
    n = int.from_bytes(naglowek[80:84], "little")
    if 84 + n * 50 == rozmiar:
        return np.fromfile(p, dtype=TRI, offset=84, count=n)["v"]
    tekst = p.read_text(errors="ignore")
    liczby = re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", tekst)
    return np.array(liczby, dtype=np.float32).reshape(-1, 3, 3)


def siatka(trojkaty):
    """Scala wspólne wierzchołki i usuwa zdegenerowane trójkąty -> (wierzchołki, indeksy)."""
    v = np.ascontiguousarray(trojkaty.reshape(-1, 3), dtype=np.float32)
    klucz = v.view(np.dtype((np.void, 12))).ravel()
    uniq, inv = np.unique(klucz, return_inverse=True)
    wierz = uniq.view(np.float32).reshape(-1, 3)
    idx = inv.reshape(-1, 3).astype(np.int64)
    ok = (idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])
    return wierz, idx[ok]


# ---------------------------------------------------------------- płetwy podporowe (prośba użytkownika 2026-12-21, pomysł z VAULTaway)
#
# Wysokie, cienkie części stoją na płycie tak, jak leżą w pliku STL (moduły i podstawy 5–7 na tylnej ściance: do 314 mm
# wysokości przy 51–57 mm grubości) i potrafią się kołysać albo przewrócić pod koniec wydruku. Płetwa = trójkątna ścianka
# 2 mm prostopadła do cienkiej strony, 0,3 mm od powierzchni części (kształt brzegu z przekrojów siatki), połączona z nią
# cienkimi mostkami co 20 mm (do odłamania). Płetwy są dodatkową częścią tego samego obiektu (slicer łączy je z częścią
# i brimem); kopie STL zostają bez zmian.
PLETWY_MIN_H = 150.0   # mm – niższe części bez płetw
PLETWY_PROP = 3.5      # wysokość / grubość, od której część dostaje płetwy (na danej osi)
PLETWA_T = 2.0         # grubość płetwy
PLETWA_SZCZELINA = 0.3 # odstęp płetwy od powierzchni części
PLETWA_WGLAB = 25.0    # płetwa wchodzi najwyżej tyle w obrys części (ściana cofnięta za występem – podstawa M6: ~5 mm)
MOSTEK_CO = 20.0       # odstęp mostków w pionie
MOSTEK_W, MOSTEK_H, MOSTEK_ZAKLADKA = 1.0, 1.2, 0.5  # mostek: szerokość, wysokość, wejście w część


# bez płetw: Manual Supports to same podpory – zwężające się kolce (przekrój trójkąta), płetwy nic by nie dały
# (zrzut użytkownika z Bambu Studio 2026-12-21)
PLETWY_POMIN = ("manual supports/",)


def pletwy_dla(plik):
    """Czy plik może dostać płetwy (poza regułą wymiarów) – to samo w finsFor w index.html."""
    return not any(k in str(plik).replace("\\", "/").lower() for k in PLETWY_POMIN)


def pletwy_osie(dx, dy, dz):
    """Osie (0 = X, 1 = Y), na których część potrzebuje płetw – ta sama reguła co finsFor w index.html."""
    if dz < PLETWY_MIN_H:
        return []
    return [a for a, d in ((0, dx), (1, dy)) if dz >= PLETWY_PROP * d]


def _przekroj(t, os_b, c):
    """Odcinki przekroju trójkątów t (N,3,3) płaszczyzną współrzędna[os_b] = c -> (P, Q) – punkty (N,3)."""
    w = t[:, :, os_b]
    t = t[(w.min(axis=1) < c) & (w.max(axis=1) > c)]
    d = t[:, :, os_b].astype(np.float64) - c
    d[np.abs(d) < 1e-6] = 1e-6  # wierzchołek na płaszczyźnie – przesunięcie o włos
    pk = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        m = d[:, i] * d[:, j] < 0
        u = np.full(len(t), np.nan)
        u[m] = d[m, i] / (d[m, i] - d[m, j])
        pk.append(t[:, i].astype(np.float64) + u[:, None] * (t[:, j].astype(np.float64) - t[:, i]))
    pk = np.stack(pk, axis=1)  # (N, 3 krawędzie, 3)
    ok = ~np.isnan(pk[:, :, 0])
    wiersze = ok.sum(axis=1) == 2
    pk, ok = pk[wiersze], ok[wiersze]
    kol = np.argsort(~ok, axis=1, kind="stable")[:, :2]  # dwie krawędzie z przecięciem
    r = np.arange(len(pk))[:, None]
    pq = pk[r, kol]
    return pq[:, 0], pq[:, 1]


def _profil(odcinki, os_a, strona, z0, pasy):
    """Skrajna współrzędna os_a powierzchni (strona -1: najmniejsza, +1: największa) w każdym pasie z o wysokości 1 mm."""
    wyn = np.full(pasy, np.nan)
    for P, Q in odcinki:
        if not len(P):
            continue
        za, zb = np.minimum(P[:, 2], Q[:, 2]), np.maximum(P[:, 2], Q[:, 2])
        for k in range(pasy):
            lo, hi = z0 + k, z0 + k + 1
            m = (zb >= lo) & (za <= hi)
            if not m.any():
                continue
            p, q = P[m], Q[m]
            dz = q[:, 2] - p[:, 2]
            dz[np.abs(dz) < 1e-9] = 1e-9
            wart = []
            for zz in (lo, hi):
                u = np.clip((zz - p[:, 2]) / dz, 0, 1)
                wart.append(p[:, os_a] + u * (q[:, os_a] - p[:, os_a]))
            wart.append(np.where((p[:, 2] >= lo) & (p[:, 2] <= hi), p[:, os_a], np.nan))
            wart.append(np.where((q[:, 2] >= lo) & (q[:, 2] <= hi), q[:, os_a], np.nan))
            w = np.concatenate(wart)
            e = np.nanmin(w) if strona < 0 else np.nanmax(w)
            if np.isnan(wyn[k]) or (e < wyn[k] if strona < 0 else e > wyn[k]):
                wyn[k] = e
    return wyn


def pletwy_stl(sciezka, cel):
    """Płetwy dla części z pliku STL -> zapisuje cel (binarny STL w układzie pliku części) i zwraca (min, max) obrysu
    płetw, albo None, gdy część ich nie potrzebuje."""
    import manifold3d as m3d
    t = wczytaj_stl(Path(sciezka))
    lo, hi = t.reshape(-1, 3).min(axis=0).astype(float), t.reshape(-1, 3).max(axis=0).astype(float)
    wym = hi - lo
    osie = pletwy_osie(*wym)
    if not osie:
        return None
    z0 = lo[2]
    H = min(0.55 * wym[2], 160.0)
    pasy = int(math.ceil(H))
    w_zasiegu = t[t[:, :, 2].min(axis=1) <= z0 + H + 1]
    bryly = []
    for a in osie:
        b = 1 - a
        L = min(max((wym[2] / 3 - wym[a]) / 2, 12.0), 40.0)
        dl = wym[b]
        n = 1 if dl < 80 else min(max(round(dl / 110) + 1, 2), 4)
        pozycje = [lo[b] + dl / 2] if n == 1 else list(np.linspace(lo[b] + 15, hi[b] - 15, n))
        for p in pozycje:
            plas = [_przekroj(w_zasiegu, b, c) for c in (p - PLETWA_T / 2, p, p + PLETWA_T / 2)]
            srodek = plas[1:2]
            for strona in (-1, 1):
                sciana = lo[a] if strona < 0 else hi[a]
                prof = _profil(plas, a, strona, z0, pasy)
                prof_s = _profil(srodek, a, strona, z0, pasy)
                # u – odległość na zewnątrz od ściany obrysu; powierzchnia w wgłębieniu ma u < 0
                u_s = np.minimum(np.where(np.isnan(prof), 0.0, strona * (prof - sciana)), 0.0)
                u_in = np.maximum(u_s, -PLETWA_WGLAB) + PLETWA_SZCZELINA
                for k in range(1, pasy):  # bez nawisu: brzeg płetwy wraca do części najwyżej 45°
                    u_in[k] = max(u_in[k], u_in[k - 1] - 1.0)
                u_out = [max(L * (1 - (k + 0.5) / pasy), u_in[k] + 1.5) for k in range(pasy)]
                # wielokąt (u, z): brzeg wewnętrzny schodkami w górę, zewnętrzny w dół
                pts = []
                for k in range(pasy):
                    pts += [(u_in[k], k), (u_in[k], k + 1)]
                for k in reversed(range(pasy)):
                    pts += [(u_out[k], k + 1), (u_out[k], k)]
                pts = [(round(float(x), 3), float(y)) for x, y in pts]
                uproszcz = [pts[0]]
                for q in pts[1:]:
                    if q != uproszcz[-1]:
                        uproszcz.append(q)
                cs = m3d.CrossSection([uproszcz], m3d.FillRule.NonZero)
                pl = m3d.Manifold.extrude(cs, PLETWA_T)  # lokalnie: x = u, y = z, z = szerokość
                M = np.zeros((3, 4))
                M[a, 0] = strona           # u na zewnątrz
                M[a, 3] = sciana
                M[2, 1] = 1.0              # z
                M[2, 3] = z0
                M[b, 2], M[b, 3] = 1.0, p - PLETWA_T / 2
                if np.linalg.det(M[:, :3]) < 0:  # bez odbicia lustrzanego (odwrócone ściany)
                    M[b, 2], M[b, 3] = -1.0, p + PLETWA_T / 2
                bryly.append(pl.transform(M.tolist()))
                # mostki do części (tylko tam, gdzie powierzchnia w osi płetwy jest blisko jej brzegu)
                zm = 6.0
                while zm < H - 4:
                    k = int(zm)
                    if not np.isnan(prof_s[k]):
                        uc = min(strona * (prof_s[k] - sciana), 0.0)
                        if u_in[k] - uc <= 4.0:
                            u0, u1 = uc - MOSTEK_ZAKLADKA, u_in[k] + 0.5
                            rozm = [0.0, 0.0, MOSTEK_H]
                            poz = [0.0, 0.0, z0 + zm]
                            rozm[a] = u1 - u0
                            poz[a] = sciana + (u0 if strona > 0 else -u1)
                            rozm[b] = MOSTEK_W
                            poz[b] = p - MOSTEK_W / 2
                            bryly.append(m3d.Manifold.cube(rozm).translate(poz))
                    zm += MOSTEK_CO
    calosc = m3d.Manifold.batch_boolean(bryly, m3d.OpType.Add)
    mesh = calosc.to_mesh()
    v = np.asarray(mesh.vert_properties, dtype=np.float32)[:, :3]
    f = np.asarray(mesh.tri_verts, dtype=np.int64)
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    dane = np.zeros(len(f), dtype=TRI)
    dane["n"], dane["v"] = n, tri
    with open(cel, "wb") as fh:
        fh.write(b"VAULT konfigurator - pletwy podporowe".ljust(80, b" "))
        fh.write(np.uint32(len(f)).tobytes())
        dane.tofile(fh)
    return v.min(axis=0), v.max(axis=0)


# ---------------------------------------------------------------- układanie na płytach

class MaxRects:
    """Prosty MaxRects (best short side fit) z obrotem o 90°."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.wolne = [(0.0, 0.0, w, h)]

    def wstaw(self, w, h):
        najlepsze = None
        for (x, y, fw, fh) in self.wolne:
            for (rw, rh, obr) in ((w, h, False), (h, w, True)):
                if rw <= fw + 1e-6 and rh <= fh + 1e-6:
                    ocena = (min(fw - rw, fh - rh), max(fw - rw, fh - rh))
                    if najlepsze is None or ocena < najlepsze[0]:
                        najlepsze = (ocena, x, y, rw, rh, obr)
        if not najlepsze:
            return None
        _, x, y, rw, rh, obr = najlepsze
        self._podziel(x, y, rw, rh)
        return x, y, obr

    def _podziel(self, x, y, w, h):
        nowe = []
        for (fx, fy, fw, fh) in self.wolne:
            if x >= fx + fw or x + w <= fx or y >= fy + fh or y + h <= fy:
                nowe.append((fx, fy, fw, fh))
                continue
            if x > fx: nowe.append((fx, fy, x - fx, fh))
            if x + w < fx + fw: nowe.append((x + w, fy, fx + fw - x - w, fh))
            if y > fy: nowe.append((fx, fy, fw, y - fy))
            if y + h < fy + fh: nowe.append((fx, y + h, fw, fy + fh - y - h))
        # usuń prostokąty zawarte w innych
        self.wolne = [a for i, a in enumerate(nowe) if not any(
            i != j and a[0] >= b[0] and a[1] >= b[1] and a[0] + a[2] <= b[0] + b[2] and a[1] + a[3] <= b[1] + b[3]
            and (a != b or i > j) for j, b in enumerate(nowe))]


def _koliduje(prost, strefy):
    x0, y0, x1, y1 = prost
    return any(x0 < z[2] and x1 > z[0] and y0 < z[3] and y1 > z[1] for z in strefy)


class Plyta:
    """Płyta w trakcie układania.

    Pozycje są pakowane lokalnie w obszarze R (część obszaru dyszy symetryczna względem środka stołu).
    wynik() zwraca pozycje po wyśrodkowaniu całej grupy na środku stołu – dokładnie tak, jak zrobi to
    Bambu Studio przy imporcie – więc sprawdzamy dokładnie to, co zobaczy slicer."""

    def __init__(self, dr, odstep, pelny_stol=False):
        self.dr, self.odstep, self.pelny = dr, odstep, pelny_stol
        # pelny_stol: płyta dla jednej dużej części – obszar area_max (np. pełna głębokość stołu H2D) zamiast area
        obszar = dr["area_max"] if pelny_stol else dr["area"]
        self.c = srodek(dr, obszar)
        rx0, ry0, rx1, ry1 = self.R = obszar_symetryczny(dr, obszar)
        # część zajmuje [x, x+w] w polu R+odstęp, bo pakowany jest prostokąt część+odstęp
        self.pk = MaxRects(rx1 - rx0 + odstep, ry1 - ry0 + odstep)
        for z in dr["exclude"] + dr["wrap"]:  # strefy zajęte wstępnie; ostatecznie decyduje sprawdzenie po wyśrodkowaniu
            a, b = max(z[0], rx0) - rx0, max(z[1], ry0) - ry0
            c, d = min(z[2], rx1) - rx0 + odstep, min(z[3], ry1) - ry0 + odstep
            if c > a and d > b:
                self.pk._podziel(a, b, c - a, d - b)
        self.czesci, self.za_duze, self.uwaga = [], False, None

    def wynik(self):
        """-> (lista (sztuka, X, Y, obrót) we współrzędnych stołu, lista zajętych prostokątów); grupa wyśrodkowana na stole"""
        prost = [(x, y, x + (s["dy"] if o else s["dx"]), y + (s["dx"] if o else s["dy"])) for s, x, y, o in self.czesci]
        bx0, by0 = min(p[0] for p in prost), min(p[1] for p in prost)
        bx1, by1 = max(p[2] for p in prost), max(p[3] for p in prost)
        sx = self.c[0] - (bx0 + bx1) / 2
        sy = self.c[1] - (by0 + by1) / 2
        return ([(s, x + sx, y + sy, o) for s, x, y, o in self.czesci],
                [(p[0] + sx, p[1] + sy, p[2] + sx, p[3] + sy) for p in prost])

    def kolizje(self):
        _, prost = self.wynik()
        return (any(_koliduje(p, self.dr["exclude"]) for p in prost),
                any(_koliduje(p, self.dr["wrap"]) for p in prost))

    def dodaj(self, s, wymus=False):
        kopia = list(self.pk.wolne)
        poz = self.pk.wstaw(s["dx"] + self.odstep, s["dy"] + self.odstep)
        if not poz:
            return False
        self.czesci.append((s, *poz))
        twarda, miekka = self.kolizje()
        if (twarda or miekka) and not wymus:
            self.czesci.pop()
            self.pk.wolne = kopia
            return False
        if twarda or miekka:
            self.uwaga = "twarda" if twarda else "miekka"
        return True


def rozmiesc(sztuki, dr, odstep):
    """sztuki: lista dict(file, dx, dy, ...) -> lista obiektów Plyta."""
    plyty = []
    for s in sorted(sztuki, key=lambda s: -(s["dx"] * s["dy"])):
        if any(not p.za_duze and not p.pelny and p.dodaj(s) for p in plyty):
            continue
        p = Plyta(dr, odstep)
        if not p.dodaj(s) and not p.dodaj(s, wymus=True):
            # nie mieści się w zwykłym obszarze – spróbuj większego (area_max) na osobnej płycie, tylko ta jedna część
            duzy = Plyta(dr, odstep, pelny_stol=True) if dr.get("area_max") else None
            if duzy and (duzy.dodaj(s) or duzy.dodaj(s, wymus=True)):
                p = duzy
            else:  # nie mieści się nigdzie – osobna płyta z ostrzeżeniem, część na środku stołu
                p.czesci, p.za_duze = [(s, 0.0, 0.0, False)], True
        plyty.append(p)
    return plyty


# ---------------------------------------------------------------- zapis 3MF

CONTENT_TYPES = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                 '</Types>')
RELS = ('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')


def xml_attr(s):
    return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")


def _obrys(granice, f, czesci):
    """Obrys obiektu: siatka części i jej dodatkowe części (płetwy podporowe wychodzą poza obrys części)."""
    lo = np.min([granice[c][0] for c in [f] + list(czesci)], axis=0)
    hi = np.max([granice[c][1] for c in [f] + list(czesci)], axis=0)
    return lo, hi


def zapisz_3mf(cel, plyta, postep):
    """Zapisuje jedną płytę (pozycje we współrzędnych stołu, już wyśrodkowane).
    Każdy plik STL jest zapisany raz jako obiekt, kopie to kolejne elementy build."""
    pliki = list(dict.fromkeys(s["file"] for s, *_ in plyta))
    # części obiektu (napis etykiety wpuszczonej) – osobne siatki, obiekt-opakowanie z komponentami (slicer wczytuje go
    # jako jeden obiekt z kilkoma częściami)
    czesci = {s["file"]: [c["file"] for c in s.get("czesci", [])] for s, *_ in plyta}
    siatki = list(dict.fromkeys(pliki + [c for f in pliki for c in czesci[f]]))
    ids = {f: i + 1 for i, f in enumerate(siatki)}
    obiekt = {f: ids[f] for f in pliki}
    for f in pliki:
        if czesci[f]:
            obiekt[f] = len(ids) + 1 + pliki.index(f)
    mins = {}
    with zipfile.ZipFile(cel, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES)
        zf.writestr("_rels/.rels", RELS)
        with zf.open("3D/3dmodel.model", "w", force_zip64=True) as m:
            m.write(b'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="pl-PL" '
                    b'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
                    b'<metadata name="Application">VAULT konfigurator</metadata>\n<resources>\n')
            for f in siatki:
                postep(tr("siatka: {name}", name=Path(f).name))
                wierz, idx = siatka(wczytaj_stl(KORZEN / f))
                mins[f] = wierz.min(axis=0), wierz.max(axis=0)
                m.write(f'<object id="{ids[f]}" type="model" name="{xml_attr(Path(f).stem)}"><mesh><vertices>\n'.encode())
                np.savetxt(m, wierz, fmt='<vertex x="%.4f" y="%.4f" z="%.4f"/>', newline="\n")
                m.write(b"</vertices><triangles>\n")
                np.savetxt(m, idx, fmt='<triangle v1="%d" v2="%d" v3="%d"/>', newline="\n")
                m.write(b"</triangles></mesh></object>\n")
                del wierz, idx
            for f in pliki:
                if czesci[f]:
                    m.write(f'<object id="{obiekt[f]}" type="model" name="{xml_attr(Path(f).stem)}"><components>'.encode()
                            + "".join(f'<component objectid="{ids[c]}"/>' for c in [f] + czesci[f]).encode()
                            + b"</components></object>\n")
            m.write(b"</resources>\n<build>\n")
            for s, x, y, obr in plyta:
                lo, hi = _obrys(mins, s["file"], czesci[s["file"]])
                tz = -lo[2]
                if obr:  # obrót o 90° wokół Z: x' = -y, y' = x
                    t = f"0 1 0 -1 0 0 0 0 1 {x + hi[1]:.4f} {y - lo[0]:.4f} {tz:.4f}"
                else:
                    t = f"1 0 0 0 1 0 0 0 1 {x - lo[0]:.4f} {y - lo[1]:.4f} {tz:.4f}"
                m.write(f'<item objectid="{obiekt[s["file"]]}" transform="{t}"/>\n'.encode())
            m.write(b"</build>\n</model>\n")


# ---------------------------------------------------------------- projekt Bambu Studio (wszystkie płyty w jednym pliku)
#
# Bambu Studio wczytuje podział na płyty (Metadata/model_settings.config) tylko z projektu z ustawieniami drukarki Bambu
# (Metadata/project_settings.config; bez nich: „load geometry data only”). Wystarczą nazwy profili systemowych –
# przy otwarciu każde ustawienie spoza different_settings_to_system jest brane z aktualnego profilu
# (Preset.cpp: load_external_preset → update_non_diff_values_to_base_config). Projekt nie jest centrowany przy otwarciu.
# Płyta i leży w (kol·W·1,2 ; −wiersz·D·1,2), kolumn = ceil(√n) (PartPlate.cpp: compute_shape_position, LOGICAL_PART_PLATE_GAP).
# Jeden materiał i kolor (filament) na projekt – kolory części też osobno (zgłoszenie nr 5): przy kilku filamentach Bambu Studio dzieli ustawienia filamentów według wariantów
# dysz (filament_extruder_variant, filament_self_index – PresetBundle::load_config_file_config), a bez nich drugi filament
# nie pasuje do profilu systemowego i staje się profilem projektu z ustawieniami domyślnymi. Dlatego TPU – osobny projekt.
# Sprawdzone w Bambu Studio 02.08 na H2D (zgłoszenie nr 3, 2026-10-23). Ten sam format czytają forki Bambu Studio –
# Anycubic Slicer Next 2.0 (Kobra S1 Max) i Qidi Studio 2.07 (Q2) – sprawdzone 2026-10-24; pole "bambu" w drukarki.js może podać "slicer"
# (nazwa w komunikatach), "version" (własna numeracja forka – nie wyższa niż jego wersja) i "plik" (nazwa projektu).
WERSJA_BAMBU = "02.05.00.66"  # wersja zapisana w projekcie; starsze Bambu Studio pokaże tylko pytanie o nowszy plik
NS_BAMBU = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')
KOLORY = {"PLA/PETG": "#C8C8C8", "TPU": "#303030"}


def ustawienia_projektu(dr, materialy):
    """Minimalne Metadata/project_settings.config: drukarka, proces i filamenty jako profile systemowe.
    materialy: klucze grup (materiał, kolor #RRGGBB albo "", nazwa koloru) – w Bambu Studio kolory jednego materiału,
    w forkach jeden na projekt."""
    b, w, d = dr["bambu"], dr["bed"][0], dr["bed"][1]
    fil = [b["tpu"] if m[0] == "TPU" else b["pla"] for m in materialy]
    obszary = b.get("extruders") or [f"0x0,{w:g}x0,{w:g}x{d:g},0x{d:g}"]
    n = len(obszary)
    # Bambu Studio: z tymi polami (jak w projektach VAULTaway) kilka filamentów zostaje profilami systemowymi; bez nich
    # drugi i kolejny stawały się profilem projektu „(nazwa pliku)”. Forki (Anycubic, Qidi) – jeden filament, bez zmian.
    wiele = {} if b.get("slicer") else {
        "filament_ids": ["GFU00" if m[0] == "TPU" else "GFA00" for m in materialy],
        "filament_diameter": ["1.75"] * len(fil), "filament_is_support": ["0"] * len(fil),
        "flush_volumes_matrix": ["0" if i == j else "280" for _ in range(n) for i in range(len(fil)) for j in range(len(fil))],
        "flush_volumes_vector": ["140"] * (2 * len(fil)), "flush_multiplier": ["1"] * n, "flush_multiplier_fast": ["1.2"] * n,
        "filament_map_mode": "Auto For Match"}
    return {
        "name": "project_settings", "from": "project", "version": b.get("version", WERSJA_BAMBU), "printer_technology": "FFF",
        "printer_model": b["model"], "printer_variant": "0.4", "printer_settings_id": b["printer"],
        "print_settings_id": b["process"], "print_compatible_printers": [b["printer"]],
        "filament_settings_id": fil, "filament_colour": [(m[1] or KOLORY.get(m[0], "#C8C8C8")).upper() for m in materialy],
        "filament_type": ["TPU" if m[0] == "TPU" else "PLA" for m in materialy],
        "different_settings_to_system": [""] * (len(fil) + 2), "inherits_group": [""] * (len(fil) + 2),
        "nozzle_diameter": ["0.4"] * n, "extruder_type": b.get("extruder_type") or ["Direct Drive"] * n,
        "nozzle_volume_type": ["Standard"] * n, "default_nozzle_volume_type": ["Standard"] * n,
        "printable_area": ["0x0", f"{w:g}x0", f"{w:g}x{d:g}", f"0x{d:g}"],
        "extruder_printable_area": b.get("extruders") or [],
        "filament_map": ["1"] * len(fil), "filament_map_mode": "Auto For Flush", **wiele,
    }


WARSTWA = 0.2  # wysokość warstwy profilu procesu z projektu („0.20mm Standard”) – także pierwszej


def gcode_warstw(plyty, zmiany, materialy):
    """Metadata/custom_gcode_per_layer.xml: na płytach z etykietami z wypukłym napisem zmiana filamentu (ToolChange, typ 2)
    na pierwszej warstwie napisu – top_z = wierzch etykiety + warstwa (Bambu Studio wstawia kod przed warstwą o tym
    print_z); filament = kolor napisu. Format jak w Bambu Studio (3mf.cpp, _add_custom_gcode_per_print_z_file_to_archive)."""
    out = []
    for i, (_, czesci, _, _) in enumerate(plyty, 1):
        zm = {}
        for s, *_ in czesci:
            z = zmiany.get(s["file"])
            if z:
                zm[(round(math.floor(z["z"] / WARSTWA + 0.5) * WARSTWA + WARSTWA, 2), materialy.index(z["grupa"]) + 1)] = z["grupa"][1]
        if not zm:
            continue
        out.append(f'<plate>\n<plate_info id="{i}"/>\n' + "".join(
            f'<layer top_z="{z:g}" type="2" extruder="{e}" color="{xml_attr(k.upper())}" extra="" gcode="tool_change"/>\n'
            for (z, e), k in sorted(zm.items())) + '<mode value="MultiAsSingle"/>\n</plate>\n')
    return '<?xml version="1.0" encoding="utf-8"?>\n<custom_gcodes_per_layer>\n' + "".join(out) + "</custom_gcodes_per_layer>\n" if out else ""


def zapisz_projekt(cel, plyty, dr, postep):
    """plyty: lista (nazwa, części [(sztuka, X, Y, obrót)], grupa (materiał, kolor, nazwa koloru), dysza) – pozycje
    we współrzędnych stołu.
    dysza: None = przypisanie automatyczne, 1/2 = wszystkie filamenty ręcznie na lewą/prawą dyszę.
    Każdy plik STL jest zapisany raz (3D/Objects/object_k.model), kopie to instancje jednego obiektu."""
    w, d = dr["bed"]
    wersja = dr["bambu"].get("version", WERSJA_BAMBU)
    kol = math.ceil(math.sqrt(len(plyty)) - 1e-9)
    pliki = list(dict.fromkeys(s["file"] for _, cz, *_ in plyty for s, *_ in cz))
    mat = {s["file"]: m for _, cz, m, _ in plyty for s, *_ in cz}
    # części obiektu (napis etykiety wpuszczonej): dodatkowe komponenty i własny filament (kolor napisu); forki – jeden
    # filament na projekt, więc część na filamencie obiektu (kolor napisu przypisuje się w slicerze)
    czesci_obj = {s["file"]: s.get("czesci", []) for _, cz, *_ in plyty for s, *_ in cz}
    forki = bool(dr["bambu"].get("slicer"))
    # etykiety z wypukłym napisem: kolor napisu jako filament i zmiana filamentu na pierwszej warstwie napisu (forki – nie)
    zmiany = {s["file"]: s["zmiana"] for _, cz, *_ in plyty for s, *_ in cz if s.get("zmiana")} if not forki else {}
    materialy = list(dict.fromkeys([m for _, _, m, _ in plyty] + ([] if forki else [c["grupa"] for f in pliki for c in czesci_obj[f]])
                                   + [z["grupa"] for z in zmiany.values()]))
    siatki = list(dict.fromkeys(pliki + [c["file"] for f in pliki for c in czesci_obj[f]]))
    k_siatki = {f: k for k, f in enumerate(siatki, 1)}
    oid = {f: len(siatki) + i for i, f in enumerate(pliki, 1)}  # obiekt-opakowanie z komponentami wskazującymi siatki
    granice, instancje, build, na_plycie = {}, {f: 0 for f in pliki}, [], []
    with zipfile.ZipFile(cel, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
                    ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
                    ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
                    ' <Default Extension="png" ContentType="image/png"/>\n'
                    ' <Default Extension="gcode" ContentType="text/x.gcode"/>\n</Types>')
        zf.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                    ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
                    '</Relationships>')
        for f, k in k_siatki.items():
            postep(tr("siatka: {name}", name=Path(f).name))
            wierz, idx = siatka(wczytaj_stl(KORZEN / f))
            granice[f] = wierz.min(axis=0), wierz.max(axis=0)
            with zf.open(f"3D/Objects/object_{k}.model", "w", force_zip64=True) as m:
                m.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS_BAMBU}>\n'
                        f'<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources>\n'
                        f'<object id="{k}" p:UUID="{uuid.uuid4()}" type="model"><mesh><vertices>\n'.encode())
                np.savetxt(m, wierz, fmt='<vertex x="%.4f" y="%.4f" z="%.4f"/>', newline="\n")
                m.write(b"</vertices><triangles>\n")
                np.savetxt(m, idx, fmt='<triangle v1="%d" v2="%d" v3="%d"/>', newline="\n")
                m.write(b"</triangles></mesh></object>\n</resources>\n<build/>\n</model>\n")
            del wierz, idx
        zf.writestr("3D/_rels/3dmodel.model.rels", '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n' + "".join(
                        f' <Relationship Target="/3D/Objects/object_{k}.model" Id="rel-{k}" '
                        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n' for k in k_siatki.values())
                    + "</Relationships>")
        ident = 100
        for i, (_, czesci, _, _) in enumerate(plyty):
            ox, oy = (i % kol) * w * 1.2, -(i // kol) * d * 1.2
            lista = []
            for s, x, y, obr in czesci:
                lo, hi = _obrys(granice, s["file"], [c["file"] for c in czesci_obj[s["file"]]])
                tz = -lo[2]
                if obr:  # jak w zapisz_3mf, plus początek płyty
                    tr_ = f"0 1 0 -1 0 0 0 0 1 {x + hi[1] + ox:.4f} {y - lo[0] + oy:.4f} {tz:.4f}"
                else:
                    tr_ = f"1 0 0 0 1 0 0 0 1 {x - lo[0] + ox:.4f} {y - lo[1] + oy:.4f} {tz:.4f}"
                build.append(f'<item objectid="{oid[s["file"]]}" p:UUID="{uuid.uuid4()}" transform="{tr_}" printable="1"/>')
                ident += 1
                lista.append((oid[s["file"]], instancje[s["file"]], ident))
                instancje[s["file"]] += 1
            na_plycie.append(lista)
        zasoby = "".join(f'<object id="{oid[f]}" p:UUID="{uuid.uuid4()}" type="model"><components>' + "".join(
                         f'<component p:path="/3D/Objects/object_{k_siatki[c]}.model" objectid="{k_siatki[c]}" p:UUID="{uuid.uuid4()}" '
                         'transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' for c in [f] + [c["file"] for c in czesci_obj[f]])
                         + '</components></object>\n' for f in pliki)
        zf.writestr("3D/3dmodel.model", f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS_BAMBU}>\n'
                    f'<metadata name="Application">BambuStudio-{wersja}</metadata>\n'
                    '<metadata name="BambuStudio:3mfVersion">1</metadata>\n'
                    f'<metadata name="Title">{xml_attr(Path(cel).stem)}</metadata>\n'
                    f'<resources>\n{zasoby}</resources>\n<build p:UUID="{uuid.uuid4()}">\n' + "\n".join(build) + "\n</build>\n</model>\n")
        cfg = ['<?xml version="1.0" encoding="UTF-8"?>\n<config>']
        for f in pliki:
            nazwa = xml_attr(Path(f).stem)
            ext = materialy.index(mat[f]) + 1
            cz = [(f, ext)] + [(c["file"], ext if forki else materialy.index(c["grupa"]) + 1) for c in czesci_obj[f]]
            # part id = id siatki w komponencie (object_k.model, objectid k) – po nim Bambu Studio łączy ustawienia z częścią
            # (z numeracją 1, 2… filamenty trafiały w siatki innych obiektów – zrzut użytkownika 2026-11-03)
            # płetwy podporowe: brim wokół części i płetw (łączy je na stole; ustawienie obiektu w Bambu Studio)
            brim = ('    <metadata key="brim_type" value="outer_only"/>\n    <metadata key="brim_width" value="5"/>\n'
                    if any(c.get("pletwy") for c in czesci_obj[f]) else "")
            cfg.append(f'  <object id="{oid[f]}">\n    <metadata key="name" value="{nazwa}"/>\n'
                       f'    <metadata key="extruder" value="{ext}"/>\n' + brim + "".join(
                           f'    <part id="{k_siatki[c]}" subtype="normal_part">\n      <metadata key="name" value="{xml_attr(Path(c).stem)}"/>\n'
                           '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
                           f'      <metadata key="extruder" value="{e}"/>\n    </part>\n' for c, e in cz)
                       + '  </object>')
        for i, (nazwa, _, _, dysza) in enumerate(plyty):
            cfg.append(f'  <plate>\n    <metadata key="plater_id" value="{i + 1}"/>\n'
                       f'    <metadata key="plater_name" value="{xml_attr(nazwa)}"/>\n    <metadata key="locked" value="false"/>')
            if dysza:
                cfg.append('    <metadata key="filament_map_mode" value="Manual"/>\n'
                           f'    <metadata key="filament_maps" value="{" ".join([str(dysza)] * len(materialy))}"/>')
            for o, n, ident in na_plycie[i]:
                cfg.append(f'    <model_instance>\n      <metadata key="object_id" value="{o}"/>\n'
                           f'      <metadata key="instance_id" value="{n}"/>\n      <metadata key="identify_id" value="{ident}"/>\n'
                           '    </model_instance>')
            cfg.append("  </plate>")
        zf.writestr("Metadata/model_settings.config", "\n".join(cfg) + "\n</config>\n")
        gk = gcode_warstw(plyty, zmiany, materialy)
        if gk:
            zf.writestr("Metadata/custom_gcode_per_layer.xml", gk)
        zf.writestr("Metadata/project_settings.config", json.dumps(ustawienia_projektu(dr, materialy), indent=4, ensure_ascii=False))
        zf.writestr("Metadata/slice_info.config", '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n  <header>\n'
                    '    <header_item key="X-BBL-Client-Type" value="slicer"/>\n'
                    f'    <header_item key="X-BBL-Client-Version" value="{wersja}"/>\n  </header>\n</config>\n')


# ---------------------------------------------------------------- zadanie

def fmt_czas(sec):
    m = round(sec / 60)
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


LISTY_WYNIKU = ("lista.csv", "parts.csv", "teile.csv", "plyty.txt", "plates.txt", "platten.txt")  # nazwy we wszystkich językach
ZNACZNIK = ".vault-wynik"  # zapisywany przez przygotuj() w każdym folderze wyniku – tylko takie foldery usuwa „Wyczyść”


def oznacz_wynik(folder):
    """Znacznik folderu wyniku (od 1.1.35). W Windows ukryty, żeby nie zaśmiecał folderu."""
    p = Path(folder) / ZNACZNIK
    if p.exists():  # ukrytego pliku Windows nie pozwala nadpisać (PermissionError), a znacznik już jest
        return
    p.write_text(json.dumps({"program": "VAULT konfigurator", "utworzono": time.strftime("%Y-%m-%d %H:%M:%S")}), encoding="utf-8")
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(str(p), 2)  # FILE_ATTRIBUTE_HIDDEN
        except Exception:
            pass


def jest_wynikiem(folder):
    """Folder wyniku konfiguratora: ma znacznik ZNACZNIK zapisany przy jego tworzeniu. Inne foldery użytkownika
    w katalogu wyjściowym (np. własne projekty, także z podfolderem stl/) nie są ruszane."""
    return folder.is_dir() and (folder / ZNACZNIK).is_file()


def wyglada_na_wynik(folder):
    """Wynik sprzed znacznika (do 1.1.34): ma stl/ albo 3mf/, albo listę części/płyt. Nie jest usuwany – tylko liczony
    w komunikacie, żeby użytkownik usunął go ręcznie (taki sam układ może mieć jego własny projekt)."""
    return folder.is_dir() and ((folder / "stl").is_dir() or (folder / "3mf").is_dir()
                                or any((folder / n).is_file() for n in LISTY_WYNIKU))


def wyczysc_wyjscie(wyjscie=None):
    """Usuwa z folderu wyników foldery wyników konfiguratora (przycisk „Wyczyść” i opcja clean w zleceniu).
    Tylko bezpośrednie podfoldery ze znacznikiem, które po rozwiązaniu dowiązań (także junction w Windows) leżą
    w tym folderze. -> (nazwy usuniętych, nazwy pominiętych, nazwy starych wyników bez znacznika)."""
    wyjscie = Path(wyjscie or WYJSCIE).resolve()
    usuniete, pominiete, stare = [], [], []
    if wyjscie.is_dir():
        for f in sorted(wyjscie.iterdir()):
            if not f.is_symlink() and f.resolve().parent == wyjscie and jest_wynikiem(f):
                shutil.rmtree(f)
                usuniete.append(f.name)
            else:
                (stare if not f.is_symlink() and wyglada_na_wynik(f) else pominiete).append(f.name)
    return usuniete, pominiete, stare


def przygotuj(zlecenie, postep=None, folder=None):
    """zlecenie: {name, items:[{file, qty, label, sec, g, color?, color_name?}], csv, opts:{copy, make3mf, project, printer, bed:[w,d,h], gap, fins}}
    fins: płetwy podporowe dla wysokich, cienkich części (pletwy_stl) – dodatkowa część obiektu w płytach 3MF i projekcie.
    postep(tekst, ulamek=None): opis kroku i postęp 0–1 do paska w przeglądarce (kopiowanie STL = 30 %, gdy są też płyty;
    płyty 3MF = reszta, w płycie każda siatka to równy krok).
    color: kolor części (#RRGGBB) – części w różnych kolorach trafiają na osobne płyty (i osobne projekty), nazwa koloru
    dochodzi do nazwy płyty; bez koloru jak dotąd.
    project: zamiast osobnych plików płyt jeden projekt Bambu Studio (albo forka, np. Anycubic Slicer Next) ze wszystkimi
    płytami (drukarki z polem "bambu").
    folder: gotowy folder wyniku zamiast nowego w folderze wyników (pliki 3MF pojemników do pobrania – serwer.py)."""
    t0 = time.time()
    if postep is None:
        postep = lambda s, ulamek=None: print(s)
    opts = zlecenie.get("opts", {})
    nazwa = bezpieczna_nazwa(zlecenie.get("name") or "projekt")
    wyczyszczono = 0
    if opts.get("clean"):  # opcja „najpierw wyczyść folder wyników” – wcześniejsze wyniki nie zalegają (np. na NAS-ie)
        postep(tr("czyszczenie folderu wyników…"))
        wyczyszczono = len(wyczysc_wyjscie()[0])
    if folder is None:
        folder = WYJSCIE / nazwa
        n = 2
        while folder.exists():
            folder = WYJSCIE / f"{nazwa} ({n})"
            n += 1
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    oznacz_wynik(folder)
    ostrzezenia, wynik = [], {"folder": str(folder), "plates": [], "copied": 0, "lang": biezacy_jezyk(), "cleaned": wyczyszczono}

    pozycje = []
    tymczasowe = folder / ".pojemniki"  # STL pojemników gridfinity – generowane tu, usuwane na końcu
    sztuk = 0
    for it in zlecenie["items"]:
        q = int(it["qty"])
        if q <= 0:
            continue
        sztuk += q
        if sztuk > MAKS_SZTUK:  # każda sztuka to osobny obiekt na płycie – absurdalna liczba zajęłaby pamięć i procesor
            raise ValueError(tr("Za dużo sztuk w zleceniu (najwyżej {n}).", n=MAKS_SZTUK))
        if it.get("gen"):  # pojemnik gridfinity z konfiguratora (pojemniki.py) – plik powstaje teraz
            import pojemniki
            if not pojemniki.DOSTEPNE:
                raise ValueError(tr("Brak biblioteki manifold3d – zainstaluj ją: pip install manifold3d"))
            prm = pojemniki.parametry(it["gen"])
            tymczasowe.mkdir(exist_ok=True)
            pliki = []
            for n, dane in pojemniki.czesci_stl(prm):  # etykieta wpuszczona – lico i „_napis” (druga część obiektu)
                pc = tymczasowe / (n + ".stl")
                if not pc.exists():
                    postep(tr("pojemnik gridfinity: {name}", name=pc.name))
                    pc.write_bytes(dane)
                pliki.append(pc)
            p = pliki[0]
            # pełna ścieżka zamiast ścieżki w bibliotece: KORZEN / ścieżka bezwzględna = ta ścieżka (zapis płyt)
            czesci = [{"file": str(pc), "path": pc, "color": (it.get("text_color") or "#000000").strip(),
                       "color_name": (it.get("text_color_name") or "").strip()} for pc in pliki[1:]]
            # etykieta z wypukłym napisem w kolorze napisu: w projekcie Bambu Studio zmiana filamentu na pierwszej warstwie
            # napisu (prośba użytkownika 2026-11-09 – „drugi kolor etykiet sam”); h – wysokość napisu nad etykietą
            zm = ({"h": float(prm["h"]), "color": it["text_color"].strip(), "color_name": (it.get("text_color_name") or "").strip()}
                  if prm.get("typ") == "etykieta" and prm.get("styl") == "wypukly" and (it.get("text_color") or "").strip() else None)
            pozycje.append({**it, "src": it["file"], "file": str(p), "qty": q, "path": p, **({"czesci": czesci} if czesci else {}),
                            **({"zmiana": zm} if zm else {})})
            continue
        p = plik_w_korzeniu(it["file"])
        pozycje.append({**it, "qty": q, "path": p})

    if zlecenie.get("csv"):
        (folder / tr("lista.csv")).write_text(zlecenie["csv"], encoding="utf-8-sig")

    # --- kopiowanie STL
    # zakresy paska postępu: kopiowanie 0–0,3 i płyty 0,3–1 (oba etapy), inaczej cały pasek na jeden etap
    oba = opts.get("copy", True) and opts.get("make3mf", True)
    k0, k1 = (0.0, 0.3) if oba else (0.0, 1.0)
    p0, p1 = (0.3, 1.0) if oba else (0.0, 1.0)
    if opts.get("copy", True):
        (folder / "stl").mkdir()
        nazwy = {}
        for it in pozycje:
            nazwy.setdefault(it["path"].name.lower(), []).append(it)
        for i, it in enumerate(pozycje, 1):
            baza = it["path"].name
            if len(nazwy[baza.lower()]) > 1:  # ta sama nazwa w różnych folderach – dopisz 2 poziomy folderów
                baza = f"{it['path'].parent.parent.name} {it['path'].parent.name} - {baza}"
            cel = folder / "stl" / bezpieczna_nazwa(f"{it['qty']}x {baza}", 150)
            k = 2
            while cel.exists():
                cel = cel.with_name(f"{cel.stem} ({k}){cel.suffix}")
                k += 1
            postep(tr("kopiowanie {i}/{n}: {name}", i=i, n=len(pozycje), name=it["path"].name), k0 + (k1 - k0) * (i - 1) / len(pozycje))
            shutil.copy2(it["path"], cel)
            wynik["copied"] += 1
            for c in it.get("czesci", []):  # druga część obiektu (napis etykiety) obok, z tą samą ilością
                shutil.copy2(c["path"], folder / "stl" / bezpieczna_nazwa(f"{it['qty']}x {c['path'].name}", 150))
                wynik["copied"] += 1

    # --- płyty 3MF
    if opts.get("make3mf", True):
        dr = drukarka(opts)
        projekt = bool(opts.get("project")) and "bambu" in dr
        if projekt:  # projekt nie jest centrowany: obszar wspólny obu dysz (H2D/H2C), duża część – obszar lewej dyszy
            b = dr["bambu"]
            dr = {**dr, "projekt": True, "area": b.get("area", dr["area"]), **({"area_max": b["area_max"]} if b.get("area_max") else {})}
        x0, y0, x1, y1 = obszar_symetryczny(dr)
        bed_h = dr["h"]
        odstep = float(opts.get("gap", 5))
        geom = {}
        cache = TU / "geometria_cache.json"
        if cache.exists():
            geom = {k: v["g"] for k, v in json.loads(cache.read_text(encoding="utf-8")).items()}
        materialy = {}
        pletwy = {}  # plik części -> (plik płetw, obrys płetw) albo None
        if opts.get("fins"):
            try:
                import manifold3d  # noqa: F401
            except ImportError:
                ostrzezenia.append(tr("Płetwy podporowe pominięte – brak biblioteki manifold3d (pip install manifold3d)."))
                opts = {**opts, "fins": False}
        for it in pozycje:
            g = geom.get(it["file"])
            if not g:
                t = wczytaj_stl(it["path"]).reshape(-1, 3)
                g = [0, 0, *(t.max(axis=0) - t.min(axis=0)).tolist()]
            if g[4] > bed_h:
                ostrzezenia.append(tr("{name}: wysokość {h} mm > {max} mm dostępne w tej drukarce", name=it["path"].name, h=f"{g[4]:.0f}", max=f"{bed_h:.0f}"))
            mat = "TPU" if "tpu" in it["path"].name.lower() else "PLA/PETG"
            kolor = (it.get("color") or "").strip()
            grupa = (mat, kolor, (it.get("color_name") or kolor.lstrip("#")).strip() if kolor else "")
            # części obiektu (napis etykiety wpuszczonej): własny kolor = własny filament w projekcie Bambu Studio
            czesci = [{"file": c["file"], "grupa": (mat, c["color"], c["color_name"] or c["color"].lstrip("#"))} for c in it.get("czesci", [])]
            dx, dy = g[2], g[3]
            if opts.get("fins") and pletwy_dla(it["file"]) and pletwy_osie(g[2], g[3], g[4]):
                if it["file"] not in pletwy:
                    tymczasowe.mkdir(exist_ok=True)
                    pc = tymczasowe / bezpieczna_nazwa(f"{it['path'].stem}{tr('_pletwy')}_{len(pletwy) + 1}.stl", 120)
                    postep(tr("płetwy podporowe: {name}", name=it["path"].name))
                    try:
                        ob = pletwy_stl(it["path"], pc)
                    except Exception as e:  # płetwy to dodatek – błąd nie zatrzymuje przygotowania wydruku
                        ostrzezenia.append(tr("{name}: nie udało się utworzyć płetw podporowych ({err})", name=it["path"].name, err=e))
                        ob = None
                    pletwy[it["file"]] = (pc, ob) if ob else None
                if pletwy[it["file"]]:
                    pc, (flo, fhi) = pletwy[it["file"]]
                    czesci.append({"file": str(pc), "grupa": grupa, "pletwy": True})
                    t = wczytaj_stl(it["path"]).reshape(-1, 3)  # obrys części + płetw do układania na płycie
                    plo, phi = np.minimum(t.min(axis=0), flo), np.maximum(t.max(axis=0), fhi)
                    dx, dy = float(phi[0] - plo[0]), float(phi[1] - plo[1])
            # obiekty z częściami w innym kolorze (napis wpuszczony) – na osobnych płytach, żeby jednokolorowe płyty nie
            # dostawały wieży czyszczącej i zmian filamentu przez jedną etykietę (prośba użytkownika 2026-11-04)
            wielo = tuple(dict.fromkeys(c["grupa"] for c in czesci if c["grupa"] != grupa))
            zm = it.get("zmiana")
            zmiana = None
            if zm and zm["color"].upper() != kolor.upper():  # napis w innym kolorze niż etykieta – osobne płyty jak napis wpuszczony
                zg = (mat, zm["color"], zm["color_name"] or zm["color"].lstrip("#"))
                wielo = tuple(dict.fromkeys(wielo + (zg,)))
                zmiana = {"grupa": zg, "z": round(g[4] - zm["h"], 3)}  # wierzch etykiety pod napisem
            for _ in range(it["qty"]):
                # src – plik jak na liście części (pliki generowane: @gridfinity/…, @etykiety/…), do kolumny „Płyta” w „Do druku”
                materialy.setdefault((grupa, wielo), []).append({"file": it["file"], "src": it.get("src", it["file"]), "dx": dx, "dy": dy, "dz": g[4],
                                                      "sec": it.get("sec") or 0, "g": it.get("g") or 0,
                                                      **({"czesci": czesci} if czesci else {}), **({"zmiana": zmiana} if zmiana else {})})
        wynik["fins"] = sum(1 for v in pletwy.values() if v)
        (folder / "3mf").mkdir()
        nr, opis, do_projektu = 0, [], []
        kolejnosc = sorted(materialy.items(), key=lambda kv: bool(kv[0][1]))  # wielokolorowe płyty na końcu
        wszystkie = [(grupa, wielo, p) for (grupa, wielo), sztuki in kolejnosc for p in rozmiesc(sztuki, dr, odstep)]
        for grupa, wielo, p in wszystkie:
            mat, kolor, knazwa = grupa
            dopisek = ("_TPU" if mat == "TPU" else "") + (f"_{bezpieczna_nazwa(knazwa, 30)}" if knazwa else "")
            opis_mat = f"{mat}, {knazwa}" if knazwa else mat
            if wielo:  # np. plyta_11_różowy_napis_czarny
                dopisek += f"{tr('_napis')}_" + "+".join(bezpieczna_nazwa(g[2] or "", 20) for g in wielo)
                opis_mat += " + " + tr("napis") + " " + ", ".join(g[2] for g in wielo)
            nr += 1
            plyta, _ = p.wynik()
            za_duze = p.za_duze
            plik = folder / "3mf" / f"{tr('plyta')}_{nr:02d}{dopisek}{tr('_ZA_DUZE') if za_duze else ''}.3mf"
            if projekt:  # płyta w projekcie: nazwa jak plik, bez rozszerzenia; zapis wszystkich płyt po pętli
                plik = plik.with_suffix("")
                dysza = 1 if p.pelny or dr.get("nozzle") == "left" else 2 if dr.get("nozzle") == "right" else None
                do_projektu.append((plik.name, plyta, grupa, dysza))
            else:
                etap = tr("płyta {nr}/{n}", nr=nr, n=len(wszystkie))
                siatek = len(dict.fromkeys(s["file"] for s, *_ in plyta))  # tyle siatek zapisze zapisz_3mf (po jednym postep)
                licznik = [0]
                def pod(s, etap=etap, nr=nr, siatek=siatek, licznik=licznik):
                    licznik[0] += 1
                    postep(f"{etap} – {s}", p0 + (p1 - p0) * (nr - 1 + min(licznik[0] - 1, siatek) / siatek) / len(wszystkie))
                postep(etap, p0 + (p1 - p0) * (nr - 1) / len(wszystkie))
                zapisz_3mf(plik, plyta, pod)
            if p.uwaga == "twarda" and not za_duze:
                ostrzezenia.append(tr("{name}: część zachodzi na strefę zakazaną stołu – przesuń ją ręcznie w slicerze", name=plik.name))
            if p.uwaga == "miekka":
                ostrzezenia.append(tr("{name}: część zachodzi na strefę wykrywania owijania (tylna krawędź) – "
                                      "wyłącz wykrywanie owijania (wrapping detection) albo przesuń część w slicerze", name=plik.name))
            sec = sum(s["sec"] for s, *_ in plyta)
            gr = sum(s["g"] for s, *_ in plyta)
            zawartosc, zrodla = {}, {}
            for s, *_ in plyta:
                zawartosc[Path(s["file"]).name] = zawartosc.get(Path(s["file"]).name, 0) + 1
                zrodla[s["src"]] = zrodla.get(s["src"], 0) + 1
            if za_duze:
                ostrzezenia.append(tr("{name}: część nie mieści się w obszarze druku {w}×{d} mm "
                                      "(z uwzględnieniem stref wykluczonych) – użyj wersji dzielonej albo innej drukarki/dyszy",
                                      name=plik.name, w=f"{x1 - x0:.0f}", d=f"{y1 - y0:.0f}"))
            if p.pelny:
                mx0, my0, mx1, my1 = p.R
                ostrzezenia.append(tr("{name}: duża część – nie mieści się w obszarze {w}×{d} mm, więc zajmuje większy obszar "
                                      "{w2}×{d2} mm (pełna głębokość stołu); sprawdź jej położenie w slicerze",
                                      name=plik.name, w=f"{x1 - x0:.0f}", d=f"{y1 - y0:.0f}",
                                      w2=f"{mx1 - mx0:.0f}", d2=f"{my1 - my0:.0f}"))
            wynik["plates"].append({"file": plik.name, "material": opis_mat, "color": kolor, "sec": sec, "g": gr, "items": zawartosc, "src": zrodla,
                                    "too_big": za_duze, "full_bed": p.pelny})
            opis.append(f"{plik.name}  [{opis_mat}]  ≈ {fmt_czas(sec)}, ≈ {gr:.0f} g\n" +
                        "".join(f"    {q}× {n}\n" for n, q in sorted(zawartosc.items())))
        if projekt:  # jeden projekt na materiał (TPU osobno), w Bambu Studio z kolorami jako filamentami 1, 2, 3…;
            # forki (Anycubic, Qidi) – osobny projekt na każdy kolor (patrz ustawienia_projektu)
            nazwy = []
            klucz = (lambda g: g) if dr["bambu"].get("slicer") else (lambda g: (g[0], "", ""))
            siatek_proj = [0, len(dict.fromkeys(s["file"] for _, pl, _, _ in do_projektu for s, *_ in pl)) or 1]  # [zrobione, razem]
            def pod_proj(s, n):
                siatek_proj[0] += 1
                postep(f"{n} – {s}", p0 + (p1 - p0) * min(siatek_proj[0] - 1, siatek_proj[1]) / siatek_proj[1])
            for m in dict.fromkeys(klucz(g) for _, _, g, _ in do_projektu):
                plik_proj = {"projekt_bambu": tr("projekt_bambu"), "projekt_anycubic": tr("projekt_anycubic"),
                             "projekt_qidi": tr("projekt_qidi")}[dr["bambu"].get("plik", "projekt_bambu")]
                nazwy.append(f"{plik_proj}{'_TPU' if m[0] == 'TPU' else ''}{f'_{bezpieczna_nazwa(m[2], 30)}' if m[2] else ''}.3mf")
                zapisz_projekt(folder / "3mf" / nazwy[-1], [p for p in do_projektu if klucz(p[2]) == m], dr,
                               lambda s, n=nazwy[-1]: pod_proj(s, n))
            wynik["project"] = ", ".join(nazwy)
            wynik["slicer"] = dr["bambu"].get("slicer", "Bambu Studio")
        nazwa_dr = tr(dr["name"]) if " – " in dr["name"] else dr["name"]
        (folder / "3mf" / tr("plyty.txt")).write_text(
            tr("Drukarka: {printer} – części w obszarze X {x0}–{x1}, Y {y0}–{y1}, wysokość {h} mm, odstęp {gap} mm",
               printer=nazwa_dr, x0=f"{x0:g}", x1=f"{x1:g}", y0=f"{y0:g}", y1=f"{y1:g}", h=bed_h, gap=f"{odstep:.0f}") + "\n"
            + (tr("Płyty są w projekcie {slicer} (części z TPU w osobnym): {file} (profile systemowe: {printer}, {process}, {filament}).",
                  slicer=wynik["slicer"], file=wynik["project"], printer=dr["bambu"]["printer"], process=dr["bambu"]["process"], filament=dr["bambu"]["pla"])
               if projekt else tr("Układ każdej płyty jest wyśrodkowany na stole – tak samo ustawia go Bambu Studio przy imporcie.")) + "\n"
            + (tr("Duża część na osobnej płycie ma w projekcie filamenty przypisane ręcznie do lewej dyszy.") + "\n"
               if projekt and any(d == 1 for *_, d in do_projektu) and not dr.get("nozzle") else "")
            + (tr("UWAGA: przypisz w slicerze filament do lewej dyszy.") + "\n" if dr.get("nozzle") == "left" else "")
            + (tr("UWAGA: przypisz w slicerze filament do prawej dyszy.") + "\n" if dr.get("nozzle") == "right" else "")
            + (tr("Uwaga: {note}", note=tr(dr["note"])) + "\n" if dr.get("note") and not projekt else "")
            + (tr("Płetwy podporowe (rodzaje części: {n}): dodatkowa część „płetwy”, połączona z częścią cienkimi mostkami co {co} mm. "
                  "Drukuj z brimem; po wydruku odłam płetwy i oczyść ślady mostków.", n=wynik["fins"], co=f"{MOSTEK_CO:.0f}") + "\n"
               if wynik["fins"] else "")
            + tr("Pliki 3MF zawierają rozmieszczone części (w orientacji z plików STL). Otwórz w Bambu Studio / OrcaSlicer / PrusaSlicer, "
                 "wybierz profil i filament, włącz podpory tam, gdzie lista każe („Turn On Supports”).") + "\n\n" + "\n".join(opis),
            encoding="utf-8")

    if tymczasowe.exists():  # STL pojemników są już w stl/ (kopia) i w płytach
        shutil.rmtree(tymczasowe, ignore_errors=True)
    wynik["warnings"] = ostrzezenia
    wynik["seconds"] = round(time.time() - t0, 1)
    postep(tr("gotowe"), 1.0)
    return wynik


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    z = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    w = przygotuj(z, lambda s, ulamek=None: print("  " + s, flush=True))
    print("\n" + tr("Gotowe w {s} s: {dir}", s=w["seconds"], dir=w["folder"]))
    print(tr("Skopiowano {n} plików, płyt 3MF: {plates}", n=w["copied"], plates=len(w["plates"])))
    for o in w["warnings"]:
        print(tr("UWAGA: {msg}", msg=o))
