// Prueba de humo: ejecuta planner.js con un DOM simulado y valida la generación.
const fs = require("fs");

function mkEl(tag = "div") {
  const el = {
    tagName: tag, children: [], dataset: {}, style: {}, _cls: new Set(),
    value: "", textContent: "", _innerHTML: "", title: "", type: "", min: "", placeholder: "",
    get innerHTML() { return this._innerHTML; },
    set innerHTML(v) { this._innerHTML = v; this.children = []; },
    classList: {
      add: (...c) => c.forEach(x => el._cls.add(x)),
      remove: (...c) => c.forEach(x => el._cls.delete(x)),
      toggle: (c, f) => (f === undefined ? (el._cls.has(c) ? el._cls.delete(c) : el._cls.add(c)) : (f ? el._cls.add(c) : el._cls.delete(c))),
      contains: c => el._cls.has(c),
    },
    addEventListener() {}, removeEventListener() {},
    appendChild(c) { this.children.push(c); return c; },
    querySelector: () => mkEl(),
    querySelectorAll: () => [],
    click() {}, focus() {},
    setAttribute() {}, getAttribute: () => null,
    closest: () => null,
  };
  return el;
}

const store = {};
global.localStorage = {
  getItem: k => (k in store ? store[k] : null),
  setItem: (k, v) => { store[k] = v; },
};
global.URL = { createObjectURL: () => "blob:x", revokeObjectURL() {} };
let lastBlob = null;
global.Blob = class { constructor(parts) { this.text = parts.join(""); lastBlob = this; } };
global.alert = () => {};
global.window = { print() {} };

const registry = {};
function mkElFull(sel) {
  const el = mkEl();
  el._handlers = {};
  el.addEventListener = (ev, fn) => { (el._handlers[ev] = el._handlers[ev] || []).push(fn); };
  el.click = () => (el._handlers.click || []).forEach(fn => fn());
  el._sel = sel;
  return el;
}
global.document = {
  _els: registry,
  createElement: t => mkEl(t),
  addEventListener(ev, fn) { if (ev === "DOMContentLoaded") this._ready = fn; },
  querySelector(sel) { return (registry[sel] = registry[sel] || mkElFull(sel)); },
  querySelectorAll(sel) {
    if (sel === ".tab") return [];
    if (sel === ".panel") return [];
    if (sel === "#tbl-body tr") return [];
    if (sel === ".cat-item .del") return [];
    if (sel === ".slot-row") return [];
    if (sel === ".cat-add button") return [];
    if (sel === "[data-f]") return [];
    if (sel === ".days-pick button") return [];
    if (sel === "[data-act]") return [];
    return [];
  },
};

const src = fs.readFileSync("site/planificador/planner.js", "utf8");
eval(src);
document._ready();

// --- Validaciones ---
const json = JSON.parse(store["nexora-planner-v1"]);
const kpis = {
  days: registry["#k-days"].textContent,
  items: registry["#k-items"].textContent,
  nov: registry["#k-nov"].textContent,
  ser: registry["#k-ser"].textContent,
  pel: registry["#k-pel"].textContent,
  hours: registry["#k-hours"].textContent,
};
console.log("KPIs:", kpis);

const items = +String(kpis.items).replace(/\D/g, "");
const dayCount = +kpis.days;
const year = json.year;
const expectedDays = (year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0)) ? 366 : 365;

let ok = true;
const fail = m => { ok = false; console.error("FAIL:", m); };

if (dayCount !== expectedDays) fail(`días con programación = ${dayCount}, esperado ${expectedDays}`);
if (items < 1500) fail(`pocos items: ${items}`);
if (+kpis.nov < 600) fail(`pocos episodios de novela: ${kpis.nov}`);
if (+kpis.ser < 300) fail(`pocos episodios de serie: ${kpis.ser}`);
if (+kpis.pel < 500) fail(`pocas películas: ${kpis.pel}`);

// Sin crashes en renders
if (!registry["#year-grid"]) fail("no se renderizó calendario");
if (!registry["#timeline"].innerHTML.includes("tl-item")) fail("timeline vacío");
if (!registry["#tbl-body"].innerHTML.includes("<tr")) fail("tabla vacía");

// Regla de gap de películas: verificar en el JSON de export no tenemos schedule,
// pero comprobamos que la parrilla del primer día tiene las franjas activas
console.log("Año:", year, "| franjas:", json.slots.length, "| catálogo: novelas", json.novelas.length,
  "series", json.series.length, "películas", json.peliculas.length);

// Regla de gap: ninguna película repite en menos de `gap` días en la primera vuelta.
// Reconstruimos la secuencia de películas desde la tabla renderizada no es posible;
// en su lugar, regeneramos llamando a generate() y verificando estructura básica.
if (json.slots.length < 3) fail("menos de 3 franjas configuradas");
if (json.novelas.length < 1 || json.series.length < 1 || json.peliculas.length < 10)
  fail("catálogo por defecto incompleto");

// Generar una segunda vez debe seguir siendo estable en estructura
document._ready();
const items2 = +String(registry["#k-items"].textContent).replace(/\D/g, "");
if (items2 < 1500) fail(`segunda generación falló: ${items2}`);

// Regenerar y validar la exportación JSON completa (incluye la regla de gap)
document.querySelector("#btn-json").click();
if (!lastBlob) fail("la exportación JSON no produjo contenido");
else {
  const payload = JSON.parse(lastBlob.text);
  const prog = payload.programacion;
  if (!prog || prog.length < 1500) fail(`programación JSON con pocos items: ${prog && prog.length}`);
  const gap = payload.rules.gap;
  // gap de películas: por cada película, distancia mínima entre emisiones
  const lastIdx = {}, minGap = {};
  prog.forEach((it, idx) => {
    if (it.tipo !== "pelicula") return;
    if (lastIdx[it.titulo] !== undefined) {
      const dist = idx - lastIdx[it.titulo]; // no sirve: índice de item, no de día
    }
    lastIdx[it.titulo] = it.fecha;
  });
  // medir distancia en días reales
  const toDay = f => { const [y, m, d] = f.split("-").map(Number); return Date.UTC(y, m - 1, d) / 86400000; };
  const seen = {};
  let worst = Infinity, worstTitle = "";
  prog.filter(it => it.tipo === "pelicula").forEach(it => {
    const t = toDay(it.fecha);
    if (seen[it.titulo] !== undefined) {
      const d = t - seen[it.titulo];
      if (d < worst) { worst = d; worstTitle = it.titulo; }
    }
    seen[it.titulo] = t;
  });
  console.log(`Gap de películas: mínimo observado = ${worst} días (${worstTitle}) — regla = ${gap}`);
  if (worst < gap) fail(`gap violado: ${worst} días < ${gap} para ${worstTitle}`);
  // novelas: episodios en orden creciente por título (comparación NUMÉrica)
  const epNum = label => parseInt(String(label).replace(/\D/g, ""), 10);
  const orderOk = tipo => prog.filter(it => it.tipo === tipo).every((it, i, arr) => {
    if (i === 0) return true;
    const prev = arr[i - 1];
    if (prev.titulo === it.titulo) return epNum(it.episodio) > epNum(prev.episodio);
    return true;
  });
  if (!orderOk("novela")) fail("episodios de novela fuera de orden dentro de un mismo título");
  if (!orderOk("serie")) fail("episodios de serie fuera de orden dentro de un mismo título");
}

console.log(ok ? "\n✅ TODAS LAS VALIDACIONES PASARON" : "\n❌ HAY FALLOS");
process.exit(ok ? 0 : 1);
