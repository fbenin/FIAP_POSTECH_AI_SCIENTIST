# Arquitetura da Solução

## Visão geral

```
CSV (Mac) → Databricks Upload → Delta Table (raw)
                                       ↓
                            Notebook 01: Qualidade + Split
                                       ↓
                   Delta Tables: pm_train / pm_val / pm_test
                                       ↓
                          Notebook 02: Treino + MLflow
                           Baseline (Dummy) vs Candidato (GBM)
                                       ↓
                              Quality Gate (F1≥0.65, AUC≥0.70)
                                       ↓
                          Notebook 03: Registro + Inferência
                           MLflow Model Registry → "champion"
                                       ↓
                            pm_predictions_log (monitoramento)
```

## Stack

| Camada | Tecnologia |
|---|---|
| Execução | Databricks Free Edition |
| Dados | Delta Lake (Unity Catalog) |
| Rastreamento | MLflow (integrado ao Databricks) |
| Modelos | scikit-learn (Dummy + GradientBoosting) |
| Repositório | GitHub |

## Decisão de target

**Target:** `target_ipv_alto` = 1 se IPV >= 7

**Justificativa:** IPV (Indicador do Ponto de Virada) é avaliado de forma independente
pelos educadores via análise longitudinal — não é derivado matematicamente dos outros
indicadores. Portanto, usar IAA, IEG, IPS, IDA, IAN como features para predizer IPV
não constitui data leakage.

## Split temporal

| Conjunto | Anos | Registros |
|---|---|---|
| Treino | 2022–2023 | ~1.874 |
| Validação | 2024 | ~1.092 |
| Teste | 2025 | ~948 |

Respeita a ordem temporal — evita leakage de informação futura.

## Features utilizadas

| Feature | Tipo | Descrição |
|---|---|---|
| IAA | Numérica | Auto-avaliação do aluno (0–10) |
| IEG | Numérica | Engajamento nas atividades (0–10) |
| IPS | Numérica | Indicador psicossocial (0–10) |
| IPP | Numérica | Indicador psicopedagógico (0–10) |
| IDA | Numérica | Desempenho acadêmico (0–10) |
| IAN | Numérica | Adequação de nível (2.5, 5 ou 10) |
| Fase | Categórica | Fase na associação |
| Idade | Numérica | Idade do aluno |
| Defasagem | Numérica | Fase efetiva − Fase ideal |
| Gênero | Categórica | Gênero informado |
| Ano ingresso | Numérica | Ano de entrada na associação |

**NÃO inclui:** IPV (target), INDE (calculado a partir de IPV), RA (identificador direto).
