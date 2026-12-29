"""Naprawa siatek STL samym numpy – zamiennik usługi Windows Printing3D (macOS, Linux; działa też w Windows).
Używa jej tools/napraw_stl.py (--metoda numpy).

Wady plików VAULT (USSA): pary ścian zdublowanych w przeciwnej orientacji (ścianki zerowej grubości), płaskie trójkąty
zerowej wysokości (warstwami), szczeliny ze złączami typu T, nieliczne prawdziwe dziury i odwrócone powłoki.
Kroki: czyszczenie → zszywanie szczelin → zamykanie dziur → usunięcie płatów-nakładek → rozdzielenie krawędzi
nierozmaitościowych → orientacja.
Wejście/wyjście: wierzchołki float64 (n, 3), trójkąty int64 (m, 3) z indeksami.
"""
import numpy as np

TOL = 1e-3  # mm – pliki USSA leżą do 7,5 m od początku układu, float32 ma tam krok ok. 0,0005 mm


# ---------- narzędzia ----------
def skladowe(n, u, v):
    """Etykiety składowych spójności grafu (n węzłów, krawędzie u–v): podczepianie korzeni + skracanie ścieżek."""
    lab = np.arange(n)
    if not len(u):
        return lab
    while True:
        lu, lv = lab[u], lab[v]
        m = np.minimum(lu, lv)
        nowy = lab.copy()
        np.minimum.at(nowy, lu, m)
        np.minimum.at(nowy, lv, m)
        while True:
            nn = nowy[nowy]
            if np.array_equal(nn, nowy):
                break
            nowy = nn
        if np.array_equal(nowy, lab):
            return lab
        lab = nowy


def polkrawedzie(f):
    """Półkrawędzie h = 3·ściana + róg: a → b. Klucz nieskierowany i liczba ścian przy każdej krawędzi."""
    a = f.ravel()
    b = f[:, [1, 2, 0]].ravel()
    n = int(f.max()) + 1 if len(f) else 1
    k = np.minimum(a, b) * n + np.maximum(a, b)
    _, inv, ile = np.unique(k, return_inverse=True, return_counts=True)
    return a, b, inv.ravel(), ile


def bledy(f):
    """(otwarte, nierozmaitościowe) krawędzie liczone po indeksach."""
    if not len(f):
        return 0, 0
    _, _, _, ile = polkrawedzie(f)
    return int((ile == 1).sum()), int((ile > 2).sum())


def usun_nieuzywane(w, f):
    uz, inv = np.unique(f.ravel(), return_inverse=True)
    return w[uz], inv.reshape(-1, 3)


# ---------- 1. czyszczenie ----------
def czysc(w, f):
    """Trójkąty zdegenerowane po indeksach precz; ściany zdublowane: pary przeciwnej orientacji się znoszą,
    z pozostałych w jednej orientacji zostaje jedna."""
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    _, inv, cnt = np.unique(np.sort(f, axis=1), axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    r = np.argmin(f, axis=1)
    i = np.arange(len(f))
    znak = np.where(f[i, (r + 1) % 3] < f[i, (r + 2) % 3], 1, -1)
    suma = np.bincount(inv, znak)
    wiele = cnt[inv] > 1
    kandydat = wiele & (np.sign(suma[inv]) == znak)
    zostaw = ~wiele
    ki = np.nonzero(kandydat)[0]
    _, pierwszy = np.unique(inv[ki], return_index=True)
    zostaw[ki[pierwszy]] = True
    return f[zostaw], int(len(f) - zostaw.sum())


def plaskie(w, f, tol=TOL):
    """Maska trójkątów o wysokości < tol (płaskie, zerowej grubości)."""
    v = w[f]
    e = np.stack([v[:, 1] - v[:, 0], v[:, 2] - v[:, 1], v[:, 0] - v[:, 2]], 1)
    dl = np.linalg.norm(e, axis=2).max(1)
    pole2 = np.linalg.norm(np.cross(e[:, 0], -e[:, 2]), axis=1)
    return pole2 < tol * np.maximum(dl, tol)


def przy_wadach(f):
    """Maska ścian, które mają krawędź otwartą albo nierozmaitościową."""
    _, _, inv, ile = polkrawedzie(f)
    return (ile[inv] != 2).reshape(-1, 3).any(1)


def spaw_brzeg(w, f, tol=TOL):
    """Wierzchołki krawędzi otwartych i nierozmaitościowych bliższe niż tol łączone (szczeliny „igłowe”, których
    końce prawie się pokrywają). Reszta siatki bez zmian."""
    a, b, inv, ile = polkrawedzie(f)
    zle = ile[inv] != 2
    bv = np.unique(np.r_[a[zle], b[zle]])
    if len(bv) < 2:
        return f, 0
    mapa = np.arange(len(w))
    for przes in (0.0, 0.5):  # dwie siatki przesunięte o pół oczka – pary na granicy komórek
        q = np.floor(w[bv] / tol + przes).astype(np.int64)
        _, pierwszy, grupa = np.unique(q, axis=0, return_index=True, return_inverse=True)
        cel = bv[pierwszy][grupa.ravel()]
        mapa[bv] = mapa[cel]
    mapa = mapa[mapa]
    n = int((mapa[bv] != bv).sum())
    return mapa[f], n


def usun_plaskie(w, f, tol=TOL):
    """Płaskie trójkąty przy wadach precz – zostawiają szczeliny, które zszywa zszyj(). Tylko przy wadach: gdzie
    indziej drobne płaskie wachlarze (łuki) są poprawną częścią siatki."""
    m = plaskie(w, f, tol) & przy_wadach(f)
    return f[~m], int(m.sum())




# ---------- 2. zszywanie szczelin (złącza typu T) ----------
def zszyj(w, f, tol=TOL, przebiegi=60):
    """Krawędź brzegowa p→q, na której (≤ tol od odcinka, wewnątrz) leży inny wierzchołek brzegu v: ściana (p, q, r)
    dzielona na (p, v, r) i (v, q, r). Po podziale p→v i v→q łączą się z krawędziami drugiej strony szczeliny."""
    razem = 0
    for _ in range(przebiegi):
        a, b, inv, ile = polkrawedzie(f)
        br = np.nonzero(ile[inv] == 1)[0]
        if not len(br):
            break
        pv = np.unique(np.r_[a[br], b[br]])
        # druga strona szczeliny musi biec w przeciwnym kierunku: z v wychodzi krawędź brzegu v → y
        wyjscie = dict(zip(a[br].tolist(), b[br].tolist()))
        # składowe brzegu – kandydatów szukamy tylko w tej samej pętli
        idx = {x: i for i, x in enumerate(pv.tolist())}
        lu = np.array([idx[x] for x in a[br].tolist()])
        lv = np.array([idx[x] for x in b[br].tolist()])
        lab = skladowe(len(pv), lu, lv)
        podzial = {}
        for c in np.unique(lab):
            wierz = pv[lab == c]
            kr = br[lab[lu] == c]
            if len(wierz) > 3000:
                continue  # bardzo długi brzeg – zostawiamy zamknięciu dziur
            P, Q, X = w[a[kr]][:, None], w[b[kr]][:, None], w[wierz][None]
            d = Q - P
            dd = np.maximum((d * d).sum(2), 1e-30)
            t = ((X - P) * d).sum(2) / dd
            odl = np.linalg.norm(P + t[..., None] * d - X, axis=2)
            ok = (t > 1e-6) & (t < 1 - 1e-6) & (odl < tol)
            ok &= (wierz[None] != a[kr][:, None]) & (wierz[None] != b[kr][:, None])
            for i in np.nonzero(ok.any(1))[0]:
                j = np.nonzero(ok[i])[0]
                # tylko v, z którego brzeg biegnie w stronę p (przeciwnie do p → q) – inaczej to druga strona ścianki
                p0, dq = w[a[kr[i]]], w[b[kr[i]]] - w[a[kr[i]]]
                j = [x for x in j if int(wierz[x]) in wyjscie
                     and (w[wyjscie[int(wierz[x])]] - w[wierz[x]]) @ dq < 0]
                if not j:
                    continue
                j = min(j, key=lambda x: t[i, x])  # najbliższy p – kolejne podziały w następnych przebiegach
                h = kr[i]
                if h // 3 not in podzial:
                    podzial[h // 3] = (h % 3, int(wierz[j]))
        if not podzial:
            break
        ts = np.array(list(podzial))
        rog = np.array([podzial[t][0] for t in ts])
        vv = np.array([podzial[t][1] for t in ts])
        p, q, r = f[ts, rog], f[ts, (rog + 1) % 3], f[ts, (rog + 2) % 3]
        f = f.copy()
        f[ts] = np.stack([p, vv, r], 1)
        f = np.vstack([f, np.stack([vv, q, r], 1)])
        razem += len(ts)
    return f, razem


# ---------- 3. zamykanie dziur ----------
def petle_brzegu(f):
    """Pętle krawędzi brzegowych w kierunku dziury (odwrotnym do ścian)."""
    a, b, inv, ile = polkrawedzie(f)
    br = np.nonzero(ile[inv] == 1)[0]
    wyjscia = {}
    for h in br.tolist():
        wyjscia.setdefault(int(b[h]), []).append(int(a[h]))  # dziura: b → a
    petle = []
    while wyjscia:
        s = next(iter(wyjscia))
        petla, x = [s], s
        while True:
            lista = wyjscia.get(x)
            if not lista:
                break
            y = lista.pop()
            if not lista:
                del wyjscia[x]
            if y == s:
                break
            petla.append(y)
            x = y
        if len(petla) >= 3:
            petle.append(petla)
    return petle


def zamknij_dziury(w, f, maks=5000):
    """Każda pętla brzegu triangulowana „najkrótszą przekątną” (ucho z najkrótszą nową krawędzią)."""
    nowe = []
    zamkniete = 0
    for petla in petle_brzegu(f):
        if len(petla) > maks:
            continue
        p = list(petla)
        while len(p) > 3:
            P = w[p]
            dl = np.linalg.norm(np.roll(P, 1, 0) - np.roll(P, -1, 0), axis=1)
            i = int(np.argmin(dl))
            nowe.append([p[i - 1], p[i], p[(i + 1) % len(p)]])
            del p[i]
        nowe.append(p)
        zamkniete += 1
    if nowe:
        f = np.vstack([f, np.array(nowe, np.int64)])
    return f, zamkniete


# ---------- 4. krawędzie nierozmaitościowe ----------
def polaczenia(w, f, wymuszone=None):
    """Pary sąsiednich ścian (t1, t2, u, v). Krawędź z 2 ścianami – zwykłe sąsiedztwo; z 3+ ścianami – ściany
    posortowane kątem wokół krawędzi i łączone w pary kolejnych o przeciwnych kierunkach (między nimi jest bryła),
    chyba że `wymuszone` ({(u, v): [(t1, t2), …]}) podaje pary dla tej krawędzi."""
    a, b, inv, ile = polkrawedzie(f)
    order = np.argsort(inv, kind="stable")
    ks = inv[order]
    gr = np.r_[0, np.nonzero(ks[1:] != ks[:-1])[0] + 1, len(ks)]
    il = np.diff(gr)
    e1 = order[gr[:-1][il == 2]]
    e2 = order[gr[:-1][il == 2] + 1]
    wynik = [np.stack([e1 // 3, e2 // 3, np.minimum(a[e1], b[e1]), np.maximum(a[e1], b[e1])], 1)]
    for s, c in zip(gr[:-1][il > 2].tolist(), il[il > 2].tolist()):
        es = order[s:s + c]
        u, v = int(min(a[es[0]], b[es[0]])), int(max(a[es[0]], b[es[0]]))
        if wymuszone and (u, v) in wymuszone:
            wynik.append(np.array([[t1, t2, u, v] for t1, t2 in wymuszone[(u, v)]]))
            continue
        d = w[v] - w[u]
        d = d / (np.linalg.norm(d) or 1.0)
        tr = f[es // 3]
        trzeci = tr[(tr != u) & (tr != v)]
        if len(trzeci) != c:
            continue
        x = w[trzeci] - w[u]
        x = x - np.outer(x @ d, d)
        e0 = x[0] / (np.linalg.norm(x[0]) or 1.0)
        kat = np.arctan2(x @ np.cross(d, e0), x @ e0)
        o = np.argsort(kat)
        es = es[o]
        kier = a[es] == u
        for przes in (0, 1):
            pary = [((i + przes) % c, (i + 1 + przes) % c) for i in range(0, c - 1, 2)]
            if all(kier[p] != kier[q] for p, q in pary):
                break
        else:
            pary = []
        if pary:
            wynik.append(np.array([[es[p] // 3, es[q] // 3, u, v] for p, q in pary]))
    return np.concatenate(wynik)


def pary_wachlarzy(f, maks=200):
    """Pary ścian przy krawędziach 3+ wg wachlarzy wokół ich końców: dwie ściany przy krawędzi u–v, które łączy wachlarz
    wokół u (przez zwykłe krawędzie, bez u–v), należą do jednej powierzchni i tworzą parę. Dla krawędzi, na których
    kąt nie rozstrzyga – ściany współpłaszczyznowe (L5 Module 1F: dwie powierzchnie stykające się jedną krawędzią;
    parowanie po kącie łączy ściany z tej samej strony i wierzchołek się nie rozdziela). Tylko gdy wachlarze wokół
    u i v dają te same pary. Zwraca {(u, v): [(t1, t2), …]}."""
    a, b, inv, ile = polkrawedzie(f)
    zle = np.nonzero(ile > 2)[0]
    if not len(zle) or len(zle) > maks:
        return {}
    hz = np.nonzero(ile[inv] > 2)[0]
    sc = np.nonzero(np.isin(f, np.unique(np.r_[a[hz], b[hz]])).any(1))[0]

    def pary_wokol(x, k, h):
        tx = sc[(f[sc] == x).any(1)]
        hx = (tx[:, None] * 3 + np.arange(3)).ravel()
        hx = hx[((a[hx] == x) | (b[hx] == x)) & (inv[hx] != k) & (ile[inv[hx]] == 2)]
        o = np.argsort(inv[hx], kind="stable")
        hx = hx[o]
        p = np.nonzero(inv[hx][1:] == inv[hx][:-1])[0]
        idx = {int(t): i for i, t in enumerate(tx)}
        lab = skladowe(len(tx), np.array([idx[int(t)] for t in hx[p] // 3], int),
                       np.array([idx[int(t)] for t in hx[p + 1] // 3], int))
        grupy = {}
        for hh in h.tolist():
            grupy.setdefault(int(lab[idx[hh // 3]]), []).append(hh)
        pary = []
        for g in grupy.values():
            if len(g) != 2 or a[g[0]] == a[g[1]]:
                return None
            pary.append(tuple(sorted((g[0] // 3, g[1] // 3))))
        return sorted(pary)

    wynik = {}
    for k in zle.tolist():
        h = hz[inv[hz] == k]
        u, v = int(min(a[h[0]], b[h[0]])), int(max(a[h[0]], b[h[0]]))
        pu = pary_wokol(u, k, h)
        if pu and pu == pary_wokol(v, k, h):
            wynik[(u, v)] = pu
    return wynik


def rozdziel(w, f, wymuszone=None):
    """Wierzchołek, wokół którego ściany tworzą kilka rozłącznych wachlarzy (wg połączeń przez jego krawędzie),
    dostaje osobną kopię dla każdego wachlarza. Rozdziela krawędzie i wierzchołki nierozmaitościowe."""
    pol = polaczenia(w, f, wymuszone)
    nf = len(f)
    vv = np.concatenate([pol[:, 2], pol[:, 3]])
    t1 = np.concatenate([pol[:, 0], pol[:, 0]])
    t2 = np.concatenate([pol[:, 1], pol[:, 1]])
    g1 = t1 * 3 + np.argmax(f[t1] == vv[:, None], axis=1)
    g2 = t2 * 3 + np.argmax(f[t2] == vv[:, None], axis=1)
    lab = skladowe(nf * 3, g1, g2)
    wier = f.ravel()
    para = np.unique(np.stack([wier, lab], 1), axis=0)
    ile = np.bincount(para[:, 0], minlength=len(w))
    zle = np.nonzero(ile > 1)[0]
    if not len(zle):
        return w, f, 0
    # każda para (wierzchołek, wachlarz) poza pierwszą dostaje nowy wierzchołek
    pierwsza = np.r_[True, para[1:, 0] != para[:-1, 0]]
    dod = para[~pierwsza]
    nowe_id = len(w) + np.arange(len(dod))
    klucz = wier * (nf * 3) + lab
    kd = dod[:, 0] * (nf * 3) + dod[:, 1]
    poz = np.searchsorted(kd, klucz)
    poz[poz >= len(kd)] = 0
    traf = kd[poz] == klucz
    nowa = wier.copy()
    nowa[traf] = nowe_id[poz[traf]]
    return np.vstack([w, w[dod[:, 0]]]), nowa.reshape(-1, 3), len(zle)


def usun_platy(f, maks=2000):
    """Płaty-nakładki precz: składowa ścian (łączonych krawędziami z 2 ścianami), której brzeg to tylko krawędzie
    otwarte i nierozmaitościowe – leży na innej powierzchni albo z niej sterczy (Rounded Edge Piece: łatka na płaskim
    dnie; skrzynka M5 4F: „płetwa” prostopadła do ściany; M4 2F: druga warstwa paska). rozdziel() ich nie rozplącze,
    bo ściany wokół krawędzi są współpłaszczyznowe. Usuwane tylko płaty do maks ścian, których usunięcie zmniejsza
    liczbę złych krawędzi."""
    nf = len(f)
    a, b, inv, ile = polkrawedzie(f)
    order = np.argsort(inv, kind="stable")
    ks = inv[order]
    para = np.nonzero((ks[1:] == ks[:-1]) & (ile[ks[1:]] == 2))[0]
    comp = skladowe(nf, order[para] // 3, order[para + 1] // 3)
    _, comp = np.unique(comp, return_inverse=True)
    comp = comp.ravel()
    cm = np.repeat(comp, 3)
    ie = ile[inv]
    kand = (np.bincount(cm, ie == 1) > 0) & (np.bincount(cm, ie > 2) > 0) & (np.bincount(comp) <= maks)
    h = np.nonzero(kand[cm] & (ie != 2))[0]
    if not len(h):
        return f, 0
    # bilans na krawędziach styku: krawędź z c ścianami, z których k należy do płatu – przed zła, gdy c ≠ 2,
    # po usunięciu – gdy c − k ∉ {0, 2}
    pary, k = np.unique(np.stack([cm[h], inv[h]], 1), axis=0, return_counts=True)
    pc, c = pary[:, 0], ile[pary[:, 1]]
    zmiana = np.bincount(pc, ((c - k != 0) & (c - k != 2)).astype(int) - (c != 2), minlength=len(kand))
    precz = kand & (zmiana < 0)
    if not precz.any():
        return f, 0
    nowe = f[~precz[comp]]
    if sum(bledy(nowe)) >= sum(bledy(f)):  # płaty dzielące krawędź mogą się znosić – wtedy bez zmian
        return f, 0
    return nowe, int(precz[comp].sum())


# ---------- 5. orientacja ----------
def orientuj(w, f, bez_plaskich=False):
    """Spójna orientacja w każdej powłoce (graf podwojony: (ściana, odwrócona?) – składowe wyznaczają odwrócenia),
    potem powłoka o ujemnej objętości odwracana w całości, chyba że leży wewnątrz innej (wnęka).
    bez_plaskich: płaskie trójkąty nie przenoszą orientacji (ich kierunek bywa przypadkowy – skręcone szczeliny)."""
    nf = len(f)
    a, b, inv, ile = polkrawedzie(f)
    order = np.argsort(inv, kind="stable")
    ks = inv[order]
    para = np.nonzero((ks[1:] == ks[:-1]) & (ile[ks[1:]] == 2))[0]
    h1, h2 = order[para], order[para + 1]
    t1, t2 = h1 // 3, h2 // 3
    if bez_plaskich:
        pl = plaskie(w, f)
        ok = ~pl[t1] & ~pl[t2]
        h1, h2, t1, t2 = h1[ok], h2[ok], t1[ok], t2[ok]
    zgodne = a[h1] != a[h2]  # wspólna krawędź w przeciwnych kierunkach = ta sama orientacja
    # węzeł 2t = ściana bez zmian, 2t+1 = odwrócona
    u = np.r_[2 * t1, 2 * t1 + 1]
    v = np.r_[np.where(zgodne, 2 * t2, 2 * t2 + 1), np.where(zgodne, 2 * t2 + 1, 2 * t2)]
    lab = skladowe(2 * nf, u, v)
    l0, l1 = lab[0::2], lab[1::2]
    niespojne = int((l0 == l1).sum())
    odwroc = l0 > l1  # w każdej parze składowych wybieramy tę o mniejszej etykiecie
    f = f.copy()
    f[odwroc] = f[odwroc][:, ::-1]
    # powłoki: składowe sąsiedztwa ścian
    pow_ = skladowe(nf, t1, t2)
    _, powl = np.unique(pow_, return_inverse=True)
    powl = powl.ravel()
    k = int(powl.max()) + 1
    v3 = w[f]
    obj = np.bincount(powl, np.einsum("ij,ij->i", v3[:, 0], np.cross(v3[:, 1], v3[:, 2])) / 6.0, minlength=k)
    mn = np.full((k, 3), np.inf)
    mx = np.full((k, 3), -np.inf)
    np.minimum.at(mn, powl, v3.min(1))
    np.maximum.at(mx, powl, v3.max(1))
    do_odwr = []
    if not bez_plaskich:  # we wstępnej orientacji (płaskie trójkąty osobno – setki tysięcy „powłok”) tylko spójność
        dodatnie = np.nonzero(obj > 1e-6)[0]
        for c in np.nonzero(obj < -1e-6)[0]:  # powłoki o znaczącej objętości (płaskie strzępy nic nie mówią o kierunku)
            if not (np.all(mn[dodatnie] <= mn[c], 1) & np.all(mx[dodatnie] >= mx[c], 1)).any():
                do_odwr.append(c)
    if do_odwr:
        m = np.isin(powl, do_odwr)
        f[m] = f[m][:, ::-1]
    return f, int(odwroc.sum()), len(do_odwr), niespojne, k


def sprzeczne(f):
    """Ściany przy krawędziach, na których orientacja nie daje się uzgodnić (BFS po sąsiedztwie, tylko powłoki
    niespójne). Zwraca maskę ścian."""
    from collections import deque
    nf = len(f)
    a, b, inv, ile = polkrawedzie(f)
    order = np.argsort(inv, kind="stable")
    ks = inv[order]
    para = np.nonzero((ks[1:] == ks[:-1]) & (ile[ks[1:]] == 2))[0]
    h1, h2 = order[para], order[para + 1]
    t1, t2 = h1 // 3, h2 // 3
    zg = (a[h1] != a[h2]).astype(np.int8)
    # lista sąsiedztwa CSR
    u = np.r_[t1, t2]
    v = np.r_[t2, t1]
    z = np.r_[zg, zg]
    o = np.argsort(u, kind="stable")
    u, v, z = u[o], v[o], z[o]
    start = np.searchsorted(u, np.arange(nf + 1))
    flip = np.full(nf, -1, np.int8)
    zle = np.zeros(nf, bool)
    vl, zl, sl = v.tolist(), z.tolist(), start.tolist()
    for s in range(nf):
        if flip[s] >= 0:
            continue
        flip[s] = 0
        q = deque([s])
        while q:
            x = q.popleft()
            fx = flip[x]
            for i in range(sl[x], sl[x + 1]):
                y = vl[i]
                oczek = fx ^ (1 - zl[i])
                if flip[y] < 0:
                    flip[y] = oczek
                    q.append(y)
                elif flip[y] != oczek:
                    zle[x] = zle[y] = True
    return zle


def sasiedzi_scian(f, maska, pierscienie=2):
    """Maska powiększona o ściany dzielące wierzchołek (pierscienie razy)."""
    for _ in range(pierscienie):
        wz = np.zeros(int(f.max()) + 1, bool)
        wz[f[maska].ravel()] = True
        maska = wz[f].any(1)
    return maska


# ---------- całość ----------
def _rundy(w, f, log, nr0=0):
    for runda in range(nr0, nr0 + 6):
        if bledy(f) == (0, 0):
            break
        f, n = spaw_brzeg(w, f)
        f, n2 = czysc(w, f)
        log("  [%d] spawanie brzegu: %d wierzchołków, o/n %d/%d" % ((runda + 1, n) + bledy(f)))
        f, n = usun_plaskie(w, f)
        f, n2 = czysc(w, f)
        log("  [%d] płaskie trójkąty przy wadach: %d precz, o/n %d/%d" % ((runda + 1, n) + bledy(f)))
        f, n = zszyj(w, f)
        f, n2 = czysc(w, f)
        log("  [%d] zszywanie szczelin: %d podziałów, o/n %d/%d" % ((runda + 1, n) + bledy(f)))
        f, n = zamknij_dziury(w, f)
        f, n2 = czysc(w, f)
        log("  [%d] zamknięte dziury: %d, o/n %d/%d" % ((runda + 1, n) + bledy(f)))
        f, n = usun_platy(f)
        log("  [%d] płaty-nakładki: %d ścian precz, o/n %d/%d" % ((runda + 1, n) + bledy(f)))
        w, f, n = rozdziel(w, f)
        if not n and bledy(f)[1]:  # kąt nie rozstrzygnął (ściany współpłaszczyznowe) – pary wg wachlarzy
            w, f, n = rozdziel(w, f, pary_wachlarzy(f))
        log("  [%d] rozdzielone wierzchołki: %d, o/n %d/%d" % ((runda + 1, n) + bledy(f)))
    return w, f


MAKS_WAD = 20000  # krawędzi nierozmaitościowych po czyszczeniu – powyżej to wielowarstwowe powierzchnie (S6 1F/2F
                  # Module: ok. 65 tys., ta sama ściana zapisana do 12 razy inną siatką), których ta metoda nie rozplątuje;
                  # S1F (Turn On Supports) 5,3 tys. i L3 Dividers Module 5,4–7,6 tys. naprawiają się czysto w 4–5 min


class ZaDuzoWad(Exception):
    pass


def napraw(w, f, log=print):
    f, n = czysc(w, f)
    log("  czyszczenie: %d ścian zdublowanych/zdegenerowanych precz, o/n %d/%d" % ((n,) + bledy(f)))
    if bledy(f)[1] > MAKS_WAD:
        raise ZaDuzoWad("%d krawędzi nierozmaitościowych (powierzchnie wielowarstwowe)" % bledy(f)[1])
    # orientacja już na otwartej siatce: brzegi dziur i szczelin biegną wtedy spójnie (odwrócone fragmenty powłok –
    # S5 Roof – dawały łatki skręcone jak wstęga Möbiusa)
    f, odw, _, niesp, _ = orientuj(w, f, bez_plaskich=True)
    f, n = czysc(w, f)
    log("  wstępna orientacja: %d ścian odwróconych, niespójnych %d, o/n %d/%d" % ((odw, niesp) + bledy(f)))
    w, f = _rundy(w, f, log)
    for proba in range(3):
        f, odw, odwp, niesp, k = orientuj(w, f)
        if not niesp:
            break
        # skręcony fragment (orientacja nie do uzgodnienia): wycięcie okolicy sprzecznych krawędzi i ponowne łatanie
        zle = sasiedzi_scian(f, sprzeczne(f), 2)
        f = f[~zle]
        log("  skręcony fragment: %d ścian wyciętych, o/n %d/%d" % ((int(zle.sum()),) + bledy(f)))
        w, f = _rundy(w, f, log, nr0=10 * (proba + 1))
    for proba in range(3):
        if bledy(f) == (0, 0) or sum(bledy(f)) > 200:
            break
        # resztki, których rundy nie ruszą (węzeł kilku krawędzi przy jednym wierzchołku – L5 Module 1F, płaska łata
        # w wąskiej szczelinie usuwana i zakładana w kółko): wycięcie okolicy i łatanie od nowa
        zle = sasiedzi_scian(f, przy_wadach(f), proba + 1)
        f = f[~zle]
        log("  resztki wad: %d ścian wyciętych, o/n %d/%d" % ((int(zle.sum()),) + bledy(f)))
        w, f = _rundy(w, f, log, nr0=40 + 10 * proba)
    f, odw, odwp, niesp, k = orientuj(w, f)
    log("  orientacja: %d ścian odwróconych, %d powłok na lewą stronę (z %d), niespójnych %d" % (odw, odwp, k, niesp))
    w, f = usun_nieuzywane(w, f)
    return w, f
