"""checagens da política e do modelo com exemplos sintéticos pequenos."""

import pickle

import numpy as np
import pytest
import sklearn

from crivo import model
from crivo.model import (
    batch_signals,
    build_model,
    explain,
    policy_metrics,
    predict,
    score_texts,
    select_threshold,
    wilson_upper,
)
from crivo.train import load_bundle


@pytest.fixture
def fitted_model():
    texts = ["ótimo produto gostei bastante"] * 4 + [
        "péssimo produto defeito horrível"
    ] * 4
    return build_model().fit(texts, [1] * 4 + [0] * 4)


def test_vectorizer_does_not_learn_test_tokens(fitted_model):
    vocabulary = dict(fitted_model["tfidf"].vocabulary_)
    _, known = score_texts(fitted_model, ["xilofonecosmico", "ótimo produto"])
    assert "xilofonecosmico" not in vocabulary
    assert fitted_model["tfidf"].vocabulary_ == vocabulary
    assert known.tolist() == [False, True]


def test_threshold_maximizes_coverage_under_validation_error_bound():
    labels = np.array([1] * 200 + [0] * 20)
    probabilities = np.array([0.9] * 200 + [0.6] * 20)
    selected, curve = select_threshold(
        labels,
        probabilities,
        np.ones(220, dtype=bool),
        target_error=0.05,
    )
    assert selected["threshold"] == 0.61
    assert selected["accepted"] == 200
    assert selected["errors"] == 0
    assert selected["wilson_upper_95"] <= 0.05
    feasible = [
        row
        for row in curve
        if row["accepted"] >= 100 and row["wilson_upper_95"] <= 0.05
    ]
    assert selected["coverage"] == max(row["coverage"] for row in feasible)
    assert curve[0]["error_rate"] == pytest.approx(20 / 220)


def test_default_target_is_two_percent_even_outside_training():
    values = ([1] * 150, [0.9] * 150, [True] * 150)
    assert 0.02 < wilson_upper(0, 150) < 0.10
    selected, _ = select_threshold(*values)
    assert selected["accepted"] == 0
    relaxed, _ = select_threshold(*values, target_error=0.10)
    assert relaxed["accepted"] == 150


def test_empty_validation_cannot_meet_target():
    selected, curve = select_threshold([], [], [], min_accepted=0)
    assert selected["threshold"] > 1
    assert all(row["wilson_upper_95"] is None for row in curve)


def test_impossible_target_or_insufficient_sample_falls_back_to_review():
    for labels, probabilities, target in [
        ([1] * 200, [0.99] * 200, 0.0),
        ([1] * 99, [0.99] * 99, 0.1),
    ]:
        selected, _ = select_threshold(
            labels, probabilities, [True] * len(labels), target
        )
        assert selected["threshold"] > 1
        assert selected["accepted"] == 0
        assert selected["coverage"] == 0
        assert selected["error_rate"] is None
        assert selected["positive_coverage"] == 0
        assert selected["negative_coverage"] is None


def test_unknown_text_is_reviewed_even_with_extreme_intercept(fitted_model):
    fitted_model["classifier"].intercept_[:] = 50
    result = predict({"model": fitted_model, "threshold": 0.9}, "xilofonecosmico")
    assert result["score"] is None
    assert result["decisao"] == "revisar"
    assert result["motivo"] == "sem_vocabulario"
    assert result["termos"] == []


def test_explanation_uses_actual_tfidf_times_linear_coefficients(fitted_model):
    text = "ótimo produto defeito horrível"
    contributions = explain(fitted_model, text, limit=100)
    features = fitted_model["tfidf"].transform([text])
    names = fitted_model["tfidf"].get_feature_names_out()
    classifier = fitted_model["classifier"]
    expected = {
        names[index]: float(value * classifier.coef_[0, index])
        for index, value in zip(features.indices, features.data)
    }
    assert set(row["termo"] for row in contributions) == set(expected)
    for row in contributions:
        assert row["peso"] == pytest.approx(expected[row["termo"]], abs=0.000051)
        assert row["direcao"] == (
            "positiva" if expected[row["termo"]] > 0 else "negativa"
        )
    assert sum(row["peso"] for row in contributions) == pytest.approx(
        fitted_model.decision_function([text])[0] - classifier.intercept_[0],
        abs=0.001,
    )
    assert [abs(row["peso"]) for row in contributions] == sorted(
        [abs(row["peso"]) for row in contributions],
        reverse=True,
    )


def test_metrics_exclude_unknowns_and_handle_total_abstention():
    row = policy_metrics([1, 0, 1], [0.9, 0.9, 0.9], [True, False, True], 0.8)
    assert row["accepted"] == 2
    assert row["errors"] == 0
    assert row["coverage"] == pytest.approx(2 / 3)
    row = policy_metrics([1], [0.9], [False], 0.8)
    assert row["error_rate"] is None
    assert row["wilson_upper_95"] is None
    assert wilson_upper(0, 0) == 1.0
    assert wilson_upper(0, 100) > 0


@pytest.mark.parametrize(
    "labels, probabilities, known",
    [
        ([1, 0], [[0.95], [0.05]], [True, True]),
        ([1, 0], [0.95], [True, True]),
        ([1, 0], [0.95, 0.05], [True]),
        ([[1], [0]], [0.95, 0.05], [True, True]),
    ],
)
def test_policy_rejects_broadcasting(labels, probabilities, known):
    with pytest.raises(ValueError, match="vetores do mesmo tamanho"):
        policy_metrics(labels, probabilities, known, 0.81)


@pytest.mark.parametrize("threshold", [np.nan, True, 0.49, np.array([[0.8], [0.85]])])
def test_policy_rejects_invalid_thresholds(threshold):
    with pytest.raises(ValueError, match="limiar inválido"):
        policy_metrics([1, 0], [0.95, 0.05], [True, True], threshold)


@pytest.mark.parametrize(
    "labels, probabilities, known, message",
    [
        ([2], [0.95], [True], "rótulos"),
        ([1], [0.95], [None], "vocabulário"),
        ([1], [np.nan], [True], "probabilidades"),
        ([1], [np.inf], [True], "probabilidades"),
        ([1], [1.05], [True], "probabilidades"),
        ([0], [-0.05], [True], "probabilidades"),
    ],
)
def test_threshold_selection_requires_valid_inputs(
    labels, probabilities, known, message
):
    with pytest.raises(ValueError, match=message):
        select_threshold(labels, probabilities, known)


def test_batch_rejects_empty_input_and_reports_unknown_text(fitted_model):
    with pytest.raises(ValueError, match="pelo menos um"):
        batch_signals(fitted_model, [], 0.8)
    signals = batch_signals(fitted_model, ["xilofonecosmico", "astronautazul"], 0.8)
    assert signals == {
        "rows": 2,
        "review_rate": 1.0,
        "no_vocabulary_rate": 1.0,
        "short_text_rate": 1.0,
    }


def test_monitor_counts_texts_across_unequal_batches(monkeypatch, fitted_model):
    monkeypatch.setattr(model, "BATCH_SIZE", 2)
    sizes = []

    def score(batch_model, texts):
        sizes.append(len(texts))
        return score_texts(batch_model, texts)

    def lines():
        yield "ótimo produto gostei bastante adorei recomendo"
        yield "péssimo produto defeito horrível quero devolver"
        assert sizes == [2]
        yield "xilofonecosmico"

    monkeypatch.setattr(model, "score_texts", score)
    assert batch_signals(fitted_model, lines(), 0.5) == {
        "rows": 3,
        "review_rate": 1 / 3,
        "no_vocabulary_rate": 1 / 3,
        "short_text_rate": 1 / 3,
    }
    assert sizes == [2, 1]


def test_equal_contributions_follow_vocabulary_order(fitted_model):
    fitted_model["classifier"].coef_[:] = 1
    terms = explain(fitted_model, "ótimo gostei bastante")
    assert [row["termo"] for row in terms] == [
        "bastante",
        "gostei",
        "gostei bastante",
        "otimo",
    ]


@pytest.mark.parametrize("text", [None, 123, "a" * 10001])
def test_predict_rejects_invalid_input(fitted_model, text):
    with pytest.raises(ValueError, match="até 10 mil"):
        predict({"model": fitted_model, "threshold": 0.8}, text)


def test_prediction_reuses_features_and_caches_names(fitted_model):
    from unittest.mock import patch

    bundle = {"model": fitted_model, "threshold": 0.8}
    vectorizer = fitted_model["tfidf"]
    with (
        patch.object(vectorizer, "transform", wraps=vectorizer.transform) as transform,
        patch.object(
            vectorizer, "get_feature_names_out", wraps=vectorizer.get_feature_names_out
        ) as names,
    ):
        first = predict(bundle, "ótimo produto")
        second = predict(bundle, "ótimo produto")
    assert first == second
    assert transform.call_count == 2
    assert names.call_count == 1
    expected = fitted_model.predict_proba(["ótimo produto"])[0]
    assert first["score"] == pytest.approx(max(expected), abs=0.00005)


@pytest.mark.parametrize("reverse", [False, True])
def test_lexical_tie_at_vocabulary_limit(reverse):
    # zulu é mais frequente e alfa vence o empate com beta
    rows = ["zulu beta", "alfa zulu", "beta zulu", "alfa"]
    features = build_model(min_df=1, max_features=2, ngram_range=(1, 1))["tfidf"]
    texts = rows[::-1] if reverse else rows
    trained = features.fit_transform(texts)
    assert features.get_feature_names_out().tolist() == ["alfa", "zulu"]
    np.testing.assert_allclose(trained.toarray(), features.transform(texts).toarray())


@pytest.mark.parametrize(
    "probability, accept",
    [(0.8099632866, False), (0.1900014, False), (0.81, True), (0.810001, True)],
)
def test_rounded_score_preserves_decision(
    fitted_model, monkeypatch, probability, accept
):
    monkeypatch.setattr(
        fitted_model["classifier"],
        "predict_proba",
        lambda vector: np.array([[1 - probability, probability]]),
    )
    result = predict({"model": fitted_model, "threshold": 0.81}, "produto")
    assert (result["score"] >= result["limiar"]) is accept
    assert (result["decisao"] != "revisar") is accept


@pytest.mark.parametrize(
    "change",
    [
        {"threshold": None},
        {"threshold": True},
        {"threshold": float("nan")},
        {"threshold": 0.49},
        {"threshold": 1.1},
        {"model": None},
        {"model": build_model()},
    ],
)
def test_invalid_bundle_values(tmp_path, fitted_model, change):
    bundle = {
        "model": fitted_model,
        "threshold": 0.81,
        "sklearn_version": sklearn.__version__,
        **change,
    }
    path = tmp_path / "model.pkl"
    path.write_bytes(pickle.dumps(bundle))
    with pytest.raises(ValueError, match="modelo incompleto ou inválido"):
        load_bundle(path)


@pytest.mark.parametrize("field", ["coef_", "intercept_"])
@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_bundle_rejects_nonfinite_parameters(tmp_path, fitted_model, field, value):
    getattr(fitted_model["classifier"], field).flat[0] = value
    bundle = {
        "model": fitted_model,
        "threshold": 0.81,
        "sklearn_version": sklearn.__version__,
    }
    path = tmp_path / "model.pkl"
    path.write_bytes(pickle.dumps(bundle))
    with pytest.raises(ValueError, match="modelo incompleto ou inválido"):
        load_bundle(path)


@pytest.mark.parametrize("fitted", [False, True])
def test_bundle_rejects_incompatible_vectorizer(tmp_path, fitted_model, fitted):
    vectorizer = build_model(min_df=1)["tfidf"]
    if fitted:
        vectorizer.fit(["outro vocabulário"])
    fitted_model.set_params(tfidf=vectorizer)
    bundle = {
        "model": fitted_model,
        "threshold": 0.81,
        "sklearn_version": sklearn.__version__,
    }
    path = tmp_path / "model.pkl"
    path.write_bytes(pickle.dumps(bundle))
    with pytest.raises(ValueError, match="modelo incompleto ou inválido"):
        load_bundle(path)
