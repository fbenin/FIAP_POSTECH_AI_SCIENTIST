# Databricks notebook source
# MAGIC %md
# MAGIC # Notebook 01 — Qualidade de Dados e Features
# MAGIC **Projeto:** Passos Mágicos
# MAGIC
# MAGIC Este notebook prepara DOIS conjuntos, para dois objetivos distintos
# MAGIC (ver `docs/architecture.md`):
# MAGIC
# MAGIC 1. **Análise (longitudinal):** pares aluno-ano `(t → t+1)` usados para
# MAGIC    demonstrar que prever o IPV do ano seguinte NÃO é aprendível.
# MAGIC 2. **Deploy (mesmo ano):** `target_ipv_alto` = IPV(t) >= 7 — o modelo de
# MAGIC    TRIAGEM descritiva que será registrado e servido.
# MAGIC
# MAGIC **Fonte:** tabela `workspace.default.passos_magicos_final`

# COMMAND ----------

%pip install seaborn --quiet

# COMMAND ----------

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

IPV_HIGH = 7.0
FEATURES = ["Idade", "Ano_ingresso", "IAA", "IEG", "IPS", "IPP",
            "IDA", "IAN", "Defasagem", "Fase", "Gênero"]

# COMMAND ----------
# MAGIC %md ## 1. Ingestão

# COMMAND ----------

df_spark = spark.read.table("workspace.default.passos_magicos_final")
df = df_spark.toPandas()
# Delta não aceita espaços em nomes de coluna — padroniza na ingestão
df = df.rename(columns={c: c.replace(" ", "_") for c in df.columns if " " in c})
print(f"Shape: {df.shape} | alunos únicos: {df['RA'].nunique()}")
display(df_spark.limit(5))

# COMMAND ----------
# MAGIC %md ## 2. Verificações de qualidade

# COMMAND ----------

print("=== Tipos ===\n", df.dtypes)
print(f"\nDuplicatas (RA+ANO): {df.duplicated(subset=['RA','ANO']).sum()}")
null_pct = (df.isnull().mean()*100).round(1).sort_values(ascending=False)
print("\nNulos por coluna (%):\n", null_pct[null_pct > 0])

print("\nValores fora de faixa (0–10):")
for col in ["IAA","IEG","IPS","IPP","IDA","IAN","IPV"]:
    out = df[(df[col] < 0) | (df[col] > 10)][col].count()
    print(f"  {col}: {'OK' if out == 0 else f'{out} fora'}")

# COMMAND ----------
# MAGIC %md ## 3. Distribuição do alvo (mesmo ano) e EDA

# COMMAND ----------

print("% target_ipv_alto por ano:")
print(df.groupby("ANO")["target_ipv_alto"].mean().round(3))
print("\nAtenção: 2023 é anômalo (~88% positivos) — documentado como viés.")

feat_num = ["IAA","IEG","IPS","IPP","IDA","IAN","Defasagem","Idade"]
fig, axes = plt.subplots(2, 4, figsize=(16, 8)); axes = axes.flatten()
for i, col in enumerate(feat_num):
    df.boxplot(column=col, by="target_ipv_alto", ax=axes[i]); axes[i].set_title(col)
plt.suptitle("Features por target (mesmo ano)"); plt.tight_layout(); plt.show()

# COMMAND ----------
# MAGIC %md ## 4. ANÁLISE — pares longitudinais (por que NÃO prevemos o ano seguinte)

# COMMAND ----------

current = df[["RA","ANO","IPV"]+FEATURES].rename(columns={"ANO":"ANO_t","IPV":"IPV_t"})
current["ANO_next"] = current["ANO_t"] + 1
nxt = df[["RA","ANO","IPV"]].rename(columns={"ANO":"ANO_next","IPV":"IPV_next"})
pairs = current.merge(nxt, on=["RA","ANO_next"], how="inner")
pairs["target_atual"] = (pairs["IPV_t"]   >= IPV_HIGH).astype(int)
pairs["target_next"]  = (pairs["IPV_next"] >= IPV_HIGH).astype(int)

ind = ["IAA","IEG","IPS","IPP","IDA","IAN"]
print(f"Pares (t→t+1): {len(pairs)}")
print("\nCorrelação indicador(t) vs IPV MESMO ano (circular):")
print(df[ind].corrwith(df["IPV"]).round(3))
print("\nCorrelação indicador(t) vs IPV ANO SEGUINTE (quase nula → não previsível):")
print(pairs[ind].corrwith(pairs["IPV_next"]).round(3))

# COMMAND ----------
# MAGIC %md ## 5. Salva tabelas Delta

# COMMAND ----------

# Deploy (mesmo ano): treino < 2025, teste 2025
cur_train = df[df["ANO"] < 2025].copy()
cur_test  = df[df["ANO"] == 2025].copy()
# Análise (longitudinal)
pair_train = pairs[pairs["ANO_next"] < 2025].copy()
pair_test  = pairs[pairs["ANO_next"] == 2025].copy()

for name, subset in [("cur_train", cur_train), ("cur_test", cur_test),
                     ("pairs_train", pair_train), ("pairs_test", pair_test)]:
    spark.createDataFrame(subset).write.format("delta").mode("overwrite") \
        .saveAsTable(f"workspace.default.pm_{name}")
    print(f"pm_{name}: {len(subset)} linhas")

print("\nNotebook 01 concluído.")
