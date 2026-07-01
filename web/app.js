/* ░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░
   BussolaFiscal · Radar NCM — SPA (roteamento por hash, sem build)
   Consome a API FastAPI: /newsletter/days, /newsletter/feed, /newsletter/:date
   ░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░ */

const API = "/newsletter";
const FOLLOW_KEY = "bf_followed_v1";
const main = document.getElementById("main");

/* ── util ─────────────────────────────────────────────────────── */
const $ = (sel, root = document) => root.querySelector(sel);
const el = (tag, attrs = {}, html) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k === "html") n.innerHTML = v;
    else if (v !== null && v !== undefined) n.setAttribute(k, v);
  }
  if (html !== undefined) n.innerHTML = html;
  return n;
};
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
  );

const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const DIAS = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
function parseDate(iso) {
  const [y, m, d] = String(iso).split("-").map(Number);
  return new Date(y, (m || 1) - 1, d || 1);
}
function fmtLong(iso) {
  const dt = parseDate(iso);
  return `${DIAS[dt.getDay()]}, ${dt.getDate()} de ${MESES[dt.getMonth()]} de ${dt.getFullYear()}`;
}

async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return r.json();
}

/* cache simples por sessão */
const cache = {};
const feedData = () => (cache.feed ??= getJSON(`${API}/feed`));
const daysData = () => (cache.days ??= getJSON(`${API}/days`));

/* ── toast ────────────────────────────────────────────────────── */
let toastT;
function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.hidden = false;
  requestAnimationFrame(() => t.classList.add("show"));
  clearTimeout(toastT);
  toastT = setTimeout(() => {
    t.classList.remove("show");
    setTimeout(() => (t.hidden = true), 220);
  }, 2200);
}

/* ── documentos seguidos (localStorage) ───────────────────────── */
function getFollows() {
  try { return JSON.parse(localStorage.getItem(FOLLOW_KEY)) || []; }
  catch { return []; }
}
function isFollowed(url) {
  return getFollows().some((f) => f.source_url === url);
}
function toggleFollow(item) {
  let list = getFollows();
  const exists = list.some((f) => f.source_url === item.source_url);
  if (exists) {
    list = list.filter((f) => f.source_url !== item.source_url);
    toast("Documento removido dos seguidos");
  } else {
    list.unshift({ ...item, followed_at: new Date().toISOString() });
    toast("Documento seguido ✓");
  }
  localStorage.setItem(FOLLOW_KEY, JSON.stringify(list));
  updateFollowBadge();
  return !exists;
}
function updateFollowBadge() {
  const b = document.getElementById("followBadge");
  const n = getFollows().length;
  b.textContent = n;
  b.hidden = n === 0;
}

/* ── ícones inline ────────────────────────────────────────────── */
const I = {
  check: '<svg viewBox="0 0 24 24"><path d="M20 6 9 17l-5-5"/></svg>',
  ext: '<svg viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-9 9M19 13v6H5V5h6"/></svg>',
  bookmark: '<svg viewBox="0 0 24 24"><path d="M6 4h12v16l-6-4-6 4z"/></svg>',
  arrow: '<svg viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
  back: '<svg viewBox="0 0 24 24"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>',
  search: '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m21 21-4-4"/></svg>',
  book: '<svg viewBox="0 0 24 24"><path d="M4 5a2 2 0 0 1 2-2h12v18H6a2 2 0 0 0-2 2z"/><path d="M4 19h14"/></svg>',
  alert: '<svg viewBox="0 0 24 24"><path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/></svg>',
  empty: '<svg viewBox="0 0 24 24"><path d="M6 4h12v16l-6-4-6 4z"/></svg>',
};

/* ── card de notícia (reutilizado em vários lugares) ──────────── */
function newsCard(item) {
  const card = el("article", { class: "card" });
  const following = isFollowed(item.source_url);

  const meta = [];
  if (item.verified) meta.push(`<span class="verified">${I.check} Verificado</span><span class="sep"></span>`);
  if (item.date) meta.push(`<a href="#/dia/${esc(item.date)}" style="color:inherit">${esc(fmtLong(item.date))}</a>`);
  if (item.published_hint) meta.push(`<span class="sep"></span><span>${esc(item.published_hint)}</span>`);

  const chips = [];
  (item.ncm_codes || []).forEach((c) => chips.push(`<span class="chip chip-mono">${esc(c)}</span>`));
  if (item.impact) chips.push(`<span class="chip chip-impact">Tem impacto prático</span>`);

  const blocks = [];
  if (item.context) {
    blocks.push(`
      <div class="block context">
        <div class="block-label">${I.book} Contexto e histórico</div>
        <div class="body">${esc(item.context)}</div>
      </div>`);
  }
  if ((item.key_points || []).length) {
    blocks.push(`
      <div class="block">
        <div class="block-label">Pontos principais</div>
        <ul class="keypoints">${item.key_points.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>
      </div>`);
  }
  if (item.impact) {
    blocks.push(`
      <div class="block impact">
        <div class="block-label">${I.alert} Como isso te afeta</div>
        <div class="body">${esc(item.impact)}</div>
      </div>`);
  }

  card.innerHTML = `
    <div class="card-meta">${meta.join(" ")}</div>
    <h3>${esc(item.title)}</h3>
    <p class="summary">${esc(item.summary)}</p>
    ${chips.length ? `<div class="chips">${chips.join("")}</div>` : ""}
    ${blocks.join("")}
    <div class="card-foot">
      <a class="source-link" href="${esc(item.source_url)}" target="_blank" rel="noopener">
        ${I.ext} ${esc(item.source_name || "Ver fonte")}
      </a>
      <button class="follow-btn ${following ? "following" : ""}" type="button">
        ${I.bookmark} <span>${following ? "Seguindo" : "Seguir"}</span>
      </button>
    </div>`;

  const btn = $(".follow-btn", card);
  btn.addEventListener("click", () => {
    const now = toggleFollow(item);
    btn.classList.toggle("following", now);
    $("span", btn).textContent = now ? "Seguindo" : "Seguir";
  });
  return card;
}

function emptyState(icon, title, msg) {
  return `<div class="empty">
    <div class="ico-circle">${icon}</div>
    <h3>${esc(title)}</h3>
    <p>${esc(msg)}</p>
  </div>`;
}

/* ░░ PÁGINA: INÍCIO ░░ */
async function viewHome() {
  main.innerHTML = `<div class="loading">Carregando…</div>`;
  const [feed, days] = await Promise.all([feedData(), daysData()]);
  const items = feed.items || [];
  const latest = items.slice(0, 3);

  main.innerHTML = `
    <section class="hero">
      <span class="chip credit-pill pill">${items.length} itens auditados no radar</span>
      <h2>O radar de NCM com <span class="accent">fundamentação normativa.</span></h2>
      <p>Cada notícia de NCM, COMEX e tributação é pesquisada em fontes reais, redigida com
         contexto histórico e validada antes de publicar — rastreável até a origem.</p>
      <div class="cta-row">
        <a class="btn btn-primary" href="#/noticias">Explorar notícias ${I.arrow}</a>
        <a class="btn btn-ghost" href="#/dias">Ver por dias</a>
      </div>
    </section>

    <div class="stats">
      <div class="stat"><div class="v">${items.length}</div><div class="l">notícias verificadas</div></div>
      <div class="stat"><div class="v">${(days.days || []).length}</div><div class="l">dias no radar</div></div>
      <div class="stat"><div class="v">${(feed.sources || []).length}</div><div class="l">fontes acompanhadas</div></div>
    </div>

    <div class="section-head">
      <h3>Mais recentes</h3>
      <a href="#/noticias">Ver todas ${""}</a>
    </div>
    <div class="feed" id="homeFeed"></div>`;

  const wrap = $("#homeFeed");
  if (!latest.length) wrap.innerHTML = emptyState(I.book, "Ainda sem notícias", "Rode o pipeline diário para popular o radar.");
  else latest.forEach((it) => wrap.appendChild(newsCard(it)));
}

/* ░░ PÁGINA: NOTÍCIAS (com filtros) ░░ */
let filterState = { q: "", source: "", ncm: "", onlyImpact: false };
async function viewNoticias() {
  main.innerHTML = `<div class="loading">Carregando…</div>`;
  const feed = await feedData();
  const items = feed.items || [];

  const sourceOpts = (feed.sources || []).map((s) => `<option value="${esc(s)}">${esc(s)}</option>`).join("");
  const ncmOpts = (feed.ncm_codes || []).map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("");

  main.innerHTML = `
    <div class="page-head">
      <div class="eyebrow">Radar</div>
      <h1>Notícias</h1>
      <p>Filtre por termo, NCM, fonte ou impacto prático. Todos os itens são verificados na origem.</p>
    </div>

    <div class="filters">
      <div class="search-box">
        ${I.search}
        <input class="input" id="fq" type="search" placeholder="Buscar por título, resumo, contexto…" value="${esc(filterState.q)}" />
      </div>
      <select class="select" id="fsource"><option value="">Todas as fontes</option>${sourceOpts}</select>
      <select class="select" id="fncm"><option value="">Todos os NCM</option>${ncmOpts}</select>
      <label class="filter-toggle ${filterState.onlyImpact ? "on" : ""}" id="fimpactLbl">
        <input type="checkbox" id="fimpact" ${filterState.onlyImpact ? "checked" : ""}/> Só com impacto
      </label>
      <span class="filter-count" id="fcount"></span>
    </div>

    <div class="feed" id="feed"></div>`;

  // restaura selects
  $("#fsource").value = filterState.source;
  $("#fncm").value = filterState.ncm;

  const apply = () => {
    const { q, source, ncm, onlyImpact } = filterState;
    const ql = q.trim().toLowerCase();
    const filtered = items.filter((it) => {
      if (source && it.source_name !== source) return false;
      if (ncm && !(it.ncm_codes || []).includes(ncm)) return false;
      if (onlyImpact && !it.impact) return false;
      if (ql) {
        const hay = `${it.title} ${it.summary} ${it.context || ""} ${(it.key_points || []).join(" ")}`.toLowerCase();
        if (!hay.includes(ql)) return false;
      }
      return true;
    });
    const wrap = $("#feed");
    wrap.innerHTML = "";
    $("#fcount").textContent = `${filtered.length} de ${items.length}`;
    if (!filtered.length) {
      wrap.innerHTML = emptyState(I.search, "Nenhum resultado", "Ajuste os filtros para ver mais notícias.");
      return;
    }
    filtered.forEach((it) => wrap.appendChild(newsCard(it)));
  };

  let qT;
  $("#fq").addEventListener("input", (e) => {
    filterState.q = e.target.value;
    clearTimeout(qT);
    qT = setTimeout(apply, 140);
  });
  $("#fsource").addEventListener("change", (e) => { filterState.source = e.target.value; apply(); });
  $("#fncm").addEventListener("change", (e) => { filterState.ncm = e.target.value; apply(); });
  $("#fimpact").addEventListener("change", (e) => {
    filterState.onlyImpact = e.target.checked;
    $("#fimpactLbl").classList.toggle("on", e.target.checked);
    apply();
  });
  apply();
}

/* ░░ PÁGINA: DIAS ░░ */
async function viewDias() {
  main.innerHTML = `<div class="loading">Carregando…</div>`;
  const data = await daysData();
  const days = data.days || [];

  main.innerHTML = `
    <div class="page-head">
      <div class="eyebrow">Arquivo</div>
      <h1>Dias</h1>
      <p>Cada dia é uma edição do radar. Abra para ver todas as notícias verificadas da data.</p>
    </div>
    <div class="day-grid" id="dayGrid"></div>`;

  const grid = $("#dayGrid");
  if (!days.length) {
    grid.outerHTML = emptyState(I.book, "Sem edições ainda", "As edições diárias aparecem aqui assim que o pipeline rodar.");
    return;
  }
  days.forEach((d) => {
    const dt = parseDate(d.date);
    const card = el("a", { class: "day-card", href: `#/dia/${d.date}` });
    card.innerHTML = `
      <div class="date-row">
        <div>
          <div class="dow">${DIAS[dt.getDay()]}</div>
          <div class="dnum">${dt.getDate()} <span class="dmon">${MESES[dt.getMonth()]} ${dt.getFullYear()}</span></div>
        </div>
        <span class="count-pill">${d.items_count} ${d.items_count === 1 ? "item" : "itens"}</span>
      </div>
      <ul>${(d.titles || []).map((t) => `<li>${esc(t)}</li>`).join("") || '<li style="color:var(--text-3)">Sem itens verificados</li>'}</ul>`;
    grid.appendChild(card);
  });
}

/* ░░ PÁGINA: DIA ESPECÍFICO ░░ */
async function viewDia(date) {
  main.innerHTML = `<div class="loading">Carregando…</div>`;
  let nl;
  try {
    nl = await getJSON(`${API}/${date}`);
  } catch {
    main.innerHTML = `
      <a class="back-link" href="#/dias">${I.back} Voltar para Dias</a>
      ${emptyState(I.book, "Edição não encontrada", `Não há newsletter publicada para ${date}.`)}`;
    return;
  }
  const items = nl.items || [];
  main.innerHTML = `
    <a class="back-link" href="#/dias">${I.back} Voltar para Dias</a>
    <div class="page-head">
      <div class="eyebrow">Edição diária</div>
      <h1>${esc(fmtLong(nl.date))}</h1>
      <p>${items.length} ${items.length === 1 ? "notícia verificada" : "notícias verificadas"}${
        nl.total_rejected ? ` · ${nl.total_rejected} reprovada(s) na auditoria` : ""}.</p>
    </div>
    <div class="feed" id="feed"></div>`;
  const wrap = $("#feed");
  if (!items.length) wrap.innerHTML = emptyState(I.book, "Nada verificado neste dia", "Nenhum item passou na auditoria nesta data.");
  else items.forEach((it) => wrap.appendChild(newsCard({ ...it, date: nl.date })));
}

/* ░░ PÁGINA: DOCUMENTOS SEGUIDOS ░░ */
function viewSeguidos() {
  const list = getFollows();
  main.innerHTML = `
    <div class="page-head">
      <div class="eyebrow">Sua biblioteca</div>
      <h1>Documentos seguidos</h1>
      <p>Notícias e fontes que você marcou para acompanhar. Ficam salvas neste navegador.</p>
    </div>
    <div class="feed" id="feed"></div>`;
  const wrap = $("#feed");
  if (!list.length) {
    wrap.innerHTML = emptyState(I.empty,
      "Nenhum documento seguido",
      "Toque em “Seguir” em qualquer notícia para guardá-la aqui e voltar quando quiser.");
    return;
  }
  list.forEach((it) => wrap.appendChild(newsCard(it)));
}

/* ── roteador ─────────────────────────────────────────────────── */
const routes = {
  "": { fn: viewHome, key: "home" },
  "noticias": { fn: viewNoticias, key: "noticias" },
  "dias": { fn: viewDias, key: "dias" },
  "seguidos": { fn: viewSeguidos, key: "seguidos" },
};

function setActiveNav(key) {
  document.querySelectorAll(".nav-item").forEach((a) =>
    a.classList.toggle("active", a.dataset.route === key)
  );
}

async function router() {
  const hash = location.hash.replace(/^#\/?/, "");
  const [seg, param] = hash.split("/");
  window.scrollTo(0, 0);

  try {
    if (seg === "dia" && param) {
      setActiveNav("dias");
      await viewDia(decodeURIComponent(param));
      return;
    }
    const route = routes[seg] ?? routes[""];
    setActiveNav(route.key);
    await route.fn();
  } catch (err) {
    console.error(err);
    main.innerHTML = emptyState(I.alert, "Erro ao carregar",
      "Não foi possível falar com a API. Confira se o servidor (main.py) está rodando.");
  }
}

window.addEventListener("hashchange", router);
window.addEventListener("DOMContentLoaded", () => {
  updateFollowBadge();
  router();
});
