"""Lokalny serwer konfiguratora VAULT.

Udostępnia konfigurator w przeglądarce i wykonuje zadania na plikach
(kopiowanie STL, tworzenie płyt 3MF, skanowanie biblioteki). Domyślnie działa tylko na tym komputerze (127.0.0.1,
zmiana: VAULT_BIND i VAULT_HOSTS – patrz niżej).

    python serwer.py          (albo dwuklik na uruchom.bat; macOS/Linux: ./run.sh)

Adresy:  /konfigurator/...  – pliki konfiguratora
         /biblioteka/...    – pliki z katalogu biblioteki VAULT (ustawienia.json)
"""
import importlib
import importlib.util
import io
import json
import os
import posixpath
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import webbrowser
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import aktualizacja
import druk
import etykiety
import jezyk
from jezyk import tr
import logo
import pojemniki
import siatki3d
import skanuj
import ustawienia

PORT = 8766
# Adres nasłuchu: domyślnie tylko ten komputer. VAULT_BIND=0.0.0.0 – np. obraz Dockera (DocBig, zgłoszenie nr 4).
# Serwer nie ma logowania, więc API przyjmuje tylko nagłówek Host 127.0.0.1/localhost (ochrona przed obcymi stronami
# i DNS rebinding); inne adresy, pod którymi otwierasz konfigurator, dopisz w VAULT_HOSTS (np. "nas.local:8766,192.168.1.5:8766").
BIND = os.environ.get("VAULT_BIND", "127.0.0.1")
HOSTY = {f"127.0.0.1:{PORT}", f"localhost:{PORT}", *(h.strip() for h in os.environ.get("VAULT_HOSTS", "").split(",") if h.strip())}
TU = Path(__file__).resolve().parent
MAKS_ZAPYTANIA = 32 << 20  # bajtów w treści POST (zlecenie druku z listą CSV ma najwyżej kilkaset KB)
STAN = {"running": False, "kind": None, "step": "", "log": [], "result": None, "error": None, "progress": None}
BLOKADA = threading.Lock()


def uruchom_zadanie(rodzaj, funkcja):
    """Uruchamia zadanie w tle; postęp i wynik trafiają do STAN (odpytywane przez przeglądarkę).
    Zadanie dostaje język wątku, który je uruchamia (nagłówek X-Lang zapytania)."""
    lang = jezyk.biezacy()
    def postep(s, ulamek=None):
        STAN["step"] = s
        STAN["log"] = (STAN["log"] + [s])[-200:]
        if ulamek is not None:  # 0–1 – pasek postępu w przeglądarce (druk.przygotuj); None = tylko opis kroku
            STAN["progress"] = ulamek

    def praca():
        jezyk.ustaw(lang)
        try:
            STAN["result"] = funkcja(postep)
        except Exception as e:  # błąd trafia do przeglądarki
            traceback.print_exc()
            STAN["error"] = str(e)
        finally:
            STAN["running"] = False

    with BLOKADA:
        if STAN["running"]:
            return False
        STAN.update(running=True, kind=rodzaj, step="start", log=[], result=None, error=None, progress=None)
    threading.Thread(target=praca, daemon=True).start()
    return True


def logo_frontow(dane):
    """Logo na frontach (logo.py): największe miejsce o proporcjach logo wspólne dla frontów projektu i nazwy plików frontów
    z logo (przeglądarka nie liczy skrótu parametrów sama – nazwy muszą się zgadzać z tym, co wygeneruje druk)."""
    fronty = [str(f) for f in (dane.get("fronty") or [])][:60]
    lg = logo._logo_q(dane.get("logo"))
    cs = logo.ksztalt(lg)
    if cs is None or not fronty:
        return {"miejsce": None, "pliki": {}}
    # fronty z błędami siatki (oryginalna paczka USSA) naprawiają się w tle – przeglądarka pyta ponownie (pole „naprawa”)
    naprawa, bledy = [], []
    for f in dict.fromkeys(fronty):
        try:
            logo.wolne(f)
        except logo.NaprawaFrontu as e:
            (bledy if e.args[1] else naprawa).append(f)
            if e.args[1]:
                print(tr("Front {plik}: naprawa siatki nie udała się – {blad}", plik=f, blad=e.args[1]), flush=True)
    if bledy:
        raise ValueError(tr("Fronty z błędami siatki, których nie udało się naprawić: {pliki}. Użyj naprawionej biblioteki (napraw_stl).",
                            pliki=", ".join(Path(f).stem for f in bledy)))
    if naprawa:
        return {"miejsce": None, "pliki": {}, "naprawa": [Path(f).stem for f in naprawa]}
    b = cs.bounds()
    m = logo.miejsce(fronty, (b[2] - b[0]) / (b[3] - b[1]))
    if not m:
        return {"miejsce": None, "pliki": {}}
    q = lambda f: logo.parametry_frontu({"front": f, "logo": lg, **m, "styl": dane.get("styl"), "gl": dane.get("gl")})
    return {"miejsce": m, "pliki": {f: logo.nazwa_frontu(q(f)) for f in fronty}}


def przygotuj_druk(zlecenie):
    def f(postep):
        # jezyk.py celowo bez reload – wyzerowałby język wątku (słownik i tak odświeża się po zmianie pliku)
        importlib.reload(ustawienia)
        importlib.reload(druk)  # świeży kod i definicje drukarek – poprawki działają bez restartu serwera
        return druk.przygotuj(zlecenie, postep)
    return f


def skanuj_biblioteke(postep):
    importlib.reload(ustawienia)
    importlib.reload(skanuj)
    return {"files": skanuj.skanuj(postep), "biblioteka": str(ustawienia.wczytaj()["biblioteka"])}


# wersja wydania (wersja.txt dokłada tools/wydanie.py do paczki; w repozytorium go nie ma)
WERSJA = (TU / "wersja.txt").read_text(encoding="utf-8").strip() if (TU / "wersja.txt").exists() else "dev"
# Okno wyboru folderu: Windows – tkinter w wątku serwera (działa); macOS – AppleScript „choose folder”
# (tkinter na macOS musi działać w głównym wątku); Linux – zenity albo tkinter w osobnym procesie.
def _okno_wyboru_dostepne():
    if sys.platform == "darwin":
        return True
    if sys.platform == "win32":
        return importlib.util.find_spec("tkinter") is not None
    # Linux: bez ekranu (serwer, kontener Dockera) okna nie ma; find_spec("tkinter") nie wystarcza – obraz python:slim
    # ma moduł tkinter, ale bez libtk8.6.so (ImportError dopiero przy imporcie, zgłoszenie użytkownika z Synology)
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    if shutil.which("zenity") is not None:
        return True
    try:
        import _tkinter  # noqa: F401 – samo załadowanie biblioteki Tk, bez otwierania okna
        return True
    except ImportError:
        return False


WYBOR_KATALOGU = _okno_wyboru_dostepne()


def _otwieranie_dostepne():
    """Czy „Otwórz folder” ma sens: Windows i macOS zawsze, Linux tylko z ekranem i xdg-open (serwer na NAS-ie /
    w kontenerze Dockera nie ma czego otworzyć – przeglądarka ukrywa wtedy te przyciski, zostaje „Pobierz ZIP”)."""
    if sys.platform in ("win32", "darwin"):
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) and shutil.which("xdg-open") is not None


OTWIERANIE = _otwieranie_dostepne()
WYBOR_BLOKADA = threading.Lock()
USSA_URL = "https://www.ussadesign.com/pages/vault"
_TK_OKNO = ("import sys, tkinter\nfrom tkinter import filedialog\n"
            "r = tkinter.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "p = filedialog.askdirectory(parent=r, mustexist=True, title=sys.argv[1], initialdir=sys.argv[2])\n"
            "r.destroy(); print(p or '')\n")


def otworz_w_systemie(sciezka):
    """Otwiera folder w menedżerze plików systemu."""
    if sys.platform == "win32":
        os.startfile(sciezka)
    else:  # macOS: open, Linux: xdg-open (brak programu -> OSError, obsłużony w /api/otworz)
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", sciezka],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wybierz_katalog(cel="biblioteka"):
    """Systemowe okno wyboru folderu – serwer działa na tym samym komputerze co przeglądarka.
    cel: "biblioteka" albo "wyjscie" (folder na gotowe wydruki). -> (odpowiedź, kod HTTP); pusta ścieżka = anulowano."""
    if not WYBOR_KATALOGU:
        return {"error": tr("Okno wyboru folderu jest niedostępne (Python bez tkinter) – wpisz ścieżkę ręcznie.")}, 501
    if not WYBOR_BLOKADA.acquire(blocking=False):
        return {"error": tr("Okno wyboru folderu jest już otwarte.")}, 409
    u = ustawienia.wczytaj()
    if cel == "wyjscie":
        tytul, start = tr("Wskaż folder na gotowe wydruki"), str(u["wyjscie"] if u["wyjscie"].is_dir() else u["wyjscie"].parent)
    else:
        tytul, start = tr("Wskaż folder z plikami VAULT (STL)"), str(u["biblioteka"])
    try:
        if sys.platform == "win32":
            import tkinter
            from tkinter import filedialog
            root = tkinter.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            try:
                p = filedialog.askdirectory(parent=root, mustexist=True, title=tytul, initialdir=start)
            finally:
                root.destroy()
        elif sys.platform == "darwin":  # anulowanie = kod wyjścia 1
            r = subprocess.run(["osascript", "-e", f"POSIX path of (choose folder with prompt {json.dumps(tytul)})"],
                               capture_output=True, text=True)
            p = r.stdout.strip() if r.returncode == 0 else ""
        elif shutil.which("zenity"):
            r = subprocess.run(["zenity", "--file-selection", "--directory", f"--title={tytul}", f"--filename={start}/"],
                               capture_output=True, text=True)
            p = r.stdout.strip() if r.returncode == 0 else ""
        else:
            r = subprocess.run([sys.executable, "-c", _TK_OKNO, tytul, start], capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "tkinter")
            p = r.stdout.strip()
        return {"path": str(Path(p)) if p else ""}, 200
    except Exception as e:  # np. brak środowiska graficznego
        return {"error": str(e)}, 500
    finally:
        WYBOR_BLOKADA.release()


SERWER = None
KONIEC = {"kod": 0, "restart": False}  # po aktualizacji: Windows – kod 3 (okno zamyka się), macOS/Linux – exec run.sh


def zatrzymaj_serwer(po=0.5, **koniec):
    """Kończy serve_forever chwilę po odpowiedzi na bieżące zapytanie; main() robi resztę wg KONIEC."""
    KONIEC.update(koniec)
    def f():
        time.sleep(po)
        SERWER.shutdown()
    threading.Thread(target=f, daemon=True).start()


def aktualizuj():
    """-> (odpowiedź, kod HTTP). Uruchamia aktualizację do najnowszego wydania (patrz aktualizacja.py)."""
    if not aktualizacja.mozna_aktualizowac():
        return {"error": tr("Ta kopia programu nie pochodzi z instalatora – zaktualizuj ją ręcznie.")}, 400
    if STAN["running"]:
        return {"error": tr("Poprzednie zadanie jeszcze trwa.")}, 409
    if sys.platform == "win32":
        try:
            aktualizacja.uruchom_windows()
        except Exception as e:
            return {"error": tr("Nie udało się pobrać instalatora: {err}", err=e)}, 502
        zatrzymaj_serwer(kod=aktualizacja.KOD_AKTUALIZACJI)
        return {"ok": True, "okno": True}, 200
    def f(postep):
        wynik = aktualizacja.zadanie_unix(postep)
        zatrzymaj_serwer(po=2, restart=True)  # przeglądarka zdąży odczytać wynik zadania
        return wynik
    uruchom_zadanie("aktualizacja", f)
    return {"ok": True, "okno": False}, 200


def opis_ustawien():
    u = ustawienia.wczytaj()
    ok, komunikat = ustawienia.sprawdz_biblioteke(u["biblioteka"])
    return {"biblioteka": str(u["biblioteka"]), "wyjscie": str(u["wyjscie"]), "ok": ok, "message": komunikat,
            "zeskanowano": str(u["zeskanowano"]) if u["zeskanowano"] else None}


class Obsluga(SimpleHTTPRequestHandler):
    # typy plików na sztywno: w Windows typ .js bywa w rejestrze ustawiony na text/plain, a z nosniff przeglądarka
    # nie wykonałaby wtedy skryptów konfiguratora
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript",
                      ".css": "text/css", ".html": "text/html", ".json": "application/json", ".svg": "image/svg+xml",
                      ".pdf": "application/pdf", ".png": "image/png"}
    timeout = 120  # sekund bez danych od klienta – połączenie zawieszone w połowie nie trzyma wątku w nieskończoność

    def log_message(self, fmt, *args):
        pass  # bez zaśmiecania konsoli

    def end_headers(self):
        # katalog.js zmienia się po skanowaniu – przeglądarka ma zawsze pytać o aktualną wersję
        self.send_header("Cache-Control", "no-cache")
        # obca strona nie osadzi konfiguratora w ramce (clickjacking) ani nie wczyta jego plików jako skrypt/obrazek;
        # tools/test_wizualizacja.html osadza index.html z tego samego adresu – to jest dozwolone
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Content-Security-Policy", "frame-ancestors 'self'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "same-origin")
        super().end_headers()

    def translate_path(self, path):
        """/konfigurator/... -> katalog konfiguratora, /biblioteka/... -> katalog biblioteki; reszta nie istnieje.
        Bez plików i folderów zaczynających się od kropki (.git, .venv, .github, ._* z macOS)."""
        sciezka = urllib.parse.unquote(urllib.parse.urlsplit(path).path)
        for prefiks, katalog in (("/konfigurator/", TU), ("/biblioteka/", ustawienia.wczytaj()["biblioteka"])):
            if sciezka.startswith(prefiks):
                rel = posixpath.normpath(sciezka[len(prefiks):]).lstrip("/")
                baza = Path(katalog).resolve()
                pelna = (baza / rel).resolve()
                if pelna == baza or baza in pelna.parents:
                    if any(c.startswith(".") for c in pelna.relative_to(baza).parts):
                        break
                    return str(pelna)
        return str(TU / "__brak__")

    def _json(self, obj, kod=200):
        dane = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(dane)))
        self.end_headers()
        self.wfile.write(dane)

    def _binarne(self, dane, typ="application/octet-stream", plik=None, naglowki=None):
        self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(dane)))
        if plik:
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{urllib.parse.quote(plik)}")
        for k, v in (naglowki or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(dane)

    def _plyty_pojemnikow(self, zlecenie):
        """Pojemniki jednego układu (z płytą, gdy to układ własny) ułożone na płytach drukarki z „Przygotuj wydruk”
        (prośba użytkownika 2026-11-02: jeden plik zamiast ZIP-a z STL). Projekt slicera albo jedna płyta = jeden plik
        3MF; kilka plików (płyty bez projektu, projekty forków na kolor) – ZIP. Ostrzeżenia w nagłówku X-Ostrzezenia."""
        if not STAN["running"]:  # podczas zadania druku nie podmieniamy modułu, którego ono używa
            importlib.reload(druk)
        nazwa = druk.bezpieczna_nazwa(zlecenie.get("name") or "pojemniki")
        opts = {**(zlecenie.get("opts") or {}), "copy": False, "make3mf": True, "clean": False}
        with tempfile.TemporaryDirectory() as tmp:
            try:
                w = druk.przygotuj({**zlecenie, "csv": None, "opts": opts}, lambda s, ulamek=None: None, Path(tmp) / "wynik")
            except (TypeError, ValueError, KeyError, OSError) as e:
                return self._json({"error": str(e)}, 400)
            folder = Path(w["folder"]) / "3mf"
            pliki = sorted(folder.glob("*.3mf"))
            if not pliki:
                return self._json({"error": tr("brak części do ułożenia")}, 400)
            if len(pliki) == 1:
                dane, typ, plik = pliki[0].read_bytes(), "model/3mf", nazwa + ".3mf"
            else:
                bufor = io.BytesIO()
                with zipfile.ZipFile(bufor, "w", zipfile.ZIP_DEFLATED) as z:
                    for p in sorted(folder.iterdir()):  # 3MF to już archiwum zip – bez ponownej kompresji
                        z.write(p, p.name, compress_type=zipfile.ZIP_STORED if p.suffix.lower() == ".3mf" else zipfile.ZIP_DEFLATED)
                dane, typ, plik = bufor.getvalue(), "application/zip", nazwa + ".zip"
        info = {"warnings": w["warnings"], "plates": len(w["plates"]), "files": len(pliki)}
        return self._binarne(dane, typ, plik, {"X-Ostrzezenia": urllib.parse.quote(json.dumps(info, ensure_ascii=False))})

    def _pobierz(self):
        """Folder wyniku ostatniego zadania jako archiwum ZIP (przycisk „Pobierz ZIP” – gdy serwer działa na innym
        komputerze, np. NAS albo kontener Dockera, i nie da się otworzyć folderu). Tylko ostatni wynik, jak /api/otworz."""
        folder = (STAN.get("result") or {}).get("folder")
        if STAN["running"] or not folder or not Path(folder).is_dir():
            return self._json({"error": tr("brak folderu")}, 404)
        folder = Path(folder)
        with tempfile.TemporaryFile() as tmp:  # archiwum na dysku, nie w pamięci (kopie STL mają setki MB)
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                for p in sorted(folder.rglob("*")):
                    if p.is_file() and p.name != druk.ZNACZNIK:  # 3MF to już archiwum zip – bez ponownej kompresji
                        z.write(p, p.relative_to(folder).as_posix(),
                                compress_type=zipfile.ZIP_STORED if p.suffix.lower() == ".3mf" else zipfile.ZIP_DEFLATED)
            rozmiar = tmp.tell()
            tmp.seek(0)
            nazwa = folder.name + ".zip"
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(rozmiar))
            self.send_header("Content-Disposition", "attachment; filename=\"vault.zip\"; filename*=UTF-8''" + urllib.parse.quote(nazwa))
            self.end_headers()
            shutil.copyfileobj(tmp, self.wfile, 1 << 20)

    def _lokalne(self):
        # chroni przed obcymi stronami (CSRF / DNS rebinding) – sprawdzane przy każdym zapytaniu, także o pliki:
        # po DNS rebinding obca strona czytałaby inaczej pliki programu (ustawienia.json) i bibliotekę
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        ok_host = host in HOSTY
        ok_origin = origin is None or origin in {f"http://{h}" for h in HOSTY}
        # Sec-Fetch-Site (wysyłają je przeglądarki): z innej strony wolno tylko przejść na konfigurator (odnośnik,
        # zakładka), nie wczytać go jako skrypt, ramkę ani fetch
        obca = self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site") \
            and not (self.headers.get("Sec-Fetch-Mode") == "navigate" and self.headers.get("Sec-Fetch-Dest") == "document")
        return ok_host and ok_origin and not obca

    def _odmowa(self):
        """403: API – JSON, pliki – krótka strona z podpowiedzią (np. NAS otwierany pod adresem spoza VAULT_HOSTS)."""
        if self.path.startswith("/api/"):
            return self._json({"error": "forbidden"}, 403)
        tekst = tr("Konfigurator VAULT: odmowa dostępu. Adres {host} nie jest dozwolony – dopisz go do zmiennej "
                   "VAULT_HOSTS (np. VAULT_HOSTS={host}) i uruchom serwer ponownie.", host=self.headers.get("Host", "?"))
        dane = tekst.encode()
        self.send_response(403)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(dane)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(dane)

    def _jezyk(self):
        jezyk.ustaw(self.headers.get("X-Lang", "pl"))

    def do_HEAD(self):
        if not self._lokalne():
            return self._odmowa()
        return super().do_HEAD()

    def do_GET(self):
        self._jezyk()
        if not self._lokalne():
            return self._odmowa()
        if self.path == "/":
            self.send_response(302)
            self.send_header("Location", "/konfigurator/index.html")
            self.end_headers()
            return
        if self.path.startswith("/api/"):
            if self.path == "/api/ping":
                if not STAN["running"]:
                    importlib.reload(ustawienia)
                    importlib.reload(druk)
                return self._json({"ok": True, "version": 3, "printers": druk.DRUKARKI, "settings": opis_ustawien(),
                                   "wersja": WERSJA, "wybor": WYBOR_KATALOGU, "otworz": OTWIERANIE,
                                   "pojemniki": pojemniki.DOSTEPNE,
                                   "pojemniki_wersja": pojemniki.WERSJA})
            if self.path == "/api/druk":
                return self._json(STAN)
            if self.path == "/api/pobierz":  # ZIP folderu wyniku ostatniego zadania (serwer na NAS-ie / w kontenerze)
                return self._pobierz()
            if self.path.split("?")[0] == "/api/aktualizacja":  # ?teraz=1 – z pominięciem pamięci i wyłączenia
                return self._json(aktualizacja.sprawdz(wymus="teraz=1" in self.path))
            if self.path == "/api/symbole":  # symbole etykiet z podziałem na grupy – kontury do siatki wyboru w zakładce
                return self._json(etykiety.symbole())
            if self.path.split("?")[0] == "/api/siatka":  # ?plik=<ścieżka względem biblioteki> – siatka do okna 3D
                rel = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("plik", [""])[0]
                try:
                    dane = siatki3d.siatka(rel)
                except (ValueError, OSError) as e:
                    return self._json({"error": str(e)}, 404)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(dane)))
                self.end_headers()
                self.wfile.write(dane)
                return
            return self._json({"error": tr("nie ma takiego adresu")}, 404)
        return super().do_GET()

    def do_POST(self):
        self._jezyk()
        if not self._lokalne():
            return self._odmowa()
        try:
            dl = int(self.headers.get("Content-Length", 0))
        except ValueError:
            dl = -1
        if dl < 0 or dl > MAKS_ZAPYTANIA:  # ujemna długość = czytanie do końca połączenia (wątek wisiałby)
            self.close_connection = True
            return self._json({"error": tr("Za duże zapytanie.")}, 413 if dl > 0 else 400)
        try:
            dane = json.loads(self.rfile.read(dl) or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
            return self._json({"error": tr("zły JSON")}, 400)
        if not isinstance(dane, dict):
            return self._json({"error": tr("zły JSON")}, 400)
        if self.path == "/api/druk":
            if not uruchom_zadanie("druk", przygotuj_druk(dane)):
                return self._json({"error": tr("Poprzednie zadanie jeszcze trwa.")}, 409)
            return self._json({"ok": True})
        if self.path == "/api/logo":  # logo na frontach: wspólne miejsce na frontach projektu i nazwy plików frontów z logo
            if not pojemniki.DOSTEPNE:
                return self._json({"error": tr("Brak biblioteki manifold3d – zainstaluj ją: pip install manifold3d")}, 501)
            try:
                return self._json(logo_frontow(dane))
            except (TypeError, ValueError, OSError) as e:
                return self._json({"error": str(e)}, 400)
        if self.path == "/api/pojemnik/3mf":  # układ pojemników na płytach wybranej drukarki – jeden plik do pobrania
            if not pojemniki.DOSTEPNE:
                return self._json({"error": tr("Brak biblioteki manifold3d – zainstaluj ją: pip install manifold3d")}, 501)
            return self._plyty_pojemnikow(dane)
        if self.path in ("/api/pojemnik", "/api/pojemnik/stl", "/api/pojemnik/zip", "/api/pojemnik/meta", "/api/pojemnik/rzut"):  # pojemnik gridfinity: podgląd (VSM2) albo plik STL
            if not pojemniki.DOSTEPNE:
                return self._json({"error": tr("Brak biblioteki manifold3d – zainstaluj ją: pip install manifold3d")}, 501)
            try:
                if self.path.endswith("/rzut"):  # etykieta z napisem: obrys, napis i wysokość liter do podglądu 2D
                    return self._json(etykiety.rzut(dane))
                if self.path.endswith("/meta"):  # wymiary, cm³ i cm² kilku pojemników – szacunek na liście części
                    return self._json({"meta": [pojemniki.opis(p) for p in (dane.get("bins") or [])[:200]]})
                if self.path.endswith("/zip"):  # układ pojemników: każdy rodzaj raz + lista ilości
                    nazwa = "".join(c for c in str(dane.get("name") or "pojemniki") if c not in '\\/:*?"<>|').strip() or "pojemniki"
                    return self._binarne(pojemniki.zip_ukladu(dane.get("bins") or [], nazwa), "application/zip", nazwa + ".zip")
                if self.path.endswith("/stl"):
                    q = pojemniki.parametry(dane)
                    czesci = pojemniki.czesci_stl(q)
                    if len(czesci) > 1:  # etykieta wpuszczona: lico i napis – oba pliki w jednym ZIP-ie
                        bufor = io.BytesIO()
                        with zipfile.ZipFile(bufor, "w", zipfile.ZIP_DEFLATED) as z:
                            for n, d in czesci:
                                z.writestr(n + ".stl", d)
                        return self._binarne(bufor.getvalue(), "application/zip", pojemniki.nazwa(q) + ".zip")
                    return self._binarne(czesci[0][1], "model/stl", pojemniki.nazwa(q) + ".stl")
                return self._binarne(pojemniki.podglad(dane))
            except (TypeError, ValueError) as e:
                return self._json({"error": str(e)}, 400)
        if self.path == "/api/ustawienia":
            bib = (dane.get("biblioteka") or "").strip().strip('"')
            if bib:
                ok, komunikat = ustawienia.sprawdz_biblioteke(bib)
                if not ok:
                    return self._json({"error": komunikat}, 400)
            wyj = (dane.get("wyjscie") or "").strip().strip('"') or None
            if wyj:  # te same warunki co /api/wyjscie (pełna ścieżka, poza biblioteką i programem)
                ok, komunikat = ustawienia.sprawdz_wyjscie(wyj)
                if not ok:
                    return self._json({"error": komunikat}, 400)
            if STAN["running"]:
                return self._json({"error": tr("Poprzednie zadanie jeszcze trwa.")}, 409)
            ustawienia.zapisz(biblioteka=bib or None, wyjscie=wyj)
            uruchom_zadanie("skan", skanuj_biblioteke)
            return self._json({"ok": True, "settings": opis_ustawien()})
        if self.path == "/api/wyczysc":  # usuwa z folderu wyników foldery wyników konfiguratora (ze znacznikiem)
            if STAN["running"]:
                return self._json({"error": tr("Poprzednie zadanie jeszcze trwa.")}, 409)
            importlib.reload(druk)
            usuniete, pominiete, stare = druk.wyczysc_wyjscie(ustawienia.wczytaj()["wyjscie"])
            wynik = STAN.get("result") or {}
            if wynik.get("folder") and not Path(wynik["folder"]).is_dir():
                STAN["result"] = None  # wynik ostatniego zadania właśnie zniknął – bez martwych przycisków w przeglądarce
            return self._json({"ok": True, "usuniete": usuniete, "pominiete": pominiete, "stare": stare})
        if self.path == "/api/wyjscie":  # folder na gotowe wydruki – bez skanowania biblioteki
            wyj = (dane.get("wyjscie") or "").strip().strip('"')
            ok, komunikat = ustawienia.sprawdz_wyjscie(wyj)
            if not ok:
                return self._json({"error": komunikat}, 400)
            if STAN["running"]:
                return self._json({"error": tr("Poprzednie zadanie jeszcze trwa.")}, 409)
            ustawienia.zapisz(wyjscie=wyj)
            return self._json({"ok": True, "settings": opis_ustawien()})
        if self.path == "/api/aktualizacja":
            if "wlacz" in dane:
                ustawienia.zapisz(aktualizacje=bool(dane["wlacz"]))
                return self._json(aktualizacja.sprawdz())
            if dane.get("aktualizuj"):
                return self._json(*aktualizuj())
            return self._json({"error": tr("zły JSON")}, 400)
        if self.path == "/api/wybierz_katalog":
            return self._json(*wybierz_katalog(dane.get("cel") or "biblioteka"))
        if self.path == "/api/otworz":
            # otwiera tylko folder wyniku z ostatniego zadania, katalog biblioteki albo folder na gotowe wydruki
            co = dane.get("co")
            cel = str(ustawienia.wczytaj()["biblioteka"]) if co == "biblioteka" else str(ustawienia.wczytaj()["wyjscie"]) \
                if co == "wyjscie" else (STAN.get("result") or {}).get("folder")
            if cel and Path(cel).is_dir():
                try:
                    otworz_w_systemie(cel)
                except OSError:  # np. Linux bez xdg-open
                    return self._json({"error": tr("Nie można otworzyć folderu: {dir}", dir=cel)}, 500)
                return self._json({"ok": True})
            return self._json({"error": tr("brak folderu")}, 404)
        return self._json({"error": tr("nie ma takiego adresu")}, 404)


class Serwer(ThreadingHTTPServer):
    # Na Windows SO_REUSEADDR pozwala dwóm serwerom zająć ten sam port (odpowiada wtedy stary) –
    # wyłączone, żeby drugie uruchomienie dostało błąd zamiast cicho działać obok pierwszego.
    # Na Linuksie/macOS SO_REUSEADDR tak nie działa (dwóch serwerów nie wpuści), a bez niego ponowne uruchomienie
    # tuż po zamknięciu trafia na zajęty port (TIME_WAIT) – tam jest włączone. (Jonathan Jessup, zgłoszenie nr 1)
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


def main():
    global SERWER
    sys.stdout.reconfigure(encoding="utf-8")
    url = f"http://127.0.0.1:{PORT}/konfigurator/index.html"
    try:
        srv = SERWER = Serwer((BIND, PORT), Obsluga)
    except OSError:
        print(tr("Serwer konfiguratora już działa (port {port} zajęty) – otwieram go w przeglądarce.", port=PORT))
        print(tr("Jeśli to stara wersja, zamknij jej okno konsoli i uruchom konfigurator ponownie."))
        if "--bez-przegladarki" not in sys.argv:
            webbrowser.open(url)
        return
    s = opis_ustawien()
    print(tr("Konfigurator VAULT {ver} – rawel2, Claude (Anthropic). VAULT © USSA Design ({url})", ver=WERSJA, url=USSA_URL))
    print(tr("Konfigurator VAULT: {url}", url=url))
    print(tr("Biblioteka plików: {dir}", dir=s["biblioteka"]) + ("" if s["ok"] else f"  (!) {s['message']}"))
    if not s["ok"]:
        print(tr("Wskaż folder z plikami STL w oknie konfiguratora. Pliki VAULT sprzedaje USSA Design: {url}", url=USSA_URL))
    if BIND != "127.0.0.1":
        print(tr("Uwaga: serwer nasłuchuje na {bind} (VAULT_BIND) i nie ma logowania – udostępniaj go tylko w zaufanej sieci. "
                 "Dozwolone adresy API: {hosts}", bind=BIND, hosts=", ".join(sorted(HOSTY))))
    print(tr("Zamknij to okno, aby zatrzymać serwer."))
    if "--bez-przegladarki" not in sys.argv:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    srv.server_close()
    if KONIEC["restart"]:  # macOS/Linux po aktualizacji: nowa wersja w tym samym oknie Terminala
        print(tr("Uruchamiam nową wersję…"), flush=True)
        os.execv("/bin/bash", ["bash", str(TU / "run.sh"), "--bez-przegladarki"])
    if KONIEC["kod"]:
        print(tr("Aktualizacja: instalator działa w nowym oknie, to okno się zamknie."), flush=True)
        sys.exit(KONIEC["kod"])


if __name__ == "__main__":
    main()
