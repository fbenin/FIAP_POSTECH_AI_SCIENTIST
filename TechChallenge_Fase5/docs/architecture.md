# Arquitetura da Solução

## Visão geral

```
CSV (Mac) → Databricks Upload → Delta Table (raw)
                                       ↓
                 Notebook 01: Qualidade + 2 datasets
          (pm_cur_* para deploy, pm_pairs_* para análise)
                                       ↓
                       Notebook 02: Treino + MLflow
   Parte A: análise longitudinal (prova que prever o futuro falha)
   Parte B: modelo de TRIAGEM (mesmo ano) — Dummy vs GBM + quality gate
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

## A decisão central: o que é — e o que NÃO é — previsível

Investigamos o alvo recomendado pelo enunciado (ponto de virada / IPV) e
chegamos a uma conclusão que virou o eixo do trabalho.

### 1. Prever o IPV do PRÓXIMO ano não é aprendível (achado principal)

Testamos, com split temporal honesto (treino < 2025, teste = 2025), prever o
IPV do ano seguinte a partir dos indicadores do ano atual. Resultado:

| Formulação | Resultado no teste 2025 |
|---|---|
| IPV≥7 t+1 (classificação) | AUC ~0.49–0.55 (acaso) |
| IPV t+1 (regressão) | R² ≈ −0.34 (pior que a média) |
| Queda de IPV em t+1 | AUC ≈ 0.48 |

A correlação dos indicadores do ano `t` com o IPV de `t+1` é ~0.09–0.26 — sinal
praticamente ausente. **Previsão prospectiva não é um alvo defensável com estes
dados.** O enunciado prevê esse caso: *"Se não houver um alvo defensável, a
equipe deverá justificar a limitação e propor uma alternativa supervisionada
viável ou uma abordagem de priorização não preditiva."*

### 2. Por que NÃO prever o IPV do MESMO ano de forma ingênua

IPV e os demais indicadores (IAA, IEG, IPS, IPP, IDA, IAN) são produzidos na
**mesma avaliação anual do PEDE**. Logo:

- **Não há "momento da previsão" real** — quando a ONG conhece os indicadores,
  o IPV daquele ano já existe. Usá-los como features seria usar variáveis
  conhecidas só depois do momento da previsão (proibido pelo enunciado).
- **Circularidade:** uma regressão de IPV sobre os 6 indicadores do mesmo ano
  dá R² ≈ 0.61 — o alvo é em boa parte re-expressão das próprias features.

### 3. O modelo que entregamos: TRIAGEM descritiva do mesmo ano

Dado que (1) o futuro não é previsível e (2) o mesmo-ano é circular, o modelo
registrado/servido é assumido **explicitamente** como uma ferramenta
**descritiva de triagem**, não uma previsão:

- **O que faz:** consolida os indicadores do ano atual num flag único
  (IPV alto/baixo) para **priorizar quem acompanhar**.
- **Honestidade sobre a circularidade:** ele não traz informação preditiva nova
  além do próprio IPV; seu valor é **operacional** (um flag único e auditável) e
  **demonstrar o ciclo MLOps completo** — que é o foco do desafio ("o foco
  principal é o deploy").
- **Uso responsável:** é sinal de apoio, nunca decisão sobre um aluno.

## Datasets e split temporal

| Tabela Delta | Uso | Split |
|---|---|---|
| `pm_cur_train` / `pm_cur_test` | Deploy (triagem, mesmo ano) | treino < 2025 / teste 2025 |
| `pm_pairs_train` / `pm_pairs_test` | Análise (longitudinal t→t+1) | treino < 2025 / teste 2025 |

- O **teste é sempre 2025 (futuro)** — sustenta a ausência de vazamento temporal.
- A **validação** do modelo de triagem é separada do treino por **aluno (RA)**
  via `GroupShuffleSplit` — um mesmo aluno não aparece em treino e validação
  (evita vazamento por estudante, pergunta 6 do enunciado).

## Quality gate — relativo

Gate absoluto arbitrário não faz sentido (alvo ~72% positivo torna F1 alto
trivial). O candidato só é promovido se **superar o baseline Dummy** (AUC e F1)
e atingir um **piso de AUC** — exatamente o "comparando-a com o baseline" do
enunciado. Para o modelo de triagem o gate é facilmente superado (AUC ~0.9);
isso é esperado dada a circularidade e não é apresentado como mérito preditivo.

## Features utilizadas (indicadores + perfil do ano t)

| Feature | Tipo | Descrição |
|---|---|---|
| IAA, IEG, IPS, IPP, IDA, IAN | Numérica | Indicadores PEDE (0–10) |
| Fase | Categórica | Fase na associação |
| Idade | Numérica | Idade do aluno |
| Defasagem | Numérica | Fase efetiva − Fase ideal |
| Gênero | Categórica | Gênero informado |
| Ano_ingresso | Numérica | Ano de entrada na associação |

**NÃO inclui:** IPV e INDE (ligados ao alvo), RA (identificador direto).

## Nota sobre nomes de coluna

O CSV bruto traz `Ano ingresso` com espaço, rejeitado pelo Delta Lake. É
renomeado para `Ano_ingresso` **na ingestão** (Notebook 01 e
`data.normalize_columns`), de modo que `src/`, notebooks e testes usam o nome
único `Ano_ingresso`.
