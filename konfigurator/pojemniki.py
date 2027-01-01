"""Pojemniki i płyty gridfinity do szuflad i skrzynek VAULT – generator brył.

Wymiary wg standardu gridfinity (siatka 42 mm, jednostka wysokości 7 mm, profil stopki i rantu jak w
gridfinity-rebuilt-openscad – tylko liczby ze standardu, kod własny). Bryły z biblioteki manifold3d (Apache 2.0):
operacje logiczne na bryłach dają szczelne siatki bez błędów w slicerze. Brak manifold3d = funkcja wyłączona
(`DOSTEPNE`), reszta programu działa bez niej.

Płyty gridfinity USSA (pomiar S4 Baseplate 2026-11-01): 4 mm, kieszenie przelotowe 37,7 mm w rozstawie 42 mm,
fazka 45° tylko u góry (od 3,5 mm) – stopka pojemnika leży na tej fazce, ok. 0,65 mm nad dnem pudełka.

Płyta gridfinity (parametry z "typ": "plyta", od 2026-11-01 – prośba użytkownika: własna płyta zamiast płyty USSA):
c × r kratek o standardowym profilu kieszeni (4,65 mm: fazka 0,7 – pion 1,8 – fazka 2,15, kieszenie otwarte od spodu),
obrys sx × sy jak płyta USSA danej szuflady (wolny pas dookoła pełny); z magnesami – dno 3 mm pod kieszeniami
z otworami Ø 6,5 × 2,4 mm w (±13, ±13) od środka kratki. Za duża na stół – części (px × py) cięte po granicach kratek.

Układ współrzędnych: X – szerokość, Y – głębokość (Y+ = tył), Z – wysokość; środek spodu pojemnika w (0, 0, 0).
"""
import struct

import numpy as np

import etykiety
import glowice
import kieszenie
import logo
import luki
import moduly
import napisy
import pudelka
import poprawki

try:
    import manifold3d as m3d
    DOSTEPNE = True
except ImportError:  # instalatory doinstalowują manifold3d; bez niego zakładka pojemników jest wyłączona
    m3d = None
    DOSTEPNE = False

# wersja generatora (ping serwera → przeglądarka): 1 pojemnik, 2 płyta generowana, 3 lekkie dno, 4 dodatki przycięte do obrysu, 5 łuk do dna wgłębień, 6 ścianki stopki 1,6 mm prostopadle, 7 etykiety z napisem (etykiety.py), 8 napisy na półkach pojemników, 12 etykieta ułożona jak we froncie do okna 3D ("widok": "front"), 13 łuki przegródek Grid Dividers (luki.py), 14 płaski spód łuków, 15 krzyżak przegródek, 16 krótkie przegródki, 17 trójnik i kątownik, 18 przedłużone ramiona łączników i łuków, 19 zaokrąglony środek łączników, 20 stopa łączników zlicowana z przegródkami, 21 części brzegowe na wymiar, 22 piny przegródek z luzem (gniazda jak USSA), 23 pin z płaskim spodem (bez nawisu), 24 szczelina na język jak w USSA (2,1 mm, fazka), 25 fronty z logo (logo.py), 26 ramiona łączników 1,5 odstępu, 27 słupki w dnie szuflady (luki.py), 28 słupki: 1 pin, podstawa 7 mm i krótki pin, od 34,5 mm, 29 pojemniki na głowice Bambu (glowice.py), 30 gniazdo skarpety 20 × 27 × 11, 31 głębokość gniazda skarpety 6 mm, 32 odstęp za skarpetą 6,5 mm, 33 wkład na głowice na całe pudełko S, 34 pudełka szuflad bez otworów na piny i z płytą w dnie (pudelka.py), 35 gniazda na głowice H3C, 36 gniazdo H3C dokładniej (stożki, rurka r 5,2, kanał kołka), 37 H3C: półka i stopnie na górze, wypełnienie do +16, 38 poprawki pasowania – zaślepka frontu i pręty zawiasów (poprawki.py), 39 pudełko z płytą w dnie: miejsce na krzywkę zamka (zgłoszenie 10), 40 moduł XL² odwrócony (moduly.py), 41 płyta w dnie pudełka tam, gdzie płyta USSA, wcięcie przy zamku jak w płycie USSA (zgłoszenie 10), 42 pudełka szuflad z plików „Upd” (grubsze słupki podpórki), 43 kieszenie na przedmioty (kieszenie.py). Serwer nie przeładowuje
# tego pliku – po aktualizacji ręcznej stary serwer zwracałby po cichu domyślny pojemnik zamiast płyty (zgłoszenie
# użytkownika 2026-11-01), więc zakładka porównuje wersję i prosi o ponowne uruchomienie
WERSJA = 43
KRATKA = 42.0        # rozstaw siatki
LUZ = 0.5            # pojemnik jest o 0,5 mm mniejszy od siatki (41,5 na jednostkę)
JEDN_H = 7.0         # jednostka wysokości
R_ZEWN = 3.75        # promień narożników pojemnika
# profil stopki: (wysokość, wcięcie od obrysu 41,5) – fazka 0,8, pion 1,8, fazka 2,15
STOPKA = [(0.0, 2.95), (0.8, 2.15), (2.6, 2.15), (4.75, 0.0)]
H_STOPKI = 4.75
DNO = 6.0            # wierzch dna w środku pojemnika
SCIANA = 1.2         # grubość ścian (3 ścieżki dyszy 0,4)
PRZEGRODA = 1.2
# rant do układania w stos: (wysokość nad wierzchem korpusu, wcięcie) – odwrotność stopki z luzem,
# u góry płaski pasek 0,5 mm zamiast ostrej krawędzi
RANT = [(0.0, 2.6), (0.7, 1.9), (2.5, 1.9), (3.9, 0.5), (4.4, 0.5)]
H_RANTU = 4.4
MAGNES = (6.5, 2.4)  # otwór na magnes 6 × 2 mm: średnica, głębokość
MAGNES_ODL = 13.0    # od środka kratki (rozstaw 26 mm)
NAD_DNEM = 0.65      # pojemnik w płycie USSA leży na fazkach kieszeni, tyle nad dnem pudełka
SEGMENTY = 32        # odcinków na pełen okrąg w narożnikach

# wnętrze pudełek szuflad (pomiar plików Box: 37,5 / 85,5 / 181,5 mm, dno 2 mm) i luz pod sufitem modułu
SZUFLADY = {1: 34.5, 2: 82.5, 4: 178.5}  # wnętrze pudełek szuflad nad dnem 3 mm (pomiar 2026-11-05; wcześniej dno 2)
LUZ_GORA = 0.5

DOMYSLNE = {"w": 1, "d": 1, "h": 3, "nx": 1, "ny": 1, "rant": True, "etykieta": "tyl", "uchwyt": True, "magnesy": False, "lekkie": True,
            "napisy": [], "styl_napisu": "wpuszczony", "glowice": [], "skarpety": 0, "kieszenie": [], "luz": kieszenie.LUZ}
# napisy na półkach etykiet (2026-11-03, prośba użytkownika „takie napisy na pojemnikach”; decyzje: wpuszczony albo
# wklęsły, osobno dla każdej przegródki, kolor liter wspólny z etykietami, za długi napis – mniejsze litery i ostrzeżenie):
# napisy[k] = {"t": tekst, "s": symbol} dla przegródki k = j·nx + i (j = 0 – przedni rząd, i = 0 – lewa). Napis wycięty
# na NAPIS_H w wierzchu półki (równo z nim – pojemnik wyżej w stosie nie zahacza); wpuszczony – litery to osobna część
# „_napis” na drugi filament (czesci_pojemnika). Pole napisu: półka bez pasa pod rantem (wcięcie rantu 2,6 – ściana 1,2)
# i bez marginesu NAPIS_MARGINES
NAPIS_H = 0.4
NAPIS_MARGINES = 0.8
# lekkie dno (2026-11-01, prośba użytkownika: „dno 6 mm to za dużo, szkoda miejsca i materiału”): wnętrze każdej kratki
# schodzi w głąb stopki, ścianki SCIANA wzdłuż jej profilu; zostaje dno DNO_LEKKIE. Z magnesami – pełne dno jak dotąd
# (decyzja użytkownika „z magnesami bez zmian”)
DNO_LEKKIE = 1.0
# ścianka wgłębienia w stopce mierzona prostopadle do jej powierzchni (2026-11-02, uwaga użytkownika „odchudzone są też
# pionowe ścianki”: przy wcięciu 1,2 mm w poziomie fazka 45° miała w przekroju 0,85 mm)
SCIANA_STOPKI = 1.6


def _parametry_pojemnika(p):
    """Sprawdzone parametry pojemnika (brakujące – domyślne, liczby przycięte do sensownych zakresów)."""
    q = dict(DOMYSLNE)
    q.update({k: v for k, v in (p or {}).items() if k in DOMYSLNE})
    obetnij = lambda v, a, b: max(a, min(b, int(v)))
    q["w"], q["d"] = obetnij(q["w"], 1, 8), obetnij(q["d"], 1, 8)
    q["h"] = obetnij(q["h"], 2, 26)
    q["nx"], q["ny"] = obetnij(q["nx"], 1, 4 * q["w"]), obetnij(q["ny"], 1, 4 * q["d"])
    q["rant"], q["uchwyt"], q["magnesy"], q["lekkie"] = bool(q["rant"]), bool(q["uchwyt"]), bool(q["magnesy"]), bool(q["lekkie"])
    if q["etykieta"] not in ("brak", "tyl", "przod"):
        q["etykieta"] = "tyl"
    q["styl_napisu"] = "wklesly" if q["styl_napisu"] == "wklesly" else "wpuszczony"
    naps = []
    for n in (q["napisy"] if isinstance(q["napisy"], list) else [])[:q["nx"] * q["ny"]]:
        n = n if isinstance(n, dict) else {}
        s = n.get("s") or ""
        naps.append({"t": str(n.get("t") or "")[:40], "s": s if s in napisy.SYMBOLE else ""})
    while naps and not naps[-1]["t"].strip() and not naps[-1]["s"]:
        naps.pop()
    q["napisy"] = naps if q["etykieta"] != "brak" else []
    # pojemnik na głowice (glowice.py): wypełniony do 12 mm nad dnem z gniazdami – bez przegródek, półki, zaokrąglenia
    # i lekkiego dna; napisy (rozmiar dyszy) przy gniazdach zamiast na półkach
    q["glowice"], q["skarpety"] = glowice.parametry(q)
    if q["glowice"] or q["skarpety"]:
        q.update(nx=1, ny=1, etykieta="brak", uchwyt=False, lekkie=False, napisy=[])
    # kieszenie na przedmioty (kieszenie.py) – tak samo bez przegródek itd.; gniazda na głowice mają pierwszeństwo
    q["kieszenie"], q["luz"] = kieszenie.parametry(q)
    if q["glowice"] or q["skarpety"]:
        q["kieszenie"] = []
    elif q["kieszenie"]:
        q.update(nx=1, ny=1, etykieta="brak", uchwyt=False, lekkie=False, napisy=[])
    return q


def _z_literami(q):
    """Pojemnik, który może mieć napisy (półki, gniazda na głowice, kieszenie) – litery wpuszczone to osobna część."""
    return q.get("typ") != "plyta" and bool(q.get("napisy") or q.get("glowice") or q.get("kieszenie"))


# ---------- płyta gridfinity ----------
DOMYSLNA_PLYTA = {"typ": "plyta", "c": 3, "r": 4, "sx": 0.0, "sy": 0.0, "magnesy": False, "px": 1, "py": 1, "ix": 0, "iy": 0}
H_PLYTY = 4.65
PLYTA_PROFIL = [(0.0, 2.85), (0.7, 2.15), (2.5, 2.15), (H_PLYTY, 0.0)]  # (wysokość, wcięcie od kratki 42 mm)
R_PLYTY = 4.0
DNO_MAGNESY = 3.0


def _parametry_plyty(p):
    q = dict(DOMYSLNA_PLYTA)
    q.update({k: v for k, v in (p or {}).items() if k in DOMYSLNA_PLYTA})
    i = lambda v, a, b: max(a, min(b, int(v)))
    q["c"], q["r"] = i(q["c"], 1, 12), i(q["r"], 1, 12)
    # obrys najwyżej 0,5 mm węższy od kratek (płyta USSA S: 125,8 przy 126 mm kratek), najwyżej 40 mm zapasu z każdej strony
    q["sx"] = round(min(max(float(q["sx"] or 0), KRATKA * q["c"] - 0.5), KRATKA * q["c"] + 80), 1)
    q["sy"] = round(min(max(float(q["sy"] or 0), KRATKA * q["r"] - 0.5), KRATKA * q["r"] + 80), 1)
    q["magnesy"] = bool(q["magnesy"])
    q["px"], q["py"] = i(q["px"], 1, q["c"]), i(q["py"], 1, q["r"])
    q["ix"], q["iy"] = i(q["ix"], 0, q["px"] - 1), i(q["iy"], 0, q["py"] - 1)
    return q


def _granice(n, k, s):
    """Cięcia części po granicach kratek: k części z n kratek, obrys s – lista (od, do) wzdłuż osi."""
    b = [round(n * j / k) for j in range(k + 1)]
    x = [-n * KRATKA / 2 + KRATKA * j for j in b]
    x[0], x[-1] = -s / 2, s / 2
    return list(zip(x, x[1:]))


def _bryla_plyty(q):
    c, r, sx, sy = q["c"], q["r"], q["sx"], q["sy"]
    dno = DNO_MAGNESY if q["magnesy"] else 0.0
    H = dno + H_PLYTY
    plyta = m3d.Manifold.extrude(_prostokat(sx, sy, R_PLYTY), H)
    kiesz = _profil(KRATKA, KRATKA, R_PLYTY, PLYTA_PROFIL + [(H_PLYTY + 1, 0.0)])
    if not dno:  # kieszeń otwarta od spodu – przedłużenie w dół
        kiesz = kiesz + m3d.Manifold.extrude(_prostokat(KRATKA - 2 * 2.85, KRATKA - 2 * 2.85, R_PLYTY - 2.85), 1.1).translate([0, 0, -1])
    srodki = [((i - (c - 1) / 2) * KRATKA, (j - (r - 1) / 2) * KRATKA) for i in range(c) for j in range(r)]
    wyc = [kiesz.translate([x, y, dno]) for x, y in srodki]
    if q["magnesy"]:
        d, g = MAGNES
        wyc += [m3d.Manifold.cylinder(g + 0.05, d / 2, circular_segments=SEGMENTY).translate([x + a * MAGNES_ODL, y + b * MAGNES_ODL, dno - g])
                for x, y in srodki for a in (-1, 1) for b in (-1, 1)]
    plyta = plyta - m3d.Manifold.batch_boolean(wyc, m3d.OpType.Add)
    if q["px"] * q["py"] > 1:
        (x0, x1), (y0, y1) = _granice(c, q["px"], sx)[q["ix"]], _granice(r, q["py"], sy)[q["iy"]]
        plyta = plyta ^ _prostopadloscian(x0, x1, y0, y1, -1, H + 1)
    return plyta


def _nazwa_plyty(q):
    n = f"gridfinity_plyta_{q['c']}x{q['r']}_{q['sx']:g}x{q['sy']:g}"
    if q["magnesy"]:
        n += "_magnesy"
    if q["px"] * q["py"] > 1:
        n += f"_czesc_{q['iy'] * q['px'] + q['ix'] + 1}z{q['px'] * q['py']}"
    return n


# ---------- wspólne: pojemnik albo płyta ----------
def parametry(p):
    """Sprawdzone parametry pojemnika, płyty ("typ": "plyta") albo etykiety z napisem ("typ": "etykieta")."""
    typ = (p or {}).get("typ")
    if typ == "etykieta":
        return etykiety.parametry(p)
    if typ == "front_logo":
        return logo.parametry_frontu(p)
    if typ in ("luk", "krzyz", "krotka", "brzeg", "pin", "slupek"):
        return luki.parametry(p)
    if typ == "wklad_glowic":
        return glowice.parametry_wkladu(p)
    if typ == "pudelko":
        return pudelka.parametry(p)
    if typ == "poprawka":
        return poprawki.parametry(p)
    if typ == "modul_odwrocony":
        return moduly.parametry(p)
    return _parametry_plyty(p) if typ == "plyta" else _parametry_pojemnika(p)


def bryla(p):
    """Pojemnik albo płyta jako m3d.Manifold."""
    if not DOSTEPNE:
        raise RuntimeError("manifold3d")
    q = parametry(p)
    if q.get("typ") == "etykieta":
        return etykiety.bryla(q)
    if q.get("typ") == "front_logo":
        return logo.czesci_frontu(q)[0][1]
    if q.get("typ") in ("luk", "krzyz", "krotka", "brzeg", "pin", "slupek"):
        return luki.bryla(q)
    if q.get("typ") == "wklad_glowic":
        b, lit = _wklad_glowic(q)
        return b + lit if lit is not None else b
    if q.get("typ") == "pudelko":
        return pudelka.bryla(q)
    if q.get("typ") == "poprawka":
        return poprawki.bryla(q)
    if q.get("typ") == "modul_odwrocony":
        return moduly.bryla(q)
    return _bryla_plyty(q) if q.get("typ") == "plyta" else _bryla_pojemnika(q)


def nazwa(q):
    if q.get("typ") == "etykieta":
        return etykiety.nazwa(q)
    if q.get("typ") == "front_logo":
        return logo.nazwa_frontu(q)
    if q.get("typ") in ("luk", "krzyz", "krotka", "brzeg", "pin", "slupek"):
        return luki.nazwa(q)
    if q.get("typ") == "pudelko":  # to samo w index.html – boxGenFile
        return pudelka.nazwa(q)
    if q.get("typ") == "poprawka":  # to samo w index.html – fitGenName
        return poprawki.nazwa(q)
    if q.get("typ") == "modul_odwrocony":  # to samo w index.html – revModName
        return moduly.nazwa(q)
    if q.get("typ") == "wklad_glowic":  # to samo w pojemniki.js – binName
        return f"wklad_glowic_S{q['d']}_" + etykiety._fnv(_klucz_glowic(q))[:6]
    return _nazwa_plyty(q) if q.get("typ") == "plyta" else _nazwa_pojemnika(q)


def wysokosc(q):
    """Wysokość pojemnika (mm) od spodu stopki do wierzchu rantu."""
    return q["h"] * JEDN_H + (H_RANTU if q["rant"] else 0.0)


def pasuje(q):
    """Wysokości frontów szuflad (1, 2, 4), w których pojemnik mieści się na płycie gridfinity."""
    return [f for f, wn in SZUFLADY.items() if wysokosc(q) + NAD_DNEM + LUZ_GORA <= wn]


def maks_h(rant=True):
    """Największa liczba jednostek wysokości dla każdej szuflady: {1: 4, 2: 11, 4: 24} (z rantem)."""
    return {f: int((wn - NAD_DNEM - LUZ_GORA - (H_RANTU if rant else 0)) // JEDN_H) for f, wn in SZUFLADY.items()}


# ---------- bryły ----------

def _prostokat(sx, sy, r):
    """Zaokrąglony prostokąt sx × sy (mm) o promieniu r, środek w (0, 0)."""
    r = max(0.05, min(r, sx / 2 - 0.01, sy / 2 - 0.01))
    kw = m3d.CrossSection.square([sx - 2 * r, sy - 2 * r], center=True)
    return kw.offset(r, m3d.JoinType.Round, circular_segments=SEGMENTY)


def _punkty(cs, z):
    p = np.concatenate([np.asarray(k, dtype=np.float64) for k in cs.to_polygons()])
    return np.column_stack([p, np.full(len(p), z)])


def _profil(sx, sy, r, profil, z0=0.0, kierunek=1):
    """Bryła z profilu [(z, wcięcie)] obrysu sx × sy: kolejne odcinki to otoczki wypukłe dwóch warstw
    (fazki) albo wyciągnięcia (pionowe ściany). kierunek = −1 – profil liczony w dół od z0."""
    czesci = []
    for (za, wa), (zb, wb) in zip(profil, profil[1:]):
        if zb <= za:
            continue
        a = _prostokat(sx - 2 * wa, sy - 2 * wa, r - wa)
        if abs(wa - wb) < 1e-9:
            c = m3d.Manifold.extrude(a, zb - za).translate([0, 0, za])
        else:
            b = _prostokat(sx - 2 * wb, sy - 2 * wb, r - wb)
            c = m3d.Manifold.hull_points(np.vstack([_punkty(a, za), _punkty(b, zb)]))
        czesci.append(c)
    bryla = m3d.Manifold.batch_boolean(czesci, m3d.OpType.Add)
    if kierunek < 0:
        bryla = bryla.mirror([0, 0, 1])
    return bryla.translate([0, 0, z0])


def _profil_wglebienia(z0, z1, t, krok=0.25):
    """Profil [(z, wcięcie)] wgłębienia w stopce: wnętrze stopki odsunięte o t od jej powierzchni (w przekroju (z, wcięcie)
    – odległość euklidesowa od łamanej STOPKA, więc na fazkach t prostopadle), nie mniej niż SCIANA; od z0 do z1."""
    import math
    pts = []  # próbki powierzchni stopki
    for (za, a), (zb, b) in zip(STOPKA, STOPKA[1:]):
        n = max(2, int(math.hypot(zb - za, b - a) / 0.05))
        pts += [(za + (zb - za) * k / n, a + (b - a) * k / n) for k in range(n + 1)]
    out, z = [], z0
    while True:
        w = SCIANA
        for zf, wf in pts:
            dz = abs(z - zf)
            if dz <= t:
                w = max(w, wf + math.sqrt(t * t - dz * dz))
        out.append((round(z, 4), w))
        if z >= z1 - 1e-9:
            return out
        z = min(z1, z + krok)


def _prostopadloscian(x0, x1, y0, y1, z0, z1):
    return m3d.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def _bryla_pojemnika(q):
    """Pojemnik jako m3d.Manifold – razem z literami napisów wpuszczonych (opis, szacunek)."""
    b, litery = _pojemnik(q)
    return b + litery if litery is not None else b


def czesci_pojemnika(q):
    """Części do druku: [("", pojemnik)] albo z napisem wpuszczonym – [("", pojemnik z wycięciem), ("_napis", litery)]."""
    b, litery = _pojemnik(q)
    return [("", b)] + ([("_napis", litery)] if litery is not None else [])


def _pojemnik(q):
    """(pojemnik z wyciętymi napisami, litery napisu wpuszczonego albo None) – parametry jak w DOMYSLNE, już sprawdzone."""
    W, D = KRATKA * q["w"] - LUZ, KRATKA * q["d"] - LUZ
    top = q["h"] * JEDN_H
    kom = KRATKA - LUZ

    # stopki – jedna na kratkę
    stopka = _profil(kom, kom, R_ZEWN, STOPKA)
    srodki = [((i - (q["w"] - 1) / 2) * KRATKA, (j - (q["d"] - 1) / 2) * KRATKA) for i in range(q["w"]) for j in range(q["d"])]
    czesci = [stopka.translate([x, y, 0]) for x, y in srodki]
    # korpus
    gora = top + (H_RANTU if q["rant"] else 0.0)
    czesci.append(m3d.Manifold.extrude(_prostokat(W, D, R_ZEWN), gora - H_STOPKI).translate([0, 0, H_STOPKI]))
    calosc = m3d.Manifold.batch_boolean(czesci, m3d.OpType.Add)

    # wnętrze: ściany SCIANA, pod rantem półka 45° (wcięcie rośnie do 2,6 mm), rant, wyjście ponad wierzch
    wn = []
    if q["rant"]:
        z_polki = top - (RANT[0][1] - SCIANA)
        prof = [(DNO, SCIANA), (z_polki, SCIANA)] + [(top + z, w) for z, w in RANT] + [(gora + 5, RANT[-1][1])]
    else:
        prof = [(DNO, SCIANA), (top + 5, SCIANA)]
    wn.append(_profil(W, D, R_ZEWN, prof))
    # lekkie dno: w każdej kratce wgłębienie wzdłuż profilu stopki (ścianka SCIANA_STOPKI prostopadle) od dna dno_w do DNO
    dno_w = DNO
    if q["lekkie"] and not q["magnesy"]:
        dno_w = DNO_LEKKIE
        prof_k = _profil_wglebienia(dno_w, DNO + 0.01, SCIANA_STOPKI)
        kiesz = _profil(kom, kom, R_ZEWN, prof_k)
        wn += [kiesz.translate([x, y, 0]) for x, y in srodki]
    wnetrze = m3d.Manifold.batch_boolean(wn, m3d.OpType.Add)
    obrys = calosc  # bryła zewnętrzna (stopki + korpus) – do przycięcia dodatków
    calosc = calosc - wnetrze
    if q["glowice"] or q["skarpety"]:
        return _z_gniazdami(q, calosc, obrys, W, D, top)
    if q["kieszenie"]:
        return _z_kieszeniami(q, calosc, obrys, W, D, top)

    # przegródki, uchwyty (zaokrąglenie przy przedniej ścianie przegródki) i półki na etykiety – w każdej przegródce
    xi0, xi1, yi0, yi1 = -W / 2 + SCIANA, W / 2 - SCIANA, -D / 2 + SCIANA, D / 2 - SCIANA
    kx, ky = (xi1 - xi0) / q["nx"], (yi1 - yi0) / q["ny"]
    dod, pola = [], []
    for i in range(1, q["nx"]):
        x = xi0 + i * kx
        dod.append(_prostopadloscian(x - PRZEGRODA / 2, x + PRZEGRODA / 2, yi0 - 0.1, yi1 + 0.1, dno_w - 0.1, top))
    for j in range(1, q["ny"]):
        y = yi0 + j * ky
        dod.append(_prostopadloscian(xi0 - 0.1, xi1 + 0.1, y - PRZEGRODA / 2, y + PRZEGRODA / 2, dno_w - 0.1, top))
    hk = top - DNO  # wysokość przegródki
    for i in range(q["nx"]):
        xa = xi0 + i * kx + (PRZEGRODA / 2 if i else 0)
        xb = xi0 + (i + 1) * kx - (PRZEGRODA / 2 if i < q["nx"] - 1 else 0)
        for j in range(q["ny"]):
            ya = yi0 + j * ky + (PRZEGRODA / 2 if j else 0)
            yb = yi0 + (j + 1) * ky - (PRZEGRODA / 2 if j < q["ny"] - 1 else 0)
            gl = yb - ya
            if q["uchwyt"]:
                # łuk styczny do prawdziwego dna (przy lekkim dnie – dna wgłębień; prośba użytkownika 2026-11-02: „zejść
                # płynnie do samego dna” – wcześniej kończył się na 6 mm, a niżej był uskok do wgłębienia)
                r = min(0.5 * (top - dno_w), 0.6 * gl, 20.0)
                if r > 3:
                    klin = _prostopadloscian(xa - 0.05, xb + 0.05, ya - 0.05, ya + r, dno_w - 0.05, dno_w + r)
                    walec = m3d.Manifold.cylinder(xb - xa + 1, r, circular_segments=4 * SEGMENTY) \
                        .rotate([0, 90, 0]).translate([xa - 0.5, ya + r, dno_w + r])
                    dod.append(klin - walec)
            if q["etykieta"] != "brak":
                t = min(13.0, 0.6 * gl, hk - 2)
                if t > 4:
                    # przekrój: wierzch płaski, krawędź 1 mm, spód 45° do ściany – drukuje się bez podpór
                    tyl = q["etykieta"] == "tyl"
                    sc, s = (yb, -1) if tyl else (ya, 1)
                    yz = [(sc + 0.05 * -s, top), (sc + s * t, top), (sc + s * t, top - 1), (sc + 0.05 * -s, top - 1 - t)]
                    pole = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(yz, yz[1:] + yz[:1]))
                    prz = m3d.CrossSection([yz if pole > 0 else yz[::-1]])  # kontur zgodny z ruchem wskazówek = pusty
                    polka = m3d.Manifold.extrude(prz, xb - xa + 0.1)  # w (Y, Z) → obrót na (X wzdłuż wyciągnięcia)
                    polka = polka.transform([[0, 0, 1, xa - 0.05], [1, 0, 0, 0], [0, 1, 0, 0]])
                    dod.append(polka)
                    k = j * q["nx"] + i
                    if k < len(q["napisy"]) and (q["napisy"][k]["t"].strip() or q["napisy"][k]["s"]):
                        pod_rantem = (RANT[0][1] - SCIANA) + 0.6 if q["rant"] else NAPIS_MARGINES
                        y_sc = sc - s * pod_rantem          # od strony ściany (pas pod rantem)
                        y_kr = sc + s * (t - NAPIS_MARGINES)  # od krawędzi półki
                        pola.append((k, xa + NAPIS_MARGINES, xb - NAPIS_MARGINES, min(y_sc, y_kr), max(y_sc, y_kr)))
    if dod:
        # przycięte do obrysu pojemnika: przy lekkim dnie przegródki i zaokrąglenie schodzą do dna wgłębień, a jako
        # prostopadłościany na całą przegródkę wychodziły między stopkami i poza ich fazki – pojemnik nie wchodził w płytę
        # (zgłoszenie użytkownika 2026-11-02 ze zrzutem spodu). Obrys, nie samo wnętrze: dodatek zachodzi na ścianki i zrasta
        # się z nimi (przycięty do wnętrza tylko się stykał – osobna bryła)
        calosc = calosc + (m3d.Manifold.batch_boolean(dod, m3d.OpType.Add) ^ obrys)

    if q["magnesy"]:
        d, g = MAGNES
        otw = [m3d.Manifold.cylinder(g + 0.05, d / 2, circular_segments=SEGMENTY).translate([x + sx * MAGNES_ODL, y + sy * MAGNES_ODL, -0.05])
               for x, y in srodki for sx in (-1, 1) for sy in (-1, 1)]
        calosc = calosc - m3d.Manifold.batch_boolean(otw, m3d.OpType.Add)
    # napisy na półkach: czytane od przodu (X w prawo, „w górę” = Y+, czyli do tyłu) – bez obrotu
    litery, wys = None, {}
    cs_all = []
    for k, x0, x1, y0, y1 in pola:
        n = q["napisy"][k]
        cs, lit = napisy.uklad(n["t"], n["s"], x1 - x0, y1 - y0, "srodek", maks_litera=7.0, maks_symbol=10.0)
        wys[k] = lit
        if not cs.is_empty():
            cs_all.append(cs.translate([x0, y0]))
    if cs_all:
        cs = m3d.CrossSection.batch_boolean(cs_all, m3d.OpType.Add)
        calosc = calosc - m3d.Manifold.extrude(cs, NAPIS_H + 0.05).translate([0, 0, top - NAPIS_H])
        if q["styl_napisu"] == "wpuszczony":
            litery = m3d.Manifold.extrude(cs, NAPIS_H).translate([0, 0, top - NAPIS_H])
    q["_litery"] = wys  # wysokości liter (opis – ostrzeżenie < 3 mm)
    return calosc, litery


def _z_gniazdami(q, calosc, obrys, W, D, top):
    """Pojemnik na głowice: wypełnienie do glowice.wysokosc (12 mm, z H3C 16) nad dnem (najwyżej do wierzchu korpusu), gniazda, napisy w pasach
    przed czubkami (styl jak napisy na półkach). Zwraca (pojemnik, litery napisu wpuszczonego albo None)."""
    xi0, xi1, yi0, yi1 = -W / 2 + SCIANA, W / 2 - SCIANA, -D / 2 + SCIANA, D / 2 - SCIANA
    z1 = min(DNO + glowice.wysokosc(q["glowice"]), top)
    calosc = calosc + (_prostopadloscian(xi0 - 0.1, xi1 + 0.1, yi0 - 0.1, yi1 + 0.1, DNO - 0.1, z1) ^ obrys)
    g, pola, brak_g, brak_s = glowice.gniazda(q["glowice"], q["skarpety"], xi0, xi1, yi0, yi1, DNO, z1)
    if g is not None:
        calosc = calosc - g
    calosc, litery, wys = _napisy_gniazd(q, calosc, pola, z1)
    q["_litery"] = wys
    q["_bez_miejsca"] = [brak_g, brak_s]
    return calosc, litery


def _z_kieszeniami(q, calosc, obrys, W, D, top):
    """Pojemnik z kieszeniami na przedmioty: wypełnienie do najgłębszej kieszeni, kieszenie, napisy przed nimi."""
    xi0, xi1, yi0, yi1 = -W / 2 + SCIANA, W / 2 - SCIANA, -D / 2 + SCIANA, D / 2 - SCIANA
    g = kieszenie.gniazda(q["kieszenie"], q["luz"], q["rant"], xi0, xi1, yi0, yi1, DNO, top)
    calosc = calosc + (_prostopadloscian(xi0 - 0.1, xi1 + 0.1, yi0 - 0.1, yi1 + 0.1, DNO - 0.1, g["z1"]) ^ obrys)
    if g["bryla"] is not None:
        calosc = calosc - g["bryla"]
    calosc, litery, wys = _napisy_gniazd(q, calosc, g["pola"], g["z1"], q["kieszenie"])
    q["_litery"] = wys
    q["_kieszenie"] = {"brak": g["brak"], "wys": g["wys"]}
    if g["brak"]:  # jaki rozmiar by wystarczył (None – żaden do 8 × 8)
        q["_kieszenie"]["min"] = kieszenie.rozmiar(q["kieszenie"], q["luz"], q["rant"])
    return calosc, litery


def _klucz_glowic(q):
    return "|".join(f"{x['r']}~{x['t']}" for x in q["glowice"]) + f"|s{q['skarpety']}|{q['styl_napisu']}"


def _napisy_gniazd(q, calosc, pola, z1, lista=None):
    """Napisy gniazd z listy (domyślnie głowice – rozmiar dyszy) w pasach przed nimi: wycięte na NAPIS_H w wierzchu z1; wpuszczone – też litery."""
    litery, wys, cs_all = None, {}, []
    for k, x0, x1, y0, y1 in pola:
        t = (lista or q["glowice"])[k]["t"]
        if not t.strip():
            continue
        cs, lit = napisy.uklad(t, "", x1 - x0, y1 - y0, "srodek", maks_litera=6.0)
        wys[k] = lit
        if not cs.is_empty():
            cs_all.append(cs.translate([x0, y0]))
    if cs_all:
        cs = m3d.CrossSection.batch_boolean(cs_all, m3d.OpType.Add)
        calosc = calosc - m3d.Manifold.extrude(cs, NAPIS_H + 0.05).translate([0, 0, z1 - NAPIS_H])
        if q["styl_napisu"] == "wpuszczony":
            litery = m3d.Manifold.extrude(cs, NAPIS_H).translate([0, 0, z1 - NAPIS_H])
    return calosc, litery, wys


def _wklad_glowic(q):
    """Wkład na głowice na całe pudełko szuflady S (glowice.py – wymiary): (wkład, litery napisu wpuszczonego albo None)."""
    W, D = glowice.wymiary_wkladu(q["d"])
    z0, z1 = glowice.WKLAD_DNO, glowice.WKLAD_DNO + glowice.wysokosc(q["glowice"])
    b = m3d.Manifold.extrude(_prostokat(W, D, glowice.WKLAD_R), z1)
    o = glowice.ODSTEP - glowice.MARGINES  # ścianka zewnętrzna jak między gniazdami
    g, pola, brak_g, brak_s = glowice.gniazda(q["glowice"], q["skarpety"], -W / 2 + o, W / 2 - o, -D / 2 + o, D / 2 - o, z0, z1)
    if g is not None:
        b = b - g
    b, litery, wys = _napisy_gniazd(q, b, pola, z1)
    q["_litery"] = wys
    q["_bez_miejsca"] = [brak_g, brak_s]
    return b, litery


def siatka(p, podglad=False):
    """(wierzchołki float32 N×3, trójkąty uint32 M×3, parametry). Podgląd pojemnika z napisem – pojemnik z wycięciem,
    a litery wpuszczone (osobna część na drugi filament) w q["_napis_bryla"] – podglad() dokłada je jako drugą siatkę."""
    q = parametry(p)
    if q.get("typ") == "etykieta" and podglad and (p or {}).get("widok") == "front":
        # okno 3D: etykieta licem do góry jak plik USSA (we wnęce frontu), litery osobno – rysowane kolorem napisu
        b, lit = etykiety.widok_frontu(q)
        if lit is not None:
            q["_napis_bryla"] = lit
    elif q.get("typ") == "front_logo" and podglad and (p or {}).get("widok") == "logo":  # okno 3D: samo logo w układzie pliku frontu
        b = logo.podglad_logo(q)
    elif q.get("typ") == "front_logo":  # podgląd: front i logo osobno (wpuszczone – kolor napisu)
        cz = logo.czesci_frontu(q)
        b = cz[0][1]
        if len(cz) > 1:
            q["_napis_bryla"] = cz[1][1]
    elif q.get("typ") == "pudelko" and podglad and (p or {}).get("widok") == "plyta":  # okno 3D: sama płyta w układzie pliku USSA
        b = pudelka.podglad_plyty(q)
    elif q.get("typ") == "wklad_glowic":
        b, lit = _wklad_glowic(q)
        if podglad and lit is not None:
            q["_napis_bryla"] = lit
        elif lit is not None:
            b = b + lit
    elif q.get("typ") in ("plyta", "etykieta", "luk", "krzyz", "krotka", "brzeg", "pin", "slupek", "pudelko", "poprawka", "modul_odwrocony"):
        b = bryla(q)
    elif podglad and _z_literami(q):  # ten sam słownik q – _pojemnik dopisuje do niego wysokości liter (opis)
        cz = czesci_pojemnika(q)
        b = cz[0][1]
        if len(cz) > 1:
            q["_napis_bryla"] = cz[1][1]
    else:
        b = _bryla_pojemnika(q)
    mesh = b.to_mesh()
    v = np.asarray(mesh.vert_properties, dtype=np.float32)[:, :3]
    t = np.asarray(mesh.tri_verts, dtype=np.uint32)
    return np.ascontiguousarray(v), np.ascontiguousarray(t), q, b


def _nazwa_pojemnika(q):
    """Nazwa pliku, np. gridfinity_2x1x3_2x1_etykieta_rant."""
    n = f"gridfinity_{q['w']}x{q['d']}x{q['h']}"
    if q["nx"] * q["ny"] > 1:
        n += f"_przegr_{q['nx']}x{q['ny']}"
    n += {"tyl": "_etykieta", "przod": "_etykieta_przod", "brak": ""}[q["etykieta"]]
    if q["uchwyt"]:
        n += "_uchwyt"
    if not q["rant"]:
        n += "_bez_rantu"
    if q["magnesy"]:
        n += "_magnesy"
    if q.get("glowice") or q.get("skarpety"):  # głowice: skrót z listy gniazd (to samo w pojemniki.js – binName)
        return n + "_glowice_" + etykiety._fnv(_klucz_glowic(q))[:6]
    if q.get("kieszenie"):
        return n + "_kieszenie_" + etykiety._fnv(kieszenie.klucz(q["kieszenie"], q["luz"], q["styl_napisu"]))[:6]
    if not q["lekkie"] and not q["magnesy"]:
        n += "_pelne_dno"
    if q.get("napisy"):  # napisy na półkach – skrót z treści (to samo w pojemniki.js – binName)
        w = q["styl_napisu"] == "wklesly"
        klucz = "|".join(f"{x['t']}~{x['s']}" for x in q["napisy"]) + "|" + q["styl_napisu"]
        n += ("_napis_wkl_" if w else "_napis_") + etykiety._fnv(klucz)[:6]
    return n


def _stl_bryly(b, n_pliku):
    mesh = b.to_mesh()
    return _stl_vt(np.asarray(mesh.vert_properties, dtype=np.float32)[:, :3], np.asarray(mesh.tri_verts, dtype=np.uint32), n_pliku)


def _stl_vt(v, t, n_pliku):
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rek = np.zeros(len(t), dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    rek["n"], rek["v"] = n, tri.reshape(-1, 9)
    naglowek = ("VAULT konfigurator: " + n_pliku).encode("ascii", "replace")[:80].ljust(80, b" ")
    return naglowek + struct.pack("<I", len(t)) + rek.tobytes()


def stl(p):
    """Binarny STL (etykieta i pojemnik z napisem wpuszczonym – bez liter; obie części – czesci_stl)."""
    q = parametry(p)
    if q.get("typ") == "etykieta":
        return _stl_bryly(etykiety.czesci(q)[0][1], nazwa(q))
    if q.get("typ") == "front_logo":
        return _stl_bryly(logo.czesci_frontu(q)[0][1], nazwa(q))
    if q.get("typ") == "wklad_glowic":
        return _stl_bryly(_wklad_glowic(q)[0], nazwa(q))
    if q.get("typ") in ("pudelko", "poprawka", "modul_odwrocony"):  # części z plików USSA – zbieżne wierzchołki rozsunięte (pudelka.do_stl)
        return _stl_vt(*pudelka.do_stl(bryla(q)), nazwa(q))
    if _z_literami(q):
        return _stl_bryly(czesci_pojemnika(q)[0][1], nazwa(q))
    return _stl_bryly(bryla(q), nazwa(q))


def czesci_stl(p):
    """Pliki do druku: [(nazwa pliku bez .stl, STL)] – zwykle jeden; etykieta albo pojemnik z napisem wpuszczonym –
    obiekt i „_napis” (litery na drugi filament)."""
    q = parametry(p)
    if q.get("typ") == "etykieta":
        return [(nazwa(q) + d, _stl_bryly(b, nazwa(q) + d)) for d, b in etykiety.czesci(q)]
    if q.get("typ") == "front_logo":  # front z logo; wpuszczone – front i „_napis” (logo na drugi filament)
        return [(nazwa(q) + d, _stl_bryly(b, nazwa(q) + d)) for d, b in logo.czesci_frontu(q)]
    if q.get("typ") == "wklad_glowic":
        b, lit = _wklad_glowic(q)
        return [(nazwa(q), _stl_bryly(b, nazwa(q)))] + ([(nazwa(q) + "_napis", _stl_bryly(lit, nazwa(q) + "_napis"))] if lit is not None else [])
    if _z_literami(q):
        return [(nazwa(q) + d, _stl_bryly(b, nazwa(q) + d)) for d, b in czesci_pojemnika(q)]
    return [(nazwa(q), stl(q))]


def _opis(q, v, t, b):
    lo, hi = v.min(0), v.max(0)
    lit = q.pop("_litery", None)
    bez = q.pop("_bez_miejsca", None)
    kiesz = q.pop("_kieszenie", None)
    return {"params": q, "name": nazwa(q), "size": [round(float(x), 2) for x in hi - lo], **({"letters": lit} if lit else {}), **({"nofit": bez} if bez else {}),
            **({"pockets": kiesz} if kiesz else {}),
            "cm3": round(b.volume() / 1000, 2), "cm2": round(b.surface_area() / 100, 2), "tri": int(len(t)),
            **({} if q.get("typ") in ("plyta", "etykieta", "luk", "krzyz", "krotka", "brzeg", "pin", "slupek", "front_logo", "wklad_glowic", "pudelko", "poprawka", "modul_odwrocony") else {"fits": pasuje(q), "maxh": maks_h(q["rant"])})}


def opis(p):
    """Opis pojemnika bez siatki (wymiary, cm³, cm²) – do szacunku czasu i filamentu na liście części."""
    v, t, q, b = siatka(p)
    return _opis(q, v, t, b)


def podglad(p):
    """Siatka do okna podglądu (format VSM2 jak siatki3d) + opis: wymiary, objętość, gdzie pasuje."""
    import json
    v, t, q, b = siatka(p, podglad=True)
    lit = q.pop("_napis_bryla", None)
    meta = _opis(q, v, t, b)
    if lit is not None:
        # litery wpuszczone: wierzchołki i trójkąty dopisane za pojemnikiem, indeksy liczone od pierwszego wierzchołka liter;
        # "text" = [wierzchołki, trójkąty] samego pojemnika (przeglądarka dzieli siatkę i rysuje litery kolorem napisu)
        m = lit.to_mesh()
        lv = np.asarray(m.vert_properties, dtype=np.float32)[:, :3]
        lt = np.asarray(m.tri_verts, dtype=np.uint32)
        meta["text"] = [len(v), len(t)]
        v, t = np.ascontiguousarray(np.vstack([v, lv])), np.ascontiguousarray(np.vstack([t, lt]))
    mb = json.dumps(meta).encode("utf-8")
    mb += b" " * (-len(mb) % 4)
    return b"VSM2" + struct.pack("<III", len(v), len(t), len(mb)) + mb + v.tobytes() + t.tobytes()



def zip_ukladu(pozycje, nazwa_ukladu="pojemniki"):
    """Archiwum ZIP: każdy rodzaj pojemnika raz (STL) + lista ilości. pozycje: [{"p": parametry, "qty": n}]."""
    import io
    import zipfile
    ile = {}
    for poz in pozycje:
        q = parametry(poz.get("p"))
        n = nazwa(q)
        ile.setdefault(n, [q, 0])[1] += max(1, int(poz.get("qty", 1)))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        lista = [f"{nazwa_ukladu}", ""]
        for n, (q, k) in sorted(ile.items()):
            for nc, dane in czesci_stl(q):  # etykieta wpuszczona – dwie części (lico i napis)
                z.writestr(nc + ".stl", dane)
                lista.append(f"{k} × {nc}.stl")
        lista += ["", f"{sum(k for _, k in ile.values())} szt. / pcs"]
        z.writestr("lista.txt", "\r\n".join(lista) + "\r\n")
    return buf.getvalue()

if __name__ == "__main__":  # python pojemniki.py 2 1 3 – próba: zapis STL i wymiary
    import sys
    import time
    sys.stdout.reconfigure(encoding="utf-8")
    a = [int(x) for x in sys.argv[1:4]] or [1, 1, 3]
    p = dict(zip(["w", "d", "h"], a))
    t0 = time.time()
    v, t, q, b = siatka(p)
    print(nazwa(q), f"{time.time() - t0:.2f} s", len(t), "trójkątów", np.round(v.max(0) - v.min(0), 2),
          f"{b.volume() / 1000:.2f} cm³", "status", b.status(), "rodzaj", b.genus(), "pasuje", pasuje(q), maks_h())
