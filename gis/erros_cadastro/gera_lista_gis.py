# Lista de erros de cadastro da média tensão para mandar ao GIS (tarefa 8 do PROGRESSO.md).
# Fonte: grafo verdadeiro da base do Rede Sentinela de 20/10/2026 (gis/grafo_sentinela.py), com a mesma regra da auditoria
# de topologia (gis/auditoria_topologia). Só lê; não altera nada.
# Saída (fora do repositório, porque vem da base do Sentinela): _entregas/erros_cadastro_GIS_<data>.xlsx e .csv
# No repositório fica só o resumo (gis/erros_cadastro/RESUMO.md), com contagens e poucos exemplos.
import datetime
import os
import sys

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
import grafo_sentinela as GS  # noqa: E402

ARGOS = GS.ARGOS
SAIDA = os.path.join(ARGOS, '_entregas')
HOJE = datetime.date.today().strftime('%Y-%m-%d')


def main():
    g = GS.Grafo()
    v, n = g.v, len(g.v)
    km = v.COMPRIMENTO_M.values
    al = v.COD_ALIMENTADOR.values
    linhas = []

    def add(cat, o_que, al_, id_, lat, lon, detalhe, km_=None):
        linhas.append({'categoria': cat, 'problema': o_que, 'alimentador': al_, 'id_gis': id_,
                       'lat': round(lat, 6) if lat == lat else None, 'lon': round(lon, 6) if lon == lon else None,
                       'km_afetado': None if km_ is None else round(km_, 3), 'detalhe': detalhe})

    # pedaços sem DJ: km e alimentador de cada um
    comp = g.comp
    df = pd.DataFrame({'comp': comp, 'al': al, 'm': km})
    ped = df.groupby('comp').agg(m=('m', 'sum'), al=('al', lambda s: s.value_counts().index[0]),
                                 nal=('al', 'nunique'))
    comps_dj = {d['comp'] for d in g.dj.values()}
    ped['tem_dj'] = ped.index.isin(list(comps_dj))

    # 1) NA no caminho do próprio alimentador: o lado solto fica sem DJ e é do mesmo alimentador do nó
    na = g.na
    pontas = na.ponta.values.astype(np.int64)
    s = pontas % n
    c_solto = g.comp_no[g.no[pontas]]
    nos_orig = np.searchsorted(g.keys, GS._key(g.xy[pontas, 0], g.xy[pontas, 1]))
    c_no = g.comp_no[nos_orig]
    explicados = set()
    for i in range(len(na)):
        cs, cn = c_solto[i], c_no[i]
        ordem, ini = g._inc
        es = ordem[ini[nos_orig[i]]:ini[nos_orig[i] + 1]]
        als_no = {al[e % n] for e in es if e != pontas[i]}
        r = na.iloc[i]
        if als_no == {al[s[i]]} and (cs == cn or ped.at[cs, 'tem_dj']):
            # NA com os dois lados do mesmo alimentador, sem isolar nada (laço interno): só conferir
            lat, lon = g.ll(pontas[i])
            add('1b', 'Chave NA com os dois lados do mesmo alimentador (laço interno; conferir estado normal)',
                al[s[i]], r.DES_ALIAS_CZT, lat, lon, '%s NA; vão %s' % (r.DES_TIPO_STR_CZT.split(' - ')[0],
                                                                       v.ID_TRECHO[s[i]]))
            continue
        if cs == cn or ped.at[cs, 'tem_dj']:
            continue
        a_s = ped.at[cs, 'al']
        if a_s != al[s[i]] or a_s not in als_no:
            continue
        lat, lon = g.ll(pontas[i])
        add('1', 'Chave NA no caminho do próprio alimentador (isola trecho do DJ)', a_s, r.DES_ALIAS_CZT, lat, lon,
            '%s NA; vão %s; isola %.2f km do mesmo alimentador' % (r.DES_TIPO_STR_CZT.split(' - ')[0], v.ID_TRECHO[s[i]],
                                                                   ped.at[cs, 'm'] / 1000), ped.at[cs, 'm'] / 1000)
        explicados.add(cs)

    # 2) alimentador MT sem vão MT
    com_vao = set(al)
    hyper = GS.le_csv('hypernodes')
    hyper = hyper[hyper.TIPO_REDE == 'MT']
    alims = GS.le_csv('alimentadores')
    nomes = dict(zip(alims.COD_ALIMENTADOR, alims.NOME_ALIMENTADOR))
    for a in sorted(set(hyper.COD_ALIMENTADOR.dropna()) - com_vao):
        h = hyper[hyper.COD_ALIMENTADOR == a].iloc[0]
        add('2', 'Alimentador com disjuntor MT e sem nenhum vão MT', a, h.ID_DISJUNTOR,
            float(str(h.LAT).replace(',', '.')) if h.LAT == h.LAT else float('nan'),
            float(str(h.LON).replace(',', '.')) if h.LON == h.LON else float('nan'), str(nomes.get(a, '')))
    # achado da auditoria no GIS de 27/11 que não aparece no Sentinela de 20/10 (o alimentador nem existe lá)
    if 'LD03010153' not in com_vao:
        add('2', 'Alimentador com disjuntor MT e sem nenhum vão MT', 'LD03010153', '', float('nan'), float('nan'),
            'achado da auditoria de topologia no GIS de 27/11; não existe no Sentinela de 20/10')

    # 3) vão sem TIPO_TRECHO
    tt = GS.tipo_trecho()
    sem = ~v.ID_TRECHO.isin(tt.keys())
    for i in np.flatnonzero(sem.values):
        add('3', 'Vão MT sem TIPO_TRECHO (sem bloco)', al[i], v.ID_TRECHO[i], v.LAT[i], v.LON[i],
            '%.1f m' % km[i])

    # 4) jumper com ponta solta (uma ponta fora de qualquer ponta de vão)
    j = g.jumpers
    um = j[j.ok1 ^ j.ok2]
    for _, r in um.iterrows():
        lat = GS._num(pd.Series([r.LAT if r.ok1 is False else r.LAT_02])).iloc[0]
        lon = GS._num(pd.Series([r.LON if r.ok1 is False else r.LON_02])).iloc[0]
        add('4', 'Jumper MT com uma ponta solta (não encosta em vão)', r.COD_ALIMENTADOR, r.ID_TRECHO, lat, lon,
            'comprimento %s m' % r.COMPRIMENTO_M)

    # 5) pedaços desligados do DJ (fora os explicados por NA do item 1), com a distância até o pedaço com DJ
    alc_xy = {}
    for a in set(al):
        pass
    ends_dj = np.flatnonzero(np.isin(g.comp_no[g.no], list(comps_dj)))
    al_end = np.r_[al, al]
    t_por_al = {}
    sem_dj = ped[~ped.tem_dj & ~ped.index.isin(list(explicados))]
    idx_comp = pd.Series(np.arange(n)).groupby(comp).indices
    for c, r in sem_dj.iterrows():
        a = r.al
        if a not in t_por_al:
            es = ends_dj[al_end[ends_dj] == a]
            t_por_al[a] = (cKDTree(g.xy[es]), es) if len(es) else None
        ss = idx_comp[c]
        if t_por_al[a] is None:
            dist, e_alvo, e_ponta = float('nan'), None, ss[0]
        else:
            t, es = t_por_al[a]
            q = np.r_[ss, ss + n]
            d, ii = t.query(g.xy[q])
            k = int(d.argmin())
            dist, e_alvo, e_ponta = float(d[k]), es[ii[k]], q[k]
        if dist != dist:
            faixa = 'alimentador sem pedaço com DJ'
        elif dist < 0.5:
            faixa = '< 0,5 m (derivação no meio do vão ou falta vértice)'
        elif dist < 5:
            faixa = '0,5 a 5 m (falta jumper ou vértice)'
        elif dist < 50:
            faixa = '5 a 50 m (buraco no cadastro)'
        else:
            faixa = '> 50 m'
        lat, lon = g.ll(e_ponta)
        add('5', 'Trecho desligado do DJ: ' + faixa, a, v.ID_TRECHO[e_ponta % n], lat, lon,
            '%d vãos; vão mais perto do resto: %s a %.2f m' % (len(ss), '' if e_alvo is None else v.ID_TRECHO[e_alvo % n],
                                                              dist), r.m / 1000)

    # 6) geometria: vão > 1 km; ponta a mais de 5 m do poste do cadastro
    for i in np.flatnonzero(km > 1000):
        add('6', 'Vão MT com mais de 1 km', al[i], v.ID_TRECHO[i], v.LAT[i], v.LON[i], '%.0f m' % km[i])
    fs = sorted(__import__('glob').glob(os.path.join(GS.SENTINELA, 'parquet', 'partes', 'ARGOS_postes_*.parquet')))
    p = pd.concat([pd.read_parquet(f, columns=['ID_POSTE', 'UTM_E', 'UTM_N']) for f in fs], ignore_index=True)
    p['ID_POSTE'] = p.ID_POSTE.astype(str)
    p = p.drop_duplicates('ID_POSTE').set_index('ID_POSTE')
    for lado, col, ex, ny in ((0, 'POSTE_01', 'UTM_E_01', 'UTM_N_01'), (1, 'POSTE_02', 'UTM_E_02', 'UTM_N_02')):
        ids = v[col].astype(str).str.replace(r'\.0$', '', regex=True)
        ok = ids.isin(p.index)
        px = p.reindex(ids[ok]).UTM_E.astype(float).values
        py = p.reindex(ids[ok]).UTM_N.astype(float).values
        d = np.hypot(v[ex].values[ok] - px, v[ny].values[ok] - py)
        for i, dd, pid in zip(np.flatnonzero(ok.values)[d > 5], d[d > 5], ids[ok].values[d > 5]):
            lat, lon = g.ll(i + lado * n)
            add('7', 'Ponta do vão a mais de 5 m do poste do cadastro', al[i], v.ID_TRECHO[i], lat, lon,
                'poste %s a %.1f m' % (pid, dd))

    out = pd.DataFrame(linhas)
    os.makedirs(SAIDA, exist_ok=True)
    base = os.path.join(SAIDA, 'erros_cadastro_GIS_%s' % HOJE)
    out.to_csv(base + '.csv', sep=';', index=False, encoding='utf-8-sig', decimal=',')
    resumo = out.groupby(['categoria', 'problema']).agg(itens=('id_gis', 'size'), km=('km_afetado', 'sum')).reset_index()
    try:
        with pd.ExcelWriter(base + '.xlsx') as w:
            resumo.to_excel(w, sheet_name='Resumo', index=False)
            for c, grp in out.groupby('categoria'):
                grp.drop(columns=['categoria']).to_excel(w, sheet_name='Item %s' % c, index=False)
    except Exception as e:  # sem openpyxl: fica só o CSV
        print('xlsx não gerado:', e)
    # resumo para o repositório (só contagens e até 5 exemplos por categoria, como no relatório da auditoria)
    md = ['# Erros de cadastro da MT para o GIS — resumo', '',
          'Gerado em %s por `gis/erros_cadastro/gera_lista_gis.py` a partir da base do Rede Sentinela de 20/10/2026 '
          '(grafo verdadeiro: vértice idêntico + jumper, NA solta o vão que secciona). A lista completa fica só no PC '
          '(`_entregas/erros_cadastro_GIS_<data>.xlsx`), fora do repositório.' % HOJE, '',
          '| item | problema | itens | km afetado |', '|---|---|---:|---:|']
    for _, r in resumo.iterrows():
        md.append('| %s | %s | %d | %s |' % (r.categoria, r.problema, r.itens, ('%.1f' % r.km) if r.km else ''))
    md += ['', '## Exemplos (até 5 por item)', '']
    for c, grp in out.groupby('categoria'):
        md.append('**Item %s — %s**' % (c, grp.problema.iloc[0].split(':')[0]))
        md.append('')
        for _, r in grp.sort_values('km_afetado', ascending=False, na_position='last').head(5).iterrows():
            md.append('- %s · %s · %s, %s · %s' % (r.id_gis, r.alimentador, r.lat, r.lon, r.detalhe))
        md.append('')
    with open(os.path.join(AQUI, 'RESUMO.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(md) + '\n')
    print(resumo.to_string())
    print('saída:', base + '.xlsx')


if __name__ == '__main__':
    main()
