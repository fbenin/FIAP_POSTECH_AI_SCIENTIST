# Plano de Monitoramento

## Métricas operacionais (após deploy)

| Métrica | Verificação | Alerta |
|---|---|---|
| F1-score (novos dados) | Mensal | < 0.60 |
| % predições positivas | Semanal | Variação > 15 pp vs baseline |
| Taxa de inputs inválidos | Diária | > 5% das requisições |
| Cobertura (IPP não nulo) | Por ciclo | < 70% dos alunos com IPP |

## Drift de dados

**Detecção sugerida:**
1. Calcular estatísticas descritivas (média, desvio) das features por ano
2. Comparar com as estatísticas do conjunto de treino
3. Alertar se qualquer feature desviar > 2 desvios padrão do treino

**Ferramenta:** Tabela `pm_predictions_log` no Delta Lake — permite queries históricas.

## Retreinamento

Retreinar o modelo quando:
- Performance cair abaixo do quality gate por 2 ciclos consecutivos
- Mudança metodológica na coleta de indicadores (ex: 2025 mudou estrutura de Fases)
- Novo ano letivo com > 500 novos registros disponíveis

## Privacidade e segurança

- Tabela `pm_predictions_log` com acesso restrito a equipe pedagógica
- Logs não devem conter nomes ou dados identificáveis além do RA
- Retenção de logs: 3 anos para análise longitudinal, depois anonimizar

## Limitações documentadas

- Modelo treinado com 4 anos de dados (~3.900 registros) — dataset pequeno
- IPP ausente em 2022 (~860 registros com IPP nulo)
- Mudança de fases em 2025 reduz comparabilidade histórica
- Sem validação por especialistas pedagógicos (necessária antes de uso real)
