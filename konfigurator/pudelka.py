"""Pudełka szuflad VAULT z pliku USSA, zmienione na komputerze użytkownika (2026-11-09, prośba użytkownika; zgoda USSA
Design na pochodne tworzone lokalnie – tylko na własny użytek, oznaczenia USSA bez zmian; pomysły z VAULTaway):

- „bez otworów” – zalane otwory na piny przegródek Grid Dividers w dnie (szuflada bez przegródek),
- „z płytą” – płyta gridfinity wtopiona w dno (jedna część zamiast pudełka i płyty USSA), pod każdą kieszenią otwór
  w dnie 36,3 mm (oszczędność filamentu – prośba użytkownika); otwory na piny między kieszeniami zalane.

Pomiar 45 pudełek S/M/L (vault2 i vault3, 2026-11-09, wszystkie szczelne w manifold3d): dno 3,0 mm (wierzch na Z 3,0
od spodu pliku), otwory – walce Ø 4,0 przez dno, zamknięte tylko najniższą warstwą (0–0,2 mm), siatka co 10,5 mm
(S4: 12 × 16 = 192, L7: 26 × 28 = 728). W pliku: X szerokość, Y głębokość (przód przy Y max – przednia ścianka 6,6 mm
z wycięciem na krzywkę zamka, tylna 3,0), Z wysokość (dno przy Z min), ścianki boczne 4,2 mm. Wnętrze nad dnem
nie jest zamkniętym konturem (wycięcie w przedniej ściance) – płyta to prostokąt wnętrza wchodzący 0,3 mm w ścianki.

Przednia ścianka (6,6 mm) ma tuż nad dnem szczelinę 4 mm wysoką, 5,8 mm głęboką (do 0,92 mm od lica) prawie na całą
szerokość – wsuwa się w nią przód płyty USSA (płyta 4 mm, 42·d + 8 mm, kieszenie 6 mm od przedniej krawędzi), więc
kieszenie zaczynają się 6,92 mm od przodu pudełka (S4 – 94,88 mm od tyłu do środka siatki). Pomiar S4 2026-11-09.

Biblioteka z 18.11.2026 ma obok starych pudełka „… Upd.stl” – od 2026-12-22 źródłem jest Upd, gdy jest w bibliotece:
podpórka w szczelinie na ślizg stoi tam na słupkach 1 × 1 mm zamiast ~0,5 × 0,7 (stare drukują się jako kropki po ok. 0,8 mm
ścieżki – ścianka nad nimi potrafi zacząć się w powietrzu). Pomiar 45 par: te same wymiary, otwory na piny i wycięcie zamka,
wnętrze nad dnem bez zmian; dno 3,2 mm zamiast 3,0 (S3 i S4 4F odwrotnie), pełna tylna ścianka.

Płyta jak płyta USSA tego pudełka („zwykła płyta”): S 3, M 5, L 6 kratek × d, na środku szerokości – te same układy pojemników i okno 3D. Profil
kieszeni – standardowa płyta gridfinity 4,65 mm z pojemniki.py (pojemniki stoją na dnie pudełka, wysokość jak na płycie
generowanej). XL – pominięte (pudełko w pliku pod kątem 47,2°, osobny tylny panel).
"""
import re
import threading
from pathlib import Path

import numpy as np

import druk
from jezyk import tr

try:
    import manifold3d as m3d
except ImportError:
    m3d = None

PLIK_RX = r"^01\. DRAWERS/0[1-3]\. [SML] Families/([SML])([3-7])/Boxes/\1\2 Box ([124])F( Upd)?\.stl$"
DNO = 3.0            # wierzch dna nad spodem pliku; w pudełkach „Upd” i starych S3/S4 4F 3,2 mm – patrz _dno
SCIANKA_BOK, SCIANKA_TYL, SCIANKA_PRZOD = 4.2, 3.0, 6.6
W_SCIANKE = 0.3      # płyta wchodzi w ścianki (zrośnięcie bez szczeliny)
R_OTWORU = 2.1       # zalewka otworu Ø 4,0 z zapasem
KOLUMNY = {"S": 3, "M": 5, "L": 6}
OD_PRZODU = 12.75    # przód kieszeni od przodu pudełka: płyta USSA leży na dnie dosunięta do przedniej ścianki (przód
                     # 6,75 mm od przodu pudełka, tył przy tylnej ściance), kieszenie 6 mm od jej przedniej krawędzi
OKNO_WCIECIE = 2.85  # otwór w dnie pod kieszenią = dno kieszeni (42 − 2 · 2,85 = 36,3 mm)
# Zamek (zgłoszenie 10, pomiar 2026-12-14 płyt USSA S4, M3, M5, L5 dosuniętych do przedniej ścianki – wszystkie jednakowe):
# krzywka kluczyka schodzi przez przerwę w przedniej ściance i wycięcie w dnie 45,8 × 10 mm do rowka w dnie modułu. Płyta
# USSA ma przy zamku wcięcie o skośnych ściankach: przy dnie ±23,97 mm i 11,15 mm od przodu pudełka, w górę o 0,75 mm na
# każdy mm wysokości – leży na dnie za wycięciem, bez nawisów. Płyta w dnie ma to samo wcięcie. Do 1.1.49 płyta była
# przesunięta o 5,8 mm do przodu (przyjęta „szczelina” w przedniej ściance to zamknięta komora wewnątrz ścianki).
ZAMEK_POL, ZAMEK_GLEB, ZAMEK_SKOS = 23.97, 11.15, 0.75

_PAMIEC = {}
_LOCK = threading.Lock()


def parametry(p):
    p = p or {}
    rel = str(p.get("plik") or "")
    m = re.match(PLIK_RX, rel, re.I)
    if not m or "/../" in rel:
        raise ValueError("pudelko")
    return {"typ": "pudelko", "plik": rel, "fam": m.group(1).upper(), "d": int(m.group(2)), "h": int(m.group(3)),
            "plyta": bool(p.get("plyta"))}


def nazwa(q):
    """pudelko_S4_1F_plyta / pudelko_S4_1F_bez_otworow – to samo w index.html (boxGenFile)."""
    return f"pudelko_{q['fam']}{q['d']}_{q['h']}F_" + ("plyta" if q["plyta"] else "bez_otworow")


def _bryla_pliku(rel):
    """Pudełko USSA jako Manifold przesunięty do (0, 0, 0) – pamięć na 2 ostatnie pliki."""
    with _LOCK:
        if rel in _PAMIEC:
            return _PAMIEC[rel]
    # wierzchołki łączone dokładnie po wartościach z pliku (jak slicer i sprawdz_stl) – logo._bryla zaokrągla do
    # 0,0001 mm, co w naprawionej bibliotece (rozsunięte zbieżne wierzchołki) dawało 251 krawędzi nierozmaitościowych
    v = druk.wczytaj_stl(druk.plik_w_korzeniu(rel)).reshape(-1, 3)
    v = np.ascontiguousarray(v.astype(np.float32) + np.float32(0))
    u, inv = np.unique(v.view(np.dtype((np.void, 12))).ravel(), return_inverse=True)
    pkt = u.view(np.float32).reshape(-1, 3).astype(np.float64)
    lo, hi = pkt.min(0), pkt.max(0)
    b = m3d.Manifold(m3d.Mesh((pkt - lo).astype(np.float32), inv.reshape(-1, 3).astype(np.uint32)))
    if b.status() != m3d.Error.NoError:
        raise ValueError(tr("Pudełko {plik} ma w bibliotece błędy siatki – napraw bibliotekę (napraw_stl) albo użyj zwykłego pudełka.", plik=Path(rel).name))
    with _LOCK:
        if len(_PAMIEC) > 1:
            _PAMIEC.pop(next(iter(_PAMIEC)))
        _PAMIEC[rel] = (b, (hi - lo).tolist(), lo.tolist())
    return _PAMIEC[rel]


def _pole(c):
    x, y = c[:, 0], c[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def _dno(b):
    """Wierzch dna tego pliku: 3,0 albo 3,2 mm (pudełka Upd, stare S3/S4 4F) – czy na 3,1 mm jest jeszcze pełne dno."""
    x0, y0, _, x1, y1, _ = b.bounding_box()
    return DNO + 0.2 if b.slice(DNO + 0.1).area() > 0.5 * (x1 - x0) * (y1 - y0) else DNO


def _zalewki(b):
    """Walce w otworach na piny (wykryte w przekroju dna: małe otwory o polu ~12,6 mm²), do wierzchu dna."""
    dno = _dno(b)
    srodki = [np.asarray(c).mean(0) for c in b.slice(DNO / 2).to_polygons() if -20 < _pole(np.asarray(c)) < -5]
    return [m3d.Manifold.cylinder(dno - 0.1, R_OTWORU, circular_segments=24).translate([x, y, 0.1]) for x, y in srodki]


def _srodki(q, W, D):
    import pojemniki as P
    c, r = KOLUMNY[q["fam"]], q["d"]
    cx, cy = W / 2, D - OD_PRZODU - r * P.KRATKA / 2
    return [(cx + (i - (c - 1) / 2) * P.KRATKA, cy + (j - (r - 1) / 2) * P.KRATKA) for i in range(c) for j in range(r)]


def plyta(q, b, W, D):
    """Płyta w dnie (bez pudełka): prostokąt wnętrza od wierzchu dna na 4,65 mm z kieszeniami gridfinity jak w płycie
    USSA. Naddatek w ścianki tylko tam, gdzie jest ścianka (w przerwie przy zamku – nie); przy zamku wcięcie jak w płycie
    USSA (`_zamek`)."""
    import pojemniki as P
    x0, x1 = SCIANKA_BOK - W_SCIANKE, W - SCIANKA_BOK + W_SCIANKE
    y0, y1 = SCIANKA_TYL - W_SCIANKE, D - SCIANKA_PRZOD + W_SCIANKE
    rect = m3d.CrossSection.square([x1 - x0, y1 - y0]).translate([x0, y0])
    wn = m3d.CrossSection.square([W - 2 * SCIANKA_BOK, D - SCIANKA_TYL - SCIANKA_PRZOD]).translate([SCIANKA_BOK, SCIANKA_TYL])
    obrys = rect - ((rect - wn) - b.slice(DNO + 2.0))  # naddatek tylko w ścianki
    blok = m3d.Manifold.extrude(obrys, P.H_PLYTY + 0.05).translate([0, 0, DNO - 0.05])
    kiesz = P._profil(P.KRATKA, P.KRATKA, P.R_PLYTY, P.PLYTA_PROFIL + [(P.H_PLYTY + 1, 0.0)])
    return blok - m3d.Manifold.batch_boolean([kiesz.translate([x, y, DNO]) for x, y in _srodki(q, W, D)] + _zamek(W, D), m3d.OpType.Add)


def _zamek(W, D):
    """Miejsce na krzywkę zamka (zgłoszenie 10): wcięcie o skośnych ściankach jak w płycie USSA."""
    import pojemniki as P
    z0, z1 = DNO - 0.05, DNO + P.H_PLYTY + 0.05

    def warstwa(z):
        k = (z - DNO) * ZAMEK_SKOS
        pol, gl = ZAMEK_POL + k, ZAMEK_GLEB + k
        return m3d.Manifold.cube([2 * pol, gl + 1, 0.01]).translate([W / 2 - pol, D - gl, z])
    return [m3d.Manifold.batch_hull([warstwa(z0), warstwa(z1)])]


def _okna(q, W, D):
    """Otwory w dnie pod kieszeniami (oszczędność filamentu – prośba użytkownika 2026-11-09): obrys dna kieszeni
    (wcięcie 2,85 mm, jak kieszeń otwarta od spodu w płycie generowanej) – pojemnik opiera się stopką o profil kieszeni."""
    import pojemniki as P
    a = P.KRATKA - 2 * OKNO_WCIECIE
    # do 0,5 mm nad DNO: pudełka Upd (i S3/S4 4F) z biblioteki 18.11.2026 mają dno 3,2 mm – przy 3,1 nad otworem zostawała błonka
    # 0,1 mm (nawis); kieszeń jest tam już szersza od otworu, więc płyty to nie podcina
    okno = m3d.Manifold.extrude(P._prostokat(a, a, P.R_PLYTY - OKNO_WCIECIE), DNO + 0.6).translate([0, 0, -0.1])
    return m3d.Manifold.batch_boolean([okno.translate([x, y, 0]) for x, y in _srodki(q, W, D)], m3d.OpType.Add)


def bryla(q):
    b, (W, D, _), _lo = _bryla_pliku(q["plik"])
    dod = _zalewki(b)
    if q["plyta"]:
        dod.append(plyta(q, b, W, D))
    wynik = m3d.Manifold.batch_boolean([b] + dod, m3d.OpType.Add)
    return wynik - _okna(q, W, D) if q["plyta"] else wynik


def podglad_plyty(q):
    """Okno 3D: sama płyta w układzie pliku pudełka (pudełko rysuje się z uproszczonej siatki pliku USSA)."""
    b, (W, D, _), lo = _bryla_pliku(q["plik"])
    return plyta(q, b, W, D).translate(lo)


def do_stl(b):
    """(wierzchołki float32, trójkąty) do pliku STL. Pudełka USSA to zupa mikrotrójkątów: manifold3d zostawia w wyniku
    wierzchołki o tym samym położeniu i różnych indeksach (S4 z naprawionej biblioteki: 249 krawędzi nierozmaitościowych
    po zapisie, plik źródłowy – 0) i płaskie powłoki bez objętości. Powłoki < 1 mm³ odrzucone, zbieżne wierzchołki
    rozsunięte jak w naprawie siatek (napraw_stl.rozsun, ≤ 0,002 mm) – po zapisie 0 błędów."""
    import sys
    if str(Path(__file__).resolve().parent / "tools") not in sys.path:
        sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
    import napraw_stl
    cz = [c for c in b.decompose() if c.volume() > 1.0]
    if len(cz) > 1:
        b = m3d.Manifold.batch_boolean(cz, m3d.OpType.Add)
    elif cz:
        b = cz[0]
    m = b.to_mesh()
    v = np.asarray(m.vert_properties, dtype=np.float64)[:, :3]
    t = np.asarray(m.tri_verts, dtype=np.int64)
    v, _ = napraw_stl.rozsun(v, t)
    v, t = napraw_stl.oczysc(v.astype(np.float32), t)
    return v.astype(np.float32), t.astype(np.uint32)
