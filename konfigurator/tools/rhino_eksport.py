#! python3
"""Eksport biblioteki VAULT z modelu Rhino do STL – uruchamiany W RHINO 8/9 (Python 3).

Uruchomienie w Rhino: polecenie `_ScriptEditor` → Otwórz ten plik → Uruchom (albo `_RunPythonScript` i wskaż plik).
Model jest czytany z pliku .3dm podanego w mapie (nie musi być otwarty w Rhino).
Skrypt pyta o:
  1. mapę z tools/rhino_mapa.py (JSON: plik biblioteki USSA → id obiektu w modelu + macierz 4×4),
  2. folder wyjściowy (nowa, pusta biblioteka – np. D:\\3d\\pojemniki\\vault4_rhino).
Dla każdej pozycji mapy: kopia bryły → przekształcenie z mapy (orientacja jak w pliku USSA, środek bryły otaczającej
w 0,0,0 – STL zapisuje float32, daleko od zera traci dokładność) → siatka (ustawienia jak ręczny eksport sprawdzony
2026-11-24: odległość od powierzchni 0,01 mm, kąt 20°, proporcja 6, min. krawędź 0,0001 mm, udoskonalanie, BEZ
postrzępionych szwów – siatka szczelna) → binarny STL pod tą samą ścieżką co w bibliotece USSA. Pliki biblioteki
bez pozycji w mapie (np. starsze wersje części, PDF-y, obrazki) są kopiowane z oryginału bez zmian, *.stlbak pomijane.
Model w Rhino nie jest zmieniany. Esc przerywa. Dziennik: <folder>\\rhino_eksport.csv (wznowienie pomija pliki z
dziennika, które już istnieją).

Pliki USSA – tylko na własny użytek (licencja), nie do udostępniania.
"""
import csv
import json
import math
import os
import shutil
import struct
import time

import Rhino
import rhinoscriptsyntax as rs
import scriptcontext as sc
import System

USTAWIENIA_SIATKI = {
    "Tolerance": 0.01,            # maks. odległość krawędzi siatki od powierzchni (mm)
    "GridAngle": math.radians(20),
    "GridAspectRatio": 6.0,
    "MinimumEdgeLength": 0.0001,
    "MaximumEdgeLength": 0.0,
    "RefineGrid": True,
    "JaggedSeams": False,         # „Postrzępione szwy” odznaczone – szczelna siatka
    "SimplePlanes": False,
    "GridMinCount": 0,
    "ClosedObjectPostProcess": True,  # jak eksport STL z Rhino: zamknięta bryła → zamknięta siatka
}


def parametry_siatki():
    mp = Rhino.Geometry.MeshingParameters()
    for k, v in USTAWIENIA_SIATKI.items():
        try:
            setattr(mp, k, v)
        except Exception:
            Rhino.RhinoApp.WriteLine("  (brak ustawienia %s w tej wersji Rhino)" % k)
    return mp


def przeksztalcenie(M):
    t = Rhino.Geometry.Transform(1.0)
    for i in range(4):
        for j in range(4):
            setattr(t, "M%d%d" % (i, j), float(M[i][j]))
    return t


def zapisz_stl(sciezka, mesh, naglowek=b"VAULT z modelu Rhino"):
    mesh.Faces.ConvertQuadsToTriangles()
    v = list(mesh.Vertices.ToFloatArray())
    f = list(mesh.Faces.ToIntArray(True))
    n = len(f) // 3
    os.makedirs(os.path.dirname(sciezka), exist_ok=True)
    with open(sciezka, "wb") as out:
        out.write(naglowek.ljust(80, b"\0"))
        out.write(struct.pack("<I", n))
        for k in range(n):
            a, b, c = f[3 * k], f[3 * k + 1], f[3 * k + 2]
            ax, ay, az = v[3 * a], v[3 * a + 1], v[3 * a + 2]
            bx, by, bz = v[3 * b], v[3 * b + 1], v[3 * b + 2]
            cx, cy, cz = v[3 * c], v[3 * c + 1], v[3 * c + 2]
            ux, uy, uz = bx - ax, by - ay, bz - az
            wx, wy, wz = cx - ax, cy - ay, cz - az
            nx, ny, nz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
            d = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            out.write(struct.pack("<12fH", nx / d, ny / d, nz / d, ax, ay, az, bx, by, bz, cx, cy, cz, 0))
    return n


def siatka(g, M, mp):
    """g – geometria obiektu z modelu -> (siatka albo None, opis problemu)."""
    if isinstance(g, Rhino.Geometry.Extrusion):
        g = g.ToBrep(True)
    if not isinstance(g, Rhino.Geometry.Brep):
        return None, "geometria to %s, nie Brep" % type(g).__name__
    b = g.DuplicateBrep()
    if not b.Transform(przeksztalcenie(M)):  # przed siatkowaniem – siatka powstaje już przy zerze
        return None, "Transform się nie udał"
    # najpierw tak jak eksport STL z Rhino: siatka całego obiektu (MeshObjects – domyka szwy zamkniętej bryły);
    # kopia bryły na chwilę w dokumencie, potem usuwana (bez zapisu w historii cofania)
    m = siatka_obiektu(b, mp)
    if m is not None:
        return m, ""
    czesci = Rhino.Geometry.Mesh.CreateFromBrep(b, mp)
    if not czesci:
        czesci = Rhino.Geometry.Mesh.CreateFromBrep(b, Rhino.Geometry.MeshingParameters.Default)
        if not czesci:
            return None, "CreateFromBrep zwrócił pustą listę (także z ustawieniami domyślnymi)"
    m = Rhino.Geometry.Mesh()
    for c in czesci:
        m.Append(c)
    # siatki ścian osobno – wspólne krawędzie mają punkty różniące się o ułamki tysięcznych mm (pierwsza próba:
    # 0–633 otwartych krawędzi); łączenie pokrywających się wierzchołków i usunięcie zdegenerowanych trójkątów
    m.Vertices.CombineIdentical(True, True)
    m.Faces.CullDegenerateFaces()
    m.Compact()
    return m, ""


def siatka_obiektu(b, mp):
    doc = Rhino.RhinoDoc.ActiveDoc
    if doc is None:
        return None
    nagr = doc.UndoRecordingEnabled
    doc.UndoRecordingEnabled = False
    gid = doc.Objects.AddBrep(b)
    try:
        obj = doc.Objects.FindId(gid)
        if obj is None:
            return None
        lista = System.Collections.Generic.List[Rhino.DocObjects.RhinoObject]()
        lista.Add(obj)
        wynik = Rhino.DocObjects.RhinoObject.MeshObjects(lista, mp)
        rc, siatki = wynik[0], wynik[1]
        if rc != Rhino.Commands.Result.Success or not siatki:
            return None
        m = Rhino.Geometry.Mesh()
        for x in siatki:
            m.Append(x)
        m.Vertices.CombineIdentical(True, True)
        m.Faces.CullDegenerateFaces()
        m.Compact()
        STATYSTYKA["MeshObjects"] += 1
        if STEP_PLIK[0]:  # przy okazji – ta sama bryła (orientacja USSA, środek w 0,0,0) do STEP poleceniem Eksportuj
            eksport_step(doc, obj, STEP_PLIK[0])
        return m
    except Exception as e:
        Rhino.RhinoApp.WriteLine("  MeshObjects niedostępne (%s) – siatka ścian" % e)
        return None
    finally:
        doc.Objects.Delete(gid, True)
        doc.UndoRecordingEnabled = nagr


STATYSTYKA = {"MeshObjects": 0, "STEP": 0, "STEP błędy": 0}
STEP_PLIK = [None]  # ścieżka STEP dla bieżącej części (None – bez STEP)


def eksport_step(doc, obj, sciezka):
    """Eksport zaznaczonej kopii bryły do STEP (ustawienia STEP – ostatnio używane w Rhino; Enter je przyjmuje)."""
    os.makedirs(os.path.dirname(sciezka), exist_ok=True)
    doc.Objects.UnselectAll()
    obj.Select(True)
    Rhino.RhinoApp.RunScript('_-Export "%s" _Enter' % sciezka, False)
    doc.Objects.UnselectAll()
    if os.path.exists(sciezka):
        STATYSTYKA["STEP"] += 1
    else:
        STATYSTYKA["STEP błędy"] += 1
        Rhino.RhinoApp.WriteLine("  STEP nie powstał: %s" % sciezka)


def otwarte_krawedzie(m):
    nk = m.GetNakedEdges()
    return 0 if nk is None else len(nk)


def main():
    mapa_plik = rs.OpenFileName("Mapa z rhino_mapa.py", "JSON (*.json)|*.json||")
    if not mapa_plik:
        return
    mapa = json.load(open(mapa_plik, encoding="utf-8"))
    biblioteka = mapa["biblioteka"]
    cel = rs.BrowseForFolder(message="Folder wyjściowy (nowa biblioteka)")
    if not cel:
        return
    if os.path.normcase(os.path.abspath(cel)) == os.path.normcase(os.path.abspath(biblioteka)):
        rs.MessageBox("Folder wyjściowy nie może być oryginalną biblioteką.")
        return
    # 6 = Tak, 7 = Nie (okno Tak/Nie) – „Nie” do próby na małej mapie (bez kopiowania całej biblioteki)
    kopiuj_reszte = rs.MessageBox("Skopiować też pliki biblioteki spoza mapy (starsze wersje części, PDF-y, obrazki)? "
                                  "Tak – pełna biblioteka do skanowania w konfiguratorze. Nie – tylko pliki z modelu.", 4) == 6
    # STEP obok (osobny folder z tym samym układem podfolderów – konfigurator skanuje tylko bibliotekę STL)
    step_cel = None
    if rs.MessageBox("Zapisać też STEP każdej części z modelu (do edycji w CAD)?\n"
                     "Folder: %s_STEP" % cel.rstrip("\\/"), 4) == 6:
        step_cel = cel.rstrip("\\/") + "_STEP"
    dziennik = os.path.join(cel, "rhino_eksport.csv")
    zrobione = set()
    if os.path.exists(dziennik):
        with open(dziennik, encoding="utf-8-sig") as f:
            zrobione = {w["plik"] for w in csv.DictReader(f, delimiter=";")
                        if w.get("źródło") == "rhino" and "otwartych krawędzi 0" in (w.get("uwagi") or "")
                        and os.path.exists(os.path.join(cel, w["plik"]))}
    nowy = not os.path.exists(dziennik)
    log = open(dziennik, "a", newline="", encoding="utf-8-sig")
    zap = csv.writer(log, delimiter=";")
    if nowy:
        zap.writerow(["plik", "źródło", "trójkąty", "s", "uwagi"])
    mp = parametry_siatki()
    # model czytany wprost z pliku .3dm (ścieżka w mapie) – niezależnie od tego, co jest otwarte w Rhino
    # (w pierwszej próbie edytor skryptów widział pusty dokument: „Model: None, obiektów: 0”)
    model = mapa.get("model")
    if not model or not os.path.exists(model):
        model = rs.OpenFileName("Model Rhino (.3dm)", "Rhino (*.3dm)|*.3dm||")
        if not model:
            return
    Rhino.RhinoApp.WriteLine("Wczytuję model %s …" % model)
    Rhino.RhinoApp.Wait()
    f3 = Rhino.FileIO.File3dm.Read(model)
    if f3 is None:
        rs.MessageBox("Nie udało się wczytać modelu %s" % model)
        return
    potrzebne = {str(p["id"]).lower() for p in mapa["pliki"]}
    geometria = {}
    for o in f3.Objects:
        k = str(o.Attributes.ObjectId).lower()
        if k in potrzebne:
            geometria[k] = o.Geometry
    Rhino.RhinoApp.WriteLine("Model: %d obiektów, z mapy znaleziono %d z %d" % (len(f3.Objects), len(geometria), len(potrzebne)))
    z_mapy = {p["plik"]: p for p in mapa["pliki"]}
    wszystkie = []
    for kat, _, pliki in os.walk(biblioteka):
        for nazwa in pliki:
            rel = os.path.relpath(os.path.join(kat, nazwa), biblioteka).replace("\\", "/")
            if not nazwa.lower().endswith(".stlbak") and (kopiuj_reszte or rel in z_mapy):
                wszystkie.append(rel)
    wszystkie.sort()
    t0 = time.time()
    eksport = kopie = bledy = 0
    for i, rel in enumerate(wszystkie, 1):
        if sc.escape_test(False):
            Rhino.RhinoApp.WriteLine("Przerwano (Esc).")
            break
        if rel in zrobione:
            continue
        dst = os.path.join(cel, rel)
        t1 = time.time()
        poz = z_mapy.get(rel)
        if poz is not None:
            m, problem = None, ""
            try:
                g = geometria.get(str(poz["id"]).lower())
                STEP_PLIK[0] = os.path.join(step_cel, os.path.splitext(rel)[0] + ".stp") if step_cel else None
                if g is None:
                    problem = "nie ma obiektu o id %s w modelu" % poz["id"]
                else:
                    m, problem = siatka(g, poz["macierz"], mp)
            except Exception as e:
                problem = "wyjątek: %s" % e
            if m is not None:
                otw = otwarte_krawedzie(m)
                n = zapisz_stl(dst, m)
                zap.writerow([rel, "rhino", n, round(time.time() - t1, 1),
                              "p95 %.3f mm; siatka zamknięta %s, otwartych krawędzi %d" % (poz["p95_mm"], m.IsClosed, otw)])
                eksport += 1
                Rhino.RhinoApp.WriteLine("[%d/%d] %s – z modelu (%d trójkątów, otwartych krawędzi %d)" % (i, len(wszystkie), rel, n, otw))
                log.flush()
                Rhino.RhinoApp.Wait()
                continue
            bledy += 1
            uwaga = problem + " – kopia oryginału"
            Rhino.RhinoApp.WriteLine("[%d/%d] %s – PROBLEM: %s" % (i, len(wszystkie), rel, problem))
        else:
            uwaga = "brak w mapie – kopia oryginału" if rel.lower().endswith(".stl") else ""
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(biblioteka, rel), dst)
        zap.writerow([rel, "kopia", "", round(time.time() - t1, 1), uwaga])
        kopie += 1
        log.flush()
    log.close()
    tekst = "Gotowe w %.0f min: z modelu %d (siatka obiektu Rhino: %d), kopie %d, problemy %d, STEP %d (nieudane %d). Dziennik: %s" % (
        (time.time() - t0) / 60, eksport, STATYSTYKA["MeshObjects"], kopie, bledy, STATYSTYKA["STEP"], STATYSTYKA["STEP błędy"], dziennik)
    Rhino.RhinoApp.WriteLine(tekst)
    rs.MessageBox(tekst)


main()
