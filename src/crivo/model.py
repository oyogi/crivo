"""modelo linear, política de revisão e sinais simples para acompanhar lotes."""

import math
import re
from collections.abc import Iterable, Sequence
from itertools import batched

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

LABELS = ("negativa", "positiva")
DEFAULT_TARGET_ERROR = 0.02
REVIEW_ALL_THRESHOLD = 1.01
MAX_TEXT_CHARS = 10_000
BATCH_SIZE = 512


MODEL_CANDIDATES = [
    {
        "name": "word40-c8",
        "c": 8.0,
        "max_features": 40000,
        "min_df": 3,
        "ngram_range": (1, 2),
    },
    {
        "name": "word100-c4",
        "c": 4.0,
        "max_features": 100000,
        "min_df": 2,
        "ngram_range": (1, 2),
    },
    {
        "name": "word100-c8",
        "c": 8.0,
        "max_features": 100000,
        "min_df": 2,
        "ngram_range": (1, 2),
    },
    {
        "name": "word150-c8",
        "c": 8.0,
        "max_features": 150000,
        "min_df": 2,
        "ngram_range": (1, 2),
    },
    {
        "name": "trigram100-c8",
        "c": 8.0,
        "max_features": 100000,
        "min_df": 2,
        "ngram_range": (1, 3),
    },
    {
        "name": "word-char-c4",
        "c": 4.0,
        "max_features": 60000,
        "min_df": 3,
        "ngram_range": (1, 2),
        "char": True,
    },
]


class StableTfidf(TransformerMixin, BaseEstimator):
    """TF-IDF com desempate lexical no corte por frequência total."""

    def __init__(self, *, ngram_range, min_df, max_features, analyzer="word"):
        self.ngram_range = ngram_range
        self.min_df = min_df
        self.max_features = max_features
        self.analyzer = analyzer

    def fit_transform(self, X, y=None):
        options = dict(
            strip_accents="unicode",
            analyzer=self.analyzer,
            ngram_range=self.ngram_range,
        )
        counter = CountVectorizer(**options, min_df=self.min_df)
        counts = counter.fit_transform(X)
        names = counter.get_feature_names_out()
        # a frequência bruta define o corte antes do tf sublinear
        if self.max_features is not None and len(names) > self.max_features:
            totals = np.asarray(counts.sum(axis=0)).ravel()
            ranked = np.lexsort((names, -totals))
            keep = np.sort(ranked[: self.max_features])
            counts = counts[:, keep]
            names = names[keep]
        self.vocabulary_ = {term: i for i, term in enumerate(names)}
        self.counter_ = CountVectorizer(**options, vocabulary=self.vocabulary_)
        self.tfidf_ = TfidfTransformer(sublinear_tf=True)
        return self.tfidf_.fit_transform(counts)

    def fit(self, X, y=None):
        self.fit_transform(X, y)
        return self

    def transform(self, X):
        return self.tfidf_.transform(self.counter_.transform(X))

    def get_feature_names_out(self, input_features=None):
        return self.counter_.get_feature_names_out(input_features)


def build_model(
    c: float = 2.0, max_features=40000, min_df=3, ngram_range=(1, 2), char=False
) -> Pipeline:
    features = StableTfidf(
        ngram_range=ngram_range,
        min_df=min_df,
        max_features=max_features,
    )
    if char:
        characters = StableTfidf(
            analyzer="char_wb",
            ngram_range=(3, 5),
            min_df=3,
            max_features=50000,
        )
        features = FeatureUnion(
            [("word", features), ("char", characters)],
            transformer_weights={"word": 1.0, "char": 0.65},
        )
    return Pipeline(
        [
            ("tfidf", features),
            (
                "classifier",
                LogisticRegression(
                    C=c, solver="liblinear", max_iter=500, random_state=42
                ),
            ),
        ]
    )


def score_texts(model: Pipeline, texts: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
    features = model["tfidf"].transform(texts)
    probabilities = model["classifier"].predict_proba(features)[:, 1]
    known = np.asarray(features.getnnz(axis=1) > 0).ravel()
    return probabilities, known


def wilson_upper(errors: int, total: int) -> float:
    if total == 0:
        return 1.0
    z = 1.96
    rate = errors / total
    return (
        rate
        + z * z / (2 * total)
        + z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total))
    ) / (1 + z * z / total)


def valid_threshold(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and (0.5 <= value <= 1 or value == REVIEW_ALL_THRESHOLD)
    )


def policy_metrics(labels, probabilities, known, threshold: float) -> dict:
    if not valid_threshold(threshold):
        raise ValueError("limiar inválido para a política de revisão")
    labels = np.asarray(labels)
    probabilities = np.asarray(probabilities)
    known = np.asarray(known)
    # uma coluna (n, 1) combinada com um vetor (n,) geraria n × n decisões
    if (
        labels.ndim != 1
        or labels.shape != probabilities.shape
        or labels.shape != known.shape
    ):
        raise ValueError(
            "rótulos, probabilidades e presença de vocabulário "
            "precisam ser vetores do mesmo tamanho"
        )
    if not ((labels == 0) | (labels == 1)).all():
        raise ValueError("os rótulos precisam ser 0 ou 1")
    if not ((known == 0) | (known == 1)).all():
        raise ValueError("a presença de vocabulário precisa ser um indicador binário")
    if (
        probabilities.dtype.kind not in "iuf"
        or not ((probabilities >= 0) & (probabilities <= 1)).all()
    ):
        raise ValueError("as probabilidades precisam estar entre 0 e 1")
    accepted = known.astype(bool, copy=False) & (
        np.maximum(probabilities, 1 - probabilities) >= threshold
    )
    count = int(accepted.sum())
    errors = int(((probabilities >= 0.5) != labels)[accepted].sum())
    class_coverage = {
        name: float(accepted[labels == value].mean())
        if np.any(labels == value)
        else None
        for value, name in ((0, "negative_coverage"), (1, "positive_coverage"))
    }
    return {
        "threshold": float(threshold),
        "accepted": count,
        "errors": errors,
        "coverage": count / len(labels) if len(labels) else 0.0,
        "error_rate": errors / count if count else None,
        "wilson_upper_95": wilson_upper(errors, count) if count else None,
        **class_coverage,
    }


def select_threshold(
    labels, probabilities, known, target_error=DEFAULT_TARGET_ERROR, min_accepted=100
):
    curve = [
        policy_metrics(labels, probabilities, known, float(t))
        for t in np.round(np.arange(0.50, 1.00, 0.01), 2)
    ]
    feasible = [
        row
        for row in curve
        if row["accepted"] >= min_accepted
        and row["wilson_upper_95"] is not None
        and row["wilson_upper_95"] <= target_error
    ]
    # sem evidência suficiente, a política manda tudo para revisão
    selected = (
        max(feasible, key=lambda row: row["coverage"])
        if feasible
        else policy_metrics(labels, probabilities, known, REVIEW_ALL_THRESHOLD)
    )
    return selected, curve


def _contributions(model, vector, names, limit):
    contributions = vector.data * model["classifier"].coef_[0, vector.indices]
    order = np.lexsort((vector.indices, -np.abs(contributions)))[:limit]
    return [
        {
            "termo": str(names[vector.indices[i]]),
            "peso": round(float(contributions[i]), 4),
            "direcao": "positiva" if contributions[i] > 0 else "negativa",
        }
        for i in order
    ]


def explain(model: Pipeline, text: str, limit: int = 5) -> list[dict]:
    vector = model["tfidf"].transform([text]).tocsr()
    return _contributions(model, vector, model["tfidf"].get_feature_names_out(), limit)


def predict(bundle: dict, text: str) -> dict:
    if not isinstance(text, str) or len(text) > MAX_TEXT_CHARS:
        raise ValueError("envie um texto com até 10 mil caracteres")
    model = bundle["model"]
    vector = model["tfidf"].transform([text]).tocsr()
    if not vector.nnz:
        return {
            "decisao": "revisar",
            "score": None,
            "motivo": "sem_vocabulario",
            "limiar": bundle["threshold"],
            "termos": [],
        }
    probability = float(model["classifier"].predict_proba(vector)[0, 1])
    if "feature_names" not in bundle:
        bundle["feature_names"] = model["tfidf"].get_feature_names_out()
    score = max(probability, 1 - probability)
    accepted = score >= bundle["threshold"]
    # o arredondamento não pode inverter o lado do limiar exibido
    display = round(score, 4)
    if (display >= bundle["threshold"]) != accepted:
        display = score
    return {
        "decisao": LABELS[int(probability >= 0.5)] if accepted else "revisar",
        "score": display,
        "motivo": "score_suficiente" if accepted else "score_baixo",
        "limiar": bundle["threshold"],
        "termos": _contributions(model, vector, bundle["feature_names"], 5),
    }


def word_count(text: str) -> int:
    return len(re.findall(r"\w+", text))


def signal_rates(rows: int, reviewed: int, unknown: int, short: int) -> dict:
    if not rows:
        raise ValueError("o lote precisa ter pelo menos um texto")
    return {
        "rows": rows,
        "review_rate": reviewed / rows,
        "no_vocabulary_rate": unknown / rows,
        "short_text_rate": short / rows,
    }


def batch_signals(model, texts: Iterable[str], threshold: float) -> dict:
    rows = reviewed = unknown = short = 0
    for batch in batched(texts, BATCH_SIZE):
        probabilities, known = score_texts(model, batch)
        review = ~known | (np.maximum(probabilities, 1 - probabilities) < threshold)
        rows += len(batch)
        reviewed += np.count_nonzero(review)
        unknown += np.count_nonzero(~known)
        short += sum(word_count(t) <= 5 for t in batch)
    return signal_rates(rows, reviewed, unknown, short)
