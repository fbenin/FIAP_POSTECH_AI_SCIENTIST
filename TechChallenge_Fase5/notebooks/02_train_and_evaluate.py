# Databricks notebook source
# MAGIC %md
# MAGIC # Notebook 02 — Treino, Avaliação e MLflow (Longitudinal)
# MAGIC **Alvo:** `target_next` = IPV(t+1) >= 7
# MAGIC **Baselines:** DummyClassifier (classe majoritária) + Persistência (repete o rótulo do ano t)
# MAGIC **Candidato:** GradientBoosting
# MAGIC **Quality gate (RELATIVO):** candidato precisa superar AMBAS as baselines e um piso de AUC.
# MAGIC
# MAGIC Por que gate relativo? Como a previsão agora é honesta (ano seguinte), o
# MAGIC desempenho absoluto é modesto. Promover só se superar a baseline é o
# MAGIC critério correto (ver `docs/architecture.md`).

# COMMAND ----------

import pandas as pd
import numpy as np
import mlflow
import mlflow.sklearn
from sklearn.model_selection import GroupShuffleSplit
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OrdinalEncoder
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import (f1_score, roc_auc_score, precision_score,
                             recall_score, accuracy_score, classification_report,
                             ConfusionMatrixDisplay)
import matplotlib.pyplot as plt

NUMERIC_FEATURES     = ["Idade", "Ano_ingresso", "IAA", "IEG",
                        "IPS", "IPP", "IDA", "IAN", "Defasagem"]
CATEGORICAL_FEATURES = ["Fase", "Gênero"]
FEATURES             = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET               = "target_next"
MIN_AUC_FLOOR        = 0.60   # piso realista p/ o problema longitudinal

_user = spark.sql("SELECT current_user()").collect()[0][0]
EXPERIMENT_NAME = f"/Users/{_user}/passos-magicos-experiment"
print(f"Experiment: {EXPERIMENT_NAME}")

# COMMAND ----------
# MAGIC %md ## 1. Carrega pares e separa validação por ALUNO (evita vazamento entre splits)

# COMMAND ----------

train_full = spark.read.table("workspace.default.pm_pairs_train").toPandas()
test       = spark.read.table("workspace.default.pm_pairs_test").toPandas()

# Validação por RA: um mesmo aluno não pode cair em treino e validação ao mesmo tempo.
gss = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
tr_idx, val_idx = next(gss.split(train_full, groups=train_full["RA"]))
train, val = train_full.iloc[tr_idx], train_full.iloc[val_idx]

X_train, y_train = train[FEATURES], train[TARGET]
X_val,   y_val   = val[FEATURES],   val[TARGET]
X_test,  y_test  = test[FEATURES],  test[TARGET]

print(f"Treino: {X_train.shape} | Val: {X_val.shape} | Teste: {X_test.shape}")
print(f"target=1 — treino {y_train.mean():.2f} | val {y_val.mean():.2f} | teste {y_test.mean():.2f}")

# COMMAND ----------
# MAGIC %md ## 2. Preprocessador e função de avaliação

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
            "recall":    round(recall_score(y_true, y_pred), 4),
            "accuracy":  round(accuracy_score(y_true, y_pred), 4)}

mlflow.set_experiment(EXPERIMENT_NAME)

# COMMAND ----------
# MAGIC %md ## 3. Baseline A — DummyClassifier (classe majoritária)

# COMMAND ----------

with mlflow.start_run(run_name="baseline_dummy") as run_base:
    baseline = Pipeline([("pre", build_preprocessor()),
                         ("clf", DummyClassifier(strategy="most_frequent", random_state=42))])
    baseline.fit(X_train, y_train)
    metrics_dummy = evaluate(y_val, baseline.predict(X_val),
                             baseline.predict_proba(X_val)[:, 1])
    mlflow.log_params({"model": "DummyClassifier", "strategy": "most_frequent"})
    mlflow.log_metrics(metrics_dummy)
    mlflow.sklearn.log_model(baseline, "model", input_example=X_val.head(3))
    print("Baseline Dummy:", metrics_dummy)

# COMMAND ----------
# MAGIC %md ## 4. Baseline B — Persistência (prevê o rótulo do ano t para t+1)

# COMMAND ----------

with mlflow.start_run(run_name="baseline_persistencia"):
    y_persist = val["target_atual"].values   # repete o estado atual do aluno
    metrics_persist = evaluate(y_val, y_persist, y_persist)
    mlflow.log_params({"model": "Persistencia", "regra": "target_next = target_atual"})
    mlflow.log_metrics(metrics_persist)
    print("Baseline Persistência:", metrics_persist)

# COMMAND ----------
# MAGIC %md ## 5. Candidato — GradientBoostingClassifier

# COMMAND ----------

params = {"n_estimators": 200, "max_depth": 3,
          "learning_rate": 0.05, "random_state": 42}

with mlflow.start_run(run_name="gradient_boosting") as run_cand:
    candidate = Pipeline([("pre", build_preprocessor()),
                          ("clf", GradientBoostingClassifier(**params))])
    candidate.fit(X_train, y_train)
    metrics_cand = evaluate(y_val, candidate.predict(X_val),
                            candidate.predict_proba(X_val)[:, 1])
    mlflow.log_params(params)
    mlflow.log_metrics(metrics_cand)
    mlflow.sklearn.log_model(candidate, "model", input_example=X_val.head(3))

    feat_imp = pd.Series(candidate.named_steps["clf"].feature_importances_,
                         index=FEATURES).sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(8, 5))
    feat_imp.plot(kind="bar", ax=ax, color="#3498db", edgecolor="black")
    ax.set_title("Feature Importance — GradientBoosting"); ax.set_ylabel("Importância")
    plt.tight_layout(); mlflow.log_figure(fig, "feature_importance.png"); plt.show()

    candidate_run_id = run_cand.info.run_id
    print("Candidato GBM:", metrics_cand)
    print(classification_report(y_val, candidate.predict(X_val),
                                target_names=["IPV baixo", "IPV alto"]))

# COMMAND ----------
# MAGIC %md ## 6. Quality Gate RELATIVO

# COMMAND ----------

def passes_gate(cand, dummy, persist, min_auc):
    checks = {
        f"AUC >= {min_auc} (piso)":              cand["roc_auc"] >= min_auc,
        "supera Dummy (AUC e F1)":               cand["roc_auc"] > dummy["roc_auc"] and cand["f1"] >= dummy["f1"],
        "supera Persistência (AUC)":             cand["roc_auc"] > persist["roc_auc"],
    }
    return all(checks.values()), checks

approved, checks = passes_gate(metrics_cand, metrics_dummy, metrics_persist, MIN_AUC_FLOOR)

print("=" * 55)
print("QUALITY GATE (relativo — candidato deve superar baselines)")
print(f"  Dummy        — AUC {metrics_dummy['roc_auc']} | F1 {metrics_dummy['f1']}")
print(f"  Persistência — AUC {metrics_persist['roc_auc']} | F1 {metrics_persist['f1']}")
print(f"  Candidato    — AUC {metrics_cand['roc_auc']} | F1 {metrics_cand['f1']}")
print("-" * 55)
for criterio, ok in checks.items():
    print(f"  [{'OK ' if ok else 'X  '}] {criterio}")

PROMOTED_RUN_ID = candidate_run_id if approved else None
print("\n" + ("✅ Candidato APROVADO." if approved else "❌ Candidato REPROVADO."))
print(f"Run promovido: {PROMOTED_RUN_ID}")

# COMMAND ----------
# MAGIC %md ## 7. Avaliação final no conjunto de teste (ano-alvo 2025)

# COMMAND ----------

if PROMOTED_RUN_ID:
    y_pred_test  = candidate.predict(X_test)
    y_proba_test = candidate.predict_proba(X_test)[:, 1]
    metrics_test = evaluate(y_test, y_pred_test, y_proba_test)
    print("Métricas no TESTE (ano-alvo 2025, não visto):", metrics_test)
    print(classification_report(y_test, y_pred_test,
                                target_names=["IPV baixo", "IPV alto"]))

    fig, ax = plt.subplots(figsize=(5, 4))
    ConfusionMatrixDisplay.from_predictions(y_test, y_pred_test,
        display_labels=["IPV baixo", "IPV alto"], ax=ax, colorbar=False)
    plt.title("Matriz de Confusão — Teste (alvo 2025)")
    plt.tight_layout(); plt.show()

print(f"\nRun ID para registro (Notebook 03): {PROMOTED_RUN_ID}")
