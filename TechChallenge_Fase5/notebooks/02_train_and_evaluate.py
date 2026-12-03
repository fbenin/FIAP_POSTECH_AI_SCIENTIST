# Databricks notebook source
# MAGIC %md
# MAGIC # Notebook 02 — Treino, Avaliação e MLflow
# MAGIC
# MAGIC **Parte A (análise):** mostra que prever o IPV do ANO SEGUINTE não é
# MAGIC aprendível (AUC ~0.5 no teste). É o achado científico central.
# MAGIC
# MAGIC **Parte B (deploy):** treina o modelo que será registrado — classificador
# MAGIC do MESMO ANO (`target_ipv_alto`), assumido como ferramenta de TRIAGEM
# MAGIC descritiva do estado atual (não previsão). Ver `docs/architecture.md`.

# COMMAND ----------

import pandas as pd
import numpy as np
import mlflow, mlflow.sklearn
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

NUMERIC_FEATURES     = ["Idade","Ano_ingresso","IAA","IEG","IPS","IPP","IDA","IAN","Defasagem"]
CATEGORICAL_FEATURES = ["Fase","Gênero"]
FEATURES             = NUMERIC_FEATURES + CATEGORICAL_FEATURES

_user = spark.sql("SELECT current_user()").collect()[0][0]
EXPERIMENT_NAME = f"/Users/{_user}/passos-magicos-experiment"
mlflow.set_experiment(EXPERIMENT_NAME)
print(f"Experiment: {EXPERIMENT_NAME}")

def build_preprocessor():
    num = Pipeline([("imp", SimpleImputer(strategy="median")), ("scl", StandardScaler())])
    cat = Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                    ("enc", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1))])
    return ColumnTransformer([("num", num, NUMERIC_FEATURES), ("cat", cat, CATEGORICAL_FEATURES)])

def evaluate(y, p, pr):
    return {"f1": round(f1_score(y,p),4), "roc_auc": round(roc_auc_score(y,pr),4),
            "precision": round(precision_score(y,p),4), "recall": round(recall_score(y,p),4),
            "accuracy": round(accuracy_score(y,p),4)}

# COMMAND ----------
# MAGIC %md ## PARTE A — Previsão longitudinal NÃO é aprendível (achado central)

# COMMAND ----------

pair_tr = spark.read.table("workspace.default.pm_pairs_train").toPandas()
pair_te = spark.read.table("workspace.default.pm_pairs_test").toPandas()

with mlflow.start_run(run_name="analise_longitudinal_negativa"):
    mdl = Pipeline([("pre", build_preprocessor()),
                    ("clf", GradientBoostingClassifier(max_depth=3, random_state=42))])
    mdl.fit(pair_tr[FEATURES], pair_tr["target_next"])
    pr = mdl.predict_proba(pair_te[FEATURES])[:, 1]
    persist = pair_te["target_atual"].values
    m_long   = evaluate(pair_te["target_next"], mdl.predict(pair_te[FEATURES]), pr)
    m_persist = evaluate(pair_te["target_next"], persist, persist)
    mlflow.log_metrics({f"long_{k}": v for k, v in m_long.items()})
    print("Modelo longitudinal (teste 2025):", m_long)
    print("Baseline persistência:          ", m_persist)
    print("\n>> AUC ~0.5: os indicadores do ano t não preveem o IPV de t+1.")
    print(">> Conclusão: alvo prospectivo NÃO defensável. Deploy usa triagem do mesmo ano.")

# COMMAND ----------
# MAGIC %md ## PARTE B — Modelo de TRIAGEM (mesmo ano) para deploy

# COMMAND ----------

train_full = spark.read.table("workspace.default.pm_cur_train").toPandas()
test       = spark.read.table("workspace.default.pm_cur_test").toPandas()

# Validação separada por aluno (RA) — evita o mesmo aluno em treino e val
gss = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
tr_idx, val_idx = next(gss.split(train_full, groups=train_full["RA"]))
train, val = train_full.iloc[tr_idx], train_full.iloc[val_idx]

X_train, y_train = train[FEATURES], train["target_ipv_alto"]
X_val,   y_val   = val[FEATURES],   val["target_ipv_alto"]
X_test,  y_test  = test[FEATURES],  test["target_ipv_alto"]
print(f"Treino {X_train.shape} | Val {X_val.shape} | Teste {X_test.shape}")

# COMMAND ----------
# MAGIC %md ### B.1 Baseline — DummyClassifier

# COMMAND ----------

with mlflow.start_run(run_name="baseline_dummy") as run_base:
    baseline = Pipeline([("pre", build_preprocessor()),
                         ("clf", DummyClassifier(strategy="most_frequent", random_state=42))])
    baseline.fit(X_train, y_train)
    metrics_dummy = evaluate(y_val, baseline.predict(X_val), baseline.predict_proba(X_val)[:, 1])
    mlflow.log_params({"model": "DummyClassifier", "strategy": "most_frequent"})
    mlflow.log_metrics(metrics_dummy)
    mlflow.sklearn.log_model(baseline, "model", input_example=X_val.head(3))
    print("Baseline Dummy:", metrics_dummy)

# COMMAND ----------
# MAGIC %md ### B.2 Candidato — GradientBoosting

# COMMAND ----------

params = {"n_estimators": 200, "max_depth": 3, "learning_rate": 0.05, "random_state": 42}

with mlflow.start_run(run_name="gradient_boosting") as run_cand:
    candidate = Pipeline([("pre", build_preprocessor()),
                          ("clf", GradientBoostingClassifier(**params))])
    candidate.fit(X_train, y_train)
    metrics_cand = evaluate(y_val, candidate.predict(X_val), candidate.predict_proba(X_val)[:, 1])
    mlflow.log_params(params)
    mlflow.log_metrics(metrics_cand)
    mlflow.sklearn.log_model(candidate, "model", input_example=X_val.head(3))

    feat_imp = pd.Series(candidate.named_steps["clf"].feature_importances_,
                         index=FEATURES).sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(8, 5))
    feat_imp.plot(kind="bar", ax=ax, color="#3498db", edgecolor="black")
    ax.set_title("Feature Importance — Triagem IPV"); plt.tight_layout()
    mlflow.log_figure(fig, "feature_importance.png"); plt.show()

    candidate_run_id = run_cand.info.run_id
    print("Candidato GBM:", metrics_cand)
    print(classification_report(y_val, candidate.predict(X_val),
                                target_names=["IPV baixo", "IPV alto"]))

# COMMAND ----------
# MAGIC %md ### B.3 Quality Gate (relativo — supera Dummy + piso AUC)

# COMMAND ----------

MIN_AUC = 0.70
checks = {
    f"AUC >= {MIN_AUC} (piso)":         metrics_cand["roc_auc"] >= MIN_AUC,
    "supera Dummy (AUC e F1)":          metrics_cand["roc_auc"] > metrics_dummy["roc_auc"] and metrics_cand["f1"] >= metrics_dummy["f1"],
}
approved = all(checks.values())

print("=" * 55)
print("QUALITY GATE (modelo de triagem)")
print(f"  Dummy     — AUC {metrics_dummy['roc_auc']} | F1 {metrics_dummy['f1']}")
print(f"  Candidato — AUC {metrics_cand['roc_auc']} | F1 {metrics_cand['f1']}")
for criterio, ok in checks.items():
    print(f"  [{'OK ' if ok else 'X  '}] {criterio}")

PROMOTED_RUN_ID = candidate_run_id if approved else None
print("\n" + ("✅ APROVADO." if approved else "❌ REPROVADO."))
print("Nota: modelo é TRIAGEM descritiva (circularidade assumida), não previsão.")
print(f"Run promovido: {PROMOTED_RUN_ID}")

# COMMAND ----------
# MAGIC %md ### B.4 Avaliação final no teste 2025

# COMMAND ----------

if PROMOTED_RUN_ID:
    y_pred_test  = candidate.predict(X_test)
    y_proba_test = candidate.predict_proba(X_test)[:, 1]
    print("Teste 2025:", evaluate(y_test, y_pred_test, y_proba_test))
    print(classification_report(y_test, y_pred_test, target_names=["IPV baixo", "IPV alto"]))
    fig, ax = plt.subplots(figsize=(5, 4))
    ConfusionMatrixDisplay.from_predictions(y_test, y_pred_test,
        display_labels=["IPV baixo", "IPV alto"], ax=ax, colorbar=False)
    plt.title("Matriz de Confusão — Teste 2025"); plt.tight_layout(); plt.show()

print(f"\nRun ID para registro (Notebook 03): {PROMOTED_RUN_ID}")
