# Grafo verdadeiro da média tensão a partir da base do Rede Sentinela (versão 20/10/2026, pasta local
# ARGOS-base-sentinela-ETO, que NÃO vai para o repositório).
#
# Mesma regra que a auditoria de topologia provou no GIS (gis/auditoria_topologia/relatorio_auditoria_topologia.html):
#   - nó = vértice idêntico da ponta do vão (chave arredondada a 1 cm, UTM 22S);
#   - jumper MT une os dois nós das pontas dele;
#   - o poste não é nó;
#   - a chave MT fica a 0,75 m de um vértice, no meio do conector de 1,5 m que aponta o vão que ela secciona: numa chave
#     NA só a ponta DESSE vão se solta do nó (vira um nó só dela).
# Fonte (DJ) de cada alimentador: hypernodes MT do Sentinela (RANK_PONTA 1), no nó do alimentador mais perto dele.
#
# Uso:  import grafo_sentinela as GS;  g = GS.Grafo()   (g.comp, g.no, g.dj, g.alcancado ...)
import glob
import math
import os

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

AQUI = os.path.dirname(os.path.abspath(__file__))
ARGOS = os.path.dirname(AQUI)
SENTINELA = os.environ.get('ARGOS_SENTINELA') or os.path.join(os.path.dirname(ARGOS), 'ARGOS-base-sentinela-ETO')
CHAVE_M = 1.0          # chave a até 1 m de um vértice (o normal é 0,75 m)


def _num(s):
    return pd.to_numeric(s.astype(str).str.replace(',', '.', regex=False), errors='coerce')


def _key(x, y):
    return np.round(x * 100).astype('int64') * 10 ** 10 + np.round(y * 100).astype('int64')


def le_vaos(cols_extra=()):
    cols = ['ID_TRECHO', 'COD_ALIMENTADOR', 'POSTE_01', 'POSTE_02', 'UTM_E_01', 'UTM_N_01', 'UTM_E_02', 'UTM_N_02',
            'COMPRIMENTO_M', 'LAT', 'LON', 'LAT_02', 'LON_02', 'USO'] + list(cols_extra)
    fs = sorted(glob.glob(os.path.join(SENTINELA, 'parquet', 'partes', 'ARGOS_vaos_MT_*.parquet')))
    if not fs:
        raise SystemExit('Não achei a base do Sentinela em %s (defina ARGOS_SENTINELA).' % SENTINELA)
    v = pd.concat([pd.read_parquet(f, columns=cols) for f in fs], ignore_index=True)
    v['ID_TRECHO'] = v.ID_TRECHO.astype(str)
    for c in ('UTM_E_01', 'UTM_N_01', 'UTM_E_02', 'UTM_N_02', 'COMPRIMENTO_M'):
        v[c] = v[c].astype(float)
    v = v.dropna(subset=['UTM_E_01', 'UTM_N_01', 'UTM_E_02', 'UTM_N_02']).reset_index(drop=True)
    return v


def le_csv(nome, **kw):
    fs = sorted(glob.glob(os.path.join(SENTINELA, 'tabelas', nome + '*.csv')))
    return pd.concat([pd.read_csv(f, sep=';', encoding='utf-8-sig', dtype=str, keep_default_na=False, na_values=[''], **kw) for f in fs], ignore_index=True)


def tipo_trecho():
    bt = le_csv('bloco_trechos', usecols=['ID_OBJ', 'TIPO_OBJ', 'TIPO_TRECHO'])
    bt = bt[(bt.TIPO_OBJ == 'EO_WIRE_SEGMENT_INST') & bt.TIPO_TRECHO.notna()]
    return dict(zip(bt.ID_OBJ.astype(str), bt.TIPO_TRECHO))


class Grafo:
    def __init__(self, log=print, cortar_na=True):
        self.log = log
        v = self.v = le_vaos()
        n = len(v)
        log('vãos MT: %d (%.0f km)' % (n, v.COMPRIMENTO_M.sum() / 1000))
        x = np.r_[v.UTM_E_01.values, v.UTM_E_02.values]
        y = np.r_[v.UTM_N_01.values, v.UTM_N_02.values]
        self.xy = np.c_[x, y]                                   # ponta e = s (lado 1) ou s + n (lado 2)
        k = _key(x, y)
        uk, no = np.unique(k, return_inverse=True)
        self.n_nos_vertice = len(uk)
        self.keys = uk
        no = no.astype(np.int64)
        nxy = np.zeros((len(uk), 2))
        nxy[no] = self.xy
        self.nxy = nxy

        # chaves NA: soltam a ponta do vão que seccionam
        eq = le_csv('equipamentos')
        eq = eq[eq.TIPO_REDE == 'MT'].copy()
        eq['x'], eq['y'] = _num(eq.UTM_E), _num(eq.UTM_N)
        eq = eq.dropna(subset=['x', 'y'])
        self.chaves = eq
        t = cKDTree(nxy)
        d, ino = t.query(eq[['x', 'y']].values)
        eq['no'] = np.where(d <= CHAVE_M, ino, -1)
        eq['dist_no'] = d
        ordem = np.argsort(no, kind='stable')
        ini = np.searchsorted(no[ordem], np.arange(len(uk) + 1))
        self._inc = (ordem, ini)
        outra = np.r_[np.arange(n, 2 * n), np.arange(0, n)]
        eq['ponta'] = -1
        pontas = []
        for i, (nn, cx, cy) in enumerate(zip(eq.no.values, eq.x.values, eq.y.values)):
            if nn < 0:
                pontas.append(-1)
                continue
            es = ordem[ini[nn]:ini[nn + 1]]
            px, py = nxy[nn]
            cvx, cvy = cx - px, cy - py
            best, bc = -1, -2.0
            for e in es:
                ox, oy = self.xy[outra[e]]
                wx, wy = ox - px, oy - py
                nw = math.hypot(wx, wy) * math.hypot(cvx, cvy)
                c = (wx * cvx + wy * cvy) / nw if nw > 0 else -1.0
                if c > bc:
                    bc, best = c, e
            pontas.append(best)
        eq['ponta'] = pontas
        na = (eq.NORMAL_STATUS == 'NA') & (eq.ponta >= 0)
        self.na = eq[na]
        log('chaves MT: %d (%d no vértice); NA cortando: %d' % (len(eq), (eq.no >= 0).sum(), na.sum()))

        no2 = no.copy()
        if cortar_na:
            cortadas = np.unique(self.na.ponta.values.astype(np.int64))
            no2[cortadas] = len(uk) + np.arange(len(cortadas))
            ntot = len(uk) + len(cortadas)
        else:
            ntot = len(uk)
        self.no = no2                                          # nó de cada ponta, já com NA cortando

        # jumpers
        j = le_csv('jumpers')
        j = j[j.TIPO_REDE == 'MT'].copy()
        for c in ('UTM_E_01', 'UTM_N_01', 'UTM_E_02', 'UTM_N_02'):
            j[c] = _num(j[c])
        j = j.dropna(subset=['UTM_E_01', 'UTM_N_01', 'UTM_E_02', 'UTM_N_02'])
        k1, k2 = _key(j.UTM_E_01.values, j.UTM_N_01.values), _key(j.UTM_E_02.values, j.UTM_N_02.values)
        i1, i2 = np.searchsorted(uk, k1), np.searchsorted(uk, k2)
        i1c, i2c = np.minimum(i1, len(uk) - 1), np.minimum(i2, len(uk) - 1)
        ok1, ok2 = uk[i1c] == k1, uk[i2c] == k2
        j['ok1'], j['ok2'] = ok1, ok2
        self.jumpers = j
        jj = ok1 & ok2
        log('jumpers MT: %d com coordenada; ligam: %d; uma ponta solta: %d; duas soltas: %d' % (
            len(j), jj.sum(), (ok1 ^ ok2).sum(), (~ok1 & ~ok2).sum()))

        a = np.r_[no2[:n], i1c[jj]]
        b = np.r_[no2[n:], i2c[jj]]
        m = coo_matrix((np.ones(len(a), dtype=np.int8), (a, b)), shape=(ntot, ntot))
        nc, comp_no = connected_components(m, directed=False)
        self.comp_no = comp_no
        self.comp = comp_no[no2[:n]]                           # pedaço de cada vão
        log('pedaços: %d' % nc)
        self._fontes()

    def _fontes(self):
        v = self.v
        h = le_csv('hypernodes')
        h = h[h.TIPO_REDE == 'MT'].copy()
        h['x'], h['y'], h['r'] = _num(h.UTM_E), _num(h.UTM_N), _num(h.RANK_PONTA)
        h = h.dropna(subset=['x', 'y']).sort_values('r').drop_duplicates('COD_ALIMENTADOR')
        n = len(v)
        al = v.COD_ALIMENTADOR.values
        self.dj = {}
        grupos = pd.Series(np.arange(n)).groupby(al).indices
        for _, r in h.iterrows():
            ss = grupos.get(r.COD_ALIMENTADOR)
            if ss is None:
                continue
            es = np.r_[ss, ss + n]
            d = np.hypot(self.xy[es, 0] - r.x, self.xy[es, 1] - r.y)
            i = int(d.argmin())
            e = es[i]
            self.dj[r.COD_ALIMENTADOR] = {'ponta': int(e), 'dist_m': float(d[i]), 'comp': int(self.comp_no[self.no[e]]),
                                          'x': r.x, 'y': r.y}
        self.hyper = h
        comps_dj = {d['comp'] for d in self.dj.values()}
        self.alcancado = np.isin(self.comp, list(comps_dj))
        km = v.COMPRIMENTO_M.values
        self.log('fontes (DJ): %d alimentadores; km alcançado de algum DJ: %.0f de %.0f (%.1f%%)' % (
            len(self.dj), km[self.alcancado].sum() / 1000, km.sum() / 1000, 100 * km[self.alcancado].sum() / km.sum()))

    def ll(self, e):
        """lat, lon da ponta e."""
        n = len(self.v)
        r = self.v.iloc[e % n]
        return (float(r.LAT), float(r.LON)) if e < n else (float(r.LAT_02), float(r.LON_02))
