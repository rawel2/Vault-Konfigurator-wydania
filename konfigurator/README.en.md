# VAULT configurator

*Wersja polska: [README.md](README.md)*

A local tool for the **VAULT** 3D-printed storage system by USSA (https://www.ussadesign.com/pages/vault).
You configure towers of drawers and sustainers (top-opening cases), and the program gives you:

- the list of STL files to print, with quantities,
- the hardware list (bolts, M16 rods, bearings, heat inserts),
- a print time, filament and cost estimate,
- optionally: copies of the STL files and ready 3MF plates for your printer.

The program works fully offline. The VAULT STL/PDF files are **not** included – you need your own copy
(Kickstarter or ussadesign.com); the USSA licence does not allow sharing them.

## Installation

You can try the online version without installing (a preview without STL files, generated parts and print preparation):
https://rawel2.github.io/Vault-Konfigurator-wydania/

Download **`install.bat`** (English installer) from the latest release
(https://github.com/rawel2/Vault-Konfigurator-wydania/releases/latest) and run it. The installer:

1. checks Python 3.9+ and offers to install it with winget if it is missing (or opens python.org),
2. asks for a folder (default `%USERPROFILE%\VAULT`), downloads the program to `...\konfigurator`
   and creates the `vault` (STL files) and `do_druku` (output) folders next to it,
3. installs `numpy`, creates the **VAULT Configurator** desktop shortcut and starts the program.

### macOS and Linux

Download **`install.sh`** from the same release and run it in Terminal:

```
bash install.sh
```

Or with one command, without downloading by hand:

```
curl -fsSL https://github.com/rawel2/Vault-Konfigurator-wydania/releases/latest/download/install.sh | bash
```

It works like the Windows installer, with messages in Polish or English depending on the system language.
If Python is missing, on Linux it offers to install it with the package manager (apt, dnf, pacman, zypper), and on macOS
it opens python.org. If the system Python does not allow installing numpy (Homebrew, recent Debian/Ubuntu), the program
creates a private `.venv` environment in its folder; if the default Python fails (e.g. 3.14/3.15 from Homebrew), it tries
other installed versions (3.13, 3.12…) and on failure shows the end of the `numpy_instalacja.log` log. Shortcut: `VAULT Configurator.command` on the desktop (macOS) or an
entry in the applications menu (Linux). You can also start it with `./run.sh` in the `konfigurator` folder.

On the first start the program asks for the folder with the VAULT STL files. If the folder is wrong,
it links to the maker's website. From version 1.1.5 the program checks for a newer version (once a day, GitHub)
and offers a one-click update; turn it off in *Settings* (section *File library*). Manually: run the installer again.
Your settings are kept.
The Polish installer `instaluj.bat` does the same with Polish messages.
The full manual with screenshots is `VAULT_manual_EN.pdf` in the release (source: `docs/instrukcja_en.html`).

## Authors and rights

- Program authors: **rawel2** and **Claude** (Anthropic). Program licence: **MIT** (`LICENSE` file);
  it does not cover USSA Design materials – see `NOTICE.md`.
- The VAULT system, its design, STL files and PDF manuals belong to **USSA Design**. Buy the files from the maker:
  https://www.ussadesign.com/pages/vault. The program does not include them.
- The configurator is an unofficial tool and is not affiliated with USSA Design.
- Shared with the permission of USSA Design (October 2026). Still unofficial – USSA Design is not responsible for the program and does not support it.

## Starting

Requirements: Windows, Python 3.9+ with `numpy`. `run.bat` (or `uruchom.bat` – the same) finds Python itself and installs `numpy` if needed.

Run **`run.bat`** (double-click). It starts a small local server (127.0.0.1 only) and opens the
configurator in the browser. Keep the console window open while you work. Running `run.bat` again while
the server is running just opens the running one.

Opening `index.html` directly also works, but without copying files and creating 3MF plates
(the manual links then work only when the library is in `..\vault`).

**Language:** the selector in *Settings* (the button in the top right corner) – *automatic* (browser language), *Polski*, *English*, *Deutsch*,
*Français*, *Español*, *中文* (German translation by DocBig, https://github.com/DocBig; French, Spanish and Chinese since 1.1.32 by
Claude – corrections welcome). Next to it, **Theme**: *automatic* (light or dark as in the
system), *light*, *dark*.

## File library (STL/PDF)

The VAULT files (folders `01. DRAWERS`, `02. SUSTAINERS`, `03. MODIFICATIONS` and the PDF manuals) can live in
any folder. Set it in *Settings* (the button in the top right corner), section **File library**: type the path (or click *Choose folder…*) and click *Change and scan*.
The page reloads when the scan is finished. From a console: `python skanuj.py "D:\path\to\vault"`.

The first scan of the full library (~23 GB) computes the geometry of every STL file and takes 2–3 minutes;
later scans only process new or changed files. The PDF manuals and images are linked in the *Instructions* panel.

Both versions of the USSA library work: the October 2026 one and the updated package from 18 Nov 2026
(`Vault Archive_18.11.2026.zip` – unpack it to a new folder and select that folder as the library). With the new package the
program uses the “Upd” drawer boxes, the runners from `S-M-L Runners`, the new pull-out handle and the taller top handle,
and the manual links point to the single `Instructions Manual_14.11.26.pdf`.

### Repairing STL meshes (`repair_stl.bat`, macOS/Linux: `repair_stl.sh`)

Many USSA files have mesh errors (open and non-manifold edges, flipped faces), so Bambu Studio offers
"Repair model" every time you load one. `repair_stl.bat` (same as `napraw_stl.bat`) does that once for the whole
library and writes a **copy of the library with repaired files**; files without errors and the PDFs are copied
unchanged. Then point *Settings* → *File library* at the new copy.

```
repair_stl.bat "D:\3d\vault2" "D:\3d\vault3"
```

Two repair methods (`--method`):

- **windows** (default on Windows) – the same Windows service as Bambu Studio's "Repair model" (the *3D Model Repair*
  API of Windows 10/11). Repairs all 310 files with errors, but slowly: the whole library takes about a day (see below).
- **numpy** (default on macOS and Linux, on Windows `--method numpy`) – own repair with numpy only: the whole library
  in about 2 hours. Repairs 308 of the 310 files; the S6 1F and 2F sustainer modules (the same wall stored many times)
  stay unchanged – the method never writes a file worse than the original.

Both keep the shape: the size is unchanged and the typical deviation from the original is 0–0.004 mm; it is larger
only where the repair removes thin zero-volume flaps of the original (numpy method up to 0.94 mm, Windows up to
3.98 mm) or patches a real hole (S5 Roof, 0.8 mm). On macOS and Linux run `./repair_stl.sh` (`./napraw_stl.sh`) with the
same arguments – it uses the Python prepared by `run.sh`. Before each file with errors a "repairing: …" line shows
what the program is working on.

Without arguments it takes the library from `ustawienia.json` and creates a sibling folder ending in `_naprawione`.
Options: `--workers N` (parallel processes, default 2; large modules need a few GB of RAM each), `--all`
(repair also files without detected errors), `--only text` (only files whose path contains the text), `--skip text`
(leave out STL files whose path contains the text – the XL modules, 7 million triangles each, take about 1.5 hours
each, so `--skip XL` saves several hours if you do not print XL); the Polish names (`--procesy`, `--wszystkie`,
`--tylko`, `--pomin`) work too. Messages follow the system language (English, Polish or German). The whole
library takes about a day with the windows method and about 2 hours with numpy (22 h / 1.9 h on a Core Ultra 7 laptop
with 2 processes – the largest files go first, so the time estimate is too high at the start); an interrupted run can
be resumed – finished files are skipped (`napraw_stl.json`). Result: `napraw_stl.csv` in the target folder (errors
before/after, triangle counts, time). The `winrt-*` packages needed by the windows method are installed automatically
on first run. Repaired files are written with the centre of their bounding box at
(0,0,0): the originals lie 1–28 m from the origin, where the STL format (float32) has a step of about 0.001 mm and would
collapse the micro-triangles produced by the repair; shape and size are unchanged. To only list the errors:
`python tools/sprawdz_stl.py`.

## Using the configurator

- **Tower wizard** (the *Wizard…* button next to the sets; in a new project the *First time here?* card): five steps –
  template (empty tower, desk, workshop on wheels, toolbox, desk with gridfinity, next to a Bambu Lab printer with a
  hotend insert, under the desk), width and depth, layers from the bottom,
  roof and extras (also the key – normal or hidden), a summary with the number of prints, time and filament. A live
  preview on the right. *Create and continue* takes you through the rest: part colours (ready palettes of Bambu Lab
  filaments), labels and logo, printer, print preparation (with progress and the result folder) and assembly. You keep
  editing the created set in the editor (gridfinity inserts and bins, sustainer dividers, pegboard).
- **Help**: the *Help* button in the header (workflow steps with a jump to the right place, shortcuts, mouse in the 3D view);
  the **?** sign next to options shows a short explanation (hover, click or Tab).
- **Keyboard and screen readers**: fields and buttons have names, the first Tab shows a *Skip to content* link, and the
  bin and divider grids also work with the keyboard. The open tab is in the page address (e.g. `…/index.html#job`) –
  such a link opens that tab directly, and the browser's *Back* returns to the previous one.
- **Undo / Redo**: arrows in the header or *Ctrl+Z* / *Ctrl+Y* (outside text fields). Deleting a set, layer, bin or label
  shows a message at the bottom with an *Undo* button – no “Are you sure?” dialogs.
- **Sets**: each set is one tower with a common depth (3–7, × 42 mm). The quantity multiplies the whole set.
- **Layers**: layer 1 is the bottom and sets the tower width. L, L² and 2× S give width L; XL, XL² and S + M give
  width XL. Drawer modules can hold several facades (e.g. 4F as 2F / 1F / 1F).
  **XL² reversed** (M drawer on the left, S on the right) – the program makes the module from the XL² file in your library:
  the interior is mirrored, while the teeth and rails that meet the neighbouring layers stay as in the original (a plain
  mirror in the slicer does not fit regular XL layers). For personal use only; not yet test-printed.
- **Top**: a drawer roof (Grid, Table, Bowl, Under Table Mount, Heavyweight) and an optional top handle.
  A sustainer on top closes the tower with its own lid.
- **Modifications**: base with wheels and feet or with casters (Casters Mode), backbone, pegboard, stationary or pull-out handle,
  wall mounts (pegboard and stationary handle need the backbone, wall mounts go in its place).
  Sustainer hinges stick out at the back and the lid opens backwards, so the backbone (with pegboard and stationary
  handle) is only on drawer layers below the first sustainer, and the pull-out handle and wall mounts only in towers
  without sustainers.
- **Selected set or whole project**: with several sets there is a switch above the tabs – *Tabs show: <set name> / Whole project*.
  By default everything (parts lists, bins, dividers, labels, print preparation, assembly) applies to the set selected on the left;
  *Whole project* combines all sets, e.g. into one print job. Part colours and the printed counter are shared by the project.
- **Result**: tabs in working order – *To print* (STL files with quantities, click to open a file, hover for a thumbnail of the part with its dimensions; after preparing a print the *Plate* column shows which 3MF plate holds the part, and the *Printed plates* buttons add all parts of a plate to the counter with one click) and *Hardware* (a *bought* tick next to each item, a purchase counter and *Copy shopping list* – what is left to buy, to the clipboard), then the
  optional *Gridfinity bins*, *Dividers* and *Labels*, *Prepare print* and *Assembly* (steps from the bottom of the tower: parts, screws and
  USSA manual pages for one tower, with the labels and bins of each drawer; ticked steps are saved with the project). *Next step*
  buttons at the bottom of the tabs. When parts have different colours (or there are TPU tyres), *Filament by colour* above the
  list shows how much of each you need and how much is left to print.
  *Export CSV* (next to the parts lists) creates a spreadsheet (comma-separated in English, semicolon-separated in Polish).
- **Extra files**: add any STL by hand, e.g. manual supports.
- **Pegboard accessories** (under *Extra files*, when the USSA pack `261020_PEGBOARD_USSA.rar` is unpacked into the library
  folder – a `PEGBOARD` folder – and the library is scanned again): hooks A–I (20–100 mm), containers, trays and plates in
  4 depths and 5 widths (with 2 container hooks), 37 mm holders – one by one with a preview or as **ready sets**
  (workshop starter, screwdrivers and pliers, small parts, cables and tapes, wrenches and bits; also in the wizard's
  *Extras* step). The panel opens with the *Pegboard accessories…* button (also in the editor next to the pegboard). They go to the parts list in the *Pegboard accessories*
  group with a size description; hook G adds an M3 bolt to *Non-printed*. Drawings of the variants – `PEGBOARD LIBRARY.pdf`
  in the pack.
- **Sharing a project** (*Project* menu, since 1.1.48): *Copy project link* – a link to the online version (https://rawel2.github.io/Vault-Konfigurator-wydania/) with the whole project in the address itself (sets, colours, bins, dividers, labels; without print and purchase progress or the printer – nothing goes to a server); *Copy project code* – the same as text; *Load from link or code…* – a pasted link or code. An opened link overwrites nothing by itself: a bar asks whether to load it (*Undo* brings the previous project back, or save it first). A link over 2000 characters won't fit in a Discord message – send the project file instead.
- The project is saved in the browser automatically; *Save/Load project* in the *Project* menu makes a JSON copy (in Chrome and Edge saving asks for the file, so you can overwrite the previous one; in other browsers the file name has the date and time). A loaded file replaces the whole previous project. *New project* in the same menu starts from scratch (*Undo* brings the previous one back). The « button collapses the left column (sets, extra files), so the editor and the result get more room.

Items marked “quantity to be verified” are quantities the manual does not state explicitly
(L² accessories, lid and base connectors, wall mount second part, universal backbone).

## 3D view

The **3D view** button in the stack preview opens the tower in perspective, with dimensions taken from the STL files.
Modules, facades (with caps, label and sustainer locks), boxes, lids, roofs, base, feet and wheels take their shape from your STL files (since 1.1.15): the
server simplifies the meshes (a module goes from ~1 million to ~100k triangles) and keeps them in `siatki_cache/` – the
first opening takes a few seconds longer. The *Shapes from STL files* switch goes back to the simple shapes.
Drag to rotate and use the wheel to zoom. Clicking a front slides the drawer out or opens the sustainer.
With the system setting “reduce motion”, drawers, sustainers and the camera move at once, without animation.
Double-click restores the default view, and Esc closes the window.

- Preset views: front, side, 3/4, top and back. Automatic rotation is also available.
- Layer labels and tower dimensions in mm.
- All stacks side by side when the project has several.
- Filament colours for every group of parts (as in “Part colours”), with preset palettes or custom colours. **Colour by click** –
  click a part and a filament picker changes the colour of its group (with an “also for printing” option).
- **Next to editor** – the 3D window as a panel on the right; every change in the project rebuilds the view at once.
- **Photo** – a realistic image with soft shadows and sky light (a few seconds), then *Save PNG*.
- Saving the image as PNG.

The look and placement of the add-ons follow the drawings in the USSA manual. The wheels are at the back, the foot
at the front, and the pull-out handle has its rods at the back. Roofs, handles, backbone, pegboard, wheels and feet are simplified. A browser with WebGL 2 is required,
which means any current browser.

## Gridfinity bins (tab “Gridfinity bins”)

Your own bins for the gridfinity baseplates in drawers and sustainers. You set the width and depth (in 42 mm cells),
the height (in 7 mm units), dividers, a label shelf (back, front or none), a scoop at the front wall, a stacking lip
and 6 × 2 mm magnet holes. You arrange the bins on the baseplate grid of each drawer with a gridfinity insert and each
sustainer with a baseplate separately – in every layer, left and right separately in 2×S (e.g. drawer S4 – 3 × 4 cells,
with the handle baseplate 2 × 4). The “Bins: ✎ N” button next to the insert in the stack editor or the “Drawer /
sustainer” list in the tab opens a drawer's layout; there are also custom layouts for drawers outside the project and
copying bins from another layout. Drag across free cells to add a bin, click a bin to change it. Without a mouse: Tab
to the grid – arrows move the cursor, Shift + arrows change the size, Enter adds a bin or selects the one under the
cursor, Delete removes it (hint under the grid). The height is limited to the drawer (1F – up to 4 units with the lip, 2F – 10,
4F – 24). The 3D preview shows the whole layout and the filament and time estimate. **Download all (ZIP)** saves each
kind of bin once with a list of quantities, **Download STL** – the selected one. You can have several layouts; they are
saved with the project. The bins from the layouts go to the parts list (group “Gridfinity bins”, with the estimate),
to “Prepare print” (the program generates the STL files and 3MF plates) and to the 3D view, where they stand on the
baseplate in the opened drawer. Quantity: the stack quantity (a drawer can be left out of the list); custom layout – the
quantity you enter. The dimensions follow the
gridfinity standard, so the bins fit other baseplates too.

The server builds the shapes with the `manifold3d` library (watertight meshes, no slicer errors). `run.bat` / `run.sh`
install it automatically; without it the tab is disabled and the rest of the program works (manually:
`pip install manifold3d`).

**Bins with item pockets** (since 1.1.54): selected bin → “type: for items (pockets)”. Pick an item from the list (AA, AAA, C, D, 9 V,
CR123A and CR2032 batteries, 18650 and 21700 cells, 1/4″ bits, SD and microSD cards, M3–M8 screws) or enter your own size
(round, hexagonal, rectangular, screw with a head), the number of pieces, upright or lying flat, and a label. The program
arranges the pockets by itself and tells you which bin is big enough when they do not fit, or that an item is too tall for
the drawer. You can change the pocket clearance (0.5 mm by default). The pockets have not been checked by printing yet –
print a small 1 × 1 bin before a larger one.

**Bambu Lab hotend bins** (since 1.1.39): selected bin → “type: for Bambu Lab hotends”. Add slots for standard
(H2D, H2S, P2S, X2D), induction (H2C) and H3C hotends with a label such as the nozzle size, and slots for silicone socks.
Hotends lie nozzle-forward and stick out about 7 mm; the label is in front of the nozzle (inlaid in a second colour or
engraved). The slots were checked by printing; a 3 × 2 cell bin holds 6 standard or 7 induction hotends. In an S
drawer you can pick “Insert: Bambu Lab hotend insert” instead of a gridfinity baseplate – one insert for the whole box
(S4: 12 standard or 14 induction), with the slot list under the ✎ button in the stack editor. The insert is in the
parts list, the 3D view and “Assembly”. The H3C slot (sizes from a holder model) is not yet checked by printing; an S4
insert holds 8 H3C hotends.

**Drawer boxes with the baseplate in the floor and without pin holes:** set the “Insert” of an S, M or L drawer to
“gridfinity in the box floor (one part)” – the configurator turns the USSA box from your library into one part with a
gridfinity baseplate merged into the floor and openings in the floor under the pockets (less filament; bins sit as on
a baseplate). Settings → “drawer boxes without pin holes (when no dividers)” – drawers without Grid Dividers get the floor
holes filled. The files are made when preparing the print (personal use only); XL – unchanged.

**Fit adjustments** (Settings → Parts and estimate, since 1.1.48): *Facade caps* +1 / +2 / +3 % – the cap from your
library made wider (Ø 9.94 / 10.04 / 10.13 instead of 9.84 mm) so it sits tighter in the facade's Ø 10 mm counterbore;
*Case hinge rods* +1 / +2 / +3 % – a thicker rod shaft (Ø 7.98 / 8.06 / 8.14 instead of 7.9 mm, head unchanged) so it
rattles less in the hinges' Ø 8.3 mm bores and doesn't slide out. The parts list and plates then use the adjusted
parts (idea from VAULTaway; personal use only, not yet tested by printing).

## Labels with text (tab “Labels”)

> **Personal use only.** Labels with text, facades with a logo, modified drawer boxes, parts with fit adjustments and repaired meshes are made from the USSA files in your
> library, on your computer – with USSA Design's permission (November 2026) for your own personal use only. Do not share
> or sell them. The program never uploads them and does not change USSA branding.

Labels for the recesses in the fronts: `Label.stl` (drawers, 2F/4F sustainers) or `Label for Sustainers.stl` (1F
sustainers) from your library, with raised text (up to 3 lines; Enter or `|`) and a symbol (371 to choose from in 18 groups: our own
fastener symbols – screws, heads, nuts, plugs, tools – and 325 Material Icons: home, kitchen, workshop, electronics, office, garden,
hobbies, health, travel…). The preview shows the label as it sits in the front, with the letter height.
“Download 3MF” – all labels arranged on the plates of the printer from “Prepare print”; “STL files (ZIP)” – each label
separately. Labels with text also replace as many blank labels in the parts list. “Labels from project” adds one
label for every drawer and sustainer front (with its location) – just type the texts; if fronts without text should get no
label, turn blank labels off (“Don’t print blank ones” or Settings). Labels assigned to fronts also show in the 3D view, with the
text in the letter colour. Print face up; for a second text colour a Bambu Studio
project (“one project” in “Prepare print”) already has the filament change to the text colour at the first text layer;
in other slicers set it by hand at the layer from the label's top (about 2 mm). Engraved style – the text is cut into
the face and the file lies face down (one colour). Font: Barlow Semi Condensed (included, OFL licence; upper and lower
case, accented letters); Chinese characters from a system font (Windows, macOS; in Docker WenQuanYi from the image).
Without the fonttools library – a simple stroke font (capitals). A richer label editor (more symbols, fonts, inlaid second colour):
https://labels.vi-kan.net – it also accepts the original `Label.stl` from the USSA package.

**Logo on the fronts** (same tab, since 1.1.37): the same logo on every drawer and sustainer front in the project – text
(with a symbol), an icon or your own SVG file. Inlaid style (second colour flush with the face), raised or engraved. The
logo sits in the bottom right corner of the front, on the label axis – the only spot free on all USSA fronts – and has
the same size on every front of the project: the largest that fits on each of them (an S 1F front – about 15 mm). In the
parts list the USSA fronts are replaced by fronts with the logo (generated from the files in your library); the logo
also shows in the 3D view and in the “Assembly” tab.

## Grid Dividers for drawers (tab “Dividers”)

USSA Grid Dividers pinned into the holes in the drawer box floor (every 10.5 mm). Set the drawer's “Insert” to “Grid
Dividers” (the insert can be set separately for each drawer in a module) and in the tab drag along a row or column of
holes – the program picks the divider file of the right length, edge pieces at the walls and the pins. Plus our own
generated pieces: 90° and 180° arcs, connectors (cross, T, corner) at crossings, short dividers (1–4 pitches),
made-to-measure edge pieces (reaching the wall) and pins with clearance (0.2 mm by default; USSA pins can be chosen
instead). Dividers go to the parts list, to “Prepare print” and to the 3D view; colour – their own or the same as the
gridfinity bins. Without a mouse: Tab to the grid of holes – arrows move the cursor (one step past the last hole – the wall), Enter at
the start and at the end adds a divider, an arc or a post goes right at the cursor (then move the arc with the arrows
and R), space selects the element under the cursor.

**Posts** (since 1.1.39): upright posts in the floor holes (Ø 8, 12 or 16 mm, the full height of a 1F, 2F or 4F drawer)
on 1 pin (round 3 mm base), 4 or 5 pins (7 mm base with short pins) – in the “Dividers” tab, “Draw: post”.
Checked by printing.

## Print estimate

- Values from the USSA sheet (Bambu Lab H2S, basic settings) cover modules, boxes, facades, lids, runners, springs
  and keys; they are marked ●.
- Other files are estimated by a model fitted to the sheet (STL volume + surface area); marked ○.
- *Time multiplier* scales the times for another printer or profile; *Filament price/kg* gives the material cost.
- Supports, plate changes and waste are not included.

## Prepare print (tab “Prepare print”)

The output folder (default `do_druku`) can be changed in *Settings*, section *File library*: the *Prepared prints go to* field
with *Change* and *Choose folder…* (saved in `ustawienia.json`, key `wyjscie`). It cannot be inside the library or
the program folder; a missing folder is created.

Creates `do_druku/<project name>/` with:
- `stl/` – copies of the needed files with the quantity in the name, e.g. `2x S3 Box 1F.stl`,
- `3mf/plate_NN.3mf` – parts arranged on the bed of the selected printer, one file per plate. TPU parts (tyres)
  get their own plates; a part larger than the bed gets a `_TOO_BIG` plate,
- `3mf/plates.txt` – contents of each plate with estimated time and filament,
- `parts.csv` – the same list as the CSV export.

**Part colours** (section in "Prepare for printing"): a colour for each group of parts – modules, facades and caps,
drawer boxes, lids, roofs, gridfinity inserts, dividers, labels, handles, modifications, small parts, tyres – from the
Bambu Lab colours or a custom one; “Paste colours from the 3D view” copies the palette of the 3D view window. The *Bambu Lab
filaments* field picks the line the colours come from: PLA Basic, PLA Matte, PLA Silk, PLA Tough+, PETG HF, PETG Basic, ABS,
ASA, TPU (tyres – always TPU 95A HF); names and colours as in Bambu Studio (`filamenty.js`, generated by
`tools/filamenty_bambu.py`). The filament profile in the slicer project stays PLA Basic / TPU – set another one in the slicer. Parts in different colours go onto separate plates (`plate_03_black.3mf`). In a Bambu Studio project the colours
are separate PLA Basic filaments (since 1.1.14, following the VAULTaway projects); in Anycubic Slicer Next and Qidi
Studio each colour gets its own project. In the 3D view the *part colours* palette shows
modules, facades and boxes in these colours. Idea: issue #5 by rpr69.

**One Bambu Studio project** (Bambu Lab printers, option below "create 3MF plates"): instead of `plate_NN.3mf` files
you get `3mf/bambu_project.3mf` with all plates. Open it with *File → Open Project*: plates, printer, process
(0.20mm Standard) and filament (PLA Basic) are already set as system profiles. TPU tyres go into a separate
`bambu_project_TPU.3mf` (TPU 95A HF filament) . The project is not
re-centred, so on the H2D/H2C the parts stay within the reach of both nozzles (300×300 mm), and a large part on its own
plate has its filaments assigned to the left nozzle (idea: issue #3 by rpr69).
The project uses that slicer's profile names – in another slicer (e.g. OrcaSlicer) pick your printer from the list after
opening it, or use the separate 3MF files (issue #6).
The same works for the **Anycubic Kobra S1 Max, Kobra S1 and Kobra 3 Max (V1 and V2)**: `3mf/anycubic_project.3mf` for Anycubic Slicer Next (2.0 or newer)
with the 0.20mm Standard and Anycubic PLA profiles (tyres: Anycubic TPU / TPU 95A in `anycubic_project_TPU.3mf`), and for the
**Qidi Q2**: `3mf/qidi_project.3mf` for Qidi Studio with 0.20mm Standard @Q2 and QIDI PLA Basic (tyres: QIDI TPU 95A-HF).

Open the 3MF files in Bambu Studio, OrcaSlicer or PrusaSlicer and choose the profile, filament and supports there.
Parts keep the orientation from the STL files. An existing folder is never overwritten (`project (2)` etc.).
A progress bar shows the preparation (copying STL files, then the meshes of each 3MF plate).
Keeping the output folder tidy (since 1.1.19): the *clear the output folder first* option when preparing a print, or the
*Clear* button next to the output folder in *Settings* (section *File library*). Only configurator result folders are
deleted – since 1.1.35 each one has a hidden `.vault-wynik` marker; other files and folders there stay. Older results
(without the marker) are only listed – delete them by hand. The output folder cannot be a drive root or your home folder.

Support fins (since 1.1.52, not test-printed yet): the *support fins for tall parts* option. Parts at least 150 mm tall
and 3.5 times taller than thick (modules and bases 5–7 standing on their back wall, XL6/XL7 box halves; not Manual Supports – they are tapering spikes)
get triangular 2 mm fins on their thin sides in the 3MF plates, 0.3 mm from the surface and joined to it by thin bridges
every 20 mm. They are an extra part of the same object (with a brim in the Bambu Studio project). Snap the fins off after
printing; the STL copies stay unchanged. Idea from VAULTaway.

Without the server: *Download job (JSON)*, then `python druk.py vault-job.json`.

### Printers (`drukarki.js`)

Print areas come from the Bambu Studio printer profiles. **Important:** when Bambu Studio opens a 3MF that
was not created by Bambu Studio, it moves the whole group of parts to the centre of the bed. The program therefore
writes each plate already centred and only uses the part of the nozzle area that is symmetric around the bed centre:
- H2D and H2C: a 325×300 mm area in the centre of the bed (single-nozzle reach; 300 mm depth avoids the zone at the
  back edge). A wide plate may overlap a single-nozzle strip after import – then shift the group by 10–20 mm or assign
  the filament to the matching nozzle.
- X2D: both nozzles X 20.5–235.5 (215×256), left nozzle only X 0–256 (256×256).
- H3C and A2L: the whole 330×320 mm bed, height 325 mm (H3C – one print head with a nozzle rack). XL modules (339.6 × 319.7 mm)
  do not fit on it – the same as on the H2D and H2C.

Excluded zones (wrapping detection at the back edge of H2S/H2D/H2C, the X1/P1 corner) are avoided.
Add a printer by adding an entry to `drukarki.js`.
Non-Bambu printers: Prusa Core One and MK4, Elegoo Centauri Carbon / Carbon 2, Anycubic Kobra S1, Kobra S1 Max and Kobra 3 Max (V1, V2), Qidi Q2, Snapmaker U1
and LightMake L4 (354×370 mm – usable area given by the maker). The U1 and L4 have 4 print heads each; the program
treats them as one.

**Server on a network / Docker:** by default the server listens on 127.0.0.1 only. `VAULT_BIND=0.0.0.0` makes it
reachable on the network (e.g. DocBig's Docker image – a community project that pulls the latest release by itself:
https://github.com/DocBigs-Lab/vault-konfigurator-docker).
The server has no login, and the API accepts only the `127.0.0.1`/`localhost` addresses; add any other address you
open the configurator with to `VAULT_HOSTS` (e.g. `VAULT_HOSTS=nas.local:8766,192.168.1.5:8766`). Use it only on a
trusted network.

### Docker and Synology (folder `docker/`)

A ready image for Docker and Synology Container Manager: `docker/Dockerfile`, `docker-entrypoint.sh`,
`docker-compose.yml` and `.dockerignore` (in the repository and in the release package). The image downloads the latest
release at build time and keeps the program in a separate volume together with the settings, geometry cache and 3D
meshes, so rebuilding the image (an update) deletes nothing. The "New version available" bar works in the container too.

1. On the NAS (File Station) create a project folder, e.g. `docker/vault`, and copy the four files into it.
   Next to them upload your USSA library as `vault2` (tens of GB – best over an SMB share) and create the empty
   folders `konfigurator` (program and data) and `do_druku` (output) – Docker on Synology does not create them
   itself ("Bind mount failed: … does not exist").
2. In `docker-compose.yml` put the addresses you will open the configurator with into `VAULT_HOSTS`
   (e.g. `192.168.1.50:8766,nas.local:8766`), optionally the language (`LANG`) and time zone.
3. Container Manager → *Project* → *Create*: name `vault`, path = the project folder, source "Use existing
   docker-compose.yml". Building the image takes a few minutes (the NAS downloads the Python image, numpy and the program).
4. Open `http://<NAS address>:8766/konfigurator/index.html`. On the first start the program shows the library window
   with the path `/vault/vault2` (the library's name inside the container) – click *Change and scan*. The geometry cache
   ships with the package, so scanning the USSA library from 2026-10 takes a moment (the NAS only reads file sizes).
5. The NAS computes the 3D-view shapes when a part is opened for the first time (an XL module takes tens of seconds on a
   DS420+). If you already run the configurator on a PC, copy its `siatki_cache` folder (and `geometria_cache.json` if
   you scanned a different library than the packaged one) into `docker/vault/konfigurator/` on the NAS – the files are
   keyed by relative path and size, so they match on any computer.

Updating to a new release: Container Manager *Project → Build* (or `docker compose build --pull --no-cache` and
`docker compose up -d`). Without a desktop on the NAS the *Open folder* and *Choose folder…* buttons are not shown
(since 1.1.19); take the results from the `do_druku` share or with the **Download ZIP** button (the whole result folder
as an archive). Files created by the container are written with full permissions so they
can be deleted over SMB. Without Container Manager (ARM "j" models) run `run.sh` on another computer with the NAS share
as the library. The image follows DocBig's community project (https://github.com/DocBigs-Lab/vault-konfigurator-docker).

## Updating data

New STL files in the library: *Scan* in *Settings* or `python skanuj.py`. The scan also runs `kalibruj.py`, which
combines the geometry with the USSA sheet (`dane/ussa_print_data.json`) into `dane_druku.js`.

## Translations

All texts go through `tr()` with the Polish text as the key; translations are in `tlumaczenia.js`, shared by the
browser and the Python scripts. Check completeness with `python tools/sprawdz_tlumaczenia.py` and, in the browser
console, `tools/test_tlumaczen.js`.
