// Test kompletności tłumaczeń (domyślnie angielskiego).
// Użycie: otwórz konfigurator (uruchom.bat), F12 -> Konsola, wklej całość i Enter.
// Przełącza język, generuje listę części dla wszystkich kombinacji i renderuje wszystkie widoki,
// po czym wypisuje: brakujące tłumaczenia (missing) i polskie znaki widoczne na stronie poza nazwami plików (polishText).
// Oczekiwane: missing: [] i polishText: []. Stan i język są przywracane po teście.
(async (jezyk = "en") => {
  const saved = JSON.stringify(state);
  state.labels = [];  // napisy etykiet to tekst użytkownika (lista części) – nie tłumaczy się
  state.current = 0;  // test podmienia zestawy na jeden – zaznaczony drugi zestaw zapisanego projektu wywracał edytor
  MISSING_TR.clear();
  state.lang = jezyk; update();
  if (SERVER.ok) await checkServer();  // komunikaty serwera w języku testu (render po zmianie języka pyta w tle)
  // układ pojemników gridfinity utworzony w języku testu (nazwa układu to dane, nie tekst interfejsu); 1 komplet – pojemnik na liście części
  if (typeof binSets === "function") { state.binSets = []; state.binVer = 2; state.binCur = binNewManual(); binAdd(binSet(), 0, 0, 1, 1); }
  // polskie litery; po hiszpańsku „ó” jest zwykłą literą – wtedy bez niej
  const pol = jezyk === "es" ? /[ąćęłńśźżĄĆĘŁŃŚŹŻ]/ : /[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]/;
  const polishText = new Set();
  // widoczny tekst poza nazwami plików, ścieżkami, polami edycji i kodem
  const scan = () => {
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) {
      const p = n.parentElement;
      if (!p || p.closest("a, .path, code, script, style, option[value=pl], .pv-tag, .stack-list") || !pol.test(n.nodeValue)) continue;
      const zLang = p.closest("[lang]");  // np. ostrzeżenia z zadania wykonanego wcześniej w innym języku
      if (zLang && zLang !== document.documentElement && zLang.lang !== jezyk) continue;
      polishText.add(n.nodeValue.trim().slice(0, 120));
    }
    for (const e of document.querySelectorAll("[title], [placeholder]"))
      for (const a of ["title", "placeholder"]) if (pol.test(e.getAttribute(a) || "") && !e.closest(".pv-mod, a")) polishText.add(a + ": " + e.getAttribute(a).slice(0, 120));
  };
  let combos = 0;
  for (const key of ["normal", "hidden"]) {
    state.key = key; state.rails = "always";
    for (const type of ["D", "S"]) for (const bl of allowedLayouts(type, null)) for (const layout of allowedLayouts(type, LAYOUT_WIDTH[bl]))
      for (const h of allowedHeights(layout)) for (const d of [3, 6]) for (const pat of allowedPatterns(type, h)) for (const roof of ["none", "grid", "under", "heavy"]) {
        if (roof === "heavy" && !["L", "XL"].includes(LAYOUT_WIDTH[bl])) continue;
        const st = newStack(1); st.depth = d; st.roof = roof; st.topHandle = true;
        const lay = newLayer(type, layout, h);
        st.layers = [newLayer(type, bl, allowedHeights(bl)[0]), lay];
        st.layers.forEach(l => l.cols.forEach(c => {
          if (l === lay) c.pattern = pat.slice();
          c.insert = ["grid", "grid2", "grid1"][combos % 3]; if (c.pattern.length > 1 && combos % 4 === 1) c.ins = c.pattern.map((_, k) => ["grid", "none", "dividers"][(k + combos) % 3]); else delete c.ins; c.sInt = ["flat", "dividers", "sealed"][combos % 3];
          c.splitLid = combos % 2 === 0; c.grid = true; c.div = { n: 1, w: 1, d: 1, s: 1, sc: 1, ss: 1 };
        }));
        st.mods = { base: true, baseSplit: d >= 6 && combos % 2 === 0, wheels: true, feet: true,
          backbone: ["ded", "uni"][combos % 2], pegboard: ["ikea", "ussa"][combos % 2], wall: true, handleStatic: true, handlePull: combos % 3 === 0 };
        state.stacks = [st]; combos++;
        buildBom(); csvText();
        if (combos % 97 === 0) { for (const t of ["print", "hw", "job", "asm"]) { state.tab = t; render(); scan(); } }
      }
  }
  // widoki szczególne: pusta wieża skrzynek na górze, uchwyt bez kręgosłupa, wynik zadania i skanowania
  state.stacks = [newStack(1)]; state.stacks[0].mods.handlePull = true; state.tab = "job";
  const s0 = SERVER.status;
  SERVER.status = { kind: "druk", running: false, result: { folder: "X", copied: 1, seconds: 1, warnings: ["w"], plates: [{ file: "plyta_01.3mf", material: "PLA/PETG", sec: 60, g: 5, items: { "a.stl": 1 }, too_big: false }] } };
  render(); scan();
  SERVER.status = { kind: "skan", running: true, step: "x" }; render(); scan();
  SERVER.status = s0;
  // zakładka pojemników gridfinity (pojemniki.js): formularz i opis ostatniego podglądu
  state.tab = "bins"; render(); scan();
  // wybrany pojemnik z kieszeniami na przedmioty: gotowe i wszystkie kształty własne, uwagi z opisu serwera
  if (typeof binItemNew === "function" && binSet().items.length) {
    const it = binSet().items[0];
    BIN.sel = 0;
    it.p.kieszenie = [binItemNew("aa"), binItemNew("m3"), ...["o", "h", "p", "s"].map(ksz => ({ ...binItemNew(""), ksz, n: 60 }))];
    BIN_META.set(binFileOf(binFull(it)), { pockets: { brak: 3, wys: 99, min: [3, 3] } });
    render(); scan();
    BIN_META.set(binFileOf(binFull(it)), { pockets: { brak: 3, wys: 9, min: null } });
    render(); scan();
    it.p.kieszenie = []; BIN.sel = -1;
  }
  // zakładka przegródek Grid Dividers (przegrodki.js): pusta, potem szuflada z przegródkami (pełna, T, za krótka – błąd)
  if (typeof renderGd === "function") {
    state.tab = "gd"; render(); scan();
    const st = state.stacks[0], l = st.layers.find(x => x.type === "D");
    if (l) {
      l.cols[0].insert = "dividers";
      state.gd = { [binKey(st, l, 0, 0)]: { hgt: 20, lines: [{ o: "h", a: 6, s: -1, e: 99 }, { o: "v", a: 3, s: 6, e: 99 }, { o: "v", a: 8, s: 1, e: 3 }], arcs: [{ u: 4, v: 2, r: 2, kat: 180, a0: 0 }, { u: 0, v: 0, r: 3, kat: 90, a0: 180 }] } };
      state.gdCap = true; render(); scan();
      GD.mode = "a90"; render(); scan(); GD.mode = "line";
      state.tab = "print"; render(); scan();
    }
  }
  // zakładka etykiet (etykiety.js) – bez napisu użytkownika (jego tekst nie jest tłumaczony)
  if (typeof renderLabels === "function") { state.labels = [{ id: 1, rodzaj: "d", tekst: "", symbol: "sruba", h: 0.4, qty: 1 }]; state.tab = "labels"; render(); scan();
    state.blankLabels = true; labFromProject(); scan();  // etykiety z projektu: opisy miejsc, przypomnienie, komunikat
    state.blankLabels = false; state.tab = "job"; render(); scan(); }  // ostrzeżenie: puste wyłączone, liczba się nie zgadza
  // kreator wieży (kreator.js) – wszystkie kroki, karta powitalna, panel Pomoc i komunikat „Cofnij”
  if (typeof openWizard === "function") {
    state.stacks = [newStack(1)]; state.current = 0; state.welcomeOff = false; state.tab = "print"; render(); scan();
    openWizard(); KR.key = "hidden";  // kluczyk ukryty – w kroku „Góra i dodatki” też „drukuj klucz”
    for (let k = 0; k < 5; k++) { KR.step = k; krRender(); scan(); }
    // przewodnik po utworzeniu zestawu: kolory, dodatki, drukarka, wydruk (też wynik zadania), składanie
    KR.step = 4; krFinish(false, true); KR.colorPick = "black"; labFromProject(); KR.labMade = 2;
    const bl0 = state.blankLabels; state.blankLabels = false;  // krok „Wydruk”: ostrzeżenie o etykietach z przyciskami
    for (let k = 5; k < 10; k++) { KR.step = k; krRender(); scan(); }
    const s0 = SERVER.status; SERVER.status = { kind: "druk", running: true, step: "x", progress: 0.4 }; KR.step = 8; krRender(); scan();
    SERVER.status = { kind: "druk", running: false, result: { folder: "X", copied: 1, seconds: 1, warnings: ["w"], plates: [] } }; krRender(); scan();
    SERVER.status = s0; state.blankLabels = bl0;
    closeWizard();
    $("btnHelp").click(); scan(); openPanel(null, false);
    toast(tr("Usunięto warstwę {n}", { n: 2 })); scan();
  }
  // okno wizualizacji 3D (wizualizacja.js): pasek, opisy, stopka
  if (typeof openViz === "function") {
    state.stacks = [newStack(1), newStack(2)]; state.current = 0;
    for (const sc of ["set", "all"]) { state.scope = sc; state.tab = "print"; render(); scan(); }  // przełącznik zakresu (2 zestawy)
    state.viz = Object.assign(state.viz || {}, { labels: true, dims: true, all: true });
    openViz(); scan(); VIZ.close();
  }
  state = JSON.parse(saved); update();
  const wynik = { jezyk, combos, missing: [...MISSING_TR], polishText: [...polishText] };
  console.log(wynik);
  return wynik;
})();
