"use strict";

const get = (id) => document.getElementById(id);
const portable = Boolean(get("offline-model"));
const homeTitle = document.title;
const form = get("form");
const field = get("text");
const submit = get("submit");
const submitLabel = get("verb").textContent;
const clear = get("clear");
const result = get("result");
const error = get("error");
const items = [...document.querySelectorAll("[data-item]")];
const stars = [...document.querySelectorAll(".stars input")];
const reactions = get("reactions");
const drafts = new Map();
const limit = Number(form.dataset.limit);
const maxBytes = Number(form.dataset.maxBytes);
const byteError = `Seu comentário passou de ${maxBytes / 1024} KiB. Reduza o texto ou a quantidade de emojis.`;
const encoder = new TextEncoder();
const shop = document.querySelector(".checkout");
let lastProduct = items[0].dataset.item;
let request = null;
let draft;

function fromSource(id) {
  const article = get(id);
  return {
    text: article.querySelector("blockquote").textContent,
    rating: Number(article.dataset.rating) || 0,
  };
}

function rating() {
  return Number(form.elements.rating.value);
}

function paintStars(n) {
  const labels = ["Sem nota", "Péssima", "Ruim", "Regular", "Boa", "Excelente"];
  get("rating-name").textContent = labels[n];
  stars.forEach((star, index) => star.parentElement.classList.toggle("filled", index < n));
}

function updateButtons() {
  const sample = fromSource(draft.id);
  clear.textContent =
    field.value === sample.text && rating() === sample.rating
      ? "Limpar exemplo"
      : field.value
        ? "Limpar texto"
        : draft.removedText
          ? "Desfazer"
          : "Usar exemplo";
  get("unrate").hidden = !rating();
  submit.disabled = !field.value.trim() || !field.validity.valid;
  submit.setAttribute("aria-disabled", String(submit.disabled || Boolean(request)));
  form.setAttribute("aria-busy", String(Boolean(request)));
  get("verb").textContent = request ? "Analisando…" : submitLabel;
}

function cancel() {
  if (!request) return;
  request.abort();
  request = null;
  updateButtons();
}

function edit() {
  cancel();
  get("announcement").textContent = "";
  if (field.value) draft.removedText = "";
  const count = Array.from(field.value).length;
  const max = limit.toLocaleString("pt-BR");
  get("count").textContent = count.toLocaleString("pt-BR") + " / " + max;
  let message = "";
  if (count > limit) message = `Reduza a avaliação para até ${max} caracteres.`;
  else if (encoder.encode(JSON.stringify({ text: field.value })).length > maxBytes)
    message = byteError;
  field.setCustomValidity(message);
  field.setAttribute("aria-invalid", String(Boolean(message)));
  error.hidden = !message;
  error.textContent = message;
  draft.text = field.value;
  draft.rating = rating();
  paintStars(rating());
  updateButtons();
}

function fill({ text, rating }) {
  field.value = text;
  stars.forEach((star) => {
    star.checked = Number(star.value) === rating;
  });
  edit();
}

function compose(restore = false) {
  if (draft.receipt && !restore) {
    draft.previous = { text: draft.text, rating: draft.rating, data: draft.receipt };
    draft.receipt = null;
  }
  result.hidden = true;
  form.hidden = false;
  get("analysis").open = false;
  closeReactions();
}

function choose(id, source = "product", restore = false) {
  const key = source === "product" ? id : source + ":" + id;
  if (!drafts.has(key) || (source !== "product" && !restore)) {
    drafts.set(key, { key, id, source, ...fromSource(id), removedText: "" });
  }
  draft = drafts.get(key);
  // só o identificador público vai para o histórico, nunca o comentário ou a nota
  if (!restore && currentPage() === "/") {
    if (source === "guide" && history.state?.key !== key) history.pushState({ key }, "");
    else history.replaceState({ key }, "");
  }
  const article = get(id);
  const product = items.find((button) => button.dataset.item === id);
  const name = article.querySelector("h2").textContent;
  if (source === "product") lastProduct = id;
  shop.dataset.product = product ? id : "pacote";
  get("lightbox").dataset.product = shop.dataset.product;
  get("heading").textContent = article.dataset.question || "O que achou da compra?";
  get("order-number").textContent = "Pedido n.º " + article.dataset.order;
  get("product-name").textContent = name;
  get("variant").textContent = article.dataset.variant;
  const photo = get("product-photo");
  photo.src = (product?.querySelector("img") || get("parcel")).src;
  photo.alt = product
    ? "Ilustração do produto · " + name
    : "Caixa de encomenda com fita e etiqueta";
  for (const button of items) {
    button.setAttribute("aria-pressed", String(button === product));
  }
  compose(restore);
  fill(draft);
  if (draft.receipt) showResult(draft.receipt);
}

function showResult(data) {
  const original = field.value === fromSource(draft.id).text;
  const note = get(draft.id).querySelector("[data-note]");
  renderReceipt(data, {
    text: field.value,
    rating: rating(),
    previous: draft.previous,
    order: get("order-number").textContent,
    note: original ? note?.textContent : "",
  });
  const trial = draft.source === "guide" && original && rating() === 5 && !draft.previous;
  get("try-one").hidden = !trial;
  draft.receipt = data;
  form.hidden = true;
  result.hidden = false;
  if (result.closest("[hidden]")) return;
  const decision = get("decision");
  const comparison = get("comparison");
  decision.focus({ preventScroll: true });
  const top = result.getBoundingClientRect().top;
  if (top < 0 || top > window.innerHeight / 3) result.scrollIntoView({ block: "start" });
  if (comparison.open) comparison.scrollIntoView({ block: "nearest" });
  // com texto ampliado, o começo do recibo pode ocupar a tela inteira
  const bounds = decision.getBoundingClientRect();
  if (bounds.top < 0 || bounds.bottom > window.innerHeight)
    decision.scrollIntoView({ block: "start" });
  const messages = [
    get("reason").textContent,
    get("conflict").textContent,
    get("case-note").textContent,
  ];
  if (trial) messages.push("Troque a nota para uma estrela e compare os resultados.");
  if (comparison.open) messages.push(get("same-comment").textContent);
  else if (!comparison.hidden) messages.push("Você pode comparar com a versão anterior.");
  get("announcement").textContent = messages.filter(Boolean).join(" ");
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
  if (response.status === 413) throw new Error(byteError);
  if (!response.ok) throw new Error(data.erro || "Não foi possível analisar o texto.");
  return data;
}

async function analyze() {
  if (submit.disabled || request) return;
  const current = new AbortController();
  request = current;
  error.hidden = true;
  closeReactions();
  updateButtons();
  try {
    const data = await predict(field.value, current.signal);
    if (request === current) showResult(data);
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
  if (field.value) {
    const initial = fromSource(draft.id);
    const untouched = field.value === initial.text && rating() === initial.rating;
    draft.removedText = untouched ? "" : field.value;
    fill({ text: "", rating: untouched ? 0 : rating() });
  } else if (draft.removedText) {
    fill({ text: draft.removedText, rating: rating() });
  } else {
    const sample = fromSource(draft.id);
    fill({ text: sample.text, rating: rating() || sample.rating });
  }
  field.focus();
});
form.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
    event.preventDefault();
    if (!submit.disabled) form.requestSubmit();
  } else if (event.key === "Escape" && !reactions.hidden) {
    closeReactions();
    get("smile").focus();
  } else if (event.key === "Escape" && request) {
    cancel();
    get("announcement").textContent = "Análise cancelada.";
  }
});
get("unrate").addEventListener("click", () => {
  const selected = stars.find((star) => star.checked);
  if (!selected) return;
  selected.checked = false;
  edit();
  selected.focus();
  get("announcement").textContent = "Nota retirada. O comentário foi mantido.";
});
for (const star of stars) {
  star.addEventListener("change", edit);
  star.parentElement.addEventListener("pointerenter", (event) => {
    if (event.pointerType === "mouse") paintStars(Number(star.value));
  });
}
document.querySelector(".stars").addEventListener("pointerleave", () => paintStars(rating()));

function closeReactions() {
  reactions.hidden = true;
  get("smile").setAttribute("aria-expanded", "false");
}

get("smile").addEventListener("click", () => {
  if (!reactions.hidden) return closeReactions();
  reactions.hidden = false;
  get("smile").setAttribute("aria-expanded", "true");
  reactions.querySelector("button").focus();
});
for (const emoji of reactions.querySelectorAll("button")) {
  emoji.addEventListener("click", () => {
    field.setRangeText(emoji.textContent, field.selectionStart, field.selectionEnd, "end");
    closeReactions();
    field.focus();
    edit();
  });
}
for (const event of ["pointerdown", "focusin"]) {
  document.addEventListener(event, (e) => {
    if (!e.target.closest(".tools")) closeReactions();
  });
}

for (const button of items) {
  button.addEventListener("click", () => choose(button.dataset.item));
}
get("edit").addEventListener("click", () => {
  compose();
  field.focus();
});
get("new-review").addEventListener("click", () => {
  compose();
  draft.previous = null;
  fill({ text: "", rating: 0 });
  field.focus();
});
get("expand-copy").addEventListener("click", (event) => {
  const short = get("review-copy").classList.toggle("short");
  event.currentTarget.setAttribute("aria-expanded", String(!short));
  event.currentTarget.textContent = short ? "Ver comentário completo" : "Mostrar menos";
});
get("help").addEventListener("click", () => get("about").showModal());
get("try-one").addEventListener("click", () => {
  compose();
  fill({ text: draft.text, rating: 1 });
  analyze();
});
get("zoom").addEventListener("click", () => {
  get("full-photo").src = get("product-photo").src;
  get("full-photo").alt = get("product-photo").alt;
  get("lightbox").showModal();
});
for (const dialog of document.querySelectorAll("dialog")) {
  dialog.addEventListener("click", (e) => {
    if (e.target !== dialog) return;
    const bounds = dialog.getBoundingClientRect();
    if (
      e.clientX < bounds.left ||
      e.clientX > bounds.right ||
      e.clientY < bounds.top ||
      e.clientY > bounds.bottom
    )
      dialog.close();
  });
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
      document.title = path === "/" ? homeTitle : link.textContent + " · Crivo";
    } else {
      link.removeAttribute("aria-current");
    }
  }
  if (path !== "/" && request) cancel();
  if (focus) {
    get("main").focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
}

function currentPage() {
  if (!portable) return location.pathname;
  const path = location.hash.slice(1);
  if ([...document.querySelectorAll("[data-view]")].some((el) => el.dataset.view === path))
    return path;
  // antigos favoritos abrem a avaliação sem deixar uma rota inválida no histórico
  if (path.startsWith("/")) history.replaceState(null, "", "#/");
  return "/";
}

function goTo(path) {
  if (currentPage() !== path) {
    const state = path === "/" ? { key: draft.key } : null;
    history.pushState(state, "", portable ? "#" + path : path);
  }
  navigate(path);
}

document.querySelector(".skip").addEventListener("click", (event) => {
  event.preventDefault();
  get("main").focus();
});
for (const link of document.querySelectorAll("[data-page]")) {
  const path = link.getAttribute("href");
  link.dataset.page = path;
  if (portable) link.href = "#" + path;
  link.addEventListener("click", (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (path === "/") {
      if (draft.source !== "product") choose(lastProduct);
      else compose();
    }
    goTo(path);
    if (link.id === "show-sources") {
      const sources = get("sources");
      sources.open = true;
      sources.querySelector("summary").focus();
    }
  });
}
for (const button of document.querySelectorAll("[data-use]")) {
  button.addEventListener("click", () => {
    const guide = button === get("try-stars");
    if (guide) get("about").close();
    choose(button.dataset.use, guide ? "guide" : "example");
    goTo("/");
    analyze();
  });
}
for (const article of document.querySelectorAll("#samples article")) {
  const score = article.querySelector(".review-stars");
  if (score) renderStars(score, Number(article.dataset.rating));
  const thumb =
    items.find((button) => button.dataset.item === article.id)?.querySelector("img") ||
    get("parcel");
  const image = thumb.cloneNode();
  image.removeAttribute("id");
  image.hidden = false;
  article.dataset.product = thumb === get("parcel") ? "pacote" : article.id;
  article.prepend(image);
}
choose(lastProduct);
window.addEventListener("popstate", ({ state }) => {
  const path = currentPage();
  navigate(path);
  const saved = drafts.get(state?.key);
  if (path === "/" && saved) choose(saved.id, saved.source, true);
  if (path === "/exemplos" && draft.source === "guide") get("help").focus();
  if (path === "/exemplos" && draft.source === "example")
    get(draft.id).querySelector("[data-use]").focus();
});
navigate(currentPage(), false);
