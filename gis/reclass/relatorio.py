# Relatório da reclassificação (RELATORIO_RECLASSIFICACAO.md/.html) e dados do mapa de teste (mapa_teste_dados.js).
# Chamado no fim do gera_reclass.py; não lê nada da base além do que ele já carregou (e do os_reclass.sqlite que ele gravou).
import collections
import json
import os
import random
import sqlite3
import time

import gis_lib as G
import md_html

CL = ('T1', 'T2', 'T3')


def f1(x):
    return ('%.1f' % x).replace('.', ',')


def f0(x):
    return '{:,.0f}'.format(x).replace(',', '.')


def pct(a, b):
    return ('%.1f%%' % (100 * a / b)).replace('.', ',') if b else '—'


def escolhe_amostras(ALS, VAO):
    """≥ 10 alimentadores: o intermunicipal mais longo, um urbano, os exemplos do teste e casos de borda."""
    esc = []

    def add(al, motivo):
        if al in ALS and al not in [a for a, _ in esc]:
            esc.append((al, motivo))

    km_tot = {al: sum(r['km'].values()) for al, r in ALS.items()}
    inter = [al for al, r in ALS.items() if r['intermunicipal']]
    if inter:
        add(max(inter, key=lambda a: ALS[a]['km']['T1']), 'intermunicipal mais longo (maior T1)')
    # urbano: sem T1, município só, a maior parte da rede dentro de núcleo urbano
    cands = [al for al, r in ALS.items() if not r['intermunicipal'] and len(r['municipios']) == 1 and 15 <= km_tot[al] <= 200]
    pal = [al for al in cands if ALS[al]['municipio_raiz'] == 'PALMAS']
    if pal or cands:
        add(max(pal or cands, key=lambda a: ALS[a]['km']['T2'] / max(km_tot[a], 1e-9)),
            'urbano (Palmas, um município só)' if pal else 'urbano (um município só)')
    for al, m in (('LD01010153', 'intermunicipal com cidade e entradas rurais'), ('AL02096004', 'cidade + entrada rural em outro município'),
                  ('AL01001037', 'pequeno, um município só (Aliança)'), ('LD05062013', 'intermunicipal passando por 4 cidades')):
        add(al, m)
    if not ALS:
        return esc
    add(max(ALS, key=lambda a: ALS[a]['topologia']['anel']), 'mais vãos de anel')
    add(max(ALS, key=lambda a: ALS[a]['topologia']['emenda']), 'mais vãos emendados (falhas de desenho)')
    for al, m in (('LD03010021', 'conferência: tronco com fusível religadora logo na saída'),
                  ('AL01018071', 'conferência: tronco que a 1ª versão jogava para T3'),
                  ('LD01054060', 'conferência: raiz que caía longe da SE')):
        add(al, m)
    dif = {al: sum(abs(r['km'][c] - r['km_gis'].get(c, 0)) for c in CL) / 2 for al, r in ALS.items()}
    menores = [a for a in ALS if km_tot[a] < 900]
    if menores:
        add(max(menores, key=lambda a: dif[a]), 'maior diferença para o GIS (até 900 km)')
    se = [al for al, r in ALS.items() if r['raiz']['como'] != 'equipamento de topo']
    if se:
        add(min(se, key=lambda a: km_tot[a]), 'raiz pela subestação mais perto (sem equipamento de topo)')
    rnd = random.Random(20261127)
    resto = sorted(a for a in ALS if a not in [x for x, _ in esc] and 20 <= km_tot[a] <= 400)
    for al in rnd.sample(resto, min(3, len(resto))):
        add(al, 'sorteado (semente fixa)')
    return esc


def gera(saida, M, ALS, VAO, resumo_os, P, falhou):
    t0 = time.time()
    tot = collections.Counter()
    gis = collections.Counter()
    mat = collections.Counter()
    ids = collections.Counter()
    flags = collections.Counter()
    for vid, al, c, tt, tr, nv_, km, mu, fl, pts in VAO:
        cn = 'T%d' % c
        cg = ('T' + tt) if tt else 'vazio'
        tot[cn] += km
        gis[cg] += km
        mat[(cg, cn)] += km
        ids[vid] += 1
        flags[fl or 'ligado'] += km
    km_total = sum(tot.values())
    repetidos = sum(1 for v in ids.values() if v > 1)
    L = []
    w = L.append
    w('# Relatório da reclassificação ARGOS de trechos')
    w('')
    w('Gerado em %s por `gis/reclass/gera_reclass.py`, seguindo `REGRAS_RECLASSIFICACAO.md`. Base GIS: `%s`.' % (
        time.strftime('%d/%m/%Y %H:%M'), os.path.basename(G.pasta_gpkg() or '')))
    w('')
    w('## 1. Resumo')
    w('')
    inter = sum(1 for r in ALS.values() if r['intermunicipal'])
    w('* **%d alimentadores**, %s vãos, %s km de rede de MT; **%d intermunicipais** (com T1) e %d num município só.' % (
        len(ALS) + len(falhou), f0(len(VAO)), f0(km_total), inter, len(ALS) - inter))
    w('* Todo vão tem uma classe e só uma: %s Ids de vão repetidos; soma dos km por classe = %s km (= total).' % (
        f0(repetidos), f0(sum(tot.values()))))
    w('* Coerência: %d erros (T1 sempre ligado à raiz; T2 sempre nasce no T1 ou na SE; T3 sempre nasce num T2).' % (
        sum(sum(r['erros'].values()) for r in ALS.values())))
    if resumo_os and 'total' in resumo_os:
        c = resumo_os['contagem']
        w('* OS: %s no índice; **%s ligadas a um trecho novo** (%s).' % (f0(resumo_os['total']), f0(c.get('ligada', 0)),
                                                                      pct(c.get('ligada', 0), resumo_os['total'])))
    w('')
    w('| Classe | km ARGOS (novo) | % | km GIS (`TIPO_TRECHO`) | % |')
    w('|---|---:|---:|---:|---:|')
    for c in CL:
        w('| %s | %s | %s | %s | %s |' % (c, f0(tot[c]), pct(tot[c], km_total), f0(gis[c]), pct(gis[c], km_total)))
    if gis['vazio']:
        w('| (vazio no GIS) | — | — | %s | %s |' % (f0(gis['vazio']), pct(gis['vazio'], km_total)))
    w('')
    w('## 2. De onde veio cada km (GIS → ARGOS)')
    w('')
    w('Linha = classe anterior do GIS; coluna = classe nova. km.')
    w('')
    w('| GIS \\ ARGOS | T1 | T2 | T3 | total |')
    w('|---|---:|---:|---:|---:|')
    for g in ('T1', 'T2', 'T3', 'vazio'):
        if not gis[g]:
            continue
        w('| %s | %s | %s | %s | %s |' % (g, *(f0(mat[(g, c)]) for c in CL), f0(gis[g])))
    w('')
    so_rural = sum(r.get('km_t1_so_rural', 0) for r in ALS.values())
    w('O T1 novo é maior que o T1 do GIS porque o GIS chama de T1 só o tronco até o primeiro religador/faca (classe por '
      'proteção), e a regra nova chama de T1 todo o caminho até cada outro município. Do T1 novo, **%s km** existem só por '
      'causa de destinos rurais (outro município com ≥ %s km de rede e sem chegar na cidade dele) — se a resposta da dúvida 4 '
      'for "só cidade", esses km viram T2.' % (f0(so_rural), f1(P['KM_RURAL_MIN'])))
    w('')
    # estimativa das outras respostas (dúvidas 1 e 4) a partir do nível de cada vão
    var1 = collections.Counter()
    for vid, al, c, tt, tr, nv_, km, mu, fl, pts in VAO:
        r = ALS.get(al)
        if r and not r['intermunicipal']:
            var1['T1' if c == 2 else 'T2' if (c == 3 and nv_ == 3) else 'T3'] += km
        else:
            var1['T%d' % c] += km
    w('### Outras respostas possíveis (estimativa)')
    w('')
    w('| Cenário | T1 km | T2 km | T3 km |')
    w('|---|---:|---:|---:|')
    w('| Padrão deste relatório | %s | %s | %s |' % tuple(f0(tot[c]) for c in CL))
    w('| Dúvida 1 = "tronco do alimentador municipal é T1" (`TRONCO_LOCAL_T1=1`) | %s | %s | %s |' % tuple(f0(var1[c]) for c in CL))
    w('| Dúvida 4 = "T1 só até cidades" (sem destino rural) — os km saem do T1 e vão para o T2 | %s | %s | %s |' % (
        f0(tot['T1'] - so_rural), f0(tot['T2'] + so_rural), f0(tot['T3'])))
    w('')
    w('Para ter o número exato de outro cenário, rode com `--param` (seção 9).')
    w('')
    w('## 3. Topologia')
    w('')
    top = collections.Counter()
    for r in ALS.values():
        for k, v in r['topologia'].items():
            top[k] += v
    como = collections.Counter(r['raiz']['como'].split(' (')[0] for r in ALS.values())
    w('| Item | Quantidade | km |')
    w('|---|---:|---:|')
    w('| Vãos ligados à raiz pela rede | %s | %s |' % (f0(len(VAO) - top['emenda'] - top['ilha'] - top['anel'] - top['sem_topologia']), f0(flags['ligado'])))
    w('| Vãos ligados depois de emendar uma falha ≤ %d m | %s | %s |' % (P['EMENDA_M'], f0(top['emenda']), f0(flags['emenda'])))
    w('| Vãos de ilha emendada ≤ %s km (marcados) | %s | %s |' % (f1(P['ILHA_M'] / 1000), f0(top['ilha']), f0(flags['ilha'])))
    w('| Vãos que fecham anel | %s | %s |' % (f0(top['anel']), f0(flags['anel'])))
    w('| Vãos sem topologia (classe anterior do GIS) | %s | %s |' % (f0(top['sem_topologia']), f0(flags['sem_topologia'] + flags['sem_raiz'])))
    w('| Raiz no equipamento de topo (chave de saída) | %d alimentadores | |' % como['equipamento de topo'])
    w('| Raiz no nó junto à subestação (o topo estava longe dela) | %d alimentadores | |' % como['nó junto à subestação'])
    w('| Raiz na subestação mais perto (sem equipamento de topo) | %d alimentadores | |' % como['subestação mais perto'])
    w('| Sem raiz | %d alimentadores | |' % len(falhou))
    w('')
    longe = sorted(((al, r['raiz']) for al, r in ALS.items() if r['raiz']['dist_se_m'] > P['RAIZ_SE_ALERTA_M']), key=lambda x: -x[1]['dist_se_m'])
    if longe:
        w('Raiz a mais de %s km de uma subestação (conferir no GIS):' % f1(P['RAIZ_SE_ALERTA_M'] / 1000))
        w('')
        for al, r in longe:
            w('* `%s`: %s km da %s (raiz: %s %s)' % (al, f1(r['dist_se_m'] / 1000), r['se'], r['como'], r['equipamento'] or ''))
        w('')
    alerta = sorted(al for al, r in ALS.items() if r['raiz'].get('alerta'))
    w('Validação da raiz: alimentadores com vão a menos de %d m de uma SE e raiz a mais de %d m dela: **%d**%s.' % (
        P['RAIZ_SE_NO_M'], P['RAIZ_SE_OK_M'], len(alerta), (' (' + ', '.join('`%s`' % a for a in alerta) + ')') if alerta else ''))
    movidas = sorted((al, r['raiz']['como']) for al, r in ALS.items() if r['raiz']['como'].startswith('nó junto'))
    if movidas:
        w('')
        w('Raiz levada para o nó junto à SE (o equipamento de topo é um seccionamento mais abaixo):')
        w('')
        for al, c in movidas:
            w('* `%s`: %s' % (al, c))
    w('')
    # ---------- forma da classificação ----------
    w('## 4. Validação da forma (tronco não pode virar T3)')
    w('')
    grandes = []
    for al, r in ALS.items():
        tid = {t['id']: t for t in r['trechos']}
        for t in r['trechos']:
            pai = tid.get(t['pai'])
            if t['classe'] == 'T3' and pai and t['km'] >= 10 and t['km'] > 10 * pai['km']:
                grandes.append((t['km'], t['id'], pai['km']))
    w('* Trechos T3 de 10 km ou mais com mais de 10 vezes o km do T2 de onde nascem: **%d** (%s km).' % (
        len(grandes), f0(sum(g[0] for g in grandes))))
    for km, i, kp in sorted(grandes, reverse=True)[:5]:
        w('   * `%s`: %s km, nasce num T2 de %s km' % (i, f1(km), ('%.2f' % kp).replace('.', ',')))
    fr = []
    for al, r in ALS.items():
        t = sum(r['km'].values())
        if t >= 20:
            fr.append((al, t, (r['km']['T1'] + r['km']['T2']) / t, r['km']['T2'] / t, r['intermunicipal']))
    b5 = [x for x in fr if x[2] < 0.05]
    mun = [x for x in fr if not x[4]]
    m10 = [x for x in mun if x[3] < 0.10]
    fs = sorted(x[2] for x in fr)
    w('* Fração T1+T2 por alimentador (os de 20 km ou mais, %d): mediana %s, 10%% deles abaixo de %s.' % (
        len(fr), pct(fs[len(fs) // 2], 1) if fs else '—', pct(fs[len(fs) // 10], 1) if fs else '—'))
    w('* Alimentadores de 20 km ou mais com T1+T2 abaixo de 5%%: **%d**%s.' % (
        len(b5), (' (' + ', '.join('`%s`' % x[0] for x in b5[:10]) + ')') if b5 else ''))
    w('* Alimentadores municipais de 20 km ou mais com T2 abaixo de 10%%: **%d** de %d%s.' % (
        len(m10), len(mun), (' (' + ', '.join('`%s` %s' % (x[0], pct(x[3], 1)) for x in sorted(m10, key=lambda x: x[3])[:10]) + ')') if m10 else ''))
    w('')
    w('Num alimentador municipal (sem T1), T2 é a linha principal que sai da SE e T3 é o que deriva dela — um alimentador rural '
      'muito ramificado pode ter T2 pequeno em proporção mesmo com a linha principal toda em T2.')
    w('')
    w('## 5. Trechos')
    w('')
    nt = collections.Counter()
    ini = collections.defaultdict(collections.Counter)
    kms = collections.defaultdict(list)
    for r in ALS.values():
        for t in r['trechos']:
            nt[t['classe']] += 1
            kms[t['classe']].append(t['km'])
            ini[t['classe']][t['inicio']['tipo'] if t['inicio'] else 'derivação sem equipamento'] += 1
    w('| Classe | Trechos | km mediano | km máximo | Começa com (os 4 mais comuns) |')
    w('|---|---:|---:|---:|---|')
    for c in CL:
        v = sorted(kms[c])
        w('| %s | %s | %s | %s | %s |' % (c, f0(nt[c]), ('%.2f' % v[len(v) // 2]).replace('.', ',') if v else '—', f1(v[-1]) if v else '—',
                                          '; '.join('%s %s' % (k, f0(n)) for k, n in ini[c].most_common(4))))
    w('')
    w('Derivação sem equipamento com menos de %s km, e derivação com equipamento com menos de %s km (o fusível de um '
      'transformador logo na derivação), ficam na linha de cima: não abrem trecho (dúvida 7). Os T3 incluem a 3ª, 4ª… '
      'ramificação (o `nivel` fica no `trechos_reclass.json`).' % (f1(P['KM_DERIV_MIN']), f1(P['KM_RAMAL_EQ_MIN'])))
    w('')
    w('## 6. Alimentadores com maior diferença para o GIS')
    w('')
    dif = sorted(ALS.items(), key=lambda x: -sum(abs(x[1]['km'][c] - x[1]['km_gis'].get(c, 0)) for c in CL))[:15]
    w('| Alimentador | Municípios | T1 novo / GIS | T2 novo / GIS | T3 novo / GIS | Destinos do T1 |')
    w('|---|---:|---:|---:|---:|---|')
    for al, r in dif:
        w('| `%s` | %d | %s / %s | %s / %s | %s / %s | %s |' % (
            al, len([m for m in r['municipios'] if m['km'] >= 1]), *(x for c in CL for x in (f0(r['km'][c]), f0(r['km_gis'].get(c, 0)))),
            ', '.join('%s (%s)' % (d['municipio'].title(), d['tipo']) for d in r['destinos'][:4]) + (' …' if len(r['destinos']) > 4 else '')))
    w('')
    # ---------- amostras ----------
    amostras = escolhe_amostras(ALS, VAO)
    w('## 7. Amostras de validação (%d alimentadores, no mapa de teste)' % len(amostras))
    w('')
    w('Abra `gis/reclass/mapa_teste.html` no navegador: cada amostra com T1/T2/T3 novos, a classe anterior do GIS (para '
      'comparar), o início de cada trecho, os destinos do T1, as divisas municipais e as OS de manutenção, limpeza e inspeção.')
    w('')
    w('| Alimentador | Por que | Municípios (km) | T1 / T2 / T3 novo (km) | T1 / T2 / T3 GIS (km) | Destinos do T1 |')
    w('|---|---|---|---:|---:|---|')
    for al, motivo in amostras:
        r = ALS[al]
        w('| `%s` | %s | %s | %s | %s | %s |' % (
            al, motivo, ', '.join('%s %s' % (m['nome'].title(), f0(m['km'])) for m in r['municipios'][:4]) + (' …' if len(r['municipios']) > 4 else ''),
            ' / '.join(f0(r['km'][c]) for c in CL), ' / '.join(f0(r['km_gis'].get(c, 0)) for c in CL),
            ', '.join('%s (%s)' % (d['municipio'].title(), d['tipo']) for d in r['destinos'][:5]) or 'nenhum (municipal)'))
    w('')
    # ---------- OS ----------
    w('## 8. OS na classificação nova')
    w('')
    if not resumo_os:
        w('OS não ligadas nesta rodada (`--sem-os`).')
    elif 'erro' in resumo_os:
        w('**OS não ligadas:** %s. Rode de novo `gera_reclass.py` quando o `gera_os_gis.py` terminar.' % resumo_os['erro'])
    else:
        c = resumo_os['contagem']
        info = resumo_os.get('indice_os') or {}
        met = ', '.join('%s %s' % (k, f0(v)) for k, v in info.items() if isinstance(v, (int, float)))
        w('Tabela `os` do índice: %s OS%s. Como o `gera_os_gis.py` ligou cada OS a um ativo (`metodo`): %s.' % (
            f0(resumo_os['total']), ' (gerada em %s)' % info['gerado'] if info.get('gerado') else '', met or '—'))
        w('')
        w('| Situação | OS | % |')
        w('|---|---:|---:|')
        for k, n in sorted(c.items(), key=lambda x: -x[1]):
            w('| %s | %s | %s |' % ('ligada a um trecho novo' if k == 'ligada' else k, f0(n), pct(n, resumo_os['total'])))
        w('')
        w('Distância do ativo ao vão escolhido: mediana %s m, 95%% até %s m (poste e chave ficam em cima do vão: 0 m).' % (
            f1(resumo_os['dist_mediana_m'] or 0), f1(resumo_os['dist_p95_m'] or 0)))
        w('')
        mt = collections.Counter()
        mg = collections.Counter()
        for a, b, g, n in resumo_os['matriz']:
            mt[(g, b)] += n
            mg[(g, a, b)] += n
        grupos = ['manutencao', 'limpeza', 'inspecao', 'outros']
        nome_g = {'manutencao': 'Manutenção', 'limpeza': 'Limpeza / poda / faixa', 'inspecao': 'Inspeção', 'outros': 'Outros'}
        w('| Grupo | T1 | T2 | T3 | total |')
        w('|---|---:|---:|---:|---:|')
        for g in grupos:
            s = sum(mt[(g, c)] for c in CL)
            w('| %s | %s | %s | %s | %s |' % (nome_g[g], *(f0(mt[(g, c)]) for c in CL), f0(s)))
        w('')
        w('Mesmas OS (manutenção + limpeza + inspeção) pela classe anterior do vão (linha) e pela nova (coluna) — a OS passa a '
          'contar na coluna:')
        w('')
        w('| GIS \\ ARGOS | T1 | T2 | T3 |')
        w('|---|---:|---:|---:|')
        for a in ('T1', 'T2', 'T3', '?'):
            vals = [sum(mg[(g, a, b)] for g in grupos[:3]) for b in CL]
            if sum(vals):
                w('| %s | %s | %s | %s |' % ('vazio' if a == '?' else a, *(f0(v) for v in vals)))
        w('')
        ad = resumo_os.get('al_diferente') or {}
        lig = c.get('ligada', 0)
        w('Alimentador do vão × alimentador da OS (`al_diferente`): 0 = o mesmo, %s; 1 = o vão é do alimentador do ativo mas a OS '
          'traz outro, %s; 2 = o vão a poucos metros é de um terceiro alimentador (cadastro do ativo desatualizado), %s. Nas '
          'listas da versão a OS aparece no alimentador do vão; a flag deixa a tela avisar ou filtrar.' % (
              '%s (%s)' % (f0(ad.get('0', 0)), pct(ad.get('0', 0), lig)), '%s (%s)' % (f0(ad.get('1', 0)), pct(ad.get('1', 0), lig)),
              '%s (%s)' % (f0(ad.get('2', 0)), pct(ad.get('2', 0), lig))))
        w('')
        w('Onde consultar: `os_reclass.sqlite` (tabela `os`: `num`, `grupo`, `trecho`, `classe`, `classe_gis`, `dist_m`, '
          '`motivo`, `al_ativo`, `al_diferente`) e `os_reclass.json` (resumo por alimentador × classe × grupo, por trecho, e a lista OS → trecho/classe).')
    w('')
    w('## 9. Como reproduzir')
    w('')
    w('```')
    w('cd gis\\reclass')
    w('py -3 -X utf8 gera_reclass.py                     # tudo (~12 min)')
    w('py -3 -X utf8 gera_reclass.py --als LD01010153 --saida C:\\temp\\teste   # só alguns alimentadores, em outra pasta')
    w('py -3 -X utf8 gera_reclass.py --param KM_RURAL_MIN=20 --param TRONCO_LOCAL_T1=1   # testar outra resposta das dúvidas')
    w('```')
    w('')
    w('Parâmetros usados: ' + ', '.join('`%s=%s`' % (k, v) for k, v in P.items()) + '.')
    md = '\n'.join(L) + '\n'
    with open(os.path.join(saida, 'RELATORIO_RECLASSIFICACAO.md'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(md)
    with open(os.path.join(saida, 'RELATORIO_RECLASSIFICACAO.html'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(md_html.converte(md, 'Relatório da reclassificação'))
    regras = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'REGRAS_RECLASSIFICACAO.md')
    if os.path.exists(regras):
        with open(regras, encoding='utf-8') as f:
            r = f.read()
        with open(os.path.join(saida, 'REGRAS_RECLASSIFICACAO.html'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(md_html.converte(r, 'Regras da reclassificação'))
    dados_mapa(saida, M, ALS, VAO, amostras)
    print(time.strftime('%H:%M:%S'), 'relatório e mapa de teste (%.0f s)' % (time.time() - t0), flush=True)


# ---------- mapa de teste ----------
def _ll(pts, tol):
    from gera_reclass import dp
    out = []
    for x, y in dp(pts, tol):
        la, lo = G.utm_ll(x, y)
        p = [round(la, 5), round(lo, 5)]
        if not out or out[-1] != p:
            out.append(p)
    return out if len(out) >= 2 else None


def dados_mapa(saida, M, ALS, VAO, amostras):
    from gera_reclass import cadeias
    sel = {al for al, _ in amostras}
    por_tr = collections.defaultdict(list)
    por_gis = collections.defaultdict(lambda: collections.defaultdict(list))
    muns = set()
    for vid, al, c, tt, tr, nv_, km, mu, fl, pts in VAO:
        if al in sel:
            por_tr[(al, tr, c)].append(pts)
            por_gis[al][tt or '3'].append(pts)
            muns.add(mu)
    info_tr = {t['id']: t for r in ALS.values() for t in r['trechos']}
    os_por = collections.defaultdict(list)
    arq = os.path.join(saida, 'os_reclass.sqlite')
    if os.path.exists(arq):
        db = sqlite3.connect('file:%s?mode=ro' % arq.replace('\\', '/'), uri=True)
        q = ('select num, grupo, esquema, al, trecho, classe, classe_gis, lat, lon, criada from os where trecho is not null '
             'and grupo in (\'manutencao\', \'limpeza\', \'inspecao\') and al in (%s) order by criada desc' % ','.join('?' * len(sel)))
        for num, g, esq, al, tr, c, cg, la, lo, cri in db.execute(q, sorted(sel)):
            if len(os_por[al]) < 1500:
                os_por[al].append([round(la, 5), round(lo, 5), c, g, (esq or '')[:60], num, tr, cg or '', cri or ''])
        db.close()
    out = {'gerado': time.strftime('%d/%m/%Y %H:%M'), 'als': []}
    for al, motivo in amostras:
        r = ALS[al]
        tol = 6 if sum(r['km'].values()) > 1200 else 3
        trs = []
        for (a, tr, c), segs in por_tr.items():
            if a != al:
                continue
            ls = [l for l in (_ll(s, tol) for s in cadeias(segs)) if l]
            if not ls:
                continue
            t = info_tr.get(tr, {})
            ini = t.get('inicio')
            trs.append({'id': tr, 'c': 'T%d' % c, 'km': t.get('km'), 'n': t.get('nivel'), 'pai': t.get('pai'),
                        'ini': ('%s %s' % (ini['tipo'], ini['nome'])) if ini else ('derivação sem equipamento' if t else 'sem topologia'),
                        'p': t.get('ponto'), 'ls': ls})
        trs.sort(key=lambda t: t['c'], reverse=True)      # T3 embaixo, T1 por cima
        gisl = {}
        for tt, segs in por_gis[al].items():
            gisl['T' + tt] = [l for l in (_ll(s, tol) for s in cadeias(segs)) if l]
        out['als'].append({'cod': al, 'motivo': motivo, 'km': r['km'], 'km_gis': r['km_gis'], 'municipios': r['municipios'][:8],
                           'raiz': r['raiz'], 'destinos': r['destinos'], 'trechos': trs, 'gis': gisl, 'os': os_por.get(al, [])})
    mg = []
    for mu in sorted(m for m in muns if m):
        rings = []
        for ring in M.mun_geom[mu]:
            l = _ll(ring, 60)
            if l and len(l) > 3:
                rings.append(l)
        mg.append({'nome': M.mun_nome[mu], 'r': rings})
    ug = []
    for i in range(1, len(M.urb_geom)):
        if M.urb_mun[i] in muns:
            rings = [l for l in (_ll(ring, 10) for ring in M.urb_geom[i]) if l and len(l) > 3]
            ug.append({'nome': M.urb_nome[i], 'r': rings})
    out['municipios'] = mg
    out['urbanos'] = ug
    with open(os.path.join(saida, 'mapa_teste_dados.js'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('window.RECLASS_TESTE = ')
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        f.write(';\n')
    print(time.strftime('%H:%M:%S'), 'mapa_teste_dados.js: %d alimentadores, %.1f MB' % (
        len(out['als']), os.path.getsize(os.path.join(saida, 'mapa_teste_dados.js')) / 1e6), flush=True)
