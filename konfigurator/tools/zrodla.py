"""Kod źródłowy programu w publicznym repozytorium wydań (folder konfigurator/ na gałęzi main).

    python tools/zrodla.py 1.1.54                      – podgląd: co by się zmieniło (nic nie wypycha)
    python tools/zrodla.py 1.1.54 --publikuj           – commit i push do repozytorium WYDANIA
    python tools/zrodla.py 1.1.53 --commit 1702f15 …   – stan z podanego commitu zamiast HEAD

Woła go tools/wydanie.py --publikuj przed utworzeniem wydania, więc tag vX.Y.Z wskazuje commit z tym samym kodem co paczka.
Trafiają tam dokładnie pliki programu z paczki (wydanie.pliki_programu – bez CLAUDE.md, .claude/, docs/, .github/, kopia.py)
oraz .gitignore i .gitattributes (końce linii .bat/.sh); bez historii prywatnego repozytorium i bez plików STL/PDF USSA.
Folder jest za każdym razem zastępowany, dlatego skrypt przerywa, gdy ktoś zmienił go w publicznym repozytorium (np. scalony
pull request) – taką zmianę najpierw przenieś do prywatnego repozytorium, potem uruchom z --nadpisz-zmiany.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wydanie import KAT, WYDANIA, pliki_programu  # noqa: E402

FOLDER = "konfigurator"  # osobny folder – w głównym jest README repozytorium wydań (inne niż README programu)
DODATKOWE = [".gitattributes", ".gitignore"]
TYTUL = "Source code / kod źródłowy "  # po tym tytule skrypt poznaje własne commity
AUTOR = ["-c", "user.name=rawel2", "-c", "user.email=13750442+rawel2@users.noreply.github.com"]


def git(*arg, cwd=KAT, tekst=True):
    r = subprocess.run(["git", "-c", "core.quotepath=off", *arg], cwd=cwd, capture_output=True)
    if r.returncode:
        raise SystemExit(f"git {' '.join(arg)}: {(r.stderr or r.stdout).decode('utf-8', 'replace')}")
    return r.stdout.decode("utf-8") if tekst else r.stdout


def drzewo(cwd, ref, przedrostek=""):
    """{ścieżka: (tryb, skrót pliku)} – ten sam skrót = ta sama zawartość."""
    wynik = {}
    for w in git("ls-tree", "-r", "-z", ref, cwd=cwd).split("\0"):
        if w:
            opis, p = w.split("\t", 1)
            if p.startswith(przedrostek):
                tryb, _, skrot = opis.split()
                wynik[p[len(przedrostek):]] = (tryb, skrot)
    return wynik


def publikuj(wersja, commit="HEAD", wypchnij=True, nadpisz=False):
    commit = git("rev-parse", "--short", commit).strip()
    zrodlo = drzewo(KAT, commit)
    pliki = pliki_programu(commit) + [p for p in DODATKOWE if p in zrodlo]
    zle = [p for p in pliki if p.lower().endswith((".stl", ".stp", ".step", ".3mf", ".pdf", ".3dm"))]
    if zle:
        raise SystemExit(f"Pliki, których nie wolno publikować: {zle}")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        repo = Path(tmp) / "wydania"
        subprocess.run(["gh", "repo", "clone", WYDANIA, str(repo), "--", "-q"], check=True)
        git("config", "core.autocrlf", "false", cwd=repo)
        ostatni = git("log", "-1", "--format=%s", "--", FOLDER, cwd=repo).strip()
        if ostatni and not ostatni.startswith(TYTUL) and not nadpisz:
            raise SystemExit(f"Folder {FOLDER}/ w {WYDANIA} zmienił ktoś inny („{ostatni}”) – przenieś zmianę do prywatnego "
                             "repozytorium, potem uruchom z --nadpisz-zmiany.")
        cel = repo / FOLDER
        if cel.exists():
            shutil.rmtree(cel)
        for p in pliki:
            (cel / p).parent.mkdir(parents=True, exist_ok=True)
            (cel / p).write_bytes(git("show", f"{commit}:{p}", tekst=False))
        git("add", "-A", "-f", FOLDER, cwd=repo)
        for p in pliki:
            if zrodlo[p][0] == "100755":  # skrypty .sh – bit wykonywalności (Windows go nie zapisuje)
                git("update-index", "--chmod=+x", f"{FOLDER}/{p}", cwd=repo)
        if not git("diff", "--cached", "--name-only", cwd=repo).strip():  # nie status – pokazuje też końce linii .bat na dysku
            print("Kod źródłowy bez zmian – nic do wypchnięcia.")
            return
        git(*AUTOR, "commit", "-q", "-m", f"{TYTUL}{wersja} ({commit})", cwd=repo)
        nowe = drzewo(repo, "HEAD", FOLDER + "/")
        if nowe != {p: zrodlo[p] for p in pliki}:
            raise SystemExit("Pliki w publicznym repozytorium różnią się od źródłowych – nic nie wypchnięto.")
        print(git("show", "--shortstat", "--format=%an <%ae>%n%s", "HEAD", cwd=repo).strip())
        print(f"{len(pliki)} plików, zawartość zgodna z {commit}")
        if wypchnij:
            git("push", "-q", "origin", "HEAD:main", cwd=repo)
            print(f"Wypchnięto {git('rev-parse', '--short', 'HEAD', cwd=repo).strip()} do {WYDANIA} ({FOLDER}/)")
        else:
            print("Podgląd – nic nie wypchnięto (dodaj --publikuj).")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    c = sys.argv[sys.argv.index("--commit") + 1] if "--commit" in sys.argv else "HEAD"
    publikuj(sys.argv[1], c, "--publikuj" in sys.argv, "--nadpisz-zmiany" in sys.argv)
