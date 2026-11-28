# Databricks notebook source
# MAGIC %md
# MAGIC # Notebook 02 — Treino, Avaliação e MLflow
# MAGIC **Modelos:** Baseline (DummyClassifier) vs Candidato (GradientBoosting)
# MAGIC **Quality gate:** F1 >= 0.65 AND ROC-AUC >= 0.70

# COMMAND ----------

import pandas as pd
import numpy as np
import mlflow
import mlflow.sklearn
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OrdinalEncoder
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import (f1_score, roc_auc_score, precision_score,
                              recall_score, classification_report,
                              ConfusionMatrixDisplay)
import matplotlib.pyplot as plt

NUMERIC_FEATURES  = ["Idade", "Ano_ingresso", "IAA", "IEG",
                     "IPS", "IPP", "IDA", "IAN", "Defasagem"]
CATEGORICAL_FEATURES = ["Fase", "Gênero"]
TARGET = "target_ipv_alto"
QUALITY_GATE = {"f1": 0.65, "roc_auc": 0.70}

# Detecta o e-mail do utilizador atual no Databricks (evita erro de caminho errado)
_user = spark.sql("SELECT current_user()").collect()[0][0]
EXPERIMENT_NAME = f"/Users/{_user}/passos-magicos-experiment"
print(f"Experiment: {EXPERIMENT_NAME}")

# COMMAND ----------
# MAGIC %md ## 1. Carrega splits Delta

# COMMAND ----------

train = spark.read.table("workspace.default.pm_train").toPandas()
val   = spark.read.table("workspace.default.pm_val").toPandas()
test  = spark.read.table("workspace.default.pm_test").toPandas()

X_train, y_train = train[NUMERIC_FEATURES + CATEGORICAL_FEATURES], train[TARGET]
X_val,   y_val   = val[NUMERIC_FEATURES + CATEGORICAL_FEATURES],   val[TARGET]
X_test,  y_test  = test[NUMERIC_FEATURES + CATEGORICAL_FEATURES],  test[TARGET]

print(f"Treino: {X_train.shape} | Val: {X_val.shape} | Teste: {X_test.shape}")

# COMMAND ----------
# MAGIC %md ## 2. Preprocessador

# COMMAND ----------

def build_preprocessor():
    num_pipe = Pipeline([("imp", SimpleImputer(strategy="median")),
                         ("scl", StandardScaler())])
    cat_pipe = Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                         ("enc", OrdinalEncoder(handle_unknown="use_encoded_value",
                                                unknown_value=-1))])
    return ColumnTransformer([("num", num_pipe, NUMERIC_FEATURES),
                               ("cat", cat_pipe, CATEGORICAL_FEATURES)])

def evaluate(y_true, y_pred, y_proba):
    return {"f1":        round(f1_score(y_true, y_pred), 4),
            "roc_auc":   round(roc_auc_score(y_true, y_proba), 4),
            "precision": round(precision_score(y_true, y_pred), 4),
            "recall":    round(recall_score(y_true, y_pred), 4)}

# COMMAND ----------
# MAGIC %md ## 3. Baseline — DummyClassifier

# COMMAND ----------

mlflow.set_experiment(EXPERIMENT_NAME)

with mlflow.start_run(run_name="baseline_dummy") as run_base:
    baseline = Pipeline([("pre", build_preprocessor()),
                         ("clf", DummyClassifier(strategy="most_frequent",
                                                  random_state=42))])
    baseline.fit(X_train, y_train)
    y_pred  = baseline.predict(X_val)
    y_proba = baseline.predict_proba(X_val)[:, 1]
    metrics_base = evaluate(y_val, y_pred, y_proba)

    mlflow.log_params({"model": "DummyClassifier", "strategy": "most_frequent"})
    mlflow.log_metrics(metrics_base)
    mlflow.sklearn.log_model(baseline, "model", input_example=X_val.head(3))
    baseline_run_id = run_base.info.run_id
    print("Baseline:", metrics_base)

# COMMAND ----------
# MAGIC %md ## 4. Candidato — GradientBoostingClassifier

# COMMAND ----------

params = {"n_estimators": 200, "max_depth": 4,
          "learning_rate": 0.05, "random_state": 42}

with mlflow.start_run(run_name="gradient_boosting") as run_cand:
    candidate = Pipeline([("pre", build_preprocessor()),
                           ("clf", GradientBoostingClassifier(**params))])
    candidate.fit(X_train, y_train)
    y_pred  = candidate.predict(X_val)
    y_proba = candidate.predict_proba(X_val)[:, 1]
    metrics_cand = evaluate(y_val, y_pred, y_proba)

    mlflow.log_params(params)
    mlflow.log_metrics(metrics_cand)
    mlflow.sklearn.log_model(candidate, "model", input_example=X_val.head(3))

    # Feature importance
    feat_imp = pd.Series(
        candidate.named_steps["clf"].feature_importances_,
        index=NUMERIC_FEATURES + CATEGORICAL_FEATURES
    ).sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(8, 5))
    feat_imp.plot(kind="bar", ax=ax, color="#3498db", edgecolor="black")
    ax.set_title("Feature Importance — GradientBoosting")
    ax.set_ylabel("Importância")
    plt.tight_layout()
    mlflow.log_figure(fig, "feature_importance.png")
    plt.show()

    candidate_run_id = run_cand.info.run_id
    print("Candidato:", metrics_cand)
    print(classification_report(y_val, y_pred,
                                target_names=["IPV baixo", "IPV alto"]))

# COMMAND ----------
# MAGIC %md ## 5. Quality Gate

# COMMAND ----------

print("=" * 50)
print("QUALITY GATE")
print(f"  Critério mínimo: F1 >= {QUALITY_GATE['f1']} AND ROC-AUC >= {QUALITY_GATE['roc_auc']}")
print(f"  Baseline  — F1: {metrics_base['f1']} | ROC-AUC: {metrics_base['roc_auc']}")
print(f"  Candidato — F1: {metrics_cand['f1']} | ROC-AUC: {metrics_cand['roc_auc']}")

approved = (metrics_cand["f1"]      >= QUALITY_GATE["f1"] and
            metrics_cand["roc_auc"] >= QUALITY_GATE["roc_auc"])

if approved:
    print("\n✅ Candidato APROVADO — supera quality gate e baseline.")
    PROMOTED_RUN_ID = candidate_run_id
else:
    print("\n❌ Candidato REPROVADO — não atingiu quality gate.")
    PROMOTED_RUN_ID = None

print(f"\nRun promovido: {PROMOTED_RUN_ID}")

# COMMAND ----------
# MAGIC %md ## 6. Avaliação final no conjunto de teste

# COMMAND ----------

if PROMOTED_RUN_ID:
    y_pred_test  = candidate.predict(X_test)
    y_proba_test = candidate.predict_proba(X_test)[:, 1]
    metrics_test = evaluate(y_test, y_pred_test, y_proba_test)
    print("Métricas no TESTE (conjunto não visto):")
    print(metrics_test)
    print(classification_report(y_test, y_pred_test,
                                target_names=["IPV baixo", "IPV alto"]))

    fig, ax = plt.subplots(figsize=(5, 4))
    ConfusionMatrixDisplay.from_predictions(y_test, y_pred_test,
        display_labels=["IPV baixo", "IPV alto"], ax=ax, colorbar=False)
    plt.title("Matriz de Confusão — Teste 2025")
    plt.tight_layout()
    plt.show()

print(f"\nRun ID para registro: {PROMOTED_RUN_ID}")
