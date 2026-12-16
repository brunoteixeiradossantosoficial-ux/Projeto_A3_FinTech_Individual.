# Projeto A3 — FinTech Analytics

**Matemática Computacional Aplicada | UniFG | 2026.2**  
**Projeto individual — RA e semente (Seq): 1012613085**

Pipeline em Python e Pandas para auditoria antifraude: telemetria lógica, integridade cadastral, combinatória, probabilidade, estatística e grafos direcionados. Referência: *Guia do Projeto A3 — FinTech Analytics*, professor Ciro Chaves, requisitos 1.1 a 4.3 (pp. 2–4).

## Estrutura do repositório

| Caminho | Conteúdo |
|---|---|
| `dados/` | Três CSVs originais do professor, sem modificações |
| `src/gerador_oficial.py` | Gerador original |
| `src/analise_fintech.py` | Pipeline completo, dividido em etapas |
| [`notebooks/projeto_a3_fintech.ipynb`](notebooks/projeto_a3_fintech.ipynb) | Notebook com código, resultados e gráficos |
| `resultados/` | Tabelas CSV e resumo JSON recalculáveis |
| `graficos/` | Gráficos de auditoria, probabilidade e dígrafo |
| [Relatório técnico](RELATORIO_A3_FinTech_Individual_RA1012613085.md) | Resultados, metodologia e limitações |

## Executar

No terminal, na raiz do repositório:

```bash
python -m pip install -r requirements.txt
python src/analise_fintech.py
```

Para executar pelo notebook no computador:

```bash
python -m jupyter notebook
```

Abra `notebooks/projeto_a3_fintech.ipynb`, selecione o kernel Python 3 e use **Run All**. O notebook encontra automaticamente a pasta dos dados, valida a semente e recalcula as tabelas e os gráficos. Não é necessário Google Colab.

## Resultados confirmados

| Métrica | Resultado |
|---|---:|
| CONFIG_BASE | 0xDD (221) |
| CONFIG_COMPLIANCE | 0x0D (13) |
| Contas / dispositivos / transações | 120 / 95 / 1.500 |
| Registros íntegros / violados | 3 / 92 |
| Dispositivos com vínculo de autenticação múltiplo no CSV | 0 |
| Aparelhos utilizados por múltiplos remetentes nas transações | 95 |
| Inner join / left join | 1.455 / 1.500 |
| Contas fantasma nas transações | 6 |
| Operações irregulares | 45 |
| Montante irregular | R$ 41.997,98 |
| Diferença simétrica | 26 |
| Perfis possíveis / observados / lacunas | 96 / 77 / 19 |
| Maior probabilidade de alerta (Madrugada, PJ_MEI) | 59,375% (38/64) |
| Região de maior diferença média-mediana | Nordeste |
| Auto-transferências / pares recíprocos / ciclos de 3 vértices | 2 / 2 / 1 |
| fechamento_tc | 1 |

## Compatibilidade com os dados reais

- A semente individual é o próprio RA. Os três CSVs foram comparados com os DataFrames do gerador para essa semente: todos coincidem. O resumo JSON registra hashes SHA-256.
- O CSV de dispositivos chama-se `dispositivos_autenticados.csv` e usa `id_device` em vez de `id_dispositivo`. Não existe histórico de sessões; a análise separa o vínculo registrado, os remetentes por aparelho nas transações e a união dos vínculos. Não se comprova titularidade distinta.
- O cadastro não traz definição de atividade para `status_conta_hex`. Para os joins, homologação significa presença no cadastro. Não se atribui significado aos bits desse campo sem regra oficial.
- O limite real chama-se `limite_operacional`; o alerta é `alerta_fraude`. O universo combinatório usa 4 tipos de conta, 4 regiões, 3 faixas horárias e 2 valores booleanos.
- A fórmula do índice `codd_retro_idx` (requisito 3.3) **não consta do guia**. O valor permanece nulo, com status de pendência explícito. Solicitar ao docente; não foi usada fórmula fictícia.
- `fechamento_tc` representa existência do ciclo simples de 3 vértices indicado no requisito 4.2. A validação algorítmica usa o traço da matriz sem diagonal elevada ao cubo; não se atribui fórmula adicional ao termo Tarjan-Codd.
- São indícios em dados simulados, não provas isoladas de fraude. A comparação definitiva com o gabarito depende da avaliação do professor.

## Grafo do núcleo
![Grafo direcionado](graficos/grafo_direcionado.png)
