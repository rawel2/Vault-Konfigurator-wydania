VAULT mesh check
================

A small script that finds STL files with mesh errors - the files for which Bambu Studio shows
"Error: ... non-manifold edges" / "flipped faces ... (Repair)".

For each STL file it counts:
  - open edges          - an edge used by only one triangle (a hole in the surface)
  - non-manifold edges  - an edge shared by more than two triangles
  - inconsistently oriented edges - neighbouring triangles facing opposite ways ("flipped faces")
  - degenerate triangles - triangles with two or three identical corners

For files with a few errors the numbers match Bambu Studio exactly (e.g. "L7 2F Flat Module":
1 non-manifold edge, "Tyre (TPU)": 10). For heavily damaged files Bambu Studio reports different
numbers, because it also merges nearby vertices, but the same files are flagged.


Requirements
------------
Python 3.9 or newer and numpy.

  macOS:    python3 -m pip install numpy
  Windows:  py -m pip install numpy


Usage
-----
Check a whole folder (searched recursively; __MACOSX folders and ._* files are skipped):

  python3 vault_mesh_check.py "/path/to/VAULT"

This writes stl_mesh_errors.csv in the current folder: only the files with errors, sorted from the
worst, with the folder of each file. Open it in Numbers or Excel.

Other options:

  python3 vault_mesh_check.py "/path/to/VAULT" --out report.csv     report file name
  python3 vault_mesh_check.py "/path/to/VAULT" --all                list clean files too
  python3 vault_mesh_check.py "/path/to/VAULT" --workers 4          more parallel processes
  python3 vault_mesh_check.py "file1.stl" "file2.stl"               single files, result on screen

The whole VAULT package (733 STL files, about 24 GB) takes a few minutes. The largest files
(7 million triangles) need about 2 GB of memory per process; with --workers 4 make sure
there is enough free memory.

Severity in the report (bad edges = open + non-manifold):
  1 severe   - 1000 or more
  2 major    - 100 to 999
  3 moderate - 10 to 99
  4 minor    - 1 to 9 (or only flipped faces)


About
-----
Part of the unofficial VAULT configurator: https://github.com/rawel2/Vault-Konfigurator-wydania
Authors: rawel2 and Claude (Anthropic). MIT licence (see LICENSE).
VAULT, its design and STL files (c) USSA Design.
