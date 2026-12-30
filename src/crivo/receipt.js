"use strict";

function decimal(n, digits = 4) {
  return n.toLocaleString("pt-BR", {
    maximumFractionDigits: digits,
    minimumFractionDigits: 2,
  });
}

// os deslocamentos pertencem ao texto original, antes de remover acentos
function reviewTokens(text) {
  const tokens = [];
  for (const match of text.matchAll(/[\p{L}\p{N}\p{M}_]+/gu)) {
    const normalized = match[0].toLowerCase().normalize("NFKD").replace(/\p{M}/gu, "");
    if (Array.from(normalized).length < 2) continue;
    tokens.push({ word: normalized, start: match.index, end: match.index + match[0].length });
  }
  return tokens;
}

function findTerm(tokens, name) {
  const words = name.split(" ");
  const ranges = [];
  for (let i = 0; i <= tokens.length - words.length; i++) {
    if (!words.every((word, j) => tokens[i + j].word === word)) continue;
    const last = ranges.at(-1);
    const start = tokens[i].start;
    const end = tokens[i + words.length - 1].end;
    if (last && start < last.end) last.end = end;
    else ranges.push({ start, end, firstEnd: end });
  }
  return ranges;
}

const termPrompt = document.getElementById("term-hint").textContent;

function markTerm(text, ranges, trigger, term) {
  const copy = get("review-copy");
  const pressed = trigger.getAttribute("aria-pressed") === "true";
  for (const button of get("terms").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(!pressed && button === trigger));
  }
  copy.textContent = text;
  if (pressed) {
    get("term-hint").textContent = termPrompt;
    get("announcement").textContent = "Destaque removido.";
    return;
  }
  const parts = document.createDocumentFragment();
  let cursor = 0;
  for (const { start, end } of ranges) {
    const mark = document.createElement("mark");
    mark.textContent = text.slice(start, end);
    parts.append(text.slice(cursor, start), mark);
    cursor = end;
  }
  parts.append(text.slice(cursor));
  copy.replaceChildren(parts);
  if (copy.classList.contains("short")) get("expand-copy").click();
  const first = copy.querySelector("mark");
  first.scrollIntoView({ block: "nearest" });
  const info = "O modelo leu “" + term + "”.";
  get("term-hint").textContent = info;
  get("announcement").textContent = "Trecho destacado. " + info;
}

function termsTable(terms, text) {
  const tokens = reviewTokens(text);
  get("term-hint").textContent = termPrompt;
  get("term-hint").hidden = true;
  const rows = get("terms");
  rows.replaceChildren();
  const largest = Math.max(...terms.map((term) => Math.abs(term.peso)), 0.0001);
  for (const term of terms) {
    const row = rows.insertRow();
    const name = document.createElement("th");
    name.scope = "row";
    const ranges = findTerm(tokens, term.termo);
    if (ranges.length) {
      const button = document.createElement("button");
      button.type = "button";
      const { start, firstEnd } = ranges[0];
      // palavras de uma letra podem separar dois termos por muitos caracteres
      button.textContent =
        firstEnd - start <= 48 ? text.slice(start, firstEnd).replace(/\s+/gu, " ") : term.termo;
      button.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-controls", "review-copy");
      button.setAttribute("aria-description", "Destacar no comentário. Termo do modelo “" + term.termo + "”.");
      button.addEventListener("click", () => markTerm(text, ranges, button, term.termo));
      name.append(button);
      get("term-hint").hidden = false;
    } else {
      name.textContent = term.termo;
    }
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
    if (data.score < 0.55)
      return "O modelo ficou dividido entre elogio e crítica. A loja precisa ler o comentário para decidir.";
    return "O resultado ficou abaixo do mínimo para decidir. A loja precisa ler o comentário antes de classificá-lo.";
  }
  const strongest = data.termos[0];
  if (!strongest?.peso) return "O score atingiu o mínimo para a classificação automática.";
  const phrase = get("terms").querySelector("th").textContent;
  if (strongest.direcao !== data.decisao)
    return "“" + phrase + "” favoreceu a leitura " + strongest.direcao +
      ", mas o conjunto do comentário pesou mais para a " + data.decisao + ".";
  return "“" + phrase + "” foi o trecho que mais pesou nessa classificação.";
}

function scoreLabel(data) {
  if (data.score === null || data.limiar > 1) return "";
  const rounded = decimal(data.score);
  const threshold = decimal(data.limiar);
  return data.motivo === "score_baixo" && rounded === threshold ? "< " + threshold : rounded;
}

function compareReviews(previous, current) {
  const comparison = get("comparison");
  const sameText = previous?.text === current.text;
  comparison.hidden = !previous || (sameText && previous.rating === current.rating);
  comparison.open = sameText && !comparison.hidden;
  if (comparison.hidden) {
    for (const id of ["before-text", "after-text", "before-rating", "after-rating"])
      get(id).textContent = "";
    return;
  }
  get("same-comment").hidden = !sameText;
  const names = { positiva: "Positiva", negativa: "Negativa", revisar: "Revisão" };
  for (const [key, version] of [["before", previous], ["after", current]]) {
    const { data, text, rating } = version;
    const decision = get(key + "-decision");
    decision.dataset.decision = data.decisao;
    const score = scoreLabel(data);
    decision.textContent = names[data.decisao] + (score ? " · Score " + score : " · Sem score");
    const note = rating ? rating + (rating === 1 ? " estrela" : " estrelas") : "Sem nota";
    get(key + "-rating").textContent = sameText ? note : "";
    get(key + "-text").textContent = sameText ? "" : text;
  }
}

function renderStars(element, rating) {
  element.classList.toggle("plain", !rating);
  element.textContent = rating
    ? "★".repeat(rating) + "☆".repeat(5 - rating)
    : "Sem nota";
  element.setAttribute("aria-label", rating ? rating + " de 5 estrelas" : "Sem nota");
}

function renderReceipt(data, { text, rating, order, note, previous }) {
  const names = {
    positiva: "Avaliação positiva",
    negativa: "Avaliação negativa",
    revisar: "Revisão recomendada",
  };
  result.dataset.decision = data.decisao;
  termsTable(data.termos, text);
  compareReviews(previous, { data, text, rating });
  get("decision").textContent = names[data.decisao];
  get("reason").textContent = describe(data);
  get("case-note").hidden = !note;
  get("case-note").textContent = note || "";
  get("order-copy").textContent = order;
  renderStars(get("stars-copy"), rating);
  const copy = get("review-copy");
  copy.textContent = text;
  const expand = get("expand-copy");
  expand.hidden = text.length <= 160 && text.split("\n").length < 4;
  expand.setAttribute("aria-expanded", "false");
  expand.textContent = "Ver comentário completo";
  copy.classList.toggle("short", !expand.hidden);

  // a comparação vem depois da classificação e não altera a decisão
  const mismatch =
    (rating >= 4 && data.decisao === "negativa") ||
    (rating > 0 && rating <= 2 && data.decisao === "positiva");
  get("conflict").hidden = !mismatch;
  get("conflict").textContent = mismatch
    ? "A nota de " +
      rating +
      (rating === 1 ? " estrela" : " estrelas") +
      " diverge da classificação do texto."
    : "";
  get("evidence").hidden = !data.termos.length;
  const score = scoreLabel(data);
  get("meter").hidden = !score;
  get("score").textContent = score;
  get("threshold").textContent = score ? decimal(data.limiar) : "";
  if (!get("meter").hidden) {
    get("meter").style.setProperty("--cut", (data.limiar - 0.5) * 200 + "%");
    get("meter").style.setProperty("--position", (data.score - 0.5) * 200 + "%");
  }
}
