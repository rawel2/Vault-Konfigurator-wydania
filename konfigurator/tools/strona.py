"""Wersja online konfiguratora (podgląd) na GitHub Pages publicznego repozytorium wydań.

    python tools/strona.py 1.1.39              – buduje stronę w dist/strona (stan z HEAD)
    python tools/strona.py 1.1.39 --publikuj   – dodatkowo wypycha ją do gałęzi gh-pages repozytorium WYDANIA
                                                 i włącza GitHub Pages (https://rawel2.github.io/Vault-Konfigurator-wydania/)

Strona to same pliki przeglądarki (index.html, skrypty, dane katalog.js/dane_druku.js/drukarki.js/tlumaczenia.js) –
bez serwera w Pythonie i bez plików USSA (katalog.js ma tylko nazwy plików i wymiary, jak w paczce wydania). index.html
dostaje window.VAULT_WEB = { wersja } – tryb online (WEB w index.html): funkcje serwera pokazują „pobierz program”.
Podgląd lokalny: python -m http.server -d dist/strona 8771 --bind 127.0.0.8 (albo ?web w adresie zwykłego konfiguratora).
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KAT = Path(__file__).resolve().parent.parent
DIST = KAT / "dist" / "strona"
WYDANIA = "rawel2/Vault-Konfigurator-wydania"
GALAZ = "gh-pages"
PLIKI = ("index.html", "katalog.js", "dane_druku.js", "drukarki.js", "tlumaczenia.js", "filamenty.js", "wizualizacja.js", "pojemniki.js",
         "przegrodki.js", "etykiety.js", "logo.js", "pegboard.js", "skladanie.js", "kreator.js", "LICENSE", "NOTICE.md")
ZNACZNIK = "<script>\n  // pliki z danymi"  # przed wczytaniem danych – window.VAULT_WEB musi być gotowe przed głównym skryptem
AUTOR = ["-c", "user.name=rawel2", "-c", "user.email=13750442+rawel2@users.noreply.github.com"]


def git(*arg, cwd=KAT, tekst=True):
    r = subprocess.run(["git", *arg], cwd=cwd, capture_output=True, check=True)
    return r.stdout.decode("utf-8") if tekst else r.stdout


def zbuduj(wersja):
    if git("status", "--porcelain").strip():
        print("UWAGA: są niezacommitowane zmiany – na stronę trafia stan z ostatniego commitu (HEAD).")
    commit = git("rev-parse", "--short", "HEAD").strip()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    for f in PLIKI:
        dane = git("show", f"HEAD:{f}", tekst=False)
        if f == "index.html":
            t = dane.decode("utf-8")
            assert t.count(ZNACZNIK) == 1, "nie znaleziono miejsca na window.VAULT_WEB w index.html"
            web = json.dumps({"wersja": wersja, "commit": commit}, ensure_ascii=False)
            t = t.replace(ZNACZNIK, f"<script>window.VAULT_WEB = {web};</script>\n" + ZNACZNIK)
            dane = t.encode("utf-8")
        (DIST / f).write_bytes(dane)
    (DIST / ".nojekyll").write_bytes(b"")  # bez przetwarzania przez Jekyll – pliki 1:1
    print(f"Strona {wersja} ({commit}) w {DIST} – {len(PLIKI)} plików")
    return commit


def publikuj(wersja, commit):
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "wydania"
        subprocess.run(["gh", "repo", "clone", WYDANIA, str(repo), "--", "-q"], check=True)
        jest = subprocess.run(["git", "ls-remote", "--exit-code", "--heads", "origin", GALAZ], cwd=repo, capture_output=True).returncode == 0
        if jest:
            git("fetch", "-q", "origin", GALAZ, cwd=repo)
            git("checkout", "-q", "-B", GALAZ, f"origin/{GALAZ}", cwd=repo)
        else:
            git("checkout", "-q", "--orphan", GALAZ, cwd=repo)
        for p in repo.iterdir():  # cała zawartość gałęzi = strona
            if p.name == ".git":
                continue
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        for p in DIST.iterdir():
            shutil.copy2(p, repo / p.name)
        git("add", "-A", cwd=repo)
        if not git("status", "--porcelain", cwd=repo).strip():
            print("Strona bez zmian – nic do wypchnięcia.")
        else:
            git(*AUTOR, "commit", "-q", "-m", f"Strona online {wersja} ({commit})", cwd=repo)
            git("push", "-q", "origin", GALAZ, cwd=repo)
            print(f"Wypchnięto gałąź {GALAZ} w {WYDANIA}")
    # GitHub Pages z gałęzi gh-pages (raz – potem tylko kolejne wypchnięcia). GitHub zwykle włącza Pages sam po pierwszym
    # wypchnięciu gałęzi gh-pages – wtedy POST zwraca 409 „already enabled” (2026-11-06)
    if subprocess.run(["gh", "api", f"repos/{WYDANIA}/pages"], capture_output=True).returncode != 0:
        r = subprocess.run(["gh", "api", "-X", "POST", f"repos/{WYDANIA}/pages", "-f", f"source[branch]={GALAZ}", "-f", "source[path]=/"],
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0 and "already enabled" not in (r.stdout + r.stderr):
            raise SystemExit(f"Nie udało się włączyć GitHub Pages: {r.stdout}{r.stderr}")
        print("Włączono GitHub Pages")
    adres = json.loads(subprocess.run(["gh", "api", f"repos/{WYDANIA}/pages"], capture_output=True, check=True).stdout).get("html_url")
    print(f"Adres strony: {adres} (pierwsza publikacja – zwykle do kilku minut)")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        print(__doc__)
        sys.exit(1)
    wersja = sys.argv[1]
    commit = zbuduj(wersja)
    if "--publikuj" in sys.argv:
        publikuj(wersja, commit)


if __name__ == "__main__":
    main()
