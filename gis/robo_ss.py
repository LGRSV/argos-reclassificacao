# Robô das SS (solicitações de serviço): junta as bases de SS deste computador, liga cada SS ao ativo da base GIS e grava o
# índice próprio %LOCALAPPDATA%\ARGOS\ss.sqlite (o índice da base GIS, indice_gis.sqlite, só é lido).
# Bases (achadas pelo robo_bases.py, lista em gis/bases_atuais.json):
#   - BASE SS_OS (.txt separado por @, ou .csv/.xlsx/.zip com as mesmas colunas): NUMERO_SS, NUMERO_OS, ESQUEMA, ALIMENTADOR,
#     NUM_TRAFO, COORD_X/COORD_Y (UTM 22S), COD_GIS ("190-<Id do GIS>"), CRITICIDADE_SS, SITUACAO_SS, DATA_ABERTURA/LIMITE/
#     TERMINO_SS, DESCICAO_DO_ATIVO, TIPOSS, DESCRIPTION_SS e o formulário de campo (trafo, aterramento…)
#   - relatório de SS do SGM ("3 - SS.xlsx"): NUMERO_SS, DEPARTCODE, LOCATIONID (alimentador), ABRANGENCIA (código do
#     equipamento), OBJSPECDESC… (sem coordenada nem Id do GIS)
# Cada SS fica com a versão do arquivo de dados mais novos (campos vazios completados pelos mais antigos).
# Campos de pessoas (solicitante, nomes, endereços, telefones, UC SIGFI) não entram no índice; no texto livre (descrições,
# defeito, formulário) os telefones, CPF/CNPJ, e-mails e nomes ("falar com …", "Sr. …") são mascarados (api_ss.mascara).
# Ligação ao ativo: ver gis/api_ss.py (Id do GIS → código do equipamento → coordenada → equipamento de referência).
# Uso: py -3 -X utf8 robo_ss.py [--procura] (refaz a procura das bases antes)  [--nuvem-mb 25] (baixa da nuvem as de até 25 MB)
import io
import json
import os
import re
import sqlite3
import sys
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import api_ss as A  # noqa: E402
import gis_lib as G  # noqa: E402
import robo_bases as RB  # noqa: E402


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def norm(c):
    return re.sub(r'[^A-Z0-9]', '', RB.sem_acento(c).upper())


# nome normalizado da coluna → campo do índice (a primeira que existir)
MAPA = {
    'num': ['NUMEROSS'], 'os': ['NUMEROOS'], 'situacao': ['SITUACAOSS'], 'criticidade': ['CRITICIDADESS'],
    'tipo': ['TIPOSS'], 'servico': ['ESQUEMA'], 'abertura': ['DATAABERTURASS'], 'limite': ['DATALIMITESS'],
    'termino': ['DATATERMINOSS'], 'ocorrencia': ['DATAOCORRENCIASS'], 'al': ['ALIMENTADOR', 'LOCATIONID'],
    'cod': ['NUMTRAFO', 'ABRANGENCIA'], 'x': ['COORDX'], 'y': ['COORDY'], 'gid': ['CODGIS'],
    'ativo_desc': ['DESCICAODOATIVO', 'DESCRICAODOATIVO'],'objspec': ['OBJSPECDESC'], 'localidade': ['LOCALIDADE'],
    'equipe_cod': ['CODEQUIPE', 'DEPARTCODE'], 'orgao': ['ORGSOLIC', 'SIGLAORGAO'], 'origem_ss': ['ORIGEMSS'],
    'defeito_ss': ['DEFEITOSS'], 'descr_ss': ['DESCRIPTIONSS'], 'descr_os': ['DESCRICAOOS'], 'rural': ['RURAURBANO'],
    'task': ['TASK'], 'obra': ['NUMOBRA'], 'origem': ['ORIGEM'], 'defeito': ['DEFEITO'],
}
# grupos do cartão: (título, [(rótulo, campo do registro)])
GRUPOS = [
    ('Solicitação de serviço', [('Número', 'num'), ('Situação', 'situacao'), ('Criticidade', 'criticidade'), ('Tipo de SS', 'tipo'),
                                ('Origem', 'origem_ss'), ('Defeito', 'defeito_ss'), ('Ocorrência', 'ocorrencia'),
                                ('Abertura', 'abertura'), ('Prazo (data limite)', 'limite'), ('Término', 'termino'),
                                ('Órgão solicitante', 'orgao'), ('Equipe', 'equipe_cod'), ('Alimentador', 'al'),
                                ('Localidade', 'localidade'), ('Rural/urbano', 'rural'), ('Ativo (descrição)', 'ativo_desc'),
                                ('Especificação', 'objspec'), ('Id do GIS (COD_GIS)', 'gid_txt'), ('Código do equipamento', 'cod'),
                                ('Coordenada UTM 22S (X, Y)', 'xy'), ('Descrição da SS', 'descr_ss')]),
    ('OS da SS', [('Número da OS', 'os'), ('Serviço (esquema)', 'servico'), ('Task', 'task'), ('Origem', 'origem'),
                  ('Defeito', 'defeito'), ('Obra', 'obra'), ('Descrição da OS', 'descr_os')]),
]
USADAS = {n for v in MAPA.values() for n in v}
DATAS = {'abertura', 'limite', 'termino', 'ocorrencia'}
LIXO = {'', 'NAN', 'NONE', 'NULL', '-', 'DESCONHECIDO', '0'}


def limpa(v):
    v = (v or '').replace('\r', ' ').replace('\n', ' ').strip()
    return '' if v.upper() in LIXO else re.sub(r'\s{2,}', ' ', v)


def norm_num(s):
    s = re.sub(r'\s+', ' ', (s or '').strip().upper())
    return s if re.search(r'\d{1,7}\s*/\s*\d{4}$', s) and re.match(r'^[A-Z0-9]', s) else None


# ---------------------------------------------------------------- leitura das bases
def linhas_de(arq):
    """Arquivo da lista do robo_bases → gerador de (cabeçalho, linhas)."""
    fmt, caminho = arq['formato'], arq['caminho']
    if fmt == 'zip':
        z = zipfile.ZipFile(caminho)
        for m in z.infolist():
            ext = os.path.splitext(m.filename)[1].lower()
            if m.is_dir() or ext not in ('.txt', '.csv', '.xlsx'):
                continue
            if ext == '.xlsx':
                yield from _linhas_xlsx(io.BytesIO(z.read(m)))
            else:
                r, cab, _, _ = RB.abre_texto(z.open(m))
                yield cab, r
        return
    if fmt in ('xlsx', 'xlsm'):
        yield from _linhas_xlsx(caminho)
        return
    r, cab, _, _ = RB.abre_texto(caminho)
    yield cab, r


def _linhas_xlsx(fonte):
    x = RB.Xlsx(fonte)
    for _, folha in x.folhas:
        it = x.linhas(folha)
        cab = None
        for lin in it:
            if any(c.strip() for c in lin):
                cab = [c.strip() for c in lin]
                break
        if cab and 'NUMEROSS' in {norm(c) for c in cab}:
            yield cab, it
            return


def le_base(arq, regs, ordem):
    t0 = time.time()
    n = novos = 0
    for cab, rows in linhas_de(arq):
        nc = [norm(c) for c in cab]
        pos = {}
        for campo, nomes in MAPA.items():
            for nm in nomes:
                if nm in nc:
                    pos[campo] = nc.index(nm)
                    break
        if not {'num', 'situacao', 'abertura'} <= set(pos):     # planilha de controle sem as colunas da base: fica de fora
            log('  (sem NUMERO_SS/SITUACAO_SS/DATA_ABERTURA_SS: ignorado) %s' % os.path.basename(arq['caminho']))
            continue
        # formulário de campo: as colunas que sobram (menos as de pessoas)
        extra = [(i, c) for i, c in enumerate(cab) if nc[i] not in USADAS and c and not A.PRIVADO.search(c)]
        for lin in rows:
            if len(lin) <= pos['num']:
                continue
            num = norm_num(lin[pos['num']])
            if not num:
                continue
            n += 1
            r = {c: limpa(lin[i]) if i < len(lin) else '' for c, i in pos.items()}
            for c in DATAS:
                if r.get(c):
                    r[c] = RB.data_iso(r[c]) or r[c]
            r['num'] = num
            fx = [(c.replace('_', ' ').strip().capitalize(), limpa(lin[i])) for i, c in extra if i < len(lin) and limpa(lin[i])]
            if fx:
                r['_form'] = fx
            ant = regs.get(num)
            if ant is None:
                novos += 1
                r['_fonte'] = ordem
                regs[num] = r
            else:                                   # arquivos vêm do mais antigo ao mais novo: o novo manda, o velho completa
                for c, v in ant.items():
                    if c not in r or r[c] in ('', None):
                        r[c] = v
                r['_fonte'] = ordem
                regs[num] = r
    log('  %-58s %7d SS (%d novas) em %.0f s' % (os.path.basename(arq['caminho'])[:58], n, novos, time.time() - t0))
    return n


# ---------------------------------------------------------------- coordenada da SS
def ll_da_ss(x, y):
    try:
        x = float(str(x).replace(',', '.'))
        y = float(str(y).replace(',', '.'))
    except (TypeError, ValueError):
        return None, None
    if 150000 < x < 1000000 and 8000000 < y < 9900000:           # UTM 22S (como o GIS)
        lat, lon = G.utm_ll(x, y)
    elif -15 < y < -4 and -52 < x < -44:                         # já em graus (lon, lat)
        lat, lon = y, x
    elif -15 < x < -4 and -52 < y < -44:
        lat, lon = x, y
    else:
        return None, None
    if not (-13.6 < lat < -4.9 and -51.2 < lon < -45.3):         # fora do Tocantins: coordenada errada
        return None, None
    return round(lat, 7), round(lon, 7)


def gid_de(s):
    m = re.match(r'^\s*\d{1,4}\s*-\s*(\d{2,})\s*$', s or '') or re.match(r'^\s*(\d{6,})\s*$', s or '')
    return G.chave(m.group(1)) if m else None


# ---------------------------------------------------------------- principal
def fontes(procura, nuvem_mb):
    info = None
    if not procura and os.path.isfile(RB.SAIDA):
        try:
            with open(RB.SAIDA, encoding='utf-8') as f:
                info = json.load(f)
            if time.time() - os.path.getmtime(RB.SAIDA) > 3 * 86400 or 'ss' not in info.get('bases', {}):
                info = None
        except (OSError, ValueError):
            info = None
    if info is None:
        log('Procurando as bases de SS neste computador (robo_bases.py)…')
        info = RB.roda(so={'ss'}, nuvem_mb=nuvem_mb, silencioso=True)
    arqs = [a for a in info['bases']['ss'].get('arquivos', []) if 'erro' not in a and not a.get('copia_de')]
    # só os arquivos que estão no computador (os só na nuvem do OneDrive não são baixados, salvo --nuvem-mb > 0)
    arqs = [a for a in arqs if os.path.exists(a['caminho']) and (not a.get('nuvem') or a['tamanho'] <= nuvem_mb * 1048576)]
    # período dos dados de cada um (do cache do robo_bases; lê só o que mudou)
    cache = RB.le_cache()
    for a in arqs:
        if a.get('ate'):
            continue
        st = os.stat(a['caminho']) if a['formato'] != 'pasta' else None
        sig = '%s|%d|%d' % (os.path.normcase(a['caminho']), a['tamanho'], int(st.st_mtime if st else 0))
        r = cache['arq'].get(sig)
        if r is None:
            try:
                r = RB.periodo(a['caminho'], 'ss', a['formato'])
            except Exception as e:                 # noqa: BLE001
                r = {'erro': str(e)}
            if not str(r.get('erro', '')).startswith(('OSError', 'Permission')):
                cache['arq'][sig] = r
        a.update({k: r.get(k) for k in ('de', 'ate', 'linhas', 'erro') if r.get(k) is not None})
    RB.grava_json(RB.CACHE, cache)
    arqs = [a for a in arqs if 'erro' not in a and a.get('ate')]
    # menor conjunto que cobre tudo: o de dados mais novos e, dos mais antigos, só os que têm SS abertas antes do período
    # já coberto (as bases BASE SS_OS são retratos acumulados: o retrato mais novo já tem tudo o que os antigos têm do período)
    arqs.sort(key=lambda a: (a['ate'], a.get('linhas') or 0), reverse=True)
    out, cobre = [], None
    for a in arqs:
        if cobre is None or (a.get('de') or '9') < cobre:
            out.append(a)
            cobre = min(cobre or '9', a.get('de') or '9')
    # do mais antigo para o mais novo: o mais novo manda
    out.sort(key=lambda a: a['ate'])
    return out


def main():
    a = sys.argv[1:]
    procura = '--procura' in a
    nuvem_mb = float(a[a.index('--nuvem-mb') + 1]) if '--nuvem-mb' in a else 0
    t0 = time.time()
    arqs = fontes(procura, nuvem_mb)
    if not arqs:
        raise SystemExit('Nenhuma base de SS encontrada neste computador (BASE SS_OS…). Rode "Procurar bases atualizadas.bat".')
    log('Bases de SS: %d arquivos' % len(arqs))
    regs, usados = {}, []
    for i, arq in enumerate(arqs):
        try:
            n = le_base(arq, regs, i)
        except Exception as e:                     # noqa: BLE001 (arquivo aberto/corrompido: segue com os outros)
            log('  ERRO em %s: %s' % (arq['caminho'], e))
            continue
        if n:
            usados.append({'caminho': arq['caminho'], 'modificado': arq['modificado'], 'ate': arq.get('ate'), 'ss': n})
    log('SS distintas: %d' % len(regs))

    idx = A.db_idx()
    if idx is None:
        raise SystemExit('Índice da base GIS não encontrado (rode "Atualizar base GIS.bat" antes).')
    ger = A.idx_gerado(idx)
    log('Ligando ao ativo da base GIS (índice de %s)…' % ger)
    dest = A.arquivo_ss()
    tmp = dest + '.novo'
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    db.executescript('PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;'
                     'CREATE TABLE info(k TEXT PRIMARY KEY, v TEXT);'
                     'CREATE TABLE ss(num TEXT PRIMARY KEY, k TEXT, equipe TEXT, e INTEGER, cam TEXT, metodo TEXT, dist REAL, gid TEXT, '
                     'cod TEXT, lat REAL, lon REAL, al TEXT, situacao TEXT, criticidade TEXT, tipo TEXT, servico TEXT, abertura TEXT, '
                     'limite TEXT, termino TEXT, os TEXT, ativo_desc TEXT, localidade TEXT, idx TEXT, fonte TEXT, dados TEXT);')
    cont = {'id': 0, 'cod': 0, 'coord': 0, 'area': 0, 'sem': 0}
    gid_sem = 0
    lote = []
    memo = {}
    de = ate = None
    t1 = time.time()
    for j, (num, r) in enumerate(regs.items()):
        lat, lon = ll_da_ss(r.get('x'), r.get('y'))
        gid = gid_de(r.get('gid'))
        cod = r.get('cod') if r.get('cod') and re.search(r'\d{3}', r.get('cod')) else None
        texto = ' '.join(r.get(c) or '' for c in ('servico', 'tipo', 'ativo_desc', 'objspec', 'origem_ss'))
        e, cam, metodo, dist = A.resolve(idx, gid, cod, lat, lon, texto, memo, al=r.get('al'))
        if gid and metodo != 'id':
            gid_sem += 1
        cont[metodo] += 1
        r['gid_txt'] = r.get('gid') or ''
        r['xy'] = ('%s, %s' % (r['x'], r['y'])) if r.get('x') and r.get('y') else ''
        # texto livre (descrição da SS/OS, defeito, formulário…) sai mascarado: telefone, CPF/CNPJ, e-mail, nome
        for c in ('ativo_desc', 'localidade'):
            r[c] = A.mascara(r.get(c) or '')
        grupos = [(t, [(rot, r.get(c, '') if rot in A.NAO_MASCARA else A.mascara(r.get(c, ''))) for rot, c in campos]) for t, campos in GRUPOS]
        for g in grupos:
            for i, (rot, v) in enumerate(g[1]):
                if rot in ('Ocorrência', 'Abertura', 'Prazo (data limite)', 'Término') and v:
                    g[1][i] = (rot, A._br(v))
        if r.get('_form'):
            grupos.append(('Formulário de campo', [(rot, A.mascara(v)) for rot, v in r['_form']]))
        ab = r.get('abertura') if r.get('abertura', '')[:2] in ('19', '20') else None
        if ab:
            de = ab if de is None or ab < de else de
            ate = ab if ate is None or ab > ate else ate
        lote.append((num, A.chave_ss(num), A.equipe_de(num), e, cam, metodo, dist, gid, cod, lat, lon, r.get('al') or '',
                     r.get('situacao') or '', r.get('criticidade') or '', r.get('tipo') or '', r.get('servico') or '', ab or '',
                     r.get('limite') or '', r.get('termino') or '', r.get('os') or '', r.get('ativo_desc') or '', r.get('localidade') or '',
                     ger, os.path.basename(arqs[r['_fonte']]['caminho']),
                     json.dumps({'grupos': grupos}, ensure_ascii=False, separators=(',', ':'))))
        if len(lote) >= 20000:
            db.executemany('insert or replace into ss values (%s)' % ','.join('?' * 25), lote)
            lote = []
            log('  %d/%d (%.0f s)' % (j + 1, len(regs), time.time() - t1))
    db.executemany('insert or replace into ss values (%s)' % ','.join('?' * 25), lote)
    idx.close()
    db.executescript('CREATE INDEX ss_k ON ss(k); CREATE INDEX ss_e ON ss(e);')
    tot = max(len(regs), 1)
    for k, v in {'gerado': time.strftime('%Y-%m-%d %H:%M'), 'idx': ger, 'de': (de or '')[:10], 'ate': (ate or '')[:10],
                 'fontes': json.dumps(usados, ensure_ascii=False), 'ligacao': json.dumps(cont)}.items():
        db.execute('insert into info values (?, ?)', (k, v))
    db.commit()
    db.close()
    for tent in range(20):                         # o servidor pode estar lendo o antigo: tenta trocar por alguns segundos
        try:
            os.replace(tmp, dest)
            break
        except PermissionError:
            time.sleep(0.5)
    else:
        raise SystemExit('Não consegui substituir %s (aberto por outro programa). O novo ficou em %s.' % (dest, tmp))
    log('Pronto: %d SS em %s (%.0f s)' % (len(regs), dest, time.time() - t0))
    log('  abertas de %s a %s' % ((de or '?')[:10], (ate or '?')[:10]))
    for k, t in (('id', 'pelo Id do GIS (COD_GIS)'), ('cod', 'pelo código do equipamento'), ('coord', 'pela coordenada (até 150 m)'),
                 ('area', 'pelo equipamento de referência'), ('sem', 'sem ativo ligado')):
        log('  %-32s %7d (%.1f%%)' % (t, cont[k], 100 * cont[k] / tot))
    if gid_sem:
        log('  COD_GIS que não existe mais na base GIS: %d (ligadas por outro caminho)' % gid_sem)


if __name__ == '__main__':
    main()
