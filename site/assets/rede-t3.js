// T3 no satélite (pedido do usuário: o T3 direto no satélite, junto com o T1/T2, com a renderização "o mais top possível").
// Os vãos TIPO_TRECHO 3 da base GIS (~76 mil km), preparados por gis/gera_t3.py em site/dados/t3/ (indice.json e uma
// célula por arquivo, em três níveis de detalhe), desenhados numa camada própria do Leaflet (L.GridLayer) com quadros de
// canvas de 512 px:
// - Só o visível: cada quadro pede só as células que ele toca, do nível do zoom dele (a: até o zoom 10, b: 11 a 13, c: 14 em
//   diante). As células baixadas ficam guardadas (até ~96 MB, a menos usada sai primeiro); o Leaflet guarda os quadros e
//   reaproveita no arrasto (keepBuffer).
// - Um worker (o "motor": baixa, lê e desenha num OffscreenCanvas; a imagem volta como ImageBitmap e entra no quadro, um
//   canvas "bitmaprenderer", de uma vez): a página não para no arrasto nem no voo. Sem OffscreenCanvas, o mesmo código
//   desenha aqui mesmo.
// - Nítido: o quadro tem os pixels da tela (devicePixelRatio e a escala do zoom fracionado do mapa, zoomSnap 0) e a linha a
//   espessura certa em pixel da tela. Depois de um zoom que muda a escala (ou a espessura), os quadros que ficaram são
//   refeitos no lugar (a imagem de antes fica até a nova chegar: sem piscar). Na animação do zoom (roda, pinça) e no voo
//   do satélite (os _move com flyTo), nada é refeito: os quadros só esticam junto, como as imagens do satélite; no fim,
//   uma vez.
// - Onde fica: no pane st-t3 (z-index 380), acima da máscara do estado (250) e abaixo das linhas T1/T2 (st-linhas, 400). A
//   opacidade segue a do pane das linhas (o satélite abrindo e fechando) e a do zoom (de longe, apagando: Z_MIN).
// - Com o T3 em PNG de rede-raster.js ligado, o vetorial desenha em todo zoom do mapa acima do último em que o raster está
//   de fato na tela (zCobre, mais abaixo; de 13 a 14 não havia T3 nenhum), e cobre tudo quando o raster falta ou falha.
//   Célula que não baixou não apaga o quadro: fica o desenho de antes e o pedido volta sozinho.
// - Cor #facc15 (a do botão T3), espessura de peso() de mapa-sat-to.js (0,7 da do T2, nos mesmos degraus do zoom). Com
//   qualquer camada ligada (Faixa, Inspeção, NAE, ou só as de pontos, quando o T1/T2 também fica neutro), o T3 fica neutro e apagado (#94a3b8 a 0,55, mais fino; um cinza
//   mais escuro que o #cbd5e1 do "vão sem OS" delas, que tem contorno): o amarelo é também "vence em até 12 meses" e o ano
//   2025 delas, e o T3 não tem dado dessas camadas.
// - Sem duplicação (pedido do usuário: o "erro antigo de duplicação de faixa e manutenção"). A regra:
//   1. nenhum vão é desenhado duas vezes pelo T3: gera_t3.py tira os vãos repetidos (as mesmas pontas) e os iguais a um
//      T1/T2, e corta as cadeias exatamente na divisa das células (cada pedaço numa célula só); cada quadro desenha cada
//      pedaço uma vez, todos num caminho só por cor (um stroke: onde dois pedaços se tocam, a cor não dobra);
//   2. o T3 não desenha por baixo de uma linha que o satélite já desenha: cada vão traz a marca dos conjuntos de linhas
//      que o cobrem, por classe (as duas pontas e o meio a até 12 m: a rede, estado.txt = bits 1 T1 e 2 T2; a Faixa,
//      faixa.txt = 4 e 8; a NAE, nae.txt = 16 e 32) e fica de fora quando aquele conjunto está na tela com aquela classe
//      ligada (Faixa ligada: o da Faixa, e com a Inspeção junto também o da rede, que é a geometria dos pedaços
//      inspecionados que ela põe por cima; senão a Inspeção: a rede; senão a NAE: o da NAE; senão a rede, também no
//      'neutro' das camadas só de pontos: a mesma ordem do dono() de mapa-sat-to.js; T1 ou T2 desligado no botão: as
//      linhas dele somem e o T3 de baixo volta). Medido no Edge (fotos só do pane do T3 e só do das linhas, z15 em
//      Palmas): 1,2% dos pixels do T3 caem sobre uma linha T1/T2 (os cruzamentos e as derivações, onde o ramal encosta
//      no tronco) contra 2,4% sem a regra;
//   3. Manutenção, Insp→manut e Queimadas são pontos (losangos e focos) num canvas por cima das linhas; o T3 não entra
//      nas listas nem nas legendas deles (não há item do T3 para repetir).
// - Fora do nível aberto (Fronteira ligada: escopo de mapa-sat-to.js), como as linhas T1/T2: mais apagado (0,6; no
//   município 0,5).
// - Liga sozinho quando o satélite existe (ARGOS_SATMAP.map(), conferido de tempos em tempos, sem prazo); ligado por
//   padrão; o botão T3 do satélite (evento 'argos-cls' {c: 'T3', on}) liga e desliga; 'argos-sat-cams' {cams} troca a
//   cor e o conjunto; 'argos-sat-estado' confere o nível; os botões T1 e T2 (sem evento) pelo clique neles.
//   window.ARGOS_T3 = {liga(bool), ligado(), medidas(), zera(), teste({bit})}.
// - Celular (toque ou tela pequena): quadros de 256 px, dpr até 2 e 1 quadro de folga (memória de canvas: ver MOVEL).
(function () {
  'use strict';
  const eu = document.currentScript;
  if (!eu || window.ARGOS_T3) return;
  const RAIZ = new URL('../', eu.src).href;
  const COR = '#facc15', NEUTRO = '#94a3b8';
  // Memória de canvas (celular): cada quadro guarda W x W x 4 bytes (W = TAM x escala do zoom fracionado x dpr). Num celular
  // com dpr 3, quadros de 512 px chegavam a 2080 x 2080 (17 MB cada) e, com keepBuffer 3, a 165 MB só do T3 depois de
  // alguns arrastos (o iPhone tem uns 384 MB para todos os canvas da aba: quadros em branco ou a aba recarregando). Então,
  // em tela de toque ou pequena: quadros de 256 px, dpr no máximo 2 (a linha continua com a espessura certa em px CSS; só
  // a borda fica um pouco menos nítida num dpr 3), W no máximo 1024 e 1 quadro de folga em volta da tela (keepBuffer 1).
  // Quadro que sai da tela (tileunload) devolve a memória na hora (o bitmap solto e o canvas zerado), e o worker guarda
  // no máximo 2 telas de desenho.
  const MOVEL = (() => {
    // (toque como ponteiro principal; ou, sem mouse, tela pequena. Só a tela pequena não basta: o Edge headless e um
    // notebook com escala alta dizem 800 x 600 e têm mouse)
    try {
      const mm = q => !!(window.matchMedia && matchMedia(q).matches);
      return mm('(pointer: coarse)') || (!mm('(pointer: fine)') && Math.min(screen.width || 9999, screen.height || 9999) < 700);
    } catch (e) { return false; }
  })();
  const TAM = MOVEL ? 256 : 512;                           // quadro (px CSS no zoom inteiro dele)
  const DPR_MAX = MOVEL ? 2 : 3, W_MAX = MOVEL ? 1024 : 4096, FOLGA = MOVEL ? 1 : 3;
  // de onde aparece: zoom 9 (um polo inteiro na tela; ~250 m por px). Mais longe, os ~76 mil km viram um tapete amarelo
  // que esconde o T1/T2 e o próprio estado; daí até o 11 vai acendendo (de 0,45 a 0,95), como um detalhe que chega.
  const Z_MIN = 9, Z_CHEIO = 11;
  // com o T3 em quadros PNG de rede-raster.js ligado (ARGOS_RASTER), o vetorial cobre exatamente onde o raster NÃO está:
  // os dois nunca desenham o T3 no mesmo zoom (sem a mesma linha duas vezes) e nunca falta T3 entre eles.
  // Atenção ao Leaflet 1.9.4 (zoomSnap 0, zoom do mapa fracionado): o _setView cria os quadros pelo zoom ARREDONDADO, mas o
  // _pruneTiles tira TODOS quando o zoom do mapa (fracionado) passa do maxZoom ou fica abaixo do minZoom. Então o raster
  // com maxZoom 13 só fica na tela até o zoom 13,0 do mapa (de 13,0 a 13,5 os quadros nascem e somem), e o vetorial com
  // minZoom 14 só a partir do 14,0: de 13 a 14 não havia T3 nenhum ("o T3 some ao aproximar": T1/T2 e pontos na tela, o
  // amarelo não). Agora: zCobre = o maior zoom DO MAPA em que o raster do T3 está de fato na tela (zVis.t3 se rede-raster.js
  // o publicar; senão zMax.t3, o maxZoom dele); o vetorial desenha em todo zoom acima de zCobre, e a camada dele existe do
  // zoom de quadro floor(zCobre) (os quadros de zCobre-0,5 a zCobre nascem "dormindo": sem pedido, sem desenho).
  // Sem o raster de fato na tela (desligado, índice ausente ou relido, camada fora do mapa na troca de versão, quadros com
  // erro na pasta sendo regerada: conferido a cada 1 s), zCobre = 0 e o vetorial cobre tudo do Z_MIN.
  const zVisRaster = () => {
    try {
      const R = window.ARGOS_RASTER;
      if (!R || typeof R.ligado !== 'function' || !R.ligado('t3') || !R.zMax || typeof R.medidas !== 'function') return 0;
      const md = R.medidas() || {};
      if (!md.v) return 0;                                  // (sem o índice dos quadros)
      const cs = md.camadas, ok = c => !!(cs[c] && cs[c].naTela && cs[c].visivel);
      if (cs && !ok('mt') && !ok('t3')) return 0;           // (a camada do T3 fora do mapa: versão nova, existe.json baixando)
      const z = R.zVis && isFinite(R.zVis.t3) ? +R.zVis.t3 : +R.zMax.t3;
      return z >= Z_MIN - 1 ? z : 0;
    } catch (e) { return 0; }
  };
  // o raster deveria estar na tela (zoom ≤ zv) e não está: nenhum quadro no pane dele, ou quadro com erro (a pasta sendo
  // trocada, o servidor recusando). null: não dá para saber agora (zoom acima, animação, voo)
  function rasterQuebrado(zv) {
    if (!map || map._animatingZoom || quieto || !(map.getZoom() <= zv)) return null;
    let n = 0, ruins = 0, algum = false;
    for (const nome of ['rr-mt', 'rr-t3']) {
      const p = map.getPane(nome);
      if (!p || p.style.display === 'none') continue;
      algum = true;
      for (const t of p.querySelectorAll('.leaflet-tile')) { n++; if (t.tagName === 'IMG' && t.complete && !t.naturalWidth && t.getAttribute('src')) ruins++; }
    }
    return algum ? n === 0 || ruins > 0 : null;
  }
  let zCobre = 0, rasterFalha = false, rMal = 0, rBem = 0;   // (falha: 2 conferências seguidas ruins liga, 2 boas desliga)
  function saudeRaster() {
    const zv = zVisRaster();
    if (!zv) { rMal = rBem = 0; rasterFalha = false; return; }
    const q = rasterQuebrado(zv);
    if (q === null) { if (map && map.getZoom() > zv) { rMal = rBem = 0; rasterFalha = false; } return; }
    if (q) { rBem = 0; if (++rMal >= 2) rasterFalha = true; } else { rMal = 0; if (++rBem >= 2) rasterFalha = false; }
  }
  const zCobreAgora = () => (rasterFalha ? 0 : zVisRaster());
  const minZoomDe = zc => (zc ? Math.max(Z_MIN, Math.floor(zc)) : Z_MIN);
  const rampa = z => (zCobre && z <= zCobre ? 0          // (a mesma comparação do _pruneTiles: o raster sai em z > zCobre)
    : z < Z_MIN - 0.5 ? 0 : z < Z_MIN ? 0.45 * (z - (Z_MIN - 0.5)) / 0.5 : z >= Z_CHEIO ? 0.95 : 0.45 + 0.5 * (z - Z_MIN) / (Z_CHEIO - Z_MIN));
  const ativo = z => ligado && rampa(z) > 0;                // o vetorial desenha neste zoom do mapa?
  // peso() de mapa-sat-to.js (T1 1,7; T2 1,15; os degraus do zoom); o T3 0,7 do T2
  const peso = z => 0.8 * (z < 8 ? 1 : z < 10 ? 1.4 : z < 12 ? 1.8 : 2.3);
  const BIT = { rede: { T1: 1, T2: 2 }, faixa: { T1: 4, T2: 8 }, nae: { T1: 16, T2: 32 } };   // (as marcas de gera_t3.py)

  // ---------- o motor (worker; o mesmo código roda aqui sem OffscreenCanvas) ----------
  // Mensagens: {t: 'ind', base, ind} · {t: 'fora', cods | null} · {t: 'q', id, z, x, y, W, w, bit, cor, a, af} (desenha o
  // quadro; volta {t: 'q', id, img, ms, n}) · {t: 'x', id} (desiste) · {t: 'mem'} (volta {t: 'mem', ...})
  function motor(porta, comBitmap) {
    'use strict';
    let base = '', ind = null, foraAl = null, iAl = null;
    const cache = new Map(), baixando = new Map(), desiste = new Set();
    let bytes = 0, LIM = 96 * 1048576, nBaixadas = 0, bytesBaixados = 0;
    const telas = new Map();
    const tela = W => {
      let c = telas.get(W);
      if (!c) {
        if (telas.size >= 2) telas.delete(telas.keys().next().value);   // (no máximo 2: a memória do worker não cresce com o zoom)
        c = typeof OffscreenCanvas === 'function' ? new OffscreenCanvas(W, W) : Object.assign(document.createElement('canvas'), { width: W, height: W });
        telas.set(W, c);
      }
      return c;
    };
    const X = lo => (lo + 180) / 360;
    const Y = la => { const s = Math.sin(la * Math.PI / 180); return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI); };
    const LAT = y => Math.atan(Math.sinh(Math.PI * (1 - 2 * y))) * 180 / Math.PI;
    // uma célula: as polilinhas em coordenadas do mundo (0..1, Mercator), as caixas, o alimentador e a marca de cada uma
    function le(txt, N, i, j) {
      const esc = N.esc, xs = [], ys = [], ini = [0], al = [], mk = [], bb = [];
      let la = Math.round(j * N.cel * esc), lo = Math.round(i * N.cel * esc), p = 0;
      const n = txt.length;
      while (p < n) {
        let t = txt.indexOf('\t', p);
        const a = +txt.slice(p, t);
        const t2 = txt.indexOf('\t', t + 1);
        const m = +txt.slice(t + 1, t2);
        p = t2 + 1;
        let x0 = 9, y0 = 9, x1 = -9, y1 = -9;
        for (;;) {
          const c = txt.charCodeAt(p);
          if (c === 10 || c === 32 || p >= n) {          // fim da polilinha
            if (xs.length > ini[ini.length - 1]) {
              if (xs.length - ini[ini.length - 1] > 1) { ini.push(xs.length); al.push(a); mk.push(m); bb.push(x0, y0, x1, y1); }
              else { xs.pop(); ys.pop(); }
            }
            x0 = 9; y0 = 9; x1 = -9; y1 = -9;
            p++;
            if (c !== 32) break;
            continue;
          }
          let v = 0, sh = 0, b;
          do { b = txt.charCodeAt(p++) - 63; v |= (b & 31) << sh; sh += 5; } while (b >= 32);
          la += v & 1 ? ~(v >> 1) : v >> 1;
          v = 0; sh = 0;
          do { b = txt.charCodeAt(p++) - 63; v |= (b & 31) << sh; sh += 5; } while (b >= 32);
          lo += v & 1 ? ~(v >> 1) : v >> 1;
          const xx = X(lo / esc), yy = Y(la / esc);
          xs.push(xx); ys.push(yy);
          if (xx < x0) x0 = xx; if (xx > x1) x1 = xx; if (yy < y0) y0 = yy; if (yy > y1) y1 = yy;
        }
      }
      const d = { xs: Float64Array.from(xs), ys: Float64Array.from(ys), ini: Uint32Array.from(ini), al: Uint16Array.from(al), mk: Uint8Array.from(mk), bb: Float64Array.from(bb), uso: 0 };
      d.bytes = d.xs.byteLength * 2 + d.ini.byteLength + d.al.byteLength + d.mk.byteLength + d.bb.byteLength + 200;
      return d;
    }
    function celula(N, nome, uso) {
      const k = N.id + '/' + nome, c = cache.get(k);
      if (c) { c.uso = uso; return c; }
      if (baixando.has(k)) return baixando.get(k);
      const info = N.cels[nome], ij = nome.split('_').map(Number);
      // (o servidor local recusa conexão quando a fila enche: mais 3 tentativas, 0,3 s, 1 s e 2,5 s depois)
      const baixa = n => fetch(base + 'dados/t3/' + N.id + '/' + nome + '.txt?v=' + info[0]).then(r => {
        if (!r.ok) throw new Error(k + ' ' + r.status);
        return r.text();
      }).catch(e => (n < 3 ? new Promise(ok => setTimeout(ok, [300, 1000, 2500][n])).then(() => baixa(n + 1)) : Promise.reject(e)));
      const pr = baixa(0).then(t => {
        nBaixadas++; bytesBaixados += t.length;
        const d = le(t, N, ij[0], ij[1]);
        d.uso = uso;
        cache.set(k, d); bytes += d.bytes; baixando.delete(k);
        if (bytes > LIM) {                                // a menos usada sai primeiro (as deste quadro, não)
          const vs = [...cache.entries()].sort((a, b) => a[1].uso - b[1].uso);
          for (const [kk, dd] of vs) { if (bytes <= LIM * 0.8 || dd.uso >= uso) break; cache.delete(kk); bytes -= dd.bytes; }
        }
        return d;
      }, e => { baixando.delete(k); throw e; });
      baixando.set(k, pr);
      return pr;
    }
    let vez = 0;
    // as células que o quadro (z, x, y) toca, com a margem mg (em coordenadas do mundo)
    function nomesDe(N, X0, Y0, sp, mg) {
      const lo0 = (X0 - mg) * 360 - 180, lo1 = (X0 + sp + mg) * 360 - 180, la1 = LAT(Y0 - mg), la0 = LAT(Y0 + sp + mg);
      const nomes = [];
      for (let i = Math.floor(lo0 / N.cel); i <= Math.floor(lo1 / N.cel); i++)
        for (let j = Math.floor(la0 / N.cel); j <= Math.floor(la1 / N.cel); j++) if (N.cels[i + '_' + j]) nomes.push(i + '_' + j);
      return nomes;
    }
    // só baixa (o quadro está dormindo: o raster cobre o zoom agora, mas o vetorial entra logo acima): a passagem fica sem espera
    function pre(m) {
      const N = ind && ind.niveis.find(n => m.z >= n.z[0] && m.z <= n.z[1]);
      if (!N) return;
      const sp = ((m.T || 512) / 256) / Math.pow(2, m.z), uso = ++vez;
      // (célula já guardada: celula() devolve ela mesma, não uma promessa)
      for (const n of nomesDe(N, m.x * sp, m.y * sp, sp, sp / 64)) Promise.resolve(celula(N, n, uso)).catch(() => {});
    }
    async function quadro(m) {
      const t0 = performance.now(), N = ind.niveis.find(n => m.z >= n.z[0] && m.z <= n.z[1]);
      if (!N) return { t: 'q', id: m.id, img: null, ms: 0, n: 0 };
      const sp = ((m.T || 512) / 256) / Math.pow(2, m.z), X0 = m.x * sp, Y0 = m.y * sp, K = m.W / sp, mg = (m.w / 2 + 2) / K;
      const nomes = nomesDe(N, X0, Y0, sp, mg);
      if (!nomes.length) return { t: 'q', id: m.id, img: null, ms: performance.now() - t0, n: 0 };
      const uso = ++vez;
      const ds = await Promise.all(nomes.map(n => celula(N, n, uso)));
      if (desiste.has(m.id)) { desiste.delete(m.id); return null; }
      const t1 = performance.now();
      const cv = tela(m.W), x = cv.getContext('2d');
      x.setTransform(1, 0, 0, 1, 0, 0);
      x.clearRect(0, 0, m.W, m.W);
      x.lineCap = 'round'; x.lineJoin = 'round'; x.lineWidth = m.w; x.strokeStyle = m.cor;
      const bx0 = X0 - mg, by0 = Y0 - mg, bx1 = X0 + sp + mg, by1 = Y0 + sp + mg;
      let n = 0;
      // um caminho só por passada (dentro do nível; fora dele, mais apagado): um stroke, a cor não dobra onde os pedaços se tocam
      for (const fora of foraAl ? [0, 1] : [0]) {
        x.globalAlpha = fora ? m.a * m.af : m.a;
        x.beginPath();
        let tem = false;
        for (const d of ds) {
          const { xs, ys, ini, bb, mk, al } = d, np = ini.length - 1;
          for (let i = 0; i < np; i++) {
            if (mk[i] & m.bit) continue;
            if (foraAl && (foraAl[al[i]] ? 1 : 0) !== fora) continue;
            const q = i * 4;
            if (bb[q] > bx1 || bb[q + 2] < bx0 || bb[q + 1] > by1 || bb[q + 3] < by0) continue;
            const a = ini[i], b = ini[i + 1];
            let lx = (xs[a] - X0) * K, ly = (ys[a] - Y0) * K;
            x.moveTo(lx, ly);
            for (let j = a + 1; j < b; j++) {
              const px = (xs[j] - X0) * K, py = (ys[j] - Y0) * K;
              if (j < b - 1 && Math.abs(px - lx) + Math.abs(py - ly) < 0.6) continue;   // (menos de um pixel: o mesmo ponto)
              x.lineTo(px, py); lx = px; ly = py; n++;
            }
            tem = true;
          }
        }
        if (tem) x.stroke();
      }
      const t2 = performance.now();
      if (!n) return { t: 'q', id: m.id, img: null, ms: t2 - t0, md: t2 - t1, n: 0 };
      let img;
      if (comBitmap) img = cv.transferToImageBitmap();
      else { img = Object.assign(document.createElement('canvas'), { width: m.W, height: m.W }); img.getContext('2d').drawImage(cv, 0, 0); }
      return { t: 'q', id: m.id, img, ms: performance.now() - t0, md: t2 - t1, n };
    }
    porta.onmessage = async e => {
      const m = e.data;
      if (m.t === 'ind') { base = m.base; ind = m.ind; iAl = new Map(ind.als.map((a, i) => [a, i])); return; }
      if (m.t === 'fora') {
        if (!m.cods || !ind) { foraAl = null; return; }
        foraAl = new Uint8Array(ind.als.length).fill(1);
        for (const c of m.cods) { const i = iAl.get(c); if (i !== undefined) foraAl[i] = 0; }
        return;
      }
      if (m.t === 'x') { if (desiste.size > 5000) desiste.clear(); desiste.add(m.id); return; }
      if (m.t === 'pre') { pre(m); return; }
      if (m.t === 'mem') { porta.postMessage({ t: 'mem', celulas: cache.size, bytes, baixadas: nBaixadas, bytesBaixados }); return; }
      if (m.t === 'q') {
        if (desiste.has(m.id)) { desiste.delete(m.id); return; }
        let r;
        try { r = await quadro(m); } catch (er) { r = { t: 'q', id: m.id, img: null, erro: String(er && er.message || er) }; }
        if (!r) return;
        if (r.img && comBitmap) porta.postMessage(r, [r.img]); else porta.postMessage(r);
      }
    };
  }

  // ---------- a página ----------
  const temOC = (() => {
    try { const o = new OffscreenCanvas(1, 1); return !!(o.getContext('2d') && o.transferToImageBitmap && document.createElement('canvas').getContext('bitmaprenderer')) && typeof Worker === 'function' && !window.__t3SemWorker; } catch (e) { return false; }
  })();
  let porta = null, modo = '';
  const espera = new Map();                                // id → quadro (canvas)
  const med = { n: 0, ms: 0, md: 0, max: 0, vazios: 0, erros: 0, refeitos: 0 };
  function criaMotor() {
    if (porta) return;
    if (temOC) {
      try {
        const u = URL.createObjectURL(new Blob([`'use strict';(${motor})(self, true);`], { type: 'text/javascript' }));
        porta = new Worker(u);
        URL.revokeObjectURL(u);
        porta.onerror = e => { e.preventDefault(); porta = null; modo = ''; criaLocal(); if (indice) envia({ t: 'ind', base: RAIZ, ind: indice }); refazTudo(true); };
        modo = 'worker';
      } catch (e) { porta = null; }
    }
    if (!porta) criaLocal();
    porta.onmessage = recebe;
  }
  function criaLocal() {                                    // sem worker: o motor aqui, pela mesma "porta"
    const lado = { onmessage: null, postMessage: m => Promise.resolve().then(() => recebe({ data: m })) };
    porta = { onmessage: null, postMessage: m => Promise.resolve().then(() => lado.onmessage && lado.onmessage({ data: m })), terminate() {} };
    motor(lado, false);
    porta.onmessage = recebe;
    modo = 'pagina';
  }
  const envia = (m, tr) => { if (porta) porta.postMessage(m, tr || []); };
  let memResp = null;
  function recebe(e) {
    const m = e.data;
    if (m.t === 'mem') { if (memResp) { memResp(m); memResp = null; } return; }
    if (m.t !== 'q') return;
    const cv = espera.get(m.id);
    espera.delete(m.id);
    if (m.erro) med.erros++;
    else { med.n++; med.ms += m.ms || 0; med.md += m.md || 0; med.max = Math.max(med.max, m.ms || 0); if (!m.img) med.vazios++; }
    if (!cv || cv._t3id !== m.id) { if (m.img && m.img.close) m.img.close(); return; }
    if (m.erro) {
      // a célula não veio (o servidor recusou a conexão com a fila cheia, ou reiniciando): o quadro fica com o desenho que
      // já tinha (não apaga o T3 da tela) e é pedido de novo logo depois (sem assinatura: refazTudo pede outra vez)
      cv._t3sig = '';
      tentaDeNovo();
      const f = cv._t3fim;
      cv._t3fim = null;
      if (f) f(null, cv);
      return;
    }
    nErro = 0;
    if (m.img) {
      if (cv.width !== m.img.width) cv.width = m.img.width;
      if (cv.height !== m.img.height) cv.height = m.img.height;
      const br = modo === 'worker' && (cv._t3br || (cv._t3br = cv.getContext('bitmaprenderer')));
      if (br) br.transferFromImageBitmap(m.img);
      else { const x = cv.getContext('2d'); if (x) { x.clearRect(0, 0, cv.width, cv.height); x.drawImage(m.img, 0, 0); } }
      cv.style.visibility = '';
    } else {                                                // vazio: transparente (e escondido)
      const br = modo === 'worker' && (cv._t3br || (cv._t3br = cv.getContext('bitmaprenderer')));
      if (br) br.transferFromImageBitmap(null);
      cv.width = 1; cv.height = 1;                          // (vazio: sem memória)
      cv.style.visibility = 'hidden';
    }
    const fim = cv._t3fim;
    cv._t3fim = null;
    if (fim) fim(null, cv);
  }
  let nErro = 0, erroP = 0;                                 // (de novo em 0,8 s, 1,6 s… até 5 s; sem fim)
  function tentaDeNovo() {
    if (erroP) return;
    nErro = Math.min(nErro + 1, 6);
    erroP = setTimeout(() => { erroP = 0; refazTudo(true); }, Math.min(5000, 800 * nErro));
  }

  // ---------- o estilo do momento (o conjunto na tela, a cor, o escopo) ----------
  let tQuieto = 0, L = null, map = null, camada = null, pane = null, paneL = null, obs = null, indice = null, ligado = true, quieto = false, nId = 0;
  const est = { bit: 3, neutro: false, foraKey: '', af: 0.6 };
  let forcaBit = null;                                     // só para o teste de sobreposição (ARGOS_T3.teste)
  const camsAgora = () => {
    try {
      const S = window.ARGOS_SATMAP;
      if (S && typeof S.cams === 'function') return S.cams() || [];
      const T = window.__satTo;
      return T && typeof T.cams === 'function' ? T.cams() || [] : [];
    } catch (e) { return []; }
  };
  // o conjunto de linhas que o satélite desenha no lugar do T1/T2 (a ordem do dono() de mapa-sat-to.js)
  const clsAgora = () => { try { const S = window.ARGOS_SATMAP; return (S && typeof S.cls === 'function' && S.cls()) || null; } catch (e) { return null; } };
  function poeCams(cs) {
    const c = new Set(cs || camsAgora()), k = clsAgora() || { T1: true, T2: true };
    const B = c.has('faixa') ? BIT.faixa : c.has('insp') ? BIT.rede : c.has('nae') ? BIT.nae : BIT.rede;
    let bit = (k.T1 !== false ? B.T1 : 0) | (k.T2 !== false ? B.T2 : 0);
    // Faixa com Inspeção: por cima da Faixa vêm os pedaços inspecionados (conjB, a geometria da rede): soma os bits da rede
    if (c.has('faixa') && c.has('insp')) bit |= (k.T1 !== false ? BIT.rede.T1 : 0) | (k.T2 !== false ? BIT.rede.T2 : 0);
    // qualquer camada ligada: o T1/T2 sai da cor da rede (Faixa, Inspeção, NAE ou, só com pontos, o 'neutro' do dono()):
    // o T3 também fica neutro, para não competir com o que a camada pinta
    const neutro = c.size > 0;
    if (forcaBit !== null) bit = forcaBit;                  // (teste: ARGOS_T3.teste({bit}))
    if (bit === est.bit && neutro === est.neutro) return false;
    est.bit = bit; est.neutro = neutro;
    return true;
  }
  function poeEscopo() {
    let cods = null, mun = false;
    try {
      const T = window.__satTo;
      if (T && typeof T.escopo === 'function') cods = T.escopo();
      if (T && typeof T.nivel === 'function') mun = !!(T.nivel() || {}).mun;
    } catch (e) { cods = null; }
    const k = cods ? cods.length + ':' + cods.slice().sort().join(',') + (mun ? 'm' : '') : '';
    if (k === est.foraKey) return false;
    est.foraKey = k; est.af = mun ? 0.5 : 0.6;
    envia({ t: 'fora', cods });
    return true;
  }
  const estilo = (z, zMapa) => {
    const w = peso(zMapa) * (est.neutro ? 0.75 : 1);
    return { cor: est.neutro ? NEUTRO : COR, a: est.neutro ? 0.55 : 1, w, bit: est.bit, af: est.af };
  };
  const dpr = () => Math.min(DPR_MAX, Math.max(1, window.devicePixelRatio || 1));
  // a assinatura do quadro: o que muda o desenho dele (escala, espessura, cor, conjunto, escopo)
  function pedido(cv, coords) {
    // a escala em degraus de 2^(1/16) (~4%): o quadro sai com no máximo 2% de diferença do pixel da tela (não se vê) e um
    // zoom pequeno (a roda devagar, o pouso de um voo) não refaz todos os quadros
    const zm = map.getZoom(), s = Math.pow(2, Math.round(Math.log2(map.getZoomScale(zm, coords.z)) * 16) / 16);
    const W = Math.max(64, Math.min(W_MAX, Math.round(TAM * s * dpr()))), e = estilo(coords.z, zm);
    const sig = [W, e.w.toFixed(2), e.cor, e.a, e.bit, est.foraKey.length + est.foraKey.slice(0, 40), e.af].join('|');
    return { W, e, sig };
  }
  const s1 = coords => Math.pow(2, Math.round(Math.log2(map.getZoomScale(map.getZoom(), coords.z)) * 16) / 16);
  function pede(cv, coords, fim) {
    const { W, e, sig } = pedido(cv, coords);
    if (cv._t3id) { envia({ t: 'x', id: cv._t3id }); espera.delete(cv._t3id); }
    const id = ++nId;
    cv._t3id = id; cv._t3sig = sig; cv._t3fim = fim || cv._t3fim || null;   // (o done() do Leaflet espera o 1º desenho)
    espera.set(id, cv);
    envia({ t: 'q', id, z: coords.z, x: coords.x, y: coords.y, T: TAM, W, w: e.w * (W / (TAM * s1(coords))), cor: e.cor, a: e.a, bit: e.bit, af: e.af });
  }

  // ---------- a camada ----------
  function criaCamada() {
    const Camada = L.GridLayer.extend({
      createTile(coords, done) {
        const cv = document.createElement('canvas');
        cv.width = 1; cv.height = 1;
        cv.setAttribute('aria-hidden', 'true');
        // dormindo (o raster cobre este zoom do mapa, ou fora da rampa): sem pedido; acorda no refazTudo do zoom que precisar
        // (as células dele já vêm baixando, sem desenho: perto do zCobre, no fim da passagem do raster para o vetorial)
        if (!indice || !ativo(map.getZoom())) {
          cv._t3sig = 'dorme';
          if (indice && ligado && zCobre && map.getZoom() > zCobre - 0.5) envia({ t: 'pre', z: coords.z, x: coords.x, y: coords.y, T: TAM });
          setTimeout(() => done(null, cv), 0);
          return cv;
        }
        pede(cv, coords, done);
        return cv;
      },
      // no voo do satélite (_move com flyTo) e na animação do zoom: sem quadros novos; no fim, uma vez
      _onMoveEnd() { if (quieto) return; L.GridLayer.prototype._onMoveEnd.call(this); }
    });
    saudeRaster();
    zCobre = zCobreAgora();
    camada = new Camada({ pane: 'st-t3', tileSize: TAM, minZoom: minZoomDe(zCobre), maxZoom: 24, updateWhenZooming: false, updateWhenIdle: false,
      updateInterval: 120, keepBuffer: FOLGA, noWrap: true, className: 'st-t3-quadros', bounds: indice ? L.latLngBounds([indice.caixa[0], indice.caixa[1]], [indice.caixa[2], indice.caixa[3]]).pad(0.02) : undefined });
    camada.on('tileunload', e => {
      const cv = e.tile;
      if (!cv) return;
      if (cv._t3id) { envia({ t: 'x', id: cv._t3id }); espera.delete(cv._t3id); cv._t3id = 0; }
      solta(cv);
    });
  }
  function solta(cv) {
    try { if (cv._t3br) cv._t3br.transferFromImageBitmap(null); } catch (e) { /* (sem bitmap) */ }
    cv.width = 0; cv.height = 0; cv._t3sig = ''; cv._t3fim = null;
  }
  // os quadros que ficaram com outra assinatura (zoom com outra escala, cor, conjunto…) refeitos no lugar
  let refazP = 0;
  function refazTudo(ja) {
    if (!camada || !map || !map.hasLayer(camada)) return;
    clearTimeout(refazP);
    const faz = () => {
      refazP = 0;
      if (!camada || !map.hasLayer(camada)) return;
      if (map._animatingZoom || quieto) { refazP = setTimeout(faz, 120); return; }
      if (!ativo(map.getZoom())) return;                    // (o raster cobre: os quadros dormem, nada a pedir)
      for (const k in camada._tiles) {
        const t = camada._tiles[k];
        if (!t || !t.el || !t.current || t.coords.z !== camada._tileZoom) continue;
        if (pedido(t.el, t.coords).sig !== t.el._t3sig) { med.refeitos++; pede(t.el, t.coords, null); }
      }
    };
    if (ja) faz(); else refazP = setTimeout(faz, 60);
  }
  // suave: a mudança veio do pane das linhas (o satélite abrindo e fechando, a mesma transição dele); a do zoom vai direto
  // (na troca com o raster, os dois mudam no mesmo quadro)
  function poeOpacidade(suave, z) {
    if (!pane || !map) return;
    const ol = paneL && paneL.style.opacity !== '' ? +paneL.style.opacity : 1;
    pane.style.transition = suave === true ? 'opacity .45s ease' : 'none';
    pane.style.opacity = String(ligado ? ol * rampa(z === undefined ? map.getZoom() : z) : 0);
  }
  // o raster do T3 ligou, desligou ou falhou: o vetorial muda onde começa (sem redraw: os quadros que já estão ficam; os
  // que dormiam acordam no refazTudo)
  function confereRaster() {
    if (!camada || !map) return;
    const zc = zCobreAgora();
    if (zc === zCobre) return;
    if (map._animatingZoom || quieto) { if (!confereRaster.p) confereRaster.p = setTimeout(() => { confereRaster.p = 0; confereRaster(); }, 150); return; }
    zCobre = zc;
    const mz = minZoomDe(zc);
    if (camada.options.minZoom !== mz) { camada.options.minZoom = mz; if (map.hasLayer(camada)) camada._resetView(); }
    poeOpacidade();
    refazTudo(true);
  }
  function liga(on) {
    ligado = on === undefined ? !ligado : !!on;
    if (!map || !camada) return ligado;
    if (ligado && !map.hasLayer(camada)) camada.addTo(map);
    else if (!ligado && map.hasLayer(camada)) camada.remove();
    poeOpacidade();
    return ligado;
  }
  function conferePaneL() {
    const p = map && map.getPane('st-linhas');
    if (p === paneL) return;
    if (obs) obs.disconnect();
    paneL = p || null;
    if (paneL) { obs = new MutationObserver(() => poeOpacidade(true)); obs.observe(paneL, { attributes: true, attributeFilter: ['style'] }); }
    poeOpacidade();
  }
  function prende(m) {
    if (map && camada && map.hasLayer(camada)) camada.remove();
    map = m; L = (window.ARGOS_SATMAP.L && window.ARGOS_SATMAP.L()) || window.L;
    if (!map || !L || !L.GridLayer) return;
    pane = map.getPane('st-t3') || map.createPane('st-t3');
    pane.style.zIndex = 380;                                // acima da máscara do estado (250), abaixo das linhas T1/T2 (400)
    pane.style.pointerEvents = 'none';
    paneL = null;
    conferePaneL();
    criaCamada();
    const k = clsAgora();                                   // o botão T3 como está agora (depois, pelos eventos)
    if (k && typeof k.T3 === 'boolean') ligado = k.T3;
    poeCams();
    poeEscopo();
    map.on('zoom', e => { if (e.flyTo) { quieto = true; tQuieto = Date.now(); } poeOpacidade(); });
    map.on('zoomanim', e => poeOpacidade(false, e.zoom));
    map.on('zoomend', () => { poeOpacidade(); refazTudo(); });
    map.on('moveend', () => {
      if (quieto) { quieto = false; if (camada && map.hasLayer(camada)) camada._update(); }
      poeEscopo();
      refazTudo();
    });
    liga(ligado);
  }
  // o satélite carrega o Leaflet só no primeiro Ctrl+S: confere de tempos em tempos (sem prazo) se o mapa dele existe
  let erroInd = 0;
  function carregaIndice() {
    return fetch(RAIZ + 'dados/t3/indice.json', { cache: 'no-cache' }).then(r => (r.ok ? r.json() : null)).then(j => {
      if (!j || !Array.isArray(j.niveis)) throw new Error('indice.json');
      indice = j;
      criaMotor();
      envia({ t: 'ind', base: RAIZ, ind: { niveis: j.niveis.map(n => ({ id: n.id, z: n.z, cel: n.cel, esc: n.esc, cels: n.cels })), als: j.als } });
      confereFontes(j);
      return j;
    });
  }
  function confereFontes(j) {                              // as marcas de cobertura dependem dos arquivos de linhas de hoje
    const c = j.conferidos || {};
    fetch(RAIZ + 'dados/vizinhos/indice.json', { cache: 'no-cache' }).then(r => (r.ok ? r.json() : null)).then(v => {
      if (v && v.estado && c.rede && v.estado[0] !== c.rede) console.warn('[T3] estado.txt mudou depois do gera_t3.py (as marcas de cobertura do T3 podem estar velhas): rode py -3 -X utf8 gis\\gera_t3.py --se-mudou');
    }).catch(() => {});
    const B = j.conferidos_bytes || {};                    // faixa.txt e nae.txt: o tamanho (HEAD) contra o da geração
    [['faixa', 'dados/redes/faixa.txt'], ['nae', 'dados/redes/nae.txt']].forEach(([k, u]) => {
      if (!B[k]) return;
      fetch(RAIZ + u, { method: 'HEAD', cache: 'no-cache' }).then(r => {
        const n = r.ok ? +r.headers.get('Content-Length') : 0;
        if (n && n !== B[k]) console.warn('[T3] ' + u.split('/').pop() + ' mudou depois do gera_t3.py (as marcas de cobertura do T3 podem estar velhas): rode py -3 -X utf8 gis\\gera_t3.py --se-mudou');
      }).catch(() => {});
    });
  }
  function confere() {
    let m = null;
    try { m = window.ARGOS_SATMAP && window.ARGOS_SATMAP.map && window.ARGOS_SATMAP.map(); } catch (e) { m = null; }
    if (m && !indice) {
      if (!confere.ind) confere.ind = carregaIndice().catch(() => { confere.ind = null; erroInd++; });
    } else if (m && m !== map) prende(m);
    else if (map) {
      conferePaneL();
      saudeRaster();
      confereRaster();
      // (um voo interrompido sem o moveend do fim: depois de 1,5 s parado, os quadros voltam a vir)
      if (quieto && !map._animatingZoom && Date.now() - tQuieto > 1500) { quieto = false; if (camada && map.hasLayer(camada)) camada._update(); }
      if (poeEscopo()) refazTudo();
      if (poeCams()) refazTudo(true);
    }
    setTimeout(confere, map ? 1000 : erroInd ? Math.min(30000, 2000 * erroInd) : 400);
  }
  setTimeout(confere, 200);

  // ---------- o contrato com a interface (mapa-sat-to.js) ----------
  document.addEventListener('argos-cls', e => { const d = e.detail || {}; if (d.c === 'T3') liga(d.on === undefined ? undefined : !!d.on); setTimeout(confereRaster, 0); });
  document.addEventListener('argos-sat-cams', e => { if (poeCams((e.detail || {}).cams)) refazTudo(true); });
  // T1 e T2 não têm evento: o clique nos botões de classe (o de mapa-sat-to.js já rodou quando a bolha chega aqui) confere
  // na hora quais linhas estão na tela (sem esperar a conferência de 1 s)
  document.addEventListener('click', e => {
    const b = e.target && e.target.closest && e.target.closest('.st-cls button[data-c]');
    if (b && b.dataset.c !== 'T3' && map) setTimeout(() => { if (poeCams()) refazTudo(true); }, 0);
  });
  document.addEventListener('argos-sat-estado', () => { if (map) { conferePaneL(); if (poeEscopo()) refazTudo(); } });

  window.ARGOS_T3 = {
    liga: on => liga(on === undefined ? true : on), ligado: () => ligado,
    // medidas: quadros desenhados, o tempo médio (total e só o desenho) e o maior, as células na memória e os bytes
    medidas: () => new Promise(ok => {
      const base = { modo, quadros: med.n, vazios: med.vazios, refeitos: med.refeitos, erros: med.erros, msMedio: med.n ? +(med.ms / med.n).toFixed(2) : 0,
        msDesenho: med.n ? +(med.md / med.n).toFixed(2) : 0, msMax: +med.max.toFixed(1), naTela: camada ? Object.keys(camada._tiles).length : 0, pendentes: espera.size,
        versao: indice && indice.v, estilo: Object.assign({}, est), opacidade: pane ? pane.style.opacity : null,
        zCobre, rasterFalha, minZoom: camada ? camada.options.minZoom : null, ativo: !!(map && ativo(map.getZoom())),
        movel: MOVEL, tam: TAM, dpr: dpr(), canvasMB: pane ? +([...pane.querySelectorAll('canvas')].reduce((a, c) => a + c.width * c.height * 4, 0) / 1048576).toFixed(1) : 0 };
      if (!porta) { ok(base); return; }
      memResp = m => ok(Object.assign(base, { celulas: m.celulas, memMB: +(m.bytes / 1048576).toFixed(1), baixadas: m.baixadas, kbBaixados: Math.round(m.bytesBaixados / 1024) }));
      envia({ t: 'mem' });
      setTimeout(() => { if (memResp) { memResp = null; ok(base); } }, 1500);
    }),
    zera: () => { Object.keys(med).forEach(k => { med[k] = 0; }); },
    // teste da regra de cobertura: teste({bit: 0}) desenha também os vãos cobertos (para medir a sobreposição que a regra
    // evita); teste({}) volta ao normal
    teste: o => { forcaBit = o && typeof o.bit === 'number' ? o.bit : null; if (poeCams()) refazTudo(true); return Object.assign({}, est); }
  };
})();
