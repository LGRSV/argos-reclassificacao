# Gera o índice de busca da base GIS (postes, transformadores, chaves, religadores, reguladores, capacitores, IP, torres,
# subestações, pontos de entrega e UCs) que o servidor do ARGOS usa na busca do mapa.
# Só lê a base GIS (não altera nada nela). O índice fica em %LOCALAPPDATA%\ARGOS\indice_gis.sqlite (fora do OneDrive).
# Uso: py -3 gera_indice_gis.py      (rodar de novo sempre que a base GIS for atualizada)
import csv
import io
import os
import sqlite3
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def main():
    base = G.pasta_gpkg()
    if not base:
        raise SystemExit('Não achei a base GIS (rede_gsa_blocos.gpkg). Ponha o caminho da pasta em gis/pasta_base.txt.')
    log('Base GIS:', base)
    destino = G.arquivo_indice()
    tmp = destino + '.novo'
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    db.executescript('''
      PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA temp_store=MEMORY; PRAGMA cache_size=-400000;
      CREATE TABLE info(k TEXT PRIMARY KEY, v TEXT);
      CREATE TABLE e(id INTEGER PRIMARY KEY, cam TEXT, fid INTEGER, tipo TEXT, rot TEXT, sub TEXT, al TEXT, lat REAL, lon REAL);
      CREATE TABLE k(k TEXT, r TEXT, e INTEGER);
      CREATE TABLE uc(cdc TEXT PRIMARY KEY, off INTEGER, pe TEXT, tr TEXT, al TEXT, e INTEGER);
    ''')
    eid = 0
    pe_por_id = {}                  # Id do ponto de entrega → (e, lat, lon): a UC sem coordenada usa a do ponto

    for cid, arq, tab, tipo, chaves, rot, sub, alc in G.CAMADAS:
        t0 = time.time()
        con = sqlite3.connect('file:%s?mode=ro' % os.path.join(base, arq).replace('\\', '/'), uri=True)
        con.row_factory = sqlite3.Row
        srs = G.srs_da_camada(con, tab)
        cols = [r[1] for r in con.execute('pragma table_info("%s")' % tab)]
        quero = {'fid', 'geom', 'Style Subcode', 'Especificação', 'Localidade', 'Potência Nominal (kVA)', 'Tipo de Dispositivo',
                 'Código do Catálogo', 'Material', 'Lamp Type', 'Potência da Lâmpada', 'Tensão Nominal', 'Tipo da Torre',
                 'Tipo de Estrutura Civil', 'Sigla da Subestação', 'Nome', 'Number', 'Num CDC', 'Name', 'Id'} | set(chaves) | ({alc} if alc else set())
        sel = ', '.join('"%s"' % c for c in cols if c in quero)
        ne = nk = 0
        lote_e, lote_k = [], []
        for r in con.execute('select %s from "%s"' % (sel, tab)):
            r = dict(r)
            ll = G.ponto_ll(srs, r.pop('geom', None))
            if not ll:
                continue
            eid += 1
            tp = tipo(r) if callable(tipo) else tipo
            lote_e.append((eid, cid, r['fid'], tp, str(rot(r) or ''), sub(r), (r.get(alc) or '') if alc else '', round(ll[0], 7), round(ll[1], 7)))
            vistos = set()
            for c in chaves:
                for parte in str(r.get(c) or '').split(','):          # Id_Ativo e Tombamento podem vir "1, 2, 3"
                    kk = G.chave(parte)
                    if c == 'Nome' and kk.startswith('SE'):
                        vistos.add(kk[2:])
                    if kk and kk != '0':
                        vistos.add(kk)
            for kk in vistos:
                lote_k.append((kk, kk[::-1], eid))
            if cid == 'pe':
                pe_por_id[G.chave(r.get('Id'))] = (eid, ll[0], ll[1])
            ne += 1
            nk += len(vistos)
            if len(lote_e) >= 50000:
                db.executemany('insert into e values (?,?,?,?,?,?,?,?,?)', lote_e)
                db.executemany('insert into k values (?,?,?)', lote_k)
                lote_e, lote_k = [], []
        db.executemany('insert into e values (?,?,?,?,?,?,?,?,?)', lote_e)
        db.executemany('insert into k values (?,?,?)', lote_k)
        db.commit()
        con.close()
        log('%-32s %9d ativos  %9d chaves  (%.0f s)' % (tab, ne, nk, time.time() - t0))

    # ---------- UCs: 00_eo_consumidor.csv (posição da linha no arquivo, para o cartão ler os campos dela) ----------
    pcsv = G.pasta_csv()
    if pcsv:
        t0 = time.time()
        arq = os.path.join(pcsv, '00_eo_consumidor.csv')
        nuc = 0
        lote_e, lote_k, lote_u = [], [], []
        with open(arq, 'rb') as f:
            cab = next(csv.reader([f.readline().decode('utf-8-sig')], delimiter=';'))
            ix = {c: i for i, c in enumerate(cab)}
            i_cdc, i_pe, i_tr, i_al = ix['Num Cdc'], ix['Id Ponto Entrega'], ix['Cod Transformador'], ix['Cod Alimentador']
            i_la, i_lo, i_mun, i_cl = ix['Latitude'], ix['Longitude'], ix['Nom Municipio'], ix['Dsc Classe']
            i_tr2, i_al2 = ix.get('Cod Transformador Corrigido'), ix.get('Cod Alimentador Corrigido')
            while True:
                off = f.tell()
                ln = f.readline()
                if not ln:
                    break
                try:
                    v = next(csv.reader([ln.decode('utf-8', 'replace')], delimiter=';'))
                except StopIteration:
                    continue
                if len(v) <= i_lo:
                    continue
                cdc = G.chave(v[i_cdc])
                if not cdc or cdc == '0':
                    continue
                pe = G.chave(v[i_pe])
                tr = v[i_tr] or (v[i_tr2] if i_tr2 is not None else '')
                al = v[i_al] or (v[i_al2] if i_al2 is not None else '')
                try:
                    lat, lon = float(v[i_la].replace(',', '.')), float(v[i_lo].replace(',', '.'))
                    if not (-35 < lat < 6 and -75 < lon < -30):
                        raise ValueError
                except ValueError:
                    p = pe_por_id.get(pe)
                    if not p:
                        continue
                    lat, lon = p[1], p[2]
                eid += 1
                lote_e.append((eid, 'uc', off, 'UC', cdc, ' · '.join(x for x in (tr and 'Trafo ' + tr, v[i_mun].title(), v[i_cl].title()) if x),
                               al, round(lat, 7), round(lon, 7)))
                lote_k.append((cdc, cdc[::-1], eid))
                lote_u.append((cdc, off, pe, tr, al, eid))
                nuc += 1
                if len(lote_e) >= 50000:
                    db.executemany('insert into e values (?,?,?,?,?,?,?,?,?)', lote_e)
                    db.executemany('insert into k values (?,?,?)', lote_k)
                    db.executemany('insert or ignore into uc values (?,?,?,?,?,?)', lote_u)
                    lote_e, lote_k, lote_u = [], [], []
        db.executemany('insert into e values (?,?,?,?,?,?,?,?,?)', lote_e)
        db.executemany('insert into k values (?,?,?)', lote_k)
        db.executemany('insert or ignore into uc values (?,?,?,?,?,?)', lote_u)
        db.commit()
        log('%-32s %9d UCs  (%.0f s)' % ('00_eo_consumidor.csv', nuc, time.time() - t0))
        db.execute("insert into info values ('csv', ?)", (arq,))
    else:
        log('Sem 00_eo_consumidor.csv: a UC é achada só pelo ponto de entrega (Num CDC).')

    log('Criando os índices…')
    db.executescript('''
      CREATE INDEX k_k ON k(k); CREATE INDEX k_r ON k(r); CREATE INDEX e_lat ON e(lat); CREATE INDEX uc_tr ON uc(tr);
    ''')
    db.execute("insert into info values ('base', ?)", (base,))
    db.execute("insert into info values ('gerado', ?)", (time.strftime('%Y-%m-%d %H:%M'),))
    db.commit()
    import gera_espacial
    gera_espacial.completa(db, lambda *a: log(*a))
    db.execute('ANALYZE')
    db.close()
    if os.path.exists(destino):
        os.remove(destino)
    os.replace(tmp, destino)
    log('Pronto: %s (%.0f MB)' % (destino, os.path.getsize(destino) / 1e6))


if __name__ == '__main__':
    main()
