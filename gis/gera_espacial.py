# Complementos do índice da base GIS (rodado no fim de gera_indice_gis.py, ou sozinho):
#  - índice espacial R*Tree (rt) dos ativos: os pontos em volta do mapa e o "ativo mais provável" das OS sem ID de instalação
#    saem dele em milissegundos (antes, só um índice em latitude varria uma faixa do estado inteiro);
#  - limpeza de chaves falsas: tombamento/Id_Ativo de 1–2 caracteres ("1", "13") e números repetidos ("4444", "0000")
#    viravam "exato" de milhares de trafos.
# Uso: py -3 gera_espacial.py
import os
import re
import sqlite3
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402


EQ = "('po','ip','pe','pr','ec','uc')"


def completa(db, log=print):
    t0 = time.time()
    db.execute('DROP TABLE IF EXISTS rt')
    db.execute('CREATE VIRTUAL TABLE rt USING rtree(id, la0, la1, lo0, lo1)')
    db.execute("INSERT INTO rt SELECT id, lat, lat, lon, lon FROM e WHERE cam <> 'uc' AND lat IS NOT NULL")
    db.execute('DROP TABLE IF EXISTS rt_eq')                 # só os equipamentos (o mapa no zoom 14, sem ordenar nada)
    db.execute('CREATE VIRTUAL TABLE rt_eq USING rtree(id, la0, la1, lo0, lo1)')
    db.execute("INSERT INTO rt_eq SELECT id, lat, lat, lon, lon FROM e WHERE cam NOT IN %s AND lat IS NOT NULL" % EQ)
    db.commit()
    log('índice espacial: %d ativos (%.0f s)' % (db.execute('select count(*) from rt').fetchone()[0], time.time() - t0))
    t0 = time.time()
    # chaves curtas ou repetidas que não são o Id nem o código do próprio ativo (tombamento, Id_Ativo de placeholder)
    ruins = [k for (k,) in db.execute("select k from k where length(k) <= 2 group by k")]
    ruins += [k for (k,) in db.execute("select k from k where length(k) between 3 and 12 group by k having count(*) > 40")
              if re.fullmatch(r'(\d)\1+', k) or not re.search(r'\d', k)]
    n = 0
    for k in ruins:
        # fica a chave quando ela é o rótulo do ativo (ex.: torre "13", subestação pela sigla)
        n += db.execute('delete from k where k = ? and e not in (select id from e where upper(rot) = ? or rot = ?)', (k, k, k)).rowcount
    db.commit()
    log('chaves falsas removidas: %d (%.0f s)' % (n, time.time() - t0))


if __name__ == '__main__':
    con = sqlite3.connect(G.arquivo_indice(), timeout=120)
    completa(con)
    con.close()
