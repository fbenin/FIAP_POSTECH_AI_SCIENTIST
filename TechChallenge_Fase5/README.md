# Passos Mágicos — MLOps Pipeline

Projeto final FIAP Pós Tech AI Scientist — Datathon Fase 5.

Pipeline completo de Machine Learning para apoiar a identificação de alunos que podem precisar de acompanhamento pedagógico adicional na Associação Passos Mágicos.

## Problema

**Target:** Prever se um aluno terá IPV alto (>= 7) — Indicador do Ponto de Virada — no **ano seguinte** (`target_next`)  
**Tipo:** Classificação binária, **longitudinal** (features do ano `t` → IPV de `t+1`)  
**Unidade:** par aluno-ano `(RA, t)` com `t+1` existente — ~1.849 pares  
**Dados:** PEDE 2022–2025

> **Por que longitudinal?** Prever o IPV do *mesmo* ano a partir dos outros
> indicadores não tem um "momento da previsão" real (todos são medidos na mesma
> avaliação do PEDE) e é circular (R²≈0.61). Prever o ano seguinte cria um
> momento legítimo e quebra o vazamento (correlação cai de ~0.6 para ~0.2).
> Detalhes e o raciocínio completo em [`docs/architecture.md`](docs/architecture.md).

## Estrutura do repositório

```
TechChallenge_Fase5/
├── notebooks/
│   ├── 01_data_quality_and_features.py   # Ingestão, qualidade, split Delta
│   ├── 02_train_and_evaluate.py          # Baseline vs GBM + MLflow + quality gate
│   └── 03_register_and_inference.py      # Registro, deploy, inferência, monitoramento
├── src/
│   ├── data.py       # Validação e carregamento
│   ├── features.py   # Preprocessador + split
│   ├── train.py      # Treino + métricas
│   └── predict.py    # Validação de input + inferência
├── tests/
│   └── test_input_validation.py
├── docs/
│   ├── architecture.md
│   ├── model_card.md
│   └── monitoring_plan.md
├── data/             # Vazio no repo — dados ficam no Databricks
└── requirements.txt
```

## Como reproduzir

### 1. Pré-requisitos

- Conta Databricks Free Edition
- Python 3.11+
- Dataset PEDE (fornecido pela FIAP — não incluso no repo)

### 2. Upload dos dados

No Databricks → Catalog → Add data → Upload `passos_magicos_final.csv`  
Nome da tabela: `workspace.default.passos_magicos_final`

### 3. Conectar GitHub ao Databricks

No Databricks → Workspace → Repos → Add repo → URL deste repositório

### 4. Executar os notebooks em ordem

```
01_data_quality_and_features.py  → gera pm_pairs_train, pm_pairs_test
02_train_and_evaluate.py         → treina, registra no MLflow, imprime run_id
03_register_and_inference.py     → registra no Model Registry, demonstra inferência
```

Copie o `PROMOTED_RUN_ID` impresso no Notebook 02 para o Notebook 03.

### 5. Rodar testes localmente

```bash
pip install -r requirements.txt pytest
python -m pytest tests/ -v
```

## Aviso de uso responsável

As previsões deste modelo são sinais de **apoio pedagógico**, não diagnósticos.  
Não devem ser usadas isoladamente para tomar decisões sobre um aluno.
