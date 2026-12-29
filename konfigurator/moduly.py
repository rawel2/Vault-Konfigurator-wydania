"""Moduł XL² odwrócony – szuflada M po lewej, S po prawej (prośba użytkownika 2026-12-13, pomysł z Discorda: JettC radził
lustro w slicerze). Pochodna pliku USSA tworzona na komputerze użytkownika, tylko na własny użytek; oznaczenia USSA bez
zmian.

Samo lustro nie pasuje do sąsiednich warstw (pomiar 2026-12-13, XL4², przekroje w strefie ząbków): ząbki przy przodzie
to trapezy ze skośnymi bokami – po odbiciu wpadają w te same przerwy, ale skos idzie w drugą stronę i wchodzą
w listwy warstwy wyżej (50–200 mm² wspólnego pola na każdej wysokości; zwykły XL na XL – 0–4 mm²). Dlatego moduł
mieszany: wnętrze z odbicia (ścianka między szufladami, prowadnice, blokady, rowki krzywek kluczyków), a pasy styku na
całej szerokości – ząbki z napisem „align to connect” u góry, listwy i ramki zatrzasków u dołu – z oryginalnego pliku
(ścianka środkowa zaczyna się dopiero pod płytą wierzchu i kończy nad dnem – w pasach jej nie ma). Napisy USSA w pasach
zostają nieodbite.

Plik USSA leży pod kątem ~42,8° (szer. × wys. w XY, głębokość wzdłuż Z) – bryła jest prostowana, łączona i obracana
z powrotem, więc wynik leży na stole tak samo jak oryginał.
"""
import re
import threading

import numpy as np

import druk
from jezyk import tr

try:
    import manifold3d as m3d
except ImportError:
    m3d = None

PLIK = r"^01\. DRAWERS/06\. XL² Families/XL([3-7])²/XL\1² Module 1F\.stl$"
PAS_GORA = 6.0    # mm od czubków ząbków – ząbki 5,2 mm i wgłębiony napis „align to connect” ze strzałkami
PAS_DOL = 5.2     # mm od spodu – listwy i ramki zatrzasków ~5 mm; wyżej rowki krzywek kluczyków (z wnętrza – z odbicia)

_PAMIEC = {}
_LOCK = threading.Lock()


def parametry(p):
    p = p or {}
    rel = str(p.get("plik") or "")
    if "/../" in rel or not re.match(PLIK, rel):
        raise ValueError("modul")
    return {"typ": "modul_odwrocony", "plik": rel}


def nazwa(q):
    """modul_XL4-2_odwrocony – to samo w index.html (revModName)."""
    return f"modul_XL{re.match(PLIK, q['plik']).group(1)}-2_odwrocony"


def _otoczka(p):
    """Otoczka wypukła punktów 2D (łańcuch monotoniczny) – p: mała tablica kandydatów."""
    p = sorted(set(map(tuple, np.round(p, 6))))
    if len(p) < 3:
        return np.asarray(p)

    def strona(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    dol, gora = [], []
    for q in p:
        while len(dol) >= 2 and strona(dol[-2], dol[-1], q) <= 0:
            dol.pop()
        dol.append(q)
    for q in reversed(p):
        while len(gora) >= 2 and strona(gora[-2], gora[-1], q) <= 0:
            gora.pop()
        gora.append(q)
    return np.asarray(dol[:-1] + gora[:-1])


def kat_prostowania(xy):
    """Kąt (stopnie), o który trzeba obrócić XY, żeby prostokąt otaczający był najmniejszy, a dłuższy bok szedł wzdłuż X.
    Kandydaci do otoczki – punkty skrajne w 720 kierunkach; potem dokładnie po krawędziach otoczki."""
    a = np.radians(np.arange(0, 180, 0.25))
    d = np.stack([np.cos(a), np.sin(a)], 1)
    idx = []
    for i in range(0, len(d), 24):  # porcjami – 3 mln punktów × 720 kierunków naraz to ~17 GB
        pr = xy @ d[i:i + 24].T
        idx += [pr.argmax(0), pr.argmin(0)]
    idx = np.unique(np.concatenate(idx))
    h = _otoczka(xy[idx])
    best = None
    for i in range(len(h)):
        e = h[(i + 1) % len(h)] - h[i]
        t = -np.arctan2(e[1], e[0])
        c, s = np.cos(t), np.sin(t)
        r = h @ np.array([[c, s], [-s, c]])
        w, hh = np.ptp(r[:, 0]), np.ptp(r[:, 1])
        if best is None or w * hh < best[0]:
            best = (w * hh, t, w, hh)
    _, t, w, hh = best
    if hh > w:
        t += np.pi / 2
    return np.degrees(t)


def bryla_pliku(rel):
    """Moduł USSA (Manifold) w układzie pliku. Plik z błędami siatki – naprawa numpy jak w napraw_stl.py (kilkadziesiąt
    sekund dla XL; kopia w siatki_cache/fronty_naprawione, jak fronty z logo)."""
    with _LOCK:
        if rel in _PAMIEC:
            return _PAMIEC[rel]
    import logo
    p = druk.plik_w_korzeniu(rel)
    v = druk.wczytaj_stl(p).reshape(-1, 3)
    v = np.ascontiguousarray(v.astype(np.float32) + np.float32(0))
    u, inv = np.unique(v.view(np.dtype((np.void, 12))).ravel(), return_inverse=True)
    # pliki USSA leżą do kilku metrów od początku układu – geometria od minimum wierzchołków (jak pudelka._bryla_pliku)
    pkt = u.view(np.float32).reshape(-1, 3).astype(np.float64)
    b = m3d.Manifold(m3d.Mesh((pkt - pkt.min(0)).astype(np.float32), inv.reshape(-1, 3).astype(np.uint32)))
    if b.status() != m3d.Error.NoError:
        dst = logo._plik_naprawiony(rel, p.stat().st_size)
        if not dst.is_file():
            logo._napraw(rel, p, dst)
            if not dst.is_file():
                with logo._NAPRAWA_LOCK:
                    blad = logo._NAPRAWA.pop(rel, "")
                raise ValueError(tr("Moduł {plik} ma w bibliotece błędy siatki, których nie udało się naprawić – {blad}", plik=rel.rsplit("/", 1)[-1], blad=blad))
        b = logo._bryla(dst)[0]   # naprawiona kopia – też od minimum wierzchołków
    with _LOCK:
        if len(_PAMIEC) > 1:
            _PAMIEC.pop(next(iter(_PAMIEC)))
        _PAMIEC[rel] = b
    return b


def prostowanie(b):
    """(bryła wyprostowana: szerokość wzdłuż X, środek X = 0, Y od 0, Z od 0; funkcja cofająca do układu pliku)."""
    v = np.asarray(b.to_mesh().vert_properties, dtype=np.float64)[:, :3]
    kat = kat_prostowania(v[:, :2])
    r = b.rotate([0, 0, kat])
    bb = r.bounding_box()
    t = [-(bb[0] + bb[3]) / 2, -bb[1], -bb[2]]
    return r.translate(t), lambda m: m.translate([-x for x in t]).rotate([0, 0, -kat])


def hybryda(b):
    """Moduł mieszany z wyprostowanej bryły b: odbicie, a w pasach styku (cała szerokość) oryginał."""
    H = b.bounding_box()[4]
    duzo = 2000.0
    K = (m3d.Manifold.cube([duzo, PAS_GORA + 1, duzo]).translate([-duzo / 2, -1, -duzo / 2])
         + m3d.Manifold.cube([duzo, PAS_DOL + 1, duzo]).translate([-duzo / 2, H - PAS_DOL, -duzo / 2]))
    return (b ^ K) + (b.mirror([1, 0, 0]) - K)


def bryla(q):
    b, cofnij = prostowanie(bryla_pliku(q["plik"]))
    return cofnij(hybryda(b))
