# Base GIS do ARGOS: funções comuns ao gerador do índice (gera_indice_gis.py) e ao servidor (servidor.py).
# Lê os GeoPackage do projeto QGIS (Disponibilizacao_rede_ETO.qgz) direto com sqlite3, sem instalar nada.
import math
import os
import re
import struct

AQUI = os.path.dirname(os.path.abspath(__file__))
ARGOS = os.path.dirname(AQUI)

# Pasta da base GIS: a do projeto QGIS (02_PROCESSAMENTOS_GPKG) e, se não existir, a cópia em _LEGADO_RUNTIME.
# Para usar outra pasta, ponha o caminho dela em gis/pasta_base.txt.
def pasta_gpkg():
    cands = []
    cfg = os.path.join(AQUI, 'pasta_base.txt')
    if os.path.isfile(cfg):
        with open(cfg, encoding='utf-8-sig') as f:
            p = f.read().strip().strip('"')
            if p:
                cands.append(p)
    raiz = os.path.join(os.path.dirname(os.path.dirname(ARGOS)), 'Base de Ativos GIS', '01_PROJETO_QGIS_PRINCIPAL')
    cands += [os.path.join(raiz, '02_PROCESSAMENTOS_GPKG'),
              os.path.join(raiz, '_LEGADO_RUNTIME_NAO_USAR_20260831', '04_processamentos')]
    for c in cands:
        if os.path.isfile(os.path.join(c, 'rede_gsa_blocos.gpkg')):
            return c
    return None


def pasta_csv():
    g = pasta_gpkg()
    if not g:
        return None
    for c in (os.path.join(os.path.dirname(g), '00_CSV_GSA'), os.path.join(os.path.dirname(g), '01_CSV_GSA')):
        if os.path.isfile(os.path.join(c, '00_eo_consumidor.csv')):
            return c
    return None


def arquivo_indice():
    base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
    d = os.path.join(base, 'ARGOS')
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, 'indice_gis.sqlite')


# ---------- chave de busca: maiúsculas, só letras e números; número puro sem zeros à esquerda ----------
def chave(s):
    k = re.sub(r'[^0-9A-Z]', '', str(s or '').upper())
    if k.isdigit():
        k = k.lstrip('0') or '0'
    return k


# ---------- geometria do GeoPackage ----------
_ENV = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}


def _wkb(b, o):
    """Lê uma geometria WKB a partir de o. Devolve (lista de linhas [[(x, y), ...]], fim)."""
    le = b[o] == 1
    E = '<' if le else '>'
    t = struct.unpack_from(E + 'I', b, o + 1)[0]
    o += 5
    base, dz = t % 1000, t // 1000
    if t & 0x80000000 or t & 0x40000000:          # EWKB
        dz = (1 if t & 0x80000000 else 0) + (1 if t & 0x40000000 else 0)
        base = t & 0xFFFF
        if t & 0x20000000:
            o += 4
        dims = 2 + dz
    else:
        dims = 2 + (1 if dz in (1, 2) else 2 if dz == 3 else 0)
    if base == 1:
        x, y = struct.unpack_from(E + 'dd', b, o)
        return [[(x, y)]], o + 8 * dims
    if base == 2:
        n = struct.unpack_from(E + 'I', b, o)[0]
        o += 4
        pts = []
        for i in range(n):
            x, y = struct.unpack_from(E + 'dd', b, o + i * 8 * dims)
            pts.append((x, y))
        return [pts], o + n * 8 * dims
    if base == 3:
        nr = struct.unpack_from(E + 'I', b, o)[0]
        o += 4
        out = []
        for _ in range(nr):
            n = struct.unpack_from(E + 'I', b, o)[0]
            o += 4
            out.append([struct.unpack_from(E + 'dd', b, o + i * 8 * dims) for i in range(n)])
            o += n * 8 * dims
        return out, o
    if base in (4, 5, 6, 7):
        n = struct.unpack_from(E + 'I', b, o)[0]
        o += 4
        out = []
        for _ in range(n):
            g, o = _wkb(b, o)
            out += g
        return out, o
    return [], o


def geom(blob):
    """Blob do GeoPackage → lista de linhas/anéis [[(x, y), ...]] no sistema da camada."""
    if not blob or len(blob) < 8 or blob[:2] != b'GP':
        return []
    env = _ENV.get((blob[3] >> 1) & 7, 0)
    try:
        return _wkb(blob, 8 + env)[0]
    except struct.error:
        return []


# ---------- UTM 22S (SIRGAS 2000, EPSG:31982) → latitude e longitude ----------
_a, _f = 6378137.0, 1 / 298.257222101
_e2 = _f * (2 - _f)
_ep2 = _e2 / (1 - _e2)
_k0 = 0.9996
_e1 = (1 - math.sqrt(1 - _e2)) / (1 + math.sqrt(1 - _e2))


def utm_ll(x, y, zona=22, sul=True):
    x -= 500000.0
    if sul:
        y -= 10000000.0
    m = y / _k0
    mu = m / (_a * (1 - _e2 / 4 - 3 * _e2 ** 2 / 64 - 5 * _e2 ** 3 / 256))
    p1 = (mu + (3 * _e1 / 2 - 27 * _e1 ** 3 / 32) * math.sin(2 * mu) + (21 * _e1 ** 2 / 16 - 55 * _e1 ** 4 / 32) * math.sin(4 * mu)
          + (151 * _e1 ** 3 / 96) * math.sin(6 * mu) + (1097 * _e1 ** 4 / 512) * math.sin(8 * mu))
    s, c, t = math.sin(p1), math.cos(p1), math.tan(p1)
    n1 = _a / math.sqrt(1 - _e2 * s * s)
    t1 = t * t
    c1 = _ep2 * c * c
    r1 = _a * (1 - _e2) / (1 - _e2 * s * s) ** 1.5
    d = x / (n1 * _k0)
    lat = p1 - (n1 * t / r1) * (d * d / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 * c1 - 9 * _ep2) * d ** 4 / 24
                                + (61 + 90 * t1 + 298 * c1 + 45 * t1 * t1 - 252 * _ep2 - 3 * c1 * c1) * d ** 6 / 720)
    lon = (d - (1 + 2 * t1 + c1) * d ** 3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1 * c1 + 8 * _ep2 + 24 * t1 * t1) * d ** 5 / 120) / c
    return math.degrees(lat), (zona * 6 - 183) + math.degrees(lon)


def srs_da_camada(con, tabela):
    r = con.execute('select srs_id from gpkg_geometry_columns where table_name=?', (tabela,)).fetchone()
    return r[0] if r else None


def para_ll(srs, x, y):
    if srs == 31982:
        return utm_ll(x, y)
    return y, x                                    # 4674 / 4326: já é grau (x = longitude)


def ponto_ll(srs, blob):
    """Ponto da geometria (ponto, ou o centro da caixa para linhas e áreas) em (lat, lon)."""
    g = geom(blob)
    pts = [p for parte in g for p in parte]
    if not pts:
        return None
    if len(pts) == 1:
        x, y = pts[0]
    else:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    lat, lon = para_ll(srs, x, y)
    if not (-35 < lat < 6 and -75 < lon < -30):    # fora do Brasil: geometria ruim
        return None
    return lat, lon


# ---------- camadas que entram na busca ----------
# arquivo, tabela, tipo (texto ou função da linha), campos-chave, rótulo, linha de baixo
def _tipo_isolacao(r):
    s = (r.get('Style Subcode') or '').upper()
    for p, n in (('RD', 'Religador'), ('FR', 'Chave fusível religadora'), ('FU', 'Chave fusível'), ('CF', 'Chave faca'),
                 ('IS', 'Chave interruptora sob carga'), ('CT', 'Chave tripolar')):
        if s.startswith(p):
            na = ' (NA)' if ',NA' in s.replace(' ', '') or 'OPEN' in s else ''
            return n + na
    return 'Equipamento de isolação'


def _tipo_protecao(r):
    s = (r.get('Style Subcode') or '').upper()
    return 'Indicador de falta' if s.startswith('IF') else 'Para-raios' if s.startswith('PR') else 'Equipamento de proteção'


def _j(*xs):
    return ' · '.join(str(x).strip() for x in xs if x not in (None, '') and str(x).strip())


CAMADAS = [
    # id curto, arquivo, tabela, tipo, chaves, rótulo(r), sub(r), alimentador
    ('tr', 'rede_gsa_eto.gpkg', 'transformadores', 'Transformador', ['Name', 'Id', 'Id_Ativo', 'Tombamento'],
     lambda r: r.get('Name') or r.get('Id'), lambda r: _j((r.get('Potência Nominal (kVA)') or '') and r['Potência Nominal (kVA)'] + ' kVA', r.get('Localidade')), 'Alimentador'),
    ('is', 'rede_gsa_eto.gpkg', 'equipamentos_isolacao', _tipo_isolacao, ['Name', 'Id'],
     lambda r: r.get('Name') or r.get('Id'), lambda r: _j(r.get('Especificação'), r.get('Localidade')), 'Alimentador'),
    ('pr', 'rede_gsa_complementares.gpkg', 'equipamentos_protecao', _tipo_protecao, ['Name', 'Id'],
     lambda r: r.get('Name') or r.get('Id'), lambda r: _j(r.get('Especificação')), 'Alimentador'),
    ('rg', 'rede_gsa_complementares.gpkg', 'reguladores', 'Regulador de tensão', ['Name', 'Id', 'Tombamento'],
     lambda r: r.get('Name') or r.get('Id'), lambda r: _j(r.get('Localidade')), 'Alimentador'),
    ('bc', 'rede_gsa_complementares.gpkg', 'regulacao_banco_capacitor', 'Banco de capacitor', ['Name', 'Id'],
     lambda r: r.get('Name') or r.get('Id'), lambda r: _j(r.get('Especificação'), r.get('Localidade')), 'Alimentador'),
    ('cv', 'rede_gsa_complementares.gpkg', 'regulacao_conversor_frequencia', 'Conversor / regulação', ['Name', 'Id'],
     lambda r: r.get('Name') or r.get('Id'), lambda r: _j(r.get('Tipo de Dispositivo'), r.get('Localidade')), 'Alimentador'),
    ('re', 'rede_gsa_complementares.gpkg', 'regulacao_reatores', 'Reator', ['Name', 'Id'],
     lambda r: r.get('Name') or r.get('Id'), lambda r: _j(r.get('Localidade')), 'Alimentador'),
    ('se', 'rede_gsa_complementares.gpkg', 'subestacoes', 'Subestação', ['Id', 'Sigla da Subestação', 'Nome'],
     lambda r: r.get('Nome') or r.get('Id'), lambda r: _j(r.get('Sigla da Subestação'), r.get('Código do Catálogo')), None),
    ('to', 'rede_gsa_complementares.gpkg', 'torres', 'Torre', ['Id', 'Number'],
     lambda r: r.get('Number') or r.get('Id'), lambda r: _j(r.get('Tipo da Torre'), r.get('Localidade')), None),
    ('ec', 'rede_gsa_complementares.gpkg', 'estruturas_civis', 'Estrutura civil', ['Id'],
     lambda r: r.get('Id'), lambda r: _j(r.get('Tipo de Estrutura Civil')), 'Alimentador'),
    ('ip', 'rede_gsa_complementares.gpkg', 'iluminacao_publica', 'Iluminação pública', ['Id'],
     lambda r: r.get('Id'), lambda r: _j(r.get('Lamp Type'), r.get('Potência da Lâmpada'), r.get('Localidade')), 'Alimentador'),
    ('po', 'rede_gsa_blocos.gpkg', 'postes', 'Poste', ['Id'],
     lambda r: r.get('Id'), lambda r: _j(r.get('Código do Catálogo'), r.get('Material'), r.get('Localidade')), None),
    ('pe', 'rede_gsa_blocos.gpkg', 'pontos_entrega', 'Ponto de entrega', ['Id', 'Num CDC'],
     lambda r: r.get('Id'), lambda r: _j(r.get('Num CDC') and 'UC ' + r['Num CDC'], r.get('Tensão Nominal')), None),
]
CAM = {c[0]: c for c in CAMADAS}

# Campos do consumidor (00_eo_consumidor.csv) que aparecem no cartão da UC. Nome do cliente e endereço ficam de fora.
UC_CAMPOS = ['Num Cdc', 'Num Uc Aneel', 'Id Ponto Entrega', 'Cod Tipo Consumidor', 'Dsc Classe', 'Dsc Atividade', 'Ind Situacao',
             'Ind Situacao Contrato', 'Ind Area', 'Ind Tipo Tarifa', 'Ind Fase', 'Num Medidor', 'Ind Tipo Medidor',
             'Cod Transformador', 'Cod Alimentador', 'Cod Subestacao', 'Nom Municipio', 'Nom Bairro', 'TIPO_ATENDIMENTO',
             'Dth Atualizacao Comercial', 'Latitude', 'Longitude']
