// O ícone do foco de calor (pedido do usuário: "tipo aquele logozinho do Tinder de fogo, uma bolinha com o ícone no
// meio"): uma bolinha com a chama no meio, a chama com degradê (laranja → rosa no foco novo), desenho próprio. Três
// idades, as da legenda (focos.js IDADE_TXT: menos de 6 h, 6 a 24 h, mais de 24 h): a bolinha fica menor e a chama
// mais apagada com a idade; o anel tem a cor da idade (--fo-a0…2 de focos.css), para a legenda continuar valendo.
// Usado por mapa-sat-to.js (camada Queimadas do satélite, canvas) e focos.js (mapa dos municípios e do alimentador).
//   ARGOS_CHAMA.sprite(idade, d, dpr) → canvas d×d px (× dpr) pronto, guardado por (idade, d, dpr): drawImage direto
//   ARGOS_CHAMA.svg(idade, px)        → o mesmo desenho em SVG (legenda, cartão)
//   ARGOS_CHAMA.tam(idade, zoom)      → o diâmetro (px) da bolinha no zoom
(function () {
  'use strict';
  if (window.ARGOS_CHAMA) return;
  // a chama (caixa 24×24): o corpo com a ponta virada e uma lambida à esquerda; por dentro, o miolo claro
  const CORPO = 'M12.6 2.2c.5 3 3.9 4.9 5.3 8.4 1.7 4.4-1 9.4-5.9 9.6-4.4.2-7.3-3.4-6.6-7.4.3-1.9 1.4-3.3 2.6-4.3-.1 1.6.4 2.9 1.6 3.6-.6-3.8.6-7.4 3-9.9z';
  const MIOLO = 'M12.4 11.6c.9 1.6 2.6 2.4 2.6 4.6 0 1.8-1.3 3.1-3 3.1s-3-1.3-2.9-3c.1-1.2.8-2 1.5-2.6.1.8.5 1.3 1 1.6-.1-1.3.1-2.6.8-3.7z';
  // [anel, fundo, chama de cima, chama de baixo, miolo, opacidade]
  const EST = [
    ['#dc2626', '#ffffff', '#ff9f43', '#ff2d6f', 'rgba(255,255,255,.85)', 1],     // menos de 6 h: a do logo
    ['#f97316', '#ffffff', '#ffc75a', '#ff6a2b', 'rgba(255,255,255,.75)', 1],     // 6 a 24 h
    ['#7c2d12', '#fde3c0', '#d9772e', '#8a2a10', 'rgba(255,236,214,.6)', 0.92],  // mais de 24 h: brasa
  ];
  const cores = () => {
    try {
      const cs = getComputedStyle(document.documentElement);
      [0, 1].forEach(i => { const c = cs.getPropertyValue('--fo-a' + i).trim(); if (c) EST[i][0] = c; });
      const b = cs.getPropertyValue('--fo-a2-borda').trim(); if (b) EST[2][0] = b;
      const f = cs.getPropertyValue('--fo-a2').trim(); if (f) EST[2][1] = f;
    } catch (e) { /* sem estilo ainda: as cores de cima */ }
  };
  let lidas = false;
  const cache = new Map();
  let pC = null, pM = null;
  function sprite(idade, d, dpr) {
    idade = Math.max(0, Math.min(2, idade | 0)); dpr = dpr || 1; d = Math.round(d);
    const k = idade + ':' + d + ':' + dpr;
    let cv = cache.get(k);
    if (cv) return cv;
    if (!lidas) { cores(); lidas = true; }
    if (!pC && typeof Path2D === 'function') { pC = new Path2D(CORPO); pM = new Path2D(MIOLO); }
    const [anel, fundo, c1, c2, mi, op] = EST[idade], W = Math.ceil((d + 4) * dpr);
    cv = document.createElement('canvas');
    cv.width = cv.height = W;
    const x = cv.getContext('2d');
    x.scale(dpr, dpr);
    const c = (d + 4) / 2, r = d / 2;
    x.globalAlpha = op;
    // sombra curta embaixo (destaca no satélite claro e no escuro)
    x.beginPath(); x.arc(c, c + 0.6, r + 1.2, 0, Math.PI * 2); x.fillStyle = 'rgba(0,0,0,.45)'; x.fill();
    x.beginPath(); x.arc(c, c, r, 0, Math.PI * 2); x.fillStyle = anel; x.fill();
    const aw = Math.max(1.5, d * 0.1);
    x.beginPath(); x.arc(c, c, r - aw, 0, Math.PI * 2); x.fillStyle = fundo; x.fill();
    if (pC) {
      const s = (d - 2 * aw) * 0.98 / 24;
      x.save();
      x.translate(c - 12 * s, c - 11.6 * s); x.scale(s, s);
      const g = x.createLinearGradient(12, 2, 12, 20.5);
      g.addColorStop(0, c1); g.addColorStop(1, c2);
      x.fillStyle = g; x.fill(pC);
      x.fillStyle = mi; x.fill(pM);
      x.restore();
    }
    cache.set(k, cv);
    return cv;
  }
  const tam = (idade, z) => {
    const b = z < 8 ? 15 : z < 10 ? 17 : z < 12 ? 20 : 23;
    return b - (idade === 1 ? 2 : idade === 2 ? 4 : 0);
  };
  let nG = 0;
  function svg(idade, px) {
    idade = Math.max(0, Math.min(2, idade | 0)); px = px || 14;
    if (!lidas) { cores(); lidas = true; }
    const [anel, fundo, c1, c2, mi, op] = EST[idade], id = 'chg' + (++nG);
    return `<svg class="ch-ic" width="${px}" height="${px}" viewBox="0 0 24 24" aria-hidden="true" style="opacity:${op}">` +
      `<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${c1}"/><stop offset="1" stop-color="${c2}"/></linearGradient></defs>` +
      `<circle cx="12" cy="12" r="12" fill="${anel}"/><circle cx="12" cy="12" r="9.6" fill="${fundo}"/>` +
      `<g transform="translate(12 12) scale(.86) translate(-12 -11.6)"><path d="${CORPO}" fill="url(#${id})"/><path d="${MIOLO}" fill="${mi}"/></g></svg>`;
  }
  window.ARGOS_CHAMA = { sprite, svg, tam, CORPO, MIOLO };
})();
