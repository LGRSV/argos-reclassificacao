# Redesenha a rede do mapa do estado (site/dados/vizinhos/estado.txt: T1 e T2 de cada alimentador) a partir dos vãos de
# média tensão da base GIS (rede_gsa_blocos.gpkg, camada vaos_mt; TIPO_TRECHO 1 = T1, 2 = T2).
# Mesmo formato de antes (scripts/gera_trechos.py, estado_txt): "código<TAB>T1<TAB>T2", linhas separadas por espaço,
# polilinhas do Google em 1e-4 grau com a diferença acumulando pelo arquivo inteiro. Guarda uma cópia do arquivo antigo.
# Uso: py -3 gera_rede_gis.py [tolerância em metros, padrão 15]
import collections
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402

SITE = os.path.join(G.ARGOS, 'site')
VIZ = os.path.join(SITE, 'dados', 'vizinhos')
TOL = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0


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
    por = collections.defaultdict(lambda: {'1': [], '2': []})
    todos = set()
    for al, tt, est, blob in con.execute('select Alimentador, TIPO_TRECHO, Estado, geom from vaos_mt'):
        if not al or est == 'Removed':
            continue
        todos.add(al)
        if tt not in ('1', '2'):
            continue
        for parte in G.geom(blob):
            if len(parte) >= 2:
                por[al][tt].append(parte)
    print('vãos lidos em %.0f s; %d alimentadores, %d com T1/T2' % (time.time() - t0, len(todos), len(por)))

    linhas_txt = []
    la0 = lo0 = 0
    caixa = {}
    for al in sorted(por):
        cols = [al]
        for tt in ('1', '2'):
            partes = []
            for c in cadeias(por[al][tt]):
                c = dp(c, TOL)
                ll = []
                for x, y in c:
                    lat, lon = G.para_ll(srs, x, y)
                    p = (round(lat * 1e4), round(lon * 1e4))
                    if not ll or ll[-1] != p:
                        ll.append(p)
                    b = caixa.setdefault(al, [lat, lon, lat, lon])
                    b[0], b[1], b[2], b[3] = min(b[0], lat), min(b[1], lon), max(b[2], lat), max(b[3], lon)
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
