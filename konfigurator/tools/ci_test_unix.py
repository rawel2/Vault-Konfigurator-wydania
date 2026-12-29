"""Test instalacji na macOS/Linuxie (GitHub Actions, .github/workflows/test-unix.yml) – można też uruchomić ręcznie.

    python3 tools/ci_test_unix.py <folder instalacji>     (po: VAULT_ZIP=… VAULT_DIR=… VAULT_AUTO=1 VAULT_NOSTART=1 bash install.sh)

1. tworzy w <folder>/vault bibliotekę testową: dla każdego pliku z katalog.js prostopadłościan o wymiarach z VAULT_GEOM
   (żadnej treści USSA – tylko nazwy i wymiary, które i tak są w repozytorium),
2. uruchamia <folder>/konfigurator/run.sh --bez-przegladarki (sprawdza też przygotowanie Pythona i numpy),
3. przez API: ping, ustawienie biblioteki i skan, przygotowanie wydruku (kopie STL + płyty 3MF dla H2D),
4. sprawdza wynik na dysku, restart na tym samym porcie,
5. aktualizacja z programu (aktualizacja.py: install.sh w tle, potem exec run.sh). Kod wyjścia 0 = OK.
"""
import json
import os
import signal
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CEL = Path(sys.argv[1]).resolve()
PROG, BIB, WYJ = CEL / "konfigurator", CEL / "vault", CEL / "do_druku"
API = "http://127.0.0.1:8766"


def blad(tekst):
    print("BŁĄD:", tekst, flush=True)
    sys.exit(1)


def prostopadloscian(p, dx, dy, dz):
    """Binarny STL – 12 trójkątów."""
    w = [(x, y, z) for x in (0, dx) for y in (0, dy) for z in (0, dz)]
    sciany = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    tr = [(a, b, c) for i0, i1, i2, i3 in sciany for a, b, c in ((i0, i1, i2), (i0, i2, i3))]
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "wb") as f:
        f.write(b"test".ljust(80, b" ") + struct.pack("<I", len(tr)))
        for t in tr:
            f.write(struct.pack("<3f", 0, 0, 0) + b"".join(struct.pack("<3f", *w[i]) for i in t) + b"\0\0")


def api(sciezka, dane=None):
    req = urllib.request.Request(API + sciezka, data=json.dumps(dane).encode() if dane is not None else None,
                                 headers={"Content-Type": "application/json", "X-Lang": "pl"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def czekaj_na_zadanie(rodzaj, limit=300):
    t0 = time.time()
    while time.time() - t0 < limit:
        s = api("/api/druk")
        if s["kind"] == rodzaj and not s["running"]:
            if s["error"]:
                blad(f"zadanie {rodzaj}: {s['error']}")
            return s["result"]
        time.sleep(1)
    blad(f"zadanie {rodzaj} trwa za długo")


# 1. biblioteka testowa z katalog.js
t = (PROG / "katalog.js").read_text(encoding="utf-8")
geom = json.loads(t[t.index("window.VAULT_GEOM = ") + 20:].rstrip().rstrip(";"))
for rel, g in geom.items():
    prostopadloscian(BIB / rel, max(g[2], 1), max(g[3], 1), max(g[4], 1))
print(f"biblioteka testowa: {len(geom)} plików STL w {BIB}", flush=True)

# 2. start serwera przez run.sh
log = open(CEL / "serwer.log", "w")
srv = subprocess.Popen([str(PROG / "run.sh"), "--bez-przegladarki"], stdout=log, stderr=subprocess.STDOUT,
                       start_new_session=True)
try:
    for _ in range(60):
        try:
            ping = api("/api/ping")
            break
        except OSError:
            time.sleep(1)
    else:
        blad("serwer nie odpowiada:\n" + (CEL / "serwer.log").read_text())
    print("ping:", ping["wersja"], "| okno wyboru folderu:", ping["wybor"], "| biblioteka ok:", ping["settings"]["ok"], flush=True)

    # 3a. biblioteka + skan
    api("/api/ustawienia", {"biblioteka": str(BIB)})
    wynik = czekaj_na_zadanie("skan")
    if wynik["files"] != len(geom):
        blad(f"skan: {wynik['files']} plików zamiast {len(geom)}")
    s = api("/api/ping")["settings"]
    if not s["ok"] or Path(s["zeskanowano"]) != BIB:
        blad(f"ustawienia po skanie: {s}")
    print("skan OK:", wynik["files"], "plików", flush=True)

    # 3b. wydruk: kilka części szuflady S3 i jeden duży moduł
    pliki = ["01. DRAWERS/01. S Families/S3/Modules/S3 Module 1F.stl", "01. DRAWERS/01. S Families/S3/Boxes/S3 Box 1F.stl",
             "01. DRAWERS/01. S Families/Facades/S1F (Turn On Supports).stl", "03. MODIFICATIONS/Wheels/Tyre (TPU).stl"]
    zlecenie = {"name": "test ci", "csv": "a;b\n1;2\n",
                "items": [{"file": f, "qty": 2, "label": "test", "sec": 600, "g": 10} for f in pliki],
                "opts": {"copy": True, "make3mf": True, "printer": "h2d", "bed": [350, 320, 320], "gap": 5}}
    api("/api/druk", zlecenie)
    wynik = czekaj_na_zadanie("druk")
    folder = Path(wynik["folder"])
    stl = sorted(p.name for p in (folder / "stl").glob("*.stl"))
    mf = sorted(p.name for p in (folder / "3mf").glob("*.3mf"))
    if len(stl) != len(pliki) or not mf:
        blad(f"wydruk: stl={stl} 3mf={mf}")
    print("wydruk OK:", folder, "|", len(stl), "STL,", len(mf), "płyt 3MF:", ", ".join(mf), flush=True)

    # 3c. „Otwórz folder”: na CI może nie być menedżera plików – ważne, że serwer odpowiada (ok albo czytelny błąd)
    try:
        r = api("/api/otworz", {"co": "wynik"})
    except urllib.error.HTTPError as e:
        r = json.loads(e.read())
    if not (r.get("ok") or "folder" in str(r.get("error", "")).lower()):
        blad(f"otwórz folder: {r}")
    print("otwórz folder OK:", r, flush=True)

    # 3d. pojemnik gridfinity: run.sh doinstalował manifold3d, serwer zwraca STL 2×1×3 (83,5 × 41,5 mm)
    if not api("/api/ping").get("pojemniki"):
        blad("pojemniki: brak manifold3d na serwerze:\n" + (CEL / "serwer.log").read_text())
    req = urllib.request.Request(API + "/api/pojemnik/stl", data=json.dumps({"w": 2, "d": 1, "h": 3, "nx": 2}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        dane = r.read()
    n = struct.unpack("<I", dane[80:84])[0]
    v = [struct.unpack("<3f", dane[84 + i * 50 + 12 + k * 12:84 + i * 50 + 24 + k * 12]) for i in range(n) for k in range(3)]
    szer = max(p[0] for p in v) - min(p[0] for p in v)
    if len(dane) != 84 + 50 * n or abs(szer - 83.5) > 0.01:
        blad(f"pojemnik: {len(dane)} B, {n} trójkątów, szerokość {szer}")
    print(f"pojemnik OK: {n} trójkątów, szerokość {szer:.2f} mm", flush=True)
finally:
    os.killpg(srv.pid, signal.SIGTERM)
    srv.wait(timeout=20)

# 4. natychmiastowy restart na tym samym porcie (SO_REUSEADDR poza Windows – bez niego „port zajęty”, TIME_WAIT)
srv = subprocess.Popen([str(PROG / "run.sh"), "--bez-przegladarki"], stdout=log, stderr=subprocess.STDOUT,
                       start_new_session=True)
try:
    for _ in range(30):
        try:
            api("/api/ping")
            break
        except OSError:
            time.sleep(1)
    else:
        blad("serwer nie wstał po restarcie:\n" + (CEL / "serwer.log").read_text())
    if srv.poll() is not None:
        blad("restart: serwer zakończył się (port zajęty?)")
    print("restart OK", flush=True)
finally:
    os.killpg(srv.pid, signal.SIGTERM)
    srv.wait(timeout=20)

# 5. aktualizacja z programu: kopia udaje starą wersję, „najnowsze wydanie” z pliku, instalator i paczka lokalne
#    (z_sieci: prawdziwe install.sh i zip z GitHuba); po zadaniu serwer zastępuje się nową wersją (exec run.sh)
(PROG / "wersja.txt").write_text("0.0.1 (stara)\n", encoding="utf-8")
(CEL / "latest.json").write_text(json.dumps({"tag_name": "v9.9.9", "html_url": "https://example.invalid",
                                             "body": "**Zmiany**\n\n- test\n\n---\n\nopis"}), encoding="utf-8")
env = dict(os.environ, VAULT_AKTUALIZACJA_API=(CEL / "latest.json").as_uri())
DIST = Path(__file__).resolve().parent.parent / "dist"
if env.get("VAULT_ZIP"):
    env.update(VAULT_ZIP=str(DIST / "vault-konfigurator.zip"), VAULT_INSTALATOR=str(DIST / "install.sh"))
srv = subprocess.Popen([str(PROG / "run.sh"), "--bez-przegladarki"], stdout=log, stderr=subprocess.STDOUT,
                       start_new_session=True, env=env)
try:
    for _ in range(30):
        try:
            a = api("/api/aktualizacja")
            break
        except OSError:
            time.sleep(1)
    else:
        blad("serwer nie wstał przed aktualizacją:\n" + (CEL / "serwer.log").read_text())
    if not (a["nowa"] and a["mozna"] and a["najnowsza"] == "9.9.9"):
        blad(f"sprawdzenie aktualizacji: {a}")
    r = api("/api/aktualizacja", {"aktualizuj": True})
    if r.get("okno") is not False:
        blad(f"aktualizacja: {r}")
    for _ in range(180):
        time.sleep(1)
        try:
            w = api("/api/ping")["wersja"]
        except OSError:
            continue  # restart w toku
        if w != "0.0.1 (stara)":
            break
    else:
        blad("nowa wersja nie wystartowała:\n" + (CEL / "serwer.log").read_text())
    if srv.poll() is not None:
        blad("po aktualizacji proces serwera się zakończył (zamiast exec run.sh)")
    if Path(json.loads((PROG / "ustawienia.json").read_text())["biblioteka"]) != BIB:
        blad("aktualizacja zmieniła ustawienia.json")
    print("aktualizacja OK:", w, flush=True)
finally:
    os.killpg(srv.pid, signal.SIGTERM)
    srv.wait(timeout=20)
print("WSZYSTKO OK")
