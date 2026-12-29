// Reguły konfiguratora na zadanej liście plików – bez przeglądarki (Node), dla tools/porownaj_wersje.py.
//   node tools/reguly_wersji.js lista.json      (lista.json: ["01. DRAWERS/…stl", …])
// Ładuje skrypt z index.html w piaskownicy z atrapą DOM, przechodzi wszystkie kombinacje jak test_macierz.js
// i wypisuje JSON: { combos, errors, missing: [[plik, ile razy]], used: [...], unused: [...] }.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const PROG = path.resolve(__dirname, "..");
const pliki = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));

// atrapa: każda właściwość i wywołanie zwraca atrapę, zamiana na tekst/liczbę daje "" / 0
const atrapa = new Proxy(function () {}, {
  get: (t, k) => k === Symbol.toPrimitive ? (h => (h === "number" ? 0 : "")) : k === "then" ? undefined : atrapa,
  apply: () => atrapa, construct: () => atrapa, set: () => true, has: () => false,
});
const okno = {
  VAULT_FILES: pliki, VAULT_DOCS: [], console,
  document: atrapa, navigator: { languages: ["pl"], language: "pl" }, location: { protocol: "http:", search: "", hash: "" },
  URLSearchParams, URL, TextEncoder, TextDecoder, setInterval: () => 0, clearInterval() {},
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  matchMedia: () => ({ matches: false, addEventListener() {} }), addEventListener() {},
  setTimeout: () => 0, clearTimeout() {}, requestAnimationFrame: () => 0,
  fetch: () => new Promise(() => {}), alert() {}, confirm: () => false,
};
okno.window = okno;
const ctx = vm.createContext(okno);
const uruchom = (kod, plik) => vm.runInContext(kod, ctx, { filename: plik });

for (const f of ["dane_druku.js", "drukarki.js", "tlumaczenia.js"]) {
  const p = path.join(PROG, f);
  if (fs.existsSync(p)) uruchom(fs.readFileSync(p, "utf8"), f);
}
const html = fs.readFileSync(path.join(PROG, "index.html"), "utf8");
const skrypty = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
let glowny = skrypty.sort((a, b) => b.length - a.length)[0];
// bez startu interfejsu (load/update/render na końcu skryptu)
glowny = glowny.slice(0, glowny.lastIndexOf("\nload();"));
uruchom(glowny, "index.html");

// to samo co tools/test_macierz.js
const wynik = uruchom(`(() => {
  const missing = new Map(), used = new Set(), errors = [];
  let combos = 0;
  for (const key of ["normal", "hidden"]) {
    state.key = key; state.rails = "always";
    for (const type of ["D", "S"]) for (const bl of allowedLayouts(type, null)) for (const layout of allowedLayouts(type, LAYOUT_WIDTH[bl]))
      for (const h of allowedHeights(layout)) for (const d of [3, 4, 5, 6, 7]) for (const pat of allowedPatterns(type, h))
        for (const roof of ["none", "grid", "table", "bowl", "under", "heavy"]) {
          if (roof === "heavy" && !["L", "XL"].includes(LAYOUT_WIDTH[bl])) continue;
          const st = newStack(1); st.depth = d; st.roof = roof; st.topHandle = true;
          const lay = newLayer(type, layout, h);
          st.layers = [newLayer(type, bl, allowedHeights(bl)[0]), lay];
          st.layers.forEach(l => l.cols.forEach(c => {
            if (l === lay) c.pattern = pat.slice();
            c.insert = ["grid", "grid2", "grid1"][combos % 3]; c.sInt = ["flat", "dividers", "sealed"][combos % 3];
            c.splitLid = combos % 2 === 0; c.grid = true; c.div = { n: 1, w: 1, d: 1, s: 1, sc: 1, ss: 1 };
          }));
          st.mods = { base: true, baseSplit: d >= 6 && combos % 2 === 0, wheels: true, feet: true,
            backbone: ["ded", "uni", "none"][combos % 3], pegboard: ["ikea", "ussa"][combos % 2], wall: true, handleStatic: true, handlePull: true };
          state.stacks = [st]; combos++;
          try {
            for (const e of buildBom().parts.values()) e.missing ? missing.set(e.file, (missing.get(e.file) || 0) + 1) : used.add(e.file);
          } catch (err) { errors.push(String(err)); }
        }
  }
  const unused = FILES.filter(f => !used.has(f) && !/grid dividers|manual supports/i.test(f));
  return { combos, errors: errors.slice(0, 10), missing: [...missing], used: [...used], unused };
})()`, "macierz");
process.stdout.write(JSON.stringify(wynik));
