# Ativos agrupados por poste e histórico (OS + SS) para o mapa do ARGOS (busca-gis.js). Rotas via gis/api_gis.py:
#   /api/gis/grupos?bbox=s,w,n,e[&so=equip]  os grupos já resolvidos de um bloco do mapa: cada grupo é um poste (ou um ponto
#                                            sem poste) com o ativo mais importante na frente e os outros como membros
#   /api/gis/grupo?id=…                      o grupo de um ativo (cartão do ativo/grupo, com todos os tipos)
#   /api/gis/historico?ids=1,2,3             OS (índice da base GIS, tabela os) e SS (ss.sqlite) dos ativos, por data
# Regra do grupo (pedido do usuário: "se tiver algum ativo além do trafo no mesmo poste, faz com o que é mais importante"):
#   - a base GIS não tem o Id do poste nos equipamentos (ID_OBJ_BLOCO é o bloco elétrico, não o poste); o vínculo é pela
#     distância: cada ativo vai para o POSTE mais perto a até R_POSTE m (medido na base: 95% das chaves, trafos, reguladores e
#     IP ficam a até 3 m do poste; bancos de capacitor a até 3,5 m);
#   - ativos sem poste perto se juntam entre si (a até R_SOLTO m), em volta do mais importante (sem encadear);
#   - na frente fica o de menor PRIORIDADE (abaixo); empate: o de menor id.
# Só leitura: os bancos são abertos em mode=ro.
import json
import math
import os
import re
import sqlite3
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gis_lib as G  # noqa: E402
try:
    import api_ss as SS  # noqa: E402
except Exception:                                      # noqa: BLE001
    SS = None

R_POSTE = 3.5
R_SOLTO = 3.0
R_EQ = 4.0                                             # (zoom 14-16: equipamento com equipamento)
M_GRAU = 111320.0
EQUIP = ('se', 'rg', 'is', 'bc', 'cv', 're', 'tr', 'to')   # (as camadas do rt_eq)

# Prioridade (0 = mais importante). Subestação > regulador > religador > banco de capacitor (e conversor/reator) >
# chave fusível religadora > demais chaves > transformador (o "auxiliar" do poste do religador/regulador fica atrás) >
# para-raios / indicador de falta > iluminação pública > ponto de entrega > estrutura civil > torre > poste.
def prioridade(cam, tipo):
    if cam == 'is':
        t = tipo or ''
        if t.startswith('Religador'):
            return 2
        if t.startswith('Chave fusível religadora'):
            return 4
        return 5
    return {'se': 0, 'rg': 1, 'bc': 3, 'cv': 3, 're': 3, 'tr': 6, 'pr': 7, 'ip': 8, 'pe': 9, 'ec': 10, 'to': 11, 'po': 12}.get(cam, 13)


# ---------- transformador particular (01_Transformador.qml: categorizado por "Tipo de Proprietário") ----------
# Ler a coluna no GeoPackage leva ~25 s (a tabela inteira, com a geometria): é feito uma vez por índice gerado, numa thread,
# e guardado em %LOCALAPPDATA%\ARGOS\simb_tr_particular.json; enquanto não fica pronto, todos saem como Energisa.
_part = {'ger': None, 'fids': frozenset(), 'lendo': False}
_trava = threading.Lock()


def _arq_part():
    return os.path.join(os.path.dirname(G.arquivo_indice()), 'simb_tr_particular.json')


def _le_part(ger):
    try:
        with open(_arq_part(), encoding='utf-8') as f:
            j = json.load(f)
        if j.get('ger') == ger:
            return frozenset(j.get('fids') or [])
    except (OSError, ValueError):
        pass
    return None


def _calcula_part(ger):
    try:
        cam = G.CAM['tr']
        con = sqlite3.connect('file:%s?mode=ro' % os.path.join(G.pasta_gpkg(), cam[1]).replace(os.sep, '/'), uri=True, timeout=30)
        sql = 'select fid from "%s" where coalesce("Tipo de Proprietário", \'\') <> \'Energisa\'' % cam[2]
        fids = sorted(r[0] for r in con.execute(sql))
        con.close()
        try:
            with open(_arq_part() + '.tmp', 'w', encoding='utf-8') as f:
                json.dump({'ger': ger, 'fids': fids}, f)
            os.replace(_arq_part() + '.tmp', _arq_part())
        except OSError:
            pass
        _part.update(ger=ger, fids=frozenset(fids))
    except Exception:                                  # noqa: BLE001 (sem o gpkg: todos como Energisa)
        pass
    finally:
        _part['lendo'] = False


def _particulares(db):
    """fids (camada transformadores) com proprietário diferente de Energisa."""
    try:
        ger = (db.execute("select v from info where k = 'gerado'").fetchone() or [''])[0]
    except sqlite3.Error:
        ger = ''
    if _part['ger'] == ger:
        return _part['fids']
    with _trava:
        if _part['ger'] != ger:
            f = _le_part(ger)
            if f is not None:
                _part.update(ger=ger, fids=f)
            elif not _part['lendo']:
                _part['lendo'] = True
                threading.Thread(target=_calcula_part, args=(ger,), daemon=True).start()
    return _part['fids']


def _db():
    ind = G.arquivo_indice()
    if not os.path.isfile(ind):
        return None
    return sqlite3.connect('file:%s?mode=ro' % ind.replace('\\', '/'), uri=True, timeout=15)


def _caixa(qs):
    s, w, n, e = (float(x) for x in qs['bbox'][0].split(','))
    if not all(map(math.isfinite, (s, w, n, e))) or n <= s or e <= w or (n - s) * (e - w) > 0.05:
        raise ValueError
    return s, w, n, e


_SEL = 'select e.id, e.cam, e.fid, e.tipo, e.rot, e.sub, e.al, e.lat, e.lon from %s r join e on e.id = r.id ' \
       "where e.cam <> 'pe' and r.la0 >= ? and r.la1 <= ? and r.lo0 >= ? and r.lo1 <= ?"   # (pontos de entrega fora do mapa: pedido do usuário)


def _agrupa(itens, cl, r_solto=R_SOLTO):
    """itens: linhas (id, cam, fid, tipo, rot, sub, al, lat, lon) sem repetição → lista de (âncora, [membros]).
    âncora: o poste (linha) ou None (grupo solto: o 1º membro é o centro)."""
    postes = [r for r in itens if r[1] == 'po']
    outros = [r for r in itens if r[1] != 'po']
    cel = R_POSTE / M_GRAU
    grade = {}
    for p in postes:
        grade.setdefault((int(p[7] // cel), int(p[8] * cl // cel)), []).append(p)
    grupos = {p[0]: (p, [p]) for p in postes}
    soltos = []
    for r in outros:
        gx, gy = int(r[7] // cel), int(r[8] * cl // cel)
        melhor, dm = None, R_POSTE
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for p in grade.get((gx + dx, gy + dy), ()):
                    d = math.hypot((p[7] - r[7]) * M_GRAU, (p[8] - r[8]) * M_GRAU * cl)
                    if d <= dm:
                        melhor, dm = p, d
        if melhor is not None:
            grupos[melhor[0]][1].append(r)
        else:
            soltos.append(r)
    out = list(grupos.values())
    if soltos:
        soltos.sort(key=lambda r: (prioridade(r[1], r[3]), r[0]))
        cel2 = r_solto / M_GRAU
        g2 = {}
        for i, r in enumerate(soltos):
            g2.setdefault((int(r[7] // cel2), int(r[8] * cl // cel2)), []).append(i)
        usado = [False] * len(soltos)
        for i, r in enumerate(soltos):
            if usado[i]:
                continue
            usado[i] = True
            mem = [r]
            gx, gy = int(r[7] // cel2), int(r[8] * cl // cel2)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for j in g2.get((gx + dx, gy + dy), ()):
                        if not usado[j]:
                            q = soltos[j]
                            if math.hypot((q[7] - r[7]) * M_GRAU, (q[8] - r[8]) * M_GRAU * cl) <= r_solto:
                                usado[j] = True
                                mem.append(q)
            out.append((None, mem))
    return out


def _simb(r, part):
    """chave do símbolo (busca-gis.js desenha pela chave): camada + subtipo + estado/proprietário."""
    cam, tipo = r[1], r[3] or ''
    if cam == 'is':
        sub = {'Religador': 'RL', 'Chave fusível religadora': 'FR', 'Chave fusível': 'FU', 'Chave faca': 'CF', 'Chave tripolar': 'CT',
               'Chave interruptora sob carga': 'IS'}.get(tipo.replace(' (NA)', ''), 'EQ')
        return 'is:%s:%s' % (sub, 'A' if tipo.endswith('(NA)') else 'F')
    if cam == 'tr':
        return 'tr:P' if r[2] in part else 'tr:E'
    if cam == 'pr':
        return 'pr:IF' if tipo.startswith('Indicador') else 'pr:PR'
    return cam


def _membro(r, part):
    return [r[0], r[1], r[3], r[4], _simb(r, part)]


def _saida(ancora, mem, part):
    mem = sorted(mem, key=lambda r: (prioridade(r[1], r[3]), r[0]))
    p = mem[0]
    return {'i': p[0], 'c': p[1], 't': p[3], 'r': p[4], 'a': p[6] or '', 'la': round(p[7], 7), 'lo': round(p[8], 7), 's': _simb(p, part),
            'p': ancora[0] if ancora else None, 'm': [_membro(r, part) for r in mem[1:]]}


def grupos(qs):
    try:
        s, w, n, e = _caixa(qs)
    except (KeyError, ValueError, OverflowError):
        return 400, {'ok': False}
    db = _db()
    if not db:
        return 200, {'ok': False, 'g': []}
    so_equip = (qs.get('so') or [''])[0] == 'equip'
    cl = math.cos(math.radians((s + n) / 2))
    mg = (R_POSTE + 4.5) / M_GRAU
    mgl = mg / max(cl, 0.2)
    S, W, N, E = s - mg, w - mgl, n + mg, e + mgl
    part = _particulares(db)
    vistos = {}
    tem_eq = db.execute("select 1 from sqlite_master where name = 'rt_eq'").fetchone()
    if so_equip:
        # zoom 14 a 16: só os equipamentos (rt_eq), juntos entre si a até R_EQ m em volta do mais importante (o poste, o
        # para-raios e a IP entram no grupo do zoom 17 e no cartão; ler os postes aqui custava 0,5 s por bloco)
        if tem_eq:
            eq = db.execute(_SEL % 'rt_eq', (S, N, W, E)).fetchall()
        else:
            eq = db.execute(_SEL % 'rt' + ' and e.cam in (%s)' % ','.join("'%s'" % c for c in EQUIP), (S, N, W, E)).fetchall()
        for r in eq:
            vistos[r[0]] = r
    else:
        for r in db.execute(_SEL % 'rt' + ' limit 30000', (S, N, W, E)):
            vistos[r[0]] = r
    db.close()
    itens = [r for r in vistos.values() if r[7] is not None and r[8] is not None]
    out = []
    for anc, mem in _agrupa(itens, cl, R_EQ if so_equip else R_SOLTO):
        if so_equip and not any(r[1] in EQUIP for r in mem):
            continue
        ref = anc or min(mem, key=lambda r: (prioridade(r[1], r[3]), r[0]))
        if not (s <= ref[7] < n and w <= ref[8] < e):  # (o grupo é do bloco onde fica o poste/centro: sem repetir entre blocos)
            continue
        out.append(_saida(anc, mem, part))
    return 200, {'ok': True, 'g': out, 'n': len(out)}


def grupo(qs):
    """O grupo de um ativo (todos os tipos): para o cartão."""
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
        db.close()
        return 404, {'ok': False}
    part = _particulares(db)
    if r[1] == 'uc' or r[7] is None:                  # UC (consumidor) não fica em poste: o grupo é ela mesma
        db.close()
        return 200, {'ok': True, 'grupo': _saida(None, [r], part), 'membros': [_det(r, part)]}
    cl = math.cos(math.radians(r[7]))
    dv = (2 * R_POSTE + 1) / M_GRAU
    dh = dv / max(cl, 0.2)
    viz = {q[0]: q for q in db.execute(_SEL % 'rt', (r[7] - dv, r[7] + dv, r[8] - dh, r[8] + dh))}
    viz[r[0]] = r
    db.close()
    achou = None
    for anc, mem in _agrupa(list(viz.values()), cl):
        if any(q[0] == i for q in mem):
            achou = (anc, mem)
            break
    anc, mem = achou or (None, [r])
    g = _saida(anc, mem, part)
    ordem = sorted(mem, key=lambda q: (prioridade(q[1], q[3]), q[0]))
    return 200, {'ok': True, 'grupo': g, 'membros': [_det(q, part) for q in ordem]}


def _det(r, part):
    return {'id': r[0], 'cam': r[1], 'tipo': r[3], 'rot': r[4], 'sub': r[5], 'al': r[6], 'lat': r[7], 'lon': r[8], 's': _simb(r, part),
            'pri': prioridade(r[1], r[3])}


# ---------- histórico: OS (índice da base GIS) e SS (ss.sqlite) ----------
OS_ABERTAS = ('CRIADA', 'DESPACHADA', 'PROGRAMADA', 'A REPROGRAMAR', 'REPROGRAMADA')
OS_COMO = {'id': 'Id do GIS', 'codigo': 'código do equipamento', 'abrangencia': 'equipamento da abrangência',
           'area': 'equip. de referência (local aproximado)', 'coord': 'coordenada', 'sem': ''}
SS_COMO = {'id': 'Id do GIS', 'cod': 'código do equipamento', 'coord': 'coordenada (local aproximado)',
           'area': 'equip. de referência (local aproximado)'}


def _mascara(v):
    """texto livre da OS: conserta o UTF-8 lido como Latin-1 na origem ("CARACTERÃ­STICAS") e mascara dados pessoais."""
    if v and ('Ã' in v or 'Â' in v):                  # (só os pares quebrados: "VEGETAÇÃO" certo no mesmo texto fica)
        v = _MOJI.sub(_conserta, v)
    return SS.mascara(v) if SS and v else v


_MOJI = re.compile('[ÃÂ][ -¿ŒœŠšŸŽžƒˆ˜–—‘-„†-•…‰‹›€™]')


def _conserta(m):
    try:
        return m.group(0).encode('cp1252').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return m.group(0)


def historico(qs):
    try:
        ids = [int(x) for x in re.findall(r'\d+', (qs.get('ids') or [''])[0])][:40]
        if not ids or not all(0 < x < 2 ** 62 for x in ids):
            raise ValueError
    except (ValueError, OverflowError):
        return 400, {'ok': False}
    lim = 300
    marca = ','.join('?' * len(ids))
    out = {'ok': True, 'os': [], 'ss': [], 'msg': []}
    db = _db()
    ger = ''
    if db:
        try:
            ger = (db.execute("select v from info where k = 'gerado'").fetchone() or [''])[0]
            rows = db.execute('select e, num, situacao, esquema, criada, fim, equipe, descr, metodo, dist from os where e in (%s) '
                              'order by criada desc limit %d' % (marca, lim), ids).fetchall()
            tot = db.execute('select count(*), sum(situacao in (%s)) from os where e in (%s)' % (','.join('?' * len(OS_ABERTAS)), marca),
                             list(OS_ABERTAS) + ids).fetchone()
            for e, num, sit, esq, cri, fim, eqp, descr, met, dist in rows:
                out['os'].append({'e': e, 'n': num, 'sit': sit or '', 'ab': (sit or '').upper() in OS_ABERTAS, 'tipo': esq or '',
                                  'd': cri or '', 'fim': fim or '', 'eq': eqp or '', 'desc': _mascara((descr or '')[:160]),
                                  'como': OS_COMO.get(met, met or ''), 'aprox': met in ('area', 'coord')})
            out['os_total'], out['os_abertas'] = tot[0] or 0, int(tot[1] or 0)
        except sqlite3.Error as ex:
            out['msg'].append('OS: %s' % ex)
        db.close()
    else:
        out['msg'].append('Índice da base GIS não gerado.')
    sdb = SS.db_ss() if SS else None
    if sdb:
        try:
            info = dict(sdb.execute('select k, v from info'))
            if info.get('idx') and ger and info['idx'] != ger:
                out['msg'].append('Índice da base GIS mudou depois das SS: rode "Atualizar SS (reindexar).bat".')
            else:
                rows = sdb.execute('select e, num, situacao, tipo, servico, abertura, termino, limite, metodo, dist from ss where e in (%s) '
                                   'order by abertura desc limit %d' % (marca, lim), ids).fetchall()
                tot = sdb.execute("select count(*), sum(situacao like '%%PENDENTE%%') from ss where e in (%s)" % marca, ids).fetchone()
                for e, num, sit, tipo, serv, ab, ter, limite, met, dist in rows:
                    out['ss'].append({'e': e, 'n': num, 'sit': SS.situacao_txt(sit, limite, ter), 'ab': 'PENDENTE' in (sit or '').upper(),
                                      'tipo': tipo or serv or '', 'd': (ab or '')[:16], 'fim': (ter or '')[:10],
                                      'como': SS_COMO.get(met, met or '') + (' · %d m' % round(dist) if met == 'coord' and dist is not None else ''),
                                      'aprox': met in ('coord', 'area')})
                out['ss_total'], out['ss_abertas'] = tot[0] or 0, int(tot[1] or 0)
        except sqlite3.Error as ex:
            out['msg'].append('SS: %s' % ex)
        sdb.close()
    else:
        out['msg'].append('Índice de SS não gerado (gis/robo_ss.py).')
    return 200, out


ROTAS = {'grupos': grupos, 'grupo': grupo, 'historico': historico}
