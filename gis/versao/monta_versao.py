# -*- coding: utf-8 -*-
# Montador da "versão ARGOS" (ARGOS VERSÃO MANUTENÇÃO): uma cópia inteira do ARGOS, com outro nome no alto das páginas,
# outra porta (8766) e a reclassificação de trechos ARGOS (gis/reclass_v2) aplicada a tudo que depende da classe ou do
# nome do trecho — o desenho T1/T2(/T3) do satélite e, principalmente, as OS de manutenção, limpeza, inspeção e executadas,
# que passam a cair nos trechos NOVOS (não nos da classificação anterior).
#
# Uso (Python do Windows, só biblioteca padrão):
#   py -3 -X utf8 gis\versao\monta_versao.py                      origem = este ARGOS, destino = pasta irmã ARGOS-VERSAO
#   py -3 -X utf8 gis\versao\monta_versao.py --destino D:\X\ARGOS-VERSAO [--origem ...] [--reclass ...] [--porta 8766]
#   opções: --sem-reclass (só cópia + nome + porta),
#           --sem-fallback-geometria, --sem-t3, --forcar (segue mesmo com validação da reclassificação reprovada)
# Idempotente: cada rodada recopia da origem os arquivos que o montador mudou (tamanho/data diferentes) e refaz tudo.
# Log: <destino>\_versao\montagem.log · relatório: <destino>\_versao\relatorio_versao.md e .json
import argparse
import collections
import fnmatch
import datetime
import hashlib
import io
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import zipfile
from array import array

AQUI = os.path.dirname(os.path.abspath(__file__))
ORIGEM_PADRAO = os.path.dirname(os.path.dirname(AQUI))            # ...\ARGOS (gis\versao\ fica dentro dele)
PORTA_PADRAO = 8766
RE_AL = re.compile(r'^(AL|LD|PS|GG)\d{8}$')
RE_TR = re.compile(r'^T[1-9](?:-[A-Z]{1,5})?$')
RE_TR_COMP = re.compile(r'^(no )?(T[1-9](?:-[A-Z]{1,5})?)((?:, | / )T[1-9](?:-[A-Z]{1,5})?)*$')
RE_TR_TOK = re.compile(r'T[1-9](?:-[A-Z]{1,5})?')
TIPO_DA_CLASSE = {'T1': 'principal', 'T2': 'ramal', 'T3': 'fusivel'}
PRAZO_PADRAO = {'T1': 3, 'T2': 4, 'T3': 5}
SIT = ['dia', 'vence', 'vencida', 'sem']


# ======================================================================================================== log / relatório
class Log:
    def __init__(self):
        self.f = None
        self.t0 = time.time()
        self.avisos = []

    def abre(self, caminho):
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        self.f = open(caminho, 'w', encoding='utf-8')

    def __call__(self, *a):
        s = '%s %s' % (time.strftime('%H:%M:%S'), ' '.join(str(x) for x in a))
        print(s, flush=True)
        if self.f:
            self.f.write(s + '\n')
            self.f.flush()

    def aviso(self, *a):
        s = ' '.join(str(x) for x in a)
        self.avisos.append(s)
        self('AVISO:', s)


LOG = Log()
REL = {'inicio': datetime.datetime.now().isoformat(timespec='seconds'), 'copia': {}, 'nome': {}, 'porta': {},
       'reclass': {}, 'als': {}, 'camadas': {}, 'os': {}, 'nao_deu': []}


def nao_deu(txt):
    REL['nao_deu'].append(txt)
    LOG.aviso(txt)


# ======================================================================================================== arquivos
def le_txt(p):
    with open(p, encoding='utf-8-sig') as f:
        return f.read()


def grava(p, conteudo, binario=False):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.tmp_versao'
    with open(tmp, 'wb' if binario else 'w', encoding=None if binario else 'utf-8', newline=None if binario else '') as f:
        f.write(conteudo)
    os.replace(tmp, p)


def md5_8(dados):
    if isinstance(dados, str):
        dados = dados.encode('utf-8')
    return hashlib.md5(dados).hexdigest()[:8]


RE_JSVAR = re.compile(r'window\.[A-Za-z_$][\w$]*\s*=\s*')


def le_js(p):
    """'... window.X = {json};' → (prefixo, objeto, sufixo)."""
    s = le_txt(p)
    m = RE_JSVAR.search(s)
    if not m:
        raise ValueError('sem window.X = em ' + p)
    obj, fim = json.JSONDecoder().raw_decode(s, m.end())
    return s[:m.end()], obj, s[fim:]


def js_txt(pref, obj, suf):
    return pref + json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + suf


def json_txt(obj, modelo=''):
    """Grava no mesmo estilo do arquivo original (compacto ou indentado)."""
    if modelo[:200].count('\n') > 2:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


# ======================================================================================================== polylines
def dec_pts(s, la, lo):
    out = []
    i, n = 0, len(s)
    while i < n:
        v = sh = 0
        while True:
            b = ord(s[i]) - 63
            i += 1
            v |= (b & 31) << sh
            sh += 5
            if b < 32:
                break
        la += ~(v >> 1) if v & 1 else v >> 1
        v = sh = 0
        while True:
            b = ord(s[i]) - 63
            i += 1
            v |= (b & 31) << sh
            sh += 5
            if b < 32:
                break
        lo += ~(v >> 1) if v & 1 else v >> 1
        out.append((la, lo))
    return out, la, lo


def _enc_num(v, buf):
    v = ~(v << 1) if v < 0 else (v << 1)
    while v >= 0x20:
        buf.append(chr((0x20 | (v & 0x1f)) + 63))
        v >>= 5
    buf.append(chr(v + 63))


class Codificador:
    """Polylines com a diferença acumulando pelo arquivo inteiro (o formato do estado.txt, faixa.txt, vizinhos)."""

    def __init__(self):
        self.la = self.lo = 0

    def linha(self, pts):
        buf = []
        for a, b in pts:
            _enc_num(a - self.la, buf)
            _enc_num(b - self.lo, buf)
            self.la, self.lo = a, b
        return ''.join(buf)

    def linhas(self, ls):
        return ' '.join(self.linha(p) for p in ls if p)


class Decodificador:
    def __init__(self):
        self.la = self.lo = 0

    def linha(self, s):
        pts, self.la, self.lo = dec_pts(s, self.la, self.lo)
        return pts

    def linhas(self, g):
        return [self.linha(x) for x in (g or '').split(' ') if x]


# ======================================================================================================== geometria
def dist_m(la1, lo1, la2, lo2):
    k = math.cos(math.radians((la1 + la2) / 2))
    return math.hypot((la2 - la1) * 111195.0, (lo2 - lo1) * 111195.0 * k)


def dist_ponto_seg(la, lo, a1, o1, a2, o2):
    k = math.cos(math.radians(la)) * 111195.0
    x, y = (lo - o1) * k, (la - a1) * 111195.0
    dx, dy = (o2 - o1) * k, (a2 - a1) * 111195.0
    L = dx * dx + dy * dy
    t = 0.0 if L <= 0 else max(0.0, min(1.0, (x * dx + y * dy) / L))
    return math.hypot(x - t * dx, y - t * dy)


def comprimento(pts, esc):
    s = 0.0
    for (a1, b1), (a2, b2) in zip(pts, pts[1:]):
        s += dist_m(a1 / esc, b1 / esc, a2 / esc, b2 / esc)
    return s


def simplifica(pts, tol_m):
    """Douglas-Peucker (pts em graus [(lat, lon)]); devolve a lista simplificada."""
    if len(pts) < 3 or tol_m <= 0:
        return list(pts)
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    pilha = [(0, len(pts) - 1)]
    while pilha:
        i, j = pilha.pop()
        a1, o1 = pts[i]
        a2, o2 = pts[j]
        dmax, kmax = -1.0, -1
        for k in range(i + 1, j):
            d = dist_ponto_seg(pts[k][0], pts[k][1], a1, o1, a2, o2)
            if d > dmax:
                dmax, kmax = d, k
        if dmax > tol_m and kmax > 0:
            keep[kmax] = True
            pilha.append((i, kmax))
            pilha.append((kmax, j))
    return [p for p, k in zip(pts, keep) if k]


def classe_de(nome):
    return str(nome).split('-')[0]


def letras(n):
    """0 → A, 25 → Z, 26 → AA ... (como os nomes do ARGOS: T3-AA, T3-ABU)."""
    s = ''
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def coords_de_linha(row):
    """Primeiro par (lat, lon) de uma linha de dados (lista); aceita a ordem lon, lat. None se não achar."""
    nums = [(i, x) for i, x in enumerate(row) if isinstance(x, (int, float)) and not isinstance(x, bool)]
    for (i, a), (j, b) in zip(nums, nums[1:]):
        if j != i + 1:
            continue
        if -14.5 < a < -4.0 and -51.5 < b < -45.0:
            return a, b
        if -51.5 < a < -45.0 and -14.5 < b < -4.0:
            return b, a
    return None


# ======================================================================================================== reclassificação
class Reclass:
    """As saídas da outra equipe (gis/reclass_v2). Lê o que existir, com validações claras."""

    def __init__(self, pasta):
        self.pasta = pasta
        self.ok = False
        self.estado = None          # [(cod, [T1 linhas, T2 linhas, T3 linhas])] em inteiros 1e-4
        self.estado_cols = 0
        self.trechos = {}           # cod → [entrada normalizada]
        self.os_info = {}
        self.classes_csv = None
        self.regras = None
        self.problemas = []
        self.info = {'pasta': pasta}

    def carrega(self):
        if not os.path.isdir(self.pasta):
            self.problemas.append('pasta da reclassificação não existe: %s' % self.pasta)
            return self
        achou = sorted(os.listdir(self.pasta))
        self.info['arquivos'] = achou
        p = os.path.join(self.pasta, 'estado_reclass.txt')
        if os.path.isfile(p):
            self._le_estado(p)
        else:
            self.problemas.append('falta estado_reclass.txt (o desenho do satélite fica o anterior)')
        p = os.path.join(self.pasta, 'trechos_reclass.json')
        if os.path.isfile(p):
            self._le_trechos(p)
        else:
            self.problemas.append('falta trechos_reclass.json (sem ele, só o modo geometria pelo estado_reclass.txt)')
        self.tab = {}
        p = os.path.join(self.pasta, 'os_reclass.sqlite')
        if os.path.isfile(p):
            self._le_os(p)
        else:
            self.problemas.append('falta os_reclass.sqlite (sem a conferência OS a OS)')
        for n in ('REGRAS_RECLASSIFICACAO_ARGOS.md', 'REGRAS_RECLASSIFICACAO.md'):
            if os.path.isfile(os.path.join(self.pasta, n)):
                self.regras = os.path.join(self.pasta, n)
                break
        if not self.regras:
            self.problemas.append('falta REGRAS_RECLASSIFICACAO_ARGOS.md')
        for n in achou:
            q = os.path.join(self.pasta, n)
            if n.lower().endswith('.csv') and re.search(r'class|vao|vaos', n, re.I):
                self.classes_csv = q
            elif n.lower().endswith(('.sqlite', '.db')) and not self.classes_csv:
                try:
                    con = sqlite3.connect('file:%s?mode=ro' % q.replace('\\', '/'), uri=True)
                    cols = [r[1].lower() for r in con.execute('pragma table_info(vao)')]
                    con.close()
                    if 'id' in cols and 'classe' in cols:
                        self.classes_csv = q          # (o gera_t3.py lê sqlite com a tabela vao(id, classe))
                except Exception:
                    pass
        self.ok = bool(self.estado or self.trechos or 'vao' in getattr(self, 'tab', {}))
        return self

    # --- estado_reclass.txt: "código<TAB>T1<TAB>T2[<TAB>T3]", polylines 1e-4 acumulando pelo arquivo inteiro
    def _le_estado(self, p):
        txt = le_txt(p)
        dec = Decodificador()
        out, ncols, ruins, fora, tot = [], collections.Counter(), [], 0, 0
        for k, ln in enumerate(txt.split('\n')):
            if not ln.strip():
                continue
            cl = ln.rstrip('\r').split('\t')
            ncols[len(cl)] += 1
            if not RE_AL.match(cl[0]):
                ruins.append(k + 1)
            cls = []
            for j in range(1, 4):
                ls = dec.linhas(cl[j]) if j < len(cl) else []
                for pts in ls:
                    for a, b in pts:
                        tot += 1
                        if not (-14.0 < a / 1e4 < -4.5 and -51.0 < b / 1e4 < -45.2):
                            fora += 1
                cls.append(ls)
            out.append((cl[0], cls))
        self.estado = out
        self.estado_cols = max(ncols) if ncols else 0
        self.info['estado'] = {'alimentadores': len(out), 'colunas': dict(ncols), 'pontos': tot, 'fora_do_TO': fora,
                               'codigos_estranhos': ruins[:10], 'md5': md5_8(txt)}
        if ruins:
            self.problemas.append('estado_reclass.txt: %d linhas com código de alimentador estranho (ex.: linha %s)'
                                  % (len(ruins), ruins[0]))
        if tot and fora / tot > 0.01:
            self.problemas.append('estado_reclass.txt: %.1f%% dos pontos fora do Tocantins (formato/precisão errados?)'
                                  % (100 * fora / tot))
            self.estado_invalido = True

    # --- trechos_reclass.json: por alimentador, trecho, classe, km, municípios, equipamento de início (formatos flexíveis)
    def _le_trechos(self, p):
        try:
            j = json.loads(le_txt(p))
        except Exception as e:
            self.problemas.append('trechos_reclass.json ilegível: %s' % e)
            return
        if isinstance(j, dict):
            for k in ('als', 'alimentadores', 'dados', 'por_alimentador', 'trechos'):
                if k in j and isinstance(j[k], (dict, list)):
                    j = j[k]
                    break
        brutos = collections.defaultdict(list)
        if isinstance(j, dict):
            for al, v in j.items():
                if not RE_AL.match(str(al)):
                    continue
                if isinstance(v, dict):
                    lst = v.get('trechos') or v.get('lista')
                    if lst is None:
                        lst = [dict(x, nome=k) if isinstance(x, dict) and not any(c in x for c in ('nome', 'trecho')) else x
                               for k, x in v.items() if isinstance(x, dict)]
                    v = lst
                for e in v or []:
                    if isinstance(e, dict):
                        brutos[al].append(e)
        elif isinstance(j, list):
            for e in j:
                if isinstance(e, dict):
                    al = e.get('al') or e.get('alimentador') or e.get('cod') or e.get('codigo_al')
                    if al and RE_AL.match(str(al)):
                        brutos[str(al)].append(e)
        nomes_ruins, classes_ruins = 0, 0
        for al, lst in brutos.items():
            norm, vistos = [], set()
            for e in lst:
                x = normaliza_entrada(e)
                if not x['nome'] or x['nome'] in vistos:
                    nomes_ruins += 1
                    continue
                if x['cls'] not in ('T1', 'T2', 'T3'):
                    classes_ruins += 1
                vistos.add(x['nome'])
                norm.append(x)
            if norm:
                self.trechos[al] = norm
        self.info['trechos'] = {'alimentadores': len(self.trechos), 'trechos': sum(len(v) for v in self.trechos.values()),
                                'por_classe': dict(collections.Counter(x['cls'] for v in self.trechos.values() for x in v)),
                                'com_inicio': sum(1 for v in self.trechos.values() for x in v if x['eq'] or x['poste'] or x['lonlat'] or x['vaos']),
                                'nomes_repetidos_ou_vazios': nomes_ruins, 'classes_estranhas': classes_ruins}
        if not self.trechos:
            self.problemas.append('trechos_reclass.json sem alimentadores reconhecidos (esperado {AL: [ {trecho, classe, km, '
                                  'municipios, equipamento_inicio} ]})')

    # --- os_reclass.sqlite: vao (vão do site → trecho novo), trecho (os trechos novos), os (OS → trecho novo),
    #     os_trecho (OS de limpeza → todos os trechos dela). Tabelas e colunas descobertas pelo nome; lidas por alimentador.
    def _le_os(self, p):
        try:
            con = sqlite3.connect('file:%s?mode=ro' % p.replace('\\', '/'), uri=True)
        except Exception as e:
            self.problemas.append('os_reclass.sqlite não abre: %s' % e)
            return
        self.con = con
        cand = {'os': ('num', 'os_completa', 'os', 'num_os', 'numero_os', 'nr_os', 'numero', 'id_os'),
                'al': ('al', 'alimentador', 'alimentador_novo', 'cod_al', 'alim'),
                'tr': ('trecho', 'trecho_novo', 'trecho_argos', 'novo_trecho', 'trecho_reclass'),
                'cls': ('classe', 'classe_nova', 'cls', 'classe_argos', 'classe_reclass'),
                'cat': ('categoria', 'tipo', 'camada', 'origem', 'tipo_os'),
                'vao': ('vao', 'idx_vao', 'vao_idx'), 'de': ('de', 'p1', 'poste1', 'de_poste'),
                'para': ('para', 'p2', 'poste2', 'para_poste'), 'm': ('m', 'metros', 'comprimento'),
                'ini': ('inicio_chave', 'equipamento_inicio', 'inicio'), 'ini_t': ('inicio_tipo',),
                'ini_p': ('inicio_poste',), 'km': ('km',), 'pai': ('pai',), 'muns': ('municipios',),
                'mun': ('municipio',), 'tr_ant': ('trecho_ant', 'trecho_anterior')}
        self.tab = {}
        for (t,) in con.execute("select name from sqlite_master where type in ('table','view')"):
            cols = [r[1] for r in con.execute('pragma table_info("%s")' % t)]
            low = {c.lower(): c for c in cols}
            esc = {k: next((low[c] for c in v if c in low), None) for k, v in cand.items()}
            if not (esc['al'] and esc['tr']):
                continue
            n = con.execute('select count(*) from "%s"' % t).fetchone()[0]
            if esc['de'] and esc['para']:
                papel = 'vao'
            elif esc['os']:
                papel = 'os_trecho' if (esc['m'] and t.lower() != 'os') else 'os'
            elif esc['ini'] or esc['km']:
                papel = 'trecho'
            else:
                continue
            if papel not in self.tab or n > self.tab[papel][2]:
                self.tab[papel] = (t, esc, n)
        self.os_info = {k: {'tabela': v[0], 'linhas': v[2], 'colunas': {c: x for c, x in v[1].items() if x}}
                        for k, v in self.tab.items()}
        self.info['sqlite'] = self.os_info
        if 'vao' not in self.tab:
            self.problemas.append('os_reclass.sqlite sem tabela de vãos (al, de, para, trecho): os vãos saem dos inícios')
        if 'os' not in self.tab:
            self.problemas.append('os_reclass.sqlite sem tabela de OS (num, al, trecho): sem a conferência OS a OS')
        self._cache_os = {}

    def _sel(self, papel, campos, al):
        if not getattr(self, 'con', None) or papel not in self.tab:
            return []
        t, esc, n = self.tab[papel]
        sel = ', '.join('"%s"' % esc[c] if esc.get(c) else 'NULL' for c in campos)
        return self.con.execute('select %s from "%s" where "%s" = ?' % (sel, t, esc['al']), (al,)).fetchall()

    def vaos_de(self, al):
        """[(vao, de, para, trecho, classe, m)] do alimentador (vazio sem a tabela)."""
        return self._sel('vao', ('vao', 'de', 'para', 'tr', 'cls', 'm'), al)

    def trechos_de(self, al):
        out = []
        for nome, cls, km, ini, ini_t, ini_p, pai, muns in self._sel('trecho', ('tr', 'cls', 'km', 'ini', 'ini_t', 'ini_p', 'pai', 'muns'), al):
            out.append(normaliza_entrada({'trecho': nome, 'classe': cls, 'km': km,
                                          'inicio': {'chave': ini, 'tipo': ini_t, 'poste': ini_p}, 'municipios': muns}))
        return out

    def os_de(self, al):
        """num → {'tr', 'cls', 'cat', 'trs' (todos os trechos da OS, de os_trecho)} das OS do alimentador."""
        if al in self._cache_os:
            return self._cache_os[al]
        d = {}
        for num, tr, cls, cat in self._sel('os', ('os', 'tr', 'cls', 'cat'), al):
            if num is None:
                continue
            x = {'tr': tr, 'cls': (cls or (classe_de(tr) if tr else None)), 'cat': cat or '', 'trs': [tr] if tr else []}
            d[chave_os(num)] = x
        for num, tr, m in self._sel('os_trecho', ('os', 'tr', 'm'), al):
            x = d.setdefault(chave_os(num), {'tr': tr, 'cls': classe_de(tr), 'cat': '', 'trs': []})
            if tr and tr not in x['trs']:
                x['trs'].append(tr)
        self._cache_os = {al: d}
        return d

    def busca_os(self, completa, al):
        return self.os_de(al).get(chave_os(completa))


def chave_os(s):
    return re.sub(r'\s+', ' ', str(s).strip().upper())


def num_os(s):
    m = re.search(r'(\d{4,7})\s*/\s*(\d{4})', str(s))
    return ('%06d/%s' % (int(m.group(1)), m.group(2))) if m else None


def _pega(e, chaves):
    for k in chaves:
        if k in e and e[k] not in (None, '', []):
            return e[k]
    return None


def normaliza_entrada(e):
    nome = _pega(e, ('trecho', 'nome', 'name', 'id', 'codigo', 'trecho_novo'))
    cls = _pega(e, ('classe', 'cls', 'class', 'tipo_trecho', 'categoria'))
    nome = str(nome).strip() if nome is not None else ''
    cls = str(cls).strip().upper() if cls is not None else ''
    if cls in ('1', '2', '3'):
        cls = 'T' + cls
    if cls not in ('T1', 'T2', 'T3'):
        cls = classe_de(nome) if classe_de(nome) in ('T1', 'T2', 'T3') else cls
    km = _pega(e, ('km', 'ext_km', 'extensao_km', 'km_rede', 'comprimento_km'))
    if km is None:
        m = _pega(e, ('m', 'ext_m', 'extensao_m', 'comprimento_m', 'ext'))
        km = float(m) / 1000 if isinstance(m, (int, float)) else None
    ini = _pega(e, ('equipamento_inicio', 'equip_inicio', 'inicio_equipamento', 'equipamento_de_inicio', 'equipamento',
                    'chave_inicio', 'inicio_chave', 'inicio', 'ini', 'equip', 'inicio_equip'))
    eq, eq_tipo, poste, lonlat = None, None, None, None
    if isinstance(ini, dict):
        eq = _pega(ini, ('chave', 'nome', 'equipamento', 'codigo', 'id', 'name', 'Name'))
        eq_tipo = _pega(ini, ('tipo', 't', 'subcode'))
        poste = _pega(ini, ('poste', 'poste_inicio'))
        ll = _pega(ini, ('lonlat',))
        if isinstance(ll, (list, tuple)) and len(ll) >= 2:
            lonlat = (float(ll[0]), float(ll[1]))
        elif _pega(ini, ('lat',)) is not None and _pega(ini, ('lon',)) is not None:
            lonlat = (float(ini['lon']), float(ini['lat']))
    elif ini is not None:
        eq = ini
    eq_tipo = eq_tipo or _pega(e, ('tipo_equipamento', 'equipamento_tipo', 'inicio_tipo'))
    poste = poste or _pega(e, ('poste_inicio', 'inicio_poste'))
    if lonlat is None:
        ll = _pega(e, ('inicio_lonlat', 'lonlat_inicio', 'lonlat'))
        if isinstance(ll, (list, tuple)) and len(ll) >= 2:
            lonlat = (float(ll[0]), float(ll[1]))
        elif _pega(e, ('inicio_lat',)) is not None and _pega(e, ('inicio_lon',)) is not None:
            lonlat = (float(e['inicio_lon']), float(e['inicio_lat']))
    vaos = _pega(e, ('vaos_argos', 'vaos', 'ids_vaos', 'vaos_ids'))
    muns = _pega(e, ('municipios', 'muns', 'municipio'))
    return {'nome': nome, 'cls': cls, 'km': km, 'eq': str(eq).strip() if eq is not None else None,
            'eq_tipo': str(eq_tipo) if eq_tipo else None, 'poste': str(poste) if poste is not None else None,
            'lonlat': lonlat, 'vaos': [str(x) for x in vaos] if isinstance(vaos, list) else None, 'muns': muns}


# ======================================================================================================== rede do alimentador
class Rede:
    """Índice compacto de um alimentador (fica na memória para as camadas globais): vão → trecho antigo e novo."""

    def __init__(self, cod):
        self.cod = cod
        self.reclass = False
        self.a1, self.o1, self.a2, self.o2 = array('d'), array('d'), array('d'), array('d')
        self.velho, self.novo = array('i'), array('i')
        self.nomes_v, self.nomes_n, self.cls_n, self.pai_n = [], [], [], []
        self.m_n = []
        self.W = {}           # nome antigo → {novo: m}
        self.dom = {}         # nome antigo → novo com mais metros
        self.unico = {}       # nome antigo → novo (quando ≥ 99,5% dos metros vão para um só)
        self.grade = {}
        self.ok_nomes = set()
        self.nae_n, self.nae_n3 = {}, {}
        self.trafos = {}      # nome antigo → Counter(novo) (para as contagens de UC)

    CEL = 0.003

    def monta(self, V, velho_idx, novo_idx, nomes_v, nomes_n, cls_n, pai_n, reclass):
        self.reclass = reclass
        self.nomes_v, self.nomes_n, self.cls_n, self.pai_n = nomes_v, nomes_n, cls_n, pai_n
        m_n = [0.0] * len(nomes_n)
        W = collections.defaultdict(lambda: collections.defaultdict(float))
        for i, v in enumerate(V):
            self.a1.append(v[0]); self.o1.append(v[1]); self.a2.append(v[2]); self.o2.append(v[3])
            self.velho.append(velho_idx[i]); self.novo.append(novo_idx[i])
            ln = float(v[8] or 0) or 0.01
            m_n[novo_idx[i]] += ln
            W[nomes_v[velho_idx[i]]][nomes_n[novo_idx[i]]] += ln
            for c in {(int(v[0] // self.CEL), int(v[1] // self.CEL)), (int(v[2] // self.CEL), int(v[3] // self.CEL))}:
                self.grade.setdefault(c, []).append(i)
        self.m_n = m_n
        self.W = {k: dict(x) for k, x in W.items()}
        for o, d in self.W.items():
            tot = sum(d.values())
            n, m = max(d.items(), key=lambda kv: kv[1])
            self.dom[o] = n
            if m >= 0.995 * tot:
                self.unico[o] = n
        self.ok_nomes = set(nomes_n)
        self.idx_n = {n: k for k, n in enumerate(nomes_n)}
        self.idx_v = {n: k for k, n in enumerate(nomes_v)}

    def mais_perto(self, lat, lon, velho=None, raio=6):
        ci, cj = int(lat // self.CEL), int(lon // self.CEL)
        vk = self.idx_v.get(velho) if velho is not None else None
        melhor, melhor_q = None, None
        for r in range(raio + 1):
            cand = []
            for a in range(ci - r, ci + r + 1):
                for b in range(cj - r, cj + r + 1):
                    if max(abs(a - ci), abs(b - cj)) != r:
                        continue
                    cand.extend(self.grade.get((a, b), ()))
            for i in cand:
                d = dist_ponto_seg(lat, lon, self.a1[i], self.o1[i], self.a2[i], self.o2[i])
                if vk is not None and self.velho[i] == vk:
                    if melhor_q is None or d < melhor_q[0]:
                        melhor_q = (d, i)
                if melhor is None or d < melhor[0]:
                    melhor = (d, i)
            if melhor_q is not None and r >= 1:
                return melhor_q[1]
            if vk is None and melhor is not None and r >= 1:
                return melhor[1]
        if melhor_q is not None:
            return melhor_q[1]
        return melhor[1] if melhor else None

    def resolve(self, velho, lat=None, lon=None):
        """Nome antigo (+ posição) → nome novo. Sem reclassificação, ou texto que não é nome de trecho: devolve o mesmo.
        Nome antigo inteiro num trecho novo só: esse. Repartido: o vão mais perto do ponto (entre os do trecho antigo)."""
        if not self.reclass:
            return velho
        if velho in self.unico:
            return self.unico[velho]
        conhecido = velho in self.W
        if not conhecido and not RE_TR.match(str(velho)):
            return velho
        if lat is not None and lon is not None:
            i = self.mais_perto(lat, lon, velho if conhecido else None)
            if i is not None:
                return self.nomes_n[self.novo[i]]
        return self.dom.get(velho, velho)

    def resolve_ponto(self, lat, lon):
        if not self.reclass:
            return None
        i = self.mais_perto(lat, lon)
        return self.nomes_n[self.novo[i]] if i is not None else None

    def cls(self, nome):
        return classe_de(nome)


class Arvore:
    """A rede do alimentador (window.D de alimentadores/<AL>/dados.js) como árvore de vãos, a partir do DJ."""

    def __init__(self, cod, D, chaves, eqs_ativos):
        self.cod, self.D = cod, D
        V = self.V = D['vaos']
        n = len(V)
        entra = {}
        for i, v in enumerate(V):
            entra[v[7]] = i
        self.pai = [entra.get(v[6], -1) for v in V]
        for i in range(n):
            if self.pai[i] == i:
                self.pai[i] = -1
        self.filhos_no = collections.defaultdict(list)
        for i, v in enumerate(V):
            self.filhos_no[v[6]].append(i)
        self.raizes = [i for i in range(n) if self.pai[i] == -1]
        ordem, visto = [], [False] * n
        fila = collections.deque(self.raizes)
        for i in self.raizes:
            visto[i] = True
        while fila:
            i = fila.popleft()
            ordem.append(i)
            for j in self.filhos_no.get(V[i][7], ()):
                if not visto[j]:
                    visto[j] = True
                    fila.append(j)
        for i in range(n):                      # (ciclo ou pedaço solto: entra como raiz)
            if not visto[i]:
                self.pai[i] = -1
                ordem.append(i)
                self.raizes.append(i)
        self.ordem = ordem
        self.dfim = [0.0] * n
        for i in ordem:
            p = self.pai[i]
            self.dfim[i] = (self.dfim[p] if p >= 0 else 0.0) + float(V[i][8] or 0)
        self.no = {}
        for v in V:
            self.no.setdefault(v[6], (v[0], v[1]))
            self.no.setdefault(v[7], (v[2], v[3]))
        self.grade_no = collections.defaultdict(list)
        for k, (la, lo) in self.no.items():
            self.grade_no[(round(la * 1000), round(lo * 1000))].append(k)
        # equipamentos: nome → (lat, lon, tipo, poste)
        eq = {}
        for t in D['trechos']:
            if t.get('inicio'):
                eq[str(t['inicio'])] = (t.get('inicio_lat'), t.get('inicio_lon'), t.get('inicio_tipo'), t.get('inicio_poste'))
        for f in D.get('principais', []) or []:
            eq.setdefault(str(f['nome']), (f.get('lat'), f.get('lon'), f.get('t'), f.get('poste')))
        for f in D.get('fusiveis', []) or []:
            eq.setdefault(str(f['nome']), (f.get('lat'), f.get('lon'), f.get('t'), None))
        for c in chaves or []:
            if isinstance(c, list) and len(c) >= 4:
                eq.setdefault(str(c[0]), (c[2], c[3], c[1], None))
        for c in eqs_ativos or []:
            if isinstance(c, list) and len(c) >= 4:
                eq.setdefault(str(c[0]), (c[2], c[3], c[1], None))
        self.eq = eq
        self.ini_velho = {str(t.get('inicio')): k for k, t in enumerate(D['trechos']) if t.get('inicio')}
        self.amostra = None        # vão → classe pelo estado_reclass (só quando precisa)

    # nó mais perto de um ponto (até tol metros)
    def no_perto(self, lat, lon, tol=8.0):
        melhor = (1e18, None)
        ci, cj = round(lat * 1000), round(lon * 1000)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for k in self.grade_no.get((ci + a, cj + b), ()):
                    q = self.no[k]
                    d = dist_m(lat, lon, q[0], q[1])
                    if d < melhor[0]:
                        melhor = (d, k)
        return melhor[1] if melhor[0] <= tol else None

    def acha_eq(self, nome):
        if nome is None:
            return None, None
        s = str(nome).strip()
        if s in self.eq:
            return s, self.eq[s]
        for tok in re.findall(r'\d{8,}', s):
            if tok in self.eq:
                return tok, self.eq[tok]
        return None, None

    def seeds_de(self, e):
        """Os vãos onde o trecho novo começa. → (lista, como, ambíguo)"""
        V = self.V
        if e.get('vaos'):
            ids = {str(v[5]): i for i, v in enumerate(V)}
            s = [ids[x] for x in e['vaos'] if x in ids]
            if s:
                s_set = set(s)
                return [i for i in s if self.pai[i] not in s_set or self.pai[i] < 0], 'lista de vãos', False
        eqn = e.get('eq')
        if eqn and re.match(r'^\s*(DJ|SE)\b', str(eqn), re.I):
            return list(self.raizes), 'DJ', False
        nome, info = self.acha_eq(eqn)
        if nome is not None and nome in self.ini_velho:
            k = self.ini_velho[nome]
            t = self.D['trechos'][k]
            s = [i for i in self.filhos_no.get(t.get('inicio_poste'), ()) if V[i][4] == k]
            if s:
                return s, 'equipamento (início de trecho anterior)', False
        no = None
        if e.get('poste') and e['poste'] in self.filhos_no:
            no, como = e['poste'], 'poste'
        elif info is not None and info[3] and info[3] in self.filhos_no:
            no, como = info[3], 'equipamento (poste)'
        elif info is not None and info[0] is not None:
            no, como = self.no_perto(float(info[0]), float(info[1])), 'equipamento (posição)'
        if no is None and e.get('lonlat'):
            no, como = self.no_perto(e['lonlat'][1], e['lonlat'][0], 15.0), 'coordenada de início'
        if no is None:
            return [], 'início não achado (%s)' % (eqn or e.get('poste') or e.get('lonlat') or 'sem equipamento'), False
        filhos = list(self.filhos_no.get(no, ()))
        if not filhos:
            return [], 'início numa ponta de linha (%s)' % (eqn or no), False
        if len(filhos) == 1:
            return filhos, como, False
        if self.amostra is not None:
            boa = [i for i in filhos if self.classe_abaixo(i) == e['cls']]
            if boa and len(boa) < len(filhos):
                return boa, como + ' + classe do estado_reclass', False
        return filhos, como + ' (derivação: todos os ramos)', True

    def classe_abaixo(self, i, ate_m=300.0):
        votos = collections.Counter()
        fila, andou = [i], 0.0
        while fila and andou < ate_m:
            j = fila.pop(0)
            c = self.amostra(j)
            if c:
                votos[c] += float(self.V[j][8] or 1)
            andou += float(self.V[j][8] or 0)
            fila.extend(self.filhos_no.get(self.V[j][7], ()))
        return votos.most_common(1)[0][0] if votos else None

    def por_inicios(self, entradas):
        """Atribuição pelos equipamentos de início do trechos_reclass.json: cada trecho começa no seu início e vai até os
        inícios dos outros (a mesma regra que reproduz 100% os trechos atuais a partir dos inícios deles)."""
        n = len(self.V)
        seed, status, conflito = {}, [], 0
        raiz_k = None
        for k, e in enumerate(entradas):
            s, como, amb = self.seeds_de(e)
            if como == 'DJ':
                raiz_k = k if raiz_k is None else raiz_k
            ok = 0
            for i in s:
                if i in seed:
                    conflito += 1
                    continue
                seed[i] = k
                ok += 1
            status.append({'como': como, 'seeds': ok, 'ambiguo': amb})
        if raiz_k is None:
            for k, e in enumerate(entradas):
                if any(seed.get(i) == k for i in self.raizes):
                    raiz_k = k
                    break
        if raiz_k is None:
            raiz_k = next((k for k, e in enumerate(entradas) if e['cls'] == 'T1'), 0)
        for i in self.raizes:
            seed.setdefault(i, raiz_k)
        atrib = [0] * n
        for i in self.ordem:
            p = self.pai[i]
            atrib[i] = seed[i] if i in seed else (atrib[p] if p >= 0 else raiz_k)
        return atrib, status, conflito

    def por_geometria(self, amostra_fn):
        """Sem trechos_reclass para o alimentador: classe de cada vão pelo desenho do estado_reclass.txt (o vão mais perto),
        alisada na árvore (a classe só cresce descendo: T1 → T2 → T3; programação dinâmica que erra o mínimo de metros);
        os trechos são cortados onde a classe muda e nos inícios dos trechos anteriores (as proteções: religador no T2,
        fusível no T3). Nomes: T1, T2-A…, T3-A… em ordem de distância do DJ."""
        V, n = self.V, len(self.V)
        amos = [amostra_fn(i) for i in range(n)]
        num = {'T1': 1, 'T2': 2, 'T3': 3}
        custo = [[0.0, 0.0, 0.0] for _ in range(n)]
        for i in reversed(self.ordem):
            ln = float(V[i][8] or 0.01)
            a = num.get(amos[i])
            for c in range(3):
                custo[i][c] += 0.0 if a is None or a == c + 1 else ln
            p = self.pai[i]
            if p >= 0:
                for c in range(3):
                    custo[p][c] += min(custo[i][c:])
        cls = [0] * n
        for i in self.ordem:
            p = self.pai[i]
            c0 = cls[p] if p >= 0 else 0
            cls[i] = min(range(c0, 3), key=lambda c: custo[i][c])
        velho = [v[4] for v in V]
        inicio = {}
        grupos = []
        atrib = [0] * n
        for i in self.ordem:
            p = self.pai[i]
            novo = p < 0 or cls[i] != cls[p] or (velho[i] != velho[p] and cls[i] > 0)
            if p < 0 and grupos:
                novo = cls[i] != 0
                if not novo:
                    atrib[i] = 0
                    continue
            if novo:
                grupos.append({'cls': 'T%d' % (cls[i] + 1), 'seed': i, 'd': self.dfim[i] - float(V[i][8] or 0)})
                atrib[i] = len(grupos) - 1
            else:
                atrib[i] = atrib[p]
        # nomes: um T1 (o da raiz; os outros T1 viram T1-B, T1-C...), T2-A..., T3-A... pela distância do DJ
        por = collections.defaultdict(list)
        for k, g in enumerate(grupos):
            por[g['cls']].append(k)
        nomes = [None] * len(grupos)
        for c, ks in por.items():
            ks.sort(key=lambda k: grupos[k]['d'])
            for j, k in enumerate(ks):
                nomes[k] = ('T1' if j == 0 else 'T1-' + letras(j)) if c == 'T1' else '%s-%s' % (c, letras(j))
        entradas = [{'nome': nomes[k], 'cls': g['cls'], 'eq': None, 'km': None, 'muns': None} for k, g in enumerate(grupos)]
        return atrib, entradas, {'vaos_com_amostra': sum(1 for a in amos if a), 'vaos': n}


# ======================================================================================================== trechos novos
def monta_trechos(arv, atrib, entradas):
    """Lista de trechos no formato de dados.js (window.D.trechos) e o índice novo de cada vão."""
    D, V = arv.D, arv.V
    usados = sorted(set(atrib))
    seed_de = {}
    for i in arv.ordem:
        k = atrib[i]
        p = arv.pai[i]
        if k not in seed_de and (p < 0 or atrib[p] != k):
            seed_de[k] = i
    for k in usados:
        seed_de.setdefault(k, next(i for i in arv.ordem if atrib[i] == k))
    dist0 = {k: arv.dfim[seed_de[k]] - float(V[seed_de[k]][8] or 0) for k in usados}
    num = {'T1': 1, 'T2': 2, 'T3': 3}
    ordem_k = sorted(usados, key=lambda k: (num.get(entradas[k]['cls'], 9), dist0[k], entradas[k]['nome']))
    novo_de = {k: j for j, k in enumerate(ordem_k)}
    novo_idx = [novo_de[atrib[i]] for i in range(len(V))]
    nomes = [entradas[k]['nome'] for k in ordem_k]
    cls = [entradas[k]['cls'] for k in ordem_k]
    vaos_de = collections.defaultdict(list)
    for i in arv.ordem:
        vaos_de[novo_idx[i]].append(i)
    pai_n = []
    for j, k in enumerate(ordem_k):
        p = arv.pai[seed_de[k]]
        pai_n.append(novo_idx[p] if p >= 0 else -1)
    velhos = D['trechos']
    principais = {str(f.get('poste')): f for f in D.get('principais', []) or [] if f.get('poste')}
    inicios = {}
    for j, k in enumerate(ordem_k):
        inicios[V[seed_de[k]][6]] = j
    trechos = []
    for j, k in enumerate(ordem_k):
        e = entradas[k]
        s = seed_de[k]
        no_ini = V[s][6]
        la, lo = arv.no.get(no_ini, (V[s][0], V[s][1]))
        nome_eq, info = arv.acha_eq(e.get('eq'))
        if pai_n[j] < 0:
            ini, ini_t = 'DJ %s' % arv.cod, 'DJ'
            for t in velhos:
                if t.get('inicio_tipo') == 'DJ':
                    ini = t.get('inicio') or ini
        elif nome_eq:
            ini, ini_t = nome_eq, (info[2] if info else None) or e.get('eq_tipo') or ''
        else:
            vk = V[s][4]
            tv = velhos[vk] if vk < len(velhos) else {}
            if tv.get('inicio_poste') == no_ini and tv.get('inicio'):
                ini, ini_t = tv['inicio'], tv.get('inicio_tipo') or ''
            elif no_ini in principais:
                ini, ini_t = principais[no_ini]['nome'], principais[no_ini].get('t') or ''
            else:
                ini, ini_t = (e.get('eq') or 'poste %s' % no_ini), (e.get('eq_tipo') or 'poste')
        meus = vaos_de[j]
        meu_set = set(meus)
        ext = sum(float(V[i][8] or 0) for i in meus)
        # linha principal: do início, a cada derivação o ramo que vai mais longe
        alcance = {}
        for i in reversed(meus):
            fil = [c for c in arv.filhos_no.get(V[i][7], ()) if c in meu_set]
            alcance[i] = max([alcance[c] for c in fil], default=arv.dfim[i])
        cam, i = [], s
        while True:
            cam.append(i)
            fil = [c for c in arv.filhos_no.get(V[i][7], ()) if c in meu_set]
            if not fil:
                break
            i = max(fil, key=lambda c: alcance[c])
        fim_no = V[cam[-1]][7]
        fora = [c for c in arv.filhos_no.get(fim_no, ()) if c not in meu_set]
        if fora:
            fim = []
            for c in fora:
                tj = novo_idx[c]
                fim.append(trechos_ini_nome(tj, ordem_k, entradas, arv, V, seed_de, velhos))
        else:
            fim = ['fim de linha · poste %s' % fim_no]
        fla, flo = arv.no.get(fim_no, (V[cam[-1]][2], V[cam[-1]][3]))
        # rótulo: no meio da linha principal
        tot, meio, rot = sum(float(V[i][8] or 0) for i in cam), 0.0, None
        for i in cam:
            meio += float(V[i][8] or 0)
            if meio >= tot / 2:
                rot = [round((V[i][0] + V[i][2]) / 2, 7), round((V[i][1] + V[i][3]) / 2, 7)]
                break
        rot = rot or [la, lo]
        passa = [principais[V[i][6]]['nome'] for i in meus if V[i][6] in principais and V[i][6] not in inicios]
        # fases: pelas dos trechos anteriores, na proporção dos metros
        fases = collections.defaultdict(float)
        fase_m = collections.defaultdict(float)
        por_velho = collections.defaultdict(float)
        for i in meus:
            por_velho[V[i][4]] += float(V[i][8] or 0)
        for vk, m in por_velho.items():
            tv = velhos[vk] if vk < len(velhos) else {}
            ev = float(tv.get('ext') or 0) or 1.0
            for f, mf in (tv.get('fases') or {}).items():
                fases[f] += mf * m / ev
            if tv.get('fase'):
                fase_m[tv['fase']] += m
        t = {'nome': e['nome'], 'zona': num.get(e['cls'], 3), 'tipo': TIPO_DA_CLASSE.get(e['cls'], 'fusivel'),
             'inicio': ini, 'inicio_tipo': ini_t, 'inicio_poste': no_ini, 'inicio_lat': la, 'inicio_lon': lo,
             'dist_inicio': int(round(dist0[k])), 'passa': passa, 'pai': nomes[pai_n[j]] if pai_n[j] >= 0 else None,
             'ext': round(ext, 1), 'qtd': len(meus), 'fim': fim, 'derivacoes': [], 'tronco': e['cls'] == 'T1',
             'fim_pts': [[fla, flo]], 'rotulo': rot,
             'fase': max(fase_m.items(), key=lambda kv: kv[1])[0] if fase_m else 'trifásico',
             'fases': {f: round(m, 1) for f, m in fases.items() if m > 0.05}}
        trechos.append(t)
    for j, t in enumerate(trechos):
        if pai_n[j] >= 0:
            trechos[pai_n[j]]['derivacoes'].append(t['nome'])
    return trechos, novo_idx, nomes, cls, pai_n


def trechos_ini_nome(tj, ordem_k, entradas, arv, V, seed_de, velhos):
    k = ordem_k[tj]
    nome_eq, _ = arv.acha_eq(entradas[k].get('eq'))
    if nome_eq:
        return nome_eq
    s = seed_de[k]
    vk = V[s][4]
    tv = velhos[vk] if vk < len(velhos) else {}
    if tv.get('inicio_poste') == V[s][6] and tv.get('inicio'):
        return tv['inicio']
    return entradas[k]['nome']


# ======================================================================================================== remapeamento genérico
def remapeia_linhas(obj, redes, al_ctx=None, cont=None):
    """Percorre listas/dicts trocando nomes de trecho antigos pelos novos:
       - linha (lista) com um código de alimentador (ou o do contexto), nomes de trecho e um par lat/lon;
       - dict com 'trecho' (e 'alimentador'/'al', 'lat'/'lon' ou 'lonlat'); 'cls'/'classe' ao lado segue o trecho novo."""
    cont = cont if cont is not None else collections.Counter()
    if isinstance(obj, dict):
        al = obj.get('al') or obj.get('alimentador') or al_ctx
        al = al if isinstance(al, str) and RE_AL.match(al) else al_ctx
        for chave in ('trecho', 'tr'):
            if isinstance(obj.get(chave), str) and al in redes and redes[al].reclass and RE_TR_COMP.match(obj[chave]):
                ll = None
                if isinstance(obj.get('lat'), (int, float)) and isinstance(obj.get('lon'), (int, float)):
                    ll = (obj['lat'], obj['lon'])
                elif isinstance(obj.get('lonlat'), list) and len(obj['lonlat']) >= 2:
                    ll = (obj['lonlat'][1], obj['lonlat'][0])
                elif isinstance(obj.get('ll'), list) and len(obj['ll']) >= 2:
                    ll = (obj['ll'][0], obj['ll'][1])
                novo = troca_texto(obj[chave], redes[al], ll)
                cont['trocados' if novo != obj[chave] else 'iguais'] += 1
                obj[chave] = novo
                for c in ('cls', 'classe'):
                    if isinstance(obj.get(c), str) and obj[c] in ('T1', 'T2', 'T3') and RE_TR.match(novo):
                        obj[c] = classe_de(novo)
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                remapeia_linhas(v, redes, k if isinstance(k, str) and RE_AL.match(k) else al, cont)
        return cont
    if isinstance(obj, list):
        if obj and all(not isinstance(x, (dict, list)) for x in obj):
            al = next((x for x in obj if isinstance(x, str) and RE_AL.match(x)), al_ctx)
            if al in redes and redes[al].reclass:
                ll = None
                for i, x in enumerate(obj):
                    if isinstance(x, str) and RE_TR_COMP.match(x):
                        if ll is None:
                            ll = coords_de_linha(obj) or False
                        novo = troca_texto(x, redes[al], ll or None)
                        cont['trocados' if novo != x else 'iguais'] += 1
                        obj[i] = novo
            return cont
        for x in obj:
            if isinstance(x, (dict, list)):
                remapeia_linhas(x, redes, al_ctx, cont)
    return cont


def troca_texto(s, rede, ll):
    """'T3-A' / 'no T3-A' / 'T2-A, T3-AE' / 'T2-F / T2-D' → os nomes novos (sem repetir)."""
    lat, lon = (ll if ll else (None, None))
    vistos = []

    def um(m):
        n = rede.resolve(m.group(0), lat, lon)
        return n

    pref = 'no ' if s.startswith('no ') else ''
    corpo = s[len(pref):]
    sep = ' / ' if ' / ' in corpo else (', ' if ', ' in corpo else None)
    partes = corpo.split(sep) if sep else [corpo]
    for p in partes:
        n = RE_TR_TOK.sub(um, p)
        if n not in vistos:
            vistos.append(n)
    return pref + (sep or '').join(vistos)


# ======================================================================================================== camadas faixa / nae
def le_camada(txt, geo_col):
    """faixa.txt / nae.txt → (cabeçalhos, linhas antes do 1º A, blocos [(cod, linhas)]); cada linha: [colunas, geo]
    com geo = ('pt', [pts]) | ('ls', [[pts]...]) | None (pontos em inteiros 1e-4, já absolutos)."""
    dec = Decodificador()
    cab, pre, blocos = [], [], []
    atual = None
    for ln in txt.split('\n'):
        if not ln:
            continue
        if ln[0] == '#':
            cab.append(ln)
            continue
        cl = ln.split('\t')
        geo = None
        gc = geo_col.get(cl[0])
        if gc is not None and gc < len(cl):
            g = cl[gc]
            if g.startswith('!'):
                geo = ('pt', dec.linha(g[1:]))
            else:
                geo = ('ls', dec.linhas(g))
        if cl[0] == 'A':
            atual = (cl[1], [])
            blocos.append(atual)
            continue
        if atual is None:
            pre.append([cl, geo])
        else:
            atual[1].append([cl, geo])
    return cab, pre, blocos


def escreve_camada(cab, pre, blocos, geo_col):
    enc = Codificador()
    out = list(cab)

    def linha(cl, geo):
        cl = list(cl)
        gc = geo_col.get(cl[0])
        if gc is not None and geo is not None:
            while len(cl) <= gc:
                cl.append('')
            if geo[0] == 'pt':
                cl[gc] = '!' + enc.linha(geo[1][:1])
            else:
                cl[gc] = enc.linhas(geo[1])
        return '\t'.join(str(x) for x in cl)

    for cl, geo in pre:
        out.append(linha(cl, geo))
    for cod, rows in blocos:
        out.append('A\t' + cod)
        for cl, geo in rows:
            out.append(linha(cl, geo))
    return '\n'.join(out) + '\n'


def parte_linhas(ls, velho, rede):
    """Corta as polylines (inteiros 1e-4) onde o trecho novo muda. → {novo: [linhas]}, {novo: metros}"""
    por, mets = collections.defaultdict(list), collections.defaultdict(float)
    for pts in ls:
        if len(pts) < 2:
            if pts:
                n = rede.resolve(velho, pts[0][0] / 1e4, pts[0][1] / 1e4)
                por[n].append(list(pts))
            continue
        nos = [rede.resolve(velho, a / 1e4, b / 1e4) for a, b in pts]
        atual, cur = [pts[0]], nos[0]
        for k in range(1, len(pts)):
            if nos[k] == cur:
                atual.append(pts[k])
                continue
            meio = ((pts[k - 1][0] + pts[k][0]) // 2, (pts[k - 1][1] + pts[k][1]) // 2)
            atual.append(meio)
            por[cur].append(atual)
            mets[cur] += comprimento(atual, 1e4)
            atual, cur = [meio, pts[k]], nos[k]
        por[cur].append(atual)
        mets[cur] += comprimento(atual, 1e4)
    return por, mets


def sit_de(ult, prazo, hoje):
    if not ult:
        return 3
    try:
        venc = '%04d%s' % (int(ult[:4]) + prazo, ult[4:10])
        lim = '%04d%s' % (int(hoje[:4]) + 1, hoje[4:10])
    except ValueError:
        return 3
    return 2 if venc < hoje else 1 if venc <= lim else 0


def refaz_bloco_faixa(rows, rede, classes, hoje, prazos):
    """Reagrupa as linhas T (trecho), P (pedaço com os anos das OS) e O (OS) de um alimentador nos trechos NOVOS."""
    grupos, orows, outros = [], [], []
    for cl, geo in rows:
        if cl[0] == 'T':
            grupos.append([cl, geo, []])
        elif cl[0] == 'P' and grupos:
            grupos[-1][2].append([cl, geo])
        elif cl[0] == 'O':
            orows.append(cl)
        else:
            outros.append([cl, geo])
    novos = collections.OrderedDict()

    def nt(nome):
        if nome not in novos:
            novos[nome] = {'ls': [], 'pt': None, 'm': 0.0, 'pec': [], 'ults': []}
        return novos[nome]

    for cl, geo, pecas in grupos:
        velho, m_total = cl[1], float(cl[5] or 0)
        ult = cl[4] if len(cl) > 4 else ''
        if geo and geo[0] == 'pt':
            pts = geo[1]
            n = rede.resolve(velho, pts[0][0] / 1e4, pts[0][1] / 1e4) if pts else rede.dom.get(velho, velho)
            x = nt(n)
            x['pt'] = x['pt'] or pts[:1]
            x['m'] += m_total
            x['ults'].append(ult)
            continue
        por, mets = parte_linhas(geo[1] if geo else [], velho, rede)
        tot = sum(mets.values())
        if not por:
            x = nt(rede.dom.get(velho, velho))
            x['m'] += m_total
        for n, ls in por.items():
            x = nt(n)
            x['ls'].extend(ls)
            x['m'] += m_total * (mets[n] / tot if tot > 0 else 1.0 / len(por))
        for pcl, pgeo in pecas:
            pm = float(pcl[3] or 0)
            ppor, pmets = parte_linhas(pgeo[1] if pgeo else [], velho, rede)
            ptot = sum(pmets.values())
            for n, ls in ppor.items():
                x = nt(n)
                frac = pmets[n] / ptot if ptot > 0 else 1.0 / len(ppor)
                x['pec'].append([pcl[1], pcl[2], pm * frac, ls])
                if pcl[1] and ult and ult[:4] in pcl[1].split(','):
                    x['ults'].append(ult)
            if not ppor:
                x = nt(rede.dom.get(velho, velho))
                x['pec'].append([pcl[1], pcl[2], pm, []])
        if not pecas and ult:
            for n in por:
                novos[n]['ults'].append(ult)
    # ordem: a do dados.js novo (T1, T2-A…, T3-A…)
    idx = rede.idx_n if rede.reclass else {}
    nomes = sorted(novos, key=lambda n: (idx.get(n, 10 ** 6), n))
    saida, mnovo = [], {}
    for n in nomes:
        c = classe_de(n)
        if c not in classes:
            continue
        x = novos[n]
        pz = prazos.get(c, 4)
        ult = max(x['ults']) if x['ults'] else ''
        m = int(round(x['m']))
        mnovo[n] = m
        geo = ('pt', x['pt']) if (x['pt'] and not x['ls']) else ('ls', x['ls'])
        saida.append([['T', n, c, str(sit_de(ult, pz, hoje)), ult, str(m), str(pz), ''], geo])
        for anos, mk, pm, ls in x['pec']:
            saida.append([['P', anos, mk, str(int(round(pm))), ''], ('ls', ls)])
    # OS: os trechos que elas citam, nos nomes novos
    for cl in orows:
        cl = list(cl)
        while len(cl) < 10:
            cl.append('')
        try:
            ll = (float(cl[1]), float(cl[2]))
        except ValueError:
            ll = None
        trs = troca_texto(cl[7], rede, ll) if cl[7] and RE_TR_COMP.match(cl[7]) else cl[7]
        lista = [t for t in trs.split(' / ') if t]
        if not any(classe_de(t) in classes for t in lista) and lista:
            continue
        cl[7] = trs
        total = sum(mnovo.get(t, 0) for t in lista)
        if total:
            cl[9] = str(total)
            try:
                cl[8] = str(min(int(float(cl[8] or 0)), total))
            except ValueError:
                pass
        saida.append([cl, None])
    return outros + saida, mnovo


def corta_celulas(pts, cel):
    """Corta a polyline (lat, lon) exatamente na divisa das células (i = floor(lon/cel), j = floor(lat/cel)).
    → [((i, j), pedaço)]"""
    if len(pts) < 2:
        return []
    cel_de = lambda p: (math.floor(p[1] / cel), math.floor(p[0] / cel))
    out, atual = [], [pts[0]]
    c = cel_de(pts[0])
    for p in pts[1:]:
        q = atual[-1]
        voltas = 0
        while cel_de(p) != c and voltas < 64:
            voltas += 1
            i, j = c
            ts = []
            dlo, dla = p[1] - q[1], p[0] - q[0]
            if dlo > 0:
                ts.append(((i + 1) * cel - q[1]) / dlo)
            elif dlo < 0:
                ts.append((i * cel - q[1]) / dlo)
            if dla > 0:
                ts.append(((j + 1) * cel - q[0]) / dla)
            elif dla < 0:
                ts.append((j * cel - q[0]) / dla)
            ts = [t for t in ts if t >= 0]
            if not ts:
                break
            t = min(min(ts), 1.0)
            x = (q[0] + t * dla, q[1] + t * dlo)
            atual.append(x)
            if len(atual) > 1:
                out.append((c, atual))
            # a célula seguinte: a do ponto um tiquinho adiante
            eps = 1e-9
            c = cel_de((x[0] + eps * (1 if dla > 0 else -1 if dla < 0 else 0), x[1] + eps * (1 if dlo > 0 else -1 if dlo < 0 else 0)))
            atual = [x]
            q = x
        atual.append(p)
    if len(atual) > 1:
        out.append((c, atual))
    return out


# ======================================================================================================== montador
class Montador:
    def __init__(self, args):
        self.a = args
        self.O = os.path.abspath(args.origem)
        self.Dst = os.path.abspath(args.destino)
        self.S_O = os.path.join(self.O, 'site')
        self.S_D = os.path.join(self.Dst, 'site')
        self.gerados = set()
        self.redes = {}
        self.t3_cadeias = {}

    # ---------------------------------------------------------------- 1. cópia
    def excluido(self, rel):
        r = rel.replace('\\', '/')
        partes = r.split('/')
        if any(p.lower().startswith('_backup_') or p == '__pycache__' or p == '.git' for p in partes):
            return True
        if '.antes_gis' in partes[-1] or partes[-1].endswith('.tmp_versao'):
            return True
        if r == 'gis/reclass' or r.startswith('gis/reclass/'):
            return True
        if r == 'gis/versao' or r.startswith('gis/versao/'):
            return True
        # da reclassificação, só as regras e relatórios (o sqlite de ~240 MB e os prints não servem à cópia)
        if r.startswith('gis/reclass_v2/') and (r.endswith(('.sqlite', '.sqlite-journal', '.png')) or
                                                '/prints' in r or r.endswith('mapa_conferencia.html')):
            return True
        if r == '_versao' or r.startswith('_versao/'):
            return True
        if r.startswith('site/dados/tiles/_novo'):         # (pasta de trabalho do gis/gera_tiles.py)
            return True
        for pad in self.a.excluir or []:
            pad = pad.replace(os.sep, '/').strip('/')
            if r == pad or r.startswith(pad + '/') or fnmatch.fnmatch(r, pad):
                return True
        return False

    def copia(self):
        LOG('1. Cópia: %s → %s' % (self.O, self.Dst))
        if os.path.normcase(self.Dst).startswith(os.path.normcase(self.O + os.sep)):
            raise SystemExit('O destino não pode ficar dentro da origem.')
        n = novos = iguais = 0
        tam = 0
        vistos = set()
        exc = collections.Counter()
        for raiz, dirs, arqs in os.walk(self.O):
            rel_r = os.path.relpath(raiz, self.O)
            rel_r = '' if rel_r == '.' else rel_r
            for d in list(dirs):
                if self.excluido(os.path.join(rel_r, d)):
                    exc[os.path.join(rel_r, d).replace('\\', '/')] += 1
                    dirs.remove(d)
            for f in arqs:
                rel = os.path.join(rel_r, f)
                if self.excluido(rel):
                    exc['*.antes_gis* e temporários'] += 1
                    continue
                src, dst = os.path.join(self.O, rel), os.path.join(self.Dst, rel)
                vistos.add(os.path.normcase(rel))
                n += 1
                st = os.stat(src)
                tam += st.st_size
                try:
                    sd = os.stat(dst)
                    if sd.st_size == st.st_size and int(sd.st_mtime) == int(st.st_mtime):
                        iguais += 1
                        continue
                except FileNotFoundError:
                    pass
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                novos += 1
                if novos % 1000 == 0:
                    LOG('   … %d arquivos copiados' % novos)
        # o que sobrou no destino e não existe mais na origem (menos o que o montador gera)
        apagados = 0
        if os.path.isdir(self.Dst):
            for raiz, dirs, arqs in os.walk(self.Dst):
                rel_r = os.path.relpath(raiz, self.Dst)
                rel_r = '' if rel_r == '.' else rel_r
                if rel_r.replace('\\', '/').split('/')[0] == '_versao':
                    continue
                for f in arqs:
                    rel = os.path.normcase(os.path.join(rel_r, f))
                    if rel not in vistos and rel not in GERADOS_FIXOS:
                        os.remove(os.path.join(raiz, f))
                        apagados += 1
        REL['copia'] = {'arquivos': n, 'copiados_agora': novos, 'ja_iguais': iguais, 'apagados_do_destino': apagados,
                        'MB': round(tam / 1e6, 1), 'excluidos': dict(exc)}
        LOG('   %d arquivos (%.0f MB): %d copiados agora, %d já iguais, %d apagados do destino; excluídos: %s'
            % (n, tam / 1e6, novos, iguais, apagados, dict(exc)))

    # ---------------------------------------------------------------- 2. nome no alto das páginas
    def nome(self):
        LOG('2. Nome: "ARGOS VERSÃO MANUTENÇÃO" nos cabeçalhos, títulos e manifesto')
        css = ('<style id="versao-css">.versao-tag{color:#f59e0b!important;font-weight:700!important;'
               'letter-spacing:.3em!important}</style>')
        regras = [
            # <header class="cab"><h1><b>ARGOS</b> <span>MANUTENÇÃO</span> → ARGOS / VERSÃO / MANUTENÇÃO
            ('cabecalho <b>ARGOS</b> <span>', re.compile(r'(<b>\s*ARGOS\s*</b>)(\s*)(<span(?![^>]*versao-tag))'),
             r'\1\2<span class="versao-tag">VERSÃO</span>\2\3'),
            # logo da central: ARGOS<span>MANUTENÇÃO</span>
            ('logo ARGOS<span>', re.compile(r'(class="logo"[^>]*>\s*ARGOS\s*)(<span(?![^>]*versao-tag))'),
             r'\1<span class="versao-tag">VERSÃO</span>\2'),
            ('<title>ARGOS…', re.compile(r'<title>\s*ARGOS(?! VERSÃO)'), '<title>ARGOS VERSÃO'),
            ('meta título do app', re.compile(r'((?:apple-mobile-web-app-title|application-name)"\s+content=")ARGOS(?! VERSÃO)'),
             r'\1ARGOS VERSÃO'),
            ('texto "ARGOS Manutenção"', re.compile(r'ARGOS(?! VERSÃO)(\s+)(Manutenção|MANUTENÇÃO)'), r'ARGOS VERSÃO\1\2'),
        ]
        cont = collections.Counter()
        por_arq = {}
        for raiz, dirs, arqs in os.walk(self.S_D):
            for f in arqs:
                if not f.endswith(('.html', '.webmanifest', '.js')) and f != 'manifesto.json':
                    continue
                if f.endswith('.js') and not (raiz.endswith('central') or os.path.basename(raiz) in ('assets', 'apresentacao')):
                    continue
                p = os.path.join(raiz, f)
                try:
                    s = le_txt(p)
                except Exception:
                    continue
                s0, trocas = s, []
                for nome, rx, rep in regras:
                    if f.endswith('.js') and nome != 'texto "ARGOS Manutenção"':
                        continue
                    s, k = rx.subn(rep, s)
                    if k:
                        trocas.append('%s ×%d' % (nome, k))
                        cont[nome] += k
                if f.endswith('.html'):
                    # título das abas: document.title = … 'ARGOS'
                    s, k = re.subn(r"(document\.title\s*=[^;\n]*?)'ARGOS'", r"\1'ARGOS VERSÃO'", s)
                    s, k2 = re.subn(r"(document\.title\s*=[^;\n]*?)· ARGOS'", r"\1· ARGOS VERSÃO'", s)
                    if k + k2:
                        trocas.append('document.title ×%d' % (k + k2))
                        cont['document.title'] += k + k2
                    # páginas sem ARGOS no título (alimentadores, municípios): "… · ARGOS VERSÃO" para distinguir a aba
                    if '<title>' in s and not re.search(r'<title>[^<]*ARGOS', s):
                        s, k = re.subn(r'<title>([^<]*)</title>', r'<title>\1 · ARGOS VERSÃO</title>', s, count=1)
                        if k:
                            cont['título com " · ARGOS VERSÃO"'] += 1
                            trocas.append('título +ARGOS VERSÃO')
                    if 'versao-tag' in s and 'id="versao-css"' not in s:
                        s = s.replace('</head>', css + '</head>', 1)
                if f.endswith('.webmanifest'):
                    try:
                        j = json.loads(s)
                        j['name'] = re.sub(r'^ARGOS(?! VERSÃO)', 'ARGOS VERSÃO', j.get('name', 'ARGOS'))
                        j['short_name'] = 'ARGOS VERSÃO'
                        j['id'] = 'argos-versao'
                        s = json.dumps(j, ensure_ascii=False, indent=2) + '\n'
                        trocas.append('manifesto name/short_name/id')
                        cont['manifesto'] += 1
                    except Exception as e:
                        nao_deu('manifesto %s: %s' % (f, e))
                if s != s0:
                    grava(p, s)
                    por_arq[os.path.relpath(p, self.Dst).replace('\\', '/')] = trocas
        # menu.js: conferido (nenhum "ARGOS"/"MANUTENÇÃO" de marca nele); relatado
        menu = os.path.join(self.S_D, 'assets', 'menu.js')
        if os.path.isfile(menu) and re.search(r"['\"`]ARGOS['\"` ]", le_txt(menu)):
            nao_deu('menu.js tem "ARGOS" em texto: conferir à mão se é a marca')
        so_titulo = sum(1 for v in por_arq.values() if v == ['título +ARGOS VERSÃO'])
        REL['nome'] = {'por_regra': dict(cont), 'arquivos_trocados': len(por_arq), 'so_titulo_da_aba': so_titulo,
                       'detalhe': {k: v for k, v in por_arq.items() if v != ['título +ARGOS VERSÃO']}}
        for k, v in sorted(REL['nome']['detalhe'].items()):
            LOG('   %s: %s' % (k, '; '.join(v)))
        LOG('   + %d páginas só com " · ARGOS VERSÃO" no título da aba (alimentadores, municípios…)' % so_titulo)

    # ---------------------------------------------------------------- 3. porta, atalho, LEIA-ME
    def porta(self):
        porta = self.a.porta
        LOG('3. Porta %d (o principal fica na 8765) e atalho "Abrir ARGOS VERSAO.bat"' % porta)
        info = {}
        p = os.path.join(self.Dst, 'servidor.py')
        if os.path.isfile(p):
            s = le_txt(p)
            s2 = re.sub(r'\b8765\b', str(porta), s)
            # faixa de portas da versão longe da do principal (8765–8784): se a 8766 estiver ocupada, tenta 8790+
            s2 = s2.replace("for q in range(p, p + 20):", "for q in [p] + list(range(8790, 8810)):")
            s2 = s2.replace("'ARGOS rodando em %s'", "'ARGOS VERSÃO rodando em %s'")
            info['servidor.py'] = s2 != s
            grava(p, s2)
        p = os.path.join(self.Dst, 'servidor.ps1')
        if os.path.isfile(p):
            s = le_txt(p)
            s2 = s.replace('8765..8784', '%d,8790,8791,8792,8793,8794' % porta).replace('8765', str(porta))
            s2 = s2.replace('entre %d e 8784' % porta, 'na %d nem 8790-8794' % porta)
            info['servidor.ps1'] = s2 != s
            grava(p, s2)
        p = os.path.join(self.Dst, 'LEIA-ME.txt')
        if os.path.isfile(p):
            s = le_txt(p)
            s2 = s.replace('8765', str(porta)).replace('ARGOS · Manutenção', 'ARGOS VERSÃO · Manutenção', 1)
            s2 = ('ESTA É A VERSÃO ARGOS (reclassificação de trechos ARGOS). Abra pelo "Abrir ARGOS VERSAO.bat" '
                  '(porta %d). O ARGOS principal continua na 8765.\n\n' % porta) + s2
            grava(p, s2)
        bat = ('@echo off\r\n'
               'rem ARGOS VERSAO: liga o servidor local desta copia na porta %d (o ARGOS principal fica na 8765) e abre\r\n'
               'rem a Central numa aba nova do navegador. Deixe esta janela aberta enquanto usa.\r\n'
               'cd /d "%%~dp0"\r\n'
               'title ARGOS VERSAO (porta %d - deixe esta janela aberta)\r\n'
               'where py >nul 2>nul && ( py -3 servidor.py %d & goto :fim )\r\n'
               'where python >nul 2>nul && ( python servidor.py %d & goto :fim )\r\n'
               'powershell -NoProfile -ExecutionPolicy Bypass -File "%%~dp0servidor.ps1"\r\n'
               ':fim\r\n'
               'pause\r\n') % (porta, porta, porta, porta)
        grava(os.path.join(self.Dst, 'Abrir ARGOS VERSAO.bat'), bat.encode('ascii'), binario=True)
        # o "Abrir ARGOS.bat" copiado também liga esta cópia (servidor.py com a porta nova): avisa no título
        p = os.path.join(self.Dst, 'Abrir ARGOS.bat')
        if os.path.isfile(p):
            s = le_txt(p).replace('title ARGOS (', 'title ARGOS VERSAO (')
            grava(p, s)
        info['localStorage'] = ('isolado pela origem: http://localhost:%d é outra origem que http://localhost:8765 '
                                '(localStorage, sessionStorage, IndexedDB e caches são por origem; o site não usa service '
                                'worker). Não precisa de prefixo.' % porta)
        REL['porta'] = dict(info, porta=porta)
        LOG('   ' + info['localStorage'])

    # ---------------------------------------------------------------- 4. reclassificação
    def reclass(self):
        R = Reclass(self.a.reclass).carrega()
        self.R = R
        REL['reclass'] = {'info': R.info, 'problemas': R.problemas}
        LOG('4. Reclassificação: %s' % R.pasta)
        for p in R.problemas:
            LOG('   validação:', p)
        if not R.ok:
            nao_deu('reclassificação não aplicada: %s' % '; '.join(R.problemas))
            return False
        if getattr(R, 'estado_invalido', False) and not self.a.forcar:
            nao_deu('estado_reclass.txt reprovado na validação (use --forcar para aplicar assim mesmo)')
            R.estado = None
        self.indice_viz = json.loads(le_txt(os.path.join(self.S_O, 'dados', 'vizinhos', 'indice.json')))
        self.estado_reclass_aplica()
        self.amostras = self.indice_estado(R)
        self.processa_alimentadores()
        self.camadas_globais()
        self.t3()
        self.raster()
        return True

    # 4e. rede em tiles raster (assets/rede-raster.js + dados/tiles/, do gis/gera_tiles.py): os PNG t1/t2/t3 são da
    #     TIPO_TRECHO do GIS (classe anterior). Na versão, essas três camadas saem do índice (a página não as põe) e o
    #     T1/T2/T3 fica só no vetorial novo (estado.txt + dados/t3); a BT e os ativos continuam.
    def raster(self):
        p = os.path.join(self.S_O, 'dados', 'tiles', 'indice.json')
        if not os.path.isfile(p) or not os.path.isdir(os.path.join(self.S_D, 'dados', 'tiles')):
            return                                         # (sem tiles na origem, ou fora da cópia por --excluir)
        modelo = le_txt(p)
        try:
            j = json.loads(modelo)
        except Exception as e:
            nao_deu('dados/tiles/indice.json ilegível (%s): o raster T1/T2/T3 da classe anterior pode aparecer' % e)
            return
        tirou = [c for c in ('t1', 't2', 't3') if c in (j.get('camadas') or {})]
        for c in tirou:
            j['camadas'].pop(c)
        j['versao_argos'] = 'camadas %s tiradas: são da classificação anterior (TIPO_TRECHO do GIS)' % ', '.join(tirou)
        grava(os.path.join(self.S_D, 'dados', 'tiles', 'indice.json'), json_txt(j, modelo))
        REL['camadas']['dados/tiles (raster)'] = {'tiradas_do_indice': tirou, 'ficam': sorted(j.get('camadas') or {}),
                                                 'obs': 'T3 vetorial (rede-t3.js) só aparece do zoom 9; o raster T3 do estado inteiro era da classe anterior'}
        LOG('   raster: camadas %s tiradas do dados/tiles/indice.json (classe anterior); ficam %s'
            % (tirou, sorted(j.get('camadas') or {})))

    # 4a. estado.txt (o T1/T2 do satélite e da visão Tocantins)
    def estado_reclass_aplica(self):
        R = self.R
        if not R.estado:
            nao_deu('satélite: sem estado_reclass.txt válido, o desenho T1/T2 fica o anterior')
            return
        suporta_t3 = True
        for f in ('mapa-sat-to.js', 'visao-tocantins.js'):
            p = os.path.join(self.S_D, 'assets', f)
            s = le_txt(p) if os.path.isfile(p) else ''
            if not re.search(r"\[\s*'T1'\s*,\s*'T2'\s*,\s*'T3'\s*\]\.forEach\(\(c,\s*j\)", s):
                suporta_t3 = False
        ncol = 4 if (suporta_t3 and R.estado_cols >= 4) else 3
        enc = Codificador()
        linhas = []
        for cod, cls in R.estado:
            cols = [cod] + [enc.linhas(cls[j]) for j in range(ncol - 1)]
            linhas.append('\t'.join(cols))
        txt = '\n'.join(linhas) + '\n'
        p = os.path.join(self.S_D, 'dados', 'vizinhos', 'estado.txt')
        grava(p, txt)
        self.indice_viz['estado'] = [md5_8(txt), len(txt.encode('utf-8'))]
        ausentes = sorted(set(self.indice_viz['als']) - {c for c, _ in R.estado})
        km = [0.0, 0.0, 0.0]
        for cod, cls in R.estado:
            for j in range(3):
                for pts in cls[j]:
                    km[j] += comprimento(pts, 1e4) / 1000
        REL['camadas']['estado.txt'] = {
            'alimentadores': len(R.estado), 'colunas_gravadas': ncol,
            'km': {'T1': round(km[0]), 'T2': round(km[1]), 'T3': round(km[2])},
            'T3': ('gravado (o JS do satélite lê a 4ª coluna)' if ncol == 4 else
                   'fora do estado.txt: o mapa-sat-to.js/visao-tocantins.js copiados só leem T1 e T2 e a 4ª coluna '
                   'quebraria a soma das diferenças das linhas seguintes'),
            'indice_estado': self.indice_viz['estado'], 'do_indice_sem_linha': ausentes[:20], 'n_sem_linha': len(ausentes)}
        LOG('   estado.txt: %d alimentadores, %d colunas, km T1 %.0f · T2 %.0f · T3 %.0f; índice %s'
            % (len(R.estado), ncol, km[0], km[1], km[2], self.indice_viz['estado']))

    def indice_estado(self, R):
        """Por alimentador, os segmentos do estado_reclass com a classe (para a amostra de classe por posição)."""
        out = {}
        if not R.estado:
            return out
        for cod, cls in R.estado:
            segs = []
            for j in range(3):
                for pts in cls[j]:
                    for (a1, b1), (a2, b2) in zip(pts, pts[1:]):
                        segs.append((a1 / 1e4, b1 / 1e4, a2 / 1e4, b2 / 1e4, 'T%d' % (j + 1)))
            out[cod] = segs
        return out

    def amostrador(self, cod, V):
        segs = self.amostras.get(cod)
        if not segs:
            return None
        CEL = 0.002
        grade = collections.defaultdict(list)
        for k, (a1, b1, a2, b2, c) in enumerate(segs):
            for a in range(int(min(a1, a2) // CEL), int(max(a1, a2) // CEL) + 1):
                for b in range(int(min(b1, b2) // CEL), int(max(b1, b2) // CEL) + 1):
                    grade[(a, b)].append(k)
        cache = {}

        def amostra(i):
            if i in cache:
                return cache[i]
            v = V[i]
            la, lo = (v[0] + v[2]) / 2, (v[1] + v[3]) / 2
            ci, cj = int(la // CEL), int(lo // CEL)
            melhor = (35.0, None)          # até 35 m (o estado é simplificado e em 1e-4 grau)
            for a in (ci - 1, ci, ci + 1):
                for b in (cj - 1, cj, cj + 1):
                    for k in grade.get((a, b), ()):
                        s = segs[k]
                        d = dist_ponto_seg(la, lo, s[0], s[1], s[2], s[3])
                        if d < melhor[0]:
                            melhor = (d, s[4])
            cache[i] = melhor[1]
            return melhor[1]
        return amostra

    # 4b. por alimentador: dados.js, ativos.js, executadas.js, ocorrencias.js, kmz, vizinhos, dados/alimentadores, ucs
    def processa_alimentadores(self):
        R = self.R
        pasta = os.path.join(self.S_O, 'alimentadores')
        cods = sorted(d for d in os.listdir(pasta) if RE_AL.match(d) and os.path.isfile(os.path.join(pasta, d, 'dados.js')))
        LOG('   %d alimentadores com página; %d no trechos_reclass.json; %d no estado_reclass.txt'
            % (len(cods), len(R.trechos), len(self.amostras)))
        sem_pagina = sorted(set(R.trechos) - set(cods))
        if sem_pagina:
            REL['reclass']['no_reclass_sem_pagina'] = sem_pagina
        resumo = collections.Counter()
        self.os_conf = collections.defaultdict(collections.Counter)
        self.os_exemplos = collections.defaultdict(list)
        t0 = time.time()
        for n, cod in enumerate(cods):
            try:
                st = self.processa_al(cod)
            except Exception as e:
                import traceback
                nao_deu('%s: erro ao reclassificar (%s) — fica a classificação anterior' % (cod, e))
                LOG(traceback.format_exc())
                st = {'modo': 'erro'}
            REL['als'][cod] = st
            resumo[st['modo']] += 1
            if (n + 1) % 25 == 0:
                LOG('   … %d/%d alimentadores (%.0f s)' % (n + 1, len(cods), time.time() - t0))
        REL['reclass']['modos'] = dict(resumo)
        LOG('   alimentadores por modo: %s' % dict(resumo))

    def processa_al(self, cod):
        R = self.R
        pO = os.path.join(self.S_O, 'alimentadores', cod)
        pD = os.path.join(self.S_D, 'alimentadores', cod)
        pref, D, suf = le_js(os.path.join(pO, 'dados.js'))
        chaves = le_js(os.path.join(pO, 'chaves.js'))[1] if os.path.isfile(os.path.join(pO, 'chaves.js')) else []
        at = le_js(os.path.join(pO, 'ativos.js')) if os.path.isfile(os.path.join(pO, 'ativos.js')) else None
        arv = Arvore(cod, D, chaves, (at[1].get('eq') if at else None))
        V = D['vaos']
        am = self.amostrador(cod, V)
        arv.amostra = am
        st = {}
        entradas = R.trechos.get(cod) or (R.trechos_de(cod) if 'trecho' in R.tab else None)
        atrib = None
        rv = R.vaos_de(cod) if 'vao' in R.tab else []
        if rv:
            atrib, entradas, info = self.por_vaos(arv, rv, entradas)
            st.update(info)
            if atrib is None:
                nao_deu('%s: a tabela de vãos do os_reclass.sqlite não casa com a rede do site (%s); tenta os inícios'
                        % (cod, info.get('casados')))
                entradas = R.trechos.get(cod) or (R.trechos_de(cod) if 'trecho' in R.tab else None)
            else:
                st['modo'] = 'vaos'
        if atrib is not None:
            pass
        elif entradas:
            atrib, status, conflito = arv.por_inicios(entradas)
            st['modo'] = 'inicios'
            st['trechos_reclass'] = len(entradas)
            st['inicio_nao_achado'] = [entradas[k]['nome'] + ': ' + s['como'] for k, s in enumerate(status) if not s['seeds']][:15]
            st['n_inicio_nao_achado'] = sum(1 for s in status if not s['seeds'])
            st['ambiguos'] = sum(1 for s in status if s['ambiguo'])
            st['conflitos'] = conflito
            if len(entradas) > 2 and st['n_inicio_nao_achado'] > 0.5 * len(entradas) and am is not None \
                    and not self.a.sem_fallback_geometria:
                nao_deu('%s: só %d de %d inícios do trechos_reclass.json achados na rede do site; usado o modo geometria'
                        % (cod, len(entradas) - st['n_inicio_nao_achado'], len(entradas)))
                entradas = None
        if atrib is not None:
            pass
        elif am is not None and not self.a.sem_fallback_geometria:
            atrib, entradas, info = arv.por_geometria(am)
            st['modo'] = 'geometria'
            st.update(info)
        else:
            rede = Rede(cod)
            nomes_v = [t['nome'] for t in D['trechos']]
            rede.monta(V, [v[4] for v in V], [v[4] for v in V], nomes_v, nomes_v, [classe_de(x) for x in nomes_v],
                       [nomes_v.index(t['pai']) if t.get('pai') in nomes_v else -1 for t in D['trechos']], False)
            self.redes[cod] = rede
            cls_v = [classe_de(nomes_v[v[4]]) for v in V]
            self.t3_cadeias[cod] = [array('d', [x for p in simplifica(pts, 0.25) for x in p])
                                    for pts in self.cadeias(arv, cls_v, 'T3')]
            return {'modo': 'sem reclass (classificação anterior)'}
        trechos, novo_idx, nomes, cls, pai_n = monta_trechos(arv, atrib, entradas)
        nomes_v = [t['nome'] for t in D['trechos']]
        rede = Rede(cod)
        rede.monta(V, [v[4] for v in V], novo_idx, nomes_v, nomes, cls, pai_n, True)
        self.redes[cod] = rede
        # km declarados × calculados
        if st['modo'] in ('inicios', 'vaos'):
            km_dif = []
            mapa = {t['nome']: t['ext'] for t in trechos}
            for e in entradas:
                if e['km'] is None:
                    continue
                calc = mapa.get(e['nome'], 0) / 1000
                if abs(calc - e['km']) > max(0.3, 0.15 * e['km']):
                    km_dif.append('%s: %.1f km no reclass, %.1f km aqui' % (e['nome'], e['km'], calc))
            st['km_diferente'] = km_dif[:15]
            st['n_km_diferente'] = len(km_dif)
        st['trechos_antes'] = len(D['trechos'])
        st['trechos_depois'] = len(trechos)
        st['por_classe'] = dict(collections.Counter(cls))
        st['velhos_partidos'] = sum(1 for o in rede.W if o not in rede.unico)
        # --- dados.js
        for i, v in enumerate(V):
            v[4] = novo_idx[i]
        velhos = D['trechos']
        D['trechos'] = trechos
        for f in D.get('fusiveis', []) or []:
            if f.get('trecho'):
                f['trecho'] = rede.resolve(f['trecho'], f.get('lat'), f.get('lon'))
        oc_cnt = collections.Counter()
        nae = (D.get('nae') or {}).get('oc') or []
        for o in nae:
            if o.get('trecho'):
                ll = o.get('lonlat') or [None, None]
                o['trecho'] = rede.resolve(o['trecho'], ll[1], ll[0])
        # NAE por trecho novo (n) e nos T3 abaixo de cada T1/T2 (n3): o que vai para o nae.txt
        pai_nome = {t['nome']: t['pai'] for t in trechos}

        def anc(nm):
            while nm and classe_de(nm) not in ('T1', 'T2'):
                nm = pai_nome.get(nm)
            return nm
        for o in nae:
            t = o.get('trecho')
            if not t:
                continue
            if classe_de(t) in ('T1', 'T2'):
                rede.nae_n[t] = rede.nae_n.get(t, 0) + 1
            else:
                a = anc(t)
                if a:
                    rede.nae_n3[a] = rede.nae_n3.get(a, 0) + 1
                rede.nae_n3['__t3__'] = rede.nae_n3.get('__t3__', 0) + 1
        meta = D.get('meta') or {}
        res = meta.get('resumo') or {}
        for c in ('T1', 'T2', 'T3'):
            res[c] = {'n': sum(1 for t in trechos if classe_de(t['nome']) == c),
                      'm': round(sum(t['ext'] for t in trechos if classe_de(t['nome']) == c), 1)}
        res['trechos'] = len(trechos)
        tm = meta.get('trecho_mun')
        mun_vao = self.municipios_dos_vaos(cod, V)
        if isinstance(tm, dict):
            novo_tm = collections.defaultdict(lambda: collections.defaultdict(float))
            if mun_vao:
                for i, v in enumerate(V):
                    if mun_vao[i]:
                        novo_tm[nomes[v[4]]][mun_vao[i]] += float(v[8] or 0)
            else:
                for o, d in rede.W.items():
                    for nn, m in d.items():
                        for mu in tm.get(o, []):
                            novo_tm[nn][mu] += m
            meta['trecho_mun'] = {n: [k for k, _ in sorted(d.items(), key=lambda kv: -kv[1])] for n, d in novo_tm.items()}
        aviso = ('Classificação ARGOS (versão): T1 intermunicipal, T2 ramal (T2-A, T2-B… pelas proteções), T3 depois de '
                 'chave fusível ou faca — %s.' % ({'inicios': 'pelos inícios do trechos_reclass.json',
                                                   'vaos': 'vão a vão, pelo os_reclass.sqlite'}.get(st['modo'],
                                                                                                    'pela geometria do estado_reclass.txt')))
        meta.setdefault('avisos', []).insert(0, aviso)
        grava(os.path.join(pD, 'dados.js'), js_txt(pref, D, suf))
        # --- ativos.js (transformadores e equipamentos com o trecho)
        if at:
            c = remapeia_linhas(at[1], self.redes, cod)
            grava(os.path.join(pD, 'ativos.js'), js_txt(*at))
            st['ativos_js'] = dict(c)
            # trafos por trecho antigo → novo (para as contagens de UC por trecho)
            pref0, at0, suf0 = le_js(os.path.join(pO, 'ativos.js'))
            for r0, r1 in zip(at0.get('tr', []) or [], at[1].get('tr', []) or []):
                if isinstance(r0, list) and len(r0) >= 4:
                    rede.trafos.setdefault(r0[3], collections.Counter())[r1[3]] += 1
        # --- executadas.js (ativos com o trecho), ocorrencias.js (NAE do mês com o trecho)
        for nomearq in ('executadas.js', 'ocorrencias.js'):
            p = os.path.join(pO, nomearq)
            if os.path.isfile(p):
                x = le_js(p)
                c = remapeia_linhas(x[1], self.redes, cod)
                grava(os.path.join(pD, nomearq), js_txt(*x))
                st[nomearq.replace('.js', '_js')] = dict(c)
        # --- texto da regra na página do alimentador
        p = os.path.join(pD, 'index.html')            # (o do destino: já com o título da versão)
        if os.path.isfile(p):
            s = le_txt(p)
            novo_txt = ('<p class="lede"><b>Classificação ARGOS (versão)</b>: <b>T1</b> é o trecho intermunicipal (do DJ '
                        'levando a rede aos outros municípios). <b>T2</b> é o ramal, como no ARGOS 2.0, dividido pelas '
                        'proteções: <b>T2-A, T2-B…</b>. <b>T3</b> é o que fica depois de chave fusível ou chave faca: '
                        '<b>T3-A, T3-B…</b>. As OS de manutenção, limpeza, inspeção e executadas estão nos trechos '
                        'desta classificação.</p>')
            s2 = re.sub(r'(<details class="regra"><summary>[^<]*</summary>)<p class="lede">.*?</p>', lambda m: m.group(1) + novo_txt,
                        s, count=1, flags=re.S)
            if s2 != s:
                grava(os.path.join(pD, 'index.html'), s2)
        # --- kmz dos trechos
        self.kmz(cod, pD, D, nomes, cls)
        # --- vizinhos .1 .2 .3 (a rede deste no mapa dos outros) e as cadeias T3 para o dados/t3 do satélite
        self.vizinhos(cod, D, cls, arv)
        # --- dados/alimentadores/<AL>.json (croqui) e dados/ucs/<AL>.json
        self.al_json(cod, D, rede, nomes, cls, pai_n, arv)
        self.ucs_al(cod, rede)
        # --- conferência das OS com o os_reclass.sqlite (e o trecho ARGOS gravado nas OS dos arquivos do alimentador)
        self.confere_os(cod, pO, pD, D, rede, arv)
        st['velhos_para_novos'] = {o: d for o, d in list({o: {n: round(m) for n, m in dd.items()} for o, dd in rede.W.items()
                                                         if o not in rede.unico}.items())[:8]}
        return st

    def por_vaos(self, arv, rv, entradas):
        """Vão a vão (tabela vao do os_reclass.sqlite: al, vao, de, para, trecho, classe): casa pelos postes das pontas
        (de, para) e, se faltar, pela posição (vao = nº do TR-xxx). → (atribuição, entradas, info) ou (None, …)."""
        V = arv.V
        par = {}
        por_idx = {}
        cls_de = {}
        for vao, de, para, tr, cls, m in rv:
            if tr is None:
                continue
            par[(str(de), str(para))] = tr
            if vao is not None:
                por_idx[int(vao)] = (str(de), str(para), tr)
            if cls:
                cls_de.setdefault(tr, str(cls).upper() if str(cls).upper().startswith('T') else 'T' + str(cls))
        nomes_e = {}
        ents = []
        for e in entradas or []:
            if e['nome'] not in nomes_e:
                nomes_e[e['nome']] = len(ents)
                ents.append(e)
        atrib = [None] * len(V)
        casados = pela_ordem = 0
        for i, v in enumerate(V):
            tr = par.get((str(v[6]), str(v[7])))
            if tr is None:
                x = por_idx.get(i + 1)
                if x and (x[0] == str(v[6]) or x[1] == str(v[7])):
                    tr = x[2]
                    pela_ordem += 1
            else:
                casados += 1
            if tr is None:
                continue
            if tr not in nomes_e:
                nomes_e[tr] = len(ents)
                ents.append({'nome': tr, 'cls': cls_de.get(tr, classe_de(tr)), 'km': None, 'eq': None, 'eq_tipo': None,
                             'poste': None, 'lonlat': None, 'vaos': None, 'muns': None})
            atrib[i] = nomes_e[tr]
        info = {'casados': '%d de %d vãos pelos postes, %d pela ordem' % (casados, len(V), pela_ordem),
                'vaos_sem_trecho_no_sqlite': sum(1 for a in atrib if a is None)}
        if casados + pela_ordem < 0.9 * len(V):
            return None, entradas, info
        # sem trecho no sqlite: o do vão de cima (ou o da raiz)
        raiz = next((atrib[i] for i in arv.raizes if atrib[i] is not None), 0)
        for i in arv.ordem:
            if atrib[i] is None:
                p = arv.pai[i]
                atrib[i] = atrib[p] if p >= 0 and atrib[p] is not None else raiz
        for e in ents:
            if e['cls'] not in ('T1', 'T2', 'T3'):
                e['cls'] = cls_de.get(e['nome'], classe_de(e['nome']))
        usados = set(atrib)
        info['trechos_sem_vao'] = [e['nome'] for k, e in enumerate(ents) if k not in usados][:15]
        return atrib, ents, info

    def municipios_dos_vaos(self, cod, V):
        p = os.path.join(self.S_O, 'dados', 'alimentadores', cod + '.json')
        if not os.path.isfile(p):
            return None
        try:
            j = json.loads(le_txt(p))
        except Exception:
            return None
        par = {}
        for v in j.get('vaos', []) or []:
            if isinstance(v, list) and len(v) >= 9:
                par[(str(v[6]), str(v[7]))] = str(v[8])
        out = [par.get((str(v[6]), str(v[7]))) for v in V]
        return out if any(out) else None

    def kmz(self, cod, pD, D, nomes, cls):
        nomearq = '%s-trechos.kmz' % cod
        if not os.path.isfile(os.path.join(pD, nomearq)):
            return
        cor = {'T1': 'fff6823b', 'T2': 'ff5ec522', 'T3': 'ff15ccfa'}
        V = D['vaos']
        linhas = collections.defaultdict(list)
        for v in V:
            linhas[v[4]].append('%.6f,%.6f,0 %.6f,%.6f,0' % (v[1], v[0], v[3], v[2]))
        esc = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;')
        out = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
               '<name>%s · trechos (classificação ARGOS · versão)</name>' % cod]
        for c, k in cor.items():
            out.append('<Style id="%s"><LineStyle><color>%s</color><width>%d</width></LineStyle></Style>'
                       % (c, k, {'T1': 5, 'T2': 4, 'T3': 2}[c]))
        for c in ('T1', 'T2', 'T3'):
            out.append('<Folder><name>%s</name>' % c)
            for j, t in enumerate(D['trechos']):
                if classe_de(t['nome']) != c:
                    continue
                out.append('<Placemark><name>%s</name><description>%s · %.1f km · início %s</description>'
                           '<styleUrl>#%s</styleUrl><MultiGeometry>' % (esc(t['nome']), c, t['ext'] / 1000, esc(t['inicio']), c))
                out.extend('<LineString><coordinates>%s</coordinates></LineString>' % s for s in linhas[j])
                out.append('</MultiGeometry></Placemark>')
            out.append('</Folder>')
        out.append('</Document></kml>')
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('doc.kml', '\n'.join(out))
        grava(os.path.join(pD, nomearq), buf.getvalue(), binario=True)

    def cadeias(self, arv, cls_vao, c):
        V = arv.V
        out = []
        for i in arv.ordem:
            if cls_vao[i] != c:
                continue
            p = arv.pai[i]
            if p >= 0 and cls_vao[p] == c and arv.filhos_no.get(V[p][7], [None])[0] == i:
                continue          # continua a cadeia do pai
            pts = [(V[i][0], V[i][1]), (V[i][2], V[i][3])]
            cur = i
            while True:
                fil = [k for k in arv.filhos_no.get(V[cur][7], ()) if cls_vao[k] == c]
                if not fil or arv.filhos_no[V[cur][7]][0] != fil[0]:
                    break
                cur = fil[0]
                pts.append((V[cur][2], V[cur][3]))
            out.append(pts)
        return out

    def vizinhos(self, cod, D, cls, arv):
        als = self.indice_viz.get('als', {})
        V = D['vaos']
        cls_vao = [cls[v[4]] for v in V]
        por = {c: self.cadeias(arv, cls_vao, c) for c in ('T1', 'T2', 'T3')}
        t3 = []
        for pts in por['T3']:
            s = simplifica(pts, 0.25)
            a = array('d')
            for la, lo in s:
                a.append(la)
                a.append(lo)
            t3.append(a)
        self.t3_cadeias[cod] = t3

        def sec(ls, tol, esc, enc):
            q = []
            for pts in ls:
                s = simplifica(pts, tol)
                ip = []
                for a, b in s:
                    x = (int(round(a * esc)), int(round(b * esc)))
                    if not ip or ip[-1] != x:
                        ip.append(x)
                if len(ip) >= 2:
                    q.append(ip)
            return enc.linhas(q)
        arqs = {}
        enc = Codificador()
        arqs[1] = sec(por['T1'], 40, 1e5, enc) + '\n' + sec(por['T2'], 40, 1e5, enc) + '\n'
        enc = Codificador()
        arqs[2] = '\n\n' + sec(por['T3'], 60, 1e5, enc)
        enc = Codificador()
        arqs[3] = '\n'.join(sec(por[c], 4, 1e5, enc) for c in ('T1', 'T2', 'T3'))
        if cod not in als:
            return
        base = os.path.join(self.S_D, 'dados', 'vizinhos')
        for k, s in arqs.items():
            grava(os.path.join(base, '%s.%d.txt' % (cod, k)), s)
        e = als[cod]
        tudo = arqs[1] + arqs[2] + arqs[3]
        e[4] = md5_8(tudo)
        for k in (1, 2, 3):
            e[4 + k] = len(arqs[k].encode('utf-8'))

    def al_json(self, cod, D, rede, nomes, cls, pai_n, arv):
        p = os.path.join(self.S_O, 'dados', 'alimentadores', cod + '.json')
        if not os.path.isfile(p):
            return
        modelo = le_txt(p)
        j = json.loads(modelo)
        V = D['vaos']
        par = {(str(v[6]), str(v[7])): v[4] for v in V}
        sem = 0
        for v in j.get('vaos', []) or []:
            if isinstance(v, list) and len(v) >= 8:
                k = par.get((str(v[6]), str(v[7])))
                if k is None:
                    sem += 1
                    k = rede.idx_n.get(rede.dom.get(rede.nomes_v[v[4]] if v[4] < len(rede.nomes_v) else '', ''), 0)
                v[4] = k
        mun = collections.defaultdict(lambda: collections.defaultdict(float))
        for v in j.get('vaos', []) or []:
            if isinstance(v, list) and len(v) >= 9:
                mun[v[4]][str(v[8])] += float(v[5] or 0)
        tr = []
        pai_de = {y['nome']: y['pai'] for y in D['trechos']}
        for k, t in enumerate(D['trechos']):
            cam, x = [], t['nome']
            while x and len(cam) < 200:
                cam.insert(0, x)
                x = pai_de.get(x)
            tr.append({'nome': t['nome'], 'classe': cls[k], 'ordem': k, 'zona': t['zona'], 'tipo': t['tipo'],
                       'tronco': t['tronco'], 'inicio': {'chave': t['inicio'], 'tipo': t['inicio_tipo'],
                                                        'poste': t['inicio_poste'], 'lonlat': [t['inicio_lon'], t['inicio_lat']]},
                       'fim': t['fim'], 'fim_lonlat': [[q[1], q[0]] for q in t['fim_pts']], 'pai': t['pai'], 'caminho': cam,
                       'passa': t['passa'], 'derivacoes': t['derivacoes'], 'ext_m': t['ext'], 'vaos': t['qtd'],
                       'municipios': {m: round(x, 1) for m, x in mun[k].items()}, 'fase': t['fase'], 'fases': t['fases'],
                       'confianca': 'reclass', 'motivos': ['classificação ARGOS (versão)']})
        j['trechos'] = tr
        r = j.get('resumo') or {}
        for c in ('T1', 'T2', 'T3'):
            r[c] = {'n': sum(1 for x in tr if x['classe'] == c), 'm': round(sum(x['ext_m'] for x in tr if x['classe'] == c), 1)}
        r['trechos'] = len(tr)
        remapeia_linhas(j.get('ativos_kml') or [], self.redes, cod)
        remapeia_linhas(j.get('nae') or {}, self.redes, cod)
        grava(os.path.join(self.S_D, 'dados', 'alimentadores', cod + '.json'), json_txt(j, modelo))

    def ucs_al(self, cod, rede):
        p = os.path.join(self.S_O, 'dados', 'ucs', cod + '.json')
        if not os.path.isfile(p):
            return
        modelo = le_txt(p)
        j = json.loads(modelo)
        grava(os.path.join(self.S_D, 'dados', 'ucs', cod + '.json'), json_txt(self.ucs_remap(j, rede), modelo))

    def ucs_remap(self, d, rede):
        """{trecho: [UCs no trecho, UCs dele e abaixo, trafos]} → nos trechos novos: o 1º e o 3º repartidos pelos trafos
        (posição de cada um), o 2º refeito pela árvore nova."""
        if not rede.reclass:
            return d
        a = collections.defaultdict(float)
        c = collections.defaultdict(float)
        for velho, v in d.items():
            if not (isinstance(v, list) and len(v) >= 3):
                continue
            tf = rede.trafos.get(velho)
            if tf and sum(tf.values()):
                tot = sum(tf.values())
                for n, k in tf.items():
                    a[n] += v[0] * k / tot
                    c[n] += v[2] * k / tot
            else:
                n = rede.dom.get(velho, velho)
                a[n] += v[0]
                c[n] += v[2]
        nomes = rede.nomes_n
        filhos = collections.defaultdict(list)
        for k, p in enumerate(rede.pai_n):
            if p >= 0:
                filhos[p].append(k)
        acum = {}

        def soma(k):
            if k in acum:
                return acum[k]
            pilha, ordem = [k], []
            while pilha:
                x = pilha.pop()
                ordem.append(x)
                pilha.extend(filhos[x])
            for x in reversed(ordem):
                acum[x] = a.get(nomes[x], 0) + sum(acum[y] for y in filhos[x])
            return acum[k]
        out = {}
        for k, n in enumerate(nomes):
            b = soma(k)
            if a.get(n) or b or c.get(n):
                out[n] = [int(round(a.get(n, 0))), int(round(b)), int(round(c.get(n, 0)))]
        return out

    # conferência OS a OS
    def confere_os(self, cod, pO, pD, D, rede, arv):
        R = self.R
        V = D['vaos']
        nomes = rede.nomes_n
        id_vao = {str(v[5]): i for i, v in enumerate(V)}
        entra = {v[7]: i for i, v in enumerate(V)}

        def compara(tipo, osid, nossos):
            if not nossos:
                self.os_conf[tipo]['sem_trecho_no_site'] += 1
                return None
            self.os_conf[tipo]['no_site'] += 1
            if not R.tab.get('os'):
                return None
            d = R.busca_os(osid, cod)
            if not d:
                self.os_conf[tipo]['fora_do_sqlite'] += 1
                return None
            self.os_conf[tipo]['no_sqlite'] += 1
            principal = nossos[0]
            if not d.get('tr'):
                self.os_conf[tipo]['sqlite_sem_trecho'] += 1
                return d
            if d['tr'] == principal:
                self.os_conf[tipo]['mesmo_trecho'] += 1
            elif d['tr'] in nossos or principal in d.get('trs', []):
                self.os_conf[tipo]['trecho_entre_os_do_site'] += 1
            else:
                self.os_conf[tipo]['trecho_diferente'] += 1
                if len(self.os_exemplos[tipo]) < 25:
                    self.os_exemplos[tipo].append('%s %s: site %s, sqlite %s (%s)' % (cod, osid, '/'.join(nossos[:3]),
                                                                                         d['tr'], d.get('cat', '')))
            if d['cls'] == classe_de(principal) or d['cls'] in {classe_de(x) for x in nossos}:
                self.os_conf[tipo]['mesma_classe'] += 1
            return d

        # limpeza: OS → vãos (LIMPEZA.vaos) → trechos novos
        p = os.path.join(pO, 'limpeza.js')
        if os.path.isfile(p):
            pref, L, suf = le_js(p)
            acc = collections.defaultdict(lambda: collections.defaultdict(float))
            for vid, ks in (L.get('vaos') or {}).items():
                i = id_vao.get(str(vid))
                if i is None:
                    continue
                for k in ks:
                    acc[k][nomes[V[i][4]]] += float(V[i][8] or 0)
            mudou = False
            for k, o in enumerate(L.get('os') or []):
                nossos = [n for n, _ in sorted(acc[k].items(), key=lambda kv: -kv[1])]
                if o.get('mae'):
                    continue
                d = compara('limpeza', o.get('os_completa') or o.get('os'), nossos)
                if nossos:
                    o['tr_argos'] = nossos[:6]
                    mudou = True
                elif d:
                    o['tr_argos'] = [d['tr']]
                    o['tr_argos_fonte'] = 'os_reclass.sqlite'
                    mudou = True
            if mudou:
                grava(os.path.join(pD, 'limpeza.js'), js_txt(pref, L, suf))
        # manutenção (inspeção → OS): poste → vão → trecho
        p = os.path.join(pO, 'manutencao.js')
        if os.path.isfile(p):
            pref, M, suf = le_js(p)
            for o in M.get('os') or []:
                i = entra.get(str(o.get('poste'))) if o.get('poste') is not None else None
                if i is None and arv.filhos_no.get(str(o.get('poste'))):
                    i = arv.filhos_no[str(o.get('poste'))][0]
                n = nomes[V[i][4]] if i is not None else (rede.resolve_ponto(*o['ll']) if o.get('ll') else None)
                d = compara('manutencao', o.get('os_completa') or o.get('os'), [n] if n else [])
                if d and d.get('tr') and d['tr'] in rede.ok_nomes:
                    o['tr_argos'] = d['tr']
                elif n:
                    o['tr_argos'] = n
            grava(os.path.join(pD, 'manutencao.js'), js_txt(pref, M, suf))
        # inspeção: ELEMENTO (chave) → vão que começa nele → trecho
        p = os.path.join(pO, 'inspecao.js')
        if os.path.isfile(p):
            pref, I, suf = le_js(p)
            for o in I.get('os') or []:
                n = None
                nome_eq, info = arv.acha_eq(o.get('elem'))
                if info and info[0] is not None:
                    no = info[3] if info[3] in arv.filhos_no else arv.no_perto(float(info[0]), float(info[1]))
                    if no in arv.filhos_no:
                        n = nomes[V[arv.filhos_no[no][0]][4]]
                if n is None and o.get('pe'):
                    n = rede.resolve_ponto(o['pe'][0], o['pe'][1])
                d = compara('inspecao', o.get('os_completa') or o.get('os'), [n] if n else [])
                if d and d.get('tr') and d['tr'] in rede.ok_nomes:
                    o['tr_argos'] = d['tr']
                elif n:
                    o['tr_argos'] = n
            grava(os.path.join(pD, 'inspecao.js'), js_txt(pref, I, suf))
        # executadas: OS → ativo → trecho. O trecho do ativo (o que a página mostra e onde as OS dele contam) é o das
        # OS dele no os_reclass.sqlite quando elas concordam; senão, o da posição do ativo na rede nova
        p = os.path.join(pD, 'executadas.js')
        if os.path.isfile(p):
            x = le_js(p)
            EX = x[1]
            AT = EX.get('ativos') or []
            votos = collections.defaultdict(collections.Counter)
            for o in EX.get('os') or []:
                if isinstance(o[4], int) and 0 <= o[4] < len(AT) and R.tab.get('os'):
                    d = R.busca_os(o[0], cod)
                    if d and d.get('tr') and d['tr'] in rede.ok_nomes:
                        votos[o[4]][d['tr']] += 1
            trocou = 0
            for i, c in votos.items():
                tr, n = c.most_common(1)[0]
                if n == sum(c.values()) and AT[i][2] != tr:
                    AT[i][2] = tr
                    trocou += 1
            if trocou:
                grava(p, js_txt(*x))
            self.os_conf['executadas']['ativos_com_trecho_das_OS'] += trocou
            for o in EX.get('os') or []:
                a = AT[o[4]] if isinstance(o[4], int) and 0 <= o[4] < len(AT) else None
                n = a[2] if a and a[2] else None
                compara('executadas', o[0], [n] if n else [])

    # 4c. camadas de todos os alimentadores
    def camadas_globais(self):
        LOG('   camadas globais (faixa, NAE, ativos, UC, focos, contagens)…')
        hoje = datetime.date.today().isoformat()
        G = {'T': 7, 'P': 4}
        base_r = os.path.join(self.S_O, 'dados', 'redes')
        # --- sel/<AL>.faixa.txt (com o T3) → refeitos; guardam os trechos novos para o faixa.txt de todos
        novos_sel = {}
        sel_idx_p = os.path.join(base_r, 'sel', 'indice.json')
        sel_idx = json.loads(le_txt(sel_idx_p)) if os.path.isfile(sel_idx_p) else None
        prazos = dict(PRAZO_PADRAO)
        n_sel = 0
        for cod, rede in self.redes.items():
            p = os.path.join(base_r, 'sel', cod + '.faixa.txt')
            if not rede.reclass or not os.path.isfile(p):
                continue
            cab, pre, blocos = le_camada(le_txt(p), G)
            hj = self._hoje(cab, hoje)
            bl2 = []
            for c, rows in blocos:
                rows2, mnovo = refaz_bloco_faixa(rows, self.redes.get(c, rede), {'T1', 'T2', 'T3'}, hj, prazos)
                bl2.append((c, rows2))
                if c == cod:
                    novos_sel[cod] = rows2
            txt = escreve_camada(cab, pre, bl2, G)
            grava(os.path.join(self.S_D, 'dados', 'redes', 'sel', cod + '.faixa.txt'), txt)
            if sel_idx and 'faixa' in sel_idx:
                sel_idx['faixa'][cod] = md5_8(txt)
            n_sel += 1
        if sel_idx:
            grava(os.path.join(self.S_D, 'dados', 'redes', 'sel', 'indice.json'), json_txt(sel_idx, le_txt(sel_idx_p)))
        # --- faixa.txt (T1/T2 de todos)
        p = os.path.join(base_r, 'faixa.txt')
        if os.path.isfile(p):
            cab, pre, blocos = le_camada(le_txt(p), G)
            hj = self._hoje(cab, hoje)
            bl2, n_ok = [], 0
            for c, rows in blocos:
                rede = self.redes.get(c)
                if not rede or not rede.reclass:
                    bl2.append((c, rows))
                    continue
                if c in novos_sel:
                    fonte = novos_sel[c]
                    keep, pula = [], False
                    for cl, geo in fonte:
                        if cl[0] == 'T':
                            pula = classe_de(cl[1]) not in ('T1', 'T2')
                        if cl[0] == 'O':
                            lst = [t for t in cl[7].split(' / ') if t]
                            if lst and not any(classe_de(t) in ('T1', 'T2') for t in lst):
                                continue
                            keep.append([cl, geo])
                            continue
                        if not pula:
                            keep.append([cl, geo])
                    bl2.append((c, keep))
                else:
                    rows2, _ = refaz_bloco_faixa(rows, rede, {'T1', 'T2'}, hj, prazos)
                    bl2.append((c, rows2))
                n_ok += 1
            txt = escreve_camada(cab, pre, bl2, G)
            grava(os.path.join(self.S_D, 'dados', 'redes', 'faixa.txt'), txt)
            hf = md5_8(txt)
            pi = os.path.join(self.S_D, 'index.html')
            s = le_txt(pi)
            s2 = re.sub(r'(mapa-sat-to\.js[^"]*"\s+data-faixa=")[0-9a-f]+(")', r'\g<1>%s\2' % hf, s)
            if s2 != s:
                grava(pi, s2)
            REL['camadas']['faixa.txt'] = {'alimentadores_refeitos': n_ok, 'sel_refeitos': n_sel, 'data_faixa': hf,
                                           'obs': 'linhas M/Y (metros por município) mantidas da base anterior'}
            LOG('   faixa.txt: %d alimentadores nos trechos novos (%d arquivos sel/ com T3); data-faixa %s' % (n_ok, n_sel, hf))
        # --- nae.txt (T1/T2 de todos, com n e n3 recontados das ocorrências)
        p = os.path.join(base_r, 'nae.txt')
        if os.path.isfile(p):
            G2 = {'T': 6}
            cab, pre, blocos = le_camada(le_txt(p), G2)
            bl2, dt12, dt3, n_ok = [], 0, 0, 0
            for c, rows in blocos:
                rede = self.redes.get(c)
                if not rede or not rede.reclass:
                    bl2.append((c, rows))
                    continue
                velho_t12 = sum(int(cl[3] or 0) for cl, g in rows if cl[0] == 'T')
                velho_t3 = sum(int(cl[4] or 0) for cl, g in rows if cl[0] == 'T')
                geo_novo = {}
                if c in novos_sel:
                    for cl, geo in novos_sel[c]:
                        if cl[0] == 'T':
                            geo_novo[cl[1]] = (int(cl[5] or 0), geo)
                else:
                    falso = [[['T', cl[1], cl[2], '3', '', cl[5], '4', ''], geo] for cl, geo in rows if cl[0] == 'T']
                    r2, _ = refaz_bloco_faixa(falso, rede, {'T1', 'T2'}, hoje, prazos)
                    for cl, geo in r2:
                        if cl[0] == 'T':
                            geo_novo[cl[1]] = (int(cl[5] or 0), geo)
                novas = []
                for nm in rede.nomes_n:
                    if classe_de(nm) not in ('T1', 'T2') or nm not in geo_novo:
                        continue
                    m, geo = geo_novo[nm]
                    novas.append([['T', nm, classe_de(nm), str(rede.nae_n.get(nm, 0)), str(rede.nae_n3.get(nm, 0)), str(m), ''], geo])
                dt12 += sum(rede.nae_n.get(nm, 0) for nm in rede.nomes_n if classe_de(nm) in ('T1', 'T2')) - velho_t12
                dt3 += rede.nae_n3.get('__t3__', 0) - velho_t3
                bl2.append((c, novas))
                n_ok += 1
            if cab:
                try:
                    h = json.loads(cab[0][1:])
                    h['t12'] = int(h.get('t12', 0)) + dt12
                    h['t3'] = int(h.get('t3', 0)) + dt3
                    h['sem'] = int(h.get('oc', 0)) - h['t12'] - h['t3']
                    cab[0] = '#' + json.dumps(h, ensure_ascii=False, separators=(',', ':'))
                except Exception:
                    pass
            grava(os.path.join(self.S_D, 'dados', 'redes', 'nae.txt'), escreve_camada(cab, pre, bl2, G2))
            REL['camadas']['nae.txt'] = {'alimentadores_refeitos': n_ok, 'delta_t12': dt12, 'delta_t3': dt3}
            LOG('   nae.txt: %d alimentadores (NAE em T1/T2 %+d, em T3 %+d)' % (n_ok, dt12, dt3))
        # --- vizinhos/indice.json (estado + .1 .2 .3)
        grava(os.path.join(self.S_D, 'dados', 'vizinhos', 'indice.json'),
              json_txt(self.indice_viz, le_txt(os.path.join(self.S_O, 'dados', 'vizinhos', 'indice.json'))))
        # --- arquivos com linhas (ativo/UC/foco/poda com alimentador, trecho e posição)
        for pasta in ('ativos', 'uc', os.path.join('focos', 'al')):
            d = os.path.join(self.S_O, 'dados', pasta)
            if not os.path.isdir(d):
                continue
            tot = collections.Counter()
            for f in sorted(os.listdir(d)):
                if not f.endswith('.json') or f == 'indice.json':
                    continue
                modelo = le_txt(os.path.join(d, f))
                j = json.loads(modelo)
                al = f[:-5] if RE_AL.match(f[:-5]) else (j.get('al') if isinstance(j, dict) else None)
                c = remapeia_linhas(j, self.redes, al)
                tot.update(c)
                if c.get('trocados'):
                    grava(os.path.join(self.S_D, 'dados', pasta, f), json_txt(j, modelo))
            REL['camadas']['dados/%s/*.json' % pasta.replace('\\', '/')] = dict(tot)
            LOG('   dados/%s: %s' % (pasta, dict(tot)))
        for nomearq in (os.path.join('focos', 'agora.json'), 'reguladores.json'):
            self._remapeia_json(nomearq)
        for nomearq in ('podas.js',):
            self._remapeia_js(nomearq)
        # --- contagens e frações por trecho (chaves = nomes de trecho)
        self._por_trecho_js('ucs-trechos.js', 'ucs')
        self._por_trecho_js('urbano-trechos.js', 'fracao')
        self._por_trecho_js('decfec-trechos.js', 'soma')
        self._por_trecho_js('solicitacoes-trechos.js', 'itens')
        # --- manifesto.json e escopo-gerado.js (quantos trechos)
        p = os.path.join(self.S_O, 'manifesto.json')
        if os.path.isfile(p):
            modelo = le_txt(p)
            j = json.loads(modelo)
            n = 0
            for m in j.get('municipios', []) or []:
                for a in m.get('alimentadores', []) or []:
                    r = self.redes.get(a.get('cod'))
                    if r and r.reclass and 'trechos' in a:
                        a['trechos'] = len(r.nomes_n)
                        n += 1
            grava(os.path.join(self.S_D, 'manifesto.json'), json_txt(j, modelo))
            REL['camadas']['manifesto.json'] = {'contagens_trocadas': n}
        p = os.path.join(self.S_O, 'dados', 'escopo-gerado.js')
        if os.path.isfile(p):
            x = le_js(p)
            num = x[1].get('numeros') or {}
            if 'trechos' in num:
                num['trechos'] = sum(len(r.nomes_n) for r in self.redes.values())
                grava(os.path.join(self.S_D, 'dados', 'escopo-gerado.js'), js_txt(*x))

    @staticmethod
    def _hoje(cab, hoje):
        try:
            return json.loads(cab[0][1:]).get('hoje') or hoje
        except Exception:
            return hoje

    def _remapeia_json(self, rel):
        p = os.path.join(self.S_O, 'dados', rel)
        if not os.path.isfile(p):
            return
        modelo = le_txt(p)
        j = json.loads(modelo)
        c = remapeia_linhas(j, self.redes)
        grava(os.path.join(self.S_D, 'dados', rel), json_txt(j, modelo))
        REL['camadas']['dados/' + rel.replace('\\', '/')] = dict(c)
        LOG('   dados/%s: %s' % (rel.replace('\\', '/'), dict(c)))

    def _remapeia_js(self, rel):
        p = os.path.join(self.S_O, 'dados', rel)
        if not os.path.isfile(p):
            return
        x = le_js(p)
        c = remapeia_linhas(x[1], self.redes)
        grava(os.path.join(self.S_D, 'dados', rel), js_txt(*x))
        REL['camadas']['dados/' + rel] = dict(c)
        LOG('   dados/%s: %s' % (rel, dict(c)))

    def _por_trecho_js(self, rel, modo):
        p = os.path.join(self.S_O, 'dados', rel)
        if not os.path.isfile(p):
            return
        pref, j, suf = le_js(p)
        cont = collections.Counter()

        def refaz(al, d):
            rede = self.redes.get(al)
            if not rede or not rede.reclass or not isinstance(d, dict):
                return d
            cont['alimentadores'] += 1
            if modo == 'ucs':
                return self.ucs_remap(d, rede)
            out = collections.OrderedDict()
            if modo == 'fracao':
                num, den = collections.defaultdict(float), collections.defaultdict(float)
                for velho, w in rede.W.items():
                    f = float(d.get(velho, 0) or 0)
                    for n, m in w.items():
                        num[n] += f * m
                        den[n] += m
                for n in rede.nomes_n:
                    if den[n] and num[n] / den[n] >= 0.005:
                        out[n] = round(num[n] / den[n], 2)
                return out
            for velho, v in d.items():
                w = rede.W.get(velho)
                if not w:
                    out[velho] = v
                    cont['sem_par'] += 1
                    continue
                tot = sum(w.values())
                if modo == 'itens':
                    n = rede.dom[velho]
                    for it in (v if isinstance(v, list) else [v]):
                        if isinstance(it, dict) and it.get('cls') in ('T1', 'T2', 'T3'):
                            it['cls'] = classe_de(n)
                        out.setdefault(n, []).append(it)
                    continue
                for n, m in w.items():               # soma: repartido pelos metros
                    fr = m / tot if tot else 1.0
                    out[n] = soma_frac(out.get(n), v, fr)
            return out
        for chave in ('al', 'expurgo'):
            if isinstance(j.get(chave), dict):
                for al in list(j[chave]):
                    if modo == 'soma' and chave == 'expurgo':
                        rede = self.redes.get(al)
                        if rede and rede.reclass:
                            novo = {}
                            for velho, v in j[chave][al].items():
                                n = rede.dom.get(velho, velho)
                                novo[n] = sorted(set(novo.get(n, []) + list(v)))
                            j[chave][al] = novo
                        continue
                    j[chave][al] = refaz(al, j[chave][al])
        grava(os.path.join(self.S_D, 'dados', rel), js_txt(pref, j, suf))
        REL['camadas']['dados/' + rel] = dict(cont, modo=modo)
        LOG('   dados/%s (%s): %s' % (rel, modo, dict(cont)))

    # 4d. T3 do satélite (rede-t3.js lê dados/t3/, que o gis/gera_t3.py faz da TIPO_TRECHO do GIS = classe anterior):
    #     aqui, o T3 NOVO, das cadeias de vãos do site com a classe nova, no mesmo formato (níveis a/b/c, células)
    T3_NIVEIS = [{'id': 'a', 'z': [0, 10], 'cel': 1.0, 'esc': 10 ** 4, 'tol': 20.0},
                 {'id': 'b', 'z': [11, 13], 'cel': 0.25, 'esc': 10 ** 5, 'tol': 2.5},
                 {'id': 'c', 'z': [14, 30], 'cel': 0.125, 'esc': 10 ** 6, 'tol': 0.25}]

    def t3(self):
        tem_js = os.path.isfile(os.path.join(self.S_D, 'assets', 'rede-t3.js'))
        if not tem_js or self.a.sem_t3:
            REL['camadas']['dados/t3'] = {'feito': 'nada (sem assets/rede-t3.js ou --sem-t3)'}
            return
        t0 = time.time()
        als = sorted(c for c, v in self.t3_cadeias.items() if v)
        ia = {a: i for i, a in enumerate(als)}
        saida = os.path.join(self.S_D, 'dados', 't3')
        if os.path.isdir(saida):
            shutil.rmtree(saida)
        caixa = [90, 180, -90, -180]
        km = 0.0
        for cod in als:
            for a in self.t3_cadeias[cod]:
                for k in range(0, len(a), 2):
                    caixa = [min(caixa[0], a[k]), min(caixa[1], a[k + 1]), max(caixa[2], a[k]), max(caixa[3], a[k + 1])]
                    if k:
                        km += dist_m(a[k - 2], a[k - 1], a[k], a[k + 1]) / 1000
        niveis, tot_b, tot_a = [], 0, 0
        for N in self.T3_NIVEIS:
            cel, esc = N['cel'], N['esc']
            porcel = collections.defaultdict(lambda: collections.defaultdict(list))
            for cod in als:
                for a in self.t3_cadeias[cod]:
                    pts = [(a[k], a[k + 1]) for k in range(0, len(a), 2)]
                    pts = simplifica(pts, N['tol']) if N['tol'] > 0.25 else pts
                    for cc, q in corta_celulas(pts, cel):
                        porcel[cc][ia[cod]].append(q)
            pasta = os.path.join(saida, N['id'])
            os.makedirs(pasta, exist_ok=True)
            cels, npts = {}, 0
            for (i, j), grp in sorted(porcel.items()):
                la0, lo0 = round(j * cel * esc), round(i * cel * esc)
                linhas, n = [], 0
                for a_i, pcs in sorted(grp.items()):
                    polis = []
                    for pts in pcs:
                        q = []
                        for la, lo in pts:
                            x = (round(la * esc), round(lo * esc))
                            if not q or q[-1] != x:
                                q.append(x)
                        if len(q) < 2:
                            continue
                        buf = []
                        for la, lo in q:
                            _enc_num(la - la0, buf)
                            _enc_num(lo - lo0, buf)
                            la0, lo0 = la, lo
                        polis.append(''.join(buf))
                        n += len(q)
                    if polis:
                        linhas.append('%d\t0\t%s' % (a_i, ' '.join(polis)))
                if not linhas:
                    continue
                txt = ('\n'.join(linhas) + '\n').encode('utf-8')
                nome = '%d_%d' % (i, j)
                grava(os.path.join(pasta, nome + '.txt'), txt, binario=True)
                cels[nome] = [hashlib.md5(txt).hexdigest()[:8], len(txt), n]
                npts += n
                tot_b += len(txt)
                tot_a += 1
            niveis.append(dict(N, cels=cels, pontos=npts, bytes=sum(v[1] for v in cels.values())))
        v = hashlib.md5(json.dumps([[N['id'], sorted(N['cels'].items())] for N in niveis]).encode()).hexdigest()[:10]
        md5a = lambda q: md5_8(open(q, 'rb').read()) if os.path.isfile(q) else None
        ind = {'v': v, 'gerado': time.strftime('%Y-%m-%d %H:%M'),
               'fonte': 'versão ARGOS: vãos T3 da reclassificação (os_reclass/trechos_reclass) na geometria do site',
               'formato': 'linha: alimentador<TAB>marca<TAB>polilinhas (Google, esc do nível, diferença acumulando a partir do canto sudoeste)',
               'marcas': {'rede': {'T1': 1, 'T2': 2}, 'faixa': {'T1': 4, 'T2': 8}, 'nae': {'T1': 16, 'T2': 32}}, 'cob_m': 12.0,
               'als': als, 'caixa': [round(x, 5) for x in caixa], 'km': round(km, 1),
               'vaos': sum(len(x) for x in self.t3_cadeias.values()), 'duplicados': 0, 'iguais_t12': 0, 'cobertos': {},
               'conferidos': {'rede': self.indice_viz.get('estado', [None])[0],
                              'faixa': md5a(os.path.join(self.S_D, 'dados', 'redes', 'faixa.txt')),
                              'nae': md5a(os.path.join(self.S_D, 'dados', 'redes', 'nae.txt'))},
               'niveis': niveis, 'bytes': tot_b, 'arquivos': tot_a, 'tempo_s': {'total': round(time.time() - t0, 1)}}
        grava(os.path.join(saida, 'indice.json'), json.dumps(ind, ensure_ascii=False, separators=(',', ':')))
        REL['camadas']['dados/t3'] = {'alimentadores': len(als), 'km': round(km), 'arquivos': tot_a,
                                      'MB': round(tot_b / 1e6, 1), 'marcas': 'todas 0 (o T3 novo não fica embaixo do T1/T2 novo)'}
        LOG('   dados/t3 (T3 novo do satélite): %d alimentadores, %.0f km, %d arquivos, %.1f MB (%.0f s)'
            % (len(als), km, tot_a, tot_b / 1e6, time.time() - t0))

    # ---------------------------------------------------------------- 5. relatório
    def relatorio(self):
        conf = {k: dict(v) for k, v in getattr(self, 'os_conf', {}).items()}
        REL['os'] = {'conferencia': conf, 'exemplos_diferentes': {k: v for k, v in getattr(self, 'os_exemplos', {}).items()}}
        R = getattr(self, 'R', None)
        if R and getattr(R, 'os_info', None):
            REL['os']['sqlite'] = R.os_info
        REL['fim'] = datetime.datetime.now().isoformat(timespec='seconds')
        REL['avisos'] = LOG.avisos
        pasta = os.path.join(self.Dst, '_versao')
        grava(os.path.join(pasta, 'relatorio_versao.json'), json.dumps(REL, ensure_ascii=False, indent=1))
        L = ['# Relatório da versão ARGOS', '', 'Gerado em %s (origem `%s`).' % (REL['fim'], self.O), '']
        c = REL['copia']
        if c:
            L += ['## Cópia', '%s arquivos (%s MB); %s copiados agora; excluídos: %s.' % (c['arquivos'], c['MB'], c['copiados_agora'],
                                                                                        ', '.join(c['excluidos']) or '—'), '']
        n = REL['nome']
        if n:
            L += ['## Nome "ARGOS VERSÃO MANUTENÇÃO"', 'Trocas: %s. Páginas com " · ARGOS VERSÃO" só no título da aba: %s.'
                  % (', '.join('%s ×%d' % kv for kv in n['por_regra'].items()), n['so_titulo_da_aba']), '']
            L += ['- `%s`: %s' % (k, '; '.join(v)) for k, v in sorted(n['detalhe'].items())] + ['']
        if REL['porta']:
            L += ['## Porta', 'Servidor da cópia na %s. %s' % (REL['porta']['porta'], REL['porta'].get('localStorage', '')), '']
        rc = REL.get('reclass') or {}
        if rc:
            L += ['## Reclassificação', 'Pasta: `%s`.' % rc.get('info', {}).get('pasta'), '']
            for p in rc.get('problemas', []):
                L.append('- validação: %s' % p)
            if rc.get('modos'):
                L += ['', 'Alimentadores por modo: %s.' % ', '.join('%s %d' % kv for kv in rc['modos'].items())]
            tot = collections.Counter()
            for st in REL['als'].values():
                for k in ('trechos_antes', 'trechos_depois', 'n_inicio_nao_achado', 'n_km_diferente', 'velhos_partidos',
                          'ambiguos', 'conflitos'):
                    tot[k] += st.get(k, 0) or 0
            L += ['', 'Trechos: %d antes → %d depois; trechos anteriores repartidos entre trechos novos: %d; inícios não '
                  'achados: %d; derivações ambíguas: %d; km diferente do reclass: %d.'
                  % (tot['trechos_antes'], tot['trechos_depois'], tot['velhos_partidos'], tot['n_inicio_nao_achado'],
                     tot['ambiguos'], tot['n_km_diferente']), '']
        if REL['camadas']:
            L += ['## Camadas remapeadas']
            for k, v in REL['camadas'].items():
                L.append('- `%s`: %s' % (k, json.dumps(v, ensure_ascii=False)[:400]))
            L.append('')
        if conf:
            L += ['## OS nos trechos novos', '| camada | no site c/ trecho | sem trecho | no sqlite | mesmo trecho | trecho entre os da OS | diferente | mesma classe |',
                  '|---|---|---|---|---|---|---|---|']
            for k, v in conf.items():
                L.append('| %s | %d | %d | %d | %d | %d | %d | %d |' % (k, v.get('no_site', 0), v.get('sem_trecho_no_site', 0),
                                                                       v.get('no_sqlite', 0), v.get('mesmo_trecho', 0),
                                                                       v.get('trecho_entre_os_do_site', 0),
                                                                       v.get('trecho_diferente', 0), v.get('mesma_classe', 0)))
            L.append('')
        if REL['nao_deu']:
            L += ['## O que não deu'] + ['- %s' % x for x in REL['nao_deu']] + ['']
        grava(os.path.join(pasta, 'relatorio_versao.md'), '\n'.join(L) + '\n')
        grava(os.path.join(self.S_D, 'versao.json'), json.dumps({
            'versao': 'ARGOS VERSÃO MANUTENÇÃO', 'gerado': REL['fim'], 'porta': self.a.porta,
            'reclass': (rc.get('info') or {}).get('estado', {}).get('md5'),
            'modos': rc.get('modos')}, ensure_ascii=False, indent=1))
        LOG('5. Relatório: %s' % os.path.join(pasta, 'relatorio_versao.md'))


def soma_frac(acum, v, fr):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return round((acum or 0) + v * fr, 6)
    if isinstance(v, list):
        acum = list(acum) if isinstance(acum, list) else []
        for i, x in enumerate(v):
            if i < len(acum):
                acum[i] = soma_frac(acum[i], x, fr)
            else:
                acum.append(soma_frac(None, x, fr))
        return acum
    return acum if acum is not None else v


GERADOS_FIXOS = {os.path.normcase(x) for x in ('Abrir ARGOS VERSAO.bat', os.path.join('site', 'versao.json'))}


def main():
    ap = argparse.ArgumentParser(description='Monta a versão ARGOS (cópia com a reclassificação de trechos).')
    ap.add_argument('--origem', default=ORIGEM_PADRAO, help='pasta do ARGOS (padrão: a deste montador)')
    ap.add_argument('--destino', default=None, help='padrão: pasta irmã ARGOS-VERSAO')
    ap.add_argument('--reclass', default=None, help='padrão: <origem>\\gis\\reclass_v2')
    ap.add_argument('--porta', type=int, default=PORTA_PADRAO)
    ap.add_argument('--sem-reclass', action='store_true')
    ap.add_argument('--sem-fallback-geometria', action='store_true')
    ap.add_argument('--sem-t3', action='store_true')
    ap.add_argument('--t3-timeout', type=int, default=1800)
    ap.add_argument('--forcar', action='store_true')
    ap.add_argument('--excluir', action='append', default=[], metavar='CAMINHO',
                    help='não copia este caminho relativo (ou padrão glob), ex.: --excluir site/dados/tiles; repetível')
    a = ap.parse_args()
    a.origem = os.path.abspath(a.origem)
    if not os.path.isfile(os.path.join(a.origem, 'site', 'index.html')):
        raise SystemExit('Origem sem site\\index.html: %s' % a.origem)
    a.destino = os.path.abspath(a.destino or os.path.join(os.path.dirname(a.origem), 'ARGOS-VERSAO'))
    a.reclass = os.path.abspath(a.reclass or os.path.join(a.origem, 'gis', 'reclass_v2'))
    LOG.abre(os.path.join(a.destino, '_versao', 'montagem.log'))
    LOG('Montador da versão ARGOS · origem %s · destino %s · reclass %s · porta %d' % (a.origem, a.destino, a.reclass, a.porta))
    m = Montador(a)
    t0 = time.time()
    m.copia()          # incremental: só o que mudou na origem e o que o montador mudou na rodada anterior
    m.nome()
    m.porta()
    if not a.sem_reclass:
        m.reclass()
    else:
        LOG('4. Reclassificação: pulada (--sem-reclass)')
    m.relatorio()
    LOG('Pronto em %.0f s. Abrir: "%s"' % (time.time() - t0, os.path.join(a.destino, 'Abrir ARGOS VERSAO.bat')))
    if LOG.avisos:
        LOG('%d avisos — ver _versao\\relatorio_versao.md ("O que não deu").' % len(LOG.avisos))


if __name__ == '__main__':
    main()
