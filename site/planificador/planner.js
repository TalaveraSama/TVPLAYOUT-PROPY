/* ============================================================
   Planificador Anual de Parrilla — Nexora Air
   Genera 365 días de programación (películas, series, novelas)
   a partir de franjas horarias + catálogo + reglas.
   ============================================================ */
(() => {
  "use strict";

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const pad = n => String(n).padStart(2, "0");
  const MESES = ["Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"];
  const DIAS_CORTO = ["Dom","Lun","Mar","Mié","Jue","Vie","Sáb"];
  const DOW_BTN = [["L",1],["M",2],["X",3],["J",4],["V",5],["S",6],["D",0]];
  const LS_KEY = "nexora-planner-v1";

  /* ---------------- Estado por defecto ---------------- */
  const defaults = () => ({
    channel: "Mi Canal TV",
    year: 2027,
    novelaStart: 1,
    novelas: [
      { id: "n1", title: "Corazón Valiente",      eps: 180, dur: 45 },
      { id: "n2", title: "La Herencia",           eps: 160, dur: 45 },
      { id: "n3", title: "Sueños de Verano",      eps: 170, dur: 45 },
      { id: "n4", title: "Fuego Cruzado",         eps: 150, dur: 45 },
      { id: "n5", title: "Más allá del Silencio", eps: 160, dur: 45 }
    ],
    series: [
      { id: "s1", title: "Misterios del Sur",   eps: 100, dur: 45 },
      { id: "s2", title: "La Familia Pérez",    eps: 220, dur: 30 },
      { id: "s3", title: "Código Rojo",         eps: 120, dur: 42 },
      { id: "s4", title: "Noche de Estrellas",  eps: 160, dur: 40 },
      { id: "s5", title: "Caminos de Sal",      eps: 130, dur: 45 }
    ],
    peliculas: [
      ["El Último Tren",112],["Bajo el Mismo Cielo",98],["La Ruta del Norte",124],
      ["Verano en la Playa",95],["El secreto del faro",107],["Código Vermello",118],
      ["Amor de Mercado",101],["La casa de las colinas",130],["Tormenta en Alta Mar",115],
      ["Domingo de Rojo",99],["El pianista ciego",122],["Sombra y Ceniza",108],
      ["La última carta",94],["Puertos de Luna",117],["El vuelo del cóndor",126],
      ["Niebla en el valle",103],["Risa en la ciudad",92],["Corazón de Acero",120],
      ["La isla prohibida",110],["Un lunes cualquiera",96],["El hombre de la montaña",128],
      ["Días de lluvia",105],["El escape perfecto",114],["Bodas y truenos",99],
      ["La escuela vieja",101],["Río abajo",119],["El jurado",106],
      ["Camino de vuelta",113],["Noche de brujas",97],["La señora del jardín",121],
      ["Fuego en la pradera",109],["El relojero",100],["Kilómetro cero",116],
      ["La banda de los tres",104],["Olvido y Sal",123],["El último verano",111],
      ["Crimen en el mercado",102],["La voz del pozo",118],["Duelo al amanecer",125],
      ["Siete hermanas",114],["El aprendiz",98],["Mar adentro",127],
      ["La plaza mayor",103],["El hombre bueno",117],["Viento del este",95],
      ["Cumbres lejanas",129],["Nada que perder",93],["El otro lado",122]
    ].map(([title, dur], i) => ({ id: "p" + (i + 1), title, dur })),
    slots: [
      { time: "07:00", type: "novela",   label: "Novela matutina", days: [1,2,3,4,5,6,0] },
      { time: "09:00", type: "serie",    label: "Serie de mañana", days: [1,2,3,4,5,6] },
      { time: "14:00", type: "pelicula", label: "Cine de tarde",   days: [1,2,3,4,5,6,0] },
      { time: "19:00", type: "novela",   label: "Novela prime",    days: [1,2,3,4,5,6,0] },
      { time: "21:30", type: "pelicula", label: "Cine de noche",   days: [1,2,3,4,5,6,0] },
      { time: "23:45", type: "serie",    label: "Serie nocturna",  days: [5,6] }
    ],
    rules: { gap: 14, novOrder: "seq", premier: "none", breakDays: 2, marathon: 0 }
  });

  let S = load() || defaults();
  let schedule = [];       // items planificados
  let currentDay = null;   // "YYYY-MM-DD"
  let tableLimit = 300;

  function load() {
    try {
      const raw = localStorage.getItem(LS_KEY);
      if (!raw) return null;
      const p = JSON.parse(raw);
      return { ...defaults(), ...p, rules: { ...defaults().rules, ...(p.rules || {}) } };
    } catch { return null; }
  }
  function save() {
    try { localStorage.setItem(LS_KEY, JSON.stringify(S)); } catch {}
  }

  /* ---------------- Utilidades ---------------- */
  const daysInYear = y => (y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0)) ? 366 : 365;
  const eachDay = y => {
    const out = [], d = new Date(y, 0, 1);
    while (d.getFullYear() === y) { out.push(new Date(d)); d.setDate(d.getDate() + 1); }
    return out;
  };
  const key = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const fmtDate = d => `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
  const shuffle = arr => {
    const a = [...arr];
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  };
  const epLabel = (type, n) => type === "serie" ? `T${Math.ceil(n / 10)}E${pad(((n - 1) % 10) + 1)}` : `Ep. ${n}`;

  /* ============================================================
     MOTOR DE GENERACIÓN
     ============================================================ */
  function generate() {
    const year = S.year;
    const days = eachDay(year);
    const slots = [...S.slots].sort((a, b) => a.time.localeCompare(b.time));

    // --- cursores de estado ---
    // Películas: bolsa barajada + última emisión por id
    let movieBag = shuffle(S.peliculas.map(p => p.id));
    const lastAired = {};           // id -> dayIndex
    let moviePass = 0;              // vueltas al catálogo (0 = primera)
    const movieById = Object.fromEntries(S.peliculas.map(p => [p.id, p]));

    // Series: lista plana de episodios
    const serEps = [];
    S.series.forEach(sr => { for (let e = 1; e <= sr.eps; e++) serEps.push({ sr, e }); });
    let serIdx = 0, serWrap = false;

    // Novelas
    const novState = S.novelas.map(n => ({ n, emitted: 0 }));
    let novSeqIdx = 0, novBreak = 0, novWrap = false;

    const out = [];
    let premierDone = false;
    const premierWd = { fri: 5, sat: 6, sun: 0 }[S.rules.premier] ?? -1;

    days.forEach((date, di) => {
      const wd = date.getDay();
      premierDone = false;
      let novEmitToday = 0; // franjas de novela ya servidas hoy (para paridad)

      for (const slot of slots) {
        if (!slot.days.includes(wd)) continue;

        /* ---------- NOVELA ---------- */
        if (slot.type === "novela") {
          if (S.novelas.length === 0) continue;

          if (S.rules.novOrder === "seq") {
            if (novBreak > 0) { novBreak--; continue; }        // descanso entre novelas
            // buscar siguiente novela con episodios
            let guard = 0;
            while (guard++ < S.novelas.length) {
              const st = novState[novSeqIdx];
              if (st.emitted < st.n.eps) break;
              // novela agotada → descanso y paso a la siguiente
              novSeqIdx = (novSeqIdx + 1) % novState.length;
              if (novSeqIdx === 0) novWrap = true;
              if (novBreak > 0) { novBreak--; continue; }
            }
            const st = novState[novSeqIdx];
            if (st.emitted >= st.n.eps) { // todas agotadas: reiniciar
              novState.forEach(x => x.emitted = 0);
              novWrap = true;
            }
            const st2 = novState[novSeqIdx];
            st2.emitted++;
            out.push(mk(date, slot, "novela", st2.n.title, S.novelaStart + st2.emitted - 1, st2.n.dur,
              novWrap ? "Repetición" : ""));
            if (st2.emitted >= st2.n.eps && novSeqIdx === novState.length - 1) novWrap = true;
            // fin de novela → activar descanso
            if (st2.emitted >= st2.n.eps) {
              novSeqIdx = (novSeqIdx + 1) % novState.length;
              novBreak = S.rules.breakDays;
              if (novSeqIdx === 0) novWrap = true;
            }
          } else {
            // rotación paralela: la que menos episodios lleva
            if (novBreak > 0) { novBreak--; continue; }
            let min = Infinity, pick = -1;
            novState.forEach((x, i) => { if (x.emitted < x.n.eps && x.emitted < min) { min = x.emitted; pick = i; } });
            if (pick === -1) { // todas agotadas → segunda vuelta
              novState.forEach(x => x.emitted = 0); novWrap = true;
              novState.forEach((x, i) => { if (x.emitted < min) { min = x.emitted; pick = i; } });
              pick = 0;
            }
            const st = novState[pick];
            st.emitted++;
            out.push(mk(date, slot, "novela", st.n.title, S.novelaStart + st.emitted - 1, st.n.dur,
              novWrap ? "Repetición" : ""));
            if (st.emitted >= st.n.eps && novState.every(x => x.emitted >= x.n.eps)) novBreak = S.rules.breakDays;
          }
          novEmitToday++;
          continue;
        }

        /* ---------- SERIE ---------- */
        if (slot.type === "serie") {
          if (serEps.length === 0) continue;
          if (serIdx >= serEps.length) { serIdx = 0; serWrap = true; } // segunda vuelta
          const item = serEps[serIdx++];
          out.push(mk(date, slot, "serie", item.sr.title, item.e, item.sr.dur,
            serWrap ? "Repetición" : ""));
          continue;
        }

        /* ---------- PELÍCULA ---------- */
        if (slot.type === "pelicula") {
          if (S.peliculas.length === 0) continue;
          let picked = null;
          // preferir una película cuya última emisión respete el gap
          for (let k = 0; k < movieBag.length; k++) {
            const id = movieBag[k];
            const la = lastAired[id];
            if (la === undefined || di - la >= S.rules.gap) { picked = k; break; }
          }
          if (picked === null) picked = 0; // ninguna cumple → la siguiente igualmente
          const id = movieBag.splice(picked, 1)[0];
          if (movieBag.length === 0) { movieBag = shuffle(S.peliculas.map(p => p.id)); moviePass++; }
          const m = movieById[id];
          const wasAired = lastAired[id] !== undefined;
          lastAired[id] = di;

          let note = "";
          if (wasAired || moviePass > 0) note = "Repetición";
          if (premierWd === wd && !premierDone) { note = note ? note + " · Estreno" : "Estreno"; premierDone = true; }
          if (S.rules.marathon === "1" && wd === 0) {
            out.push(mk(date, slot, "pelicula", m.title, "", m.dur, (note ? note + " · " : "") + "Doble sesión 1/2"));
            // segunda función: siguiente película del día
            const id2 = movieBag.length ? movieBag.shift() : null;
            if (id2) {
              const m2 = movieById[id2];
              if (movieBag.length === 0) { movieBag = shuffle(S.peliculas.map(p => p.id)); moviePass++; }
              const was2 = lastAired[id2] !== undefined;
              lastAired[id2] = di;
              out.push(mk(date, { ...slot, time: addMin(slot.time, m.dur + 10) }, "pelicula", m2.title, "", m2.dur,
                (was2 ? "Repetición · " : "") + "Doble sesión 2/2"));
            }
            continue;
          }
          out.push(mk(date, slot, "pelicula", m.title, "", m.dur, note));
        }
      }
    });

    schedule = out;
    currentDay = currentDay && schedule.some(i => i.day === currentDay)
      ? currentDay : key(days[0]);
    save();
    renderAll();
  }

  function mk(date, slot, type, title, ep, durMin, note) {
    return {
      day: key(date), date, wd: date.getDay(),
      time: slot.time, type, title, ep, durMin,
      note: note || "", franja: slot.label || ""
    };
  }
  function addMin(hhmm, mins) {
    const [h, m] = hhmm.split(":").map(Number);
    const t = h * 60 + m + mins;
    return `${pad(Math.floor(t / 60) % 24)}:${pad(t % 60)}`;
  }

  /* ============================================================
     RENDER
     ============================================================ */
  function renderAll() {
    renderKpis();
    renderCalendar();
    renderDay();
    renderTable();
    renderStats();
  }

  function renderKpis() {
    const novelas = schedule.filter(i => i.type === "novela").length;
    const series  = schedule.filter(i => i.type === "serie").length;
    const pelis   = schedule.filter(i => i.type === "pelicula").length;
    const hours   = Math.round(schedule.reduce((a, i) => a + i.durMin, 0) / 60);
    $("#k-days").textContent = new Set(schedule.map(i => i.day)).size;
    $("#k-items").textContent = schedule.length.toLocaleString("es");
    $("#k-nov").textContent = novelas.toLocaleString("es");
    $("#k-ser").textContent = series.toLocaleString("es");
    $("#k-pel").textContent = pelis.toLocaleString("es");
    $("#k-hours").textContent = hours.toLocaleString("es") + " h";
  }

  /* ---------- Calendario ---------- */
  function renderCalendar() {
    const y = S.year;
    const byDay = {};
    schedule.forEach(i => { (byDay[i.day] = byDay[i.day] || []).push(i); });

    const grid = $("#year-grid");
    grid.innerHTML = "";

    for (let m = 0; m < 12; m++) {
      const first = new Date(y, m, 1);
      const total = new Date(y, m + 1, 0).getDate();
      const offset = (first.getDay() + 6) % 7; // lunes = 0

      const box = document.createElement("div");
      box.className = "month";
      const items = schedule.filter(i => i.date.getMonth() === m);
      box.innerHTML = `<h3>${MESES[m]} <small>${items.length} emisiones</small></h3>
        <div class="dow"><span>L</span><span>M</span><span>X</span><span>J</span><span>V</span><span>S</span><span>D</span></div>
        <div class="days"></div>`;
      const daysEl = box.querySelector(".days");

      for (let i = 0; i < offset; i++) {
        const e = document.createElement("div"); e.className = "day empty"; daysEl.appendChild(e);
      }
      for (let d = 1; d <= total; d++) {
        const date = new Date(y, m, d);
        const k = key(date);
        const list = byDay[k] || [];
        const el = document.createElement("div");
        el.className = "day";
        if (k === currentDay) el.classList.add("sel");
        if (list.some(i => i.note.includes("Repetición"))) el.classList.add("rep");
        const segs = ["n", "s", "p"].filter(t => list.some(i => i.type === t));
        el.innerHTML = `<span class="num">${d}</span><span class="seg">${
          segs.map(t => `<i class="${t}"></i>`).join("")}</span>`;
        el.title = list.length
          ? `${fmtDate(date)} — ${list.length} emisiones`
          : `${fmtDate(date)} — sin programación`;
        el.addEventListener("click", () => { currentDay = k; renderCalendar(); renderDay(); switchTab("day"); });
        daysEl.appendChild(el);
      }
      grid.appendChild(box);
    }
  }

  /* ---------- Detalle del día ---------- */
  function renderDay() {
    const list = schedule.filter(i => i.day === currentDay)
      .sort((a, b) => a.time.localeCompare(b.time));
    const [y, m, d] = currentDay.split("-").map(Number);
    const date = new Date(y, m - 1, d);
    $("#d-title").textContent = `${DIAS_CORTO[date.getDay()]} ${d} de ${MESES[m - 1]} de ${y}`;
    $("#d-count").textContent = `${list.length} emisiones · ${Math.round(list.reduce((a, i) => a + i.durMin, 0) / 60)} h`;

    const tl = $("#timeline");
    if (!list.length) {
      tl.innerHTML = `<div class="hint">Sin programación para este día — revisa las franjas en <b>⚙️ Franjas y reglas</b>.</div>`;
      return;
    }
    tl.innerHTML = list.map(i => `
      <div class="tl-item ${i.type[0]}">
        <div class="hora">${i.time}</div>
        <div class="ttl-cell">
          <span class="badge-t ${i.type}">${i.type === "pelicula" ? "Película" : i.type}</span>
          <div class="franja">${i.franja}</div>
        </div>
        <div class="titulo">${esc(i.title)}
          <small>${i.ep !== "" ? epLabel(i.type, i.ep) + " · " : ""}${i.type === "pelicula" ? "Largometraje" : "Episodio"}${i.note ? " · " + esc(i.note) : ""}</small>
        </div>
        <div class="dur">${i.durMin} min<br><span class="rep-flag">${i.note.includes("Repetición") ? "↺ repetición" : ""}</span></div>
      </div>`).join("");
  }

  /* ---------- Tabla ---------- */
  function filtered() {
    const q = $("#f-q").value.trim().toLowerCase();
    const t = $("#f-type").value;
    const mo = $("#f-month").value;
    const rp = $("#f-rep").value;
    return schedule.filter(i =>
      (!q || i.title.toLowerCase().includes(q)) &&
      (!t || i.type === t) &&
      (mo === "" || i.date.getMonth() === +mo) &&
      (!rp || i.note.includes("Repetición"))
    ).sort((a, b) => (a.day + a.time).localeCompare(b.day + b.time));
  }

  function renderTable() {
    const rows = filtered();
    $("#f-count").textContent = `${rows.length.toLocaleString("es")} resultados`;
    const slice = rows.slice(0, tableLimit);
    $("#tbl-body").innerHTML = slice.map(i => `
      <tr data-day="${i.day}" style="cursor:pointer">
        <td class="num">${fmtDate(i.date)}</td>
        <td class="num">${i.time}</td>
        <td><span class="badge-t ${i.type}" style="margin:0">${
          i.type === "pelicula" ? "Película" : i.type === "novela" ? "Novela" : "Serie"}</span></td>
        <td><strong>${esc(i.title)}</strong><br><span style="color:var(--muted);font-size:12px">${i.franja}</span></td>
        <td>${i.ep !== "" ? epLabel(i.type, i.ep) : "—"}</td>
        <td class="num">${i.durMin}′</td>
        <td style="color:var(--muted);font-size:13px">${esc(i.note) || "—"}</td>
      </tr>`).join("");
    $("#tbl-more").style.display = rows.length > tableLimit ? "block" : "none";

    $$("#tbl-body tr").forEach(tr => tr.addEventListener("click", () => {
      currentDay = tr.dataset.day; renderCalendar(); renderDay(); switchTab("day");
    }));
  }

  /* ---------- Estadísticas ---------- */
  function renderStats() {
    const countBy = type => {
      const m = {};
      schedule.filter(i => i.type === type).forEach(i => { m[i.title] = (m[i.title] || 0) + 1; });
      return Object.entries(m).sort((a, b) => b[1] - a[1]);
    };
    const bar = (el, rows, cls, unit) => {
      const max = rows.length ? rows[0][1] : 1;
      $(el).innerHTML = rows.slice(0, 8).map(([t, v]) => `
        <div class="bar-row">
          <span class="lbl" title="${esc(t)}">${esc(t)}</span>
          <div class="bar-track"><div class="bar-fill ${cls}" style="width:${(v / max) * 100}%"></div></div>
          <span class="val">${v}${unit}</span>
        </div>`).join("") || `<div class="hint">Sin datos.</div>`;
    };
    bar("#st-movies", countBy("pelicula"), "p", "×");
    bar("#st-series", countBy("serie"), "s", "");
    bar("#st-novelas", countBy("novela"), "n", "");

    const byDay = {};
    schedule.forEach(i => { (byDay[i.day] = byDay[i.day] || []).push(i); });
    const slotsPerDay = {};
    S.slots.forEach(s => s.days.forEach(d => slotsPerDay[d] = (slotsPerDay[d] || 0) + 1));
    const full = Object.keys(byDay).filter(k => {
      const wd = new Date(k + "T12:00:00").getDay();
      return byDay[k].length >= (slotsPerDay[wd] || 0);
    }).length;
    $("#s-days").textContent = full;
    $("#s-rep").textContent = schedule.filter(i => i.note.includes("Repetición")).length.toLocaleString("es");
    $("#s-novelas").textContent = new Set(schedule.filter(i => i.type === "novela").map(i => i.title)).size;
    $("#s-series").textContent = new Set(schedule.filter(i => i.type === "serie").map(i => i.title)).size;
  }

  /* ---------- Catálogo ---------- */
  function renderCatalog() {
    const row = (o, type, meta) => `
      <div class="cat-item">
        <span class="t" title="${esc(o.title)}">${esc(o.title)}</span>
        <span class="m">${meta}</span>
        <button class="del" data-type="${type}" data-id="${o.id}" title="Eliminar">✕</button>
      </div>`;
    $("#list-novela").innerHTML = S.novelas.map(n => row(n, "novela", `${n.eps} eps · ${n.dur}′`)).join("")
      || `<div class="hint">Añade tu primera novela.</div>`;
    $("#list-serie").innerHTML = S.series.map(s => row(s, "serie", `${s.eps} eps · ${s.dur}′`)).join("")
      || `<div class="hint">Añade tu primera serie.</div>`;
    $("#list-pelicula").innerHTML = S.peliculas.map(p => row(p, "pelicula", `${p.dur}′`)).join("")
      || `<div class="hint">Añade tu primera película.</div>`;

    $$(".cat-item .del").forEach(b => b.addEventListener("click", () => {
      const { type, id } = b.dataset;
      if (type === "novela") S.novelas = S.novelas.filter(x => x.id !== id);
      if (type === "serie") S.series = S.series.filter(x => x.id !== id);
      if (type === "pelicula") S.peliculas = S.peliculas.filter(x => x.id !== id);
      save(); renderCatalog(); generate();
    }));
  }

  /* ---------- Franjas ---------- */
  function renderSlots() {
    const TYPE_LBL = { novela: "Novela", serie: "Serie", pelicula: "Película" };
    $("#slots").innerHTML = S.slots.map((s, i) => `
      <div class="slot-row" data-i="${i}">
        <input type="time" value="${s.time}" data-f="time">
        <select data-f="type">
          <option value="novela" ${s.type === "novela" ? "selected" : ""}>Novela</option>
          <option value="serie" ${s.type === "serie" ? "selected" : ""}>Serie</option>
          <option value="pelicula" ${s.type === "pelicula" ? "selected" : ""}>Película</option>
        </select>
        <input type="text" value="${esc(s.label)}" placeholder="Nombre de la franja" data-f="label">
        <div class="days-pick">${DOW_BTN.map(([l, v]) =>
          `<button class="${s.days.includes(v) ? "on" : ""}" data-day="${v}" title="${l}">${l}</button>`).join("")}</div>
        <div style="display:flex;gap:2px">
          <button class="del" data-act="up" title="Subir">↑</button>
          <button class="del" data-act="down" title="Bajar">↓</button>
          <button class="del" data-act="del" title="Eliminar">✕</button>
        </div>
      </div>`).join("");

    $$(".slot-row").forEach(row => {
      const i = +row.dataset.i;
      $$("[data-f]", row).forEach(inp => inp.addEventListener("change", () => {
        S.slots[i][inp.dataset.f] = inp.value;
        save(); generate();
      }));
      $$(".days-pick button", row).forEach(b => b.addEventListener("click", () => {
        const d = +b.dataset.day;
        const days = S.slots[i].days;
        const at = days.indexOf(d);
        at >= 0 ? days.splice(at, 1) : days.push(d);
        b.classList.toggle("on");
        save(); generate();
      }));
      $$("[data-act]", row).forEach(b => b.addEventListener("click", () => {
        const act = b.dataset.act;
        if (act === "del") S.slots.splice(i, 1);
        if (act === "up" && i > 0) [S.slots[i - 1], S.slots[i]] = [S.slots[i], S.slots[i - 1]];
        if (act === "down" && i < S.slots.length - 1) [S.slots[i + 1], S.slots[i]] = [S.slots[i], S.slots[i + 1]];
        save(); renderSlots(); generate();
      }));
    });
  }

  /* ---------- Exportaciones ---------- */
  function exportCSV() {
    const head = ["Fecha", "Hora", "Tipo", "Título", "Episodio", "Duración (min)", "Franja", "Nota"];
    const typeLbl = { novela: "Novela", serie: "Serie", pelicula: "Película" };
    const rows = [...schedule]
      .sort((a, b) => (a.day + a.time).localeCompare(b.day + b.time))
      .map(i => [
        fmtDate(i.date), i.time, typeLbl[i.type], i.title,
        i.ep !== "" ? epLabel(i.type, i.ep) : "",
        i.durMin, i.franja, i.note
      ]);
    const csv = "\uFEFF" + [head, ...rows]
      .map(r => r.map(c => `"${String(c).replace(/"/g, '""')}"`).join(";")).join("\r\n");
    download(csv, `parrilla-${S.channel.replace(/\W+/g, "_")}-${S.year}.csv`, "text/csv;charset=utf-8");
  }

  function exportJSON() {
    const payload = {
      meta: { app: "Nexora Air — Planificador Anual", channel: S.channel, year: S.year,
              generatedAt: new Date().toISOString(), items: schedule.length },
      rules: S.rules, franjas: S.slots, novelaStart: S.novelaStart,
      catalogo: { novelas: S.novelas, series: S.series, peliculas: S.peliculas },
      programacion: schedule.map(i => ({
        fecha: i.day, hora: i.time, tipo: i.type, titulo: i.title,
        episodio: i.ep !== "" ? epLabel(i.type, i.ep) : null,
        duracion_min: i.durMin, franja: i.franja, nota: i.note || null
      }))
    };
    download(JSON.stringify(payload, null, 2),
      `parrilla-${S.channel.replace(/\W+/g, "_")}-${S.year}.json`, "application/json");
  }

  function download(text, name, mime) {
    const url = URL.createObjectURL(new Blob([text], { type: mime }));
    const a = document.createElement("a");
    a.href = url; a.download = name; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  /* ---------- Varios ---------- */
  function esc(s) { return String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }
  function switchTab(name) {
    $$(".tab").forEach(t => t.classList.toggle("active", t.dataset.tab === name));
    $$(".panel").forEach(p => p.classList.toggle("active", p.id === "p-" + name));
  }

  /* ============================================================
     INIT
     ============================================================ */
  function init() {
    // años
    const sel = $("#in-year");
    const now = new Date().getFullYear();
    for (let y = now - 1; y <= now + 3; y++) {
      const o = document.createElement("option"); o.value = y; o.textContent = y;
      sel.appendChild(o);
    }
    $("#in-channel").value = S.channel;
    sel.value = S.year;
    $("#in-novela-start").type = "number";
    $("#in-novela-start").min = 1;
    $("#in-novela-start").value = S.novelaStart;
    $("#r-gap").value = S.rules.gap;
    $("#r-nov-order").value = S.rules.novOrder;
    $("#r-premier").value = S.rules.premier;
    $("#r-break").value = S.rules.breakDays;
    $("#r-marathon").value = String(S.rules.marathon);

    // meses del filtro
    const fm = $("#f-month");
    MESES.forEach((m, i) => { const o = document.createElement("option"); o.value = i; o.textContent = m; fm.appendChild(o); });

    // pestañas
    $$(".tab").forEach(t => t.addEventListener("click", () => switchTab(t.dataset.tab)));

    // toolbar
    $("#btn-generate").addEventListener("click", () => { currentDay = null; generate(); switchTab("cal"); });
    $("#btn-csv").addEventListener("click", exportCSV);
    $("#btn-json").addEventListener("click", exportJSON);
    $("#btn-print").addEventListener("click", () => window.print());

    // campos globales
    $("#in-channel").addEventListener("change", e => { S.channel = e.target.value.trim() || "Mi Canal TV"; save(); });
    $("#in-year").addEventListener("change", e => { S.year = +e.target.value; save(); generate(); });
    $("#in-novela-start").addEventListener("change", e => { S.novelaStart = Math.max(1, +e.target.value || 1); save(); generate(); });

    // reglas
    const bindRule = (sel_, fn) => $(sel_).addEventListener("change", e => { fn(e.target); save(); generate(); });
    bindRule("#r-gap", el => S.rules.gap = Math.max(1, +el.value || 1));
    bindRule("#r-nov-order", el => S.rules.novOrder = el.value);
    bindRule("#r-premier", el => S.rules.premier = el.value);
    bindRule("#r-break", el => S.rules.breakDays = Math.max(0, +el.value || 0));
    bindRule("#r-marathon", el => S.rules.marathon = +el.value);

    // filtros de tabla
    ["#f-q", "#f-type", "#f-month", "#f-rep"].forEach(s =>
      $(s).addEventListener("input", () => { tableLimit = 300; renderTable(); }));
    $("#btn-more").addEventListener("click", () => { tableLimit += 500; renderTable(); });

    // navegación de días
    const shift = n => {
      const [y, m, d] = currentDay.split("-").map(Number);
      const dt = new Date(y, m - 1, d + n);
      if (dt.getFullYear() !== S.year) return;
      currentDay = key(dt); renderCalendar(); renderDay();
    };
    $("#d-prev").addEventListener("click", () => shift(-1));
    $("#d-next").addEventListener("click", () => shift(1));
    $("#d-today").addEventListener("click", () => {
      const t = new Date();
      currentDay = t.getFullYear() === S.year ? key(t) : `${S.year}-01-01`;
      renderCalendar(); renderDay();
    });

    // añadir al catálogo
    $$(".cat-add button").forEach(btn => btn.addEventListener("click", () => {
      const type = btn.dataset.add;
      const uid = type[0] + Date.now().toString(36);
      if (type === "novela") {
        const t = $("#nv-title").value.trim(), e = +$("#nv-eps").value, d = +$("#nv-dur").value || 45;
        if (!t || !e) return alert("Título y número de episodios de la novela.");
        S.novelas.push({ id: uid, title: t, eps: e, dur: d });
        $("#nv-title").value = $("#nv-eps").value = $("#nv-dur").value = "";
      } else if (type === "serie") {
        const t = $("#sr-title").value.trim(), e = +$("#sr-eps").value, d = +$("#sr-dur").value || 45;
        if (!t || !e) return alert("Título y número de episodios de la serie.");
        S.series.push({ id: uid, title: t, eps: e, dur: d });
        $("#sr-title").value = $("#sr-eps").value = $("#sr-dur").value = "";
      } else {
        const t = $("#pl-title").value.trim(), d = +$("#pl-dur").value || 100;
        if (!t) return alert("Título de la película.");
        S.peliculas.push({ id: uid, title: t, dur: d });
        $("#pl-title").value = $("#pl-dur").value = "";
      }
      save(); renderCatalog(); generate();
    }));

    $("#btn-slot").addEventListener("click", () => {
      S.slots.push({ time: "12:00", type: "pelicula", label: "Nueva franja", days: [1,2,3,4,5,6,0] });
      save(); renderSlots(); generate();
    });

    renderCatalog();
    renderSlots();
    generate();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
