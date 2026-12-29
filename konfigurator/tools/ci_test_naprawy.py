"""Test CI naprawy siatek metodą numpy (napraw_stl.sh na macOS/Linux): biblioteka z jednym zepsutym STL-em.

    python3 tools/ci_test_naprawy.py <folder_programu>      (folder z napraw_stl.sh, np. $VAULT_DIR/konfigurator)

Plik ma wady typowe dla VAULT: sześcian z (1) parą ścian zdublowanych w przeciwnej orientacji, (2) szczeliną typu T
(jedna ściana podzielona, druga nie), (3) drugi sześcian odwrócony na lewą stronę. Po naprawie: 0 błędów wg
sprawdz_stl, wymiary bryły bez zmian, objętość = 2 sześciany. Kod wyjścia 0 = OK.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

PROG = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(PROG / "tools"))
from sprawdz_stl import TRI, ma_bledy, sprawdz, wczytaj_trojkaty  # noqa: E402


def szescian(x0, bok, na_lewa=False, szczelina=False):
    v = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float) * bok + x0
    f = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6],
         [3, 0, 4], [3, 4, 7]]
    tri = [v[t] for t in f]
    if szczelina:  # ściana dolna (0,2,1) podzielona punktem na krawędzi 0–2, sąsiad (0,3,2) bez podziału → złącze typu T
        s = (v[0] + v[2]) / 2
        tri[0] = np.array([v[0], s, v[1]])
        tri.insert(1, np.array([s, v[2], v[1]]))
    if na_lewa:
        tri = [t[::-1] for t in tri]
    return tri


tri = szescian(np.array([0.0, 0, 0]), 10, szczelina=True)
tri.append(tri[3][::-1].copy())  # ściana zdublowana w przeciwnej orientacji (ścianka zerowej grubości)
tri += szescian(np.array([20.0, 0, 0]), 10, na_lewa=True)
tri = np.array(tri, np.float32)

with tempfile.TemporaryDirectory() as tmp:
    zr, cel = Path(tmp) / "vault", Path(tmp) / "vault_naprawione"
    p = zr / "01. DRAWERS" / "test.stl"
    p.parent.mkdir(parents=True)
    dane = np.zeros(len(tri), TRI)
    dane["v"] = tri
    p.write_bytes(b"test".ljust(80, b"\0") + len(tri).to_bytes(4, "little") + dane.tobytes())
    przed = sprawdz(p)
    print("przed:", przed)
    assert ma_bledy(przed), "plik testowy powinien mieć błędy"
    r = subprocess.run(["bash", str(PROG / "napraw_stl.sh"), str(zr), str(cel), "--procesy", "1"], cwd=PROG)
    q = cel / "01. DRAWERS" / "test.stl"
    po = sprawdz(q)
    print("po:", po)
    v = wczytaj_trojkaty(q).astype(np.float64)
    obj = np.einsum("ij,ij->i", v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6
    bryla = v.reshape(-1, 3).max(0) - v.reshape(-1, 3).min(0)
    print("objętość %.3f mm3 (oczekiwana 2000), bryła %s" % (obj, bryla))
    bledy = []
    if r.returncode != 0:
        bledy.append("napraw_stl.sh zakończył się kodem %d" % r.returncode)
    if ma_bledy(po):
        bledy.append("po naprawie nadal są błędy")
    if abs(obj - 2000) > 0.01:
        bledy.append("zła objętość")
    if np.abs(bryla - [30, 10, 10]).max() > 0.01:
        bledy.append("zmienione wymiary bryły")
    if bledy:
        print("BŁĄD:", "; ".join(bledy))
        sys.exit(1)
    print("OK: naprawa numpy działa")
