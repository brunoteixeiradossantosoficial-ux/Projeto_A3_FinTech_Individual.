"""Projeto A3 FinTech Analytics - execução individual RA 1012613085.
Requisitos não definidos no guia são explicitamente sinalizados no relatório.
"""
from pathlib import Path
import itertools, json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import networkx as nx

RA = 1012613085
SEQ = RA
CONFIG_BASE = SEQ % 256
CONFIG_COMPLIANCE = CONFIG_BASE & 0x0F
ROOT = Path(__file__).resolve().parents[1] if '__file__' in globals() else Path.cwd()
if not (ROOT/'dados').exists() and (ROOT.parent/'dados').exists(): ROOT = ROOT.parent
DATA = ROOT / 'dados'
OUT = ROOT / 'resultados'
IMG = ROOT / 'graficos'
OUT.mkdir(exist_ok=True); IMG.mkdir(exist_ok=True)

contas = pd.read_csv(DATA/'contas_clientes.csv')
devices = pd.read_csv(DATA/'dispositivos_autenticados.csv')
tx = pd.read_csv(DATA/'transacoes_financeiras.csv')

# Conversão hexadecimal robusta e validação estrutural
for df, col in [(devices,'flag_seguranca_hex'), (tx,'flag_status_hex')]:
    df[col+'_int'] = df[col].map(lambda x: int(str(x),16))
assert contas.id_conta.is_unique and devices.id_device.is_unique and tx.id_transacao.is_unique

# ETAPA 1 — auditoria de nibble + conjuntos/dispositivos
mask4 = 0x0F
devices['nibble_dispositivo'] = devices.flag_seguranca_hex_int & mask4
devices['nibble_referencia'] = CONFIG_COMPLIANCE & mask4
devices['divergencia_xor'] = devices.nibble_dispositivo ^ devices.nibble_referencia
devices['diagnostico'] = np.where(devices.divergencia_xor.eq(0),'Íntegro','Acesso violado')
qtd_integras = int(devices.diagnostico.eq('Íntegro').sum())
qtd_violadas = int(devices.diagnostico.eq('Acesso violado').sum())
# A tabela de dispositivos tem 1 linha por id_device. Para avaliar reutilização,
# combina-se a telemetria com as contas de origem que transacionaram pelo aparelho.
uso = tx[['id_device','id_conta_origem']].drop_duplicates()
uso = uso.merge(devices[['id_device','flag_seguranca_hex','sistema_operacional']],on='id_device',how='left')
uso_disp = uso.groupby('id_device').agg(qtd_contas=('id_conta_origem','nunique'),contas=('id_conta_origem',lambda s: ', '.join(sorted(set(s))))).reset_index()
dispositivos_compartilhados = uso_disp.query('qtd_contas > 1').sort_values('qtd_contas',ascending=False)

# ETAPA 2 — joins, contas fantasmas e diferença simétrica
cad_ids = set(contas.id_conta)
orig_cadastrada = tx.id_conta_origem.isin(cad_ids)
dest_cadastrada = tx.id_conta_destino.isin(cad_ids)
# Não existe coluna status/ativo no CSV cadastral: homologação é representada pela presença do id.
strict = tx.loc[orig_cadastrada].merge(contas,left_on='id_conta_origem',right_on='id_conta',how='inner')
preservador = tx.merge(contas,left_on='id_conta_origem',right_on='id_conta',how='left',suffixes=('','_cad'))
preservador['remetente_cadastrado'] = preservador.id_conta_origem.isin(cad_ids)
irregulares = tx.loc[~(orig_cadastrada & dest_cadastrada)].copy()
fantasmas_origem = set(tx.loc[~orig_cadastrada,'id_conta_origem'])
fantasmas_destino = set(tx.loc[~dest_cadastrada,'id_conta_destino'])
contas_fantasma = fantasmas_origem | fantasmas_destino
KA = cad_ids
KB = set(tx.id_conta_origem.unique())
KA_menos_KB = KA-KB
KB_menos_KA = KB-KA
simetrica = KA.symmetric_difference(KB)

# ETAPA 3 — perfis, crosstab, estatística
validas = tx.loc[orig_cadastrada & dest_cadastrada].merge(
    contas[['id_conta','tipo_conta','regiao','limite_operacional']],
    left_on='id_conta_origem',right_on='id_conta',how='inner')
validas['Acima_Limite'] = validas.valor > validas.limite_operacional
# Dimensões teóricas = categorias observadas em cada dimensão
categorias = [validas[c].dropna().unique().tolist() for c in ['tipo_conta','regiao','faixa_horaria','Acima_Limite']]
total_perfis = int(np.prod([len(x) for x in categorias]))
observados = validas.groupby(['tipo_conta','regiao','faixa_horaria','Acima_Limite'],observed=True).size().rename('frequencia').reset_index()
produto = pd.MultiIndex.from_product(categorias,names=['tipo_conta','regiao','faixa_horaria','Acima_Limite']).to_frame(index=False)
perfis = produto.merge(observados,on=['tipo_conta','regiao','faixa_horaria','Acima_Limite'],how='left').fillna({'frequencia':0})
lacunas = perfis.loc[perfis.frequencia.eq(0)].copy()
# Probabilidade de alerta por faixa horária e tipo de conta
validas['perfil_horario_tipo'] = validas.faixa_horaria.astype(str)+' | '+validas.tipo_conta.astype(str)
crosstab = pd.crosstab(validas.perfil_horario_tipo,validas.alerta_fraude,normalize='index').rename(columns={0:'P(alerta=0)',1:'P(alerta=1)'})
if 'P(alerta=1)' in crosstab.columns:
    perfil_max = crosstab['P(alerta=1)'].idxmax(); prob_max = float(crosstab.loc[perfil_max,'P(alerta=1)'])
else: perfil_max='Sem alertas'; prob_max=0.0
estat_regiao = validas.groupby('regiao').valor.agg(contagem='count',media='mean',mediana='median',desvio_padrao='std',maximo='max').reset_index()
estat_regiao['distorcao_abs_media_mediana'] = (estat_regiao.media-estat_regiao.mediana).abs()
# O guia cita codd_retro_idx, mas não define fórmula; não se inventa indicador.
estat_regiao['codd_retro_idx'] = np.nan

# ETAPA 4 — dígrafo no núcleo de dez contas CTA_1000..CTA_1009
vertices = [f'CTA_{1000+i}' for i in range(10)]
nucleo = tx.loc[tx.id_conta_origem.isin(vertices)&tx.id_conta_destino.isin(vertices)]
M = pd.crosstab(nucleo.id_conta_origem, nucleo.id_conta_destino).clip(upper=1).reindex(index=vertices, columns=vertices, fill_value=0).astype(int)
loops = [v for v in vertices if M.loc[v,v]==1]
reciprocos=[]
for i,a in enumerate(vertices):
    for b in vertices[i+1:]:
        if M.loc[a,b] and M.loc[b,a]: reciprocos.append((a,b))
# Triângulos simples: vértices distintos A,B,C com A->B->C->A.
ciclos=[]
for a,b,c in itertools.permutations(vertices,3):
    if M.loc[a,b] and M.loc[b,c] and M.loc[c,a]:
        canon=min((a,b,c),(b,c,a),(c,a,b))
        if canon not in ciclos: ciclos.append(canon)
# Critério operacional: fechamento_tc=1 quando existe caminho fechado de 3 arestas
# com três vértices distintos (A->B->C->A), conforme a descrição do requisito.
fechamento_tc = int(bool(ciclos))

# Salvar tabelas
for name,df in {
 'auditoria_dispositivos.csv':devices,
 'dispositivos_compartilhados.csv':dispositivos_compartilhados,
 'join_estrito.csv':strict,
 'join_preservador.csv':preservador,
 'transacoes_irregulares.csv':irregulares,
 'perfis_combinatorios.csv':perfis,
 'lacunas_amostrais.csv':lacunas,
 'probabilidade_condicional.csv':crosstab.reset_index(),
 'estatistica_regional.csv':estat_regiao,
 'matriz_adjacencia.csv':M.reset_index(names='conta')
}.items(): df.to_csv(OUT/name,index=False)

# Gráficos
plt.figure(figsize=(8,5)); devices.diagnostico.value_counts().reindex(['Íntegro','Acesso violado']).plot(kind='bar'); plt.title('Auditoria de integridade dos dispositivos'); plt.ylabel('Sessões'); plt.tight_layout(); plt.savefig(IMG/'auditoria_dispositivos.png',dpi=180); plt.close()
plt.figure(figsize=(10,6)); crosstab.get('P(alerta=1)',pd.Series(dtype=float)).sort_values().plot(kind='barh'); plt.title('Probabilidade de alerta por faixa horária e tipo de conta'); plt.xlabel('P(alerta=1)'); plt.tight_layout(); plt.savefig(IMG/'probabilidade_condicional.png',dpi=180); plt.close()
G=nx.DiGraph(); G.add_nodes_from(vertices); G.add_edges_from([(a,b) for a,b in M.stack().loc[lambda z: z.eq(1)].index])
tri_nodes=set(itertools.chain.from_iterable(ciclos)); rec_nodes=set(itertools.chain.from_iterable(reciprocos)); special=tri_nodes|rec_nodes|set(loops)
pos=nx.spring_layout(G,seed=SEQ%10000)
plt.figure(figsize=(10,8)); nx.draw_networkx_nodes(G,pos,node_color=['#e76f51' if n in special else '#83b7d1' for n in G.nodes],node_size=850); nx.draw_networkx_labels(G,pos,font_size=8); nx.draw_networkx_edges(G,pos,arrows=True,arrowstyle='-|>',arrowsize=14,connectionstyle='arc3,rad=0.08'); plt.title('Dígrafo do núcleo investigado — destaques: ciclos, reciprocidade e loops'); plt.axis('off'); plt.tight_layout(); plt.savefig(IMG/'grafo_direcionado.png',dpi=200); plt.close()

resumo={
 'ra':RA,'seq':SEQ,'config_base_decimal':CONFIG_BASE,'config_base_hex':f'0x{CONFIG_BASE:02X}',
 'config_compliance_decimal':CONFIG_COMPLIANCE,'config_compliance_hex':f'0x{CONFIG_COMPLIANCE:02X}',
 'linhas_contas':len(contas),'linhas_dispositivos':len(devices),'linhas_transacoes':len(tx),
 'dispositivos_integros':qtd_integras,'dispositivos_violados':qtd_violadas,
 'dispositivos_compartilhados_qtd':len(dispositivos_compartilhados),
 'transacoes_join_estrito':len(strict),'transacoes_join_preservador':len(preservador),
 'transacoes_irregulares':len(irregulares),'contas_fantasma':sorted(contas_fantasma),'montante_irregular':round(float(irregulares.valor.sum()),2),
 'KA':len(KA),'KB':len(KB),'KA_menos_KB':len(KA_menos_KB),'KB_menos_KA':len(KB_menos_KA),'simetrica':len(simetrica),
 'perfis_teoricos':total_perfis,'perfis_observados':int((perfis.frequencia>0).sum()),'lacunas_amostrais':len(lacunas),
 'perfil_maior_prob_alerta':perfil_max,'prob_maior_alerta':prob_max,
 'loops':loops,'pares_reciprocos':reciprocos,'ciclos_triangulacao':ciclos,'fechamento_tc':fechamento_tc,
 'nota_metodologica':'O guia não define fórmula para codd_retro_idx nem especifica fórmula adicional para fechamento_tc. codd_retro_idx permanece não calculado; fechamento_tc usa a definição literal de ciclo simples de comprimento 3.'
}
(OUT/'resumo_resultados.json').write_text(json.dumps(resumo,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(resumo,ensure_ascii=False,indent=2))
print('\nESTATÍSTICA REGIONAL\n',estat_regiao.to_string(index=False))
print('\nCROSSTAB\n',crosstab.to_string())
