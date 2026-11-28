// Base GIS no mapa da página inicial (pedido do usuário: "a busca não pode mudar de página, o ativo tem que aparecer no mapa
// com as informações que tem no QGIS; buscar por UC, ID do GIS, poste ou qualquer coisa, com as opções aparecendo no menu").
// - Sugestões: /api/gis/busca (servidor.py + gis/api_gis.py, índice gerado da base GIS por gis/gera_indice_gis.py). A busca
//   da barra (busca-ativo.js) mostra o bloco "Base GIS" com o que vier daqui.
// - Escolher: abre o satélite se estiver fechado, voa até o ativo, marca o ponto e abre o cartão com os campos da camada do
//   QGIS (e, na UC, os do consumidor). Nada de trocar de página.
// - Plotagem: com o satélite aproximado (zoom 14 ou mais), os ativos da base GIS em volta aparecem com a SIMBOLOGIA OFICIAL
//   do GIS EO (QGIS SIMBOLOS/*.qml: triângulo do trafo, quadrado da chave, estrela do regulador…), agrupados por poste: o
//   mais importante na frente e um selo "+N" (gis/api_grupos.py); clicar abre o cartão do poste com todos os ativos e o
//   histórico de OS e SS. Legenda no botão "?" ao lado de Satélite | Ruas.
// - Visualização: o satélite abre já de início (mapa-sat-to.js) e o botão "Ruas" troca para o mapa de ruas (OpenStreetMap);
//   "Satélite" volta. A escolha fica guardada neste navegador.
// Sem o servidor Python (servidor.ps1) ou sem o índice, tudo isto fica desligado e a busca funciona como antes.
(function () {
  const AQUI = (document.currentScript && document.currentScript.src) || location.href;
  const API = (function () { try { return new URL('../api/gis/', AQUI).href; } catch (e) { return '/api/gis/'; } })();
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const lsGet = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* sem armazenamento */ } };
  let ok = null, info = null;
  const pronto = fetch(API + 'status').then(r => r.json()).then(j => { ok = !!j.ok; info = j; return ok; }).catch(() => { ok = false; return false; });

  // cor de cada tipo (lista da busca, marca do ponto, cartão): a da simbologia oficial (QGIS SIMBOLOS/*.qml); ponto de
  // entrega (preto no QGIS) e UC ficam verdes, para ler no tema escuro
  const COR = { 'Poste': '#e7eaeb', 'Transformador': '#ff0901', 'Religador': '#ff0101', 'Religador (NA)': '#1aff01',
    'Chave fusível': '#ff0101', 'Chave fusível (NA)': '#1aff01', 'Chave fusível religadora': '#ff0101', 'Chave fusível religadora (NA)': '#1aff01',
    'Chave faca': '#ff0101', 'Chave faca (NA)': '#1aff01', 'Chave tripolar': '#ff0101', 'Chave tripolar (NA)': '#1aff01', 'Chave interruptora sob carga': '#ff0101',
    'Regulador de tensão': '#ff9e17', 'Banco de capacitor': '#11caed', 'Conversor / regulação': '#cb02c6', 'Reator': '#fc47ff',
    'Para-raios': '#b64900', 'Indicador de falta': '#b64900', 'Iluminação pública': '#ecd420', 'Ponto de entrega': '#5be37d', 'UC': '#5be37d',
    'Torre': '#cbcbcb', 'Estrutura civil': '#fb9a99', 'Subestação': '#cfdec2', 'Solicitação de serviço': '#ff9f1c' };
  // SS (solicitação de serviço, gis/robo_ss.py + gis/api_ss.py): só pede as SS de um ativo se o índice de SS existir
  const ssPronto = pronto.then(o => o ? fetch(API + 'ss_status').then(r => r.json()).then(j => !!j.ok).catch(() => false) : false);
  const corSit = s => /PENDENTE/i.test(s || '') ? 'pend' : /ATENDIDA/i.test(s || '') ? 'ok' : /CANCEL/i.test(s || '') ? 'canc' : /REPASS/i.test(s || '') ? 'rep' : '';
  const cor = t => COR[t] || '#e7eaeb';
  const CARTAO_MAX_CEL = 0.46;                        // altura máxima do cartão no celular (fração da área do mapa)
  // o texto pede só SS ("SS 427/2024", "ss427/24", "S.S ETO-RD-AR 427/2024") — mesma regra do servidor (api_ss.pede_ss)
  const pedeSS = t => /^\s*s\.?\s?s\b|^\s*ss(?=\d)/i.test(String(t || ''));
  // a lista da base GIS é a de uma SS exata (equipe + nº/ano digitados e nenhuma OS com esse número na base GIS)?
  const kSS = s => { const m = String(s || '').match(/(\d{1,7})\s*\/\s*(\d{4})(?!\d)/); return m ? `${+m[1]}/${m[2]}` : ''; };
  const eqSS = s => String(s || '').toUpperCase().replace(/\d{1,7}\s*\/\s*\d{2,4}(?!\d).*$/, '').replace(/^\s*(?:S\.?\s?S|O\.?\s?S)(?:\b|(?=\d))\.?/, '').replace(/[^0-9A-Z]/g, '');
  const soSS = (t, itens) => !!(itens && itens.length && itens.every(g => g.ss) &&
    (pedeSS(t) || itens.some(g => eqSS(t) && eqSS(g.ss.n) === eqSS(t) && kSS(g.ss.n) === kSS(t))));

  // ---------- sugestões ----------
  let ctrl = null;
  async function sugere(txt, n) {
    if (!(await pronto)) return [];
    if (ctrl) ctrl.abort();
    ctrl = new AbortController();
    try {
      const r = await fetch(`${API}busca?q=${encodeURIComponent(txt)}&n=${n || 12}`, { signal: ctrl.signal });
      const j = await r.json();
      return (j && j.itens) || [];
    } catch (e) { return []; }
  }

  // ---------- satélite (mapa-sat-to.js expõe window.ARGOS_SATMAP) ----------
  const S = () => window.ARGOS_SATMAP || null;
  const espera = (cond, ms) => new Promise(res => { const t0 = Date.now(); (function v() { if (cond()) res(true); else if (Date.now() - t0 > ms) res(false); else setTimeout(v, 80); })(); });
  async function satAberto() {
    const s = S();
    if (!s) return false;
    if (s.estado() !== 'on') { s.abre(); if (!(await espera(() => s.estado() === 'on' && s.map(), 20000))) return false; }
    prepara();
    return true;
  }

  let L = null, map = null, paneP = null, paneS = null, marca = null, ruas = null, botaoVis = null;
  function prepara() {
    const s = S();
    if (!s || !s.map() || map === s.map()) return;
    map = s.map(); L = s.L();
    paneP = map.createPane('gis-perto'); paneP.style.zIndex = 640;
    paneS = map.createPane('gis-sel'); paneS.style.zIndex = 660; paneS.style.pointerEvents = 'none';
    const paneR = map.createPane('gis-ruas'); paneR.style.zIndex = 240;   // acima do satélite (200), abaixo da máscara do estado (250) paneR.style.pointerEvents = 'none';
    camada.cria();
    ligaPonteiro();
    ruas = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { pane: 'gis-ruas', maxZoom: 22, maxNativeZoom: 19,
      attribution: '© OpenStreetMap' });
    poeBotaoVis();
    // fim do movimento: redesenha na hora com o que já está no cache e busca os blocos que faltam (plotaPerto)
    map.on('moveend', () => { clearTimeout(tPerto); tPerto = setTimeout(plotaPerto, 40); });
    plotaPerto();
  }

  // ---------- botão de visualização: Satélite | Ruas ----------
  function poeBotaoVis() {
    const c = map.getContainer();
    botaoVis = document.createElement('div');
    botaoVis.className = 'gis-vis';
    botaoVis.setAttribute('role', 'group');
    botaoVis.setAttribute('aria-label', 'Visualização do mapa');
    botaoVis.innerHTML = '<button type="button" data-v="sat" aria-pressed="true">Satélite</button><button type="button" data-v="ruas" aria-pressed="false">Ruas</button>' +
      '<button type="button" class="gis-leg-b" aria-expanded="false" aria-controls="gis-leg" title="Legenda dos símbolos da rede (simbologia oficial do GIS)">?</button>';
    botaoVis.addEventListener('click', e => { if (e.target.closest('.gis-leg-b')) { legenda(); return; } const b = e.target.closest('button[data-v]'); if (b) { visao(b.dataset.v); } });
    ['pointerdown', 'dblclick', 'wheel', 'click'].forEach(ev => botaoVis.addEventListener(ev, e => e.stopPropagation()));
    c.parentNode.append(botaoVis);
  }
  function visao(v) {
    if (!map) return;
    if (v === 'ruas') { if (!map.hasLayer(ruas)) ruas.addTo(map); } else if (map.hasLayer(ruas)) map.removeLayer(ruas);
    if (botaoVis) botaoVis.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === v)));
    if (map.getContainer().parentNode) map.getContainer().parentNode.classList.toggle('gis-em-ruas', v === 'ruas');
  }

  // ---------- simbologia oficial (GIS EO da Energisa exportada para o QGIS: QGIS SIMBOLOS/*.qml) ----------
  // Pedido do usuário: "usar a simbologia oficial do setor elétrico (ex.: triângulo pra trafo)". Forma, cor e tamanho (mm)
  // de cada .qml; contorno oficial (#232323 fino) e, por fora, um halo escuro para ler no satélite. Onde o QGIS não separa
  // subtipos, a forma oficial fica e um detalhe discreto diferencia (documentado na legenda):
  //   01_Transformador      equilateral_triangle 5 mm  vermelho #ff0901 Energisa · azul #0501ff particular
  //   02_Equip._Isolação    quarter_square 5 mm com deslocamento 1,25 mm = quadrado de 2,5 mm no ponto; vermelho #ff0101
  //                         fechada (NF) · verde #1aff01 aberta (NA). Adaptação: religador maior (×1,5), chave fusível
  //                         religadora ×1,25; letra RL/FR/FU/CF/CT/IS dentro de perto; NA também vazado (miolo escuro)
  //   04_Regulador          star_diamond 5 mm laranja #ff9e17
  //   06_Equip._Regulação   asterisk_fill 5 mm: banco de capacitor (MV) ciano #11caed · inversor/conversor (LV) #cb02c6 ·
  //                         reator (o símbolo padrão do .qml) #fc47ff
  //   05_Equip._Proteção    arrow 3 mm a 180° (para baixo) #b64900; indicador de falta: a mesma seta com ponto amarelo
  //   10_IP                 star 3 mm amarela #ecd420, borda vermelha (duas estrelas, a 2ª girada 34°)
  //   13_Postes             circle 4 mm branco, borda preta 0,4 mm · 11_Torres circle 4 mm #cbcbcb borda #535353
  //   15_Ponto_Entrega      square 2,5 mm preto · 09_Estrutura_Civil square #fb9a99 (10 mm no QGIS; aqui 5 mm)
  //   21_Subestação         polígono #cfdec2 (aqui um quadrado de 6 mm com "SE")
  const LETRA = { RL: 'RL', FR: 'FR', FU: 'FU', CF: 'CF', CT: 'CT', IS: 'IS', EQ: '' };
  function simbInfo(sk) {
    if (sk.startsWith('is:')) {
      const [, sub, est] = sk.split(':');
      return { f: 'quad', mm: 2.5 * (sub === 'RL' ? 1.5 : sub === 'FR' ? 1.25 : 1.1), cor: est === 'A' ? '#1aff01' : '#ff0101', borda: est === 'A' ? '#0b6b00' : '#7a0000',
        txt: LETRA[sub] || '', vazado: est === 'A' };
    }
    return ({
      'tr:E': { f: 'tri', mm: 5, cor: '#ff0901' }, 'tr:P': { f: 'tri', mm: 5, cor: '#0501ff' },
      rg: { f: 'estrela4', mm: 5, cor: '#ff9e17' },
      bc: { f: 'aster', mm: 5, cor: '#11caed' }, cv: { f: 'aster', mm: 5, cor: '#cb02c6' }, re: { f: 'aster', mm: 5, cor: '#fc47ff' },
      'pr:PR': { f: 'seta', mm: 3, cor: '#b64900' }, 'pr:IF': { f: 'seta', mm: 3, cor: '#b64900', ponto: '#ffe14d' },
      ip: { f: 'estrela5', mm: 3, cor: '#ecd420', borda: '#ff0000', dupla: true },
      po: { f: 'circ', mm: 4, cor: '#ffffff', borda: '#000000' }, to: { f: 'circ', mm: 4, cor: '#cbcbcb', borda: '#535353' },
      pe: { f: 'quad', mm: 2.5, cor: '#000000', borda: '#5a5a5a' }, ec: { f: 'quad', mm: 5, cor: '#fb9a99' },
      se: { f: 'quad', mm: 6, cor: '#cfdec2', txt: 'SE', tcor: '#14181b' },
    })[sk] || { f: 'circ', mm: 3, cor: '#e7eaeb' };
  }
  // tipo (texto do índice) → chave do símbolo (o servidor manda a chave; isto é para a busca e para o /perto antigo)
  function skDe(tipo, cam) {
    const t = tipo || '', na = /\(NA\)/.test(t) ? 'A' : 'F';
    if (/^Religador/.test(t)) return 'is:RL:' + na;
    if (/^Chave fusível religadora/.test(t)) return 'is:FR:' + na;
    if (/^Chave fusível/.test(t)) return 'is:FU:' + na;
    if (/^Chave faca/.test(t)) return 'is:CF:' + na;
    if (/^Chave tripolar/.test(t)) return 'is:CT:' + na;
    if (/^Chave interruptora/.test(t)) return 'is:IS:' + na;
    return ({ 'Transformador': 'tr:E', 'Regulador de tensão': 'rg', 'Banco de capacitor': 'bc', 'Conversor / regulação': 'cv', 'Reator': 're',
      'Para-raios': 'pr:PR', 'Indicador de falta': 'pr:IF', 'Iluminação pública': 'ip', 'Poste': 'po', 'Torre': 'to', 'Ponto de entrega': 'pe',
      'Estrutura civil': 'ec', 'Subestação': 'se' })[t] || cam || '';
  }
  // prioridade no poste (a mesma de gis/api_grupos.py): menor = na frente
  const PRI = sk => sk === 'se' ? 0 : sk === 'rg' ? 1 : sk.startsWith('is:RL') ? 2 : (sk === 'bc' || sk === 'cv' || sk === 're') ? 3 :
    sk.startsWith('is:FR') ? 4 : sk.startsWith('is:') ? 5 : sk.startsWith('tr') ? 6 : sk.startsWith('pr') ? 7 : sk === 'ip' ? 8 :
    sk === 'pe' ? 9 : sk === 'ec' ? 10 : sk === 'to' ? 11 : sk === 'po' ? 12 : 13;
  // px por mm do QGIS conforme o zoom (cresce um pouco ao aproximar)
  const kZoom = z => Math.max(1.1, Math.min(2.5, 1.2 + (z - 14) * 0.27));
  const pxDe = (sk, z) => Math.max(4, Math.round(simbInfo(sk).mm * kZoom(z) * 2) / 2);
  const DPR = () => Math.min(3, window.devicePixelRatio || 1);
  function caminho(c, f, r) {
    c.beginPath();
    const poli = pts => { pts.forEach(([x, y], i) => (i ? c.lineTo(x * r, y * r) : c.moveTo(x * r, y * r))); c.closePath(); };
    if (f === 'circ') c.arc(0, 0, r, 0, 2 * Math.PI);
    else if (f === 'quad') c.rect(-r, -r, 2 * r, 2 * r);
    else if (f === 'tri') poli([[-0.866, 0.5], [0.866, 0.5], [0, -1]]);
    else if (f === 'estrela4') poli([[-0.22, -0.22], [-1, 0], [-0.22, 0.22], [0, 1], [0.22, 0.22], [1, 0], [0.22, -0.22], [0, -1]]);
    else if (f === 'seta') poli([[0, 1], [0.5, 0.5], [0.25, 0.5], [0.25, -1], [-0.25, -1], [-0.25, 0.5], [-0.5, 0.5]]);   // (arrow girada 180°)
    else if (f === 'aster') {                         // asterisk_fill do QGIS (braços de espessura 0,3)
      const h = 0.15, ip = h / Math.SQRT2, d1 = Math.SQRT1_2 - ip * 0.5, d2 = Math.SQRT1_2 + ip * 0.5;
      poli([[-h, -1], [h, -1], [h, -h - ip], [d1, -d2], [d2, -d1], [h + ip, -h], [1, -h], [1, h], [h + ip, h], [d2, d1], [d1, d2], [h, h + ip], [h, 1],
        [-h, 1], [-h, h + ip], [-d1, d2], [-d2, d1], [-h - ip, h], [-1, h], [-1, -h], [-h - ip, -h], [-d2, -d1], [-d1, -d2], [-h, -h - ip]]);
    } else if (f === 'estrela5' || f === 'estrela5b') {   // star do QGIS (5 pontas, miolo cos72/cos36); b: girada 34°
      const ri = Math.cos(72 * Math.PI / 180) / Math.cos(36 * Math.PI / 180), a0 = f === 'estrela5b' ? 34 * Math.PI / 180 : 0, pts = [];
      for (let i = 0; i < 10; i++) { const a = a0 - Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? ri : 1; pts.push([Math.cos(a) * rr, Math.sin(a) * rr]); }
      poli(pts);
    }
  }
  const sprites = new Map();
  function novoCanvas(w, h) {
    if (typeof OffscreenCanvas !== 'undefined') { try { return new OffscreenCanvas(w, h); } catch (e) { /* segue */ } }
    const c = document.createElement('canvas'); c.width = w; c.height = h; return c;
  }
  // símbolo pré-desenhado (um canvas por chave × tamanho × densidade da tela): o mapa só faz drawImage
  function sprite(sk, px, comTxt) {
    const d = DPR(), k = sk + '|' + px + '|' + d + '|' + (comTxt ? 1 : 0);
    let s = sprites.get(k);
    if (s) return s;
    const I = simbInfo(sk), r = px / 2 * (I.f === 'quad' ? 1 : 1), halo = Math.max(1.6, px * 0.16), lado = Math.ceil((px + 2 * halo + 3) * d);
    const cv = novoCanvas(lado, lado), c = cv.getContext('2d');
    c.translate(lado / 2, lado / 2); c.scale(d, d); c.lineJoin = 'round';
    const forma = f => { caminho(c, f, r); c.strokeStyle = 'rgba(0,0,0,.82)'; c.lineWidth = 2 * halo; c.stroke(); };
    forma(I.f); if (I.dupla) forma('estrela5b');
    const pinta = f => { caminho(c, f, r); c.fillStyle = I.cor; c.fill(); c.strokeStyle = I.borda || '#232323'; c.lineWidth = I.borda && I.f === 'circ' ? Math.max(1, px * 0.1) : I.dupla ? Math.max(0.5, px * 0.05) : 1; c.stroke(); };
    pinta(I.f); if (I.dupla) pinta('estrela5b');
    if (I.vazado) { c.fillStyle = 'rgba(8,12,10,.78)'; c.fillRect(-r * 0.52, -r * 0.52, r * 1.04, r * 1.04); }
    if (I.ponto) { c.beginPath(); c.arc(0, -r * 0.35, Math.max(1.2, r * 0.3), 0, 2 * Math.PI); c.fillStyle = I.ponto; c.fill(); }
    if (comTxt && I.txt && px >= 11) {
      c.font = `700 ${Math.max(7, Math.round(px * (I.txt.length > 1 ? 0.5 : 0.62)))}px system-ui,sans-serif`;
      c.textAlign = 'center'; c.textBaseline = 'middle';
      c.fillStyle = I.tcor || (I.vazado ? '#bfffb3' : '#fff');
      c.fillText(I.txt, 0, px * 0.04);
    }
    s = { cv, ax: lado / 2, ay: lado / 2, r: px / 2 };
    sprites.set(k, s);
    if (sprites.size > 600) sprites.delete(sprites.keys().next().value);
    return s;
  }
  // selo "+N" (outros ativos no mesmo poste; o poste não conta)
  function selo(n) {
    const d = DPR(), t = '+' + (n > 9 ? '9' : n), k = 'selo|' + t + '|' + d;
    let s = sprites.get(k);
    if (s) return s;
    const w = Math.ceil((t.length * 6 + 6) * d), h = Math.ceil(12 * d), cv = novoCanvas(w, h), c = cv.getContext('2d');
    c.scale(d, d);
    const W = w / d, H = h / d;
    c.beginPath(); if (c.roundRect) c.roundRect(0.5, 0.5, W - 1, H - 1, 5); else c.rect(0.5, 0.5, W - 1, H - 1);
    c.fillStyle = '#14181b'; c.fill(); c.strokeStyle = 'rgba(255,255,255,.85)'; c.lineWidth = 1; c.stroke();
    c.fillStyle = '#fff'; c.font = '700 9px system-ui,sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(t, W / 2, H / 2 + 0.5);
    s = { cv, w: W, h: H };
    sprites.set(k, s);
    return s;
  }
  // imagem (data URL) de um símbolo para o HTML (legenda, cartão, lista)
  const imgs = new Map();
  function imgSimb(sk, px) {
    const k = sk + '|' + px;
    if (imgs.has(k)) return imgs.get(k);
    const s = sprite(sk, px, true), c = document.createElement('canvas');
    c.width = s.cv.width; c.height = s.cv.height;
    c.getContext('2d').drawImage(s.cv, 0, 0);
    const u = c.toDataURL();
    imgs.set(k, u);
    return u;
  }
  const icone = (sk, px, cls) => `<img class="${cls || 'gis-sb'}" alt="" src="${imgSimb(sk, px || 14)}" style="width:${(sprite(sk, px || 14, true).cv.width / DPR()).toFixed(1)}px">`;

  // ---------- plotagem dos ativos em volta (zoom alto), agrupados por poste ----------
  // ao aproximar (pedido do usuário, prioridade): zoom 14 → equipamentos (religador, regulador, capacitor, chaves, trafos,
  // torres, SE); zoom 17 → todos os ativos (postes, IP, pontos de entrega, para-raios). Pela área visível inteira.
  // Agrupamento (pedido do usuário: "se tiver algum ativo além do trafo no mesmo poste, faz com o que é mais importante"):
  // o servidor (/api/gis/grupos, gis/api_grupos.py) devolve cada poste já resolvido: o símbolo do ativo mais importante e um
  // selo "+N" com os outros (o poste não conta). Do 14 ao 16 os grupos são só de equipamentos (juntos a até 4 m); do 17, por
  // poste (cada ativo no poste mais perto a até 3,5 m). Clicar abre o cartão do grupo (todos os ativos do poste + histórico).
  const Z_PERTO = 14, Z_TODOS = 17, Z_SELO = 15, Z_TXT = 17;   // (de 14 a 16 a camada raster 'ativos' mostra o resto como pontinhos)
  let tPerto = 0, pedidoPerto = 0, selId = null, apiGrupos = true;
  // Modular (pedido do usuário: zoom in/out fluido em máquina fraca): os grupos vêm em BLOCOS fixos da grade Web Mercator
  // z15 (equipamentos, a partir do zoom 14) e z17 (todos, a partir do 17), guardados em cache (até 400 blocos). Arrastar ou
  // aproximar/afastar só busca os blocos que faltam; o desenho é UM canvas com os símbolos pré-desenhados (drawImage), refeito
  // no fim de cada movimento com o que já está no cache (na hora) e de novo quando os blocos que faltavam chegam.
  const blocos = new Map(), pedindo = new Map();
  const BZ = { equip: 15, todos: 17 };
  const t2lon = (x, z) => x / 2 ** z * 360 - 180;
  const t2lat = (y, z) => { const n = Math.PI - 2 * Math.PI * y / 2 ** z; return 180 / Math.PI * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n))); };
  const l2x = (lon, z) => Math.floor((lon + 180) / 360 * 2 ** z);
  const l2y = (lat, z) => { const r = lat * Math.PI / 180; return Math.floor((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 * 2 ** z); };
  // grupo no formato do /grupos a partir de um item do /perto (servidor sem a rota nova)
  const deItem = it => ({ i: it.id, c: it.cam, t: it.tipo, r: it.rot, a: it.al || '', la: it.lat, lo: it.lon, s: skDe(it.tipo, it.cam), m: [] });
  // selo "+N": só quando há OUTRO EQUIPAMENTO no poste (religador com trafo auxiliar, chaves do by-pass do regulador…); N conta
  // os outros equipamentos, para-raios e IP. Poste, ponto de entrega, torre e estrutura civil não contam (sem isso quase todo
  // trafo, pelo para-raios, e toda IP ganhavam um "+1")
  function prepGrupo(g) {
    const p = map.options.crs.latLngToPoint(L.latLng(g.la, g.lo), 0);
    g.x0 = p.x; g.y0 = p.y; g.pri = PRI(g.s);
    const pr = g.m.map(m => PRI(m[4] || skDe(m[2], m[1])));
    g.n = g.pri <= 8 && pr.some(x => x <= 6) ? pr.filter(x => x <= 8).length : 0;
    return g;
  }
  function bloco(modo, x, y) {
    const z = BZ[modo], k = `${modo}/${x}/${y}`;
    if (blocos.has(k)) { const v = blocos.get(k); blocos.delete(k); blocos.set(k, v); return Promise.resolve(v); }   // (LRU)
    if (pedindo.has(k)) return pedindo.get(k);
    const bb = [t2lat(y + 1, z), t2lon(x, z), t2lat(y, z), t2lon(x + 1, z)].map(v => v.toFixed(6)).join(',');
    const so = modo === 'equip' ? '&so=equip' : '';
    const pede = () => apiGrupos ? fetch(`${API}grupos?bbox=${bb}${so}`).then(r => {
      if (r.status === 404) { apiGrupos = false; return pede(); }
      return r.json().then(j => (j && j.ok ? j.g.map(prepGrupo) : null));
    }) : fetch(`${API}perto?bbox=${bb}&n=6000${so}`).then(r => r.json()).then(j => (j && j.ok ? j.itens.map(deItem).map(prepGrupo) : null));
    const pr = pede().then(v => { if (v) { blocos.set(k, v); while (blocos.size > 400) blocos.delete(blocos.keys().next().value); } return v; })
      .catch(() => null).finally(() => pedindo.delete(k));
    pedindo.set(k, pr);
    return pr;
  }
  function chavesDaTela(modo) {
    const z = BZ[modo], b = map.getBounds().pad(0.1);
    const x0 = l2x(b.getWest(), z), x1 = l2x(b.getEast(), z), y0 = l2y(b.getNorth(), z), y1 = l2y(b.getSouth(), z);
    const ks = [];
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) ks.push([x, y]);
    return ks;
  }
  const modoDe = z => (z >= Z_TODOS ? 'todos' : 'equip');
  const ligado = () => !!map && S() && S().estado() === 'on';
  async function plotaPerto() {
    if (!map || !(await pronto)) return;
    const meu = ++pedidoPerto;
    const zm = map.getZoom();
    if (zm < Z_PERTO || !ligado()) { camada.limpa(); return; }
    const modo = modoDe(zm), ks = chavesDaTela(modo);
    if (ks.length > 160) return;                      // (tela enorme num zoom de transição: espera o próximo movimento)
    // 1º o que já está no cache (na hora); depois, se faltava bloco, de novo quando chegam
    const cache = ks.map(([x, y]) => blocos.get(`${modo}/${x}/${y}`));
    camada.desenha(juntaGrupos(cache), modo);
    if (cache.every(Boolean)) return;
    const res = await Promise.all(ks.map(([x, y]) => bloco(modo, x, y)));
    if (meu !== pedidoPerto || !ligado() || map.getZoom() < Z_PERTO || modoDe(map.getZoom()) !== modo) return;
    camada.desenha(juntaGrupos(res), modo);
    // bloco que não veio (o servidor reiniciando): tenta de novo daqui a pouco, sem esperar o próximo movimento
    if (res.some(v => !v)) { clearTimeout(tPerto); tPerto = setTimeout(plotaPerto, 2500); }
  }
  function juntaGrupos(listas) {
    const vistos = new Set(), out = [];
    listas.forEach(l => (l || []).forEach(g => { if (!vistos.has(g.i)) { vistos.add(g.i); out.push(g); } }));
    // teto por tela (máquina fraca): ficam os mais importantes; desenha do menos para o mais importante (o importante por cima)
    out.sort((a, b) => a.pri - b.pri);
    if (out.length > 15000) out.length = 15000;
    return out.reverse();
  }

  // camada de símbolos: um canvas no pane 'gis-perto' (640), do tamanho da tela com folga (PAD); no arrasto o pane do mapa o
  // leva; no zoom (roda, pinça, voo) é esticado pelo transform como os quadros do satélite e refeito no fim do movimento.
  // Ao afastar para baixo do zoom 14 some JÁ no começo da animação (antes ficava a bolha de pontos encolhendo até o moveend +
  // 250 ms + a resposta); ao passar do 17 para baixo, ficam só os equipamentos na hora.
  // Dois canvas (o da tela e o de trás): o desenho novo é feito no de trás em fatias de ~8 ms por quadro (na máquina fraca,
  // milhares de símbolos de uma vez travavam o fim do movimento) e só então troca; no meio de um zoom a fatia para.
  const PAD = 0.25, FATIA_MS = 8;
  const camada = {
    cvs: null, cv: null, d: null, pos: [], grade: null, ultimo: null, job: null, ms: 0,
    cria() {
      this.cvs = [0, 1].map(() => { const c = L.DomUtil.create('canvas', 'leaflet-zoom-animated gis-simb', paneP); c.style.pointerEvents = 'none'; c.style.display = 'none'; return c; });
      this.cv = this.cvs[0];
      map.on('zoomanim', e => this.anima(e.center, e.zoom));
      map.on('zoom', () => { if (!map._animatingZoom) this.anima(map.getCenter(), map.getZoom()); });
      map.on('zoomstart', () => this.para());
      map.on('viewreset', () => { if (this.ultimo) this.desenha(this.ultimo.gs, this.ultimo.modo); });
    },
    para() { if (this.job) { cancelAnimationFrame(this.job.raf); this.job = null; } },
    limpa() {
      this.para();
      this.d = null; this.pos = []; this.grade = null; this.ultimo = null;
      if (this.cvs) this.cvs.forEach(c => { c.width = c.height = 0; c.style.display = 'none'; });
      dica(null);
    },
    anima(center, zoom) {
      if (!this.d) return;
      if (zoom < Z_PERTO - 0.01 || !ligado()) { this.cv.style.display = 'none'; dica(null); return; }
      if (this.d.modo === 'todos' && zoom < Z_TODOS - 0.01 && !this.d.soEquip) this.soEquip();   // (só os equipamentos)
      if (this.cv.width) this.cv.style.display = '';
      const s = map.getZoomScale(zoom, this.d.z), o = map.project(this.d.nw, zoom).subtract(map._getNewPixelOrigin(center, zoom));
      L.DomUtil.setTransform(this.cv, o, s);
    },
    desenha(gs, modo) {
      if (!this.cvs || !map) return;
      this.para();
      this.ultimo = { gs, modo };
      const t = map.getSize(), p0 = map.containerPointToLayerPoint(t.multiplyBy(-PAD)).round(), W = Math.round(t.x * (1 + 2 * PAD)), H = Math.round(t.y * (1 + 2 * PAD));
      const D = { z: map.getZoom(), nw: map.layerPointToLatLng(p0), p0, origem: map.getPixelOrigin(), W, H, modo, soEquip: false };
      const cv = this.cvs[this.cv === this.cvs[0] ? 1 : 0], d = DPR();
      if (cv.width !== Math.round(W * d) || cv.height !== Math.round(H * d)) { cv.width = Math.round(W * d); cv.height = Math.round(H * d); cv.style.width = W + 'px'; cv.style.height = H + 'px'; }
      else cv.getContext('2d').clearRect(0, 0, cv.width, cv.height);
      const job = this.job = { D, cv, gs, i: 0, pos: [], grade: new Map(), tam: {}, ms: 0, raf: 0 };
      const passo = () => {
        if (this.job !== job) return;
        if (map._animatingZoom || Math.abs(map.getZoom() - D.z) > 1e-6) { this.job = null; return; }   // (o próximo moveend refaz)
        const t0 = performance.now();
        this.pintaFatia(job, t0 + FATIA_MS);
        job.ms += performance.now() - t0;
        if (job.i < gs.length) { job.raf = requestAnimationFrame(passo); return; }
        // pronto: troca os canvas
        this.job = null;
        L.DomUtil.setPosition(cv, D.p0);
        cv.style.display = job.pos.length ? '' : 'none';
        if (this.cv !== cv) this.cv.style.display = 'none';
        this.cv = cv; this.d = D; this.pos = job.pos; this.grade = job.grade; this.ms = job.ms;
      };
      passo();
    },
    pintaFatia(job, ate, filtro) {
      const D = job.D, gs = job.gs, d = DPR(), c = job.cv.getContext('2d'), z = D.z;
      const k = Math.pow(2, z), ox = D.origem.x + D.p0.x, oy = D.origem.y + D.p0.y, txt = z >= Z_TXT, comSelo = z >= Z_SELO, cel = 24;
      for (; job.i < gs.length; job.i++) {
        if ((job.i & 63) === 0 && performance.now() > ate) break;
        const g = gs[job.i];
        if (filtro && g.pri > 6) continue;
        const x = g.x0 * k - ox, y = g.y0 * k - oy;   // (projetado uma vez no zoom 0, na chegada do bloco)
        if (x < -20 || y < -20 || x > D.W + 20 || y > D.H + 20) continue;
        const px = job.tam[g.s] || (job.tam[g.s] = pxDe(g.s, z)), s = sprite(g.s, px, txt);
        c.drawImage(s.cv, Math.round(x * d - s.ax), Math.round(y * d - s.ay));
        if (comSelo && g.n > 0) {
          const b = selo(g.n);
          c.drawImage(b.cv, Math.round((x + s.r - 1) * d), Math.round((y - s.r - b.h + 3) * d));
        }
        const i = job.pos.length, p = { g, x: x + D.p0.x, y: y + D.p0.y, r: Math.max(s.r + 3, 7) };
        job.pos.push(p);
        const kc = Math.floor(p.x / cel) + ',' + Math.floor(p.y / cel);
        (job.grade.get(kc) || job.grade.set(kc, []).get(kc)).push(i);
      }
    },
    // afastando do 17 para baixo: o canvas da tela refeito na hora só com os equipamentos (poucos), na mesma posição
    soEquip() {
      this.para();
      const D = this.d, cv = this.cv;
      D.soEquip = true;
      cv.getContext('2d').clearRect(0, 0, cv.width, cv.height);
      const job = { D, cv, gs: this.ultimo ? this.ultimo.gs : [], i: 0, pos: [], grade: new Map(), tam: {} };
      this.pintaFatia(job, Infinity, true);
      this.pos = job.pos; this.grade = job.grade;
    },
    // o grupo sob o ponto (px do container); o de cima (o último desenhado) ganha; null fora do desenho atual
    acha(cp) {
      if (!this.d || !this.grade || this.cv.style.display === 'none' || map._animatingZoom || Math.abs(map.getZoom() - this.d.z) > 1e-6) return null;
      const lp = map.containerPointToLayerPoint(cp), cel = 24, gx = Math.floor(lp.x / cel), gy = Math.floor(lp.y / cel);
      let melhor = null, dm = Infinity;
      for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
        for (const i of this.grade.get((gx + dx) + ',' + (gy + dy)) || []) {
          const p = this.pos[i], dd = Math.hypot(p.x - lp.x, p.y - lp.y);
          if (dd <= p.r && (dd < dm - 0.5 || (Math.abs(dd - dm) <= 0.5 && i > melhor.i))) { melhor = { p, i }; dm = dd; }
        }
      }
      return melhor ? melhor.p.g : null;
    },
  };
  // dica ao passar o mouse (uma só, reaproveitada)
  let dicaL = null, dicaG = null;
  const NOME_PLURAL = { 'Chave faca': 'Chaves faca', 'Chave fusível': 'Chaves fusível', 'Iluminação pública': 'IPs', 'Para-raios': 'Para-raios',
    'Ponto de entrega': 'Pontos de entrega', 'Transformador': 'Transformadores' };
  function resumoMembros(m) {
    const cont = new Map();
    m.forEach(x => { if (x[1] !== 'po') { const t = String(x[2] || '').replace(' (NA)', ''); cont.set(t, (cont.get(t) || 0) + 1); } });
    return [...cont].map(([t, n]) => (n > 1 ? `${n} ${NOME_PLURAL[t] || t}` : t)).join(', ');
  }
  function dica(g) {
    if (g === dicaG) return;
    dicaG = g;
    if (!g) { if (dicaL && map) map.closeTooltip(dicaL); return; }
    if (!dicaL) dicaL = L.tooltip({ direction: 'top', offset: [0, -8], className: 'gis-dica', opacity: 1 });
    const r = resumoMembros(g.m), poste = g.m.some(x => x[1] === 'po');
    dicaL.setLatLng([g.la, g.lo]).setContent(`<b>${esc(g.t)}</b> ${esc(g.r)}${g.a ? ' · ' + esc(g.a) : ''}` +
      (r ? `<br><span class="gis-dica-m">+ ${esc(r)}${poste ? ' (mesmo poste)' : ''}</span>` : ''));
    map.openTooltip(dicaL);
  }
  // mouse e clique nos símbolos: pelo container do mapa (fase de captura: o clique num símbolo não chega às outras camadas —
  // o vão do raster, a área do município — como antes com os circleMarker de bubblingMouseEvents:false)
  function ligaPonteiro() {
    const el = map.getContainer();
    let x0 = 0, y0 = 0, raf = 0, ult = null, cursor = false;
    const cp = e => { const r = el.getBoundingClientRect(); return L.point(e.clientX - r.left, e.clientY - r.top); };
    el.addEventListener('pointerdown', e => { x0 = e.clientX; y0 = e.clientY; }, true);
    el.addEventListener('click', e => {
      if (Math.hypot(e.clientX - x0, e.clientY - y0) > 6) return;   // (arrasto)
      const g = camada.acha(cp(e));
      if (!g) return;
      e.stopPropagation(); e.preventDefault();
      dica(null);
      seleciona(g);
    }, true);
    el.addEventListener('mousemove', e => {
      ult = e;
      if (raf) return;
      raf = requestAnimationFrame(() => {
        raf = 0;
        const g = e.buttons ? null : camada.acha(cp(ult));
        dica(g);
        if (g) { el.style.cursor = 'pointer'; cursor = true; } else if (cursor) { el.style.cursor = ''; cursor = false; }
      });
    }, { passive: true });
    el.addEventListener('mouseleave', () => { dica(null); if (cursor) { el.style.cursor = ''; cursor = false; } });
  }

  // ---------- ir até um ativo ----------
  async function vai(it) {
    if (!(await satAberto())) { alert('O mapa de satélite não abriu (sem internet?).'); return; }
    if (it.lat == null || it.lon == null || !isFinite(+it.lat) || !isFinite(+it.lon)) {   // SS sem ativo nem coordenada: só o cartão
      selId = null;
      if (marca) { map.removeLayer(marca); marca = null; }
      if (it.ss && it.al) await vaiAl(it.al, true);    // com o alimentador da SS: a rede dele na tela (vaiAl fecha o cartão antigo)
      abreCartao(it, true);
      return;
    }
    const z = it.tipo === 'Subestação' ? 17 : 18.5;
    selId = it.id;
    marcaPonto(it);
    abreCartao(it, true);
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 60))));
    const alvo = L.latLng(it.lat, it.lon), zz = Math.max(z, Math.min(map.getZoom(), 19));
    const centro = centroLivre(alvo, zz);
    // no voo as linhas T1/T2 (canvas do satélite, refeitas só parado) ficavam esticadas como manchas: somem e voltam no pouso
    const pl = map.getPane('st-linhas');
    if (pl) { pl.style.transition = 'opacity .15s'; pl.style.opacity = '0'; map.once('moveend', () => { setTimeout(() => { pl.style.opacity = '1'; }, 120); }); }
    map.flyTo(centro, zz, { duration: 1.1 });
    // algo (limites do estado, tela cheia) puxou o mapa no meio do voo: refaz sem animação
    map.once('moveend', () => { if (selId === it.id && map.getCenter().distanceTo(centro) > 30) map.setView(centro, zz, { animate: false }); });
  }
  // celular (tela estreita): o cartão fica embaixo e cobre metade do mapa; o ponto escolhido não pode ficar atrás dele.
  // O centro do voo desce para o alvo cair no meio da faixa livre acima do cartão (conta o cartão na altura máxima,
  // porque ele cresce quando os dados chegam)
  const telaEstreita = () => !!(window.matchMedia && window.matchMedia('(max-width:640px)').matches);
  function livreEmbaixo() {
    if (!telaEstreita() || !map) return 0;
    const box = map.getContainer().parentNode.getBoundingClientRect(), mb = map.getContainer().getBoundingClientRect();
    const topoCartao = box.top + box.height - 56 - CARTAO_MAX_CEL * box.height;   // (bottom:56px; max-height do @media)
    return Math.max(0, mb.bottom - topoCartao);
  }
  function centroLivre(alvo, zz) {
    const cobre = livreEmbaixo();
    if (!cobre) return alvo;
    const H = map.getSize().y, livre = Math.max(80, H - cobre);
    const dy = H / 2 - livre / 2;                     // o alvo vai para a metade da faixa livre (de cima até o cartão)
    return map.unproject(map.project(alvo, zz).add([0, dy]), zz);
  }
  // clique no mapa (grupo do /grupos: o ativo da frente) ou na lista: marca o ponto e abre o cartão
  function seleciona(x) {
    const it = x.i ? { id: x.i, cam: x.c, tipo: x.t, rot: x.r, al: x.a, lat: x.la, lon: x.lo, s: x.s, sub: '' } : x;
    selId = it.id; marcaPonto(it); abreCartao(it, false);
  }
  function marcaPonto(it) {
    if (marca) map.removeLayer(marca);
    marca = L.marker([it.lat, it.lon], { pane: 'gis-sel', interactive: false, keyboard: false,
      icon: L.divIcon({ className: 'gis-mk', iconSize: [34, 34], iconAnchor: [17, 17], html: `<i style="--c:${cor(it.tipo)}"></i>` }) }).addTo(map);
  }
  // alimentador: zoom na caixa da rede dele (dados/alimentadores_gis.json, gerado da base GIS)
  let caixas = null;
  // comCartao: um cartão vai abrir em seguida (SS sem ponto): no celular a rede fica na faixa acima dele
  async function vaiAl(cod, comCartao) {
    if (!caixas) caixas = fetch(new URL('../dados/alimentadores_gis.json', AQUI).href).then(r => r.json()).catch(() => ({}));
    const j = await caixas, b = j && j.caixa && j.caixa[cod];
    if (!b || !(await satAberto())) return false;
    fechaCartao();
    const cobre = comCartao ? livreEmbaixo() : 0;
    map.flyToBounds([[b[0], b[1]], [b[2], b[3]]], cobre ? { paddingTopLeft: [24, 24], paddingBottomRight: [24, cobre + 16], duration: 1.1, maxZoom: 16 } :
      { padding: [40, 40], duration: 1.1, maxZoom: 16 });
    return true;
  }

  // ---------- cartão do ativo / do grupo do poste ----------
  // Pedido do usuário: "adicionar o histórico de SS ou OS aberta no ativo, ou no bloco de ativos caso tenha mais de um ativo no
  // poste". O cartão mostra os ativos do poste em abas (o clicado aberto; /api/gis/grupo) e a seção Histórico com as OS (tabela
  // os do índice da base GIS) e as SS (ss.sqlite) de TODOS eles, por data, com contadores e o filtro "só abertas"
  // (/api/gis/historico). OS abertas: CRIADA, DESPACHADA, PROGRAMADA, A REPROGRAMAR, REPROGRAMADA; SS aberta: PENDENTE.
  let cartao = null, pedidoItem = 0;
  function caixaCartao() {
    if (cartao && cartao.isConnected) return cartao;
    cartao = document.createElement('aside');
    cartao.className = 'gis-cartao';
    cartao.setAttribute('aria-live', 'polite');
    cartao.addEventListener('click', e => {
      if (e.target.closest('.gis-x')) { fechaCartao(); return; }
      const t = e.target.closest('[data-ir]');
      if (t) { e.preventDefault(); const d = JSON.parse(t.dataset.ir); vai(d); return; }
      const s = e.target.closest('[data-ss]');
      if (s) { e.preventDefault(); vaiSS(s.dataset.ss); return; }
      const a = e.target.closest('[data-aba]');
      if (a) { e.preventDefault(); trocaAba(+a.dataset.aba); return; }
      const mais = e.target.closest('[data-hmais]');
      if (mais) { e.preventDefault(); histEstado.todos = true; poeHist(); return; }
      const cp = e.target.closest('[data-copia]');
      if (cp) { const ok = t => { cp.textContent = t; setTimeout(() => { cp.textContent = 'Copiar'; }, 1400); }; if (navigator.clipboard) navigator.clipboard.writeText(cp.dataset.copia).then(() => ok('Copiado'), () => ok('Não copiou')); else ok('Não copiou'); }
    });
    cartao.addEventListener('change', e => {
      if (e.target.matches('.gis-hf input')) { histEstado.soAbertas = e.target.checked; lsSet('gis-hist-abertas', e.target.checked ? '1' : '0'); poeHist(); }
    });
    ['pointerdown', 'wheel', 'dblclick'].forEach(ev => cartao.addEventListener(ev, e => e.stopPropagation()));
    cartao.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); fechaCartao(); } });
    (map ? map.getContainer().parentNode : document.body).append(cartao);
    return cartao;
  }
  function fechaCartao() {
    if (cartao) cartao.remove();
    cartao = null; selId = null; grupoAtual = null;
    if (marca && map) { map.removeLayer(marca); marca = null; }
  }
  const linhaCampo = ([c, v]) => `<tr><th>${esc(c)}</th><td>${esc(v)}</td></tr>`;
  const grupoHtml = (g, fechado) => `<details${fechado ? '' : ' open'}><summary>${esc(g.t)} <i>${g.c.length}</i></summary>` +
    `<table>${g.c.map(linhaCampo).join('')}</table></details>`;
  const pegaJson = url => fetch(url).then(r => r.json()).catch(() => null);
  const skIt = it => it.s || skDe(it.tipo, it.cam);
  function cabecalho(it) {
    const temLL = it.lat != null && it.lon != null && isFinite(+it.lat) && isFinite(+it.lon), ss = it.ss || null;
    const ll = temLL ? `${(+it.lat).toFixed(6)}, ${(+it.lon).toFixed(6)}` : '';
    const sit = ss ? `<span class="gis-sit" data-s="${corSit(ss.situacao)}">${esc(ss.situacao || 'SS')}</span>` : '';
    const sk = skIt(it), ic = sk && !ss && it.tipo !== 'UC' ? `<span class="gis-ic gis-ic-sb">${icone(sk, 16)}</span>` : `<span class="gis-ic" style="--c:${cor(it.tipo)}"></span>`;
    return `<header>${ic}<div><small>${esc(it.tipo)}</small><h3>${esc(it.tipo === 'UC' ? 'UC ' + it.rot : it.rot)}</h3>` +
      `${it.sub ? `<p>${esc(it.sub)}</p>` : ''}</div><button type="button" class="gis-x" aria-label="Fechar">×</button></header>` +
      `<div class="gis-meta">${sit}${it.al ? `<span class="gis-chip">${esc(it.al)}</span>` : ''}` +
      (temLL ? `<span class="gis-ll">${ll}</span><button type="button" class="gis-bt" data-copia="${ll}">Copiar</button>` +
        `<a class="gis-bt" href="https://www.google.com/maps?q=${it.lat},${it.lon}" target="_blank" rel="noopener">Google Maps</a>` :
        `<span class="gis-ll">${ss && it.al ? 'sem ponto no mapa · na tela, a rede do alimentador' : 'sem localização no mapa'}</span>`) + '</div>';
  }
  let grupoAtual = null;                              // {membros, sel, hist}
  const histEstado = { soAbertas: lsGet('gis-hist-abertas') === '1', todos: false };
  async function abreCartao(it, foco) {
    const el = caixaCartao(), meu = ++pedidoItem, ss = it.ss || null;
    grupoAtual = null;
    el.innerHTML = cabecalho(it) + `<div class="gis-corpo"><p class="gis-carrega">${ss ? 'Carregando os dados da SS…' : 'Carregando os dados do QGIS…'}</p></div>`;
    if (foco) el.querySelector('.gis-x').focus({ preventScroll: true });
    if (ss) {                                          // SS: os dados dela e, se ligada, os do ativo
      const [j, js] = await Promise.all([it.id ? pegaJson(`${API}item?id=${it.id}`) : null, pegaJson(`${API}ss?n=${encodeURIComponent(ss.n)}`)]);
      if (meu !== pedidoItem || !el.isConnected) return;
      const corpo = el.querySelector('.gis-corpo');
      if (!js || !js.ok) { corpo.innerHTML = '<p class="gis-carrega">Não foi possível ler os dados desta SS (índice de SS: rode "Atualizar SS (reindexar).bat").</p>'; return; }
      const at = js.ativo;
      let h = at ? `<p class="gis-extra">Ativo ligado: <a href="#" data-ir='${esc(JSON.stringify(at))}'>${esc(at.tipo)} ${esc(at.rot)} →</a><br><span>${esc(js.ligacao)}</span></p>` :
        `<p class="gis-extra">Sem ativo ligado na base GIS: a SS não tem Id do GIS, código de equipamento nem coordenada que batam com a base.</p>`;
      h += (js.grupos || []).map(g => grupoHtml(g, g.fechado)).join('');
      if (j && j.ok) h += (j.grupos || []).map(g => grupoHtml({ t: 'Ativo · ' + g.t, c: g.c }, true)).join('');
      corpo.innerHTML = h || '<p class="gis-carrega">Sem dados.</p>';
      return;
    }
    // ativo: o grupo do poste (todos os ativos dele), os dados do clicado e o histórico de todos
    const [jg, j] = await Promise.all([pegaJson(`${API}grupo?id=${it.id}`), pegaJson(`${API}item?id=${it.id}`)]);
    if (meu !== pedidoItem || !el.isConnected) return;
    const membros = jg && jg.ok && jg.membros && jg.membros.length ? jg.membros :
      [{ id: it.id, cam: it.cam, tipo: it.tipo, rot: it.rot, sub: it.sub, al: it.al, lat: it.lat, lon: it.lon, s: skIt(it) }];
    grupoAtual = { membros, sel: it.id, itens: { [it.id]: j }, hist: null, meu };
    histEstado.todos = false;
    const corpo = el.querySelector('.gis-corpo');
    corpo.innerHTML = abasHtml() + '<section class="gis-hist"><p class="gis-carrega">Carregando o histórico (OS e SS)…</p></section><div class="gis-attr"></div>';
    poeAtributos();
    const h = await pegaJson(`${API}historico?ids=${membros.map(m => m.id).join(',')}`);
    if (meu !== pedidoItem || !el.isConnected || !grupoAtual) return;
    grupoAtual.hist = h && h.ok ? h : histDoItem(j);
    poeHist();
  }
  // servidor sem /historico: as OS do /item (os/os_total) e as SS do /ss?e=
  function histDoItem(j) {
    const os = (j && j.os) || [], ab = s => /CRIADA|DESPACHADA|PROGRAMADA|REPROGRAMAR|REPROGRAMADA/i.test(s || '');
    return { ok: true, antigo: true, os: os.map(o => ({ e: j.id, n: o.num, sit: o.situacao, ab: ab(o.situacao), tipo: o.esquema, d: o.criada, fim: o.fim, eq: o.equipe, como: o.ligacao })),
      ss: [], os_total: (j && j.os_total) || os.length, os_abertas: os.filter(o => ab(o.situacao)).length, ss_total: 0, ss_abertas: 0, msg: [] };
  }
  function abasHtml() {
    const G = grupoAtual;
    if (!G || G.membros.length < 2) return '';
    return `<nav class="gis-abas" aria-label="Ativos neste poste (${G.membros.length})"><span class="gis-abas-t">Neste poste · ${G.membros.length}</span>` +
      G.membros.map(m => `<button type="button" data-aba="${m.id}" aria-pressed="${m.id === G.sel}" title="${esc(m.tipo)} ${esc(m.rot)}">` +
        `${icone(m.s || skDe(m.tipo, m.cam), 13)}<span>${esc(String(m.tipo).replace('Iluminação pública', 'IP').replace('Ponto de entrega', 'PE'))}</span>` +
        `<b>${esc(m.rot)}</b></button>`).join('') + '</nav>';
  }
  async function trocaAba(id) {
    const G = grupoAtual;
    if (!G || !cartao) return;
    G.sel = id;
    const m = G.membros.find(x => x.id === id);
    cartao.querySelectorAll('[data-aba]').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.aba === id)));
    if (m) {                                           // cabeçalho e ponto marcado do ativo escolhido
      const hd = cartao.querySelector('header'), mt = cartao.querySelector('.gis-meta'), tmp = document.createElement('div');
      tmp.innerHTML = cabecalho(m);
      hd.replaceWith(tmp.firstElementChild); mt.replaceWith(tmp.firstElementChild);
      selId = id; marcaPonto(m);
    }
    if (!(id in G.itens)) {
      const at = cartao.querySelector('.gis-attr');
      if (at) at.innerHTML = '<p class="gis-carrega">Carregando os dados do QGIS…</p>';
      G.itens[id] = await pegaJson(`${API}item?id=${id}`);
      if (grupoAtual !== G || G.sel !== id) return;
    }
    poeAtributos();
    poeHist();
  }
  function poeAtributos() {
    const G = grupoAtual, el = cartao && cartao.querySelector('.gis-attr');
    if (!G || !el) return;
    const j = G.itens[G.sel], it = G.membros.find(m => m.id === G.sel) || {};
    if (!j || !j.ok) { el.innerHTML = '<p class="gis-carrega">Não foi possível ler os dados deste ativo na base GIS.</p>'; return; }
    let extra = '';
    if (j.trafo) extra += `<p class="gis-extra">Transformador da UC: <a href="#" data-ir='${esc(JSON.stringify({ id: j.trafo.id, tipo: 'Transformador', rot: j.trafo.cod, lat: j.trafo.lat, lon: j.trafo.lon, al: it.al, sub: '' }))}'>${esc(j.trafo.cod)} →</a></p>`;
    if (j.ucs != null) extra += `<p class="gis-extra">${j.ucs.toLocaleString('pt-BR')} UC${j.ucs === 1 ? '' : 's'} ligada${j.ucs === 1 ? '' : 's'} neste transformador (consumidores do GIS)</p>`;
    const titulo = G.membros.length > 1 ? `<p class="gis-sec">Dados de ${esc(it.tipo || '')} ${esc(it.rot || '')}</p>` : '';
    el.innerHTML = titulo + extra + ((j.grupos || []).map(g => grupoHtml(g, g.fechado)).join('') || '<p class="gis-carrega">Sem atributos.</p>');
  }
  const dataBr = s => { const m = String(s || '').match(/^(\d{4})-(\d{2})-(\d{2})/); return m ? `${m[3]}/${m[2]}/${m[1]}` : (s || ''); };
  const sitOS = (s, ab) => ab ? 'pend' : /EXECUT/i.test(s) ? 'ok' : /CANCEL/i.test(s) ? 'canc' : '';
  function poeHist() {
    const G = grupoAtual, el = cartao && cartao.querySelector('.gis-hist');
    if (!G || !el || !G.hist) return;
    const h = G.hist, nomes = {}, varios = G.membros.length > 1;
    G.membros.forEach(m => { nomes[m.id] = `${String(m.tipo).replace(' (NA)', '')} ${m.rot}`; });
    let linhas = [...h.os.map(o => ({ k: 'OS', ...o })), ...h.ss.map(s => ({ k: 'SS', ...s }))];
    linhas.sort((a, b) => (b.ab - a.ab) || String(b.d).localeCompare(String(a.d)));   // abertas primeiro, depois a mais recente
    const tot = linhas.length;
    if (histEstado.soAbertas) linhas = linhas.filter(x => x.ab);
    const LIM = 40, corta = !histEstado.todos && linhas.length > LIM;
    const cont = `<span class="gis-hc${h.os_abertas ? ' ab' : ''}">OS <b>${h.os_abertas || 0}</b> aberta${h.os_abertas === 1 ? '' : 's'} · ${h.os_total || 0}</span>` +
      `<span class="gis-hc${h.ss_abertas ? ' ab' : ''}">SS <b>${h.ss_abertas || 0}</b> pendente${h.ss_abertas === 1 ? '' : 's'} · ${h.ss_total || 0}</span>`;
    const lis = (corta ? linhas.slice(0, LIM) : linhas).map(x => {
      const num = x.k === 'SS' ? `<a href="#" data-ss="${esc(x.n)}">${esc(x.n)}</a>` : `<span>${esc(x.n)}</span>`;
      const sit = x.k === 'SS' ? corSit(x.sit) : sitOS(x.sit, x.ab);
      const det = [x.tipo, varios && nomes[x.e], x.como && 'ligada pelo ' + x.como].filter(Boolean).map(esc).join(' · ');
      return `<li class="${x.ab ? 'ab' : ''}"><time>${esc(dataBr(x.d))}</time><b class="gis-hk" data-k="${x.k}">${x.k}</b>${num}` +
        `<span class="gis-sit" data-s="${sit}">${esc(String(x.sit).replace(/^SS /, ''))}</span>` +
        (x.aprox ? '<span class="gis-aprox" title="Ligada pelo local aproximado: pode ser de um ativo vizinho">aprox.</span>' : '') +
        (det ? `<small>${det}</small>` : '') + (x.desc ? `<small class="gis-hd">${esc(x.desc)}</small>` : '') + '</li>';
    }).join('');
    const vazio = !tot ? 'Sem OS nem SS ligadas a ' + (varios ? 'estes ativos.' : 'este ativo.') : histEstado.soAbertas && !linhas.length ? 'Nenhuma OS ou SS aberta.' : '';
    const avisos = (h.msg || []).map(m => `<p class="gis-nota">${esc(m)}</p>`).join('') +
      ((h.os_total || 0) > h.os.length ? `<p class="gis-nota">Mostrando as ${h.os.length} OS mais recentes de ${h.os_total}.</p>` : '');
    el.innerHTML = `<details open><summary>Histórico${varios ? ' do poste' : ''} <i>${tot}</i></summary>` +
      `<div class="gis-hf">${cont}<label><input type="checkbox"${histEstado.soAbertas ? ' checked' : ''}> só abertas</label></div>` + avisos +
      (vazio ? `<p class="gis-nota">${vazio}</p>` : `<ul class="gis-hl">${lis}</ul>`) +
      (corta ? `<button type="button" class="gis-bt gis-hmais" data-hmais="1">Mostrar todas (${linhas.length})</button>` : '') + '</details>';
  }
  // abre uma SS pelo número (lista do histórico ou outro módulo): zoom no ativo dela e o cartão da SS
  async function vaiSS(num) {
    const j = await pegaJson(`${API}ss?n=${encodeURIComponent(num)}`);
    if (j && j.ok && j.item) vai(j.item);
  }

  // ---------- legenda dos símbolos (botão "?" ao lado de Satélite | Ruas; o painel abre em cima do grupo) ----------
  const LEG = [
    ['se', 'Subestação', '21_Subestacao (área) · aqui um quadrado com SE'],
    ['rg', 'Regulador de tensão', '04_Regulador · star_diamond'],
    ['is:RL:F', 'Religador fechado (NF)', '02_Equipamento_Isolacao · quadrado vermelho, maior, "RL"'],
    ['is:RL:A', 'Religador aberto (NA)', 'verde e vazado = aberta'],
    ['bc', 'Banco de capacitor', '06_Equipamento_Regulacao · asterisco ciano'],
    ['cv', 'Conversor / inversor (SIGFI)', '06_Equipamento_Regulacao · asterisco magenta'],
    ['is:FR:F', 'Chave fusível religadora (trip saver)', 'quadrado vermelho "FR"'],
    ['is:FU:F', 'Chave fusível', '"FU" · faca "CF" · tripolar "CT" · interruptora "IS"'],
    ['is:FU:A', 'Chave aberta (NA)', 'verde e vazado'],
    ['tr:E', 'Transformador Energisa', '01_Transformador · triângulo vermelho'],
    ['tr:P', 'Transformador particular', 'triângulo azul'],
    ['pr:PR', 'Para-raios', '05_Equipamento_Protecao · seta para baixo'],
    ['pr:IF', 'Indicador de falta', 'a mesma seta com ponto amarelo'],
    ['ip', 'Iluminação pública', '10_IP · estrela amarela'],
    ['pe', 'Ponto de entrega', '15_Ponto_Entrega · quadrado preto'],
    ['ec', 'Estrutura civil', '09_Estrutura_Civil'],
    ['to', 'Torre', '11_Torres · círculo cinza'],
    ['po', 'Poste', '13_Postes · círculo branco'],
  ];
  let legEl = null;
  function legenda(abre) {
    if (!legEl) {
      legEl = document.createElement('div');
      legEl.className = 'gis-leg';
      legEl.id = 'gis-leg';
      legEl.setAttribute('role', 'dialog');
      legEl.setAttribute('aria-label', 'Legenda dos símbolos da rede');
      legEl.innerHTML = '<header><b>Símbolos da rede</b><button type="button" class="gis-x" aria-label="Fechar legenda">×</button></header>' +
        '<p class="gis-nota">Simbologia oficial do GIS EO (QGIS). Da maior para a menor prioridade no poste:</p><ul>' +
        LEG.map(([sk, n, d]) => `<li>${icone(sk, sk.startsWith('is:') ? 15 : 13, 'gis-sb gis-leg-i')}<span><b>${esc(n)}</b><small>${esc(d)}</small></span></li>`).join('') +
        `</ul><p class="gis-nota"><span class="gis-leg-selo">+2</span> há outro equipamento no mesmo poste (o número conta também para-raios e IP; o poste não). No mapa fica o mais ` +
        `importante; clique para ver todos e o histórico de OS e SS. Do zoom 14 ao 16: só equipamentos (juntos a até 4 m); do 17: por ` +
        `poste (cada ativo no poste mais perto, até 3,5 m).</p>`;
      ['pointerdown', 'wheel', 'dblclick', 'click'].forEach(ev => legEl.addEventListener(ev, e => e.stopPropagation()));
      legEl.addEventListener('click', e => { if (e.target.closest('.gis-x')) legenda(false); });
      legEl.addEventListener('keydown', e => { if (e.key === 'Escape') { e.stopPropagation(); legenda(false); } });
      botaoVis.append(legEl);                         // (dentro do grupo Satélite | Ruas: filho direto de .mt-mapa fica invisível, mapa-sat-to.js)
    }
    const on = abre === undefined ? legEl.hidden !== false || !legEl.classList.contains('on') : abre;
    legEl.classList.toggle('on', on);
    legEl.hidden = !on;
    const b = botaoVis && botaoVis.querySelector('.gis-leg-b');
    if (b) b.setAttribute('aria-expanded', String(on));
    if (on) legEl.querySelector('.gis-x').focus({ preventScroll: true }); else if (b && legEl.contains(document.activeElement)) b.focus();
  }

  // ---------- estilo ----------
  const css = document.createElement('style');
  css.textContent = `
.gis-vis{position:absolute;right:12px;bottom:34px;z-index:9;display:flex;padding:3px;gap:2px;border-radius:10px;background:rgb(12 14 15/.82);
  border:1px solid rgb(255 255 255/.14);backdrop-filter:blur(6px);box-shadow:0 2px 10px rgb(0 0 0/.35)}
.gis-vis>button{border:0;background:none;color:#cfd6db;font:600 12px/1 var(--f-body,system-ui);letter-spacing:.03em;padding:8px 12px;border-radius:7px;cursor:pointer}
.gis-vis>button[aria-pressed=true]{background:var(--accent,#f08a5d);color:var(--on-accent,#14181b)}
.gis-vis>button:focus-visible{outline:2px solid #fff;outline-offset:1px}
.gis-mk i{position:absolute;inset:0;border-radius:50%;border:3px solid var(--c);box-shadow:0 0 0 2px #000,0 0 14px var(--c);animation:gisPulso 1.6s ease-out infinite}
.gis-mk::after{content:'';position:absolute;left:12px;top:12px;width:10px;height:10px;border-radius:50%;background:var(--c,#fff);box-shadow:0 0 0 2px #000}
@keyframes gisPulso{0%{transform:scale(.6);opacity:1}100%{transform:scale(1.35);opacity:.15}}
@media (prefers-reduced-motion:reduce){.gis-mk i{animation:none}}
.gis-dica{font:12px var(--f-body,system-ui)}
.gis-dica .gis-dica-m{color:#5a636a;font-size:11.5px}
.gis-simb{position:absolute;left:0;top:0}
.gis-vis .gis-leg-b{min-width:30px;padding:8px 9px;margin-left:2px;border-left:1px solid rgb(255 255 255/.14);border-radius:0 7px 7px 0;font-weight:700}
.gis-vis .gis-leg-b[aria-expanded=true]{background:rgb(255 255 255/.14);color:#fff}
.gis-leg{position:absolute;right:0;bottom:calc(100% + 8px);z-index:11;width:min(330px,calc(100vw - 24px));max-height:min(62vh,560px);overflow:auto;padding:10px 12px 8px;
  background:var(--paper,#111314);color:var(--fg,#e7eaeb);border:1px solid var(--line,#2a2f33);border-radius:12px;box-shadow:0 10px 30px rgb(0 0 0/.45);
  font:13px/1.35 var(--f-body,system-ui);overscroll-behavior:contain}
.gis-leg[hidden]{display:none}
.gis-leg header{display:flex;align-items:center;justify-content:space-between;margin-bottom:4px}
.gis-leg ul{list-style:none;margin:4px 0;padding:0;display:grid;gap:3px}
.gis-leg li{display:flex;gap:8px;align-items:center}
.gis-leg li span{display:flex;flex-direction:column;min-width:0}
.gis-leg li small{color:var(--muted,#9aa4ab);font-size:11px;text-transform:none;letter-spacing:0}
.gis-leg .gis-leg-i{flex:none;width:26px;object-fit:none;object-position:center}
.gis-leg-selo{display:inline-block;font:700 9px/12px system-ui;padding:0 4px;border-radius:5px;background:#14181b;color:#fff;border:1px solid rgb(255 255 255/.85)}
.gis-leg .gis-nota{margin:6px 0}
.gis-ic-sb{background:none!important;box-shadow:none!important;width:auto!important;height:auto!important;margin-top:0!important;display:flex}
.gis-sb{display:block;flex:none;image-rendering:auto}
.gis-abas{display:flex;flex-wrap:wrap;gap:4px;align-items:center;padding:4px 14px 8px;border-bottom:1px solid var(--line,#2a2f33)}
.gis-abas-t{width:100%;font:600 11px var(--f-body,system-ui);color:var(--muted,#9aa4ab);text-transform:uppercase;letter-spacing:.05em}
.gis-abas button{display:inline-flex;gap:5px;align-items:center;max-width:100%;padding:4px 7px;border:1px solid var(--line,#2a2f33);border-radius:7px;background:none;
  color:var(--fg,#e7eaeb);font:500 12px/1.2 var(--f-body,system-ui);cursor:pointer}
.gis-abas button b{font:600 11.5px var(--f-mono,monospace);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gis-abas button[aria-pressed=true]{border-color:var(--accent,#f08a5d);background:var(--sel,#2a1f1a)}
.gis-abas button:focus-visible{outline:2px solid var(--foco-mapa,#fde047);outline-offset:1px}
.gis-hist details{padding:0 14px}
.gis-hf{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 6px}
.gis-hf label{margin-left:auto;display:inline-flex;gap:5px;align-items:center;font-size:12.5px;cursor:pointer}
.gis-hc{font:600 11.5px var(--f-body,system-ui);padding:3px 7px;border-radius:6px;background:rgb(255 255 255/.07);color:#cfd6db}
.gis-hc.ab{background:rgb(255 159 28/.18);color:#ffb54d}
.gis-hl{list-style:none;margin:0;padding:0}
.gis-hl li{display:flex;flex-wrap:wrap;gap:4px 6px;align-items:center;padding:5px 0;border-top:1px solid var(--line,#2a2f33);font-size:12.5px}
.gis-hl li.ab{box-shadow:inset 3px 0 0 #ff9f1c;padding-left:7px}
.gis-hl time{font:12px var(--f-mono,monospace);color:var(--muted,#9aa4ab);min-width:76px}
.gis-hl .gis-hk{font:700 10px/1 var(--f-body,system-ui);padding:3px 5px;border-radius:4px;background:#2a3a4a;color:#9fd0ff}
.gis-hl .gis-hk[data-k=SS]{background:#3a2f22;color:#ffc27a}
.gis-hl a,.gis-hl li>span:not(.gis-sit):not(.gis-aprox){font:600 12px var(--f-mono,monospace);color:var(--fg,#e7eaeb)}
.gis-hl a{color:var(--accent,#f08a5d);text-decoration:none}
.gis-hl a:hover{text-decoration:underline}
.gis-cartao .gis-hl small{width:100%;color:var(--muted,#9aa4ab);font:400 11.5px/1.35 var(--f-body,system-ui);text-transform:none;letter-spacing:0;padding-left:82px}
.gis-cartao .gis-hl small.gis-hd{font-style:italic}
.gis-aprox{font:600 10px var(--f-body,system-ui);color:#a9b3ba;border:1px dashed #5a636a;border-radius:4px;padding:1px 4px}
.gis-hmais{margin:6px 0 4px}
.gis-sec{margin:10px 14px 0;font:600 11px var(--f-body,system-ui);text-transform:uppercase;letter-spacing:.05em;color:var(--muted,#9aa4ab)}
#mapa-to:not(.sat-to) .gis-vis,#mapa-to:not(.sat-to) .gis-cartao{display:none}
.gis-cartao{position:absolute;right:12px;top:64px;z-index:10;width:min(380px,calc(100% - 24px));max-height:calc(100% - 150px);display:flex;flex-direction:column;
  background:var(--paper,#111314);color:var(--fg,#e7eaeb);border:1px solid var(--line,#2a2f33);border-radius:14px;box-shadow:0 10px 30px rgb(0 0 0/.45);overflow:hidden;
  font:14px/1.45 var(--f-body,system-ui)}
.gis-cartao header{display:flex;gap:10px;align-items:flex-start;padding:14px 14px 8px}
.gis-cartao header div{flex:1;min-width:0}
.gis-cartao small{color:var(--muted,#9aa4ab);font-weight:600;text-transform:uppercase;letter-spacing:.05em;font-size:11px}
.gis-cartao h3{margin:2px 0 0;font:600 18px/1.25 var(--f-mono,monospace);word-break:break-all}
.gis-cartao header p{margin:3px 0 0;color:var(--muted,#9aa4ab);font-size:13px}
.gis-ic{flex:none;width:14px;height:14px;margin-top:4px;border-radius:50%;background:var(--c);box-shadow:0 0 0 2px #000}
.gis-x{flex:none;border:0;background:none;color:var(--muted,#9aa4ab);font-size:24px;line-height:1;padding:0 4px;cursor:pointer}
.gis-x:hover{color:var(--fg,#fff)}
.gis-meta{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:0 14px 10px;border-bottom:1px solid var(--line,#2a2f33)}
.gis-chip{font:600 12px var(--f-mono,monospace);padding:3px 8px;border-radius:6px;background:var(--sel,#2a1f1a);color:var(--accent,#f08a5d)}
.gis-ll{font:12px var(--f-mono,monospace);color:var(--muted,#9aa4ab)}
.gis-bt{font:600 12px var(--f-body,system-ui);padding:4px 8px;border-radius:6px;border:1px solid var(--line,#2a2f33);background:none;color:var(--fg,#e7eaeb);text-decoration:none;cursor:pointer}
.gis-bt:hover{border-color:var(--accent,#f08a5d)}
.gis-corpo{overflow:auto;padding:6px 0 10px;overscroll-behavior:contain}
.gis-corpo details{padding:0 14px}
.gis-corpo summary{cursor:pointer;padding:8px 0;font-weight:600;font-size:13px}
.gis-corpo summary i{font-style:normal;color:var(--muted,#9aa4ab);font-weight:400}
.gis-corpo table{width:100%;border-collapse:collapse;font-size:12.5px}
.gis-corpo th{text-align:left;font-weight:500;color:var(--muted,#9aa4ab);padding:4px 8px 4px 0;vertical-align:top;width:42%;word-break:break-word}
.gis-corpo td{padding:4px 0;font-family:var(--f-mono,monospace);word-break:break-word}
.gis-corpo tr+tr{border-top:1px solid var(--line,#2a2f33)}
.gis-carrega,.gis-extra{margin:6px 14px;color:var(--muted,#9aa4ab);font-size:13px}
.gis-extra a{color:var(--accent,#f08a5d);font-weight:600}
.gis-extra span{font-size:12px}
.gis-sit{display:inline-block;font:700 10.5px/1 var(--f-body,system-ui);letter-spacing:.04em;text-transform:uppercase;padding:4px 7px;border-radius:6px;
  background:rgb(255 255 255/.08);color:#cfd6db;white-space:nowrap}
.gis-sit[data-s=pend]{background:rgb(255 159 28/.18);color:#ffb54d}
.gis-sit[data-s=ok]{background:rgb(91 227 125/.16);color:#7be898}
.gis-sit[data-s=canc]{background:rgb(160 170 178/.16);color:#a9b3ba}
.gis-sit[data-s=rep]{background:rgb(77 171 255/.16);color:#7fc1ff}
.gis-sslista th a{color:var(--accent,#f08a5d);font-weight:600;text-decoration:none;font-family:var(--f-mono,monospace)}
.gis-sslista th a:hover{text-decoration:underline}
.gis-sslista td .gis-sit{margin-right:4px}
.gis-sslista .gis-como{display:block;font:500 10.5px/1.3 var(--f-body,system-ui);color:var(--muted,#9aa4ab);margin-top:2px}
.gis-nota{margin:0 0 6px;color:var(--muted,#9aa4ab);font-size:12px}
@media (max-width:640px){.gis-cartao{top:auto;bottom:56px;max-height:${CARTAO_MAX_CEL * 100}%}.gis-vis{top:auto;bottom:10px;left:12px;right:auto}.gis-leg{left:0;right:auto;max-height:55vh}.gis-cartao .gis-hl small{padding-left:0}}
#mapa-to:not(.sat-to) .gis-leg{display:none}
#ativo-res .so-gis .so-i{stroke:var(--c,currentColor)}
#ativo-res .so-gis .so-tag{display:inline-block;margin-left:6px;font:600 10px var(--f-body,system-ui);letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
`;
  document.head.append(css);

  // pedeSS(txt) / soSS(txt, itens): para a barra de busca (busca-ativo.js) não oferecer "OS …" nem mandar o Enter para a
  // busca de OS quando o texto é de uma SS
  // simbolo(tipo, px): data URL do símbolo oficial do tipo (para outras listas); legenda(true/false)
  window.ARGOS_GIS = { pronto, disponivel: () => ok !== false, pronto_ok: () => ok === true, sugere, vai, vaiAl, vaiSS, fechaCartao, cor, info: () => info,
    pedeSS, soSS, simbolo: (tipo, px) => imgSimb(skDe(tipo), px || 14), legenda: on => (map ? legenda(on) : null) };
  // (testes: o que está desenhado)
  window.ARGOS_GIS_DBG = () => camada.d ? { z: camada.d.z, modo: camada.d.modo, soEquip: camada.d.soEquip, n: camada.pos.length, ms: +(camada.ms || 0).toFixed(1), vis: camada.cv.style.display !== 'none' } : null;
  // o satélite foi criado (abre sozinho no início): liga o botão de visualização e a plotagem
  // (o satélite pode abrir bem depois: com ?sat=0 e Ctrl+S, ou internet lenta) — confere de vez em quando, sem prazo
  const liga = setInterval(() => { if (S() && S().map()) { prepara(); if (map) clearInterval(liga); } }, 700);
})();
