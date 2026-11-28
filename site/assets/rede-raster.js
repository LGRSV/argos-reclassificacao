// Rede em tiles raster no satélite (pedido do usuário: "renderizar tudo de forma que rode em qualquer máquina ruim de forma
// fluida, principalmente o mapa e o zoom"). As linhas e os ativos já vêm desenhados em PNG de 256 px (gis/gera_tiles.py,
// site/dados/tiles/<camada>/{z}/{x}/{y}.png): a página só cola imagens, como o satélite; no arrasto e no zoom nada é
// redesenhado.
// - Camadas (de cima para baixo): ativos (pontinhos; tiles do zoom 12 ao 15, esticados até sumirem no 16,5; acima das linhas
//   e abaixo dos pontos clicáveis de busca-gis.js, pane 640), T1 azul, T2 verde, T3 amarelo (as três do estado inteiro,
//   zoom 6 até o 13,0 — acima disso o T3 vetorial de rede-t3.js assume) e a BT secundária laranja por baixo de todas (a partir do zoom 14; tiles até o 16, esticados depois).
//   Panes 300 (BT), 310 (T3), 320 (T2 e "mt"), 330 (T1), 600 (ativos): acima da máscara do estado (250) e abaixo do
//   vetorial (st-t3 380, st-linhas 400), que fica por cima para a nitidez e o clique quando os dois desenham.
// - Com T1, T2 e T3 ligados e sem camada temática (o normal), as três vêm num tile só ("mt": uma camada de imagens em vez
//   de três; no computador sem placa de vídeo cada camada transparente é uma passada a mais na tela). Desligou uma classe
//   ou ligou uma camada temática: as camadas separadas. Camada fora de uso sai do mapa (não baixa tile escondido).
// - O T3 aparece já no estado inteiro (pedido do usuário; o vetorial de rede-t3.js só entra do zoom 9).
// - Só pede tile que existe (existe.json de cada camada: um bit por tile em cada zoom) e dentro da caixa do estado.
// - Camada temática ligada no satélite ('faixa', 'nae', 'insp', 'imn', 'man': evento 'argos-sat-cams'): as linhas T1/T2
//   coloridas são as do mapa-sat-to.js, então o raster T1/T2 se esconde; o T3 fica neutro (cinza apagado, como o vetorial)
//   e a BT fica. Botões T1/T2/T3 (evento 'argos-cls' e ARGOS_SATMAP.cls()): liga e desliga a camada.
// - A opacidade segue a do pane das linhas (st-linhas: o satélite abrindo, fechando e no voo entre níveis).
// - Clique (ou toque) na rede a partir do zoom 15: o vão mais perto (/api/vao/perto, gis/api_vao.py) num cartão com TODOS os
//   atributos da camada no QGIS e o resumo do alimentador; o vão fica realçado. O clique num ponto de ativo (busca-gis.js)
//   não chega aqui (os pontos não deixam o clique passar); o clique numa linha T1/T2 vetorial chega (preclick + a marca
//   _stLinha que mapa-sat-to.js põe no evento).
// - window.ARGOS_RASTER = {liga(camada, bool), ligado(camada), zMax, medidas()}; camada: 't1', 't2', 't3', 'bt', 'ativos'
//   ('mt' é interno: as três juntas).
(function () {
  'use strict';
  const eu = document.currentScript;
  if (!eu || window.ARGOS_RASTER) return;
  const RAIZ = new URL('../', eu.src).href;
  const BASE = RAIZ + 'dados/tiles/';
  const API = new URL('/api/vao/', location.href).href;
  // id, pane, z-index, zoom nativo (de, até), zoom em que aparece (de, até: Leaflet arredonda o zoom do mapa), opacidade
  const CFG = {
    bt: { pane: 'rr-bt', zi: 300, nat: [13, 16], vis: [14, 22], op: 0.85, cls: null, idle: true },
    mt: { pane: 'rr-mt', zi: 320, nat: [6, 13], vis: [0, 13], op: 1, cls: null },
    t3: { pane: 'rr-t3', zi: 310, nat: [6, 13], vis: [0, 13], op: 0.9, cls: 'T3' },
    t2: { pane: 'rr-t2', zi: 320, nat: [6, 13], vis: [0, 13], op: 0.9, cls: 'T2' },
    t1: { pane: 'rr-t1', zi: 330, nat: [6, 13], vis: [0, 13], op: 0.9, cls: 'T1' },
    ativos: { pane: 'rr-ativos', zi: 600, nat: [12, 15], vis: [12, 16], op: 1, cls: null, idle: true },   // (some no 16,5)
  };
  const TEMAS = ['faixa', 'nae', 'insp', 'imn', 'man'];
  const Z_CLIQUE = 15;
  const ligadas = { t1: true, t2: true, t3: true, mt: true, bt: true, ativos: false };   // (raster de ativos desligado: tinha pontos de entrega e círculos antigos)
  let map = null, L = null, ind = null, tema = false, cls = { T1: true, T2: true, T3: true }, opL = 1;
  const est = {};                                           // por camada: {ex, layer, carregando}
  const med = { t0: performance.now(), primeiro: {}, carregados: 0, vazios: 0, erros: 0, novas: 0 };

  // ---------- quais tiles existem ----------
  function bits(b64) {
    const s = atob(b64), u = new Uint8Array(s.length);
    for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
    return u;
  }
  function existe(ex, z, x, y) {
    const e = ex[z];
    if (!e) return false;
    const i = x - e.x0, j = y - e.y0;
    if (i < 0 || j < 0 || i >= e.w || j >= e.h) return false;
    if (!e.u) e.u = bits(e.b);
    const k = j * e.w + i;
    return (e.u[k >> 3] >> (7 - (k & 7))) & 1;
  }

  // ---------- as camadas ----------
  function criaClasse() {
    return L.TileLayer.extend({
      createTile(coords, done) {
        const c = this.options.rrCam, ex = est[c].ex;
        if (!ex || !existe(ex, coords.z, coords.x, coords.y)) {   // vazio: nem pede
          med.vazios++;
          const d = document.createElement('div');
          L.Util.requestAnimFrame(() => done(null, d));
          return d;
        }
        // tile com erro (o servidor reiniciando, a pasta sendo trocada): tenta de novo até 3 vezes (1, 2 e 4 s), com &r=n
        // na URL (sem reaproveitar o erro do cache); o Leaflet recebe o primeiro done() e o load da nova tentativa
        let n = 0, avisou = false;
        const t = L.TileLayer.prototype.createTile.call(this, coords, (err, el) => {
          if (err) {
            med.erros++;
            if (n < 3 && this._map) {
              const u = this.getTileUrl(coords) + '&r=' + (++n);
              setTimeout(() => { if (el.isConnected || this._tiles[this._tileCoordsToKey(coords)]) { med.novas++; el.src = u; } }, 1000 * Math.pow(2, n - 1));
            }
          } else { med.carregados++; if (!(c in med.primeiro)) med.primeiro[c] = Math.round(performance.now() - med.t0); }
          if (!err || !avisou) { avisou = avisou || !!err; done(err, el); }
        });
        t.decoding = 'async';
        return t;
      },
      // sem o "fade" do Leaflet nos nossos tiles: ele roda um laço a cada quadro (_updateOpacity) por 250 ms a cada tile
      // que chega, e o CSS dele (will-change: opacity) faz de cada tile uma camada própria da tela. Na máquina fraca é
      // isso que pesa no arrasto e no zoom; o tile da rede só aparece (como o satélite parado)
      _tileReady(coords, err, tile) {
        const m = this._map, f = m && m._fadeAnimated;
        if (m) m._fadeAnimated = false;
        try { return L.TileLayer.prototype._tileReady.call(this, coords, err, tile); } finally { if (m) m._fadeAnimated = f; }
      },
    });
  }
  let Camada = null;
  async function carregaEx(c) {
    const s = est[c] || (est[c] = {});
    if (s.ex || s.carregando) return s.carregando;
    if (s.falhou && performance.now() - s.falhou < 3000) return new Promise(r => setTimeout(r, 3000));   // (servidor reiniciando: tenta de novo)
    s.carregando = fetch(BASE + c + '/existe.json?v=' + ((ind.camadas[c] || {}).v || ''))
      .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(j => { s.ex = j || {}; s.carregando = null; }).catch(() => { s.falhou = performance.now(); s.carregando = null; });
    return s.carregando;
  }
  function poeCamada(c) {
    const s = est[c], k = CFG[c], ic = ind.camadas[c];
    if (!ic || s.layer) return;
    const cx = ic.caixa, b = cx ? L.latLngBounds([cx[0] - 0.05, cx[1] - 0.05], [cx[2] + 0.05, cx[3] + 0.05]) : undefined;
    s.layer = new Camada(BASE + c + '/{z}/{x}/{y}.png?v=' + ic.v, {
      rrCam: c, pane: k.pane, minNativeZoom: k.nat[0], maxNativeZoom: k.nat[1], minZoom: k.vis[0], maxZoom: k.vis[1], bounds: b,
      updateWhenZooming: false, updateWhenIdle: !!k.idle, keepBuffer: 3, opacity: 1, className: 'rr-raster rr-' + c, attribution: '',
    });
  }
  // as três classes num tile só: T1, T2 e T3 ligados (botões e liga()), sem camada temática e com o mt gerado
  const juntas = () => !!(ind && ind.camadas.mt) && !tema && cls.T1 && cls.T2 && cls.T3 && ligadas.t1 && ligadas.t2 && ligadas.t3;
  function quer(c, z) {                                     // a camada deveria estar na tela agora?
    const k = CFG[c];
    if (c === 'mt') return juntas();
    if ((c === 't1' || c === 't2' || c === 't3') && juntas()) return false;
    if (!ligadas[c]) return false;
    if (k.cls && !cls[k.cls]) return false;
    if (tema && (c === 't1' || c === 't2')) return false;
    if (k.zFim && z >= k.zFim) return false;
    return true;
  }
  function sinc() {
    if (!map || !ind) return;
    const z = map.getZoom();
    for (const c of Object.keys(CFG)) {
      if (!ind.camadas[c]) continue;
      const k = CFG[c], q = quer(c, z), perto = z >= k.vis[0] - 1.5 && z < k.vis[1] + 0.5;
      const p = map.getPane(k.pane);
      const s = est[c] || (est[c] = {});
      if (q && perto) {
        if (!s.ex) { carregaEx(c).then(sinc); continue; }
        poeCamada(c);
      }
      if (s.layer) {                                        // (fora de uso: sai do mapa, para não baixar tile escondido)
        const no = map.hasLayer(s.layer);
        if (q && !no) s.layer.addTo(map); else if (!q && no) map.removeLayer(s.layer);
      }
      if (p) {
        p.style.display = q ? '' : 'none';
        const neutro = c === 't3' && tema;
        // T3 de longe (o estado inteiro): mais apagado, para os ~76 mil km não esconderem o T1/T2 e o satélite
        const longe = c === 't3' ? (z < 8 ? 0.6 : z < 10 ? 0.8 : 1) : 1;
        p.style.opacity = String(opL * k.op * longe * (neutro ? 0.6 : 1));
        p.style.filter = neutro ? 'saturate(0) brightness(.8)' : '';
      }
    }
  }

  // ---------- eventos das outras partes ----------
  function poeCams(cs) { tema = (cs || []).some(c => TEMAS.includes(c)); }
  function leCls() {
    const S = window.ARGOS_SATMAP;
    try { const o = S && S.cls && S.cls(); if (o) cls = { T1: !!o.T1, T2: !!o.T2, T3: !!o.T3 }; } catch (e) { /* (sem o satélite) */ }
  }
  document.addEventListener('argos-cls', e => { const d = e.detail || {}; if (d.c in cls) cls[d.c] = d.on === undefined ? !cls[d.c] : !!d.on; sinc(); });
  document.addEventListener('argos-sat-cams', e => { poeCams((e.detail || {}).cams); sinc(); });
  // os botões T1/T2 do satélite não mandam evento: confere depois do clique neles
  document.addEventListener('click', e => { if (e.target && e.target.closest && e.target.closest('.st-cls')) setTimeout(() => { leCls(); sinc(); }, 0); }, true);
  function seguePaneL() {                                   // a opacidade do pane das linhas (abrindo, fechando, voo)
    const pl = map.getPane('st-linhas');
    if (!pl) return false;
    const le = () => { const v = parseFloat(pl.style.opacity); const n = isFinite(v) ? v : 1; if (n !== opL) { opL = n; sinc(); } };
    new MutationObserver(le).observe(pl, { attributes: true, attributeFilter: ['style'] });
    le();
    return true;
  }

  // ---------- clique na rede: o vão ----------
  let cartao = null, realce = null, pedido = 0, desce = null;
  function css() {
    if (document.getElementById('rr-css')) return;
    const s = document.createElement('style');
    s.id = 'rr-css';
    s.textContent = '.rr-cartao .rr-km{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;padding:8px 14px 4px}' +
      '.rr-cartao .rr-km div{border:1px solid var(--line,#2a2f33);border-radius:8px;padding:5px 7px}.rr-cartao .rr-km b{display:block;font:600 13px var(--f-mono,monospace)}' +
      '.rr-cartao .rr-km span{font-size:10.5px;color:var(--muted,#9aa4ab);text-transform:uppercase;letter-spacing:.04em}' +
      '.gis-cartao.rr-cartao{position:absolute;right:12px;top:64px;z-index:10;width:min(380px,calc(100% - 24px));max-height:calc(100% - 150px);display:flex;flex-direction:column;' +
      'background:var(--paper,#111314);color:var(--fg,#e7eaeb);border:1px solid var(--line,#2a2f33);border-radius:14px;box-shadow:0 10px 30px rgb(0 0 0/.45);overflow:hidden;font:14px/1.45 var(--f-body,system-ui)}' +
      '.rr-cartao .gis-corpo{overflow:auto}' +
      '@media (max-width:640px){.gis-cartao.rr-cartao{top:auto;bottom:56px;max-height:52%}}';
    document.head.append(s);
  }
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const COR_CLS = { T1: '#3b82f6', T2: '#22c55e', T3: '#facc15', 'sem classe': '#facc15', BT: '#fb923c' };
  function fecha() {
    if (cartao) cartao.remove();
    cartao = null;
    if (realce) { map.removeLayer(realce); realce = null; }
  }
  function caixaCartao() {
    if (cartao && cartao.isConnected) return cartao;
    css();
    document.querySelectorAll('.gis-cartao:not(.rr-cartao)').forEach(el => el.remove());   // (um cartão por vez)
    cartao = document.createElement('aside');
    cartao.className = 'gis-cartao rr-cartao';
    cartao.setAttribute('aria-live', 'polite');
    cartao.addEventListener('click', e => {
      if (e.target.closest('.gis-x')) { fecha(); return; }
      const b = e.target.closest('[data-rr]');
      if (!b) return;
      const S = window.ARGOS_SATMAP, al = b.dataset.al;
      if (b.dataset.rr === 'acende' && S && S.realca) S.realca(al);
      if (b.dataset.rr === 'enquadra' && S && S.zoomAl) S.zoomAl(al);
    });
    ['pointerdown', 'wheel', 'dblclick'].forEach(ev => cartao.addEventListener(ev, e => e.stopPropagation()));
    cartao.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); fecha(); } });
    map.getContainer().parentNode.append(cartao);
    return cartao;
  }
  function poeRealce(v) {
    if (realce) map.removeLayer(realce);
    if (!map.getPane('rr-sel')) { const p = map.createPane('rr-sel'); p.style.zIndex = 655; p.style.pointerEvents = 'none'; }
    const cor = COR_CLS[v.cls] || '#fb923c', g = v.geom.filter(p => p.length > 1);
    realce = L.layerGroup([
      L.polyline(g, { pane: 'rr-sel', color: '#ffffff', weight: 9, opacity: 0.95, interactive: false, lineCap: 'round' }),
      L.polyline(g, { pane: 'rr-sel', color: cor, weight: 4.5, opacity: 1, interactive: false, lineCap: 'round' }),
    ]).addTo(map);
  }
  async function abre(ll, tipo) {
    const meu = ++pedido, z = map.getZoom();
    const cams = ['mt'].concat(ligadas.bt ? ['bs', 'bv'] : []).join(',');
    const px = tipo === 'touch' ? 18 : 9;
    let j = null;
    try { j = await fetch(`${API}perto?lat=${ll.lat.toFixed(7)}&lon=${ll.lng.toFixed(7)}&z=${z.toFixed(2)}&px=${px}&cams=${cams}`).then(r => r.json()); } catch (e) { j = null; }
    if (meu !== pedido || !map) return;
    if (!j || !j.ok || !j.vao) { if (j && j.ok) fecha(); return; }
    const v = j.vao, a = j.al, el = caixaCartao();
    poeRealce(v);
    const km = a ? Object.entries(a.km).filter(([, x]) => x > 0) : [];
    const comp = v.m ? (v.m >= 1000 ? (v.m / 1000).toFixed(2) + ' km' : Math.round(v.m) + ' m') : '';
    el.innerHTML = `<header><span class="gis-ic" style="--c:${COR_CLS[v.cls] || '#fb923c'}"></span><div><small>${esc(v.tipo)} · ${esc(v.cls)}</small>` +
      `<h3>${esc(v.idgis || ('fid ' + v.fid))}</h3><p>${esc([v.al, comp, v.tabela].filter(Boolean).join(' · '))}</p></div>` +
      '<button type="button" class="gis-x" aria-label="Fechar">×</button></header>' +
      `<div class="gis-meta">${v.al ? `<span class="gis-chip">${esc(v.al)}</span><button type="button" class="gis-bt" data-rr="acende" data-al="${esc(v.al)}">Acender a rede</button>` +
        `<button type="button" class="gis-bt" data-rr="enquadra" data-al="${esc(v.al)}">Ver o alimentador</button>` : '<span class="gis-ll">sem alimentador no GIS</span>'}</div>` +
      '<div class="gis-corpo">' +
      (km.length ? `<div class="rr-km">${km.map(([k, x]) => `<div><span>${esc(k)}</span><b>${x.toLocaleString('pt-BR')} km</b></div>`).join('')}</div>` +
        `<p class="gis-extra"><span>Alimentador ${esc(a.al)}: ${a.vaos.toLocaleString('pt-BR')} vãos na base GIS</span></p>` : '') +
      v.grupos.map(g => `<details${g.fechado ? '' : ' open'}><summary>${esc(g.t)} <i>${g.c.length}</i></summary><table>` +
        g.c.map(([c, x]) => `<tr><th>${esc(c)}</th><td>${esc(x)}</td></tr>`).join('') + '</table></details>').join('') + '</div>';
  }
  function prendeClique() {
    const cx = map.getContainer();
    cx.addEventListener('pointerdown', e => { desce = { x: e.clientX, y: e.clientY, t: e.pointerType || 'mouse' }; }, true);
    // preclick chega em todo clique (mesmo numa linha vetorial, que não deixa o 'click' passar); depois de um instante se
    // vê se foi num ponto de ativo (nenhum 'click' no mapa e sem a marca _stLinha da linha): aí não é com a gente
    let livre = false;
    map.on('click', () => { livre = true; });
    map.on('preclick', e => {
      if (map.getZoom() < Z_CLIQUE || !ind) return;
      const oe = e.originalEvent;
      if (desce && oe && Math.hypot(oe.clientX - desce.x, oe.clientY - desce.y) > 8) return;   // foi arrasto
      livre = false;
      const tipo = (desce && desce.t) || 'mouse', ll = e.latlng;
      setTimeout(() => { if (livre || (oe && oe._stLinha)) abre(ll, tipo); }, 0);
    });
  }

  // ---------- liga quando o satélite existir ----------
  function prende(m) {
    map = m;
    if (!document.getElementById('rr-css-tiles')) {          // (ver _tileReady: sem camada própria por tile, sem transição)
      const st = document.createElement('style');
      st.id = 'rr-css-tiles';
      st.textContent = '.leaflet-fade-anim .rr-raster .leaflet-tile,.rr-raster .leaflet-tile{will-change:auto;transition:none}';
      document.head.append(st);
    }
    L = window.ARGOS_SATMAP.L ? window.ARGOS_SATMAP.L() : window.L;
    Camada = criaClasse();
    for (const c of Object.keys(CFG)) {
      const p = map.getPane(CFG[c].pane) || map.createPane(CFG[c].pane);
      p.style.zIndex = CFG[c].zi;
      p.style.pointerEvents = 'none';
    }
    leCls();
    try { poeCams(window.ARGOS_SATMAP.cams ? window.ARGOS_SATMAP.cams() : []); } catch (e) { /* (sem as camadas) */ }
    map.on('zoomend', sinc);
    if (!seguePaneL()) { const t = setInterval(() => { if (map && seguePaneL()) clearInterval(t); }, 400); }
    prendeClique();
    let tentativas = 0;
    const leIndice = () => fetch(BASE + 'indice.json?t=' + Date.now()).then(r => (r.ok ? r.json() : null)).then(j => {
      if (!j || !j.camadas) { if (!ind) console.warn('[rede-raster] sem site/dados/tiles/indice.json (gis/gera_tiles.py)'); return; }
      tentativas = 0;
      if (ind && ind.v === j.v) return;
      // versão nova (gera_tiles.py rodou): a camada que mudou sai e volta com a URL nova (?v=) e o existe.json novo
      if (ind) for (const c of Object.keys(CFG)) {
        const a = ind.camadas[c], b = j.camadas[c], s = est[c];
        if (s && (!a || !b || a.v !== b.v)) { if (s.layer && map) map.removeLayer(s.layer); est[c] = {}; }
      }
      ind = j;
      sinc();
    }).catch(() => { if (!ind && ++tentativas < 20) setTimeout(leIndice, 3000); });
    leIndice();
    setInterval(leIndice, 60000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) leIndice(); });
  }
  function confere() {
    const S = window.ARGOS_SATMAP;
    const m = S && S.map && S.map();
    if (m && m !== map) prende(m);
  }
  setInterval(confere, 500);                                // (sem prazo: o satélite pode abrir a qualquer hora)
  confere();

  window.ARGOS_RASTER = {
    liga(c, on) { if (!(c in ligadas)) return false; ligadas[c] = on === undefined ? !ligadas[c] : !!on; if (!ligadas[c] && c === 'bt') fecha(); sinc(); return ligadas[c]; },
    ligado: c => !!ligadas[c] && (!CFG[c] || !CFG[c].cls || cls[CFG[c].cls]) && !(tema && (c === 't1' || c === 't2')),
    zMax: { t1: 13, t2: 13, t3: 13, mt: 13, bt: 16, ativos: 15 },
    // zoom DO MAPA até onde cada camada fica de fato na tela (maxZoom das camadas); rede-t3.js começa o vetorial depois disso
    zVis: Object.fromEntries(Object.entries(CFG).map(([c, k]) => [c, k.vis[1]])),
    medidas: () => ({ ...med, primeiro: { ...med.primeiro }, ms: Math.round(performance.now() - med.t0), v: ind && ind.v,
      camadas: Object.fromEntries(Object.keys(CFG).map(c => [c, { ligada: ligadas[c], naTela: !!(est[c] && est[c].layer && map && map.hasLayer(est[c].layer)),
        visivel: !!(map && map.getPane(CFG[c].pane) && map.getPane(CFG[c].pane).style.display !== 'none') }])) }),
  };
})();
