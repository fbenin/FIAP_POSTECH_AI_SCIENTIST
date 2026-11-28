# Databricks notebook source
# MAGIC %md
# MAGIC # Notebook 01 — Qualidade de Dados e Features
# MAGIC **Projeto:** Passos Mágicos — Previsão de IPV Alto
# MAGIC **Target:** `target_ipv_alto` = 1 se IPV >= 7, 0 caso contrário
# MAGIC **Fonte:** tabela `workspace.default.passos_magicos_final`

# COMMAND ----------

%pip install seaborn --quiet

# COMMAND ----------

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# COMMAND ----------
# MAGIC %md ## 1. Ingestão

# COMMAND ----------

df_spark = spark.read.table("workspace.default.passos_magicos_final")
df = df_spark.toPandas()
print(f"Shape: {df.shape}")
display(df_spark.limit(5))

# COMMAND ----------
# MAGIC %md ## 2. Verificações de qualidade

# COMMAND ----------

print("=== Tipos de dado ===")
print(df.dtypes)
print(f"\n=== Duplicatas (RA + ANO) ===")
dups = df.duplicated(subset=["RA", "ANO"]).sum()
print(f"Duplicatas: {dups}")

print(f"\n=== Nulos por coluna (%) ===")
null_pct = (df.isnull().mean() * 100).round(1).sort_values(ascending=False)
print(null_pct[null_pct > 0])

# COMMAND ----------

# Faixas plausíveis (0–10 para indicadores)
indicadores = ["IAA", "IEG", "IPS", "IPP", "IDA", "IAN", "IPV"]
print("=== Valores fora de faixa (0–10) ===")
for col in indicadores:
    if col in df.columns:
        out = df[(df[col] < 0) | (df[col] > 10)][col].count()
        if out:
            print(f"  {col}: {out} valores fora de faixa")
        else:
            print(f"  {col}: OK")

# COMMAND ----------
# MAGIC %md ## 3. Distribuição do target

# COMMAND ----------

print("=== Distribuição do target ===")
print(df["target_ipv_alto"].value_counts())
print(f"\n% IPV alto (target=1): {df['target_ipv_alto'].mean()*100:.1f}%")

fig, axes = plt.subplots(1, 2, figsize=(12, 4))

df["target_ipv_alto"].value_counts().plot(kind="bar", ax=axes[0],
    color=["#e74c3c", "#2ecc71"], edgecolor="black")
axes[0].set_title("Distribuição do Target (IPV >= 7)")
axes[0].set_xticklabels(["IPV baixo (0)", "IPV alto (1)"], rotation=0)
axes[0].set_ylabel("Contagem")

df.groupby("ANO")["target_ipv_alto"].mean().plot(kind="bar", ax=axes[1],
    color="#3498db", edgecolor="black")
axes[1].set_title("% IPV Alto por Ano")
axes[1].set_ylabel("Proporção")
axes[1].set_ylim(0, 1)
plt.tight_layout()
plt.show()

# COMMAND ----------
# MAGIC %md ## 4. Análise exploratória das features

# COMMAND ----------

feat_num = ["IAA", "IEG", "IPS", "IPP", "IDA", "IAN", "Defasagem", "Idade"]
fig, axes = plt.subplots(2, 4, figsize=(16, 8))
axes = axes.flatten()
for i, col in enumerate(feat_num):
    df.boxplot(column=col, by="target_ipv_alto", ax=axes[i])
    axes[i].set_title(col)
    axes[i].set_xlabel("Target (0=baixo, 1=alto)")
plt.suptitle("Distribuição das features por target")
plt.tight_layout()
plt.show()

# COMMAND ----------
# MAGIC %md ## 5. Split temporal (treino / validação / teste)

# COMMAND ----------

train = df[df["ANO"] <= 2023].copy()
val   = df[df["ANO"] == 2024].copy()
test  = df[df["ANO"] == 2025].copy()

# Delta Lake não aceita espaços em nomes de colunas — renomeia antes de salvar
col_map = {c: c.replace(" ", "_") for c in df.columns if " " in c}
if col_map:
    print(f"Renomeando colunas: {col_map}")
    train = train.rename(columns=col_map)
    val   = val.rename(columns=col_map)
    test  = test.rename(columns=col_map)

print(f"Treino  (2022-2023): {len(train)} linhas | target=1: {train['target_ipv_alto'].mean()*100:.1f}%")
print(f"Val     (2024):      {len(val)}  linhas | target=1: {val['target_ipv_alto'].mean()*100:.1f}%")
print(f"Teste   (2025):      {len(test)} linhas | target=1: {test['target_ipv_alto'].mean()*100:.1f}%")

# COMMAND ----------
# MAGIC %md ## 6. Salva como tabelas Delta

# COMMAND ----------

for name, subset in [("train", train), ("val", val), ("test", test)]:
    spark.createDataFrame(subset).write.format("delta").mode("overwrite") \
        .saveAsTable(f"workspace.default.pm_{name}")
    print(f"Tabela workspace.default.pm_{name} salva — {len(subset)} linhas")

print("\nNotebook 01 concluído.")
