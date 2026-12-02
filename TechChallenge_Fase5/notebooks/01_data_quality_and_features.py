# Databricks notebook source
# MAGIC %md
# MAGIC # Notebook 01 — Qualidade de Dados e Features (Longitudinal)
# MAGIC **Projeto:** Passos Mágicos — Previsão de IPV Alto no PRÓXIMO ano
# MAGIC **Unidade de análise:** par aluno-ano (RA, ano t) com ano t+1 existente
# MAGIC **Target:** `target_next` = 1 se IPV(t+1) >= 7
# MAGIC **Fonte:** tabela `workspace.default.passos_magicos_final`
# MAGIC
# MAGIC Por que longitudinal? Ver `docs/architecture.md`. Em resumo: IPV e os
# MAGIC demais indicadores são medidos na MESMA avaliação anual do PEDE — prever
# MAGIC o IPV do mesmo ano a partir dos outros indicadores não tem um "momento da
# MAGIC previsão" real e é circular. Prever o ano SEGUINTE resolve isso.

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

# Delta Lake não aceita espaços em nomes de coluna — padroniza já na ingestão
df = df.rename(columns={c: c.replace(" ", "_") for c in df.columns if " " in c})
print(f"Shape bruto: {df.shape} | alunos únicos: {df['RA'].nunique()}")
display(df_spark.limit(5))

# COMMAND ----------
# MAGIC %md ## 2. Verificações de qualidade

# COMMAND ----------

print("=== Tipos de dado ===")
print(df.dtypes)
print(f"\n=== Duplicatas (RA + ANO) ===")
print(f"Duplicatas: {df.duplicated(subset=['RA', 'ANO']).sum()}")

print(f"\n=== Nulos por coluna (%) ===")
null_pct = (df.isnull().mean() * 100).round(1).sort_values(ascending=False)
print(null_pct[null_pct > 0])

indicadores = ["IAA", "IEG", "IPS", "IPP", "IDA", "IAN", "IPV"]
print("\n=== Valores fora de faixa (0–10) ===")
for col in indicadores:
    if col in df.columns:
        out = df[(df[col] < 0) | (df[col] > 10)][col].count()
        print(f"  {col}: {'OK' if out == 0 else f'{out} fora de faixa'}")

# COMMAND ----------
# MAGIC %md ## 3. Estrutura de painel (quantos alunos repetem ao longo dos anos)

# COMMAND ----------

anos_por_aluno = df.groupby("RA")["ANO"].nunique().value_counts().sort_index()
print("Distribuição de #anos observados por aluno:")
print(anos_por_aluno)
print(f"\nAlunos com >= 2 anos (geram pelo menos 1 par): "
      f"{(df.groupby('RA')['ANO'].nunique() >= 2).sum()}")

# COMMAND ----------
# MAGIC %md ## 4. Construção dos pares longitudinais (ano t → ano t+1)

# COMMAND ----------

current = df[["RA", "ANO", "IPV"] + FEATURES].copy()
current = current.rename(columns={"ANO": "ANO_t", "IPV": "IPV_t"})
current["ANO_next"] = current["ANO_t"] + 1

nxt = df[["RA", "ANO", "IPV"]].rename(columns={"ANO": "ANO_next", "IPV": "IPV_next"})

pairs = current.merge(nxt, on=["RA", "ANO_next"], how="inner")
pairs["target_atual"] = (pairs["IPV_t"] >= IPV_HIGH).astype(int)   # baseline persistência
pairs["target_next"]  = (pairs["IPV_next"] >= IPV_HIGH).astype(int)  # alvo

print(f"Pares construídos: {len(pairs)}")
print(f"Pares por ano-alvo (ANO_next):")
print(pairs["ANO_next"].value_counts().sort_index())

# COMMAND ----------
# MAGIC %md ## 5. Distribuição do target e verificação de leakage

# COMMAND ----------

print(f"% target_next = 1 (global): {pairs['target_next'].mean()*100:.1f}%")
print("\n% por ano-alvo:")
print(pairs.groupby("ANO_next")["target_next"].mean().round(3))

# Evidência de que o longitudinal NÃO é circular: a correlação dos indicadores
# do ano t com o IPV do ano t+1 é muito menor que no mesmo ano.
ind_t = ["IAA", "IEG", "IPS", "IPP", "IDA", "IAN"]
corr_next = pairs[ind_t].corrwith(pairs["IPV_next"]).round(3)
print("\nCorrelação indicador(t) vs IPV(t+1) — deve ser moderada/baixa:")
print(corr_next)

fig, axes = plt.subplots(1, 2, figsize=(12, 4))
pairs["target_next"].value_counts().plot(kind="bar", ax=axes[0],
    color=["#e74c3c", "#2ecc71"], edgecolor="black")
axes[0].set_title("Target (IPV ano seguinte >= 7)")
axes[0].set_xticklabels(["baixo (0)", "alto (1)"], rotation=0)
pairs.groupby("ANO_next")["target_next"].mean().plot(kind="bar", ax=axes[1],
    color="#3498db", edgecolor="black")
axes[1].set_title("% IPV alto por ano-alvo"); axes[1].set_ylim(0, 1)
plt.tight_layout(); plt.show()

# COMMAND ----------
# MAGIC %md ## 6. Split temporal pelo ano-alvo (treino < 2025, teste = 2025)

# COMMAND ----------

train = pairs[pairs["ANO_next"] < 2025].copy()
test  = pairs[pairs["ANO_next"] == 2025].copy()

print(f"Treino (ANO_next 2023–2024): {len(train)} pares | target=1: {train['target_next'].mean()*100:.1f}%")
print(f"Teste  (ANO_next 2025):      {len(test)} pares | target=1: {test['target_next'].mean()*100:.1f}%")
print("\nO teste é 100% futuro — sustenta a ausência de vazamento temporal.")

# COMMAND ----------
# MAGIC %md ## 7. Salva como tabelas Delta

# COMMAND ----------

for name, subset in [("pairs_train", train), ("pairs_test", test)]:
    spark.createDataFrame(subset).write.format("delta").mode("overwrite") \
        .saveAsTable(f"workspace.default.pm_{name}")
    print(f"Tabela workspace.default.pm_{name} salva — {len(subset)} linhas")

print("\nNotebook 01 concluído.")
