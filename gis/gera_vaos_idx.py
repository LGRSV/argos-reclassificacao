# Índice espacial dos vãos da base GIS para o clique na rede do satélite (gis/api_vao.py, /api/vao/perto) e fonte dos tiles
# raster (gis/gera_tiles.py).
#
# Lê (só leitura) rede_gsa_blocos.gpkg: vaos_mt (TIPO_TRECHO 1/2/3 → classe), vaos_bt_secundario e vaos_bt_servico;
# fica de fora o vão com Estado = Removed. Grava %LOCALAPPDATA%\ARGOS\vaos.sqlite:
#   v(id, cam, fid, al, cls, m, g)   cam 0 = vaos_mt, 1 = vaos_bt_secundario, 2 = vaos_bt_servico; fid = a linha no GPKG
#                                    (os atributos são lidos de lá na hora, como gis/api_gis.py faz); cls 1/2/3 (0 = sem
#                                    TIPO_TRECHO); m = comprimento em metros (UTM); g = geometria em lat/lon (int32 1e-7 grau:
#                                    [nº de partes, pontos de cada parte..., lon, lat, lon, lat...])
#   rt (R*Tree: id, lo0, lo1, la0, la1)
#   al(al, n, m1, m2, m3, m0, mbs, mbv, s, w, n_, e)   o resumo de cada alimentador (km por classe e a caixa)
#   info(k, v)
# E, para o gera_tiles.py, %LOCALAPPDATA%\ARGOS\vaos_np\<cam>.npz (as mesmas linhas em numpy: classe, alimentador, partes, lon/lat).
#
# Uso: py -3 -X utf8 gis\gera_vaos_idx.py          (~2 min; o GPKG não é alterado)
import json
import math
import os
import sqlite3
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402

CAMS = [(0, 'mt', 'vaos_mt'), (1, 'bs', 'vaos_bt_secundario'), (2, 'bv', 'vaos_bt_servico')]
D_ARGOS = os.path.dirname(G.arquivo_indice())
SAIDA = os.path.join(D_ARGOS, 'vaos.sqlite')
NPD = os.path.join(D_ARGOS, 'vaos_np')

# ---------- UTM 22S → lat/lon em numpy (a mesma conta de gis_lib.utm_ll) ----------
_a, _f = 6378137.0, 1 / 298.257222101
_e2 = _f * (2 - _f)
_ep2 = _e2 / (1 - _e2)
_k0 = 0.9996
_e1 = (1 - math.sqrt(1 - _e2)) / (1 + math.sqrt(1 - _e2))


def utm_ll_np(x, y, zona=22):
    x = x - 500000.0
    y = y - 10000000.0
    m = y / _k0
    mu = m / (_a * (1 - _e2 / 4 - 3 * _e2 ** 2 / 64 - 5 * _e2 ** 3 / 256))
    p1 = (mu + (3 * _e1 / 2 - 27 * _e1 ** 3 / 32) * np.sin(2 * mu) + (21 * _e1 ** 2 / 16 - 55 * _e1 ** 4 / 32) * np.sin(4 * mu)
          + (151 * _e1 ** 3 / 96) * np.sin(6 * mu) + (1097 * _e1 ** 4 / 512) * np.sin(8 * mu))
    s, c, t = np.sin(p1), np.cos(p1), np.tan(p1)
    n1 = _a / np.sqrt(1 - _e2 * s * s)
    t1 = t * t
    c1 = _ep2 * c * c
    r1 = _a * (1 - _e2) / (1 - _e2 * s * s) ** 1.5
    d = x / (n1 * _k0)
    lat = p1 - (n1 * t / r1) * (d * d / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 * c1 - 9 * _ep2) * d ** 4 / 24
                                + (61 + 90 * t1 + 298 * c1 + 45 * t1 * t1 - 252 * _ep2 - 3 * c1 * c1) * d ** 6 / 720)
    lon = (d - (1 + 2 * t1 + c1) * d ** 3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1 * c1 + 8 * _ep2 + 24 * t1 * t1) * d ** 5 / 120) / c
    return np.degrees(lat), (zona * 6 - 183) + np.degrees(lon)


_ENV = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}


def partes(blob):
    """Blob do GeoPackage → lista de arrays (n, 2) em UTM. Caminho rápido para LineString/MultiLineString 2D; o resto
    vai pelo gis_lib.geom()."""
    if not blob or len(blob) < 8 or blob[:2] != b'GP':
        return []
    o = 8 + _ENV.get((blob[3] >> 1) & 7, 0)
    if blob[o] == 1:
        t = struct.unpack_from('<I', blob, o + 1)[0]
        if t == 5:
            n = struct.unpack_from('<I', blob, o + 5)[0]
            o += 9
            out = []
            for _ in range(n):
                if blob[o] != 1 or struct.unpack_from('<I', blob, o + 1)[0] != 2:
                    break
                k = struct.unpack_from('<I', blob, o + 5)[0]
                out.append(np.frombuffer(blob, '<f8', k * 2, o + 9).reshape(k, 2))
                o += 9 + 16 * k
            else:
                return out
        elif t == 2:
            k = struct.unpack_from('<I', blob, o + 5)[0]
            return [np.frombuffer(blob, '<f8', k * 2, o + 9).reshape(k, 2)]
    return [np.array(p, dtype=np.float64).reshape(-1, 2) for p in G.geom(blob) if len(p)]


def main():
    base = G.pasta_gpkg()
    if not base:
        raise SystemExit('Não achei a base GIS.')
    arq = os.path.join(base, 'rede_gsa_blocos.gpkg')
    t0 = time.time()
    # (confere a conta em numpy contra a do gis_lib)
    xs, ys = np.array([780000.0, 812345.6, 650000.0]), np.array([8800000.0, 8870000.0, 8500000.0])
    la, lo = utm_ll_np(xs, ys)
    for i in range(3):
        a, b = G.utm_ll(xs[i], ys[i])
        assert abs(a - la[i]) < 1e-9 and abs(b - lo[i]) < 1e-9, 'utm_ll_np difere do gis_lib'
    con = sqlite3.connect('file:%s?mode=ro' % arq.replace('\\', '/'), uri=True)
    tmp = SAIDA + '.novo'
    if os.path.exists(tmp):
        os.remove(tmp)
    out = sqlite3.connect(tmp)
    out.executescript('''
        pragma journal_mode=off; pragma synchronous=off; pragma page_size=8192;
        create table v(id integer primary key, cam integer, fid integer, al text, cls integer, m real, g blob);
        create virtual table rt using rtree(id, lo0, lo1, la0, la1);
        create table info(k text primary key, v text);
    ''')
    os.makedirs(NPD, exist_ok=True)
    resumo = {}
    vid = 0
    cont = {}
    for cam, nome, tab in CAMS:
        t1 = time.time()
        srs = G.srs_da_camada(con, tab)
        assert srs == 31982, (tab, srs)
        sel_cls = 'TIPO_TRECHO' if cam == 0 else "''"
        cur = con.execute('select fid, Alimentador, %s, Estado, geom from "%s"' % (sel_cls, tab))
        # numpy para os tiles: por vão a classe, o alimentador e o intervalo de partes; por parte o intervalo de pontos
        als_idx, als = {}, []
        v_cls, v_al, v_p0, v_id = [], [], [], []
        p_n = []
        xy_chunks = []
        n_rem = n_vazio = 0
        buf = []                                       # (um vão por vez, em lotes de 20 mil para a conversão em numpy)

        def despeja(buf):
            nonlocal vid
            allxy = np.concatenate([p for b in buf for p in b[3]])
            lat, lon = utm_ll_np(allxy[:, 0], allxy[:, 1])
            ilon = np.round(lon * 1e7).astype(np.int32)
            ilat = np.round(lat * 1e7).astype(np.int32)
            xy_chunks.append(np.stack([lon, lat], 1))
            rows, rts = [], []
            k = 0
            for fid, al, cl, ps in buf:
                vid += 1
                ns = [len(p) for p in ps]
                tot = sum(ns)
                lo_, la_ = ilon[k:k + tot], ilat[k:k + tot]
                g = np.empty(1 + len(ns) + 2 * tot, np.int32)
                g[0] = len(ns)
                g[1:1 + len(ns)] = ns
                g[1 + len(ns)::2] = lo_
                g[2 + len(ns)::2] = la_
                m = 0.0
                for p in ps:
                    if len(p) > 1:
                        m += float(np.sqrt((np.diff(p, axis=0) ** 2).sum(1)).sum())
                rows.append((vid, cam, fid, al, cl, round(m, 2), g.tobytes()))
                rts.append((vid, lo_.min() / 1e7, lo_.max() / 1e7, la_.min() / 1e7, la_.max() / 1e7))
                k += tot
                # numpy
                if al not in als_idx:
                    als_idx[al] = len(als)
                    als.append(al)
                v_cls.append(cl)
                v_al.append(als_idx[al])
                v_p0.append(len(p_n))
                v_id.append(vid)
                p_n.extend(ns)
                # resumo do alimentador
                if al:
                    r = resumo.setdefault(al, [0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 180.0, 180.0, -180.0, -180.0])
                    r[0] += 1
                    r[{0: {1: 1, 2: 2, 3: 3}.get(cl, 4), 1: 5, 2: 6}[cam]] += m
                    a0, a1, o0, o1 = la_.min() / 1e7, la_.max() / 1e7, lo_.min() / 1e7, lo_.max() / 1e7
                    r[7], r[8], r[9], r[10] = min(r[7], a0), min(r[8], o0), max(r[9], a1), max(r[10], o1)
            out.executemany('insert into v values (?,?,?,?,?,?,?)', rows)
            out.executemany('insert into rt values (?,?,?,?,?)', rts)

        for fid, al, tt, est, blob in cur:
            if est == 'Removed':
                n_rem += 1
                continue
            ps = [p for p in partes(blob) if len(p) >= 1]
            if not ps:
                n_vazio += 1
                continue
            cl = int(tt) if (cam == 0 and tt in ('1', '2', '3')) else 0
            buf.append((fid, al or '', cl, ps))
            if len(buf) >= 20000:
                despeja(buf)
                buf = []
        if buf:
            despeja(buf)
        xy = np.concatenate(xy_chunks) if xy_chunks else np.zeros((0, 2))
        p_n = np.array(p_n, np.int64)
        np.savez(os.path.join(NPD, nome + '.npz'), cls=np.array(v_cls, np.int8), al=np.array(v_al, np.int32),
                 p0=np.array(v_p0 + [len(p_n)], np.int64), pn=p_n, xy=xy, id=np.array(v_id, np.int64),
                 als=np.array(als, dtype=str))
        cont[tab] = {'vaos': len(v_cls), 'removidos': n_rem, 'sem_geometria': n_vazio, 'pontos': int(len(xy))}
        print('%-20s %8d vãos, %9d pontos, %d removidos, %d sem geometria  (%.0f s)' % (tab, len(v_cls), len(xy), n_rem, n_vazio, time.time() - t1), flush=True)
        out.commit()
    out.execute('create table al(al text primary key, n integer, m1 real, m2 real, m3 real, m0 real, mbs real, mbv real, s real, w real, n_ real, e real)')
    out.executemany('insert into al values (?,?,?,?,?,?,?,?,?,?,?,?)', [(k, *v) for k, v in resumo.items()])
    out.execute('create index v_al on v(al)')
    st = os.stat(arq)
    out.executemany('insert into info values (?,?)', [('gerado', time.strftime('%Y-%m-%d %H:%M')), ('gpkg', arq),
                                                       ('gpkg_mtime', str(int(st.st_mtime))), ('gpkg_size', str(st.st_size)),
                                                       ('contagens', json.dumps(cont, ensure_ascii=False))])
    out.commit()
    out.close()
    con.close()
    if os.path.exists(SAIDA):
        os.remove(SAIDA)
    os.replace(tmp, SAIDA)
    print('vaos.sqlite: %.0f MB em %.0f s (%s)' % (os.path.getsize(SAIDA) / 1048576, time.time() - t0, SAIDA))


if __name__ == '__main__':
    main()
