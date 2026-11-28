# Reclassificação ARGOS v2 dos trechos de média tensão: T1 = intermunicipal, T2 = ramal (letras pelas proteções),
# T3 = depois da chave fusível ou da chave faca (cabeça de derivação). Regras em REGRAS_RECLASSIFICACAO_ARGOS.md (mesma pasta).
#
# Só LÊ: site\dados\alimentadores\<COD>.json (árvore e classes do ARGOS 2.0), site\alimentadores\<COD>\limpeza.js,
# inspecao.js e manutencao.js (OS do site), a base GIS (urbano_rural) e %LOCALAPPDATA%\ARGOS\indice_gis.sqlite (OS → ativo).
# Só GRAVA nesta pasta (gis\reclass_v2): estado_reclass.txt, trechos_reclass.json, os_reclass.sqlite, metricas.json
# e conferencia_dados.js (dados do mapa de conferência).
#
# Uso: py -3 -X utf8 gera_reclass_v2.py            (todos os alimentadores)
#      py -3 -X utf8 gera_reclass_v2.py AL01020023 (só os indicados; não grava o estado nem as OS)
import collections
import json
import math
import os
import re
import sqlite3
import sys
import time
import unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
GIS = os.path.dirname(AQUI)
sys.path.insert(0, GIS)
import gis_lib as G  # noqa: E402

SITE = os.path.join(G.ARGOS, 'site')
DA = os.path.join(SITE, 'dados', 'alimentadores')
PAG = os.path.join(SITE, 'alimentadores')

# ---------------- parâmetros (seção 3 e 7 do documento de regras) ----------------
MIN_KM_ENTRADA = 1.0        # travessia de divisa vira âncora com >= 1 km de rede contínua no município de chegada
URB_MIN_M = 200.0           # sede de outro município conta com >= 200 m de rede dentro da área urbana
T1_PASSA_FUSIVEL = False    # Dúvida 1: False = o T1 para antes do fusível (T3 manda)
DIVISA_ATRAS_FUSIVEL = 'descarta'   # divisa cruzada só dentro de T3: 'descarta' (sem T1) ou 'prefixo' (T1 até o fusível)
FACA_ABRE_T3 = True         # Dúvida 2: faca cabeça de derivação abre T3
FACAS = ('88', '80', '90')  # chave faca (GIS Style Subcode CF)
FACA_DERIV_M = 100.0        # distância máxima da faca até o poste de derivação
TOCO_M = 100.0              # derivação sem proteção com até 100 m de rede antes da 1ª proteção entra no T1 (R1.6)
OS_TOL_M = 50.0             # OS pontual: vão mais próximo até 50 m ...
OS_TOL_LONGE_M = 150.0      # ... e até 150 m como "perto_longe"
DP_TOL_M = 15.0             # simplificação das linhas do estado_reclass.txt (como gis/gera_rede_gis.py)
PROTECAO_T3 = ('03', '33', '02', '40', '41')   # abrem T3 no ARGOS 2.0 (herdado)

CONFERENCIA = ['LD01065015', 'LD03010004', 'AL01042078', 'AL01031076', 'AL01099059', 'AL04060122', 'AL01020023',
               'AL01003036', 'AL01005098', 'AL01016065', 'LD02059122', 'AL01035052', 'AL01001037']


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def letras(i):
    """0 → A, 25 → Z, 26 → AA… (igual ao alimentador/trechos.py)"""
    s, i = '', i + 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def carrega_js(p):
    with open(p, encoding='utf-8') as f:
        s = f.read()
    i = s.index('=')
    s = s[i + 1:].strip()
    if s.endswith(';'):
        s = s[:-1]
    return json.loads(s)


# ---------------- áreas urbanas (sedes e distritos) ----------------
class Urbano:
    CEL = 0.05

    def __init__(self):
        base = G.pasta_gpkg()
        if not base:
            raise SystemExit('Não achei a base GIS (rede_gsa_complementares.gpkg).')
        con = sqlite3.connect('file:%s?mode=ro' % os.path.join(base, 'rede_gsa_complementares.gpkg').replace(os.sep, '/'),
                              uri=True, timeout=60)
        srs = G.srs_da_camada(con, 'urbano_rural')
        self.polys, self.grade = [], collections.defaultdict(list)
        for nome, tipo, blob in con.execute('select Name, Tipo, geom from urbano_rural'):
            if tipo != 'Urbano':
                continue
            for anel in G.geom(blob):
                r = self._sem_espinho([G.para_ll(srs, x, y) for x, y in anel])
                if len(r) < 3:
                    continue
                las = [p[0] for p in r]
                los = [p[1] for p in r]
                bb = (min(las), max(las), min(los), max(los))
                k = len(self.polys)
                self.polys.append((nome, r, bb))
                for i in range(int(bb[0] // self.CEL), int(bb[1] // self.CEL) + 1):
                    for j in range(int(bb[2] // self.CEL), int(bb[3] // self.CEL) + 1):
                        self.grade[(i, j)].append(k)
        con.close()

    @staticmethod
    def _sem_espinho(r):
        """Tira vértices "espinho" (erro de digitalização: GOIATINS, ITACAJA, FILADELFIA… têm um vértice a dezenas
        de km da cidade): fica o vértice a até max(3 km, 4 × a distância mediana) do centro mediano do anel."""
        if len(r) < 4:
            return r
        la = sorted(p[0] for p in r)[len(r) // 2]
        lo = sorted(p[1] for p in r)[len(r) // 2]
        k = 111320 * math.cos(math.radians(la))
        dd = [math.hypot((p[0] - la) * 110574, (p[1] - lo) * k) for p in r]
        lim = max(3000.0, 4 * sorted(dd)[len(dd) // 2])
        return [p for p, x in zip(r, dd) if x <= lim]

    @staticmethod
    def _pip(lat, lon, r):
        dentro, j = False, len(r) - 1
        for i in range(len(r)):
            yi, xi = r[i]
            yj, xj = r[j]
            if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                dentro = not dentro
            j = i
        return dentro

    def onde(self, lat, lon):
        for k in self.grade.get((int(lat // self.CEL), int(lon // self.CEL)), ()):
            nome, r, bb = self.polys[k]
            if bb[0] <= lat <= bb[1] and bb[2] <= lon <= bb[3] and self._pip(lat, lon, r):
                return nome
        return None


# ---------------- reclassificação de um alimentador ----------------
def reclassifica(d, urb):
    al = d['alimentador']
    V = d['vaos']
    TA = d['trechos']
    nv = len(V)
    cls_ant = [TA[v[4]]['classe'] for v in V]
    nome_ant = [TA[v[4]]['nome'] for v in V]
    ext = [v[5] for v in V]
    ch = collections.defaultdict(list)
    arr, par = {}, {}
    for i, v in enumerate(V):
        ch[v[6]].append(i)
        arr[v[7]] = i
        par[v[7]] = v[6]
    raiz = TA[0]['inicio']['poste']
    if raiz in arr or raiz not in ch:
        raiz = next(v[6] for v in V if v[6] not in arr)
    ordem = [raiz]
    for n in ordem:
        ordem.extend(V[i][7] for i in ch[n])
    alcancado = set(ordem)
    sem_topo = [i for i in range(nv) if V[i][6] not in alcancado]

    # coordenada e município de cada nó
    ll = {raiz: (V[ch[raiz][0]][1], V[ch[raiz][0]][0])}
    for i, v in enumerate(V):
        ll.setdefault(v[6], (v[1], v[0]))
        ll[v[7]] = (v[3], v[2])
    mun = {raiz: next((V[i][8] for i in ch[raiz] if V[i][8]), None)}
    for n in ordem[1:]:
        mun[n] = V[arr[n]][8] or mun[par[n]]
    m0 = mun[raiz]
    # SE na divisa: se a rede contínua do DJ no município dele não chega a MIN_KM_ENTRADA, o DJ é tratado como do
    # município vizinho com mais rede encostada nesse pedaço (evita "T1" de poucos metros só porque o pórtico da SE
    # caiu do outro lado do limite)
    se_na_divisa = None
    r0, soma0, pilha, viz = [raiz], 0.0, [raiz], collections.Counter()
    while pilha:
        x = pilha.pop()
        for i in ch[x]:
            c = V[i][7]
            if mun[c] == m0:
                soma0 += ext[i]
                r0.append(c)
                pilha.append(c)
            else:
                viz[mun[c]] += 1
    if soma0 < MIN_KM_ENTRADA * 1000 and viz:
        kmm = collections.Counter()
        for v in V:
            kmm[v[8]] += v[5]
        novo = max(viz, key=lambda m: kmm[m])
        se_na_divisa = dict(de=m0, para=novo, m=round(soma0, 1))
        for x in r0:
            mun[x] = novo
        m0 = novo
    dist = {raiz: 0.0}
    for n in ordem[1:]:
        dist[n] = dist[par[n]] + ext[arr[n]]

    # chaves por poste
    chaves = collections.defaultdict(list)
    for c in d['chaves']:
        chaves[c['poste']].append(c)
    tem = lambda n, tipos: any(c['tipo'] in tipos for c in chaves.get(n, ()))
    nome_chave = lambda n, tipos: next((c['nome'] for c in chaves.get(n, ()) if c['tipo'] in tipos), None)

    # ---- âncoras do T1 ----
    urbano_no = {n: urb.onde(*ll[n]) for n in ordem[1:]}
    ancoras = []                                   # (nó, tipo, município, detalhe)
    urb_m = collections.defaultdict(float)
    prim_urb = {}
    for n in ordem[1:]:
        if urbano_no[n] and mun[n] and mun[n] != m0:
            urb_m[mun[n]] += ext[arr[n]]
            if mun[n] not in prim_urb or dist[n] < dist[prim_urb[mun[n]]]:
                prim_urb[mun[n]] = n
    for M, n in prim_urb.items():
        if urb_m[M] >= URB_MIN_M:
            ancoras.append((n, 'sede', M, urbano_no[n]))
    visto = set()
    for n in ordem[1:]:
        p = par[n]
        if p == raiz:
            mp = m0
        else:
            mp = mun[p]
        if not mun[n] or mun[n] == mp or n in visto:
            continue
        M, soma, pilha = mun[n], ext[arr[n]], [n]
        visto.add(n)
        while pilha:                               # rede contínua no município de chegada
            x = pilha.pop()
            for i in ch[x]:
                c = V[i][7]
                if mun[c] == M:
                    soma += ext[i]
                    visto.add(c)
                    pilha.append(c)
        if soma >= MIN_KM_ENTRADA * 1000:
            ancoras.append((n, 'divisa', M, round(soma / 1000, 2)))

    # ---- T1: caminhos DJ → âncora, só em T1/T2 antigos (R1.2) ----
    t1 = set()
    info_anc = []
    for n, tipo, M, det in ancoras:
        cam, x = [], n
        while x != raiz:
            cam.append(arr[x])
            x = par[x]
        cam.reverse()
        corte, pref = None, []
        for i in cam:
            if cls_ant[i] == 'T3' and not T1_PASSA_FUSIVEL:
                corte = nome_ant[i]
                break
            pref.append(i)
        # R1.2: divisa que só é cruzada dentro de T3 não faz T1 (a ligação é um ramal de fusível);
        # sede atrás de fusível faz T1 até o fusível (caminho de suprimento da cidade)
        usa = not (corte and tipo == 'divisa' and DIVISA_ATRAS_FUSIVEL == 'descarta')
        if usa:
            t1.update(pref)
        info_anc.append(dict(no=n, tipo=tipo, mun=M, det=det, km_ate=round(dist[n] / 1000, 2), corte_t3=corte,
                             usada=usa, lat=round(ll[n][0], 6), lon=round(ll[n][1], 6)))

    # ---- sub-árvores ----
    t1_abaixo, rl_abaixo, ext12 = {}, {}, {}
    for n in reversed(ordem):
        t1_abaixo[n] = any(i in t1 or t1_abaixo[V[i][7]] for i in ch[n])
        rl_abaixo[n] = any(tem(V[i][7], ('79',)) or rl_abaixo[V[i][7]] for i in ch[n])
        ext12[n] = sum((ext[i] if cls_ant[i] != 'T3' else 0) + ext12[V[i][7]] for i in ch[n])

    # ---- T3 das facas (R3.2) ----
    t3_faca = {}                                    # vão -> nó da faca
    facas_info = collections.Counter()
    cabecas_faca = []
    if FACA_ABRE_T3:
        nos_faca = sorted((n for n in chaves if n in arr and tem(n, FACAS)), key=lambda n: dist[n])
        for n in nos_faca:
            i0 = arr[n]
            if cls_ant[i0] == 'T3' or i0 in t3_faca:
                facas_info['dentro_T3'] += 1
                continue
            if not ch[n] or all(cls_ant[i] == 'T3' for i in ch[n]):
                facas_info['sem_rede_T1T2_depois'] += 1
                continue
            if i0 in t1 or t1_abaixo[n]:
                facas_info['no_caminho_T1'] += 1
                continue
            if rl_abaixo[n] or tem(n, ('79', 'DJ')):
                facas_info['religador_depois'] += 1
                continue
            x, dd, deriv = n, 0.0, None
            while x != raiz:
                p = par[x]
                dd += ext[arr[x]]
                if len(ch[p]) >= 2:
                    deriv = p
                    break
                if tem(p, ('DJ', '79') + PROTECAO_T3) or dd > FACA_DERIV_M:
                    break
                x = p
            if deriv is None or dd > FACA_DERIV_M:
                facas_info['em_serie'] += 1
                continue
            meu = ext12[x] + ext[arr[x]]
            outro = max(ext12[V[i][7]] + (ext[i] if cls_ant[i] != 'T3' else 0) for i in ch[deriv] if V[i][7] != x)
            if meu >= outro:
                facas_info['lado_maior'] += 1
                continue
            facas_info['abre_T3'] += 1
            cabecas_faca.append(n)
            pilha = [n]
            while pilha:
                y = pilha.pop()
                for i in ch[y]:
                    if cls_ant[i] != 'T3' and i not in t1:
                        t3_faca[i] = n
                        pilha.append(V[i][7])

    # ---- tocos (R1.6): derivação sem proteção que sai do T1 e tem até TOCO_M de rede T1/T2 antes da primeira
    # proteção (fusível, faca que abriu T3, religador) entra no T1, como no ARGOS 2.0 ("derivação em poste sem ativo
    # continua no T1"); sem isso o T1 fica cheio de pedacinhos de T2 de um vão entre o tronco e o fusível ----
    tocos = 0
    if TOCO_M:
        for n in [n for n in ordem if (n == raiz and t1) or arr.get(n) in t1]:
            for i in ch[n]:
                if i in t1 or cls_ant[i] == 'T3' or i in t3_faca:
                    continue
                soma, vs, pilha, ok = ext[i], [i], [V[i][7]], True
                while pilha and ok:
                    x = pilha.pop()
                    if tem(x, ('79',) + FACAS) or x in cabecas_faca:
                        continue
                    for k in ch[x]:
                        if cls_ant[k] == 'T3' or k in t3_faca:
                            continue
                        soma += ext[k]
                        vs.append(k)
                        pilha.append(V[k][7])
                        if soma > TOCO_M:
                            ok = False
                            break
                if ok and soma <= TOCO_M:
                    t1.update(vs)
                    tocos += 1

    # ---- classe e chave do trecho por vão ----
    ref = {raiz: raiz}
    for n in ordem[1:]:
        ref[n] = n if tem(n, ('79',)) else ref[par[n]]
    classe = [None] * nv
    chave = [None] * nv
    for i in range(nv):
        if cls_ant[i] == 'T3':
            classe[i], chave[i] = 'T3', ('old', nome_ant[i])
        elif i in t1:
            classe[i], chave[i] = 'T1', ('T1',)
        elif i in t3_faca:
            classe[i], chave[i] = 'T3', ('faca', t3_faca[i])
        else:
            classe[i] = 'T2'
            o = V[i][6]
            chave[i] = ('T2', ref[o] if o in ref else raiz)

    # ---- nomes (R2.3 e R3.2) ----
    ant_t2 = {t['inicio']['poste']: t['nome'] for t in TA if t['classe'] == 'T2'}
    usados = {t['nome'] for t in TA}
    nome_de = {('T1',): 'T1'}
    k_t2 = sorted({k for k in chave if k[0] == 'T2'}, key=lambda k: dist.get(k[1], 0))
    for k in k_t2:
        if k[1] in ant_t2 and k[1] != raiz:
            nome_de[k] = ant_t2[k[1]]
    j = 0
    for k in k_t2:
        if k in nome_de:
            continue
        while 'T2-' + letras(j) in usados:
            j += 1
        nome_de[k] = 'T2-' + letras(j)
        usados.add(nome_de[k])
    j = 0
    for k in sorted({k for k in chave if k[0] == 'faca'}, key=lambda k: dist[k[1]]):
        while 'T3-' + letras(j) in usados:
            j += 1
        nome_de[k] = 'T3-' + letras(j)
        usados.add(nome_de[k])
    for k in set(chave):
        if k[0] == 'old':
            nome_de[k] = k[1]
    trecho = [nome_de[chave[i]] for i in range(nv)]

    # ---- trechos ----
    info_ant = {t['nome']: t for t in TA}
    TR = {}
    for i in range(nv):
        nmt = trecho[i]
        t = TR.get(nmt)
        if t is None:
            t = TR[nmt] = dict(trecho=nmt, classe=classe[i], km=0.0, vaos=0, municipios=collections.Counter(),
                               antes=collections.Counter(), _k=chave[i], saidas=[])
        t['km'] += ext[i] / 1000
        t['vaos'] += 1
        t['municipios'][V[i][8] or '?'] += ext[i] / 1000
        t['antes'][nome_ant[i]] += ext[i] / 1000
        o = V[i][6]
        if o != raiz and o in arr and trecho[arr[o]] != nmt:
            t['saidas'].append(o)
        elif o == raiz:
            t['saidas'].append(o)

    def equip(n, tipos=None):
        cs = chaves.get(n, [])
        c = next((c for c in cs if tipos is None or c['tipo'] in tipos), None)
        la, lo = ll[n]
        if c:
            return dict(chave=c['nome'], tipo=c['tipo'], poste=n, lat=round(la, 6), lon=round(lo, 6))
        return dict(chave=None, tipo='poste', poste=n, lat=round(la, 6), lon=round(lo, 6))

    saida = []
    for nmt, t in TR.items():
        k = t.pop('_k')
        if k[0] == 'T1':
            ini = equip(raiz, ('DJ',))
            nm_mun = {m['cod']: m['nome'] for m in d.get('municipios', [])}
            fim = [('%s %s' % (a['tipo'], nm_mun.get(a['mun'], a['mun']))) +
                   (' (para antes do %s)' % a['corte_t3'] if a['corte_t3'] else '')
                   for a in info_anc if a['usada']]
        elif k[0] == 'T2':
            ini = equip(k[1], ('DJ', '79'))
            fim = []
        elif k[0] == 'faca':
            ini = equip(k[1], FACAS)
            fim = []
        else:
            ta = info_ant.get(nmt, {})
            i0 = ta.get('inicio', {})
            ini = dict(chave=i0.get('chave'), tipo=i0.get('tipo'), poste=i0.get('poste'),
                       lat=(i0.get('lonlat') or [0, 0])[1], lon=(i0.get('lonlat') or [0, 0])[0])
            fim = ta.get('fim', [])
        n0 = ini['poste']
        pai = trecho[arr[n0]] if n0 in arr else None
        pedacos = len(set(t['saidas']))
        saida.append(dict(trecho=nmt, classe=t['classe'], km=round(t['km'], 3), vaos=t['vaos'], inicio=ini, pai=pai,
                          fim=fim, pedacos=pedacos, saidas=sorted(set(t['saidas']), key=lambda n: dist.get(n, 0))[:20],
                          municipios={m: round(x, 3) for m, x in t['municipios'].most_common()},
                          antes={m: round(x, 3) for m, x in t['antes'].most_common()},
                          novo=(k[0] in ('T2',) and nmt not in info_ant) or k[0] == 'faca'))
    ordem_cls = {'T1': 0, 'T2': 1, 'T3': 2}
    saida.sort(key=lambda t: (ordem_cls[t['classe']], len(t['trecho']), t['trecho']))

    # métricas internas de coerência
    erros = []
    if any(classe[i] is None for i in range(nv)):
        erros.append('vão sem classe')
    for i in t1:
        if cls_ant[i] == 'T3' and not T1_PASSA_FUSIVEL:
            erros.append('T1 em T3 antigo')
            break
    for i in range(nv):
        if cls_ant[i] == 'T3' and classe[i] != 'T3' and not T1_PASSA_FUSIVEL:
            erros.append('T3 antigo mudou')
            break
    for i in t1:                                   # T1 conectado ao DJ
        o = V[i][6]
        if o != raiz and arr.get(o) not in t1:
            erros.append('T1 desconectado')
            break
    nomes = [t['trecho'] for t in saida]
    if len(nomes) != len(set(nomes)):
        erros.append('nome repetido')
    km_ant = collections.Counter()
    km_nov = collections.Counter()
    for i in range(nv):
        km_ant[cls_ant[i]] += ext[i] / 1000
        km_nov[classe[i]] += ext[i] / 1000
    if abs(sum(km_ant.values()) - sum(km_nov.values())) > 1e-6:
        erros.append('km não conserva')
    resumo = dict(alimentador=al, se=d.get('se'), se_nome=d.get('se_nome'), polo=d.get('polo'), mun_dj=m0,
                  km=round(sum(ext) / 1000, 3), vaos=nv,
                  antes={c: round(km_ant[c], 3) for c in ('T1', 'T2', 'T3')},
                  depois={c: round(km_nov[c], 3) for c in ('T1', 'T2', 'T3')},
                  trechos_antes=len(TA), trechos_depois=len(saida), ancoras=info_anc, facas=dict(facas_info),
                  sem_topologia=len(sem_topo), erros=erros, se_na_divisa=se_na_divisa, tocos_t1=tocos,
                  municipios={m['cod']: m['nome'] for m in d.get('municipios', [])})
    ctx = dict(V=V, ch=ch, arr=arr, par=par, raiz=raiz, ll=ll, chaves=chaves, classe=classe, trecho=trecho,
               cls_ant=cls_ant, nome_ant=nome_ant, cabecas_faca=cabecas_faca, saida=saida)
    return resumo, saida, ctx


# ---------------- polilinha codificada (como gis/gera_rede_gis.py) ----------------
def enc_num(v):
    v = ~(v << 1) if v < 0 else v << 1
    s = []
    while v >= 0x20:
        s.append(chr((0x20 | (v & 0x1f)) + 63))
        v >>= 5
    s.append(chr(v + 63))
    return ''.join(s)


def dp(pts, tol):
    """Douglas-Peucker em metros (pts em x, y locais)."""
    if len(pts) < 3:
        return list(range(len(pts)))
    manter = [False] * len(pts)
    manter[0] = manter[-1] = True
    pilha, t2 = [(0, len(pts) - 1)], tol * tol
    while pilha:
        a, b = pilha.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        mx, mi = -1.0, -1
        for i in range(a + 1, b):
            x, y = pts[i]
            if L2 == 0:
                dd = (x - x1) ** 2 + (y - y1) ** 2
            else:
                t = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / L2))
                dd = (x - x1 - t * dx) ** 2 + (y - y1 - t * dy) ** 2
            if dd > mx:
                mx, mi = dd, i
        if mx > t2:
            manter[mi] = True
            pilha += [(a, mi), (mi, b)]
    return [i for i, m in enumerate(manter) if m]


def cadeias(ctx, chave):
    """Linhas contínuas (listas de (lat, lon)) por chave(i) (classe, trecho…), seguindo a árvore a partir do DJ.
    Um vão continua a linha do vão que chega no seu nó quando os dois têm a mesma chave (só o 1º filho continua)."""
    V, ch, arr = ctx['V'], ctx['ch'], ctx['arr']
    k = [chave(i) for i in range(len(V))]
    linhas = collections.defaultdict(list)
    cont = {}
    ordem, pilha = [], [ctx['raiz']]
    while pilha:
        n = pilha.pop()
        ordem.append(n)
        pilha.extend(V[i][7] for i in ch[n])
    feitos = set()
    for n in ordem:
        a = arr.get(n)
        usado = False
        for i in ch[n]:
            if k[i] is None:
                continue
            v = V[i]
            feitos.add(i)
            if not usado and a is not None and a in cont and k[a] == k[i]:
                L = cont.pop(a)
                L.append((v[3], v[2]))
                usado = True
            else:
                L = [(v[1], v[0]), (v[3], v[2])]
                linhas[k[i]].append(L)
            cont[i] = L
    for i in range(len(V)):                        # vãos fora da árvore (sem topologia): um pedaço cada
        if i not in feitos and k[i] is not None:
            v = V[i]
            linhas[k[i]].append([(v[1], v[0]), (v[3], v[2])])
    return linhas


def simplifica(linha, tol):
    la0 = linha[0][0]
    kx = 111320 * math.cos(math.radians(la0))
    xy = [(p[1] * kx, p[0] * 110574) for p in linha]
    return [linha[i] for i in dp(xy, tol)]


# ---------------- OS ----------------
def categoria(esq):
    s = (esq or '').upper()
    if s.startswith('INSP'):
        return 'inspecao'
    if re.search(r'PODA|LIMPEZA DE FAIXA|RO[CÇ]ADA|FAIXA', s):
        return 'limpeza_faixa'
    if re.search(r'MEDIDOR|LIGA[CÇ][AÃ]O|CORTE|RELIGA[CÇ]|PADR[AÃ]O|LEITURA|FISCALIZ|VISTORIA', s):
        return 'outros'
    if s.startswith(('MC', 'MP', 'MD', 'MANUT')):
        return 'manutencao'
    return 'outros'


class IndiceVaos:
    """Grade simples dos vãos de um alimentador para o vão mais próximo de um ponto."""
    CEL = 0.004

    def __init__(self, V):
        self.V = V
        self.g = collections.defaultdict(list)
        for i, v in enumerate(V):
            for j in range(int(min(v[1], v[3]) // self.CEL), int(max(v[1], v[3]) // self.CEL) + 1):
                for k in range(int(min(v[0], v[2]) // self.CEL), int(max(v[0], v[2]) // self.CEL) + 1):
                    self.g[(j, k)].append(i)

    def perto(self, lat, lon, tol):
        kx = 111320 * math.cos(math.radians(lat))
        ky = 110574
        r = int(tol / 400) + 1
        cj, ck = int(lat // self.CEL), int(lon // self.CEL)
        melhor = None
        vistos = set()
        for j in range(cj - r, cj + r + 1):
            for k in range(ck - r, ck + r + 1):
                for i in self.g.get((j, k), ()):
                    if i in vistos:
                        continue
                    vistos.add(i)
                    v = self.V[i]
                    x1, y1 = (v[0] - lon) * kx, (v[1] - lat) * ky
                    x2, y2 = (v[2] - lon) * kx, (v[3] - lat) * ky
                    dx, dy = x2 - x1, y2 - y1
                    L2 = dx * dx + dy * dy
                    t = 0 if L2 == 0 else max(0, min(1, -(x1 * dx + y1 * dy) / L2))
                    dd = math.hypot(x1 + t * dx, y1 + t * dy)
                    if melhor is None or dd < melhor[0]:
                        melhor = (dd, i)
        if melhor and melhor[0] <= tol:
            return melhor
        return None


def norm_os(s):
    return re.sub(r'\s+', ' ', str(s or '').strip().upper())


def main():
    so = [a.upper() for a in sys.argv[1:]]
    t0 = time.time()
    urb = Urbano()
    log('áreas urbanas: %d anéis' % len(urb.polys))
    arquivos = sorted(f for f in os.listdir(DA) if f.endswith('.json'))
    if so:
        arquivos = [f for f in arquivos if f[:-5] in so]

    # ---- OS do índice, agrupadas pelo alimentador do ativo (senão o da OS) ----
    os_idx = collections.defaultdict(list)
    os_meta = {}
    sem_al = []
    ind = G.arquivo_indice()
    if not so and os.path.isfile(ind):
        db = sqlite3.connect('file:%s?mode=ro' % ind.replace(os.sep, '/'), uri=True, timeout=60)
        q = ('select o.num, o.metodo, o.dist, o.esquema, o.situacao, o.al, o.criada, o.fim, o.lat, o.lon, '
             'e.cam, e.rot, e.al, e.lat, e.lon from os o left join e on e.id = o.e')
        for num, met, dist, esq, sit, al, cri, fim, la, lo, cam, rot, eal, ela, elo in db.execute(q):
            os_meta[num] = dict(esquema=esq, situacao=sit, al=al, criada=cri, fim=fim, metodo_indice=met,
                                categoria=categoria(esq))
            alvo = eal or al
            reg = (num, met, cam, rot, ela if ela is not None else la, elo if elo is not None else lo, al)
            if alvo:
                os_idx[alvo].append(reg)
            else:
                sem_al.append(reg)
        db.close()
        log('OS no índice: %d (%d sem alimentador)' % (len(os_meta), len(sem_al)))

    resumos, todos_trechos = [], {}
    estado_cols = []
    vao_rows, os_rows, os_tr_rows = [], {}, []
    conf = {}
    pend_poste = collections.defaultdict(list)     # OS em poste que não está no alimentador esperado

    def grava_os(num, al, i, metodo, dd, ctx, fonte, cat=None, extra=None):
        r = os_rows.get(num)
        V = ctx['V']
        novo = dict(num=num, al_vao=al, vao=i + 1 if i is not None else None, metodo=metodo,
                    dist_m=round(dd, 1) if dd is not None else None, fonte=fonte,
                    classe_ant=ctx['cls_ant'][i] if i is not None else None,
                    trecho_ant=ctx['nome_ant'][i] if i is not None else None,
                    classe=ctx['classe'][i] if i is not None else None,
                    trecho=ctx['trecho'][i] if i is not None else None, categoria=cat)
        pri = {'vaos_site': 0, 'chave': 1, 'poste': 1, 'poste_site': 1, 'perto': 2, 'perto_longe': 3, 'sem': 9}
        if r is None or pri.get(metodo, 5) < pri.get(r['metodo'], 5):
            if r and not cat:
                novo['categoria'] = r.get('categoria')
            os_rows[num] = novo

    n_al = 0
    for fn in arquivos:
        with open(os.path.join(DA, fn), encoding='utf-8') as f:
            d = json.load(f)
        al = d['alimentador']
        resumo, trs, ctx = reclassifica(d, urb)
        n_al += 1
        resumos.append(resumo)
        todos_trechos[al] = trs
        V = ctx['V']
        for i, v in enumerate(V):
            vao_rows.append((al, i + 1, v[6], v[7], v[5], v[8], ctx['cls_ant'][i], ctx['nome_ant'][i], ctx['classe'][i],
                             ctx['trecho'][i]))
        # estado: T1, T2, T3
        cols = [al]
        por_cls = cadeias(ctx, lambda i: ctx['classe'][i])
        for c in ('T1', 'T2', 'T3'):
            cols.append([simplifica(L, DP_TOL_M) for L in por_cls.get(c, [])])
        estado_cols.append(cols)
        if al in CONFERENCIA:
            conf[al] = dados_conferencia(d, resumo, trs, ctx)

        if not so:
            # ---- OS do site: limpeza e inspeção (vãos), manutenção (poste) ----
            pasta = os.path.join(PAG, al)
            nos_chave = {c['nome']: c['poste'] for c in d['chaves']}
            abre = {}                               # nó -> trecho que ele abre
            for t in trs:
                if t['inicio'].get('poste'):
                    abre.setdefault(t['inicio']['poste'], (t['trecho'], t['classe']))
            for nomejs, cat in (('limpeza.js', 'limpeza_faixa'), ('inspecao.js', 'inspecao')):
                p = os.path.join(pasta, nomejs)
                if not os.path.isfile(p):
                    continue
                J = carrega_js(p)
                lista = J.get('os', [])
                por_os = collections.defaultdict(collections.Counter)
                por_os_vao = {}
                for tr_id, idxs in (J.get('vaos') or {}).items():
                    i = int(tr_id.split('-')[1]) - 1
                    if not 0 <= i < len(V):
                        continue
                    for k in idxs:
                        if 0 <= k < len(lista):
                            num = norm_os(lista[k].get('os_completa') or lista[k].get('os'))
                            por_os[num][(ctx['trecho'][i], ctx['classe'][i], ctx['nome_ant'][i], ctx['cls_ant'][i])] += V[i][5]
                            por_os_vao.setdefault(num, i)
                for num, cnt in por_os.items():
                    (trn, cln, tra, cla), m = cnt.most_common(1)[0]
                    for (a, b, c_, d_), mm in cnt.items():
                        os_tr_rows.append((num, al, a, b, c_, d_, round(mm, 1), nomejs[:-3]))
                    r = os_rows.get(num)
                    if r is None or r['metodo'] != 'vaos_site' or (r.get('_m') or 0) < m:
                        os_rows[num] = dict(num=num, al_vao=al, vao=por_os_vao[num] + 1, metodo='vaos_site', dist_m=None,
                                            fonte=nomejs[:-3], classe_ant=cla, trecho_ant=tra, classe=cln, trecho=trn,
                                            categoria=cat, _m=m)
            p = os.path.join(pasta, 'manutencao.js')
            if os.path.isfile(p):
                for o in carrega_js(p).get('os', []):
                    num = norm_os(o.get('os_completa') or o.get('os'))
                    i = ctx['arr'].get(str(o.get('poste') or ''))
                    if i is not None:
                        grava_os(num, al, i, 'poste_site', None, ctx, 'manutencao', 'manutencao')
                    elif o.get('ll'):
                        pass                       # sai pelo índice (coordenada) logo abaixo
            # ---- OS do índice ----
            iv = None
            for (num, met, cam, rot, la, lo, oal) in os_idx.get(al, ()):
                cat = os_meta[num]['categoria']
                if num in os_rows and os_rows[num]['metodo'] == 'vaos_site':
                    continue
                if met in ('area', 'sem') or cam is None:
                    grava_os(num, al, None, 'sem', None, ctx, 'indice', cat)
                    continue
                i, metodo, dd = None, None, None
                if cam == 'po':
                    n = str(rot)
                    if n in ctx['arr']:
                        i, metodo = ctx['arr'][n], 'poste'
                    elif n == ctx['raiz'] and ctx['ch'][n]:
                        i, metodo = ctx['ch'][n][0], 'poste'
                elif cam == 'is':
                    n = nos_chave.get(str(rot))
                    if n is not None:
                        if n in abre:
                            # chave que abre trecho: a OS vai para a zona que ela protege (1º vão do trecho)
                            alvo = abre[n][0]
                            i = next((k for k in ctx['ch'][n] if ctx['trecho'][k] == alvo), None)
                        if i is None:
                            i = ctx['arr'].get(n) if n in ctx['arr'] else (ctx['ch'][n][0] if ctx['ch'][n] else None)
                        if i is not None:
                            metodo = 'chave'
                if i is None and la is not None:
                    if iv is None:
                        iv = IndiceVaos(V)
                    r = iv.perto(la, lo, OS_TOL_LONGE_M)
                    if r:
                        dd, i = r
                        metodo = 'perto' if dd <= OS_TOL_M else 'perto_longe'
                if i is None:
                    if cam == 'po':
                        pend_poste[str(rot)].append((num, cat))
                    grava_os(num, al, None, 'sem', None, ctx, 'indice', cat)
                else:
                    grava_os(num, al, i, metodo, dd, ctx, 'indice', cat)
        if n_al % 40 == 0:
            log('%d alimentadores' % n_al)
    log('%d alimentadores reclassificados (%.0f s)' % (n_al, time.time() - t0))

    # ---- saídas ----
    with open(os.path.join(AQUI, 'trechos_reclass.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(gerado=time.strftime('%Y-%m-%d %H:%M'), regras='REGRAS_RECLASSIFICACAO_ARGOS.md',
                       parametros=dict(MIN_KM_ENTRADA=MIN_KM_ENTRADA, URB_MIN_M=URB_MIN_M, T1_PASSA_FUSIVEL=T1_PASSA_FUSIVEL,
                                       FACA_ABRE_T3=FACA_ABRE_T3, FACAS=FACAS, FACA_DERIV_M=FACA_DERIV_M),
                       alimentadores={r['alimentador']: dict(resumo=r, trechos=todos_trechos[r['alimentador']])
                                      for r in resumos}),
                  f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(AQUI, 'conferencia_dados.js'), 'w', encoding='utf-8') as f:
        f.write('window.CONF = ' + json.dumps(conf, ensure_ascii=False, separators=(',', ':')) + ';\n')
    if so:
        for r in resumos:
            print(json.dumps(r, ensure_ascii=False)[:3000])
        return

    linhas, la0, lo0 = [], 0, 0
    for cols in estado_cols:
        out = [cols[0]]
        for partes in cols[1:]:
            ps = []
            for L in partes:
                pts = []
                for la, lo in L:
                    p = (round(la * 1e4), round(lo * 1e4))
                    if not pts or pts[-1] != p:
                        pts.append(p)
                if len(pts) < 2:
                    continue
                s = []
                for a, b in pts:
                    s.append(enc_num(a - la0) + enc_num(b - lo0))
                    la0, lo0 = a, b
                ps.append(''.join(s))
            out.append(' '.join(ps))
        if any(out[1:]):
            linhas.append('\t'.join(out))
    with open(os.path.join(AQUI, 'estado_reclass.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(linhas) + '\n')
    log('estado_reclass.txt: %d alimentadores' % len(linhas))

    # postes que não estavam no alimentador da OS: procura em todos (2ª passada, só os pendentes)
    if pend_poste:
        achados = 0
        for fn in arquivos:
            with open(os.path.join(DA, fn), encoding='utf-8') as f:
                d = json.load(f)
            nos = {v[7]: i for i, v in enumerate(d['vaos'])}
            hit = [n for n in pend_poste if n in nos]
            if not hit:
                continue
            resumo, trs, ctx = reclassifica(d, urb)
            for n in hit:
                for num, cat in pend_poste[n]:
                    grava_os(num, d['alimentador'], ctx['arr'][n], 'poste', None, ctx, 'indice', cat)
                    achados += 1
        log('OS em poste de outro alimentador: %d ligadas' % achados)

    final = os.path.join(AQUI, 'os_reclass.sqlite')
    arq = final + '.novo'                          # grava ao lado e troca no fim (o OneDrive pode estar lendo o antigo)
    if os.path.exists(arq):
        os.remove(arq)
    db = sqlite3.connect(arq)
    db.executescript('''
    CREATE TABLE vao(al TEXT, vao INTEGER, de TEXT, para TEXT, m REAL, municipio TEXT, classe_ant TEXT, trecho_ant TEXT,
                     classe TEXT, trecho TEXT);
    CREATE TABLE trecho(al TEXT, trecho TEXT, classe TEXT, km REAL, vaos INTEGER, inicio_chave TEXT, inicio_tipo TEXT,
                        inicio_poste TEXT, pai TEXT, municipios TEXT, antes TEXT, novo INTEGER);
    CREATE TABLE os(num TEXT PRIMARY KEY, categoria TEXT, esquema TEXT, situacao TEXT, criada TEXT, fim TEXT, al_os TEXT,
                    al TEXT, vao INTEGER, metodo TEXT, dist_m REAL, fonte TEXT, classe_ant TEXT, trecho_ant TEXT,
                    classe TEXT, trecho TEXT, mudou_classe INTEGER);
    CREATE TABLE os_trecho(num TEXT, al TEXT, trecho TEXT, classe TEXT, trecho_ant TEXT, classe_ant TEXT, m REAL, fonte TEXT);
    CREATE TABLE info(k TEXT PRIMARY KEY, v TEXT);
    ''')
    db.executemany('insert into vao values (?,?,?,?,?,?,?,?,?,?)', vao_rows)
    db.executemany('insert into trecho values (?,?,?,?,?,?,?,?,?,?,?,?)', [
        (al, t['trecho'], t['classe'], t['km'], t['vaos'], t['inicio'].get('chave'), t['inicio'].get('tipo'),
         t['inicio'].get('poste'), t['pai'], json.dumps(t['municipios']), json.dumps(t['antes'], ensure_ascii=False),
         int(bool(t['novo']))) for al, trs in todos_trechos.items() for t in trs])
    for num, meta in os_meta.items():
        if num not in os_rows:
            os_rows[num] = dict(num=num, al_vao=None, vao=None, metodo='sem_al_site', dist_m=None, fonte='indice',
                                classe_ant=None, trecho_ant=None, classe=None, trecho=None, categoria=meta['categoria'])
    lin = []
    for num, r in os_rows.items():
        m = os_meta.get(num, {})
        cat = r.get('categoria') or m.get('categoria')
        lin.append((num, cat, m.get('esquema'), m.get('situacao'), m.get('criada'), m.get('fim'), m.get('al'),
                    r['al_vao'], r['vao'], r['metodo'], r['dist_m'], r['fonte'], r['classe_ant'], r['trecho_ant'],
                    r['classe'], r['trecho'], int(bool(r['classe'] and r['classe_ant'] and r['classe'] != r['classe_ant']))))
    db.executemany('insert into os values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', lin)
    db.executemany('insert into os_trecho values (?,?,?,?,?,?,?,?)', os_tr_rows)
    db.executescript('CREATE INDEX vao_al ON vao(al, vao); CREATE INDEX tr_al ON trecho(al, trecho); '
                     'CREATE INDEX os_al ON os(al, trecho); CREATE INDEX ost_num ON os_trecho(num);')
    db.execute("insert into info values ('gerado', ?)", (time.strftime('%Y-%m-%d %H:%M'),))
    db.execute("insert into info values ('regras', 'REGRAS_RECLASSIFICACAO_ARGOS.md')")
    db.commit()
    db.close()
    for tentativa in range(30):
        try:
            os.replace(arq, final)
            break
        except PermissionError:
            time.sleep(2)
    else:
        log('AVISO: os_reclass.sqlite em uso; o novo ficou em os_reclass.sqlite.novo')
    log('os_reclass.sqlite: %d vãos, %d OS' % (len(vao_rows), len(lin)))

    # métricas gerais (o relatório é montado por relatorio_v2.py a partir delas e do sqlite)
    with open(os.path.join(AQUI, 'metricas.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(gerado=time.strftime('%Y-%m-%d %H:%M'), resumos=resumos), f, ensure_ascii=False)
    log('pronto em %.0f s' % (time.time() - t0))


def dados_conferencia(d, resumo, trs, ctx):
    """Linhas por trecho (novo e antigo), âncoras, facas que abriram T3 e religadores, para o mapa de conferência."""
    V = ctx['V']
    r5 = lambda L: [[round(a, 5), round(b, 5)] for a, b in simplifica(L, 2.0)]
    por_tr = cadeias(ctx, lambda i: ctx['trecho'][i])
    novo = [[t['trecho'], t['classe'], round(t['km'], 2), [r5(L) for L in por_tr.get(t['trecho'], [])]] for t in trs]
    por_ant = cadeias(ctx, lambda i: ctx['nome_ant'][i])
    cls_de = {t['nome']: t['classe'] for t in d['trechos']}
    ant = [[nm, cls_de.get(nm, ''), [r5(L) for L in ls]] for nm, ls in por_ant.items()]
    rl = [[c['nome'], c['tipo'], round(ctx['ll'][c['poste']][0], 6), round(ctx['ll'][c['poste']][1], 6)]
          for c in d['chaves'] if c['tipo'] in ('DJ', '79') and c['poste'] in ctx['ll']]
    fc = [[next(c['nome'] for c in ctx['chaves'][n] if c['tipo'] in FACAS), round(ctx['ll'][n][0], 6), round(ctx['ll'][n][1], 6),
           ctx['trecho'][ctx['ch'][n][0]] if ctx['ch'][n] else ''] for n in ctx['cabecas_faca']]
    return dict(resumo=resumo, novo=novo, antes=ant, rl=rl, facas=fc,
                trechos_antes=[[t['nome'], t['classe'], round(t['ext_m'] / 1000, 2)] for t in d['trechos'] if t['classe'] != 'T3'])


if __name__ == '__main__':
    main()
