# Relatório técnico — Projeto A3 FinTech Analytics

**UniFG — Matemática Computacional Aplicada (2026.2)**  
**Professor:** Ciro Chaves  
**Execução individual:** RA 1012613085

## 1. Semente e objetivos

O projeto audita os dados simulados de uma FinTech em quatro etapas. Para uma equipe de uma pessoa, Seq é a soma de um único RA: 1012613085.

- CONFIG_BASE = Seq mod 256 = 221 = 0xDD.
- CONFIG_COMPLIANCE = CONFIG_BASE AND 0x0F = 13 = 0x0D.
- Os três CSVs de entrada coincidem integralmente com os DataFrames produzidos pelo gerador fornecido para essa semente.
- O script preserva os CSVs originais e salva os resultados em arquivos separados.

## 2. Etapa 1 — Álgebra booleana e conjuntos

### 1.1 Nibble inferior e divergência

O registrador de 1 byte é convertido de hexadecimal para inteiro. O AND com 0x0F (00001111) zera os bits de roteamento 7 a 4, mantendo as travas de segurança 3 a 0. O XOR entre o nibble observado e o de referência (1101) resulta em zero quando coincidem e em valor positivo quando há divergência. Exemplo: 0xAD AND 0x0F = 0x0D; 0x0D XOR 0x0D = 0.

| Diagnóstico | Registros |
|---|---:|
| Íntegros | 3 |
| Acesso violado | 92 |
| Total | 95 |

![Auditoria](graficos/auditoria_dispositivos.png)

### 1.2 Fazenda de dispositivos

O CSV real registra um vínculo por aparelho; não contém histórico de sessões. Há zero aparelhos vinculados a mais de uma conta nesse arquivo isolado. Ao agrupar as transações por `id_device` e calcular o conjunto de remetentes distintos, os 95 aparelhos apresentam múltiplos remetentes. Unindo esses remetentes ao vínculo de autenticação original, também se identificam 95 aparelhos compartilhados. Os três resultados são apresentados separadamente.

O cruzamento transacional é evidência complementar de reutilização, e não comprova por si só que os acessos ocorreram em sessões distintas ou que as contas são de titulares diferentes.

Tabelas: [uso em transações](resultados/dispositivos_compartilhados.csv), [vínculos registrados](resultados/dispositivos_compartilhados_autenticacao.csv) e [consolidado](resultados/dispositivos_compartilhados_consolidado.csv).

## 3. Etapa 2 — Álgebra relacional

### 2.1 Cenários de consolidação

| Cenário | Join | Linhas |
|---|---|---:|
| Estrito | Inner join de transações com contas pela chave do remetente | 1.455 |
| Preservador | Left join das transações com o cadastro | 1.500 |
| Diferença | Remetentes sem registro no cadastro | 45 |

Os atributos cadastrais ficam nulos nas movimentações órfãs da visão preservadora. Como o CSV não especifica um campo booleano de atividade nem regra para `status_conta_hex`, usa-se a presença no cadastro como hipótese de homologação.

### 2.2 Contas fantasma e operações irregulares

Defina KA como o conjunto de contas cadastradas. Uma operação é irregular quando a origem ou o destino está fora de KA. O teste é vetorizado com `isin` e operadores booleanos.

- Identificadores: CTA_8801, CTA_8802, CTA_8803, CTA_8804, CTA_8805 e CTA_8806 (todos remetentes; nenhum destino ausente nesta base).
- Total: 45 transferências, somando **R$ 41.997,98**.

### 2.3 Prova numérica da diferença simétrica

Seja KB o conjunto de contas remetentes únicas.

| Conjunto | Cardinalidade |
|---|---:|
| KA (cadastro) | 120 |
| KB (remetentes) | 106 |
| KA − KB (ociosas) | 20 |
| KB − KA (remetentes clandestinos) | 6 |
| KA ∩ KB (interseção) | 100 |
| KA ∪ KB (união) | 126 |
| KA △ KB (diferença simétrica) | 26 |

Pela união disjunta das diferenças: 20 + 6 = 26.  
Pela identidade solicitada: **|KA △ KB| = |KA ∪ KB| − |KA ∩ KB| = 126 − 100 = 26.**

As contas ociosas são CTA_1100 a CTA_1119. As seis clandestinas são as contas fantasma acima. Todos os membros e cardinalidades constam em [conjuntos_contas.csv](resultados/conjuntos_contas.csv).

## 4. Etapa 3 — Contagem, probabilidade e estatística

### 3.1 Espaço combinatório

As 1.455 transações válidas têm origem e destino cadastrados. Acima_Limite = valor > limite_operacional (campo real do CSV). Usando o princípio multiplicativo:

**4 tipos × 4 regiões × 3 faixas horárias × 2 estados = 96 perfis.** Destes, 77 têm frequência positiva e 19 têm frequência zero. A grade completa e as lacunas são obtidas por groupby e reindexação do produto cartesiano.

### 3.2 Probabilidade composta

A matriz de contingência normalizada por linha calcula P(alerta_fraude = 1 | faixa_horaria, tipo_conta). O perfil Madrugada / PJ_MEI tem a maior probabilidade empírica: 38 alertas em 64 transações = **59,375%**.

![Probabilidade condicional](graficos/probabilidade_condicional.png)

Isso representa alertas no cenário simulado, não a proporção comprovada de fraudes.

### 3.3 Estatística regional

Valores monetários em reais, com arredondamento de duas casas; desvio padrão amostral.

| Região | N | Média | Mediana | Desvio padrão | Máximo | Diferença absoluta |
|---|---:|---:|---:|---:|---:|---:|
| Centro-Oeste | 203 | 7.765,26 | 514,77 | 27.857,04 | 169.109,95 | 7.250,49 |
| Nordeste | 499 | 9.280,83 | 496,00 | 32.145,80 | 179.876,02 | 8.784,83 |
| Sudeste | 518 | 7.829,18 | 474,71 | 30.020,52 | 179.729,88 | 7.354,47 |
| Sul | 235 | 6.473,89 | 539,01 | 21.971,35 | 165.958,43 | 5.934,88 |

O Nordeste apresenta a maior diferença absoluta entre média e mediana, o que indica maior distorção por valores elevados segundo esse critério. O arquivo regional conserva a precisão dos cálculos.

**Pendência:** o guia (p. 3) exige `codd_retro_idx`, mas não especifica a sua fórmula. A coluna é nula e acompanhada de status de pendência. Solicitar definição ao professor antes de preenchê-la.

## 5. Etapa 4 — Dígrafo e relações binárias

Os 10 vértices são CTA_1000 a CTA_1009, núcleo especificado no gerador. A matriz de adjacência booleana M contém 1 se existe uma transferência da linha para a coluna, e zero caso contrário.

- **Diagonal:** CTA_1004 e CTA_1005 violam a irreflexividade por autotransferência.
- **Reciprocidade:** CTA_1000 ↔ CTA_1001 e CTA_1002 ↔ CTA_1003 violam a antissimetria.
- **Triangulação:** CTA_1006 → CTA_1007 → CTA_1008 → CTA_1006. Com B = M sem os autolaços, traço(B³) = 3, portanto existe um ciclo simples de três vértices, e fechamento_tc = 1. Cada ciclo foi contado uma só vez na lista de ciclos. O guia não fornece fórmula adicional para o critério nomeado Tarjan-Codd.

![Dígrafo](graficos/grafo_direcionado.png)

A matriz está em [matriz_adjacencia.csv](resultados/matriz_adjacencia.csv).

## 6. Conclusão e limites

O pipeline verificou os dados da semente individual, identificou divergências de segurança, operações órfãs, lacunas combinatórias e padrões de fluxo dirigidos. Os resultados são reproduzíveis no script e no notebook. A interpretação de contas ativas, o compartilhamento de aparelhos e a fórmula de Codd devem ser confirmados com o professor, pois o guia e os CSVs têm especificações diferentes. Os achados são sinais de risco em dados simulados.

## 7. Roteiro para defesa individual (5–7 minutos)

1. **30 segundos:** objetivo, RA individual e semente.
2. **40 segundos:** comprovar correspondência dos três CSVs e constantes hexadecimais.
3. **1 minuto:** AND, XOR e os dois tipos de evidência de compartilhamento.
4. **1 minuto:** joins, contas fantasma, montante e prova da diferença simétrica.
5. **1 minuto:** princípio multiplicativo, maior probabilidade condicional e distorção regional.
6. **1 minuto:** matriz, diagonal, pares recíprocos e triangulação.
7. **30 segundos:** explicar limitações e reproduzir os resultados com o notebook.

**Referência:** Guia oficial do Projeto A3 — FinTech Analytics, UniFG, professor Ciro Chaves, pp. 1–4, e gerador/dados fornecidos.
