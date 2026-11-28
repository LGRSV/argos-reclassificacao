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
#   (o mesmo código existe em cidades diferentes: o candidato pelo código só vale a até 1 km da coordenada da SS ou, sem
#    coordenada, no mesmo alimentador; o Id do GIS a mais de 1 km e em outro alimentador cede ao ativo perto da coordenada)
# Texto livre (descrições, defeito, formulário) passa por mascara(): telefone, CPF/CNPJ, e-mail e nome viram marcadores.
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
    r = idx.execute("select e.id, e.cam, e.lat, e.lon, e.al from k join e on e.id = k.e where k.k = ? and e.cam not in ('uc', 'pe', 'ip', 'po') "
                    "limit 20", (k,)).fetchall()
    if memo is not None:
        memo[k] = r
    return r


LONGE = 1000.0          # ativo achado pelo código a mais de 1 km da coordenada da SS: é um homônimo de outra cidade


def _al(s):
    return re.sub(r'[^0-9A-Z]', '', (s or '').upper())


def _compativel(h, lat, lon, al):
    """Candidato pelo código (id, cam, lat, lon, al) serve para esta SS? Mesmo código existe em cidades diferentes: com a
    coordenada da SS, só até 1 km dela; sem coordenada, só se o alimentador não for outro."""
    _, _, la, lo, hal = h
    if lat is not None and la is not None:
        return _dist(lat, lon, la, lo) <= LONGE
    return not (al and _al(hal) and _al(hal) != al)


def resolve(idx, gid, cod, lat, lon, texto, memo=None, al=None):
    """→ (id do ativo no índice, camada, método, distância em m entre a SS e o ativo ou None).
    memo: dicionário para reaproveitar as consultas de código (o robô liga dezenas de milhares de SS).
    al: alimentador da SS (confere o candidato pelo código quando a SS não tem coordenada)."""
    pref = preferencia(texto)
    al = _al(al)
    perto = None
    if gid:
        hits = idx.execute('select g.cam, g.e, e.lat, e.lon, e.al from gid g join e on e.id = g.e where g.id = ?', (gid,)).fetchall()
        if hits:
            hits.sort(key=lambda h: pref.index(h[0]) if h[0] in pref else 99)
            cam, e, la, lo, hal = hits[0]
            d = round(_dist(lat, lon, la, lo), 1) if lat is not None and la is not None else None
            # Id do GIS a mais de 1 km da coordenada da SS e em outro alimentador: o ativo mais provável perto da coordenada
            if d is not None and d > LONGE and not (al and _al(hal) == al):
                perto = _perto(idx, lat, lon, pref)
                if perto:
                    return perto[1], perto[2], 'coord', round(perto[3], 1)
            return e, cam, 'id', d
    cods = []
    if cod:
        cods = [h for h in _por_cod(idx, cod, memo) if _compativel(h, lat, lon, al)]
        cods.sort(key=lambda h: (pref.index(h[1]) if h[1] in pref else 99,
                                 0 if not al or _al(h[4]) == al else 1,
                                 _dist(lat, lon, h[2], h[3]) if lat is not None and h[2] is not None else 0))
        if cods and cods[0][1] == pref[0]:
            e, cam, la, lo, _ = cods[0]
            return e, cam, 'cod', (round(_dist(lat, lon, la, lo), 1) if lat is not None and la is not None else None)
    if lat is not None:
        r = perto or _perto(idx, lat, lon, pref)
        if r:
            return r[1], r[2], 'coord', round(r[3], 1)
    if cods:
        e, cam, la, lo, _ = cods[0]
        return e, cam, 'area', (round(_dist(lat, lon, la, lo), 1) if lat is not None and la is not None else None)
    return None, None, 'sem', None


# ---------- dados pessoais em texto livre (descrição da SS/OS, defeito, formulário): telefone, CPF/CNPJ, e-mail e nome
# depois de "falar com", "Sr./Sra.", "Dona"… viram marcadores. O robô grava já mascarado e a API mascara de novo ao mostrar.
_NAO_NOME = r'(?!(?:QUE|NO|NA|NOS|E|OU|POIS|INFORMA|INFORMOU|SOLICITA|SOLICITOU|RELATA|RELATOU|PEDE|DIZ|DISSE|TEL|CEL|FONE|CONTATO|RESIDENCIA|LOCAL)\b)'
_PRIV_TXT = [
    (re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+'), '[e-mail]'),
    (re.compile(r'(?<![\d/])\d{2}\.?\d{3}\.?\d{3}\s?/\s?\d{4}\s?-?\s?\d{2}(?!\d)'), '[CNPJ]'),
    (re.compile(r'(?<![\d/.])\d{3}\.\d{3}\.\d{3}\s?-\s?\d{2}(?!\d)'), '[CPF]'),
    (re.compile(r'(\bC\.?P\.?F\.?\W{0,4})\d[\d.\s-]{9,13}\d', re.I), r'\1[CPF]'),
    # número depois de TEL/CEL/CONTATO/WHATS…
    (re.compile(r'(\b(?:TEL|TELS|TELEFONES?|FONES?|CEL|CELULAR|CONTATOS?|WHATS\w*|ZAP|WPP|FONE/WHATS)\b\.?\s*[:=\-]?\s*(?:N[º°O]?\.?\s*)?)'
                r'(?:\(\s*\d{2}\s*\)\s*|\b\d{2}\s?)?\d[\d\s.-]{6,15}\d', re.I), r'\1[telefone]'),
    (re.compile(r'\(\s*\d{2}\s*\)\s*\d[\d\s.-]{6,12}\d'), '[telefone]'),
    (re.compile(r'(?<!\d)(?:[1-9]{2}[\s.-]?)?9\s?\d{4}(?:\s?[-.]\s?|\s)\d{4}(?!\d)'), '[telefone]'),
    (re.compile(r'(?<!\d)(?:[1-9]{2}[\s.-]?)?9\d{8}(?!\d)'), '[telefone]'),
    (re.compile(r'(?<!\d)63[\s.-]?3\d{3}[\s.-]?\d{4}(?!\d)'), '[telefone]'),
    (re.compile(r'(?<![\d/.,])\d{2}\s?3\d{3}\s?-\s?\d{4}(?![\d/])'), '[telefone]'),
    (re.compile(r'(?<![\d/.,-])3\d{3}\s?-\s?\d{4}(?![\d/-])'), '[telefone]'),
    (re.compile(r'(\b(?:FALAR\s+COM|PROCURAR(?:\s+POR)?|SR\.?|SRA\.?|SENHORA?|DONA|CLIENTE\s*:|SOLICITANTE\s*:?)\s+(?:(?:O|A|DO|DA)\s+)?)'
                + _NAO_NOME + r'([A-ZÀ-Ü][A-Za-zÀ-ü]+(?:\s+(?:D[AEO]S?\s+)?' + _NAO_NOME + r'[A-ZÀ-Ü][A-Za-zÀ-ü]{2,})?)', re.I), r'\1[nome]'),
]


def mascara(v):
    if not isinstance(v, str) or not v:
        return v
    for rx, troca in _PRIV_TXT:
        v = rx.sub(troca, v)
    return v


# rótulos do cartão que são códigos/datas (não passam pela máscara: um nº de equipamento não pode virar "[telefone]")
NAO_MASCARA = {'Número', 'Número da OS', 'Id do GIS (COD_GIS)', 'Código do equipamento', 'Coordenada UTM 22S (X, Y)', 'Ocorrência',
               'Abertura', 'Prazo (data limite)', 'Término', 'Situação', 'Criticidade', 'Equipe', 'Alimentador', 'Obra', 'Task'}


# ---------- consulta
_RX_NUM = re.compile(r'(\d{1,7})\s*/\s*(\d{4})(?!\d)')
_RX_NUM2 = re.compile(r'(\d{1,7})\s*/\s*(\d{4}|\d{2})(?!\d)')        # "SS 427/24": ano com 2 dígitos (só quando pede SS)
_RX_PREFIXO = re.compile(r'^\s*(?:S\.?\s?S|O\.?\s?S)(?:\b|(?=\d))\.?', re.I)   # "SS"/"OS" do começo não são equipe


def chave_ss(s, ano2=False):
    m = (_RX_NUM2 if ano2 else _RX_NUM).search(str(s or ''))
    if not m:
        return None
    ano = m.group(2) if len(m.group(2)) == 4 else '20' + m.group(2)
    return '%d/%s' % (int(m.group(1)), ano)


def _antes_do_numero(s):
    return _RX_PREFIXO.sub('', re.sub(r'\d{1,7}\s*/\s*\d{2,4}(?!\d).*$', '', str(s or '').upper()))


def equipe_de(s):
    """Equipe (sem separadores) de um número de SS/OS: 'SS ETO-RD-AR 00427/2024' → 'ETORDAR'; 'OS 427/2024' → ''."""
    return re.sub(r'[^0-9A-Z]', '', _antes_do_numero(s))


def bate_equipe(digitado, numero):
    """A equipe digitada (texto antes do nº/ano) é a do número? Compara por segmentos da equipe ('ETO','RD','AR'): vale a
    equipe inteira, o fim dela ('RD-AR', 'AR') ou junta ('ETORDAR'), nunca um pedaço do meio de um segmento — 'OS' não
    casa com 'ETO-SE-AR' (o substring antigo casava)."""
    d = ''.join(re.findall(r'[0-9A-Z]+', _antes_do_numero(digitado)))
    if not d:
        return True
    r = re.findall(r'[0-9A-Z]+', _antes_do_numero(numero))
    for i in range(len(r)):
        acc = ''
        for j in range(i, len(r)):
            acc += r[j]
            if acc == d:
                return True
            if len(acc) >= len(d):
                break
    return False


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
        e, cam, metodo, dist = resolve(idx, s['gid'], s['cod'], s['lat'], s['lon'], ' '.join(x or '' for x in (s['servico'], s['tipo'], s['ativo_desc'])),
                                       al=s['al'])
    if e is None:
        return None, metodo, dist
    r = idx.execute('select id, cam, fid, tipo, rot, sub, al, lat, lon from e where id = ?', (e,)).fetchone()
    if not r:
        return None, 'sem', None
    return {'id': r[0], 'cam': r[1], 'tipo': r[3], 'rot': r[4], 'sub': r[5], 'al': r[6], 'lat': r[7], 'lon': r[8]}, metodo, dist


def _ligacao(metodo, dist):
    t = COMO.get(metodo, metodo)
    if dist is not None and metodo in ('coord', 'id', 'cod', 'area'):
        t += ' · %s da coordenada da SS' % (('%d m' % int(round(dist))) if dist < 10000 else '%.0f km' % (dist / 1000))
        if dist > LONGE:
            t += ' (longe: confira o local)'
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
    k = chave_ss(txt, ano2=so)
    if not k:
        return [], so
    db = db_ss()
    if not db:
        return [], so
    rows = [_linha(r) for r in db.execute('select %s from ss where k = ? limit 400' % _COLS, (k,))]
    db.close()
    if not rows:
        return [], so
    eq = equipe_de(txt)
    if eq:
        so_eq = [r for r in rows if bate_equipe(txt, r['num'])]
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
    if len(rows) > len(out) and out:              # mais SS com esse número (equipes diferentes) do que as que cabem no menu
        resto = len(rows) - len(out)
        out[-1]['sub'] += ' · e mais %d SS com o nº %s: digite a equipe (ex.: SS %s)' % (resto, k, rows[0]['num'])
        out[-1]['ss']['mais'] = resto
    return out, so


# campos que nunca aparecem (pessoas, endereços, telefones)
PRIVADO = re.compile(r'(SOLICITANTE|HRNAME|NOME|ENDERE|TELEF|FONE|CELULAR|CPF|CNPJ|E.?MAIL|PLACEMENTDESC|PLACEDESCRIPTION|UC_SIGFI|CONTATO|RG\b)', re.I)


def detalhe(n):
    db = db_ss()
    if not db:
        return 200, {'ok': False, 'msg': 'Índice de SS ainda não foi gerado (gis/robo_ss.py).'}
    num = re.sub(r'\s+', ' ', (n or '').strip().upper())
    num = _RX_PREFIXO.sub('', num).strip()
    r = db.execute('select %s, dados from ss where num = ?' % _COLS, (num,)).fetchone()
    cand = []
    if not r:
        k = chave_ss(num, ano2=True)
        cand = db.execute('select %s, dados from ss where k = ?' % _COLS, (k,)).fetchall() if k else []
        cand = [c for c in cand if bate_equipe(num, c[0])]
        r = cand[0] if len(cand) == 1 else None
    db.close()
    if not r and len(cand) > 1:                   # "SS 427/2024" sem a equipe: várias SS têm esse número
        cand.sort(key=lambda c: c[16] or '', reverse=True)
        return 409, {'ok': False, 'msg': 'Várias SS (%d) com o número %s: informe a equipe (ex.: %s).' % (len(cand), chave_ss(num, ano2=True), cand[0][0]),
                     'varias': len(cand), 'opcoes': [c[0] for c in cand[:30]]}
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
        c = [[k, v if k in NAO_MASCARA else mascara(v)] for k, v in campos if v not in (None, '') and not PRIVADO.search(k)]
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
    # duas listas: as SS do próprio ativo (Id do GIS ou código do equipamento) e as de local aproximado (coordenada até
    # 150 m ou equipamento de referência): uma SS do poste vizinho não pode parecer do transformador
    grupos = []
    for g, mets in (('proprio', ('id', 'cod')), ('perto', ('coord', 'area'))):
        q = 'from ss where e = ? and metodo in (?, ?)'
        rows = [_linha(r) for r in db.execute('select %s %s order by abertura desc limit 40' % (_COLS, q), (e,) + mets)]
        tot = db.execute('select count(*) ' + q, (e,) + mets).fetchone()[0]
        grupos.append((g, rows, tot))
    info = dict(db.execute('select k, v from info'))
    db.close()
    idx = db_idx()
    ger = idx_gerado(idx) if idx else ''
    if idx:
        idx.close()
    if info.get('idx') and info['idx'] != ger:          # índice da base GIS refeito depois do robô: os ids não valem mais
        return 200, {'ok': True, 'itens': [], 'perto': [], 'total': 0, 'total_perto': 0,
                     'msg': 'Índice da base GIS mudou: rode "Atualizar SS (reindexar).bat".'}
    out = {'ok': True}
    for g, rows, tot in grupos:
        itens = [{'num': s['num'], 'situacao': situacao_txt(s['situacao'], s['limite'], s['termino']), 'tipo': s['tipo'] or s['servico'],
                  'abertura': _br(s['abertura'])[:10], 'termino': _br(s['termino'])[:10], 'metodo': s['metodo'],
                  'como': {'id': 'Id do GIS', 'cod': 'código', 'coord': 'coordenada · %s m' % int(round(s['dist'] or 0)),
                           'area': 'equip. de referência'}.get(s['metodo'], s['metodo'])} for s in rows]
        if g == 'proprio':
            out.update({'itens': itens, 'total': tot})
        else:
            out.update({'perto': itens, 'total_perto': tot})
    return 200, out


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
