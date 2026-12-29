"""Mapa: plik STL biblioteki USSA → bryła w modelu Rhino (FINAL RHINO MODELS_*.3dm) + przekształcenie do orientacji USSA.

    python tools/rhino_mapa.py <model.3dm> <biblioteka> <mapa.json> [--tylko fragment_ścieżki]

Potrzebne pakiety: rhino3dm, numpy, scipy (najlepiej osobny venv – nie są potrzebne konfiguratorowi).
Dla każdego pliku STL biblioteki (bez *.stlbak): kandydaci z modelu o podobnej objętości i polu (siatki renderu
zapisane w pliku .3dm), dla każdego dopasowanie przestrzenne – środki, osie główne (48 ustawień, z nich tylko obroty właściwe),
potem ICP; wygrywa kandydat z najmniejszą odległością. Odbicie lustrzane (lewa/prawa część) nie da się nałożyć
obrotem, więc nie wygra. Wynik – JSON z listą {plik, id obiektu Rhino, warstwa, odległości, macierz 4×4}: macierz
przenosi bryłę z modelu do orientacji pliku USSA i ustawia środek jej bryły otaczającej w (0, 0, 0) (STL zapisuje
float32 – daleko od zera traci dokładność). Używa jej tools/rhino_eksport.py w Rhino.
"""
import argparse
import json
import sys
import time
from itertools import permutations, product
from pathlib import Path

import numpy as np
import rhino3dm as r
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sprawdz_stl import wczytaj_trojkaty  # noqa: E402

PROBEK_STL = 3000                # punkty z pliku USSA (dopasowywane)
PROBEK_MODEL = 300000            # gęsta chmura z bryły modelu – odległość punktu STL od powierzchni ≈ od chmury
TOL_OBJ, TOL_POLE = 0.003, 0.01  # względne – kandydaci (pudełka „Upd” i stare różnią się o 3–5 % objętości)
PRZYJMIJ_P95 = 0.2              # mm – 95 % punktów STL bliżej niż tyle od powierzchni bryły z modelu (dokładnie)


def probki(t, n, rng, z_numerami=False):
    """t: (N, 3, 3) – punkty na powierzchni losowane proporcjonalnie do pola (opcjonalnie z numerami trójkątów)."""
    a = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
    i = rng.choice(len(t), n, p=a / a.sum()) if a.sum() > 0 else np.arange(min(n, len(t)))
    u, v = rng.random(len(i)), rng.random(len(i))
    z = u + v > 1
    u[z], v[z] = 1 - u[z], 1 - v[z]
    P = t[i, 0] + u[:, None] * (t[i, 1] - t[i, 0]) + v[:, None] * (t[i, 2] - t[i, 0])
    return (P, i) if z_numerami else P


def odl_trojkat(p, a, b, c):
    """Dokładna odległość punktów p od trójkątów (a, b, c) – wektorowo (Ericson, Real-Time Collision Detection)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp = p - b
    d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    cp = p - c
    d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    q = np.empty_like(p)
    m = np.zeros(len(p), bool)

    def ustaw(maska, wart):
        nonlocal m
        w = maska & ~m
        q[w] = wart[w]
        m |= w

    ustaw((d1 <= 0) & (d2 <= 0), a)
    ustaw((d3 >= 0) & (d4 <= d3), b)
    with np.errstate(divide="ignore", invalid="ignore"):
        ustaw((vc <= 0) & (d1 >= 0) & (d3 <= 0), a + (d1 / (d1 - d3))[:, None] * ab)
        ustaw((d6 >= 0) & (d5 <= d6), c)
        ustaw((vb <= 0) & (d2 >= 0) & (d6 <= 0), a + (d2 / (d2 - d6))[:, None] * ac)
        ustaw((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0), b + ((d4 - d3) / ((d4 - d3) + (d5 - d6)))[:, None] * (c - b))
        den = 1 / (va + vb + vc)
        ustaw(np.ones(len(p), bool), a + (vb * den)[:, None] * ab + (vc * den)[:, None] * ac)
    return np.linalg.norm(p - q, axis=1)


def odl_powierzchnia(Qt, T, Pg, ip, drzewoP, k=12):
    """Odległość punktów Qt od siatki T: trójkąty k najbliższych próbek gęstej chmury, potem dokładnie."""
    _, nn = drzewoP.query(Qt, k=k)
    tri = ip[nn]  # (n, k)
    najl = np.full(len(Qt), np.inf)
    for j in range(k):
        t = T[tri[:, j]]
        najl = np.minimum(najl, odl_trojkat(Qt, t[:, 0], t[:, 1], t[:, 2]))
    return najl


def miary(t):
    obj = np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6
    pole = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2
    return abs(obj), pole


def siatka_rhino(g):
    """Trójkąty siatki renderu zapisanej w pliku (Brep – ściany, Extrusion – całość)."""
    siatki = []
    if type(g).__name__ == "Brep":
        for i in range(len(g.Faces)):
            ms = g.Faces[i].GetMesh(r.MeshType.Render)
            if ms is not None:
                siatki.append(ms)
    else:
        ms = g.GetMesh(r.MeshType.Render)
        if ms is not None:
            siatki.append(ms)
    tri = []
    for ms in siatki:
        v = np.array([[p.X, p.Y, p.Z] for p in ms.Vertices], float)
        f = np.array([list(ms.Faces[j]) for j in range(len(ms.Faces))], int)
        if not len(f):
            continue
        tri.append(v[f[:, [0, 1, 2]]])
        q = f[f[:, 2] != f[:, 3]]
        if len(q):
            tri.append(v[q[:, [0, 2, 3]]])
    return np.concatenate(tri) if tri else None


OBROTY = []
for perm in permutations(range(3)):
    for znaki in product((1, -1), repeat=3):
        M = np.zeros((3, 3))
        for i, (j, s) in enumerate(zip(perm, znaki)):
            M[i, j] = s
        OBROTY.append(M)  # wszystkie 48 – osie główne mogą mieć wyznacznik −1; odbicia odrzuca det(R) w dopasuj()


def kabsch(A, B):
    """R, t: R·A + t ≈ B (bez odbić)."""
    ca, cb = A.mean(0), B.mean(0)
    U, _, Vt = np.linalg.svd((A - ca).T @ (B - cb))
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1, 1, d]) @ U.T
    return R, cb - R @ ca


def icp(P, Q, drzewoQ, R, t, kroki=60):
    for _ in range(kroki):
        Pt = P @ R.T + t
        d, i = drzewoQ.query(Pt)
        m = d < max(3 * np.median(d), 0.05)
        R2, t2 = kabsch(Pt[m], Q[i[m]])
        R, t = R2 @ R, R2 @ t + t2
        if np.abs(t2).max() < 1e-6 and abs(np.trace(R2) - 3) < 1e-10:
            break
    return R, t


def dopasuj(Pg, drzewoP, Q, T=None, ip=None, startow=4):
    """Punkty pliku USSA Q dopasowywane do gęstej chmury bryły z modelu Pg (drzewoP). Starty: 24 obroty wzdłuż osi
    świata i ustawienia osi głównych; 4 najlepsze dopracowuje ICP. Wynik odwrócony: (R, t) model → USSA, średnia i p95
    odległości punktów USSA od chmury modelu."""
    cp, cq = Pg.mean(0), Q.mean(0)
    _, _, Vp = np.linalg.svd(Pg[:: max(1, len(Pg) // 20000)] - cp, full_matrices=False)
    _, _, Vq = np.linalg.svd(Q - cq, full_matrices=False)
    starty = [O for O in OBROTY if np.linalg.det(O) > 0]  # obroty Q → model wzdłuż osi świata
    starty += [Vp.T @ O @ Vq for O in OBROTY if np.linalg.det(Vp.T @ O @ Vq) > 0]
    oceny = []
    for R in starty:
        t = cp - R @ cq
        d, _ = drzewoP.query(Q[::3] @ R.T + t)
        oceny.append((d.mean(), R, t))
    oceny.sort(key=lambda x: x[0])
    najl = None
    for _, R, t in oceny[:startow]:
        R, t = icp(Q, Pg, drzewoP, R, t)
        d = odl_powierzchnia(Q @ R.T + t, T, Pg, ip, drzewoP) if T is not None else drzewoP.query(Q @ R.T + t)[0]
        w = (R, t, float(d.mean()), float(np.percentile(d, 95)))
        if najl is None or w[3] < najl[3]:
            najl = w
    R, t, sr, p95 = najl
    return R.T, -R.T @ t, sr, p95  # odwrotność: model → USSA


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("biblioteka")
    ap.add_argument("mapa")
    ap.add_argument("--tylko", help="tylko pliki, których ścieżka zawiera ten tekst")
    ap.add_argument("--uzupelnij", action="store_true",
                    help="druga próba dla plików z istniejącej mapy bez dopasowania, które mają kandydata (więcej punktów,"
                         " 8 startów, 3 losowania) – wyniki dopisywane do tej samej mapy")
    a = ap.parse_args()
    stara = None
    if a.uzupelnij:
        global PROBEK_STL
        PROBEK_STL = 6000
        stara = json.loads(Path(a.mapa).read_text(encoding="utf-8"))
    rng = np.random.default_rng(0)
    t0 = time.time()

    m = r.File3dm.Read(a.model)
    warstwy = {m.Layers[i].Index: m.Layers[i].FullPath for i in range(len(m.Layers))}
    obiekty = []
    for o in m.Objects:
        g = o.Geometry
        if type(g).__name__ not in ("Brep", "Extrusion"):
            continue
        t = siatka_rhino(g)
        if t is None or len(t) < 4:
            continue
        obj, pole = miary(t)
        obiekty.append({"id": str(o.Attributes.Id), "warstwa": warstwy.get(o.Attributes.LayerIndex, ""), "obj": obj, "pole": pole,
                        "t": t, "zamknieta": bool(getattr(g, "IsSolid", False))})
    print("obiektów w modelu: %d (%.0f s)" % (len(obiekty), time.time() - t0), flush=True)
    objs = np.array([x["obj"] for x in obiekty])
    pola = np.array([x["pole"] for x in obiekty])
    probki_modelu = {}

    bib = Path(a.biblioteka)
    pliki = sorted(p for p in bib.rglob("*.stl") if p.is_file())
    if a.tylko:
        pliki = [p for p in pliki if a.tylko.lower() in p.relative_to(bib).as_posix().lower()]
    if stara is not None:
        ponow = {x["plik"] for x in stara["brak"] if x["kandydatow"] > 0}
        pliki = [p for p in pliki if p.relative_to(bib).as_posix() in ponow]
    wynik, brak = [], []
    for n, p in enumerate(pliki, 1):
        rel = p.relative_to(bib).as_posix()
        T = wczytaj_trojkaty(p).astype(np.float64)
        obj, pole = miary(T)
        kand = np.where((np.abs(objs - obj) <= TOL_OBJ * max(obj, 1e-9)) & (np.abs(pola - pole) <= TOL_POLE * pole))[0]
        kand = kand[np.argsort(np.abs(objs[kand] - obj))][:12]
        najl = None
        for k in [k for k in kand for _ in range(3 if stara is not None else 1)]:  # przy uzupełnianiu 3 losowania
            Q = probki(T, PROBEK_STL, rng)
            if k not in probki_modelu:
                Pg, ip = probki(obiekty[k]["t"], PROBEK_MODEL, rng, z_numerami=True)
                probki_modelu = {k: (Pg, ip, cKDTree(Pg))}  # tylko ostatnio używana (pamięć)
            Pg, ip, drzewoP = probki_modelu[k]
            R, tr, sr, p95 = dopasuj(Pg, drzewoP, Q, obiekty[k]["t"], ip, startow=8 if stara is not None else 4)
            if najl is None or p95 < najl[3]:
                najl = (k, R, tr, sr, p95)
        if najl is None or najl[4] > PRZYJMIJ_P95:
            brak.append({"plik": rel, "kandydatow": int(len(kand)), "p95": None if najl is None else round(najl[4], 3),
                         "obj_cm3": round(obj / 1000, 3)})
            print("[%d/%d] %s: BRAK (kandydatów %d%s)" % (n, len(pliki), rel, len(kand),
                                                        "" if najl is None else ", najlepszy p95 %.3f mm" % najl[4]), flush=True)
            continue
        k, R, tr, sr, p95 = najl
        pts = T.reshape(-1, 3)
        c = (pts.min(0) + pts.max(0)) / 2  # środek bryły otaczającej pliku USSA → (0, 0, 0)
        M = np.eye(4)
        M[:3, :3] = R
        M[:3, 3] = tr - c
        wynik.append({"plik": rel, "id": obiekty[k]["id"], "warstwa": obiekty[k]["warstwa"], "zamknieta": obiekty[k]["zamknieta"],
                      "srednia_mm": round(sr, 4), "p95_mm": round(p95, 4), "obj_stl_cm3": round(obj / 1000, 3),
                      "obj_model_cm3": round(obiekty[k]["obj"] / 1000, 3), "macierz": M.round(9).tolist()})
        print("[%d/%d] %s → %s (p95 %.3f mm)" % (n, len(pliki), rel, obiekty[k]["warstwa"], p95), flush=True)
    if stara is not None:  # dopisz do istniejącej mapy
        nowe = {x["plik"] for x in wynik}
        wynik = stara["pliki"] + wynik
        brak = [x for x in stara["brak"] if x["plik"] not in nowe and x["kandydatow"] == 0] + brak
    Path(a.mapa).write_text(json.dumps({"model": a.model, "biblioteka": str(bib), "pliki": wynik, "brak": brak},
                                       ensure_ascii=False, indent=1), encoding="utf-8")
    print("dopasowanych %d z %d, brak %d, czas %.0f min → %s" % (len(wynik), len(pliki), len(brak), (time.time() - t0) / 60, a.mapa))


if __name__ == "__main__":
    main()
