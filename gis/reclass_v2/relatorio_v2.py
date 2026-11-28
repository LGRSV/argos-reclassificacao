# Relatório antes × depois da reclassificação v2 (relatorio_comparacao.md + .html), a partir de metricas.json e os_reclass.sqlite.
# Uso: py -3 -X utf8 relatorio_v2.py
import collections
import json
import os
import sqlite3
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))


def f1(x):
    return ('%.1f' % x).replace('.', ',') if abs(x) < 1000 else '{:,.0f}'.format(x).replace(',', '.')


def n0(x):
    return '{:,}'.format(int(x)).replace(',', '.')


def pct(a, b):
    return ('%.1f%%' % (100 * a / b)).replace('.', ',') if b else '—'


def main():
    M = json.load(open(os.path.join(AQUI, 'metricas.json'), encoding='utf-8'))
    R = M['resumos']
    db = sqlite3.connect('file:%s?mode=ro' % os.path.join(AQUI, 'os_reclass.sqlite').replace(os.sep, '/'), uri=True)
    L = []
    w = L.append
    w('# Relatório antes × depois — reclassificação ARGOS v2')
    w('')
    w('> Gerado em %s por `gera_reclass_v2.py` + `relatorio_v2.py`, seguindo `REGRAS_RECLASSIFICACAO_ARGOS.md`. '
      '"Antes" = ARGOS 2.0 (site atual, T1 unificado); "depois" = v2 (T1 intermunicipal).' % M['gerado'])
    w('')

    ant, dep = collections.Counter(), collections.Counter()
    for r in R:
        for c in ('T1', 'T2', 'T3'):
            ant[c] += r['antes'][c]
            dep[c] += r['depois'][c]
    tot = sum(ant.values())
    w('## 1. Km por classe (322 alimentadores com página no ARGOS)')
    w('')
    w('| Classe | Antes (km) | Depois (km) | Diferença (km) | % da rede depois |')
    w('|---|---:|---:|---:|---:|')
    for c in ('T1', 'T2', 'T3'):
        w('| %s | %s | %s | %s | %s |' % (c, f1(ant[c]), f1(dep[c]), f1(dep[c] - ant[c]), pct(dep[c], tot)))
    w('| Total | %s | %s | %s | 100%% |' % (f1(tot), f1(sum(dep.values())), f1(sum(dep.values()) - tot)))
    w('')
    mud = db.execute('select classe_ant, classe, sum(m)/1000, count(*) from vao group by 1, 2 order by 1, 2').fetchall()
    w('Matriz de mudança (km de rede, vão a vão):')
    w('')
    w('| Antes → depois | km | vãos |')
    w('|---|---:|---:|')
    for a, b, k, n in mud:
        w('| %s → %s | %s | %s |' % (a, b, f1(k), n0(n)))
    w('')
    ntr_a = sum(r['trechos_antes'] for r in R)
    ntr_d = sum(r['trechos_depois'] for r in R)
    tr = db.execute('select classe, count(*), sum(novo) from trecho group by 1').fetchall()
    w('Trechos: %s antes → %s depois (%s).' % (n0(ntr_a), n0(ntr_d), ', '.join('%s %s, %s novos' % (c, n0(n), n0(nv or 0)) for c, n, nv in tr)))
    w('')

    # ---- validação ----
    erros = [(r['alimentador'], r['erros']) for r in R if r['erros']]
    conserva = all(abs(sum(r['antes'].values()) - sum(r['depois'].values())) < 0.01 for r in R)
    sem_topo = sum(r['sem_topologia'] for r in R)
    w('## 2. Validação')
    w('')
    w('| Métrica | Resultado |')
    w('|---|---|')
    w('| Conservação de km e vãos por alimentador | %s |' % ('ok nos %d' % len(R) if conserva else 'FALHOU'))
    w('| Erros de coerência (vão sem classe, T1 em T3, T3 antigo mudou, T1 desconectado, nome repetido) | %s |' %
      ('nenhum' if not erros else '; '.join('%s: %s' % e for e in erros[:10])))
    nv = db.execute('select count(*), sum(classe is null), sum(trecho is null) from vao').fetchone()
    w('| Vãos com classe e trecho | %s de %s |' % (n0(nv[0] - (nv[1] or 0)), n0(nv[0])))
    w('| T2 que não começa em DJ/religador | %s |' % n0(db.execute("select count(*) from trecho where classe='T2' and inicio_tipo not in ('DJ','79')").fetchone()[0]))
    w('| T3 novo que não começa em faca | %s |' % n0(db.execute("select count(*) from trecho where classe='T3' and novo=1 and inicio_tipo not in ('88','80','90')").fetchone()[0]))
    sd = [r['alimentador'] for r in R if r.get('se_na_divisa')]
    w('| SE na divisa (DJ tratado como do município vizinho) | %s |' % (', '.join(sd) if sd else 'nenhum caso nesta base'))
    w('| Vãos sem topologia (fora da árvore do DJ) | %s (classe herdada) |' % n0(sem_topo))
    w('| Alimentadores só no GIS, fora desta versão | GG01116257, LD01104052, LD01926241, PS01112193, PS01251118 |')
    w('')

    # ---- T1 ----
    com_t1 = [r for r in R if r['depois']['T1'] > 0]
    anc = collections.Counter()
    sedes_corte, div_desc_km = [], 0.0
    for r in R:
        for a in r['ancoras']:
            anc[(a['tipo'], 'usada' if a['usada'] else 'descartada', 'atrás de fusível' if a['corte_t3'] else 'livre')] += 1
            if a['tipo'] == 'sede' and a['corte_t3']:
                sedes_corte.append((r['alimentador'], r['municipios'].get(a['mun'], a['mun']), a['det'], a['corte_t3'], a['km_ate']))
            if a['tipo'] == 'divisa' and not a['usada']:
                div_desc_km += a['det']
    w('## 3. T1 intermunicipal')
    w('')
    w('- Alimentadores **com T1**: %d de %d; **sem T1** (todo dentro de um município, ou só cruzam divisa dentro de T3): %d.' %
      (len(com_t1), len(R), len(R) - len(com_t1)))
    pal = [r for r in R if r['mun_dj'] == '1721000']
    w('- Palmas (município do DJ = 1721000): %d alimentadores, %d com T1.' % (len(pal), sum(1 for r in pal if r['depois']['T1'] > 0)))
    w('')
    w('| Âncora | Situação | Caminho | Quantidade |')
    w('|---|---|---|---:|')
    for k in sorted(anc):
        w('| %s | %s | %s | %s |' % (k[0], k[1], k[2], n0(anc[k])))
    w('')
    w('Divisas descartadas (só cruzadas dentro de T3): %s km de rede no município de chegada, que ficam T3 (Dúvida 1).' % f1(div_desc_km))
    w('')
    if sedes_corte:
        w('Sedes alcançadas só atrás de fusível (o T1 vai até o fusível; o resto é T3):')
        w('')
        w('| Alimentador | Sede | Área urbana | Fusível onde o T1 para | km do DJ até a sede |')
        w('|---|---|---|---|---:|')
        for s in sorted(sedes_corte):
            w('| %s | %s | %s | %s | %s |' % (s[0], s[1], s[2], s[3], f1(s[4])))
        w('')

    # ---- facas ----
    fc = collections.Counter()
    for r in R:
        fc.update(r['facas'])
    kmf = db.execute("select coalesce(sum(m),0)/1000, count(*) from vao v where classe='T3' and classe_ant!='T3'").fetchone()
    w('## 4. Chaves faca (T3 novo)')
    w('')
    w('| Situação da faca (88/80/90 fechada) | Quantidade |')
    w('|---|---:|')
    for k, t in (('abre_T3', 'abre T3 (cabeça de derivação)'), ('lado_maior', 'derivação, mas do lado maior (linha principal)'),
                 ('em_serie', 'em série na linha (seccionamento)'), ('religador_depois', 'religador depois (seccionamento)'),
                 ('no_caminho_T1', 'no caminho do T1 novo'), ('dentro_T3', 'já dentro de T3'),
                 ('sem_rede_T1T2_depois', 'sem rede T1/T2 depois')):
        w('| %s | %s |' % (t, n0(fc.get(k, 0))))
    w('')
    w('Rede que virou T3 pelas facas: %s km (%s vãos).' % (f1(kmf[0]), n0(kmf[1])))
    w('')

    # ---- alimentadores que mais mudaram ----
    w('## 5. Alimentadores que mais mudaram')
    w('')
    top = db.execute('select al, sum(case when classe!=classe_ant then m else 0 end)/1000 k, sum(m)/1000 from vao group by al order by k desc limit 20').fetchall()
    rr = {r['alimentador']: r for r in R}
    w('| Alimentador | SE | km total | km que mudou de classe | T1 antes → depois | T2 antes → depois | T3 antes → depois |')
    w('|---|---|---:|---:|---|---|---|')
    for al, k, t in top:
        r = rr[al]
        w('| %s | %s | %s | %s | %s → %s | %s → %s | %s → %s |' % (al, r.get('se_nome') or '', f1(t), f1(k),
          f1(r['antes']['T1']), f1(r['depois']['T1']), f1(r['antes']['T2']), f1(r['depois']['T2']), f1(r['antes']['T3']), f1(r['depois']['T3'])))
    w('')

    # ---- exemplos concretos ----
    w('## 6. Exemplos concretos (alimentadores de conferência)')
    w('')
    conf = ['LD01065015', 'LD02059122', 'AL01031076', 'AL01003036', 'AL01020023', 'AL01099059', 'AL04060122', 'AL01042078',
            'LD03010004', 'AL01005098', 'AL01016065', 'AL01035052', 'AL01001037']
    for al in conf:
        r = rr.get(al)
        if not r:
            continue
        us = [a for a in r['ancoras'] if a['usada']]
        txt = ', '.join('%s %s (km %s%s)' % (a['tipo'], r['municipios'].get(a['mun'], a['mun']), f1(a['km_ate']),
                                              ', até o ' + a['corte_t3'] if a['corte_t3'] else '') for a in us[:6])
        if len(us) > 6:
            txt += ' e mais %d' % (len(us) - 6)
        trs = db.execute('select trecho, classe, km, inicio_chave, antes, novo from trecho where al=? and classe in (\'T1\',\'T2\') order by classe, length(trecho), trecho', (al,)).fetchall()
        w('- **%s** (%s, %s km): T1 %s → %s km, T2 %s → %s km, T3 %s → %s km. %s' % (
            al, r.get('se_nome') or '', f1(r['km']), f1(r['antes']['T1']), f1(r['depois']['T1']), f1(r['antes']['T2']), f1(r['depois']['T2']),
            f1(r['antes']['T3']), f1(r['depois']['T3']), ('Âncoras usadas: ' + txt + '.') if us else 'Sem âncora: sem T1.'))
        ts = []
        for t, c, k, ini, antes, novo in trs[:8]:
            a = json.loads(antes)
            ts.append('`%s` %s km desde %s (de %s)%s' % (t, f1(k), ini or 'poste', ', '.join('%s %s' % (x, f1(y)) for x, y in list(a.items())[:3]),
                                                      ' · novo' if novo else ''))
        if ts:
            w('  - ' + '; '.join(ts) + ('; …' if len(trs) > 8 else '') + '.')
    w('')

    # ---- OS ----
    w('## 7. OS na classificação nova')
    w('')
    tot_os = db.execute('select count(*) from os').fetchone()[0]
    w('Total de OS (índice + OS do site): %s.' % n0(tot_os))
    w('')
    w('| Método de ligação | OS | % |')
    w('|---|---:|---:|')
    for m, n in db.execute('select metodo, count(*) from os group by 1 order by 2 desc'):
        w('| %s | %s | %s |' % (m, n0(n), pct(n, tot_os)))
    w('')
    w('| Categoria | OS | com classe nova | mudaram de classe | T1→T2 | T2→T1 | T1/T2→T3 (faca) |')
    w('|---|---:|---:|---:|---:|---:|---:|')
    for cat, n, cc, mu, a, b, c in db.execute(
            "select categoria, count(*), sum(classe is not null), sum(mudou_classe), sum(classe_ant='T1' and classe='T2'), "
            "sum(classe_ant='T2' and classe='T1'), sum(classe_ant!='T3' and classe='T3') from os group by 1 order by 2 desc"):
        w('| %s | %s | %s | %s | %s | %s | %s |' % (cat, n0(n), n0(cc or 0), n0(mu or 0), n0(a or 0), n0(b or 0), n0(c or 0)))
    w('')
    w('OS executadas de limpeza de faixa por classe (antes → depois):')
    w('')
    w('| Classe | Antes | Depois |')
    w('|---|---:|---:|')
    a_ = dict(db.execute("select classe_ant, count(*) from os where categoria='limpeza_faixa' and situacao='EXECUTADA' and classe is not null group by 1").fetchall())
    d_ = dict(db.execute("select classe, count(*) from os where categoria='limpeza_faixa' and situacao='EXECUTADA' and classe is not null group by 1").fetchall())
    for c in ('T1', 'T2', 'T3'):
        w('| %s | %s | %s |' % (c, n0(a_.get(c, 0)), n0(d_.get(c, 0))))
    w('')
    w('Exemplos de OS que mudaram de classe:')
    w('')
    w('| OS | Categoria | Serviço | Alimentador | Antes | Depois | Método |')
    w('|---|---|---|---|---|---|---|')
    for row in db.execute("select num, categoria, esquema, al, trecho_ant, trecho, metodo from os where mudou_classe=1 and al in "
                          "('LD01065015','AL01031076','AL01099059','AL01003036','LD02059122') and categoria!='outros' "
                          "group by al, categoria order by al limit 15"):
        w('| %s | %s | %s | %s | %s | %s | %s |' % tuple(x or '' for x in row))
    w('')
    w('Tabela completa: `os_reclass.sqlite` → `os` (uma linha por OS: alimentador, vão, trecho e classe antes/depois, método) e '
      '`os_trecho` (OS lineares de limpeza/inspeção do site: todos os trechos cobertos, em metros).')
    w('')

    w('## 8. Conferência visual (mapa_conferencia.html, prints/)')
    w('')
    w('13 alimentadores conferidos no Edge headless, antes e depois, mais 2 vistas de perto:')
    w('')
    w('- **LD01065015** (intermunicipal longo, 2.758 km): o T1 segue a LD de Pedro Afonso até as entradas de Santa Maria, Centenário e '
      'Recursolândia e para no fusível antes de Itacajá; os ramais de religador que ficaram fora do caminho mantêm os nomes (T2-A…T2-P). '
      'De perto, o T1 é contínuo: os tocos de 1–2 vãos até os fusíveis entram no T1 (R1.6).')
    w('- **AL04060122 / AL01099059** (urbanos de Palmas): sem T1; o antigo T1 vira T2 aberto pelo DJ e pelos religadores do tronco. '
      'Atenção: no AL04060122 a faca 8806762122 abre o T3-AC (1,1 km) ao longo de uma avenida — é derivação pela regra, mas vale conferir em campo (Dúvida 2).')
    w('- **AL01031076** (religador no meio): o T1 passa o religador e vai até as divisas com Aliança (2,8 e 6,1 km); o resto do tronco vira T2-C/T2-D novos.')
    w('- **AL01003036**: o T1 vai do DJ (Alvorada) até a divisa de Figueirópolis passando por dois religadores; T2-G continua depois da divisa.')
    w('- **LD03010004**: o T1 liga Araguaína a Carmolândia, Aragominas, Santa Fé do Araguaia, Araguanã e Muricilândia; divisas só cruzadas em T3 ficam tracejadas (descartadas).')
    w('')
    w('## 9. Arquivos')
    w('')
    w('| Arquivo | Conteúdo |')
    w('|---|---|')
    w('| `REGRAS_RECLASSIFICACAO_ARGOS.md/.html` | regras, algoritmo, ligação de OS, métricas e dúvidas |')
    w('| `gera_reclass_v2.py` | gerador (só lê o site, o GIS e o índice) |')
    w('| `estado_reclass.txt` | rede do estado no formato do `site/dados/vizinhos/estado.txt` + 4ª coluna T3 |')
    w('| `trechos_reclass.json` | por alimentador: resumo, âncoras e trechos (classe, km, municípios, início, pai, de onde veio) |')
    w('| `os_reclass.sqlite` | tabelas `vao`, `trecho`, `os`, `os_trecho` |')
    w('| `mapa_conferencia.html` | mapa autônomo (Leaflet + satélite Esri) com os alimentadores de conferência |')
    w('| `prints/` | capturas do mapa conferidas no Edge |')
    out = os.path.join(AQUI, 'relatorio_comparacao.md')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')
    print('ok', out)
    subprocess.run([sys.executable, '-X', 'utf8', os.path.join(AQUI, 'md_html_v2.py'), out], check=True)


if __name__ == '__main__':
    main()
