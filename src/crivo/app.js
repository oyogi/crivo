"use strict";

const get = (id) => document.getElementById(id);
const portable = Boolean(get("offline-model"));
const form = get("form");
const field = get("text");
const submit = get("submit");
const clear = get("clear");
const result = get("result");
const error = get("error");
const presets = [...document.querySelectorAll(".presets button")];
const sample = (id) => get(id).querySelector("blockquote").textContent;
const limit = 10000;
let request = null;
let initialized = false;

function decimal(n, digits = 4) {
  return n.toLocaleString("pt-BR", {
    maximumFractionDigits: digits,
    minimumFractionDigits: 2,
  });
}

function updateButtons() {
  clear.disabled = !field.value;
  submit.disabled = !field.value.trim() || !field.validity.valid;
  submit.setAttribute("aria-disabled", String(submit.disabled || Boolean(request)));
  form.setAttribute("aria-busy", String(Boolean(request)));
  get("verb").textContent = request ? "Analisando…" : "Analisar";
}

function edit() {
  request?.abort();
  request = null;
  result.hidden = true;
  get("analysis").open = false;
  get("announcement").textContent = "";
  const n = Array.from(field.value).length;
  get("count").textContent = n.toLocaleString("pt-BR") + " / 10.000";
  const message = n > limit ? "Reduza a avaliação para até 10.000 caracteres." : "";
  field.setCustomValidity(message);
  field.setAttribute("aria-invalid", String(Boolean(message)));
  error.hidden = !message;
  error.textContent = message;
  get("hint").hidden = Boolean(message);
  for (const button of presets) {
    button.setAttribute("aria-pressed", String(field.value === sample(button.dataset.use)));
  }
  updateButtons();
}

function termsTable(terms) {
  const rows = get("terms");
  rows.replaceChildren();
  const largest = Math.max(...terms.map((term) => Math.abs(term.peso)), 0.0001);
  for (const term of terms) {
    const row = rows.insertRow();
    const name = document.createElement("th");
    name.scope = "row";
    name.textContent = term.termo;
    row.append(name);
    row.className = term.direcao;
    const chart = row.insertCell();
    chart.setAttribute("aria-hidden", "true");
    const bar = document.createElement("i");
    bar.style.width = (50 * Math.abs(term.peso)) / largest + "%";
    chart.append(bar);
    const sign = term.peso > 0 ? "+" : term.peso < 0 ? "−" : "";
    const value = row.insertCell();
    value.textContent = sign + decimal(Math.abs(term.peso));
    const direction = document.createElement("span");
    direction.className = "sr";
    direction.textContent = ", favorece a classe " + term.direcao;
    value.append(direction);
  }
}

function describe(data) {
  if (data.motivo === "sem_vocabulario") {
    return "O modelo não reconheceu nenhum termo. Uma pessoa precisa interpretar esta avaliação.";
  }
  if (data.limiar > 1) {
    return "Nenhum limiar atingiu a meta na validação. Todas as avaliações precisam de revisão.";
  }
  if (data.decisao === "revisar") {
    const pro = data.termos.find((t) => t.peso > 0);
    const con = data.termos.filter((t) => t.peso < 0).slice(0, 2);
    if (pro && con.length) {
      const words = con.map((t) => "“" + t.termo + "”").join(" e ");
      return (
        "“" +
        pro.termo +
        "” pesa a favor. " +
        words +
        (con.length === 1 ? " pesa" : " pesam") +
        " contra. O score ficou abaixo do limiar."
      );
    }
    return "O score ficou abaixo do mínimo para uma decisão automática.";
  }
  return (
    "O score atingiu o limiar para classificação automática. O termo de maior peso foi “" +
    data.termos[0].termo +
    "”."
  );
}

function showResult(data, move) {
  const names = {
    positiva: "Avaliação positiva",
    negativa: "Avaliação negativa",
    revisar: "Revisão recomendada",
  };
  const title = get("decision");
  result.dataset.decision = data.decisao;
  title.textContent = names[data.decisao];
  get("reason").textContent = describe(data);
  const example = presets.find((button) => field.value === sample(button.dataset.use));
  const note = example && get(example.dataset.use).querySelector("[data-note]");
  get("case-note").hidden = !note;
  get("case-note").textContent = note?.textContent || "";
  get("evidence").hidden = !data.termos.length;
  get("meter").hidden = data.score === null || data.limiar > 1;
  if (!get("meter").hidden) {
    const threshold = decimal(data.limiar);
    const rounded = decimal(data.score);
    get("score").textContent =
      data.motivo === "score_baixo" && rounded === threshold ? "< " + threshold : rounded;
    get("threshold").textContent = threshold;
    get("meter").style.setProperty("--cut", (data.limiar - 0.5) * 200 + "%");
    get("meter").style.setProperty("--position", (data.score - 0.5) * 200 + "%");
  } else {
    get("score").textContent = get("threshold").textContent = "";
  }
  termsTable(data.termos);
  result.hidden = false;
  get("hint").hidden = true;
  if (result.closest("[hidden]")) return;
  if (move && title.getBoundingClientRect().bottom > window.innerHeight - 50) {
    title.focus({ preventScroll: true });
    result.scrollIntoView({ block: "start" });
  }
  get("announcement").textContent = [
    title.textContent + ".",
    get("reason").textContent,
    get("case-note").textContent,
  ].join(" ");
}

async function predict(text, signal) {
  if (portable) return predictOffline(text);
  const response = await fetch("/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
    signal,
  });
  const data = await response.json();
  if (response.status === 413)
    throw new Error(
      "O texto ultrapassou o limite de 32 KiB. Reduza a avaliação e tente de novo.",
    );
  if (!response.ok) throw new Error(data.erro || "Não foi possível analisar o texto.");
  return data;
}

async function analyze(move = true) {
  if (submit.disabled || request) return;
  const current = new AbortController();
  request = current;
  error.hidden = result.hidden = get("hint").hidden = true;
  updateButtons();
  try {
    const data = await predict(field.value, current.signal);
    if (request === current) showResult(data, move);
  } catch (problem) {
    if (request !== current) return;
    error.textContent =
      problem instanceof TypeError || problem instanceof SyntaxError
        ? "Não foi possível falar com o Crivo. Confira o servidor local e tente novamente."
        : problem.message;
    error.hidden = false;
  } finally {
    if (request === current) {
      request = null;
      updateButtons();
    }
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  analyze();
});
field.addEventListener("input", edit);
clear.addEventListener("click", () => {
  field.value = "";
  edit();
  field.focus();
});
if (/Mac/.test(navigator.platform)) get("shortcut").textContent = "⌘ ↵";
form.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
    event.preventDefault();
    if (!submit.disabled) form.requestSubmit();
  } else if (event.key === "Escape" && request) {
    edit();
    get("announcement").textContent = "Análise cancelada.";
  }
});

function useExample(id, move = true) {
  initialized = true;
  field.value = sample(id);
  edit();
  analyze(move);
}

for (const filter of document.querySelectorAll("[data-filter]")) {
  filter.addEventListener("click", () => {
    const value = filter.dataset.filter;
    for (const button of document.querySelectorAll("[data-filter]")) {
      button.setAttribute("aria-pressed", String(button === filter));
    }
    for (const item of document.querySelectorAll("[data-rating]")) {
      item.hidden = value !== "all" && item.dataset.rating !== value;
    }
  });
}

function navigate(path, focus = true) {
  for (const view of document.querySelectorAll("[data-view]")) {
    view.hidden = view.dataset.view !== path;
  }
  for (const link of document.querySelectorAll("nav a")) {
    if (link.dataset.page === path) {
      link.setAttribute("aria-current", "page");
      document.title = link.textContent + " · Crivo";
    } else {
      link.removeAttribute("aria-current");
    }
  }
  if (path === "/" && !initialized) useExample("mista", false);
  if (focus) {
    get("main").focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
}

function currentPage() {
  if (!portable) return location.pathname;
  const path = location.hash.slice(1);
  return [...document.querySelectorAll("[data-view]")].some((el) => el.dataset.view === path)
    ? path
    : "/";
}

function goTo(path) {
  if (currentPage() !== path) history.pushState(null, "", portable ? "#" + path : path);
  navigate(path);
}

if (portable) {
  document.querySelector(".skip").addEventListener("click", (event) => {
    event.preventDefault();
    get("main").focus();
  });
}
for (const link of document.querySelectorAll("[data-page]")) {
  const path = link.getAttribute("href");
  link.dataset.page = path;
  if (portable) link.href = "#" + path;
  link.addEventListener("click", (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    goTo(path);
  });
}
for (const button of document.querySelectorAll("[data-use]")) {
  button.addEventListener("click", () => {
    if (button.closest("#samples")) {
      initialized = true;
      goTo("/");
    }
    useExample(button.dataset.use);
  });
}
window.addEventListener("popstate", () => navigate(currentPage()));
navigate(currentPage(), false);
