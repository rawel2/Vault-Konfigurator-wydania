"""Buduje wydanie programu: dist/vault-konfigurator.zip (pliki programu) + dist/instaluj.bat i dist/install.bat
(instalator polski i angielski).

    python tools/wydanie.py 1.0.0             – tylko zbudowanie paczki do dist/
    python tools/wydanie.py 1.0.0 --publikuj  – dodatkowo wydanie v1.0.0 w publicznym repozytorium WYDANIA
                                                (kod programu do folderu konfigurator/ – tools/zrodla.py,
                                                potem gh release create; historia zostaje w prywatnym repozytorium)

Do paczki trafiają instrukcje PDF (tools/instrukcja.py) i pliki śledzone przez git (stan z HEAD – niezacommitowane zmiany są pomijane, skrypt o tym ostrzega),
bez plików potrzebnych tylko u autora (kopia.py, CLAUDE.md, .claude/, .gitignore, .gitattributes). Dochodzi wersja.txt.
Pliki STL/PDF USSA nigdy nie są częścią paczki (nie ma ich w repozytorium).
Instalator pobiera https://github.com/<repo>/releases/latest/download/vault-konfigurator.zip – działa bez logowania
tylko dla publicznego repozytorium (REPO w instaluj.bat).
"""
import io
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instrukcja  # noqa: E402  (PDF-y z docs/instrukcja_*.html)

KAT = Path(__file__).resolve().parent.parent
DIST = KAT / "dist"
POMIN = {"kopia.py", "CLAUDE.md", ".gitignore", ".gitattributes"}
POMIN_KATALOGI = ("docs/", ".github/", ".claude/")  # źródła instrukcji (w paczce są gotowe PDF-y), testy CI, umiejętności Claude
WYDANIA = "rawel2/Vault-Konfigurator-wydania"  # publiczne repozytorium: wydania i kod programu (to samo co REPO w instaluj.bat i install.bat)
INSTALATORY = ("instaluj.bat", "install.bat")  # polski i angielski instalator – ta sama logika, trzymaj je zgodne
INSTALATORY_SH = ("install.sh",)  # macOS/Linux (dwujęzyczny wg języka systemu), LF


def git(*arg, tekst=True):
    r = subprocess.run(["git", *arg], cwd=KAT, capture_output=True, check=True)
    return r.stdout.decode("utf-8") if tekst else r.stdout


def pliki_programu(commit="HEAD"):
    """Pliki programu w paczce i w publicznym repozytorium (tools/zrodla.py)."""
    return [p for p in git("ls-tree", "-r", "-z", "--name-only", commit).split("\0")
            if p and p not in POMIN and not p.startswith(POMIN_KATALOGI)]


def zbuduj(wersja):
    if git("status", "--porcelain").strip():
        print("UWAGA: są niezacommitowane zmiany – do paczki trafia stan z ostatniego commitu (HEAD).")
    commit = git("rev-parse", "--short", "HEAD").strip()
    pliki = pliki_programu()
    pdfy = [] if "--bez-pdf" in sys.argv else instrukcja.zbuduj(wersja)  # --bez-pdf: test bez Edge (np. Linux CI)
    DIST.mkdir(exist_ok=True)
    zip_ = DIST / "vault-konfigurator.zip"
    with zipfile.ZipFile(zip_, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in pliki:
            dane = git("show", f"HEAD:{p}", tekst=False)
            if p.endswith(".bat"):  # cmd.exe wymaga CRLF (z LF potrafi zgubić etykiety goto)
                dane = dane.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            elif p.endswith(".sh"):  # bash wymaga LF
                dane = dane.replace(b"\r\n", b"\n")
            z.writestr(p, dane)
        z.writestr("wersja.txt", f"{wersja} ({commit})\n")
        for pdf in pdfy:
            z.write(pdf, pdf.name)
    for bat in INSTALATORY:  # instaluj.bat (PL) i install.bat (EN) – osobne pliki wydania, CRLF
        dane = git("show", f"HEAD:{bat}", tekst=False).replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        (DIST / bat).write_bytes(dane)
    for sh in INSTALATORY_SH:  # install.sh – osobny plik wydania, LF
        (DIST / sh).write_bytes(git("show", f"HEAD:{sh}", tekst=False).replace(b"\r\n", b"\n"))
    print(f"Zbudowano {zip_} ({zip_.stat().st_size // 1024} KB, {len(pliki) + 1 + len(pdfy)} plików) i {', '.join(INSTALATORY + INSTALATORY_SH)}")
    return zip_, commit, pdfy


# stały opis wydania – najpierw po angielsku, potem po polsku (prośba użytkownika 2026-11-07: „wszędzie na początku
# język angielski, w wydaniach też”)
NOTATKI = """VAULT storage tower configurator (USSA Design) – STL file list, print estimate, 3MF plates, 3D view.
/ Konfigurator wież z pojemników VAULT (USSA Design) – lista plików STL, szacunek druku, płyty 3MF, wizualizacja 3D.

**Installation (Windows):** download `install.bat` and run it. It checks Python (offers to install it with winget),
downloads the program, installs numpy, creates a desktop shortcut and starts the configurator.
The VAULT STL files are sold by USSA Design: https://www.ussadesign.com/pages/vault – the program asks for their folder.
The program language can be switched in Settings (top right): automatic / English / Deutsch / Français / Español / 中文 / Polski.

**Instalacja (Windows):** pobierz `instaluj.bat` (instalator po polsku) i uruchom go. Instalator sprawdzi Pythona (w razie
braku zaproponuje instalację przez winget), pobierze program, zainstaluje numpy, utworzy skrót na pulpicie i uruchomi
konfigurator. Pliki STL VAULT kupisz u producenta: https://www.ussadesign.com/pages/vault – program poprosi o ich folder.

**macOS / Linux:** download `install.sh` and run it in Terminal: `bash install.sh` (or as one command:
`curl -fsSL https://github.com/rawel2/Vault-Konfigurator-wydania/releases/latest/download/install.sh | bash`).
Messages in English or Polish depending on the system language. Later start: the shortcut or `run.sh`.
/ Pobierz `install.sh` i uruchom w Terminalu: `bash install.sh` (albo jednym poleceniem jak wyżej).

Update: the “New version available” bar in the program, or run `install.bat` again (settings are kept).
/ Aktualizacja: pasek „Dostępna nowa wersja” w programie albo ponowne uruchomienie `instaluj.bat` (ustawienia zostają).

**Manual / Instrukcja:** `VAULT_manual_EN.pdf`, `VAULT_instrukcja_PL.pdf`.

Program authors / Autorzy programu: rawel2, Claude (Anthropic). VAULT, design and STL files / projekt i pliki STL © USSA Design.
Unofficial tool, not affiliated with USSA Design. / Program nieoficjalny, niepowiązany z USSA Design.
Shared with the permission of USSA Design (10/2026). / Udostępniane za zgodą USSA Design (10.2026).
Program licence / Licencja programu: MIT (excluding USSA Design materials / bez materiałów USSA Design – NOTICE.md).
"""


def publikuj(wersja, zip_, commit, pdfy):
    """Kod programu (folder konfigurator/) i wydanie trafiają do publicznego repozytorium – najpierw kod, żeby tag wydania
    wskazywał ten sam stan co paczka. Historia zostaje w prywatnym repozytorium, a w notatkach jest jego commit."""
    import zrodla  # tu, bo zrodla.py importuje ten plik
    zrodla.publikuj(wersja, commit)
    tag = f"v{wersja}"
    subprocess.run(["gh", "release", "create", tag, str(zip_), *(str(DIST / b) for b in INSTALATORY + INSTALATORY_SH), *map(str, pdfy), "-R", WYDANIA,
                    "--title", f"Konfigurator VAULT {wersja}", "--notes", NOTATKI + f"\nSource / kod: {commit}\n"],
                   cwd=KAT, check=True)
    print(f"Opublikowano wydanie {tag} ({commit}) w {WYDANIA}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    z, c, pdfy = zbuduj(sys.argv[1])
    if "--publikuj" in sys.argv:
        publikuj(sys.argv[1], z, c, pdfy)
