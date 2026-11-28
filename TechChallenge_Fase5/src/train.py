"""
Model training utilities with MLflow tracking.
"""
import mlflow
import mlflow.sklearn
import pandas as pd
import numpy as np
from sklearn.pipeline import Pipeline
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import (f1_score, roc_auc_score,
                              precision_score, recall_score,
                              classification_report)

from features import build_preprocessor, NUMERIC_FEATURES, CATEGORICAL_FEATURES


def evaluate(y_true, y_pred, y_proba) -> dict:
    return {
        "f1":        round(f1_score(y_true, y_pred), 4),
        "roc_auc":   round(roc_auc_score(y_true, y_proba), 4),
        "precision": round(precision_score(y_true, y_pred), 4),
        "recall":    round(recall_score(y_true, y_pred), 4),
    }


def train_baseline(X_train, y_train, X_val, y_val, experiment_name: str) -> str:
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
        mlflow.sklearn.log_model(model, "model",
                                  input_example=X_val.head(3))
        print("Baseline metrics:", metrics)
    return run.info.run_id


def train_candidate(X_train, y_train, X_val, y_val,
                    experiment_name: str, params: dict | None = None) -> str:
    if params is None:
        params = {"n_estimators": 200, "max_depth": 4,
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
        mlflow.sklearn.log_model(model, "model",
                                  input_example=X_val.head(3))
        print("Candidate metrics:", metrics)
        print(classification_report(y_val, y_pred,
                                    target_names=["IPV baixo", "IPV alto"]))
    return run.info.run_id


QUALITY_GATE = {"f1": 0.65, "roc_auc": 0.70}


def passes_quality_gate(metrics: dict) -> bool:
    return (metrics["f1"] >= QUALITY_GATE["f1"] and
            metrics["roc_auc"] >= QUALITY_GATE["roc_auc"])
