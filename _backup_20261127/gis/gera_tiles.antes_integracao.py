# Tiles raster da rede do satélite (como o Google Maps): PNG de 256 px, transparentes, XYZ Web Mercator, uma pasta por
# camada para ligar e desligar, desenhados de antemão para a página só colar imagens (leve em qualquer máquina).
#
#   t1  azul #3b82f6     vaos_mt TIPO_TRECHO 1                               zoom 6 a 13
#   t2  verde #22c55e    vaos_mt TIPO_TRECHO 2 (e o T3 do alimentador quase todo T3, como o gera_rede_gis.py faz)
#                                                                            zoom 6 a 13
#   t3  amarelo #facc15  vaos_mt TIPO_TRECHO 3 (e os sem TIPO_TRECHO)        zoom 6 a 13
#   bt  laranja #fb923c  vaos_bt_secundario (a rede secundária; os ramais de serviço, vaos_bt_servico, ficam de fora do
#                        desenho: são ~840 mil traços de 15 a 30 m até cada casa e viram borrão; o clique acha eles)
#                                                                            zoom 13 a 16
#   mt                   T3 + T2 + T1 num tile só (a página usa com as três classes ligadas e sem camada temática)
#                                                                            zoom 6 a 13
#   ativos               os ativos do GIS (indice_gis.sqlite, tabela e, sem UC) em pontinhos com as cores de busca-gis.js:
#                        zoom 12 e 13 só os equipamentos; 14 e 15 só postes, IP, pontos de entrega e para-raios (os
#                        equipamentos, dali para cima, são os pontos vetoriais clicáveis de busca-gis.js). O z15 é
#                        esticado até o zoom 17 da página: o z16 seriam ~200 mil arquivos a mais (~120 MB) na pasta do
#                        OneDrive para pontinhos que o vetorial de busca-gis.js cobre no 17
#
# Espessura: a de peso() de mapa-sat-to.js (T1 1,7; T2 1,15 × 1 / 1,4 / 1,8 / 2,3 pelos degraus do zoom) e a de
# rede-t3.js (T3 0,8 ×); a BT mais fina. Antialias: cada tile é desenhado 4× maior (1024 px) e reduzido (média 4×4).
# PNG em paleta (uma cor e 16 níveis de transparência nas linhas; até 64 cores nos ativos), otimizado.
# Só grava tile com desenho. Saída: site/dados/tiles/<camada>/<z>/<x>/<y>.png, site/dados/tiles/<camada>/existe.json
# (quais tiles existem, por zoom: a página não pede tile vazio) e site/dados/tiles/indice.json (níveis, caixas, contagens,
# bytes, versão).
#
# Antes: py -3 -X utf8 gis\gera_vaos_idx.py   (os vãos em %LOCALAPPDATA%\ARGOS\vaos_np\*.npz)
# Uso:   py -3 -X utf8 gis\gera_tiles.py [camada ...] [--proc N]     (sem camada: todas)
#        --finaliza: fecha a(s) camada(s) com os PNG que já estão em tiles/_novo (geração interrompida no meio)
import base64
import hashlib
import json
import math
import os
import shutil
import sqlite3
import sys
import time
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402

SITE = os.path.join(G.ARGOS, 'site')
def _saida():                                        # fora do OneDrive (mesma regra do servidor.py)
    cfg = os.path.join(os.path.dirname(SITE), 'pasta_tiles.txt')
    if os.path.isfile(cfg):
        v = open(cfg, encoding='utf-8-sig').read().strip().strip('"')
        if v:
            return os.path.expandvars(v)
    return os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'ARGOS', 'tiles')


SAIDA = _saida()
D_ARGOS = os.path.dirname(G.arquivo_indice())
NPD = os.path.join(D_ARGOS, 'vaos_np')
SS = 4                                                  # supersample
T = 256

f_z = lambda z: 1 if z < 8 else 1.4 if z < 10 else 1.8 if z < 12 else 2.3     # degraus de peso() em mapa-sat-to.js
CAMADAS = {
    't1': {'cor': '#3b82f6', 'z': (6, 13), 'w': lambda z: 1.7 * f_z(z)},
    't2': {'cor': '#22c55e', 'z': (6, 13), 'w': lambda z: 1.15 * f_z(z)},
    't3': {'cor': '#facc15', 'z': (6, 13), 'w': lambda z: 0.6 if z < 8 else 0.8 * f_z(z)},
    'bt': {'cor': '#fb923c', 'z': (13, 16), 'w': lambda z: {13: 0.9, 14: 1.2, 15: 1.5, 16: 1.9}[z]},
    'ativos': {'z': (12, 15)},
    # mt: T3, T2 e T1 juntos num tile só (a página usa este com as três classes ligadas e sem camada temática: uma camada de
    # imagens em vez de três; no computador sem placa de vídeo cada camada transparente é uma passada a mais na tela).
    # Feito a partir dos tiles t1/t2/t3 já gravados (rode depois deles); o T3 de longe já vem apagado (0,6 até o zoom 7,
    # 0,8 no 8 e 9), como a página faz nas camadas separadas.
    'mt': {'z': (6, 13)},
}
OP_MT = {'t3': lambda z: 0.9 * (0.6 if z < 8 else 0.8 if z < 10 else 1.0), 't2': lambda z: 0.9, 't1': lambda z: 0.9}
# ativos: cores de busca-gis.js (COR); menores = postes, IP, pontos de entrega e para-raios
COR_AT = {'Poste': '#b9c2c9', 'Transformador': '#ffb020', 'Religador': '#ff4d4d', 'Religador (NA)': '#ff4d4d',
          'Chave fusível': '#4dabff', 'Chave fusível (NA)': '#4dabff', 'Chave fusível religadora': '#7d6bff',
          'Chave fusível religadora (NA)': '#7d6bff', 'Chave faca': '#2fd3c4', 'Chave faca (NA)': '#2fd3c4',
          'Chave tripolar': '#2fd3c4', 'Chave tripolar (NA)': '#2fd3c4', 'Chave interruptora sob carga': '#2fd3c4',
          'Regulador de tensão': '#ff7ad9', 'Banco de capacitor': '#b07aff', 'Conversor / regulação': '#b07aff', 'Reator': '#b07aff',
          'Para-raios': '#8d99a6', 'Indicador de falta': '#e0e05a', 'Iluminação pública': '#ffe066', 'Ponto de entrega': '#5be37d',
          'Torre': '#ff8a3d', 'Estrutura civil': '#a68a64', 'Subestação': '#ff3d7f'}
MENORES = ('po', 'ip', 'pe')                           # e o para-raios (tipo 'Para-raios', cam 'pr')
# ordem de desenho dos equipamentos (o último fica por cima)
ORDEM_EQ = ['Estrutura civil', 'Indicador de falta', 'Torre', 'Chave faca', 'Chave faca (NA)', 'Chave tripolar', 'Chave tripolar (NA)',
            'Chave interruptora sob carga', 'Chave fusível', 'Chave fusível (NA)', 'Chave fusível religadora', 'Chave fusível religadora (NA)',
            'Transformador', 'Conversor / regulação', 'Reator', 'Banco de capacitor', 'Regulador de tensão', 'Religador', 'Religador (NA)',
            'Subestação']
R_EQ = {12: 1.5, 13: 2.0}                               # raio (px) do pontinho do equipamento
R_ME = {14: 1.1, 15: 1.5}                              # raio dos menores
LIM_MAX = 4096                                          # tiles de um segmento antes de andar por ele (geometria esquisita)


def merc(lon, lat):
    lat = np.clip(lat, -85.0, 85.0)
    mx = (lon + 180.0) / 360.0
    my = 0.5 - np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)) / (2 * np.pi)
    return mx, my


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


# ---------- desenho (nos processos) ----------
_PAL = {}


def _paleta(cor):
    if cor not in _PAL:
        c = rgb(cor)
        _PAL[cor] = (list(c) * 16 + [0] * (768 - 48), bytes(round(i * 255 / 15) for i in range(16)))
    return _PAL[cor]


def _salva_linha(alpha, cor, arq):
    a = np.asarray(alpha)
    if not a.any():
        return 0
    q = ((a.astype(np.uint16) * 15 + 127) // 255).astype(np.uint8)
    if not q.any():
        return 0
    im = Image.fromarray(q, 'P')
    pal, trns = _paleta(cor)
    im.putpalette(pal)
    os.makedirs(os.path.dirname(arq), exist_ok=True)
    im.save(arq, optimize=True, transparency=trns, bits=4)
    return os.path.getsize(arq)


def tarefa_linhas(args):
    cam, z, cor, wss, lote, raiz = args
    out = []
    TS = T * SS
    r = wss / 2.0
    for x, y, segs in lote:
        im = Image.new('L', (TS, TS), 0)
        d = ImageDraw.Draw(im)
        iw = max(1, int(round(wss)))
        for x0, y0, x1, y1 in segs.tolist():
            if x0 == x1 and y0 == y1:
                continue
            d.line((x0, y0, x1, y1), fill=255, width=iw)
        # pontas redondas (juntas e começos): um círculo em cada ponta distinta
        pts = np.unique(np.concatenate([segs[:, :2], segs[:, 2:]]), axis=0)
        if wss >= 2.5:
            for px, py in pts.tolist():
                d.ellipse((px - r, py - r, px + r, py + r), fill=255)
        else:                                            # (fino: o pontinho só onde o segmento é um ponto)
            z0 = segs[(segs[:, 0] == segs[:, 2]) & (segs[:, 1] == segs[:, 3])]
            for px, py, _, _ in z0.tolist():
                d.ellipse((px - r, py - r, px + r, py + r), fill=255)
        im = im.reduce(SS)
        b = _salva_linha(im, cor, os.path.join(raiz, cam, str(z), str(x), '%d.png' % y))
        if b:
            out.append((x, y, b))
    return z, out


_SPR = {}


def _sprite(cor, r, fx, fy):
    """O pontinho (contorno escuro e a cor) já com antialias, deslocado de (fx, fy) em quartos de pixel."""
    k = (cor, r, fx, fy)
    if k in _SPR:
        return _SPR[k]
    ro = r + 0.9
    h = int(math.ceil(ro)) + 1
    n = 2 * h + 1
    K = 8
    im = Image.new('RGBA', (n * K, n * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = (h + 0.5 + fx / 4) * K, (h + 0.5 + fy / 4) * K
    d.ellipse((cx - ro * K, cy - ro * K, cx + ro * K, cy + ro * K), fill=(12, 14, 16, 230))
    d.ellipse((cx - r * K, cy - r * K, cx + r * K, cy + r * K), fill=rgb(cor) + (255,))
    _SPR[k] = (im.reduce(K), h)
    return _SPR[k]


def tarefa_pontos(args):
    z, lote, raiz, estilos = args                        # estilos[código] = (cor, raio); pts: (qx, qy, código) em 1/4 px
    out = []
    P = 8
    for x, y, pts in lote:
        im = Image.new('RGBA', (T + 2 * P, T + 2 * P), (0, 0, 0, 0))
        for qx, qy, c in pts.tolist():
            cor, r = estilos[c]
            spr, h = _sprite(cor, r, qx & 3, qy & 3)
            im.alpha_composite(spr, ((qx >> 2) - h + P, (qy >> 2) - h + P))
        im = im.crop((P, P, P + T, P + T))
        if not im.getbbox():
            continue
        arq = os.path.join(raiz, 'ativos', str(z), str(x), '%d.png' % y)
        os.makedirs(os.path.dirname(arq), exist_ok=True)
        im.quantize(colors=48, method=Image.Quantize.FASTOCTREE).save(arq, optimize=True)
        out.append((x, y, os.path.getsize(arq)))
    return z, out


def tarefa_mt(args):
    z, lote, raiz = args
    out = []
    for x, y in lote:
        im = Image.new('RGBA', (T, T), (0, 0, 0, 0))
        for cam in ('t3', 't2', 't1'):
            arq = os.path.join(SAIDA, cam, str(z), str(x), '%d.png' % y)
            if os.path.exists(arq):
                t = Image.open(arq).convert('RGBA')
                a = np.asarray(t).copy()
                a[..., 3] = (a[..., 3].astype(np.float32) * OP_MT[cam](z) + 0.5).astype(np.uint8)
                im.alpha_composite(Image.fromarray(a, 'RGBA'))
        if not im.getbbox():
            continue
        arq = os.path.join(raiz, 'mt', str(z), str(x), '%d.png' % y)
        os.makedirs(os.path.dirname(arq), exist_ok=True)
        im.quantize(colors=48, method=Image.Quantize.FASTOCTREE).save(arq, optimize=True)
        out.append((x, y, os.path.getsize(arq)))
    return z, out


def camada_mt(pool, raiz):
    res = {}
    for z in range(CAMADAS['mt']['z'][0], CAMADAS['mt']['z'][1] + 1):
        t0 = time.time()
        ks = set()
        for cam in ('t1', 't2', 't3'):
            d = os.path.join(SAIDA, cam, str(z))
            if os.path.isdir(d):
                for x in os.listdir(d):
                    for f in os.listdir(os.path.join(d, x)):
                        if f.endswith('.png'):
                            ks.add((int(x), int(f[:-4])))
        ks = sorted(ks)
        tiles = []
        for _, o in pool.imap_unordered(tarefa_mt, ((z, l, raiz) for l in lotes(ks, 64))):
            tiles += o
        res[z] = tiles
        print('  mt z%-2d %6d tiles, %6.1f MB, %5.1f s' % (z, len(tiles), sum(t[2] for t in tiles) / 1048576, time.time() - t0), flush=True)
    return res


# ---------- preparo (no processo principal) ----------
def le_mt_bt():
    """Vértices (lon, lat) e partes de cada camada de linha: {cam: (xy, starts, lens)}."""
    con = sqlite3.connect('file:%s?mode=ro' % os.path.join(D_ARGOS, 'vaos.sqlite').replace(os.sep, '/'), uri=True)
    prom = {a for a, m1, m2, m3 in con.execute('select al, m1, m2, m3 from al') if m1 + m2 < 200 and m3 > 0}
    con.close()
    out = {}
    mt = np.load(os.path.join(NPD, 'mt.npz'))
    als = mt['als']
    alp = np.isin(als, sorted(prom))[mt['al']]          # vão de alimentador promovido (T3 → T2)
    cls = mt['cls'].astype(np.int16)
    cls = np.where((cls == 3) & alp, 2, cls)
    cls = np.where(cls == 0, 3, cls)                    # sem TIPO_TRECHO: no T3
    print('alimentadores com o T3 no T2 (como o gera_rede_gis.py):', len(prom))
    for cam, c in (('t1', 1), ('t2', 2), ('t3', 3)):
        out[cam] = _partes(mt, cls == c)
    bs = np.load(os.path.join(NPD, 'bs.npz'))
    out['bt'] = _partes(bs, np.ones(len(bs['cls']), bool))
    return out


def _partes(d, sel):
    p0, pn, xy = d['p0'], d['pn'], d['xy']
    vs = np.nonzero(sel)[0]
    a, b = p0[vs], p0[vs + 1]                           # partes de cada vão escolhido
    cnt = b - a
    ip = np.repeat(a - np.concatenate([[0], np.cumsum(cnt)[:-1]]), cnt) + np.arange(cnt.sum())
    vstart = np.concatenate([[0], np.cumsum(pn)])[:-1]
    return xy, vstart[ip], pn[ip]


def segmentos(xy, starts, lens):
    """Índices dos vértices que começam um segmento (o próximo é da mesma parte)."""
    n = lens - 1
    ok = n > 0
    st, n = starts[ok], n[ok]
    return np.repeat(st - np.concatenate([[0], np.cumsum(n)[:-1]]), n) + np.arange(n.sum())


def por_tile(ax, ay, bx, by, pad):
    """Para cada segmento (em px do supersample), os tiles que ele toca. Devolve (índice do segmento, tx, ty)."""
    TS = T * SS
    tx0 = (np.minimum(ax, bx) - pad) // TS
    tx1 = (np.maximum(ax, bx) + pad) // TS
    ty0 = (np.minimum(ay, by) - pad) // TS
    ty1 = (np.maximum(ay, by) + pad) // TS
    wx, wy = tx1 - tx0 + 1, ty1 - ty0 + 1
    cnt = wx * wy
    grande = cnt > LIM_MAX
    cnt = np.where(grande, 0, cnt)
    idx = np.repeat(np.arange(len(ax)), cnt)
    k = np.arange(cnt.sum()) - np.repeat(np.concatenate([[0], np.cumsum(cnt)[:-1]]), cnt)
    tx = tx0[idx] + k % wx[idx]
    ty = ty0[idx] + k // wx[idx]
    extra = []
    for i in np.nonzero(grande)[0]:                     # anda pelo segmento (a cada meio tile)
        L = math.hypot(bx[i] - ax[i], by[i] - ay[i])
        m = int(L / (TS / 2)) + 2
        vis = set()
        for t in np.linspace(0, 1, m):
            px, py = ax[i] + (bx[i] - ax[i]) * t, ay[i] + (by[i] - ay[i]) * t
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    vis.add((int((px + dx * pad) // TS), int((py + dy * pad) // TS)))
        extra += [(i, a, b) for a, b in vis]
    if extra:
        e = np.array(extra, np.int64)
        idx, tx, ty = np.concatenate([idx, e[:, 0]]), np.concatenate([tx, e[:, 1]]), np.concatenate([ty, e[:, 2]])
    return idx, tx, ty


def lotes(itens, tam):
    for i in range(0, len(itens), tam):
        yield itens[i:i + tam]


def camada_linhas(pool, cam, geo, raiz):
    cfg = CAMADAS[cam]
    xy, starts, lens = geo
    mx, my = merc(xy[:, 0], xy[:, 1])
    si = segmentos(xy, starts, lens)
    res = {}
    for z in range(cfg['z'][0], cfg['z'][1] + 1):
        t0 = time.time()
        S = T * (2 ** z) * SS
        wss = cfg['w'](z) * SS
        px = np.round(mx * S - 0.5).astype(np.int64)
        py = np.round(my * S - 0.5).astype(np.int64)
        s4 = np.stack([px[si], py[si], px[si + 1], py[si + 1]], 1)
        # segmento de mesma direção: (a, b) com a <= b; e repetidos (a resolução do zoom junta muitos) saem
        tr = (s4[:, 0] > s4[:, 2]) | ((s4[:, 0] == s4[:, 2]) & (s4[:, 1] > s4[:, 3]))
        s4[tr] = s4[tr][:, [2, 3, 0, 1]]
        s4 = np.unique(s4, axis=0)
        pad = int(math.ceil(wss / 2)) + 2
        idx, tx, ty = por_tile(s4[:, 0], s4[:, 1], s4[:, 2], s4[:, 3], pad)
        ordem = np.lexsort((ty, tx))
        idx, tx, ty = idx[ordem], tx[ordem], ty[ordem]
        chave = tx * (1 << 24) + ty
        corte = np.nonzero(np.diff(chave))[0] + 1
        ini = np.concatenate([[0], corte])
        fim = np.concatenate([corte, [len(chave)]])
        TS = T * SS
        itens = []
        for a, b in zip(ini.tolist(), fim.tolist()):
            x, y = int(tx[a]), int(ty[a])
            sg = s4[idx[a:b]] - np.array([x * TS, y * TS, x * TS, y * TS])
            itens.append((x, y, sg.astype(np.int32)))
        # tiles com mais segmentos primeiro (o pool termina junto)
        itens.sort(key=lambda t: -len(t[2]))
        tam = max(1, min(64, len(itens) // (8 * pool._processes) or 1))
        tiles = []
        for _, o in pool.imap_unordered(tarefa_linhas, ((cam, z, cfg['cor'], wss, l, raiz) for l in lotes(itens, tam))):
            tiles += o
        res[z] = tiles
        print('  %s z%-2d %7d segmentos, %6d tiles, %7.1f MB, %5.1f s' % (cam, z, len(s4), len(tiles), sum(t[2] for t in tiles) / 1048576,
                                                                         time.time() - t0), flush=True)
    return res


def le_ativos():
    """(tipos: array de str por ponto, lon, lat, menor) sem guardar as linhas do sqlite (são ~2,5 milhões)."""
    from array import array
    con = sqlite3.connect('file:%s?mode=ro' % G.arquivo_indice().replace(os.sep, '/'), uri=True)
    cod, nomes, menor_t = {}, [], []
    tc, lo, la, me = array('h'), array('d'), array('d'), array('b')
    cur = con.execute("select cam, tipo, lon, lat from e where cam <> 'uc' and lat is not null and lon is not null")
    while True:
        rs = cur.fetchmany(50000)
        if not rs:
            break
        for c, t, x, y in rs:
            k = cod.get(t)
            if k is None:
                k = cod[t] = len(nomes)
                nomes.append(t)
            tc.append(k)
            lo.append(x)
            la.append(y)
            me.append(1 if (c in MENORES or t == 'Para-raios') else 0)
    con.close()
    nomes = np.array(nomes, dtype=object)
    return nomes[np.frombuffer(tc, np.int16)], np.frombuffer(lo), np.frombuffer(la), np.frombuffer(me, np.int8).astype(bool)


def camada_ativos(pool, raiz):
    t0 = time.time()
    tipos, lon, lat, menor = le_ativos()
    mx, my = merc(lon, lat)
    print('ativos: %d (%d postes/IP/PE/para-raios), lidos em %.0f s' % (len(tipos), menor.sum(), time.time() - t0), flush=True)
    ordem_me = ['Ponto de entrega', 'Iluminação pública', 'Para-raios', 'Poste']
    nomes = sorted(set(tipos.tolist()))
    cod_tipo = np.array([nomes.index(t) for t in tipos.tolist()], np.int16)   # (uma vez: o tipo de cada ponto em número)
    res = {}
    for z in range(CAMADAS['ativos']['z'][0], CAMADAS['ativos']['z'][1] + 1):
        t0 = time.time()
        if z <= 13:
            ordem, R, sel = ORDEM_EQ, R_EQ[z], ~menor
        else:
            ordem, R, sel = ordem_me, R_ME[z], menor
        # código de desenho = posição na ordem (o último por cima); tipo fora da ordem: o primeiro (por baixo)
        pos = np.zeros(len(nomes), np.int16)
        for i, t in enumerate(nomes):
            pos[i] = ordem.index(t) + 1 if t in ordem else 0
        estilos = {i: (COR_AT.get(ordem[i - 1] if i else 'Estrutura civil', '#e7eaeb'), R) for i in range(len(ordem) + 1)}
        S = T * (2 ** z) * 4                                # quartos de pixel
        qx = np.floor(mx[sel] * S).astype(np.int64)
        qy = np.floor(my[sel] * S).astype(np.int64)
        oc = pos[cod_tipo[sel]].astype(np.int64)
        u = np.unique(np.stack([oc, qx, qy], 1), axis=0)    # (ordenado pelo código: a ordem de desenho)
        oc, qx, qy = u[:, 0], u[:, 1], u[:, 2]
        pad = (int(math.ceil(R + 0.9)) + 2) * 4
        TQ = T * 4
        ks, ids = [], []
        for dx in (-pad, pad):
            for dy in (-pad, pad):
                ks.append(((qx + dx) // TQ) * (1 << 24) + (qy + dy) // TQ)
                ids.append(np.arange(len(qx)))
        k = np.concatenate(ks)
        i_ = np.concatenate(ids)
        kk = np.unique(np.stack([k, i_], 1), axis=0)        # (tile, ponto) sem repetir; pontos em ordem dentro do tile
        corte = np.nonzero(np.diff(kk[:, 0]))[0] + 1
        itens = []
        for a, b in zip(np.concatenate([[0], corte]).tolist(), np.concatenate([corte, [len(kk)]]).tolist()):
            key = int(kk[a, 0])
            x, y = key >> 24, key & ((1 << 24) - 1)
            ii = kk[a:b, 1]
            pts = np.stack([qx[ii] - x * TQ, qy[ii] - y * TQ, oc[ii]], 1).astype(np.int32)
            itens.append((x, y, pts))
        itens.sort(key=lambda t: -len(t[2]))
        tam = max(1, min(64, len(itens) // (8 * pool._processes) or 1))
        tiles = []
        for _, o in pool.imap_unordered(tarefa_pontos, ((z, l, raiz, estilos) for l in lotes(itens, tam))):
            tiles += o
        res[z] = tiles
        print('  ativos z%-2d %8d pontos, %6d tiles, %7.1f MB, %5.1f s' % (z, len(qx), len(tiles), sum(t[2] for t in tiles) / 1048576, time.time() - t0), flush=True)
    return res


def existe(res):
    """Por zoom: a caixa dos tiles e um mapa de bits (linha a linha) de quais existem, em base64."""
    out = {}
    for z, tiles in res.items():
        if not tiles:
            continue
        xs = np.array([t[0] for t in tiles])
        ys = np.array([t[1] for t in tiles])
        x0, y0 = int(xs.min()), int(ys.min())
        w, h = int(xs.max()) - x0 + 1, int(ys.max()) - y0 + 1
        bits = np.zeros(w * h, np.uint8)
        bits[(ys - y0) * w + (xs - x0)] = 1
        out[str(z)] = {'x0': x0, 'y0': y0, 'w': w, 'h': h, 'n': len(tiles), 'b': base64.b64encode(np.packbits(bits).tobytes()).decode()}
    return out


def finaliza(cam, zs):
    raiz = os.path.join(SAIDA, '_novo')
    res = {}
    for z in zs:
        d = os.path.join(raiz, cam, str(z))
        tiles = []
        if os.path.isdir(d):
            for x in os.listdir(d):
                for f in os.listdir(os.path.join(d, x)):
                    if f.endswith('.png'):
                        tiles.append((int(x), int(f[:-4]), os.path.getsize(os.path.join(d, x, f))))
        res[z] = tiles
    return res


def main():
    args = [a for a in sys.argv[1:]]
    fin = '--finaliza' in args
    if fin:
        args.remove('--finaliza')
    nproc = 5
    if '--proc' in args:
        i = args.index('--proc')
        nproc = int(args[i + 1])
        del args[i:i + 2]
    quais = args or list(CAMADAS)                       # (na ordem de CAMADAS: o mt depois de t1/t2/t3)
    t00 = time.time()
    os.makedirs(SAIDA, exist_ok=True)
    ind_arq = os.path.join(SAIDA, 'indice.json')
    ind = {}
    if os.path.exists(ind_arq):
        with open(ind_arq, encoding='utf-8') as f:
            ind = json.load(f)
    ind.setdefault('camadas', {})
    geo = le_mt_bt() if not fin and any(c in quais for c in ('t1', 't2', 't3', 'bt')) else {}
    print('vãos lidos em %.0f s' % (time.time() - t00), flush=True)
    with Pool(nproc) as pool:
        for cam in quais:
            t0 = time.time()
            raiz = os.path.join(SAIDA, '_novo')
            if fin:                                         # (só fecha o que já está em _novo, nos zooms da camada)
                cfg_ = CAMADAS[cam]
                res = finaliza(cam, range(cfg_['z'][0], cfg_['z'][1] + 1))
                for zz in os.listdir(os.path.join(raiz, cam)):
                    if zz.isdigit() and int(zz) not in res:
                        shutil.rmtree(os.path.join(raiz, cam, zz))
            else:
                if os.path.isdir(os.path.join(raiz, cam)):
                    shutil.rmtree(os.path.join(raiz, cam))
                res = (camada_ativos(pool, raiz) if cam == 'ativos' else camada_mt(pool, raiz) if cam == 'mt'
                       else camada_linhas(pool, cam, geo[cam], raiz))
            ex = existe(res)
            with open(os.path.join(raiz, cam, 'existe.json'), 'w', encoding='utf-8') as f:
                json.dump(ex, f, separators=(',', ':'))
            # troca a pasta da camada de uma vez: a servida sai de lado (renomeada) e a nova entra no lugar; só depois a
            # antiga é apagada (a página nunca fica sem a pasta, e a URL dos tiles leva a versão nova: ?v=)
            dst = os.path.join(SAIDA, cam)
            velha = None
            if os.path.isdir(dst):
                velha = os.path.join(SAIDA, '_velho_%s_%d' % (cam, int(time.time())))
                os.replace(dst, velha)
            os.replace(os.path.join(raiz, cam), dst)
            if velha:
                shutil.rmtree(velha, ignore_errors=True)
            n = sum(len(v) for v in res.values())
            by = sum(t[2] for v in res.values() for t in v)
            h = hashlib.md5(json.dumps(ex, sort_keys=True).encode() + str(by).encode()).hexdigest()[:8]
            todos = [t for v in res.values() for t in v]
            cfg = CAMADAS[cam]
            ind['camadas'][cam] = {'z': list(cfg['z']), 'cor': cfg.get('cor'), 'tiles': n, 'bytes': by, 'v': h,
                                   'seg': round(time.time() - t0, 1), 'gerado': time.strftime('%Y-%m-%d %H:%M'),
                                   'niveis': {z: {'tiles': len(v), 'bytes': sum(t[2] for t in v)} for z, v in res.items()}}
            if todos:
                zz = max(res)
                ex_z = ex.get(str(zz))
                if ex_z:                                  # caixa em graus (do zoom mais alto)
                    def ll(x, y, z):
                        n_ = 2 ** z
                        lon = x / n_ * 360 - 180
                        lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n_))))
                        return lat, lon
                    n_, w_ = ll(ex_z['x0'], ex_z['y0'], zz)
                    s_, e_ = ll(ex_z['x0'] + ex_z['w'], ex_z['y0'] + ex_z['h'], zz)
                    ind['camadas'][cam]['caixa'] = [round(s_, 5), round(w_, 5), round(n_, 5), round(e_, 5)]
            print('%s: %d tiles, %.1f MB em %.0f s' % (cam, n, by / 1048576, time.time() - t0), flush=True)
            ind['v'] = hashlib.md5(json.dumps({k: v['v'] for k, v in sorted(ind['camadas'].items())}).encode()).hexdigest()[:8]
            ind['gerado'] = time.strftime('%Y-%m-%d %H:%M')
            ind['tam'] = T
            ind['formato'] = '<camada>/<z>/<x>/<y>.png (XYZ Web Mercator, 256 px, PNG em paleta); <camada>/existe.json: por zoom x0, y0, w, h e b (bits linha a linha, base64)'
            with open(ind_arq + '.tmp', 'w', encoding='utf-8') as f:     # (gravado ao lado e trocado de uma vez)
                json.dump(ind, f, ensure_ascii=False, separators=(',', ':'))
            os.replace(ind_arq + '.tmp', ind_arq)
    shutil.rmtree(os.path.join(SAIDA, '_novo'), ignore_errors=True)
    print('total %.0f s' % (time.time() - t00))


if __name__ == '__main__':
    main()
