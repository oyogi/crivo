"use strict";

function setupResults(metrics) {
  const byId = (id) => document.getElementById(id);
  const { b2w, olist, threshold, target, validation, validation_rows: size } = metrics;
  const number = (n) => n.toLocaleString("pt-BR");
  const decimal = (n) => n.toFixed(2).replace(".", ",");
  const pct = (n) => decimal(n * 100) + "%";
  const reviews = b2w.rows - b2w.accepted;
  const captured = b2w.forced_errors - b2w.errors;
  byId("version").textContent = metrics.version;
  byId("summary").textContent =
    "No teste da B2W, os " +
    pct(reviews / b2w.rows) +
    " dos textos separados para revisão concentraram " +
    pct(captured / b2w.forced_errors) +
    " dos erros que o modelo cometeria se classificasse tudo.";
  const table = byId("comparison");
  for (const [label, value] of [
    ["Avaliações", (d) => number(d.rows)],
    ["Decisões automáticas", (d) => number(d.accepted)],
    ["Para revisão", (d) => number(d.rows - d.accepted)],
    ["Erros automáticos", (d) => number(d.errors)],
    ["Cobertura", (d) => pct(d.accepted / d.rows)],
    ["Erro entre os aceitos", (d) => pct(d.errors / d.accepted)],
    ["Cobertura de negativas", (d) => pct(d.negative_coverage)],
    ["Cobertura de positivas", (d) => pct(d.positive_coverage)],
  ]) {
    const row = table.insertRow();
    const name = document.createElement("th");
    name.scope = "row";
    name.textContent = label;
    row.append(name);
    for (const set of [b2w, olist]) row.insertCell().textContent = value(set);
  }

  byId("sim-guide").textContent =
    "Explore o efeito do corte nos " +
    number(size) +
    " textos da validação B2W. A simulação não altera o analisador nem os resultados publicados.";
  const range = byId("slider");
  const reset = byId("reset");
  const selected = validation.findIndex((d) => d.threshold === threshold);
  range.min = 0;
  range.max = validation.length - 1;
  range.value = selected;
  function update() {
    const point = validation[range.value];
    const limit = decimal(point.threshold);
    range.setAttribute("aria-valuetext", limit);
    byId("setting").textContent = limit;
    const list = byId("simulation-data");
    list.replaceChildren();
    for (const [name, value] of [
      ["Cobertura", pct(point.accepted / size)],
      ["Para revisão", number(size - point.accepted)],
      ["Erros entre os aceitos", pct(point.errors / point.accepted)],
      ["Limite superior de Wilson", pct(point.wilson_upper_95)],
    ]) {
      const dt = document.createElement("dt");
      const dd = document.createElement("dd");
      dt.textContent = name;
      dd.textContent = value;
      list.append(dt, dd);
    }
    const ok = point.wilson_upper_95 <= target && point.accepted >= 100;
    const message =
      point.threshold === threshold
        ? "Limiar da versão publicada."
        : ok
          ? "Cumpre a meta, com mais revisões."
          : "Fora da meta de validação.";
    const status = byId("target-status");
    status.classList.toggle("outside", !ok);
    status.textContent = message;
    const announcement = document.createElement("span");
    announcement.className = "sr";
    announcement.textContent =
      " Cobertura de " +
      pct(point.accepted / size) +
      " e erro de " +
      pct(point.errors / point.accepted) +
      " entre os aceitos.";
    status.append(announcement);
    reset.disabled = Number(range.value) === selected;
  }
  range.addEventListener("input", update);
  reset.addEventListener("click", () => {
    range.value = selected;
    update();
    range.focus();
  });
  update();
}
setupResults(JSON.parse(document.getElementById("metrics").textContent));
