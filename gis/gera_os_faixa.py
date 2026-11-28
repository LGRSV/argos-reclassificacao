# OS de limpeza de faixa para o satélite (assets/mapa-sat-to.js: marcadores na camada Faixa e a seção "OS de faixa" do
# cartão do alimentador) e o resumo de cada alimentador do cartão (km de T1/T2/T3 do GIS). Só lê; grava:
#   site/dados/redes/osfaixa.json   {gerado, regra: {criterio: n}, os: [...], g: {i: linhas}} (formato no fim)
#   site/dados/redes/painel_al.json {gerado, als: {cod: [m T1, m T2, m T3, SE, polo]}}
# Fontes: OS_STATUS (Critica/OS_STATUS_parquet, duckdb), a cobertura de cada OS calculada pelo gis/gera_faixa_gis.py
# (%LOCALAPPDATA%/ARGOS/faixa_gis_cobertura.json: vãos GIS, método, ativo início/fim), a geometria dos vãos
# (%LOCALAPPDATA%/ARGOS/vaos.sqlite, gis/gera_vaos_idx.py; o Id do vão vem do rede_gsa_blocos.gpkg), as coordenadas das
# OS do site (site/dados/os/*.json) e o resumo de cada alimentador (site/dados/alimentadores/<COD>.json: SE e polo).
#
# REGRA do que é OS de limpeza de faixa (pedido do usuário):
#   - esquema MC - LIMPEZA DE FAIXA RD/LD, não cancelada (a premissa de antes do site);
#   - a DESCRICAO_OS não é a descrição padrão de inspeção ("VEGETAÇÃO > LIMPEZA DE FAIXA > ..." / "VEGETAÇÃO > PODA ...",
#     o texto montado pela inspeção): essas são descartadas (criterio 'insp');
#   - e a descrição traz a extensão em km e o ativo início e o ativo fim (criterio 'km'), OU diz "até o final do ramal"
#     e variações (criterio 'ramal');
#   - o duplo check por quem criou (Ruan, Thaynan, Will, Gabriela/Gabriele) não é possível: a OS_STATUS não tem quem
#     criou e o nome não aparece na descrição (conferido: 0 de 4.610). Na falta, vale a premissa anterior (o esquema de
#     faixa): a OS que não é de inspeção e não tem km + início/fim nem "final do ramal" fica como criterio 'prem' (mostrada
#     com a marca "premissa"). As contagens vão no cabeçalho (regra) e na nota "i" da legenda da Faixa.
# Nada de texto livre da OS no site: a abrangência é montada aqui (km, ativo início, ativo fim, "até o final do ramal").
#
# Uso: py -3 -X utf8 gis/gera_os_faixa.py
import glob
import json
import os
import re
import sqlite3
import struct
import sys
import time
import unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import gis_lib as G  # noqa: E402

SITE = os.path.join(G.ARGOS, 'site')
LOCAL = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ARGOS')
OS_DIR = os.path.join(os.path.dirname(os.path.dirname(G.ARGOS)), 'Critica', 'OS_STATUS_parquet')
ESQUEMAS = ('MC - LIMPEZA DE FAIXA RD', 'MC - LIMPEZA DE FAIXA LD')
SIT = {'EXECUTADA': 'e', 'CRIADA': 'c', 'A REPROGRAMAR': 'p', 'REPROGRAMADA': 'p', 'DESPACHADA': 'd', 'PROGRAMADA': 'g'}
ANO_MIN = 2022                 # executadas antes disso não entram (a faixa vence em 3 a 4 anos); as abertas entram todas


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def sem_acento(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s or '') if unicodedata.category(c) != 'Mn').lower()


RE_RAMAL = re.compile(r'(final|fim)\s+d[oa]\s+(ramal|rede|linha|trecho)')
RE_KM = re.compile(r'(\d+(?:[.,]\d+)?)\s*km')
RE_INI = re.compile(r'(?:chave\s+inicial|apos\s+a\s+chave|saindo\s+d[aoe]\s+(?:chave\s+)?|ch\s*:|chave|religador|rl)\s*:?\s*(\d{6,10})')
RE_FIM = re.compile(r'ate\s+(?:a\s+|o\s+)?(?:chave|trafo|poste|religador|ponto|transformador|ch)?\s*:?\s*(\d{6,10})')


def le_descricao(desc):
    d = sem_acento(desc)
    if d.strip().startswith('vegetacao >') or ' > limpeza de faixa > ' in d:
        return {'insp': True}
    d1 = re.sub(r'obra\s*:?\s*\d+', ' ', d)        # (o número da obra não é ativo)
    km = RE_KM.search(d1)
    ini = RE_INI.search(d1)
    fim = RE_FIM.search(d1)
    return {'insp': False, 'ramal': bool(RE_RAMAL.search(d1)), 'km': float(km.group(1).replace(',', '.')) if km else None,
            'ini': ini.group(1) if ini else None, 'fim': fim.group(1) if fim else None}


def criterio(desc, km_extra=None):
    """A REGRA do que é OS de faixa (ver o cabeçalho): ('insp' | 'ramal' | 'km' | 'prem', leitura da descrição). km_extra:
    o km achado por outro caminho (a cobertura do gera_faixa_gis), quando a descrição não traz "km". Usada também pelo
    gis/gera_faixa_gis.py (a mesma regra nos dois)."""
    d = le_descricao(desc)
    if d['insp']:
        return 'insp', d
    km = d['km'] if d['km'] is not None else km_extra
    return ('ramal' if d['ramal'] else 'km' if (km and d['ini'] and d['fim']) else 'prem'), d


# polilinha do Google (1e-5 grau), cada linha independente
def enc(pts):
    out, pla, plo = [], 0, 0
    for la, lo in pts:
        a, b = round(la * 1e5), round(lo * 1e5)
        for v in (a - pla, b - plo):
            v = ~(v << 1) if v < 0 else v << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1f)) + 63)); v >>= 5
            out.append(chr(v + 63))
        pla, plo = a, b
    return ''.join(out)


def dp(pts, tol):                                  # Douglas-Peucker (graus; tol ~ 2,5 m)
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True
    pilha = [(0, len(pts) - 1)]
    while pilha:
        i, j = pilha.pop()
        (ay, ax), (by, bx) = pts[i], pts[j]
        dx, dy = bx - ax, by - ay
        n = (dx * dx + dy * dy) ** 0.5 or 1e-12
        k, dm = -1, tol
        for t in range(i + 1, j):
            py, px = pts[t]
            d = abs(dy * (px - ax) - dx * (py - ay)) / n
            if d > dm:
                k, dm = t, d
        if k > 0:
            keep[k] = True; pilha += [(i, k), (k, j)]
    return [p for p, f in zip(pts, keep) if f]


def junta(segs):
    """vãos (listas de pontos) em linhas: emenda as pontas iguais (arredondadas a ~1 m)"""
    chave = lambda p: (round(p[0], 5), round(p[1], 5))
    ponta = {}
    for k, s in enumerate(segs):
        for p in (s[0], s[-1]):
            ponta.setdefault(chave(p), []).append(k)
    usado = [False] * len(segs)
    linhas = []
    for k in range(len(segs)):
        if usado[k]:
            continue
        usado[k] = True
        ln = list(segs[k])
        for lado in (1, 0):                        # estica para a frente e para trás
            while True:
                p = ln[-1] if lado else ln[0]
                prox = next((j for j in ponta.get(chave(p), ()) if not usado[j]), None)
                if prox is None:
                    break
                usado[prox] = True
                s = segs[prox]
                if chave(s[0]) != chave(p):
                    s = s[::-1]
                if lado:
                    ln += s[1:]
                else:
                    ln = s[::-1][:-1] + ln
        linhas.append(ln)
    return linhas


def main():
    t0 = time.time()
    import duckdb
    arq = os.path.join(OS_DIR, '*.parquet').replace(os.sep, '/')
    rows = duckdb.connect().execute(
        "select NUMERO_OS, DESCRICAO_OS, ALIMENTADOR, SITUACAO, DATA_CRIACAO, INICIO_EXEC, FIM_EXEC, CODEQUIPE, "
        "EQUIPE_EXECUTORA, DESCESQUEMA, ELEMENTO from read_parquet(?) where DESCESQUEMA in (?, ?) and SITUACAO <> 'CANCELADA'",
        [arq, *ESQUEMAS]).fetchall()
    log('OS de faixa na OS_STATUS:', len(rows))
    cob = {}
    pc = os.path.join(LOCAL, 'faixa_gis_cobertura.json')
    if os.path.isfile(pc):
        with open(pc, encoding='utf-8') as f:
            for o in json.load(f).get('os', []):
                cob[re.sub(r'\s+', ' ', o['os']).strip()] = o
    log('cobertura (gera_faixa_gis):', len(cob))
    # coordenadas das OS do site (o ponto de início da OS)
    ll = {}
    for fp in glob.glob(os.path.join(SITE, 'dados', 'os', '*.json')):
        with open(fp, encoding='utf-8') as f:
            for lst in json.load(f).values():
                for x in lst:
                    if len(x) >= 6 and x[4] is not None:
                        ll[re.sub(r'\s+', ' ', x[0]).strip()] = (x[4], x[5])
    regra = {'km': 0, 'ramal': 0, 'prem': 0, 'insp': 0, 'antigas': 0}
    saida, precisa = [], set()
    for (num, desc, al, sit, cr, ini_ex, fim_ex, eq, tipo_eq, esq, elem) in rows:
        n = re.sub(r'\s+', ' ', num or '').strip()
        c = cob.get(n, {})
        crit, d = criterio(desc, c.get('km_desc'))
        if crit == 'insp':
            regra['insp'] += 1
            continue
        ini = d['ini'] or c.get('inicio') or (elem or None)
        fim = d['fim'] or c.get('fim')
        km = d['km'] if d['km'] is not None else c.get('km_desc')
        s = SIT.get(sit, 'c')
        dex = None
        if s == 'e':
            fx = fim_ex.date().isoformat() if fim_ex else None
            ix = str(ini_ex or '')[:10] or None
            dex = c.get('data') or fx or ix
            if dex and int(dex[:4]) < ANO_MIN:
                regra['antigas'] += 1
                continue
        regra[crit] += 1
        abr = ('até o final do ramal' if crit == 'ramal' else f'até {fim}' if fim else '')
        o = {'n': n, 's': s, 'cr': cr.date().isoformat() if cr else None, 'ex': dex, 'eq': eq or '', 'tp': tipo_eq or '',
             'al': al or c.get('al_os') or '', 'esq': (esq or '')[-2:], 'km': km, 'm': round(c.get('m') or 0), 'ini': ini or '',
             'fim': '' if crit == 'ramal' else (fim or ''), 'abr': abr, 'c': crit, 'met': c.get('metodo') or ''}
        p = ll.get(n)
        if p:
            o['ll'] = [round(p[0], 5), round(p[1], 5)]
        vs = c.get('vaos_gis') or []
        if vs:
            o['_v'] = vs
            precisa.update(vs)
        saida.append(o)
    log('regra:', regra, '| vãos para desenhar:', len(precisa))
    # Id do vão (GPKG) → fid → geometria (vaos.sqlite, lat/lon int32 1e-7)
    gp = G.pasta_gpkg()
    fid_de = {}
    con = sqlite3.connect('file:' + os.path.join(gp, 'rede_gsa_blocos.gpkg').replace('\\', '/') + '?mode=ro', uri=True)
    for fid, i in con.execute('select fid, Id from vaos_mt'):
        if i in precisa:
            fid_de[fid] = i
    con.close()
    geo = {}
    vc = sqlite3.connect('file:' + os.path.join(LOCAL, 'vaos.sqlite').replace('\\', '/') + '?mode=ro', uri=True)
    for fid, g in vc.execute('select fid, g from v where cam = 0'):
        i = fid_de.get(fid)
        if i is None:
            continue
        a = struct.unpack('<%di' % (len(g) // 4), g)
        np_, pos, pts = a[0], 1 + a[0], []
        for k in range(np_):
            q = a[1 + k]
            pts += [(a[pos + 2 * t + 1] / 1e7, a[pos + 2 * t] / 1e7) for t in range(q)]
            pos += 2 * q
        if len(pts) >= 2:
            geo[i] = pts
    vc.close()
    log('vãos com geometria:', len(geo), 'de', len(precisa))
    # linhas de cada OS (as mesmas linhas de duas OS iguais — OS espelho, medição parcial — entram uma vez: g por chave)
    gs, gid = [], {}
    for o in saida:
        vs = o.pop('_v', None)
        if not vs:
            continue
        segs = [geo[v] for v in vs if v in geo]
        if not segs:
            continue
        txt = ' '.join(enc(dp(ln, 2.5e-5)) for ln in junta(segs))
        k = gid.get(txt)
        if k is None:
            k = gid[txt] = len(gs); gs.append(txt)
        o['g'] = k
        if 'll' not in o:
            o['ll'] = [round(segs[0][0][0], 5), round(segs[0][0][1], 5)]
    saida.sort(key=lambda o: (o['al'], o['s'] != 'c', -(int((o['ex'] or o['cr'] or '0')[:4]))))
    out = {'gerado': time.strftime('%Y-%m-%d %H:%M'), 'fonte': 'OS_STATUS + gera_faixa_gis (cobertura)', 'regra': regra,
           'nota': 'Criadores (Ruan, Thaynan, Will, Gabriela) não constam na OS_STATUS: vale a premissa do esquema de faixa',
           'os': saida, 'g': gs}
    dest = os.path.join(SITE, 'dados', 'redes', 'osfaixa.json')
    with open(dest + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(dest + '.tmp', dest)
    log('osfaixa.json:', len(saida), 'OS,', len(gs), 'geometrias,', os.path.getsize(dest) // 1024, 'KB')
    # resumo dos alimentadores (km por classe do GIS; SE e polo do resumo do site)
    als = {}
    vc = sqlite3.connect('file:' + os.path.join(LOCAL, 'vaos.sqlite').replace('\\', '/') + '?mode=ro', uri=True)
    for al, m1, m2, m3 in vc.execute('select al, m1, m2, m3 from al'):
        als[al] = [round(m1 or 0), round(m2 or 0), round(m3 or 0), '', '']
    vc.close()
    for fp in glob.glob(os.path.join(SITE, 'dados', 'alimentadores', '*.json')):
        cod = os.path.basename(fp)[:-5]
        try:
            with open(fp, encoding='utf-8') as f:
                j = json.load(f)
        except Exception:
            continue
        a = als.setdefault(cod, [0, 0, 0, '', ''])
        a[3] = j.get('se_nome') or j.get('se') or ''
        a[4] = j.get('polo') or ''
    dest = os.path.join(SITE, 'dados', 'redes', 'painel_al.json')
    with open(dest + '.tmp', 'w', encoding='utf-8') as f:
        json.dump({'gerado': time.strftime('%Y-%m-%d %H:%M'), 'campos': ['m T1', 'm T2', 'm T3', 'SE', 'polo'], 'als': als},
                  f, ensure_ascii=False, separators=(',', ':'))
    os.replace(dest + '.tmp', dest)
    log('painel_al.json:', len(als), 'alimentadores; %.0f s' % (time.time() - t0))


if __name__ == '__main__':
    main()
