# Databricks notebook source
# MAGIC %md
# MAGIC # Notebook 03 — Registro, Deploy e Inferência (Longitudinal)
# MAGIC Registra o modelo aprovado no MLflow Model Registry e demonstra inferência.
# MAGIC O modelo estima a probabilidade de IPV alto no PRÓXIMO ano a partir dos
# MAGIC indicadores do ano atual.

# COMMAND ----------

import mlflow
import mlflow.sklearn
import pandas as pd
import json

MODEL_NAME      = "passos-magicos-ipv-classifier"
_user = spark.sql("SELECT current_user()").collect()[0][0]
EXPERIMENT_NAME = f"/Users/{_user}/passos-magicos-experiment"

# Cole aqui o run_id impresso no Notebook 02
PROMOTED_RUN_ID = ""  # <-- preencha após rodar o Notebook 02

# COMMAND ----------
# MAGIC %md ## 1. Registra o modelo no Model Registry

# COMMAND ----------

model_uri = f"runs:/{PROMOTED_RUN_ID}/model"
result = mlflow.register_model(model_uri=model_uri, name=MODEL_NAME)

print(f"Modelo registrado: {MODEL_NAME}")
print(f"Versão:            {result.version}")
print(f"Status:            {result.status}")

# COMMAND ----------
# MAGIC %md ## 2. Adiciona descrição e transita para 'Champion'

# COMMAND ----------

from mlflow.tracking import MlflowClient
client = MlflowClient()

client.update_registered_model(
    name=MODEL_NAME,
    description=(
        "Estima se um aluno da Passos Mágicos terá IPV alto (ponto de virada >= 7) "
        "no PRÓXIMO ano letivo, a partir dos indicadores do ano atual "
        "(IAA, IEG, IPS, IPP, IDA, IAN, Fase, Idade, Defasagem, Gênero, Ano_ingresso). "
        "GradientBoosting. Quality gate relativo: supera baselines Dummy e Persistência."
    )
)

client.set_registered_model_alias(MODEL_NAME, "champion", result.version)
print(f"Alias 'champion' apontado para versão {result.version}")

# COMMAND ----------
# MAGIC %md ## 3. Carrega o modelo e demonstra inferência — entrada válida

# COMMAND ----------

model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}@champion")

# Entrada válida — aluno hipotético (indicadores do ano ATUAL)
entrada_valida = pd.DataFrame([{
    "Idade": 14, "Ano_ingresso": 2020, "IAA": 7.5, "IEG": 8.2,
    "IPS": 7.0, "IPP": 7.5, "IDA": 7.8, "IAN": 10.0, "Defasagem": 0,
    "Fase": "5", "Gênero": "Menino",
}])

pred   = int(model.predict(entrada_valida)[0])
proba  = float(model.predict_proba(entrada_valida)[0][1])
label  = ("IPV alto no próximo ano (trajetória de ponto de virada)" if pred == 1
          else "IPV baixo no próximo ano (acompanhamento recomendado)")

print("=== INFERÊNCIA — Entrada Válida ===")
print(entrada_valida.to_string())
print(f"\nPrevisão:    {pred} — {label}")
print(f"Probabilidade de IPV alto no próximo ano: {proba:.1%}")
print("\n⚠️  Previsão para o PRÓXIMO ano e sinal de apoio pedagógico.")
print("    Não substitui a avaliação profissional da equipe.")

# COMMAND ----------
# MAGIC %md ## 4. Teste de entrada inválida (tratamento de erro)

# COMMAND ----------

REQUIRED_COLS = ["Idade", "Ano_ingresso", "IAA", "IEG", "IPS", "IPP",
                 "IDA", "IAN", "Defasagem", "Fase", "Gênero"]

def safe_predict(data: dict):
    missing = [c for c in REQUIRED_COLS if c not in data]
    if missing:
        return {"error": f"Campos obrigatórios ausentes: {missing}"}
    for col in REQUIRED_COLS[:-2]:  # numéricas
        try:
            float(data[col])
        except (ValueError, TypeError):
            return {"error": f"Valor inválido para '{col}': deve ser numérico."}
    df = pd.DataFrame([data])[REQUIRED_COLS]
    pred  = int(model.predict(df)[0])
    proba = float(model.predict_proba(df)[0][1])
    return {"prediction": pred, "probability_ipv_alto": round(proba, 3),
            "label": "IPV alto" if pred == 1 else "IPV baixo"}

# Teste com campo ausente
print("=== Entrada sem 'IAA' ===")
print(safe_predict({"Idade": 14, "Gênero": "Menino"}))

# Teste com valor não-numérico
print("\n=== Entrada com IEG inválido ===")
print(safe_predict({**entrada_valida.iloc[0].to_dict(), "IEG": "alto"}))

# COMMAND ----------
# MAGIC %md ## 5. Log de previsões para monitoramento

# COMMAND ----------

# Carrega teste e registra predições para monitoramento futuro
test  = spark.read.table("workspace.default.pm_pairs_test").toPandas()
FEAT  = REQUIRED_COLS

X_test = test[FEAT]
preds  = model.predict(X_test)
probas = model.predict_proba(X_test)[:, 1]

monitor_df = test[["RA", "ANO_t", "ANO_next", "target_next"]].copy()
monitor_df["pred"]           = preds
monitor_df["proba_ipv_alto"] = probas.round(3)
monitor_df["acerto"]         = (monitor_df["pred"] == monitor_df["target_next"]).astype(int)
monitor_df["run_id"]         = PROMOTED_RUN_ID
monitor_df["modelo_versao"]  = result.version

spark.createDataFrame(monitor_df).write.format("delta").mode("overwrite") \
    .saveAsTable("workspace.default.pm_predictions_log")

acc = monitor_df["acerto"].mean()
print(f"Predições salvas em workspace.default.pm_predictions_log")
print(f"Acurácia no teste: {acc:.1%}")
print(f"\nNotebook 03 concluído — modelo '{MODEL_NAME}' v{result.version} em produção.")
