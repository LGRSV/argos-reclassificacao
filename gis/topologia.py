# Topologia verdadeira da média tensão do GIS (módulo comum de gera_rede_gis.py e gera_faixa_gis.py).
# Base: a auditoria de topologia (gis/auditoria_topologia/relatorio_auditoria_topologia.html), que provou como o GIS liga
# os vãos:
#   - a conexão é o VÉRTICE IDÊNTICO: Ponto1/Ponto2 do vão são as coordenadas das pontas (Mercator) e dão os mesmos nós que o
#     vértice UTM exato. Nó = vértice da ponta do vão, com a chave arredondada a 1 mm;
#   - jumpers_mt ligam pontas de vãos no mesmo poste (99,65% com as duas pontas idênticas a pontas de vão): cada jumper une
#     os dois nós das pontas dele;
#   - o poste NÃO é nó (a ponta fica na cruzeta, até ~3 m dele; mesmo poste não quer dizer ligado);
#   - a chave (equipamentos_isolacao) fica num vértice e o conector UTM_ROTA dela aponta o vão que ela secciona: numa chave
#     NA (Estado Normal "Open" ou ",NA" no Style Subcode) só a ponta DESSE vão se solta do nó (vira um nó só dela);
#   - alimentadores só se tocam por NA (0 nós verdadeiros com dois alimentadores sem NA).
# Encaixe de reserva (só para pontas soltas, depois dos jumpers): ponta de vão sozinha no nó dela, a até 3 m de um nó de
# OUTRO pedaço do mesmo alimentador, no mesmo Id_Poste quando as duas pontas têm poste, nunca num nó com chave NA nem numa
# ponta cortada por NA, o candidato mais perto (não o primeiro da grade) e nunca no nó da outra ponta do mesmo vão (não
# colapsa vão curto). Cada encaixe vai para gis/auditoria_topologia/encaixes_reserva.csv (para o cadastro corrigir).
# Fonte de cada alimentador: o DJ do site (dados/ativos-pref/DJ.json + dados/ativos/<fatia>.json, "início do T1"), no nó
# do alimentador mais perto dele; se ele cair num toco (pedaço com menos de 10% do km do alimentador) a até 25 m do pedaço
# principal, a fonte passa para o nó do principal mais perto do toco (caso LD02003036: DJ num toco dentro da SE, a 2,22 m
# da saída) e isso fica anotado.
# Só lê a base GIS (sqlite3 em modo leitura) e os arquivos do site. Sem dependências além da biblioteca padrão.
import collections
import csv
import json
import math
import os
import re
import sqlite3
import time

import gis_lib as G

AQUI = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(G.ARGOS, 'site')
RESERVA_M = 3.0                      # encaixe de reserva (m)
TOCO_FRAC = 0.10                     # pedaço do DJ com menos que isso do km do alimentador = toco
TOCO_M = 25.0                        # distância máxima do toco ao pedaço principal para mover a fonte
CSV_ENCAIXES = os.path.join(AQUI, 'auditoria_topologia', 'encaixes_reserva.csv')


def ku(p):
    return (round(p[0] * 1000), round(p[1] * 1000))


def uri(base, f):
    return 'file:%s?mode=ro' % os.path.join(base, f).replace(os.sep, '/')


def ll_utm(lat, lon, zona=22):
    """Latitude e longitude (SIRGAS 2000) -> UTM zona 22 sul (o inverso de gis_lib.utm_ll)."""
    a, f = 6378137.0, 1 / 298.257222101
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    k0 = 0.9996
    lat_r = math.radians(lat)
    lon0 = math.radians(zona * 6 - 183)
    n = a / math.sqrt(1 - e2 * math.sin(lat_r) ** 2)
    t = math.tan(lat_r) ** 2
    c = ep2 * math.cos(lat_r) ** 2
    A = math.cos(lat_r) * (math.radians(lon) - lon0)
    m = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * lat_r - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * lat_r)
             + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * lat_r) - (35 * e2 ** 3 / 3072) * math.sin(6 * lat_r))
    x = k0 * n * (A + (1 - t + c) * A ** 3 / 6 + (5 - 18 * t + t * t + 72 * c - 58 * ep2) * A ** 5 / 120) + 500000.0
    y = k0 * (m + n * math.tan(lat_r) * (A * A / 2 + (5 - t + 9 * c + 4 * c * c) * A ** 4 / 24
                                          + (61 - 58 * t + t * t + 600 * c - 330 * ep2) * A ** 6 / 720))
    return x, y + 10000000.0


def dj_do_site(site=SITE):
    """{alimentador: (lat, lon)} do DJ como o site acha (busca-ativo.js: "DJ <AL>" em dados/ativos/<fatia>.json)."""
    out = {}
    p = os.path.join(site, 'dados', 'ativos-pref', 'DJ.json')
    if not os.path.isfile(p):
        return out
    with open(p, encoding='utf-8') as f:
        cods = re.findall(r'DJ\s+(\S+)', json.load(f).get('DJ', ''))

    def h(k):
        x = 0
        for ch in k:
            x = (x * 31 + ord(ch)) & 0xffffffff
        return x
    cache = {}
    for al in cods:
        k = re.sub(r'[^0-9A-Z]', '', ('DJ ' + al).upper())
        fa = '%02x' % (h(k) % 256)
        if fa not in cache:
            try:
                with open(os.path.join(site, 'dados', 'ativos', fa + '.json'), encoding='utf-8') as f:
                    cache[fa] = json.load(f)
            except (OSError, ValueError):
                cache[fa] = {}
        for r in cache[fa].get(k) or ():
            if len(r) >= 6 and r[1] == 'DJ' and r[4] is not None:
                out[r[0] or al] = (float(r[4]), float(r[5]))
                break
    return out


class Topologia:
    """Grafo verdadeiro da MT. Por vão s (índice): vid, al, tt ('1'/'2'/'3'/''), fase, blo, m, pts, pp (postes das pontas),
    n1/n2 (nós das pontas). Nós: inteiros; xy[n] = posição. na_ends {(s, lado): nome da NA}; chaves (linhas cruas das chaves
    MT para quem precisa); encaixes (os de reserva); fonte {al: dict}."""

    def __init__(self, base=None, log=print, reserva=RESERVA_M, grava_csv=True):
        t0 = time.time()
        base = base or G.pasta_gpkg()
        if not base:
            raise SystemExit('Não achei a base GIS.')
        self.base = base
        lg = lambda *a: log('[topologia %3.0fs] ' % (time.time() - t0) + ' '.join(str(x) for x in a))
        con = sqlite3.connect(uri(base, 'rede_gsa_blocos.gpkg'), uri=True)
        self.srs = G.srs_da_camada(con, 'vaos_mt')
        P = {}
        for i, blob in con.execute('select Id, geom from postes'):
            g = G.geom(blob)
            if g:
                P[i] = g[0][0]
        self.P = P
        vid, val, vtt, vfase, vblo, vm, vpts, vpp = [], [], [], [], [], [], [], []
        self.removidos = self.sem_al = 0
        for (i, est, al, fase, tt, ps, blo, comp, blob) in con.execute(
                'select Id, Estado, Alimentador, FaseConcat, TIPO_TRECHO, Id_Poste, Name_Bloco, compr_geom_m, geom from vaos_mt'):
            if est == 'Removed':
                self.removidos += 1
                continue
            if not al:
                self.sem_al += 1
                continue
            pts = [p for parte in G.geom(blob) for p in parte]
            if len(pts) < 2:
                continue
            ps = (ps or '').split(';')
            p1 = ps[0] if len(ps) == 2 and ps[0] in P else None
            p2 = ps[1] if len(ps) == 2 and ps[1] in P else None
            if len(ps) == 1 and ps[0] in P:                   # um poste só, sem ';': a ponta mais perto dele
                xy = P[ps[0]]
                if math.dist(pts[0], xy) <= math.dist(pts[-1], xy):
                    p1 = ps[0]
                else:
                    p2 = ps[0]
            if p1 and p2:                                     # a ordem do Id_Poste é a da geometria (99,99%)
                a, b = P[p1], P[p2]
                if math.dist(pts[0], a) + math.dist(pts[-1], b) > math.dist(pts[0], b) + math.dist(pts[-1], a):
                    p1, p2 = p2, p1
            m = comp if isinstance(comp, (int, float)) and comp > 0 else sum(math.dist(pts[k - 1], pts[k]) for k in range(1, len(pts)))
            vid.append(i); val.append(al); vtt.append(tt if tt in ('1', '2', '3') else ''); vfase.append(fase or '')
            vblo.append(blo or ''); vm.append(m); vpts.append(pts); vpp.append((p1, p2))
        self.vid, self.al, self.tt, self.fase, self.blo, self.m, self.pts, self.pp = vid, val, vtt, vfase, vblo, vm, vpts, vpp
        N = len(vid)
        lg('vãos MT: %d (Removed %d, sem alimentador %d)' % (N, self.removidos, self.sem_al))
        # ---- nós exatos (vértice da ponta, 1 mm) ----
        nid = {}
        EA, EZ = [0] * N, [0] * N
        for s in range(N):
            for lado, p in ((0, vpts[s][0]), (1, vpts[s][-1])):
                k = ku(p)
                n = nid.get(k)
                if n is None:
                    n = nid[k] = len(nid)
                if lado:
                    EZ[s] = n
                else:
                    EA[s] = n
        NN = len(nid)
        self.nid = nid
        self.NN = NN
        vxy = [None] * NN
        for k, n in nid.items():
            vxy[n] = (k[0] / 1000.0, k[1] / 1000.0)
        par = list(range(NN + 2 * N))                          # (NN + 2s + lado: a ponta de s solta por NA)

        def find(x):
            r = x
            while par[r] != r:
                r = par[r]
            while par[x] != r:
                par[x], x = r, par[x]
            return r
        self._find = find
        # ---- jumpers MT ----
        self.jumpers = collections.Counter()
        for (est, blob) in con.execute('select Estado, geom from jumpers_mt'):
            if est == 'Removed':
                self.jumpers['removido'] += 1
                continue
            pts = [p for parte in G.geom(blob) for p in parte]
            if len(pts) < 2:
                self.jumpers['sem geometria'] += 1
                continue
            a, z = nid.get(ku(pts[0])), nid.get(ku(pts[-1]))
            if a is None or z is None:
                self.jumpers['ponta sem vão'] += 1
                continue
            self.jumpers['ok'] += 1
            ra, rz = find(a), find(z)
            if ra != rz:
                par[ra] = rz
        con.close()
        lg('jumpers:', dict(self.jumpers))
        # ---- chaves (equipamentos_isolacao MT); NA solta só a ponta do vão que o conector aponta ----
        ends_v = collections.defaultdict(list)                # nó exato -> [(s, lado)]
        for s in range(N):
            ends_v[EA[s]].append((s, 0))
            ends_v[EZ[s]].append((s, 1))
        e = sqlite3.connect(uri(base, 'rede_gsa_eto.gpkg'), uri=True)
        self.chaves = []                                      # (Id, Name, Estado Normal, Style Subcode, Alimentador, (x, y))
        self.na_ends = {}
        self.na_vert = set()                                  # nós exatos com chave NA
        self.chave_vert = collections.defaultdict(list)       # nó exato -> [índice em chaves]
        nst = collections.Counter()
        for (i, nome, estn, sub, al, rede, rota, blob) in e.execute(
                'select Id, Name, "Estado Normal", "Style Subcode", Alimentador, "Tipo de Rede", UTM_ROTA, geom from equipamentos_isolacao'):
            if rede != 'MV':
                continue
            g = G.geom(blob)
            pt = g[0][0] if g else None
            a = z = None
            if rota:
                nums = [float(v) for v in re.findall(r'-?\d+\.?\d*', rota)]
                if len(nums) >= 4:
                    a, z = (nums[0], nums[1]), (nums[-2], nums[-1])
            if pt is None and a is None:
                continue
            k_ = len(self.chaves)
            self.chaves.append((i, nome or '', estn or '', sub or '', al or '', pt or a))
            pin = None
            for p in (pt, a, z):
                if p and ku(p) in nid:
                    pin = nid[ku(p)]
                    break
            if pin is None:
                nst['fora de vértice'] += 1
                continue
            nst['no vértice'] += 1
            self.chave_vert[pin].append(k_)
            aberta = (estn == 'Open') or ',NA' in (sub or '').replace(' ', '')
            if not aberta:
                continue
            self.na_vert.add(pin)
            nst['NA'] += 1
            if not a:
                nst['NA sem conector'] += 1
                continue
            dx, dy = z[0] - a[0], z[1] - a[1]
            L = math.hypot(dx, dy)
            best = (-2.0, None)
            for s, lado in ends_v[pin]:
                pts = vpts[s] if lado == 0 else vpts[s][::-1]
                q = next((p for p in pts[1:] if math.dist(p, pts[0]) > 0.3), pts[-1])
                ex_, ey = q[0] - pts[0][0], q[1] - pts[0][1]
                Le = math.hypot(ex_, ey)
                c_ = (dx * ex_ + dy * ey) / (L * Le) if L and Le else -2.0
                if c_ > best[0]:
                    best = (c_, (s, lado))
            if best[1]:
                self.na_ends[best[1]] = nome or ''
        e.close()
        lg('chaves MT:', dict(nst), '| pontas soltas por NA:', len(self.na_ends))
        # ---- nós de cada ponta (com jumpers; NA solta a ponta) ----
        def no_ponta(s, lado):
            if (s, lado) in self.na_ends:
                return NN + 2 * s + lado
            return find(EA[s] if lado == 0 else EZ[s])
        self.EA, self.EZ = EA, EZ
        # ---- encaixe de reserva (só pontas soltas) ----
        self.encaixes = []
        if reserva and reserva > 0:
            self._reserva(reserva, no_ponta, vxy, par, find, lg)
        n1 = [no_ponta(s, 0) for s in range(N)]
        n2 = [no_ponta(s, 1) for s in range(N)]
        self.n1, self.n2 = n1, n2
        xy = {}
        for s in range(N):
            xy.setdefault(n1[s], vpts[s][0])
            xy.setdefault(n2[s], vpts[s][-1])
        self.xy = xy
        # nó (com jumpers) de cada nó exato e das chaves
        self.no_do_vert = lambda v: find(v)
        self.na_nos = {find(v) for v in self.na_vert}
        self.adj = collections.defaultdict(list)
        for s in range(N):
            self.adj[n1[s]].append(s)
            if n2[s] != n1[s]:
                self.adj[n2[s]].append(s)
        lg('nós: %d (com jumpers e %d encaixes de reserva)' % (len(self.adj), len(self.encaixes)))
        if grava_csv:
            self.grava_encaixes()
        self._comp_por_al()
        lg('pedaços por alimentador: %d alimentadores, %d pedaços, %d com 1 pedaço' % (
            len(self.pedacos), sum(len(v) for v in self.pedacos.values()), sum(1 for v in self.pedacos.values() if len(v) == 1)))

    # ------------------------------------------------------------------------------------------------------------------
    def _reserva(self, tol, no_ponta, vxy, par, find, lg):
        """Encaixe de reserva das pontas soltas (ver o cabeçalho)."""
        N = len(self.vid)
        NN = self.NN
        # pedaços (componentes) do grafo verdadeiro: união dos nós das duas pontas de cada vão
        cp = {}

        def cf(x):
            if x not in cp:
                cp[x] = x
                return x
            r = x
            while cp[r] != r:
                r = cp[r]
            while cp[x] != r:
                cp[x], x = r, cp[x]
            return r
        grau = collections.Counter()
        for s in range(N):
            a, b = no_ponta(s, 0), no_ponta(s, 1)
            grau[a] += 1
            grau[b] += 1
            ra, rb = cf(a), cf(b)
            if ra != rb:
                cp[ra] = rb
        na_nos = {find(v) for v in self.na_vert}
        # postes das pontas em cada nó
        postes_no = collections.defaultdict(set)
        for s in range(N):
            for lado in (0, 1):
                p = self.pp[s][lado]
                if p:
                    postes_no[no_ponta(s, lado)].add(p)
        # grade por alimentador dos nós exatos (pontas de vão não cortadas por NA)
        grade = collections.defaultdict(list)
        c = tol
        for s in range(N):
            for lado in (0, 1):
                if (s, lado) in self.na_ends:
                    continue
                v = self.EA[s] if lado == 0 else self.EZ[s]
                x, y = vxy[v]
                grade[(self.al[s], int(x // c), int(y // c))].append((v, s, lado))
        soltas = []
        for s in range(N):
            for lado in (0, 1):
                if (s, lado) in self.na_ends:
                    continue
                n = no_ponta(s, lado)
                if grau[n] != 1:
                    continue
                v = self.EA[s] if lado == 0 else self.EZ[s]
                if v in self.na_vert or n in na_nos:
                    continue
                soltas.append((s, lado, v))
        props = []
        for s, lado, v in soltas:
            x, y = vxy[v]
            al = self.al[s]
            outro = no_ponta(s, 1 - lado)
            n = no_ponta(s, lado)
            meu_p = self.pp[s][lado]
            best = None
            cx, cy = int(x // c), int(y // c)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for (w, t, lt) in grade.get((al, cx + dx, cy + dy), ()):
                        if w == v:
                            continue
                        d = math.dist((x, y), vxy[w])
                        if d > tol or (best and d >= best[0]):
                            continue
                        m_ = find(w)
                        if m_ == n or m_ == outro or m_ in na_nos or w in self.na_vert:
                            continue
                        if cf(m_) == cf(n):                      # só liga pedaços diferentes
                            continue
                        ps = postes_no.get(m_)
                        if meu_p and ps and meu_p not in ps:     # mesmo Id_Poste quando as duas pontas têm poste
                            continue
                        best = (d, w, m_, t, lt)
            if best:
                props.append((best[0], s, lado, v, n) + best[1:])
        props.sort()
        for d, s, lado, v, n0, w, m0, t, lt in props:
            # (os pedaços seguem pelos nós iniciais n0/m0; os nós de agora, pelo find)
            rn, rm = cf(n0), cf(m0)
            if rn == rm or find(v) == find(w) or find(w) == no_ponta(s, 1 - lado):
                continue
            par[find(v)] = find(w)
            cp[rn] = rm
            x, y = vxy[v]
            lat, lon = G.para_ll(self.srs, x, y)
            self.encaixes.append({'alimentador': self.al[s], 'vao': self.vid[s], 'ponta': 'início' if lado == 0 else 'fim',
                                  'poste_ponta': self.pp[s][lado] or '', 'vao_alvo': self.vid[t],
                                  'ponta_alvo': 'início' if lt == 0 else 'fim', 'poste_alvo': self.pp[t][lt] or '',
                                  'dist_m': round(d, 3), 'lat': round(lat, 6), 'lon': round(lon, 6),
                                  'motivo': 'ponta solta a %.2f m de outro pedaço do alimentador, sem jumper/vértice comum' % d})
        lg('encaixe de reserva: %d pontas soltas, %d com candidato, %d encaixadas (até %.0f m)' % (
            len(soltas), len(props), len(self.encaixes), tol))

    def grava_encaixes(self, arq=CSV_ENCAIXES):
        os.makedirs(os.path.dirname(arq), exist_ok=True)
        cols = ['alimentador', 'vao', 'ponta', 'poste_ponta', 'vao_alvo', 'ponta_alvo', 'poste_alvo', 'dist_m', 'lat', 'lon', 'motivo']
        tmp = arq + '.tmp'
        with open(tmp, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, cols, delimiter=';')
            w.writeheader()
            for r in sorted(self.encaixes, key=lambda r: (r['alimentador'], r['vao'])):
                w.writerow(r)
        os.replace(tmp, arq)

    def _comp_por_al(self):
        """Pedaços (componentes ligados) de cada alimentador: {al: [(km, [vãos])]} do maior para o menor; comp[s]."""
        N = len(self.vid)
        por_al = collections.defaultdict(list)
        for s in range(N):
            por_al[self.al[s]].append(s)
        self.por_al = por_al
        self.comp = [None] * N
        self.pedacos = {}
        for al, ss in por_al.items():
            meu = set(ss)
            lst = []
            vis = set()
            for s0 in ss:
                if s0 in vis:
                    continue
                vis.add(s0)
                fila, comp = [s0], []
                while fila:
                    s = fila.pop()
                    comp.append(s)
                    for n in (self.n1[s], self.n2[s]):
                        for t in self.adj[n]:
                            if t in meu and t not in vis:
                                vis.add(t)
                                fila.append(t)
                lst.append((sum(self.m[s] for s in comp), comp))
            lst.sort(key=lambda x: -x[0])
            for k, (_, comp) in enumerate(lst):
                for s in comp:
                    self.comp[s] = k
            self.pedacos[al] = lst

    def no_de_vertice(self, p):
        """Nó (com jumpers) do vértice exato p, ou None."""
        v = self.nid.get(ku(p))
        return None if v is None else self._find(v)

    def fontes(self, dj=None, log=print):
        """Fonte de cada alimentador a partir do DJ do site ({al: (lat, lon)}). Devolve {al: dict(no, dist_dj_m, pedaco,
        km_pedaco, km_al, nota)}; alimentador sem DJ no site fica de fora (quem chama decide)."""
        dj = dj_do_site() if dj is None else dj
        out = {}
        for al, (lat, lon) in dj.items():
            ss = self.por_al.get(al)
            if not ss:
                continue
            x, y = ll_utm(lat, lon)
            best, bd = None, 1e30
            for s in ss:
                for lado, p in ((0, self.pts[s][0]), (1, self.pts[s][-1])):
                    d = (p[0] - x) ** 2 + (p[1] - y) ** 2
                    if d < bd:
                        bd, best = d, (s, lado)
            s, lado = best
            no = self.n1[s] if lado == 0 else self.n2[s]
            ped = self.comp[s]
            km_al = sum(k for k, _ in self.pedacos[al])
            km_p = self.pedacos[al][ped][0]
            r = {'no': no, 'dist_dj_m': round(math.sqrt(bd), 1), 'pedaco': ped, 'km_pedaco': round(km_p / 1000, 3),
                 'km_al': round(km_al / 1000, 3), 'nota': ''}
            if ped != 0 and km_p < TOCO_FRAC * km_al:
                # DJ num toco: a fonte vai para o nó do pedaço principal mais perto do toco (até TOCO_M)
                import numpy as np
                toco = self.pedacos[al][ped][1]
                tq = np.array([self.pts[t][0] for t in toco] + [self.pts[t][-1] for t in toco])
                pri = self.pedacos[al][0][1]
                nos_p = [self.n1[t] for t in pri] + [self.n2[t] for t in pri]
                pp_ = np.array([self.pts[t][0] for t in pri] + [self.pts[t][-1] for t in pri])
                bb = None
                for q in tq[:2000]:
                    d2 = (pp_[:, 0] - q[0]) ** 2 + (pp_[:, 1] - q[1]) ** 2
                    j = int(d2.argmin())
                    d = math.sqrt(float(d2[j]))
                    if bb is None or d < bb[0]:
                        bb = (d, nos_p[j])
                if bb and bb[0] <= TOCO_M:
                    r.update(no=bb[1], pedaco=0, km_pedaco=round(self.pedacos[al][0][0] / 1000, 3),
                             nota='DJ num toco de %.2f km sem ligação no GIS; fonte no pedaço principal a %.2f m do toco' % (km_p / 1000, bb[0]))
            out[al] = r
        movidos = [a for a, r in out.items() if r['nota']]
        fora = [a for a, r in out.items() if r['pedaco'] != 0]
        log('fontes (DJ do site): %d alimentadores; movidas do toco: %s; DJ fora do maior pedaço: %s' % (
            len(out), ', '.join(movidos) or 'nenhuma', ', '.join(sorted(fora)) or 'nenhum'))
        return out
