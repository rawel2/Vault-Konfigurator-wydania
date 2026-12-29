"""Etykiety frontów VAULT z napisem i symbolem (od 2026-11-02, prośba użytkownika: „uproszczona wersja, pasująca do
profili USSA” – wzorem labels.vi-kan.net).

Bryłą jest etykieta USSA z biblioteki użytkownika (nie z repozytorium – licencja): `Label.stl` (szuflady, skrzynki 2F/4F)
albo `Label for Sustainers.stl` (skrzynki 1F). Na płaskim wierzchu (Z max – lico widoczne we froncie) wypukły napis
i symbol (napisy.py) o wysokości h – drukowane licem do góry, drugi kolor od warstwy nad wierzchem etykiety (zmiana
filamentu na wysokości `gora`).

Kierunek: etykieta stoi we froncie tak jak w oknie 3D (CF.label: −X, −Y, Z), czyli czytamy wzdłuż −X pliku, „w górę”
to −Y – napis jest obrócony o 180° względem osi pliku. `Label.stl`: wierzch X 0,67–45,39, Y 0,7–19,93 mm, półokrągły
koniec (r 9,6) przy X min – w czytaniu po prawej, tam idzie symbol; `Label for Sustainers.stl`: wierzch X 0,21–37,93,
Y 0–19,86, zaokrąglone narożniki przy Y max – symbol po lewej (pomiar 2026-11-02).
"""
import re
import struct
import unicodedata
from pathlib import Path

import numpy as np

import napisy
from jezyk import tr

try:
    import manifold3d as m3d
except ImportError:
    m3d = None

PLIKI = {"d": "01. DRAWERS/07. Universal/Label.stl", "s": "02. SUSTAINERS/05. Universal/Label for Sustainers.stl"}
# pole napisu w układzie pliku po przesunięciu bryły do (0, 0, 0): X0, X1, Y0, Y1; strona symbolu w czytaniu
POLE = {"d": (3.3, 44.4, 2.0, 18.6, "prawo"), "s": (1.5, 36.6, 1.2, 17.8, "lewo")}
POLE_BEZ_SYMBOLU_D = 6.5  # bez symbolu napis nie wchodzi w półokrągły koniec (X0 dla „d”)
MARGINES = 0.8  # najmniejszy odstęp napisu i symbolu od krawędzi lica
DOMYSLNA = {"typ": "etykieta", "rodzaj": "d", "tekst": "", "symbol": "", "h": 0.4, "styl": "wypukly"}
# wklęsły napis (2026-11-02, prośba użytkownika: „wklęsłe – drukować kładąc na górnej stronie”): wycięty w licu na głębokość h,
# plik obrócony licem do stołu (gładkie lico, ostre litery). Najwyżej 0,6 mm – etykieta ma 2 mm, a w vault3 od spodu jest
# rowek 0,8 mm na łeb śruby. Wpuszczony (2026-11-03, prośba użytkownika: „litery bez wcięcia, tylko z innego filamentu”):
# jak wklęsły, a wycięcie wypełniają litery – osobna część na drugi filament (czesci(): lico i „_napis”)
WKLESLY_MAKS = 0.6
STYLE = ("wypukly", "wklesly", "wpuszczony")
_BAZY = {}


def parametry(p):
    q = dict(DOMYSLNA)
    q.update({k: v for k, v in (p or {}).items() if k in DOMYSLNA})
    q["typ"] = "etykieta"
    q["rodzaj"] = q["rodzaj"] if q["rodzaj"] in PLIKI else "d"
    q["tekst"] = str(q["tekst"] or "")[:60]
    q["symbol"] = q["symbol"] if q["symbol"] in napisy.SYMBOLE else ""
    q["styl"] = q["styl"] if q["styl"] in STYLE else "wypukly"
    # wpuszczony – najmniej 2 warstwy po 0,2 mm (prośba użytkownika 2026-11-03: „od razu zrób 2 warstwy”)
    q["h"] = round(max(0.4 if q["styl"] == "wpuszczony" else 0.2,
                       min(1.2 if q["styl"] == "wypukly" else WKLESLY_MAKS, float(q["h"] or 0.4))), 2)
    return q


def _fnv(s):
    """FNV-1a 32 bit (to samo w pojemniki.js – nazwa pliku)."""
    h = 0x811C9DC5
    for b in s.encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def _slug(s):
    s = s.replace("ł", "l").replace("Ł", "L")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")[:24]


def nazwa(q):
    """etykieta_szuflada_M3-12_sruba_1a2b3c – skrót z całego opisu (różne napisy o tym samym skrócie)."""
    n = "etykieta_" + ("szuflada" if q["rodzaj"] == "d" else "skrzynka_1F")
    if _slug(q["tekst"]):
        n += "_" + _slug(q["tekst"])
    if q["symbol"]:
        n += "_" + q["symbol"]
    dop = {"wypukly": ("", ""), "wklesly": ("_wklesly", "|w"), "wpuszczony": ("_wpuszczony", "|p")}[q["styl"]]
    return n + dop[0] + "_" + _fnv(f"{q['rodzaj']}|{q['tekst']}|{q['symbol']}|{q['h']:.2f}" + dop[1])[:6]


def _plik(rodzaj):
    import ustawienia
    bib = Path(ustawienia.wczytaj()["biblioteka"])
    p = bib / PLIKI[rodzaj]
    if p.exists():
        return p
    cel = Path(PLIKI[rodzaj]).name.lower()
    for k in bib.rglob("*.stl"):  # inna wersja biblioteki – inne foldery
        if k.name.lower().replace("  ", " ") == cel:
            return k
    raise ValueError(tr("Brak pliku {file} w bibliotece", file=PLIKI[rodzaj]))


def _wczytaj_stl(p):
    d = p.read_bytes()
    n = int.from_bytes(d[80:84], "little")
    if 84 + 50 * n == len(d):
        a = np.frombuffer(d, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n, offset=84)
        return a["v"].astype(np.float64)
    v = [list(map(float, l.split()[1:4])) for l in d.decode("ascii", "replace").splitlines() if l.strip().startswith("vertex")]
    return np.array(v, dtype=np.float64).reshape(-1, 3, 3)


def baza(rodzaj):
    """Etykieta USSA jako m3d.Manifold przesunięta do (0, 0, 0) – pamięć według pliku i daty zmiany."""
    p = _plik(rodzaj)
    klucz = (str(p), p.stat().st_mtime, p.stat().st_size)
    if _BAZY.get(rodzaj, (None,))[0] != klucz:
        t = _wczytaj_stl(p)
        t -= t.reshape(-1, 3).min(0)
        v, idx = np.unique(np.round(t.reshape(-1, 3), 4), axis=0, return_inverse=True)
        b = m3d.Manifold(m3d.Mesh(vert_properties=v.astype(np.float32), tri_verts=idx.reshape(-1, 3).astype(np.uint32)))
        if b.status() != m3d.Error.NoError:
            raise ValueError(tr("{file}: siatka z błędami – napraw bibliotekę (napraw_stl)", file=p.name))
        _BAZY[rodzaj] = (klucz, b)
    return _BAZY[rodzaj][1]


def napis(q):
    """Napis i symbol w układzie pliku (CrossSection) i wysokość liter w mm."""
    x0, x1, y0, y1, strona = POLE[q["rodzaj"]]
    if q["rodzaj"] == "d" and not q["symbol"]:
        x0 = POLE_BEZ_SYMBOLU_D
    cs, litera = napisy.uklad(q["tekst"], q["symbol"], x1 - x0, y1 - y0, strona)
    cs = cs.rotate(180).translate([x1, y1])  # czytanie wzdłuż −X, „w górę” = −Y
    # przycięte do lica z marginesem MARGINES – nic nie wychodzi poza zaokrąglony koniec ani krawędzie (zgłoszenie
    # użytkownika 2026-11-03: magnes wystawał poza łuk etykiety)
    b = baza(q["rodzaj"])
    lico = b.slice(b.bounding_box()[5] - 0.05).offset(-MARGINES, m3d.JoinType.Round)
    return (cs ^ lico) if not cs.is_empty() else cs, litera


def bryla(q):
    """Cała etykieta (wpuszczona – lico razem z literami; do opisu, szacunku i podglądu)."""
    cz = czesci(q)
    return cz[0][1] if len(cz) == 1 else cz[0][1] + cz[1][1]


def czesci(q):
    """Części do druku: [(dopisek nazwy pliku, Manifold)] – wypukła i wklęsła jedna, wpuszczona dwie: lico z wycięciem
    i „_napis” (litery wypełniające wycięcie równo z licem) w tym samym położeniu."""
    b = baza(q["rodzaj"])
    gora = b.bounding_box()[5]
    cs, _ = napis(q)
    if cs.is_empty():
        return [("", b)]
    if q["styl"] == "wypukly":
        return [("", b + m3d.Manifold.extrude(cs, q["h"] + 0.05).translate([0, 0, gora - 0.05]))]
    # wycięty w licu, plik licem w dół (obrót o 180° wokół X – napis od spodu czytelny, nie lustrzany)
    lico = (b - m3d.Manifold.extrude(cs, q["h"] + 0.05).translate([0, 0, gora - q["h"]])).rotate([180, 0, 0])
    x0, y0, z0, _, _, _ = lico.bounding_box()
    wynik = [("", lico.translate([-x0, -y0, -z0]))]
    if q["styl"] == "wpuszczony":
        litery = m3d.Manifold.extrude(cs, q["h"]).translate([0, 0, gora - q["h"]]).rotate([180, 0, 0])
        wynik.append(("_napis", litery.translate([-x0, -y0, -z0])))
    return wynik


def widok_frontu(q):
    """Etykieta ułożona jak we froncie (lico do góry – jak plik USSA) do okna 3D: (etykieta bez liter, litery albo None).
    Wypukła – litery na licu, wpuszczona – litery w wycięciu równo z licem, wklęsła – napis wycięty, a „litery” to cienka
    warstwa na dnie wycięcia (przeglądarka rysuje ją ciemniej – na wprost samo wycięcie w jednym kolorze nie było widać)."""
    b = baza(q["rodzaj"])
    gora = b.bounding_box()[5]
    cs, _ = napis(q)
    if cs.is_empty():
        return b, None
    if q["styl"] == "wypukly":
        return b, m3d.Manifold.extrude(cs, q["h"]).translate([0, 0, gora])
    litery = m3d.Manifold.extrude(cs, q["h"]).translate([0, 0, gora - q["h"]])
    lico = b - m3d.Manifold.extrude(cs, q["h"] + 0.05).translate([0, 0, gora - q["h"]])
    if q["styl"] == "wklesly":
        litery = m3d.Manifold.extrude(cs, 0.02).translate([0, 0, gora - q["h"] + 0.01])
    return lico, litery


def rzut(p):
    """Podgląd 2D w kierunku czytania (jak we froncie): obrys wierzchu, napis, wysokość liter, ostrzeżenia."""
    q = parametry(p)
    b = baza(q["rodzaj"])
    x0, y0, z0, x1, y1, z1 = b.bounding_box()
    obrys = b.slice(z1 - 0.05)
    cs, litera = napis(q)
    do_czyt = lambda c: [[(round(x1 - x, 3), round(y1 - y, 3)) for x, y in poly] for poly in c.to_polygons()]
    ostrz = []
    if q["tekst"].strip() and litera < 3.0:
        ostrz.append("litery niższe niż 3 mm – skróć napis albo podziel go na 2 linie")  # tłumaczy przeglądarka
    return {"name": nazwa(q), "params": q, "size": [round(x1 - x0, 2), round(y1 - y0, 2)], "top": round(z1, 2),
            "outline": do_czyt(obrys), "relief": do_czyt(cs) if not cs.is_empty() else [], "letter": litera, "warnings": ostrz}


_SYMBOLE_JSON = None


def symbole():
    """Grupy symboli z konturami (pole 10 × 10) do siatki wyboru w zakładce „Etykiety” – liczone raz."""
    global _SYMBOLE_JSON
    if _SYMBOLE_JSON is None:
        _SYMBOLE_JSON = {"grupy": [{"id": g, "symbole": [{"k": s, "p": [[[round(x, 1), round(y, 1)] for x, y in poly]
                                                                        for poly in napisy._symbol(s).to_polygons()]}
                                                         for s in lista]} for g, lista in napisy.GRUPY_SYMBOLI]}
    return _SYMBOLE_JSON
