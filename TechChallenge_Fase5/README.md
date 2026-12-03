# Passos Mágicos — MLOps Pipeline

Projeto final FIAP Pós Tech AI Scientist — Datathon Fase 5.

Pipeline completo de Machine Learning para apoiar a identificação de alunos que podem precisar de acompanhamento pedagógico adicional na Associação Passos Mágicos.

## Problema

**Achado central:** prever o IPV do **ano seguinte** a partir dos indicadores do ano atual **não é aprendível** com estes dados (AUC ~0.5 no teste 2025; confirmado em classificação, regressão e "queda"). Documentamos isso como a análise principal.

**Modelo entregue (deploy):** classificador de **triagem descritiva** do mesmo ano — `target_ipv_alto` = IPV(t) >= 7 — que consolida os indicadores atuais num flag único para **priorizar acompanhamento**. É assumido como triagem, **não previsão**, e a circularidade (IPV ~ seus próprios indicadores) é reconhecida abertamente.

**Tipo:** classificação binária · **Dados:** PEDE 2022–2025

> Raciocínio completo (por que o futuro não é previsível, por que o mesmo-ano é
> triagem e não previsão, e por que mesmo assim é entregável) em
> [`docs/architecture.md`](docs/architecture.md).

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
01_data_quality_and_features.py  → gera pm_cur_train/test (deploy) e pm_pairs_train/test (análise)
02_train_and_evaluate.py         → análise longitudinal + treino triagem + MLflow, imprime run_id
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
