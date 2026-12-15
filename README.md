# Projeto A3 — FinTech Analytics (individual)

**Aluno:** RA 1012613085  
**Semente (Seq):** 1012613085  
**Stack:** Python 3, Pandas, NumPy, Matplotlib e NetworkX.

## Estrutura
- `dados/`: os três CSVs originais recebidos do professor, sem alterações.
- `src/gerador_oficial.py`: cópia do gerador fornecido pelo professor.
- `src/analise_fintech.py`: pipeline completo das quatro etapas.
- `notebooks/projeto_a3_fintech.ipynb`: notebook para execução e validação ao vivo.
- `resultados/`: tabelas CSV e resumo JSON gerados pelo pipeline.
- `graficos/`: visualizações da auditoria e do dígrafo.
- `RELATORIO_A3_FinTech_Individual.docx`: relatório técnico.

## Como executar
No terminal, a partir desta pasta:

```bash
python -m pip install -r requirements.txt
python src/analise_fintech.py
```

Ou abra `notebooks/projeto_a3_fintech.ipynb` no Jupyter/Google Colab e execute as células em ordem. O notebook desta entrega já foi executado e contém as saídas registradas. A execução e validação desta versão foram feitas em ambiente Jupyter local; não foi necessário acessar a conta Google do aluno.

## Semente e reprodução
O RA 1012613085 não aparece no mapa oficial de RAs individuais do gerador. A função oficial, portanto, soma o RA informado diretamente, resultando em `Seq = 1012613085`. O gerador foi executado em memória com essa semente e os três DataFrames gerados foram comparados com os CSVs entregues: os três pares são idênticos (`DataFrame.equals == True`). Constantes: `CONFIG_BASE = 0xDD` e `CONFIG_COMPLIANCE = 0x0D`.

## Observações metodológicas importantes
1. O CSV cadastral não possui coluna `status`/`ativo`. Por isso, o join estrito considera homologada a conta cuja chave `id_conta` existe no cadastro. Não foi inventado um status ativo.
2. O CSV de dispositivos contém uma linha por `id_device`, então não demonstra sozinho múltiplas contas por aparelho. O cruzamento com `id_device` e `id_conta_origem` das transações permite mapear quais contas de origem usaram cada aparelho.
3. O guia pede `limite_diario`, mas o CSV real fornece `limite_operacional`; este campo foi usado, sem renomear ou alterar os dados originais.
4. O guia solicita `codd_retro_idx`, mas não apresenta a fórmula. O relatório mostra os valores de média, mediana, desvio, máximo e `|média-mediana|`, deixando `codd_retro_idx` sem cálculo até que o professor forneça a definição. Não foi criada fórmula fictícia.
5. O fechamento `fechamento_tc` é operacionalizado literalmente como existência de ciclo direcionado simples de comprimento 3, `A→B→C→A`, com três vértices distintos.
6. Os nomes de colunas e categorias foram mantidos conforme os CSVs reais, mesmo quando diferem da descrição genérica do guia.

## Entrega e defesa
O projeto contém o código e o notebook para validação. O envio ao GitHub deve ser feito pelo aluno em sua própria conta/repositório. O relatório inclui uma proposta de fala curta para a defesa individual.
