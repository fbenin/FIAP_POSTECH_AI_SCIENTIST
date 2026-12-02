# Arquitetura da Solução

## Visão geral

```
CSV (Mac) → Databricks Upload → Delta Table (raw)
                                       ↓
                            Notebook 01: Qualidade + Pares longitudinais
                                       ↓
                   Delta Tables: pm_pairs_train / pm_pairs_test
                                       ↓
                          Notebook 02: Treino + MLflow
             Baselines (Dummy + Persistência) vs Candidato (GBM)
                                       ↓
                   Quality Gate RELATIVO (supera baselines + piso AUC)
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
| Modelos | scikit-learn (Dummy + Persistência + GradientBoosting) |
| Repositório | GitHub |

## Decisão de target — e por que é LONGITUDINAL

**Target:** `target_next` = 1 se o IPV do aluno no **ano seguinte (t+1)** for >= 7.
**Unidade de análise:** par aluno-ano `(RA, ano t)` em que o ano `t+1` também existe.
**Features:** indicadores do **ano atual (t)**.

### Por que NÃO prever o IPV do mesmo ano (decisão corrigida)

A primeira versão previa o IPV do *mesmo ano* a partir de IAA, IEG, IPS, IPP,
IDA, IAN. Isso foi **descartado** por dois motivos — ambos diretamente ligados
ao que o enunciado do Datathon exige (box da pág. 3 e pergunta 2, "momento da
previsão"):

1. **Não há um "momento da previsão" real.** IPV e os demais indicadores são
   todos produzidos na **mesma avaliação anual do PEDE**. No instante em que a
   ONG conheceria IAA/IEG/etc., o IPV daquele ano já estaria calculado — não
   sobra nenhum momento em que as features existam e o alvo ainda não. Usar
   essas features seria usar "variáveis que só seriam conhecidas depois do
   momento em que a previsão seria feita" — exatamente o que o enunciado proíbe.
2. **Circularidade estatística.** Uma regressão linear de IPV sobre os 6
   indicadores do mesmo ano dá **R² ≈ 0.61**: o alvo é em boa parte explicável
   pelas próprias features. A correlação IPV×IPP no mesmo ano é 0.69; IPV×IEG,
   0.54.

### Por que o longitudinal resolve

Prever o IPV de `t+1` a partir dos indicadores de `t` cria um momento de
previsão legítimo (fim do ano letivo → sinaliza quem acompanhar no ano
seguinte) e **quebra a circularidade**: a correlação dos indicadores de `t`
com o IPV de `t+1` cai para **0.09–0.26**. O problema fica mais difícil e
honesto — é o comportamento esperado de uma previsão real.

Viabilidade confirmada nos dados: **1.849 pares** (1.587 alunos, 1.159 deles
com ≥ 2 anos observados) — amostra suficiente.

## Split temporal

Split pelo **ano-alvo** (`ANO_next`):

| Conjunto | Ano-alvo | Pares |
|---|---|---|
| Treino | 2023–2024 | ~1.255 |
| Teste | 2025 | ~594 |

- O **teste é 100% futuro** (prevê 2025), o que sustenta a ausência de
  vazamento temporal.
- A **validação** é separada do treino por **aluno (RA)** via `GroupShuffleSplit`,
  para que um mesmo aluno nunca apareça em treino e validação ao mesmo tempo
  (evita vazamento por estudante — pergunta 6 do enunciado). Não há um 4º ano
  para uma validação temporal pura, e isso está documentado como limitação.

## Quality gate — por que é RELATIVO

O gate absoluto original (`F1>=0.65`, `AUC>=0.70`) **não faz mais sentido**:
com o alvo ~72% positivo, um F1 de 0.65 é quase trivial de atingir chutando a
classe majoritária, e com a previsão honesta o AUC absoluto é naturalmente
modesto. Adotamos um gate **relativo**, que é o que o enunciado pede
("comparando-a com o baseline"):

- supera o **Dummy** (classe majoritária) em AUC e F1; **e**
- supera a **baseline de persistência** (repetir o rótulo do ano atual) em AUC; **e**
- atinge um **piso realista** de AUC (0.60).

Promover o modelo apenas se ele vencer baselines — e não escolher "o de maior
número por conveniência" — é exatamente o critério exigido.

## Features utilizadas (do ano t)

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
| Ano_ingresso | Numérica | Ano de entrada na associação |

**NÃO inclui:** IPV e INDE do ano t (ligados ao alvo), RA (identificador direto).

## Nota sobre nomes de coluna

O CSV bruto traz `Ano ingresso` com espaço, que o Delta Lake rejeita. A coluna é
renomeada para `Ano_ingresso` **na ingestão** (Notebook 01 e `data.normalize_columns`),
de modo que todo o pipeline — `src/`, notebooks e testes — usa o nome único
`Ano_ingresso`.

