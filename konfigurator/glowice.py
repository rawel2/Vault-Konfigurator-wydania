"""Gniazda na głowice drukarek Bambu Lab w pojemnikach gridfinity (od 2026-11-06, prośba użytkownika: „wkładki do
szuflad 1F, pełny toolbox”, liczba głowic do ustawienia, skarpetki, napis z rozmiarem dyszy przy gnieździe).

Głowica leży w gnieździe – czubkiem do przodu pojemnika, za czubkiem pas z napisem. Wymiary gniazd sprawdzone
wydrukami sprawdzianów (do_druku\\glowice_test):
- „std” – głowica standardowa (H2D/H2S/P2S/X2D, lewa H2C), leży etykietą do góry: kanał kołka z filamentem 6 × 9,5,
  radiator 18,5 × 18, część metalowa 10,5 × 30,5 (dno 5,8 mm wyżej niż pod radiatorem), wcięcie przy radiatorze 5 × 2,
  czubek 6 × 3; narożniki ostre (sprawdzian v3, „jest git” 2026-11-06).
- „ind” – głowica indukcyjna (prawa H2C), leży na boku 14,3 mm: kanał grzybka wlotu 8 × 8 (dno +4,5), pas na druty
  i lut 1,5, radiator z płytką styków 17 + 0,5 × 15,3, szyjka – półwalec r 5, kula – półkula r 6,7, czubek – półwalec
  r 3, wspólna oś 9,75 mm nad dnem radiatora (sprawdzian v9, „pasuje” 2026-11-07).
- „h3c” – głowica H3C (2026-11-09, z wzoru uchwytu od użytkownika – h3c.stl, tylko pomiar): półka z tyłu i stopnie na
  górze, kanał kołka 3,8 × 4 z dnem r 1,9 i fazką, korpus 23,7 × 10, rurka r 5,2, grzałka r 6,3 ze stożkowym końcem,
  przejścia stożkami 45°, oś ~8 mm nad dnem korpusu; wypełnienie do +16 jak we wzorze (szczegóły w _h3c). Wydrukiem jeszcze nie.
- „skarp” – skarpetka silikonowa: gniazdo 20 × 27, głębokość 6 (pomiar użytkownika; 2026-11-07, użytkownik po podglądzie 22 × 31: „20 na 27
  lepiej pasuje, głębokość tak dobrać, żeby wypustka była ponad powierzchnią”) – skarpeta grubości ~17,9 leży otwartą
  stroną do góry, wypustka ze szczeliną przy górnej krawędzi wystaje za tył korpusu nad wypełnienie; za gniazdem 6,5 mm
  płaskiego miejsca na nią (wypustka ~4,5; użytkownik: „odległość między prostokątami mogłaby być troszkę większa”).
Kształt własny – pomiary suwmiarką użytkownika i przekroje gniazd z MakerWorld (tylko do pomiaru).

Układ współrzędnych jak pojemniki.py: X – szerokość, Y+ = tył, Z – wysokość; gniazdo w swoim układzie: x od środka,
y od tyłu głowicy (0) do czubka (DL), z od dna radiatora.
"""
try:
    import manifold3d as m3d
except ImportError:
    m3d = None

RODZAJE = ("std", "ind", "h3c")
NAD_DNEM = 12.0     # wierzch wypełnienia nad dnem gniazda (radiator 19,6 / 18,5 – głowica wystaje ~7 mm, łatwo chwycić)
ODSTEP = 1.6        # ścianka między gniazdami
MARGINES = 0.4      # od wewnętrznej ściany pojemnika
PAS = 9.0           # pas z napisem przed czubkiem
SKARPETA = (20.0, 27.0)
SKARPETA_GL = 6.0   # głębokość gniazda skarpety (pomiar użytkownika: wypustka nad wypełnieniem przy 6 mm)
ZA_SKARPETA = 6.5   # miejsce na wypustkę (~4,5 mm, pomiar użytkownika) za gniazdem
MAKS_GLOWIC = 40
MAKS_SKARPET = 40


def _p(x0, x1, y0, y1, z0, z1):
    return m3d.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def _std(z1):
    m = 5.8  # część metalowa wyżej niż radiator
    return [_p(-3, 3, 0, 9.5, m, z1),               # kołek + filament
            _p(-9.25, 9.25, 9, 27, 0, z1),           # radiator
            _p(-5.25, 5.25, 26.5, 57, m, z1),        # część metalowa
            _p(-5.25, 5.25, 27, 32, m - 2, z1),      # wcięcie przy radiatorze
            _p(-3, 3, 56.5, 59.5, m, z1)]            # czubek


def _ind(z1):
    os_ = 9.75
    y_r0, y_r1, y_kuli = 8.0, 25.5, 52.5   # sprawdzian v9 przesunięty o −0,7 (początek kanału grzybka w 0)

    def rynna(r, y0, y1):
        wal = m3d.Manifold.cylinder(y1 - y0, r, r, 96).rotate([-90, 0, 0]).translate([0, y0, os_])
        return wal + _p(-r, r, y0, y1, os_, z1)
    kula = m3d.Manifold.sphere(6.7, 96).translate([0, y_kuli, os_]) + \
        m3d.Manifold.cylinder(z1 - os_, 6.7, 6.7, 96).translate([0, y_kuli, os_])
    return [_p(-4, 4, y_r0 - 8, y_r0 + 0.5, 4.5, z1),       # grzybek wlotu filamentu
            _p(-7.65, 7.65, y_r0 - 1.5, y_r0 + 0.5, 0, z1),  # druty i lut za płytką styków
            _p(-7.65, 7.65, y_r0, y_r1, 0, z1),               # radiator z płytką
            rynna(5.0, y_r1 - 0.5, y_kuli),                   # szyjka
            kula,
            rynna(3.0, y_kuli, y_kuli + 5.0)]                 # czubek


def _h3c(z1):
    """Głowica H3C (2026-11-09, wzór uchwytu od użytkownika – h3c.stl, tylko do pomiaru; kontury wnęki z przekrojów co
    0,1–1 mm, trzecia wersja po zrzutach użytkownika „tu są jeszcze różnice”). Współrzędne jak we wzorze: y od tylnej
    krawędzi półki, z od dna korpusu, wierzch wzoru +16 (WYSOKOSC["h3c"]). Leży poziomo:
    półka (+13,5 do wierzchu) – y 0–8,2 szer. 23,5 z narożnikami r 2 przy tyle, stopnie ±9,2 przy y 18,2–21,4;
    kanał kołka szer. 3,8, y 4,2–8,2, dno zaokrąglone r 1,9 (oś +7,9), u góry fazka 45° (±1,9 na +12,5 → ±2,9 na +13,5);
    korpus 23,7 × 10 (y 8,2–18,2, dno 0); stożek 45° r 6,2 → 5,2 (y 18,2–19,2); rurka r 5,2 (oś +8,2, y 19,2–39,2);
    stożek r 5,2 → 6,3 (y 39,2–40,3, oś → +8,0); grzałka r 6,3 (y 40,3–51,4); koniec – stożek 45° do r 3,3 (y 54,4)
    z płaskim czołem. Nad osią pionowe ścianki. Wydrukiem jeszcze nie sprawdzone (użytkownik nie ma H3C)."""
    def kolo(r, y, z):  # cienki krążek w płaszczyźnie XZ (oś wzdłuż Y)
        return m3d.Manifold.cylinder(0.001, r, r, 96).rotate([-90, 0, 0]).translate([0, y, z])

    def odcinek(r0, y0, z0, r1, y1, z1_):  # walec / stożek między krążkami + pionowe ścianki nad osią do wierzchu
        bryla = m3d.Manifold.batch_hull([kolo(r0, y0, z0), kolo(r1, y1, z1_)])
        gora = m3d.Manifold.batch_hull([_p(-r0, r0, y0, y0 + 0.001, z0, z1), _p(-r1, r1, y1 - 0.001, y1, z1_, z1)])
        return bryla + gora
    kolek = (m3d.Manifold.cylinder(4.5, 1.9, 1.9, 48).rotate([-90, 0, 0]).translate([0, 3.95, 7.9]) + _p(-1.9, 1.9, 3.95, 8.45, 7.9, z1)
             + m3d.Manifold.batch_hull([_p(-1.9, 1.9, 3.95, 8.45, 12.5, 12.501), _p(-2.9, 2.9, 3.95, 8.45, 13.5, 13.501)]))
    tyl = (m3d.CrossSection.square([23.5, 6.3]).translate([-11.75, 2.0])
           + m3d.CrossSection.square([19.5, 2.1]).translate([-9.75, 0.0])
           + m3d.CrossSection.circle(2.0, 48).translate([-9.75, 2.0]) + m3d.CrossSection.circle(2.0, 48).translate([9.75, 2.0])
           + m3d.CrossSection.square([18.4, 3.3]).translate([-9.2, 18.1]))
    polka = m3d.Manifold.extrude(tyl, z1 - 13.5).translate([0, 0, 13.5])
    return [polka, kolek,                                 # półka z tyłu i stopnie, kanał kołka (filament)
            _p(-11.85, 11.85, 8.2, 18.2, 0, z1),          # korpus
            odcinek(6.2, 18.2, 8.2, 5.2, 19.2, 8.2),       # przejście korpus → rurka
            odcinek(5.2, 19.2, 8.2, 5.2, 39.2, 8.2),       # rurka
            odcinek(5.2, 39.2, 8.2, 6.3, 40.3, 8.0),       # przejście rurka → grzałka
            odcinek(6.3, 40.3, 8.0, 6.3, 51.4, 8.0),       # grzałka
            odcinek(6.3, 51.4, 8.0, 3.3, 54.4, 8.0)]       # stożkowy koniec


# szerokość i długość gniazda (mm)
WYMIARY = {"std": (18.5, 59.5), "ind": (15.3, 59.2), "h3c": (23.7, 54.4), "skarp": SKARPETA}
KSZTALTY = {"std": _std, "ind": _ind, "h3c": _h3c}
# wierzch wypełnienia nad dnem gniazd: H3C jak we wzorze (+16 – półka i stopnie na górze), pozostałe NAD_DNEM
WYSOKOSC = {"std": NAD_DNEM, "ind": NAD_DNEM, "h3c": 16.0}


def wysokosc(glowice):
    """Wierzch wypełnienia nad dnem gniazd dla listy gniazd – najwyższe z rodzajów (bez głowic – NAD_DNEM)."""
    return max([WYSOKOSC[x["r"]] for x in glowice] or [NAD_DNEM])


def parametry(p):
    """Lista gniazd [{"r": rodzaj, "t": napis}] i liczba skarpet z parametrów pojemnika (jak binGlowice w pojemniki.js)."""
    g = []
    for x in (p.get("glowice") if isinstance(p.get("glowice"), list) else [])[:MAKS_GLOWIC]:
        x = x if isinstance(x, dict) else {}
        g.append({"r": x.get("r") if x.get("r") in RODZAJE else "std", "t": str(x.get("t") or "")[:12]})
    try:
        s = max(0, min(MAKS_SKARPET, int(p.get("skarpety") or 0)))
    except (TypeError, ValueError):
        s = 0
    return g, s


def kolumny(glowice, skarpety, para=2):
    """Kolumny układu od lewej: (rodzaj, szerokość, długość, indeksy głowic) – głowice, potem skarpety po `para` jedna za drugą."""
    k = [(x["r"], WYMIARY[x["r"]][0], WYMIARY[x["r"]][1] + PAS, [i]) for i, x in enumerate(glowice)]
    sw, sd = SKARPETA
    for n in range(0, skarpety, para):
        ile = min(para, skarpety - n)
        k.append(("skarp", sw, ile * (sd + ZA_SKARPETA), [ile]))
    return k


def uklad(glowice, skarpety, szer, gleb, para=2):
    """Rozmieszczenie kolumn w polu szer × gleb (od lewego przedniego rogu): rzędy od przodu, w rzędzie od lewej,
    każdy rząd wyśrodkowany w X, rzędy razem wyśrodkowane w Y. Zwraca ([(kolumna, x0, y0)], liczba kolumn bez miejsca)."""
    kol = kolumny(glowice, skarpety, para)
    rzedy, cur, w = [], [], 0.0
    for c in kol:
        nw = w + (ODSTEP if cur else 0) + c[1]
        if cur and nw > szer:
            rzedy.append(cur)
            cur, nw = [], c[1]
        if c[1] > szer:
            break
        cur.append(c)
        w = nw
    if cur:
        rzedy.append(cur)
    wynik, y, miesci = [], 0.0, []
    for r in rzedy:
        dl = max(c[2] for c in r)
        if y + dl > gleb:
            break
        miesci.append((r, y, dl))
        y += dl + ODSTEP
    uzyte = y - ODSTEP if miesci else 0.0
    y_off = (gleb - uzyte) / 2
    n = 0
    for r, y0, dl in miesci:
        sz = sum(c[1] for c in r) + ODSTEP * (len(r) - 1)
        x = (szer - sz) / 2
        for c in r:
            wynik.append((c, x, y_off + y0))
            x += c[1] + ODSTEP
            n += 1
    return wynik, len(kol) - n


def gniazda(glowice, skarpety, xi0, xi1, yi0, yi1, z0, z1):
    """Bryła wszystkich gniazd (do odjęcia) i pola napisów [(indeks głowicy, x0, x1, y0, y1)], liczba głowic bez miejsca
    i skarpet bez miejsca. xi/yi – wnętrze pojemnika, z0 – dno gniazd, z1 – wierzch wypełnienia."""
    szer, gleb = xi1 - xi0 - 2 * MARGINES, yi1 - yi0 - 2 * MARGINES
    poz, brak = uklad(glowice, skarpety, szer, gleb)
    if brak:  # skarpety parami się nie mieszczą (np. płytki drugi rząd) – po jednej w kolumnie, jeśli tak wejdzie więcej
        ile = lambda pz: sum(c[3][0] if c[0] == "skarp" else 1 for c, _, _ in pz)
        poz1, _ = uklad(glowice, skarpety, szer, gleb, 1)
        if ile(poz1) > ile(poz):
            poz = poz1
    czesci, pola = [], []
    zg = z1 + 5
    umiesz_g, umiesz_s = set(), 0
    for (r, w, dl, idx), x0, y0 in poz:
        cx, yf = xi0 + MARGINES + x0 + w / 2, yi0 + MARGINES + y0  # przód kolumny
        if r == "skarp":
            sw, sd = SKARPETA
            for k in range(idx[0]):
                ya = yf + k * (sd + ZA_SKARPETA)
                czesci.append(_p(cx - sw / 2, cx + sw / 2, ya, ya + sd, z1 - SKARPETA_GL, zg))
            umiesz_s += idx[0]
            continue
        L = WYMIARY[r][1]
        g = m3d.Manifold.batch_boolean(KSZTALTY[r](zg - z0), m3d.OpType.Add)
        # czubek do przodu: y lokalne L → przód gniazda (yf + PAS), tył głowicy (0) → yf + PAS + L
        g = g.mirror([0, 1, 0]).translate([cx, yf + PAS + L, z0])
        czesci.append(g)
        umiesz_g.add(idx[0])
        pola.append((idx[0], cx - w / 2 + 0.3, cx + w / 2 - 0.3, yf + 0.8, yf + PAS - 1.2))
    bryla = m3d.Manifold.batch_boolean(czesci, m3d.OpType.Add) if czesci else None
    return bryla, pola, len(glowice) - len(umiesz_g), skarpety - umiesz_s


# ---------- wkład na całe pudełko szuflady S (bez płyty gridfinity) ----------
# Wnętrze pudełek S (pomiar przekrojami S3/S4/S7 Box 1F i S4 2F z vault3, 2026-11-07): ścianki boczne 4,2 mm (wnętrze
# 125,8), tylna 3,0, przednia 6,6 (wnętrze 42·d + 8,2), dno 3,0, narożniki ścięte ~3 mm; to samo w 1F, 2F i 4F. Wkład
# leży na dnie, obrys o WKLAD_LUZ mniejszy na stronę, narożniki r WKLAD_R. Pod radiatorami WKLAD_DNO, wypełnienie do
# NAD_DNEM nad nim, ścianka zewnętrzna co najmniej ODSTEP.
WKLAD_LUZ = 0.5
WKLAD_R = 3.5
WKLAD_DNO = 1.2
WKLAD_D = (3, 7)


def parametry_wkladu(p):
    p = p or {}
    try:
        d = max(WKLAD_D[0], min(WKLAD_D[1], int(p.get("d") or 4)))
    except (TypeError, ValueError):
        d = 4
    g, s = parametry(p)
    return {"typ": "wklad_glowic", "d": d, "glowice": g, "skarpety": s,
            "styl_napisu": "wklesly" if p.get("styl_napisu") == "wklesly" else "wpuszczony"}


def wymiary_wkladu(d):
    """Szerokość i głębokość wkładu (mm)."""
    return 125.8 - 2 * WKLAD_LUZ, 42.0 * d + 8.2 - 2 * WKLAD_LUZ
