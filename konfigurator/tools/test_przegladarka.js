// Testy konfiguratora w przeglądarce bez okna – lokalnie i w GitHub Actions (.github/workflows/testy.yml).
//   node tools/test_przegladarka.js                  – test_macierz.js + test_tlumaczen.js (en de fr es zh)
//   node tools/test_przegladarka.js --jezyki en,de   – tylko wybrane języki testu tłumaczeń
//   node tools/test_przegladarka.js --url http://127.0.0.1:8766/konfigurator/   – na działającym serwerze
// Bez --url uruchamia własny serwer na 127.0.0.9:8766 (inny adres = osobny localStorage, serwer użytkownika na 127.0.0.1
// zostaje nietknięty) i zatrzymuje go na końcu. Przeglądarka: zmienna CHROME albo Chrome/Chromium/Edge z typowych miejsc,
// sterowana protokołem DevTools (wbudowany WebSocket – Node 22+, bez pakietów npm). Świeży profil w folderze tymczasowym.
// Kod wyjścia 0 = wszystko w porządku; 1 = błąd testu, wyjątek na stronie albo console.error.
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawn, execFileSync } = require("child_process");

const PROG = path.resolve(__dirname, "..");
const arg = (n, d) => { const i = process.argv.indexOf(n); return i > 0 ? process.argv[i + 1] : d; };
const JEZYKI = arg("--jezyki", "en,de,fr,es,zh").split(",").filter(Boolean);
const ADRES = "127.0.0.9";
let URL_ = arg("--url", null);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const procesy = [];

function zabij(p) {
  if (!p || p.exitCode !== null) return;
  if (process.platform === "win32") { try { execFileSync("taskkill", ["/PID", String(p.pid), "/T", "/F"], { stdio: "ignore" }); } catch {} }
  else { try { process.kill(-p.pid, "SIGKILL"); } catch { try { p.kill("SIGKILL"); } catch {} } }
}
let profil = null;
function koniec(kod) {
  procesy.forEach(zabij);
  if (profil) { try { fs.rmSync(profil, { recursive: true, force: true, maxRetries: 5, retryDelay: 300 }); } catch {} }
  process.exit(kod);
}

function przegladarka() {
  const kand = [process.env.CHROME,
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe"].filter(Boolean);
  for (const k of kand) {
    if (path.isAbsolute(k)) { if (fs.existsSync(k)) return k; continue; }
    try { return execFileSync(process.platform === "win32" ? "where" : "which", [k], { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).split(/\r?\n/)[0].trim(); } catch {}
  }
  throw new Error("nie znaleziono Chrome/Edge – ustaw zmienną CHROME");
}

async function czekaj(warunek, ms, opis) {
  const t0 = Date.now();
  for (;;) {
    try { const w = await warunek(); if (w) return w; } catch {}
    if (Date.now() - t0 > ms) throw new Error("przekroczony czas: " + opis);
    await sleep(200);
  }
}

async function serwer() {
  const py = process.env.PYTHON || (process.platform === "win32" ? "python" : "python3");
  const log = fs.openSync(path.join(os.tmpdir(), "vault_test_serwer.log"), "w");
  const p = spawn(py, [path.join(PROG, "serwer.py"), "--bez-przegladarki"], {
    cwd: PROG, stdio: ["ignore", log, log], detached: process.platform !== "win32",
    env: { ...process.env, VAULT_BIND: ADRES, VAULT_HOSTS: `${ADRES}:8766`, PYTHONIOENCODING: "utf-8" },
  });
  procesy.push(p);
  const url = `http://${ADRES}:8766`;
  await czekaj(async () => (await fetch(url + "/api/ping")).ok, 60000, "start serwera");
  return url + "/konfigurator/";
}

// minimalny klient DevTools: wysyłanie poleceń i zdarzenia
function cdp(wsUrl) {
  const ws = new WebSocket(wsUrl);
  let id = 0;
  const czeka = new Map(), sluchacze = [];
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id && czeka.has(m.id)) { const [ok, zle] = czeka.get(m.id); czeka.delete(m.id); m.error ? zle(new Error(m.error.message)) : ok(m.result); }
    else if (m.method) sluchacze.forEach(f => f(m));
  };
  const gotowy = new Promise((ok, zle) => { ws.onopen = ok; ws.onerror = () => zle(new Error("WebSocket DevTools")); });
  return {
    gotowy, ws,
    wyslij: (method, params = {}) => new Promise((ok, zle) => { czeka.set(++id, [ok, zle]); ws.send(JSON.stringify({ id, method, params })); }),
    na: f => sluchacze.push(f),
  };
}

(async () => {
  if (!URL_) URL_ = await serwer();
  const exe = przegladarka();
  profil = fs.mkdtempSync(path.join(os.tmpdir(), "vault_test_profil_"));
  const p = spawn(exe, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profil}`,
    "--no-first-run", "--no-default-browser-check", "--disable-extensions",
    "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--window-size=1440,900", "about:blank"],
    { stdio: "ignore", detached: process.platform !== "win32" });
  procesy.push(p);
  const port = await czekaj(() => fs.readFileSync(path.join(profil, "DevToolsActivePort"), "utf8").split("\n")[0].trim(), 30000, "start przeglądarki");
  const strona = await czekaj(async () => (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === "page"), 10000, "karta przeglądarki");
  const c = cdp(strona.webSocketDebuggerUrl);
  await c.gotowy;

  const bledyStrony = [];
  c.na(m => {
    if (m.method === "Runtime.exceptionThrown") {
      const d = m.params.exceptionDetails;
      bledyStrony.push("wyjątek: " + (d.exception?.description || d.text).split("\n").slice(0, 3).join(" | "));
    } else if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") {
      bledyStrony.push("console.error: " + m.params.args.map(a => a.value ?? a.description ?? "").join(" ").slice(0, 300));
    }
  });
  await c.wyslij("Runtime.enable");
  await c.wyslij("Page.enable");
  console.log(`przeglądarka: ${path.basename(exe)}, strona: ${URL_}`);
  await c.wyslij("Page.navigate", { url: URL_ });

  const ocen = async (wyr, czas = 600000) => {
    const r = await Promise.race([
      c.wyslij("Runtime.evaluate", { expression: wyr, awaitPromise: true, returnByValue: true }),
      sleep(czas).then(() => { throw new Error("przekroczony czas testu"); })]);
    if (r.exceptionDetails) throw new Error((r.exceptionDetails.exception?.description || r.exceptionDetails.text).split("\n").slice(0, 4).join(" | "));
    return r.result.value;
  };
  await czekaj(() => ocen("typeof buildBom === 'function' && SERVER.checked === true && SERVER.ok === true", 5000), 60000, "wczytanie konfiguratora");

  let zle = false;
  const t0 = Date.now();
  const macierz = await ocen(fs.readFileSync(path.join(__dirname, "test_macierz.js"), "utf8"));
  const okM = macierz && !macierz.errors.length && !macierz.missing.length && macierz.combos > 0;
  console.log(`test_macierz: ${macierz?.combos} kombinacji, błędy ${macierz?.errors.length}, brak pliku ${macierz?.missing.length}, ` +
    `nieużyte ${macierz?.unused.length} (${((Date.now() - t0) / 1000).toFixed(1)} s) – ${okM ? "OK" : "BŁĄD"}`);
  if (!okM) { zle = true; console.log(JSON.stringify({ errors: macierz?.errors, missing: macierz?.missing }, null, 1)); }

  const tlum = fs.readFileSync(path.join(__dirname, "test_tlumaczen.js"), "utf8");
  const k = tlum.lastIndexOf("})();");
  for (const j of JEZYKI) {
    const t1 = Date.now();
    const w = await ocen(tlum.slice(0, k) + `})(${JSON.stringify(j)});` + tlum.slice(k + 5));
    const okT = w && !w.missing.length && !w.polishText.length;
    console.log(`test_tlumaczen ${j}: ${w?.combos} kombinacji, brak tłumaczeń ${w?.missing.length}, polski tekst ${w?.polishText.length} ` +
      `(${((Date.now() - t1) / 1000).toFixed(1)} s) – ${okT ? "OK" : "BŁĄD"}`);
    if (!okT) { zle = true; console.log(JSON.stringify({ missing: w?.missing, polishText: w?.polishText }, null, 1)); }
  }
  await sleep(500);  // zdarzenia z ostatnich chwil (np. zapytania w tle po renderze)
  if (bledyStrony.length) { zle = true; console.log("błędy na stronie:\n  " + [...new Set(bledyStrony)].join("\n  ")); }
  console.log(zle ? "WYNIK: BŁĄD" : "WYNIK: OK");
  c.ws.close();
  koniec(zle ? 1 : 0);
})().catch(e => { console.error("BŁĄD:", e.message); koniec(1); });
