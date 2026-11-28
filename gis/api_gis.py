# API da base GIS para a busca do mapa do ARGOS (servidor.py):
#   /api/gis/busca?q=…          sugestões enquanto digita (ID do GIS, código, nº do poste, UC, tombamento…)
#   /api/gis/item?id=…          o ativo com todos os campos da camada no QGIS (e, na UC, os dados do consumidor)
#   /api/gis/perto?lat=&lon=&r= os ativos em volta de um ponto (para plotar no mapa)
#   /api/gis/status             se o índice existe e de quando é
import csv
import math
import os
import re
import sqlite3
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402
try:                                                   # SS (solicitação de serviço): índice próprio, gis/robo_ss.py
    import api_ss as SS  # noqa: E402
except Exception:                                      # noqa: BLE001 (sem o módulo: a busca segue sem SS)
    SS = None


def _equipe(txt):
    """Equipe digitada antes do nº/ano, sem separadores e sem o "OS"/"SS" do começo."""
    if SS:
        return SS.equipe_de(txt)
    t = re.sub(r'^\s*(?:S\.?\s?S|O\.?\s?S)(?:\b|(?=\d))\.?', '', re.sub(r'\d{1,7}\s*/\s*\d{4}.*$', '', txt.upper()), flags=re.I)
    return re.sub(r'[^0-9A-Z]', '', t)


def _bate_equipe(txt, numero):
    """A equipe digitada é a do número (por segmentos: 'RD-AR' casa com 'ETO-RD-AR', 'OS' não casa com 'ETO-SE-AR')?"""
    if SS:
        return SS.bate_equipe(txt, numero)
    eq = _equipe(txt)
    return not eq or re.sub(r'[^0-9A-Z]', '', re.sub(r'\d{1,7}\s*/\s*\d{4}.*$', '', numero.upper())).endswith(eq)

IND = G.arquivo_indice()

# palavras que dizem o tipo (em qualquer lugar do texto): "poste 91557", "trafo 5701…", "uc 278848", "religador 12…"
TIPOS = [
    (('uc', 'unidade', 'consumidora', 'cliente', 'cdc', 'conta'), ('UC',)),
    (('poste', 'postes'), ('Poste',)),
    (('trafo', 'transformador', 'tr', 'et'), ('Transformador',)),
    (('religador', 'religadores', 'rl', 'rd'), ('Religador', 'Religador (NA)')),
    (('regulador', 'rt', 'rg'), ('Regulador de tensão',)),
    (('capacitor', 'banco', 'bc'), ('Banco de capacitor',)),
    (('fusivel', 'fusiveis', 'fu'), ('Chave fusível', 'Chave fusível (NA)', 'Chave fusível religadora', 'Chave fusível religadora (NA)')),
    (('chave', 'chaves', 'cf', 'faca', 'seccionadora'), ('Chave faca', 'Chave faca (NA)', 'Chave fusível', 'Chave fusível (NA)',
                                                         'Chave fusível religadora', 'Chave fusível religadora (NA)', 'Chave tripolar',
                                                         'Chave tripolar (NA)', 'Chave interruptora sob carga',
                                                         'Chave interruptora sob carga (NA)')),
    (('ip', 'iluminacao', 'luminaria', 'lampada'), ('Iluminação pública',)),
    (('torre', 'torres'), ('Torre',)),
    (('se', 'subestacao', 'subestacoes'), ('Subestação',)),
    (('pe', 'ponto', 'entrega'), ('Ponto de entrega',)),
    (('pararaio', 'pararaios', 'pr'), ('Para-raios',)),
]
HIST = {'Event Type', 'Timestamp', 'User', 'Event Description', 'Job Design Name'}
OCULTOS = {'fid', 'geom'}


def _sem_acento(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn').lower()


def _db():
    if not os.path.isfile(IND):
        return None
    return sqlite3.connect('file:%s?mode=ro' % IND.replace('\\', '/'), uri=True)


def status(_):
    db = _db()
    if not db:
        return 200, {'ok': False, 'msg': 'Índice da base GIS ainda não foi gerado (gis/gera_indice_gis.py).'}
    info = dict(db.execute('select k, v from info'))
    n = db.execute('select count(*) from e').fetchone()[0]
    return 200, {'ok': True, 'gerado': info.get('gerado'), 'base': info.get('base'), 'ativos': n}


def _linha(r, como, chave):
    i, cam, fid, tipo, rot, sub, al, lat, lon = r
    return {'id': i, 'cam': cam, 'tipo': tipo, 'rot': rot, 'sub': sub, 'al': al, 'lat': lat, 'lon': lon, 'como': como, 'chave': chave}


def busca(qs):
    txt = (qs.get('q') or [''])[0].strip()
    try:
        lim = max(1, min(int(float((qs.get('n') or ['25'])[0] or 25)), 60))
    except (ValueError, OverflowError):
        lim = 25
    txt = unicodedata.normalize('NFKC', txt)[:200]      # (dígitos "largos" １２３ viram 123; texto enorme é cortado)
    db = _db()
    if not db:
        return 200, {'ok': False, 'itens': [], 'msg': 'Índice da base GIS não gerado.'}
    # palavras de tipo saem do texto e viram filtro; "UC123" (junto) também
    pal = re.findall(r'[a-z0-9]+', _sem_acento(txt))
    filtro = set()
    resto = []
    for p in pal:
        m = re.fullmatch(r'(uc|cdc)(\d{3,})', p)
        if m:
            filtro.update(('UC', 'Ponto de entrega'))
            resto.append(m.group(2))
            continue
        hit = [t for ws, t in TIPOS if p in ws]
        if hit and (len(pal) > 1 or not p.isdigit()):
            for t in hit:
                filtro.update(t)
            if 'UC' in filtro:
                filtro.add('Ponto de entrega')
        else:
            resto.append(p)
    # SS (número/ano, "SS" e a equipe opcionais): índice de SS (gis/robo_ss.py, api_ss.py); "SS …" no começo = só SS
    # "SS …" no começo decide sozinho (mesmo sem o módulo/índice de SS): nunca cai na busca de OS
    so_ss = bool(re.match(r'^\s*s\.?\s?s\b|^\s*ss(?=\d)', txt, re.I))
    ss_itens = []
    if SS:
        try:
            ss_itens, _ = SS.busca(txt, lim)
        except Exception:                              # noqa: BLE001 (índice de SS sendo refeito: segue sem)
            ss_itens = []
    # OS (número/ano, com ou sem a equipe na frente): o ativo ligado a ela (gera_os_gis.py)
    m_os = re.search(r'(\d{1,7})\s*/\s*(\d{4})(?!\d)', txt)
    if so_ss:
        r = {'ok': True, 'q': txt, 'chave': SS.chave_ss(txt, ano2=True) if SS else None, 'filtro': ['SS'], 'itens': ss_itens}
        if not ss_itens:
            r['msg'] = 'Nenhuma SS com esse número no índice de SS.' if SS and SS.db_ss() else 'Índice de SS não disponível.'
        return 200, r
    if m_os:
        kos = '%d/%s' % (int(m_os.group(1)), m_os.group(2))
        # equipe digitada antes do nº/ano ("OS"/"SS" do começo não contam), comparada por segmentos: "OS 427/2024" mostra
        # todas as OS 427/2024 (antes "OS" casava com o meio de "ETOSEAR" e ficava só uma)
        equipe = _equipe(txt)
        try:
            rows = db.execute('select os.num, os.metodo, os.dist, os.esquema, os.situacao, os.al, os.criada, e.id, e.cam, e.fid, e.tipo, e.rot, '
                              'e.sub, e.al, coalesce(e.lat, os.lat), coalesce(e.lon, os.lon), os.local from os left join e on e.id = os.e where os.k = ? limit 80', (kos,)).fetchall()
        except sqlite3.Error:
            rows = []
        if equipe:
            so = [r for r in rows if _bate_equipe(txt, r[0])]
            rows = so or rows
        itens = []
        for r in rows[:lim]:
            # (métodos novos do gera_os_gis.py — codigo, abrangencia, area — não podem derrubar a busca inteira)
            como = {'id': 'pelo ID de instalação', 'coord': 'pela coordenada (~%s m)' % (int(r[2]) if r[2] is not None else '?'),
                    'codigo': 'pelo código do equipamento', 'abrangencia': 'pelo equipamento da abrangência',
                    'area': 'local aproximado (%s)' % (r[16] or 'alimentador/município'), 'sem': 'sem localização (só o cartão)'}.get(r[1], r[1] or '')
            it = {'id': r[7], 'cam': r[8], 'tipo': 'OS', 'rot': r[0], 'sub': ' · '.join(x for x in (r[3], r[4], r[6]) if x),
                  'al': r[5] or r[13] or '', 'lat': r[14], 'lon': r[15], 'como': 'exato', 'chave': kos,
                  'os': {'num': r[0], 'ligacao': como, 'ativo': ('%s %s' % (r[10], r[11])) if r[10] else ''}}
            itens.append(it)
        if ss_itens:                                   # mesmo número/ano: as OS e depois as SS (a equipe digitada já filtrou as duas)
            eq_ss = [s for s in ss_itens if equipe and _bate_equipe(txt, s['ss']['n'])]
            os_eq = equipe and any(_bate_equipe(txt, it['rot']) for it in itens)
            if eq_ss and not os_eq:
                itens = eq_ss                          # número completo de uma SS (equipe + nº/ano) que não é de OS: só ela
            elif os_eq and not eq_ss:
                pass                                   # número completo de uma OS: as SS de outras equipes não interessam
            else:
                itens = itens[:max(lim - len(ss_itens), lim // 2)] + ss_itens
            itens = itens[:lim]
        if itens:
            return 200, {'ok': True, 'q': txt, 'chave': kos, 'filtro': sorted({'SS' if it.get('ss') else 'OS' for it in itens}), 'itens': itens}
    k = G.chave(''.join(resto))
    if not k:
        return 200, {'ok': True, 'itens': [], 'q': txt}
    tf = ''
    args_tf = []
    if filtro:
        tf = ' and e.tipo in (%s)' % ','.join('?' * len(filtro))
        args_tf = sorted(filtro)
    sel = 'select e.id, e.cam, e.fid, e.tipo, e.rot, e.sub, e.al, e.lat, e.lon, k.k from k join e on e.id = k.e where '
    vistos, itens = set(), []

    def poe(rows, como):
        for r in rows:
            if r[0] in vistos or len(itens) >= lim:
                continue
            vistos.add(r[0])
            itens.append(_linha(r[:9], como, r[9]))

    # (sem "order by": o índice já entrega em ordem de chave — "570" antes de "5700…" — e para no limite; ordenar a faixa
    #  inteira de um prefixo de 2 dígitos levava segundos). Metade das vagas fica para "termina com" (só o fim do número).
    poe(db.execute(sel + 'k.k = ?' + tf + ' limit ?', [k] + args_tf + [lim]), 'exato')
    vagas_ini = lim if len(re.sub(r'[^0-9A-Z]', '', ''.join(resto).upper())) < 4 else max(lim // 2, lim - len(itens) - lim // 2)
    if len(k) >= 2 and len(itens) < lim:
        antes = len(itens)
        poe(db.execute(sel + 'k.k > ? and k.k < ?' + tf + ' limit ?', [k, k + '['] + args_tf + [vagas_ini * 3]), 'começa')
        del itens[antes + vagas_ini:]
    kraw = re.sub(r'[^0-9A-Z]', '', ''.join(resto).upper())   # "termina com" usa os zeros digitados (0052 = termina em 0052)
    if len(kraw) >= 4 and len(itens) < lim:
        r = kraw[::-1]
        poe(db.execute(sel + 'k.r > ? and k.r < ?' + tf + ' limit ?', [r, r + '['] + args_tf + [lim * 3]), 'termina')
    # texto com letras (nome de subestação, localidade): contém no rótulo, só nas camadas pequenas
    if len(itens) < lim and re.search(r'[A-Z]{3}', k):
        like = '%' + ' '.join(resto).upper() + '%'
        for r in db.execute("select id, cam, fid, tipo, rot, sub, al, lat, lon from e where cam in ('se','rg','bc','re','to') and upper(rot || ' ' || sub) like ? limit ?", (like, lim)):
            if r[0] not in vistos and len(itens) < lim:
                vistos.add(r[0])
                itens.append(_linha(r, 'nome', ''))
    # mais de um do mesmo código (ex.: UC e o ponto de entrega dela): UC primeiro
    ordem = {'exato': 0, 'começa': 1, 'nome': 2, 'termina': 3}
    itens.sort(key=lambda x: (ordem[x['como']], x['tipo'] != 'UC', len(x['chave'] or '')))
    return 200, {'ok': True, 'q': txt, 'chave': k, 'filtro': sorted(filtro), 'itens': itens}


def _registro(arq, tab, fid):
    base = G.pasta_gpkg()
    con = sqlite3.connect('file:%s?mode=ro' % os.path.join(base, arq).replace('\\', '/'), uri=True)
    con.row_factory = sqlite3.Row
    r = con.execute('select * from "%s" where fid = ?' % tab, (fid,)).fetchone()
    con.close()
    return dict(r) if r else None


def _campos(d):
    attrs, hist = [], []
    for c, v in d.items():
        if c in OCULTOS or v is None or (isinstance(v, str) and not v.strip()):
            continue
        v = str(v).replace('\r', '')
        (hist if c in HIST else attrs).append([c, v.replace('¬ ', ' | ').replace('¬', ',') if c in HIST else v])
    return attrs, hist


def item(qs):
    try:
        i = int((qs.get('id') or ['0'])[0])
        if not 0 < i < 2 ** 62:
            raise ValueError
    except (ValueError, OverflowError):
        return 400, {'ok': False}
    db = _db()
    if not db:
        return 200, {'ok': False}
    r = db.execute('select id, cam, fid, tipo, rot, sub, al, lat, lon from e where id = ?', (i,)).fetchone()
    if not r:
        return 404, {'ok': False}
    out = _linha(r, '', '')
    out['ok'] = True
    out['grupos'] = []
    if r[1] == 'uc':
        info = dict(db.execute('select k, v from info'))
        csvp = info.get('csv')
        if csvp and os.path.isfile(csvp):
            with open(csvp, 'rb') as f:
                cab = next(csv.reader([f.readline().decode('utf-8-sig')], delimiter=';'))
                f.seek(r[2])
                v = next(csv.reader([f.readline().decode('utf-8', 'replace')], delimiter=';'))
            d = dict(zip(cab, v))
            out['grupos'].append({'t': 'Consumidor (00_eo_consumidor.csv)', 'c': [[c, d[c]] for c in G.UC_CAMPOS if d.get(c, '').strip()]})
            pe = G.chave(d.get('Id Ponto Entrega'))
            if pe:
                p = db.execute("select e.fid from k join e on e.id = k.e where k.k = ? and e.cam = 'pe' limit 1", (pe,)).fetchone()
                if p:
                    reg = _registro('rede_gsa_blocos.gpkg', 'pontos_entrega', p[0])
                    if reg:
                        a, h = _campos(reg)
                        out['grupos'].append({'t': 'Ponto de entrega (QGIS · pontos_entrega)', 'c': a})
            tr = (d.get('Cod Transformador') or '').strip()
            if tr:
                t = db.execute("select e.id, e.lat, e.lon from k join e on e.id = k.e where k.k = ? and e.cam = 'tr' limit 1", (G.chave(tr),)).fetchone()
                if t:
                    out['trafo'] = {'id': t[0], 'cod': tr, 'lat': t[1], 'lon': t[2]}
        return 200, out
    cam = G.CAM.get(r[1])
    reg = _registro(cam[1], cam[2], r[2]) if cam else None
    if reg:
        a, h = _campos(reg)
        out['grupos'].append({'t': 'Atributos (QGIS · %s)' % cam[2], 'c': a})
        if h:
            out['grupos'].append({'t': 'Histórico de edição', 'c': h, 'fechado': True})
    try:                                               # OS ligadas a este ativo (gera_os_gis.py)
        oss = db.execute('select num, metodo, dist, esquema, situacao, criada, fim, equipe from os where e = ? '
                         'order by criada desc limit 40', (i,)).fetchall()
        if oss:
            out['os'] = [{'num': o[0], 'ligacao': o[1], 'dist': o[2], 'esquema': o[3], 'situacao': o[4], 'criada': o[5], 'fim': o[6],
                          'equipe': o[7]} for o in oss]
            out['os_total'] = db.execute('select count(*) from os where e = ?', (i,)).fetchone()[0]
    except sqlite3.Error:
        pass
    if r[1] == 'tr':
        try:
            n = db.execute('select count(*) from uc where tr = ?', (r[4],)).fetchone()[0]
            out['ucs'] = n
        except sqlite3.Error:
            pass
    return 200, out


def perto(qs):
    if 'bbox' in qs:                                   # retângulo da tela: s,w,n,e (índice espacial; amostra por tipo)
        return perto_caixa(qs)
    try:
        lat, lon = float(qs['lat'][0]), float(qs['lon'][0])
        raio = min(float((qs.get('r') or ['80'])[0]), 400)
        if not all(map(math.isfinite, (lat, lon, raio))) or abs(lat) > 90 or abs(lon) > 180 or raio <= 0:
            raise ValueError
    except (KeyError, ValueError, OverflowError):
        return 400, {'ok': False}
    db = _db()
    if not db:
        return 200, {'ok': False, 'itens': []}
    dl = raio / 111320.0
    dn = dl / max(math.cos(math.radians(lat)), 0.2)
    rows = db.execute("select id, cam, fid, tipo, rot, sub, al, lat, lon from e where lat between ? and ? and lon between ? and ? and cam <> 'uc' limit 1500",
                      (lat - dl, lat + dl, lon - dn, lon + dn)).fetchall()
    return 200, {'ok': True, 'itens': [_linha(r, '', '') for r in rows]}


# ordem de importância no mapa: equipamentos primeiro; postes, IP e pontos de entrega por último (são a maioria)
_IMP = "case e.cam when 'se' then 0 when 'rg' then 1 when 'bc' then 1 when 'is' then 2 when 'tr' then 3 when 're' then 3 when 'cv' then 3 "        "when 'to' then 4 when 'pr' then 5 when 'ec' then 5 when 'po' then 6 when 'ip' then 7 else 8 end"


def perto_caixa(qs):
    try:
        s, w, n, e = (float(x) for x in qs['bbox'][0].split(','))
        lim = max(100, min(int(float((qs.get('n') or ['4000'])[0])), 6000))
        if not all(map(math.isfinite, (s, w, n, e))) or n <= s or e <= w or (n - s) * (e - w) > 0.05:
            raise ValueError
    except (KeyError, ValueError, OverflowError):
        return 400, {'ok': False}
    db = _db()
    if not db:
        return 200, {'ok': False, 'itens': []}
    tem_rt = db.execute("select 1 from sqlite_master where name = 'rt'").fetchone()
    so_equip = (qs.get('so') or [''])[0] == 'equip'
    filtro = " and e.cam not in ('po','ip','pe','pr','ec')" if so_equip else " and e.cam <> 'pe'"
    tem_eq = db.execute("select 1 from sqlite_master where name = 'rt_eq'").fetchone()
    sel = 'select e.id, e.cam, e.fid, e.tipo, e.rot, e.sub, e.al, e.lat, e.lon from %s r join e on e.id = r.id ' \
          'where r.la0 >= ? and r.la1 <= ? and r.lo0 >= ? and r.lo1 <= ?'
    if tem_eq:
        rows = db.execute(sel % 'rt_eq' + ' limit ?', (s, n, w, e, lim)).fetchall()
        if not so_equip and len(rows) < lim:
            rows += db.execute(sel % 'rt' + " and e.cam in ('po','ip','pr','ec') limit ?", (s, n, w, e, lim - len(rows))).fetchall()
    elif tem_rt:
        rows = db.execute('select e.id, e.cam, e.fid, e.tipo, e.rot, e.sub, e.al, e.lat, e.lon from rt join e on e.id = rt.id '
                          'where rt.la0 >= ? and rt.la1 <= ? and rt.lo0 >= ? and rt.lo1 <= ?' + filtro + ' order by ' + _IMP + ' limit ?',
                          (s, n, w, e, lim)).fetchall()
    else:
        rows = db.execute("select id, cam, fid, tipo, rot, sub, al, lat, lon from e where lat between ? and ? and lon between ? and ? "
                          "and cam <> 'uc' limit ?", (s, n, w, e, lim)).fetchall()
    total = None
    if tem_rt and len(rows) >= lim and not so_equip:
        total = db.execute('select count(*) from rt where la0 >= ? and la1 <= ? and lo0 >= ? and lo1 <= ?', (s, n, w, e)).fetchone()[0]
    return 200, {'ok': True, 'itens': [_linha(r, '', '') for r in rows], 'total': total or len(rows)}


ROTAS = {'busca': busca, 'item': item, 'perto': perto, 'status': status}
if SS:                                                 # /api/gis/ss?n=… (dados da SS) · ?e=… (SS do ativo) · /api/gis/ss_status
    ROTAS.update({'ss': SS.rota_ss, 'ss_status': SS.status})


def trata(caminho, qs):
    nome = caminho.rstrip('/').rsplit('/', 1)[-1]
    f = ROTAS.get(nome)
    if not f:
        return 404, {'ok': False, 'msg': 'rota desconhecida'}
    try:
        return f(qs)
    except Exception as e:                       # noqa: BLE001 (a página mostra o erro em vez de travar)
        return 500, {'ok': False, 'msg': '%s: %s' % (type(e).__name__, e)}


# grupos por poste, grupo de um ativo e histórico (OS + SS) dos ativos (gis/api_grupos.py: busca-gis.js, símbolos oficiais)
#   /api/gis/grupos?bbox=s,w,n,e[&so=equip] · /api/gis/grupo?id=… · /api/gis/historico?ids=1,2,3
try:
    import api_grupos as _GR  # noqa: E402
    ROTAS.update(_GR.ROTAS)
except Exception:                                      # noqa: BLE001 (sem o módulo: o mapa usa /perto como antes)
    _GR = None
