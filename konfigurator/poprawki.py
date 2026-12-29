"""Poprawki pasowania części USSA, zmienione na komputerze użytkownika (2026-12-02, prośba użytkownika po przeglądzie
VAULTaway – pomysł stamtąd, kształt liczony u nas; zgoda USSA Design na pochodne tworzone lokalnie – tylko na własny
użytek, oznaczenia USSA bez zmian):

- zaślepka frontu (`Facade Cap.stl`) powiększona w poziomie o 1/2/3 % – ciaśniej w pogłębieniu frontu Ø 10 mm
  (zaślepka z biblioteki USSA Ø 9,84 → 9,94 / 10,04 / 10,13; wysokość bez zmian),
- pręty zawiasów skrzynek (`S-M Rods.stl`, `L-XL Rods.stl`, plik = 2 pręty) z trzonem grubszym o 1/2/3 %, łeb
  i jego zaokrąglenie bez zmian – pręt mniej lata w zawiasach i nie wypada.

Pomiar 2026-12-02 (vault4, przekroje manifold3d): pręt leży wzdłuż X płaskim spodem na Z = 0 (łeb 18 × 12,65 mm,
zaokrąglenie do trzonu na 5 mm), trzon – okrąg Ø 7,9 ze ściętym spodem (wysokość 7,6), rowek ~0,5 mm na ~1 mm długości;
oba pręty w pliku łbami w przeciwne strony. Otwory w zawiasach (S-M 1F, L 2-4F, S / L-XL Hinge Top) – Ø 8,3: luz
0,4 mm na średnicy, po pogrubieniu 0,32 / 0,24 / 0,16 mm.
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

PLIKI = {
    "zaslepka": r"^01\. DRAWERS/07\. Universal/Facade Cap\.stl$",
    "pret": r"^02\. SUSTAINERS/05\. Universal/Rods/(S-M|L-XL) Rods\.stl$",
}
PROCENTY = (1, 2, 3)

_PAMIEC = {}
_LOCK = threading.Lock()


def parametry(p):
    p = p or {}
    rel, rodzaj = str(p.get("plik") or ""), p.get("rodzaj")
    if rodzaj not in PLIKI or "/../" in rel or not re.match(PLIKI[rodzaj], rel, re.I):
        raise ValueError("poprawka")
    proc = int(p.get("proc") or 0)
    if proc not in PROCENTY:
        raise ValueError("poprawka")
    return {"typ": "poprawka", "rodzaj": rodzaj, "plik": rel, "proc": proc}


def nazwa(q):
    """zaslepka_frontu_2proc / prety_zawiasow_S-M_2proc – to samo w index.html (fitGenName)."""
    if q["rodzaj"] == "zaslepka":
        return f"zaslepka_frontu_{q['proc']}proc"
    return f"prety_zawiasow_{re.match(PLIKI['pret'], q['plik'], re.I).group(1).upper()}_{q['proc']}proc"


def _bryla_pliku(rel):
    """Część USSA jako Manifold przesunięty do (0, 0, 0); wierzchołki łączone dokładnie po wartościach z pliku."""
    with _LOCK:
        if rel in _PAMIEC:
            return _PAMIEC[rel]
    v = druk.wczytaj_stl(druk.plik_w_korzeniu(rel)).reshape(-1, 3)
    v = np.ascontiguousarray(v.astype(np.float32) + np.float32(0))
    u, inv = np.unique(v.view(np.dtype((np.void, 12))).ravel(), return_inverse=True)
    pkt = u.view(np.float32).reshape(-1, 3).astype(np.float64)
    lo = pkt.min(0)
    b = m3d.Manifold(m3d.Mesh((pkt - lo).astype(np.float32), inv.reshape(-1, 3).astype(np.uint32)))
    if b.status() != m3d.Error.NoError:
        raise ValueError(tr("Część {plik} ma w bibliotece błędy siatki – napraw bibliotekę (napraw_stl) albo wyłącz poprawkę pasowania.", plik=Path(rel).name))
    with _LOCK:
        if len(_PAMIEC) > 3:
            _PAMIEC.pop(next(iter(_PAMIEC)))
        _PAMIEC[rel] = b
    return b


def _pole(c):
    x, y = c[:, 0], c[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def _przekroj(b, x):
    """Przekrój płaszczyzną X = x: (pole, y min, y max, z max). Obrót o 90° wokół Y: (x, y, z) → (z, y, −x), więc
    przekrój na wysokości −x, a pierwsza współrzędna wielokąta to Z pliku."""
    ps = [np.asarray(p) for p in b.rotate([0, 90, 0]).slice(-x).to_polygons()]
    if not ps:
        return 0.0, 0.0, 0.0, 0.0
    a = np.vstack(ps)
    return sum(_pole(p) for p in ps), a[:, 1].min(), a[:, 1].max(), a[:, 0].max()


def _gruby_pret(c, s):
    """Jeden pręt: trzon (od końca do początku zaokrąglenia przy łbie) przeskalowany w Y i Z wokół osi okręgu,
    przycięty do płaskiego spodu; łeb z zaokrągleniem bez zmian."""
    x0, _, z0, x1, _, _ = c.bounding_box()
    # łeb tam, gdzie przekrój większy
    leb_max = _przekroj(c, x1 - 1.0)[0] > _przekroj(c, x0 + 1.0)[0]
    srodek = (x0 + x1) / 2
    A, ya, yb, zg = _przekroj(c, srodek)
    krok = 0.1 if leb_max else -0.1
    x = srodek
    while x0 + 0.5 < x < x1 - 0.5 and _przekroj(c, x + krok)[0] < A * 1.01:
        x += krok
    granica = x  # początek zaokrąglenia przy łbie (na trzonie)
    r = (yb - ya) / 2
    yc, zc = (ya + yb) / 2, zg - r  # oś okręgu trzonu (spód ścięty płasko)
    duzy = 1e4
    if leb_max:
        sw = m3d.Manifold.cube([granica - x0 + 1, duzy, duzy]).translate([x0 - 1, -duzy / 2, -duzy / 2])
    else:
        sw = m3d.Manifold.cube([x1 - granica + 1, duzy, duzy]).translate([granica, -duzy / 2, -duzy / 2])
    trzon, reszta = c ^ sw, c - sw
    trzon = trzon.translate([0, -yc, -zc]).scale([1, s, s]).translate([0, yc, zc])
    trzon = trzon ^ m3d.Manifold.cube([duzy, duzy, duzy]).translate([-duzy / 2, -duzy / 2, z0])  # płaski spód jak w pliku
    return trzon + reszta


def bryla(q):
    b = _bryla_pliku(q["plik"])
    s = 1 + q["proc"] / 100
    if q["rodzaj"] == "zaslepka":
        x0, y0, _, x1, y1, _ = b.bounding_box()
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return b.translate([-cx, -cy, 0]).scale([s, s, 1]).translate([cx * s, cy * s, 0])
    return m3d.Manifold.batch_boolean([_gruby_pret(c, s) for c in b.decompose()], m3d.OpType.Add)
