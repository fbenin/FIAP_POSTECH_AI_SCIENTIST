# Model Card — Passos Mágicos IPV Classifier

## Descrição

Modelo de classificação binária que estima se um aluno da Associação Passos Mágicos
terá um IPV (Indicador do Ponto de Virada) alto (>= 7) no **ano letivo seguinte**,
a partir dos indicadores do ano atual.

## Uso pretendido

**Para:** Equipe pedagógica da Associação Passos Mágicos  
**Finalidade:** Apoio à identificação de alunos que podem precisar de acompanhamento no próximo ciclo  
**Momento da previsão:** fim do ano letivo `t`, usando os indicadores já consolidados de `t`, para sinalizar a trajetória esperada em `t+1`. As features NÃO incluem o IPV/INDE do ano `t` (ligados ao alvo) — ver `architecture.md` para a justificativa de ausência de vazamento.

## Uso fora do escopo

- **NÃO deve** ser usado como único critério para decisões sobre um aluno
- **NÃO deve** substituir avaliação profissional de educadores e psicólogos
- **NÃO deve** ser apresentado ao aluno ou responsável como rótulo definitivo
- **NÃO deve** ser usado para exclusão ou punição

## Performance (conjunto de teste — ano-alvo 2025)

| Métrica | Valor |
|---|---|
| F1-score | ver Notebook 02 |
| ROC-AUC | ver Notebook 02 |
| Precision | ver Notebook 02 |
| Recall | ver Notebook 02 |

Comparar sempre com as baselines Dummy e Persistência (o modelo só foi promovido
por superá-las — quality gate relativo).

## Vieses e limitações conhecidos

- Previsão longitudinal depende de alunos com ≥ 2 anos observados → não cobre quem entrou há pouco
- Dados apenas de alunos já na associação → não generaliza para outras populações
- 2022 não possui IPP → imputado com mediana
- Ano-alvo 2023 tem ~88% de positivos (anomalia) vs ~65% nos demais → afeta calibração
- Apenas 3 anos-alvo disponíveis → validação separada por aluno (não temporal pura)
- Desequilíbrio de classes (~72% positivo) — atenção ao recall da classe minoritária

## Privacidade

- Dados contêm RA (identificador anonimizado) — não usar em produção sem controle de acesso
- Nenhum nome ou dado diretamente identificável deve ser exposto na interface de consumo
- Predições devem ser armazenadas com controle de acesso restrito

## Versão

Registrada no MLflow Model Registry como `passos-magicos-ipv-classifier`.
