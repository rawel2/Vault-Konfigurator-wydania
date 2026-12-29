"""Logo na frontach szuflad i skrzynek VAULT (2026-11-05, prośba użytkownika: „logo – jak etykieta, ale takie samo na każdej
przedniej ściance”).

Miejsce (pomiar 20 frontów, decyzja użytkownika): prawy dolny róg, w dolnym pasie 47 mm (jak front 1F: etykieta z lewej,
zamek na środku, zaślepki śrub) – jedyne miejsce wolne na każdym froncie. Logo dopasowuje się do proporcji (kwadrat na
osi etykiety, napis w pasie nad zaślepkami, wysokie przy krawędzi), a jego wymiary są wspólne dla projektu: największy
prostokąt o proporcjach logo, który mieści się na wszystkich frontach projektu (projekt bez S – większe logo).

Współrzędne miejsca: x – mm od prawej krawędzi frontu (widok z przodu), y – mm od dołu frontu. W pliku STL frontu lico
jest przy Z max, a front leży do góry nogami (widok z przodu: −X, −Y), więc x pliku (od min) = odległość od prawej
krawędzi, y pliku (od min) = odległość od góry.
"""
import hashlib
import json
import threading
from pathlib import Path

import numpy as np

import druk

try:
    import manifold3d as m3d
except ImportError:  # bez manifold3d – serwer działa, logo niedostępne
    m3d = None

TU = Path(__file__).resolve().parent
CACHE = TU / "siatki_cache"     # pochodne plików USSA – poza gitem (jak siatki3d)
WERSJA = 6           # 6: fronty z błędami siatki naprawiane (wcześniej puste miejsce w pamięci)
MARGINES = 1.5      # mm od każdej przeszkody (zaślepka, otwór, zaokrąglona krawędź)
POD_LICEM = (0.02, 1.05)  # przekroje pod licem: płaskie lico (wypukłe) i dno najgłębszego wycięcia (wpuszczone, wklęsłe)
PAS = 47.0          # dolny pas frontu (front 1F ma 46–47 mm)
ROG = 60.0          # strefa rogu: najwyżej tyle od prawej krawędzi (etykieta po lewej zajmuje 2,5–50 mm) – inaczej w M i XL
                    # logo trafiało między zaślepki, 55–128 mm od krawędzi
OS_ETYKIETY = 23.5  # środek etykiety od dołu frontu – preferowany środek logo
KROK = 0.25         # siatka dopasowania (mm)

_PAMIEC = {}
_LOCK = threading.Lock()


def _cache(rel, rozmiar):
    h = hashlib.sha1(f"logo{WERSJA}|{rel}|{rozmiar}".encode("utf-8")).hexdigest()[:20]
    return CACHE / f"logo{WERSJA}_{h}.json"


_FRONTY = {}
_LO = {}   # początek układu pliku frontu (min. wierzchołków) – podgląd logo w oknie 3D w układzie pliku USSA

# Fronty z oryginalnej paczki USSA z błędami siatki (zgłoszenie użytkownika 2026-11-06, Synology z vault2: „To logo nie
# mieści się na frontach projektu”): szuflady S1F, M1F, L1F i skrzynka XL1F nie dają szczelnej bryły manifold3d (pusta
# bryła → brak miejsca). Taki front program naprawia raz metodą numpy (tools/napraw_stl.py, jak cała biblioteka) w tle
# i trzyma kopię w siatki_cache/fronty_naprawione (pochodna pliku USSA – poza gitem). M1F, L1F, XL1F – kilka sekund,
# szuflada S1F (32 tys. złych krawędzi) – kilka minut. Naprawiona biblioteka (vault3) – bez naprawy.
NAPRAWIONE = CACHE / "fronty_naprawione"
_NAPRAWA = {}   # rel → "trwa" | komunikat błędu
_NAPRAWA_LOCK = threading.Lock()


class NaprawaFrontu(Exception):
    """Front z biblioteki ma błędy siatki – naprawa trwa w tle albo się nie udała (args[0] = rel, args[1] = błąd lub None)."""


def _bryla(p):
    """(Manifold przesunięty do (0, 0, 0), min, max wierzchołków) z pliku STL."""
    v = druk.wczytaj_stl(p).astype(np.float64).reshape(-1, 3)
    lo, hi = v.min(0), v.max(0)
    u, inv = np.unique(np.round(v - lo, 4), axis=0, return_inverse=True)
    return m3d.Manifold(m3d.Mesh(u.astype(np.float32), inv.reshape(-1, 3).astype(np.uint32))), lo, hi


def _plik_naprawiony(rel, rozmiar):
    h = hashlib.sha1(f"front|{rel}|{rozmiar}".encode("utf-8")).hexdigest()[:20]
    return NAPRAWIONE / f"{h}.stl"


def _napraw(rel, src, dst):
    """Wątek w tle: naprawa numpy jak w napraw_stl.py; wynik – plik dst albo komunikat błędu w _NAPRAWA."""
    try:
        import sys
        if str(TU / "tools") not in sys.path:
            sys.path.insert(0, str(TU / "tools"))
        import napraw_stl
        NAPRAWIONE.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(".tmp.stl")
        r = napraw_stl.napraw_plik(src, tmp, True, "numpy")
        if r.get("status") == "naprawiono" and _bryla(tmp)[0].status() == m3d.Error.NoError:
            tmp.replace(dst)
            with _NAPRAWA_LOCK:
                _NAPRAWA.pop(rel, None)
            return
        tmp.unlink(missing_ok=True)
        blad = r.get("pominieto") or r.get("blad") or r.get("status")
    except Exception as e:  # noqa: BLE001
        blad = f"{type(e).__name__}: {e}"
    with _NAPRAWA_LOCK:
        _NAPRAWA[rel] = str(blad)


def _front(rel):
    """Front USSA jako Manifold przesunięty do (0, 0, 0), wymiary W, H i poziom lica Z – pamięć na kilka ostatnich plików.
    Front z błędami siatki – naprawiona kopia z siatki_cache; bez niej naprawa w tle i NaprawaFrontu."""
    if rel not in _FRONTY:
        if len(_FRONTY) > 6:
            _FRONTY.pop(next(iter(_FRONTY)))
        p = druk.plik_w_korzeniu(rel)
        b, lo, hi = _bryla(p)
        if b.status() != m3d.Error.NoError:
            dst = _plik_naprawiony(rel, p.stat().st_size)
            if not dst.is_file():
                with _NAPRAWA_LOCK:
                    stan = _NAPRAWA.get(rel)
                    if stan is None:
                        _NAPRAWA[rel] = "trwa"
                        threading.Thread(target=_napraw, args=(rel, p, dst), daemon=True).start()
                raise NaprawaFrontu(rel, None if stan in (None, "trwa") else stan)
            # naprawiona kopia ma środek w (0, 0, 0) – geometria od jej minimum, położenie (lo) z pliku USSA (okno 3D)
            b = _bryla(dst)[0]
        W, H, Zmax = (hi - lo).tolist()
        # poziom lica: pierwszy (od góry) przekrój o polu ≥ 30 % obrysu – drobne występy ponad licem (S2F: 0,26 mm,
        # ~20 mm²) nie są licem
        Z = Zmax
        for dz in np.arange(0.01, 3.0, 0.01):
            if b.slice(Zmax - dz).area() >= 0.3 * W * H:
                lo_, hi_ = Zmax - dz, Zmax - dz + 0.01   # dokładniej: bisekcja do 0,0001 mm (logo nie może wystawać nad lico)
                for _ in range(8):
                    sr = (lo_ + hi_) / 2
                    lo_, hi_ = (sr, hi_) if b.slice(sr).area() >= 0.3 * W * H else (lo_, sr)
                Z = lo_
                break
        _FRONTY[rel] = (b, W, H, Z)
        _LO[rel] = lo.tolist()
    return _FRONTY[rel]


def wolne(rel):
    """Wolne płaskie lico frontu w dolnym pasie i strefie rogu (ROG): {"W", "H", "polys": [[[x, y], …], …]} we współrzędnych
    miejsca (od prawej, od dołu), z marginesem. Liczone raz na plik (pamięć i siatki_cache)."""
    p = druk.plik_w_korzeniu(rel)
    plik = _cache(rel, p.stat().st_size)
    with _LOCK:
        if plik in _PAMIEC:
            return _PAMIEC[plik]
        if plik.is_file():
            _PAMIEC[plik] = json.loads(plik.read_text(encoding="utf-8"))
            return _PAMIEC[plik]
        bryla, W, H, Z = _front(rel)
        # materiał tuż pod licem i na dnie najgłębszego wycięcia, bez tego, co wystaje ponad lico, z marginesem od wszystkiego
        # (jeden przekrój 0,3 mm pod licem przepuszczał 0,7 mm³ logo poza materiał w M1F)
        lico = (bryla.slice(Z - POD_LICEM[0]) ^ bryla.slice(Z - POD_LICEM[1])) - bryla.slice(Z + 0.02).offset(MARGINES, m3d.JoinType.Round)
        lico = lico.offset(-MARGINES, m3d.JoinType.Round)
        # y pliku = od góry → od dołu: odbicie i przesunięcie o H; okno: strefa rogu, dolny pas
        lico = lico.mirror([0, 1]).translate([0, H]) ^ m3d.CrossSection.square([min(ROG, W / 2), min(PAS, H)])
        dane = {"W": round(W, 2), "H": round(H, 2), "polys": [[[round(float(a), 3), round(float(b), 3)] for a, b in pl]
                                                               for pl in lico.to_polygons()]}
        CACHE.mkdir(exist_ok=True)
        tymczasowy = plik.with_suffix(".tmp")
        tymczasowy.write_text(json.dumps(dane), encoding="utf-8")
        tymczasowy.replace(plik)
        _PAMIEC[plik] = dane
        return dane


def wspolne(rels):
    """Część wspólna wolnych miejsc frontów (CrossSection, współrzędne miejsca)."""
    cs = None
    for rel in dict.fromkeys(rels):
        c = m3d.CrossSection(wolne(rel)["polys"])
        cs = c if cs is None else cs ^ c
    return cs


def _raster(cs):
    """Maska (wiersze = y od dołu, kolumny = x od prawej) środków komórek KROK × KROK leżących w cs (parzysto-nieparzyście)."""
    b = cs.bounds()
    nx, ny = int(np.ceil(b[2] / KROK)), int(np.ceil(b[3] / KROK))
    xs, ys = (np.arange(nx) + 0.5) * KROK, (np.arange(ny) + 0.5) * KROK
    m = np.zeros((ny, nx), bool)
    polys = [np.asarray(p) for p in cs.to_polygons()]
    for j, y in enumerate(ys):
        xc = []
        for p in polys:
            a, c = p, np.roll(p, -1, axis=0)
            s = ((a[:, 1] <= y) & (c[:, 1] > y)) | ((c[:, 1] <= y) & (a[:, 1] > y))
            xc.extend(a[s, 0] + (y - a[s, 1]) * (c[s, 0] - a[s, 0]) / (c[s, 1] - a[s, 1]))
        xc = np.sort(xc)
        for k in range(0, len(xc) - 1, 2):
            m[j] |= (xs >= xc[k]) & (xs <= xc[k + 1])
    return m


def miejsce(rels, proporcja):
    """Największy prostokąt o proporcjach szer/wys = proporcja na wszystkich frontach rels, możliwie blisko osi etykiety
    i prawej krawędzi. Zwraca {"w", "h", "x", "y"} – x, y = środek (od prawej, od dołu) albo None, gdy brak miejsca."""
    cs = wspolne(rels)
    if cs is None or cs.is_empty():
        return None
    m = _raster(cs)
    ny, nx = m.shape
    calka = np.zeros((ny + 1, nx + 1), np.int32)
    calka[1:, 1:] = m.cumsum(0).cumsum(1)

    def pasuje(h):
        ch, cw = int(np.ceil(h / KROK)), int(np.ceil(h * proporcja / KROK))
        if ch > ny or cw > nx or ch < 1 or cw < 1:
            return None
        s = calka[ch:, cw:] - calka[:-ch, cw:] - calka[ch:, :-cw] + calka[:-ch, :-cw]
        j, i = np.nonzero(s == ch * cw)
        return (j, i, ch, cw) if len(j) else None

    lo, hi = 0.0, PAS
    while hi - lo > KROK / 2:
        sr = (lo + hi) / 2
        lo, hi = (sr, hi) if pasuje(sr) else (lo, sr)
    r = pasuje(lo)
    if not r:
        return None
    j, i, ch, cw = r
    cy, cx = (j + ch / 2) * KROK, (i + cw / 2) * KROK
    k = np.argmin(np.abs(cy - OS_ETYKIETY) + 0.2 * cx)
    return {"w": round(lo * proporcja, 2), "h": round(lo, 2), "x": round(float(cx[k]), 2), "y": round(float(cy[k]), 2)}



# ---------- kształt logo ----------
MAKS_SVG = 300_000   # znaków – plik SVG idzie w parametrach (JSON zlecenia, nazwa pliku z jego skrótu)
KROKI_KRZYWEJ = 16


def _svg(tekst):
    """Wypełnione kształty z SVG (path, rect, circle, ellipse, polygon… – fontTools.svgLib) jako CrossSection; oś y w górę.
    Same linie bez wypełnienia nie dają kształtu."""
    from fontTools.pens.basePen import BasePen
    from fontTools.svgLib.path import SVGPath

    class Pioro(BasePen):
        def __init__(self):
            super().__init__(None)
            self.k = []
        def _moveTo(self, p):
            self.k.append([p])
        def _lineTo(self, p):
            self.k[-1].append(p)
        def _curveToOne(self, p1, p2, p3):
            (x0, y0) = self.k[-1][-1]
            for i in range(1, KROKI_KRZYWEJ + 1):
                t = i / KROKI_KRZYWEJ; u = 1 - t
                self.k[-1].append((u ** 3 * x0 + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                                   u ** 3 * y0 + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
        def _qCurveToOne(self, p1, p2):
            (x0, y0) = self.k[-1][-1]
            for i in range(1, KROKI_KRZYWEJ + 1):
                t = i / KROKI_KRZYWEJ; u = 1 - t
                self.k[-1].append((u * u * x0 + 2 * u * t * p1[0] + t * t * p2[0], u * u * y0 + 2 * u * t * p1[1] + t * t * p2[1]))
        def _closePath(self):
            pass
        def _endPath(self):
            pass

    pen = Pioro()
    SVGPath.fromstring(tekst.encode("utf-8") if isinstance(tekst, str) else tekst).draw(pen)
    kont = [[(float(x), -float(y)) for x, y in k] for k in pen.k if len(k) >= 3]
    regula = m3d.FillRule.EvenOdd if "evenodd" in tekst else m3d.FillRule.NonZero
    return m3d.CrossSection(kont, regula) if kont else m3d.CrossSection()


def ksztalt(q):
    """Kształt logo (CrossSection) przesunięty do (0, 0) – proporcje z jego obrysu. q: {"zrodlo": "ikona" | "napis" | "svg",
    "symbol", "tekst", "svg"}; napis może mieć symbol (jak etykiety – grupa na środku)."""
    import napisy
    z = q.get("zrodlo")
    if z == "svg":
        cs = _svg(str(q.get("svg") or "")[:MAKS_SVG])
    elif z == "ikona":
        cs = napisy._symbol(q.get("symbol")) if q.get("symbol") in napisy.SYMBOLE else None
    else:
        cs, _ = napisy.uklad(q.get("tekst") or "", q.get("symbol"), 2000, 10, "srodek", maks_litera=100)
    if cs is None or cs.is_empty():
        return None
    b = cs.bounds()
    if b[2] - b[0] < 1e-6 or b[3] - b[1] < 1e-6:
        return None
    return cs.translate([-b[0], -b[1]])



# ---------- front z logo ----------
STYLE = ("wypukly", "wklesly", "wpuszczony")
GLEBOKOSCI = (0.4, 0.6, 0.8, 1.0)
FRONT_RX = r"^0[12]\. [^/]+/0\d\. [SMLX]+ Families/(Facades/[^/]+|[^/]*facade[^/]*)\.stl$"  # 20 frontów, bez Facade Cap


def _logo_q(p):
    p = p if isinstance(p, dict) else {}
    z = p.get("zrodlo") if p.get("zrodlo") in ("ikona", "napis", "svg") else "napis"
    q = {"zrodlo": z}
    if z == "svg":
        q["svg"] = str(p.get("svg") or "")[:MAKS_SVG]
    else:
        q["symbol"] = str(p.get("symbol") or "")[:40]
        if z == "napis":
            q["tekst"] = str(p.get("tekst") or "")[:60]
    return q


def parametry_frontu(p):
    import re
    p = p or {}
    rel = str(p.get("front") or "")
    if not re.search(FRONT_RX, rel, re.I) or "/../" in rel:
        raise ValueError("front")
    def liczba(k, d, a, b):
        try:
            return round(max(a, min(b, float(p.get(k, d)))), 2)
        except (TypeError, ValueError):
            return d
    gl = liczba("gl", 0.6, 0.2, 1.0)
    return {"typ": "front_logo", "front": rel, "logo": _logo_q(p.get("logo")), "w": liczba("w", 14, 1, 60), "h": liczba("h", 14, 1, 47),
            "x": liczba("x", 17, 0, 60), "y": liczba("y", 23.5, 0, 47), "styl": p.get("styl") if p.get("styl") in STYLE else "wpuszczony",
            "gl": min(GLEBOKOSCI, key=lambda g: abs(g - gl))}


def nazwa_frontu(q):
    """front_<szuflada|skrzynka>_<S2F>_logo[_wkl|_wyp]_<skrót parametrów logo i miejsca>."""
    import re
    from etykiety import _fnv
    rodz = "szuflada" if q["front"].upper().startswith("01.") else "skrzynka"
    m = re.search(r"([SMLX]+\d?F)", Path(q["front"]).name.replace("XL Facade 1F", "XL1F"), re.I)
    klucz = json.dumps([q["front"], q["logo"], q["w"], q["h"], q["x"], q["y"], q["styl"], q["gl"]], ensure_ascii=False, sort_keys=True)
    styl = {"wypukly": "_wyp", "wklesly": "_wkl", "wpuszczony": ""}[q["styl"]]
    return f"front_{rodz}_{(m.group(1) if m else 'X').upper()}_logo{styl}_{_fnv(klucz)[:8]}"


def _plan_logo(q):
    """Logo (CrossSection) na licu frontu w układzie przesuniętym do (0, 0): wymiary i środek z q, obrót o 180°."""
    front, W, H, Z = _front(q["front"])
    cs = ksztalt(q["logo"])
    if cs is None:
        return None, Z
    b = cs.bounds()
    k = min(q["w"] / (b[2] - b[0]), q["h"] / (b[3] - b[1]))
    cs = cs.scale([k, k]).translate([-(b[2] - b[0]) * k / 2, -(b[3] - b[1]) * k / 2]).rotate(180).translate([q["x"], H - q["y"]])
    return cs, Z


def podglad_logo(q):
    """Samo logo do okna 3D w układzie pliku USSA (jak siatka frontu z /api/siatka): wypukłe – nad licem, wpuszczone
    i wklęsłe – cienka warstwa na licu (okno rysuje je kolorem logo albo ciemniej)."""
    cs, Z = _plan_logo(q)
    if cs is None:
        return m3d.Manifold()
    lo = _LO[q["front"]]
    g = q["gl"] if q["styl"] == "wypukly" else 0.06
    return m3d.Manifold.extrude(cs, g).translate([lo[0], lo[1], lo[2] + Z])


def czesci_frontu(q):
    """[(dopisek nazwy, Manifold)]: front z logo; wpuszczone – front z wycięciem i „_napis” (logo równo z licem, drugi
    filament). Front leży jak plik USSA (lico do góry, Z max), w układzie przesuniętym do (0, 0, 0)."""
    front = _front(q["front"])[0]
    # logo czytane z przodu: w pliku front leży do góry nogami (widok −X, −Y) – obrót o 180°, środek w miejscu
    cs, Z = _plan_logo(q)
    if cs is None:
        return [("", front)]
    g = q["gl"]
    if q["styl"] == "wypukly":
        return [("", front + m3d.Manifold.extrude(cs, g + 0.05).translate([0, 0, Z - 0.05]))]
    wyc = front - m3d.Manifold.extrude(cs, g + 0.05).translate([0, 0, Z - g])
    if q["styl"] == "wklesly":
        return [("", wyc)]
    return [("", wyc), ("_napis", m3d.Manifold.extrude(cs, g).translate([0, 0, Z - g]))]


if __name__ == "__main__":  # python logo.py – miejsce na wszystkich frontach z katalog.js dla kilku proporcji
    import re
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    kat = (TU / "katalog.js").read_text(encoding="utf-8")
    pliki = json.loads(kat[kat.index("VAULT_FILES = [") + 14:kat.index("];") + 1])
    fronty = [p for p in pliki if re.search(FRONT_RX, p, re.I)]
    print(len(fronty), "frontów")
    for prop in (1.0, 4.4, 0.41):
        print(prop, miejsce(fronty, prop))
