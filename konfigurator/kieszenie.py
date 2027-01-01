"""Kieszenie na przedmioty w pojemnikach gridfinity (od 2027-01-01, wybór użytkownika po przeglądzie VaultThing): baterie,
bity, śruby, karty albo własny wymiar. Kształt i układ własne.

Pozycja listy = jeden rodzaj przedmiotu w n sztukach (lista gotowych przedmiotów jest tylko w pojemniki.js – BIN_ITEMS, tu
trafiają same wymiary przedmiotu w mm, luz dokładany osobno):
  ksz „o” – okrągły (a średnica), „h” – sześciokąt (a między ścianami), „p” – prostokątny (a szerokość, b grubość),
      „s” – śruba (a gwint, b średnica łba; zawsze stoi, łeb opiera się na wypełnieniu),
  l – długość, poz „stoi” / „lezy”, n – sztuk, gl – głębokość kieszeni (0 = automatycznie), t – napis przed kieszeniami.

Automatyczna głębokość: stojący – pół długości (co najmniej 8 mm), leżący – pół grubości (co najmniej 3 mm), śruba – cała
długość + 1 mm. Wypełnienie pojemnika sięga tylko tak wysoko, jak wymaga najgłębsza kieszeń; gdy przez to jest wyższe, stojące
przedmioty schodzą głębiej, do 0,6 długości.

Układ współrzędnych jak pojemniki.py: X – szerokość, Y+ = tył, Z – wysokość.
"""
import itertools
import math

try:
    import manifold3d as m3d
except ImportError:
    m3d = None

KSZTALTY = ("o", "h", "p", "s")
ODSTEP = 1.6        # ścianka między kieszeniami (jak glowice.py)
PAS = 8.0           # pas z napisem przed kieszeniami
LITERA = 4.2        # mm szerokości bloku na znak napisu (wąska kieszeń – szerszy blok, żeby napis był czytelny)
MAKS_POZYCJI = 12
MAKS_SZTUK = 60     # na pozycję
LUZ = 0.5           # domyślny luz (mm na średnicy / szerokości)


def _dz(v, a, b, d):
    """Liczba z zakresu a–b zaokrąglona do 0,1 (to samo w pojemniki.js – binKieszenie, stąd floor zamiast round)."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = d
    if not math.isfinite(v):
        v = d
    return math.floor(max(a, min(b, v)) * 10 + 0.5) / 10


def parametry(p):
    """Sprawdzona lista kieszeni i luz z parametrów pojemnika."""
    k = []
    for x in (p.get("kieszenie") if isinstance(p.get("kieszenie"), list) else [])[:MAKS_POZYCJI]:
        x = x if isinstance(x, dict) else {}
        ksz = x.get("ksz") if x.get("ksz") in KSZTALTY else "o"
        k.append({"ksz": ksz, "a": _dz(x.get("a"), 1, 150, 10), "b": _dz(x.get("b"), 0.5, 150, 10), "l": _dz(x.get("l"), 2, 300, 20),
                  "poz": "lezy" if x.get("poz") == "lezy" and ksz != "s" else "stoi", "n": int(_dz(x.get("n"), 1, MAKS_SZTUK, 1)),
                  "gl": _dz(x.get("gl"), 0, 170, 0), "t": str(x.get("t") or "")[:16]})
    return k, _dz(p.get("luz"), 0, 2, LUZ)


def klucz(k, luz, styl):
    """Treść do skrótu w nazwie pliku – wymiary w dziesiątych mm (to samo w pojemniki.js – binName)."""
    d = lambda v: str(int(v * 10 + 0.5))
    return "|".join("~".join([x["ksz"], d(x["a"]), d(x["b"]), d(x["l"]), x["poz"], str(x["n"]), d(x["gl"]), x["t"]]) for x in k) + f"|{d(luz)}|{styl}"


def glebokosc(x):
    """Głębokość kieszeni (mm) bez ograniczenia wysokością pojemnika."""
    if x["gl"] > 0:
        return x["gl"]
    if x["ksz"] == "s":
        return x["l"] + 1.0
    if x["poz"] == "stoi":
        return min(max(8.0, x["l"] / 2), x["l"])
    grub = x["b"] if x["ksz"] == "p" else x["a"]
    return min(max(3.0, grub / 2), grub)


def rzut(x, luz, obr=False):
    """Miejsce jednej kieszeni w rzucie (szerokość, głębokość); obr – obrócona o 90°."""
    a, b = x["a"] + luz, x["b"] + luz
    if x["poz"] == "lezy":
        w = (a, x["l"] + luz)
    elif x["ksz"] == "p":
        w = (a, b)
    elif x["ksz"] == "h":
        w = (a / math.cos(math.pi / 6), a)
    elif x["ksz"] == "s":
        w = (max(a, x["b"] + 0.5),) * 2
    else:
        w = (a, a)
    return w[::-1] if obr else w


def _blok(x, luz, obr, szer, gleb):
    """Blok kieszeni jednej pozycji w polu szer × gleb: (szer. bloku, głęb. bloku, kolumn, sztuk) albo None."""
    w, d = rzut(x, luz, obr)
    pas = PAS if x["t"].strip() else 0.0
    e = 1e-6
    c = min(x["n"], int((szer + ODSTEP) / (w + ODSTEP) + e))
    r = int((gleb - pas + ODSTEP) / (d + ODSTEP) + e)
    if c < 1 or r < 1:
        return None
    r = min(r, math.ceil(x["n"] / c))
    bw = c * (w + ODSTEP) - ODSTEP
    if pas:
        bw = max(bw, min(szer, LITERA * len(x["t"].strip())))
    return bw, pas + r * (d + ODSTEP) - ODSTEP, c, min(x["n"], c * r)


def _rozloz(k, luz, obroty, szer, gleb):
    """Półki od przodu, w półce bloki od lewej. Zwraca (sztuk, zużyta głębokość, półki [[y0, głęb., [(i, x0, blok, obr)]]])."""
    polki, ile = [], 0
    for i, x in enumerate(k):
        o = obroty[i]
        opcje = []
        if polki:  # obok poprzedniego bloku – ostatnia półka może się jeszcze pogłębić
            y0, dl, el = polki[-1]
            x0 = el[-1][1] + el[-1][2][0] + ODSTEP
            b = _blok(x, luz, o, szer - x0, gleb - y0)
            if b:
                opcje.append((b[3], -(y0 + max(dl, b[1])), 1, x0, b))
        y1 = polki[-1][0] + polki[-1][1] + ODSTEP if polki else 0.0
        b = _blok(x, luz, o, szer, gleb - y1)
        if b:
            opcje.append((b[3], -(y1 + b[1]), 0, 0.0, b))
        if not opcje:
            continue
        m, _, obok, x0, b = max(opcje, key=lambda z: z[:3])
        ile += m
        if obok:
            polki[-1][2].append((i, x0, b, o))
            polki[-1][1] = max(polki[-1][1], b[1])
        else:
            polki.append([y1, b[1], [(i, 0.0, b, o)]])
    return ile, (polki[-1][0] + polki[-1][1] if polki else 0.0), polki


def uklad(k, luz, szer, gleb):
    """Najlepszy układ: obroty kieszeni wydłużonych o 90° próbowane wszystkie (do 6 pozycji), wygrywa najwięcej sztuk, potem
    najmniejsza głębokość. Zwraca (sztuk, zużyta głębokość, półki)."""
    obracalne = [i for i, x in enumerate(k) if abs(rzut(x, luz)[0] - rzut(x, luz)[1]) > 1][:6]
    naj = None
    for ob in itertools.product((False, True), repeat=len(obracalne)):
        o = [False] * len(k)
        for i, v in zip(obracalne, ob):
            o[i] = v
        u = _rozloz(k, luz, o, szer, gleb)
        if naj is None or (u[0], -round(u[1], 3)) > (naj[0], -round(naj[1], 3)):
            naj = u
    return naj


def margines(rant):
    """Od wewnętrznej ściany: z rantem kieszeń nie wchodzi pod niego (wcięcie 2,6 mm od obrysu, ściana 1,2)."""
    return 1.6 if rant else 0.4


def rozmiar(k, luz, rant):
    """Najmniejszy pojemnik (kratek w × d), w którym mieszczą się wszystkie sztuki, albo None (do 8 × 8)."""
    n = sum(x["n"] for x in k)
    pole = lambda c: 42 * c - 0.5 - 2 * 1.2 - 2 * margines(rant)
    for w, d in sorted(((w, d) for w in range(1, 9) for d in range(1, 9)), key=lambda z: (z[0] * z[1], abs(z[0] - z[1]), z[1])):
        if uklad(k, luz, pole(w), pole(d))[0] == n:
            return [w, d]
    return None


def _kieszen(x, luz, obr, gl, zg):
    """Bryła kieszeni (do odjęcia): środek rzutu w (0, 0), dno na 0, wierzch zg."""
    w, d = rzut(x, luz)
    if x["poz"] == "lezy":
        if x["ksz"] == "o":  # rynna: półokrągłe dno, nad osią pionowe ścianki
            r = w / 2
            b = m3d.Manifold.cylinder(d, r, r, 96).rotate([-90, 0, 0]).translate([0, -d / 2, r])
            if zg > r:
                b = b + m3d.Manifold.cube([w, d, zg - r]).translate([-w / 2, -d / 2, r])
        else:
            b = m3d.Manifold.cube([w, d, zg]).translate([-w / 2, -d / 2, 0])
    elif x["ksz"] == "p":
        b = m3d.Manifold.cube([w, d, zg]).translate([-w / 2, -d / 2, 0])
    elif x["ksz"] == "h":
        b = m3d.Manifold.cylinder(zg, w / 2, w / 2, 6)
    else:
        r = (x["a"] + luz) / 2
        b = m3d.Manifold.cylinder(zg, r, r, 64)
    return b.rotate([0, 0, 90]) if obr else b


def gniazda(k, luz, rant, xi0, xi1, yi0, yi1, z_dna, z_top):
    """Kieszenie w polu xi/yi (wnętrze pojemnika). Zwraca słownik: z1 – wierzch wypełnienia, bryla – do odjęcia (None, gdy
    nic się nie mieści), pola – napisy [(pozycja, x0, x1, y0, y1)], brak – sztuk bez miejsca, wys – wierzch najwyższego
    przedmiotu (od spodu pojemnika), miejsca – [(pozycja, x, y, z dna kieszeni, obrót)]."""
    m = margines(rant)
    szer, gleb = xi1 - xi0 - 2 * m, yi1 - yi0 - 2 * m
    gl = [min(glebokosc(x), z_top - z_dna) for x in k]
    z1 = z_dna + max(gl)
    # wypełnienie wyższe przez inne przedmioty – stojący schodzi głębiej (do 0,6 długości), żeby nie wystawał bez potrzeby
    gl = [max(g, min(z1 - z_dna, 0.6 * x["l"])) if x["poz"] == "stoi" and x["ksz"] != "s" and not x["gl"] else g for g, x in zip(gl, k)]
    ile, uzyte, polki = uklad(k, luz, szer, gleb)
    czesci, pola, miejsca, wys = [], [], [], 0.0
    for y0, _, el in polki:
        x_off = xi0 + m + (szer - el[-1][1] - el[-1][2][0]) / 2
        y_off = yi0 + m + (gleb - uzyte) / 2 + y0
        for i, x0, (bw, _, c, szt), o in el:
            x = k[i]
            w, d = rzut(x, luz, o)
            pas = PAS if x["t"].strip() else 0.0
            if pas:
                pola.append((i, x_off + x0 + 0.3, x_off + x0 + bw - 0.3, y_off + 0.8, y_off + pas - 1.0))
            xs = x_off + x0 + (bw - c * (w + ODSTEP) + ODSTEP) / 2
            for j in range(szt):
                cx, cy = xs + (j % c) * (w + ODSTEP) + w / 2, y_off + pas + (j // c) * (d + ODSTEP) + d / 2
                zd = z1 - gl[i]
                czesci.append(_kieszen(x, luz, o, gl[i], gl[i] + z_top + 10 - z1).translate([cx, cy, zd]))
                miejsca.append((i, cx, cy, zd, o))
            if x["ksz"] == "s":  # łeb na wypełnieniu (wysokość łba ~ średnica gwintu), w płytkiej kieszeni – śruba na dnie
                wys = max(wys, max(z1, z1 - gl[i] + x["l"]) + x["a"])
            else:
                wys = max(wys, z1 - gl[i] + (x["l"] if x["poz"] == "stoi" else x["b"] if x["ksz"] == "p" else x["a"]))
    return {"z1": z1, "bryla": m3d.Manifold.batch_boolean(czesci, m3d.OpType.Add) if czesci else None, "pola": pola,
            "brak": sum(x["n"] for x in k) - ile, "wys": round(wys, 1), "miejsca": miejsca}
