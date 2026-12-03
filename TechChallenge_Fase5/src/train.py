"""
Model training utilities with MLflow tracking.

Quality gate is RELATIVE (not an arbitrary absolute threshold): the candidate
must beat BOTH baselines — a majority-class Dummy and a persistence baseline
(carry forward the student's current-year label). This matches the Datathon
requirement of promoting a model only if it genuinely improves on the baseline,
and is the honest criterion for the harder longitudinal problem.
"""
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import (f1_score, roc_auc_score,
                             precision_score, recall_score, accuracy_score,
                             classification_report)

from features import build_preprocessor, FEATURES, CURRENT_LABEL_COL


def evaluate(y_true, y_pred, y_proba) -> dict:
    return {
        "f1":        round(f1_score(y_true, y_pred), 4),
        "roc_auc":   round(roc_auc_score(y_true, y_proba), 4),
        "precision": round(precision_score(y_true, y_pred), 4),
        "recall":    round(recall_score(y_true, y_pred), 4),
        "accuracy":  round(accuracy_score(y_true, y_pred), 4),
    }


def persistence_metrics(y_true, y_current_label) -> dict:
    """Baseline that predicts next year's label = this year's label.

    `y_current_label` is target_atual (IPV_t >= 7); the proba proxy is the
    same 0/1 label, which is enough for a baseline ROC-AUC reference.
    """
    return evaluate(y_true, y_current_label, y_current_label)


def train_baseline(X_train, y_train, X_val, y_val, experiment_name: str) -> tuple[str, dict]:
    mlflow.set_experiment(experiment_name)
    with mlflow.start_run(run_name="baseline_dummy") as run:
        model = Pipeline([
            ("pre", build_preprocessor()),
            ("clf", DummyClassifier(strategy="most_frequent", random_state=42)),
        ])
        model.fit(X_train, y_train)
        y_pred  = model.predict(X_val)
        y_proba = model.predict_proba(X_val)[:, 1]
        metrics = evaluate(y_val, y_pred, y_proba)
        mlflow.log_params({"model": "DummyClassifier", "strategy": "most_frequent"})
        mlflow.log_metrics(metrics)
        mlflow.sklearn.log_model(model, "model", input_example=X_val.head(3))
        print("Baseline (Dummy):", metrics)
    return run.info.run_id, metrics


def train_candidate(X_train, y_train, X_val, y_val,
                    experiment_name: str, params: dict | None = None) -> tuple[str, dict]:
    if params is None:
        params = {"n_estimators": 200, "max_depth": 3,
                  "learning_rate": 0.05, "random_state": 42}
    mlflow.set_experiment(experiment_name)
    with mlflow.start_run(run_name="gradient_boosting") as run:
        model = Pipeline([
            ("pre", build_preprocessor()),
            ("clf", GradientBoostingClassifier(**params)),
        ])
        model.fit(X_train, y_train)
        y_pred  = model.predict(X_val)
        y_proba = model.predict_proba(X_val)[:, 1]
        metrics = evaluate(y_val, y_pred, y_proba)
        mlflow.log_params(params)
        mlflow.log_metrics(metrics)
        mlflow.sklearn.log_model(model, "model", input_example=X_val.head(3))
        print("Candidate (GBM):", metrics)
        print(classification_report(y_val, y_pred,
                                    target_names=["IPV baixo", "IPV alto"]))
    return run.info.run_id, metrics


def passes_quality_gate(candidate: dict, dummy: dict,
                        persistence: dict | None = None,
                        min_auc: float = 0.70) -> tuple[bool, list[str]]:
    """Relative gate: candidate must beat the Dummy baseline and clear a
    realistic AUC floor. If a persistence baseline is given (longitudinal
    analysis), it must beat that too. Returns (approved, reasons)."""
    reasons = []
    ok_auc_floor = candidate["roc_auc"] >= min_auc
    ok_beats_dummy = candidate["roc_auc"] > dummy["roc_auc"] and candidate["f1"] >= dummy["f1"]
    reasons.append(f"AUC >= {min_auc} (piso): {'OK' if ok_auc_floor else 'FALHOU'} ({candidate['roc_auc']})")
    reasons.append(f"Supera Dummy (AUC {dummy['roc_auc']} / F1 {dummy['f1']}): {'OK' if ok_beats_dummy else 'FALHOU'}")

    ok = ok_auc_floor and ok_beats_dummy
    if persistence is not None:
        ok_beats_persist = candidate["roc_auc"] > persistence["roc_auc"]
        reasons.append(f"Supera persistência (AUC {persistence['roc_auc']}): {'OK' if ok_beats_persist else 'FALHOU'}")
        ok = ok and ok_beats_persist

    return ok, reasons
