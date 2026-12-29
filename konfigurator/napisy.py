"""Napisy i symbole na etykietach.

Czcionka (od 2026-11-03, prośba użytkownika: małe litery i chiński): Barlow Semi Condensed SemiBold dołączona do programu
(czcionki/, SIL Open Font License 1.1 – czcionki/OFL.txt), kontury liter przez fontTools; znaki, których w niej nie ma
(chiński), z czcionki systemowej (Microsoft YaHei, PingFang, WenQuanYi, Noto CJK – pierwsza znaleziona).
Zapas – własna czcionka kreskowa (bez fontTools albo bez pliku czcionki): łamane w polu 10 jednostek wysokości
(wielkie litery; małe są zamieniane na wielkie), kreska o stałej szerokości z zaokrąglonymi końcami.
Znaki zapasu: A–Z, 0–9, polskie, niemieckie, francuskie i hiszpańskie litery, - + / . , : ( ) % # = × ° Ø " ' _ ! ? * < >.
Symbole złączek (pole 10 × 10): śruba z boku, wkręt stożkowy, nakrętka, podkładka, łby (imbus, krzyżak, Torx, płaski),
magnes. Wynik: m3d.CrossSection w milimetrach (`uklad`).
"""
import math
import re
from pathlib import Path

try:
    import manifold3d as m3d
except ImportError:
    m3d = None

GRUBOSC = 1.5      # szerokość kreski (jednostki, wysokość liter 10)
ODSTEP = 1.6       # odstęp między literami
SPACJA = 4.0


def _luk(cx, cy, rx, ry, a0, a1):
    n = max(4, int(abs(a1 - a0) / 12))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def _kropka(x, y):
    return [(x, y), (x, y + 0.01)]


# litera: (szerokość, [łamane])
LITERY = {
    "A": (6, [[(0, 0), (3, 10), (6, 0)], [(1.1, 3.6), (4.9, 3.6)]]),
    "B": (5.6, [[(0, 5.2), (0, 10), (3.2, 10)] + _luk(3.2, 7.6, 2.4, 2.4, 90, -90) + [(0, 5.2)],
                [(0, 5.2), (0, 0), (3.2, 0)] + _luk(3.2, 2.6, 2.6, 2.6, -90, 90) + [(0, 5.2)]]),
    "C": (6, [_luk(3.3, 5, 3.3, 5, 40, 320)]),
    "D": (6, [[(2.5, 0), (0, 0), (0, 10), (2.5, 10)] + _luk(2.5, 5, 3.5, 5, 90, -90)]),
    "E": (5.5, [[(5.5, 10), (0, 10), (0, 0), (5.5, 0)], [(0, 5), (4.5, 5)]]),
    "F": (5.5, [[(5.5, 10), (0, 10), (0, 0)], [(0, 5), (4.5, 5)]]),
    "G": (6.6, [_luk(3.3, 5, 3.3, 5, 45, 360) + [(3.8, 5)]]),
    "H": (6, [[(0, 0), (0, 10)], [(6, 0), (6, 10)], [(0, 5), (6, 5)]]),
    "I": (0, [[(0, 0), (0, 10)]]),
    "J": (4.5, [[(4.5, 10), (4.5, 2.5)] + _luk(2.25, 2.5, 2.25, 2.5, 0, -180)]),
    "K": (5.8, [[(0, 0), (0, 10)], [(5.5, 10), (0, 3.5)], [(1.9, 5.4), (5.8, 0)]]),
    "L": (5, [[(0, 10), (0, 0), (5, 0)]]),
    "M": (7, [[(0, 0), (0, 10), (3.5, 3), (7, 10), (7, 0)]]),
    "N": (6, [[(0, 0), (0, 10), (6, 0), (6, 10)]]),
    "O": (6.6, [_luk(3.3, 5, 3.3, 5, 0, 360)]),
    "P": (6, [[(0, 0), (0, 10), (3.5, 10)] + _luk(3.5, 7.3, 2.5, 2.7, 90, -90) + [(0, 4.6)]]),
    "Q": (6.6, [_luk(3.3, 5, 3.3, 5, 0, 360), [(3.8, 2.5), (6.6, -0.5)]]),
    "R": (6, [[(0, 0), (0, 10), (3.5, 10)] + _luk(3.5, 7.3, 2.5, 2.7, 90, -90) + [(0, 4.6)], [(3.0, 4.6), (6, 0)]]),
    "S": (6, [_luk(3, 7.5, 2.9, 2.5, 20, 270) + _luk(3, 2.5, 3, 2.5, 90, -160)]),
    "T": (6, [[(0, 10), (6, 10)], [(3, 10), (3, 0)]]),
    "U": (6, [[(0, 10), (0, 3)] + _luk(3, 3, 3, 3, 180, 360) + [(6, 10)]]),
    "V": (6, [[(0, 10), (3, 0), (6, 10)]]),
    "W": (8, [[(0, 10), (2, 0), (4, 7), (6, 0), (8, 10)]]),
    "X": (6, [[(0, 0), (6, 10)], [(0, 10), (6, 0)]]),
    "Y": (6, [[(0, 10), (3, 5), (6, 10)], [(3, 5), (3, 0)]]),
    "Z": (6, [[(0, 10), (6, 10), (0, 0), (6, 0)]]),
    "0": (6, [_luk(3, 5, 3, 5, 0, 360)]),
    "1": (3, [[(0.2, 7.8), (2.6, 10), (2.6, 0)]]),
    "2": (6, [_luk(3, 7, 3, 3, 160, -30) + [(0, 0), (6, 0)]]),
    "3": (6, [_luk(3, 7.6, 2.8, 2.4, 150, -90), _luk(3, 2.7, 3, 2.7, 90, -150)]),
    "4": (6, [[(4.5, 0), (4.5, 10), (0, 3), (6, 3)]]),
    "5": (6, [[(5.5, 10), (0.6, 10), (0.4, 5.6)] + _luk(3, 3.2, 3, 3.2, 135, -150)]),
    "6": (6, [_luk(3.2, 5, 3.2, 5, 55, 185), _luk(3, 3, 3, 3, 0, 360)]),
    "7": (6, [[(0, 10), (6, 10), (2, 0)]]),
    "8": (6, [_luk(3, 7.5, 2.6, 2.5, 0, 360), _luk(3, 2.7, 3, 2.7, 0, 360)]),
    "9": (6, [_luk(3, 7, 3, 3, 0, 360), _luk(2.8, 5, 3.2, 5, 5, -125)]),
    " ": (SPACJA - ODSTEP, []),
    "-": (3.5, [[(0, 5), (3.5, 5)]]),
    "+": (5, [[(0, 5), (5, 5)], [(2.5, 2.5), (2.5, 7.5)]]),
    "/": (4, [[(0, 0), (4, 10)]]),
    ".": (0, [_kropka(0, 0.2)]),
    ",": (0.6, [[(0.6, 0.6), (0, -1.4)]]),
    ":": (0, [_kropka(0, 0.2), _kropka(0, 6)]),
    "(": (2.5, [_luk(4, 5, 4, 6, 125, 235)]),
    ")": (2.5, [_luk(-1.5, 5, 4, 6, 55, -55)]),
    "%": (6, [[(0, 0), (6, 10)], _luk(1.2, 8.5, 1.2, 1.4, 0, 360), _luk(4.8, 1.5, 1.2, 1.4, 0, 360)]),
    "#": (6.5, [[(1.5, 0), (2.5, 10)], [(4, 0), (5, 10)], [(0, 3.3), (6, 3.3)], [(0.5, 6.7), (6.5, 6.7)]]),
    "=": (5, [[(0, 3.5), (5, 3.5)], [(0, 6.5), (5, 6.5)]]),
    "×": (4.5, [[(0, 2.7), (4.5, 7.3)], [(0, 7.3), (4.5, 2.7)]]),
    "°": (2.6, [_luk(1.3, 8.6, 1.3, 1.4, 0, 360)]),
    "Ø": (6, [_luk(3, 5, 3, 5, 0, 360), [(-0.3, 0.3), (6.3, 9.7)]]),
    '"': (1.8, [[(0, 10), (0, 7)], [(1.8, 10), (1.8, 7)]]),
    "'": (0, [[(0, 10), (0, 7)]]),
    "_": (6, [[(0, -1), (6, -1)]]),
    "!": (0, [[(0, 10), (0, 3)], _kropka(0, 0.2)]),
    "?": (5.6, [_luk(2.8, 7.3, 2.8, 2.7, 160, -60) + [(2.8, 3.2)], _kropka(2.8, 0.2)]),
    "*": (5, [[(2.5, 4), (2.5, 10)], [(0, 8.5), (5, 5.5)], [(0, 5.5), (5, 8.5)]]),
    "<": (5, [[(5, 9), (0, 5), (5, 1)]]),
    ">": (5, [[(0, 9), (5, 5), (0, 1)]]),
}


def _akcent(rodzaj, w):
    s = w / 2
    return {
        "ostry": [[(s - 0.6, 11.4), (s + 1.2, 13.3)]],
        "slaby": [[(s + 0.6, 11.4), (s - 1.2, 13.3)]],
        "daszek": [[(s - 1.5, 11.4), (s, 12.9), (s + 1.5, 11.4)]],
        "kropki": [_kropka(s - 1.4, 12.2), _kropka(s + 1.4, 12.2)],
        "kropka": [_kropka(s, 12.3)],
        "tylda": [[(s - 1.8, 11.6), (s - 0.8, 12.6), (s + 0.8, 11.6), (s + 1.8, 12.6)]],
        "ogonek": [[(w - 0.6, 0), (w - 1.6, -1.3), (w - 0.9, -2.3), (w + 0.2, -2.1)]],
        "cedilla": [[(s, 0), (s + 0.9, -1.0), (s, -1.8), (s - 0.9, -1.8)]],
    }[rodzaj]


ZNAKI = {"Ą": ("A", "ogonek"), "Ć": ("C", "ostry"), "Ę": ("E", "ogonek"), "Ń": ("N", "ostry"), "Ó": ("O", "ostry"),
         "Ś": ("S", "ostry"), "Ź": ("Z", "ostry"), "Ż": ("Z", "kropka"), "Ä": ("A", "kropki"), "Ö": ("O", "kropki"),
         "Ü": ("U", "kropki"), "Ë": ("E", "kropki"), "Ï": ("I", "kropki"), "É": ("E", "ostry"), "È": ("E", "slaby"),
         "Ê": ("E", "daszek"), "À": ("A", "slaby"), "Â": ("A", "daszek"), "Á": ("A", "ostry"), "Í": ("I", "ostry"),
         "Î": ("I", "daszek"), "Ô": ("O", "daszek"), "Ú": ("U", "ostry"), "Ù": ("U", "slaby"), "Û": ("U", "daszek"),
         "Ç": ("C", "cedilla"), "Ñ": ("N", "tylda")}


def _litera(z):
    if z in LITERY:
        return LITERY[z]
    if z == "Ł":
        w, l = LITERY["L"]
        return w, l + [[(-0.8, 3.2), (2.4, 6.5)]]
    if z in ZNAKI:
        b, a = ZNAKI[z]
        w, l = LITERY[b]
        return w, l + _akcent(a, w)
    return LITERY["?"]


def _znaki(tekst):
    """„x” między cyframi → „×” (M3x12 → M3×12); ⌀ → Ø (Barlow nie ma znaku średnicy)."""
    t = re.sub(r"(?<=\d)\s*[x*]\s*(?=\d)", "×", str(tekst or ""))
    return t.replace("⌀", "Ø")


def normalizuj(tekst):
    """Dla czcionki kreskowej: jak _znaki i wielkie litery (ß → SS, ø → Ø)."""
    return _znaki(tekst).replace("ø", "Ø").upper()


def _linia(tekst):
    """Łamane jednej linii w jednostkach: (łamane, szerokość, góra, dół)."""
    x, out, gora, dol = 0.0, [], 10.0, 0.0
    for i, z in enumerate(tekst):
        w, lam = _litera(z)
        for l in lam:
            out.append([(x + px, py) for px, py in l])
            for _, py in l:
                gora, dol = max(gora, py), min(dol, py)
        x += w + (ODSTEP + GRUBOSC if i < len(tekst) - 1 else 0)
    return out, x, gora, dol


def _kreski(lamane, grubosc):
    """Łamane → CrossSection kresek z zaokrąglonymi końcami."""
    r = grubosc / 2
    kola = {}
    def kolo(p):
        k = (round(p[0], 4), round(p[1], 4))
        if k not in kola:
            kola[k] = m3d.CrossSection.circle(r, 16).translate([p[0], p[1]])
        return kola[k]
    czesci = []
    for l in lamane:
        if len(l) == 1:
            czesci.append(kolo(l[0]))
        for a, b in zip(l, l[1:]):
            czesci.append(m3d.CrossSection.batch_hull([kolo(a), kolo(b)]))
    return m3d.CrossSection.batch_boolean(czesci, m3d.OpType.Add) if czesci else m3d.CrossSection()


# ---------- symbole (pole 10 × 10, środek 5, 5) ----------
def _kolo(r, cx=5.0, cy=5.0):
    return m3d.CrossSection.circle(r, 48).translate([cx, cy])


def _wielokat(r, n, obrot=0.0, cx=5.0, cy=5.0):
    return m3d.CrossSection([[(cx + r * math.cos(math.radians(obrot + 360 * i / n)), cy + r * math.sin(math.radians(obrot + 360 * i / n)))
                              for i in range(n)]])


def _prostokat(x0, y0, x1, y1):
    return m3d.CrossSection.square([x1 - x0, y1 - y0]).translate([x0, y0])


def _gwint(x0, x1, y0, y1, krok=1.0, gl=0.65):
    """Trzpień z zębami gwintu na górnej i dolnej krawędzi."""
    t = _prostokat(x0, y0, x1, y1)
    zeby = []
    x = x0 + 0.5
    while x + krok <= x1 + 0.01:
        zeby.append(m3d.CrossSection([[(x, y1 + 0.01), (x + krok / 2, y1 - gl), (x + krok, y1 + 0.01)]]))
        zeby.append(m3d.CrossSection([[(x, y0 - 0.01), (x + krok, y0 - 0.01), (x + krok / 2, y0 + gl)]]))
        x += krok
    return t - m3d.CrossSection.batch_boolean(zeby, m3d.OpType.Add) if zeby else t


def _gwiazda(r1, r2, n=6):
    pkt = []
    for i in range(2 * n):
        r = r1 if i % 2 == 0 else r2
        a = math.radians(90 + 180 * i / n)
        pkt.append((5 + r * math.cos(a), 5 + r * math.sin(a)))
    return m3d.CrossSection([pkt])


def _obr(cs, kat):
    """Obrót wokół środka pola (5, 5)."""
    return cs.translate([-5, -5]).rotate(kat).translate([5, 5])


def _elipsa(rx, ry, cx=5.0, cy=5.0):
    return m3d.CrossSection.circle(1, 48).scale([rx, ry]).translate([cx, cy])


def _zaokr(x0, y0, x1, y1, r):
    """Prostokąt z zaokrąglonymi narożnikami."""
    return _prostokat(x0 + r, y0 + r, x1 - r, y1 - r).offset(r, m3d.JoinType.Round)


def _pierscien(r1, r2, cx=5.0, cy=5.0):
    return _kolo(r1, cx, cy) - _kolo(r2, cx, cy)


def _wiel(pkt):
    """Wielokąt niezależnie od kierunku obiegu (kontur zgodny z ruchem wskazówek byłby pusty)."""
    pole = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pkt, pkt[1:] + pkt[:1]))
    return m3d.CrossSection([pkt if pole > 0 else pkt[::-1]])


def _suma(*cz):
    return m3d.CrossSection.batch_boolean(list(cz), m3d.OpType.Add)


def _symbol(nazwa):
    """Symbol w polu 10 × 10 (środek 5, 5; z boku – łeb po lewej). Większość mieści się w kole r 5 (zaokrąglony koniec
    etykiety); resztę przycina lico (etykiety.napis)."""
    if nazwa in IKONY:
        return _ikona(nazwa)
    S = _SYMBOLE_RYS.get(nazwa)
    return S() if S else None


def _leb_szesc_bok(x0, x1, y0, y1):
    """Łeb sześciokątny z boku: prostokąt z dwiema krawędziami ścian (szczeliny)."""
    w = (x1 - x0) / 3
    return _prostokat(x0, y0, x1, y1) - _prostokat(x0 + w - 0.15, y0 + 0.7, x0 + w + 0.15, y1 - 0.7) \
        - _prostokat(x0 + 2 * w - 0.15, y0 + 0.7, x0 + 2 * w + 0.15, y1 - 0.7)


_SYMBOLE_RYS = {
    # --- śruby, wkręty i gwoździe (z boku, łeb po lewej)
    "sruba": lambda: _zaokr(0, 1.6, 2.8, 8.4, 0.5) + _gwint(2.6, 10, 3.3, 6.7),
    "sruba_szesc": lambda: _leb_szesc_bok(0, 2.8, 1.2, 8.8) + _gwint(2.6, 10, 3.3, 6.7),
    "sruba_grzybek": lambda: (_elipsa(3.0, 4.0, 3.0, 5) - _prostokat(3.0, 0, 11, 10)) + _gwint(2.8, 10, 3.3, 6.7),
    "sruba_stozek": lambda: _wiel([(0, 0.8), (0.9, 0.8), (3.2, 3.3), (3.2, 6.7), (0.9, 9.2), (0, 9.2)]) + _gwint(3.0, 10, 3.3, 6.7),
    "wkret": lambda: _wiel([(0, 0.8), (0.9, 0.8), (3.2, 3.3), (3.2, 6.7), (0.9, 9.2), (0, 9.2)]) + _gwint(3.0, 8.1, 3.3, 6.7)
        + _wiel([(8.0, 3.3), (10, 5), (8.0, 6.7)]),
    "pret": lambda: _gwint(0.2, 9.8, 3.0, 7.0, krok=1.1, gl=0.75),
    "gwozdz": lambda: _prostokat(0, 1.8, 1.0, 8.2) + _prostokat(0.9, 4.3, 8.4, 5.7) + _wiel([(8.3, 4.3), (10, 5), (8.3, 5.7)]),
    # --- łby i napędy (z góry)
    "imbus": lambda: _kolo(5) - _wielokat(2.6, 6, 0),
    "krzyzak": lambda: _kolo(5) - (_prostokat(1.8, 4.25, 8.2, 5.75) + _prostokat(4.25, 1.8, 5.75, 8.2)),
    "pozidriv": lambda: _kolo(5) - (_prostokat(1.8, 4.3, 8.2, 5.7) + _prostokat(4.3, 1.8, 5.7, 8.2))
        - _obr(_prostokat(2.9, 4.8, 7.1, 5.2), 45) - _obr(_prostokat(2.9, 4.8, 7.1, 5.2), 135),
    "torx": lambda: _kolo(5) - _gwiazda(3.0, 1.9),
    "plaski": lambda: _kolo(5) - _prostokat(1.2, 4.3, 8.8, 5.7),
    "kwadrat": lambda: _kolo(5) - _prostokat(3.1, 3.1, 6.9, 6.9),
    "leb_szesc": lambda: _wielokat(5, 6, 30) - _pierscien(3.5, 2.9),
    # --- nakrętki i podkładki
    "nakretka": lambda: _wielokat(5, 6, 30) - _kolo(2.3),
    "nakretka_kolp": lambda: _leb_szesc_bok(0.6, 6.0, 1.0, 9.0) + (_elipsa(3.6, 3.8, 6.0, 5) - _prostokat(0, 0, 6.0, 10)),
    "nakretka_samok": lambda: _wielokat(5, 6, 30) - _kolo(2.0) - _pierscien(3.7, 3.1),
    "nakretka_skrz": lambda: _suma(_kolo(2.7, 5, 4.2), _obr(_elipsa(2.0, 3.0, 2.0, 6.2), 15), _obr(_elipsa(2.0, 3.0, 8.0, 6.2), -15))
        - _kolo(1.3, 5, 4.2),
    "nakretka_kw": lambda: _prostokat(1.2, 1.2, 8.8, 8.8) - _kolo(2.2),
    "podkladka": lambda: _kolo(5) - _kolo(2.4),
    "podkladka_sprez": lambda: _pierscien(5, 2.6) - _obr(_prostokat(4.55, 5.5, 5.45, 10.5), -35),
    "wkladka": lambda: _obr(_gwint(1.0, 9.0, 2.4, 7.6, krok=1.3, gl=0.8), 90) - _prostokat(4.0, 2.0, 6.0, 9.2),
    # --- kołki, nity i inne
    "kolek_rozp": lambda: _suma(_prostokat(0, 2.2, 1.0, 7.8), _prostokat(0.9, 3.2, 9.6, 6.8))
        - _suma(*[_wiel([(x, 6.81), (x + 1.3, 6.81), (x + 1.3, 5.9)]) for x in (2.0, 3.6, 5.2, 6.8, 8.3)],
                *[_wiel([(x, 3.19), (x + 1.3, 4.1), (x + 1.3, 3.19)]) for x in (2.0, 3.6, 5.2, 6.8, 8.3)])
        - _prostokat(4.5, 4.75, 9.7, 5.25),
    "kolek": lambda: _zaokr(0.4, 3.3, 9.6, 6.7, 0.9) - _suma(*[_prostokat(x - 0.15, 3.2, x + 0.15, 6.8) for x in (2.2, 3.7, 5.2, 6.7, 8.2)]),
    "nit": lambda: (_elipsa(2.0, 3.6, 2.0, 5) - _prostokat(2.0, 0, 11, 10)) + _prostokat(1.9, 3.5, 7.4, 6.5) + _prostokat(7.3, 4.4, 10, 5.6),
    "sprezyna": lambda: _kreski([[(0.6, 5), (1.6, 8.4), (2.9, 1.6), (4.2, 8.4), (5.5, 1.6), (6.8, 8.4), (8.1, 1.6), (9.4, 5)]], 1.0),
    "magnes": lambda: ((_kolo(3.8, 5, 5.9) - _kolo(1.7, 5, 5.9)) - _prostokat(0, 0, 10, 5.9)) + _prostokat(1.2, 3.3, 3.3, 5.95)
        + _prostokat(6.7, 3.3, 8.8, 5.95) + _prostokat(1.2, 1.7, 3.3, 2.9) + _prostokat(6.7, 1.7, 8.8, 2.9),
    "lozysko": lambda: _suma(_pierscien(5, 4.1), _pierscien(2.3, 1.4),
                              *[_kolo(0.75, 5 + 3.2 * math.cos(math.radians(45 * i)), 5 + 3.2 * math.sin(math.radians(45 * i))) for i in range(8)]),
    "opaska": lambda: (_prostokat(0.3, 2.6, 3.3, 7.4) - _prostokat(1.2, 4.2, 2.4, 5.8))
        + (_prostokat(3.2, 4.2, 10, 5.8) - _suma(*[_wiel([(x, 5.81), (x + 0.7, 5.81), (x + 0.7, 5.2)]) for x in (4.0, 5.2, 6.4, 7.6, 8.8)])),
    # --- elektronika
    "bateria": lambda: _zaokr(0.6, 2.6, 8.6, 7.4, 0.6) + _prostokat(8.5, 4.0, 9.6, 6.0)
        - (_prostokat(6.0, 4.75, 7.6, 5.25) + _prostokat(6.55, 4.2, 7.05, 5.8)) - _prostokat(1.9, 4.75, 3.5, 5.25),
    "wtyczka": lambda: _zaokr(0.4, 2.4, 5.6, 7.6, 1.0) + _prostokat(5.5, 3.2, 9.6, 4.3) + _prostokat(5.5, 5.7, 9.6, 6.8),
    "usb": lambda: _suma(_kreski([[(1.6, 5), (8.4, 5)], [(3.2, 5), (4.6, 7.4), (6.4, 7.4)], [(4.8, 5), (6.0, 2.6), (7.4, 2.6)]], 0.8),
                         _kolo(1.2, 1.2, 5), _wiel([(8.2, 3.8), (10, 5), (8.2, 6.2)]), _prostokat(6.2, 6.8, 7.4, 8.0), _kolo(0.7, 7.6, 2.6)),
    "piorun": lambda: _wiel([(6.6, 9.8), (2.2, 4.6), (4.9, 4.6), (3.4, 0.2), (7.9, 5.6), (5.2, 5.6)]),
    "zarowka": lambda: _suma(_kolo(3.3, 5, 6.3), _wiel([(3.0, 4.0), (7.0, 4.0), (6.2, 2.6), (3.8, 2.6)]))
        + (_prostokat(3.8, 0.5, 6.2, 2.7) - _prostokat(3.7, 1.25, 6.3, 1.55)),
    "chip": lambda: (_prostokat(2.2, 2.2, 7.8, 7.8) - _kolo(0.55, 3.3, 6.7))
        + _suma(*[_prostokat(x0, y - 0.35, x1, y + 0.35) for y in (2.9, 4.3, 5.7, 7.1) for x0, x1 in ((0.7, 2.3), (7.7, 9.3))]),
    "rezystor": lambda: _prostokat(0, 4.6, 10, 5.4) + (_zaokr(2.4, 3.2, 7.6, 6.8, 1.2)
        - _prostokat(4.0, 3.1, 4.4, 6.9) - _prostokat(5.6, 3.1, 6.0, 6.9)),
    # --- narzędzia
    "srubokret": lambda: _obr(_suma(_zaokr(0.0, 3.4, 4.2, 6.6, 1.0) - _prostokat(0.8, 4.85, 3.4, 5.15),
                                    _prostokat(4.1, 4.0, 4.8, 6.0), _prostokat(4.7, 4.55, 9.0, 5.45),
                                    _wiel([(8.9, 4.3), (10, 4.7), (10, 5.3), (8.9, 5.7)])), 40),
    "klucz": lambda: _obr(_suma(_kolo(2.2, 2.0, 5) - _prostokat(-1, 4.1, 2.4, 5.9), _zaokr(2.8, 4.2, 8.0, 5.8, 0.4),
                                _kolo(1.8, 8.3, 5) - _wielokat(0.95, 6, 0, 8.3, 5)), 40),
    "mlotek": lambda: _obr(_suma(_zaokr(1.0, 6.6, 9.0, 9.4, 0.4), _zaokr(4.2, 0.4, 5.8, 6.8, 0.5)), -25),
    "nozyczki": lambda: _suma(_pierscien(1.7, 1.0, 2.2, 2.8), _pierscien(1.7, 1.0, 2.2, 7.2),
                              _kreski([[(3.3, 3.7), (9.6, 6.6)], [(3.3, 6.3), (9.6, 3.4)]], 1.0)) - _kolo(0.35, 5.7, 5),
    "olowek": lambda: _obr(_suma(_prostokat(0, 3.6, 1.2, 6.4), _prostokat(1.5, 3.6, 7.0, 6.4), _wiel([(7.0, 3.6), (9.4, 5), (7.0, 6.4)]))
                           - _prostokat(1.5, 4.85, 7.0, 5.15) - _prostokat(8.5, 3.0, 8.75, 7.0), 30),
    "linijka": lambda: _prostokat(0, 3.0, 10, 7.0) - _suma(*[_prostokat(0.9 + i * 0.92 - 0.15, 2.9, 0.9 + i * 0.92 + 0.15, 3.0 + (1.7 if i % 5 == 0 else 1.0)) for i in range(10)]),
    "tasma": lambda: _pierscien(4.0, 2.2, 4.4, 5.6) + (_prostokat(4.4, 1.6, 9.8, 2.6) - _wiel([(9.81, 1.59), (9.81, 2.61), (9.3, 2.1)])),
    # --- druk 3D i inne
    "szpula": lambda: _kolo(5) - _kolo(1.1) - _suma(*[_kolo(0.9, 5 + 3.0 * math.cos(math.radians(72 * i + 90)), 5 + 3.0 * math.sin(math.radians(72 * i + 90))) for i in range(5)]),
    "dysza": lambda: _leb_szesc_bok(1.8, 8.2, 5.6, 9.4) + _wiel([(3.0, 5.7), (7.0, 5.7), (5.7, 2.0), (4.3, 2.0)]) + _prostokat(4.4, 0.6, 5.6, 2.1),
    "ostrzezenie": lambda: _wiel([(5, 9.4), (0.4, 1.0), (9.6, 1.0)]).offset(0.3, m3d.JoinType.Round)
        - _prostokat(4.45, 4.0, 5.55, 7.5) - _kolo(0.62, 5, 2.6),
}

# grupy jak w zakładce (etykiety.js – LAB_SYMBOL_GROUPS); klucze w nazwach plików – nie zmieniać istniejących
GRUPY_SYMBOLI = [
    ("sruby", ["sruba", "sruba_szesc", "sruba_grzybek", "sruba_stozek", "wkret", "pret", "gwozdz"]),
    ("napedy", ["imbus", "krzyzak", "pozidriv", "torx", "plaski", "kwadrat", "leb_szesc"]),
    ("nakretki", ["nakretka", "nakretka_kolp", "nakretka_samok", "nakretka_skrz", "nakretka_kw", "podkladka", "podkladka_sprez", "wkladka"]),
    ("kolki", ["kolek_rozp", "kolek", "nit", "sprezyna", "magnes", "lozysko", "opaska"]),
    ("elektronika", ["bateria", "wtyczka", "usb", "piorun", "zarowka", "chip", "rezystor"]),
    ("narzedzia", ["srubokret", "klucz", "mlotek", "nozyczki", "olowek", "linijka", "tasma"]),
    ("inne", ["szpula", "dysza", "ostrzezenie"]),
]

# ikony Material Icons (2026-11-03, prośba użytkownika: „200–300 symboli, nie tylko mechanicznych”; pobranie – zgoda
# użytkownika): czcionki/MaterialIcons-Regular.ttf (Google, Apache 2.0 – czcionki/MaterialIcons-LICENSE.txt), wybór 325 ikon
# w grupach – czcionki/ikony.json; klucz „mi_<nazwa>”. Glif leży w polu 512 × 512 jednostek – skalowany do 10 × 10.
# Bez fontTools ikon nie ma (_symbol → None). Elektronika z własnych symboli trafia na początek grupy ikon elektroniki.
IKONY_CZCIONKA = Path(__file__).resolve().parent / "czcionki" / "MaterialIcons-Regular.ttf"
try:
    import json as _json
    _IK = _json.loads((Path(__file__).resolve().parent / "czcionki" / "ikony.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    _IK = {"grupy": [], "cp": {}}
IKONY = {"mi_" + n: int(c, 16) for n, c in _IK["cp"].items()}
_wlasne = dict(GRUPY_SYMBOLI)
for gid, _, lista in _IK["grupy"]:
    klucze = ["mi_" + n for n in lista]
    if gid == "elektronika_ikony":
        klucze = _wlasne.pop("elektronika") + klucze
    GRUPY_SYMBOLI.append((gid, klucze))
GRUPY_SYMBOLI = [(g, l) for g, l in GRUPY_SYMBOLI if g != "elektronika" or "elektronika" in _wlasne]
SYMBOLE = [s for _, g in GRUPY_SYMBOLI for s in g]


def _ikona(klucz):
    """Ikona Material Icons jako CrossSection w polu 10 × 10 (None bez fontTools albo pliku czcionki)."""
    if _CZ.get("ikony") is None:  # _CZ – w części o czcionce niżej
        _CZ["ikony"] = (_wczytaj_czcionke(IKONY_CZCIONKA) if IKONY_CZCIONKA.exists() else None) or False
    c = _CZ["ikony"]
    if not c or IKONY[klucz] not in c["cmap"]:
        return None
    kont, _ = _kontury(c, chr(IKONY[klucz]))
    if not kont:
        return None
    return m3d.CrossSection([[(10 * x, 10 * y) for x, y in k] for k in kont], m3d.FillRule.NonZero)


# ---------- czcionka (fontTools) ----------
CZCIONKA = Path(__file__).resolve().parent / "czcionki" / "BarlowSemiCondensed-SemiBold.ttf"
# zapas dla znaków spoza Barlow (chiński) – czcionki systemowe, pierwsza istniejąca
SYSTEMOWE = ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf", "/System/Library/Fonts/PingFang.ttc",
             "/System/Library/Fonts/STHeiti Medium.ttc", "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"]
_CZ = {"glowna": None, "zapas": None}
KROKI_LUKU = 6


def _wczytaj_czcionke(sciezka):
    try:
        from fontTools.ttLib import TTFont
        f = TTFont(str(sciezka), fontNumber=0, lazy=True)
        return {"cmap": f.getBestCmap(), "gs": f.getGlyphSet(), "em": f["head"].unitsPerEm,
                "cap": (getattr(f["OS/2"], "sCapHeight", 0) or 0.7 * f["head"].unitsPerEm) / f["head"].unitsPerEm}
    except Exception:  # brak fontTools albo uszkodzony plik
        return None


def czcionka():
    """Czcionka dołączona do programu (albo None – wtedy czcionka kreskowa)."""
    if _CZ["glowna"] is None:
        _CZ["glowna"] = (_wczytaj_czcionke(CZCIONKA) if CZCIONKA.exists() else None) or False
    return _CZ["glowna"] or None


def _zapas():
    if _CZ["zapas"] is None:
        _CZ["zapas"] = next((c for c in (_wczytaj_czcionke(s) for s in SYSTEMOWE if Path(s).exists()) if c), False)
    return _CZ["zapas"] or None


def _kontury(c, znak):
    """Kontury litery (jednostki em) i jej szerokość."""
    from fontTools.pens.basePen import BasePen

    class Pioro(BasePen):
        def __init__(self, gs):
            super().__init__(gs)
            self.k = []
        def _moveTo(self, p):
            self.k.append([p])
        def _lineTo(self, p):
            self.k[-1].append(p)
        def _curveToOne(self, p1, p2, p3):
            (x0, y0) = self.k[-1][-1]
            for i in range(1, KROKI_LUKU + 1):
                s = i / KROKI_LUKU; u = 1 - s
                self.k[-1].append((u ** 3 * x0 + 3 * u * u * s * p1[0] + 3 * u * s * s * p2[0] + s ** 3 * p3[0],
                                   u ** 3 * y0 + 3 * u * u * s * p1[1] + 3 * u * s * s * p2[1] + s ** 3 * p3[1]))
        def _qCurveToOne(self, p1, p2):
            (x0, y0) = self.k[-1][-1]
            for i in range(1, KROKI_LUKU + 1):
                s = i / KROKI_LUKU; u = 1 - s
                self.k[-1].append((u * u * x0 + 2 * u * s * p1[0] + s * s * p2[0], u * u * y0 + 2 * u * s * p1[1] + s * s * p2[1]))
        def _closePath(self):
            pass
        def _endPath(self):
            pass

    g = c["gs"][c["cmap"][ord(znak)]]
    pen = Pioro(c["gs"])
    g.draw(pen)
    e = c["em"]
    return [[(x / e, y / e) for x, y in k] for k in pen.k if len(k) >= 3], g.width / e


def _blok_czcionki(linie, c):
    """Linie tekstu z czcionki: (CrossSection w em, wysokość wielkiej litery w em)."""
    zapas = None
    wiersze, odstep = [], 1.3 * c["cap"]
    for l in linie:
        x, kont = 0.0, []
        for z in l:
            cz = c if ord(z) in c["cmap"] else None
            if cz is None:
                zapas = zapas or _zapas()
                cz = zapas if zapas and ord(z) in zapas["cmap"] else None
            if cz is None:
                cz, z = c, "?"
            k, w = _kontury(cz, z)
            kont += [[(x + px, py) for px, py in kk] for kk in k]
            x += w
        wiersze.append((kont, x))
    szer = max(w for _, w in wiersze)
    wszystkie = []
    for i, (kont, w) in enumerate(wiersze):
        dy, dx = (len(wiersze) - 1 - i) * odstep, (szer - w) / 2
        wszystkie += [[(px + dx, py + dy) for px, py in k] for k in kont]
    return (m3d.CrossSection(wszystkie, m3d.FillRule.NonZero) if wszystkie else m3d.CrossSection()), c["cap"]


def _blok_kreskowy(linie):
    """Linie tekstu czcionką kreskową: (CrossSection w jednostkach, wysokość wielkiej litery = 10)."""
    dane = [_linia(normalizuj(l)) for l in linie]
    szer_j = max(d[1] for d in dane)
    kreski = []
    for i, (lam, w, _, _) in enumerate(dane):
        dy, dx = (len(dane) - 1 - i) * 14.0, (szer_j - w) / 2  # wyśrodkowane linie
        kreski += [[(px + dx, py + dy) for px, py in l] for l in lam]
    return _kreski(kreski, GRUBOSC), 10.0


def uklad(tekst, symbol, szer, wys, strona="lewo", maks_litera=9.0, odstep=1.5, maks_symbol=None):
    """Napis (do 3 linii, podział „\\n” albo „|”) i symbol w polu szer × wys mm (początek w lewym dolnym rogu, czytanie
    w prawo). Symbol – w kwadracie wys × wys przy krawędzi `strona` (lewo/prawo; etykiety – przy zaokrąglonym końcu),
    wyśrodkowany w nim po faktycznym obrysie; „srodek” – symbol z napisem jako jedna grupa na środku pola (sam symbol
    też na środku; pojemniki – tu symbol z napisem ma 1,4 × wysokość wielkich liter, żeby nie był dwa razy wyższy od
    napisu i nie wchodził pod rant: zgłoszenie użytkownika 2026-11-03 „obcina górę symbolu”). `maks_symbol` – największy
    bok kwadratu symbolu w mm. Zwraca (CrossSection, wysokość wielkich liter w mm)."""
    if strona == "srodek" and symbol in SYMBOLE and str(tekst or "").strip() and not getattr(uklad, "_druga", False):
        uklad._druga = True
        try:  # 1. przebieg – wysokość liter przy symbolu wielkości 1,4 × największej litery; 2. – symbol dopasowany do liter
            _, lit = uklad(tekst, symbol, szer, wys, strona, maks_litera, odstep, min(maks_symbol or 1e9, maks_litera * 1.4))
            if lit > 0:
                return uklad(tekst, symbol, szer, wys, strona, maks_litera, odstep, min(maks_symbol or 1e9, lit * 1.4))
        finally:
            uklad._druga = False
    linie = [l.strip() for l in _znaki(tekst).replace("|", "\n").split("\n") if l.strip()][:3]
    czesci, litera = [], 0.0
    x0, x1 = 0.0, szer
    sym = _symbol(symbol) if symbol in SYMBOLE else None
    sw = 0.0  # szerokość symbolu po wyśrodkowaniu (grupa „srodek”)
    if sym is not None and not sym.is_empty():
        s = min(wys, szer * 0.4, maks_symbol or 1e9)
        k = s / 10
        sym = sym.scale([k, k])
        bx0, by0, bx1, by1 = sym.bounds()
        sw = bx1 - bx0
        # w kwadracie s × s: środek obrysu na środku kwadratu (ikony i symbole nie zawsze wypełniają pole 10 × 10)
        sym = sym.translate([(s - sw) / 2 - bx0, (wys - (by1 - by0)) / 2 - by0])
        if strona == "srodek":
            sym = sym.translate([-(s - sw) / 2, 0])  # od lewego brzegu grupy; całość przesuwana niżej
            x0 = sw + odstep
        elif strona == "lewo":
            x0 = s + odstep
        else:
            sym = sym.translate([szer - s, 0])
            x1 = szer - s - odstep
        czesci.append(sym)
    else:
        sym = None
    if linie and x1 - x0 > 2:
        c = czcionka()
        cs, cap = _blok_czcionki(linie, c) if c else _blok_kreskowy(linie)
        if not cs.is_empty():
            bx0, by0, bx1, by1 = cs.bounds()
            k = min((x1 - x0) / (bx1 - bx0), wys / (by1 - by0), maks_litera / cap)
            litera = cap * k
            cs = cs.translate([-bx0, -by0]).scale([k, k])
            cw, ch = (bx1 - bx0) * k, (by1 - by0) * k
            if strona == "srodek":  # napis tuż za symbolem, grupa na środku pola
                czesci.append(cs.translate([x0 if sym is not None else 0, (wys - ch) / 2]))
            else:
                czesci.append(cs.translate([x0 + (x1 - x0 - cw) / 2, (wys - ch) / 2]))
    if not czesci:
        return m3d.CrossSection(), 0.0
    wynik = m3d.CrossSection.batch_boolean(czesci, m3d.OpType.Add)
    if strona == "srodek":
        bx0, _, bx1, _ = wynik.bounds()
        wynik = wynik.translate([(szer - (bx1 - bx0)) / 2 - bx0, 0])
    return wynik, round(litera, 2)
