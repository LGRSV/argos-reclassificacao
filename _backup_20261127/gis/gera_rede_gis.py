# Redesenha a rede do mapa do estado (site/dados/vizinhos/estado.txt: T1 e T2 de cada alimentador) a partir dos vãos de
# média tensão da base GIS (rede_gsa_blocos.gpkg, camada vaos_mt; TIPO_TRECHO 1 = T1, 2 = T2).
# Mesmo formato de antes (scripts/gera_trechos.py, estado_txt): "código<TAB>T1<TAB>T2", linhas separadas por espaço,
# polilinhas do Google em 1e-4 grau com a diferença acumulando pelo arquivo inteiro. Guarda uma cópia do arquivo antigo.
# Uso: py -3 gera_rede_gis.py [tolerância em metros, padrão 15]
import collections
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402

SITE = os.path.join(G.ARGOS, 'site')
VIZ = os.path.join(SITE, 'dados', 'vizinhos')
TOL = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0


def encaixa(segs, tol=5.0):
    """Os vãos do GIS nem sempre fecham no mesmo vértice: pontas a menos de tol metros viram o mesmo nó."""
    grade, reps = {}, []
    def rep(p):
        cx, cy = int(p[0] // tol), int(p[1] // tol)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for r in grade.get((cx + dx, cy + dy), ()):
                    if (r[0] - p[0]) ** 2 + (r[1] - p[1]) ** 2 <= tol * tol:
                        return r
        grade.setdefault((cx, cy), []).append(p)
        return p
    out = []
    for s in segs:
        s = list(s)
        s[0], s[-1] = rep(s[0]), rep(s[-1])
        out.append(s)
    return out


def cadeias(segs):
    """Junta os vãos (cada um uma lista de pontos) em linhas contínuas, quebrando nas derivações."""
    q = lambda p: (round(p[0] * 2), round(p[1] * 2))      # nó: meio metro
    adj = collections.defaultdict(list)
    for i, s in enumerate(segs):
        adj[q(s[0])].append(i)
        adj[q(s[-1])].append(i)
    usado = [False] * len(segs)
    out = []

    def anda(no, i):
        linha = []
        while True:
            usado[i] = True
            s = segs[i]
            pts = s if q(s[0]) == no else s[::-1]
            linha.extend(pts if not linha else pts[1:])
            no = q(pts[-1])
            prox = [j for j in adj[no] if not usado[j]]
            if len(adj[no]) != 2 or not prox:
                return linha
            i = prox[0]

    for no, l in adj.items():                              # começa nas pontas e derivações
        if len(l) != 2:
            for i in l:
                if not usado[i]:
                    out.append(anda(no, i))
    for i in range(len(segs)):                             # o que sobrou (anéis)
        if not usado[i]:
            out.append(anda(q(segs[i][0]), i))
    return out


def dp(pts, tol):
    """Douglas-Peucker (em metros, UTM)."""
    if len(pts) < 3:
        return pts
    manter = [False] * len(pts)
    manter[0] = manter[-1] = True
    pilha = [(0, len(pts) - 1)]
    t2 = tol * tol
    while pilha:
        a, b = pilha.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        mx, mi = -1.0, -1
        for i in range(a + 1, b):
            x, y = pts[i]
            if L2 == 0:
                d = (x - x1) ** 2 + (y - y1) ** 2
            else:
                t = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / L2))
                d = (x - x1 - t * dx) ** 2 + (y - y1 - t * dy) ** 2
            if d > mx:
                mx, mi = d, i
        if mx > t2:
            manter[mi] = True
            pilha += [(a, mi), (mi, b)]
    return [p for p, m in zip(pts, manter) if m]


def enc_num(v):
    v = ~(v << 1) if v < 0 else v << 1
    s = []
    while v >= 0x20:
        s.append(chr((0x20 | (v & 0x1f)) + 63))
        v >>= 5
    s.append(chr(v + 63))
    return ''.join(s)


def main():
    base = G.pasta_gpkg()
    if not base:
        raise SystemExit('Não achei a base GIS.')
    t0 = time.time()
    con = sqlite3.connect('file:%s?mode=ro' % os.path.join(base, 'rede_gsa_blocos.gpkg').replace('\\', '/'), uri=True)
    srs = G.srs_da_camada(con, 'vaos_mt')
    por = collections.defaultdict(lambda: {'1': [], '2': [], '3': []})
    todos = set()
    caixa = {}
    for al, tt, est, blob in con.execute('select Alimentador, TIPO_TRECHO, Estado, geom from vaos_mt'):
        if not al or est == 'Removed':
            continue
        todos.add(al)
        for parte in G.geom(blob):
            if len(parte) < 2:
                continue
            for x, y in (parte[0], parte[-1]):             # caixa do alimentador: a rede inteira (T1, T2, T3 e sem classe)
                lat, lon = G.para_ll(srs, x, y)
                b = caixa.setdefault(al, [lat, lon, lat, lon])
                b[0], b[1], b[2], b[3] = min(b[0], lat), min(b[1], lon), max(b[2], lat), max(b[3], lon)
            if tt in ('1', '2', '3'):
                por[al][tt].append(parte)
    # alimentador quase todo em T3 (T1+T2 com menos de 200 m): o T3 entra como T2, para ele não sumir do mapa
    comp = lambda ss: sum(math.dist(a, b) for s in ss for a, b in zip(s, s[1:]))
    promovidos = []
    for al, d in por.items():
        if comp(d['1']) + comp(d['2']) < 200 and d['3']:
            d['2'] = d['2'] + d['3']
            promovidos.append(al)
    print('alimentadores com T3 desenhado como T2 (sem T1/T2 no cadastro):', ', '.join(sorted(promovidos)) or 'nenhum')

    # alimentadores sem rede MT desenhável (pedido do usuário): com rede BT de verdade (> 1 km), a BT entra no lugar do T2;
    # os outros viram um ponto (tracinho de ~11 m) no centro do que tiverem no GIS (vão MT, trafo)
    padrao = lambda a: bool(a) and (bool(re.fullmatch(r'[A-Z]{2}\d{8}', a)) or a in todos)
    com_mt = {a for a, d in por.items() if comp(d['1']) + comp(d['2']) >= 1}
    sem_mt = lambda a: a not in com_mt
    centro = collections.defaultdict(lambda: [0.0, 0.0, 0])
    bt = {}                                   # (a BT agora é camada própria, laranja: aqui todos viram ponto)
    eto = sqlite3.connect('file:%s?mode=ro' % os.path.join(base, 'rede_gsa_eto.gpkg').replace(os.sep, '/'), uri=True)
    for al, blob in eto.execute('select Alimentador, geom from transformadores'):
        if padrao(al) and sem_mt(al):
            for parte in G.geom(blob):
                for x, y in parte:
                    c_ = centro[al]; c_[0] += x; c_[1] += y; c_[2] += 1
    eto.close()
    for al, d in por.items():
        if sem_mt(al):
            for s_ in d['1'] + d['2'] + d['3']:
                for x, y in s_:
                    c_ = centro[al]; c_[0] += x; c_[1] += y; c_[2] += 1
    com_bt = []
    for al, segs in bt.items():
        if comp(segs) > 1000:
            por[al]['2'] = por[al]['2'] + segs
            todos.add(al)
            com_bt.append('%s (%.1f km de BT)' % (al, comp(segs) / 1000))
            for s_ in segs:
                for x, y in (s_[0], s_[-1]):
                    lat, lon = G.para_ll(srs, x, y)
                    b = caixa.setdefault(al, [lat, lon, lat, lon])
                    b[0], b[1], b[2], b[3] = min(b[0], lat), min(b[1], lon), max(b[2], lat), max(b[3], lon)
    print('sem rede MT, desenhados pela rede BT:', ', '.join(com_bt) or 'nenhum')
    pontos = {}
    for al, (sx, sy, n) in centro.items():
        if n and not (al in por and comp(por[al]['1']) + comp(por[al]['2']) >= 1):
            lat, lon = G.para_ll(srs, sx / n, sy / n)       # (EPSG:31982 nas duas camadas)
            pontos[al] = (lat, lon)
            todos.add(al)
            caixa.setdefault(al, [lat, lon, lat, lon])
    print('vãos lidos em %.0f s; %d alimentadores, %d com T1/T2' % (time.time() - t0, len(todos), len(por)))

    linhas_txt = []
    la0 = lo0 = 0
    for al in sorted(por):
        cols = [al]
        for tt in ('1', '2'):
            partes = []
            for c in cadeias(encaixa(por[al][tt])):
                c = dp(c, TOL)
                ll = []
                for x, y in c:
                    lat, lon = G.para_ll(srs, x, y)
                    p = (round(lat * 1e4), round(lon * 1e4))
                    if not ll or ll[-1] != p:
                        ll.append(p)
                if len(ll) < 2:
                    continue
                s = []
                for la, lo in ll:
                    s.append(enc_num(la - la0) + enc_num(lo - lo0))
                    la0, lo0 = la, lo
                partes.append(''.join(s))
            cols.append(' '.join(partes))
        if cols[1] or cols[2]:
            linhas_txt.append('\t'.join(cols))
            pontos.pop(al, None)
    for al, (lat, lon) in sorted(pontos.items()):      # ponto: tracinho de 1e-4 grau (~11 m), no T2
        s_ = ''
        for la, lo in ((round(lat * 1e4), round(lon * 1e4)), (round(lat * 1e4), round(lon * 1e4) + 1)):
            s_ += enc_num(la - la0) + enc_num(lo - lo0)
            la0, lo0 = la, lo
        linhas_txt.append('\t'.join([al, '', s_]))
    print('como ponto:', ', '.join(sorted(pontos)) or 'nenhum')
    txt = '\n'.join(linhas_txt) + '\n'

    # guarda o arquivo antigo uma vez só
    est = os.path.join(VIZ, 'estado.txt')
    bkp = os.path.join(VIZ, 'estado.antes_gis.txt')
    if os.path.exists(est) and not os.path.exists(bkp):
        shutil.copy2(est, bkp)
    ind = os.path.join(VIZ, 'indice.json')
    if os.path.exists(ind) and not os.path.exists(ind + '.antes_gis'):
        shutil.copy2(ind, ind + '.antes_gis')
    with open(est, 'w', encoding='utf-8', newline='\n') as f:
        f.write(txt)
    with open(ind, encoding='utf-8') as f:
        j = json.load(f)
    dados = txt.encode('utf-8')
    j['estado'] = [hashlib.md5(dados).hexdigest()[:8], len(dados)]
    with open(ind, 'w', encoding='utf-8') as f:
        json.dump(j, f, ensure_ascii=False, separators=(',', ':'))
    # alimentadores do GIS (para a busca e o mapa saberem quais existem): código, caixa e se tem página no site
    paginas = set(os.listdir(os.path.join(SITE, 'alimentadores')))
    novos = sorted(a for a in todos if a not in paginas)
    with open(os.path.join(SITE, 'dados', 'alimentadores_gis.json'), 'w', encoding='utf-8') as f:
        json.dump({'gerado': time.strftime('%Y-%m-%d %H:%M'), 'total': len(todos), 'sem_pagina': novos,
                   'caixa': {a: [round(v, 5) for v in b] for a, b in caixa.items()}}, f, ensure_ascii=False, separators=(',', ':'))
    print('estado.txt: %d alimentadores desenhados, %.0f KB (tolerância %.0f m)' % (len(linhas_txt), len(dados) / 1024, TOL))
    print('Alimentadores no GIS sem página no ARGOS:', ', '.join(novos) or 'nenhum')


if __name__ == '__main__':
    main()
