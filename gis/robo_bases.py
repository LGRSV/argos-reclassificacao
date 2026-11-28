# Robô das bases: procura neste computador as versões mais novas das bases que o ARGOS usa e diz onde estão.
#   - OS_STATUS (OS de manutenção / limpeza de faixa / executadas): parquet, pasta de parquets, xlsx, txt, csv ou zip
#   - Crítica (NAE): Critica-CHEIO_MM-AAAA.txt, Critica__MMAAAA.txt… (uma escolhida por mês de competência)
#   - Base de inspeção (BASE INSPEÇÃO*.xlsx) e OS geradas pela inspeção
#   - SS (BASE SS_OS*.txt, SS OS*.xlsx, "3 - SS.xlsx"…), usada pelo robo_ss.py
# A escolha é pela DATA DOS DADOS de dentro do arquivo (maior DATA_CRIACAO / DTA_ABERT / DATA_ABERTURA_SS), não pela data
# do arquivo; empate: mais linhas, depois o formato que o ARGOS lê direto (parquet), depois o arquivo mais novo.
# Só lê (nunca altera nem move nada nas pastas varridas). Grava:
#   gis/bases_atuais.json  — o que achou (caminho, tamanho, data do arquivo, período dos dados, linhas) e o escolhido
#   gis/os_status.txt      — caminho da OS_STATUS mais nova, no formato que o gera_os_gis.py lê (arquivo .parquet ou pasta
#                            de .parquet). Se a mais nova só existir em xlsx/txt/csv, converte para parquet em
#                            %LOCALAPPDATA%\ARGOS\os_status\ (com o duckdb, já instalado) e aponta para lá.
# Rapidez: varre as pastas em paralelo, pula pastas que não interessam (node_modules, .git, AppData, base GIS…), guarda o
# resultado de cada arquivo lido em %LOCALAPPDATA%\ARGOS\bases_cache.json (só relê arquivo que mudou) e não abre arquivo que
# não tem como ser mais novo (modificado antes da data dos dados da base já escolhida).
# Arquivos do OneDrive que estão só na nuvem: lidos (baixados) só se forem pequenos (--nuvem-mb, padrão 25 MB); os maiores
# entram na lista com aviso, sem baixar.
# Uso: py -3 -X utf8 robo_bases.py [--so ss,critica,...] [--nuvem-mb 25] [--sem-converter] [--pasta OUTRA_PASTA ...]
import concurrent.futures as CF
import csv
import datetime as DT
import hashlib
import html
import io
import json
import os
import re
import sys
import time
import unicodedata
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
ARGOS = os.path.dirname(AQUI)
H = os.path.expanduser('~')
LOCAL = os.path.join(os.environ.get('LOCALAPPDATA') or H, 'ARGOS')
CACHE = os.path.join(LOCAL, 'bases_cache.json')
SAIDA = os.path.join(AQUI, 'bases_atuais.json')
OS_TXT = os.path.join(AQUI, 'os_status.txt')
VERSAO_CACHE = 3

csv.field_size_limit(1 << 30)

# pastas (nomes, sem acento e minúsculos) que nunca têm as bases e só deixam a varredura lenta
PULA = {'node_modules', '.git', '__pycache__', '.venv', 'venv', 'env', 'appdata', '$recycle.bin', 'base de ativos gis',
        'argos-local', 'site-packages', '.cache', '.vscode', '.idea', 'onedrivecloudtemp', 'dist', 'build', 'fotos', 'videos',
        'imagens', 'pictures', 'music', 'whatsapp images', 'camera roll'}
EXT_LE = {'.parquet', '.xlsx', '.xlsm', '.txt', '.csv', '.zip'}

# tipo de base: nome (regex no nome do arquivo, sem acento e minúsculo), colunas de data (a 1ª que existir), coluna que
# confirma o tipo, rótulo e a chave de bases.json do ARGOS para comparar
TIPOS = {
    'os_status': dict(nome='OS_STATUS (OS de manutenção, limpeza de faixa e executadas)', rx=r'os.?status',
                      datas=['DATA_CRIACAO', 'FIM_EXEC'], precisa=['NUMERO_OS'], argos=['executadas', 'limpeza']),
    'critica': dict(nome='Crítica (NAE)', rx=r'^critica[\s_-]', datas=['DTA_ABERT', 'DTA_FECH'], precisa=['DTA_ABERT'],
                    argos=['critica'], mensal=True),
    'inspecao': dict(nome='Base de inspeção', rx=r'^base inspe', datas=['DATA_CRIACAO'], precisa=['NUMERO_OS'], argos=['inspecao']),
    'os_inspecao': dict(nome='OS geradas pela inspeção', rx=r'^os geradas pela inspe', datas=['DATA_CRIACAO'], precisa=['NUMERO_OS'],
                        argos=['manutencao']),
    'ss': dict(nome='SS (solicitações de serviço: BASE SS_OS e afins)', rx=r'((?<![a-z])ss[ _.-]?os(?![a-z])|^\d+\s*-\s*ss\b|^ss\b.*\.(xlsx|txt|csv|zip)$)',
               datas=['DATA_ABERTURA_SS', 'DATA_OCORRENCIA_SS'], precisa=['NUMERO_SS'], argos=[]),
}
# nomes que casam com o padrão mas são análises/derivados, não a base
NAO_E = re.compile(r'(categorias_|analise|analises_|modelo|gestao de equipamentos|alteracoes gestao|fotos ss|^~\$)')


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def sem_acento(s):
    return ''.join(c for c in unicodedata.normalize('NFD', str(s)) if unicodedata.category(c) != 'Mn').lower()


def tipo_do_nome(nome):
    n = sem_acento(nome)
    if NAO_E.search(n):
        return None
    for t, c in TIPOS.items():
        if re.search(c['rx'], n):
            return t
    return None


# ---------------------------------------------------------------- varredura das pastas
def raizes(extra=()):
    rs = [os.path.join(H, x) for x in ('Downloads', 'Documents', 'Desktop', 'OneDrive - Energisa', 'OneDrive')] + list(extra)
    out, vistos = [], set()
    for r in rs:
        if os.path.isdir(r):
            rp = os.path.normcase(os.path.realpath(r))
            if rp not in vistos:
                vistos.add(rp)
                out.append(r)
    return out


NUVEM = 0x400000 | 0x1000          # FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS | OFFLINE: arquivo do OneDrive só na nuvem


def _lista(d):
    arqs, subs = [], []
    try:
        with os.scandir(d) as it:
            for e in it:
                try:
                    if e.is_dir(follow_symlinks=False):
                        n = sem_acento(e.name)
                        if n in PULA or n.startswith('.') or n.startswith('_backup'):
                            continue
                        t = tipo_do_nome(e.name)
                        if t:                                   # pasta de parquets (OS_STATUS_parquet): conta como uma base
                            try:
                                parts = [x for x in os.listdir(e.path) if x.lower().endswith('.parquet')]
                            except OSError:
                                parts = []
                            if parts:
                                st = e.stat()
                                tam = sum(os.path.getsize(os.path.join(e.path, x)) for x in parts)
                                mt = max(os.path.getmtime(os.path.join(e.path, x)) for x in parts)
                                arqs.append((e.path, t, tam, mt, getattr(st, 'st_file_attributes', 0), 'pasta'))
                                continue
                        subs.append(e.path)
                    elif e.is_file(follow_symlinks=False):
                        ext = os.path.splitext(e.name)[1].lower()
                        if ext not in EXT_LE:
                            continue
                        t = tipo_do_nome(e.name)
                        if t:
                            st = e.stat()
                            arqs.append((e.path, t, st.st_size, st.st_mtime, getattr(st, 'st_file_attributes', 0), ext[1:]))
                except OSError:
                    continue
    except OSError:
        pass
    return arqs, subs


def varre(rs):
    t0 = time.time()
    achados, ndir = [], 0
    with CF.ThreadPoolExecutor(max_workers=12) as ex:
        pend = {ex.submit(_lista, r) for r in rs}
        while pend:
            feitos, pend = CF.wait(pend, return_when=CF.FIRST_COMPLETED)
            for f in feitos:
                arqs, subs = f.result()
                ndir += 1
                achados += arqs
                pend |= {ex.submit(_lista, s) for s in subs}
    # partes de uma pasta de parquets não contam sozinhas
    pastas = {os.path.normcase(a[0]) for a in achados if a[5] == 'pasta'}
    achados = [a for a in achados if os.path.normcase(os.path.dirname(a[0])) not in pastas]
    log('Varredura: %d pastas em %.0f s, %d arquivos candidatos' % (ndir, time.time() - t0, len(achados)))
    return achados


# ---------------------------------------------------------------- datas
_RX_BR = re.compile(r'^\s*(\d{1,2})/(\d{1,2})/(\d{2,4})(?:[ T]+(\d{1,2}):(\d{2})(?::(\d{2}))?)?')
_RX_ISO = re.compile(r'^\s*(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T]+(\d{1,2}):(\d{2})(?::(\d{2}))?)?')
_EXCEL0 = DT.datetime(1899, 12, 30)


def data_iso(v):
    """Texto ou número de data → 'AAAA-MM-DD HH:MM:SS' (ou None)."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return _serial(v)
    s = str(v).strip()
    if not s:
        return None
    m = _RX_BR.match(s)
    if m:
        d, mo, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a < 100:
            a += 2000
    else:
        m = _RX_ISO.match(s)
        if not m:
            if re.fullmatch(r'\d{5}(\.\d+)?', s):
                return _serial(float(s))
            return None
        a, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1990 <= a <= 2100 and 1 <= mo <= 12 and 1 <= d <= 31):
        return None
    hh, mm, ss = int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0)
    return '%04d-%02d-%02d %02d:%02d:%02d' % (a, mo, d, min(hh, 23), min(mm, 59), min(ss, 59))


def _serial(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    if not 25000 < x < 80000:                     # 1968…2119
        return None
    return (_EXCEL0 + DT.timedelta(days=x)).strftime('%Y-%m-%d %H:%M:%S')


# ---------------------------------------------------------------- xlsx em streaming (sem openpyxl: rápido e pouca memória)
_CEL = re.compile(rb'<c\b([^>]*?)(?:/>|>(.*?)</c>)', re.S)
_REF = re.compile(rb'\br="([A-Z]+)(\d*)"')
_TIPO = re.compile(rb'\bt="([a-zA-Z]+)"')
_T = re.compile(rb'<t\b[^>]*>(.*?)</t>', re.S)
_V = re.compile(rb'<v>(.*?)</v>', re.S)
_X = re.compile(r'_x([0-9A-Fa-f]{4})_')


def col_idx(letras):
    n = 0
    for c in letras:
        n = n * 26 + (c - 64 if isinstance(c, int) else ord(c) - 64)
    return n - 1


def _serial_ou_txt(m):
    if not m:
        return ''
    v = m.group(1)
    return float(v) if re.fullmatch(rb'-?\d+(\.\d+)?([eE]-?\d+)?', v) else _txt(v)


def _txt(b):
    s = html.unescape(b.decode('utf-8', 'replace'))
    return _X.sub(lambda m: chr(int(m.group(1), 16)), s) if '_x' in s else s


class Xlsx:
    """Lê um .xlsx linha a linha. abas(): nomes; linhas(aba): listas de valores (texto; número como texto)."""

    def __init__(self, fonte):
        self.z = zipfile.ZipFile(fonte)
        nomes = set(self.z.namelist())
        wb = self.z.read('xl/workbook.xml').decode('utf-8', 'replace')
        rels = self.z.read('xl/_rels/workbook.xml.rels').decode('utf-8', 'replace') if 'xl/_rels/workbook.xml.rels' in nomes else ''
        alvo = {m.group(1): m.group(2) for m in re.finditer(r'<Relationship\b[^>]*?Id="([^"]+)"[^>]*?Target="([^"]+)"', rels)}
        alvo.update({m.group(2): m.group(1) for m in re.finditer(r'<Relationship\b[^>]*?Target="([^"]+)"[^>]*?Id="([^"]+)"', rels)})
        self.folhas = []
        for m in re.finditer(r'<sheet\b([^>]*)/?>', wb):
            at = m.group(1)
            nm = re.search(r'name="([^"]*)"', at)
            rid = re.search(r'r:id="([^"]+)"', at) or re.search(r'\bid="([^"]+)"', at)
            t = alvo.get(rid.group(1) if rid else '', '')
            t = t.lstrip('/')
            t = t if t.startswith('xl/') else 'xl/' + t
            if t in nomes:
                self.folhas.append((html.unescape(nm.group(1)) if nm else t, t))
        if not self.folhas:
            self.folhas = [(n, n) for n in sorted(nomes) if re.match(r'xl/worksheets/sheet\d+\.xml$', n)]
        self._ss = None
        self._tem_ss = 'xl/sharedStrings.xml' in nomes

    def ss(self):
        if self._ss is None:
            self._ss = []
            if self._tem_ss:
                buf = b''
                with self.z.open('xl/sharedStrings.xml') as f:
                    while True:
                        ch = f.read(1 << 22)
                        buf += ch
                        fim = buf.rfind(b'</si>')
                        if fim >= 0:
                            seg, buf = buf[:fim + 5], buf[fim + 5:]
                            for si in re.finditer(rb'<si>(.*?)</si>', seg, re.S):
                                self._ss.append(''.join(_txt(t) for t in _T.findall(si.group(1))))
                        if not ch:
                            break
        return self._ss

    def _brutas(self, folha, so_col=None):
        """Gera (nº da linha, [(col, tipo, bruto)]) direto do XML. so_col: só essa coluna (busca rápida)."""
        rx_c = re.compile(rb'<c\b(?=[^>]*\br="' + so_col.encode() + rb'\d+")([^>]*?)(?:/>|>(.*?)</c>)', re.S) if so_col else _CEL
        resto = b''
        n = 0
        with self.z.open(folha) as f:
            while True:
                ch = f.read(1 << 22)
                buf = resto + ch
                fim = buf.rfind(b'</row>')
                if fim < 0 and ch:
                    resto = buf
                    continue
                seg, resto = (buf[:fim + 6], buf[fim + 6:]) if fim >= 0 else (buf, b'')
                for row in re.finditer(rb'<row\b([^>]*)>(.*?)</row>', seg, re.S):
                    n += 1
                    cel = []
                    pos = 0
                    for c in rx_c.finditer(row.group(2)):
                        at, inner = c.group(1), c.group(2) or b''
                        r = _REF.search(at)
                        ci = col_idx(r.group(1)) if r else pos
                        pos = ci + 1
                        t = _TIPO.search(at)
                        cel.append((ci, t.group(1) if t else b'n', inner))
                    yield n, cel
                if not ch:
                    break

    def _valor(self, t, inner):
        if t == b'inlineStr':
            return ''.join(_txt(x) for x in _T.findall(inner))
        v = _V.search(inner)
        if not v:
            return ''
        if t == b's':
            ss = self.ss()
            i = int(v.group(1))
            return ss[i] if i < len(ss) else ''
        return _txt(v.group(1))

    def linhas(self, folha):
        for _, cel in self._brutas(folha):
            if not cel:
                yield []
                continue
            out = [''] * (max(c[0] for c in cel) + 1)
            for ci, t, inner in cel:
                out[ci] = self._valor(t, inner)
            yield out

    def cabecalho(self, folha):
        for lin in self.linhas(folha):
            if any(x.strip() for x in lin):
                return [x.strip() for x in lin]
        return []

    def coluna(self, folha, letra_idx):
        """Valores de uma coluna (rápido: só olha as células dela). Devolve (lista de valores, nº de linhas)."""
        letra = ''
        i = letra_idx + 1
        while i:
            i, r = divmod(i - 1, 26)
            letra = chr(65 + r) + letra
        # caminho rápido: uma regex só por bloco de 4 MB (o r= vem logo depois de <c em quase todo gerador de xlsx)
        rx = re.compile(rb'<c r="' + letra.encode() + rb'\d+"([^>]*?)(?:/>|>(.*?)</c>)', re.S)
        vals, n, resto, achou = [], 0, b'', False
        with self.z.open(folha) as f:
            while True:
                ch = f.read(1 << 22)
                buf = resto + ch
                fim = buf.rfind(b'</row>')
                if fim < 0 and ch:
                    resto = buf
                    continue
                seg, resto = (buf[:fim + 6], buf[fim + 6:]) if fim >= 0 else (buf, b'')
                n += seg.count(b'</row>')
                for c in rx.finditer(seg):
                    achou = True
                    at, inner = c.group(1), c.group(2) or b''
                    t = _TIPO.search(at)
                    t = t.group(1) if t else b'n'
                    if t == b'n':
                        v = _V.search(inner)
                        if v:
                            vals.append(float(v.group(1)) if re.fullmatch(rb'-?\d+(\.\d+)?([eE]-?\d+)?', v.group(1)) else _txt(v.group(1)))
                    else:
                        vals.append(self._valor(t, inner))
                if not ch:
                    break
        if achou or not n:
            return vals, n
        vals, n = [], 0                                  # células sem r= ou com outro atributo antes: linha a linha
        for n, cel in self._brutas(folha):
            for ci, t, inner in cel:
                if ci == letra_idx:
                    vals.append(self._valor(t, inner) if t != b'n' else _serial_ou_txt(_V.search(inner)))
        return vals, n


# ---------------------------------------------------------------- texto (txt/csv)
def abre_texto(fonte, nome=''):
    """Arquivo (caminho ou binário aberto) → (leitor csv, cabeçalho, codificação, separador)."""
    f = open(fonte, 'rb') if isinstance(fonte, str) else fonte
    ini = f.read(1 << 16)
    enc = 'utf-8-sig' if ini.startswith(b'\xef\xbb\xbf') else 'cp1252'
    if enc == 'cp1252':
        try:
            ini.decode('utf-8')
            if re.search(rb'[\x80-\xff]', ini):
                enc = 'utf-8'
        except UnicodeDecodeError as e:
            if e.start > len(ini) - 4:              # corte no meio de um caractere: ainda é utf-8
                enc = 'utf-8'
    l1 = ini.split(b'\n', 1)[0].decode(enc, 'replace')
    sep = max(['@', ';', '\t', '|', ','], key=lambda s: l1.count(s))
    f.seek(0)
    t = io.TextIOWrapper(f, encoding=enc, errors='replace', newline='')
    r = csv.reader(t, delimiter=sep)
    cab = [c.strip().strip('"') for c in next(r, [])]
    return r, cab, enc, sep


# ---------------------------------------------------------------- período dos dados de um arquivo
def _acha_col(cab, nomes):
    norm = {re.sub(r'[^A-Z0-9]', '', sem_acento(c).upper()): i for i, c in enumerate(cab)}
    for n in nomes:
        i = norm.get(re.sub(r'[^A-Z0-9]', '', n.upper()))
        if i is not None:
            return i, n
    return None, None


def _periodo_vals(vals):
    de = ate = None
    for v in vals:
        d = data_iso(v)
        if d:
            if de is None or d < de:
                de = d
            if ate is None or d > ate:
                ate = d
    return de, ate


def periodo(caminho, tipo, formato):
    """Lê o arquivo e devolve {linhas, de, ate, coluna, aba?, membro?} ou {erro}."""
    cfg = TIPOS[tipo]
    if formato in ('parquet', 'pasta'):
        import duckdb
        alvo = (os.path.join(caminho, '*.parquet') if formato == 'pasta' else caminho).replace('\\', '/').replace("'", "''")
        con = duckdb.connect()
        cols = [r[0] for r in con.execute("describe select * from read_parquet('%s', union_by_name=true)" % alvo).fetchall()]
        i, nome = _acha_col(cols, cfg['datas'])
        if i is None or _acha_col(cols, cfg['precisa'])[0] is None:
            return {'erro': 'não tem as colunas de %s' % tipo}
        c = '"%s"' % cols[i]
        tp = con.execute("select typeof(%s) from read_parquet('%s', union_by_name=true) where %s is not null limit 1" % (c, alvo, c)).fetchone()
        if tp and tp[0].upper().startswith(('TIMESTAMP', 'DATE')):
            n, de, ate = con.execute("select count(*), min(%s), max(%s) from read_parquet('%s', union_by_name=true)" % (c, c, alvo)).fetchone()
            de, ate = (str(x)[:19] if x is not None else None for x in (de, ate))
        else:
            vals = [r[0] for r in con.execute("select %s from read_parquet('%s', union_by_name=true)" % (c, alvo)).fetchall()]
            n = len(vals)
            de, ate = _periodo_vals(vals)
        return {'linhas': n, 'de': de, 'ate': ate, 'coluna': nome}
    if formato == 'zip':
        with zipfile.ZipFile(caminho) as z:
            membros = [m for m in z.infolist() if not m.is_dir() and os.path.splitext(m.filename)[1].lower() in ('.txt', '.csv', '.xlsx', '.parquet')]
            melhor = None
            for m in membros:
                ext = os.path.splitext(m.filename)[1].lower()[1:]
                try:
                    if ext == 'xlsx':
                        r = _periodo_xlsx(io.BytesIO(z.read(m)), cfg)
                    elif ext == 'parquet':
                        continue
                    else:
                        with z.open(m) as f:
                            r = _periodo_txt(f, cfg)
                except Exception as e:                # noqa: BLE001
                    r = {'erro': '%s: %s' % (type(e).__name__, e)}
                if 'erro' not in r:
                    r['membro'] = m.filename
                    if melhor is None or (r['ate'] or '') > (melhor['ate'] or ''):
                        melhor = r
            return melhor or {'erro': 'nenhum arquivo do tipo dentro do zip'}
    if formato in ('xlsx', 'xlsm'):
        return _periodo_xlsx(caminho, cfg)
    return _periodo_txt(caminho, cfg)


def _periodo_xlsx(fonte, cfg):
    x = Xlsx(fonte)
    for nome, folha in x.folhas:
        cab = x.cabecalho(folha)
        i, col = _acha_col(cab, cfg['datas'])
        if i is None or _acha_col(cab, cfg['precisa'])[0] is None:
            continue
        vals, n = x.coluna(folha, i)
        de, ate = _periodo_vals(vals[1:] if vals and not data_iso(vals[0]) else vals)
        return {'linhas': max(n - 1, 0), 'de': de, 'ate': ate, 'coluna': col, 'aba': nome}
    return {'erro': 'nenhuma aba com as colunas esperadas'}


def _periodo_txt(fonte, cfg):
    r, cab, enc, sep = abre_texto(fonte)
    i, col = _acha_col(cab, cfg['datas'])
    if i is None or _acha_col(cab, cfg['precisa'])[0] is None:
        return {'erro': 'cabeçalho sem as colunas esperadas'}
    de = ate = None
    n = 0
    for lin in r:
        if len(lin) <= i:
            continue
        n += 1
        d = data_iso(lin[i])
        if d:
            if de is None or d < de:
                de = d
            if ate is None or d > ate:
                ate = d
    return {'linhas': n, 'de': de, 'ate': ate, 'coluna': col, 'separador': sep, 'codificacao': enc}


# ---------------------------------------------------------------- cache
def le_cache():
    try:
        with open(CACHE, encoding='utf-8') as f:
            c = json.load(f)
        return c if c.get('v') == VERSAO_CACHE else {'v': VERSAO_CACHE, 'arq': {}}
    except (OSError, ValueError):
        return {'v': VERSAO_CACHE, 'arq': {}}


def grava_json(caminho, obj):
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)


def assinatura(a):
    return '%s|%d|%d' % (os.path.normcase(a[0]), a[2], int(a[3]))


# ---------------------------------------------------------------- escolha
MESES = {m: i + 1 for i, m in enumerate(['janeiro', 'fevereiro', 'marco', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro',
                                        'outubro', 'novembro', 'dezembro'])}


def mes_do_nome(nome):
    n = sem_acento(nome)
    m = re.search(r'(janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)[\s_-]*(?:de[\s_-]*)?(20\d{2})', n)
    if m:
        return '%s-%02d' % (m.group(2), MESES[m.group(1)])
    m = re.search(r'(?<!\d)(\d{2})[-_ .]?(20\d{2})(?!\d)', n)
    if m and 1 <= int(m.group(1)) <= 12:
        return '%s-%s' % (m.group(2), m.group(1))
    return None


def fim_do_mes(mes):
    a, m = map(int, mes.split('-'))
    prox = DT.date(a + (m == 12), m % 12 + 1, 1)
    return (prox - DT.timedelta(days=1)).isoformat() + ' 00:00:00'


def registro(a, info):
    caminho, tipo, tam, mt, attr, fmt = a
    d = {'caminho': caminho, 'formato': fmt, 'tamanho': tam, 'tamanho_txt': '%.1f MB' % (tam / 1048576),
         'modificado': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mt)), 'nuvem': bool(attr & NUVEM)}
    if info:
        d.update({k: v for k, v in info.items() if k != 'assin'})
        if 'erro' not in info:
            d['periodo'] = {'de': info.get('de'), 'ate': info.get('ate')}
    return d


def _ordem(r):                              # melhor primeiro
    return (r.get('ate') or '', r.get('linhas') or 0, r.get('formato') in ('parquet', 'pasta'), r.get('modificado'))


def escolhe(cands, cache, nuvem_mb, grupo_fim=None):
    """cands: tuplas da varredura (do mesmo tipo/mês). Lê o necessário e devolve (escolhida, todas, avisos)."""
    # locais primeiro (mais novos antes), depois os da nuvem
    cands = sorted(cands, key=lambda a: (bool(a[4] & NUVEM), -a[3]))
    lidos, todos, avisos = [], [], []
    vistos = {}
    for a in cands:
        caminho, tipo, tam, mt, attr, fmt = a
        melhor = max(lidos, key=_ordem) if lidos else None
        mod = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mt))
        info = None
        motivo = None
        nuvem = bool(attr & NUVEM)
        sig = assinatura(a)
        if sig in cache['arq']:
            info = cache['arq'][sig]
        elif melhor and mod < (melhor.get('ate') or ''):
            motivo = 'não lido: modificado antes da data dos dados da escolhida'
        elif melhor and grupo_fim and (melhor.get('ate') or '') >= grupo_fim:
            motivo = 'não lido: a escolhida já tem o mês completo'
        elif nuvem and grupo_fim and melhor is None and grupo_fim < _MESES_ATRAS(14):
            motivo = 'não lido: só na nuvem e mês antigo (mais de 14 meses; o ARGOS usa os recentes)'
        elif nuvem and tam > nuvem_mb * 1048576:
            motivo = 'não lido: só na nuvem (%.0f MB; use --nuvem-mb para baixar)' % (tam / 1048576)
            if not melhor or mod > (melhor.get('ate') or ''):
                avisos.append('Pode haver versão mais nova só na nuvem: %s (modificado em %s)' % (caminho, mod))
        else:
            # cópia idêntica de um já lido (mesmo tamanho e mesmo começo/fim): usa o resultado dele
            try:
                h = _impressao(caminho, fmt, tam) if not nuvem else None
            except OSError:
                h = None
            if h and h in vistos:
                info = dict(vistos[h])
                info['copia_de'] = vistos[h].get('_caminho')
            else:
                t0 = time.time()
                try:
                    info = periodo(caminho, tipo, fmt)
                except Exception as e:            # noqa: BLE001 (arquivo aberto no Excel, corrompido…)
                    info = {'erro': '%s: %s' % (type(e).__name__, str(e)[:200])}
                info['leitura_s'] = round(time.time() - t0, 1)
                log('  lido %-60s %s' % (os.path.basename(caminho)[:60], ('%s linhas, dados até %s' % (info.get('linhas'), info.get('ate')))
                                          if 'erro' not in info else info['erro']))
                if h:
                    vistos[h] = dict(info, _caminho=caminho)
            info.pop('_caminho', None)
            if 'erro' not in info or not re.match(r'(OSError|PermissionError|FileNotFoundError|TimeoutError)', info['erro']):
                cache['arq'][sig] = info          # (erro de disco/nuvem não vai para o cache: tenta de novo na próxima)
        r = registro(a, info)
        if motivo:
            r['lido'] = False
            r['motivo'] = motivo
        else:
            r['lido'] = True
        todos.append(r)
        if info and 'erro' not in info and info.get('ate'):
            lidos.append(r)
    lidos.sort(key=_ordem, reverse=True)
    escolhida = lidos[0] if lidos else None
    # leitura que falhou (nuvem do OneDrive, arquivo aberto…) num arquivo modificado depois da data dos dados da escolhida:
    # pode ser uma versão mais nova perdida em silêncio — vira aviso (no resumo e no bases_atuais.json)
    # (só erro de leitura do arquivo; planilha sem as colunas da base não é versão da base e não vira aviso)
    for r in todos:
        if r.get('lido') and 'erro' in r and re.match(r'(OSError|PermissionError|FileNotFoundError|TimeoutError|BlockingIOError)', str(r['erro'])) \
                and (not escolhida or r['modificado'] > (escolhida.get('ate') or '')):
            avisos.append('Não foi possível ler (%s) um arquivo possivelmente mais novo que o escolhido: %s (modificado em %s; %s)' % (
                'só na nuvem' if r.get('nuvem') else 'erro', r['caminho'], r['modificado'][:16], str(r['erro'])[:80]))
    todos.sort(key=lambda r: (r.get('lido', False) and 'erro' not in r, _ordem(r)), reverse=True)
    return escolhida, todos, avisos


def _MESES_ATRAS(n):
    d = DT.date.today()
    a, m = d.year, d.month - n
    while m <= 0:
        a, m = a - 1, m + 12
    return '%04d-%02d-01 00:00:00' % (a, m)


def _impressao(caminho, fmt, tam):
    if fmt == 'pasta':
        return None
    h = hashlib.sha1(str(tam).encode())
    with open(caminho, 'rb') as f:
        h.update(f.read(1 << 16))
        if tam > 1 << 17:
            f.seek(-(1 << 16), 2)
            h.update(f.read())
    return h.hexdigest()


# ---------------------------------------------------------------- OS_STATUS para o gera_os_gis.py
def converte_parquet(r):
    """Base OS_STATUS em xlsx/txt/csv/zip → parquet em %LOCALAPPDATA%\\ARGOS\\os_status (todas as colunas como texto,
    datas como 'AAAA-MM-DD HH:MM:SS', o mesmo que o gera_os_gis.py lê do parquet original)."""
    import duckdb
    pasta = os.path.join(LOCAL, 'os_status')
    os.makedirs(pasta, exist_ok=True)
    dest = os.path.join(pasta, 'OS_STATUS_%s.parquet' % re.sub(r'\D', '', r['ate'])[:12])
    if os.path.isfile(dest):
        return dest
    tmp = dest[:-8] + '.csv.tmp'
    fmt, caminho = r['formato'], r['caminho']
    log('Convertendo para parquet (o gera_os_gis.py lê parquet): %s' % caminho)
    t0 = time.time()

    def linhas():
        if fmt == 'zip':
            z = zipfile.ZipFile(caminho)
            m = r.get('membro')
            if m.lower().endswith('.xlsx'):
                x = Xlsx(io.BytesIO(z.read(m)))
                yield from x.linhas(x.folhas[0][1] if not r.get('aba') else dict(x.folhas)[r['aba']])
            else:
                rd, cab, _, _ = abre_texto(z.open(m))
                yield cab
                yield from rd
        elif fmt in ('xlsx', 'xlsm'):
            x = Xlsx(caminho)
            yield from x.linhas(dict(x.folhas)[r['aba']] if r.get('aba') else x.folhas[0][1])
        else:
            rd, cab, _, _ = abre_texto(caminho)
            yield cab
            yield from rd

    n = 0
    with open(tmp, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        it = linhas()
        cab = None
        for lin in it:
            if cab is None:
                if not any(c.strip() for c in lin):
                    continue
                cab = [c.strip() for c in lin]
                w.writerow(cab)
                datas = {i for i, c in enumerate(cab) if re.match(r'(DATA|DTA|INICIO_EXEC|FIM_EXEC)', c.upper())}
                continue
            lin = (lin + [''] * len(cab))[:len(cab)]
            for i in datas:
                if lin[i]:
                    lin[i] = data_iso(lin[i]) or lin[i]
            w.writerow(lin)
            n += 1
    con = duckdb.connect()
    con.execute("copy (select * from read_csv('%s', header=true, all_varchar=true, quote='\"', escape='\"', max_line_size=10000000)) "
                "to '%s' (format parquet)" % (tmp.replace('\\', '/'), dest.replace('\\', '/')))
    os.remove(tmp)
    log('  %d linhas convertidas em %.0f s → %s' % (n, time.time() - t0, dest))
    for velho in sorted(x for x in os.listdir(pasta) if x.endswith('.parquet'))[:-2]:   # guarda só as 2 últimas
        try:
            os.remove(os.path.join(pasta, velho))
        except OSError:
            pass
    return dest


def aponta_os_status(res, converter=True):
    esc = res.get('escolhida')
    if not esc:
        return None
    todos = [r for r in res['arquivos'] if r.get('lido') and 'erro' not in r and r.get('ate')]
    pq = [r for r in todos if r['formato'] in ('parquet', 'pasta')]
    pq.sort(key=_ordem, reverse=True)
    alvo = None
    if pq and pq[0]['ate'] >= esc['ate']:
        alvo = pq[0]['caminho']
    elif converter:
        try:
            alvo = converte_parquet(esc)
        except Exception as e:                       # noqa: BLE001
            log('Não consegui converter para parquet (%s); o os_status.txt fica no parquet mais novo.' % e)
            alvo = pq[0]['caminho'] if pq else None
    elif pq:
        alvo = pq[0]['caminho']
    if not alvo:
        return None
    atual = None
    if os.path.isfile(OS_TXT):
        with open(OS_TXT, encoding='utf-8-sig') as f:
            atual = f.read().strip().strip('"')
    if atual != alvo:
        with open(OS_TXT, 'w', encoding='utf-8') as f:
            f.write(alvo + '\n')
        log('gis/os_status.txt → %s' % alvo)
    else:
        log('gis/os_status.txt já aponta para a mais nova.')
    return alvo


# ---------------------------------------------------------------- principal
def argos_bases():
    try:
        with open(os.path.join(ARGOS, 'site', 'dados', 'bases.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def roda(so=None, nuvem_mb=25, converter=True, extra=(), silencioso=False):
    t0 = time.time()
    os.makedirs(LOCAL, exist_ok=True)
    cache = le_cache()
    achados = varre(raizes(extra))
    tipos = [t for t in TIPOS if not so or t in so]
    anterior = {}
    if so and os.path.isfile(SAIDA):
        try:
            with open(SAIDA, encoding='utf-8') as f:
                anterior = json.load(f).get('bases', {})
        except (OSError, ValueError):
            anterior = {}
    bases = {k: v for k, v in anterior.items() if k not in tipos}
    ab = argos_bases()
    for t in tipos:
        cfg = TIPOS[t]
        cs = [a for a in achados if a[1] == t]
        log('%s: %d candidatos' % (cfg['nome'], len(cs)))
        if cfg.get('mensal'):
            grupos = {}
            for a in cs:
                grupos.setdefault(mes_do_nome(os.path.basename(a[0])) or 'sem mês no nome', []).append(a)
            meses, avisos = {}, []
            for mes in sorted(grupos, reverse=True):
                esc, todos, av = escolhe(grupos[mes], cache, nuvem_mb, fim_do_mes(mes) if mes[:2] == '20' else None)
                meses[mes] = {'escolhida': esc, 'arquivos': todos}
                avisos += av
            validos = [m for m in meses if m[:2] == '20' and meses[m]['escolhida']]
            esc_geral = max((meses[m]['escolhida'] for m in validos), key=_ordem, default=None)
            bases[t] = {'nome': cfg['nome'], 'escolhida': esc_geral, 'meses': meses, 'avisos': avisos,
                        'escolhidas': [meses[m]['escolhida']['caminho'] for m in sorted(validos)]}
        else:
            esc, todos, av = escolhe(cs, cache, nuvem_mb)
            bases[t] = {'nome': cfg['nome'], 'escolhida': esc, 'arquivos': todos, 'avisos': av}
        # comparação com o que o ARGOS publicou (dados/bases.json)
        cmp_ = []
        for k in cfg['argos']:
            b = ab.get(k)
            if b and bases[t]['escolhida']:
                pc = (bases[t]['escolhida'].get('ate') or '')[:10]
                cmp_.append({'base_argos': k, 'nome': b.get('nome'), 'argos_ate': b.get('ate'), 'pc_ate': pc,
                             'mais_nova_no_pc': pc > (b.get('ate') or ''),
                             'talvez_mais_nova_sem_leitura': bool(bases[t].get('avisos'))})
        if cmp_:
            bases[t]['argos'] = cmp_
        grava_json(CACHE, cache)
    saida = {'gerado': time.strftime('%Y-%m-%d %H:%M:%S'), 'duracao_s': round(time.time() - t0, 1),
             'pastas': raizes(extra), 'bases': bases}
    if 'os_status' in tipos and bases.get('os_status'):
        alvo = aponta_os_status(bases['os_status'], converter)
        bases['os_status']['os_status_txt'] = alvo
    grava_json(SAIDA, saida)
    if not silencioso:
        resumo(saida)
    return saida


def resumo(s):
    print()
    print('=' * 100)
    print('BASES MAIS NOVAS NESTE COMPUTADOR  (%s, %.0f s)' % (s['gerado'], s['duracao_s']))
    print('=' * 100)
    for t, b in s['bases'].items():
        e = b.get('escolhida')
        print('\n# %s' % b['nome'])
        if not e:
            print('   (nenhuma encontrada)')
            continue
        print('   %s' % e['caminho'])
        print('   dados de %s até %s · %s linhas · %s · arquivo de %s%s' % (
            (e.get('de') or '?')[:10], (e.get('ate') or '?')[:16], '{:,}'.format(e.get('linhas') or 0).replace(',', '.'),
            e['tamanho_txt'], e['modificado'][:16], ' · NA NUVEM' if e.get('nuvem') else ''))
        if b.get('meses'):
            for m in sorted((m for m in b['meses'] if m[:2] == '20'), reverse=True)[:14]:
                x = b['meses'][m]['escolhida']
                if x:
                    print('     %s: %-44s até %s (%s linhas)' % (m, os.path.basename(x['caminho'])[:44], (x.get('ate') or '?')[:16],
                                                                 '{:,}'.format(x.get('linhas') or 0).replace(',', '.')))
        for c in b.get('argos', []):
            print('   ARGOS (%s): até %s  ·  PC: até %s%s' % (c['base_argos'], c['argos_ate'], c['pc_ate'],
                                                         '  <- o PC tem base MAIS NOVA' if c['mais_nova_no_pc'] else
                                                         '  (talvez haja mais nova: veja os avisos abaixo)' if c.get('talvez_mais_nova_sem_leitura') else ''))
        if b.get('os_status_txt'):
            print('   gis/os_status.txt -> %s' % b['os_status_txt'])
        for a in b.get('avisos', [])[:5]:
            print('   aviso: %s' % a)
    print('\nDetalhes (todos os arquivos achados): %s' % SAIDA)


def main():
    a = sys.argv[1:]
    so, nuvem_mb, conv, extra = None, 25, True, []
    i = 0
    while i < len(a):
        if a[i] == '--so':
            so = set(a[i + 1].split(','))
            i += 1
        elif a[i] == '--nuvem-mb':
            nuvem_mb = float(a[i + 1])
            i += 1
        elif a[i] == '--sem-converter':
            conv = False
        elif a[i] == '--pasta':
            extra.append(a[i + 1])
            i += 1
        i += 1
    roda(so, nuvem_mb, conv, extra)


if __name__ == '__main__':
    main()
