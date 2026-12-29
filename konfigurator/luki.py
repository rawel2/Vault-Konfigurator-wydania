"""Łuki do przegródek szuflad Grid Dividers (własny projekt konfiguratora – w plikach USSA są tylko proste przegródki).

Prośba użytkownika 2026-11-05 („na reklamach były też zakręty” – owalne przegródki z filmu Kickstartera), decyzja: własne
łuki. Łuk to przegródka zgięta po okręgu o środku w otworze dna i promieniu r × 10,5 mm (całkowita liczba odstępów siatki),
więc oba końce łuku i każdy inny punkt siatki na okręgu wypadają w otworach – tam są gniazda pinów. Za każdym końcem łuku
prosty odcinek do połowy odstępu (tam kończy się dochodząca przegródka USSA – jej koniec zawsze leży w połowie między
otworami) i język wsuwany w szczelinę końca przegródki, jak w części brzegowej USSA.

Wymiary z pomiaru plików USSA (przekroje, 2026-11-05):
- profil przegródki (10-S 34.5MM, przekrój poprzeczny): stopa 25,36 mm (pół szerokości 12,68 – 0,3 mm pionowo), wyokrąglenie
  do ścianki 6,34 mm na wysokości 11 mm (punkty niżej), wierzch – półokrąg r 3,17;
- język części brzegowej (Straight Edge Piece): płytka 2,7 mm na całą wysokość, 12,2 mm od bloku, koniec zaokrąglony;
  szczelina w końcu przegródki: wejście 2,2 mm, rozszerzenie do 4,0 mm na głębokości ok. 10 mm, koniec 12–12,8 mm;
- gniazdo pinu w spodzie przegródki: fazka Ø 6,8 → Ø 6 do 2,2 mm, stożek do Ø 4 na 3,5 mm, Ø 4 do 11,2 mm.
Łuk drukuje się jak przegródka USSA – stojąco, stopą na stole.
"""
import math
import re

try:
    import manifold3d as m3d
except ImportError:
    m3d = None

ODSTEP = 10.5
WYSOKOSCI = (20.0, 34.5, 82.5)
KATY = (90, 180)
R_MIN, R_MAX = 2, 12             # promień w odstępach siatki (2 – stopa 25,4 mm mieści się w środku łuku)
SCIANKA = 3.17                   # pół grubości ścianki
STOPA = [(12.68, 0.0), (12.68, 0.3), (11.77, 0.5), (10.86, 0.75), (10.20, 1.0), (9.11, 1.5), (8.27, 2.0), (7.53, 2.5),
         (6.89, 3.0), (6.35, 3.5), (5.90, 4.0), (5.49, 4.5), (5.08, 5.0), (4.76, 5.5), (4.48, 6.0), (4.22, 6.5),
         (3.99, 7.0), (3.79, 7.5), (3.62, 8.0), (3.49, 8.5), (3.37, 9.0), (3.29, 9.5), (3.23, 10.0), (3.19, 10.5),
         (SCIANKA, 11.0)]
JEZYK_GR, JEZYK_DL = 2.7, 12.2
DOJAZD = ODSTEP / 2              # od końca łuku (otwór) do końca dochodzącej przegródki (połowa między otworami)
# ramię łącznika (krzyżak, trójnik, kątownik) – półtora odstępu (2026-11-05, wydruk użytkownika: przy ramieniu pół odstępu
# stopy dwóch prostopadłych przegródek (±12,68 mm od osi) nachodziły na siebie w narożniku – druga nie wchodziła; „ramiona
# dłuższe o 1 moduł”): przegródka zaczyna się 15,75 mm od środka, dalej niż stopa prostopadłej, a w otworze na ramieniu pin
RAMIE = DOJAZD + ODSTEP
# gniazdo pinu jak w przegródkach USSA (Ø 4,0 do 11,2 mm, kołnierz Ø 6,0) – luz daje pin generowany (`bryla_pinu`), żeby ten sam
# pin pasował też do oryginalnych przegródek (2026-11-05, wydruk użytkownika: piny USSA nie wchodzą w gniazda łuków)
GNIAZDO = [(0.0, -0.2), (3.4, -0.2), (3.4, 0.0), (3.0, 0.6), (3.0, 2.2), (2.0, 3.5), (2.0, 11.2), (0.0, 11.2)]
# pin USSA (grid divider pin_tight/loose, pomiar przekrojami): długość 13,85; koniec w dnie 0–3,0 (Ø 4,0 tight / 3,89 loose,
# zaokrąglony czubek 1,2 mm), kołnierz 3,0–4,3 Ø 6,0, stożek do Ø 4,0 na 6,3, trzpień w przegródce do 12,9, czubek do 13,85;
# leży na boku – spłaszczony do 4,9 mm (kołnierz). Ø trzpienia = Ø gniazda, bez luzu.
PIN_LUZY = (0.0, 0.1, 0.2, 0.3, 0.4)
PIN_DOL = {"t": 2.0, "l": 1.945}
SEGMENTY = 96
DOMYSLNE = {"typ": "luk", "kat": 90, "r": 3, "h": 20.0}


def parametry(p):
    p = p or {}
    if p.get("typ") == "slupek":
        return parametry_slupka(p)
    if p.get("typ") == "pin":  # pin z luzem po stronie przegródki (luz = o ile mniejsza średnica trzpienia i kołnierza)
        try:
            luz = float(p.get("luz", 0.2))
        except (TypeError, ValueError):
            luz = 0.2
        q = {"typ": "pin", "luz": min(PIN_LUZY, key=lambda x: abs(x - luz)), "dol": p.get("dol") if p.get("dol") in PIN_DOL else "t"}
        if p.get("krotki"):  # pin słupka 4/5 pinów: trzpień w podstawie krótszy (podstawa 7 mm), koniec w dnie ten sam
            q["krotki"] = True
        return q
    if p.get("typ") == "brzeg":  # część brzegowa na wymiar (blok od ścianki do końca przegródki + język)
        try:
            dl = round(max(0.5, min(30.0, float(p.get("L", 8)))), 1)
        except (TypeError, ValueError):
            dl = 8.0
        try:
            h = float(p.get("h", 20))
        except (TypeError, ValueError):
            h = 20.0
        return {"typ": "brzeg", "L": dl, "h": min(WYSOKOSCI, key=lambda w: abs(w - h))}
    if p.get("typ") == "krotka":  # krótka przegródka (1–4 odstępy – USSA ma od 5)
        def kon(e):
            e = str(e or "p")
            if e.startswith("w"):
                try:
                    return "w" + f"{max(0.0, min(30.0, float(e[1:]))):.1f}"
                except ValueError:
                    return "p"
            return e if e in ("p", "s") else "p"
        try:
            n = max(1, min(KROTKA_MAX, int(p.get("n", 2))))
        except (TypeError, ValueError):
            n = 2
        try:
            h = float(p.get("h", 20))
        except (TypeError, ValueError):
            h = 20.0
        return {"typ": "krotka", "n": n, "h": min(WYSOKOSCI, key=lambda w: abs(w - h)), "k0": kon(p.get("k0")), "k1": kon(p.get("k1"))}
    if p.get("typ") == "krzyz":  # krzyżak „+” na skrzyżowaniu przegródek
        try:
            h = float(p.get("h", 20))
        except (TypeError, ValueError):
            h = 20.0
        # ramiona: "x" – krzyżak (4), "t" – trójnik (bez ramienia −y), "l" – kątownik (+x i +y)
        r = p.get("ramiona", "x")
        r = r if r in RAMIONA else "x"
        q = {"typ": "krzyz", "ramiona": r, "h": min(WYSOKOSCI, key=lambda w: abs(w - h))}
        ext = _ext(p.get("ext"), len(RAMIONA[r][1]))
        if any(ext):
            q["ext"] = ext
        return q
    try:
        kat = int(p.get("kat", 90))
    except (TypeError, ValueError):
        kat = 90
    try:
        r = int(p.get("r", 3))
    except (TypeError, ValueError):
        r = 3
    try:
        h = float(p.get("h", 20))
    except (TypeError, ValueError):
        h = 20.0
    q = {"typ": "luk", "kat": kat if kat in KATY else 90, "r": max(R_MIN, min(R_MAX, r)),
         "h": min(WYSOKOSCI, key=lambda w: abs(w - h))}
    ext = _ext(p.get("ext"), 2)
    if any(ext):
        q["ext"] = ext
    return q


def _ext(e, n):
    """Przedłużenia ramion (2026-11-05: krótki odcinek między dwoma językami – łącznik/łuk – nie da się wydrukować osobno,
    więc dokleja się do sąsiada): lista n napisów "" albo "<odstępy 1–4><koniec>", koniec: "s" szczelina, "p" płaski,
    "w<mm>" przedłużony do ścianki."""
    out = []
    for x in (e if isinstance(e, list) else [])[:n]:
        m = re.fullmatch(r"([1-4])(s|p|w(\d{1,2}(\.\d)?))", str(x or ""))
        out.append(m.group(1) + (f"w{float(m.group(3)):.1f}" if m.group(3) else m.group(2)) if m else "")
    return out + [""] * (n - len(out))


def nazwa(q):
    if q.get("typ") == "slupek":
        h = q["h"]
        return f"slupek_{q['piny']}p_d{q['d']}_{int(h) if h == int(h) else h}mm"
    if q.get("typ") == "pin":
        return f"pin_{'slupka' if q.get('krotki') else 'przegrodki'}_luz{q['luz']:.1f}_{'tight' if q['dol'] == 't' else 'loose'}"
    h = q["h"]
    dop = "_" + "-".join(x or "0" for x in q["ext"]) if q.get("ext") else ""
    if q.get("typ") == "krzyz":
        return f"przegrodka_{RAMIONA[q.get('ramiona', 'x')][0]}_{int(h) if h == int(h) else h}mm{dop}"
    if q.get("typ") == "brzeg":
        return f"przegrodka_brzeg_{q['L']:.1f}_{int(h) if h == int(h) else h}mm"
    if q.get("typ") == "krotka":
        return f"przegrodka_krotka_{q['n']}_{int(h) if h == int(h) else h}mm_{q['k0']}_{q['k1']}"
    return f"przegrodka_luk_{q['kat']}_r{q['r']}_{int(h) if h == int(h) else h}mm{dop}"


def punkty_pinow(q):
    """Punkty siatki na łuku (w odstępach, środek łuku w 0,0; łuk od kąta 0 do kat przeciwnie do wskazówek zegara)."""
    r, out = q["r"], []
    for i in range(-r, r + 1):
        for j in range(-r, r + 1):
            if i * i + j * j == r * r:
                a = math.degrees(math.atan2(j, i)) % 360
                if a <= q["kat"] + 1e-9:
                    out.append((i, j))
    return out


def _profil(h):
    """Przekrój przegródki (x – w poprzek od osi, y – wysokość), przeciwnie do ruchu wskazówek zegara."""
    prawa = list(STOPA) + [(SCIANKA, h - SCIANKA)]
    luk = [(SCIANKA * math.cos(t), h - SCIANKA + SCIANKA * math.sin(t))
           for t in (math.pi * k / 24 for k in range(1, 24))]
    lewa = [(-x, z) for x, z in reversed(prawa)]
    # spód płaski od −12,68 do 12,68 (do 2026-11-05 brakowało punktu (12,68; 0) – spód szedł skosem 0 → 0,3 mm i pierwsza
    # warstwa łapała tylko wewnętrzną część stopy, zrzut użytkownika ze slicera)
    return [(-12.68, 0.0)] + prawa + luk + lewa[:-1]


def _jezyk(h):
    """Język wzdłuż +y od 0 do 12,2 mm (płytka 2,7 mm z zaokrąglonym końcem) – jak w części brzegowej USSA."""
    plan = m3d.CrossSection.square([JEZYK_GR, JEZYK_DL - JEZYK_GR / 2]).translate([-JEZYK_GR / 2, 0]) +         m3d.CrossSection.circle(JEZYK_GR / 2, 32).translate([0, JEZYK_DL - JEZYK_GR / 2])
    return m3d.Manifold.extrude(plan, h - 0.4)


def _koniec(h, y0, ext, baza=DOJAZD):
    """Ramię wzdłuż +y od y0: bez przedłużenia – do `baza` (łuk: pół odstępu, łącznik: RAMIE) i język; z przedłużeniem
    "<n><k>" – profil do baza + n × 10,5 (+ mm do ścianki), na końcu szczelina („s”) albo płasko. Zwraca (bryła, y gniazd
    pinów w otworach – co odstęp od środka, przy szczelinie ≥ 13 mm od niej)."""
    cs = m3d.CrossSection([_profil(h)])
    m = round((baza - DOJAZD) / ODSTEP)  # pełne odstępy ramienia (łącznik: 1 – otwór na ramieniu)
    if not ext:
        belka = m3d.Manifold.extrude(cs, baza - y0).rotate([90, 0, 0]).translate([0, baza, 0])
        return belka + _jezyk(h).translate([0, baza - 0.01, 0]), [j * ODSTEP for j in range(1, m + 1)]
    n, k = int(ext[0]), ext[1:]
    kon = baza + n * ODSTEP + (float(k[1:]) if k.startswith("w") else 0.0)
    belka = m3d.Manifold.extrude(cs, kon - y0).rotate([90, 0, 0]).translate([0, kon, 0])
    if k == "s":  # szczelina od końca w głąb (−y)
        belka = belka - _szczelina(h).rotate([0, 0, -90]).translate([0, kon, 0])
    return belka, [j * ODSTEP for j in range(1, n + m + 1) if not (k == "s" and kon - j * ODSTEP < SZCZELINA)]


def _obrot(x, y, kat):
    c, s = math.cos(math.radians(kat)), math.sin(math.radians(kat))
    return x * c - y * s, x * s + y * c


# łączniki w otworze: nazwa pliku i kierunki ramion (stopnie, 0 = +x, 90 = +y)
RAMIONA = {"x": ("krzyz", (0, 90, 180, 270)), "t": ("trojnik", (0, 90, 180)), "l": ("katownik", (0, 90))}


def bryla_krzyza(q):
    """Krzyżak „+” (2026-11-05, prośba użytkownika: przecinające się proste – stopy przegródek najeżdżały na siebie):
    środek w otworze (pin), cztery ramiona po półtora odstępu (RAMIE; tam kończą się przegródki – w połowie między otworami),
    w otworach na ramionach piny, na końcach języki w szczeliny przegródek."""
    # trójnik i kątownik (2026-11-05, prośba użytkownika) – to samo z ramionami tylko tam, gdzie dochodzą przegródki
    h, katy = q["h"], RAMIONA[q.get("ramiona", "x")][1]
    cs = m3d.CrossSection([_profil(h)])
    dl = 2 * DOJAZD
    # pół belki w kierunku +y: od środka (resztę wypełnia okrągły słupek) do 5,25
    pol = m3d.Manifold.extrude(cs, DOJAZD + 0.01).rotate([90, 0, 0]).translate([0, DOJAZD, 0])
    # słupek: profil obrócony wokół osi otworu (ścianka – walec r 3,17 z kopułą, stopa – koło r 12,68) – zaokrąglony róg
    # kątownika i bok trójnika bez ramienia (2026-11-05, zrzut użytkownika: ostry, ścięty róg i pionowa krawędź stopy);
    # przycięty tylko od strony ramion (tam leżą stopy dochodzących przegródek)
    prawa = [(0.0, 0.0)] + list(STOPA) + [(SCIANKA, h - SCIANKA)] +         [(SCIANKA * math.cos(t), h - SCIANKA + SCIANKA * math.sin(t)) for t in (math.pi / 2 * k / 12 for k in range(1, 12))] + [(0.0, h)]
    slupek = m3d.Manifold.revolve(m3d.CrossSection([prawa]), 96)
    duzo = 100.0
    obciecie = {0: ([-duzo, -duzo], [duzo + DOJAZD + 0.01, 2 * duzo]), 90: ([-duzo, -duzo], [2 * duzo, duzo + DOJAZD + 0.01]),
                180: ([-DOJAZD - 0.01, -duzo], [duzo + DOJAZD + 0.01, 2 * duzo]), 270: ([-duzo, -DOJAZD - 0.01], [2 * duzo, duzo + DOJAZD + 0.01])}
    # bez przycinania do kwadratu (2026-11-05, zrzut użytkownika: „dół trzeba ładnie zlicować”): po stronie bez ramienia
    # stopa ma pełną szerokość jak przegródki obok (trójnik – prosto, kątownik – prosto, w narożniku łukiem r 12,68)
    srodek = m3d.Manifold.batch_boolean([pol.rotate([0, 0, k - 90]) for k in katy], m3d.OpType.Add) + slupek
    for k in katy:
        (x0, y0), (dx, dy) = obciecie[k]
        srodek = srodek ^ m3d.Manifold.cube([dx, dy, h + 2]).translate([x0, y0, -1])
    czesci = [srodek]
    piny = [(0.0, 0.0)]
    for k, e in zip(katy, q.get("ext") or [""] * len(katy)):
        b, py = _koniec(h, DOJAZD - 0.01, e, RAMIE)
        czesci.append(b.rotate([0, 0, k - 90]))
        piny += [_obrot(0, y, k - 90) for y in py]
    gniazdo = m3d.Manifold.revolve(m3d.CrossSection([GNIAZDO]), 48)
    return m3d.Manifold.batch_boolean(czesci, m3d.OpType.Add) - m3d.Manifold.batch_boolean(
        [gniazdo.translate([x, y, 0]) for x, y in piny], m3d.OpType.Add)


KROTKA_MAX = 4
SZCZELINA = 13.0     # od końca z szczeliną do najbliższego gniazda pinu (szczelina 12–12,8 mm)


def piny_krotkiej(q):
    """Gniazda pinów krótkiej przegródki: otwory w środku odstępów (mm od początku przegródki, bez przedłużenia do
    ścianki); przy końcu ze szczeliną najbliżej 13 mm – to samo liczy przegrodki.js (gdShortPins)."""
    n, out = q["n"], []
    for k in range(n):
        x = (k + 0.5) * ODSTEP
        if q["k0"] == "s" and x < SZCZELINA or q["k1"] == "s" and n * ODSTEP - x < SZCZELINA:
            continue
        out.append(x)
    return out


def _szczelina(h):
    """Szczelina na język w końcu (x od 0 w głąb) – wymiary z przegródki USSA (pomiar 2026-11-05, przekroje „5” na 4 wysokościach):
    fazka wejściowa 2,53 → 2,10 mm na 0,3 mm, 2,1 do 1 mm, potem rozszerza się liniowo (2,48 na 4 mm, 2,98 na 8 mm), okrągły otwór Ø 4 na 10 mm, koniec 12 mm.
    Język ma 2,7 mm – ramiona sprężynują i zaciskają go w pierwszych ~5 mm."""
    plan = m3d.CrossSection([[(-0.5, -1.3), (0.0, -1.265), (0.3, -1.05), (1.0, -1.055), (8.6, -1.53), (8.6, 1.53), (1.0, 1.055), (0.3, 1.05), (0.0, 1.265),
                              (-0.5, 1.3)]]) + m3d.CrossSection.circle(2.0, 48).translate([10.0, 0])
    return m3d.Manifold.extrude(plan, h + 2).translate([0, 0, -1])


def bryla_krotkiej(q):
    """Krótka przegródka (2026-11-05, prośba użytkownika – fragmenty krótsze niż 5 odstępów, np. od ścianki do skrzyżowania):
    profil USSA na n odstępów; koniec „w<mm>” – przedłużona do ścianki (bez części brzegowej), „s” – szczelina na język
    krzyżaka albo łuku, „p” – płaski koniec (przy prostopadłej przegródce albo wolny)."""
    h, n = q["h"], q["n"]
    e0 = float(q["k0"][1:]) if q["k0"].startswith("w") else 0.0
    e1 = float(q["k1"][1:]) if q["k1"].startswith("w") else 0.0
    dl = n * ODSTEP + e0 + e1
    cs = m3d.CrossSection([_profil(h)])
    bryla = m3d.Manifold.extrude(cs, dl).rotate([90, 0, 0]).rotate([0, 0, 90]).translate([-e0, 0, 0])
    if q["k0"] == "s":
        bryla = bryla - _szczelina(h)
    if q["k1"] == "s":
        bryla = bryla - _szczelina(h).mirror([1, 0, 0]).translate([n * ODSTEP, 0, 0])
    gniazdo = m3d.Manifold.revolve(m3d.CrossSection([GNIAZDO]), 48)
    gn = [gniazdo.translate([x, 0, 0]) for x in piny_krotkiej(q)]
    return bryla - m3d.Manifold.batch_boolean(gn, m3d.OpType.Add) if gn else bryla


def bryla_brzegu(q):
    """Część brzegowa na wymiar (2026-11-05, prośba użytkownika: „dorobić swoje, żeby pasowały ładnie” – część USSA ma blok
    8 mm, więc między nią a przegródką zostawała szczelina z odsłoniętym językiem, w M ok. 5 mm): blok o profilu przegródki
    wzdłuż +y od 0 (ścianka) do L (koniec przegródki) i język 12,2 mm w jej szczelinę – jak Straight Edge Piece USSA."""
    h, dl = q["h"], q["L"]
    cs = m3d.CrossSection([_profil(h)])
    blok = m3d.Manifold.extrude(cs, dl).rotate([90, 0, 0]).translate([0, dl, 0])
    return blok + _jezyk(h).translate([0, dl - 0.01, 0])


def bryla_pinu(q):
    """Pin przegródki jak USSA, ale trzpień i kołnierz po stronie przegródki cieńsze o luz (średnica). Oś wzdłuż y, leży na
    płaskim spodzie, koniec w dnie przy y = 0. Spód ścięty 0,15 mm w głąb trzpienia (cieńszego z końców), nie tylko kołnierza
    jak w USSA – inaczej trzpienie wisiały ok. 0,5 mm nad stołem (Bambu Studio: „nawisająca konstrukcja”, 2026-11-05)."""
    rd, rc, rs = PIN_DOL[q["dol"]], (6.0 - q["luz"]) / 2, (4.0 - q["luz"]) / 2
    dl = PIN_KROTKI if q.get("krotki") else 13.85  # pin słupka – trzpień w podstawie 7 mm (gniazdo GNIAZDO_KROTKIE)
    prof = [(0.0, 0.0), (rd - 1.15, 0.0), (rd - 0.75, 0.1), (rd - 0.3, 0.4), (rd - 0.08, 0.8), (rd, 1.2), (rd, 3.0), (rc, 3.0),
            (rc, 4.3), (rs, 6.3), (rs, dl - 0.95), (rs - 0.08, dl - 0.65), (rs - 0.3, dl - 0.35), (rs - 0.7, dl - 0.1), (rs - 1.15, dl), (0.0, dl)]
    m = m3d.Manifold.revolve(m3d.CrossSection([prof]), 64)  # oś z
    sc = min(rd, rs) - 0.15  # spód: płaszczyzna sc pod osią; wierzch – kołnierz spłaszczony 2,45 nad osią jak w USSA
    m = m ^ m3d.Manifold.cube([8, 2.45 + sc, dl]).translate([-4, -2.45, 0])
    return m.rotate([-90, 0, 0]).translate([3.0 - q["luz"] / 2, 0, sc])


# Słupki w dnie szuflady (2026-11-06, prośba użytkownika ze zdjęciem reklamy USSA – w plikach ich nie ma). Decyzje po
# podglądzie w slicerze i szkicach: „co najmniej 4 piny albo 5” + „zaryzykujmy jednopinowy”, najniższy 34,5 mm (pełna
# wysokość 1F / 2F / 4F), niższa podstawa, „od góry Ø 5 przez pierwsze 10 mm, a potem ładny łuk styczny do podstawy”,
# „podstawa też z małym promieniem”:
# - trzon: szyjka Ø 5 (10 mm od czubka, czubek – półkula) i niżej ćwiartka elipsy styczna do szyjki i do podstawy, stopa Ø d;
# - 1 pin: nad otworem, okrągła podstawa 3 mm (promień d/2 + 2), gniazdo zwykłego pinu przegródki (GNIAZDO) w osi;
# - 4 piny: na środku kratki między 4 otworami (piny ±5,25 mm), 5 pinów: nad otworem, piny w nim i w 4 sąsiednich („+”);
#   podstawa 7 mm – ścięty ostrosłup o zaokrąglonych rogach, gniazda krótkich pinów (GNIAZDO_KROTKIE, pin `krotki`);
# - krawędzie podstawy: fazka 0,4 mm u dołu (stopa słonia), u góry promień 1 mm. Drukuje się stojąco, podstawą na stole.
SLUPEK_D = (8, 12, 16)               # średnica stopy łuku przy podstawie
SLUPEK_H = (34.5, 82.5, 178.5)       # pełna wysokość szuflady 1F / 2F / 4F (wnętrze pudełka, dno 3 mm)
SLUPEK_PODSTAWA = {1: 3.0, 4: 7.0, 5: 7.0}
SLUPEK_BOK = {4: (20.0, 19.4), 5: (30.0, 27.6)}  # bok podstawy u dołu i u góry (gniazdo Ø 6,8 / Ø 4 + ścianka ≥ 1 mm, stopa Ø 16)
SLUPEK_PINY = {1: [(0.0, 0.0)], 4: [(sx * 5.25, sy * 5.25) for sx in (-1, 1) for sy in (-1, 1)],
               5: [(0.0, 0.0), (ODSTEP, 0.0), (-ODSTEP, 0.0), (0.0, ODSTEP), (0.0, -ODSTEP)]}
SZYJKA_R, SZYJKA_L, KRAWEDZ_R = 2.5, 10.0, 1.0
# pin słupka 4/5: długość 8,5 mm (trzpień w podstawie do 5,5 mm nad dnem szuflady), gniazdo Ø 4 do 5,8 mm – strop 1,2 mm
PIN_KROTKI = 8.5
GNIAZDO_KROTKIE = [(0.0, -0.2), (3.4, -0.2), (3.4, 0.0), (3.0, 0.6), (3.0, 2.2), (2.0, 3.5), (2.0, 5.8), (0.0, 5.8)]


def parametry_slupka(p):
    try:
        piny = int(p.get("piny", 4))
    except (TypeError, ValueError):
        piny = 4
    try:
        d = float(p.get("d", 12))
    except (TypeError, ValueError):
        d = 12.0
    try:
        h = float(p.get("h", 34.5))
    except (TypeError, ValueError):
        h = 34.5
    return {"typ": "slupek", "piny": piny if piny in SLUPEK_PINY else 4, "d": min(SLUPEK_D, key=lambda x: abs(x - d)),
            "h": min(SLUPEK_H, key=lambda w: abs(w - h))}


def _kwadrat(pol, z, r=3.0):
    """Płytka 0,01 mm – kwadrat o boku 2·pol z zaokrąglonymi rogami r, na wysokości z (do otoczki wypukłej)."""
    cs = m3d.CrossSection.square([2 * (pol - r), 2 * (pol - r)], True).offset(r, m3d.JoinType.Round, 2.0, 32)
    return m3d.Manifold.extrude(cs, 0.01).translate([0, 0, z])


def _profil_trzonu(R, z0, h):
    """Profil (r, z) trzonu od stopy (R, z0) do czubka (0, h): ćwiartka elipsy (pozioma styczna w stopie, pionowa przy
    szyjce), szyjka Ø 5 przez 10 mm od czubka, czubek – półkula."""
    zt = h - SZYJKA_L
    a, bb = R - SZYJKA_R, zt - z0
    pts = [(R - a * math.cos(math.radians(f)), zt - bb * math.sin(math.radians(f))) for f in range(90, -1, -3)]
    pts += [(SZYJKA_R * math.cos(math.radians(f)), h - SZYJKA_R + SZYJKA_R * math.sin(math.radians(f))) for f in range(0, 91, 6)]
    return pts


def bryla_slupka(q):
    piny, R, h = q["piny"], q["d"] / 2, q["h"]
    hb = SLUPEK_PODSTAWA[piny]
    kr = KRAWEDZ_R
    if piny == 1:  # cały słupek jedną bryłą obrotową: podstawa (fazka 0,4 u dołu, promień 1 u góry), łuk, szyjka, czubek
        rb = R + 2.0
        prof = [(0.0, 0.0), (rb - 0.4, 0.0), (rb, 0.4), (rb, hb - kr)]
        prof += [(rb - kr + kr * math.cos(math.radians(f)), hb - kr + kr * math.sin(math.radians(f))) for f in range(15, 91, 15)]
        prof += _profil_trzonu(R, hb, h)
        calosc = m3d.Manifold.revolve(m3d.CrossSection([prof[:-1] + [(0.0, h)]]), 96)
        gniazdo = m3d.Manifold.revolve(m3d.CrossSection([GNIAZDO]), 48)
    else:
        dol, gora = (x / 2 for x in SLUPEK_BOK[piny])
        sl = [_kwadrat(dol - 0.4, 0.0), _kwadrat(dol, 0.4), _kwadrat(gora, hb - kr)]
        sl += [_kwadrat(gora - kr + kr * math.cos(math.radians(f)), hb - kr + kr * math.sin(math.radians(f)) - 0.01, 3.0 - kr + kr * math.cos(math.radians(f)))
               for f in (30, 60, 90)]
        podstawa = m3d.Manifold.batch_hull(sl)
        # trzon: stopa 0,2 mm pod wierzchem podstawy (łuk przecina wierzch, a nie styka się z nim – bez odłamków)
        prof = [(0.0, hb - 0.5), (R, hb - 0.5)] + _profil_trzonu(R, hb - 0.2, h)
        trzon = m3d.Manifold.revolve(m3d.CrossSection([prof[:-1] + [(0.0, h)]]), 96)
        calosc = podstawa + trzon
        gniazdo = m3d.Manifold.revolve(m3d.CrossSection([GNIAZDO_KROTKIE]), 48)
    return calosc - m3d.Manifold.batch_boolean([gniazdo.translate([x, y, 0]) for x, y in SLUPEK_PINY[piny]], m3d.OpType.Add)


def bryla(q):
    q = parametry(q)
    if q["typ"] == "slupek":
        return bryla_slupka(q)
    if q["typ"] == "pin":
        return bryla_pinu(q)
    if q["typ"] == "brzeg":
        return bryla_brzegu(q)
    if q["typ"] == "krotka":
        return bryla_krotkiej(q)
    if q["typ"] == "krzyz":
        return bryla_krzyza(q)
    R, h = q["r"] * ODSTEP, q["h"]
    prof = _profil(h)
    cs_luku = m3d.CrossSection([[(R + x, z) for x, z in prof]])
    luk = m3d.Manifold.revolve(cs_luku, max(SEGMENTY, int(SEGMENTY * q["kat"] / 90 * q["r"] / 3)), float(q["kat"]))
    # koniec przy kącie 0: prosty odcinek do tyłu (−y) i język (albo przedłużenie); przy drugim końcu – obrócony o kąt łuku
    e0, e1 = q.get("ext") or ["", ""]
    k0, p0 = _koniec(h, -0.01, e0)
    k1, p1 = _koniec(h, -0.01, e1)
    koniec = k0.mirror([0, 1, 0]).translate([R, 0, 0])
    drugi = k1.translate([R, 0, 0]).rotate([0, 0, q["kat"]])
    calosc = m3d.Manifold.batch_boolean([luk, koniec, drugi], m3d.OpType.Add)
    gniazdo = m3d.Manifold.revolve(m3d.CrossSection([GNIAZDO]), 48)
    pkt = [(i * ODSTEP, j * ODSTEP) for i, j in punkty_pinow(q)] + [(R, -y) for y in p0] + [_obrot(R, y, q["kat"]) for y in p1]
    gn = [gniazdo.translate([x, y, 0]) for x, y in pkt]
    return calosc - m3d.Manifold.batch_boolean(gn, m3d.OpType.Add)
