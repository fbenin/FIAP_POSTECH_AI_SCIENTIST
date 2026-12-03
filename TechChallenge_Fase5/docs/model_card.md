# Model Card — Passos Mágicos IPV Classifier

## Descrição

Classificador de **triagem descritiva**: a partir dos indicadores do ano atual
de um aluno da Associação Passos Mágicos, consolida um flag de IPV alto/baixo
(ponto de virada >= 7) para apoiar a priorização de acompanhamento.

**Não é previsão de futuro.** A previsão prospectiva (IPV do ano seguinte) foi
avaliada e descartada por não ser aprendível com estes dados (AUC ~0.5 no teste);
ver `architecture.md`. O modelo também não traz informação nova além do próprio
IPV (circularidade assumida) — seu valor é operacional e de demonstração do ciclo
MLOps.

## Uso pretendido

**Para:** Equipe pedagógica da Associação Passos Mágicos  
**Finalidade:** Triagem/priorização de alunos que podem precisar de acompanhamento  
**Momento:** Após a consolidação dos indicadores PEDE do ciclo atual

## Uso fora do escopo

- **NÃO deve** ser usado como único critério para decisões sobre um aluno
- **NÃO deve** ser interpretado como previsão do futuro do aluno
- **NÃO deve** substituir avaliação profissional de educadores e psicólogos
- **NÃO deve** ser apresentado ao aluno ou responsável como rótulo definitivo

## Performance

| Conjunto | Métrica | Valor |
|---|---|---|
| Teste 2025 (triagem) | F1 / ROC-AUC | ver Notebook 02 (alto — reflete circularidade) |
| Teste 2025 (longitudinal) | ROC-AUC | ~0.5 — documenta que o futuro não é previsível |

## Vieses e limitações conhecidos

- **Circularidade:** o alvo (IPV) correlaciona-se com os próprios indicadores de entrada
- Dados apenas de alunos já na associação → não generaliza para outras populações
- 2022 não possui IPP → imputado com mediana
- Ano 2023 anômalo (~88% positivos) vs ~65% nos demais
- Gênero é atributo sensível — presente, mas de baixa importância; monitorar para evitar uso como atalho

## Privacidade

- Dados contêm RA (identificador anonimizado) — não usar em produção sem controle de acesso
- Nenhum nome ou dado diretamente identificável deve ser exposto na interface de consumo
- Predições devem ser armazenadas com controle de acesso restrito

## Versão

Registrada no MLflow Model Registry como `passos-magicos-ipv-classifier`.
