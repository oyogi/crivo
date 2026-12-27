"use strict";

const model = JSON.parse(document.getElementById("offline-model").textContent);
const combining = new RegExp("[" + model.combining + "]", "gu");
const vocabulary = new Map(model.names.map((name, i) => [name, i]));

function predictOffline(text) {
  const normalized = text.toLowerCase().normalize("NFKD").replace(combining, "");
  const words = normalized.match(/[\p{L}\p{N}_]{2,}/gu) || [];
  const counts = new Map();
  for (let size = 1; size <= model.maxGram; size++) {
    for (let i = 0; i + size <= words.length; i++) {
      const id = vocabulary.get(words.slice(i, i + size).join(" "));
      if (id !== undefined) counts.set(id, (counts.get(id) || 0) + 1);
    }
  }
  const limiar = model.threshold;
  if (!counts.size) {
    return { decisao: "revisar", motivo: "sem_vocabulario", termos: [], score: null, limiar };
  }

  // o mesmo TF sublinear e a mesma normalização L2 do treino
  let squares = 0;
  const terms = [];
  for (const [i, count] of counts) {
    const tfidf = (1 + Math.log(count)) * model.idf[i];
    squares += tfidf * tfidf;
    terms.push({ i, weight: tfidf * model.weights[i] });
  }
  const norm = Math.sqrt(squares);
  let linear = model.intercept;
  for (const term of terms) {
    term.weight /= norm;
    linear += term.weight;
  }
  const p = 1 / (1 + Math.exp(-linear));
  const score = Math.max(p, 1 - p);
  const accepted = score >= limiar;
  terms.sort((a, b) => Math.abs(b.weight) - Math.abs(a.weight) || a.i - b.i);
  return {
    decisao: accepted ? (p >= 0.5 ? "positiva" : "negativa") : "revisar",
    motivo: accepted ? "score_suficiente" : "score_baixo",
    score,
    limiar,
    termos: terms.slice(0, 5).map(({ i, weight }) => ({
      termo: model.names[i],
      peso: Number(weight.toFixed(4)),
      direcao: weight > 0 ? "positiva" : "negativa",
    })),
  };
}
