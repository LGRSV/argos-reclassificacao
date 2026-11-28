# API dos vãos da rede para o clique no satélite (servidor.py, rotas /api/vao/*; a página é site/assets/rede-raster.js):
#   /api/vao/perto?lat=&lon=&z=[&px=10][&cams=mt,bs,bv]   o vão mais perto do clique (tolerância em pixels da tela no zoom z)
#        com TODOS os atributos da camada no QGIS (a linha do GPKG pelo fid), a geometria (para realçar) e o resumo do
#        alimentador. cams: mt = vaos_mt, bs = vaos_bt_secundario, bv = vaos_bt_servico (padrão: as três).
#   /api/vao/al?al=AL…    o resumo do alimentador (km por classe, nº de vãos, caixa)
#   /api/vao/status       se o índice existe e de quando é
# Índice: %LOCALAPPDATA%\ARGOS\vaos.sqlite (gis/gera_vaos_idx.py). A base GIS só é lida.
import math
import os
import sqlite3
import struct
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402

IND = os.path.join(os.path.dirname(G.arquivo_indice()), 'vaos.sqlite')
TAB = {0: 'vaos_mt', 1: 'vaos_bt_secundario', 2: 'vaos_bt_servico'}
CAM_ID = {'mt': 0, 'bs': 1, 'bv': 2}
NOME = {0: 'Vão de média tensão', 1: 'Vão de baixa tensão (secundária)', 2: 'Ramal de serviço (BT)'}
PESO = {0: 1.0, 1: 1.2, 2: 1.45}                        # no empate, a MT ganha da BT, e a BT secundária do ramal
HIST = {'Event Type', 'Timestamp', 'User', 'Event Description', 'Job Design Name'}
OCULTOS = {'fid', 'geom'}
_loc = threading.local()


def _db():
    if not os.path.isfile(IND):
        return None
    c = getattr(_loc, 'ind', None)
    if c is None:
        c = _loc.ind = sqlite3.connect('file:%s?mode=ro' % IND.replace('\\', '/'), uri=True, check_same_thread=False)
    return c


def _gpkg():
    c = getattr(_loc, 'gpkg', None)
    if c is None:
        base = G.pasta_gpkg()
        c = _loc.gpkg = sqlite3.connect('file:%s?mode=ro' % os.path.join(base, 'rede_gsa_blocos.gpkg').replace('\\', '/'), uri=True,
                                        check_same_thread=False)
        c.row_factory = sqlite3.Row
    return c


def _geo(blob):
    """[[(lat, lon), ...], ...] do blob int32 do vaos.sqlite."""
    a = struct.unpack('<%di' % (len(blob) // 4), blob)
    n = a[0]
    ns = a[1:1 + n]
    k = 1 + n
    out = []
    for m in ns:
        out.append([(a[k + 2 * i + 1] / 1e7, a[k + 2 * i] / 1e7) for i in range(m)])
        k += 2 * m
    return out


def _dist(px, py, partes):
    """Menor distância (na mesma unidade) do ponto às linhas, em coordenadas locais (x, y)."""
    best = float('inf')
    for p in partes:
        if len(p) == 1:
            best = min(best, math.hypot(p[0][0] - px, p[0][1] - py))
            continue
        for (x1, y1), (x2, y2) in zip(p, p[1:]):
            dx, dy = x2 - x1, y2 - y1
            L2 = dx * dx + dy * dy
            t = 0 if L2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
            best = min(best, math.hypot(x1 + t * dx - px, y1 + t * dy - py))
    return best


def _campos(d):
    attrs, hist = [], []
    for c, v in d.items():
        if c in OCULTOS or v is None or (isinstance(v, str) and not v.strip()):
            continue
        v = str(v).replace('\r', '')
        (hist if c in HIST else attrs).append([c, v.replace('¬ ', ' | ').replace('¬', ',') if c in HIST else v])
    return attrs, hist


def _resumo_al(db, al):
    if not al:
        return None
    r = db.execute('select n, m1, m2, m3, m0, mbs, mbv, s, w, n_, e from al where al = ?', (al,)).fetchone()
    if not r:
        return None
    km = lambda m: round((m or 0) / 1000, 2)
    return {'al': al, 'vaos': r[0], 'km': {'T1': km(r[1]), 'T2': km(r[2]), 'T3': km(r[3]), 'sem classe': km(r[4]),
                                           'BT secundária': km(r[5]), 'BT serviço': km(r[6])},
            'caixa': [r[7], r[8], r[9], r[10]]}


def perto(qs):
    t0 = time.perf_counter()
    try:
        lat, lon = float(qs['lat'][0]), float(qs['lon'][0])
        z = float((qs.get('z') or ['16'])[0])
        px = float((qs.get('px') or ['10'])[0])
        if not all(map(math.isfinite, (lat, lon, z, px))) or abs(lat) > 85 or abs(lon) > 180 or not 0 <= z <= 24 or not 1 <= px <= 60:
            raise ValueError
        cams = [CAM_ID[c] for c in (qs.get('cams') or ['mt,bs,bv'])[0].split(',') if c in CAM_ID] or [0, 1, 2]
    except (KeyError, ValueError, OverflowError):
        return 400, {'ok': False}
    db = _db()
    if not db:
        return 200, {'ok': False, 'msg': 'Índice dos vãos não gerado (gis/gera_vaos_idx.py).'}
    m_px = 156543.03392 * math.cos(math.radians(lat)) / 2 ** z
    tol = min(px * m_px, 3000.0)
    dla = tol / 111320.0
    kx = 111320.0 * math.cos(math.radians(lat))
    dlo = tol / kx
    rows = db.execute('select v.id, v.cam, v.fid, v.al, v.cls, v.m, v.g from rt join v on v.id = rt.id where rt.lo1 >= ? and rt.lo0 <= ? '
                      'and rt.la1 >= ? and rt.la0 <= ? and v.cam in (%s) limit 6000' % ','.join(map(str, cams)),
                      (lon - dlo, lon + dlo, lat - dla, lat + dla)).fetchall()
    melhor = None
    for vid, cam, fid, al, cls, m, g in rows:
        gl = _geo(g)
        loc = [[((lo - lon) * kx, (la - lat) * 111320.0) for la, lo in p] for p in gl]
        d = _dist(0.0, 0.0, loc)
        if d > tol:
            continue
        s = d * PESO[cam]
        if melhor is None or s < melhor[0]:
            melhor = (s, d, vid, cam, fid, al, cls, m, gl)
    if not melhor:
        return 200, {'ok': True, 'vao': None, 'tol_m': round(tol, 1), 'candidatos': len(rows), 'ms': round((time.perf_counter() - t0) * 1000, 1)}
    _, d, vid, cam, fid, al, cls, m, gl = melhor
    reg = _gpkg().execute('select * from "%s" where fid = ?' % TAB[cam], (fid,)).fetchone()
    grupos = []
    if reg:
        a, h = _campos(dict(reg))
        grupos.append({'t': 'Atributos (QGIS · %s)' % TAB[cam], 'c': a})
        if h:
            grupos.append({'t': 'Histórico de edição', 'c': h, 'fechado': True})
    out = {'ok': True, 'tol_m': round(tol, 1), 'candidatos': len(rows),
           'vao': {'id': vid, 'cam': ['mt', 'bs', 'bv'][cam], 'tabela': TAB[cam], 'fid': fid, 'tipo': NOME[cam], 'al': al,
                   'cls': ('T%d' % cls) if cam == 0 and cls else ('sem classe' if cam == 0 else 'BT'), 'm': m, 'dist_m': round(d, 1),
                   'idgis': dict(reg).get('Id') if reg else None,
                   'geom': [[[round(la, 7), round(lo, 7)] for la, lo in p] for p in gl], 'grupos': grupos},
           'al': _resumo_al(db, al)}
    out['ms'] = round((time.perf_counter() - t0) * 1000, 1)
    return 200, out


def al(qs):
    db = _db()
    if not db:
        return 200, {'ok': False}
    r = _resumo_al(db, ((qs.get('al') or [''])[0]).strip().upper()[:20])
    return (200, dict(ok=True, **r)) if r else (404, {'ok': False})


def status(_):
    db = _db()
    if not db:
        return 200, {'ok': False, 'msg': 'Índice dos vãos não gerado (gis/gera_vaos_idx.py).'}
    info = dict(db.execute('select k, v from info'))
    return 200, {'ok': True, 'gerado': info.get('gerado'), 'contagens': info.get('contagens')}


ROTAS = {'perto': perto, 'al': al, 'status': status}


def trata(caminho, qs):
    nome = caminho.rstrip('/').rsplit('/', 1)[-1]
    f = ROTAS.get(nome)
    if not f:
        return 404, {'ok': False, 'msg': 'rota desconhecida'}
    try:
        return f(qs)
    except Exception as e:                               # noqa: BLE001 (a página mostra o erro em vez de travar)
        return 500, {'ok': False, 'msg': '%s: %s' % (type(e).__name__, e)}
