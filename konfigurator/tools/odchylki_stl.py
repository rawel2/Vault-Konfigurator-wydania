"""Pomiar odchyłek naprawionej biblioteki STL od oryginału – plik po pliku, w obie strony (odległość Hausdorffa).

    python tools/odchylki_stl.py "D:\\...\\vault2" "D:\\...\\vault3"            – wszystkie naprawione pliki
    python tools/odchylki_stl.py <oryginał> <naprawiona> --tylko "S5 Roof"     – tylko ścieżki z tekstem
    python tools/odchylki_stl.py <oryginał> <naprawiona> --probki 400000      – liczba próbek na powierzchni (domyślnie 200 tys.)

Porównuje tylko pliki, które naprawa zmieniła (w napraw_stl.json status „naprawiono”, albo – bez dziennika – pliki
o innym rozmiarze niż oryginał). Dla każdego: błędy siatki przed/po, objętość, wymiary bryły, oraz odległości:
  oryginał → naprawiony – czy istniejąca powierzchnia się przesunęła (powinno być ≈ 0),
  naprawiony → oryginał – czy doszła nowa powierzchnia (łaty na dziurach w oryginale),
z udziałem powierzchni odchylonej o więcej niż 0,1 mm. Naprawiony plik może leżeć w innym miejscu układu (napraw_stl
przesuwa go do środka) – obie siatki są przed pomiarem wyśrodkowane wg bryły otaczającej.

Wynik: <naprawiona>\\odchylki_stl.csv (wznawianie: gotowe wiersze są pomijane). Wymaga pymeshlab (instalowany sam).
"""
import argparse
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sprawdz_stl import sprawdz, wczytaj_trojkaty  # noqa: E402

CSV = "odchylki_stl.csv"
POLA = ["plik", "trojkaty_przed", "trojkaty_po", "bledy_przed", "bledy_po", "obj_przed_cm3", "obj_po_cm3", "obj_zmiana_proc",
        "bryla_roznica_mm", "org_do_nap_max_mm", "org_do_nap_sr_mm", "nap_do_org_max_mm", "nap_do_org_sr_mm",
        "nap_do_org_ponad_0_1mm_proc", "s"]


def pymeshlab_():
    try:
        import pymeshlab
        return pymeshlab
    except ImportError:
        print("Instaluję pymeshlab...", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", "pymeshlab"], check=True)
        import pymeshlab
        return pymeshlab


def siatka(p):
    v = wczytaj_trojkaty(p)
    pkt = np.ascontiguousarray(v.reshape(-1, 3) + np.float32(0))
    _, pierwszy, idx = np.unique(pkt.view(np.dtype((np.void, 12))).ravel(), return_index=True, return_inverse=True)
    w = pkt[pierwszy].astype(np.float64)
    f = idx.reshape(-1, 3).astype(np.int32)
    return w - (w.min(0) + w.max(0)) / 2, f


def objetosc(w, f):
    v = w[f]
    return float(np.einsum("ij,ij->i", v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6000.0)


def zmierz(pml, org, nap, probki):
    t0 = time.time()
    przed, po = sprawdz(org), sprawdz(nap)
    w1, f1 = siatka(org)
    w2, f2 = siatka(nap)
    ms = pml.MeshSet()
    ms.add_mesh(pml.Mesh(w1, f1))
    ms.add_mesh(pml.Mesh(w2, f2))
    a = ms.get_hausdorff_distance(sampledmesh=0, targetmesh=1, samplevert=False, sampleface=True, samplenum=probki)
    b = ms.get_hausdorff_distance(sampledmesh=1, targetmesh=0, samplevert=False, sampleface=True, samplenum=probki,
                                  savesample=True)
    d = ms.mesh(ms.mesh_number() - 2).vertex_scalar_array()
    v1, v2 = objetosc(w1, f1), objetosc(w2, f2)
    zle = lambda r: r["otwarte"] + r["nierozmaitosciowe"] + r["odwrocone"]
    return {"trojkaty_przed": przed["trojkaty"], "trojkaty_po": po["trojkaty"], "bledy_przed": zle(przed), "bledy_po": zle(po),
            "obj_przed_cm3": round(v1, 3), "obj_po_cm3": round(v2, 3),
            "obj_zmiana_proc": round(100 * (v2 - v1) / abs(v1), 3) if v1 else "",
            "bryla_roznica_mm": round(float(np.abs((w1.max(0) - w1.min(0)) - (w2.max(0) - w2.min(0))).max()), 4),
            "org_do_nap_max_mm": round(a["max"], 4), "org_do_nap_sr_mm": round(a["mean"], 5),
            "nap_do_org_max_mm": round(b["max"], 4), "nap_do_org_sr_mm": round(b["mean"], 5),
            "nap_do_org_ponad_0_1mm_proc": round(100 * float((d > 0.1).mean()), 4), "s": round(time.time() - t0, 1)}


def main():
    ap = argparse.ArgumentParser(description="Odchyłki naprawionej biblioteki STL od oryginału")
    ap.add_argument("oryginal")
    ap.add_argument("naprawiona")
    ap.add_argument("--tylko", "--only", dest="tylko", action="append", default=[])
    ap.add_argument("--probki", "--samples", dest="probki", type=int, default=200000)
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    zr, cel = Path(a.oryginal).resolve(), Path(a.naprawiona).resolve()
    dziennik = cel / "napraw_stl.json"
    if not dziennik.exists():
        dziennik = cel / "vault_stl_repair.json"
    log = json.loads(dziennik.read_text(encoding="utf-8")) if dziennik.exists() else None
    pary = []
    for p in sorted(zr.rglob("*.stl"), key=lambda x: x.as_posix().lower()):
        k = p.relative_to(zr).as_posix()
        q = cel / k
        if not q.exists() or (a.tylko and not any(t.lower() in k.lower() for t in a.tylko)):
            continue
        if log is not None:
            wpis = log.get(k) or {}
            if wpis.get("status") not in ("naprawiono", "repaired"):
                continue
        elif q.stat().st_size == p.stat().st_size:
            continue
        pary.append((k, p, q))
    wyn_p = cel / CSV
    gotowe = set()
    if wyn_p.exists():
        with open(wyn_p, encoding="utf-8-sig") as f:
            gotowe = {r["plik"] for r in csv.DictReader(f)}
    print("Plików do pomiaru: %d (gotowe wcześniej: %d)" % (len(pary), len(gotowe & {k for k, _, _ in pary})), flush=True)
    pml = pymeshlab_()
    nowy = not wyn_p.exists()
    with open(wyn_p, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, POLA)
        if nowy:
            w.writeheader()
        for i, (k, p, q) in enumerate(pary, 1):
            if k in gotowe:
                continue
            r = zmierz(pml, p, q, a.probki)
            r["plik"] = k
            w.writerow(r)
            f.flush()
            print("[%d/%d] %s: błędy %d -> %d, przesunięcie istniejącej powierzchni max %.4f mm, nowa powierzchnia max %.3f mm "
                  "(%.3f %% > 0,1 mm), objętość %+.3f %% (%.0f s)" % (
                      i, len(pary), k, r["bledy_przed"], r["bledy_po"], r["org_do_nap_max_mm"], r["nap_do_org_max_mm"],
                      r["nap_do_org_ponad_0_1mm_proc"], r["obj_zmiana_proc"] or 0, r["s"]), flush=True)
    print("Wynik:", wyn_p)


if __name__ == "__main__":
    main()
