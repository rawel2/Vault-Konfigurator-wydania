#! python3
"""Poprawka części, których rhino_eksport.py nie wyeksportował do STEP – uruchamiany W RHINO 8/9 (`_ScriptEditor` → F5).

Przyczyna (2026-11-25): wszystkie 60 takich brył jest w modelu USSA niepoprawnych (zdegenerowana krawędź „Line points
are coincident”, szew bez znacznika iso). Rhino nie dodaje niepoprawnej bryły do dokumentu (AddBrep → pusty Guid),
więc eksport STEP nie miał czego zaznaczyć, a STL powstał z siatek pojedynczych ścian (57 z 60 z otwartymi krawędziami).

Skrypt pyta o mapę (rhino_mapa.py) i folder biblioteki z eksportu (np. D:\\3d\\pojemniki\\vault5). Dla każdej części
z mapy bez pliku w <folder>_STEP: naprawa bryły (Repair, a gdy to nie wystarczy – złożenie na nowo z kopii ścian),
eksport STEP do <folder>_STEP oraz nowy STL (siatka całego obiektu, jak w rhino_eksport.py) do <folder>_poprawki
(ta sama ścieżka co w bibliotece – istniejących plików nie nadpisuje). Dziennik: <folder>_STEP\\step_uzupelnij.csv
z komunikatami Rhino. Model w Rhino nie jest zmieniany. Esc przerywa.
"""
import csv
import json
import math
import os
import struct
import time

import Rhino
import rhinoscriptsyntax as rs
import scriptcontext as sc
import System

USTAWIENIA_SIATKI = {  # jak w rhino_eksport.py
    "Tolerance": 0.01, "GridAngle": math.radians(20), "GridAspectRatio": 6.0, "MinimumEdgeLength": 0.0001,
    "MaximumEdgeLength": 0.0, "RefineGrid": True, "JaggedSeams": False, "SimplePlanes": False, "GridMinCount": 0,
    "ClosedObjectPostProcess": True,
}


def parametry_siatki():
    mp = Rhino.Geometry.MeshingParameters()
    for k, v in USTAWIENIA_SIATKI.items():
        try:
            setattr(mp, k, v)
        except Exception:
            pass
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


def napraw(b, tol):
    """Repair, a gdy bryła dalej niepoprawna – złożenie na nowo z kopii ścian (JoinBreps): niepoprawna ściana
    najpierw naprawiana osobno (Repair), dopiero potem pomijana; dziury po pominiętych płaskich ścianach zamykane
    (CapPlanarHoles). 2026-11-25, przebieg 2: samo pomijanie 1–4 niepoprawnych ścian dawało bryły z dziurami
    (50 z 60, STL 68–245 otwartych krawędzi)."""
    c = b.DuplicateBrep()
    c.Repair(tol)
    if c.IsValid:
        return c, "Repair"
    sciany, naprawione, pominiete = [], 0, 0
    for i in range(b.Faces.Count):
        f = b.Faces[i].DuplicateFace(False)
        if f is not None and not f.IsValid:
            f.Repair(tol)
            if f.IsValid:
                naprawione += 1
        if f is not None and f.IsValid:
            sciany.append(f)
        else:
            pominiete += 1
    najl = None
    for t in (tol, 10 * tol):
        j = Rhino.Geometry.Brep.JoinBreps(sciany, t)
        if not j:
            continue
        for k in j:
            if k.IsValid and not k.IsSolid:
                k2 = k.CapPlanarHoles(t)
                if k2 is not None and k2.IsValid and k2.IsSolid:
                    k = k2
            ocena = (len(j) == 1 and k.IsValid, k.IsSolid, k.Faces.Count)
            if k.IsValid and (najl is None or ocena > najl[0]):
                najl = (ocena, k, t, len(j))
        if najl and najl[0][0] and najl[0][1]:
            break
    if najl is None:
        return None, "nie udało się naprawić (pominięte ściany %d z %d)" % (pominiete, b.Faces.Count)
    (_, zamk, nf), k, t, kaw = najl
    return k, "JoinBreps (ściany naprawione %d, pominięte %d z %d; kawałków %d; tol %g; ścian po %d)" % (
        naprawione, pominiete, b.Faces.Count, kaw, t, nf)


def main():
    mapa_plik = rs.OpenFileName("Mapa (JSON z rhino_mapa.py)", "JSON (*.json)|*.json||")
    if not mapa_plik:
        return
    with open(mapa_plik, encoding="utf-8") as f:
        mapa = json.load(f)
    cel = rs.BrowseForFolder(message="Folder biblioteki z eksportu (np. vault5) – STEP są w <folder>_STEP")
    if not cel:
        return
    cel = cel.rstrip("\\/")
    # STEP z eksportu w <folder>_STEP; poprawki zawsze do NOWYCH folderów <folder>_poprawkiN(_STEP) – nic nie nadpisuje
    stary_step = cel + "_STEP"
    dziennik = os.path.join(stary_step, "step_uzupelnij.csv")
    ostatni = {}
    if os.path.exists(dziennik):
        with open(dziennik, encoding="utf-8-sig") as f:
            for w in csv.reader(f, delimiter=";"):
                if w and not w[0].startswith("plik"):
                    ostatni[w[0]] = w
    zle_wczesniej = {k for k, w in ostatni.items()
                     if len(w) < 4 or w[3] != "True" or not w[1].startswith("STEP ok")}
    nr = 1
    while os.path.exists("%s_poprawki%s" % (cel, nr if nr > 1 else "")):
        nr += 1
    stl_cel = "%s_poprawki%s" % (cel, nr if nr > 1 else "")
    step_cel = stl_cel + "_STEP"
    brak = [p for p in mapa["pliki"]
            if p["plik"] in zle_wczesniej
            or not os.path.exists(os.path.join(stary_step, os.path.splitext(p["plik"])[0] + ".stp"))]
    Rhino.RhinoApp.WriteLine("Brakujących STEP: %d" % len(brak))
    if not brak:
        rs.MessageBox("Wszystkie STEP są.")
        return
    Rhino.RhinoApp.WriteLine("Wczytuję model %s …" % mapa["model"])
    Rhino.RhinoApp.Wait()
    f3 = Rhino.FileIO.File3dm.Read(mapa["model"])
    potrzebne = {str(p["id"]).lower() for p in brak}
    geometria = {}
    for o in f3.Objects:
        k = str(o.Attributes.ObjectId).lower()
        if k in potrzebne:
            geometria[k] = o.Geometry
    doc = Rhino.RhinoDoc.ActiveDoc
    tol = doc.ModelAbsoluteTolerance
    mp = parametry_siatki()
    nagr = doc.UndoRecordingEnabled
    doc.UndoRecordingEnabled = False
    ok = zle = 0
    Rhino.RhinoApp.WriteLine("Do poprawy: %d → %s, %s" % (len(brak), stl_cel, step_cel))
    with open(dziennik, "a", newline="", encoding="utf-8-sig") as log:
        zap = csv.writer(log, delimiter=";")
        zap.writerow(["plik (folder %s)" % os.path.basename(stl_cel), "wynik", "naprawa", "zamknięta", "STL trójkąty", "otwartych krawędzi", "s",
                      "komunikaty Rhino"])
        for i, p in enumerate(brak, 1):
            if sc.escape_test(False):
                break
            t1 = time.time()
            sciezka = os.path.join(step_cel, os.path.splitext(p["plik"])[0] + ".stp")
            g = geometria.get(str(p["id"]).lower())
            if g is None:
                zap.writerow([p["plik"], "brak obiektu w modelu"])
                continue
            if isinstance(g, Rhino.Geometry.Extrusion):
                g = g.ToBrep(True)
            b0 = g.DuplicateBrep()
            b0.Transform(przeksztalcenie(p["macierz"]))
            b, naprawa = (b0, "niepotrzebna") if b0.IsValid else napraw(b0, tol)
            if b is None:
                zle += 1
                zap.writerow([p["plik"], "bryła niepoprawna", naprawa, b0.IsSolid])
                log.flush()
                continue
            gid = doc.Objects.AddBrep(b)
            if gid == System.Guid.Empty:
                zle += 1
                zap.writerow([p["plik"], "Rhino nie dodał bryły", naprawa, b.IsSolid])
                log.flush()
                continue
            n = otw = ""
            try:
                obj = doc.Objects.FindId(gid)
                # STL – siatka całego obiektu (jak rhino_eksport.py), do osobnego folderu
                lista = System.Collections.Generic.List[Rhino.DocObjects.RhinoObject]()
                lista.Add(obj)
                wynik = Rhino.DocObjects.RhinoObject.MeshObjects(lista, mp)
                if wynik[0] == Rhino.Commands.Result.Success and wynik[1]:
                    m = Rhino.Geometry.Mesh()
                    for x in wynik[1]:
                        m.Append(x)
                    m.Vertices.CombineIdentical(True, True)
                    m.Faces.CullDegenerateFaces()
                    m.Compact()
                    nk = m.GetNakedEdges()
                    otw = 0 if nk is None else len(nk)
                    dst = os.path.join(stl_cel, p["plik"])
                    if not os.path.exists(dst):
                        n = zapisz_stl(dst, m)
                # STEP
                os.makedirs(os.path.dirname(sciezka), exist_ok=True)
                doc.Objects.UnselectAll()
                doc.Objects.Select(gid)
                Rhino.RhinoApp.ClearCommandHistoryWindow()
                Rhino.RhinoApp.RunScript('_-Export "%s" _Enter' % sciezka, True)
                hist = Rhino.RhinoApp.CommandHistoryWindowText or ""
            finally:
                doc.Objects.UnselectAll()
                doc.Objects.Delete(gid, True)
            jest = os.path.exists(sciezka)
            ok += jest
            zle += not jest
            komunikaty = " | ".join(x.strip() for x in hist.splitlines() if x.strip())[:1000]
            zap.writerow([p["plik"], "STEP ok" if jest else "STEP nie powstał", naprawa, b.IsSolid, n, otw,
                          round(time.time() - t1, 1), "" if jest else komunikaty])
            log.flush()
            Rhino.RhinoApp.WriteLine("%d/%d %s: %s, %s" % (i, len(brak), p["plik"], "ok" if jest else "BRAK", naprawa))
            Rhino.RhinoApp.Wait()
    doc.UndoRecordingEnabled = nagr
    rs.MessageBox("Gotowe: STEP powstało %d, nie powstało %d.\nSTL: %s\nDziennik: %s" % (ok, zle, stl_cel, dziennik))


main()
