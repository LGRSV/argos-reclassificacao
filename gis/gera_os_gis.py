# Liga as OS da base OS_STATUS aos ativos da base GIS e grava no índice (%LOCALAPPDATA%\ARGOS\indice_gis.sqlite).
# Regra (pedido do usuário):
#   1) pelo ID de instalação: ESTRUTURA = "<empresa>-<Id>" (ex.: 190-13686969) → o ativo do GIS com esse Id (só o campo Id
#      da camada, nunca código ou UC). Se o mesmo Id existir em mais de uma camada, decide pelo tipo de serviço (DESCESQUEMA).
#   2) sem ID de instalação (ou ID que não existe mais no GIS, ex.: a topologia mudou): o ativo mais provável pelas
#      coordenadas da OS (índice de OS do ARGOS, site/dados/os) — o mais perto, do tipo compatível com o serviço, até 150 m.
#   Cada OS guarda como foi ligada (metodo: id | coord | sem) e, no coord, a distância.
# Precisa do duckdb (já instalado) para ler o parquet. Base: a pasta de gis/os_status.txt ou, sem ele, Área de Trabalho\Critica\OS_STATUS_parquet.
# Uso: py -3 gera_os_gis.py
import glob
import json
import math
import os
import re
import sqlite3
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402

AREA = os.path.dirname(os.path.dirname(G.ARGOS))         # …\Área de Trabalho


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def arquivos_os():
    cfg = os.path.join(G.AQUI, 'os_status.txt')
    cands = []
    if os.path.isfile(cfg):
        with open(cfg, encoding='utf-8-sig') as f:
            cands.append(f.read().strip().strip('"'))
    cands += [os.path.join(AREA, 'Critica', 'OS_STATUS_parquet'), os.path.join(AREA, 'Critica', 'OS_STATUS_2026.parquet')]
    for c in cands:
        if os.path.isdir(c):
            fs = sorted(glob.glob(os.path.join(c, '*.parquet')))
            if fs:
                return fs
        elif os.path.isfile(c):
            return [c]
    return []


# tipo de serviço → ordem de preferência das camadas (po poste, tr trafo, is chave/religador, pr proteção, rg regulador…)
def preferencia(esq):
    s = (esq or '').upper()
    if re.search(r'TRANSF|TRAFO|MEDIDOR|RAMAL|LIGA[CÇ]|PADR[AÃ]O|BT\b', s):
        return ['tr', 'pe', 'po', 'is', 'pr', 'rg', 'bc']
    if re.search(r'RELIGADOR|CHAVE|FUS[IÍ]VEL|SECCION|\bRD\b|\bRL\b|ELO', s):
        return ['is', 'pr', 'po', 'tr', 'rg', 'bc']
    if re.search(r'REGULADOR', s):
        return ['rg', 'is', 'po', 'tr']
    if re.search(r'CAPACITOR', s):
        return ['bc', 'po', 'is', 'tr']
    if re.search(r'PARA.?RAIO', s):
        return ['pr', 'po', 'is', 'tr']
    if re.search(r'ILUMINA', s):
        return ['ip', 'po']
    return ['po', 'is', 'tr', 'pr', 'rg', 'bc', 'ip', 'pe', 'to', 'ec', 'se']


def chave_os(s):
    m = re.search(r'(\d{1,7})\s*/\s*(\d{4})(?!\d)', str(s or ''))
    return '%d/%s' % (int(m.group(1)), m.group(2)) if m else None


def norm_os(s):
    return re.sub(r'\s+', ' ', str(s or '').strip().upper())


def main():
    try:
        import duckdb
    except ImportError:
        raise SystemExit('Sem o duckdb para ler o parquet da OS_STATUS.')
    fs = arquivos_os()
    if not fs:
        raise SystemExit('Não achei a base OS_STATUS (.parquet). Ponha o caminho em gis/os_status.txt.')
    log('OS_STATUS:', ', '.join(os.path.basename(f) for f in fs))
    ind = G.arquivo_indice()
    db = sqlite3.connect(ind, timeout=120)                # (o servidor pode estar lendo: espera a trava)
    db.executescript('PRAGMA synchronous=OFF; PRAGMA cache_size=-300000;')   # (o servidor lê ao mesmo tempo: com diário)

    # ---------- Id do GIS (só o campo Id de cada camada) → ativo do índice ----------
    if not db.execute("select 1 from sqlite_master where name='gid'").fetchone():
        t0 = time.time()
        db.executescript('CREATE TABLE gid(id TEXT, cam TEXT, e INTEGER); CREATE INDEX IF NOT EXISTS e_cf ON e(cam, fid);')
        base = G.pasta_gpkg()
        for cid, arq, tab, *_ in G.CAMADAS:
            con = sqlite3.connect('file:%s?mode=ro' % os.path.join(base, arq).replace('\\', '/'), uri=True)
            fid2id = {fid: G.chave(i) for fid, i in con.execute('select fid, Id from "%s"' % tab)}
            con.close()
            lote = [(fid2id[fid], cid, e) for e, fid in db.execute('select id, fid from e where cam = ?', (cid,)) if fid2id.get(fid)]
            db.executemany('insert into gid values (?,?,?)', lote)
        db.execute('CREATE INDEX gid_id ON gid(id)')
        db.commit()
        log('Ids do GIS indexados (%.0f s)' % (time.time() - t0))

    # ---------- coordenadas das OS no ARGOS (fallback) ----------
    coord = {}
    pos = os.path.join(G.ARGOS, 'site', 'dados', 'os')
    for fn in os.listdir(pos):
        if fn.endswith('.json'):
            with open(os.path.join(pos, fn), encoding='utf-8') as f:
                for _, hs in json.load(f).items():
                    for h in hs:
                        if len(h) >= 6 and h[4] is not None and h[5] is not None:
                            coord[norm_os(h[0])] = (h[4], h[5])
    log('OS com coordenada no ARGOS:', len(coord))

    # ---------- OS_STATUS ----------
    con = duckdb.connect()
    lista = ', '.join("'%s'" % f.replace('\\', '/').replace("'", "''") for f in fs)
    q = ('select NUMERO_OS, max(ESTRUTURA), max(ELEMENTO), max(DESCESQUEMA), max(SITUACAO), max(ALIMENTADOR), '
         'max(cast(DATA_CRIACAO as varchar)), max(cast(FIM_EXEC as varchar)), max(CODEQUIPE), max(DESCRICAO_OS), '
         'max(ABRANGENCIA), max(MONT_ABRANGENCIA), max(LOCALIDADE) '
         'from read_parquet([%s], union_by_name=true) group by NUMERO_OS' % lista)
    linhas = con.execute(q).fetchall()
    log('OS na base:', len(linhas))

    # (montada à parte e trocada no fim: quem lê o índice ao mesmo tempo nunca vê a tabela pela metade)
    db.executescript('DROP TABLE IF EXISTS os_novo; CREATE TABLE os_novo(num TEXT, k TEXT, e INTEGER, metodo TEXT, dist REAL, '
                     'estrutura TEXT, elemento TEXT, esquema TEXT, situacao TEXT, al TEXT, criada TEXT, fim TEXT, equipe TEXT, descr TEXT, '
                     'lat REAL, lon REAL, local TEXT);')
    cont = {'id': 0, 'codigo': 0, 'abrangencia': 0, 'coord': 0, 'area': 0, 'sem': 0}

    # áreas para as OS sem ativo: centro dos trafos do alimentador no município, do município e do alimentador (GIS)
    import unicodedata
    nm = lambda t: ''.join(c for c in unicodedata.normalize('NFD', str(t or '').upper()) if unicodedata.category(c) != 'Mn').strip()
    acc = {}
    gp = sqlite3.connect("file:%s?mode=ro" % os.path.join(G.pasta_gpkg(), "rede_gsa_eto.gpkg").replace(os.sep, "/"), uri=True)
    srs = G.srs_da_camada(gp, 'transformadores')
    for al_, loc_, blob in gp.execute('select Alimentador, Localidade, geom from transformadores'):
        ll = G.ponto_ll(srs, blob)
        if not ll:
            continue
        for chave_ in (('al+loc', al_, nm(loc_)), ('loc', nm(loc_)), ('al', al_)):
            if all(chave_[1:]):
                a = acc.setdefault(chave_, [0.0, 0.0, 0])
                a[0] += ll[0]; a[1] += ll[1]; a[2] += 1
    gp.close()
    area = {k_: (v[0] / v[2], v[1] / v[2]) for k_, v in acc.items()}
    log('áreas (alimentador × município) para OS sem ativo:', len(area))

    def por_codigo(cod, pref):
        kk = G.chave(cod)
        if not kk or len(kk) < 5:
            return None
        hits = db.execute("select e.cam, e.id from k join e on e.id = k.e where k.k = ? and e.cam not in ('uc','pe')", (kk,)).fetchall()
        if not hits:
            return None
        hits.sort(key=lambda h: pref.index(h[0]) if h[0] in pref else 99)
        return hits[0][1]
    sem_id_valido = 0
    lote = []

    def perto(lat, lon, pref):
        dl = 150 / 111320.0
        dn = dl / max(math.cos(math.radians(lat)), 0.2)
        melhor = None
        for i, cam, la, lo in db.execute('select e.id, e.cam, e.lat, e.lon from rt join e on e.id = rt.id '
                                         'where rt.la0 >= ? and rt.la1 <= ? and rt.lo0 >= ? and rt.lo1 <= ?',
                                         (lat - dl, lat + dl, lon - dn, lon + dn)):
            d = math.hypot((la - lat) * 111320, (lo - lon) * 111320 * math.cos(math.radians(lat)))
            rank = pref.index(cam) if cam in pref else len(pref)
            # tipo compatível pesa mais que a distância: 25 m de "multa" por posição na preferência
            nota = d + 25 * rank
            if melhor is None or nota < melhor[0]:
                melhor = (nota, i, d)
        return melhor

    for num, est, elem, esq, sit, al, cri, fim, eq, descr, abr, mont, loc in linhas:
        pref = preferencia(esq)
        e = None
        metodo, dist = 'sem', None
        lat = lon = None
        local = ''
        m = re.match(r'^\s*\d+\s*-\s*(\d+)\s*$', str(est or ''))
        if m:
            hits = db.execute('select cam, e from gid where id = ?', (G.chave(m.group(1)),)).fetchall()
            if hits:
                hits.sort(key=lambda h: pref.index(h[0]) if h[0] in pref else 99)
                e, metodo = hits[0][1], 'id'
            else:
                sem_id_valido += 1
        if e is None:                                   # 2) código do equipamento (ELEMENTO = Name no GIS)
            e = por_codigo(elem, pref)
            if e is not None:
                metodo = 'codigo'
        if e is None:                                   # 3) equipamento da abrangência (proteção da zona)
            e = por_codigo(abr, pref) or por_codigo(mont, pref)
            if e is not None:
                metodo = 'abrangencia'
        if e is None:                                   # 4) coordenada da OS → ativo mais provável
            c = coord.get(norm_os(num))
            if c:
                r = perto(c[0], c[1], pref)
                if r:
                    e, metodo, dist = r[1], 'coord', round(r[2], 1)
        if e is None:                                   # 5) área aproximada: alimentador no município, município, alimentador
            ln = nm(loc)
            for chave_, txt_ in ((('al+loc', al, ln), '%s em %s' % (al, (loc or '').title())), (('loc', ln), (loc or '').title()),
                                 (('al', al), 'alimentador %s' % al)):
                if all(chave_[1:]) and chave_ in area:
                    lat, lon = area[chave_]
                    metodo, local = 'area', txt_
                    break
        if e is not None:
            r_ = db.execute('select lat, lon from e where id = ?', (e,)).fetchone()
            lat, lon = r_ if r_ else (None, None)
        cont[metodo] += 1
        lote.append((norm_os(num), chave_os(num), e, metodo, dist, est, elem, esq, sit, al, (cri or '')[:10], (fim or '')[:10], eq,
                     (descr or '')[:240], lat, lon, local or (loc or '').title()))
        if len(lote) >= 50000:
            db.executemany('insert into os_novo values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', lote)
            lote = []
    db.executemany('insert into os_novo values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', lote)
    db.executescript('CREATE INDEX os_novo_k ON os_novo(k); CREATE INDEX os_novo_e ON os_novo(e);')
    db.executescript('BEGIN; DROP TABLE IF EXISTS os; ALTER TABLE os_novo RENAME TO os; COMMIT;')
    db.execute("insert or replace into info values ('os', ?)", (json.dumps({'arquivos': fs, 'gerado': time.strftime('%Y-%m-%d %H:%M'), **cont}),))
    db.commit()
    tot = sum(cont.values())
    log('Ligadas pelo ID de instalação: %d (%.1f%%)' % (cont['id'], 100 * cont['id'] / tot))
    for m_, t_ in (('codigo', 'pelo código do equipamento (ELEMENTO)'), ('abrangencia', 'pelo equipamento da abrangência'),
                   ('coord', 'pela coordenada (ativo mais provável)'), ('area', 'por área aproximada (alimentador/município)'),
                   ('sem', 'sem localização (só na busca)')):
        log('%s: %d (%.1f%%)' % (t_[0].upper() + t_[1:], cont[m_], 100 * cont[m_] / tot))
    log('ID de instalação que não existe mais no GIS: %d' % sem_id_valido)


if __name__ == '__main__':
    main()
