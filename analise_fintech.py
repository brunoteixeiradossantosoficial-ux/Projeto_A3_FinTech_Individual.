"""A3 — FinTech Analytics | RA individual 1012613085.
Executar da raiz: python src/analise_fintech.py
Os CSVs originais não são alterados. Os resultados são recalculados a cada execução.
"""

# %% Preparação e reprodutibilidade
from pathlib import Path
import itertools
import json
import sys
import hashlib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import networkx as nx

RA = 1012613085
SEQ = RA
CONFIG_BASE = SEQ % 256
CONFIG_COMPLIANCE = CONFIG_BASE & 0x0F

# Encontra a raiz tanto no script como no notebook (raiz ou notebooks/).
origem = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
ROOT = next((p for p in (origem, *origem.parents) if (p/'dados').is_dir() and
             (p/'src'/'gerador_oficial.py').is_file()), None)
if ROOT is None:
    raise FileNotFoundError('Abra o notebook ou execute o script dentro do projeto extraído.')
DATA, OUT, IMG = ROOT/'dados', ROOT/'resultados', ROOT/'graficos'
OUT.mkdir(exist_ok=True)
IMG.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT/'src'))
from gerador_oficial import gerar_datasets_fintech

nomes_csv = ['contas_clientes.csv', 'dispositivos_autenticados.csv',
             'transacoes_financeiras.csv']
contas, devices, tx = [pd.read_csv(DATA/nome) for nome in nomes_csv]
gerados = gerar_datasets_fintech(SEQ, salvar_csv=False)
validacao = {
    nome: bool(df.equals(gerado))
    for nome, df, gerado in zip(nomes_csv, (contas, devices, tx), gerados[:3])
}
assert all(validacao.values()), 'Os CSVs não coincidem com o gerador para este RA.'
assert gerados[3] == CONFIG_BASE
assert contas.id_conta.is_unique and devices.id_device.is_unique and tx.id_transacao.is_unique
assert tx.alerta_fraude.isin([0, 1]).all()
assert tx.valor.ge(0).all()
sha256 = {nome: hashlib.sha256((DATA/nome).read_bytes()).hexdigest() for nome in nomes_csv}
print(f'RA = Seq = {SEQ}; CONFIG_BASE = 0x{CONFIG_BASE:02X}; CONFIG_COMPLIANCE = 0x{CONFIG_COMPLIANCE:02X}')
print('Validação contra gerador:', validacao)
print(f'Contas: {len(contas)} | Dispositivos: {len(devices)} | Transações: {len(tx)}')

# %% Etapa 1 — Álgebra booleana e conjuntos
# 1.1: AND(0x0F) remove o nibble superior; XOR mede divergências.
devices = devices.copy()
devices['flag_seguranca_hex_int'] = devices.flag_seguranca_hex.map(lambda x: int(str(x), 16))
devices['nibble_dispositivo'] = devices.flag_seguranca_hex_int & 0x0F
devices['nibble_referencia'] = CONFIG_COMPLIANCE & 0x0F
devices['divergencia_xor'] = devices.nibble_dispositivo ^ devices.nibble_referencia
devices['diagnostico'] = np.where(devices.divergencia_xor.eq(0), 'Íntegro', 'Acesso violado')
qtd_integras = int(devices.diagnostico.eq('Íntegro').sum())
qtd_violadas = int(devices.diagnostico.eq('Acesso violado').sum())
# Bits 3 a 0: quais travas divergem da referência (não necessariamente desativadas).
for nome, bit in [('aparelho', 3), ('geolocalizacao', 2), ('biometria', 1), ('token_2fa', 0)]:
    devices[f'diverge_{nome}'] = (devices.divergencia_xor & (1 << bit)).ne(0)

# 1.2: O CSV não contém sessões repetidas. Auditoria literal do vínculo registrado.
def agrupar_aparelhos(pares):
    return (pares.drop_duplicates().groupby('id_device', as_index=False)
            .agg(qtd_contas=('id_conta', 'nunique'),
                 contas=('id_conta', lambda s: ', '.join(sorted(set(s))))))

vinculo = devices[['id_device', 'id_conta']].drop_duplicates()
uso = tx[['id_device', 'id_conta_origem']].rename(columns={'id_conta_origem':'id_conta'})
autenticacao = agrupar_aparelhos(vinculo)
compartilhados_autenticacao = autenticacao.loc[autenticacao.qtd_contas.gt(1)].copy()
# Evidência complementar: remetentes que utilizaram cada aparelho nas transações.
uso_disp = agrupar_aparelhos(uso)
dispositivos_compartilhados = (uso_disp.loc[uso_disp.qtd_contas.gt(1)]
                               .sort_values(['qtd_contas', 'id_device'], ascending=[False, True]))
# Vínculo registrado + remetentes observados; mantém fontes distinguíveis.
consolidado = agrupar_aparelhos(pd.concat([vinculo, uso], ignore_index=True))
consolidado = consolidado.merge(
    devices[['id_device','id_conta']].rename(columns={'id_conta':'conta_autenticada'}),
    on='id_device', how='left', validate='one_to_one')
consolidado = consolidado.merge(
    uso_disp.rename(columns={'qtd_contas':'qtd_contas_transacoes','contas':'contas_transacoes'}),
    on='id_device', how='left', validate='one_to_one')
consolidado['qtd_contas_transacoes'] = consolidado.qtd_contas_transacoes.fillna(0).astype(int)
consolidado = consolidado.loc[consolidado.qtd_contas.gt(1)].sort_values('id_device')
print(f'Íntegros: {qtd_integras} | Violados: {qtd_violadas}')
print(f'Aparelhos com múltiplos vínculos no cadastro de dispositivos: {len(compartilhados_autenticacao)}')
print(f'Aparelhos usados por múltiplos remetentes: {len(dispositivos_compartilhados)}')
print(f'Aparelhos compartilhados no cruzamento consolidado: {len(consolidado)}')

# %% Etapa 2 — Joins e álgebra de conjuntos
# 2.1: não há indicador documentado de atividade; presença no cadastro = homologação.
strict = tx.merge(contas, left_on='id_conta_origem', right_on='id_conta',
                  how='inner', validate='many_to_one')
preservador = tx.merge(contas, left_on='id_conta_origem', right_on='id_conta',
                       how='left', validate='many_to_one', indicator=True)
preservador['remetente_cadastrado'] = preservador['_merge'].eq('both')
KA = set(contas.id_conta)
KB = set(tx.id_conta_origem)
orig_cadastrada = tx.id_conta_origem.isin(KA)
dest_cadastrada = tx.id_conta_destino.isin(KA)
assert len(preservador) == len(tx)
assert len(strict) == int(orig_cadastrada.sum())

# 2.2: complemento da interseção das condições de pertinência (sem laço por linha).
irregulares = tx.loc[~(orig_cadastrada & dest_cadastrada)].copy()
irregulares['origem_cadastrada'] = orig_cadastrada.loc[irregulares.index]
irregulares['destino_cadastrado'] = dest_cadastrada.loc[irregulares.index]
fantasmas_origem = KB - KA
fantasmas_destino = set(tx.id_conta_destino) - KA
contas_fantasma = fantasmas_origem | fantasmas_destino
montante_irregular = round(float(irregulares.valor.sum()), 2)
# 2.3: diferença simétrica e prova exigida no enunciado.
KA_menos_KB = KA - KB
KB_menos_KA = KB - KA
uniao = KA | KB
intersecao = KA & KB
simetrica = KA ^ KB
assert simetrica == KA_menos_KB | KB_menos_KA
assert len(simetrica) == len(uniao) - len(intersecao)
conjuntos = {'KA': KA, 'KB': KB, 'KA_menos_KB': KA_menos_KB, 'KB_menos_KA': KB_menos_KA,
             'uniao': uniao, 'intersecao': intersecao, 'simetrica': simetrica,
             'fantasmas_origem': fantasmas_origem, 'fantasmas_destino': fantasmas_destino,
             'contas_fantasma': contas_fantasma}
tabela_conjuntos = pd.DataFrame([
    {'conjunto': nome, 'cardinalidade': len(ids), 'contas': ', '.join(sorted(ids))}
    for nome, ids in conjuntos.items()
])
print(f'Inner join: {len(strict)} | Left join: {len(preservador)} | Diferença: {len(preservador)-len(strict)}')
print('Contas fantasma:', sorted(contas_fantasma))
print(f'Operações irregulares: {len(irregulares)} | Total R$ {montante_irregular:.2f}')
print(f'|KA|={len(KA)}; |KB|={len(KB)}; |KA-KB|={len(KA_menos_KB)}; |KB-KA|={len(KB_menos_KA)}')
print(f'|KA △ KB| = |KA ∪ KB| - |KA ∩ KB| = {len(uniao)} - {len(intersecao)} = {len(simetrica)}')
print(f'Contas ociosas: {sorted(KA_menos_KB)}')

# %% Etapa 3 — Combinatória, probabilidade e estatística
validas = tx.loc[orig_cadastrada & dest_cadastrada].merge(
    contas[['id_conta','tipo_conta','regiao','limite_operacional']],
    left_on='id_conta_origem', right_on='id_conta', how='inner', validate='many_to_one')
validas['Acima_Limite'] = validas.valor.gt(validas.limite_operacional)

# 3.1: categorias dos CSVs oficiais e os dois estados booleanos, mesmo se não observados.
dims = ['tipo_conta','regiao','faixa_horaria','Acima_Limite']
categorias = [sorted(contas.tipo_conta.unique()), sorted(contas.regiao.unique()),
              ['Comercial', 'Noturno', 'Madrugada'], [False, True]]
assert set(validas.faixa_horaria).issubset(categorias[2])
total_perfis = int(np.prod([len(c) for c in categorias]))
grade = pd.MultiIndex.from_product(categorias, names=dims)
freq = validas.groupby(dims, observed=True).size().reindex(grade, fill_value=0)
perfis = freq.rename('frequencia').reset_index()
lacunas = perfis.loc[perfis.frequencia.eq(0)].copy()
assert int(perfis.frequencia.sum()) == len(validas)
assert len(perfis) == total_perfis

# 3.2: probabilidade condicional composta com índice hierárquico e contagens de apoio.
crosstab = pd.crosstab([validas.faixa_horaria, validas.tipo_conta],
                      validas.alerta_fraude, normalize='index').reindex(columns=[0,1], fill_value=0)
crosstab.columns = ['P(alerta=0)', 'P(alerta=1)']
counts = validas.groupby(['faixa_horaria','tipo_conta']).alerta_fraude.agg(
    total='size', alertas='sum')
probabilidades = counts.join(crosstab)
perfil_max = crosstab['P(alerta=1)'].idxmax()
prob_max = float(crosstab.loc[perfil_max,'P(alerta=1)'])
assert np.allclose(crosstab.sum(axis=1), 1)

# 3.3: agregação e diferença absoluta; a fórmula Codd não consta do guia.
estat_regiao = validas.groupby('regiao').valor.agg(
    contagem='count', media='mean', mediana='median', desvio_padrao='std', maximo='max').reset_index()
estat_regiao['distorcao_abs_media_mediana'] = (estat_regiao.media-estat_regiao.mediana).abs()
# PENDÊNCIA: substituir NA somente quando o docente indicar a fórmula oficial.
estat_regiao['codd_retro_idx'] = pd.Series(pd.NA, index=estat_regiao.index, dtype='Float64')
estat_regiao['status_codd'] = 'Pendente: fórmula não fornecida no guia (requisito 3.3)'
regiao_max = estat_regiao.loc[estat_regiao.distorcao_abs_media_mediana.idxmax(), 'regiao']
print(f'Transações válidas: {len(validas)}')
print(f'Princípio multiplicativo: {" × ".join(str(len(c)) for c in categorias)} = {total_perfis}')
print(f'Perfis observados: {int(freq.gt(0).sum())} | Lacunas: {len(lacunas)}')
print(probabilidades.to_string())
print(f'Maior P(alerta=1): {perfil_max} = {prob_max:.4%}')
print(estat_regiao.drop(columns='status_codd').round(4).to_string(index=False))
print(f'Maior |média - mediana|: {regiao_max}. Codd: pendente de fórmula oficial.')

# %% Etapa 4 — Matriz, relações e grafo
vertices = [f'CTA_{1000+i}' for i in range(10)]
nucleo = tx.loc[tx.id_conta_origem.isin(vertices) & tx.id_conta_destino.isin(vertices)]
M = (pd.crosstab(nucleo.id_conta_origem, nucleo.id_conta_destino)
     .reindex(index=vertices, columns=vertices, fill_value=0).gt(0).astype(int))
A = M.to_numpy()
loops = [vertices[i] for i in np.flatnonzero(np.diag(A))]
reciprocos = [(vertices[i], vertices[j]) for i, j in zip(*np.where(np.triu(A & A.T, k=1)))]
# Com três vértices distintos, a diagonal deve ser zerada antes de A³:
# caminhos fechados de três arestas sem laços correspondem a ciclos simples.
B = A.copy()
np.fill_diagonal(B, 0)
fechamento_tc = int(np.trace(B @ B @ B) > 0)
ciclos = sorted({
    min((a,b,c), (b,c,a), (c,a,b))
    for a,b,c in itertools.permutations(vertices, 3)
    if M.loc[a,b] and M.loc[b,c] and M.loc[c,a]
})
assert fechamento_tc == int(bool(ciclos))
assert np.trace(B @ B @ B) == 3 * len(ciclos)
print(M.to_string())
print('Autotransferências:', loops)
print('Pares recíprocos:', reciprocos)
print('Ciclos:', ciclos)
print(f'fechamento_tc = {fechamento_tc}; traço(B³) = {np.trace(B @ B @ B)}')

# %% Exportação e visualização
for nome, tabela in {
    'auditoria_dispositivos.csv': devices,
    'dispositivos_compartilhados.csv': dispositivos_compartilhados,
    'dispositivos_compartilhados_autenticacao.csv': compartilhados_autenticacao,
    'dispositivos_compartilhados_consolidado.csv': consolidado,
    'join_estrito.csv': strict,
    'join_preservador.csv': preservador,
    'transacoes_irregulares.csv': irregulares,
    'conjuntos_contas.csv': tabela_conjuntos,
    'transacoes_validas.csv': validas,
    'perfis_combinatorios.csv': perfis,
    'lacunas_amostrais.csv': lacunas,
    'probabilidade_condicional.csv': probabilidades.reset_index(),
    'estatistica_regional.csv': estat_regiao,
    'matriz_adjacencia.csv': M.rename_axis('conta').reset_index(),
}.items():
    tabela.to_csv(OUT/nome, index=False)

fig, ax = plt.subplots(figsize=(7.5,4.6))
barras = ax.bar(['Íntegros','Acesso violado'], [qtd_integras,qtd_violadas],
               color=['#16805a','#c53b41'])
ax.bar_label(barras, padding=4)
ax.set(title='Auditoria de integridade dos dispositivos', ylabel='Registros de dispositivos')
ax.set_ylim(0,max(qtd_integras,qtd_violadas)*1.16)
fig.tight_layout()
fig.savefig(IMG/'auditoria_dispositivos.png',dpi=180)
plt.close(fig)

p = crosstab['P(alerta=1)'].sort_values()
fig, ax = plt.subplots(figsize=(9,6))
barras = ax.barh([' | '.join(i) for i in p.index], p.values*100, color='#347e9e')
ax.bar_label(barras, fmt='%.1f%%', padding=4, fontsize=9)
ax.set(title='Probabilidade condicional de alerta', xlabel='P(alerta = 1) (%)', xlim=(0,max(p)*100+14))
fig.tight_layout()
fig.savefig(IMG/'probabilidade_condicional.png',dpi=180)
plt.close(fig)

G = nx.from_pandas_adjacency(M, create_using=nx.DiGraph)
tri_nodes = set(itertools.chain.from_iterable(ciclos))
rec_nodes = set(itertools.chain.from_iterable(reciprocos))
cores = {'ciclo':'#e76f51', 'reciproco':'#3689b2', 'ambos':'#855fc7', 'loop':'#e9bd56', 'normal':'#d5dde4'}
def cor(v):
    if v in tri_nodes and v in rec_nodes: return cores['ambos']
    if v in tri_nodes: return cores['ciclo']
    if v in rec_nodes: return cores['reciproco']
    if v in loops: return cores['loop']
    return cores['normal']
# Layout circular determinístico, todas as contas aparecem, inclusive isoladas.
pos = nx.circular_layout(G)
fig, ax = plt.subplots(figsize=(10,8))
nx.draw_networkx_nodes(G,pos,node_color=[cor(v) for v in G.nodes],node_size=2500,edgecolors='#334155',ax=ax)
nx.draw_networkx_labels(G,pos,font_size=8,font_weight='bold',ax=ax)
nx.draw_networkx_edges(G,pos,arrows=True,arrowstyle='-|>',arrowsize=19,
                       node_size=2500,connectionstyle='arc3,rad=0.19',edge_color='#334155',ax=ax)
ax.legend(handles=[Patch(facecolor=cores[k],label=l) for k,l in
    [('ciclo','Triangulação'),('reciproco','Reciprocidade'),('loop','Autotransferência'),('normal','Outras contas')]],
    loc='lower center', ncol=2, bbox_to_anchor=(.5,-.09),frameon=False)
ax.set_title('Grafo direcionado do núcleo investigado',pad=18)
ax.margins(.25)
ax.axis('off')
fig.tight_layout()
fig.savefig(IMG/'grafo_direcionado.png',dpi=200,bbox_inches='tight')
plt.close(fig)

resumo = {
    'ra': RA, 'seq': SEQ, 'config_base_decimal': CONFIG_BASE,
    'config_base_hex': f'0x{CONFIG_BASE:02X}', 'config_compliance_decimal': CONFIG_COMPLIANCE,
    'config_compliance_hex': f'0x{CONFIG_COMPLIANCE:02X}',
    'validacao_gerador': validacao, 'sha256_csv_originais': sha256,
    'linhas_contas': len(contas), 'linhas_dispositivos': len(devices), 'linhas_transacoes': len(tx),
    'dispositivos_integros': qtd_integras, 'dispositivos_violados': qtd_violadas,
    'dispositivos_compartilhados_qtd': len(dispositivos_compartilhados),
    'dispositivos_compartilhados_autenticacao': len(compartilhados_autenticacao),
    'dispositivos_compartilhados_consolidado': len(consolidado),
    'transacoes_join_estrito': len(strict), 'transacoes_join_preservador': len(preservador),
    'diferenca_joins': len(preservador)-len(strict),
    'transacoes_irregulares': len(irregulares), 'contas_fantasma': sorted(contas_fantasma),
    'montante_irregular': montante_irregular,
    **{nome: len(conjuntos[nome]) for nome in ('KA','KB','KA_menos_KB','KB_menos_KA','uniao','intersecao','simetrica')},
    'identificadores_conjuntos': {nome: sorted(ids) for nome,ids in conjuntos.items()},
    'transacoes_validas': len(validas), 'dimensoes_perfis': dict(zip(dims, map(len,categorias))),
    'perfis_teoricos': total_perfis, 'perfis_observados': int(freq.gt(0).sum()),
    'lacunas_amostrais': len(lacunas),
    'perfil_maior_prob_alerta': ' | '.join(perfil_max), 'prob_maior_alerta': prob_max,
    'regiao_maior_distorcao': regiao_max, 'codd_retro_idx': None,
    'status_codd': 'Pendente de fórmula oficial do docente; guia p. 3, requisito 3.3',
    'loops': loops, 'pares_reciprocos': reciprocos, 'ciclos_triangulacao': ciclos,
    'fechamento_tc': fechamento_tc, 'traco_B_cubo': int(np.trace(B @ B @ B)),
    'nota_metodologica': 'Compartilhamento: vínculos de dispositivo e uso por remetentes separados. '
    'Homologação = presença no cadastro (sem regra de atividade). '
    'fechamento_tc = existência de ciclo simples de três vértices; não há fórmula adicional no guia.'
}
(OUT/'resumo_resultados.json').write_text(json.dumps(resumo, ensure_ascii=False, indent=2),encoding='utf-8')
print('Resultados e gráficos exportados com sucesso.')
