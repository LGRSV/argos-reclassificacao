# Reclassificação ARGOS dos trechos de média tensão em T1 / T2 / T3 (regras em REGRAS_RECLASSIFICACAO.md, nesta pasta).
#   T1 = intermunicipal (caminho da saída da SE até a entrada de cada outro município atendido)
#   T2 = primeira ramificação (linhas que nascem no T1, ou na SE quando o alimentador não tem T1)
#   T3 = segunda ramificação em diante (o que pendura de uma linha T2)
#   Continuação de uma linha numa derivação: primeiro o PORTE (o lado com 3x ou mais km abaixo segue a linha, tenha ou não
#   fusível); entre lados de porte parecido, o que não começa com fusível / fusível religadora / trip saver (40/41/44), depois
#   o km na mesma zona de proteção. Faca, interruptora e religador de linha (79) não marcam ramal.
#   Derivação curta fica na linha de cima (não abre T2/T3): sem equipamento < KM_DERIV_MIN; com equipamento < KM_RAMAL_EQ_MIN.
#   Raiz: equipamento de topo mais perto da SE do alimentador; se ele está a mais de 500 m dela e a rede passa a menos de
#   200 m, a raiz é o nó junto à SE.
# Só lê a base GIS (GPKG) e o índice do ARGOS (%LOCALAPPDATA%\ARGOS\indice_gis.sqlite, tabela os); grava tudo nesta pasta.
# Uso: py -3 -X utf8 gera_reclass.py [--als AL1,AL2,...] [--sem-os] [--saida PASTA]
import argparse
import collections
import heapq
import json
import math
import os
import re
import sqlite3
import sys
import time
import unicodedata

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
import gis_lib as G  # noqa: E402

PARAMETROS = {
    'NO_M': 0.5,             # pontas de vão a menos disso são o mesmo nó
    'EMENDA_M': 25.0,        # ilha a até 25 m da rede ligada: falha de desenho, emenda
    'ILHA_M': 2000.0,        # ilha a até 2 km: emenda longa (marcada); mais longe: classe anterior do GIS
    'KM_URB_MIN': 0.3,       # km de rede dentro da cidade de outro município para ela virar destino do T1
    'KM_RURAL_MIN': 5.0,     # km de rede rural em outro município (sem chegar na cidade) para virar destino do T1
    'LOOK_VAOS': 3,          # procura o equipamento de início de ramal até 3 vãos / 300 m abaixo da derivação
    'LOOK_M': 300.0,
    'OS_RAIO_M': 200.0,      # ativo da OS até 200 m de um vão de MT
    'CELULA_MUN_M': 100.0,   # malha dos municípios / núcleos urbanos
    'TOL_DESENHO_M': 15.0,   # Douglas-Peucker do estado_reclass.txt (como o gera_rede_gis.py)
    'TRONCO_LOCAL_T1': False,  # alimentador sem T1: o tronco principal vira T1 (padrão: fica T2)
    'RAIZ_SE_ALERTA_M': 2000.0,
    'RAZAO_PORTE': 3.0,      # na derivação, o lado com >= 3x o km abaixo do segundo maior segue a linha (com ou sem fusível)
    'KM_DERIV_MIN': 0.5,     # derivação sem nenhum equipamento e com menos km abaixo que isso fica na linha de cima
    'KM_RAMAL_EQ_MIN': 0.1,  # derivação com chave/fusível/trip saver, mas com menos que isso (fusível de um trafo): idem
    'RAIZ_SE_OK_M': 500.0,   # raiz a até 500 m da SE do alimentador: aceita
    'RAIZ_SE_NO_M': 200.0,   # nó do alimentador a até 200 m da SE vira a raiz quando o topo está
    'RAIZ_SE_FOLGA_M': 250.0,  # ... mais de 250 m mais longe da SE que esse nó (ou a mais de 500 m dela)
}
P = PARAMETROS
DEBUG = os.environ.get('RECLASS_DEBUG', '')
# peso de "início de ramal" do equipamento: fusível, fusível religadora e trip saver marcam ramal; religador de linha (79),
# faca, interruptora e tripolar são do tronco (seccionamento / proteção de tronco) e não marcam
PESO = {'FU': 2, 'FR': 2, 'Trip saver': 2, 'RD': 0, 'CF': 0, 'IS': 0, 'CT': 0}


def peso_equip(d):
    if d[2] == 'RD':
        return PESO['Trip saver'] if tipo_equip(d[1], d[2]) == 'Trip saver' else PESO['RD']
    return PESO.get(d[2], 0)
NOME_TIPO = {'FU': 'Chave fusível', 'FR': 'Chave fusível religadora', 'RD': 'Religador', 'CF': 'Chave faca',
             'IS': 'Chave interruptora', 'CT': 'Chave tripolar'}


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def ro(arq):
    return sqlite3.connect('file:%s?mode=ro' % os.path.join(G.pasta_gpkg(), arq).replace('\\', '/'), uri=True)


def tipo_equip(nome, st):
    """Tipo legível do equipamento: trip saver (RD 40/41/44) separado do religador (RD 79)."""
    st = (st or '')[:2]
    nome = nome or ''
    if st == 'RD':
        return 'Trip saver' if nome[:2] in ('40', '41', '44') else 'Religador'
    return NOME_TIPO.get(st, 'Equipamento')


# ---------- UTM 22S: ida (lat/lon → UTM), a volta é G.utm_ll ----------
_a, _f = 6378137.0, 1 / 298.257222101
_e2 = _f * (2 - _f)
_ep2 = _e2 / (1 - _e2)
_k0 = 0.9996


def ll_utm(lat, lon, zona=22):
    phi, lam = math.radians(lat), math.radians(lon)
    lam0 = math.radians(zona * 6 - 183)
    s, c, t = math.sin(phi), math.cos(phi), math.tan(phi)
    n = _a / math.sqrt(1 - _e2 * s * s)
    T, C, A = t * t, _ep2 * c * c, c * (lam - lam0)
    e2, e4, e6 = _e2, _e2 ** 2, _e2 ** 3
    m = _a * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
              + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi) - (35 * e6 / 3072) * math.sin(6 * phi))
    x = _k0 * n * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * _ep2) * A ** 5 / 120) + 500000.0
    y = _k0 * (m + n * t * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * A ** 4 / 24
                            + (61 - 58 * T + T * T + 600 * C - 330 * _ep2) * A ** 6 / 720)) + 10000000.0
    return x, y


# ---------- desenho: as mesmas funções do gis/gera_rede_gis.py (copiadas para não depender dos argumentos dele) ----------
def cadeias(segs):
    q = lambda p: (round(p[0] * 2), round(p[1] * 2))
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

    for no, l in adj.items():
        if len(l) != 2:
            for i in l:
                if not usado[i]:
                    out.append(anda(no, i))
    for i in range(len(segs)):
        if not usado[i]:
            out.append(anda(q(segs[i][0]), i))
    return out


def dp(pts, tol):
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


class Codificador:
    """Polilinhas do Google em 1e-4 grau, a diferença acumulando pelo arquivo inteiro (formato do estado.txt)."""
    def __init__(self):
        self.la0 = self.lo0 = 0

    def linha(self, ll):
        s = []
        for la, lo in ll:
            s.append(enc_num(la - self.la0) + enc_num(lo - self.lo0))
            self.la0, self.lo0 = la, lo
        return ''.join(s)


def para_e4(c, tol):
    ll = []
    for x, y in dp(c, tol):
        lat, lon = G.utm_ll(x, y)
        p = (round(lat * 1e4), round(lon * 1e4))
        if not ll or ll[-1] != p:
            ll.append(p)
    return ll if len(ll) >= 2 else None


# ---------- malha de municípios e núcleos urbanos ----------
class Malha:
    def __init__(self, cel):
        self.cel = cel
        c = ro('rede_gsa_complementares.gpkg')
        self.mun_nome = ['']
        self.mun_ibge = ['']
        polis = []
        for nome, ibge, blob in c.execute('select Name, "Código do IBGE", geom from municipios_gsa'):
            g = G.geom(blob)
            if g:
                self.mun_nome.append(nome or '')
                self.mun_ibge.append(ibge or '')
                polis.append(g)
        urb = []
        self.urb_nome = ['']
        for nome, blob in c.execute("select Name, geom from urbano_rural where Tipo = 'Urbano'"):
            g = G.geom(blob)
            if g:
                urb.append(g)
                self.urb_nome.append(nome or '')
        xs = [p[0] for g in polis for r in g for p in r]
        ys = [p[1] for g in polis for r in g for p in r]
        self.x0, self.y0 = min(xs) - cel, min(ys) - cel
        self.nc = int((max(xs) - self.x0) / cel) + 2
        self.nr = int((max(ys) - self.y0) / cel) + 2
        self.mun = np.zeros((self.nr, self.nc), dtype=np.int16)
        self.urb = np.zeros((self.nr, self.nc), dtype=np.int16)
        self.mun_geom = [None] + polis
        self.urb_geom = [None] + urb
        for i, g in enumerate(polis, 1):
            self._pinta(g, i, self.mun)
        for i, g in enumerate(urb, 1):
            self._pinta(g, i, self.urb)
        # município de cada núcleo urbano: o do centro dele
        self.urb_mun = [0]
        for g in urb:
            pts = [p for r in g for p in r]
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            self.urb_mun.append(self.mun_em(cx, cy))

    def _pinta(self, rings, idx, R):
        x1, y1, x2, y2 = [], [], [], []
        for r in rings:
            if len(r) < 3:
                continue
            a = np.asarray(r, dtype=float)
            b = np.roll(a, -1, axis=0)
            x1.append(a[:, 0]); y1.append(a[:, 1]); x2.append(b[:, 0]); y2.append(b[:, 1])
        if not x1:
            return
        x1, y1, x2, y2 = (np.concatenate(v) for v in (x1, y1, x2, y2))
        cel = self.cel
        r0 = max(0, int((min(y1.min(), y2.min()) - self.y0) / cel) - 1)
        r1 = min(self.nr - 1, int((max(y1.max(), y2.max()) - self.y0) / cel) + 1)
        ordem = np.argsort(np.minimum(y1, y2))
        x1, y1, x2, y2 = x1[ordem], y1[ordem], x2[ordem], y2[ordem]
        ymn = np.minimum(y1, y2)
        ymx = np.maximum(y1, y2)
        for r in range(r0, r1 + 1):
            yc = self.y0 + (r + 0.5) * cel
            k = np.searchsorted(ymn, yc, side='right')
            if k == 0:
                continue
            m = ymx[:k] > yc
            m &= ymn[:k] <= yc
            if not m.any():
                continue
            a1, b1, a2, b2 = x1[:k][m], y1[:k][m], x2[:k][m], y2[:k][m]
            xi = np.sort(a1 + (yc - b1) * (a2 - a1) / (b2 - b1))
            for xa, xb in zip(xi[0::2], xi[1::2]):
                c0 = max(0, int(math.ceil((xa - self.x0) / cel - 0.5)))
                c1 = min(self.nc - 1, int(math.floor((xb - self.x0) / cel - 0.5)))
                if c1 >= c0:
                    R[r, c0:c1 + 1] = idx

    def _cel(self, x, y):
        return int((y - self.y0) / self.cel), int((x - self.x0) / self.cel)

    def mun_em(self, x, y):
        r, c = self._cel(x, y)
        if not (0 <= r < self.nr and 0 <= c < self.nc):
            return 0
        v = int(self.mun[r, c])
        if v:
            return v
        for d in (1, 2, 3):                      # borda da malha: a célula vizinha mais perto que tem município
            bloco = self.mun[max(0, r - d):r + d + 1, max(0, c - d):c + d + 1]
            nz = bloco[bloco > 0]
            if nz.size:
                return int(np.bincount(nz).argmax())
        return 0

    def urb_em(self, x, y):
        r, c = self._cel(x, y)
        if not (0 <= r < self.nr and 0 <= c < self.nc):
            return 0
        return int(self.urb[r, c])


# ---------- leitura da base ----------
def le_base(filtro):
    t0 = time.time()
    b = ro('rede_gsa_blocos.gpkg')
    V = collections.defaultdict(list)        # alimentador → [(Id, tt, uso, bloco, km, pts)]
    n = 0
    for vid, al, est, tt, uso, ob, km, blob in b.execute(
            'select Id, Alimentador, Estado, TIPO_TRECHO, Uso, ID_OBJ_BLOCO, compr_geom_m, geom from vaos_mt'):
        if not al or est == 'Removed' or (filtro and al not in filtro):
            continue
        g = G.geom(blob)
        pts = [p for parte in g for p in parte] if len(g) == 1 else None
        if pts is None:                       # multilinha com mais de uma parte: junta na ordem (são contíguas no GIS)
            pts = []
            for parte in g:
                pts.extend(parte if not pts else parte[1:] if parte and pts[-1] == parte[0] else parte)
        if len(pts) < 2:
            continue
        if km is None:
            km = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        V[al].append((vid, tt or '', uso or '', ob or '', km / 1000.0, pts))
        n += 1
    log('vãos de MT: %d em %d alimentadores (%.0f s)' % (n, len(V), time.time() - t0))
    J = collections.defaultdict(list)
    for al, blob in b.execute('select Alimentador, geom from jumpers_mt'):
        if not al or (filtro and al not in filtro):
            continue
        g = G.geom(blob)
        pts = [p for parte in g for p in parte]
        if len(pts) >= 2:
            J[al].append((pts[0], pts[-1]))
    e = ro('rede_gsa_eto.gpkg')
    D = {}                                   # Id → (fid, Name, prefixo do Style, NA?, [alimentadores], bloco de cima, (x, y))
    for fid, i, nome, st, es, al, ob, blob in e.execute(
            'select fid, Id, Name, "Style Subcode", "Estado Normal", Alimentador, ID_OBJ_BLOCO, geom from equipamentos_isolacao'
            ' where "Tipo de Rede" = \'MV\''):
        g = G.geom(blob)
        if not g or not g[0]:
            continue
        st = st or ''
        na = es == 'Open' or ',NA' in st.replace(' ', '') or ', Open' in st
        D[i] = (fid, nome or '', st[:2], na, [a.strip() for a in (al or '').split(',') if a.strip()], ob or '', g[0][0])
    c = ro('rede_gsa_complementares.gpkg')
    SE = []
    for nome, blob in c.execute('select Nome, geom from subestacoes'):
        pts = [p for parte in G.geom(blob) for p in parte]
        if pts:
            lon = sum(p[0] for p in pts) / len(pts)
            lat = sum(p[1] for p in pts) / len(pts)
            SE.append((nome or '',) + ll_utm(lat, lon))
    log('jumpers %d, equipamentos de MT %d, subestações %d (%.0f s)' % (sum(map(len, J.values())), len(D), len(SE), time.time() - t0))
    return V, J, D, SE


def topos(D):
    """Equipamento de topo (subindo pelo bloco de cima) de cada equipamento."""
    memo = {}
    for i in D:
        cad = []
        j = i
        while j in D and j not in memo and j not in cad:
            cad.append(j)
            up = D[j][5]
            if not up or up not in D:
                break
            j = up
        topo = memo.get(j, j) if j in D else cad[-1]
        if j in cad:                         # chegou no fim da cadeia (ou num laço)
            topo = cad[-1]
        for k in cad:
            memo[k] = topo
    return memo


# ---------- processamento de um alimentador ----------
def processa(al, V, J, D, NA_POR_AL, TOPO, SE_XY, SE_NOME, M, se_alvo=None):
    nnos = 0
    chave_no = {}
    na_keys = NA_POR_AL.get(al, set())
    xy = []

    def no(p, blk):
        nonlocal nnos
        k = (round(p[0] / P['NO_M']), round(p[1] / P['NO_M']))
        if k in na_keys:
            k = k + (blk,)
        i = chave_no.get(k)
        if i is None:
            i = chave_no[k] = nnos
            nnos += 1
            xy.append(p)
        return i

    nv = len(V)
    EU, EV, EL, EK, EB = [], [], [], [], []      # pontas, comprimento (km), tipo (0 vão, 1 jumper, 2 emenda, 3 ilha), bloco
    for vid, tt, uso, ob, km, pts in V:
        EU.append(no(pts[0], ob)); EV.append(no(pts[-1], ob)); EL.append(km); EK.append(0); EB.append(ob)
    for a, b in J.get(al, ()):
        u, v = no(a, ''), no(b, '')
        if u != v:
            EU.append(u); EV.append(v); EL.append(math.dist(a, b) / 1000.0); EK.append(1); EB.append('')
    adj = [[] for _ in range(nnos)]
    for ei in range(len(EU)):
        if EU[ei] != EV[ei]:
            adj[EU[ei]].append(ei)
            adj[EV[ei]].append(ei)
    nxy = np.asarray(xy, dtype=float)

    # ----- raiz -----
    # SE do alimentador: a dos irmãos (mesmo sufixo do código) quando eles concordam; senão a mais perto de cada nó.
    dse = np.hypot(nxy[:, None, 0] - SE_XY[None, :, 0], nxy[:, None, 1] - SE_XY[None, :, 1]) if len(nxy) * len(SE_XY) < 4e7 else None
    if dse is not None:
        d_any = dse.min(axis=1)                    # distância de cada nó à SE mais perto (qualquer uma)
        d_alvo = dse[:, se_alvo] if se_alvo is not None else d_any   # e à SE do alimentador
    else:
        d_any = d_alvo = None
    raiz, raiz_eq, raiz_como = None, None, ''
    cont = collections.Counter(TOPO[ob] for _, _, _, ob, _, _ in V if ob in TOPO)
    cands = []                                     # (topo, nó, vãos)
    for topo, n in cont.most_common():
        d = D.get(topo)
        if not d:
            continue
        dist = np.hypot(nxy[:, 0] - d[6][0], nxy[:, 1] - d[6][1])
        i = int(dist.argmin())
        if dist[i] <= 50:
            cands.append((topo, i, n))
    if cands:
        perto_se = [c for c in cands if d_any is not None and d_any[c[1]] <= P['RAIZ_SE_OK_M']]
        if perto_se:                               # mais de um topo: o que fica junto a uma SE (empate: o que alimenta mais vãos)
            topo, i, _ = min(perto_se, key=lambda c: (round(float(min(d_alvo[c[1]], d_any[c[1]] + 100)) / 50), -c[2]))
        else:
            topo, i, _ = cands[0]
        raiz, raiz_eq, raiz_como = i, topo, 'equipamento de topo'
    if d_alvo is not None:
        j = int(d_alvo.argmin())
        dj = float(d_alvo[j])
        if dj > P['RAIZ_SE_NO_M']:                 # a SE dos irmãos não está junto: vale qualquer SE junto à rede
            j = int(d_any.argmin())
            dj = float(d_any[j])
        if dj <= P['RAIZ_SE_NO_M'] and (raiz is None or d_any[raiz] > min(P['RAIZ_SE_OK_M'], dj + P['RAIZ_SE_FOLGA_M'])):
            # topo longe da SE mas a rede passa junto dela: a saída real é ali (o topo é um seccionamento mais abaixo)
            raiz_como = 'nó junto à subestação' + (' (topo %s a %s km da SE)' % (D[raiz_eq][1], ('%.1f' % (d_any[raiz] / 1000)).replace('.', ',')) if raiz is not None else '')
            raiz, raiz_eq = j, None
        elif raiz is None and dj <= 5000:
            raiz, raiz_como = j, 'subestação mais perto'
    if raiz is None:
        return None
    if dse is not None:
        j = se_alvo if se_alvo is not None and dse[raiz, se_alvo] <= P['RAIZ_SE_ALERTA_M'] else int(dse[raiz].argmin())
        raiz_se, raiz_dse = SE_NOME[j], float(dse[raiz, j])
        alerta_raiz = bool(d_any.min() <= P['RAIZ_SE_NO_M'] and d_any[raiz] > P['RAIZ_SE_OK_M'])
    else:
        raiz_se, raiz_dse, alerta_raiz = '', -1.0, False

    # ----- árvore (Dijkstra) com emendas -----
    def dijkstra():
        dist = [math.inf] * nnos
        pai = [-1] * nnos
        ordem = []
        dist[raiz] = 0.0
        h = [(0.0, raiz)]
        feito = [False] * nnos
        while h:
            d, u = heapq.heappop(h)
            if feito[u]:
                continue
            feito[u] = True
            ordem.append(u)
            for ei in adj[u]:
                v = EV[ei] if EU[ei] == u else EU[ei]
                nd = d + EL[ei] + 1e-9
                if nd < dist[v]:
                    dist[v] = nd
                    pai[v] = ei
                    heapq.heappush(h, (nd, v))
        return dist, pai, ordem, feito

    for fase, lim, kind in (('emenda', P['EMENDA_M'], 2), ('ilha', P['ILHA_M'], 3)):
        for _ in range(8):
            dist, pai, ordem, feito = dijkstra()
            soltos = [u for u in range(nnos) if not feito[u] and adj[u]]
            if not soltos:
                break
            # componentes soltos
            comp = {}
            for s in soltos:
                if s in comp:
                    continue
                pil = [s]
                comp[s] = s
                while pil:
                    u = pil.pop()
                    for ei in adj[u]:
                        v = EV[ei] if EU[ei] == u else EU[ei]
                        if v not in comp:
                            comp[v] = s
                            pil.append(v)
            lig = np.asarray([i for i in range(nnos) if feito[i]])
            if not len(lig):
                break
            lxy = nxy[lig]
            melhor = {}
            for u, c in comp.items():
                d = np.hypot(lxy[:, 0] - nxy[u, 0], lxy[:, 1] - nxy[u, 1])
                k = int(d.argmin())
                if d[k] <= lim and (c not in melhor or d[k] < melhor[c][0]):
                    melhor[c] = (float(d[k]), u, int(lig[k]))
            if not melhor:
                break
            for d, u, v in melhor.values():
                ei = len(EU)
                EU.append(u); EV.append(v); EL.append(d / 1000.0); EK.append(kind); EB.append('')
                adj[u].append(ei); adj[v].append(ei)
    dist, pai, ordem, feito = dijkstra()

    # filhos de cada nó e "de baixo" de cada aresta da árvore
    filhos = [[] for _ in range(nnos)]
    baixo = {}
    for u in ordem:
        ei = pai[u]
        if ei >= 0:
            cima = EU[ei] if EV[ei] == u else EV[ei]
            filhos[cima].append(ei)
            baixo[ei] = u
    real = lambda ei: ei < nv
    kmreal = [EL[ei] if (real(ei) or EK[ei] == 1) and ei < nv else 0.0 for ei in range(len(EU))]
    abaixo = [0.0] * nnos                     # km de vão abaixo do nó
    for u in reversed(ordem):
        for ei in filhos[u]:
            abaixo[u] += kmreal[ei] + abaixo[baixo[ei]]
    total = lambda ei: kmreal[ei] + abaixo[baixo[ei]]

    # município e núcleo urbano de cada vão (meio do vão)
    mun = [0] * nv
    urb = [0] * nv
    for i, (_, _, _, _, _, pts) in enumerate(V):
        a, b = pts[len(pts) // 2 - 1] if len(pts) > 2 else pts[0], pts[len(pts) // 2]
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        mun[i] = M.mun_em(mx, my)
        urb[i] = M.urb_em(mx, my)
    na_arvore = [real(ei) and ei in baixo for ei in range(len(EU))]
    m0 = 0
    for ei in filhos[raiz]:
        if ei < nv:
            m0 = mun[ei]
            break
    if not m0:
        m0 = M.mun_em(*xy[raiz])

    km_mun = collections.Counter()
    km_urb = collections.Counter()
    for i in range(nv):
        km_mun[mun[i]] += V[i][4]
        if urb[i]:
            km_urb[urb[i]] += V[i][4]

    # ----- destinos do T1 -----
    destinos = []
    urb_ok = set()
    for u, km in km_urb.items():
        mu = M.urb_mun[u]
        if mu == m0 or mu == 0 or km < P['KM_URB_MIN']:
            continue
        cand = [i for i in range(nv) if urb[i] == u and na_arvore[i]]
        if not cand:
            continue
        i = min(cand, key=lambda i: dist[baixo[i]])
        destinos.append({'aresta': i, 'municipio': M.mun_nome[mu], 'tipo': 'cidade', 'nucleo': M.urb_nome[u], 'km': round(km, 2)})
        urb_ok.add(mu)
    for mu, km in km_mun.items():
        if mu in (0, m0) or mu in urb_ok or km < P['KM_RURAL_MIN']:
            continue
        sub = [0.0] * nnos
        for u in reversed(ordem):
            for ei in filhos[u]:
                sub[u] += (EL[ei] if ei < nv and mun[ei] == mu else 0.0) + sub[baixo[ei]]
        tot_m = sum(V[i][4] for i in range(nv) if mun[i] == mu and na_arvore[i])
        if tot_m <= 0:
            continue
        cand = [i for i in range(nv) if mun[i] == mu and na_arvore[i]]
        fortes = [i for i in cand if EL[i] + sub[baixo[i]] >= 0.5 * tot_m]
        if fortes:
            i = min(fortes, key=lambda i: dist[baixo[i]])
        else:
            i = max(cand, key=lambda i: (EL[i] + sub[baixo[i]], -dist[baixo[i]]))
        destinos.append({'aresta': i, 'municipio': M.mun_nome[mu], 'tipo': 'rural', 'nucleo': '', 'km': round(km, 2)})

    E = len(EU)
    t1 = [False] * E
    fonte = [0] * E                              # 1: caminho até uma cidade; 2: só até uma entrada rural
    cima_de = lambda ei: EU[ei] if EV[ei] == baixo[ei] else EV[ei]
    for d in sorted(destinos, key=lambda d: d['tipo'] != 'cidade'):
        ei = d['aresta']
        f = 1 if d['tipo'] == 'cidade' else 2
        while ei >= 0 and not t1[ei]:
            t1[ei] = True
            fonte[ei] = f
            ei = pai[cima_de(ei)]

    # bloco "efetivo" (jumper e emenda herdam o de cima) e equipamento logo abaixo de uma derivação
    blk = [''] * E
    for u in ordem:
        for ei in filhos[u]:
            blk[ei] = EB[ei] if (ei < nv and EB[ei]) else (blk[pai[u]] if pai[u] >= 0 else '')

    # km na mesma zona de proteção: abaixo do vão sem atravessar um equipamento que marca ramal (fusível / trip saver)
    corta = [False] * E
    for u in ordem:
        for ei in filhos[u]:
            if ei < nv and EB[ei] and pai[u] >= 0 and EB[ei] != blk[pai[u]]:
                d = D.get(EB[ei])
                corta[ei] = bool(d) and peso_equip(d) > 0
    zona = [0.0] * nnos
    for u in reversed(ordem):
        for ei in filhos[u]:
            if not corta[ei]:
                zona[u] += kmreal[ei] + zona[baixo[ei]]
    zona_de = lambda ei: kmreal[ei] + zona[baixo[ei]]

    def equip_inicio(ei, ref):
        passos, metros = 0, 0.0
        while True:
            if ei < nv and EB[ei] and EB[ei] != ref:
                d = D.get(EB[ei])
                if d:
                    return peso_equip(d), EB[ei]
                return 0, None
            if ei < nv:
                passos += 1
                metros += EL[ei] * 1000
            c = baixo[ei]
            if passos >= P['LOOK_VAOS'] or metros >= P['LOOK_M'] or len(filhos[c]) != 1:
                return 0, None
            ei = filhos[c][0]

    def tronco(ei):
        return 1 if ei < nv and V[ei][2] == 'Tronco' else 0

    def vid(ei):
        return V[ei][0] if ei < nv else 'z%d' % ei

    def principal(kids, ref):
        """Continuação da linha (4.4): 1) porte — o lado com >= RAZAO_PORTE x o km abaixo de cada outro segue, com ou sem
        fusível; 2) entre lados de porte parecido: sem marcador de ramal, mais km na zona de proteção, mais km, Uso=Tronco."""
        info = {k: equip_inicio(k, ref) for k in kids}
        if len(kids) == 1:
            return kids[0], info
        tot = {k: total(k) for k in kids}
        big = max(tot.values())
        conc = [k for k in kids if tot[k] * P['RAZAO_PORTE'] >= big - 1e-9]   # lados de porte parecido com o maior
        m = min(conc, key=lambda k: (info[k][0], -round(zona_de(k), 6), -round(tot[k], 6), -tronco(k), vid(k)))
        return m, info

    def absorve(k, info_k):
        """Derivação curta fica na linha de cima (não abre T2/T3): sem nenhum equipamento e < KM_DERIV_MIN, ou com
        equipamento e < KM_RAMAL_EQ_MIN (o fusível de um transformador logo na derivação protege o trafo, não um ramal)."""
        return total(k) < (P['KM_DERIV_MIN'] if info_k[1] is None else P['KM_RAMAL_EQ_MIN'])

    sem_t1 = not any(t1)
    if sem_t1 and P['TRONCO_LOCAL_T1']:
        u = raiz
        while filhos[u]:
            m, _ = principal(filhos[u], blk[pai[u]] if pai[u] >= 0 else '')
            t1[m] = True
            u = baixo[m]
        sem_t1 = False

    # ----- linhas e trechos (de cima para baixo) -----
    cls = [0] * E
    niv = [0] * E
    lin = [-1] * E
    linhas = []                                # [classe, nível máx, aresta de início, linha pai, equipamento]

    def nova(c, ei, paiL, eq):
        linhas.append([c, c, ei, paiL, eq])
        return len(linhas) - 1

    for u in ordem:
        kids = filhos[u]
        if not kids:
            continue
        pe = pai[u]
        ref = blk[pe] if pe >= 0 else ''
        if pe < 0 or cls[pe] == 1:
            k1 = [k for k in kids if t1[k]]
            ko = [k for k in kids if not t1[k]]
            if k1:
                m, info = principal(k1, ref)
                for k in k1:
                    if k == m and pe >= 0:
                        lin[k] = lin[pe]
                    else:
                        lin[k] = nova(1, k, lin[pe] if pe >= 0 else -1, info[k][1])
                    cls[k], niv[k] = 1, 1
            # na raiz, a derivação curta sem equipamento fica na linha principal que sai dela (T1, ou o T2 principal sem T1)
            alvo = lin[pe] if pe >= 0 else (lin[m] if k1 else -1)
            if pe < 0 and not k1 and ko:
                mr, infr = principal(ko, ref)
                lin[mr] = nova(2, mr, -1, infr[mr][1])
                cls[mr], niv[mr] = 2, 2
                alvo = lin[mr]
                ko = [k for k in ko if k != mr]
            for k in ko:
                ik = equip_inicio(k, ref)
                if alvo >= 0 and absorve(k, ik):
                    lin[k] = alvo
                    cls[k] = niv[k] = linhas[alvo][0]
                    continue
                lin[k] = nova(2, k, lin[pe] if pe >= 0 else -1, ik[1])
                cls[k], niv[k] = 2, 2
        elif cls[pe] == 2:
            m, info = principal(kids, ref)
            if DEBUG == al and len(kids) > 1:
                print('  nó %d (%.0f m da raiz): ' % (u, dist[u] * 1000) + ' | '.join(
                    '%s%s peso %d zona %.2f total %.2f eq %s%s' % ('*' if k == m else ' ', vid(k), info[k][0], zona_de(k), total(k),
                                                               D[info[k][1]][1] if info[k][1] in D else '-',
                                                               ' (fica na linha)' if k != m and absorve(k, info[k]) else '')
                    for k in kids))
            for k in kids:
                if k == m or absorve(k, info[k]):
                    lin[k], cls[k], niv[k] = lin[pe], 2, 2
                else:
                    lin[k], cls[k], niv[k] = nova(3, k, lin[pe], info[k][1]), 3, 3
        else:
            m, info = principal(kids, ref)
            for k in kids:
                lin[k], cls[k] = lin[pe], 3
                niv[k] = niv[pe] if (k == m or absorve(k, info[k])) else niv[pe] + 1
                if niv[k] > linhas[lin[k]][1]:
                    linhas[lin[k]][1] = niv[k]

    # vãos fora da árvore: anel (as duas pontas ligadas) ou sem topologia
    ncls = lambda u: cls[pai[u]] if pai[u] >= 0 else (1 if not sem_t1 else 2)
    flag = [''] * nv
    via = [0] * E                                # emenda/ilha no caminho desde a raiz
    for u in ordem:
        for ei in filhos[u]:
            via[ei] = max(EK[ei] if EK[ei] >= 2 else 0, via[pai[u]] if pai[u] >= 0 else 0)
    for ei in range(nv):
        if ei in baixo:
            if via[ei] == 2:
                flag[ei] = 'emenda'
            elif via[ei] == 3:
                flag[ei] = 'ilha'
            continue
        u, v = EU[ei], EV[ei]
        if feito[u] and feito[v]:
            x = max((u, v), key=lambda n: (ncls(n), dist[n]))
            cls[ei] = ncls(x)
            pe = pai[x]
            if pe < 0:
                pe = next((k for k in filhos[x] if cls[k] == cls[ei]), filhos[x][0] if filhos[x] else -1)
            lin[ei] = lin[pe] if pe >= 0 else -1
            niv[ei] = niv[pe] if pe >= 0 else cls[ei]
            flag[ei] = 'anel'
        else:
            tt = V[ei][1]
            cls[ei] = int(tt) if tt in ('1', '2', '3') else 3
            niv[ei] = cls[ei]
            lin[ei] = -1
            flag[ei] = 'sem_topologia'

    # ----- saída do alimentador -----
    num = collections.Counter()
    ids = []
    for L in linhas:
        num[L[0]] += 1
        ids.append('%s.T%d.%d' % (al, L[0], num[L[0]]))
    kmL = collections.Counter()
    vaosL = collections.Counter()
    munL = collections.defaultdict(collections.Counter)
    for ei in range(nv):
        if lin[ei] >= 0:
            kmL[lin[ei]] += V[ei][4]
            vaosL[lin[ei]] += 1
            munL[lin[ei]][mun[ei]] += V[ei][4]
    trechos = []
    for j, (c, nmax, ei, pl, eq) in enumerate(linhas):
        if not vaosL[j]:
            continue                          # linha só de jumper/emenda
        u = cima_de(ei)
        lat, lon = G.utm_ll(*xy[u])
        ini = None
        if eq and eq in D:
            d = D[eq]
            ini = {'nome': d[1], 'tipo': tipo_equip(d[1], d[2]), 'id': eq}
        trechos.append({'id': ids[j], 'classe': 'T%d' % c, 'nivel': nmax, 'km': round(kmL[j], 3),
                        'municipios': [M.mun_nome[m] or '?' for m, _ in munL[j].most_common()],
                        'inicio': ini, 'pai': ids[pl] if pl >= 0 else None, 'ponto': [round(lat, 6), round(lon, 6)],
                        'vaos': vaosL[j]})
    st = collections.Counter()
    for ei in range(nv):
        if flag[ei] == 'sem_topologia':
            st[cls[ei]] += 1
    vaos_out = []
    for ei in range(nv):
        tr = ids[lin[ei]] if lin[ei] >= 0 else '%s.ST%d' % (al, cls[ei])
        vaos_out.append((V[ei][0], cls[ei], V[ei][1], tr, niv[ei], V[ei][4], mun[ei], flag[ei]))
    # primeiro vão abaixo de cada equipamento (para as OS de chave)
    bloco_vao = {}
    for ei in range(nv):
        if ei in baixo and EB[ei]:
            b = EB[ei]
            if b not in bloco_vao or dist[baixo[ei]] < dist[baixo[bloco_vao[b]]]:
                bloco_vao[b] = ei
    lat, lon = G.utm_ll(*xy[raiz])
    km_c = collections.Counter()
    km_g = collections.Counter()
    for ei in range(nv):
        km_c['T%d' % cls[ei]] += V[ei][4]
        km_g[V[ei][1] or '?'] += V[ei][4]
    # coerência
    erros = collections.Counter()
    for ei in range(nv):
        if ei in baixo:
            pe = pai[cima_de(ei)]
            if cls[ei] == 1 and pe >= 0 and cls[pe] != 1:
                erros['T1 sem T1 acima'] += 1
            if cls[ei] == 2 and pe >= 0 and cls[pe] == 3:
                erros['T2 abaixo de T3'] += 1
    for j, (c, nmax, ei, pl, eq) in enumerate(linhas):
        if c == 3 and (pl < 0 or linhas[pl][0] != 2):
            erros['T3 que não nasce em T2'] += 1
        if c == 2 and pl >= 0 and linhas[pl][0] != 1:
            erros['T2 que não nasce em T1'] += 1
    for d in destinos:
        la_, lo_ = G.utm_ll(*xy[baixo[d['aresta']]])
        d['ponto'] = [round(la_, 6), round(lo_, 6)]
    res = {
        'raiz': {'lat': round(lat, 6), 'lon': round(lon, 6), 'como': raiz_como,
                 'equipamento': D[raiz_eq][1] if raiz_eq in D else None, 'se': raiz_se, 'dist_se_m': round(raiz_dse),
                 'alerta': alerta_raiz},
        'municipio_raiz': M.mun_nome[m0],
        'municipios': [{'nome': M.mun_nome[m] or '?', 'km': round(k, 2)} for m, k in km_mun.most_common()],
        'intermunicipal': bool(destinos),
        'destinos': [{k: v for k, v in d.items() if k != 'aresta'} for d in destinos],
        'km': {c: round(km_c.get(c, 0), 3) for c in ('T1', 'T2', 'T3')},
        'km_t1_so_rural': round(sum(V[ei][4] for ei in range(nv) if cls[ei] == 1 and fonte[ei] == 2), 3),
        'km_gis': {('T' + k if k in '123' else 'vazio'): round(v, 3) for k, v in km_g.items()},
        'topologia': {'vaos': nv, 'anel': flag.count('anel'), 'emenda': flag.count('emenda'), 'ilha': flag.count('ilha'),
                      'sem_topologia': flag.count('sem_topologia')},
        'erros': dict(erros),
        'trechos': trechos,
    }
    # geometria por classe (para o desenho)
    return res, vaos_out, bloco_vao, (EU, EV, cls, flag)


def se_dos_alimentadores(V, D, TOPO, SE_XY, SE_NOME):
    """SE de cada alimentador: os irmãos (mesmo sufixo do código, ex.: AL01054060 / LD01054060 → 054060) votam com a SE
    que fica a até RAIZ_SE_OK_M do equipamento de topo deles; sem voto, o alimentador fica sem SE definida (vale a mais perto)."""
    voto = collections.defaultdict(collections.Counter)
    for al, vs in V.items():
        cont = collections.Counter(TOPO[ob] for _, _, _, ob, _, _ in vs if ob in TOPO)
        for topo, _ in cont.most_common(3):
            d = D.get(topo)
            if not d:
                continue
            ds = np.hypot(SE_XY[:, 0] - d[6][0], SE_XY[:, 1] - d[6][1])
            j = int(ds.argmin())
            if ds[j] <= P['RAIZ_SE_OK_M']:
                voto[al[4:]][j] += 1
                break
    out = {}
    for al in V:
        c = voto.get(al[4:])
        if c:
            out[al] = c.most_common(1)[0][0]
    log('SE de cada alimentador pelo sufixo do código: %d de %d' % (len(out), len(V)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--als', help='só estes alimentadores (vírgula)')
    ap.add_argument('--sem-os', action='store_true')
    ap.add_argument('--saida', default=AQUI)
    ap.add_argument('--param', action='append', default=[], help='muda um parâmetro: NOME=valor (ex.: KM_RURAL_MIN=10)')
    a = ap.parse_args()
    for kv in a.param:
        k, v = kv.split('=', 1)
        if k not in P:
            raise SystemExit('parâmetro desconhecido: %s' % k)
        P[k] = (v.lower() in ('1', 'true', 'sim')) if isinstance(P[k], bool) else type(P[k])(v)
    filtro = set(x.strip() for x in a.als.split(',')) if a.als else None
    os.makedirs(a.saida, exist_ok=True)
    t0 = time.time()
    M = Malha(P['CELULA_MUN_M'])
    log('malha de %d municípios e %d núcleos urbanos (%d x %d células)' % (len(M.mun_nome) - 1, len(M.urb_nome) - 1, M.nr, M.nc))
    V, J, D, SE = le_base(filtro)
    TOPO = topos(D)
    NA_POR_AL = collections.defaultdict(set)
    for i, d in D.items():
        if d[3]:
            k = (round(d[6][0] / P['NO_M']), round(d[6][1] / P['NO_M']))
            for al in d[4]:
                NA_POR_AL[al].add(k)
    SE_XY = np.asarray([(s[1], s[2]) for s in SE])
    SE_NOME = [s[0] for s in SE]
    SE_ALVO = se_dos_alimentadores(V, D, TOPO, SE_XY, SE_NOME)

    ALS = {}
    VAO = []                                     # (Id, al, classe, classe GIS, trecho, nível, km, município, flag, pts)
    BLOCO_VAO = {}
    falhou = []
    for n, al in enumerate(sorted(V), 1):
        r = processa(al, V[al], J, D, NA_POR_AL, TOPO, SE_XY, SE_NOME, M, SE_ALVO.get(al))
        if r is None:
            falhou.append(al)
            for vid, tt, uso, ob, km, pts in V[al]:
                c = int(tt) if tt in ('1', '2', '3') else 3
                VAO.append((vid, al, c, tt, '%s.ST%d' % (al, c), c, km, 0, 'sem_raiz', pts))
            continue
        res, vo, bv, _ = r
        ALS[al] = res
        base = len(VAO)
        for (vid, c, tt, tr, nv_, km, mu, fl), (_, _, _, _, _, pts) in zip(vo, V[al]):
            VAO.append((vid, al, c, tt, tr, nv_, km, mu, fl, pts))
        for b, ei in bv.items():
            BLOCO_VAO[b] = base + ei
        if n % 40 == 0:
            log('%d/%d alimentadores' % (n, len(V)))
    log('classificação pronta: %d alimentadores, %d vãos (%.0f s); sem raiz: %s' % (len(ALS), len(VAO), time.time() - t0, ', '.join(falhou) or 'nenhum'))

    grava_saidas(a.saida, M, ALS, VAO, falhou)
    resumo_os = None
    if not a.sem_os:
        resumo_os = liga_os(a.saida, VAO, BLOCO_VAO, D, M)
    import relatorio
    relatorio.gera(a.saida, M, ALS, VAO, resumo_os, P, falhou)
    log('fim (%.0f s)' % (time.time() - t0))


def grava_saidas(saida, M, ALS, VAO, falhou):
    # ---------- estado_reclass.txt (4 colunas) e estado_reclass_t12.txt (3 colunas, formato atual) ----------
    por = collections.defaultdict(lambda: {1: [], 2: [], 3: []})
    vistos = set()
    dup = 0
    for vid, al, c, tt, tr, nv_, km, mu, fl, pts in VAO:
        k = tuple((round(x, 1), round(y, 1)) for x, y in pts)
        k = min(k, k[::-1])
        if (al, k) in vistos:                    # vão repetido no GIS (mesma geometria): desenha uma vez só
            dup += 1
            continue
        vistos.add((al, k))
        por[al][c].append(pts)
    c4, c3 = Codificador(), Codificador()
    l4, l3 = [], []
    for al in sorted(por):
        cols4, cols3 = [al], [al]
        for c in (1, 2, 3):
            partes4, partes3 = [], []
            for cad in cadeias(por[al][c]):
                ll = para_e4(cad, P['TOL_DESENHO_M'])
                if not ll:
                    continue
                partes4.append(c4.linha(ll))
                if c < 3:
                    partes3.append(c3.linha(ll))
            cols4.append(' '.join(partes4))
            if c < 3:
                cols3.append(' '.join(partes3))
        if any(cols4[1:]):
            l4.append('\t'.join(cols4))
        if any(cols3[1:]):
            l3.append('\t'.join(cols3))
    for nome, ls in (('estado_reclass.txt', l4), ('estado_reclass_t12.txt', l3)):
        with open(os.path.join(saida, nome), 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(ls) + '\n')
    log('estado_reclass.txt: %d alimentadores, %.0f KB; t12: %.0f KB; vãos repetidos no GIS (desenhados uma vez): %d' % (
        len(l4), os.path.getsize(os.path.join(saida, 'estado_reclass.txt')) / 1024,
        os.path.getsize(os.path.join(saida, 'estado_reclass_t12.txt')) / 1024, dup))
    # ---------- trechos_reclass.json ----------
    tot = collections.Counter()
    for v in VAO:
        tot['T%d' % v[2]] += v[6]
    js = {'gerado': time.strftime('%Y-%m-%d %H:%M'), 'regras': 'gis/reclass/REGRAS_RECLASSIFICACAO.md', 'parametros': P,
          'km': {c: round(tot[c], 1) for c in ('T1', 'T2', 'T3')}, 'sem_raiz': falhou, 'alimentadores': ALS}
    with open(os.path.join(saida, 'trechos_reclass.json'), 'w', encoding='utf-8') as f:
        json.dump(js, f, ensure_ascii=False, separators=(',', ':'))
    log('trechos_reclass.json: %.1f MB' % (os.path.getsize(os.path.join(saida, 'trechos_reclass.json')) / 1e6))
    # ---------- reclass.sqlite ----------
    arq = os.path.join(saida, 'reclass.sqlite')
    if os.path.exists(arq):
        os.remove(arq)
    db = sqlite3.connect(arq)
    db.executescript('PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;'
                     'CREATE TABLE vao(id TEXT PRIMARY KEY, al TEXT, classe TEXT, classe_gis TEXT, trecho TEXT, nivel INTEGER, km REAL,'
                     ' municipio TEXT, flag TEXT, lat REAL, lon REAL);'
                     'CREATE TABLE trecho(id TEXT PRIMARY KEY, al TEXT, classe TEXT, nivel INTEGER, km REAL, municipios TEXT,'
                     ' inicio_nome TEXT, inicio_tipo TEXT, inicio_id TEXT, pai TEXT, lat REAL, lon REAL, vaos INTEGER);'
                     'CREATE TABLE info(k TEXT PRIMARY KEY, v TEXT);')
    lote = []
    for vid, al, c, tt, tr, nv_, km, mu, fl, pts in VAO:
        a, b = pts[len(pts) // 2 - 1] if len(pts) > 2 else pts[0], pts[len(pts) // 2]
        lat, lon = G.utm_ll((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        lote.append((vid, al, 'T%d' % c, ('T' + tt) if tt else '', tr, nv_, round(km * 1000, 1), M.mun_nome[mu] if mu else '', fl,
                     round(lat, 6), round(lon, 6)))
    db.executemany('insert or replace into vao values (?,?,?,?,?,?,?,?,?,?,?)', lote)
    lote = []
    for al, r in ALS.items():
        for t in r['trechos']:
            ini = t['inicio'] or {}
            lote.append((t['id'], al, t['classe'], t['nivel'], t['km'], '; '.join(t['municipios']), ini.get('nome'), ini.get('tipo'),
                         ini.get('id'), t['pai'], t['ponto'][0], t['ponto'][1], t['vaos']))
    db.executemany('insert into trecho values (?,?,?,?,?,?,?,?,?,?,?,?,?)', lote)
    db.executescript('CREATE INDEX vao_al ON vao(al); CREATE INDEX vao_tr ON vao(trecho); CREATE INDEX tr_al ON trecho(al);')
    db.execute("insert into info values ('gerado', ?)", (time.strftime('%Y-%m-%d %H:%M'),))
    db.execute("insert into info values ('parametros', ?)", (json.dumps(P),))
    db.commit()
    db.close()
    log('reclass.sqlite: %.0f MB' % (os.path.getsize(arq) / 1e6))


# ---------- OS → trecho ----------
def sem_acento(s):
    return ''.join(c for c in unicodedata.normalize('NFD', str(s or '').upper()) if unicodedata.category(c) != 'Mn')


# Grupos das OS pelo esquema (DESCESQUEMA). A ordem importa:
#   1) subestação / linha de AT (SE, S/E, LDAT, disjuntor, bateria, painel, casa de comando, óleo, SCADA...) → outros
#      (não é trecho de MT; isso também tira da limpeza "LIMPEZA EM PAINEL", "LIMPEZA CASA COMANDO - SE", "LIMPEZA E CONSERVAÇÃO");
#   2) manutenção conforme inspeção ("MANUT. CONFORME INSPEÇÃO") → manutencao (antes de INSP);
#   3) inspeção (INSP..., INSP PREV., INSPEÇÃO, TERMOGRAFIA, VISUAL, PATRULHA, FISCALIZAÇÃO) → inspecao;
#   4) limpeza (PODA, LIMPEZA DE FAIXA, FAIXA, ROÇADA, VEGETAÇÃO, ÁRVORE, ACEIRAMENTO) → limpeza
#      (os ESQUEMAS de gis/gera_faixa_gis.py, "MC - LIMPEZA DE FAIXA RD/LD", caem aqui);
#   5) comercial, apoio, manobra, comissionamento, instalação → outros;
#   6) MC / MP / PREV / PRED / DMSL / MANUTENÇÃO / CORRETIVA / SUBSTITUIÇÃO... → manutencao.
RE_SE = re.compile(r'(\bSE\b|S/E|SUBEST|CASA (DE )?COMANDO|PAINEL|AR COND|LDAT|\bLT\b|\bAT\b|69/138|DISJUNTOR|\bDJ\b|BANCO DE BATERIA|BATERIAS|MANUTENCAO BATERIA|'
                   r'RETIFICADOR|NOBREAK|GERADOR|SCADA|REPETIDORA|TRANSFORMADOR DE FORCA|\bRELES?\b|MALHA TERRA|SERVICO AUX|'
                   r'LIMPEZA E CONSERVACAO|OLEO|- (RP|RR|UD|TA|TR)\s*$)')
RE_MANUT_INSP = re.compile(r'MANUT\.?\s*CONFORME|CONFORME INSPE')
RE_INSP = re.compile(r'^INSP|INSPE|\bINSP\b|TERMOGR|VISUAL|PATRULHA|FISCALIZA')
RE_LIMP = re.compile(r'PODA|LIMPEZA DE FAIXA|FAIXA|ROCAD|ROCO|VEGETA|ARVORE|ACEIRA|CIPO')
RE_OUTROS = re.compile(r'MEDIDOR|LIGACAO NOVA|CORTE|RELIGACAO|COMERCIAL|APOIO A CONSTRU|ATIVIDADES GERAIS|SOLICITACAO|COMISSIONAMENTO|'
                       r'MANOBRA|^INSTALACAO|^DESINSTALACAO|^AG -|ATUALIZACAO CADASTRAL|ENSAIO|TESTE AUTOMA|PROTECAO|'
                       r'DESALOJAMENTO|ADEQUACAO DE REDE|INVALIDO')
RE_MANUT = re.compile(r'^(MC|MP|PREV|PREVNP|PRED|PREDNP|MANUT|MPR|DMSL|MPRS|ETO)\b|MANUTEN|CORRETIV|PREVENTIV|REPARO|SUBSTITUI')


def grupo_os(esq, descr=''):
    s = sem_acento(esq).strip()
    if RE_SE.search(s):
        return 'outros'
    if RE_MANUT_INSP.search(s):
        return 'manutencao'
    if RE_INSP.search(s):
        return 'inspecao'
    if RE_LIMP.search(s):
        return 'limpeza'
    if RE_OUTROS.search(s):
        return 'outros'
    if RE_MANUT.search(s):
        return 'manutencao'
    return 'outros'


def abre_indice():
    p = G.arquivo_indice()
    return sqlite3.connect('file:%s?mode=ro' % p.replace('\\', '/'), uri=True, timeout=120)


def espera_os():
    """A tabela os pode estar sendo gravada (gera_os_gis.py): espera até 30 min, tentando a cada 2 min."""
    for tent in range(16):
        try:
            db = abre_indice()
            n = db.execute('select count(*) from os').fetchone()[0]
            info = db.execute("select v from info where k = 'os'").fetchone()
            if n > 0:
                return db, n, (json.loads(info[0]) if info else None)
            db.close()
            log('tabela os vazia; nova tentativa em 2 min')
        except sqlite3.Error as ex:
            log('tabela os ainda não disponível (%s); nova tentativa em 2 min' % ex)
        if tent < 15:
            time.sleep(120)
    return None, 0, None


def dist_pl(x, y, pts):
    best = math.inf
    for i in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
        d = math.hypot(x - x1 - t * dx, y - y1 - t * dy)
        if d < best:
            best = d
    return best


def liga_os(saida, VAO, BLOCO_VAO, D, M):
    t0 = time.time()
    db, n, info = espera_os()
    if db is None:
        log('tabela os do índice não ficou pronta em 30 min: OS não ligadas (ver relatório)')
        return {'erro': 'tabela os do índice indisponível ou vazia depois de 30 min de espera'}
    log('OS no índice: %d %s' % (n, '(gerada %s)' % info.get('gerado') if info else '(sem registro de término em info: lendo o que está gravado)'))
    # grade de vãos (100 m)
    CEL = 100.0
    grade = collections.defaultdict(list)
    for i, v in enumerate(VAO):
        pts = v[9]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        for cx in range(int(min(xs) // CEL), int(max(xs) // CEL) + 1):
            for cy in range(int(min(ys) // CEL), int(max(ys) // CEL) + 1):
                grade[(cx, cy)].append(i)
    log('grade de vãos: %d células (%.0f s)' % (len(grade), time.time() - t0))
    fid_dev = {d[0]: i for i, d in D.items()}
    raio = P['OS_RAIO_M']

    def melhor(ds):
        b = min(ds.values())                      # empate (poste de derivação): a classe mais importante
        k = min((k for k, d in ds.items() if d <= b + 0.5), key=lambda k: (VAO[k][2], ds[k]))
        return k, ds[k]

    def perto(x, y, al):
        """Vão mais perto: do mesmo alimentador até 200 m; senão de qualquer um até 200 m.
        Anel 1 (3x3 células de 100 m) garante tudo até 100 m; anel 2 (5x5) até 200 m."""
        cx, cy = int(x // CEL), int(y // CEL)
        ds = {}
        for anel in (1, 2):
            for i in range(cx - anel, cx + anel + 1):
                for j in range(cy - anel, cy + anel + 1):
                    if anel == 2 and abs(i - cx) < 2 and abs(j - cy) < 2:
                        continue
                    for k in grade.get((i, j), ()):
                        if k not in ds:
                            ds[k] = dist_pl(x, y, VAO[k][9])
            lim = anel * CEL
            if al:
                mesmos = {k: d for k, d in ds.items() if VAO[k][1] == al and d <= min(lim, raio)}
                if mesmos:
                    return melhor(mesmos)
                if anel == 1:
                    continue                      # o do mesmo alimentador pode estar entre 100 e 200 m
            dent = {k: d for k, d in ds.items() if d <= min(lim, raio)}
            if dent:
                return melhor(dent)
        return None, (min(ds.values()) if ds else None)

    q = ('select os.num, os.e, os.metodo, os.esquema, os.al, os.situacao, os.criada, os.fim, e.cam, e.fid, e.lat, e.lon, e.al '
         'from os left join e on e.id = os.e')
    arq = os.path.join(saida, 'os_reclass.sqlite')
    if os.path.exists(arq):
        os.remove(arq)
    out = sqlite3.connect(arq)
    out.executescript('PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;'
                      'CREATE TABLE os(num TEXT, grupo TEXT, esquema TEXT, situacao TEXT, criada TEXT, fim TEXT, al_os TEXT,'
                      ' metodo TEXT, cam TEXT, vao TEXT, al TEXT, trecho TEXT, classe TEXT, classe_gis TEXT, dist_m REAL, motivo TEXT,'
                      ' lat REAL, lon REAL, al_ativo TEXT, al_diferente INTEGER);'
                      'CREATE TABLE info(k TEXT PRIMARY KEY, v TEXT);')
    lote = []
    cont = collections.Counter()
    dists = []
    resumo = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))   # al → classe → grupo → n
    matriz = collections.Counter()                                                         # (gis, nova, grupo)
    por_trecho = collections.defaultdict(collections.Counter)
    mapa = {}
    cont_ad = collections.Counter()
    for num, e, met, esq, al_os, sit, cri, fim, cam, fid, lat, lon, al_e in db.execute(q):
        g = grupo_os(esq)
        k = d = None
        motivo = ''
        if e is None or lat is None:
            motivo = 'só área, sem ativo' if met == 'area' else 'sem ativo'
        elif cam in ('se', 'to'):
            motivo = 'subestação / linha de AT'
        else:
            if cam == 'is':
                dev = fid_dev.get(fid)
                k = BLOCO_VAO.get(dev) if dev else None
                if k is not None:
                    x, y = ll_utm(lat, lon)
                    d = dist_pl(x, y, VAO[k][9])
            if k is None:
                x, y = ll_utm(lat, lon)
                k, d = perto(x, y, al_e or al_os)
                if k is None:
                    motivo = 'sem vão de MT a menos de %d m' % raio
        if k is not None:
            v = VAO[k]
            cls, gis = 'T%d' % v[2], ('T' + v[3]) if v[3] else ''
            # 0: vão do alimentador da OS (ou OS sem alimentador); 1: alimentador do vão = o do ativo, mas difere do campo da OS;
            # 2: difere dos dois (cadastro do ativo desatualizado: o vão a ~0 m é de outro alimentador)
            ad = 0 if (not al_os or v[1] == al_os) else (1 if v[1] == al_e else 2)
            lote.append((num, g, esq, sit, cri, fim, al_os, met, cam, v[0], v[1], v[4], cls, gis, round(d, 1), '', lat, lon, al_e, ad))
            cont['ligada'] += 1
            cont_ad[ad] += 1
            dists.append(d)
            resumo[v[1]][cls][g] += 1
            matriz[(gis or '?', cls, g)] += 1
            por_trecho[v[4]][g] += 1
            mapa[num] = (v[4], cls, ad)
        else:
            lote.append((num, g, esq, sit, cri, fim, al_os, met, cam, None, None, None, None, None, None, motivo, lat, lon, al_e, None))
            cont[motivo] += 1
        if len(lote) >= 50000:
            out.executemany('insert into os values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', lote)
            lote = []
    out.executemany('insert into os values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', lote)
    out.executescript('CREATE INDEX os_num ON os(num); CREATE INDEX os_tr ON os(trecho); CREATE INDEX os_al ON os(al);')
    out.execute("insert into info values ('gerado', ?)", (time.strftime('%Y-%m-%d %H:%M'),))
    out.execute("insert into info values ('indice_os', ?)", (json.dumps(info),))
    out.commit()
    out.close()
    db.close()
    dists.sort()
    q50 = dists[len(dists) // 2] if dists else None
    q95 = dists[int(len(dists) * 0.95)] if dists else None
    tot = sum(cont.values())
    res = {'total': tot, 'contagem': dict(cont), 'dist_mediana_m': q50 and round(q50, 1), 'dist_p95_m': q95 and round(q95, 1),
           'indice_os': info, 'al_diferente': {str(k): n for k, n in sorted(cont_ad.items())}, 'matriz': [[a, b, c, n] for (a, b, c), n in sorted(matriz.items())]}
    # os_reclass.json: resumo por alimentador × classe × grupo, por trecho, e a ligação OS → [trecho, classe]
    trs = sorted(por_trecho)
    idx = {t: i for i, t in enumerate(trs)}
    js = {'gerado': time.strftime('%Y-%m-%d %H:%M'), 'regras': 'gis/reclass/REGRAS_RECLASSIFICACAO.md', 'resumo': res,
          'alimentadores': {al: {c: dict(gs) for c, gs in cs.items()} for al, cs in sorted(resumo.items())},
          'trechos': trs, 'por_trecho': [dict(por_trecho[t]) for t in trs],
          'os_campos': ['num', 'indice do trecho em trechos', 'classe',
                        'al_diferente (0 = vão do alimentador da OS; 1 = do alimentador do ativo, difere da OS; 2 = difere dos dois)'],
          'os': [[n_, idx[t], c, ad] for n_, (t, c, ad) in mapa.items()]}
    with open(os.path.join(saida, 'os_reclass.json'), 'w', encoding='utf-8') as f:
        json.dump(js, f, ensure_ascii=False, separators=(',', ':'))
    log('OS: %d; ligadas a trecho %d (%.1f%%); mediana %.1f m, p95 %.1f m (%.0f s)' % (
        tot, cont['ligada'], 100 * cont['ligada'] / max(tot, 1), q50 or 0, q95 or 0, time.time() - t0))
    log('os_reclass.sqlite %.0f MB, os_reclass.json %.1f MB' % (os.path.getsize(arq) / 1e6,
                                                                   os.path.getsize(os.path.join(saida, 'os_reclass.json')) / 1e6))
    return res


if __name__ == '__main__':
    main()
