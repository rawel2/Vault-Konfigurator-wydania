#!/usr/bin/env python3
"""VAULT mesh check – finds STL files with mesh errors (the ones Bambu Studio asks to repair).

Checks every STL file for:
  - open edges          (an edge used by only 1 triangle – a hole in the surface),
  - non-manifold edges  (an edge shared by more than 2 triangles),
  - inconsistently oriented edges (two neighbouring triangles facing opposite ways – "flipped faces"),
  - degenerate triangles (two or three identical corners).
Vertices are merged only at exactly equal coordinates (the first step of admesh used by slicers).
For files with a few errors the counts match Bambu Studio exactly; for heavily damaged files Bambu
reports different numbers (it also merges nearby vertices), but the same files are flagged.

Usage (Python 3.9+ with numpy:  pip install numpy):
    python3 vault_mesh_check.py "/path/to/VAULT"                  – whole folder, report stl_mesh_errors.csv
    python3 vault_mesh_check.py "/path/to/VAULT" --out report.csv  – report name
    python3 vault_mesh_check.py "/path/to/VAULT" --all             – list clean files too
    python3 vault_mesh_check.py file1.stl file2.stl                – single files, result on screen
    python3 vault_mesh_check.py "/path/to/VAULT" --workers 4       – parallel processes (default 2; large files need ~2 GB each)

macOS metadata (__MACOSX folders, ._* files) is skipped.

Part of the unofficial VAULT configurator (https://github.com/rawel2/Vault-Konfigurator-wydania).
Authors: rawel2 and Claude (Anthropic). MIT licence. VAULT and its STL files © USSA Design.
"""
import argparse
import csv
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

TRIANGLE = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])


def read_triangles(path):
    """-> float32 array (N, 3, 3) of triangle corners; binary or ASCII STL."""
    size = path.stat().st_size
    with open(path, "rb") as f:
        header = f.read(84)
    n = int.from_bytes(header[80:84], "little")
    if 84 + n * 50 == size:  # binary STL
        mm = np.memmap(path, dtype=TRIANGLE, mode="r", offset=84, shape=(n,))
        v = np.array(mm["v"], dtype=np.float32)
        del mm
        return v
    text = path.read_text(errors="ignore")  # ASCII STL
    numbers = re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", text)
    return np.array(numbers, dtype=np.float32).reshape(-1, 3, 3)


def check(path):
    t0 = time.time()
    v = read_triangles(Path(path))
    triangles = len(v)
    pts = np.ascontiguousarray(v.reshape(-1, 3) + np.float32(0))  # +0 turns -0.0 into 0.0
    del v
    _, idx = np.unique(pts.view(np.dtype((np.void, 12))).ravel(), return_inverse=True)
    del pts
    nv = int(idx.max()) + 1 if len(idx) else 0
    f = idx.reshape(-1, 3).astype(np.int64)
    del idx
    degenerate_mask = (f[:, 0] == f[:, 1]) | (f[:, 1] == f[:, 2]) | (f[:, 0] == f[:, 2])
    degenerate = int(degenerate_mask.sum())
    f = f[~degenerate_mask]
    a = np.concatenate([f[:, 0], f[:, 1], f[:, 2]])
    b = np.concatenate([f[:, 1], f[:, 2], f[:, 0]])
    del f
    _, uses = np.unique(np.minimum(a, b) * nv + np.maximum(a, b), return_counts=True)
    open_edges = int((uses == 1).sum())
    non_manifold = int((uses > 2).sum())
    del uses
    _, directed = np.unique(a * nv + b, return_counts=True)  # same directed edge twice = flipped neighbour
    flipped = int((directed > 1).sum())
    return {"triangles": triangles, "open": open_edges, "non_manifold": non_manifold, "flipped": flipped,
            "degenerate": degenerate, "seconds": round(time.time() - t0, 1)}


def work(path):
    try:
        return check(path)
    except Exception as e:  # a broken file does not stop the rest
        return {"error": str(e)}


def has_errors(r):
    return bool(r.get("error") or r["open"] or r["non_manifold"] or r["flipped"])


def severity(r):
    if r.get("error"):
        return "unreadable"
    n = r["open"] + r["non_manifold"]
    return ("1 severe" if n >= 1000 else "2 major" if n >= 100 else "3 moderate" if n >= 10
            else "4 minor" if n or r["flipped"] else "ok")


def find_stl(folder):
    for p in sorted(folder.rglob("*")):
        if (p.is_file() and p.suffix.lower() == ".stl" and not p.name.startswith("._")
                and "__MACOSX" not in p.relative_to(folder).parts):
            yield p


def main():
    ap = argparse.ArgumentParser(description="Find STL files with mesh errors (open / non-manifold edges, flipped faces).")
    ap.add_argument("paths", nargs="+", help="a folder (searched recursively) or STL files")
    ap.add_argument("--out", default="stl_mesh_errors.csv", help="CSV report for a folder (default: stl_mesh_errors.csv)")
    ap.add_argument("--all", action="store_true", help="list clean files in the report too")
    ap.add_argument("--workers", type=int, default=2, help="parallel processes (default 2)")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    paths = [Path(p) for p in args.paths]
    if len(paths) == 1 and paths[0].is_dir():
        root = paths[0]
        files = list(find_stl(root))
    else:
        root, files = None, [p for p in paths if p.is_file()]
    if not files:
        sys.exit("No STL files found.")
    print(f"Checking {len(files)} STL files with {args.workers} processes...", flush=True)

    results, t0 = {}, time.time()
    with ProcessPoolExecutor(args.workers) as ex:
        jobs = {ex.submit(work, str(p)): p for p in sorted(files, key=lambda p: -p.stat().st_size)}
        for i, job in enumerate(as_completed(jobs), 1):
            p = jobs[job]
            r = results[p] = job.result()
            mark = "!" if has_errors(r) else " "
            name = p.relative_to(root).as_posix() if root else str(p)
            print(f"{mark} {i}/{len(files)} {time.time() - t0:5.0f}s {name}", flush=True)

    bad = [p for p, r in results.items() if has_errors(r)]
    if root is None:  # single files – result on screen
        for p, r in results.items():
            print(f"\n{p}\n  {severity(r)}: " + ", ".join(f"{k} {v}" for k, v in r.items() if k != "seconds"))
        return

    rows = sorted(((p, r) for p, r in results.items() if args.all or has_errors(r)),
                  key=lambda pr: (-(pr[1].get("open", 0) + pr[1].get("non_manifold", 0)), str(pr[0])))
    with open(args.out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["severity", "file name", "folder", "bad edges (open + non-manifold)", "triangles", "open edges",
                    "non-manifold edges", "inconsistently oriented edges", "degenerate triangles", "read error"])
        for p, r in rows:
            folder = p.parent.relative_to(root).as_posix()
            w.writerow([severity(r), p.name, folder, r.get("open", 0) + r.get("non_manifold", 0), r.get("triangles", ""),
                        r.get("open", ""), r.get("non_manifold", ""), r.get("flipped", ""), r.get("degenerate", ""),
                        r.get("error", "")])
    counts = {}
    for p in bad:
        counts[severity(results[p])] = counts.get(severity(results[p]), 0) + 1
    print(f"\nFiles with mesh errors: {len(bad)} of {len(files)}  {dict(sorted(counts.items()))}")
    print(f"Report: {Path(args.out).resolve()}")


if __name__ == "__main__":
    main()
