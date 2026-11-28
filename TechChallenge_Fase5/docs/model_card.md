# Model Card — Passos Mágicos IPV Classifier

## Descrição

Modelo de classificação binária que estima se um aluno da Associação Passos Mágicos
terá um IPV (Indicador do Ponto de Virada) alto (>= 7) no final do ano letivo.

## Uso pretendido

**Para:** Equipe pedagógica da Associação Passos Mágicos  
**Finalidade:** Apoio à identificação de alunos que podem precisar de acompanhamento  
**Momento:** Durante o ano letivo, quando os indicadores IAA, IEG, IPS, IDA estiverem disponíveis

## Uso fora do escopo

- **NÃO deve** ser usado como único critério para decisões sobre um aluno
- **NÃO deve** substituir avaliação profissional de educadores e psicólogos
- **NÃO deve** ser apresentado ao aluno ou responsável como rótulo definitivo
- **NÃO deve** ser usado para exclusão ou punição

## Performance (conjunto de teste 2025)

| Métrica | Valor |
|---|---|
| F1-score | ver Notebook 02 |
| ROC-AUC | ver Notebook 02 |
| Precision | ver Notebook 02 |
| Recall | ver Notebook 02 |

## Vieses conhecidos

- Dados apenas de alunos já na associação → não generaliza para outras populações
- 2022 não possui IPP → imputado com mediana
- Mudança de fases em 2025 pode afetar comparabilidade com anos anteriores
- Desequilíbrio de classes (~72% IPV alto) — modelo pode ter menor recall na classe minoritária

## Privacidade

- Dados contêm RA (identificador anonimizado) — não usar em produção sem controle de acesso
- Nenhum nome ou dado diretamente identificável deve ser exposto na interface de consumo
- Predições devem ser armazenadas com controle de acesso restrito

## Versão

Registrada no MLflow Model Registry como `passos-magicos-ipv-classifier`.
