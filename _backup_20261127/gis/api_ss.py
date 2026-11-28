# SS (solicitação de serviço) no ARGOS: busca pelo número, cartão com os dados e a ligação ao ativo da base GIS.
# Índice próprio: %LOCALAPPDATA%\ARGOS\ss.sqlite (gerado por gis/robo_ss.py; o índice da base GIS só é lido).
# Rotas (via gis/api_gis.py):
#   /api/gis/busca?q=SS 427/2024      as SS entram nas sugestões ("SS ETO-RD-AR 00427/2024")
#   /api/gis/ss?n=ETO-RD-AR 00427/2024 dados da SS (grupos de campos) e o ativo ligado
#   /api/gis/ss?e=<id do ativo>       as SS ligadas a um ativo (cartão do ativo)
#   /api/gis/ss_status                se o índice de SS existe, de quando é e de que arquivos
# Ligação SS → ativo (mesma ordem no robô e aqui, quando o índice da base GIS muda depois do robô):
#   1) COD_GIS da SS ("190-15832193" → Id 15832193 da camada do GIS; Id em mais de uma camada: pelo tipo de serviço)
#   2) código do equipamento (NUM_TRAFO / ABRANGENCIA) quando o serviço é no próprio equipamento (trafo, chave, religador…)
#   3) coordenada da SS (COORD_X/COORD_Y, UTM 22S) → o ativo mais provável em até 150 m (índice espacial rt)
#   4) código do equipamento como referência de local (ex.: o trafo da área numa SS de poste)
import datetime as DT
import json
import math
import os
import re
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402

RAIO = 150.0
COMO = {'id': 'pelo Id do GIS da SS (COD_GIS)', 'cod': 'pelo código do equipamento', 'coord': 'pela coordenada da SS',
        'area': 'pelo equipamento de referência (local aproximado)', 'sem': 'sem ativo ligado'}
TIPO = 'Solicitação de serviço'


def arquivo_ss():
    base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
    d = os.path.join(base, 'ARGOS')
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, 'ss.sqlite')


def _ro(caminho):
    if not os.path.isfile(caminho):
        return None
    return sqlite3.connect('file:%s?mode=ro' % caminho.replace('\\', '/'), uri=True, timeout=15)


def db_ss():
    return _ro(arquivo_ss())


def db_idx():
    return _ro(G.arquivo_indice())


def idx_gerado(idx):
    try:
        r = idx.execute("select v from info where k = 'gerado'").fetchone()
        return r[0] if r else ''
    except sqlite3.Error:
        return ''


# ---------- tipo de serviço → camadas preferidas (po poste, tr trafo, is chave/religador, pr proteção, rg regulador…)
def preferencia(texto):
    s = (texto or '').upper()
    if re.search(r'TRANSF|TRAFO|POSTO DE TRANSF|MEDIDOR|RAMAL|PADR[AÃ]O', s):
        return ['tr', 'po', 'is', 'pr', 'rg', 'bc', 'pe']
    if re.search(r'RELIGADOR|REL[EÉ]\b|PROTE[CÇ][AÃ]O|SECCIONALIZ', s):
        return ['is', 'pr', 'po', 'rg', 'tr', 'bc']
    if re.search(r'CHAVE|FUS[IÍ]VEL|SECCION|\bELO\b|FACA', s):
        return ['is', 'pr', 'po', 'tr', 'rg', 'bc']
    if re.search(r'REGULADOR', s):
        return ['rg', 'is', 'po', 'tr']
    if re.search(r'CAPACITOR', s):
        return ['bc', 'po', 'is', 'tr']
    if re.search(r'PARA.?RAIO', s):
        return ['pr', 'po', 'is', 'tr']
    if re.search(r'ILUMINA', s):
        return ['ip', 'po']
    if re.search(r'TORRE|\bLT\b|LINHA DE TRANSM', s):
        return ['to', 'po', 'se']
    if re.search(r'SUBESTA', s):
        return ['se', 'to', 'po']
    return ['po', 'is', 'tr', 'pr', 'rg', 'bc', 'ip', 'pe', 'to', 'ec', 'se']


def _dist(la1, lo1, la2, lo2):
    return math.hypot((la1 - la2) * 111320, (lo1 - lo2) * 111320 * math.cos(math.radians(la1)))


def _perto(idx, lat, lon, pref, raio=RAIO):
    dl = raio / 111320.0
    dn = dl / max(math.cos(math.radians(lat)), 0.2)
    melhor = None
    for i, cam, la, lo in idx.execute('select e.id, e.cam, e.lat, e.lon from rt join e on e.id = rt.id '
                                      'where rt.la0 >= ? and rt.la1 <= ? and rt.lo0 >= ? and rt.lo1 <= ?',
                                      (lat - dl, lat + dl, lon - dn, lon + dn)):
        d = _dist(lat, lon, la, lo)
        if d > raio:
            continue
        rank = pref.index(cam) if cam in pref else len(pref)
        nota = d + 25 * rank                         # tipo compatível pesa mais que a distância (25 m por posição)
        if melhor is None or nota < melhor[0]:
            melhor = (nota, i, cam, d)
    return melhor


def _por_cod(idx, cod, memo):
    k = G.chave(cod)
    if memo is not None and k in memo:
        return memo[k]
    r = idx.execute("select e.id, e.cam, e.lat, e.lon from k join e on e.id = k.e where k.k = ? and e.cam not in ('uc', 'pe', 'ip', 'po') "
                    "limit 20", (k,)).fetchall()
    if memo is not None:
        memo[k] = r
    return r


def resolve(idx, gid, cod, lat, lon, texto, memo=None):
    """→ (id do ativo no índice, camada, método, distância em m entre a SS e o ativo ou None).
    memo: dicionário para reaproveitar as consultas de código (o robô liga dezenas de milhares de SS)."""
    pref = preferencia(texto)
    if gid:
        hits = idx.execute('select g.cam, g.e, e.lat, e.lon from gid g join e on e.id = g.e where g.id = ?', (gid,)).fetchall()
        if hits:
            hits.sort(key=lambda h: pref.index(h[0]) if h[0] in pref else 99)
            cam, e, la, lo = hits[0]
            return e, cam, 'id', (round(_dist(lat, lon, la, lo), 1) if lat is not None and la is not None else None)
    cods = []
    if cod:
        cods = list(_por_cod(idx, cod, memo))
        cods.sort(key=lambda h: (pref.index(h[1]) if h[1] in pref else 99,
                                 _dist(lat, lon, h[2], h[3]) if lat is not None and h[2] is not None else 0))
        if cods and cods[0][1] == pref[0]:
            e, cam, la, lo = cods[0]
            return e, cam, 'cod', (round(_dist(lat, lon, la, lo), 1) if lat is not None and la is not None else None)
    if lat is not None:
        r = _perto(idx, lat, lon, pref)
        if r:
            return r[1], r[2], 'coord', round(r[3], 1)
    if cods:
        e, cam, la, lo = cods[0]
        return e, cam, 'area', (round(_dist(lat, lon, la, lo), 1) if lat is not None and la is not None else None)
    return None, None, 'sem', None


# ---------- consulta
_RX_NUM = re.compile(r'(\d{1,7})\s*/\s*(\d{4})(?!\d)')


def chave_ss(s):
    m = _RX_NUM.search(str(s or ''))
    return '%d/%s' % (int(m.group(1)), m.group(2)) if m else None


def equipe_de(s):
    t = re.sub(r'\d{1,7}\s*/\s*\d{4}.*$', '', str(s or '').upper())
    t = re.sub(r'^\s*SS\b', '', t)
    return re.sub(r'[^0-9A-Z]', '', t)


def pede_ss(txt):
    """O texto pede só SS? ("SS 427/2024", "ss427/2024", "SS ETO-RD-AR 427/2024")"""
    return bool(re.match(r'^\s*s\.?\s?s\b|^\s*ss(?=\d)', txt or '', re.I))


def _br(iso):
    if not iso:
        return ''
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})(?: (\d{2}):(\d{2}))?', iso)
    if not m:
        return iso
    return '%s/%s/%s%s' % (m.group(3), m.group(2), m.group(1), (' %s:%s' % (m.group(4), m.group(5))) if m.group(4) and m.group(4) + m.group(5) != '0000' else '')


def situacao_txt(sit, limite, termino):
    s = (sit or '').strip()
    hoje = DT.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if 'PENDENTE' in s.upper() and limite and limite < hoje and not termino:
        return s + ' (prazo vencido)'
    return s


_COLS = ('num, k, equipe, e, cam, metodo, dist, gid, cod, lat, lon, al, situacao, criticidade, tipo, servico, abertura, limite, '
         'termino, os, ativo_desc, localidade, idx, fonte')


def _linha(r):
    return dict(zip([c.strip() for c in _COLS.split(',')], r))


def _ativo(idx, s, gerado):
    """Ativo da SS: o gravado pelo robô ou, se o índice da base GIS mudou depois, resolvido de novo agora."""
    e, cam, metodo, dist = s['e'], s['cam'], s['metodo'], s['dist']
    if idx is None:
        return None, metodo, dist
    if s['idx'] != gerado:
        e, cam, metodo, dist = resolve(idx, s['gid'], s['cod'], s['lat'], s['lon'], ' '.join(x or '' for x in (s['servico'], s['tipo'], s['ativo_desc'])))
    if e is None:
        return None, metodo, dist
    r = idx.execute('select id, cam, fid, tipo, rot, sub, al, lat, lon from e where id = ?', (e,)).fetchone()
    if not r:
        return None, 'sem', None
    return {'id': r[0], 'cam': r[1], 'tipo': r[3], 'rot': r[4], 'sub': r[5], 'al': r[6], 'lat': r[7], 'lon': r[8]}, metodo, dist


def _ligacao(metodo, dist):
    t = COMO.get(metodo, metodo)
    if dist is not None and metodo in ('coord', 'id', 'cod', 'area'):
        t += ' · %s m da coordenada da SS' % (int(round(dist)) if dist < 10000 else '%.0f k' % (dist / 1000))
    return t


def item_sugestao(s, at, metodo, dist):
    sub = [situacao_txt(s['situacao'], s['limite'], s['termino']), s['tipo'] or s['servico'], ('aberta ' + _br(s['abertura'])[:10]) if s['abertura'] else '']
    lat, lon = (at['lat'], at['lon']) if at else (s['lat'], s['lon'])
    return {'id': at['id'] if at else None, 'cam': at['cam'] if at else None, 'tipo': TIPO, 'rot': 'SS ' + s['num'],
            'sub': ' · '.join(x for x in sub if x), 'al': s['al'] or (at['al'] if at else '') or '', 'lat': lat, 'lon': lon,
            'como': 'exato', 'chave': s['k'],
            'ss': {'n': s['num'], 'situacao': s['situacao'], 'ligacao': _ligacao(metodo, dist),
                   'ativo': ('%s %s' % (at['tipo'], at['rot'])) if at else '', 'sem_local': lat is None}}


def busca(txt, lim=25):
    """Sugestões de SS para o texto (vazio se não tiver número/ano). → (itens, só_SS)"""
    so = pede_ss(txt)
    k = chave_ss(txt)
    if not k:
        return [], so
    db = db_ss()
    if not db:
        return [], so
    rows = [_linha(r) for r in db.execute('select %s from ss where k = ? limit 200' % _COLS, (k,))]
    db.close()
    if not rows:
        return [], so
    eq = equipe_de(txt)
    if eq:
        so_eq = [r for r in rows if eq in (r['equipe'] or '')]
        rows = so_eq or rows
    rows.sort(key=lambda r: (r['equipe'] != eq if eq else False, -(int(re.sub(r'\D', '', r['abertura'] or '0')[:14] or 0))))
    idx = db_idx()
    ger = idx_gerado(idx) if idx else ''
    out = []
    for s in rows[:lim]:
        at, metodo, dist = _ativo(idx, s, ger)
        out.append(item_sugestao(s, at, metodo, dist))
    if idx:
        idx.close()
    return out, so


# campos que nunca aparecem (pessoas, endereços, telefones)
PRIVADO = re.compile(r'(SOLICITANTE|HRNAME|NOME|ENDERE|TELEF|FONE|CELULAR|CPF|CNPJ|E.?MAIL|PLACEMENTDESC|PLACEDESCRIPTION|UC_SIGFI|CONTATO|RG\b)', re.I)


def detalhe(n):
    db = db_ss()
    if not db:
        return 200, {'ok': False, 'msg': 'Índice de SS ainda não foi gerado (gis/robo_ss.py).'}
    num = re.sub(r'\s+', ' ', (n or '').strip().upper())
    num = re.sub(r'^SS\s+', '', num)
    r = db.execute('select %s, dados from ss where num = ?' % _COLS, (num,)).fetchone()
    if not r:
        k = chave_ss(num)
        eq = equipe_de(num)
        cand = db.execute('select %s, dados from ss where k = ?' % _COLS, (k,)).fetchall() if k else []
        cand = [c for c in cand if not eq or eq in (c[2] or '')]
        r = cand[0] if len(cand) == 1 else None
    db.close()
    if not r:
        return 404, {'ok': False, 'msg': 'SS não encontrada no índice.'}
    s = _linha(r[:-1])
    dados = json.loads(r[-1] or '{}')
    idx = db_idx()
    ger = idx_gerado(idx) if idx else ''
    at, metodo, dist = _ativo(idx, s, ger)
    if idx:
        idx.close()
    grupos = []
    for titulo, campos in dados.get('grupos', []):
        c = [[k, v] for k, v in campos if v not in (None, '') and not PRIVADO.search(k)]
        if c:
            grupos.append({'t': titulo, 'c': c, 'fechado': titulo.startswith('Formulário')})
    it = item_sugestao(s, at, metodo, dist)
    return 200, {'ok': True, 'item': it, 'ss': {'num': s['num'], 'situacao': situacao_txt(s['situacao'], s['limite'], s['termino']),
                                                'criticidade': s['criticidade'], 'tipo': s['tipo'], 'servico': s['servico'],
                                                'abertura': _br(s['abertura']), 'limite': _br(s['limite']), 'termino': _br(s['termino']),
                                                'os': s['os'], 'fonte': s['fonte']},
                 'ativo': at, 'ligacao': _ligacao(metodo, dist), 'metodo': metodo, 'grupos': grupos}


def do_ativo(e):
    """SS ligadas a um ativo (para o cartão do ativo)."""
    db = db_ss()
    if not db:
        return 200, {'ok': False, 'itens': []}
    rows = [_linha(r) for r in db.execute('select %s from ss where e = ? order by abertura desc limit 60' % _COLS, (e,))]
    tot = db.execute('select count(*) from ss where e = ?', (e,)).fetchone()[0]
    info = dict(db.execute('select k, v from info'))
    db.close()
    idx = db_idx()
    ger = idx_gerado(idx) if idx else ''
    if idx:
        idx.close()
    if info.get('idx') and info['idx'] != ger:          # índice da base GIS refeito depois do robô: os ids não valem mais
        return 200, {'ok': True, 'itens': [], 'total': 0, 'msg': 'Índice da base GIS mudou: rode "Atualizar SS (reindexar).bat".'}
    itens = [{'num': s['num'], 'situacao': situacao_txt(s['situacao'], s['limite'], s['termino']), 'tipo': s['tipo'] or s['servico'],
              'abertura': _br(s['abertura'])[:10], 'termino': _br(s['termino'])[:10], 'metodo': s['metodo']} for s in rows]
    return 200, {'ok': True, 'itens': itens, 'total': tot}


def rota_ss(qs):
    if qs.get('n'):
        return detalhe(qs['n'][0][:80])
    if qs.get('e'):
        try:
            e = int(qs['e'][0])
            if not 0 < e < 2 ** 62:
                raise ValueError
        except (ValueError, OverflowError):
            return 400, {'ok': False}
        return do_ativo(e)
    return 400, {'ok': False, 'msg': 'use n= (número da SS) ou e= (id do ativo)'}


def status(_):
    db = db_ss()
    if not db:
        return 200, {'ok': False, 'msg': 'Índice de SS ainda não foi gerado (gis/robo_ss.py).'}
    info = dict(db.execute('select k, v from info'))
    n = db.execute('select count(*) from ss').fetchone()[0]
    db.close()
    out = {'ok': True, 'ss': n, 'gerado': info.get('gerado'), 'ate': info.get('ate'), 'de': info.get('de')}
    try:
        out['ligacao'] = json.loads(info.get('ligacao') or '{}')
        out['fontes'] = [os.path.basename(f['caminho']) for f in json.loads(info.get('fontes') or '[]')]
    except ValueError:
        pass
    return 200, out
