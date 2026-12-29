"""Test obrazu Dockera (GitHub Actions, .github/workflows/test-docker.yml) – można też uruchomić ręcznie:

    docker build -t vault-konfigurator docker            (albo z lokalną paczką: cp dist/vault-konfigurator.zip docker/)
    python3 tools/ci_test_docker.py <folder roboczy>

1. tworzy w <folder>/vault2 bibliotekę testową (prostopadłościany o wymiarach z katalog.js – żadnej treści USSA),
2. uruchamia kontener z trzema wolumenami i VAULT_HOSTS=nas.test:8766,
3. przez API: ping (Host 127.0.0.1 i nas.test, odrzucenie obcego Host), skan, wydruk 3MF; sprawdza wynik w <folder>/do_druku,
4. restart kontenera: ustawienia i wyniki skanu zostają, program nie jest kopiowany ponownie,
5. kontener ze starszą „wersją” w wolumenie: program jest podmieniany, ustawienia zostają. Kod wyjścia 0 = OK.
"""
import json
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CEL = Path(sys.argv[1]).resolve()
TU = Path(__file__).resolve().parent.parent
PROG, BIB, WYJ = CEL / "konfigurator", CEL / "vault2", CEL / "do_druku"
OBRAZ = "vault-konfigurator"
NAZWA = "vault-test"
API = "http://127.0.0.1:8766"


def blad(tekst):
    print("BŁĄD:", tekst, flush=True)
    sh("docker", "logs", NAZWA, ok=False)
    sh("docker", "rm", "-f", NAZWA, ok=False)
    sys.exit(1)


def sh(*cmd, ok=True):
    r = subprocess.run(cmd, text=True, capture_output=True)
    print("$", " ".join(cmd), "\n" + (r.stdout + r.stderr).strip(), flush=True)
    if ok and r.returncode:
        sys.exit(1)
    return r


def prostopadloscian(p, dx, dy, dz):
    w = [(x, y, z) for x in (0, dx) for y in (0, dy) for z in (0, dz)]
    sciany = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    tr = [(a, b, c) for i0, i1, i2, i3 in sciany for a, b, c in ((i0, i1, i2), (i0, i2, i3))]
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "wb") as f:
        f.write(b"test".ljust(80, b" ") + struct.pack("<I", len(tr)))
        for t in tr:
            f.write(struct.pack("<3f", 0, 0, 0) + b"".join(struct.pack("<3f", *w[i]) for i in t) + b"\0\0")


def api(sciezka, dane=None, host=None):
    naglowki = {"Content-Type": "application/json", "X-Lang": "pl"}
    if host:
        naglowki["Host"] = host
    req = urllib.request.Request(API + sciezka, data=json.dumps(dane).encode() if dane is not None else None, headers=naglowki)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def czekaj_na_ping(limit=90):
    for _ in range(limit):
        try:
            return api("/api/ping")
        except OSError:
            time.sleep(1)
    blad("serwer w kontenerze nie odpowiada")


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


def start():
    sh("docker", "rm", "-f", NAZWA, ok=False)
    sh("docker", "run", "-d", "--name", NAZWA, "-p", "8766:8766", "-e", "VAULT_HOSTS=nas.test:8766", "-e", "LANG=pl_PL.UTF-8",
       "-v", f"{PROG}:/vault/konfigurator", "-v", f"{BIB}:/vault/vault2:ro", "-v", f"{WYJ}:/vault/do_druku", OBRAZ)
    return czekaj_na_ping()


# 1. biblioteka testowa z katalog.js (z repozytorium – ten sam plik jest w obrazie)
t = (TU / "katalog.js").read_text(encoding="utf-8")
geom = json.loads(t[t.index("window.VAULT_GEOM = ") + 20:].rstrip().rstrip(";"))
for rel, g in geom.items():
    prostopadloscian(BIB / rel, max(g[2], 1), max(g[3], 1), max(g[4], 1))
for d in (PROG, WYJ):
    d.mkdir(parents=True, exist_ok=True)
print(f"biblioteka testowa: {len(geom)} plików STL w {BIB}", flush=True)

# 2. pierwszy start: kopia programu do wolumenu, ustawienia.json z kontenerowymi ścieżkami
ping = start()
print("ping:", ping["wersja"], "| ustawienia:", ping["settings"], flush=True)
if not (PROG / "wersja.txt").is_file() or not (PROG / "serwer.py").is_file():
    blad("program nie został skopiowany do wolumenu")
ust = json.loads((PROG / "ustawienia.json").read_text(encoding="utf-8"))
if ust.get("biblioteka") != "/vault/vault2" or ust.get("wyjscie") != "/vault/do_druku":
    blad(f"ustawienia.json: {ust}")
if not ping["settings"]["ok"]:
    blad(f"biblioteka /vault/vault2 nieważna: {ping['settings']}")

# 3a. nagłówek Host: dozwolony z VAULT_HOSTS, obcy odrzucony
api("/api/ping", host="nas.test:8766")
try:
    api("/api/ping", host="obcy.test:8766")
    blad("API przyjęło obcy nagłówek Host")
except urllib.error.HTTPError as e:
    print("obcy Host odrzucony:", e.code, flush=True)
# pliki programu: też tylko z dozwolonym Host (DNS rebinding), bez plików z kropką (.git, .venv), nagłówki przeciw ramkom
(PROG / ".tajne").write_text("x", encoding="utf-8")
for sciezka, host, kod in (("/konfigurator/index.html", "nas.test:8766", 200), ("/konfigurator/index.html", "obcy.test:8766", 403),
                           ("/konfigurator/.tajne", "nas.test:8766", 404)):
    try:
        with urllib.request.urlopen(urllib.request.Request(API + sciezka, headers={"Host": host}), timeout=30) as r:
            wynik, xfo = r.status, r.headers.get("X-Frame-Options")
    except urllib.error.HTTPError as e:
        wynik, xfo = e.code, e.headers.get("X-Frame-Options")
    if wynik != kod or xfo != "SAMEORIGIN":
        blad(f"{sciezka} (Host {host}): {wynik}, X-Frame-Options {xfo} – oczekiwane {kod}, SAMEORIGIN")
print("pliki programu: Host, kropka i nagłówki – OK", flush=True)

# 3b. skan (ścieżka kontenerowa, zapisana już w ustawieniach)
api("/api/ustawienia", {"biblioteka": "/vault/vault2"})
wynik = czekaj_na_zadanie("skan")
if wynik["files"] != len(geom):
    blad(f"skan: {wynik['files']} plików zamiast {len(geom)}")
if not (PROG / "geometria_cache.json").is_file() or not (PROG / "katalog.js").is_file():
    blad("po skanie brak katalog.js / geometria_cache.json w wolumenie")
print("skan OK:", wynik["files"], "plików", flush=True)

# 3c. wydruk do /vault/do_druku
pliki = ["01. DRAWERS/01. S Families/S3/Modules/S3 Module 1F.stl", "01. DRAWERS/01. S Families/S3/Boxes/S3 Box 1F.stl",
         "01. DRAWERS/01. S Families/Facades/S1F (Turn On Supports).stl", "03. MODIFICATIONS/Wheels/Tyre (TPU).stl"]
zlecenie = {"name": "test docker", "csv": "a;b\n1;2\n",
            "items": [{"file": f, "qty": 2, "label": "test", "sec": 600, "g": 10} for f in pliki],
            "opts": {"copy": True, "make3mf": True, "printer": "h2d", "bed": [350, 320, 320], "gap": 5}}
api("/api/druk", zlecenie)
wynik = czekaj_na_zadanie("druk")
folder = WYJ / Path(wynik["folder"]).name
stl = sorted(p.name for p in (folder / "stl").glob("*.stl"))
mf = sorted(p.name for p in (folder / "3mf").glob("*.3mf"))
if len(stl) != len(pliki) or not mf:
    blad(f"wydruk: folder={wynik['folder']} stl={stl} 3mf={mf}")
print("wydruk OK:", folder, "|", len(stl), "STL,", len(mf), "płyt 3MF", flush=True)

# 3d. siatka do okna 3D (upraszczanie w kontenerze, zapis do siatki_cache w wolumenie)
with urllib.request.urlopen(API + "/api/siatka?plik=" + urllib.request.quote(pliki[1]), timeout=120) as r:
    siatka = r.read()
if not siatka.startswith(b"VSM") or not list((PROG / "siatki_cache").glob("*.vsm")):
    blad("siatka 3D: zła odpowiedź albo brak pliku w siatki_cache")
print("siatka 3D OK:", len(siatka), "bajtów", flush=True)

# 4. restart kontenera: bez ponownej kopii programu, ustawienia i wyniki skanu zostają
znacznik = PROG / "test_znacznik.txt"
znacznik.write_text("zostaje\n")
sh("docker", "restart", NAZWA)
ping = czekaj_na_ping()
if not znacznik.is_file() or not ping["settings"]["ok"] or ping["settings"].get("zeskanowano") != "/vault/vault2":
    blad(f"po restarcie: znacznik={znacznik.is_file()} ustawienia={ping['settings']}")
if "kopia programu" in sh("docker", "logs", NAZWA).stdout.split("Konfigurator VAULT: kopia programu", 1)[-1]:
    blad("restart skopiował program ponownie")
print("restart OK", flush=True)

# 5. nowszy obraz niż wolumen: program podmieniony (wersja.txt z obrazu), ustawienia nietknięte
sh("docker", "rm", "-f", NAZWA)
(PROG / "wersja.txt").write_text("0.0.1 (stara)\n", encoding="utf-8")
(PROG / "serwer.py").write_text("# uszkodzony\n", encoding="utf-8")
ping = start()
if ping["wersja"] == "0.0.1 (stara)" or (PROG / "serwer.py").read_text(encoding="utf-8").startswith("# uszkodzony"):
    blad(f"nowszy obraz nie podmienił programu: {ping['wersja']}")
if json.loads((PROG / "ustawienia.json").read_text(encoding="utf-8")).get("zeskanowano") != "/vault/vault2":
    blad("podmiana programu zmieniła ustawienia.json")
print("aktualizacja z obrazu OK:", ping["wersja"], flush=True)

sh("docker", "logs", NAZWA, ok=False)
sh("docker", "rm", "-f", NAZWA)
print("WSZYSTKO OK")
