/* Fantasy Basquete — app mobile (PWA, sem dependências). */
"use strict";

const STARTERS = ["PG", "SG", "SF", "PF", "C"];
const BENCH = ["B1", "B2", "B3"];
const POS_NAME = { PG: "Armador", SG: "Ala-armador", SF: "Ala", PF: "Ala-pivô", C: "Pivô" };
const COURT_SPOTS = { PG: [50, 84], SG: [17, 62], SF: [83, 62], PF: [25, 30], C: [75, 30] };
const STATUS_NAME = { provavel: "Provável titular", reserva: "Reserva", duvida: "Pouco usado", lesionado: "Lesionado" };

const $app = document.getElementById("app");
const $tabbar = document.getElementById("tabbar");
const $sheet = document.getElementById("sheet");
const $toast = document.getElementById("toast");

const state = {
  token: localStorage.getItem("fb_token"),
  me: null,
  draft: null,         // { round, slots: {PG: player,...}, captain_id }
  pickSlot: null,      // vaga sendo preenchida pelo mercado
  market: { position: "", sort: "price", search: "" },
};

// ---------- utilidades ----------
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (v) => "C$ " + Number(v || 0).toFixed(2).replace(".", ",");
const pts = (v) => (v === null || v === undefined ? "–" : Number(v).toFixed(1).replace(".", ","));
const icon = (id) => `<svg><use href="#i-${id}"/></svg>`;
const initials = (name) => name.split(" ").map((w) => w[0]).slice(0, 2).join("");
const signed = (v) => (v > 0 ? "+" : "") + Number(v).toFixed(2).replace(".", ",");

function toast(msg, error = false) {
  $toast.textContent = msg;
  $toast.className = "toast" + (error ? " error" : "");
  $toast.hidden = false;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => ($toast.hidden = true), 2600);
}

const API_BASE = (window.FANTASY_API || localStorage.getItem("fb_api") || "").replace(/\/$/, "");

async function api(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (state.token) headers.Authorization = "Bearer " + state.token;
  let res;
  try {
    res = await fetch(API_BASE + "/api/fantasy" + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  } catch {
    throw new Error("Sem conexão com o servidor.");
  }
  if (res.status === 401 && path !== "/login" && !path.startsWith("/password")) {
    logout(false);
    throw new Error("Sessão expirada. Entre novamente.");
  }
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) {
    const d = data && data.detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? "Verifique os campos." : "Algo deu errado.");
  }
  return data;
}

function openSheet(html) {
  $sheet.innerHTML = `<div class="panel" role="dialog" aria-modal="true"><div class="grip"></div>${html}</div>`;
  $sheet.hidden = false;
}
function closeSheet() { $sheet.hidden = true; $sheet.innerHTML = ""; }
$sheet.addEventListener("click", (e) => { if (e.target === $sheet || e.target.closest("[data-close]")) closeSheet(); });

function teamBadge(p, size = 36) {
  return `<span class="badge" style="width:${size}px;height:${size}px;background:${esc(p.team_color)}">${esc(p.team)}</span>`;
}

// ---------- rascunho da escalação (guardado no aparelho até salvar) ----------
function draftKey() { return "fb_draft_" + (state.me ? state.me.user.id : "x"); }
function saveDraft() { localStorage.setItem(draftKey(), JSON.stringify(state.draft)); }
function draftCost() { return Object.values(state.draft?.slots || {}).reduce((s, p) => s + p.price, 0); }
function inDraft(id) { return Object.entries(state.draft?.slots || {}).find(([, p]) => p.id === id)?.[0]; }

async function loadDraft(force = false) {
  const lineup = await api("/lineup");
  const local = JSON.parse(localStorage.getItem(draftKey()) || "null");
  if (!force && local && local.round === lineup.round && !lineup.saved) {
    state.draft = local;
  } else {
    state.draft = { round: lineup.round, slots: lineup.slots || {}, captain_id: lineup.captain_id, dirty: false };
  }
  state.lineupInfo = lineup;
  return lineup;
}

function placePlayer(p, slot) {
  const d = state.draft;
  if (!slot) {
    slot = !d.slots[p.position] ? p.position : BENCH.find((b) => !d.slots[b]);
    if (!slot) { toast(`Sem vaga: troque alguém de ${p.position} ou do banco.`, true); return false; }
  }
  if (STARTERS.includes(slot) && p.position !== slot) { toast(`${p.name} joga de ${p.position}, não de ${slot}.`, true); return false; }
  const old = inDraft(p.id);
  if (old) delete d.slots[old];
  d.slots[slot] = p;
  d.dirty = true;
  saveDraft();
  return slot;
}

function removePlayer(slot) {
  const d = state.draft;
  if (d.slots[slot] && d.captain_id === d.slots[slot].id) d.captain_id = null;
  delete d.slots[slot];
  d.dirty = true;
  saveDraft();
}

// ---------- roteamento ----------
const routes = {
  inicio: viewHome, time: viewTeam, mercado: viewMarket, ligas: viewLeagues, liga: viewLeague,
  ranking: viewRanking, rodada: viewLastRound, regras: viewRules, entrar: viewAuth, conta: viewAccount, redefinir: viewReset,
};

async function render() {
  closeSheet();
  const [name, arg] = (location.hash.replace(/^#\/?/, "") || "inicio").split("/");
  if (!state.token && name !== "entrar" && name !== "redefinir") { location.hash = "#/entrar"; return; }
  $tabbar.hidden = !state.token;
  for (const a of $tabbar.querySelectorAll("a")) a.classList.toggle("on", a.dataset.tab === name || (name === "liga" && a.dataset.tab === "ligas"));
  const view = routes[name] || viewHome;
  if (name !== "entrar") $app.innerHTML = `<div class="page"><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div></div>`;
  try {
    await view(arg);
  } catch (e) {
    $app.innerHTML = `<div class="page"><div class="card empty">${esc(e.message)}<br><br><button class="btn small ghost" onclick="render()">Tentar de novo</button></div></div>`;
  }
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", render);

async function ensureMe() {
  state.me = await api("/me");
  return state.me;
}

function logout(navigate = true) {
  if (state.token) api("/logout", { method: "POST" }).catch(() => {});
  state.token = null; state.me = null; state.draft = null;
  localStorage.removeItem("fb_token");
  if ("caches" in window) caches.keys().then((ks) => ks.filter((k) => k.endsWith("-api")).forEach((k) => caches.delete(k)));
  if (navigate) location.hash = "#/entrar";
}

// ---------- telas ----------
function viewAuth() {
  let mode = "login";
  const draw = () => {
    $app.innerHTML = `
      <div class="page auth">
        <div class="row"><img class="logo" src="icons/icon-192.png" alt=""><div><h1>Fantasy Basquete</h1>
          <div class="muted">Escale, pontue e desafie os amigos.</div></div></div>
        <div class="seg"><button data-m="login" class="${mode === "login" ? "on" : ""}">Entrar</button>
          <button data-m="register" class="${mode === "register" ? "on" : ""}">Criar conta</button></div>
        <form id="f" class="page" style="gap:12px">
          <div class="field"><label for="u">Usuário</label><input class="input" id="u" autocomplete="username" autocapitalize="none" required minlength="3" maxlength="30"></div>
          ${mode === "register" ? `<div class="field"><label for="t">Nome do seu time</label><input class="input" id="t" maxlength="40" placeholder="Ex.: Cestinhas FC"></div>
            <div class="field"><label for="e">E-mail <span class="faint">(opcional, para recuperar a senha)</span></label><input class="input" id="e" type="email" autocomplete="email" maxlength="120"></div>` : ""}
          <div class="field"><label for="p">Senha</label><input class="input" id="p" type="password" autocomplete="${mode === "login" ? "current-password" : "new-password"}" required minlength="6"></div>
          <button class="btn block" type="submit">${mode === "login" ? "Entrar" : "Criar conta e ganhar C$ 100"}</button>
          ${mode === "login" ? `<button type="button" class="btn ghost small" id="forgot">Esqueci a senha</button>` : ""}
        </form>
      </div>`;
    const fg = $app.querySelector("#forgot");
    if (fg) fg.onclick = forgotSheet;
    $app.querySelectorAll("[data-m]").forEach((b) => (b.onclick = () => { mode = b.dataset.m; draw(); }));
    $app.querySelector("#f").onsubmit = async (e) => {
      e.preventDefault();
      const btn = e.target.querySelector("button[type=submit]");
      btn.disabled = true;
      try {
        const body = { username: $app.querySelector("#u").value.trim(), password: $app.querySelector("#p").value };
        if (mode === "register") {
          body.team_name = $app.querySelector("#t").value.trim();
          const email = $app.querySelector("#e").value.trim();
          if (email) body.email = email;
        }
        const r = await api(mode === "login" ? "/login" : "/register", { method: "POST", body });
        state.token = r.token;
        localStorage.setItem("fb_token", r.token);
        location.hash = mode === "register" ? "#/time" : "#/inicio";
        if (mode === "register") toast("Bem-vindo! Monte seu primeiro time.");
      } catch (err) { toast(err.message, true); btn.disabled = false; }
    };
  };
  $tabbar.hidden = true;
  draw();
}

async function viewHome() {
  const me = await ensureMe();
  const r = me.round, last = me.last_round;
  $app.innerHTML = `
    <div class="page">
      <div class="row between">
        <div class="grow"><div class="muted small">Olá, ${esc(me.user.username)}</div><h1 class="ellipsis">${esc(me.user.team_name)}</h1></div>
        <a class="icon-btn" href="#/regras" aria-label="Regras">${icon("info")}</a>
        <a class="icon-btn" href="#/conta" aria-label="Minha conta">${icon("user")}</a>
      </div>
      <div class="card hero">
        <div class="muted small">Patrimônio</div>
        <div class="num" style="font-size:34px;font-weight:700">${money(me.user.balance)}</div>
        <div class="stats">
          <div class="stat"><div class="num">${pts(me.user.total_points)}</div><div class="label">Pontos</div></div>
          <div class="stat"><div class="num">${me.position}º</div><div class="label">de ${me.players}</div></div>
          <div class="stat"><div class="num ${last && last.variation > 0 ? "up" : last && last.variation < 0 ? "down" : ""}">${last && last.variation != null ? signed(last.variation) : "–"}</div><div class="label">Últ. variação</div></div>
        </div>
      </div>
      <div class="card">
        <div class="row between"><h2>${esc(r.label)}</h2><span class="chip on" style="height:26px;font-size:12px;display:grid;place-items:center">Mercado aberto</span></div>
        <div class="games" style="margin-top:12px">${r.games.map((g) => `
          <div class="game"><span class="dot" style="background:${esc(g.away_color)}"></span>${esc(g.away)} <span class="faint">@</span> ${esc(g.home)}<span class="dot" style="background:${esc(g.home_color)}"></span></div>`).join("")}</div>
        <a class="btn block" style="margin-top:14px" href="#/time">${me.lineup_saved ? "Ver meu time" : "Escalar time"}</a>
        ${me.lineup_saved ? "" : `<div class="small muted" style="margin-top:8px;text-align:center">Você ainda não salvou a escalação desta rodada.</div>`}
      </div>
      ${last ? `<a class="card row between" href="#/rodada"><div><div class="muted small">${esc(last.label)}</div><h2>${last.points != null ? pts(last.points) + " pts" : "Você não escalou"}</h2></div><span class="muted">Detalhes ›</span></a>` : ""}
    </div>`;
}

async function viewTeam() {
  await ensureMe();
  if (!state.draft || state.draft.round !== state.me.round.number) await loadDraft();
  const d = state.draft, info = state.lineupInfo || {};
  const cost = draftCost(), bal = state.me.user.balance;
  const slotHtml = (slot, court) => {
    const p = d.slots[slot];
    const [x, y] = COURT_SPOTS[slot] || [0, 0];
    const style = court ? `style="left:${x}%;top:${y}%"` : "";
    if (!p) return `<button class="slot" data-slot="${slot}" ${style}><span class="shirt empty">${icon("plus")}</span>
      <span class="name">${slot.startsWith("B") ? "Reserva" : POS_NAME[slot]}</span></button>`;
    return `<button class="slot" data-slot="${slot}" ${style}>
      <span class="shirt" style="background:${esc(p.team_color)}">${esc(p.number ?? initials(p.name))}${d.captain_id === p.id ? `<span class="cap">${icon("crown")}</span>` : ""}</span>
      <span class="name ellipsis">${esc(p.name.split(" ").slice(-1)[0])}</span>
      <span class="meta">${esc(p.position)} · ${money(p.price)}</span></button>`;
  };
  $app.innerHTML = `
    <div class="page">
      <div class="row between"><div><h1>Meu time</h1><div class="muted small">${esc(state.me.round.label)}${info.from_previous && !d.dirty ? " · escalação anterior" : ""}</div></div>
        <button class="icon-btn" id="clear" aria-label="Limpar">${icon("repeat")}</button></div>
      <div class="court"><div class="paint"></div><div class="ft"></div><div class="arc"></div><div class="rim"></div>
        ${STARTERS.map((s) => slotHtml(s, true)).join("")}</div>
      <div><h3 style="margin-bottom:8px">Banco <span class="muted small">entra se um titular não jogar</span></h3>
        <div class="bench">${BENCH.map((s) => slotHtml(s, false)).join("")}</div></div>
      <div class="card savebar">
        <div class="row between small"><span class="muted">Custo do time</span><span><b class="${cost > bal ? "down" : ""}">${money(cost)}</b> <span class="muted">/ ${money(bal)}</span></span></div>
        <div class="budget ${cost > bal ? "over" : ""}" style="margin:8px 0 12px"><i style="width:${Math.min(100, (cost / Math.max(bal, 1)) * 100)}%"></i></div>
        <button class="btn block" id="save">${icon("check")} Salvar escalação</button>
      </div>
    </div>`;
  $app.querySelectorAll("[data-slot]").forEach((b) => (b.onclick = () => slotSheet(b.dataset.slot)));
  $app.querySelector("#clear").onclick = () => {
    openSheet(`<h2>Recomeçar?</h2><p class="muted">Volta para a última escalação salva.</p>
      <div class="row"><button class="btn ghost grow" data-close>Cancelar</button><button class="btn grow" id="ok">Recomeçar</button></div>`);
    $sheet.querySelector("#ok").onclick = async () => { localStorage.removeItem(draftKey()); await loadDraft(true); closeSheet(); viewTeam(); };
  };
  $app.querySelector("#save").onclick = saveLineup;
}

function slotSheet(slot) {
  const p = state.draft.slots[slot];
  if (!p) { state.pickSlot = slot; location.hash = "#/mercado"; return; }
  const isStarter = STARTERS.includes(slot);
  openSheet(`
    <div class="row">${teamBadge(p, 48)}<div class="grow"><h2>${esc(p.name)}</h2>
      <div class="muted small">${esc(p.team_name)} · ${POS_NAME[p.position]}</div></div><div class="price">${money(p.price)}</div></div>
    <div class="stats"><div class="stat"><div class="num">${pts(p.avg_points)}</div><div class="label">Média</div></div>
      <div class="stat"><div class="num">${pts(p.last_points)}</div><div class="label">Última</div></div>
      <div class="stat"><div class="num">${p.games}</div><div class="label">Jogos</div></div></div>
    <div class="page" style="gap:8px;margin-top:16px">
      ${isStarter ? `<button class="btn block ghost" id="cap">${icon("crown")} ${state.draft.captain_id === p.id ? "Já é o capitão (×1,5)" : "Tornar capitão (×1,5)"}</button>` : ""}
      <button class="btn block ghost" id="swap">${icon("repeat")} Trocar jogador</button>
      <button class="btn block ghost" id="rm" style="color:var(--red)">${icon("x")} Vender (tirar do time)</button>
    </div>`);
  const cap = $sheet.querySelector("#cap");
  if (cap) cap.onclick = () => { state.draft.captain_id = p.id; state.draft.dirty = true; saveDraft(); closeSheet(); viewTeam(); };
  $sheet.querySelector("#swap").onclick = () => { state.pickSlot = slot; closeSheet(); location.hash = "#/mercado"; };
  $sheet.querySelector("#rm").onclick = () => { removePlayer(slot); closeSheet(); viewTeam(); };
}

async function saveLineup() {
  const d = state.draft;
  const missing = STARTERS.filter((s) => !d.slots[s]);
  if (missing.length) { toast("Falta escalar: " + missing.join(", "), true); return; }
  if (!d.captain_id || !STARTERS.some((s) => d.slots[s].id === d.captain_id)) {
    d.captain_id = STARTERS.map((s) => d.slots[s]).sort((a, b) => b.price - a.price)[0].id;
  }
  const slots = Object.fromEntries(Object.entries(d.slots).map(([k, p]) => [k, p.id]));
  try {
    const r = await api("/lineup", { method: "PUT", body: { slots, captain_id: d.captain_id } });
    state.draft = { round: r.round, slots: r.slots, captain_id: r.captain_id, dirty: false };
    state.lineupInfo = r;
    localStorage.removeItem(draftKey());
    toast("Escalação salva!");
    viewTeam();
  } catch (e) { toast(e.message, true); }
}

async function viewMarket() {
  await ensureMe();
  if (!state.draft || state.draft.round !== state.me.round.number) await loadDraft();
  const m = state.market;
  if (state.pickSlot && STARTERS.includes(state.pickSlot)) m.position = state.pickSlot;
  const draw = (players) => {
    const cost = draftCost(), bal = state.me.user.balance;
    $app.innerHTML = `
      <div class="page">
        <div class="row between">
          ${state.pickSlot ? `<button class="icon-btn" id="back" aria-label="Voltar">${icon("back")}</button>` : ""}
          <div class="grow"><h1>Mercado</h1><div class="muted small">${state.pickSlot ? "Escolhendo: " + (POS_NAME[state.pickSlot] || "Reserva") : "Sobra " + money(bal - cost)}</div></div>
        </div>
        <div class="search">${icon("search")}<input class="input" id="q" placeholder="Buscar jogador" value="${esc(m.search)}"></div>
        <div class="chips">${["", ...STARTERS].map((p) => `<button class="chip ${m.position === p ? "on" : ""}" data-p="${p}">${p || "Todos"}</button>`).join("")}</div>
        <div class="chips">${[["price", "Mais caros"], ["avg", "Maior média"], ["last", "Última rodada"], ["variation", "Valorização"], ["name", "Nome"]]
          .map(([k, l]) => `<button class="chip ${m.sort === k ? "on" : ""}" data-s="${k}">${l}</button>`).join("")}</div>
        <div class="card list" style="padding:4px 12px">${players.length ? players.map((p) => {
          const slot = inDraft(p.id);
          const canAfford = slot || cost - (state.pickSlot && state.draft.slots[state.pickSlot] ? state.draft.slots[state.pickSlot].price : 0) + p.price <= bal + 1e-6;
          return `<div class="item">
            <button class="row grow" data-info="${p.id}" style="text-align:left">${teamBadge(p)}
              <div class="grow"><div class="row" style="gap:6px"><span class="status ${esc(p.status)}" title="${STATUS_NAME[p.status] || ""}"></span><b class="ellipsis">${esc(p.name)}</b></div>
              <div class="small muted"><span class="pos">${esc(p.position)}</span> média ${pts(p.avg_points)} · últ. ${pts(p.last_points)}</div></div>
              <div><div class="price">${money(p.price)}</div><div class="var ${p.last_variation > 0 ? "up" : p.last_variation < 0 ? "down" : "faint"}">${p.last_variation ? signed(p.last_variation) : "0,00"}</div></div>
            </button>
            <button class="add ${slot ? "sell" : ""}" data-id="${p.id}" ${!slot && !canAfford ? "disabled" : ""} aria-label="${slot ? "Vender" : "Comprar"}">${icon(slot ? "x" : "plus")}</button>
          </div>`;
        }).join("") : `<div class="empty">Nenhum jogador encontrado.</div>`}</div>
      </div>`;
    const back = $app.querySelector("#back");
    if (back) back.onclick = () => { state.pickSlot = null; location.hash = "#/time"; };
    const q = $app.querySelector("#q");
    q.oninput = () => { m.search = q.value; clearTimeout(q.t); q.t = setTimeout(load, 250); };
    $app.querySelectorAll("[data-p]").forEach((b) => (b.onclick = () => { m.position = b.dataset.p; load(); }));
    $app.querySelectorAll("[data-s]").forEach((b) => (b.onclick = () => { m.sort = b.dataset.s; load(); }));
    $app.querySelectorAll("[data-info]").forEach((b) => (b.onclick = () => playerSheet(players.find((p) => p.id === +b.dataset.info))));
    $app.querySelectorAll("[data-id]").forEach((b) => (b.onclick = () => {
      const p = players.find((x) => x.id === +b.dataset.id);
      const slot = inDraft(p.id);
      if (slot) { removePlayer(slot); toast(`${p.name} saiu do time.`); draw(players); return; }
      const placed = placePlayer(p, state.pickSlot);
      if (!placed) return;
      toast(`${p.name} contratado!`);
      if (state.pickSlot) { state.pickSlot = null; location.hash = "#/time"; } else draw(players);
    }));
  };
  const load = async () => {
    const qs = new URLSearchParams({ sort: m.sort });
    if (m.position) qs.set("position", m.position);
    if (m.search) qs.set("search", m.search);
    const data = await api("/market?" + qs);
    const focus = document.activeElement && document.activeElement.id === "q";
    draw(data.players);
    if (focus) { const q = $app.querySelector("#q"); q.focus(); q.setSelectionRange(q.value.length, q.value.length); }
  };
  await load();
}

async function playerSheet(p) {
  openSheet(`<div class="row">${teamBadge(p, 48)}<div class="grow"><h2>${esc(p.name)}</h2>
    <div class="muted small">${esc(p.team_name)} · ${POS_NAME[p.position]} · OVR ${p.overall}</div>
    <div class="small"><span class="status ${esc(p.status)}"></span> ${STATUS_NAME[p.status] || ""}</div></div>
    <div class="price">${money(p.price)}</div></div><div id="hist" class="skeleton" style="margin-top:16px"></div>`);
  try {
    const h = (await api(`/players/${p.id}/history`)).reverse();
    const box = $sheet.querySelector("#hist");
    if (!box) return;
    if (!h.length) { box.outerHTML = `<div class="empty">Ainda sem jogos nesta temporada.</div>`; return; }
    const max = Math.max(10, ...h.map((x) => x.points));
    const step = h.length > 1 ? 300 / (h.length - 1) : 0;
        const lastScout = h[h.length - 1].scout || {};
    box.outerHTML = `
      <h3 style="margin:16px 0 4px">Pontos por rodada</h3>
      <svg class="spark" viewBox="0 0 300 70">${h.map((x, i) => {
        const bw = Math.min(36, 300 / h.length - 6), hh = Math.max(3, (x.points / max) * 62);
        const xx = h.length > 1 ? i * step - (i === h.length - 1 ? bw : i ? bw / 2 : 0) : 150 - bw / 2;
        return `<rect x="${xx}" y="${68 - hh}" width="${bw}" height="${hh}" rx="4" stroke="none" fill="var(--orange)" opacity="${0.45 + 0.55 * (i + 1) / h.length}"><title>Rodada ${x.round}: ${pts(x.points)}</title></rect>`;
      }).join("")}</svg>
      <h3 style="margin:12px 0 8px">Último jogo</h3>
      <div class="stats" style="grid-template-columns:repeat(4,1fr);margin:0">${[["pts", "PTS"], ["reb", "REB"], ["ast", "AST"], ["stl", "ROU"], ["blk", "TOC"], ["tov", "ERR"], ["fg3m", "3PT"], ["min", "MIN"]]
        .map(([k, l]) => `<div class="stat"><div class="num" style="font-size:18px">${lastScout[k] ?? 0}</div><div class="label">${l}</div></div>`).join("")}</div>`;
  } catch (e) { toast(e.message, true); }
}

async function viewLastRound() {
  const r = await api("/rounds/last");
  if (!r) { $app.innerHTML = `<div class="page"><h1>Rodada</h1><div class="card empty">Nenhuma rodada encerrada ainda.</div></div>`; return; }
  const all = [...STARTERS, ...BENCH].map((s) => [s, r.slots[s]]).filter(([, p]) => p);
  $app.innerHTML = `
    <div class="page">
      <div class="row"><a class="icon-btn" href="#/inicio" aria-label="Voltar">${icon("back")}</a><div><h1>${esc(r.label)}</h1><div class="muted small">Encerrada</div></div></div>
      <div class="card hero"><div class="muted small">Sua pontuação</div><div class="num" style="font-size:34px;font-weight:700">${r.points != null ? pts(r.points) : "–"}</div></div>
      <div class="card list" style="padding:4px 12px">${all.length ? all.map(([s, p]) => `
        <div class="item" style="${p.counted ? "" : "opacity:.45"}">${teamBadge(p)}
          <div class="grow"><b class="ellipsis">${esc(p.name)}</b> ${r.captain_id === p.id ? `<span style="color:var(--gold)">${icon("crown")}</span>` : ""}
          <div class="small muted"><span class="pos">${s}</span> ${p.counted ? "" : "não contou"}</div></div>
          <div class="price">${pts(p.slot_points)}</div></div>`).join("") : `<div class="empty">Você não escalou nesta rodada.</div>`}</div>
      <h2>Melhores da rodada</h2>${rankingList(r.ranking, "round_points")}
    </div>`;
}

function rankingList(rows, field = "total_points") {
  const myId = state.me && state.me.user.id;
  if (!rows.length) return `<div class="card empty">Ninguém por aqui ainda.</div>`;
  return `<div class="card list" style="padding:4px 8px">${rows.map((r) => `
    <div class="item ${r.user_id === myId ? "me" : ""}"><span class="rank ${r.position <= 3 ? "top" + r.position : ""}">${r.position}</span>
      <div class="grow"><b class="ellipsis">${esc(r.team_name)}</b><div class="small muted">@${esc(r.username)} · ${money(r.balance)}</div></div>
      <div class="price">${pts(r[field] ?? 0)}</div></div>`).join("")}</div>`;
}

async function viewRanking() {
  await ensureMe();
  const rows = await api("/ranking");
  $app.innerHTML = `<div class="page"><h1>Ranking geral</h1>${rankingList(rows)}</div>`;
}

async function viewLeagues() {
  await ensureMe();
  const leagues = await api("/leagues");
  $app.innerHTML = `
    <div class="page">
      <h1>Ligas</h1>
      <div class="row"><button class="btn grow" id="new">${icon("plus")} Criar liga</button><button class="btn ghost grow" id="join">Entrar com código</button></div>
      ${leagues.length ? `<div class="card list" style="padding:4px 12px">${leagues.map((l) => `
        <a class="item" href="#/liga/${l.id}"><span class="badge" style="background:var(--blue)">${esc(initials(l.name))}</span>
          <div class="grow"><b class="ellipsis">${esc(l.name)}</b><div class="small muted">${l.members} participante${l.members > 1 ? "s" : ""} · código ${esc(l.code)}</div></div>
          <div class="price">${l.my_position}º</div></a>`).join("")}</div>`
        : `<div class="card empty">Crie uma liga e mande o código para os amigos.</div>`}
    </div>`;
  $app.querySelector("#new").onclick = () => {
    openSheet(`<h2>Nova liga</h2><form id="f" class="page" style="gap:12px;margin-top:12px">
      <input class="input" id="n" placeholder="Nome da liga" required minlength="3" maxlength="40"><button class="btn block">Criar</button></form>`);
    $sheet.querySelector("#f").onsubmit = async (e) => {
      e.preventDefault();
      try { const l = await api("/leagues", { method: "POST", body: { name: $sheet.querySelector("#n").value.trim() } }); closeSheet(); location.hash = "#/liga/" + l.id; }
      catch (err) { toast(err.message, true); }
    };
  };
  $app.querySelector("#join").onclick = () => {
    openSheet(`<h2>Entrar numa liga</h2><form id="f" class="page" style="gap:12px;margin-top:12px">
      <input class="input" id="c" placeholder="Código (ex.: K7Q2ZP)" required minlength="4" maxlength="8" autocapitalize="characters" style="text-transform:uppercase;letter-spacing:.2em">
      <button class="btn block">Entrar</button></form>`);
    $sheet.querySelector("#f").onsubmit = async (e) => {
      e.preventDefault();
      try { const l = await api("/leagues/join", { method: "POST", body: { code: $sheet.querySelector("#c").value.trim() } }); closeSheet(); toast("Você entrou em " + l.name); location.hash = "#/liga/" + l.id; }
      catch (err) { toast(err.message, true); }
    };
  };
}

async function viewLeague(id) {
  await ensureMe();
  const l = await api("/leagues/" + Number(id));
  let tab = "total";
  const draw = () => {
    $app.innerHTML = `
      <div class="page">
        <div class="row"><a class="icon-btn" href="#/ligas" aria-label="Voltar">${icon("back")}</a><h1 class="grow ellipsis">${esc(l.name)}</h1>
          <button class="icon-btn" id="share" aria-label="Convidar">${icon("share")}</button></div>
        <div class="card row between"><div><div class="muted small">Código de convite</div><div class="code">${esc(l.code)}</div></div>
          <button class="btn small ghost" id="copy">Convidar</button></div>
        <div class="seg"><button data-t="total" class="${tab === "total" ? "on" : ""}">Campeonato</button><button data-t="round" class="${tab === "round" ? "on" : ""}">Última rodada</button></div>
        ${tab === "total" ? rankingList(l.ranking) : rankingList(l.round_ranking, "round_points")}
        <button class="btn ghost block small" id="leave" style="color:var(--red)">Sair da liga</button>
      </div>`;
    $app.querySelectorAll("[data-t]").forEach((b) => (b.onclick = () => { tab = b.dataset.t; draw(); }));
    const invite = async () => {
      const text = `Entra na minha liga "${l.name}" no Fantasy Basquete! Código: ${l.code}`;
      const url = location.origin + "/app/";
      try {
        if (navigator.share) await navigator.share({ title: "Fantasy Basquete", text, url });
        else { await navigator.clipboard.writeText(text + " " + url); toast("Convite copiado!"); }
      } catch { /* cancelado */ }
    };
    $app.querySelector("#share").onclick = invite;
    $app.querySelector("#copy").onclick = invite;
    $app.querySelector("#leave").onclick = async () => {
      openSheet(`<h2>Sair de ${esc(l.name)}?</h2><p class="muted">Você pode voltar depois com o código.</p>
        <div class="row"><button class="btn ghost grow" data-close>Cancelar</button><button class="btn grow" id="ok" style="background:var(--red)">Sair</button></div>`);
      $sheet.querySelector("#ok").onclick = async () => { await api(`/leagues/${l.id}/membership`, { method: "DELETE" }); closeSheet(); location.hash = "#/ligas"; };
    };
  };
  draw();
}

async function viewRules() {
  const r = await api("/rules");
  const names = { pts: "Ponto", reb: "Rebote", ast: "Assistência", stl: "Roubo de bola", blk: "Toco", tov: "Erro (turnover)", fg3m: "Bônus por bola de 3", dd: "Duplo-duplo", td: "Triplo-duplo" };
  $app.innerHTML = `
    <div class="page">
      <div class="row"><a class="icon-btn" href="#/inicio" aria-label="Voltar">${icon("back")}</a><h1>Como funciona</h1></div>
      <div class="card"><h2>Escalação</h2><p class="muted">5 titulares (um de cada posição) e até 3 reservas. Se um titular não entrar em quadra, o primeiro reserva que jogou (de preferência da mesma posição) entra no lugar. O capitão pontua ×${String(r.captain_multiplier).replace(".", ",")}.</p></div>
      <div class="card"><h2>Cartoletas</h2><p class="muted">Você começa com ${money(r.start_balance)}. O time precisa caber no seu patrimônio. A cada rodada os preços sobem para quem pontua acima do esperado e caem para quem fica abaixo, e seu patrimônio acompanha a valorização dos seus jogadores.</p></div>
      <div class="card list" style="padding:4px 16px"><h2 style="padding:12px 0 4px">Pontuação</h2>${Object.entries(r.scoring).map(([k, v]) => `
        <div class="item"><span class="grow">${names[k] || k}</span><b class="${v < 0 ? "down" : "up"}">${v > 0 ? "+" : ""}${String(v).replace(".", ",")}</b></div>`).join("")}</div>
    </div>`;
}

// ---------- início ----------
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
render();

// ---------- conta, senha e notificações ----------
function forgotSheet() {
  openSheet(`<h2>Recuperar senha</h2>
    <form id="f" class="page" style="gap:12px;padding:0">
      <div class="field"><label for="i">Usuário ou e-mail</label><input class="input" id="i" autocapitalize="none" required minlength="3"></div>
      <button class="btn block" type="submit">Enviar link</button>
      <div class="small muted">O link chega no e-mail cadastrado e vale por 1 hora.</div>
    </form>`);
  $sheet.querySelector("#f").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const r = await api("/password/forgot", { method: "POST", body: { identifier: $sheet.querySelector("#i").value.trim() } });
      closeSheet(); toast(r.message);
    } catch (err) { toast(err.message, true); }
  };
}

function viewReset(token) {
  $tabbar.hidden = true;
  $app.innerHTML = `
    <div class="page auth">
      <h1>Nova senha</h1>
      <form id="f" class="page" style="gap:12px;padding:0">
        <div class="field"><label for="p">Nova senha</label><input class="input" id="p" type="password" autocomplete="new-password" required minlength="6"></div>
        <button class="btn block" type="submit">Salvar e entrar</button>
      </form>
    </div>`;
  $app.querySelector("#f").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const r = await api("/password/reset", { method: "POST", body: { token, password: $app.querySelector("#p").value } });
      state.token = r.token; localStorage.setItem("fb_token", r.token);
      toast("Senha alterada."); location.hash = "#/inicio";
    } catch (err) { toast(err.message, true); }
  };
}

const pushSupported = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

async function pushSubscription() {
  if (!pushSupported()) return null;
  const reg = await navigator.serviceWorker.ready;
  return reg.pushManager.getSubscription();
}

function urlB64ToBytes(b64) {
  const s = atob((b64 + "=".repeat((4 - (b64.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(s, (c) => c.charCodeAt(0));
}

async function enablePush() {
  const key = await api("/push/key");
  if (!key.enabled) throw new Error("O servidor ainda não tem notificações configuradas.");
  if ((await Notification.requestPermission()) !== "granted") throw new Error("Permissão de notificação negada.");
  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlB64ToBytes(key.public_key) });
  await api("/push/subscribe", { method: "POST", body: sub.toJSON() });
}

async function disablePush() {
  const sub = await pushSubscription();
  if (!sub) return;
  await api("/push/subscribe?endpoint=" + encodeURIComponent(sub.endpoint), { method: "DELETE" });
  await sub.unsubscribe();
}

async function viewAccount() {
  const me = await ensureMe();
  const sub = await pushSubscription().catch(() => null);
  $app.innerHTML = `
    <div class="page">
      <div class="row"><a class="icon-btn" href="#/inicio" aria-label="Voltar">${icon("back")}</a><h1>Minha conta</h1></div>
      <form id="acc" class="card page" style="gap:12px">
        <div class="muted small">Usuário: <b>${esc(me.user.username)}</b></div>
        <div class="field"><label for="t">Nome do time</label><input class="input" id="t" maxlength="40" value="${esc(me.user.team_name)}"></div>
        <div class="field"><label for="e">E-mail</label><input class="input" id="e" type="email" maxlength="120" value="${esc(me.user.email || "")}" placeholder="para recuperar a senha"></div>
        <button class="btn block" type="submit">Salvar</button>
      </form>
      <div class="card row between">
        <div><h2>Notificações</h2><div class="small muted">Aviso quando a rodada fechar.</div></div>
        <button class="btn small ${sub ? "ghost" : ""}" id="push" ${pushSupported() ? "" : "disabled"}>${!pushSupported() ? "Indisponível" : sub ? "Desativar" : "Ativar"}</button>
      </div>
      <form id="pw" class="card page" style="gap:12px">
        <h2>Trocar senha</h2>
        <div class="field"><label for="c">Senha atual</label><input class="input" id="c" type="password" autocomplete="current-password" required></div>
        <div class="field"><label for="n">Nova senha</label><input class="input" id="n" type="password" autocomplete="new-password" required minlength="6"></div>
        <button class="btn block ghost" type="submit">Trocar senha</button>
      </form>
      <button class="btn block ghost" id="out">${icon("logout")} Sair</button>
    </div>`;
  $app.querySelector("#acc").onsubmit = async (e) => {
    e.preventDefault();
    try {
      await api("/me", { method: "PATCH", body: { team_name: $app.querySelector("#t").value.trim(), email: $app.querySelector("#e").value.trim() } });
      toast("Dados salvos.");
    } catch (err) { toast(err.message, true); }
  };
  $app.querySelector("#pw").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const r = await api("/me/password", { method: "POST", body: { current: $app.querySelector("#c").value, new: $app.querySelector("#n").value } });
      state.token = r.token; localStorage.setItem("fb_token", r.token);
      e.target.reset(); toast("Senha alterada.");
    } catch (err) { toast(err.message, true); }
  };
  $app.querySelector("#push").onclick = async () => {
    try { if (sub) { await disablePush(); toast("Notificações desativadas."); } else { await enablePush(); toast("Notificações ativadas."); } viewAccount(); }
    catch (err) { toast(err.message, true); }
  };
  $app.querySelector("#out").onclick = () => logout();
}
