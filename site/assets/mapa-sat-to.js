// Mapa da página inicial: visão satélite do Tocantins (Ctrl+S, ⌘S no Mac), por cima de mapa-municipios.js e mapa-raiox.js
// (arquivo à parte para não mexer neles).
// - Ctrl+S abre e fecha de qualquer nível; Esc sobe um nível e, no Tocantins, fecha (o "Salvar página" do navegador não
//   abre). Na tela nova (central/) o atalho vale também com o foco fora do quadro do mapa (na casca), enquanto o mapa está
//   na tela.
// - Animação "dissolve + aproximação": o satélite nasce com a mesma área que o mapa dos municípios mostra (inclusive aproximado
//   num município; a altura corrigida para a projeção do mapa) e, enquanto o mapa se dissolve nele, voa suavemente até o
//   nível aberto. A volta é o inverso (o satélite vai até a área do mapa e se dissolve nele). Com prefers-reduced-motion,
//   sem animação.
// - O que mostra: a imagem de satélite (Esri World Imagery, ou a Google com a chave de assets/mapa-satelite.js), só o Tocantins
//   (fora do estado, a cor escura dos mapas, --mapbg) e o T1 e o T2 de todos os alimentadores (dados/vizinhos/estado.txt, o
//   mesmo da visão Tocantins do mapa do alimentador; os do índice que não estão nele, só alguns metros de rede no cadastro,
//   viram um ponto e também contam). Passar o mouse numa linha mostra o código do alimentador (no toque, tocar nela);
//   clicar não abre mais nada (pedido do usuário: "pode retirar a opção de selecionar o alimentador agora que vai ficar tudo
//   plotado no mapa"; a busca só dá zoom na rede dele, zoomAl). Arrastar e zoom livres, com o estado de limite.
// - O olho da busca (busca-ativo.js) fica dentro do mapa, no alto à esquerda, acima do T1 T2 T3 | Fronteira e da fileira
//   das camadas (olhoNoMapa); a barra de cima sai e o mapa fica com a altura toda. Aberto pela casca central/, o módulo
//   Mapa já vem em tela cheia (ARGOS_SATMAP.cheia). T3: o botão liga e desliga o desenho de rede-t3.js (evento argos-cls).
// - Contrato com as outras partes da página: ARGOS_SATMAP (abre, estado, map, L, cams, cls, zoomAl, ponto, cheia) e os
//   eventos 'argos-sat-estado', 'argos-sat-cams' e 'argos-cls' (mais abaixo, junto do ARGOS_SATMAP).
// - A divisão do mapa dos municípios, nos mesmos níveis (pedido do usuário: "1- Regional, 2- Polo, 3- Municípios"):
//   Tocantins (o contorno das regionais, claro com sombra, e a bandeirinha de cada uma) › Regional (voo até ela; fora,
//   escurecido; cada polo com o contorno na cor dele, as mesmas do mapa dos municípios, e a bandeirinha) › Polo (as divisas
//   dos municípios e o nome de cada um) › Município (os alimentadores dele em destaque, os outros apagados; o nome, o
//   resumo, a lista e o link da página do município). Mouse numa área realça e mostra a dica; clique (ou toque) entra nela.
//   A trilha "Tocantins › Regional › Polo › Município" fica na barra da lupa, no lugar e no desenho da do mapa dos municípios.
//   As linhas de fora do nível ficam um pouco esmaecidas (todas continuam à vista). Contornos convertidos uma vez (simplificados) e desenhados em canvas; no voo
//   entre níveis, num svg montado uma vez no começo do voo (a cada quadro só a escala e a mistura dos dois níveis).
// - Gestos livres leves (roda, arrasto, pinça, duplo clique, tela cheia): com o mapa em movimento, a máscara e os canvas da
//   divisão não são refeitos, só acompanham (o painel do mapa os leva no arrasto; no zoom, esticados pelo transform, como os
//   quadros do satélite) e são refeitos parados, um pouco depois (na roda seguida, só no último passo). As linhas T1/T2 são
//   desenhadas por um worker (o "pintor", OffscreenCanvas) a partir das partes que o Leaflet recorta aqui, e a imagem entra
//   num canvas "bitmaprenderer" de uma vez, enquanto a de antes fica esticada; depois de um arrasto que não sai da folga,
//   nada é refeito. O realce da linha embaixo do mouse vai num canvas pequeno à parte e o da área num svg: o mouse não faz
//   o navegador passar a limpo os canvas grandes. O mesmo desenho de antes, pixel a pixel, parado.
// - Sincronia com o mapa dos municípios: abre no nível que ele mostra (window.ARGOS_MAPA.nivel) e, ao fechar, ele vai direto
//   (sem voo, escondido embaixo do satélite) ao nível em que o satélite estava (ARGOS_MAPA.vai(…, semVoo)). Trocas de nível
//   feitas por fora com o satélite aberto (busca da barra, Voltar do navegador) o satélite acompanha.
// - Sem quadrados pretos: por baixo do satélite nítido, um fundo com os quadros de longe de todo o estado (um nível só,
//   baixado antes da animação começar); a animação também espera os quadros da vista de partida, e o voo entre níveis
//   já pede os quadros da chegada.
// - Leaflet (assets/leaflet/), o contorno do estado (dados/tocantins.js) e as linhas só são baixados no primeiro Ctrl+S: a
//   página inicial não fica mais pesada para abrir.
// - Botão "Fronteira" (no alto, ao lado do aviso; o desenho do botão NAE do mapa do alimentador; pedido do usuário):
//   desligado (o padrão), a visão limpa, como a visão Tocantins do mapa do alimentador: o estado inteiro com o T1 e o T2 de
//   todos os alimentadores, sem as divisas, os cartões e o véu (os panes deles escondidos e sem desenho), e sem a navegação
//   por áreas (zoom, arrasto, a dica da linha e o clique que abre a página continuam); ligado, os níveis acima. A escolha
//   fica guardada (localStorage st-fronteira). Desligado, o satélite não segue o nível do mapa dos municípios nem o muda
//   ao fechar.
//   Ligado, as divisas também seguem o zoom: de longe as regionais; aproximando, os polos (Z_FR_POL) e os municípios
//   (Z_FR_MUN), em qualquer nível (porZoom).
// - Camadas (pedido do usuário: no satélite em tela cheia não havia como trocar a visão; "a mesma faixa de opção de quando
//   eu selecionava um alimentador"): no alto do cartão da legenda, a fileira NAE | Faixa | Inspeção | Insp→manut |
//   Manutenção | Queimadas do mapa do alimentador (lupa-painel.js, .lp-cams: o mesmo desenho e o mesmo liga/desliga; setas
//   andam nela), cada uma com a legenda dela (anos e situações liga/desliga, km e contagens do nível aberto). Faixa é a
//   visão Limpeza de antes (Por ano / Vencimento); NAE e Inspeção pintam as linhas T1/T2 (dados/redes/nae.txt e
//   inspecao.txt); Insp→manut e Manutenção são losangos (manutencao.txt e executadas.txt) e Queimadas os focos ao vivo
//   (dados/focos/agora.json), por cima. Detalhes em CAMS. Cada arquivo só é baixado quando a camada dele é ligada, e lido num
//   worker. Sincronia com a visão do mapa dos municípios (window.ARGOS_MAPA.visao) nos dois sentidos.
// - Raio-X (mapa-raiox.js, Ctrl+X) e satélite não ficam ligados juntos: Ctrl+S desliga o raio-X, e o raio-X ligado fecha o
//   satélite.
(function () {
  const M = window.MUN, alvo = document.getElementById('mapa-to'), eu = document.currentScript;
  const svg = alvo && alvo.querySelector('.mt-mapa svg'), caixa = svg && svg.parentNode;
  if (!M || !svg || !eu) return;
  const RAIZ = new URL('../', eu.src).href;              // a pasta do site (teste/)
  const calmo = () => !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
  const cheia = () => !!(document.fullscreenElement || document.webkitFullscreenElement) || alvo.classList.contains('mt-cheia');
  const MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
  // x = a·lon + b, y = c·lat + d: a projeção do mapa dos municípios (scripts/gera_trechos.py, PROJ_MUN)
  const PA = 112.8878, PB = 5722.7136, PC = -111.6377, PD = -574.6836;
  const COR = { T1: '#3b82f6', T2: '#22c55e', T3: '#facc15' };   // as cores do T1 e do T2 da visão Tocantins do alimentador (e o filete do botão T3)
  // visão "Limpeza de faixa", vista Vencimento: as linhas pela situação da faixa (as cores e os nomes da camada Faixa do mapa
  // do alimentador, limpeza.js). REGRA (calculada aqui, pedaço a pedaço, sitPedacos): cada pedaço do trecho (P do
  // faixa.txt: vãos seguidos com o mesmo ano de limpeza mais recente) tem o ano dessa limpeza, mas não o dia. O dia vem
  // das OS do mesmo trecho nesse ano (linhas O: data e datas); sem elas, a última limpeza do trecho, se for do mesmo ano;
  // depois as OS do alimentador no ano; em último caso o ano inteiro. Quando há mais de uma data possível (várias OS do
  // trecho no mesmo ano: o pedaço pode ter vãos de cada uma), vale a MAIS ANTIGA (critério conservador: nunca esconde um
  // vencido; a mais recente escondia, ex.: LD02072001 T1, 38,8 km limpos em 11/07/2023 saíam "vence em 14/12/2026") e o
  // balão mostra o intervalo, sem afirmar o dia. Vencimento = essa data + o prazo da classe (T1 a cada 3 anos, T2 a cada
  // 4; o prazo vem no faixa.txt). Contra a data de referência do arquivo ("hoje" do cabeçalho): vencimento antes dela =
  // Vencida; até 12 meses depois = Vence em até 12 meses; depois disso = Em dia; sem limpeza registrada = Sem registro
  // (pendente). Conferido contra a data exata de cada vão (limpeza.js dos 322 alimentadores que têm): 53 km fora do
  // lugar em 20.011 (com a mais recente eram 171), quase todos do lado conservador. O dia exato por vão precisa vir no
  // faixa.txt: se a linha P trouxer a 6ª coluna (o dia, AAAA-MM-DD; pedido ao gera_faixa_gis.py, com os pedaços cortados
  // também pela data), ela vale no lugar da estimativa.
  // (Antes a cor vinha pronta por trecho no faixa.txt, uma situação só para o trecho inteiro: um trecho 99% limpo em 2026
  // aparecia "sem registro" e um limpo em 2025 "vencido"; no estado eram 14.943 km sem registro e 1.012 km em dia contra
  // 11.652 km sem registro e 8.199 km limpos de 2024 a 2026 na vista Por ano, do mesmo arquivo. Agora as duas vistas batem.)
  const SIT = ['dia', 'vence', 'vencida', 'sem'];
  const PRAZO_PADRAO = { T1: 3, T2: 4 };
  const SIT_COR = { dia: '#22c55e', vence: '#facc15', vencida: '#ef4444', sem: '#d946ef' };
  const SIT_NOME = { dia: 'Em dia', vence: 'Vence em até 12 meses', vencida: 'Vencida', sem: 'Sem registro (pendente)' };
  const SIT_LEG = ['vencida', 'sem', 'vence', 'dia'];    // a ordem da lista da camada Faixa (a mais grave em cima)
  const SIT_DESENHO = ['sem', 'dia', 'vence', 'vencida'];   // a mais grave por cima
  const FAIXA_V = eu.dataset.faixa || '';                   // a versão do faixa.txt (?v=)
  // vista Por ano (o padrão da visão Limpeza, como na camada Faixa): cada vão na cor do ano da limpeza mais recente (as cores
  // de limpeza.js), o vão sem OS neutro; criadas e pendentes, o traço por cima (ligados na legenda); as etiquetas das OS
  const COR_ANO = { 2021: '#a78bfa', 2022: '#60a5fa', 2023: '#22d3ee', 2024: '#4ade80', 2025: '#facc15', 2026: '#fb923c', 2027: '#f87171', 2028: '#f472b6' };
  const corAno = a => COR_ANO[a] || (a < 2021 ? '#c4b5fd' : '#fb7185');
  const FUNDOCOR = '#cbd5e1';
  const lsGet = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* sem armazenamento */ } };
  let vistaFx = lsGet('st-fx-vista') === 'sit' ? 'sit' : 'ano';
  let fronteira = lsGet('st-fronteira') === '1';            // botão Fronteira: divisas, cartões e níveis (desligado: a visão limpa)
  const anosOff = new Set(), nexeOn = new Set();             // anos desligados; criadas ('c') e pendentes ('p') ligadas
  // camadas (pedido do usuário: "a mesma faixa de opção de quando eu selecionava um alimentador"): a fileira NAE | Faixa |
  // Inspeção | Insp→manut | Manutenção | Queimadas do mapa do alimentador (lupa-painel.js, .lp-cams), no alto do cartão da
  // legenda, com o mesmo desenho e o mesmo liga/desliga (combinam livremente). As linhas T1/T2 ficam com uma pintura de cada
  // vez, nesta ordem: Faixa (a visão Limpeza de antes; com a Inspeção junto, ela vira a borda larga por baixo, como no mapa
  // do alimentador), Inspeção (os vãos pela cor do ano), NAE (cada trecho pela NAE dele, na rampa do mapa dos municípios);
  // a NAE com a Faixa ou a Inspeção vira os números dos trechos (o selo vermelho do mapa do alimentador). Manutenção,
  // Insp→manut e Queimadas são pontos por cima (losangos e focos). Linha sem o dado da camada: neutra (o "sem registro" da
  // Limpeza). Sem camada nenhuma, o T1 azul e o T2 verde de antes. Cada camada tem a visão dela no mapa dos municípios
  // (window.ARGOS_MAPA.visao): ligar uma aqui troca a visão de lá; trocar a visão lá deixa aqui só a camada dela.
  const CAMS = [
    { id: 'nae', nome: 'NAE', vis: 'nae', dica: 'NAE-Vegetação de cada trecho T1/T2 (Crítica)' },
    { id: 'faixa', nome: 'Faixa', vis: 'limpeza', dica: 'Limpeza de faixa do T1/T2 (por ano ou vencimento)' },
    { id: 'insp', nome: 'Inspeção', curto: 'Insp.', vis: 'inspecao', dica: 'Vãos T1/T2 inspecionados, pela cor do ano' },
    { id: 'imn', nome: 'Insp→manut', vis: 'insp-manut', dica: 'OS de manutenção geradas pela inspeção, pela situação' },
    { id: 'man', nome: 'Manutenção', curto: 'Manut.', vis: 'manutencao', dica: 'Manutenção executada nos ativos do T1/T2, pela cor do ano' },
    { id: 'fogo', nome: 'Queimadas', vis: 'queimadas', dica: 'Focos de calor ao vivo perto da rede (INPE e FIRMS)' }];
  const CAM = Object.fromEntries(CAMS.map(c => [c.id, c]));
  const VIS_CAM = { nae: 'nae', nae100: 'nae', limpeza: 'faixa', inspecao: 'insp', 'insp-manut': 'imn', manutencao: 'man', queimadas: 'fogo' };
  const cams = new Set(), ordemCams = [];                     // ligadas (e a ordem em que foram ligadas)
  let visVista;                                              // a visão do mapa dos municípios na última sincronia
  let meuVis = false;                                        // a troca de visão fui eu que pedi
  const naeRam = { on: lsGet('st-nae-ram') === '1' };       // NAE: somar a dos ramais (T3) no T1/T2 de onde saem
  const inspOff = new Set(), manOff = new Set(), mntOff = new Set();
  const clsOff = new Set();                                  // T1 ou T2 desligado (os botões de classe)   // anos e situações desligados na legenda
  // cores das camadas do mapa do alimentador (inspecao.js, executadas.js, manutencao.js) e a rampa da NAE do mapa dos municípios
  const IN_COR_ANO = { 2024: '#c084fc', 2025: '#818cf8', 2026: '#2dd4bf', 2027: '#a3e635' };
  const inCorAno = a => IN_COR_ANO[a] || (a < 2024 ? '#e879f9' : '#bef264');
  const exCorAno = a => (a === -1 ? '#9ca3af' : corAno(a));
  const exRot = a => (a === -1 ? 'NAE DEOP' : a ? String(a) : 'Sem data');
  const MN_SIT = ['venc', 'pend', 'fora', 'exec'], MN_COR = ['#ef4444', '#f59e0b', '#0ea5e9', '#22c55e'];
  const MN_NOME = { venc: 'Vencidas', pend: 'No prazo', fora: 'Executadas fora do prazo', exec: 'Executadas no prazo' };
  const NAE_COR0 = ['#cbd5e1', '#fde3c8', '#fbbf8f', '#f28f55', '#d65a28', '#9e3510'];
  const FO_IDADE = ['menos de 6 h', '6 a 24 h', 'mais de 24 h'], FO_COR0 = ['#dc2626', '#f97316', '#fde3c0'];
  const Z_OS = 12;                                           // OS de limpeza de faixa (camada Faixa) daqui para perto
  const Z_NUM = 11;                                          // números dos losangos e dos trechos (NAE) só daqui para perto
  const DUR_ABRE = 1200, DUR_FECHA = 850;
  const SAT = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/';
  const ATR = 'Imagem © Esri — Esri, Maxar, Earthstar Geographics';
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const celular = () => caixa.clientWidth < 600;
  const barra = alvo.querySelector('.mt-barra');            // a barra da lupa (a trilha fica nela)

  // ---------- números e textos (os do mapa dos municípios) ----------
  const NF0 = new Intl.NumberFormat('pt-BR'), NF1 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const porCod = Object.fromEntries(M.muns.map(m => [m.cod, m]));
  const kmTxt = m => NF1.format(m / 1000) + ' km';
  const dataBr = d => (d ? d.slice(0, 10).split('-').reverse().join('/') : '');
  const kmMun = m => (m.als || []).reduce((s, a) => s + a.m, 0);
  const nAls = n => `${NF0.format(n)} alimentador${n === 1 ? '' : 'es'}`;
  // visão aberta no mapa dos municípios (NAE, Manutenção, Inspeção…): null é a NAE; recolhida a legenda, os números saem
  // (classe sem-nae no #mapa-to; aqui, o CSS esconde os selos)
  const vis = () => { try { return window.ARGOS_MAPA && window.ARGOS_MAPA.visao ? window.ARGOS_MAPA.visao() : null; } catch (e) { return null; } };
  const numGrupo = (ms, so) => { const v = vis(); if (v) return so ? v.num(v.grupo(ms.map(m => m.cod))) : v.txt(v.grupo(ms.map(m => m.cod))); const n = ms.reduce((s, m) => s + (m.nae || 0), 0); return so ? NF0.format(n) : NF0.format(n) + ' NAE'; };
  const valMun = m => { const v = vis(); return v ? v.mun(m.cod) || 0 : m.nae || 0; };
  const numMun = m => { const v = vis(); return v ? v.txt(v.mun(m.cod)) : NF0.format(m.nae || 0) + ' NAE'; };
  const numAl = (cod, m) => {                              // número do alimentador DENTRO do município (como na lista do mapa)
    const v = vis();
    if (v) return v.txt(v.al(cod, m.cod));
    const a = m.als.find(x => x.cod === cod);
    return a ? NF0.format(a.nm !== undefined ? a.nm || 0 : a.n || 0) + ' NAE' : '';
  };

  // ---------- carga sob demanda ----------
  const script = src => new Promise((ok, falha) => {
    const s = document.createElement('script');
    s.src = src; s.onload = ok; s.onerror = falha;
    document.head.append(s);
  });
  const folha = href => new Promise(ok => {
    const l = document.createElement('link');
    l.rel = 'stylesheet'; l.href = href; l.onload = l.onerror = ok;
    document.head.append(l);
  });
  let libs = null, linhas = null;
  const carregaLibs = () => libs || (libs = Promise.all([
    window.L ? null : script(RAIZ + 'assets/leaflet/leaflet.js'),
    folha(RAIZ + 'assets/leaflet/leaflet.css'),
    Array.isArray(window.TOCANTINS) ? null : script(RAIZ + 'dados/tocantins.js'),
    window.ARGOS_SAT ? null : script(RAIZ + 'assets/mapa-satelite.js').catch(() => null),   // sem o arquivo: Esri
    window.ARGOS_CHAMA ? null : script(RAIZ + 'assets/chama.js?v=20261127').catch(() => null),   // o ícone do foco de calor (sem ele: a bolinha)
  ]).catch(e => { libs = null; throw e; }));
  // dados/vizinhos/estado.txt → [{cod, T1: [[lat, lon], ...] por linha, T2}] (o formato de visao-tocantins.js: por
  // alimentador, código, T1 e T2 separados por tabulação; cada classe, linhas separadas por espaço, com os pontos no
  // formato das polilinhas do Google, em 1e-4 grau, a diferença acumulando pelo arquivo inteiro)
  // (esc: a precisão declarada no indice.json, "estado": [hash, bytes, esc]; sem ela, 1e4, o formato antigo)
  function decodifica(txt, esc = 1e4) {
    const out = [];
    let la = 0, lo = 0;
    for (const ln of txt.split('\n')) {
      if (!ln) continue;
      const cl = ln.split('\t'), r = { cod: cl[0], T1: [], T2: [] };
      ['T1', 'T2'].forEach((c, j) => {
        const s = cl[j + 1] || '', n = s.length;
        let i = 0, atual = [];
        const fecha = () => { if (atual.length > 1) r[c].push(atual); atual = []; };
        while (i < n) {
          if (s.charCodeAt(i) === 32) { fecha(); i++; continue; }
          let v = 0, sh = 0, b;
          do { b = s.charCodeAt(i++) - 63; v |= (b & 31) << sh; sh += 5; } while (b >= 32);
          la += v & 1 ? ~(v >> 1) : v >> 1;
          v = 0; sh = 0;
          do { b = s.charCodeAt(i++) - 63; v |= (b & 31) << sh; sh += 5; } while (b >= 32);
          lo += v & 1 ? ~(v >> 1) : v >> 1;
          atual.push([la / esc, lo / esc]);
        }
        fecha();
      });
      out.push(r);
    }
    return out;
  }
  // os alimentadores do índice sem linha no estado.txt (só alguns metros de rede no cadastro, abaixo do mínimo do gerador):
  // um ponto no centro da caixa deles (pt), para que todos apareçam e se contem
  const comPontos = (lista, als) => {
    if (!als) return lista;
    const tem = new Set(lista.map(a => a.cod));
    for (const [cod, v] of Object.entries(als)) {
      if (tem.has(cod) || !Array.isArray(v) || !(v.length >= 4) || v.slice(0, 4).some(x => typeof x !== 'number')) continue;
      lista.push({ cod, T1: [], T2: [], pt: [(v[0] + v[2]) / 2, (v[1] + v[3]) / 2] });
    }
    return lista;
  };
  const carregaLinhas = () => linhas || (linhas = fetch(RAIZ + 'dados/vizinhos/indice.json')
    .then(r => (r.ok ? r.json() : null))
    .then(j => (j && j.estado && j.estado[1] ? fetch(`${RAIZ}dados/vizinhos/estado.txt?v=${encodeURIComponent(j.estado[0])}`)
      .then(r => (r && r.ok ? r.text() : null)).then(t => comPontos(t ? decodifica(t, +j.estado[2] || 1e4) : [], j.als)) : []))
    .catch(() => []));

  // dados/redes/faixa.txt (scripts/gera_trechos.py, faixa_txt) → {hoje, muns: {cod: [m em dia, vence, vencida, sem]},
  // als: [{cod, tr: [{nome, cls, sit, ult, m, prazo, ls: linhas [[lat, lon], ...], pt}]}]}: cabeçalho JSON (#), município
  // (M), alimentador (A) e trecho (T); as linhas no formato do estado.txt (a diferença acumulando pelo arquivo inteiro)
  // (a precisão vem no cabeçalho, "prec": 1e5; sem ela, 1e4, o formato antigo)
  function decodificaFaixa(txt) {
    const F = { hoje: '', muns: {}, als: [], ano: {}, anos: [] };
    let la = 0, lo = 0, al = null, esc = 1e4;
    const pontos = s => {
      const out = [], n = s.length;
      let i = 0;
      while (i < n) {
        let v = 0, sh = 0, b;
        do { b = s.charCodeAt(i++) - 63; v |= (b & 31) << sh; sh += 5; } while (b >= 32);
        la += v & 1 ? ~(v >> 1) : v >> 1;
        v = 0; sh = 0;
        do { b = s.charCodeAt(i++) - 63; v |= (b & 31) << sh; sh += 5; } while (b >= 32);
        lo += v & 1 ? ~(v >> 1) : v >> 1;
        out.push([la / esc, lo / esc]);
      }
      return out;
    };
    for (const ln of txt.split('\n')) {
      if (!ln) continue;
      if (ln[0] === '#') { try { const h = JSON.parse(ln.slice(1)); F.hoje = h.hoje || ''; F.anos = h.anos || []; esc = +h.prec || 1e4; } catch (e) { /* cabeçalho estranho: sem a data */ } continue; }
      const cl = ln.split('\t');
      if (cl[0] === 'M') F.muns[cl[1]] = cl.slice(2, 6).map(Number);
      else if (cl[0] === 'Y') { const y = F.ano[cl[1]] = {}; for (const x of (cl[2] || '').split(',')) { const i = x.indexOf(':'); if (i > 0) y[x.slice(0, i)] = +x.slice(i + 1); } }
      else if (cl[0] === 'P' && al && al.tr.length) {
        // pedaço do trecho de cima (vista Por ano): os anos das OS dele (o mais recente primeiro) e as marcas (c, p)
        // (6ª coluna, opcional: o dia da limpeza mais recente dos vãos do pedaço, AAAA-MM-DD, quando o gerador corta os
        // pedaços também pela data; com ela a situação é a exata, sem estimar pelas OS do trecho)
        const t = al.tr[al.tr.length - 1], pc = { anos: cl[1] ? cl[1].split(',').map(Number) : [], mk: cl[2] || '', m: +cl[3] || 0, ls: [],
          dia: /^\d{4}-\d{2}-\d{2}/.test(cl[5] || '') ? cl[5].slice(0, 10) : '' };
        for (const x of (cl[4] || '').split(' ')) if (x) { const q = pontos(x); if (q.length > 1) pc.ls.push(q); }
        t.pec.push(pc);
        if (pc.anos.length) t.limpo += pc.m;
      } else if (cl[0] === 'O' && al) al.os.push({ al: al.cod, ll: [+cl[1], +cl[2]], data: cl[3], ano: +cl[4], n: +cl[5], datas: (cl[6] || '').split(','), tr: cl[7] || '', feito: +cl[8] || 0, total: +cl[9] || 0 });
      else if (cl[0] === 'A') F.als.push(al = { cod: cl[1], tr: [], pt: false, os: [] });
      else if (cl[0] === 'T' && al) {
        const g = cl[7] || '', t = { nome: cl[1], cls: cl[2], sit: SIT[+cl[3]] || 'sem', ult: cl[4] || null, m: +cl[5] || 0, prazo: +cl[6] || 0, ls: [], pt: null, pec: [], limpo: 0, al: al.cod };
        if (g[0] === '!') { t.pt = pontos(g.slice(1))[0] || null; al.pt = al.pt || !!t.pt; }
        else for (const x of g.split(' ')) if (x) { const q = pontos(x); if (q.length > 1) t.ls.push(q); }
        al.tr.push(t);
      }
    }
    // os de só um ponto no fim (por cima das linhas, como os pontos da rede)
    F.als.sort((a, b) => a.pt - b.pt);
    sitPedacos(F);
    return F;
  }
  // a situação de cada pedaço (a REGRA lá em cima): pc.data (a data que vale para a limpeza mais recente do pedaço: a mais
  // antiga possível), pc.dataMax (a mais recente possível), pc.est (as duas diferem), pc.vence/venceMax e pc.sit/sitMax;
  // no trecho sem pedaços, a do trecho inteiro (t.sitV, pela última limpeza dele); F.sitTot: m de cada situação (na ordem
  // de SIT) no estado inteiro
  const somaAnos = (d, n) => (d ? `${+d.slice(0, 4) + n}${d.slice(4, 10)}` : '');
  function sitPedacos(F) {
    const hoje = F.hoje || new Date().toISOString().slice(0, 10), lim = somaAnos(hoje, 1);
    const sitDe = venc => (!venc ? 'sem' : venc < hoje ? 'vencida' : venc <= lim ? 'vence' : 'dia');
    F.sitTot = [0, 0, 0, 0];
    for (const a of F.als) {
      // as datas das OS do alimentador em cada ano e de cada trecho em cada ano: [a mais antiga, a mais recente] (a linha O
      // junta as OS do mesmo lugar: data é a mais recente, datas todas elas)
      const doAno = {}, doTr = {};
      const poe = (m, k, d) => { const v = m[k]; if (!v) m[k] = [d, d]; else { if (d < v[0]) v[0] = d; if (d > v[1]) v[1] = d; } };
      for (const o of a.os) {
        const ds = o.datas.filter(Boolean);
        if (o.data) ds.push(o.data);
        for (const d of ds) {
          poe(doAno, o.ano, d);
          for (const nome of String(o.tr).split(' / ')) poe(doTr, nome.trim() + '|' + o.ano, d);
        }
      }
      for (const t of a.tr) {
        const pz = t.prazo || PRAZO_PADRAO[t.cls] || 4;
        t.prazo = pz;
        t.venc = t.ult ? somaAnos(t.ult.slice(0, 10), pz) : '';
        t.sitV = sitDe(t.venc);
        if (!t.pec.length) { F.sitTot[SIT.indexOf(t.sitV)] += t.m; continue; }
        for (const pc of t.pec) {
          const y = pc.anos[0];
          if (!y) { pc.data = pc.dataMax = pc.vence = pc.venceMax = ''; pc.sit = 'sem'; pc.est = false; }
          else {
            // (a OS do trecho no ano; sem ela, a última limpeza do trecho, se for do ano; as OS do alimentador no ano; o
            // 1º de janeiro do ano. Mais de uma data possível: a mais antiga, pc.est, e o balão diz o intervalo)
            const u = t.ult && +t.ult.slice(0, 4) === y ? t.ult.slice(0, 10) : '';
            const r = (pc.dia ? [pc.dia, pc.dia] : null) || doTr[t.nome + '|' + y] || (u ? [u, u] : null) || doAno[y] || [`${y}-01-01`, `${y}-12-31`];
            pc.data = r[0]; pc.dataMax = r[1];
            pc.est = r[0] !== r[1];
            pc.vence = somaAnos(pc.data, pz); pc.venceMax = somaAnos(pc.dataMax, pz);
            pc.sit = sitDe(pc.vence); pc.sitMax = sitDe(pc.venceMax);
          }
          F.sitTot[SIT.indexOf(pc.sit)] += pc.m;
        }
      }
    }
  }
  let F = null, fxP = null;
  // (cache 'no-cache': o faixa.txt é refeito pelo gerador sem que o ?v= da página mude; confere com o servidor, 304 se igual)
  const carregaFaixa = () => fxP || (fxP = fetch(`${RAIZ}dados/redes/faixa.txt${FAIXA_V ? '?v=' + encodeURIComponent(FAIXA_V) : ''}`, { cache: 'no-cache' })
    .then(r => { if (!r.ok) throw new Error('faixa.txt ' + r.status); return r.text(); })
    .then(t => (F = decodificaFaixa(t)).als)
    .catch(e => { fxP = null; throw e; }));

  // dados/redes/inspecao.txt, executadas.txt e manutencao.txt (scripts/gera_trechos.py, camadas_txt: os de visao-tocantins.js)
  // e nae.txt (nae_txt), lidos fora da linha principal (um worker baixa e lê; a página só recebe o resultado):
  //   inspecao   → {anos, als: [{cod, ps: [{anos (do mais recente), m, ls}]}]}
  //   nae        → {meses, oc, t12, t3, sem, als: [{cod, tr: [{nome, cls, n, n3, m, ls, pt}]}]}
  //   executadas → {anos, cods, la, lo, al, ini, ys, ns}: os ativos (ponto e alimentador) e os serviços de cada um por ano
  //                (de ini[i] a ini[i+1]; ano -1 NAE DEOP, 0 sem data)
  //   manutencao → {cods, la, lo, al, ns}: os postes e as OS de cada um por situação (4 por poste, na ordem de MN_SIT)
  function leCamada(tipo, txt) {
    let esc = tipo === 'executadas' || tipo === 'manutencao' ? 1e5 : 1e4;   // (o cabeçalho pode declarar outra: "prec")
    let la = 0, lo = 0, al = null, cab = {};
    const pontos = s => {
      const out = [], n = s.length;
      let i = 0;
      while (i < n) {
        let v = 0, sh = 0, b;
        do { b = s.charCodeAt(i++) - 63; v |= (b & 31) << sh; sh += 5; } while (b >= 32);
        la += v & 1 ? ~(v >> 1) : v >> 1;
        v = 0; sh = 0;
        do { b = s.charCodeAt(i++) - 63; v |= (b & 31) << sh; sh += 5; } while (b >= 32);
        lo += v & 1 ? ~(v >> 1) : v >> 1;
        out.push([la / esc, lo / esc]);
      }
      return out;
    };
    const linhas = g => { const ls = []; for (const x of (g || '').split(' ')) if (x) { const q = pontos(x); if (q.length > 1) ls.push(q); } return ls; };
    const als = [], cods = [], pla = [], plo = [], pal = [], ini = [0], ys = [], ns = [];
    for (const ln of txt.split('\n')) {
      if (!ln) continue;
      if (ln[0] === '#') { try { cab = JSON.parse(ln.slice(1)); if (+cab.prec) esc = +cab.prec; } catch (e) { /* cabeçalho estranho */ } continue; }
      const c = ln.split('\t');
      if (c[0] === 'A') { als.push(al = { cod: c[1], ps: [], tr: [] }); cods.push(c[1]); }
      else if (!al) continue;
      else if (c[0] === 'I') al.ps.push({ anos: c[1] ? c[1].split(',').map(Number) : [], m: +c[2] || 0, ls: linhas(c[3]), al: al.cod });
      else if (c[0] === 'T') {
        const g = c[6] || '', t = { nome: c[1], cls: c[2], n: +c[3] || 0, n3: +c[4] || 0, m: +c[5] || 0, ls: [], pt: null, al: al.cod };
        if (g[0] === '!') t.pt = pontos(g.slice(1))[0] || null; else t.ls = linhas(g);
        al.tr.push(t);
      } else if (c[0] === 'E' || c[0] === 'M') {
        const q = pontos(c[1] || ''), cs = (c[2] || '').split(' '), ia = cods.length - 1;
        q.forEach((p, i) => {
          pla.push(p[0]); plo.push(p[1]); pal.push(ia);
          if (c[0] === 'M') { const n = (cs[i] || '').split(',').map(Number); for (let j = 0; j < 4; j++) ns.push(n[j] || 0); return; }
          for (const t of (cs[i] || '').split(',')) {
            if (!t) continue;
            const [y, n] = t.split(':');
            ys.push(y === 'd' ? -1 : y === 'z' ? 0 : 2000 + +y); ns.push(n ? +n : 1);
          }
          ini.push(ys.length);
        });
      }
    }
    if (tipo === 'executadas' || tipo === 'manutencao') {
      const d = { anos: cab.anos || [], cods, la: Float64Array.from(pla), lo: Float64Array.from(plo), al: Uint16Array.from(pal), ns: Uint16Array.from(ns) };
      if (tipo === 'executadas') { d.ini = Uint32Array.from(ini); d.ys = Int16Array.from(ys); }
      return { d, tr: Object.values(d).filter(x => x && x.buffer).map(x => x.buffer) };
    }
    if (tipo === 'inspecao') return { d: { anos: cab.anos || [], als: als.filter(a => a.ps.length).map(a => ({ cod: a.cod, ps: a.ps })) } };
    return { d: { meses: cab.meses || [], oc: cab.oc || 0, t12: cab.t12 || 0, t3: cab.t3 || 0, sem: cab.sem || 0, als: als.map(a => ({ cod: a.cod, tr: a.tr })) } };
  }
  // o leitor: um worker (sem ele, aqui mesmo); cada arquivo é baixado uma vez (sem ?v=: confere a versão com o servidor,
  // como o visao-tocantins.js)
  let leitor = null, nLe = 0;
  const lendo = new Map(), lidos = {};
  const leArq = tipo => lidos[tipo] || (lidos[tipo] = new Promise((ok, falha) => {
    const url = RAIZ + 'dados/redes/' + tipo + '.txt';
    if (!leitor && typeof Worker === 'function' && !window.__satSemLeitor) {
      try {
        const u = URL.createObjectURL(new Blob([`'use strict';\nconst leCamada = ${leCamada};\n` +
          'onmessage = async e => { const m = e.data; try { const r = await fetch(m.url, { cache: "no-cache" }); if (!r.ok) throw new Error(m.url + " " + r.status); ' +
          'const o = leCamada(m.tipo, await r.text()); postMessage({ id: m.id, d: o.d }, o.tr || []); } catch (er) { postMessage({ id: m.id, erro: String(er && er.message || er) }); } };'], { type: 'text/javascript' }));
        leitor = new Worker(u);
        URL.revokeObjectURL(u);
        leitor.onmessage = e => { const p = lendo.get(e.data.id); if (!p) return; lendo.delete(e.data.id); if (e.data.erro) p[1](new Error(e.data.erro)); else p[0](e.data.d); };
        leitor.onerror = e => { e.preventDefault(); leitor = false; lendo.forEach(p => p[1](new Error('leitor'))); lendo.clear(); };
      } catch (e) { leitor = false; }
    }
    if (leitor) { const id = ++nLe; lendo.set(id, [ok, falha]); leitor.postMessage({ id, url, tipo }); return; }
    fetch(url, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(tipo + ' ' + r.status); return r.text(); }).then(t => ok(leCamada(tipo, t).d), falha);
  }).then(d => { ERRO[tipo] = null; return d; }, e => { delete lidos[tipo]; ERRO[tipo] = 'falhou'; throw e; }));
  // focos de calor ao vivo (dados/focos/agora.json, o mesmo dos pontos da visão Queimadas do mapa dos municípios, focos.js):
  // [lat, lon, hora UTC, satélite, fonte, distância (m), alimentador, trecho, faixa (sob, 1km, 5km), FRP, município];
  // a distância escolhida na visão Queimadas (fo-dist, guardada por focos.js; padrão até 5 km)
  const FO_DIST = { sob: ['sob'], '1km': ['sob', '1km'], '5km': ['sob', '1km', '5km'] };
  const FO_DIST_TXT = { sob: 'sob a rede', '1km': 'até 1 km da rede', '5km': 'até 5 km da rede' };
  const leFocos = () => lidos.focos || (lidos.focos = fetch(RAIZ + 'dados/focos/agora.json', { cache: 'no-cache' })
    .then(r => { if (!r.ok) throw new Error('agora.json ' + r.status); return r.json(); })
    .then(a => ({ gerado: a.gerado || '', janela: a.janela_h || 84, fs: (a.focos || []).map(f => ({ la: +f[0], lo: +f[1], t: Date.parse(f[2]), sat: String(f[3] || ''),
      d: +f[5] || 0, al: f[6] || '', tr: f[7] || '', fx: f[8], mun: f[10] || '' })).filter(f => isFinite(f.t) && isFinite(f.la) && isFinite(f.lo)) }))
    .catch(e => { delete lidos.focos; throw e; }));
  const DADOS = {};                                         // o que já chegou: inspecao, nae, executadas, manutencao, focos
  const ERRO = {};
  function pedeDados(tipo) {
    if (DADOS[tipo] || ERRO[tipo] === 'lendo') return;
    ERRO[tipo] = 'lendo';
    (tipo === 'focos' ? leFocos() : leArq(tipo)).then(d => { DADOS[tipo] = d; ERRO[tipo] = null; aoChegar(tipo); })
      .catch(() => {
        ERRO[tipo] = 'falhou'; aoChegar(tipo);
        if (!pedeDados.de[tipo]) { pedeDados.de[tipo] = 1; setTimeout(() => { if (!DADOS[tipo]) pedeDados(tipo); }, 2500); }   // (uma vez: o servidor ocupado)
      });
  }

  pedeDados.de = {};
  function aoChegar(tipo) { if (tipo === 'nae') naeFx = null; if (estado === 'on') poeAviso(legenda()); pontos.pede(); if (cartaoCod) enchCartao(); }
  // liga ou desliga uma camada (a fileira, ou os testes): a visão do mapa dos municípios vai junto (ligar: a dela; desligar a
  // da visão aberta: a da última ligada que ficou, ou a NAE)
  const visId = () => { const v = vis(); return v ? v.id : 'nae'; };
  function alternaCam(id, quer) {
    if (!CAM[id]) return;
    const on = quer === undefined ? !cams.has(id) : !!quer;
    if (on === cams.has(id)) return;
    if (on) { cams.add(id); ordemCams.push(id); } else { cams.delete(id); ordemCams.splice(ordemCams.indexOf(id), 1); }
    tempos.cam = performance.now();
    const atual = visId(), nova = on ? CAM[id].vis : VIS_CAM[atual] === id ? (ordemCams.length ? CAM[ordemCams[ordemCams.length - 1]].vis : 'nae') : null;
    const A = window.ARGOS_MAPA;
    if (nova && VIS_CAM[nova] !== VIS_CAM[atual] && A && A.visao) { meuVis = true; try { A.visao(nova); } catch (e) { /* o mapa segue como estava */ } finally { meuVis = false; } }
    visVista = visId();
    aplicaCams();
  }
  function aplicaCams() {
    sincCams();
    if (!map) return;
    sincModo();
    pontos.sinc();
    if (estado === 'on') poeAviso(legenda());
  }
  // a visão do mapa dos municípios mudou (por fora, ou com o satélite fechado): aqui, só a camada dela (a NAE, a visão de
  // sempre, ao abrir não liga nada: o satélite abre com o T1 e o T2 de antes)
  function camsDaVisao(abrindo) {
    const vi = visId(), id = VIS_CAM[vi];
    visVista = vi;
    cams.clear(); ordemCams.length = 0;
    if (id && !(abrindo && id === 'nae')) { cams.add(id); ordemCams.push(id); }
  }

  // alimentadores do mapa (SE de cada um, para o balão), feito só no primeiro uso
  let als = null;
  const infoAl = cod => {
    if (!als) {
      als = new Map();
      M.muns.forEach(m => m.als.forEach(a => { if (!als.has(a.cod)) als.set(a.cod, { se: a.se }); }));
    }
    return als.get(cod) || {};
  };

  // ---------- estilo (entra no primeiro uso) ----------
  let comEstilo = false;
  function poeEstilo() {
    if (comEstilo) return;
    comEstilo = true;
    const css = document.createElement('style');
    css.textContent =
      '.mt-mapa>.st-sat{position:absolute;inset:0;z-index:4;overflow:hidden;border-radius:var(--r3,14px);background:var(--mapbg,#0f1417);' +
      'opacity:0;visibility:hidden;pointer-events:none;transition:none;transform-origin:50% 50%}' +
      '.sat-to .mt-mapa>.st-sat{visibility:visible;pointer-events:auto}' +
      '.st-sat .leaflet-container,.st-sat.leaflet-container{background:var(--mapbg,#0f1417);font:inherit;outline:0}' +
      // o nítido sem a soma de cores do Leaflet (plus-lighter): na emenda de dois quadros ela clareava uma linha; por baixo dele
      // há o fundo, então a emenda não fica escura
      '.st-sat .st-nitido img.leaflet-tile{mix-blend-mode:normal}' +
      // a lista do município aberto (busca-ativo.js) não fica por cima do satélite
      '.sat-to #ativo-res.lista-mun{visibility:hidden}' +
      // .st-sat.leaflet-container na frente: o leaflet.css entra depois deste estilo e o fundo branco dele vencia (crédito ilegível)
      '.st-sat.leaflet-container .leaflet-control-attribution{background:var(--vidro,rgba(15,20,23,.82));color:var(--vidro-fg,#f3f4f4);font:11px/1.4 var(--f-body,sans-serif);border-top-left-radius:var(--r1,6px)}' +
      '.st-linhas{transition:opacity .45s var(--ease,ease)}' +
      // os outros elementos do mapa (nomes, bandeiras, cartões) saem como no raio-X; o Tela cheia e o "Abrindo…" ficam
      '.sat-to .mt-mapa>:not(svg):not(.mt-tc):not(.st-sat):not(.st-lado):not(.st-lgs):not(.st-balao):not(.mt-abrindo):not(.st-abrindo):not(.st-alc):not(.gis-vis):not(.gis-cartao){opacity:0;pointer-events:none}' +
      // com o satélite inteiro na tela, o mapa dos municípios embaixo dele não é pintado (nada de trabalho escondido)
      '.sat-to.st-cobre .mt-mapa>svg{visibility:hidden}' +
      // trilha: a do satélite no lugar da do mapa dos municípios (mesmo desenho); a legenda some no município, como lá
      '.sat-to .mt-barra .mt-polos:not(.st-trilha){display:none!important}#mapa-to:not(.sat-to) .st-trilha{display:none!important}' +
      'html #mapa-to.sat-to:not(.st-nmun) .mt-barra .mt-regs{display:block}html #mapa-to.sat-to.st-nmun .mt-barra .mt-regs{display:none}' +
      // fechando: o mapa dos municípios pula ao nível do satélite sem as transições dele (os polos não deslizam no dissolve)
      '.st-salto .mt-polo,.st-salto .mt-polo *,.st-salto .mt-regc,.st-salto .mt-nomes2,.st-salto .mt-nomes2 *,.st-salto .mt-selos,' +
      '.st-salto .mt-selos *,.st-salto .mt-bandeiras *{transition:none!important;animation:none!important}' +
      // o canto de cima à esquerda como o do mapa do alimentador (pedido do usuário: "isso era pra tá igual na visão
      // satélite"): T1 T2 T3 (o card .classes de mapa_trechos.html) e o Fronteira ao lado; embaixo, a fileira das camadas no
      // cartão próprio (.lp-cams de lupa-painel.js); no município, o cartão dele. A legenda fica no canto de baixo à
      // esquerda (como as legendas das camadas, .ctl-lgs de extras.js)
      '.st-lado{position:absolute;left:12px;top:12px;z-index:7;display:grid;justify-items:start;gap:8px;max-width:calc(100% - 76px);pointer-events:none}' +
      '.st-lgs{position:absolute;left:12px;bottom:12px;z-index:7;display:flex;flex-direction:column;align-items:flex-start;max-width:calc(100% - 24px);pointer-events:none}' +
      '.st-lgs[hidden]{display:none}.st-lgs>*{pointer-events:auto}' +
      '.st-cls{display:flex;flex:none;gap:var(--s1,4px);padding:var(--s1,4px);background:var(--vidro,rgba(15,20,23,.82));-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);' +
      'border:1px solid var(--vidro-borda,rgba(255,255,255,.12));border-radius:var(--r2,10px);box-shadow:var(--sh-vidro,0 2px 8px rgb(0 0 0 / .35))}.st-cls[hidden]{display:none}' +
      '.st-cls button{font:600 var(--t-sm,13px)/1 var(--f-mono,monospace);padding:0 var(--s2,8px);border:0;border-radius:var(--r1,6px);background:transparent;color:var(--vidro-fg,#f3f4f4);' +
      'cursor:pointer;min-width:40px;min-height:40px;box-shadow:inset 0 -3px 0 var(--c)}' +
      '.st-cls button:hover{background:var(--vidro-hover,rgba(255,255,255,.1))}.st-cls button:focus-visible{outline:2px solid var(--foco-mapa,#fde047);outline-offset:1px}' +
      '.st-cls button[aria-pressed="false"]{opacity:.6;text-decoration:line-through;box-shadow:inset 0 -3px 0 #5a636a}' +
      '.st-cls button[aria-disabled="true"]{opacity:.35;cursor:not-allowed;box-shadow:inset 0 -3px 0 #5a636a}.st-cls button[aria-disabled="true"]:hover{background:transparent}' +
      '.st-lado[hidden]{display:none}.st-lado>*{pointer-events:auto}#mapa-to:not(.sat-to) .st-mun{display:none}' +
      // no alto: o aviso e, ao lado (embaixo, se não couber), o botão Fronteira (o card e o botão NAE do mapa do alimentador,
      // .ctl-card/.ctl-nae de extras.js: ligado, o filete colorido embaixo, nas cores dos polos; desligado, riscado)
      '.st-lado{grid-template-columns:minmax(0,auto)}.st-lado>.st-topo{display:flex;flex-wrap:wrap;align-items:flex-start;gap:8px;width:100%;pointer-events:none}.st-topo>*{pointer-events:auto}' +
      '.st-fr{display:flex;flex:none;padding:var(--s1,4px);background:var(--vidro,rgba(15,20,23,.82));-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);' +
      'border:1px solid var(--vidro-borda,rgba(255,255,255,.12));border-radius:var(--r2,10px);box-shadow:var(--sh-vidro,0 2px 8px rgb(0 0 0 / .35))}.st-fr[hidden]{display:none}' +
      '.st-fr button{display:inline-flex;align-items:center;font:600 var(--t-sm,13px)/1 var(--f-mono,monospace);padding:0 var(--s3,12px);border:0;border-radius:var(--r1,6px);' +
      'color:var(--vidro-fg,#f3f4f4);cursor:pointer;min-width:40px;min-height:40px;white-space:nowrap;background-color:transparent;' +
      'background-image:linear-gradient(90deg,var(--polo-a,#3d8fe0),var(--polo-b,#ffa438),var(--polo-c,#6cc4f2),var(--polo-d,#e07a1f));background-repeat:no-repeat;background-size:100% 3px;background-position:0 100%}' +
      '.st-fr button:hover{background-color:var(--vidro-hover,rgba(255,255,255,.1))}.st-fr button:focus-visible{outline:2px solid var(--foco-mapa,#fde047);outline-offset:1px}' +
      '.st-fr button[aria-pressed="false"]{opacity:.6;text-decoration:line-through;background-image:none;box-shadow:inset 0 -3px 0 #5a636a}' +
      '.st-fr button[aria-disabled="true"]{cursor:progress}' +
      '@media (prefers-reduced-motion:no-preference){.st-fr button{transition:background-color var(--dur,.15s) var(--ease,ease),opacity var(--dur,.15s) var(--ease,ease)}}' +
      // Fronteira desligada: o véu e os contornos (com o realce da área) fora da tela
      '.st-semfr .leaflet-st-veu-pane,.st-semfr .leaflet-st-cont-pane{display:none}' +
      '.st-aviso,.st-mun,.st-balao{color:var(--vidro-fg,#f3f4f4);background:var(--vidro,rgba(15,20,23,.82));' +
      'border:1px solid var(--vidro-borda,rgba(255,255,255,.12));box-shadow:var(--sh-vidro,0 2px 8px rgb(0 0 0 / .35));font:500 var(--t-sm,13px)/1.35 var(--f-body,sans-serif)}' +
      '.st-aviso,.st-mun{-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px)}' +
      // a legenda (no canto de baixo; a altura que sobra embaixo da coluna de cima, lgsMax): o vidro dos cartões de cima,
      // uma seção por camada (título curto, o que mostra, fichas numa grade de 2 ou 3 colunas: a cor, o nome e o número)
      '.st-aviso{--lg-mute:rgb(243 244 244 / .64);position:relative;display:block;box-sizing:border-box;width:fit-content;min-width:min(250px,100%);max-width:100%;max-height:var(--st-lgs-max,60svh);overflow:auto;' +
      'overscroll-behavior:contain;scrollbar-width:thin;padding:6px;border-radius:var(--r2,10px)}' +
      '.st-aviso[hidden],.st-mun[hidden]{display:none}' +
      '.st-leg{display:grid;gap:5px;min-width:0}.st-leg:empty{display:none}' +
      '.lg-s{display:grid;gap:2px;min-width:0}.lg-s+.lg-s{padding-top:5px;border-top:1px solid var(--vidro-borda,rgba(255,255,255,.12))}' +
      '.lg-h{display:flex;align-items:center;flex-wrap:wrap;gap:2px 8px;min-height:26px;padding:0 4px}.st-leg>.lg-s:first-child>.lg-h{padding-right:30px}' +
      '.lg-h b{font:700 11px/1.2 var(--f-body,sans-serif);letter-spacing:.08em;text-transform:uppercase}' +
      '.lg-sub{min-width:0;font:500 11.5px/1.25 var(--f-body,sans-serif);color:var(--lg-mute)}' +
      '.lg-g{display:grid;grid-template-columns:repeat(3,118px);gap:0 4px}.lg-g.c2{grid-template-columns:repeat(2,179px)}.lg-g:not(.c2) .lg-l{grid-column:span 2}' +
      '.lg-ctl{display:flex;padding:1px 4px 3px}' +
      '.st-fa{all:unset;box-sizing:border-box;display:flex;align-items:center;gap:6px;min-width:0;min-height:26px;padding:0 6px;border-radius:6px;' +
      'font:500 12.5px/1.2 var(--f-body,sans-serif);color:var(--vidro-fg,#f3f4f4);cursor:pointer}' +
      '.st-fa>span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}' +
      '.st-fa em{margin-left:auto;padding-left:4px;font:600 11px/1 var(--f-mono,monospace);font-style:normal;font-variant-numeric:tabular-nums;color:var(--lg-mute);white-space:nowrap}' +
      '.st-fa i{flex:none;display:block;width:12px;height:4px;border-radius:2px;box-shadow:0 0 0 1px rgb(0 0 0 / .6)}' +
      'button.st-fa:hover{background:var(--vidro-hover,rgba(255,255,255,.1))}' +
      '.st-fa[aria-pressed="false"]{color:var(--lg-mute)}.st-fa[aria-pressed="false"] i{opacity:.3}.st-fa[aria-pressed="false"]>span{text-decoration:line-through}' +
      '.st-semreg{cursor:default}.lg-carrega{grid-column:1/-1;color:var(--lg-mute);font-style:italic}' +
      '.st-fa i.los{width:8px;height:8px;border-radius:1px;transform:rotate(45deg);margin:0 2px;box-shadow:0 0 0 1px #fff,0 0 0 2px #0b0f14}' +
      '.st-fa i.bol{width:9px;height:9px;border-radius:50%;margin:0 1px;box-shadow:0 0 0 1.5px #fff,0 0 0 2.5px rgb(0 0 0 / .35)}' +
      '.st-fa i.selo{width:11px;height:11px;border-radius:3px;background:var(--alerta,#b91c1c);box-shadow:0 0 0 1.5px #fff}' +
      '.st-fa i.trac{background:repeating-linear-gradient(90deg,#fff 0 4px,transparent 4px 7px);box-shadow:none}' +
      '.st-fa i.pont{height:5px;background:radial-gradient(circle,#fff 2px,transparent 2.5px) 0 50%/6px 100% repeat-x;box-shadow:none}' +
      // a NAE com os ramais: caixa de marcar (a das camadas no Menu do mapa do alimentador, .ctl-l2)
      '.st-fa.st-chk[aria-pressed="false"]{color:var(--vidro-fg,#f3f4f4)}.st-fa.st-chk[aria-pressed="false"]>span{text-decoration:none}' +
      '.st-fa.st-chk::before{content:"";flex:none;display:grid;place-items:center;width:13px;height:13px;box-sizing:border-box;border:1.5px solid currentColor;border-radius:3px;font:700 10px/1 var(--f-body,sans-serif)}' +
      '.st-fa.st-chk[aria-pressed="true"]::before{content:"✓";background:var(--vidro-fg,#f3f4f4);border-color:var(--vidro-fg,#f3f4f4);color:#0b0f14}' +
      // Faixa: o seletor Por ano | Vencimento, à direita do título (o desenho da fileira das camadas, em ponto menor)
      '.st-vfx{display:inline-flex;padding:2px;gap:2px;border-radius:7px;background:rgb(255 255 255 / .08)}' +
      '.st-vfx button{all:unset;cursor:pointer;padding:4px 8px;border-radius:5px;font:600 11px/1.2 var(--f-body,sans-serif);color:var(--vidro-fg,#f3f4f4)}' +
      '.st-vfx button:hover{background:var(--vidro-hover,rgba(255,255,255,.1))}.st-vfx button[aria-pressed="true"]{background:var(--accent,#f08a5d);color:var(--on-accent,#14181b)}' +
      '.st-vfx button:focus-visible,.st-fa:focus-visible,.lg-min:focus-visible{outline:2px solid var(--foco-mapa,#fde047);outline-offset:1px}' +
      // recolher a legenda: ficam os títulos
      '.lg-min{position:absolute;top:6px;right:6px;display:grid;place-items:center;width:26px;height:26px;padding:0;border:0;border-radius:6px;background:none;color:var(--vidro-fg,#f3f4f4);cursor:pointer}' +
      '.lg-min[hidden]{display:none}.lg-min:hover{background:var(--vidro-hover,rgba(255,255,255,.1))}' +
      '#mapa-to .lg-min svg{display:block;width:14px;height:14px;min-height:0;max-height:none;max-width:none;margin:0;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round;transition:transform .15s}' +
      '.lg-fechada .lg-min svg{transform:rotate(180deg)}.lg-fechada .lg-g{display:none}.lg-fechada .lg-s+.lg-s{padding-top:3px}' +
      '@media (pointer:coarse){.st-fa{min-height:30px}.lg-min{width:32px;height:32px;top:3px;right:3px}.st-vfx button{padding:7px 9px}}' +
      '.st-cams{display:flex;gap:2px;max-width:100%;padding:2px;overflow-x:auto;scrollbar-width:none;background:var(--vidro,rgba(15,20,23,.82));-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);' +
      'border:1px solid var(--vidro-borda,rgba(255,255,255,.12));border-radius:var(--r2,10px);box-shadow:var(--sh-vidro,0 2px 8px rgb(0 0 0 / .35))}.st-cams[hidden]{display:none}' +
      '.st-cams button{flex:none;min-height:36px;padding:0 10px;border:0;border-radius:8px;background:none;color:var(--vidro-fg,#f3f4f4);font:600 var(--t-xs,12px)/1 var(--f-body,sans-serif);white-space:nowrap;cursor:pointer}' +
      '@media (pointer:coarse){.st-cams button{min-height:40px;min-width:40px}}' +
      '.st-cams button:hover{background:var(--vidro-hover,rgba(255,255,255,.1))}.st-cams button:focus-visible{outline:2px solid var(--foco-mapa,#fde047);outline-offset:-2px}' +
      '.st-cams button[aria-pressed=true]{background:var(--accent,#f08a5d);color:var(--on-accent,#14181b)}' +
      '.st-cams .st-cc{display:none}@media (max-width:540px){.st-cams{gap:0}.st-cams button{padding:0 5px}.st-cams .st-cl{display:none}.st-cams .st-cc{display:inline}}' +
      // (no celular a coluna para antes do Tela cheia: a fileira inteira cabe com o nome um pouco menor)
      '@media (max-width:420px){.st-cams button{padding:0 4px;font-size:11px}}' +
      '.st-os{position:relative;display:inline-flex;align-items:baseline;gap:6px;transform:translate(-50%,-140%);white-space:nowrap;pointer-events:none;' +
      'font:700 12.5px/1 var(--f-mono,monospace);color:#111;background:var(--c);padding:5px 8px;border-radius:6px;border:2px solid #0b0f14;box-shadow:0 2px 6px #0008}' +
      '.st-os::after{content:"";position:absolute;left:50%;bottom:-8px;margin-left:-6px;border:6px solid transparent;border-top-color:#0b0f14;border-bottom:0}' +
      '.st-os small{font:600 11px var(--f-body,sans-serif);opacity:.8}' +
      '.st-os em{font:700 11px var(--f-body,sans-serif);font-style:normal;background:#0b0f14;color:#fff;padding:2px 5px;border-radius:4px;margin:-2px 0 -2px -4px}' +
      '.st-trn{display:inline-block;transform:translate(-50%,-50%);white-space:nowrap;pointer-events:none;padding:2px 5px;border-radius:4px;' +
      'background:rgb(11 15 20 / .72);color:#f3f4f4;font:600 11px/1.2 var(--f-mono,monospace)}.st-trn small{font:500 10px var(--f-body,sans-serif);opacity:.75;margin-left:4px}' +
      '@media (max-width:640px){.st-os{font-size:11px;padding:4px 6px;gap:4px}.st-os small,.st-os em{font-size:10px}}' +
      '.st-balao .st-fx-t{display:flex;align-items:center;gap:6px;color:var(--cartao-fg,#f2f3f2)}.st-balao .st-fx-t i{flex:none;width:10px;height:10px;border-radius:50%;box-shadow:0 0 0 1px rgb(0 0 0 / .5)}' +
      // cartão do município aberto (o nome, o resumo, o link da página e a lista dos alimentadores)
      '.st-mun{display:grid;gap:5px;width:300px;max-width:100%;padding:11px 12px 12px;border-radius:var(--r2,10px)}' +
      '.st-mun-h{display:flex;align-items:center;gap:12px}.st-mun-h b{font:700 var(--t-xl,20px)/1.1 var(--f-display,sans-serif);letter-spacing:.01em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}' +
      '.st-mun small{font:400 var(--t-xs,12px)/1.35 var(--f-body,sans-serif);color:var(--cartao-mute,#a9b2b8)}' +
      '.st-sel{margin-left:auto;flex:none;padding:2px 7px;border-radius:5px;background:var(--selo,#b8431f);color:#fff;font:700 var(--t-xs,12px)/1.2 var(--f-mono,monospace);font-style:normal;font-variant-numeric:tabular-nums}' +
      '.st-mun-x{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;margin-top:3px}' +
      '.st-mun-p{display:inline-flex;align-items:center;min-height:32px;padding:0 2px;color:var(--cartao-mute,#a9b2b8);font:500 var(--t-xs,12px)/1 var(--f-body,sans-serif);' +
      'text-decoration:underline;text-underline-offset:2px;white-space:nowrap}.st-mun-p:hover{color:var(--vidro-fg,#f3f4f4)}' +
      '.st-sat a:focus-visible,.st-lado :focus-visible,.st-lgs :focus-visible{outline:2px solid var(--foco-mapa,#fde047);outline-offset:2px}' +
      // dica do mouse: o "cartão preto" do mapa dos municípios
      '.st-balao{position:absolute;z-index:8;display:grid;gap:1px;padding:8px 11px 9px;border-radius:var(--r1,6px);pointer-events:none;white-space:nowrap;' +
      'background:var(--cartao,#111314);color:var(--cartao-fg,#f2f3f2);border-color:var(--cartao-borda,rgba(255,255,255,.16));box-shadow:0 10px 24px -8px rgb(0 0 0 / .6)}' +
      '.st-balao[hidden]{display:none}.st-balao .h{display:flex;align-items:center;gap:12px}' +
      '.st-balao .h i{margin-left:auto;padding:2px 6px;border-radius:5px;background:var(--selo,#b8431f);color:#fff;font:700 var(--t-xs,12px)/1.2 var(--f-mono,monospace);font-style:normal;font-variant-numeric:tabular-nums}' +
      '.st-balao b{font:600 var(--t-md,14px)/1.2 var(--f-body,sans-serif)}.st-balao b.cod{font:600 var(--t-sm,13px)/1.2 var(--f-mono,monospace)}' +
      '.st-balao small{display:block;margin-top:3px;font:400 var(--t-xs,12px)/1.35 var(--f-body,sans-serif);color:var(--cartao-mute,#a9b2b8)}' +
      '.st-balao small.c{margin-top:6px;padding-top:6px;border-top:1px solid var(--cartao-borda,rgba(255,255,255,.16));color:var(--cartao-fg,#f2f3f2);opacity:.75}' +
      // o ponto marcado pela busca (ponto(): OS, UC ou ativo sem a base GIS): o pino e, em cima, o nome
      '.st-pino{background:none;border:0}.st-pino i{position:absolute;left:-7px;top:-7px;width:14px;height:14px;border-radius:50%;background:var(--accent,#f08a5d);' +
      'box-shadow:0 0 0 2px #fff,0 0 0 4px rgb(0 0 0 / .45);animation:st-pulsa 1.6s ease-out infinite}' +
      '.st-pino-c{position:absolute;left:0;bottom:14px;transform:translateX(-50%);display:grid;gap:1px;padding:6px 10px;border-radius:var(--r1,6px);white-space:nowrap;cursor:pointer;' +
      'background:var(--cartao,#111314);color:var(--cartao-fg,#f2f3f2);border:1px solid var(--cartao-borda,rgba(255,255,255,.16));box-shadow:0 8px 20px -8px rgb(0 0 0 / .6)}' +
      '.st-pino-c b{font:600 var(--t-sm,13px)/1.2 var(--f-mono,monospace)}.st-pino-c small{font:400 var(--t-xs,12px)/1.3 var(--f-body,sans-serif);color:var(--cartao-mute,#a9b2b8)}' +
      '@keyframes st-pulsa{0%{box-shadow:0 0 0 2px #fff,0 0 0 4px rgb(0 0 0 / .45),0 0 0 4px rgb(240 138 93 / .6)}100%{box-shadow:0 0 0 2px #fff,0 0 0 4px rgb(0 0 0 / .45),0 0 0 18px rgb(240 138 93 / 0)}}' +
      '@media (prefers-reduced-motion:reduce){.st-pino i{animation:none}}' +
      // a linha não abre nada ao clicar (só o balão): sem a mãozinha do Leaflet em cima dela
      '.st-sat .leaflet-st-linhas-pane .leaflet-interactive{cursor:inherit}' +
      // bandeirinhas (regionais no Tocantins, polos na regional) e nomes dos municípios (polo): o desenho do mapa dos municípios
      '.st-mk{background:none;border:0}.st-band{position:absolute;left:0;top:0;width:0;height:0}' +
      '.st-card{position:absolute;display:grid;justify-items:center;gap:2px;margin:0;padding:5px 12px 6px;border:1px solid var(--cartao-borda,rgba(255,255,255,.16));' +
      'border-radius:var(--r2,10px);background:var(--cartao,#111314);color:var(--cartao-fg,#f2f3f2);box-shadow:0 8px 20px -8px rgb(0 0 0 / .55);font:inherit;' +
      'white-space:nowrap;cursor:pointer;pointer-events:auto;animation:mt-surge .3s ease-out}' +
      '.st-card b{font:700 var(--t-sm,13px)/1.1 var(--f-body,sans-serif);letter-spacing:.08em;text-transform:uppercase;color:var(--cartao-fg,#f2f3f2)}' +
      '.st-card i{font:700 var(--t-xs,12px)/1.2 var(--f-mono,monospace);font-style:normal;padding:2px 7px;border-radius:5px;background:var(--selo,#b8431f);color:#fff;font-variant-numeric:tabular-nums}' +
      '.st-card:hover{border-color:var(--selo,#b8431f);background:var(--cartao-2,#1c2124)}.st-card:focus-visible{outline:2px solid var(--foco-mapa,#fde047);outline-offset:2px}' +
      '.st-card.st-pc{gap:4px;padding:6px 12px 7px;box-shadow:inset 0 -3px 0 var(--c),0 8px 20px -8px rgb(0 0 0 / .55)}.st-card.st-pc:hover{border-color:var(--c)}' +
      '.st-sat .mt-fio,.st-sat .mt-pino,.st-sat .mt-mn{pointer-events:none}' +
      '@media (max-width:860px){.st-card{padding:4px 9px 5px;gap:3px}.st-card.st-pc{padding:4px 9px 5px;gap:3px}.st-card b{font-size:10.5px;letter-spacing:.06em}.st-card i{font-size:9.5px;padding:1px 5px}}' +
      '.sem-nae .st-card i,.sem-nae .st-sat .mt-mn i,.sem-nae .st-balao .h i,.sem-nae .st-lado .st-sel{display:none}' +
      // celular: a coluna de cima para antes do Tela cheia (a fileira das camadas vai até a beira); a legenda na largura
      // toda, acima do Satélite | Ruas (que no celular fica embaixo à esquerda)
      '@media (max-width:640px){.st-lado{left:8px;top:8px;gap:6px;max-width:calc(100% - 16px)}.st-lado>.st-topo,.st-lado>.st-olho{max-width:calc(100% - 48px)}' +
      '.st-lgs{left:8px;right:8px;bottom:58px;max-width:none}.st-aviso{width:100%}.lg-g{grid-template-columns:repeat(3,minmax(0,1fr))}.lg-g.c2{grid-template-columns:repeat(2,minmax(0,1fr))}' +
      '.st-mun{width:auto;padding:9px 10px 10px;gap:4px}.st-mun-h b{font-size:var(--t-lg,17px)}.st-mun .st-mun-pr{display:none}' +
      '.st-sat.leaflet-container .leaflet-control-attribution{font-size:9px}}' +
      '@media (prefers-reduced-motion:reduce){.st-card,.st-sat .mt-mn,.st-sat .mt-fio,.st-sat .mt-pino{animation:none}.lg-min svg{transition:none}}';
    document.head.append(css);
  }

  // ---------- telas: coluna (aviso e município), balão e trilha ----------
  let lado = null, lgs = null, clsCard = null, aviso = null, legEl = null, camsEl = null, cartaoMun = null, balao = null, trilha = null, frCard = null, frBt = null, olhoEl = null;
  let t3On = true;                                           // o botão T3 (o desenho do T3 é de rede-t3.js: evento 'argos-cls')
  function poeLado() {
    if (lado) return;
    lado = document.createElement('div');
    lado.className = 'st-lado';
    lado.hidden = true;
    // a 1ª linha da coluna: o olho da busca (o #ativo de busca-ativo.js, que vem para cá com o satélite: pedido do usuário,
    // "joga o olho do ARGOS pra dentro dele") e, com a Fronteira, a trilha Tocantins › Regional › Polo › Município
    olhoEl = document.createElement('div');
    olhoEl.className = 'st-olho';
    // Voltar (pedido do usuário: "um botãozinho de voltar do lado esquerdo do olho"): o desenho do olho; um passo atrás de
    // cada vez (voltar(): o mapa do alimentador, o cartão, o ponto da busca, o nível do mapa; no estado, sai da tela cheia)
    poeAlcEstilo();
    const bVolta = document.createElement('button');
    bVolta.type = 'button';
    bVolta.className = 'st-volta';
    bVolta.title = 'Voltar (Esc)';
    bVolta.setAttribute('aria-label', 'Voltar');
    bVolta.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5M11 18l-6-6 6-6"/></svg>';
    bVolta.addEventListener('click', () => { if (!voltar()) bVolta.blur(); });
    olhoEl.append(bVolta);
    lgs = document.createElement('div');
    lgs.className = 'st-lgs';
    lgs.hidden = true;
    aviso = document.createElement('div');
    aviso.className = 'st-aviso';
    // T1 T2 T3 (os botões de classe do mapa do alimentador: ligam e desligam a classe das linhas em todas as camadas). O T3
    // (os ramais) é desenhado por rede-t3.js: o botão só diz (evento 'argos-cls' {c: 'T3', on}); começa ligado
    clsCard = document.createElement('div');
    clsCard.className = 'st-cls';
    clsCard.setAttribute('role', 'group');
    clsCard.setAttribute('aria-label', 'Classes das linhas');
    clsCard.hidden = true;
    clsCard.innerHTML = ['T1', 'T2', 'T3'].map(c => `<button type="button" data-c="${c}" aria-pressed="true" style="--c:${COR[c]}" title="Mostrar ou esconder o ${c}${c === 'T3' ? ' (os ramais)' : ''}">${c}</button>`).join('');
    clsCard.addEventListener('click', e => {
      const b = e.target.closest('button[data-c]');
      if (!b || estado !== 'on') return;
      const c = b.dataset.c;
      if (c === 'T3') {
        t3On = !t3On;
        b.setAttribute('aria-pressed', String(t3On));
        document.dispatchEvent(new CustomEvent('argos-cls', { detail: { c: 'T3', on: t3On } }));
        poeAviso(legenda());                               // (o cartão Rede diz as classes ligadas)
        return;
      }
      if (clsOff.has(c)) clsOff.delete(c); else clsOff.add(c);
      b.setAttribute('aria-pressed', String(!clsOff.has(c)));
      realca(null);
      estilizaLinhas();
      pontos.pede();
      poeAviso(legenda());
    });
    // a fileira das camadas (no cartão dela, embaixo do T1 T2 T3; aparece com o mapa pronto)
    camsEl = document.createElement('div');
    camsEl.className = 'st-cams';
    camsEl.setAttribute('role', 'group');
    camsEl.setAttribute('aria-label', 'Camadas do satélite');
    camsEl.hidden = true;
    camsEl.innerHTML = CAMS.map(c => `<button type="button" data-cam="${c.id}" aria-pressed="false" title="${esc(c.dica)}"${c.curto ? ` aria-label="${esc(c.nome)}"` : ''}>` +
      (c.curto ? `<span class="st-cl">${esc(c.nome)}</span><span class="st-cc" aria-hidden="true">${esc(c.curto)}</span>` : esc(c.nome)) + '</button>').join('');
    camsEl.addEventListener('click', e => { const b = e.target.closest('button[data-cam]'); if (b && estado === 'on') alternaCam(b.dataset.cam); });
    camsEl.addEventListener('keydown', e => {                // setas andam pela fileira (Tab entra e sai dela)
      if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) return;
      const bs = [...camsEl.querySelectorAll('button')], i = bs.indexOf(document.activeElement);
      if (i < 0) return;
      e.preventDefault();
      const j = e.key === 'Home' ? 0 : e.key === 'End' ? bs.length - 1 : (i + (e.key === 'ArrowRight' ? 1 : bs.length - 1)) % bs.length;
      bs[j].focus();
    });
    legEl = document.createElement('div');
    legEl.className = 'st-leg';
    legEl.setAttribute('role', 'status');
    aviso.append(legEl);
    // recolher / mostrar as fichas da legenda (fica o título de cada seção)
    const bMin = document.createElement('button');
    bMin.type = 'button';
    bMin.className = 'lg-min';
    bMin.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';
    bMin.addEventListener('click', () => {
      legMin = !legMin;
      lsSet('st-leg-min', legMin ? '1' : '0');
      aviso.classList.toggle('lg-fechada', legMin);
      bMin.setAttribute('aria-expanded', String(!legMin));
      bMin.setAttribute('aria-label', legMin ? 'Mostrar a legenda' : 'Recolher a legenda');
      lgsMax();
    });
    aviso.append(bMin);
    // visão Limpeza: o seletor Por ano / Vencimento e, na vista Por ano, cada ano, criadas e pendentes (liga/desliga); nas
    // outras camadas, os anos e as situações (liga/desliga) e a NAE com os ramais
    legEl.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b) return;
      if (b.dataset.lgi) { notaOs = !notaOs; poeAviso(legenda()); const f = legEl.querySelector('[data-lgi]'); if (f) f.focus({ preventScroll: true }); return; }
      const tinha = document.activeElement === b;
      let foco;
      const troca1 = (S, k) => { if (S.has(k)) S.delete(k); else S.add(k); };
      if (b.dataset.ia) { troca1(inspOff, +b.dataset.ia); restilizaV(); foco = `[data-ia="${b.dataset.ia}"]`; }
      else if (b.dataset.ma) { troca1(manOff, +b.dataset.ma); pontos.pede(); foco = `[data-ma="${b.dataset.ma}"]`; }
      else if (b.dataset.ms) { troca1(mntOff, b.dataset.ms); pontos.pede(); foco = `[data-ms="${b.dataset.ms}"]`; }
      else if (b.dataset.nr) { naeRam.on = !naeRam.on; lsSet('st-nae-ram', naeRam.on ? '1' : '0'); naeFx = null; restilizaV(); pontos.pede(); foco = '[data-nr]'; }
      if (foco) {
        poeAviso(legenda());
        const f = tinha && legEl.querySelector(foco);
        if (f) f.focus({ preventScroll: true });
        return;
      }
      if (b.dataset.vfx) {
        if (vistaFx === b.dataset.vfx) return;
        vistaFx = b.dataset.vfx; lsSet('st-fx-vista', vistaFx); tiraRotulos(); sincModo(); foco = `[data-vfx="${vistaFx}"]`;
      } else if (b.dataset.ano) {
        const a = +b.dataset.ano; if (anosOff.has(a)) anosOff.delete(a); else anosOff.add(a); restilizaAno(); foco = `[data-ano="${a}"]`;
      } else if (b.dataset.nx) {
        const x = b.dataset.nx; if (nexeOn.has(x)) nexeOn.delete(x); else nexeOn.add(x); restilizaAno(); foco = `[data-nx="${x}"]`;
      } else return;
      poeAviso(legenda());
      const f = tinha && legEl.querySelector(foco);
      if (f) f.focus({ preventScroll: true });
    });
    cartaoMun = document.createElement('div');
    cartaoMun.className = 'st-mun';
    cartaoMun.setAttribute('role', 'group');
    cartaoMun.hidden = true;
    // botão Fronteira (aparece com o mapa pronto; antes do satélite aberto, o clique não faz nada)
    frCard = document.createElement('div');
    frCard.className = 'st-fr';
    frCard.hidden = true;
    frCard.innerHTML = '<button type="button" class="st-fr-b" aria-pressed="false" title="Mostrar ou esconder as divisas das regionais, dos polos e dos municípios (e a navegação por elas)">Fronteira</button>';
    frBt = frCard.firstChild;
    frBt.addEventListener('click', () => { if (estado === 'on') poeFronteira(!fronteira); });
    const topo = document.createElement('div');
    topo.className = 'st-topo';
    topo.append(clsCard, frCard);
    lado.append(olhoEl, topo, camsEl, cartaoMun);
    lgs.append(aviso);
    caixa.append(lado, lgs);
  }
  // a altura da legenda: o que sobra embaixo da coluna de cima (no celular, no máximo 40% da caixa)
  function lgsMax() {
    if (!lgs || !lado) return;
    const h = caixa.clientHeight, pe = lado.hidden ? 0 : lado.offsetTop + lado.offsetHeight, base = parseFloat(getComputedStyle(lgs).bottom) || 12;
    const m = Math.max(90, h - pe - base - 10);
    lgs.style.setProperty('--st-lgs-max', Math.round(celular() ? Math.min(m, Math.max(140, h * 0.4)) : m) + 'px');
    // e a lista da busca (presa ao olho) vai até o pé do mapa
    if (olhoEl && !lado.hidden) lado.style.setProperty('--st-res-max', Math.round(Math.max(160, h - (lado.offsetTop + olhoEl.offsetTop + olhoEl.offsetHeight) - 22)) + 'px');
  }
  // o olho da busca (o form#ativo de busca-ativo.js) dentro do mapa, na 1ª linha da coluna, com o satélite; sem ele, de
  // volta à barra de cima (a do mapa dos municípios). Com o olho no mapa a barra sai (st-sembarra, site.css: a legenda das
  // visões do mapa dos municípios não vale no satélite, que tem a dele, e a trilha também está na coluna) e o mapa fica com
  // a altura toda. Quem digitava continua no campo
  function olhoNoMapa(sim) {
    poeLado();
    alvo.classList.toggle('st-sembarra', sim);
    if (sim) lado.hidden = false;
    const form = document.getElementById('ativo'), dest = sim ? olhoEl : barra;
    if (!form || !dest || (form.parentNode === dest && dest.firstElementChild === form)) return;
    const f = form.contains(document.activeElement) ? document.activeElement : null;
    dest.prepend(form);
    if (f && f.isConnected && document.activeElement !== f) f.focus({ preventScroll: true });
  }
  function sincFr() {                                       // o botão como está a escolha
    if (!frBt) return;
    frCard.hidden = !map;
    frBt.setAttribute('aria-pressed', String(fronteira));
    if (estado === 'on') frBt.removeAttribute('aria-disabled'); else frBt.setAttribute('aria-disabled', 'true');
  }
  // ---------- legenda (pedido do usuário: "compacta e bonita, no mesmo padrão dos cartões de cima") ----------
  // Um cartão de vidro no canto de baixo à esquerda, uma seção por camada ligada (a de cima é a que pinta as linhas; as
  // outras, os pontos), cada uma com o título curto (o nome da fileira das camadas), uma linha fina do que ela mostra e as
  // fichas numa grade: a cor, o nome e o número (km ou contagem do nível aberto). As fichas que são botões ligam e
  // desligam (anos, situações, criadas/pendentes); as outras só dizem. O botão no canto recolhe as fichas (fica o título;
  // a escolha fica guardada, st-leg-min). Sem camada: só a rede (os botões T1 T2 T3 lá em cima já têm as cores)
  const TECLA0 = `Esc volta um passo · ${MAC ? '⌘S' : 'Ctrl+S'} volta ao mapa dos municípios`, TECLA1 = `Esc sobe um nível · ${MAC ? '⌘S' : 'Ctrl+S'} volta ao mapa dos municípios`;
  let legMin = lsGet('st-leg-min') === null ? null : lsGet('st-leg-min') === '1';   // (sem escolha guardada: no celular começa recolhida)
  const kmC = m => (m >= 99950 ? NF0.format(Math.round(m / 1000)) : NF1.format(m / 1000));   // (km, curto: sem a casa decimal de 100 km para cima; a unidade vai no subtítulo)
  // uma ficha: {k: o data-* do botão (sem k, só diz), v, on, cor (fundo do i), cls (do i), nome, num, dica}
  const ficha = o => {
    const i = o.ic || `<i${o.cls ? ` class="${o.cls}"` : ''}${o.cor ? ` style="background:${o.cor}"` : ''} aria-hidden="true"></i>`;
    const corpo = `${i}<span>${o.nome}</span>${o.num !== undefined && o.num !== '' ? `<em>${o.num}</em>` : ''}`;
    // (nome e número que não cabem numa coluna de 118 px: a ficha ocupa duas, sem cortar o texto)
    const lg = String(o.nome).length * 7.4 + String(o.num === undefined ? '' : o.num).length * 7 + 38 > 118 ? ' lg-l' : '';
    if (!o.k) return `<span class="st-fa st-semreg${lg}"${o.dica ? ` title="${esc(o.dica)}"` : ''}>${corpo}</span>`;
    return `<button type="button" class="st-fa${lg}" data-${o.k}="${esc(o.v)}" aria-pressed="${!!o.on}" title="${esc(o.dica || 'Mostrar ou esconder')}">${corpo}</button>`;
  };
  // uma seção: título, o que mostra, um controle embaixo do título (o seletor da Faixa) e as fichas (cols: 2 colunas fixas)
  const secao = (tit, sub, fichas, ctl, cols) => `<section class="lg-s"><header class="lg-h"><b>${tit}</b>${sub ? `<span class="lg-sub">${sub}</span>` : ''}</header>` +
    (ctl ? `<div class="lg-ctl">${ctl}</div>` : '') + (fichas ? `<div class="lg-g${cols ? ' c' + cols : ''}">${fichas}</div>` : '') + '</section>';
  const carregaFicha = (tipo, nome) => `<span class="st-fa st-semreg lg-carrega">${ERRO[tipo] === 'falhou' ? `${nome} não carregou` : `carregando ${nome}…`}</span>`;
  function poeAviso(html) {
    poeLado();
    if (legMin === null) legMin = celular();
    legEl.innerHTML = html;
    aviso.hidden = !html;
    lgs.hidden = !html;
    aviso.classList.toggle('lg-fechada', legMin);
    aviso.title = niv.reg ? TECLA1 : TECLA0;
    const bm = aviso.querySelector(':scope > .lg-min');
    if (bm) { bm.setAttribute('aria-expanded', String(!legMin)); bm.setAttribute('aria-label', legMin ? 'Mostrar a legenda' : 'Recolher a legenda'); bm.hidden = !legEl.querySelector('.lg-g'); }
    sincFr();
    sincCams();
    lado.hidden = false;
    lgsMax();
  }
  const avisoSimples = txt => secao('Satélite', esc(txt));
  let camsDitas = null;
  function sincCams() {                                     // a fileira como estão as camadas
    avisaCams();
    if (!camsEl) return;
    camsEl.hidden = clsCard.hidden = !map || (estado !== 'on' && estado !== 'abrindo');
    clsCard.querySelectorAll('button[data-c]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.c === 'T3' ? t3On : !clsOff.has(b.dataset.c))));
    camsEl.querySelectorAll('button[data-cam]').forEach(b => b.setAttribute('aria-pressed', String(cams.has(b.dataset.cam))));
  }
  // as camadas mudaram: o evento 'argos-sat-cams' {cams} (uma vez por mudança, na ordem da fileira)
  function avisaCams() {
    const l = CAMS.map(c => c.id).filter(id => cams.has(id)), k = l.join(',');
    if (k === camsDitas) return;
    camsDitas = k;
    document.dispatchEvent(new CustomEvent('argos-sat-cams', { detail: { cams: l } }));
  }
  // km de cada situação da faixa (na ordem de SIT) no nível aberto: a soma dos municípios dele (no Tocantins, todos)
  // (a situação é a de cada pedaço, sitPedacos: no estado, a soma pronta; num nível, a soma dos municípios dele, com cada
  // pedaço repartido pelos municípios por onde passa, sitMun)
  function kmFaixa() {
    const t = [0, 0, 0, 0];
    if (!F || !F.sitTot) return t;
    const a = areaDe(niv);
    if (!a) return F.sitTot.slice();
    const S = sitMun(), cods = a.tipo === 'mun' ? [a.m.cod] : a.ms.map(m => m.cod);
    for (const c of cods) { const v = S[c]; if (v) for (let i = 0; i < 4; i++) t[i] += v[i]; }
    return t;
  }
  // m de cada situação por município: cada segmento de cada pedaço vai ao município do meio dele (munEm; o último achado é
  // testado primeiro), na proporção do comprimento (o total do pedaço é o m dele). Feito uma vez, na 1ª vez que um nível
  // pede (precisa da divisão D)
  function sitMun() {
    if (F.sitMunC) return F.sitMunC;
    const S = {}, cosLat = Math.cos(-10 * Math.PI / 180);
    let ult = null;
    const mun = (la, lo) => {
      const x = PA * lo + PB, y = PC * la + PD;
      if (ult && dentro(D.mun[ult.cod], x, y)) return ult;
      const m = munEm(L.latLng(la, lo));
      if (m) ult = m;
      return m;
    };
    const poe = (cod, i, m) => { const v = S[cod] || (S[cod] = [0, 0, 0, 0]); v[i] += m; };
    const reparte = (ls, i, total) => {
      const por = new Map();
      let soma = 0;
      for (const l of ls) for (let j = 1; j < l.length; j++) {
        const a = l[j - 1], b = l[j], d = Math.hypot((b[0] - a[0]), (b[1] - a[1]) * cosLat);
        if (!d) continue;
        const m = mun((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
        if (!m) continue;
        por.set(m.cod, (por.get(m.cod) || 0) + d); soma += d;
      }
      if (soma) por.forEach((d, cod) => poe(cod, i, total * d / soma));
    };
    for (const a of F.als) for (const t of a.tr) {
      if (!t.pec.length) {
        const i = SIT.indexOf(t.sitV);
        if (t.ls.length) reparte(t.ls, i, t.m); else if (t.pt) { const m = mun(t.pt[0], t.pt[1]); if (m) poe(m.cod, i, t.m); }
        continue;
      }
      for (const pc of t.pec) reparte(pc.ls, SIT.indexOf(pc.sit), pc.m);
    }
    return (F.sitMunC = S);
  }
  // vista Por ano: m de cada ano (o mais recente de cada vão), sem registro, criadas (c) e pendentes (p) no nível aberto
  function kmAno() {
    const t = {};
    if (!F) return t;
    const a = areaDe(niv), cods = !a ? Object.keys(F.ano) : a.tipo === 'mun' ? [a.m.cod] : a.ms.map(m => m.cod);
    for (const c of cods) { const v = F.ano[c]; if (v) for (const k in v) t[k] = (t[k] || 0) + v[k]; }
    return t;
  }
  const seletorFx = () => `<span class="st-vfx" role="group" aria-label="Vista da limpeza de faixa">` +
    `<button type="button" data-vfx="ano" aria-pressed="${vistaFx === 'ano'}" title="Cada vão pelo ano da limpeza mais recente">Por ano</button>` +
    `<button type="button" data-vfx="sit" aria-pressed="${vistaFx === 'sit'}" title="Cada vão pela situação: última limpeza + prazo da classe (T1 3 anos, T2 4 anos)">Vencimento</button></span>`;
  // as seções da legenda de cada camada ligada: a de cima é a que pinta as linhas (dono); as outras, os pontos
  function legenda() {
    const d = dono();
    let h = d === 'faixa' ? legFaixa() : d === 'insp' ? legInsp() : d === 'nae' ? legNae() : legRede(d === 'neutro');
    if (cams.has('faixa')) h += legOs();
    if (d === 'faixa' && cams.has('insp')) h += legInsp(true);
    if (d !== 'nae' && cams.has('nae')) h += legNae(true);
    if (cams.has('imn')) h += legMnt();
    if (cams.has('man')) h += legMan();
    if (cams.has('fogo')) h += legFogo();
    return h;
  }
  const SIT_CURTO = { dia: 'Em dia', vence: 'Vence em 1 ano', vencida: 'Vencida', sem: 'Sem registro' };
  const MN_CURTO = { venc: 'Vencidas', pend: 'No prazo', fora: 'Exec. fora do prazo', exec: 'Exec. no prazo' };
  const naoCarregou = nome => `<span class="st-fa st-semreg lg-carrega">${nome} não carregou</span>`;
  function legFaixa() {
    if (vistaFx === 'ano') {
      const pronta = ativo === conjA && F, k = kmAno(), sub = 'km de T1/T2 pelo ano da última limpeza' + onde();
      if (!pronta) return secao('Faixa', sub, conjA.erro ? naoCarregou('a limpeza de faixa') : carregaFicha('', 'a limpeza de faixa'), seletorFx());
      const anos = F.anos.filter(a => k[a] > 0);
      return secao('Faixa', sub,
        anos.map(a => ficha({ k: 'ano', v: a, on: !anosOff.has(a), cor: corAno(a), nome: a, num: kmC(k[a]), dica: `Mostrar ou esconder o que foi limpo em ${a}` })).join('') +
        ficha({ cor: FUNDOCOR, nome: 'Sem registro', num: kmC(k.sem || 0), dica: 'Vãos sem limpeza registrada (pendentes)' }) +
        [['c', 'Criadas', 'trac'], ['p', 'Pendentes', 'pont']].filter(([x]) => k[x] > 0).map(([x, nome, cls]) =>
          ficha({ k: 'nx', v: x, on: nexeOn.has(x), cls, nome, num: kmC(k[x]), dica: `Mostrar ou esconder o traço das OS ${nome.toLowerCase()}` })).join(''),
        seletorFx());
    }
    const pronta = ativo === conjF && F, k = kmFaixa();
    const sub = 'km de T1/T2 · ' + (F && F.hoje ? 'situação em ' + dataBr(F.hoje) : 'situação') + onde();
    if (!pronta) return secao('Faixa', sub, conjF.erro ? naoCarregou('a limpeza de faixa') : carregaFicha('', 'a limpeza de faixa'), seletorFx());
    return secao('Faixa', sub, SIT_LEG.map(x => ficha({ cor: SIT_COR[x], nome: SIT_CURTO[x], num: kmC(k[SIT.indexOf(x)]), dica: SIT_NOME[x] })).join(''), seletorFx(), 2);
  }
  // OS de limpeza de faixa (os quadradinhos de perto) e o "i" com a regra do que conta como OS de faixa
  let notaOs = false, osZq = null;
  function legOs() {
    const R = OSF && OSF.regra, i = '<button type="button" class="lg-i" data-lgi="1" aria-expanded="' + notaOs + '" title="Que OS entram aqui">i</button>';
    const nota = `<p class="lg-nota"${notaOs ? '' : ' hidden'}>Só OS de limpeza de faixa (esquema MC - LIMPEZA DE FAIXA RD/LD, não canceladas). ` +
      'Saem as de descrição padrão de inspeção ("VEGETAÇÃO > LIMPEZA DE FAIXA > …")' + (R ? ` (${NF0.format(R.insp)})` : '') + '. Contam as que trazem km + ativo início e fim' +
      (R ? ` (${NF0.format(R.km)})` : '') + ' ou "até o final do ramal"' + (R ? ` (${NF0.format(R.ramal)})` : '') +
      '. Quem criou a OS não consta na OS_STATUS (sem o duplo check por nome): as demais seguem a premissa anterior (esquema de faixa)' + (R ? ` (${NF0.format(R.prem)}, marcadas "premissa")` : '') +
      `. Executadas desde 2022 e todas as abertas.${OSF && OSF.gerado ? ' Gerado em ' + esc(OSF.gerado) + '.' : ''}</p>`;
    if (!map || map.getZoom() < Z_OS) return secao('OS de faixa ' + i, `aproxime para ver as OS (executadas e abertas)`, nota);
    if (!OSF) return secao('OS de faixa ' + i, 'no ponto de início de cada OS', ERRO.osf === 'falhou' ? naoCarregou('as OS de faixa') : carregaFicha('', 'as OS de faixa') + nota);
    let ex = 0, ab = 0;
    const b = map.getBounds();
    for (const o of OSF.os) if (o.ll && b.contains(o.ll)) { if (o.aberta) ab++; else ex++; }
    return secao('OS de faixa ' + i, 'no ponto de início · nesta vista', ficha({ cls: 'osq', cor: corAno(new Date().getFullYear()), nome: 'Executadas', num: NF0.format(ex), dica: 'Na cor do ano da execução' }) +
      ficha({ cls: 'osa', nome: 'Abertas', num: NF0.format(ab), dica: 'Criadas, programadas, despachadas e a reprogramar' }) + nota, '', 2);
  }
  function legRede(neutro) {
    let n = '';
    // (as classes ligadas no T1 T2 T3; o T3 é desenhado por rede-t3.js)
    const cl = ['T1', 'T2', 'T3'].filter(c => (c === 'T3' ? t3On : !clsOff.has(c))).join('/') || 'nenhuma classe ligada';
    if (!niv.reg) n = ativo === conjR && nLinhas ? `${NF0.format(nLinhas)} alimentadores · ${cl}` : 'carregando as linhas…';
    else if (escopo) n = `${nAls(escopo.size)} ${niv.mun ? 'no município' : niv.pol ? 'no polo' : 'na regional'} · ${cl}`;
    return secao('Rede', n, neutro ? ficha({ cor: FUNDOCOR, nome: 'T1 e T2', dica: 'As linhas ficam neutras com só camadas de pontos ligadas' }) : '');
  }
  // o que entra na conta da legenda: os alimentadores do nível aberto (no Tocantins, todos)
  const noEscopo = cod => !escopo || escopo.has(cod);
  const onde = () => (!niv.reg ? '' : niv.mun ? ' · no município' : niv.pol ? ' · no polo' : ' · na regional');
  function legInsp(borda) {
    const I = DADOS.inspecao, pronta = !!I && (borda ? ativoX === conjB : ativo === conjI);
    const sub = borda ? 'km · borda por baixo da Faixa' : 'km de T1/T2 pelo ano da inspeção mais recente' + onde();
    if (!pronta) return secao('Inspeção', sub, carregaFicha('inspecao', 'a inspeção'));
    const k = {};
    for (const a of I.als) if (noEscopo(a.cod)) for (const p of a.ps) if (p.anos.length) k[p.anos[0]] = (k[p.anos[0]] || 0) + p.m;
    return secao('Inspeção', sub, I.anos.filter(a => k[a] > 0).map(a => ficha({ k: 'ia', v: a, on: !inspOff.has(a), cor: inCorAno(a), nome: a, num: kmC(k[a]), dica: `Mostrar ou esconder o inspecionado em ${a}` })).join('') +
      (borda ? '' : ficha({ cor: FUNDOCOR, nome: 'Sem inspeção' })));
  }
  const mesesTxt = ms => { const M3 = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'], f = m => `${M3[+m.slice(5, 7) - 1]}/${m.slice(2, 4)}`; return ms && ms.length === 2 ? `Crítica ${f(ms[0])} a ${f(ms[1])}` : 'Crítica'; };
  function legNae(numeros) {
    const N = DADOS.nae, pronta = !!N && (numeros || ativo === conjN);
    const per = N ? mesesTxt(N.meses) : 'Crítica';
    const sub = numeros ? `número de cada trecho · ${per}` : `km de T1/T2 pela NAE do trecho · ${per}${onde()}`;
    if (!pronta) return secao('NAE', sub, carregaFicha('nae', 'a NAE'));
    const fx = faixasNae(), k = [0, 0, 0, 0, 0, 0];
    let tot = 0;
    for (const a of N.als) if (noEscopo(a.cod)) for (const t of a.tr) { const v = naeDe(t); tot += v; k[classeNae(v, fx)] += t.m; }
    const rot = i => (i === 5 ? `${fx[5]} ou mais` : fx[i + 1] - 1 > fx[i] ? `${fx[i]} a ${fx[i + 1] - 1}` : String(fx[i]));
    const total = ficha({ cls: 'selo', nome: `${NF0.format(tot)} NAE`, dica: `NAE no T1/T2${naeRam.on ? ' e nos ramais' : ''}` });
    const ram = `<button type="button" class="st-fa st-chk lg-l" data-nr="1" aria-pressed="${naeRam.on}" title="Somar no T1/T2 as NAE dos ramais (T3) que saem dele"><span>com os ramais (T3)</span></button>`;
    if (numeros) return secao('NAE', sub, total + ram);
    return secao('NAE', sub, [1, 2, 3, 4, 5].filter(i => k[i] > 0).map(i => ficha({ cor: corNae(i), nome: rot(i), num: kmC(k[i]), dica: `Trechos com ${rot(i)} NAE` })).join('') +
      ficha({ cor: FUNDOCOR, nome: 'Sem NAE', num: kmC(k[0]) }) + total + ram);
  }
  function legMan() {
    const E = DADOS.executadas;
    if (!E) return secao('Manutenção', 'serviços executados no T1/T2', carregaFicha('executadas', 'a manutenção'));
    const k = {};
    let nat = 0;
    for (let i = 0; i < E.al.length; i++) {
      if (!noEscopo(E.cods[E.al[i]])) continue;
      nat++;
      for (let j = E.ini[i]; j < E.ini[i + 1]; j++) k[E.ys[j]] = (k[E.ys[j]] || 0) + E.ns[j];
    }
    return secao('Manutenção', `serviços executados no T1/T2 · ${NF0.format(nat)} ativos`, E.anos.filter(a => k[a] > 0).map(a => ficha({ k: 'ma', v: a, on: !manOff.has(a), cls: 'los', cor: exCorAno(a),
      nome: exRot(a), num: NF0.format(k[a]), dica: `Mostrar ou esconder ${exRot(a)}` })).join(''));
  }
  function legMnt() {
    const G = DADOS.manutencao;
    if (!G) return secao('Insp→manut', 'OS geradas pela inspeção no T1/T2', carregaFicha('manutencao', 'a manutenção da inspeção'));
    const k = [0, 0, 0, 0];
    let np = 0;
    for (let i = 0; i < G.al.length; i++) { if (!noEscopo(G.cods[G.al[i]])) continue; np++; for (let j = 0; j < 4; j++) k[j] += G.ns[4 * i + j]; }
    return secao('Insp→manut', `OS geradas pela inspeção no T1/T2 · ${NF0.format(np)} postes`, MN_SIT.map((x, i) => (k[i] ? ficha({ k: 'ms', v: x, on: !mntOff.has(x), cls: 'los', cor: MN_COR[i],
      nome: MN_CURTO[x], num: NF0.format(k[i]), dica: `Mostrar ou esconder as ${MN_NOME[x].toLowerCase()}` }) : '')).join(''), '', 2);
  }
  function legFogo() {
    const Fo = DADOS.focos;
    if (!Fo) return secao('Queimadas', 'focos de calor ao vivo', carregaFicha('focos', 'os focos'));
    const k = [0, 0, 0], fs = focosVis();
    fs.forEach(f => k[f.idade]++);
    const CH = window.ARGOS_CHAMA;
    return secao('Queimadas', `focos ao vivo (${Fo.janela} h) ${FO_DIST_TXT[distFo()]}`, FO_IDADE.map((t, i) => ficha({ cls: 'bol', cor: corFo(i), ic: CH ? CH.svg(i, 15) : '', nome: t, num: NF0.format(k[i]) })).join(''));
  }

  // ---------- divisão: regionais, polos e municípios (window.MUN), feita uma vez no primeiro Ctrl+S ----------
  // cada área: anéis com os pontos do mapa dos municípios (s, inteiros, para saber o que está embaixo do mouse) e, para
  // desenhar, os mesmos simplificados (~110 m) e já projetados no Mercator do Leaflet no zoom 0 (w); a caixa (bx, nas
  // unidades do mapa dos municípios; b, em lat/lon); o ponto do nome (rot, lat/lon)
  let D = null;
  const setD = x => { D = x; };
  const svgLL = (x, y) => [(y - PD) / PC, (x - PB) / PA];
  const CORES = ['a', 'b', 'c', 'd'];
  function simplifica(p, tol) {                            // Douglas-Peucker (anel fechado: o 1º corte no ponto mais longe do 1º)
    const n = p.length;
    if (n < 6) return p;
    const t2 = tol * tol, fica = new Uint8Array(n), pilha = [[0, n - 1]];
    fica[0] = fica[n - 1] = 1;
    while (pilha.length) {
      const [a, b] = pilha.pop(), ax = p[a][0], ay = p[a][1], dx = p[b][0] - ax, dy = p[b][1] - ay, L2 = dx * dx + dy * dy;
      let mx = -1, mi = -1;
      for (let i = a + 1; i < b; i++) {
        const x = p[i][0] - ax, y = p[i][1] - ay, t = L2 ? Math.max(0, Math.min(1, (x * dx + y * dy) / L2)) : 0;
        const d2 = (x - t * dx) ** 2 + (y - t * dy) ** 2;
        if (d2 > mx) { mx = d2; mi = i; }
      }
      if (mx > t2) { fica[mi] = 1; pilha.push([a, mi], [mi, b]); }
    }
    return p.filter((_, i) => fica[i]);
  }
  // os contornos de M.regs e M.pols são trechos soltos (M x,y L x,y): encadeados, viram os anéis fechados de cada área
  function encadeia(d) {
    const segs = [], adj = new Map();
    for (const s of String(d || '').split('M')) { if (!s) continue; const p = s.split('L'); for (let i = 1; i < p.length; i++) segs.push([p[i - 1], p[i]]); }
    segs.forEach((s, i) => s.forEach(k => { let a = adj.get(k); if (!a) adj.set(k, a = []); a.push(i); }));
    const usado = new Uint8Array(segs.length), out = [];
    for (let i = 0; i < segs.length; i++) {
      if (usado[i]) continue;
      usado[i] = 1;
      const anel = [segs[i][0], segs[i][1]];
      let cur = segs[i][1];
      while (cur !== anel[0]) {
        const j = (adj.get(cur) || []).find(x => !usado[x]);
        if (j === undefined) break;
        usado[j] = 1;
        cur = segs[j][0] === cur ? segs[j][1] : segs[j][0];
        anel.push(cur);
      }
      if (anel.length > 3) out.push(anel.map(k => k.split(',').map(Number)));
    }
    return out;
  }
  const aneisD = d => String(d || '').split('M').filter(Boolean).map(s => s.replace(/Z/g, '').split('L').map(k => k.split(',').map(Number))).filter(a => a.length > 2);
  function area(aneis) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    const out = aneis.map(s => {
      s.forEach(([x, y]) => { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; });
      const q = simplifica(s, 0.12), w = new Float64Array(q.length * 2);
      q.forEach(([x, y], i) => { const pt = map.project(L.latLng(svgLL(x, y)), 0); w[2 * i] = pt.x; w[2 * i + 1] = pt.y; });
      return { s, w };
    });
    return { aneis: out, bx: [x0, y0, x1, y1], b: L.latLngBounds(svgLL(x0, y1), svgLL(x1, y0)) };
  }
  function dentro(a, x, y) {                               // ponto (unidades do mapa dos municípios) dentro da área (par/ímpar)
    const [x0, y0, x1, y1] = a.bx;
    if (x < x0 || x > x1 || y < y0 || y > y1) return false;
    let d = false;
    for (const { s: P } of a.aneis) for (let i = 0, j = P.length - 1; i < P.length; j = i++) {
      const xi = P[i][0], yi = P[i][1], xj = P[j][0], yj = P[j][1];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) d = !d;
    }
    return d;
  }
  function borda(a, x, y) {                                // distância até a borda (unidades do mapa)
    let m = Infinity;
    for (const { s: P } of a.aneis) for (let i = 1; i < P.length; i++) {
      const ax = P[i - 1][0], ay = P[i - 1][1], dx = P[i][0] - ax, dy = P[i][1] - ay, L2 = dx * dx + dy * dy;
      const t = L2 ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / L2)) : 0;
      m = Math.min(m, Math.hypot(x - ax - t * dx, y - ay - t * dy));
    }
    return m;
  }
  function pontoDentro(a, c) {                             // o ponto sugerido, se cair dentro; senão o da grade mais longe da borda
    if (c && dentro(a, c[0], c[1])) return c;
    const [x0, y0, x1, y1] = a.bx, N = 16;
    let melhor = null, md = -1;
    for (let i = 1; i < N; i++) for (let j = 1; j < N; j++) {
      const x = x0 + (x1 - x0) * i / N, y = y0 + (y1 - y0) * j / N;
      if (!dentro(a, x, y)) continue;
      const d = borda(a, x, y);
      if (d > md) { md = d; melhor = [x, y]; }
    }
    return melhor || [(x0 + x1) / 2, (y0 + y1) / 2];
  }
  const meio = ms => {                                     // município mais perto do meio do grupo (como no mapa dos municípios)
    const mx = ms.reduce((s, m) => s + m.c[0], 0) / ms.length, my = ms.reduce((s, m) => s + m.c[1], 0) / ms.length;
    return ms.reduce((a, b) => Math.hypot(b.c[0] - mx, b.c[1] - my) < Math.hypot(a.c[0] - mx, a.c[1] - my) ? b : a);
  };
  const alsDe = ms => new Set([].concat(...ms.map(m => (m.als || []).map(a => a.cod))));
  // o ponto do nome (rot), feito só quando alguém pede (nomes do polo, cartão sem lugar): no 1º Ctrl+S, a busca do ponto
  // de todas as áreas era trabalho à toa antes da animação
  const rotDe = (a, c) => { let r = null; Object.defineProperty(a, 'rot', { get: () => r || (r = svgLL(...pontoDentro(a, c()))), configurable: true }); };
  // (no 1º Ctrl+S, aos pedaços de ~8 ms: numa tarefa só, travava a página uns 100 ms no celular antes de o satélite aparecer)
  async function divisao() {
    if (!D) setD(await montaDivisao({ reg: {}, pol: {}, mun: {}, regs: [] }));
    return D;
  }
  async function montaDivisao(D) {                         // (D: a divisão em construção; a de fora só no fim)
    let t0 = performance.now();
    const respira = async () => { if (performance.now() - t0 > 8) { await new Promise(r => setTimeout(r, 0)); t0 = performance.now(); } };
    for (const m of M.muns) {
      const a = area(aneisD(m.d));
      a.tipo = 'mun'; a.nome = m.nome; a.m = m; rotDe(a, () => m.c);
      D.mun[m.cod] = a;
      await respira();
    }
    const ordem = [];                                      // polos na ordem em que aparecem (a dos grupos de mapa-municipios.js)
    M.muns.forEach(m => { if (m.polo && !ordem.includes(m.polo)) ordem.push(m.polo); });
    for (const p of ordem) {
      await respira();
      const ms = M.muns.filter(m => m.polo === p), aneis = encadeia((M.pols || {})[p]);
      const a = area(aneis.length ? aneis : [].concat(...ms.map(m => D.mun[m.cod].aneis.map(x => x.s))));
      Object.assign(a, { tipo: 'pol', nome: p, reg: ms[0].reg, ms, als: alsDe(ms), cor: 'a' });
      rotDe(a, () => meio(ms).c);
      D.pol[p] = a;
    }
    for (const r of Object.keys(M.regs || {})) {
      await respira();
      const ms = M.muns.filter(m => m.reg === r);
      if (!ms.length) continue;
      const a = area(encadeia(M.regs[r]));
      // cor de cada polo como na regional aberta do mapa dos municípios (entra): os polos na ordem do mapa, de cima para baixo
      // ou da esquerda para a direita (o eixo em que eles mais se espalham), polo-a, -b, -c, -d
      const une = (u, b) => !u ? b.slice() : [Math.min(u[0], b[0]), Math.min(u[1], b[1]), Math.max(u[2], b[2]), Math.max(u[3], b[3])];
      const ps = ordem.filter(p => D.pol[p].reg === r).map(p => {
        const b = D.pol[p].ms.reduce((u, m) => une(u, D.mun[m.cod].bx), null);
        return { p, cx: (b[0] + b[2]) / 2, cy: (b[1] + b[3]) / 2 };
      });
      const vai = k => Math.max(...ps.map(q => q[k])) - Math.min(...ps.map(q => q[k]));
      const eixo = vai('cy') >= vai('cx') ? 'cy' : 'cx';
      ps.sort((x, y) => x[eixo] - y[eixo]);
      ps.forEach((q, i) => { D.pol[q.p].cor = CORES[i % CORES.length]; });
      Object.assign(a, { tipo: 'reg', nome: r, ms, als: alsDe(ms), polos: ps.map(q => q.p) });
      rotDe(a, () => meio(ms).c);
      D.reg[r] = a;
      D.regs.push(a);
    }
    return D;
  }
  const corPolo = p => getComputedStyle(caixa).getPropertyValue('--polo-' + ((D && D.pol[p] && D.pol[p].cor) || 'a')).trim() || '#3d8fe0';
  const corCss = p => `var(--polo-${(D && D.pol[p] && D.pol[p].cor) || 'a'})`;
  function munEm(ll) {                                     // município embaixo do ponto (lat/lon)
    const x = PA * ll.lng + PB, y = PC * ll.lat + PD;
    for (const m of M.muns) if (dentro(D.mun[m.cod], x, y)) return m;
    return null;
  }

  // ---------- nível aberto ----------
  const NIV0 = { reg: null, pol: null, mun: null };
  let niv = NIV0, nivAntes = NIV0, mistura = 1, voandoN = false, escopo = null;
  function valida(n) {                                     // {reg, pol, mun} coerente com os dados (o que não bate fica de fora)
    const m = n && n.mun && porCod[n.mun];
    if (m) return { reg: m.reg, pol: m.polo, mun: m.cod };
    const p = n && n.pol && D && D.pol[n.pol];
    if (p) return { reg: p.reg, pol: p.nome, mun: null };
    const r = n && n.reg && D && D.reg[n.reg];
    return r ? { reg: r.nome, pol: null, mun: null } : NIV0;
  }
  const igual = (a, b) => (a.reg || null) === (b.reg || null) && (a.pol || null) === (b.pol || null) && (a.mun || null) === (b.mun || null);
  const areaDe = n => !n.reg ? null : n.mun ? D.mun[n.mun] : n.pol ? D.pol[n.pol] : D.reg[n.reg];
  const sobeDe = n => n.mun ? { reg: n.reg, pol: n.pol } : n.pol ? { reg: n.reg } : NIV0;

  // ---------- o mapa de satélite (criado no primeiro Ctrl+S) ----------
  let L = null, map = null, caixaSat = null, fundo = null, nitido = null, mascara = null, desenho = null, rend = null, paneL = null;
  let TO = null, limTO = null, grupos = new Map(), nLinhas = 0, sobre = null, semRede = new Set();
  // a área que o mapa dos municípios mostra agora, no tamanho da caixa: centro, zoom (o mesmo px por grau de longitude) e a
  // correção da altura (o mapa dos municípios é proporcional em graus; o satélite, Mercator)
  function vistaDoSvg() {
    const ctm = svg.getScreenCTM(), r = caixa.getBoundingClientRect();
    if (!ctm || !r.width) return null;
    const p = new DOMPoint(r.left + r.width / 2, r.top + r.height / 2).matrixTransform(ctm.inverse());
    const lat = (p.y - PD) / PC, lon = (p.x - PB) / PA;
    return { c: L.latLng(lat, lon), z: Math.log2(ctm.a * PA * 360 / 256), k: (-PC * Math.cos(lat * Math.PI / 180)) / PA };
  }
  const folga = () => (celular() ? 14 : 28);
  // o estado inteiro com folga; na tela estreita (celular), também entre os cartões de cima (olho, T1 T2 T3 | Fronteira,
  // camadas) e os de baixo (a legenda e o Satélite | Ruas), que ocupam a largura quase toda: sem isso a ponta norte
  // ficava embaixo da fileira das camadas e o sul embaixo da legenda (7,6% dos vértices T1/T2 em 390×844). Cartão ainda
  // escondido (na abertura a legenda só entra no pouso): a última medida dele, ou a altura de sempre
  const reserva = { cima: 0, baixo: 0 };
  function faixasLivres() {
    const c = caixa.getBoundingClientRect(), vis = e => e && !e.hidden && e.getClientRects().length;
    const rs = es => es.filter(vis).map(e => e.getBoundingClientRect()).filter(q => q.width && q.height);
    const cima = rs([olhoEl, clsCard, camsEl, frCard]).filter(q => q.top - c.top < c.height / 2);
    const baixo = rs([aviso, alvo.querySelector('.gis-vis')]).filter(q => q.top - c.top > c.height / 2);
    if (cima.length) reserva.cima = Math.max(...cima.map(q => q.bottom)) - c.top;
    if (baixo.length) reserva.baixo = c.bottom - Math.min(...baixo.map(q => q.top));
    return { cima: reserva.cima || 170, baixo: reserva.baixo || 64 };
  }
  function vistaDoEstado() {
    const f = folga();
    let tl = [f, f], br = [f, f];
    if (celular()) {
      const r = faixasLivres(), h = caixa.clientHeight;
      if (h - r.cima - r.baixo - 16 >= 200) { tl = [f, r.cima + 8]; br = [f, r.baixo + 8]; }
    }
    const cz = map._getBoundsCenterZoom(limTO, { paddingTopLeft: L.point(tl), paddingBottomRight: L.point(br) });
    return { c: cz.center, z: cz.zoom, k: 1 };
  }
  // retângulos (px da caixa do satélite) do que fica por cima do mapa: a coluna da esquerda, o Tela cheia e os créditos
  function ocupados() {
    const c = caixa.getBoundingClientRect(), out = [];
    [aviso, olhoEl, clsCard, camsEl, frCard, cartaoMun, caixa.querySelector('.mt-tc'), map && map.attributionControl && map.attributionControl.getContainer()].forEach(e => {
      if (!e || e.hidden || !e.getClientRects().length) return;
      const q = e.getBoundingClientRect();
      if (q.width) out.push({ left: q.left - c.left, top: q.top - c.top, right: q.right - c.left, bottom: q.bottom - c.top });
    });
    return out;
  }
  // enquadramento do nível: a área com folga, livre da coluna da esquerda (de lado ou embaixo dela, o que der o zoom maior)
  // e, na regional, com espaço em cima para as bandeirinhas dos polos
  function vistaDoNivel(n) {
    const a = areaDe(n);
    if (!a) return vistaDoEstado();
    const f = folga(), cel = celular(), topo = n.reg && !n.pol ? (cel ? 30 : 44) : 0;
    // (a coluna de cima e a legenda embaixo: o nível ao lado das duas, ou entre elas)
    const vis = e => e && !e.hidden && e.getClientRects().length;
    const col = [olhoEl, clsCard, camsEl, frCard, cartaoMun].filter(e => vis(e) && lado && !lado.hidden).map(e => e.getBoundingClientRect()), c = caixa.getBoundingClientRect();
    const lg = vis(aviso) && lgs && !lgs.hidden ? aviso.getBoundingClientRect() : null;
    const opc = [];
    if (col.length || lg) {
      const todos = col.concat(lg ? [lg] : []), dir = Math.max(...todos.map(q => q.right)) - c.left;
      const pe = col.length ? Math.max(...col.map(q => q.bottom)) - c.top : 0, sob = lg ? c.bottom - lg.top + 10 : f;
      opc.push([[Math.max(f, dir + 12), f + topo], [f, f]], [[f, Math.max(f + topo, pe + 10)], [f, Math.max(f, sob)]]);
    } else opc.push([[f, f + topo], [f, f]]);
    // (o 1º que couber; o de baixo da coluna, centrado, a não ser que o do lado aproxime bem mais)
    const t = map.getSize();
    let best = null;
    opc.reverse().forEach(([tl, br], i) => {
      if (t.x - tl[0] - br[0] < 120 || t.y - tl[1] - br[1] < 120) return;
      const cz = map._getBoundsCenterZoom(a.b, { paddingTopLeft: L.point(tl), paddingBottomRight: L.point(br) });
      if (!isFinite(cz.zoom)) return;
      if (!best || cz.zoom > best.zoom + (i ? 0.3 : 0)) best = cz;
    });
    if (!best) best = map._getBoundsCenterZoom(a.b, { padding: L.point(f, f) });
    return { c: best.center, z: Math.max(vistaDoEstado().z, Math.min(13.5, best.zoom)), k: 1 };
  }
  // Esri: onde não há foto num zoom o servidor responde 404 (blankTile=false) e o quadro vira a foto do nível de cima ampliada
  // (como em mapa_trechos.html); quadro inteiro fora da caixa do estado nem é pedido
  function camadas(google) {
    const noTO = function (c) {
      const tb = this._tileCoordsToBounds(c);
      return L.TileLayer.prototype._isValidTile.call(this, c) && limTO.intersects(tb);
    };
    let Base;
    if (google) {
      Base = L.TileLayer.extend({ _isValidTile: noTO });
    } else {
      Base = L.TileLayer.extend({
        getTileUrl: c => `${SAT}${c.z}/${c.y}/${c.x}?blankTile=false`,
        _isValidTile: noTO,
        createTile(c, done) { const t = L.TileLayer.prototype.createTile.call(this, c, done); t._xyz = c; t._k = 0; return t; },
        _tileOnError(done, t, e) {
          const c = t._xyz, k = ++t._k;
          if (!c || k > 6 || c.z - k < 0) return L.TileLayer.prototype._tileOnError.call(this, done, t, e);
          const f = 2 ** k, n = 256 * f, x = (c.x % f) * 256, y = (c.y % f) * 256;
          Object.assign(t.style, { width: n + 'px', height: n + 'px', marginLeft: -x + 'px', marginTop: -y + 'px', mixBlendMode: 'normal',
            clipPath: `inset(${y}px ${n - x - 256}px ${n - y - 256}px ${x}px)` });
          t.src = `${SAT}${c.z - k}/${c.y >> k}/${c.x >> k}?blankTile=false`;
        },
      });
    }
    const url = google || SAT + '{z}/{y}/{x}';
    // nítido: quieto na animação (só os quadros do pouso, como o voo do Leaflet)
    const Nitido = Base.extend({ _onMoveEnd() { if (!this._quieto) L.TileLayer.prototype._onMoveEnd.call(this); } });
    // fundo: um nível só (o mais perto do zoom do estado), com todos os quadros do estado carregados, seja qual for a vista
    const zf = Math.max(5, Math.min(8, Math.round(vistaDoEstado().z + 0.2)));
    const Fundo = Base.extend({
      _getTiledPixelBounds() {
        const z = this._tileZoom;
        return L.bounds(this._map.project(limTO.getNorthWest(), z), this._map.project(limTO.getSouthEast(), z));
      },
    });
    const atr = google ? '' : ATR;
    // meio (pedido do usuário, "zoom reverso meio bugado"): um nível fixo (12) entre o fundo e o nítido, com folga em volta
    // da vista (meia tela; pedidos só com o mapa parado, updateWhenIdle: o arrasto não paga por ele); ao afastar da rua, em volta dos quadros que encolhem aparecia o fundo esticado (mancha marrom, às vezes preta)
    // por 1 a 3 s até o nítido do nível novo chegar. Na rua cobre a tela com 1 a 4 quadros
    const Meio = Base.extend({
      _getTiledPixelBounds(c) {
        const b = L.GridLayer.prototype._getTiledPixelBounds.call(this, c), t = b.getSize(), f = L.point(Math.max(t.x * 0.5, 256), Math.max(t.y * 0.5, 256));
        return L.bounds(b.min.subtract(f), b.max.add(f));
      },
    });
    fundo = new Fundo(url, { minNativeZoom: zf, maxNativeZoom: zf, maxZoom: 22, updateWhenZooming: false, keepBuffer: 0, attribution: atr, zIndex: 1 }).addTo(map);
    new Meio(url, { minNativeZoom: 12, maxNativeZoom: 12, minZoom: 11, maxZoom: 22, updateWhenZooming: false, updateWhenIdle: true, keepBuffer: 2, attribution: atr, zIndex: 2 }).addTo(map);
    nitido = new Nitido(url, { maxZoom: 22, maxNativeZoom: google ? 20 : 18, updateWhenZooming: false, attribution: atr, className: 'st-nitido', zIndex: 3 }).addTo(map);
    nitido._google = !!google;
  }
  // voo entre níveis: os quadros nítidos da chegada já começam a vir no começo do voo (o navegador guarda; no pouso o Leaflet
  // os acha prontos). Os mesmos quadros que o Leaflet pediria (o zoom inteiro mais perto, a vista da chegada), só os do estado
  const pedidos = new Set();
  function preBaixa(v) {
    if (!nitido || nitido._google) return;
    const tz = Math.min(18, Math.round(v.z)), s = Math.pow(2, tz - v.z), meio = map.project(v.c, tz), t = map.getSize().multiplyBy(s / 2);
    const a = meio.subtract(t).divideBy(256).floor(), b = meio.add(t).divideBy(256).ceil().subtract([1, 1]);
    let n = 0;
    for (let y = a.y; y <= b.y && n < 60; y++) for (let x = a.x; x <= b.x && n < 60; x++) {
      const c = L.point(x, y);
      c.z = tz;
      if (!limTO.intersects(nitido._tileCoordsToBounds(c))) continue;
      const u = `${SAT}${tz}/${y}/${x}?blankTile=false`;
      n++;
      if (pedidos.has(u)) continue;
      pedidos.add(u);
      const im = new Image();
      im.decoding = 'async';
      im.src = u;
    }
  }
  // Google (Map Tiles API) com a chave de assets/mapa-satelite.js, como na página Podas; sem chave ou com erro, a Esri
  async function urlGoogle() {
    const key = (window.ARGOS_SAT && window.ARGOS_SAT.google) || '';
    if (!key) return '';
    try {
      const K = 'argos-gtiles';
      let s = null;
      try { s = JSON.parse(localStorage.getItem(K) || 'null'); } catch (e) { s = null; }
      if (!(s && s.key === key && s.expiry * 1000 > Date.now() + 36e5)) {
        const r = await fetch('https://tile.googleapis.com/v1/createSession?key=' + encodeURIComponent(key), { method: 'POST',
          headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mapType: 'satellite', language: 'pt-BR', region: 'BR' }) });
        if (!r.ok) throw new Error('sessão ' + r.status);
        const j = await r.json();
        s = { key, session: j.session, expiry: +j.expiry };
        try { localStorage.setItem(K, JSON.stringify(s)); } catch (e) { /* sem armazenamento */ }
      }
      if (map) map.attributionControl.addAttribution('Imagem © Google');
      return `https://tile.googleapis.com/v1/2dtiles/{z}/{x}/{y}?session=${s.session}&key=${encodeURIComponent(key)}`;
    } catch (e) { return ''; }
  }
  // a vista do mapa como texto (tamanho, zoom, origem dos pixels e posição do painel): o Leaflet dispara 'zoom' e 'move' no
  // mesmo passo; com a vista igual à do último desenho, não se desenha de novo
  const chaveVista = () => { const t = map.getSize(), po = map.getPixelOrigin(), pp = map._getMapPanePos(); return `${t.x},${t.y},${map.getZoom()},${po.x},${po.y},${pp.x},${pp.y}`; };
  // ---------- desenhos que andam com o mapa (máscara, véu e contornos) ----------
  // Cada um é feito para uma vista (v: o zoom z e o canto x, y em px do mundo nesse zoom, tamanho w × h, com folga em volta
  // da caixa) e, com o mapa em movimento (arrasto, pinça, fim do zoom animado, voo), só acompanha: no arrasto o painel do
  // mapa já o leva; com o zoom mudando, é esticado pelo transform (como os quadros do satélite e o canvas das linhas). Era o
  // que mais pesava nos gestos: a máscara e os dois canvas eram refeitos (e enviados de novo ao compositor) a cada quadro do
  // arrasto e da pinça. Refeito só quando a folga acaba (a caixa sairia do desenho) ou esticado demais (z), e parado: no
  // fim do movimento, um pouco depois (na roda seguida, só o do último passo), se o zoom mudou ou a folga ficou curta.
  // estica(v, els, f): devolve a escala e se o desenho cobre a caixa com folga f (fração da caixa)
  function estica(v, els, f = 0) {
    const s = map.getZoomScale(map.getZoom(), v.z), po = map.getPixelOrigin(), pp = map._getMapPanePos(), t = map.getSize();
    if (els) { const o = L.point(v.x * s - po.x, v.y * s - po.y); els.forEach(e => L.DomUtil.setTransform(e, o, s)); }
    const vx = po.x - pp.x, vy = po.y - pp.y, fx = t.x * f, fy = t.y * f;
    return { s, cobre: v.x * s <= vx - fx && v.y * s <= vy - fy && (v.x + v.w) * s >= vx + t.x + fx && (v.y + v.h) * s >= vy + t.y + fy };
  }
  const ESTICA = 1.6;                                     // (mais que isso, o traço engrossa e a borda borra: refaz)
  const parado = (v, f) => v.z === map.getZoom() && estica(v, null, f).cobre;
  // refaz um pouco depois do fim do movimento (cancelado por outro movimento)
  function adiado(faz) {
    let t = 0, q = 0;
    const cancela = () => { clearTimeout(t); cancelAnimationFrame(q); t = q = 0; };
    return { cancela, pendente: () => !!(t || q), agenda() { cancela(); t = setTimeout(() => { t = 0; q = requestAnimationFrame(() => { q = 0; if (map && !map._animatingZoom && estado !== 'off') faz(); }); }, 60); } };
  }
  // máscara: fora do Tocantins, a cor escura dos mapas. Um svg no tamanho da caixa com folga de meia caixa em volta (568
  // pontos, já projetados no zoom 0: cada ponto é uma conta; a cor lida só na abertura e na troca do tema, sem o estilo da
  // página recalculado a cada quadro); na animação do zoom do Leaflet, estica junto com os quadros (como as camadas de imagem)
  function criaMascara() {
    const pane = map.createPane('st-mascara');
    pane.style.zIndex = 250;                               // acima do satélite (200), abaixo das linhas (400)
    pane.style.pointerEvents = 'none';
    const NS = 'http://www.w3.org/2000/svg', el = document.createElementNS(NS, 'svg'), path = document.createElementNS(NS, 'path');
    el.setAttribute('class', 'leaflet-zoom-animated');
    el.style.cssText = 'display:block;margin:0;min-height:0;max-width:none;max-height:none;overflow:visible';   // (sem o .mt-mapa svg do site.css)
    path.setAttribute('fill-rule', 'evenodd');
    path.style.filter = 'drop-shadow(0 0 3px rgba(0,0,0,.55))';   // a borda: uma sombra leve, como na visão Tocantins do alimentador
    el.append(path);
    pane.append(el);
    let caixaM = null, chave = '', corM = '', vM = null;
    const cor = () => getComputedStyle(caixa).getPropertyValue('--mapbg').trim() || '#0f1417';
    const TO0 = TO.map(anel => anel.map(ll => map.project(ll, 0)));   // o contorno no zoom 0
    const depois = adiado(() => desenha());
    const desenha = forca => {                              // forca (true): mesmo com a vista igual (tema, abertura)
      if (!map || map._animatingZoom) return;
      const ch = chaveVista();
      if (forca !== true && ch === chave) return;
      chave = ch;
      depois.cancela();
      const t = map.getSize(), m = 0.5, x0 = -t.x * m, y0 = -t.y * m, w = t.x * (1 + 2 * m), h = t.y * (1 + 2 * m);
      caixaM = L.latLngBounds(map.containerPointToLatLng([x0, y0]), map.containerPointToLatLng([x0 + w, y0 + h]));
      L.DomUtil.setPosition(el, map.containerPointToLayerPoint([x0, y0]));
      el.setAttribute('width', w); el.setAttribute('height', h);
      el.style.width = w + 'px'; el.style.height = h + 'px';
      // (o ponto da tela como o do Leaflet, latLngToContainerPoint: o projetado arredondado, menos a origem, mais o painel)
      const k = Math.pow(2, map.getZoom()), po = map.getPixelOrigin(), pp = map._getMapPanePos(), dx = pp.x - po.x - x0, dy = pp.y - po.y - y0;
      let d = `M0,0H${w.toFixed(0)}V${h.toFixed(0)}H0Z`;
      for (const anel of TO0) d += 'M' + anel.map(p => (Math.round(p.x * k) + dx).toFixed(1) + ',' + (Math.round(p.y * k) + dy).toFixed(1)).join('L') + 'Z';
      path.setAttribute('d', d);
      if (forca === true || !corM) { corM = cor(); path.setAttribute('fill', corM); }
      vM = { z: map.getZoom(), x: x0 - pp.x + po.x, y: y0 - pp.y + po.y, w, h };
    };
    // em movimento, só acompanha; refaz se a caixa sair do desenho ou esticar demais
    map.on('zoom move', () => {
      if (!map || map._animatingZoom || !vM) return;
      const r = estica(vM, [el]);
      if (!r.cobre || r.s > ESTICA) desenha();
    });
    map.on('moveend', () => { if (vM && !parado(vM, 0.2)) depois.agenda(); });   // parado: o desenho da vista de agora
    map.on('viewreset resize', desenha);
    map.on('zoomanim', e => {
      if (!caixaM || !vM) return;
      depois.cancela();
      chave = '';                                           // (esticado: o próximo passo desenha de novo)
      const s = map.getZoomScale(e.zoom, vM.z), o = map._latLngBoundsToNewLayerBounds(caixaM, e.zoom, e.center).min;
      L.DomUtil.setTransform(el, o, s);
    });
    new MutationObserver(() => desenha(true)).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    try { matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => desenha(true)); } catch (e) { /* navegador antigo */ }
    return { desenha, pendente: depois.pendente };
  }
  // divisão desenhada em dois canvas no tamanho da caixa (com folga de um quarto em volta), refeitos a cada movimento (os
  // anéis já projetados no zoom 0: cada ponto é uma conta) e, na animação do zoom do Leaflet, esticados como os quadros:
  // - véu (abaixo das linhas): fora do nível aberto, a cor escura dos mapas, mais leve que fora do estado; e o realce da
  //   área embaixo do mouse;
  // - contornos (acima das linhas): regionais (claro, com sombra), polos (na cor de cada um, por dentro: dois polos vizinhos
  //   mostram as duas cores, com um fio claro entre elas), divisas dos municípios (finas) e o município aberto (claro e
  //   forte: as cores dos polos azuis lembram o T1).
  // Na troca de nível, o desenho de antes e o de depois se misturam ao longo do voo (mistura, de 0 a 1). No voo, em vez dos
  // canvas, dois svg com o mesmo desenho (os dois níveis, montados uma vez no começo do voo, em coordenadas do zoom 0): a
  // cada quadro só mudam a escala (traço da mesma largura: non-scaling-stroke) e a opacidade de cada nível. Redesenhar os
  // canvas a cada quadro (e o navegador enviar os dois a cada quadro) era o que mais pesava no voo; no pouso os canvas
  // voltam, desenhados uma vez.
  const VEU = 0.66;
  let realceA = null;                                       // área realçada (a que o clique abre)
  function criaDesenho() {
    const NS = 'http://www.w3.org/2000/svg';
    const mk = (nome, z) => {
      const p = map.createPane(nome);
      p.style.zIndex = z;
      p.style.pointerEvents = 'none';
      const cv = L.DomUtil.create('canvas', 'leaflet-zoom-animated', p);
      cv.style.pointerEvents = 'none';
      const sv = document.createElementNS(NS, 'svg');      // o do voo (escondido parado)
      sv.style.cssText = 'position:absolute;left:0;top:0;display:none;margin:0;min-height:0;max-width:none;max-height:none;overflow:hidden;pointer-events:none';
      p.append(sv);
      return { cv, ctx: cv.getContext('2d'), tam: '', sv };
    };
    const veu = mk('st-veu', 240), cont = mk('st-cont', 450), cvs = [veu, cont];
    let caixaC = null, P = null;                            // P: zoom 0 → px da caixa (k, ox, oy)
    const traca = (ctx, a) => {
      const { k, ox, oy } = P;
      for (const { w } of a.aneis) {
        ctx.moveTo(w[0] * k + ox, w[1] * k + oy);
        for (let i = 2; i < w.length; i += 2) ctx.lineTo(w[i] * k + ox, w[i + 1] * k + oy);
        ctx.closePath();
      }
    };
    const linha = (ctx, as, cor, larg, halo) => {           // traço centrado no contorno, com sombra embaixo
      if (!as.length) return;
      ctx.beginPath();
      as.forEach(a => traca(ctx, a));
      if (halo) { ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = larg + halo; ctx.stroke(); }
      ctx.strokeStyle = cor; ctx.lineWidth = larg; ctx.stroke();
    };
    const porDentro = (ctx, a, cor, larg, halo) => {        // traço só do lado de dentro da área (larg px), com sombra por dentro
      ctx.save();
      ctx.beginPath();
      traca(ctx, a);
      ctx.clip('evenodd');
      ctx.beginPath();
      traca(ctx, a);
      if (halo) { ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 2 * (larg + halo); ctx.stroke(); }
      ctx.strokeStyle = cor; ctx.lineWidth = 2 * larg; ctx.stroke();
      ctx.restore();
    };
    // pincel do canvas: op, a opacidade do nível (na mistura); al, a de cada traço
    const pincelCanvas = (op, vc, cc, x0, y0, w, h) => ({
      veu(a) { vc.fillStyle = cor(); vc.globalAlpha = op * VEU; vc.beginPath(); vc.rect(x0, y0, w, h); traca(vc, a); vc.fill('evenodd'); },
      linha(as, c, larg, halo, al) { cc.globalAlpha = op * al; linha(cc, as, c, larg, halo); },
      porDentro(a, c, larg, halo, al) { cc.globalAlpha = op * al; porDentro(cc, a, c, larg, halo); },
    });
    // pincel do svg do voo: os mesmos traços, em coordenadas do zoom 0 (relativas a O, vezes S: números pequenos, sem perder
    // precisão no float do svg); a escala de cada quadro fica no transform do grupo do nível, a opacidade dele também
    const O = map.project(limTO.getCenter(), 0), S = 1e4;
    const dDe = a => a.dS || (a.dS = a.aneis.map(({ w }) => {
      let d = '';
      for (let i = 0; i < w.length; i += 2) d += (i ? 'L' : 'M') + ((w[i] - O.x) * S).toFixed(1) + ' ' + ((w[i + 1] - O.y) * S).toFixed(1);
      return d + 'Z';
    }).join(''));
    const MUNDO = `M${-256 * S} ${-256 * S}H${256 * S}V${256 * S}H${-256 * S}Z`;   // o véu: tudo menos a área (evenodd)
    const el = (tag, at) => { const e = document.createElementNS(NS, tag); for (const k in at) if (at[k] != null) e.setAttribute(k, at[k]); return e; };
    const traco = (d, c, w, al) => el('path', { d, fill: 'none', stroke: c, 'stroke-width': w, 'stroke-linejoin': 'round', 'stroke-linecap': 'round',
      'vector-effect': 'non-scaling-stroke', opacity: al === 1 ? null : al });
    let nClip = 0;
    const defs = el('defs', {});
    cont.sv.append(defs);
    const clipDe = a => {                                   // o recorte da área (um por área, guardado)
      if (!a.clip) { a.clip = 'st-rec-' + (++nClip); const c = el('clipPath', { id: a.clip }); c.append(el('path', { d: dDe(a), 'clip-rule': 'evenodd' })); defs.append(c); }
      return a.clip;
    };
    const pincelSvg = (gv, gc) => ({
      veu(a) { gv.append(el('path', { d: MUNDO + dDe(a), fill: cor(), 'fill-rule': 'evenodd', opacity: VEU })); },
      linha(as, c, larg, halo, al) {
        if (!as.length) return;
        const d = as.map(dDe).join('');
        if (halo) gc.append(traco(d, 'rgba(0,0,0,.5)', larg + halo, al));
        gc.append(traco(d, c, larg, al));
      },
      porDentro(a, c, larg, halo, al) {
        const g = el('g', { 'clip-path': `url(#${clipDe(a)})` }), d = dDe(a);
        if (halo) g.append(traco(d, 'rgba(0,0,0,.5)', 2 * (larg + halo), al));
        g.append(traco(d, c, 2 * larg, al));
        gc.append(g);
      },
    });
    // ---- realce (a área embaixo do mouse ou do cartão): o véu claro por baixo das linhas e o contorno forte por cima ----
    // num svg à parte em cada pane, com o mesmo desenho que os canvas tinham: trocar o realce (o mouse passando de uma área
    // a outra) não refaz os dois canvas, que são 1,5 × a caixa (×4 na tela de alta densidade), só o desenho da área
    const rsv = cvs.map(c => {
      const e = document.createElementNS(NS, 'svg');
      e.style.cssText = 'position:absolute;left:0;top:0;display:none;margin:0;min-height:0;max-width:none;max-height:none;overflow:hidden;pointer-events:none';
      c.cv.parentNode.append(e);
      return e;
    });
    let rsA = null, rsG = [];
    function poeRealce() {
      const a = realceA && mistura >= 1 && !voandoN && !noVoo && map && !map._animatingZoom ? realceA : null;
      if (a !== rsA) {
        rsA = a;
        rsv.forEach(e => { e.textContent = ''; });
        rsG = [];
        if (a) {
          const pc = a.tipo === 'pol' ? corPolo(a.nome) : null, d = dDe(a), gv = el('g', {}), gc = el('g', {});
          gv.append(el('path', { d, fill: pc || '#ffffff', 'fill-rule': 'evenodd', opacity: pc ? 0.2 : 0.12 }));
          if (pc) {                                         // por dentro da área (o porDentro dos canvas), com a sombra
            const df = el('defs', {}), cp = el('clipPath', { id: 'st-rs-rec' }), g = el('g', { 'clip-path': 'url(#st-rs-rec)' });
            cp.append(el('path', { d, 'clip-rule': 'evenodd' }));
            df.append(cp);
            g.append(traco(d, 'rgba(0,0,0,.5)', 2 * (4 + 2), 1), traco(d, pc, 2 * 4, 1));
            gc.append(df, g);
          } else gc.append(traco(d, 'rgba(0,0,0,.5)', 2.6 + 3, 1), traco(d, '#ffffff', 2.6, 1));
          rsv[0].append(gv); rsv[1].append(gc);
          rsG = [gv, gc];
        }
      }
      rsv.forEach(e => { e.style.display = a ? '' : 'none'; });
      if (!a) return;
      const t = map.getSize(), k = Math.pow(2, map.getZoom()), po = map.getPixelOrigin(), pp = map._getMapPanePos(), lp = map.containerPointToLayerPoint([0, 0]);
      const tr = `matrix(${k / S} 0 0 ${k / S} ${O.x * k + pp.x - po.x} ${O.y * k + pp.y - po.y})`;
      rsG.forEach(g => g.setAttribute('transform', tr));
      rsv.forEach(e => {
        if (e._tam !== t.x + 'x' + t.y) { e._tam = t.x + 'x' + t.y; e.setAttribute('width', t.x); e.setAttribute('height', t.y); e.style.width = t.x + 'px'; e.style.height = t.y + 'px'; }
        L.DomUtil.setPosition(e, lp);
      });
    }
    const BR = 'rgba(255,255,255,.92)';
    // Fronteira pelo zoom (pedido do usuário: "a medida que eu vou dando o zoom ... vai vindo as outras fronteiras"): além
    // das divisas do nível, aproximando entram os polos (de Z_FR_POL) e depois os municípios (de Z_FR_MUN), com a
    // opacidade subindo em RAMPA de zoom (em passos de 0,2: o desenho só se refaz quando o passo muda); os de fora da
    // regional aberta mais apagados (ficam sobre o véu)
    const Z_FR_POL = 7.2, Z_FR_MUN = 8.1, RAMPA = 0.6;
    const rampa = (z, z0) => Math.max(0, Math.min(1, Math.round((z - z0) / RAMPA * 5) / 5));
    const faixaZ = () => map ? rampa(map.getZoom(), Z_FR_POL) + ',' + rampa(map.getZoom(), Z_FR_MUN) : '';
    function porZoom(n, Pn) {
      const z = map.getZoom(), aP = rampa(z, Z_FR_POL), aM = rampa(z, Z_FR_MUN);
      if (!aP && !aM) return;
      const fo = r => (n.reg && r !== n.reg ? 0.45 : 1);
      if (aM) {                                             // municípios: as que o nível ainda não desenha
        const ja = n.pol ? new Set(D.pol[n.pol].ms.map(m => m.cod)) : null, grupos = new Map();
        for (const m of M.muns) {
          const a = D.mun[m.cod];
          if (!a || (ja && ja.has(m.cod))) continue;
          const k = fo(m.reg);
          if (!grupos.has(k)) grupos.set(k, []);
          grupos.get(k).push(a);
        }
        grupos.forEach((as, k) => Pn.linha(as, 'rgba(255,255,255,.72)', 0.9, 1.8, aM * k));
      }
      if (aP) for (const r of D.regs) {                     // polos: os das regionais que o nível não mostra por polo
        if (n.reg === r.nome) continue;
        r.polos.forEach(p => Pn.porDentro(D.pol[p], corPolo(p), 2.2, 1.6, aP * fo(r.nome)));
        Pn.linha(r.polos.map(p => D.pol[p]), BR, 0.9, 0, aP * fo(r.nome));
      }
    }
    function nivel(n, Pn) { porZoom(n, Pn); nivel0(n, Pn); }
    function nivel0(n, Pn) {                                // o desenho de um nível com um pincel
      const a = areaDe(n);
      if (a) Pn.veu(a);                                     // véu fora do nível
      if (!n.reg) { Pn.linha(D.regs, BR, 1.8, 3, 1); return; }
      const r = D.reg[n.reg], fora = D.regs.filter(x => x !== r);
      Pn.linha(fora, 'rgba(255,255,255,.45)', 1, 0, 1);
      if (!n.pol) { r.polos.forEach(p => Pn.porDentro(D.pol[p], corPolo(p), 2.6, 2, 1)); Pn.linha(r.polos.map(p => D.pol[p]), BR, 1.1, 0, 1); return; }
      const p = D.pol[n.pol], ms = p.ms.map(m => D.mun[m.cod]);
      r.polos.forEach(q => { if (q !== n.pol) Pn.porDentro(D.pol[q], corPolo(q), 1.4, 0, 0.75); });
      if (!n.mun) {
        Pn.linha(ms, 'rgba(255,255,255,.78)', 1, 2.2, 1);
        Pn.porDentro(p, corPolo(p.nome), 2.6, 2, 1);
        Pn.linha([p], BR, 1.1, 0, 1);
        return;
      }
      Pn.linha(ms.filter(x => x.m.cod !== n.mun), 'rgba(255,255,255,.8)', 1, 0, 0.6);
      Pn.porDentro(p, corPolo(p.nome), 1.6, 0, 0.6);
      // o município aberto: contorno claro e forte (não se confunde com o T1 azul) e, por dentro, a cor do polo
      Pn.porDentro(D.mun[n.mun], corPolo(p.nome), 2.2, 0, 1);
      Pn.linha([D.mun[n.mun]], '#ffffff', 2.2, 3, 1);
    }
    const cor = () => getComputedStyle(caixa).getPropertyValue('--mapbg').trim() || '#0f1417';
    const chN = n => `${n.reg}/${n.pol}/${n.mun}`;
    // ---- voo: o svg ----
    let noVoo = false, vooCh = '', grupos2 = [], chaveSvg = '';   // grupos2: [{v, c}] do nível de antes e do de depois
    function poeVoo(refaz) {
      const ch = chN(nivAntes) + '>' + chN(niv);
      if (refaz || ch !== vooCh) {
        vooCh = ch;
        grupos2.forEach(g => { g.v.remove(); g.c.remove(); });
        grupos2 = [nivAntes, niv].map(n => {
          const g = { v: el('g', {}), c: el('g', {}) };
          nivel0(n, pincelSvg(g.v, g.c));                  // (no voo sem as divisas do zoom, porZoom: voltam no pouso)
          veu.sv.append(g.v); cont.sv.append(g.c);
          return g;
        });
      }
      const t = map.getSize(), k = Math.pow(2, map.getZoom()), po = map.getPixelOrigin(), pp = map._getMapPanePos();
      const tr = `matrix(${k / S} 0 0 ${k / S} ${O.x * k + pp.x - po.x} ${O.y * k + pp.y - po.y})`;
      const lp = map.containerPointToLayerPoint([0, 0]);
      for (const c of cvs) {
        if (!noVoo) { c.cv.style.display = 'none'; c.sv.style.display = ''; }
        if (c.svTam !== t.x + 'x' + t.y) { c.svTam = t.x + 'x' + t.y; c.sv.setAttribute('width', t.x); c.sv.setAttribute('height', t.y); c.sv.style.width = t.x + 'px'; c.sv.style.height = t.y + 'px'; }
        L.DomUtil.setPosition(c.sv, lp);
      }
      noVoo = true;
      chave = '';
      // no pouso (mistura 1) o svg já é o desenho do nível: fica na tela nos quadros do pouso (que não pagam o desenho e o
      // envio dos dois canvas) até fixa(), um quadro depois das bandeirinhas, ou até a vista, o nível ou o realce mudarem
      chaveSvg = mistura >= 1 ? chaveDe(niv, niv, 1, null) : '';
      grupos2.forEach((g, i) => {
        const op = i ? mistura : 1 - mistura, vis = op > 0.004 ? '' : 'none';
        for (const e of [g.v, g.c]) { e.setAttribute('transform', tr); e.setAttribute('opacity', op.toFixed(3)); e.style.display = vis; }
      });
    }
    function tiraVoo() {
      if (!noVoo) return;
      noVoo = false;
      for (const c of cvs) { c.sv.style.display = 'none'; c.cv.style.display = ''; }
    }
    // ---- parado: os canvas ----
    let chave = '', vC = null, ctC = '';                    // vC: a vista do desenho dos canvas; ctC: o que está desenhado neles
    const conteudo = (n, na, mi) => [window.devicePixelRatio, mi, chN(n), chN(na), faixaZ()].join('|');
    const chaveDe = (n, na, mi) => chaveVista() + '|' + conteudo(n, na, mi);
    const depois = adiado(() => desenha());
    function desenha(forca) {                               // forca (true): mesmo com tudo igual ao último desenho (tema, abertura)
      // (Fronteira desligada: os panes escondidos, nada a desenhar; ligada de novo, desenha(true))
      if (!map || !D || map._animatingZoom || !fronteira) return;
      if (voandoN) { poeVoo(forca === true); return; }
      // (um desenho por passo do mapa: 'zoom' e 'move' vêm juntos)
      const ch = chaveDe(niv, nivAntes, mistura);
      if (noVoo && forca !== true && ch === chaveSvg) return;   // pousado, com o svg do voo
      tiraVoo();
      if (forca !== true && ch === chave) return;
      chave = ch;
      depois.cancela();
      const t = map.getSize(), m = 0.25, x0 = -t.x * m, y0 = -t.y * m, w = t.x * (1 + 2 * m), h = t.y * (1 + 2 * m);
      const dpr = Math.min(2, window.devicePixelRatio || 1), tam = `${w}x${h}x${dpr}`;
      caixaC = L.latLngBounds(map.containerPointToLatLng([x0, y0]), map.containerPointToLatLng([x0 + w, y0 + h]));
      const po = map.getPixelOrigin(), pp = map._getMapPanePos();
      P = { k: Math.pow(2, map.getZoom()), ox: pp.x - po.x, oy: pp.y - po.y };
      // no Tocantins o véu não tem nada: fica escondido, sem limpar e passar a limpo um canvas vazio a cada desenho
      const veuVazio = !(mistura > 0.004 && areaDe(niv)) && !(mistura < 0.996 && areaDe(nivAntes));
      for (const c of cvs) {
        L.DomUtil.setPosition(c.cv, map.containerPointToLayerPoint([x0, y0]));
        const vazio = c === veu && veuVazio;
        if (vazio && c.vazio && c.tam === tam) continue;
        c.vazio = vazio;
        c.cv.style.visibility = vazio ? 'hidden' : '';
        if (c.tam !== tam) {
          c.tam = tam;
          c.cv.width = Math.round(w * dpr); c.cv.height = Math.round(h * dpr);
          c.cv.style.width = w + 'px'; c.cv.style.height = h + 'px';
        }
        c.ctx.setTransform(dpr, 0, 0, dpr, -x0 * dpr, -y0 * dpr);
        c.ctx.clearRect(x0, y0, w, h);
        c.ctx.lineJoin = c.ctx.lineCap = 'round';
        c.ctx.globalAlpha = 1;
      }
      const vc = veu.ctx, cc = cont.ctx;
      if (mistura < 1 && 1 - mistura > 0.004) nivel(nivAntes, pincelCanvas(1 - mistura, vc, cc, x0, y0, w, h));
      if (mistura > 0.004) nivel(niv, pincelCanvas(mistura, vc, cc, x0, y0, w, h));
      vc.globalAlpha = cc.globalAlpha = 1;
      vC = { z: map.getZoom(), x: x0 - pp.x + po.x, y: y0 - pp.y + po.y, w, h };
      ctC = conteudo(niv, nivAntes, mistura);
      poeRealce();
    }
    // em movimento (fora do voo entre níveis, que tem o svg), os canvas só acompanham; refeitos se a caixa sair do desenho,
    // se esticarem demais ou se o que mostram mudou
    map.on('zoom move', () => {
      if (!map || !D || map._animatingZoom || !fronteira) return;
      if (voandoN || noVoo || !vC || conteudo(niv, nivAntes, mistura) !== ctC) { desenha(); return; }
      const r = estica(vC, cvs.map(c => c.cv));
      if (!r.cobre || r.s > ESTICA) desenha(); else if (rsA || realceA) poeRealce();
    });
    map.on('moveend', () => { if (fronteira && vC && !voandoN && !noVoo && !parado(vC, 0.08)) depois.agenda(); });
    map.on('viewreset resize', desenha);
    map.on('zoomanim', e => {
      rsv.forEach(x => { x.style.display = 'none'; });       // (o realce volta no fim do zoom)
      rsA = null;
      if (!caixaC || !vC) return;
      depois.cancela();
      chave = '';
      const s = map.getZoomScale(e.zoom, vC.z), o = map._latLngBoundsToNewLayerBounds(caixaC, e.zoom, e.center).min;
      cvs.forEach(c => L.DomUtil.setTransform(c.cv, o, s));
    });
    new MutationObserver(() => desenha(true)).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    // parado depois do pouso: os canvas de volta no lugar do svg (o desenho parado é sempre o dos canvas)
    const fixa = () => { if (noVoo && !voandoN) { tiraVoo(); desenha(true); } };
    return { desenha, fixa, realce: poeRealce, pendente: depois.pendente };
  }
  function realceArea(a) {
    if (a === realceA) return;
    realceA = a;
    if (desenho) desenho.realce();
  }
  // linhas: o T1 e o T2 de cada alimentador (polilinhas do Leaflet num canvas, que já sabe o mouse em cima da linha).
  // Nos níveis, as de alimentadores de fora (escopo: os que têm rede na regional, no polo ou no município) ficam um pouco
  // esmaecidas, mas à vista (pedido do usuário: todas as linhas T1 e T2 visíveis também com a Fronteira ligada); no
  // município, as dele mais fortes
  const OP_FORA = () => (niv.mun ? 0.5 : 0.6);
  const peso = (c, z) => (c === 'T1' ? 1.7 : 1.15) * (z < 8 ? 1 : z < 10 ? 1.4 : z < 12 ? 1.8 : 2.3);
  // sit: a situação da faixa (visão Limpeza): a cor dela no lugar da do T1 ou do T2
  function estiloLinha(c, on, cod, sit) {
    const fora = !!(escopo && cod && !escopo.has(cod)), forte = !!(niv.mun && escopo && !fora), cor = sit ? SIT_COR[sit] : COR[c === 'PT' ? 'T1' : c];
    if (c === 'PT') return on ? { radius: 6.5, color: '#ffffff', weight: 2, opacity: 1, fillColor: cor, fillOpacity: 1 }
      : { radius: 4.5, color: '#ffffff', weight: 1.5, opacity: fora ? OP_FORA() : 0.95, fillColor: cor, fillOpacity: fora ? OP_FORA() : 0.95 };
    const z = map.getZoom();
    return on ? { color: '#ffffff', weight: peso(c, z) + 2.4, opacity: 1 }
      : { color: cor, weight: peso(c, z) * (forte ? 1.3 : 1), opacity: fora ? OP_FORA() : forte ? 1 : 0.9 };
  }
  // vista Por ano: os traços da camada Faixa (limpeza.js: o vão sem OS 2,5 px, o ano 5 px, com o contorno escuro; criadas
  // tracejado branco, pendentes pontilhado), mais finos de longe
  const anoTopo = pl => pl._stAnos.find(a => !anosOff.has(a));
  function estiloAno(pl, on) {
    const cod = pl._stAl, fora = !!(escopo && cod && !escopo.has(cod)), z = map.getZoom(), k = z < 8 ? 0.42 : z < 10 ? 0.55 : z < 12 ? 0.75 : 1;
    const f = fora ? OP_FORA() : 1, K = pl._stK;
    if (K === 'cri' || K === 'pend') {
      const ligado = nexeOn.has(K === 'cri' ? 'c' : 'p');
      if (!ligado) return { color: '#fff', weight: 1, opacity: 0, contorno: null, dashArray: null, _dashArray: null };
      const d = K === 'cri' ? [6 * k, 7 * k] : [1, 11 * k];
      return K === 'cri' ? { color: '#fff', weight: 4 * k, opacity: f, contorno: null, dashArray: d, _dashArray: d }
        : { color: '#fff', weight: 6 * k, opacity: f, contorno: { color: '#0b0f14', weight: 9 * k, opacity: 0.8 * f }, dashArray: d, _dashArray: d };
    }
    const a = K === 'ano' ? anoTopo(pl) : undefined, cor = a ? corAno(a) : FUNDOCOR, w = (a ? 5 : 2.5) * k, op = (a ? 1 : 0.9) * f;
    if (on) return { color: '#ffffff', weight: w + 2.4, opacity: 1, contorno: null, dashArray: null, _dashArray: null };
    return { color: cor, weight: w, opacity: op, contorno: { color: '#0b0f14', weight: w + 4 * k, opacity: 0.75 * op }, dashArray: null, _dashArray: null };
  }
  // as linhas das camadas novas (pl._stV): neutra (a linha sem o dado: o "sem registro" da Limpeza, o vão sem OS da vista
  // Por ano), insp (o pedaço inspecionado na cor do ano mais recente entre os ligados; sem nenhum ligado, não aparece),
  // inspB (o mesmo, a borda larga por baixo da Faixa: 15 px em volta dos 5 da Faixa, como no mapa do alimentador) e nae
  // (o trecho na cor da faixa da NAE dele; sem NAE, neutro). Mais finas de longe, como as da vista Por ano
  const SEM = { color: '#fff', weight: 1, opacity: 0, contorno: null, dashArray: null, _dashArray: null };
  function estiloV(pl, on) {
    const cod = pl._stAl, fora = !!(escopo && cod && !escopo.has(cod)), z = map.getZoom(), k = z < 8 ? 0.42 : z < 10 ? 0.55 : z < 12 ? 0.75 : 1;
    const f = fora ? OP_FORA() : 1, V = pl._stV;
    let cor = null;
    if (V === 'insp' || V === 'inspB') { const a = pl._stAnos.find(x => !inspOff.has(x)); if (!a) return pl._stCls === 'PT' ? Object.assign({}, SEM, { radius: 1, fillOpacity: 0 }) : SEM; cor = inCorAno(a); }
    else if (V === 'nae') { const i = classeNae(naeDe(pl._stNae), faixasNae()); cor = i ? corNae(i) : null; }
    if (pl._stCls === 'PT') {
      const fc = cor || FUNDOCOR;
      return on ? { radius: 6.5, color: '#ffffff', weight: 2, opacity: 1, fillColor: fc, fillOpacity: 1 }
        : { radius: 4.5, color: '#ffffff', weight: 1.5, opacity: 0.95 * f, fillColor: fc, fillOpacity: 0.95 * f };
    }
    if (V === 'inspB') {
      const w = 15 * k;
      return on ? { color: '#ffffff', weight: w, opacity: 0.5, contorno: null, dashArray: null, _dashArray: null } : { color: cor, weight: w, opacity: 0.9 * f, contorno: null, dashArray: null, _dashArray: null };
    }
    const w = (cor ? 5 : 2.5) * k, op = (cor ? 1 : 0.9) * f;
    if (on) return { color: '#ffffff', weight: w + 2.4, opacity: 1, contorno: null, dashArray: null, _dashArray: null };
    return { color: cor || FUNDOCOR, weight: w, opacity: op, contorno: { color: '#0b0f14', weight: w + 4 * k, opacity: 0.75 * op }, dashArray: null, _dashArray: null };
  }
  // a rede (T1 e T2 nas cores de sempre) neutra quando só há camadas de pontos ligadas (Manutenção, Insp→manut, Queimadas)
  const estiloRede = (pl, on) => (dono() === 'neutro' && pl._stCls !== 'PT' ? estiloV({ _stAl: pl._stAl, _stV: 'neutra', _stCls: pl._stCls, _stAnos: [] }, on)
    : dono() === 'neutro' ? estiloV({ _stAl: pl._stAl, _stV: 'neutra', _stCls: 'PT' }, on) : null);
  // NAE de cada trecho (a dele, ou com a dos ramais) e as faixas da rampa: 0 = sem; depois 5, pelos quintis dos trechos com
  // NAE, em números redondos (a conta das faixas da visão Queimadas, focos.js, e das visões do mapa: 1; 1,5; 2; 2,5; 3; 4; 5;
  // 7,5 × 10^k, só inteiros), o limite + 1
  const naeDe = t => (t ? t.n + (naeRam.on ? t.n3 : 0) : 0);
  let naeFx = null;
  const REDONDOS = [1, 1.5, 2, 2.5, 3, 4, 5, 7.5, 10];
  function faixasNae() {
    if (naeFx) return naeFx;
    const N = DADOS.nae;
    if (!N) return [0, 1, 2, 3, 4, 5];
    const vs = [];
    for (const a of N.als) for (const t of a.tr) { const v = naeDe(t); if (v > 0) vs.push(v); }
    vs.sort((a, b) => a - b);
    const cands = x => { const b = 10 ** Math.floor(Math.log10(x)); return REDONDOS.map(f => f * b).filter(v => Number.isInteger(v)); };
    const redondo = x => (!(x > 0) ? 1 : cands(x).reduce((m, v) => (Math.abs(Math.log(v / x)) < Math.abs(Math.log(m / x)) ? v : m)));
    const proximo = v => cands(v).find(f => f > v * 1.0001) || v * 2;
    const q = p => (vs.length ? vs[Math.min(vs.length - 1, Math.floor(p * (vs.length - 1) + 0.5))] : 1), lim = [];
    [0.2, 0.4, 0.6, 0.8].forEach(p => { let v = Math.max(redondo(q(p)), 1); if (lim.length && v <= lim[lim.length - 1]) v = proximo(lim[lim.length - 1]); lim.push(v); });
    return (naeFx = [0, 1, ...lim.map(v => v + 1)]);
  }
  const classeNae = (v, fx) => fx.reduce((k, l, i) => (v >= l ? i : k), 0);
  let naeCor = null;                                         // a rampa da NAE do mapa dos municípios (--nae1…5 de site.css)
  const corNae = i => {
    if (!naeCor) { const cs = getComputedStyle(document.documentElement); naeCor = NAE_COR0.map((c, j) => (j && cs.getPropertyValue('--nae' + j).trim()) || c); }
    return naeCor[i];
  };
  let foCor = null;                                          // a idade do foco (--fo-a0…2 de focos.css)
  const corFo = i => {
    if (!foCor) { const cs = getComputedStyle(document.documentElement); foCor = FO_COR0.map((c, j) => cs.getPropertyValue('--fo-a' + j).trim() || c); }
    return foCor[i];
  };
  const distFo = () => { const d = lsGet('fo-dist'); return FO_DIST[d] ? d : '5km'; };
  // os focos da distância escolhida (todos: também os de fora do nível aberto, com fora marcado)
  const focosVis = todos => {
    const Fo = DADOS.focos;
    if (!Fo) return [];
    const fx = FO_DIST[distFo()], ms = (() => { const a = areaDe(niv); return !a ? null : new Set(a.tipo === 'mun' ? [a.m.cod] : a.ms.map(m => m.cod)); })(), agora = Date.now();
    return Fo.fs.filter(f => fx.includes(f.fx) && (todos || !ms || ms.has(f.mun))).map(f => {
      const h = (agora - f.t) / 36e5; f.idade = h < 6 ? 0 : h < 24 ? 1 : 2; f.fora = !!ms && !ms.has(f.mun); return f;
    });
  };
  // ---------- pontos por cima das linhas: Insp→manut e Manutenção (losangos), Queimadas (focos) e os números da NAE ----------
  // Como as camadas dos outros no mapa do alimentador (visao-tocantins.js, pintaOutros): os pontos juntos numa célula de
  // 44 px (no meio deles; grupo: o losango empilhado), a cor do ano mais recente (Manutenção) ou da pior situação
  // (Insp→manut), o número só de perto (zoom Z_NUM); a NAE no selo vermelho dos trechos do mapa do alimentador (.nae-at),
  // somada na célula. Num canvas do Leaflet no pane das linhas (a mesma opacidade no voo e ao fechar), refeito no fim de
  // cada movimento (no zoom e no voo, esticado como as linhas) e quando a legenda liga ou desliga um ano. Fora do nível
  // aberto, mais apagados (como as linhas). O mouse num ponto mostra o que ele junta (no toque, tocar nele).
  const pontos = (() => {
    let R = null, alvos = [], pedido = 0;
    const quer = () => !!map && (cams.has('man') || cams.has('imn') || cams.has('fogo') || cams.has('nae') || cams.has('faixa'));
    const brD = t => { const d = new Date(t - 3 * 36e5).toISOString(); return `${d.slice(8, 10)}/${d.slice(5, 7)} às ${d.slice(11, 16)}`; };
    function sinc() {
      if (!map) return;
      const q = quer();
      if (q && !R) {
        const C = L.Canvas.extend({ _draw() {}, _redraw() {} });
        R = new C({ pane: 'st-linhas', padding: 0.15 });
        R.on('update', desenha);
      }
      if (q && !map.hasLayer(R)) { R.addTo(map); R._container.style.pointerEvents = 'none'; R._container.classList.add('st-pts'); }
      else if (!q && R && map.hasLayer(R)) { R.remove(); alvos = []; }
      // (a NAE com a Faixa ou a Inspeção: só os números, e quem pinta as linhas não é o conjN, que é quem lia o nae.txt;
      // ler aqui também: o mesmo arquivo, uma leitura só, leArq)
      if (q) { if (cams.has('man')) pedeDados('executadas'); if (cams.has('imn')) pedeDados('manutencao'); if (cams.has('fogo')) pedeDados('focos'); if (cams.has('nae')) pedeDados('nae'); pede(); }
    }
    // as OS de faixa (osfaixa.json, 2 MB) só quando a Faixa está ligada e o zoom chega ao delas
    const querOs = () => cams.has('faixa') && map.getZoom() >= Z_OS;
    function pede() { if (!R || !map || !map.hasLayer(R) || pedido) return; pedido = requestAnimationFrame(() => { pedido = 0; desenha(); }); }
    function desenha() {
      const x = R && R._ctx, b = R && R._bounds;
      if (!x || !b || !map.hasLayer(R)) return;
      x.save(); x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, R._container.width, R._container.height); x.restore();
      alvos = [];
      const z = map.getZoom(), po = map.getPixelOrigin(), num = z >= Z_NUM, lado = z < 9 ? 4 : z < 12 ? 5.5 : 6.5;
      const x0 = b.min.x - 30, y0 = b.min.y - 30, x1 = b.max.x + 30, y1 = b.max.y + 30, k = Math.pow(2, z) * 256;
      const proj = (la, lo) => { const X = (lo + 180) / 360 * k, sn = Math.sin(la * Math.PI / 180), Y = (0.5 - Math.log((1 + sn) / (1 - sn)) / (4 * Math.PI)) * k; return [X - po.x, Y - po.y, X, Y]; };
      const fora = cod => !!(escopo && cod && !escopo.has(cod));
      // pontos de uma camada juntos por célula: val(i) → [cor, n] ou null; a da célula, a de maior (maior) ou menor índice
      const junta = (n, ll, val, cel, maior) => {
        const cs = new Map();
        for (let i = 0; i < n; i++) {
          const [la, lo, cod] = ll(i), [px, py, X, Y] = proj(la, lo);
          if (px < x0 || py < y0 || px > x1 || py > y1) continue;
          const v = val(i);
          if (!v) continue;
          const kk = cel ? Math.floor(X / cel) + ',' + Math.floor(Y / cel) + (fora(cod) ? 'f' : '') : i;
          let c = cs.get(kk);
          if (!c) cs.set(kk, c = { x: 0, y: 0, q: 0, n: 0, cor: v[0], al: cod, fora: fora(cod), als: new Set(), v: [] });
          c.x += px; c.y += py; c.q++; c.n += v[1]; c.als.add(cod); c.v.push(v);
          if (maior ? v[0] > c.cor : v[0] < c.cor) c.cor = v[0];
        }
        return [...cs.values()].map(c => Object.assign(c, { x: c.x / c.q, y: c.y / c.q }));
      };
      const losango = (cx, cy, h, cor) => {
        x.beginPath(); x.moveTo(cx, cy - h); x.lineTo(cx + h, cy); x.lineTo(cx, cy + h); x.lineTo(cx - h, cy); x.closePath();
        x.lineWidth = lado > 5 ? 4.5 : 3; x.strokeStyle = '#0b0f14'; x.stroke();
        x.lineWidth = lado > 5 ? 2 : 1.3; x.strokeStyle = '#fff'; x.stroke();
        x.fillStyle = cor; x.fill();
      };
      const pilula = (cx, cy, t, fundo, borda) => {
        x.font = '700 10px ui-monospace,Menlo,Consolas,monospace';
        const w = Math.max(16, x.measureText(t).width + 8), l = cx - w / 2, tp = cy - 8, r = 8;
        x.beginPath(); x.moveTo(l + r, tp); x.arcTo(l + w, tp, l + w, tp + 16, r); x.arcTo(l + w, tp + 16, l, tp + 16, r); x.arcTo(l, tp + 16, l, tp, r); x.arcTo(l, tp, l + w, tp, r); x.closePath();
        x.fillStyle = fundo; x.fill(); x.lineWidth = 1.5; x.strokeStyle = borda; x.stroke();
        x.fillStyle = '#fff'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(t, cx, cy + 0.5); x.textAlign = 'start';
        return w;
      };
      const desenhaLos = (lista, cores, dx, html) => {
        for (const c of lista) {
          x.globalAlpha = c.fora ? OP_FORA() : 1;
          const cx = c.x + dx, cy = c.y + dx, h = c.q > 1 ? lado * 1.25 : lado;
          if (c.q > 1) losango(cx + 3, cy + 3, h, '#fff');
          losango(cx, cy, h, cores[c.cor]);
          alvos.push({ x: cx, y: cy, r: h + 4, al: c.al, html: html(c) });
        }
        if (num) for (const c of lista) {
          if (c.n < 2) continue;
          x.globalAlpha = c.fora ? OP_FORA() : 1;
          const t = String(c.n);
          x.font = '700 10px ui-monospace,Menlo,Consolas,monospace';
          const w = Math.max(16, x.measureText(t).width + 8);
          pilula(c.x + dx + (c.q > 1 ? 8 : 6) + w / 2, c.y + dx - (c.q > 1 ? 21 : 18) + 8, t, '#0b0f14', '#fff');
        }
      };
      const nomeAls = c => `${[...c.als].slice(0, 3).map(esc).join(', ')}${c.als.size > 3 ? ` e mais ${c.als.size - 3}` : ''}`;
      // NAE (os números dos trechos): com a Faixa ou a Inspeção pintando as linhas, em qualquer zoom; sozinha, de perto
      const N = DADOS.nae;
      if (cams.has('nae') && N && (dono() !== 'nae' || num)) {
        const ts = [];
        for (const a of N.als) for (const t of a.tr) { if (naeDe(t) > 0 && !clsOff.has(t.cls)) { if (!t._mp) t._mp = t.pt || meioDe(t.ls) || null; if (t._mp) ts.push(t); } }
        const lista = junta(ts.length, i => [ts[i]._mp[0], ts[i]._mp[1], ts[i].al], i => [0, naeDe(ts[i])], z < 15 ? 44 : 0, true);
        x.textBaseline = 'middle';
        for (const c of lista) {
          x.globalAlpha = c.fora ? OP_FORA() : 1;
          const w = pilula(c.x, c.y, NF0.format(c.n), '#b91c1c', '#fff');
          alvos.push({ x: c.x, y: c.y, r: w / 2 + 3, al: c.al, html: `<span class="h"><b>${NF0.format(c.n)} NAE</b></span><small>${c.q} trecho${c.q > 1 ? 's' : ''} T1/T2${naeRam.on ? ' (com os ramais)' : ''} · ${nomeAls(c)}</small>` });
        }
      }
      const G = DADOS.manutencao;
      if (cams.has('imn') && G) {
        const sits = MN_SIT.map((s0, i) => i).filter(i => !mntOff.has(MN_SIT[i]));
        const lista = junta(G.al.length, i => [G.la[i], G.lo[i], G.cods[G.al[i]]], i => {
          let n = 0, pior = -1;
          for (const j of sits) { const v = G.ns[4 * i + j]; if (v) { n += v; if (pior < 0) pior = j; } }
          return n ? [pior, n] : null;
        }, z < 15 ? 44 : 0, false);
        desenhaLos(lista, MN_COR, 0, c => `<span class="h"><b>Insp→manut</b><i>${NF0.format(c.n)} OS</i></span><small class="st-fx-t"><i style="background:${MN_COR[c.cor]}"></i>${MN_NOME[MN_SIT[c.cor]]}` +
          `${c.q > 1 ? ` (a pior de ${c.q} postes)` : ''}</small><small>${nomeAls(c)}</small>`);
      }
      const E = DADOS.executadas;
      if (cams.has('man') && E) {
        const on = a => !manOff.has(a);
        const lista = junta(E.al.length, i => [E.la[i], E.lo[i], E.cods[E.al[i]]], i => {
          let n = 0, ano = -Infinity;
          for (let j = E.ini[i]; j < E.ini[i + 1]; j++) if (on(E.ys[j])) { n += E.ns[j]; if (E.ys[j] > ano) ano = E.ys[j]; }
          return n ? [ano, n] : null;
        }, z < 17 ? 44 : 0, true);
        const anos = E.anos.slice().sort((a, b) => a - b), cores = {};
        anos.forEach(a => { cores[a] = exCorAno(a); });
        desenhaLos(lista, cores, G && cams.has('imn') ? 7 : 0, c => `<span class="h"><b>Manutenção</b><i>${NF0.format(c.n)} serviço${c.n > 1 ? 's' : ''}</i></span>` +
          `<small class="st-fx-t"><i style="background:${exCorAno(c.cor)}"></i>${c.cor > 0 ? 'o mais recente em ' + c.cor : exRot(c.cor)}${c.q > 1 ? ` · ${c.q} ativos` : ''}</small><small>${nomeAls(c)}</small>`);
      }
      // OS de limpeza de faixa (pedido do usuário: "à medida que eu me aproximo ou clico não tô conseguindo ver a OS de
      // faixa executada ou criada"): de perto (Z_OS), um quadradinho no ponto de início de cada OS: executada na cor do ano
      // da execução (a vista Por ano), aberta (criada, programada, despachada, a reprogramar) branca com o anel laranja, por
      // cima. Juntas na mesma célula de 16 px: a de cima e o número. O mouse mostra a OS e o traço dela (realcaOs)
      if (querOs()) {
        if (!OSF) carregaOsf().catch(() => {});
        else {
          const cel = new Map(), lado2 = z < 14 ? 4.5 : 5.5;
          for (const o of OSF.os) {
            if (!o.ll) continue;
            const [px, py] = proj(o.ll[0], o.ll[1]);
            if (px < x0 || py < y0 || px > x1 || py > y1) continue;
            const kk = Math.round(px / 16) + ',' + Math.round(py / 16);
            const c = cel.get(kk);
            if (!c) cel.set(kk, { x: px, y: py, os: [o] }); else c.os.push(o);
          }
          const cs2 = [...cel.values()].map(c => { c.os.sort((a, b) => (a.aberta - b.aberta) || (a.ano - b.ano)); c.o = c.os[c.os.length - 1]; return c; })
            .sort((a, b) => a.o.aberta - b.o.aberta);
          for (const c of cs2) {
            const o = c.o, h = o.aberta ? lado2 + 1 : lado2, fora0 = fora(o.al);
            x.globalAlpha = fora0 ? OP_FORA() : 1;
            x.beginPath(); x.rect(c.x - h - 1.5, c.y - h - 1.5, 2 * h + 3, 2 * h + 3); x.fillStyle = '#0b0f14'; x.fill();
            x.beginPath(); x.rect(c.x - h, c.y - h, 2 * h, 2 * h);
            x.fillStyle = o.aberta ? '#f08a5d' : '#fff'; x.fill();
            x.beginPath(); x.rect(c.x - h + 1.6, c.y - h + 1.6, 2 * h - 3.2, 2 * h - 3.2);
            x.fillStyle = o.aberta ? '#fff' : corAno(o.ano); x.fill();
            if (o.aberta) { x.beginPath(); x.arc(c.x, c.y, Math.max(1.6, h / 2.6), 0, Math.PI * 2); x.fillStyle = '#f08a5d'; x.fill(); }
            if (c.os.length > 1 && num) pilula(c.x + h + 9, c.y - h - 5, String(c.os.length), '#0b0f14', '#fff');
            const ab = c.os.filter(q => q.aberta).length;
            alvos.push({ x: c.x, y: c.y, r: h + 5, al: o.al, os: o.n, html: `<span class="h"><b class="cod">${esc(o.n)}</b><i>${OS_SIT[o.s] || ''}</i></span>` +
              `<small class="st-fx-t"><i style="background:${o.aberta ? '#f08a5d' : corAno(o.ano)}"></i>OS de limpeza de faixa · ${esc(o.al)}</small>` +
              `<small>${o.aberta ? (o.cr ? 'Criada em ' + dataBr(o.cr) : 'Aberta') : 'Executada em ' + dataBr(o.ex)}${o.km ? ' · ' + NF1.format(o.km) + ' km' : o.m ? ' · ' + kmTxt(o.m) : ''}${o.eq ? ' · ' + esc(o.eq) : ''}</small>` +
              `<small>${esc([o.ini ? 'Início ' + o.ini : '', o.abr].filter(Boolean).join(' · '))}${o.c === 'prem' ? ' (premissa: descrição sem km e ativos)' : ''}</small>` +
              (c.os.length > 1 ? `<small class="c">${c.os.length} OS aqui${ab ? ` (${ab} aberta${ab > 1 ? 's' : ''})` : ''} · clique para ver no cartão</small>` : '<small class="c">Clique para ver no cartão do alimentador</small>') });
          }
        }
      }
      if (cams.has('fogo') && DADOS.focos) {
        const fs = focosVis(true).sort((a, b) => a.t - b.t), rr = z < 10 ? 4 : 5.5, cs = new Map();
        for (const f of fs) {
          const [px, py] = proj(f.la, f.lo);
          if (px < x0 || py < y0 || px > x1 || py > y1) continue;
          const kk = Math.round(px / 6) + ',' + Math.round(py / 6);
          const c = cs.get(kk) || (cs.set(kk, { x: px, y: py, n: 0, f }), cs.get(kk));
          c.n++; c.f = f;                                    // (o mais novo do lugar tem a vez)
        }
        // (a bolinha com a chama: chama.js, um desenho pronto por idade e tamanho, só copiado aqui; os mais velhos por baixo)
        const CH = window.ARGOS_CHAMA, dpr = window.devicePixelRatio || 1;
        for (const c of cs.values()) {
          const f = c.f;
          x.globalAlpha = f.fora ? OP_FORA() : 1;
          let raio = rr;
          if (CH) {
            const d = CH.tam(f.idade, z), sp = CH.sprite(f.idade, d, dpr), w = sp.width / dpr;
            x.drawImage(sp, c.x - w / 2, c.y - w / 2, w, w);
            raio = d / 2;
          } else {
            x.beginPath(); x.arc(c.x, c.y, rr, 0, Math.PI * 2);
            x.fillStyle = corFo(f.idade); x.fill();
            x.lineWidth = f.idade === 2 ? 2.5 : 2; x.strokeStyle = f.idade === 2 ? '#7c2d12' : '#fff'; x.stroke();
          }
          alvos.push({ x: c.x, y: c.y, r: raio + 3, al: f.al, html: `<span class="h"><b>Foco de calor · ${esc(f.sat)}</b></span><small class="st-fx-t"><i style="background:${corFo(f.idade)}"></i>${brD(f.t)} · ${FO_IDADE[f.idade]}</small>` +
            `<small>${f.fx === 'sob' ? 'Sob a rede' : f.fx === '1km' ? 'Até 1 km da rede' : 'De 1 a 5 km da rede'}${f.al ? ' · ' + esc(f.al) + (f.tr ? ' ' + esc(f.tr) : '') : ''}${c.n > 1 ? ` · ${c.n} leituras aqui` : ''}</small>` });
        }
      }
      x.globalAlpha = 1;
    }
    // o ponto embaixo do mouse (px da caixa): o mais perto, dentro do alcance dele
    function em(cp) {
      if (!R || !map.hasLayer(R) || !alvos.length || !cp || map._animatingZoom) return null;
      const p = map.containerPointToLayerPoint(cp);
      let best = null, bd = Infinity;
      for (const a of alvos) { const d = Math.hypot(a.x - p.x, a.y - p.y); if (d <= a.r && d < bd) { bd = d; best = a; } }
      return best;
    }
    return { sinc, pede, em, alvos: () => alvos.slice(), ligado: () => !!(R && map && map.hasLayer(R)) };
  })();
  const extraPts = e => { const p = pontos.em(e && e.containerPoint); return p ? `<small class="c">${p.html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()}</small>` : ''; };
  // anos da Inspeção ou a NAE com os ramais mudaram na legenda: o estilo das linhas de novo
  function restilizaV() {
    if (!map) return;
    grupos.forEach(g => g.forEach(pl => { if (pl._stV) pl.setStyle(estiloDe(pl, false)); }));
  }
  // T1 ou T2 desligado nos botões de classe: as linhas dele somem (sem mouse nem clique) em qualquer camada; os pedaços da
  // Inspeção (o arquivo não diz a classe) e os pontos ficam, como nas camadas dos outros no mapa do alimentador
  const classeDe = pl => pl._stC || (pl._stCls === 'T1' || pl._stCls === 'T2' ? pl._stCls : null);
  const interativa = pl => !(pl._stV === 'inspB' || pl._stK === 'cri' || pl._stK === 'pend');
  const estiloDe = (pl, on) => {
    const st = estiloDe0(pl, on);
    if (clsOff.size && clsOff.has(classeDe(pl))) return Object.assign({}, st, { opacity: 0, fillOpacity: 0, contorno: null, interactive: false });
    return Object.assign({}, st, { interactive: interativa(pl) });
  };
  const estiloDe0 = (pl, on) => (pl._stV ? estiloV(pl, on) : estiloRede(pl, on) || (pl._stK ? estiloAno(pl, on) : pl._stSit ? estiloSit(pl, on)
    : pl._stPtCor ? Object.assign(estiloLinha('PT', on, pl._stAl), { fillColor: pl._stPtCor }) : estiloLinha(pl._stCls, on, pl._stAl, pl._stSit)));
  // vista Vencimento: o mesmo traço da vista Por ano (5 px com o contorno escuro, mais fino de longe; o sem registro mais fino)
  function estiloSit(pl, on) {
    const cod = pl._stAl, fora = !!(escopo && cod && !escopo.has(cod)), z = map.getZoom(), k = z < 8 ? 0.42 : z < 10 ? 0.55 : z < 12 ? 0.75 : 1;
    const f = fora ? OP_FORA() : 1, sem = pl._stSit === 'sem', w = (sem ? 3 : 5) * k, op = (sem ? 0.9 : 1) * f;
    if (on) return { color: '#ffffff', weight: w + 2.4, opacity: 1, contorno: null, dashArray: null, _dashArray: null };
    return { color: SIT_COR[pl._stSit], weight: w, opacity: op, contorno: { color: '#0b0f14', weight: w + 4 * k, opacity: 0.75 * op }, dashArray: null, _dashArray: null };
  }
  // aplica: já muda o estilo das linhas (no voo entre níveis fica para o pouso, que redesenha as linhas de qualquer jeito:
  // um redesenho só, e não um no 1º quadro do voo e outro no pouso)
  function poeEscopo(aplica = true) {
    const a = areaDe(niv);
    escopo = !a ? null : a.tipo === 'mun' ? alsDe([a.m]) : a.als;
    if (aplica) estilizaLinhas();
    pontos.pede();
  }
  // o estilo novo das linhas pede ao canvas um redesenho no próximo quadro (pede: o pedido feito antes do fim do movimento);
  // quando o fim do movimento (moveend) já as redesenhou todas com ele (o pedido foi consumido), esse segundo redesenho
  // inteiro é trabalho dobrado e sai
  function semRedesenhoDobrado(pede) {
    if (rend && pede && rend._redrawRequest !== pede) L.Util.cancelAnimFrame(pede);
  }
  function estilizaLinhas() {
    if (!map) return;
    grupos.forEach(g => g.forEach(pl => pl.setStyle(estiloDe(pl, false))));
    if (niv.mun && escopo) escopo.forEach(cod => { const g = grupos.get(cod); if (g) g.forEach(pl => pl.bringToFront()); });
  }
  // canvas das linhas, redesenhado no fim de cada movimento (o pouso do voo entre níveis, o fim do zoom da roda, da pinça, do
  // duplo clique) sem travar: o desenho novo é feito fora da tela enquanto o de antes fica nela, esticado como no zoom do
  // Leaflet, e entra de uma vez, pronto, com o mesmo desenho que o redesenho inteiro do Leaflet faria. Era o maior quadro de
  // cada passo (todas as linhas num quadro só, num canvas de 2× a caixa, ×2 na tela de alta densidade). Na roda seguida, o
  // passo seguinte larga o trabalho do anterior: só a vista em que o mapa para é desenhada. Depois de um arrasto (o mesmo
  // zoom), se o desenho de antes ainda cobre a caixa com folga, nada é refeito. Zoom e viewreset no meio largam o trabalho.
  // - Com OffscreenCanvas (o normal): o desenho vai para um worker, o "pintor". A página só recorta e simplifica as linhas
  //   (o Leaflet: as mesmas partes que o mouse e o clique usam) e manda as partes e os estilos; o pintor faz as operações do
  //   L.Canvas._draw, na mesma ordem (cada camada: o caminho e o traço com a opacidade, a largura e a cor dela; os pontos, o
  //   círculo com o preenchimento e o traço) e devolve a imagem (ImageBitmap), que entra num canvas "bitmaprenderer" sem
  //   cópia. O canvas do Leaflet fica por cima, transparente, só para o mouse. Um estilo mudado (o nível) pede outro desenho.
  // - Sem OffscreenCanvas: o desenho em partes aqui, num canvas à parte, um lote por quadro; um pedido de redesenho no meio
  //   termina o trabalho na hora.
  function pintaLinhas(tela, m) {
    const traco = (x, e) => {
      x.setLineDash(e[5] || []);
      x.lineCap = 'round'; x.lineJoin = 'round';
      if (e[6]) { x.globalAlpha = e[8]; x.lineWidth = e[7]; x.strokeStyle = e[6]; x.stroke(); }   // o contorno escuro por baixo (vista Por ano)
      x.globalAlpha = e[2]; x.lineWidth = e[1]; x.strokeStyle = e[0]; x.stroke();
    };
    const x = tela.getContext('2d'), Ls = m.L, P = m.P, C = m.C, E = m.E;
    x.setTransform(1, 0, 0, 1, 0, 0);
    x.clearRect(0, 0, m.W, m.H);
    x.setTransform(m.k, 0, 0, m.k, -m.bx * m.k, -m.by * m.k);
    x.save();
    let ip = 0, ic = 0;
    for (let i = 0; i < Ls.length; i += 3) {
      const e = E[Ls[i + 1]], n = Ls[i + 2];
      x.beginPath();
      if (Ls[i] === 1) {                                    // polilinha: n partes
        for (let k = 0; k < n; k++) {
          const q = P[ip++];
          for (let j = 0; j < q; j++, ic += 2) { if (j) x.lineTo(C[ic], C[ic + 1]); else x.moveTo(C[ic], C[ic + 1]); }
        }
        traco(x, e);
      } else {                                              // ponto: centro e raio
        x.arc(C[ic], C[ic + 1], C[ic + 2], 0, Math.PI * 2, false);
        ic += 3;
        x.globalAlpha = e[4]; x.fillStyle = e[3]; x.fill('evenodd');
        traco(x, e);
      }
    }
    x.restore();
    return tela.transferToImageBitmap();
  }
  // o worker: desenha o último pedido (os do meio, que chegam juntos, ficam de fora) e devolve a imagem
  function Pintor(posta) {
    let tela = null, pedido = null, vez = 0;
    const pinta = () => {
      vez = 0;
      const m = pedido;
      pedido = null;
      if (!m) return;
      if (m.solta) { tela = null; return; }
      const t0 = performance.now();
      if (!tela || tela.width !== m.W || tela.height !== m.H) tela = new OffscreenCanvas(m.W, m.H);
      const bm = pintaLinhas(tela, m);
      posta({ id: m.id, bm, ms: performance.now() - t0 }, [bm]);
    };
    return m => { pedido = m; if (!vez) vez = setTimeout(pinta, 0); };
  }
  // com OffscreenCanvas e o canvas "bitmaprenderer", a imagem das linhas sempre vem de pintaLinhas (no worker; sem ele, aqui)
  // e entra na tela sem cópia; sem eles, o canvas do Leaflet como sempre (o fim do movimento desenhado em partes)
  const temOC = (() => { try { const o = new OffscreenCanvas(1, 1); return !!(o.getContext('2d') && o.transferToImageBitmap && document.createElement('canvas').getContext('bitmaprenderer')) && !window.__satSemPintor; } catch (e) { return false; } })();
  let pintor = null, pintorFalhou = false, telaLocal = null;
  const pintaAqui = d => {
    if (!telaLocal || telaLocal.width !== d.W || telaLocal.height !== d.H) telaLocal = new OffscreenCanvas(d.W, d.H);
    return pintaLinhas(telaLocal, d);
  };
  const comPintor = () => {
    if (pintor || pintorFalhou) return pintor;
    try {
      if (!temOC || typeof Worker !== 'function') throw new Error('sem OffscreenCanvas');
      const u = URL.createObjectURL(new Blob([`'use strict';\nconst pintaLinhas = ${pintaLinhas};\nconst recebe = (${Pintor})((m, t) => postMessage(m, t || []));\nonmessage = e => recebe(e.data);\n`], { type: 'text/javascript' }));
      pintor = new Worker(u);
      URL.revokeObjectURL(u);
      pintor.onmessage = e => { if (rend) rend._pintado(e.data); else if (e.data.bm) e.data.bm.close(); };
      pintor.onerror = e => { e.preventDefault(); pintorFalhou = true; pintor = null; if (rend) rend._semPintor(); };
    } catch (e) { pintorFalhou = true; pintor = null; }
    return pintor;
  };
  let Tela = null, FORA = null;
  const telaLinhas = opc => new (Tela || (FORA = L.bounds([-1e9, -1e9], [-1e9, -1e9]), Tela = L.Canvas.extend({
    // modo imagem (com OffscreenCanvas): a tela das linhas é um canvas "bitmaprenderer" (a imagem do pintor entra sem
    // cópia); o canvas do Leaflet fica por cima, transparente e sem desenho (1 px), só para o mouse e o clique nas linhas
    _initContainer() {
      L.Canvas.prototype._initContainer.call(this);
      if (!temOC) return;
      const v = this._img = document.createElement('canvas');
      v.className = 'leaflet-zoom-animated st-img';
      v.style.pointerEvents = 'none';
      this._bmr = v.getContext('bitmaprenderer');
      this._container.style.opacity = '0';
    },
    onAdd() {
      L.Canvas.prototype.onAdd.call(this);
      if (this._img && this._img.parentNode !== this._container.parentNode) this._container.before(this._img);
    },
    _destroyContainer() { this._largaPartes(); if (this._img) this._img.remove(); return L.Canvas.prototype._destroyContainer.call(this); },
    // a imagem acompanha o canvas do Leaflet (posição e escala)
    _espelha() { if (this._img) this._img.style.transform = this._container.style.transform; },
    _updateTransform(c, z) { L.Canvas.prototype._updateTransform.call(this, c, z); this._espelha(); },
    // o canvas do Leaflet no lugar e no tamanho (CSS) do desenho b; no modo imagem, sem bitmap (só a área do mouse)
    _poeCaixa(b, k) {
      const e = this._container, sz = b.getSize();
      L.DomUtil.setPosition(e, b.min);
      if (this._img) { e.width = e.height = 1; }
      else {
        e.width = k * sz.x; e.height = k * sz.y;
        if (k === 2) this._ctx.scale(2, 2);
        this._ctx.translate(-b.min.x, -b.min.y);
      }
      e.style.width = sz.x + 'px'; e.style.height = sz.y + 'px';
      this._espelha();
    },
    _update() {
      const J = this._job, mp = this._map;
      if (J) this._largaPartes();
      if (mp._animatingZoom && this._bounds) return;        // (o fim da animação do zoom chama de novo)
      // arrasto: o desenho na tela (vis) é deste zoom e desta origem dos pixels e ainda cobre a caixa com 15% de folga
      const vis = this._vis, sujo = this._sujo;
      this._sujo = false;
      if (vis && !sujo && !this._semPartes && vis.z === mp.getZoom() && vis.po.equals(mp.getPixelOrigin())) {
        const t = mp.getSize(), a = mp.containerPointToLayerPoint([0, 0]), f = t.multiplyBy(0.15), b = vis.b;
        // (no lugar exato do desenho: o _onZoom de um voo que voltou à mesma vista o deixa com fração de pixel)
        if (a.x - f.x >= b.min.x && a.y - f.y >= b.min.y && a.x + t.x + f.x <= b.max.x && a.y + t.y + f.y <= b.max.y) {
          L.DomUtil.setPosition(this._container, b.min);
          this._espelha();
          return;
        }
      }
      if (!this._img && (!this._bounds || this._semPartes || !(this._partes || this._sempre))) {
        this._partes = false;
        L.Canvas.prototype._update.call(this);
        this._vis = { z: mp.getZoom(), po: mp.getPixelOrigin(), b: this._bounds };
        if (this._aoAtualizar) this._aoAtualizar();
        return;
      }
      this._partes = false;
      // os limites novos (os de L.Renderer._update); centro e zoom ficam os de antes até a troca: o transform do canvas
      // na tela segue o do conteúdo de antes
      const pd = this.options.padding, t = this._map.getSize(), min = this._map.containerPointToLayerPoint(t.multiplyBy(-pd)).round();
      const b = this._bounds = new L.Bounds(min, min.add(t.multiplyBy(1 + 2 * pd)).round()), sz = b.getSize(), m = L.Browser.retina ? 2 : 1;
      if (this._redrawRequest) { L.Util.cancelAnimFrame(this._redrawRequest); this._redrawRequest = null; }
      this._redrawBounds = null;
      const novo = { b, m, c: this._map.getCenter(), z: this._map.getZoom(), po: this._map.getPixelOrigin(), prontas: [] };
      if (!this._center) { this._center = novo.c; this._zoom = novo.z; this._poeCaixa(b, m); }   // (o 1º: a caixa já no lugar)
      if (this._img) this._prepara(b); else for (const id in this._layers) this._layers[id]._update();   // recorte e simplificação (o toque já vale)
      if (this._img) {
        const d = this._serializa(b, m), W = comPintor();
        if (W && !this._semPartes) {                        // no worker
          const job = this._job = Object.assign(novo, { id: (this._nPed = (this._nPed || 0) + 1), pintor: true });
          d.id = job.id;
          W.postMessage(d, [d.L.buffer, d.P.buffer, d.C.buffer]);
        } else this._troca(novo, pintaAqui(d));          // (sem worker, ou o viewreset: aqui mesmo)
        if (this._aoAtualizar) this._aoAtualizar();
        return;
      }
      // (o canvas à parte fica guardado enquanto o satélite está aberto: sem alocar 13 MB a cada pouso)
      const cv = this._cvPartes || (this._cvPartes = document.createElement('canvas'));
      if (cv.width !== m * sz.x || cv.height !== m * sz.y) { cv.width = m * sz.x; cv.height = m * sz.y; }
      const ctx = cv.getContext('2d', { willReadFrequently: true });
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, cv.width, cv.height);
      ctx.setTransform(m, 0, 0, m, -b.min.x * m, -b.min.y * m);
      this._job = Object.assign(novo, { cv, ctx, no: this._drawFirst, raf: 0, lote: this._lote || 3000 });
      this._job.raf = L.Util.requestAnimFrame(this._passoPartes, this);
      if (this._aoAtualizar) this._aoAtualizar();
    },
    _passoPartes(tudo) {
      const J = this._job;
      if (!J) return;
      const ctx0 = this._ctx, t0 = performance.now();
      this._ctx = J.ctx;
      this._drawing = true;
      // um lote de pontos por quadro (o custo do desenho segue o número de pontos das linhas à vista), do tamanho que cabe em
      // ~25 ms medidos no lote anterior: no PC, poucos quadros; no celular lento, mais
      let pts = 0;
      for (; J.no && (tudo === true || pts < J.lote); J.no = J.no.next) {
        const l = J.no.layer;
        l._updatePath();
        if (l._parts) for (const pt of l._parts) pts += pt.length; else pts += 20;
      }
      this._drawing = false;
      this._ctx = ctx0;
      if (J.no) {
        J.ctx.getImageData(0, 0, 1, 1);                     // (o lote vira pixels neste quadro, sem acumular para a troca)
        J.lote = this._lote = Math.max(1000, Math.min(60000, Math.round(pts * 25 / Math.max(1, performance.now() - t0))));
        J.raf = L.Util.requestAnimFrame(this._passoPartes, this);
        return;
      }
      this._troca(J, J.cv);
    },
    // as camadas na ordem do desenho, para o pintor: L (tipo, estilo, nº de partes), P (pontos de cada parte), C (as
    // coordenadas, px da camada) e E (os estilos: cor, largura, opacidade, cor e opacidade do preenchimento)
    _serializa(b, k) {
      let nl = 0, np = 0, nc = 0;
      for (let o = this._drawFirst; o; o = o.next) {
        const l = o.layer;
        if (l._parts) { if (!l._parts.length) continue; nl++; np += l._parts.length; for (const q of l._parts) nc += 2 * q.length; }
        else if (l._point && !l._empty()) { nl++; nc += 3; }
      }
      const Ls = new Int32Array(nl * 3), P = new Int32Array(np), C = new Float64Array(nc), E = [], ie = new Map();
      let il = 0, ip = 0, ic = 0;
      const estilo = op => {
        const c = op.contorno, d = op._dashArray || null;
        const ch = `${op.color}|${op.weight}|${op.opacity}|${op.fillColor}|${op.fillOpacity}|${d}|${c ? c.color + c.weight + c.opacity : ''}`;
        let i = ie.get(ch);
        if (i === undefined) { ie.set(ch, i = E.length); E.push([op.color, op.weight, op.opacity, op.fillColor || op.color, op.fillOpacity, d, c ? c.color : null, c ? c.weight : 0, c ? c.opacity : 0]); }
        return i;
      };
      for (let o = this._drawFirst; o; o = o.next) {
        const l = o.layer, op = l.options;
        if (l._parts) {
          if (!l._parts.length) continue;
          Ls[il++] = 1; Ls[il++] = estilo(op); Ls[il++] = l._parts.length;
          for (const q of l._parts) { P[ip++] = q.length; for (const pt of q) { C[ic++] = pt.x; C[ic++] = pt.y; } }
        } else if (l._point && !l._empty()) {
          Ls[il++] = 2; Ls[il++] = estilo(op); Ls[il++] = 1;
          C[ic++] = l._point.x; C[ic++] = l._point.y; C[ic++] = Math.max(Math.round(l._radius), 1);
        }
      }
      const sz = b.getSize();
      return { W: k * sz.x, H: k * sz.y, k, bx: b.min.x, by: b.min.y, L: Ls, P, C, E };
    },
    // a imagem do pintor: entra se ainda é a do pedido de agora
    _pintado(r) {
      const J = this._job;
      if (!J || !J.pintor || r.id !== J.id || !this._map) { if (r.bm) r.bm.close(); return; }
      this._troca(J, r.bm);
    },
    // a troca: o que L.Canvas._update faria, com o desenho já pronto (img: a imagem do pintor, ou o canvas à parte no modo
    // sem imagem, quando os estilos mudados no meio são redesenhados na área deles)
    _troca(J, img) {
      this._job = null;
      this._center = J.c; this._zoom = J.z;
      if (this._img) {
        const sz = J.b.getSize(), v = this._img;
        v.width = img.width; v.height = img.height;
        this._bmr.transferFromImageBitmap(img);
        v.style.width = sz.x + 'px'; v.style.height = sz.y + 'px';
        this._poeCaixa(J.b, J.m);
        this._redrawBounds = null;
        if (J.sujo) { this._sujo = true; this._pedeDesenho(); }   // (um estilo mudou enquanto o pintor desenhava)
      } else {
        this._poeCaixa(J.b, J.m);
        this._ctx.save(); this._ctx.setTransform(1, 0, 0, 1, 0, 0); this._ctx.drawImage(img, 0, 0); this._ctx.restore();
        if (img.close) img.close();
        if (this._redrawBounds) this._redraw();
      }
      this._vis = { z: J.z, po: J.po, b: J.b };
      J.prontas.forEach(f => f());
    },
    _semPintor() { const J = this._job; if (J && J.pintor) { this._job = null; this._sujo = true; this._update(); J.prontas.forEach(f => f()); } },
    _largaPartes() {                                        // larga o trabalho: o canvas segue com o desenho de antes
      const J = this._job;
      if (!J) return;
      if (!J.pintor) L.Util.cancelAnimFrame(J.raf);
      this._job = null;
      if (this._redrawBounds || J.sujo) this._sujo = true;   // (um estilo mudou no meio: o próximo fim de movimento redesenha)
      this._redrawBounds = null;
      J.prontas.forEach(f => f());
    },
    soltaPartes() {
      this._largaPartes();
      if (this._cvPartes) this._cvPartes.width = this._cvPartes.height = 0;
      this._cvPartes = null;
      telaLocal = null;
      if (pintor) pintor.postMessage({ solta: true });
    },
    // termina o trabalho agora (o desenho inteiro aqui)
    terminaPartes() {
      const J = this._job;
      if (!J) return;
      if (!J.pintor) { L.Util.cancelAnimFrame(J.raf); this._passoPartes(true); return; }
      this._troca(J, pintaAqui(this._serializa(J.b, J.m)));
    },
    // promessa do fim do trabalho (já resolvida sem trabalho)
    prontas() { const J = this._job; return J ? new Promise(ok => J.prontas.push(ok)) : Promise.resolve(); },
    // um estilo mudou (o nível, a espessura): no modo imagem, o desenho inteiro de novo no próximo quadro (no pintor); no
    // meio de um trabalho dele, um outro logo depois da troca
    _requestRedraw(l) {
      if (this._carregando || !this._map) return;           // (as linhas entrando: o desenho de todas no fim)
      const J = this._job;
      if (this._img) { if (J) J.sujo = true; else this._pedeDesenho(); return; }
      if (J && J.pintor) { this._extendRedrawBounds(l); return; }   // (na troca)
      if (J) this.terminaPartes();
      return L.Canvas.prototype._requestRedraw.call(this, l);
    },
    _pedeDesenho() {
      if (!this._pedido) this._pedido = L.Util.requestAnimFrame(() => { this._pedido = 0; if (this._map && !this._job) { this._sujo = true; this._update(); } });
    },
    _onZoom() { this._largaPartes(); return L.Canvas.prototype._onZoom.call(this); },
    _onAnimZoom(e) { this._largaPartes(); return L.Canvas.prototype._onAnimZoom.call(this, e); },
    // viewreset: a vista nova, desenhada já (as camadas reprojetadas antes)
    // modo imagem: as linhas à vista do desenho b (com 64 px de folga, mais que o toque e o traço) projetadas para a vista de
    // agora (se ainda não foram), recortadas e simplificadas; as de fora ficam sem partes e com a caixa longe (o mouse e o
    // clique passam por elas). No zoom de perto, a maioria nem é projetada
    _prepara(b) {
      const mp = this._map, k = Math.pow(2, mp.getZoom()), po = mp.getPixelOrigin(), ch = mp.getZoom() + '|' + po.x + '|' + po.y;
      const x0 = b.min.x - 64, y0 = b.min.y - 64, x1 = b.max.x + 64, y1 = b.max.y + 64;
      for (const id in this._layers) {
        const l = this._layers[id], z = l._z0box;
        if (z && (z[2] * k - po.x < x0 || z[0] * k - po.x > x1 || z[3] * k - po.y < y0 || z[1] * k - po.y > y1)) {
          l._parts = []; l._pxBounds = FORA; l._projCh = null;
          continue;
        }
        if (z && l._projCh !== ch) { l._project(); l._projCh = ch; }
        l._update();
      }
    },
    _onZoomEnd() { if (!this._img) return L.Canvas.prototype._onZoomEnd.call(this); },
    _reset() {
      this._largaPartes();
      if (!this._img) { this._semPartes = true; try { return L.Canvas.prototype._reset.call(this); } finally { this._semPartes = false; } }
      this._postponeUpdatePaths = false;
      this._sujo = true;
      this._update();                                       // (no pintor; a imagem de antes fica no lugar até a troca)
      if (this._center) this._updateTransform(this._center, this._zoom);
    },
  })))(opc);
  // polilinha com a projeção guardada: os pontos de cada linha projetados uma vez no zoom 0; em cada zoom, a mesma conta do
  // Leaflet (latLngToLayerPoint: o projetado no zoom, arredondado, menos a origem) sem refazer o Mercator de cada ponto (o
  // fim de cada voo e de cada zoom reprojeta todas as linhas)
  let Linha = null;
  // (_z0box: a caixa da linha no zoom 0, para o canvas das linhas saber, sem projetar, se ela está à vista; no modo imagem
  // o zoomend não projeta todas: o canvas projeta só as que estão à vista, no fim do movimento)
  const linhaZ0 = () => Linha || (Linha = L.Polyline.extend({
    getEvents() { return temOC ? { viewreset: this._reset } : L.Polyline.prototype.getEvents.call(this); },
    // o contorno (vista Por ano) antes do traço, com as opções herdadas (as do Leaflet herdam os padrões: stroke, lineCap…)
    _updatePath() {
      const c = this.options.contorno;
      if (c) { const op = this.options; this.options = Object.assign(Object.create(op), c); try { this._renderer._updatePoly(this); } finally { this.options = op; } }
      this._renderer._updatePoly(this);
    },
    _projectLatlngs(lls, out, pb) {
      if (!(lls[0] instanceof L.LatLng)) { for (let i = 0; i < lls.length; i++) this._projectLatlngs(lls[i], out, pb); return; }
      const n = lls.length, m = this._map;
      let w = lls._z0;
      if (!w) {
        w = lls._z0 = new Float64Array(n * 2);
        const bx = this._z0box || (this._z0box = [Infinity, Infinity, -Infinity, -Infinity]);
        for (let i = 0; i < n; i++) {
          const p = m.project(lls[i], 0);
          w[2 * i] = p.x; w[2 * i + 1] = p.y;
          if (p.x < bx[0]) bx[0] = p.x; if (p.y < bx[1]) bx[1] = p.y; if (p.x > bx[2]) bx[2] = p.x; if (p.y > bx[3]) bx[3] = p.y;
        }
      }
      const k = Math.pow(2, m.getZoom()), po = m.getPixelOrigin(), anel = new Array(n);
      for (let i = 0; i < n; i++) { const p = anel[i] = new L.Point(Math.round(w[2 * i] * k) - po.x, Math.round(w[2 * i + 1] * k) - po.y); pb.extend(p); }
      out.push(anel);
    },
  }));
  // Dois conjuntos de linhas, um na tela de cada vez: a rede (o T1 e o T2 de cada alimentador, dados/vizinhos/estado.txt) e,
  // na visão "Limpeza de faixa" do mapa dos municípios, a faixa (os trechos T1 e T2 pela situação da faixa de hoje,
  // dados/redes/faixa.txt: por alimentador, uma polilinha por classe e situação). Cada um é baixado e montado (as
  // polilinhas, sem entrar no mapa) só na 1ª vez que a visão dele aparece com o satélite aberto; a troca põe as do novo
  // no mapa e tira as do outro, em lotes de ~10 ms (uma tarefa só travava a abertura no celular), sem desenhar nada no
  // meio; no fim, o desenho de todas de uma vez (no pintor). grupos, semRede e nLinhas são sempre os do conjunto na tela.
  const novoConj = (nome, carrega, cria) => ({ nome, carrega, cria, grupos: new Map(), semRede: new Set(), camadas: [], n: 0, pronto: false, montando: false, erro: false });
  // Inspeção (conjI: a rede neutra e, por cima, os pedaços inspecionados; precisa do estado.txt e do inspecao.txt), a borda
  // da Inspeção por baixo da Faixa (conjB: só os pedaços) e a NAE (conjN: os trechos T1/T2 do nae.txt)
  const carregaInsp = () => Promise.all([carregaLinhas(), leArq('inspecao')]).then(([rede, I]) => {
    DADOS.inspecao = I;
    const por = new Map(I.als.map(a => [a.cod, a.ps])), vistos = new Set();
    const lista = rede.map(a => { vistos.add(a.cod); return Object.assign({}, a, { ps: por.get(a.cod) || [] }); });
    I.als.forEach(a => { if (!vistos.has(a.cod)) lista.push({ cod: a.cod, T1: [], T2: [], ps: a.ps }); });
    return lista.sort((a, b) => !!a.pt - !!b.pt);                 // (os pontos no fim: por cima)
  });
  const conjR = novoConj('rede', carregaLinhas, criaRede), conjF = novoConj('faixa', carregaFaixa, criaFaixa), conjA = novoConj('ano', carregaFaixa, criaAno);
  const conjI = novoConj('insp', carregaInsp, criaInsp), conjB = novoConj('inspB', () => leArq('inspecao').then(I => (DADOS.inspecao = I).als), criaInspB);
  // (os alimentadores do índice que só têm o ponto na rede e não estão no nae.txt: o ponto neutro, como nas outras camadas)
  const conjN = novoConj('nae', () => Promise.all([carregaLinhas(), leArq('nae')]).then(([rede, N]) => {
    DADOS.nae = N; naeFx = null;
    const tem = new Set(N.als.map(a => a.cod));
    const pts = rede.filter(a => MOSTRA_PT && a.pt && !tem.has(a.cod)).map(a => ({ cod: a.cod, tr: [{ nome: '', cls: 'T1', n: 0, n3: 0, m: 0, ls: [], pt: a.pt, al: a.cod, semDado: true }] }));
    return N.als.concat(pts).sort((a, b) => a.tr.some(t => t.pt) - b.tr.some(t => t.pt));
  }), criaNae);
  conjF.dica = conjA.dica = conjI.dica = conjN.dica = true;  // (a dica do mouse diz o trecho ou o pedaço)
  const CONJS = [conjR, conjF, conjA, conjI, conjB, conjN];
  let ativo = null, ativoX = null, trocando = false, deNovo = false;
  // quem pinta as linhas: a Faixa, a Inspeção, a NAE; só camadas de pontos, a rede neutra; nenhuma, a rede de sempre
  const dono = () => (cams.has('faixa') ? 'faixa' : cams.has('insp') ? 'insp' : cams.has('nae') ? 'nae' : cams.size ? 'neutro' : 'rede');
  const querFaixa = () => cams.has('faixa');
  const montando = () => CONJS.some(c => c.montando) || trocando;
  const querConj = () => { const d = dono(); return d === 'faixa' ? (vistaFx === 'ano' ? conjA : conjF) : d === 'insp' ? conjI : d === 'nae' ? conjN : conjR; };
  const querX = () => (dono() === 'faixa' && cams.has('insp') ? conjB : null);
  let neutroVisto = false;
  // o conjunto da visão aberta na tela (baixa e monta o que faltar; uma troca no meio de outra fica para o fim dela)
  function sincModo() {
    if (!map) return;
    const c = querConj(), x = querX();
    if (!c.pronto) carregaConj(c);
    if (x && !x.pronto) carregaConj(x);
    if (!c.pronto || (x && !x.pronto)) { if (estado === 'on') poeAviso(legenda()); return; }
    if (trocando) { deNovo = true; return; }
    if (ativo !== c || ativoX !== x) troca(c, x);
    else if (neutroVisto !== (dono() === 'neutro')) { neutroVisto = dono() === 'neutro'; estilizaLinhas(); }
  }
  function carregaConj(c) {
    if (c.montando) return;
    c.montando = true;
    c.erro = false;
    c.carrega().then(lista => {
      let i = 0;
      const lote = () => {
        if (!map) return;
        const t0 = performance.now();
        for (; i < lista.length && performance.now() - t0 < 10; i++) c.n += c.cria(lista[i], c);
        if (i < lista.length) { setTimeout(lote, 0); return; }
        if (c.fim) c.fim(c);
        c.pronto = true;
        c.montando = false;
        sincModo();
      };
      lote();
    }).catch(() => {
      c.montando = false;
      c.erro = true;
      if (estado === 'on') poeAviso(legenda());
    });
  }
  function troca(c, x) {
    trocando = true;
    realca(null);
    rend._carregando = true;
    // as que ficam saem antes e voltam na ordem nova (a borda da Inspeção por baixo da Faixa)
    const velhos = [ativo, ativoX].filter(Boolean), fica = velhos.filter(k => k === c || k === x), saem = velhos.filter(k => k !== c && k !== x);
    fica.forEach(k => k.camadas.forEach(pl => pl.remove()));
    const novas = (x ? x.camadas : []).concat(c.camadas);
    neutroVisto = dono() === 'neutro';
    let i = 0;
    const lote = () => {
      if (!map) return;
      const t0 = performance.now();
      for (; i < novas.length && performance.now() - t0 < 10; i++) {
        const pl = novas[i], st = estiloDe(pl, false);
        if (pl._stCls === 'PT') pl.setStyle(st); else L.setOptions(pl, st);   // (a espessura do zoom de agora)
        pl.addTo(map);
      }
      if (i < novas.length) { setTimeout(lote, 0); return; }
      saem.forEach(k => k.camadas.forEach(pl => pl.remove()));
      ativo = c; ativoX = x; semRede = c.semRede; nLinhas = c.n;
      grupos = c.grupos;
      if (x) { grupos = new Map(c.grupos); x.grupos.forEach((g, cod) => grupos.set(cod, g.concat(grupos.get(cod) || []))); }
      trocando = false;
      poeEscopo();
      rend._carregando = false;
      rend._sujo = true;
      rend._update();
      if (estado === 'on') poeAviso(legenda());
      pedeRotulos();
      if (deNovo) { deNovo = false; sincModo(); }
    };
    lote();
  }
  const liga = (pl, cod) => pl.on('mouseover', () => realca(cod)).on('mouseout', () => { if (sobre === cod) realca(null); }).on('click', e => cliqueLinha(cod, e));
  // alimentador sem rede no cadastro (só o ponto do DJ, às vezes fora do estado): sem o ponto no satélite, em nenhuma
  // camada (pedido do usuário: "pontos suspensos" no mapa); ele continua contado no total
  const MOSTRA_PT = false;
  const OPC = () => ({ pane: 'st-linhas', renderer: rend, interactive: true, bubblingMouseEvents: false });
  function criaRede(a, c) {
    const g = [];
    if (a.pt) {                                          // sem rede no cadastro: conta, mas sem o ponto (MOSTRA_PT)
      c.semRede.add(a.cod);
      if (MOSTRA_PT) {
        const pt = L.circleMarker(a.pt, Object.assign(OPC(), estiloLinha('PT', false, a.cod)));
        pt._stCls = 'PT'; pt._stAl = a.cod;
        liga(pt, a.cod);
        g.push(pt);
      }
    }
    for (const cl of ['T2', 'T1']) {                     // o tronco por cima
      if (!a[cl].length) continue;
      const pl = new (linhaZ0())(a[cl], Object.assign(OPC(), { smoothFactor: 1 }, estiloLinha(cl, false, a.cod)));
      pl._stCls = cl; pl._stAl = a.cod;
      liga(pl, a.cod);
      g.push(pl);
    }
    if (g.length) { c.grupos.set(a.cod, g); c.camadas.push(...g); }
    return g.length || a.pt ? 1 : 0;
  }
  // faixa (vista Vencimento): por classe (o T1 por cima) e situação (a mais grave por cima), uma polilinha com os pedaços de
  // todos os trechos dela, cada pedaço na situação dele (sitPedacos); _stTr e _stPc: o trecho e o pedaço de cada linha (a
  // dica acha a mais perto do mouse). Trecho sem pedaços: a linha inteira na situação do trecho
  function criaFaixa(a, c) {
    const g = [], por = {};
    const poe = (t, sit, r, pc) => { const o = por[t.cls + '|' + sit] || (por[t.cls + '|' + sit] = { rs: [], ts: [], ps: [] }); o.rs.push(r); o.ts.push(t); o.ps.push(pc); };
    for (const t of a.tr) {
      if (t.pt) continue;                               // (sem rede no cadastro: na visão Limpeza nada de ponto; pedido do usuário)
      if (t.pec.length) { for (const pc of t.pec) for (const r of pc.ls) poe(t, pc.sit, r, pc); }
      else for (const r of t.ls) poe(t, t.sitV, r, null);
    }
    for (const cl of ['T2', 'T1']) for (const sit of SIT_DESENHO) {
      const o = por[cl + '|' + sit];
      if (!o) continue;
      const pl = new (linhaZ0())(o.rs, Object.assign(OPC(), { smoothFactor: 1 }, estiloLinha(cl, false, a.cod, sit)));
      pl._stCls = cl; pl._stAl = a.cod; pl._stSit = sit; pl._stTr = o.ts; pl._stPc = o.ps;
      liga(pl, a.cod);
      g.push(pl);
    }
    if (g.length) { c.grupos.set(a.cod, g); c.camadas.push(...g); }
    return g.length ? 1 : 0;
  }
  // Inspeção: a rede do alimentador neutra (o T2 e o T1; sem rede no cadastro, o ponto) e, por cima, uma polilinha por
  // conjunto de anos com os pedaços inspecionados (_stTr: o pedaço de cada linha; os da rede, null: "sem inspeção aqui")
  const BASE_I = { base: true };
  function criaInsp(a, c) {
    const g = [];
    for (const cl of ['T2', 'T1']) {
      if (!a[cl] || !a[cl].length) continue;
      const pl = new (linhaZ0())(a[cl], Object.assign(OPC(), { smoothFactor: 1 }));
      pl._stCls = cl; pl._stAl = a.cod; pl._stV = 'neutra'; pl._stAnos = []; pl._stTr = a[cl].map(() => BASE_I);
      L.setOptions(pl, estiloDe(pl, false));
      liga(pl, a.cod);
      g.push(pl);
    }
    for (const p of (a.ps || []).slice().sort((x, y) => (x.anos[0] || 0) - (y.anos[0] || 0))) {   // o ano mais recente por cima
      if (!p.ls.length) continue;
      const pl = new (linhaZ0())(p.ls, Object.assign(OPC(), { smoothFactor: 1 }));
      pl._stCls = 'IN'; pl._stAl = a.cod; pl._stV = 'insp'; pl._stAnos = p.anos; pl._stTr = p.ls.map(() => p);
      L.setOptions(pl, estiloDe(pl, false));
      liga(pl, a.cod);
      g.push(pl);
    }
    if (a.pt && MOSTRA_PT) {                             // sem rede no cadastro: o ponto (por cima)
      const pt = L.circleMarker(a.pt, OPC());
      pt._stCls = 'PT'; pt._stAl = a.cod; pt._stV = 'neutra'; pt._stTr = [BASE_I];
      L.setOptions(pt, estiloDe(pt, false));
      liga(pt, a.cod);
      g.push(pt); c.semRede.add(a.cod);
    }
    if (g.length) { c.grupos.set(a.cod, g); c.camadas.push(...g); }
    return g.length ? 1 : 0;
  }
  function criaInspB(a, c) {
    const g = [];
    for (const p of a.ps.slice().sort((x, y) => (x.anos[0] || 0) - (y.anos[0] || 0))) {
      if (!p.ls.length) continue;
      const pl = new (linhaZ0())(p.ls, Object.assign(OPC(), { smoothFactor: 1, interactive: false }));
      pl._stCls = 'IN'; pl._stAl = a.cod; pl._stV = 'inspB'; pl._stAnos = p.anos;
      L.setOptions(pl, estiloDe(pl, false));
      g.push(pl);
    }
    if (g.length) { c.grupos.set(a.cod, g); c.camadas.push(...g); }
    return g.length ? 1 : 0;
  }
  // NAE: uma polilinha por trecho (_stNae: o trecho; _stTr: ele em cada linha); o alimentador sem linha, o ponto do maior
  // trecho. A ordem do desenho (conjN.fim): os sem NAE embaixo, os de mais NAE por cima
  function criaNae(a, c) {
    const g = [];
    for (const t of a.tr) {
      let pl;
      if (t.pt) { c.semRede.add(a.cod); if (!MOSTRA_PT) continue; pl = L.circleMarker(t.pt, OPC()); pl._stCls = 'PT'; }
      else if (t.ls.length) { pl = new (linhaZ0())(t.ls, Object.assign(OPC(), { smoothFactor: 1 })); pl._stCls = t.cls; pl._stTr = t.ls.map(() => t); }
      else continue;
      pl._stAl = a.cod; pl._stV = 'nae'; pl._stNae = t; pl._stOrd = (t.pt ? 1e6 : 0) + t.n + t.n3 + (t.cls === 'T1' ? 0.5 : 0);
      if (t.pt) pl._stTr = [t];
      L.setOptions(pl, estiloDe(pl, false));
      liga(pl, a.cod);
      g.push(pl);
    }
    if (g.length) { c.grupos.set(a.cod, g); c.camadas.push(...g); }
    return g.length ? 1 : 0;
  }
  conjN.fim = c => { c.camadas = c.camadas.map((l, i) => [l, i]).sort((x, y) => x[0]._stOrd - y[0]._stOrd || x[1] - y[1]).map(x => x[0]); };
  // vista Por ano: por alimentador, uma polilinha por (anos, marcas) com os pedaços dos trechos dela (_stTr e _stPc: o trecho
  // e o pedaço de cada linha) e, por cima, as das OS criadas e pendentes (com opacidade 0 enquanto desligadas). A ordem do
  // desenho é a da camada Faixa no estado inteiro: o vão sem OS embaixo, os anos do mais antigo ao mais recente, criadas,
  // pendentes e os pontos (conjA.fim)
  function criaAno(a, c) {
    // (por classe também: o T1 e o T2 ligam e desligam à parte nos botões de classe)
    const g = [], por = new Map(), nx = {};
    const nxDe = (k, cls) => nx[k + cls] || (nx[k + cls] = { cls, rs: [], ts: [], ps: [] });
    for (const t of a.tr) {
      if (t.pt) continue;                               // (sem rede no cadastro: na visão Limpeza nada de ponto; pedido do usuário)
      for (const pc of t.pec) {
        if (!pc.ls.length) continue;
        const ch = t.cls + '|' + pc.anos.join(','), o = por.get(ch) || (por.set(ch, { cls: t.cls, anos: pc.anos, rs: [], ts: [], ps: [] }), por.get(ch));
        for (const r of pc.ls) {
          o.rs.push(r); o.ts.push(t); o.ps.push(pc);
          if (pc.mk.includes('c')) { const q = nxDe('cri', t.cls); q.rs.push(r); q.ts.push(t); q.ps.push(pc); }
          if (pc.mk.includes('p')) { const q = nxDe('pend', t.cls); q.rs.push(r); q.ts.push(t); q.ps.push(pc); }
        }
      }
    }
    const linha = (o, K, ord) => {
      const pl = new (linhaZ0())(o.rs, Object.assign(OPC(), { smoothFactor: 1 }));
      pl._stCls = 'FX'; pl._stC = o.cls; pl._stK = K; pl._stAl = a.cod; pl._stAnos = o.anos || []; pl._stTr = o.ts; pl._stPc = o.ps; pl._stOrd = ord;
      L.setOptions(pl, estiloDe(pl, false));
      if (K === 'cri' || K === 'pend') pl.options.interactive = false;
      else liga(pl, a.cod);
      g.push(pl);
    };
    for (const o of por.values()) linha(o, o.anos.length ? 'ano' : 'fundo', o.anos.length ? 1 + (o.anos[0] - 1900) / 1000 : 0);
    for (const q of Object.keys(nx).sort()) linha(nx[q], q.startsWith('cri') ? 'cri' : 'pend', q.startsWith('cri') ? 3 : 4);
    if (g.length) { c.grupos.set(a.cod, g); c.camadas.push(...g); }
    c.os = (c.os || []).concat(a.os);
    return g.length ? 1 : 0;
  }
  conjA.fim = c => {
    c.camadas = c.camadas.map((l, i) => [l, i]).sort((x, y) => x[0]._stOrd - y[0]._stOrd || x[1] - y[1]).map(x => x[0]);
    (c.os || []).sort((x, y) => (y.data > x.data) - (y.data < x.data));   // a mais recente primeiro (fica a dela onde se cruzam)
  };
  // anos ou criadas/pendentes ligados ou desligados na legenda: o estilo das linhas e as etiquetas de novo
  function restilizaAno() {
    if (!map) return;
    conjA.grupos.forEach(g => g.forEach(pl => { if (pl._stK && pl._stK !== 'fundo') pl.setStyle(estiloDe(pl, false)); }));
    pedeRotulos();
  }
  // o trecho da faixa (do alimentador cod) mais perto do ponto ll: a linha mais perto entre as dele (pcEm: o pedaço dela,
  // na vista Por ano)
  let pcEm = null;
  function trechoEm(cod, ll) {
    const g = ativo && ativo.dica && grupos.get(cod);
    pcEm = null;
    if (!g || !map) return null;
    const P = map.project(ll, 0);
    let best = null, bd = Infinity;
    for (const pl of g) {
      if (!pl._stTr || pl.options.interactive === false || pl.options.opacity === 0) continue;
      if (pl._stCls === 'PT') {
        const q = map.project(pl.getLatLng(), 0), d = (q.x - P.x) ** 2 + (q.y - P.y) ** 2;
        if (d < bd) { bd = d; best = pl._stTr[0]; }
        continue;
      }
      pl._latlngs.forEach((r, i) => {
        let w = r._z0;
        if (!w) { w = new Float64Array(r.length * 2); r.forEach((x, j) => { const q = map.project(x, 0); w[2 * j] = q.x; w[2 * j + 1] = q.y; }); }
        for (let j = 2; j < w.length; j += 2) {
          const ax = w[j - 2], ay = w[j - 1], dx = w[j] - ax, dy = w[j + 1] - ay, L2 = dx * dx + dy * dy;
          const f = L2 ? Math.max(0, Math.min(1, ((P.x - ax) * dx + (P.y - ay) * dy) / L2)) : 0;
          const d = (P.x - ax - f * dx) ** 2 + (P.y - ay - f * dy) ** 2;
          if (d <= bd) { bd = d; best = pl._stTr[i]; pcEm = pl._stPc ? pl._stPc[i] : null; }   // (empate: a de cima no desenho)
        }
      });
    }
    return best;
  }
  // realce do alimentador embaixo do mouse (ou do item da lista do município): num canvas à parte por cima das linhas (no
  // pane delas: a mesma opacidade), só do tamanho dele dentro da caixa, com o estilo "on" (branco e mais largo; o ponto,
  // maior) e as mesmas partes que o canvas das linhas usa, na ordem em que o realce as punha à frente (o tronco por cima).
  // O canvas das linhas não é mais tocado: redesenhar a área do alimentador nele fazia o navegador passar a limpo o canvas
  // inteiro (2× a caixa, ×4 na tela de alta densidade) a cada linha que o mouse cruzava
  let rlCv = null;
  function poeRealceLinha() {
    const rc = sobre || alFixo, g = rc && grupos.get(rc);    // (o do mouse ou, sem ele, o do cartão aberto)
    if (!g || !map || !rend || !rend._bounds || map._animatingZoom) { if (rlCv) rlCv.style.display = 'none'; return; }
    if (!rlCv) { rlCv = document.createElement('canvas'); rlCv.className = 'st-realce'; rlCv.style.cssText = 'position:absolute;left:0;top:0;pointer-events:none'; }
    if (rlCv.parentNode !== paneL) paneL.append(rlCv);
    const t = map.getSize(), a = map.containerPointToLayerPoint([0, 0]), f = t.multiplyBy(0.1);
    // (camada com cor de dado, Faixa, Inspeção ou NAE: o traço fica na cor dele, com um halo branco por baixo; sem cor de
    // dado, a rede de sempre: o traço branco)
    const comCor = ['faixa', 'insp', 'nae'].includes(dono());
    const vb = L.bounds(a.subtract(f), a.add(t).add(f)), est = g.map(pl => estiloDe(pl, !comCor || !pl._parts));
    let b = null;
    g.forEach((pl, i) => {
      const e = est[i], w = (e.weight || 0) / 2 + 2 + (comCor ? 4 : 0);
      const q = pl._parts ? (pl._parts.length && pl._pxBounds) : pl._point && L.bounds(pl._point, pl._point);
      if (!q) return;
      const r = w + (pl._parts ? 0 : Math.max(Math.round(e.radius), 1));
      const qb = L.bounds(q.min.subtract([r, r]), q.max.add([r, r]));
      b = b ? b.extend(qb.min).extend(qb.max) : qb;
    });
    const bb = rend._bounds;
    if (b) b = L.bounds([Math.max(b.min.x, vb.min.x, bb.min.x), Math.max(b.min.y, vb.min.y, bb.min.y)], [Math.min(b.max.x, vb.max.x, bb.max.x), Math.min(b.max.y, vb.max.y, bb.max.y)]);
    if (!b || b.max.x <= b.min.x || b.max.y <= b.min.y) { rlCv.style.display = 'none'; return; }
    const m = L.Browser.retina ? 2 : 1, min = b.min.floor(), sz = b.max.ceil().subtract(min);
    rlCv.width = sz.x * m; rlCv.height = sz.y * m;
    rlCv.style.width = sz.x + 'px'; rlCv.style.height = sz.y + 'px';
    L.DomUtil.setPosition(rlCv, min);
    const x = rlCv.getContext('2d');
    x.setTransform(m, 0, 0, m, -min.x * m, -min.y * m);
    const traca = pl => { x.beginPath(); for (const q of pl._parts) for (let j = 0; j < q.length; j++) { if (j) x.lineTo(q[j].x, q[j].y); else x.moveTo(q[j].x, q[j].y); } };
    x.lineCap = 'round'; x.lineJoin = 'round';
    if (comCor) {                                           // (o halo de todas primeiro, depois as cores: um halo não cobre a cor de outra)
      g.forEach((pl, i) => {
        const e = est[i];
        if (!pl._parts || !pl._parts.length || !(e.opacity > 0) || e.dashArray) return;
        traca(pl);
        x.setLineDash([]);
        x.globalAlpha = 0.85; x.lineWidth = e.weight + 6; x.strokeStyle = '#0b0f14'; x.stroke();
        x.globalAlpha = 1; x.lineWidth = e.weight + 3; x.strokeStyle = '#ffffff'; x.stroke();
      });
    }
    g.forEach((pl, i) => {                                  // (as operações do L.Canvas: _updatePoly / _updateCircle e _fillStroke)
      const e = est[i];
      if (pl._parts) {
        if (!pl._parts.length || (comCor && !(e.opacity > 0))) return;
        traca(pl);
        x.setLineDash(comCor && e.dashArray ? e.dashArray : []);
      } else {
        if (!pl._point) return;
        x.beginPath();
        x.arc(pl._point.x, pl._point.y, Math.max(Math.round(e.radius), 1), 0, Math.PI * 2, false);
        x.globalAlpha = e.fillOpacity; x.fillStyle = e.fillColor || e.color; x.fill('evenodd');
      }
      x.globalAlpha = comCor && pl._parts ? 1 : e.opacity; x.lineWidth = e.weight; x.strokeStyle = e.color;
      x.stroke();
    });
    x.setLineDash([]);
    rlCv.style.display = '';
  }
  function realca(cod) {
    if (sobre === cod) return;
    sobre = cod;
    rotDoAl(cod);
    poeRealceLinha();
    if (!cod && balao) balao.hidden = true;
  }
  // ---------- alimentador: zoom na rede dele; ponto marcado pela busca ----------
  // Pedido do usuário ("pode retirar a opção de selecionar o alimentador agora que vai ficar tudo plotado no mapa"): clicar
  // na linha não abre mais o mapa do alimentador (o quadro que abria por cima do satélite, o antigo abreAl), e o cartão do
  // município não tem mais a lista dos alimentadores; passar o mouse mostra o código (no toque, tocar na linha mostra).
  // Escolher um alimentador na busca só dá zoom na rede dele (zoomAl; ARGOS_SATMAP.abreAl ficou como sinônimo).
  function zoomAl(cod) {
    if (!map || estado !== 'on' || !cod) return false;
    const g = grupos.get(cod) || conjR.grupos.get(cod);
    let b = null;
    (g || []).forEach(pl => {
      const q = pl.getBounds ? pl.getBounds() : pl.getLatLng ? L.latLngBounds([pl.getLatLng(), pl.getLatLng()]) : null;
      if (q && q.isValid()) b = b ? b.extend(q) : L.latLngBounds(q.getSouthWest(), q.getNorthEast());
    });
    if (!b) return false;
    realca(null);
    tiraPino();
    // (a coluna da esquerda e a legenda não cobrem a rede: folga do lado delas, se sobrar largura)
    const t = map.getSize(), c = caixa.getBoundingClientRect(), col = lado && !lado.hidden ? lado.getBoundingClientRect() : null;
    const esq = col && t.x > 760 ? Math.min(t.x / 2.5, col.right - c.left + 16) : 24;
    const op = { paddingTopLeft: L.point(esq, 24), paddingBottomRight: L.point(24, 24), maxZoom: 16 };
    if (calmo()) map.fitBounds(b, Object.assign({ animate: false }, op)); else map.flyToBounds(b, Object.assign({ duration: 1.1 }, op));
    return true;
  }
  // ponto da busca (OS, UC ou ativo sem a base GIS): o pino com o nome por cima, até outro ponto, o clique nele ou o fechar
  let pino = null;
  const tiraPino = () => { if (pino) { pino.remove(); pino = null; } };
  function ponto(o) {
    if (!map || estado !== 'on' || !o || !isFinite(+o.lat) || !isFinite(+o.lon) || (!+o.lat && !+o.lon)) return false;
    tiraPino();
    const ll = L.latLng(+o.lat, +o.lon);
    if (!map.getPane('st-pino')) map.createPane('st-pino').style.zIndex = 680;   // (acima dos pontos da base GIS, busca-gis.js)
    pino = L.marker(ll, { pane: 'st-pino', keyboard: false, title: 'Clique para tirar a marca',
      icon: L.divIcon({ className: 'st-pino', iconSize: [0, 0], html: `<span class="st-pino-c"><b>${esc(o.titulo || '')}</b>${o.sub ? `<small>${esc(o.sub)}</small>` : ''}</span><i></i>` }) }).addTo(map);
    pino.on('click', tiraPino);
    const z = Math.max(Math.min(map.getZoom(), 18), 17);
    if (calmo()) map.setView(ll, z, { animate: false }); else map.flyTo(ll, z, { duration: 1.1 });
    return true;
  }
  // ---------- cartão do alimentador e o mapa dele por cima (pedido do usuário) ----------
  // "Não consigo visualizar mais aquele painel do alimentador clicando na linha (ou arruma um jeito de eu clicar pra ver sem
  // sair dessa página), só que bonitinho": clicar numa linha (no toque, tocar nela) abre um cartão compacto no canto (o
  // vidro escuro dos cartões de cima e do cartão da busca GIS, .gis-cartao): código e SE, municípios, km de T1/T2/T3 (GIS),
  // NAE, situação da faixa, inspeção, manutenções e OS abertas (dos arquivos que as camadas já leem; cada número aparece
  // quando o arquivo chega) e as OS de limpeza de faixa (dados/redes/osfaixa.json, gis/gera_os_faixa.py); a rede dele fica
  // realçada (alFixo) até fechar. Botões: Zoom na rede; Abrir painel completo (o mapa do alimentador de sempre, por cima
  // do satélite na mesma posição: abreAl, o quadro iframe.st-alfr de antes, com Esc/✕ voltando ao satélite; lá funcionam o
  // Ctrl+M, o croqui e o relatório); Limpeza de faixa (o mesmo, já no modo Ctrl+M: ?modo=faixa). Sem troca de página: o
  // endereço do quadro e o da casca central/ ficam como estão (o ?al= de antes no histórico saiu).
  // Ctrl+M aqui: com um alimentador escolhido (o cartão aberto, ou o mouse em cima de uma linha), abre o mapa dele já no
  // modo Limpeza de faixa; com o mapa dele aberto, o Ctrl+M é dele.
  let alFixo = null, cartaoAl = null, cartaoCod = null, cartaoPonto = null, osSel = null;
  let PAINEL = null, painelP = null, OSF = null, osfP = null;
  const carregaPainel = () => painelP || (painelP = fetch(RAIZ + 'dados/redes/painel_al.json', { cache: 'no-cache' })
    .then(r => (r.ok ? r.json() : null)).then(j => { PAINEL = (j && j.als) || {}; return PAINEL; }).catch(() => { PAINEL = {}; return PAINEL; }));
  // OS de faixa: {gerado, regra, os: [{n, s, cr, ex, eq, tp, al, esq, km, m, ini, fim, abr, c, ll, g}], g: [linhas]}; por
  // alimentador (porAl) e, de cada uma, as linhas decodificadas só quando pedidas (osLinhas)
  const OS_SIT = { e: 'Executada', c: 'Criada', d: 'Despachada', g: 'Programada', p: 'A reprogramar' };
  const OS_CRIT = { km: 'km + ativo início e fim', ramal: 'até o final do ramal', prem: 'premissa (esquema de faixa)' };
  const carregaOsf = () => osfP || (osfP = fetch(RAIZ + 'dados/redes/osfaixa.json', { cache: 'no-cache' })
    .then(r => { if (!r.ok) throw new Error('osfaixa.json ' + r.status); return r.json(); })
    .then(j => {
      const porAl = new Map(), vistos = new Set();
      j.os = (j.os || []).filter(o => !vistos.has(o.n) && vistos.add(o.n));   // (a mesma OS uma vez só)
      for (const o of j.os) { o.aberta = o.s !== 'e'; o.ano = +((o.ex || o.cr || '0').slice(0, 4)); if (!porAl.has(o.al)) porAl.set(o.al, []); porAl.get(o.al).push(o); }
      j.porAl = porAl; OSF = j;
      if (estado === 'on') { poeAviso(legenda()); pontos.pede(); }
      if (cartaoCod) enchCartao();
      return j;
    }).catch(e => { osfP = null; ERRO.osf = 'falhou'; if (cartaoCod) enchCartao(); throw e; }));
  const decPl = s => {                                     // polilinha do Google (1e-5), cada uma do zero
    const out = []; let la = 0, lo = 0, i = 0;
    while (i < s.length) {
      let v = 0, sh = 0, b;
      do { b = s.charCodeAt(i++) - 63; v |= (b & 31) << sh; sh += 5; } while (b >= 32);
      la += v & 1 ? ~(v >> 1) : v >> 1; v = 0; sh = 0;
      do { b = s.charCodeAt(i++) - 63; v |= (b & 31) << sh; sh += 5; } while (b >= 32);
      lo += v & 1 ? ~(v >> 1) : v >> 1;
      out.push([la / 1e5, lo / 1e5]);
    }
    return out;
  };
  const osLinhas = o => {
    if (!OSF || o.g == null) return [];
    if (!o._ls) o._ls = String(OSF.g[o.g] || '').split(' ').filter(Boolean).map(decPl).filter(l => l.length > 1);
    return o._ls;
  };
  // as OS do alimentador que passam a menos de r m do ponto (o trecho clicado)
  function osPerto(lista, ll, r) {
    const k = Math.cos(ll.lat * Math.PI / 180), out = [];
    for (const o of lista) {
      let dm = Infinity;
      for (const l of osLinhas(o)) for (let i = 1; i < l.length && dm > r; i++) {
        const ax = (l[i - 1][1] - ll.lng) * k * 111320, ay = (l[i - 1][0] - ll.lat) * 110570, bx = (l[i][1] - ll.lng) * k * 111320, by = (l[i][0] - ll.lat) * 110570;
        const dx = bx - ax, dy = by - ay, q = dx * dx + dy * dy, t = q ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / q)) : 0;
        dm = Math.min(dm, Math.hypot(ax + t * dx, ay + t * dy));
      }
      if (dm <= r) out.push(o);
    }
    return out;
  }
  // o traço da OS escolhida (ou sob o mouse): por cima das linhas, no laranja do ARGOS com o contorno escuro
  let osCam = null, osRend = null;
  function realcaOs(o, enquadra) {
    if (osCam) { osCam.remove(); osCam = null; }
    if (!o || !map) return;
    const ls = osLinhas(o);
    if (!ls.length) { if (enquadra && o.ll) map.flyTo(o.ll, Math.max(map.getZoom(), 15), { duration: calmo() ? 0 : 1 }); return; }
    // (num canvas próprio: o svg do Leaflet dentro do #mapa-to pega as regras de tamanho dos svg do mapa dos municípios)
    if (!map.getPane('st-osfx')) map.createPane('st-osfx').style.zIndex = 640;
    if (!osRend) osRend = L.canvas({ pane: 'st-osfx', padding: 0.3 });
    const cor = o.aberta ? '#f08a5d' : corAno(o.ano), op = { pane: 'st-osfx', renderer: osRend, interactive: false, lineCap: 'round', lineJoin: 'round' };
    osCam = L.layerGroup([L.polyline(ls, Object.assign({ color: '#0b0f14', weight: 9, opacity: 0.7 }, op)),
      L.polyline(ls, Object.assign({ color: '#fff', weight: 6, opacity: 1 }, op)),
      L.polyline(ls, Object.assign({ color: cor, weight: 3.5, opacity: 1, dashArray: o.aberta ? '8 6' : null }, op))]).addTo(map);
    if (enquadra) {
      const b = L.latLngBounds([].concat(...ls));
      const op = cartaoAl && !cartaoAl.hidden && !celular() ? { paddingTopLeft: L.point(24, 24), paddingBottomRight: L.point(cartaoAl.offsetWidth + 40, 24) } : { padding: [30, 30] };
      if (calmo()) map.fitBounds(b, Object.assign({ animate: false, maxZoom: 17 }, op)); else map.flyToBounds(b, Object.assign({ duration: 1, maxZoom: 17 }, op));
    }
  }

  let osHov = null;
  function osHover(n) {                                     // o mouse numa OS de faixa: o traço dela (depois, o da escolhida)
    n = n || null;
    if (n === osHov) return;
    osHov = n;
    const o = OSF && (n || osSel) ? OSF.os.find(q => q.n === (n || osSel)) : null;
    realcaOs(o, false);
  }
  const ALC_CSS =
    '.st-alc{position:absolute;right:12px;top:64px;z-index:11;width:min(372px,calc(100% - 24px));max-height:calc(100% - 140px);display:flex;flex-direction:column;box-sizing:border-box;' +
    'background:var(--vidro,rgba(15,20,23,.86));-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);color:var(--vidro-fg,#f3f4f4);border:1px solid var(--vidro-borda,rgba(255,255,255,.12));' +
    'border-radius:14px;box-shadow:0 14px 34px -10px rgb(0 0 0 / .7);font:500 13px/1.4 var(--f-body,"IBM Plex Sans",sans-serif);overflow:hidden;animation:alc-entra .18s ease-out}' +
    '.st-alc[hidden]{display:none}@keyframes alc-entra{from{opacity:0;transform:translateY(-6px)}}' +
    '.alc-h{display:flex;gap:10px;align-items:flex-start;padding:12px 10px 8px 14px;border-bottom:1px solid var(--vidro-borda,rgba(255,255,255,.12))}' +
    '.alc-h>div{flex:1;min-width:0}.alc-h small{display:block;font:600 10.5px/1.2 var(--f-body,sans-serif);letter-spacing:.09em;text-transform:uppercase;color:rgb(243 244 244 / .62)}' +
    '.alc-h h3{margin:3px 0 0;font:600 19px/1.15 var(--f-mono,"IBM Plex Mono",monospace);letter-spacing:.01em;color:#fff}' +
    '.alc-h p{margin:3px 0 0;color:rgb(243 244 244 / .72);font-size:12.5px}' +
    '.alc-x{flex:none;display:grid;place-items:center;width:32px;height:32px;margin:-4px 0 0;padding:0;border:0;border-radius:8px;background:none;color:rgb(243 244 244 / .75);font:400 22px/1 sans-serif;cursor:pointer}' +
    '.alc-x:hover{background:var(--vidro-hover,rgba(255,255,255,.1));color:#fff}' +
    '.alc-c{overflow:auto;overscroll-behavior:contain;scrollbar-width:thin;padding:10px 14px 4px;display:grid;gap:10px}' +
    '.alc-mun{display:flex;flex-wrap:wrap;gap:4px}.alc-mun span{padding:2px 8px;border-radius:999px;background:rgb(255 255 255 / .08);font-size:12px;white-space:nowrap}' +
    '.alc-km{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}' +
    '.alc-km div{padding:7px 9px 6px;border-radius:9px;background:rgb(255 255 255 / .06);box-shadow:inset 0 -3px 0 var(--c)}' +
    '.alc-km b{display:block;font:600 15px/1.15 var(--f-mono,monospace);font-variant-numeric:tabular-nums}.alc-km span{font:600 10.5px/1.2 var(--f-body,sans-serif);letter-spacing:.06em;color:rgb(243 244 244 / .62)}' +
    '.alc-l{display:grid;gap:5px}.alc-r{display:grid;grid-template-columns:96px minmax(0,1fr);gap:8px;align-items:baseline}' +
    '.alc-r>span{font:600 10.5px/1.3 var(--f-body,sans-serif);letter-spacing:.07em;text-transform:uppercase;color:rgb(243 244 244 / .6)}' +
    '.alc-r>div{min-width:0;font-variant-numeric:tabular-nums}.alc-r em{font-style:normal;color:rgb(243 244 244 / .62)}.alc-r .alc-esp{color:rgb(243 244 244 / .5);font-style:italic}' +
    '.alc-bar{display:flex;height:6px;margin:4px 0 2px;border-radius:3px;overflow:hidden;background:rgb(255 255 255 / .08)}.alc-bar i{display:block;height:100%}' +
    '.alc-sel{display:inline-block;margin:0 4px 0 0;padding:1px 6px;border-radius:5px;background:#b91c1c;color:#fff;font:700 11.5px/1.35 var(--f-mono,monospace)}' +
    '.alc-os{border-top:1px solid var(--vidro-borda,rgba(255,255,255,.12));padding-top:8px}' +
    '.alc-os header{display:flex;align-items:center;gap:8px;margin-bottom:5px}.alc-os header b{font:700 11px/1.2 var(--f-body,sans-serif);letter-spacing:.08em;text-transform:uppercase}' +
    '.alc-os header em{margin-left:auto;font:500 11.5px var(--f-body,sans-serif);font-style:normal;color:rgb(243 244 244 / .62)}' +
    '.alc-os h4{margin:6px 0 3px;font:600 10.5px/1.2 var(--f-body,sans-serif);letter-spacing:.07em;text-transform:uppercase;color:var(--accent,#f08a5d)}' +
    '.alc-ol{display:grid;gap:3px;margin:0;padding:0;list-style:none}' +
    '.alc-o{all:unset;box-sizing:border-box;display:grid;grid-template-columns:10px minmax(0,1fr) auto;gap:2px 8px;align-items:center;width:100%;padding:6px 8px;border-radius:8px;cursor:pointer;background:rgb(255 255 255 / .04)}' +
    '.alc-o:hover,.alc-o[aria-current="true"]{background:rgb(255 255 255 / .11)}.alc-o:focus-visible{outline:2px solid var(--foco-mapa,#fde047);outline-offset:1px}' +
    '.alc-o.ab{background:rgb(240 138 93 / .13);box-shadow:inset 3px 0 0 var(--accent,#f08a5d)}.alc-o.ab:hover,.alc-o.ab[aria-current="true"]{background:rgb(240 138 93 / .24)}' +
    '.alc-o>i{width:10px;height:10px;border-radius:3px;box-shadow:0 0 0 1.5px #fff}.alc-o b{font:600 12.5px/1.25 var(--f-mono,monospace);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
    '.alc-o small{grid-column:2/4;font:500 11.5px/1.35 var(--f-body,sans-serif);color:rgb(243 244 244 / .7)}' +
    '.alc-o .st{font:700 10px/1 var(--f-body,sans-serif);letter-spacing:.05em;text-transform:uppercase;padding:3px 6px;border-radius:5px;background:rgb(255 255 255 / .1);white-space:nowrap}' +
    '.alc-o.ab .st{background:rgb(240 138 93 / .25);color:#ffc2a6}.alc-o .pr{color:rgb(243 244 244 / .5)}' +
    '.alc-mais{all:unset;cursor:pointer;margin-top:4px;font:600 12px var(--f-body,sans-serif);color:var(--accent,#f08a5d)}.alc-mais:hover{text-decoration:underline}' +
    '.alc-b{display:flex;flex-wrap:wrap;gap:6px;padding:10px 14px 12px;border-top:1px solid var(--vidro-borda,rgba(255,255,255,.12))}' +
    '.alc-b button{display:inline-flex;align-items:center;gap:6px;min-height:36px;padding:0 12px;border:1px solid var(--vidro-borda,rgba(255,255,255,.16));border-radius:9px;background:rgb(255 255 255 / .04);' +
    'color:var(--vidro-fg,#f3f4f4);font:600 12.5px/1 var(--f-body,sans-serif);cursor:pointer;white-space:nowrap}' +
    '.alc-b button:hover{background:var(--vidro-hover,rgba(255,255,255,.1))}.alc-b button:focus-visible,.alc-x:focus-visible,.alc-mais:focus-visible{outline:2px solid var(--foco-mapa,#fde047);outline-offset:1px}' +
    '.alc-b button.pri{flex:1 1 auto;justify-content:center;border-color:transparent;background:var(--accent,#f08a5d);color:var(--on-accent,#14181b)}.alc-b button.pri:hover{filter:brightness(1.08)}' +
    '.alc-b kbd{font:600 10.5px var(--f-mono,monospace);padding:1px 4px;border-radius:4px;background:rgb(0 0 0 / .25)}' +
    '.alc-b svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}' +
    '#mapa-to .st-alc svg{min-height:0;max-height:none;max-width:none;margin:0}' +
    '@media (max-width:640px){.st-alc{left:8px;right:8px;top:auto;bottom:8px;width:auto;max-height:58%;border-radius:14px 14px 12px 12px}.alc-r{grid-template-columns:84px minmax(0,1fr)}' +
    '.alc-b button{min-height:40px}.alc-b button.pri{flex-basis:100%}}' +
    '@media (prefers-reduced-motion:reduce){.st-alc{animation:none}}' +
    // o botão Voltar à esquerda do olho (o desenho do .lupa do olho: redondo, vidro escuro)
    '.st-olho>.st-volta{order:-1;flex:none;display:grid;place-items:center;width:48px;min-height:46px;height:46px;padding:0;border:1px solid var(--vidro-borda,rgba(255,255,255,.12));border-radius:999px;' +
    'background:var(--vidro,rgba(15,20,23,.82));-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);color:var(--vidro-fg,#f3f4f4);box-shadow:var(--sh-vidro,0 2px 8px rgb(0 0 0 / .35));cursor:pointer}' +
    '.st-olho>.st-volta:hover{background:#262d33}.st-olho>.st-volta:focus-visible{outline:2px solid var(--foco-mapa,#fde047);outline-offset:2px}' +
    '#mapa-to .st-volta svg{width:20px;height:20px;min-height:0;max-height:none;max-width:none;margin:0;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}' +
    '@media (max-width:640px){.st-olho>.st-volta{width:44px;height:44px;min-height:44px}}' +
    // o mapa do alimentador abrindo por cima (abreAl): o aviso curto embaixo, e o quadro dele (invisível até ficar pronto)
    '.st-abrindo{position:absolute;left:50%;bottom:16px;z-index:12;transform:translateX(-50%);display:flex;align-items:center;gap:10px;max-width:calc(100% - 16px);' +
    'padding:9px 14px;border:1px solid var(--cartao-borda,rgba(255,255,255,.16));border-radius:var(--r2,10px);background:var(--cartao,#111314);color:var(--cartao-fg,#f2f3f2);' +
    'font:600 var(--t-sm,13px)/1.2 var(--f-body,sans-serif);white-space:nowrap;box-shadow:0 10px 24px -8px rgb(0 0 0 / .6);pointer-events:none}.st-abrindo[hidden]{display:none}' +
    '.st-abrindo i{flex:none;width:13px;height:13px;border-radius:50%;border:2px solid rgba(255,255,255,.25);border-top-color:var(--accent,#fde047);animation:st-gira .8s linear infinite}' +
    '@keyframes st-gira{to{transform:rotate(1turn)}}@media (prefers-reduced-motion:reduce){.st-abrindo i{animation:none}}' +
    'iframe.st-alfr{position:fixed;inset:0;z-index:2147483000;width:100%;height:100%;border:0;margin:0;padding:0;opacity:0;pointer-events:none;background:transparent;color-scheme:normal}' +
    'iframe.st-alfr.on{opacity:1;pointer-events:auto}' +
    '@media (prefers-reduced-motion:no-preference){iframe.st-alfr{transition:opacity .18s ease-out}}' +
    // a nota da regra das OS de faixa na legenda (o "i")
    '.lg-i{all:unset;display:inline-grid;place-items:center;width:17px;height:17px;border-radius:50%;border:1.5px solid currentColor;font:700 10.5px/1 var(--f-body,sans-serif);font-style:italic;cursor:help;opacity:.8}' +
    '.lg-i:hover,.lg-i:focus-visible{opacity:1;outline:2px solid var(--foco-mapa,#fde047);outline-offset:1px}' +
    '.lg-nota{grid-column:1/-1;margin:2px 4px 4px;padding:6px 8px;border-radius:7px;background:rgb(255 255 255 / .06);font:500 11.5px/1.4 var(--f-body,sans-serif);color:rgb(243 244 244 / .8)}.lg-nota[hidden]{display:none}' +
    '.st-fa i.osq{width:9px;height:9px;border-radius:2px;box-shadow:0 0 0 1.5px #fff,0 0 0 2.5px #0b0f14}.st-fa i.osa{width:9px;height:9px;border-radius:2px;background:#fff;box-shadow:0 0 0 2px #f08a5d,0 0 0 3px #0b0f14}' +
    '#mapa-to .st-fa .ch-ic{flex:none;display:block;width:15px;height:15px;min-height:0;max-height:none;max-width:none;margin:0 -1px;overflow:visible}';
  let alcEstilo = false;
  const poeAlcEstilo = () => { if (alcEstilo) return; alcEstilo = true; const s = document.createElement('style'); s.textContent = ALC_CSS; document.head.append(s); };

  const svgI = d => `<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
  const IC_ZOOM = svgI('<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2M11 8v6M8 11h6"/>');
  const IC_ABRE = svgI('<path d="M14 4h6v6M20 4l-8 8M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>');
  const IC_FX = svgI('<path d="M4 20 20 4M7 20h13M4 17V4"/>');
  function abreCartao(cod, ll) {
    if (!cod || !map) return;
    poeAlcEstilo();
    const g = document.querySelector('.gis-cartao'); if (g) g.remove();   // (um cartão por vez no canto)
    if (!cartaoAl) {
      cartaoAl = document.createElement('aside');
      cartaoAl.className = 'st-alc';
      cartaoAl.setAttribute('role', 'dialog');
      cartaoAl.setAttribute('aria-modal', 'false');
      cartaoAl.addEventListener('click', e => {
        const b = e.target.closest('button');
        if (!b) return;
        if (b.classList.contains('alc-x')) { fechaCartao(true); return; }
        if (b.dataset.acao === 'zoom') { zoomAl(cartaoCod); alFixo = cartaoCod; poeRealceLinha(); return; }
        if (b.dataset.acao === 'abre') { abreAl(cartaoCod); return; }
        if (b.dataset.acao === 'faixa') { abreAl(cartaoCod, 'faixa'); return; }
        if (b.dataset.acao === 'mais') { cartaoAl.dataset.todas = '1'; enchCartao(); return; }
        if (b.dataset.os) {
          const o = OSF && OSF.os.find(x => x.n === b.dataset.os);
          if (!o) return;
          osSel = o.n; realcaOs(o, true);
          cartaoAl.querySelectorAll('.alc-o').forEach(x => x.setAttribute('aria-current', String(x.dataset.os === osSel)));
        }
      });
      ['pointerdown', 'wheel', 'dblclick', 'mousemove'].forEach(ev => cartaoAl.addEventListener(ev, e => e.stopPropagation()));
      cartaoAl.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); fechaCartao(true); } });
      caixa.append(cartaoAl);
    }
    const novo = cartaoCod !== cod;
    cartaoCod = cod; cartaoPonto = ll || null;
    if (novo) { osSel = null; realcaOs(null); delete cartaoAl.dataset.todas; }
    cartaoAl.hidden = false;
    cartaoAl.setAttribute('aria-label', 'Alimentador ' + cod);
    alFixo = cod; poeRealceLinha();
    // o que o cartão mostra vem dos arquivos que as camadas já leem (cada um uma vez só)
    carregaPainel().then(() => { if (cartaoCod === cod) enchCartao(); });
    ['nae', 'inspecao', 'executadas', 'manutencao'].forEach(pedeDados);
    if (!F) carregaFaixa().then(() => { if (cartaoCod === cod) enchCartao(); }, () => {});
    carregaOsf().catch(() => {});
    enchCartao();
  }
  function fechaCartao(foco) {
    if (!cartaoAl || cartaoAl.hidden) return false;
    const dentro = cartaoAl.contains(document.activeElement);
    cartaoAl.hidden = true;
    cartaoCod = null; cartaoPonto = null; osSel = null; alFixo = null;
    realcaOs(null); poeRealceLinha();
    if (dentro || foco) caixaSat.focus({ preventScroll: true });
    return true;
  }
  const kmMini = m => (m >= 99950 ? NF0.format(Math.round(m / 1000)) : NF1.format(m / 1000));
  const espera = t => `<span class="alc-esp">${t}</span>`;
  // o resumo das OS de faixa de uma lista (abertas primeiro; das executadas, as mais recentes)
  function itemOs(o) {
    const cor = o.aberta ? '#fff' : corAno(o.ano), dt = o.aberta ? (o.cr ? 'criada ' + dataBr(o.cr) : '') : (o.ex ? 'executada ' + dataBr(o.ex) : '');
    const ext = o.km ? `${NF1.format(o.km)} km` : o.m ? kmTxt(o.m) + ' (GIS)' : '';
    const abr = [o.ini ? 'de ' + o.ini : '', o.abr && o.abr !== 'até ' + o.ini ? o.abr : ''].filter(Boolean).join(' ');
    return `<li><button type="button" class="alc-o${o.aberta ? ' ab' : ''}" data-os="${esc(o.n)}" aria-current="${o.n === osSel}" title="Zoom no trecho da OS">` +
      `<i style="background:${cor}${o.aberta ? ';box-shadow:0 0 0 2px #f08a5d' : ''}"></i><b>${esc(o.n)}</b><span class="st">${OS_SIT[o.s] || o.s}</span>` +
      `<small>${[dt, ext, abr, o.eq ? 'equipe ' + o.eq : '', o.c === 'prem' ? '<span class="pr">premissa</span>' : ''].filter(Boolean).map(x => (x.startsWith('<') ? x : esc(x))).join(' · ')}</small></button></li>`;
  }
  function blocoOs(cod) {
    if (!OSF) return `<section class="alc-os"><header><b>OS de faixa</b></header>${ERRO.osf === 'falhou' ? espera('as OS de faixa não carregaram') : espera('carregando as OS de faixa…')}</section>`;
    const todas = (OSF.porAl.get(cod) || []).slice().sort((a, b) => (b.aberta - a.aberta) || String(b.ex || b.cr).localeCompare(String(a.ex || a.cr)));
    const ab = todas.filter(o => o.aberta).length;
    let h = `<section class="alc-os"><header><b>OS de faixa</b><em>${todas.length ? `${NF0.format(todas.length)} · ${NF0.format(ab)} aberta${ab === 1 ? '' : 's'}` : 'nenhuma desde 2022'}</em></header>`;
    if (!todas.length) return h + '</section>';
    const aqui = cartaoPonto ? osPerto(todas, cartaoPonto, 60) : [];
    if (aqui.length) h += `<h4>Neste trecho (${aqui.length})</h4><ul class="alc-ol">${aqui.map(itemOs).join('')}</ul><h4>Todas do alimentador</h4>`;
    const n = cartaoAl.dataset.todas ? todas.length : 6, lst = todas.filter(o => !aqui.includes(o));
    h += `<ul class="alc-ol">${lst.slice(0, n).map(itemOs).join('')}</ul>`;
    if (lst.length > n) h += `<button type="button" class="alc-mais" data-acao="mais">Ver todas (${NF0.format(lst.length)})</button>`;
    return h + '</section>';
  }
  function enchCartao() {
    if (!cartaoAl || !cartaoCod) return;
    const cod = cartaoCod, P = PAINEL && PAINEL[cod], a = infoAl(cod);
    const rolagem = cartaoAl.querySelector('.alc-c') ? cartaoAl.querySelector('.alc-c').scrollTop : 0, focoOs = document.activeElement && document.activeElement.dataset && document.activeElement.dataset.os;
    const muns = M.muns.map(m => ({ m, a: m.als.find(x => x.cod === cod) })).filter(x => x.a).sort((x, y) => y.a.m - x.a.m);
    const se = (P && P[3]) || a.se || '';
    // km de T1/T2/T3 (GIS)
    const km = P ? [P[0], P[1], P[2]] : null;
    const kmH = `<div class="alc-km">${['T1', 'T2', 'T3'].map((c, i) => `<div style="--c:${COR[c]}"><span>${c}</span><b>${km ? kmMini(km[i]) : '…'}</b></div>`).join('')}</div>`;
    const linhas = [];
    // NAE (Crítica, 12 meses: o nae.txt)
    const N = DADOS.nae, an = N && N.als.find(x => x.cod === cod);
    linhas.push(['NAE', !N ? espera(ERRO.nae === 'falhou' ? 'não carregou' : 'carregando…') : an ? (() => {
      let t = 0, t3 = 0; for (const tr of an.tr) { t += tr.n; t3 += tr.n3; }
      return `<span class="alc-sel">${NF0.format(t)}</span>no T1/T2${t3 ? ` <em>· +${NF0.format(t3)} nos ramais</em>` : ''} <em>· ${esc(mesesTxt(N.meses))}</em>`;
    })() : '<em>sem NAE no período</em>']);
    // Faixa: km de cada situação (os pedaços, a REGRA lá em cima) e a última limpeza
    if (!F) linhas.push(['Faixa', espera('carregando…')]);
    else {
      const fa = F.als.find(x => x.cod === cod);
      if (!fa) linhas.push(['Faixa', '<em>sem T1/T2 no arquivo da faixa</em>']);
      else {
        const k = { dia: 0, vence: 0, vencida: 0, sem: 0 };
        let ult = '', tot = 0;
        for (const t of fa.tr) {
          if (t.ult && t.ult > ult) ult = t.ult;
          if (t.pec.length) for (const pc of t.pec) k[pc.sit] += pc.m; else k[t.sitV || 'sem'] += t.m;
        }
        SIT.forEach(s => { tot += k[s]; });
        const bar = `<div class="alc-bar">${SIT_LEG.map(s => (k[s] ? `<i style="width:${(100 * k[s] / tot).toFixed(1)}%;background:${SIT_COR[s]}" title="${SIT_NOME[s]}: ${kmTxt(k[s])}"></i>` : '')).join('')}</div>`;
        const p = SIT_LEG.filter(s => k[s] >= 50).map(s => `<span style="color:${SIT_COR[s]}">●</span> ${SIT_CURTO[s]} ${kmMini(k[s])}`).join(' &nbsp;');
        linhas.push(['Faixa', `${p || '<em>sem trechos</em>'}${bar}<em>${ult ? 'última limpeza ' + dataBr(ult) : 'sem limpeza registrada'}${F.hoje ? ' · situação em ' + dataBr(F.hoje) : ''} (km)</em>`]);
      }
    }
    // Inspeção: o km de cada ano (o mais recente de cada pedaço)
    const I = DADOS.inspecao, ai = I && I.als.find(x => x.cod === cod);
    linhas.push(['Inspeção', !I ? espera(ERRO.inspecao === 'falhou' ? 'não carregou' : 'carregando…') : !ai ? '<em>sem inspeção registrada no T1/T2</em>' : (() => {
      const k = {}; let sem = 0;
      for (const p of ai.ps) if (p.anos.length) k[p.anos[0]] = (k[p.anos[0]] || 0) + p.m; else sem += p.m;
      const anos = Object.keys(k).map(Number).sort((x, y) => y - x);
      return anos.slice(0, 3).map(y => `<span style="color:${inCorAno(y)}">●</span> ${y} ${kmTxt(k[y])}`).join(' &nbsp;') + (sem ? ` <em>· ${kmTxt(sem)} sem</em>` : '');
    })()]);
    // Manutenções executadas (por ano) e as OS da inspeção (Insp→manut) abertas
    const E = DADOS.executadas;
    linhas.push(['Manutenção', !E ? espera(ERRO.executadas === 'falhou' ? 'não carregou' : 'carregando…') : (() => {
      const ia = E.cods.indexOf(cod), k = {};
      if (ia < 0) return '<em>sem serviços registrados no T1/T2</em>';
      for (let i = 0; i < E.al.length; i++) if (E.al[i] === ia) for (let j = E.ini[i]; j < E.ini[i + 1]; j++) k[E.ys[j]] = (k[E.ys[j]] || 0) + E.ns[j];
      const anos = Object.keys(k).map(Number).filter(y => y > 0).sort((x, y) => y - x);
      return anos.length ? anos.slice(0, 3).map(y => `${y}: <b>${NF0.format(k[y])}</b>`).join(' &nbsp;') + ' <em>serviços</em>' : '<em>sem serviços datados</em>';
    })()]);
    const G = DADOS.manutencao;
    linhas.push(['OS abertas', !G ? espera(ERRO.manutencao === 'falhou' ? 'não carregou' : 'carregando…') : (() => {
      const ia = G.cods.indexOf(cod), k = [0, 0, 0, 0];
      if (ia >= 0) for (let i = 0; i < G.al.length; i++) if (G.al[i] === ia) for (let j = 0; j < 4; j++) k[j] += G.ns[4 * i + j];
      const venc = k[MN_SIT.indexOf('venc')] || 0, pend = k[MN_SIT.indexOf('pend')] || 0, fx = OSF ? (OSF.porAl.get(cod) || []).filter(o => o.aberta).length : null;
      return `${venc ? `<span class="alc-sel" style="background:${MN_COR[MN_SIT.indexOf('venc')]}">${NF0.format(venc)}</span>vencidas · ` : ''}${NF0.format(pend)} no prazo <em>(da inspeção)</em>` +
        (fx != null ? ` · <b>${NF0.format(fx)}</b> de faixa` : '');
    })()]);
    const MAC_M = MAC ? '⌘M' : 'Ctrl+M';
    cartaoAl.innerHTML = `<header class="alc-h"><div><small>Alimentador</small><h3>${esc(cod)}</h3>` +
      `<p>${esc([se, P && P[4] ? 'polo ' + P[4] : ''].filter(Boolean).join(' · ') || ' ')}</p></div>` +
      '<button type="button" class="alc-x" aria-label="Fechar o cartão (Esc)" title="Fechar (Esc)">×</button></header>' +
      `<div class="alc-c">${muns.length ? `<div class="alc-mun" aria-label="Municípios">${muns.slice(0, 6).map(x => `<span>${esc(x.m.nome)}</span>`).join('')}${muns.length > 6 ? `<span>+${muns.length - 6}</span>` : ''}</div>` : ''}` +
      kmH + `<div class="alc-l">${linhas.map(([t, v]) => `<div class="alc-r"><span>${t}</span><div>${v}</div></div>`).join('')}</div>${blocoOs(cod)}</div>` +
      `<div class="alc-b"><button type="button" data-acao="zoom">${IC_ZOOM}Zoom na rede</button>` +
      `<button type="button" data-acao="faixa" title="O mapa do alimentador já no modo Limpeza de faixa: escolher trechos, croqui e relatório">${IC_FX}Faixa <kbd>${MAC_M}</kbd></button>` +
      `<button type="button" class="pri" data-acao="abre">${IC_ABRE}Abrir painel completo</button></div>`;
    const c = cartaoAl.querySelector('.alc-c'); if (c && rolagem) c.scrollTop = rolagem;
    if (focoOs) { const f = cartaoAl.querySelector(`[data-os="${CSS.escape(focoOs)}"]`); if (f) f.focus({ preventScroll: true }); }
  }

  // ---------- o mapa do alimentador completo, aberto aqui mesmo por cima (o abreAl de antes, sem mexer no endereço) ----------
  // A página dele carrega num quadro (iframe.st-alfr) por cima do satélite, invisível, com ?cheia=1 (telacheia.js: a tela
  // cheia; no PC a gaveta aberta, no celular a aba) e ?vista=lat,lon,zoom (o mesmo lugar no mesmo pixel); com modo
  // 'faixa', ?modo=faixa (modo-faixa-rascunho.js: já no Ctrl+M). Quando ele avisa que está pronto ('st-al' {tipo:
  // 'pronto'}), entra num esmaecer curto. Esc, o ✕ da tela cheia dele e o Ctrl+S ('sai') voltam ao satélite como estava;
  // o ✕ do aberto no menu Alimentadores ('limpa') também. Enquanto carrega: "Abrindo …" e Esc cancela.
  let sob = null;                                          // { cod, fr, t0, on, aviso, cargas }
  const urlAlP = (cod, extra) => `alimentadores/${encodeURIComponent(cod)}/?cheia=1${extra || ''}`;
  function abreAl(cod, modo) {
    if (!cod) return false;
    if (!map || estado !== 'on') return false;
    if (sob && sob.cod === cod && !modo) return true;     // clique repetido não recomeça
    if (sob) tiraSob(sob, false);
    const r = caixaSat.getBoundingClientRect(), c = map.containerPointToLatLng([-r.left, -r.top]);
    const vista = `&vista=${c.lat.toFixed(6)},${c.lng.toFixed(6)},${map.getZoom().toFixed(4)}` + (modo ? '&modo=' + modo : '');
    const fr = document.createElement('iframe');
    fr.className = 'st-alfr';
    fr.title = `Mapa do alimentador ${cod}`;
    fr.setAttribute('allow', 'fullscreen; clipboard-write');
    fr.setAttribute('aria-hidden', 'true');
    const s = sob = { cod, fr, t0: performance.now(), on: false, aviso: 0, cargas: 0, modo: modo || '' };
    tempos.alClique = s.t0; tempos.alPronto = tempos.alVisivel = null;
    fr.addEventListener('st-al', e => recebeSob(s, e.detail || {}));
    fr.addEventListener('load', () => carregouSob(s));
    fr.src = RAIZ + urlAlP(cod, vista);
    (document.fullscreenElement || document.webkitFullscreenElement || document.body).append(fr);
    caixaSat.style.cursor = 'progress';
    s.aviso = setTimeout(() => { if (sob === s && !s.on) avisoSob(`Abrindo ${cod}${modo === 'faixa' ? ' no modo Limpeza de faixa' : ''}…`); }, 250);
    return true;
  }
  function avisoSob(txt) {
    let a = caixa.querySelector('.st-abrindo');
    if (!txt) { if (a) a.hidden = true; return; }
    poeAlcEstilo();
    if (!a) { a = document.createElement('div'); a.className = 'st-abrindo'; a.setAttribute('role', 'status'); a.innerHTML = '<i aria-hidden="true"></i><span></span>'; caixa.append(a); }
    a.lastChild.textContent = txt;
    a.hidden = false;
  }
  function recebeSob(s, d) {
    if (sob !== s) return;
    if (d.tipo === 'pronto' && !s.on) {
      s.on = true;
      clearTimeout(s.aviso); avisoSob(null);
      tempos.alPronto = performance.now() - s.t0;
      s.fr.removeAttribute('aria-hidden');
      s.fr.classList.add('on');
      caixaSat.style.cursor = '';
      realca(null); balao.hidden = true;
      const fim = () => {
        if (sob !== s) return;
        tempos.alVisivel = performance.now() - s.t0;
        try { s.fr.contentWindow.focus(); s.fr.contentDocument.dispatchEvent(new Event('st-al-visivel')); } catch (e) { /* já saiu */ }
      };
      if (calmo()) fim(); else setTimeout(fim, 200);
    } else if (d.tipo === 'sai') fechaAl();
    else if (d.tipo === 'limpa') limpaAl(d.vista);
  }
  // o ✕ do aberto no menu Alimentadores dele (selecionados.js): fecha o quadro e o satélite fica na vista em que estava o
  // mapa dele, sem alimentador realçado
  function limpaAl(v) {
    fechaAl();
    fechaCartao();
    realca(null);
    if (balao) balao.hidden = true;
    if (!map || !Array.isArray(v) || !v.every(Number.isFinite)) return;
    const r = caixaSat.getBoundingClientRect(), z = Math.max(map.getMinZoom(), Math.min(map.getMaxZoom(), v[2]));
    map.setView(map.unproject(map.project([v[0], v[1]], z).add(map.getSize().divideBy(2)).add([r.left, r.top]), z), z, { animate: false });
  }
  function carregouSob(s) {
    if (sob !== s) return;
    let w = null;
    try { w = s.fr.contentWindow; void w.location.pathname; } catch (e) { w = null; }
    s.cargas++;
    const ok = w && /\/alimentadores\/[^/]+\/$/.test(w.location.pathname) && w.document.querySelector('.mapbox');
    if (ok) {                                             // (a página avisa 'pronto' sozinha)
      // vigia: a página chegou mas os scripts dela não (servidor ocupado recusando conexões): sem o mapa dela em 20 s, sai
      clearTimeout(s.vigia);
      s.vigia = setTimeout(() => {
        if (sob !== s || s.on) return;
        let m = false; try { m = !!s.fr.contentWindow.__map; } catch (e) { /* saiu */ }
        if (m) return;
        fechaAl();
        avisoSob(`O mapa de ${s.cod} não abriu (o servidor não respondeu): tente de novo`);
        setTimeout(() => { if (!sob) avisoSob(null); }, 4000);
      }, 20000);
      return;
    }
    if (s.cargas === 1 || !w) {                            // não abriu (sem rede, página que não existe)
      fechaAl();
      avisoSob(`O mapa de ${s.cod} não abriu`);
      setTimeout(() => { if (!sob) avisoSob(null); }, 3000);
      return;
    }
    const href = w.location.href, u = new URL(href);
    if (u.pathname === location.pathname || u.pathname === new URL(RAIZ).pathname) { fechaAl(); return; }   // de volta à página inicial: só fecha
    fechaAl(); location.href = href;                       // outra página (um link dele): no lugar desta
  }
  function tiraSob(s, suave) {
    clearTimeout(s.aviso); clearTimeout(s.vigia);
    if (sob === s) { sob = null; avisoSob(null); caixaSat.style.cursor = ''; }
    const fr = s.fr, foco = fr.contains(document.activeElement) || document.activeElement === fr;
    fr.classList.remove('on');
    fr.setAttribute('aria-hidden', 'true');
    if (foco || document.activeElement === document.body) {
      const v = cartaoAl && !cartaoAl.hidden && cartaoAl.querySelector('[data-acao="abre"]');
      (v || caixaSat).focus({ preventScroll: true });
    }
    if (suave && s.on && !calmo()) setTimeout(() => fr.remove(), 200); else fr.remove();
  }
  function fechaAl() { const s = sob; if (!s) return false; tiraSob(s, true); return true; }

  // ---------- Voltar (o botão à esquerda do olho e o Esc): um passo de cada vez ----------
  // o mapa do alimentador aberto por cima → o cartão do alimentador → o ponto marcado pela busca → sobe um nível do mapa
  // → no estado inteiro, sem nada aberto, sai da tela cheia (de volta à Central: o topo e o dock aparecem)
  function voltar() {
    if (fechaAl()) return 'al';
    if (fechaCartao(true)) return 'cartao';
    if (pino) { tiraPino(); return 'pino'; }
    if (estado === 'on' && niv.reg) { sobe(); return 'nivel'; }
    if (cheia()) { telaCheia(false); return 'cheia'; }
    return '';
  }
  // toque (dedo) acima do município: a linha embaixo do dedo é difícil de evitar no mapa inteiro, então o toque entra na
  // área. No resto, sem mouse, o toque na linha faz o que o mouse faz ao passar: o balão (o código do alimentador) e, na
  // vista Por ano, as etiquetas das OS dele. O clique do mouse na linha não faz nada (o balão já está à vista)
  let ponteiro = 'mouse';
  function cliqueLinha(cod, e) {
    const oe = e && e.originalEvent, tipo = (oe && oe.pointerType) || ponteiro;
    if (tipo === 'touch' && fronteira && !niv.mun && e.latlng) { cliqueArea(e.latlng); return; }
    if (oe) oe._stLinha = true;
    abreCartao(cod, e && e.latlng);                       // o cartão do alimentador (pedido do usuário: o painel ao clicar na linha)
    if (tipo !== 'touch') return;
    if (ativo === conjA && rotAl !== cod) { clearTimeout(rotT); rotAl = cod; pedeRotulos(); }
    realca(cod);
    if (e && e.latlng && oe) aoMover(e);
  }
  // para onde o clique (ou o toque) num ponto leva: a área do nível de baixo, ou a vizinha (outra regional, outro polo,
  // outro município do polo); no próprio município aberto, nada (só as linhas)
  function destino(ll) {
    const m = munEm(ll);
    if (!m) return null;
    if (!niv.reg || m.reg !== niv.reg) return { reg: m.reg, pol: null, mun: null };
    if (!niv.pol || m.polo !== niv.pol) return { reg: m.reg, pol: m.polo, mun: null };
    if (niv.mun === m.cod) return null;
    return { reg: m.reg, pol: m.polo, mun: m.cod };
  }
  function cliqueArea(ll) {
    if (estado !== 'on' || voandoN || !fronteira) return;
    const n = destino(ll);
    if (n) vaiPara(n);
  }
  const cab = (nome, num) => `<span class="h"><b>${esc(nome)}</b><i>${esc(num)}</i></span>`;
  function dicaDe(n) {
    if (n.mun) {
      const m = porCod[n.mun];
      return cab(m.nome, numMun(m)) + `<small>Polo ${esc(m.polo)} · ${m.slug ? `${nAls(m.als.length)} · ${kmTxt(kmMun(m))}` : 'sem dados ainda'}</small>` +
        '<small class="c">Clique para abrir o município</small>';
    }
    if (n.pol) {
      const p = D.pol[n.pol];
      return cab(p.nome, numGrupo(p.ms)) + `<small>Regional ${esc(p.reg)} · ${p.ms.length} municípios · ${nAls(p.als.size)}</small>` +
        `<small class="c">Clique para ver os municípios de ${esc(p.nome)}</small>`;
    }
    const r = D.reg[n.reg];
    return cab('Regional ' + r.nome, numGrupo(r.ms)) + `<small>${r.polos.length} polos · ${r.ms.length} municípios · ${nAls(r.als.size)}</small>` +
      `<small class="c">${niv.reg ? `Clique para ir à Regional ${esc(r.nome)}` : `Clique para ver os polos da Regional ${esc(r.nome)}`}</small>`;
  }
  function poeBalao(html, ev) {
    const r = caixa.getBoundingClientRect();
    balao.innerHTML = html;
    balao.hidden = false;
    const x = ev.clientX - r.left + 14, y = ev.clientY - r.top + 14, w = balao.offsetWidth, h = balao.offsetHeight;
    balao.style.left = Math.max(4, Math.min(x, r.width - w - 6)) + 'px';
    balao.style.top = Math.max(4, y + h > r.height - 4 ? ev.clientY - r.top - h - 12 : y) + 'px';
  }
  // vista Vencimento: a situação do pedaço embaixo do mouse, a limpeza dele e o vencimento (a REGRA lá em cima)
  function balaoVenc(t, pc) {
    const sit = pc ? pc.sit : t.sitV, data = pc ? pc.data : t.ult, venc = pc ? pc.vence : t.venc;
    // (data certa: a única OS do trecho no ano; várias: o intervalo e a situação pela mais antiga; trecho sem pedaços: a
    // última limpeza do trecho)
    const ddm = d => `${d.slice(8, 10)}/${d.slice(5, 7)}`;
    const cada = `${esc(t.cls)} a cada ${t.prazo} anos`;
    const quando = !data ? `<small>Sem registro de limpeza aqui · ${cada}</small>`
      : pc && pc.est ? `<small>Limpo em ${data.slice(0, 4)}, dia incerto (OS do trecho de ${ddm(data)} a ${ddm(pc.dataMax)})</small>` +
        `<small>Vence entre ${dataBr(venc)} e ${dataBr(pc.venceMax)} · ${cada}</small>` +
        (pc.sitMax !== sit ? `<small>Cor pela OS mais antiga (pela mais nova: ${SIT_NOME[pc.sitMax].toLowerCase()})</small>` : '')
      : `<small>${pc ? 'Limpo em' : 'Última limpeza do trecho em'} ${dataBr(data)} · vence em ${dataBr(venc)} · ${cada}</small>`;
    return `<small class="st-fx-t" data-sit="${sit}"><i style="background:${SIT_COR[sit]}"></i>Trecho ${esc(t.nome)} · ${SIT_NOME[sit]}</small>` + quando +
      (F && F.hoje ? `<small>Situação em ${dataBr(F.hoje)} · trecho com ${kmTxt(t.m)}</small>` : '');
  }
  function aoMover(e) {
    if (estado !== 'on' || voandoN) { balao.hidden = true; return; }
    const ev = e.originalEvent;
    if (ev && ev.target && ev.target.closest && ev.target.closest('.st-card')) { balao.hidden = true; return; }   // em cima de um cartão: o realce é dele
    if (sobre) {
      realceArea(null);
      map.getContainer().style.cursor = '';
      const a = infoAl(sobre), m = niv.mun && porCod[niv.mun], am = m && m.als.find(x => x.cod === sobre);
      // visão Limpeza: o trecho embaixo do mouse, a situação da faixa e a última limpeza
      const t = ativo && ativo.dica ? trechoEm(sobre, e.latlng) : null;
      const cabA = `<span class="h"><b class="cod">${esc(sobre)}</b>${am ? `<i>${esc(numAl(sobre, m))}</i>` : ''}</span>` +
        (a.se || am ? `<small>${esc(a.se || '')}${am ? `${a.se ? ' · ' : ''}${kmTxt(am.m)} em ${esc(m.nome)}` : ''}</small>` : '');
      if (t && ativo === conjN && !t.semDado) {                          // NAE: o trecho e a NAE dele (e a dos ramais)
        const i = classeNae(naeDe(t), faixasNae());
        poeBalao(cabA + `<small class="st-fx-t"><i style="background:${i ? corNae(i) : FUNDOCOR}"></i>Trecho ${esc(t.nome)} · ${NF0.format(t.n)} NAE` +
          `${t.n3 ? ` (+${NF0.format(t.n3)} nos ramais T3${naeRam.on ? '' : ', fora da cor'})` : ''}</small>` +
          `<small>${esc(t.cls)} · ${kmTxt(t.m)} · ${esc(mesesTxt(DADOS.nae && DADOS.nae.meses))}</small>` + extraPts(e), ev);
        return;
      }
      if (t && ativo === conjI) {                          // Inspeção: o pedaço embaixo do mouse
        const a0 = t.base ? null : t.anos.find(x => !inspOff.has(x));
        poeBalao(cabA + `<small class="st-fx-t"><i style="background:${a0 ? inCorAno(a0) : FUNDOCOR}"></i>${a0 ? 'Inspecionado em ' + a0 +
          (t.anos.length > 1 ? ' (também ' + t.anos.filter(x => x !== a0).join(', ') + ')' : '') : 'Sem inspeção registrada aqui'}</small>` +
          extraPts(e), ev);
        return;
      }
      if (t && ativo === conjA) {                           // vista Por ano: o trecho, o ano do pedaço, a última limpeza e os km limpos
        const pc = pcEm, a0 = pc && pc.anos.find(x => !anosOff.has(x));
        poeBalao(`<span class="h"><b class="cod">${esc(sobre)}</b>${am ? `<i>${esc(numAl(sobre, m))}</i>` : ''}</span>` +
          `<small class="st-fx-t"><i style="background:${a0 ? corAno(a0) : FUNDOCOR}"></i>Trecho ${esc(t.nome)} · ${a0 ? 'limpo em ' + a0 + (pc.anos.length > 1 ? ' (antes ' + pc.anos.slice(1).join(', ') + ')' : '') : 'sem registro de limpeza aqui'}</small>` +
          (pc && pc.mk ? `<small>${[pc.mk.includes('c') ? 'OS criada' : '', pc.mk.includes('p') ? 'OS pendente' : ''].filter(Boolean).join(' · ')} neste pedaço</small>` : '') +
          `<small>${t.ult ? 'Última limpeza do trecho ' + dataBr(t.ult) : 'Trecho sem registro de limpeza'} · ${t.limpo < 1000 ? Math.round(t.limpo) + " m" : NF1.format(t.limpo / 1000) + ' km'} de ${kmTxt(t.m)} limpos · ${esc(t.cls)} a cada ${t.prazo} anos</small>`, ev);
        return;
      }
      poeBalao(`<span class="h"><b class="cod">${esc(sobre)}</b>${am ? `<i>${esc(numAl(sobre, m))}</i>` : ''}</span>` +
        (a.se || am ? `<small>${esc(a.se || '')}${am ? `${a.se ? ' · ' : ''}${kmTxt(am.m)} em ${esc(m.nome)}` : ''}</small>` : '') +
        (t && ativo === conjF ? balaoVenc(t, pcEm) : '') +
        (semRede.has(sobre) && (!t || t.semDado || t.base) ? '<small>Sem rede no cadastro (só o ponto)</small>' : '') + extraPts(e), ev);
      return;
    }
    const pt = pontos.em(e.containerPoint);                 // um losango ou foco embaixo do mouse
    osHover(pt && pt.os);
    if (pt) {
      realceArea(null);
      map.getContainer().style.cursor = pt.os ? 'pointer' : '';
      poeBalao(pt.html, ev);
      return;
    }
    const n = fronteira ? destino(e.latlng) : null;            // (Fronteira desligada: sem a navegação por áreas)
    realceArea(n ? areaDe(n) : null);
    map.getContainer().style.cursor = n ? 'pointer' : '';
    if (!n) { balao.hidden = true; return; }
    poeBalao(dicaDe(n), ev);
  }

  // ---------- bandeirinhas, nomes e cartão do município (o desenho do mapa dos municípios) ----------
  // marcadores do Leaflet (andam com o mapa): no Tocantins, o cartão de cada regional; na regional, o de cada polo, cada um
  // logo acima do contorno, preso por um fio curto que sobe de um ponto do contorno (o lugar que não cobre o desenho nem
  // outro cartão, com o fio mais curto, como em mapa-municipios.js: bandeiras/planta); no polo, o nome e o número de cada
  // município, dentro dele (os que se cruzam: letra menor; senão, só na dica). Postos no pouso e depois do zoom
  let marcas = [];
  const tiraMarcas = () => { marcas.forEach(mk => mk.remove()); marcas = []; tiraRotulos(); };

  // ---------- etiquetas das OS (vista Por ano da visão Limpeza; as da camada Faixa, limpeza.js) ----------
  // As das OS do alimentador do mouse (rotAl) dentro da vista, da
  // mais recente para a mais antiga, cada uma só se couber sem cobrir outra, as bandeirinhas, os nomes ou a coluna da
  // esquerda (até ROT_MAX). No município, os trechos sem OS ganham o nome num rótulo leve, se couber. Refeitas no fim de
  // cada movimento, no pouso e ao ligar ou desligar um ano.
  // Só as do alimentador embaixo do mouse (rotAl; pedido do usuário: as etiquetas só quando passar o mouse),
  // em qualquer zoom; ficam ROT_FICA ms depois que o mouse sai da linha (a linha é fina: sem piscar). No toque, o 1º
  // toque numa linha (cliqueLinha).
  const ROT_MAX = [50, 18], ROT_FICA = 1200, ZROT = 12;   // ZROT: só de perto (pedido do usuário: "só com bastante zoom")
  let rotulos = [], quadroRot = 0, rotAl = null, rotT = 0;
  function rotDoAl(cod) {                                   // o alimentador do mouse mudou
    // no toque, o mouseover de compatibilidade (vem antes do click) não mostra as etiquetas: senão o click já acharia
    // rotAl === cod e o 1º toque abriria o alimentador; quem mostra no toque é o cliqueLinha
    if (ponteiro === 'touch') return;
    clearTimeout(rotT);
    if (cod) { if (rotAl !== cod) { rotAl = cod; pedeRotulos(); } return; }
    if (ponteiro === 'touch') return;                       // (no toque, até tocar fora ou em outro)
    rotT = setTimeout(() => { if (!sobre && rotAl) { rotAl = null; pedeRotulos(); } }, ROT_FICA);
  }
  function tiraRotulos() { rotulos.forEach(mk => mk.remove()); rotulos = []; }
  const pedeRotulos = () => { if (!quadroRot) quadroRot = requestAnimationFrame(() => { quadroRot = 0; poeRotulos(); }); };
  const querRotulos = () => !!map && estado === 'on' && !voandoN && ativo === conjA && !!F && !!rotAl && map.getZoom() >= ZROT;
  const htmlOS = o => `<div class="st-os" style="--c:${corAno(o.ano)}"><em>${esc(o.tr)}</em>${o.datas.map(dataBr).join(' · ')}` +
    `<small>${o.n > 1 ? o.n + ' OS · ' : ''}${NF1.format(o.feito / 1000)} de ${kmTxt(o.total)}</small></div>`;
  function meioDe(ls, fr = 0.5) {                           // o ponto a fr do comprimento da maior linha (0,5: o meio)
    let melhor = null, lm = -1;
    for (const r of ls) {
      let l = 0;
      for (let i = 1; i < r.length; i++) l += Math.hypot(r[i][0] - r[i - 1][0], r[i][1] - r[i - 1][1]);
      if (l > lm) { lm = l; melhor = r; }
    }
    if (!melhor) return null;
    let a = lm * fr;
    for (let i = 1; i < melhor.length; i++) {
      const d = Math.hypot(melhor[i][0] - melhor[i - 1][0], melhor[i][1] - melhor[i - 1][1]);
      if (a <= d) { const f = d ? a / d : 0; return [melhor[i - 1][0] + f * (melhor[i][0] - melhor[i - 1][0]), melhor[i - 1][1] + f * (melhor[i][1] - melhor[i - 1][1])]; }
      a -= d;
    }
    return melhor[melhor.length - 1];
  }
  function poeRotulos() {
    tiraRotulos();
    if (!querRotulos()) return;
    const t = map.getSize(), cel = celular(), max = ROT_MAX[cel ? 1 : 0], vb = map.getBounds();
    const obst = ocupados().concat([...caixaSat.querySelectorAll('.st-card, .mt-mn')].map(e => {
      const c = caixaSat.getBoundingClientRect(), q = e.getBoundingClientRect();
      return { left: q.left - c.left, top: q.top - c.top, right: q.right - c.left, bottom: q.bottom - c.top };
    }));
    // só dentro da área aberta (no Tocantins, dentro do estado): nada sobre o véu
    const ar = areaDe(niv), naArea = ll => (ar ? dentro(ar, PA * ll[1] + PB, PC * ll[0] + PD) : !!munEm(L.latLng(ll)));
    const cands = [];
    for (const o of conjA.os || []) {
      if (o.al !== rotAl || anosOff.has(o.ano) || !vb.contains(o.ll) || !naArea(o.ll)) continue;
      cands.push({ ll: o.ll, html: htmlOS(o), cls: 'st-os', dy: 1.4, extra: 8 });
      if (cands.length >= 6 * max) break;
    }
    if (niv.mun) {
      for (const a of F.als) {
        if (a.cod !== rotAl) continue;
        for (const tr of a.tr) {
          if (tr.limpo > 0 || tr.pec.some(pc => pc.mk) || !tr.ls.length) continue;
          const lls = [0.5, 0.3, 0.7, 0.15, 0.85].map(fr => meioDe(tr.ls, fr)).filter(ll => ll && vb.contains(ll) && naArea(ll));
          if (lls.length) cands.push({ ll: lls[0], lls, html: `<span class="st-trn">${esc(tr.nome)}<small>${esc(a.cod)}</small></span>`, cls: 'st-trn', dy: 0.5, extra: 0, leve: true });
        }
      }
    }
    if (!cands.length) return;
    const med = document.createElement('div');
    med.style.cssText = 'position:absolute;left:0;top:0;visibility:hidden;pointer-events:none';
    med.innerHTML = cands.map(c => c.html).join('');
    caixaSat.append(med);
    [...med.children].forEach((e, i) => { cands[i].w = e.offsetWidth; cands[i].h = e.offsetHeight; });
    med.remove();
    const feitos = [], F2 = 3;
    let n = 0;
    const cabe = R => !(R.left < 2 || R.top < 2 || R.right > t.x - 2 || R.bottom > t.y - 2) &&
      !feitos.concat(obst).some(o => R.left < o.right + F2 && R.right + F2 > o.left && R.top < o.bottom + F2 && R.bottom + F2 > o.top);
    for (const c of cands) {
      if (n >= max && !c.leve) continue;
      let R = null;
      for (const ll of c.lls || [c.ll]) {                    // (o nome do trecho: o meio dele ou outro ponto ao longo dele)
        const p = map.latLngToContainerPoint(ll), q = { left: p.x - c.w / 2, right: p.x + c.w / 2, top: p.y - c.dy * c.h, bottom: p.y - c.dy * c.h + c.h + c.extra };
        if (cabe(q)) { R = q; c.ll = ll; break; }
      }
      if (!R) continue;
      feitos.push(R);
      if (!c.leve) n++;
      const mk = L.marker(c.ll, { icon: L.divIcon({ className: 'st-mk', html: c.html, iconSize: null }), interactive: false, keyboard: false, zIndexOffset: c.leve ? 300 : 500 });
      mk.addTo(map);
      rotulos.push(mk);
    }
  }
  function mascaraPx(as) {                                  // o que está desenhado (px da caixa, de 2 em 2 px)
    const t = map.getSize(), E = 2, W = Math.max(1, Math.ceil(t.x / E)), H = Math.max(1, Math.ceil(t.y / E));
    const cv = document.createElement('canvas');
    cv.width = W; cv.height = H;
    const g = cv.getContext('2d', { willReadFrequently: true });
    g.beginPath();
    as.forEach(a => a.aneis.forEach(({ w }) => {
      for (let i = 0; i < w.length; i += 2) {
        const p = map.layerPointToContainerPoint(L.point(w[i], w[i + 1]).multiplyBy(Math.pow(2, map.getZoom())).subtract(map.getPixelOrigin()));
        if (i) g.lineTo(p.x / E, p.y / E); else g.moveTo(p.x / E, p.y / E);
      }
      g.closePath();
    }));
    g.fill('evenodd');
    const px = g.getImageData(0, 0, W, H).data;
    return (x, y) => { const i = x / E | 0, j = y / E | 0; return i >= 0 && j >= 0 && i < W && j < H && px[(j * W + i) * 4 + 3] > 0; };
  }
  function contornoPx(a, n) {                               // n pontos espalhados por igual ao longo do maior anel (px da caixa)
    const anel = a.aneis.reduce((x, y) => (y.w.length > x.w.length ? y : x)), w = anel.w, k = Math.pow(2, map.getZoom()), po = map.getPixelOrigin(), pp = map._getMapPanePos();
    const pts = [];
    for (let i = 0; i < w.length; i += 2) pts.push([w[i] * k - po.x + pp.x, w[i + 1] * k - po.y + pp.y]);
    const seg = [];
    let L0 = 0;
    for (let i = 1; i < pts.length; i++) { const c = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); seg.push(c); L0 += c; }
    const out = [];
    for (let i = 0, j = 0, ac = 0; i < n && L0; i++) {
      const alvoL = L0 * (i + .5) / n;
      while (j < seg.length - 1 && ac + seg[j] < alvoL) ac += seg[j++];
      const f = seg[j] ? Math.min(1, (alvoL - ac) / seg[j]) : 0;
      out.push({ x: pts[j][0] + (pts[j + 1][0] - pts[j][0]) * f, y: pts[j][1] + (pts[j + 1][1] - pts[j][1]) * f });
    }
    return out;
  }
  function planta(pts, w, h, noMapa, obst, CW, CH) {        // como em mapa-municipios.js
    let melhor = null;
    for (const p of pts) for (const Lf of [14, 24, 40]) for (const al of [.5, .15, .85]) {
      const x = p.x - w * al, y = p.y - Lf - h;
      if (x < 2 || y < 2 || x + w > CW - 2 || y + h > CH - 2) continue;
      const R = { left: x, top: y, right: x + w, bottom: y + h };
      if (obst.some(o => R.left < o.right + 6 && R.right + 6 > o.left && R.top < o.bottom + 6 && R.bottom + 6 > o.top)) continue;
      let cobre = 0, corta = 0;
      for (let i = 0; i <= 4; i++) for (let j = 0; j <= 2; j++) if (noMapa(x + w * i / 4, y + h * j / 2)) cobre++;
      for (let k = 1; k <= 3; k++) if (noMapa(p.x, p.y - 3 - (Lf - 3) * k / 3)) corta++;
      const nota = cobre * 100 + corta * 30 + Lf + Math.abs(al - .5) * 8;
      if (!melhor || nota < melhor.nota) melhor = { nota, x, y, ax: p.x, ay: p.y, R, al, L: Lf };
    }
    return melhor;
  }
  const fio = (Lf, cor) => `<i class="mt-fio" style="left:0;top:0;width:${Lf}px;transform:rotate(-1.5708rad)${cor ? ';--c:' + cor : ''}"></i>` +
    `<i class="mt-pino" style="left:0;top:0${cor ? ';--c:' + cor : ''}"></i>`;
  function marca(ll, el, z) {
    const mk = L.marker(ll, { icon: L.divIcon({ className: 'st-mk', html: el, iconSize: null }), interactive: false, keyboard: false, zIndexOffset: z || 0 });
    mk.addTo(map);
    marcas.push(mk);
    return mk;
  }
  function bandeiras(itens, desenhadas) {
    const t = map.getSize(), obst = ocupados(), noMapa = mascaraPx(desenhadas);
    const med = document.createElement('div');
    med.style.cssText = 'position:absolute;left:0;top:0;visibility:hidden;pointer-events:none';
    caixaSat.append(med);
    itens.forEach(it => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'st-card' + (it.cor ? ' st-pc' : '');
      if (it.cor) b.style.setProperty('--c', it.cor);
      b.innerHTML = `<b>${esc(it.nome)}</b><i>${esc(it.num)}</i>`;
      b.setAttribute('aria-label', it.rotulo);
      b.dataset.area = it.area.tipo + ':' + it.area.nome;
      med.append(b);
      it.e = b;
    });
    itens.forEach(it => { it.w = it.e.offsetWidth; it.h = it.e.offsetHeight; });
    itens.forEach(it => {
      const b = planta(contornoPx(it.area, 90), it.w, it.h, noMapa, obst, t.x, t.y), e = it.e, el = document.createElement('div');
      el.className = 'st-band';
      let ll;
      if (b) {
        el.innerHTML = fio(b.L, it.cor);
        e.style.left = (b.x - b.ax).toFixed(0) + 'px';
        e.style.top = (b.y - b.ay).toFixed(0) + 'px';
        ll = map.containerPointToLatLng([b.ax, b.ay]);
        obst.push(b.R, { left: b.ax - 2, right: b.ax + 2, top: b.y + it.h, bottom: b.ay });
      } else {                                              // sem lugar: no meio da área
        const p = map.latLngToContainerPoint(it.area.rot);
        e.style.left = (-it.w / 2).toFixed(0) + 'px';
        e.style.top = (-it.h / 2).toFixed(0) + 'px';
        ll = it.area.rot;
        obst.push({ left: p.x - it.w / 2, right: p.x + it.w / 2, top: p.y - it.h / 2, bottom: p.y + it.h / 2 });
      }
      el.append(e);
      L.DomEvent.disableClickPropagation(e);
      L.DomEvent.disableScrollPropagation(e);
      e.addEventListener('click', ev => vaiPara(it.ir, ev.detail === 0));   // pelo teclado, o foco segue no nível novo
      e.addEventListener('pointerenter', ev => { if (ev.pointerType === 'mouse') realceArea(it.area); });
      e.addEventListener('pointerleave', () => realceArea(null));
      e.addEventListener('focus', () => realceArea(it.area));
      e.addEventListener('blur', () => realceArea(null));
      marca(ll, el, 1000);
    });
    med.remove();
  }
  function nomes(p, quieto) {                               // nomes dos municípios do polo aberto (quieto: sem o esmaecer de entrada)
    const t = map.getSize(), obst = ocupados(), cel = celular(), folgaN = cel ? 4 : 6;
    const ms = p.ms.slice().sort((a, b) => valMun(b) - valMun(a) || kmMun(b) - kmMun(a));
    const med = document.createElement('div');
    med.style.cssText = 'position:absolute;left:0;top:0;visibility:hidden;pointer-events:none';
    caixaSat.append(med);
    const itens = ms.map(m => {
      const zero = valMun(m) ? '' : ' class="zero"';
      const es = [0, 1].map(nv => {
        const s = document.createElement('span');
        s.className = 'mt-mn';
        s.dataset.nv = nv;
        s.innerHTML = `<b>${esc(m.nome)}</b><i${zero}>${esc(numMun(m))}</i>`;
        med.append(s);
        return s;
      });
      return { m, es };
    });
    itens.forEach(it => { it.tam = it.es.map(s => [s.offsetWidth, s.offsetHeight]); });
    const feitos = [];
    const bate = R => R.left < 2 || R.top < 2 || R.right > t.x - 2 || R.bottom > t.y - 2 ||
      feitos.concat(obst).some(o => R.left < o.right + folgaN && R.right + folgaN > o.left && R.top < o.bottom + folgaN && R.bottom + folgaN > o.top);
    itens.forEach(it => {
      const ll = D.mun[it.m.cod].rot, p = map.latLngToContainerPoint(ll);
      for (let nv = cel ? 1 : 0; nv < 2; nv++) {
        const [w, h] = it.tam[nv], R = { left: p.x - w / 2, right: p.x + w / 2, top: p.y - h / 2, bottom: p.y + h / 2 };
        if (bate(R)) continue;
        feitos.push(R);
        const s = it.es[nv];
        s.style.cssText = quieto ? 'left:0;top:0;animation:none' : 'left:0;top:0';
        s.dataset.cod = it.m.cod;
        marca(ll, s, 0);
        return;
      }
    });
    med.remove();
  }
  function poeMarcas(quieto) {
    tiraMarcas();
    pedeRotulos();
    if (estado !== 'on' || voandoN || !D || !fronteira) return;
    if (!niv.reg) {
      bandeiras(D.regs.map(r => ({ area: r, nome: r.nome, num: numGrupo(r.ms), ir: { reg: r.nome },
        rotulo: `Abrir a Regional ${r.nome}, ${numGrupo(r.ms)}` })), D.regs);
    } else if (!niv.pol) {
      const r = D.reg[niv.reg];
      bandeiras(r.polos.map(p => ({ area: D.pol[p], nome: p, num: numGrupo(D.pol[p].ms), cor: corCss(p), ir: { reg: r.nome, pol: p },
        rotulo: `Abrir o polo ${p}, ${numGrupo(D.pol[p].ms)}` })), [r]);
    } else if (!niv.mun) nomes(D.pol[niv.pol], quieto);
  }
  // cartão do município aberto (na coluna da esquerda): nome e número, o resumo e o link da página do município
  function poeCartaoMun() {
    poeLado();
    const m = niv.mun && porCod[niv.mun];
    lado.classList.toggle('st-niv', !!niv.reg);
    lgs.classList.toggle('st-niv', !!niv.reg);
    if (!m) { cartaoMun.hidden = true; cartaoMun.innerHTML = ''; lgsMax(); return; }
    // (sem o "Abrir … →" do mapa do alimentador e sem a lista dos alimentadores: tudo já está plotado no satélite; fica o
    // link da página do município)
    const pg = window.ARGOS_PAG, hPag = `municipios/${m.slug}/`, ir = h => (pg && pg.url ? pg.url(h) : RAIZ + h), fora = pg && pg.alvo ? pg.alvo : '';
    cartaoMun.setAttribute('aria-label', `Município ${m.nome}`);
    cartaoMun.innerHTML = `<span class="st-mun-h"><b>${esc(m.nome)}</b><i class="st-sel">${esc(numMun(m))}</i></span>` +
      `<small>${m.slug ? `${nAls(m.als.length)} · ${kmTxt(kmMun(m))} de rede` : 'sem dados ainda'}</small><small class="st-mun-pr">Polo ${esc(m.polo)} · Regional ${esc(m.reg)}</small>` +
      (m.slug ? `<span class="st-mun-x"><a class="st-mun-p" href="${esc(ir(hPag))}"${fora}>Página do município</a></span>` : '');
    cartaoMun.hidden = false;
    lado.hidden = false;
    lgsMax();
  }
  function poeTrilha() {
    if (!trilha) {
      poeLado();
      trilha = document.createElement('span');
      trilha.className = 'mt-polos st-trilha';
      trilha.setAttribute('role', 'group');
      trilha.hidden = true;
      olhoEl.append(trilha);                               // (na 1ª linha da coluna, depois do olho)
      trilha.addEventListener('click', e => {
        const b = e.target.closest('button');
        if (!b) return;
        if (b.dataset.polo) vaiPara({ reg: niv.reg, pol: b.dataset.polo }, e.detail === 0);
        else if (b.dataset.ir === 'estado') vaiPara(NIV0, e.detail === 0);
        else if (b.dataset.ir === 'regional') vaiPara({ reg: niv.reg }, e.detail === 0);
        else if (b.dataset.ir === 'polo') vaiPara({ reg: niv.reg, pol: niv.pol }, e.detail === 0);
      });
      trilha.addEventListener('pointerover', e => { const b = e.target.closest('[data-polo]'); if (e.pointerType === 'mouse') realceArea(b && D ? D.pol[b.dataset.polo] : null); });
      trilha.addEventListener('pointerleave', () => realceArea(null));
    }
    if (!niv.reg) { trilha.hidden = true; trilha.innerHTML = ''; return; }
    // o mesmo desenho (e as mesmas classes) da trilha de mapa-municipios.js
    const passo = (ir, txt) => `<button type="button" class="mt-passo" data-ir="${ir}">${txt}</button><span class="mt-sep" aria-hidden="true">›</span>`;
    const atual = txt => `<b class="mt-atual" aria-current="location">${txt}</b>`;
    let h;
    if (!niv.pol) {
      const r = D.reg[niv.reg];
      trilha.setAttribute('aria-label', `Polos da Regional ${niv.reg}`);
      h = passo('estado', 'Tocantins') + atual(esc(niv.reg)) + '<span class="mt-sep" aria-hidden="true">·</span>' + r.polos.map(p =>
        `<button type="button" class="mt-pchip" data-polo="${esc(p)}" style="--c:${corCss(p)}" aria-label="${esc(p)}, ${esc(numGrupo(D.pol[p].ms))}">` +
        `<b>${esc(p)}</b><i>${esc(numGrupo(D.pol[p].ms, true))}</i></button>`).join('');
    } else if (!niv.mun) {
      const p = D.pol[niv.pol];
      trilha.setAttribute('aria-label', `Polo ${p.nome}`);
      h = passo('estado', 'Tocantins') + passo('regional', esc(niv.reg)) +
        `<span class="mt-pchip mt-atual" style="--c:${corCss(p.nome)}" aria-current="location" aria-label="${esc(p.nome)}, ${esc(numGrupo(p.ms))}"><b>${esc(p.nome)}</b><i>${esc(numGrupo(p.ms, true))}</i></span>`;
    } else {
      trilha.setAttribute('aria-label', `Município ${porCod[niv.mun].nome}`);
      h = passo('estado', 'Tocantins') + passo('regional', esc(niv.reg)) + passo('polo', esc(niv.pol)) + atual(esc(porCod[niv.mun].nome));
    }
    trilha.innerHTML = h;
    trilha.hidden = false;
  }

  async function cria() {
    L = window.L;
    TO = (window.TOCANTINS || []).filter(a => Array.isArray(a) && a.length > 2);
    if (!TO.length) throw new Error('sem o contorno do estado');
    limTO = L.latLngBounds([].concat(...TO));
    caixaSat = document.createElement('div');
    caixaSat.className = 'st-sat' + (fronteira ? '' : ' st-semfr');
    caixaSat.setAttribute('role', 'region');
    caixaSat.setAttribute('aria-label', 'Satélite do Tocantins com as regionais, os polos, os municípios e as linhas T1 e T2 dos alimentadores');
    caixa.append(caixaSat);
    map = L.map(caixaSat, { zoomControl: false, zoomSnap: 0, zoomDelta: 0.5, wheelPxPerZoomLevel: 90, maxZoom: 19, minZoom: 0,
      fadeAnimation: true, maxBoundsViscosity: 1, worldCopyJump: false });
    map.attributionControl.setPrefix(false);
    // roda rápida (pedido do usuário, "zoom reverso meio bugado"): o Leaflet jogava fora os giros que chegavam durante a
    // animação do zoom (250 ms; _tryAnimatedZoom devolve true sem fazer nada e o _delta já foi zerado): o giro espera a
    // animação acabar, somado aos seguintes
    { const sw = map.scrollWheelZoom, perf = sw._performZoom;
      sw._performZoom = function () {
        if (this._map._animatingZoom) { clearTimeout(this._timer); this._timer = setTimeout(L.Util.bind(this._performZoom, this), 40); return; }
        return perf.call(this);
      }; }
    const v0 = vistaDoSvg();
    map.setView(v0 ? v0.c : limTO.getCenter(), v0 ? v0.z : 7, { animate: false });
    await divisao();
    camadas(await urlGoogle());
    mascara = criaMascara();
    desenho = criaDesenho();
    paneL = map.createPane('st-linhas');
    paneL.classList.add('st-linhas');
    paneL.style.opacity = '0';
    rend = telaLinhas({ padding: 0.5, tolerance: 5, pane: 'st-linhas' });
    rend._sempre = true;                                  // (todo fim de movimento em partes)
    balao = document.createElement('div');
    balao.className = 'st-balao';
    balao.hidden = true;
    caixa.append(balao);
    poeLado();
    map.on('mousemove', aoMover);
    map.on('mouseout', () => { realca(null); realceArea(null); balao.hidden = true; });
    // (o mouse saindo pelo canvas das linhas não chega ao mouseout do mapa: o Leaflet entrega esse evento só à linha)
    caixaSat.addEventListener('pointerleave', () => { realca(null); realceArea(null); balao.hidden = true; map.getContainer().style.cursor = ''; });
    map.on('click', e => {
      const naLinha = !!(e.originalEvent && e.originalEvent._stLinha);
      if (ponteiro === 'touch' && !naLinha) { if (rotAl) { rotAl = null; pedeRotulos(); } realca(null); if (balao) balao.hidden = true; }
      // um ponto (losango, foco, número da NAE): no toque, o balão dele (o mouse já o mostra ao passar); não abre nada
      const pt = !naLinha && pontos.em(e.containerPoint);
      if (pt && pt.os && estado === 'on' && !voandoN && OSF) {   // uma OS de faixa: o cartão do alimentador dela, com a OS escolhida
        const o = OSF.os.find(q => q.n === pt.os);
        if (o) { abreCartao(o.al, e.latlng); osSel = o.n; realcaOs(o, false); enchCartao(); }
        return;
      }
      if (pt && estado === 'on' && !voandoN && !(ponteiro === 'touch' && fronteira && !niv.mun)) { if (ponteiro === 'touch' && e.originalEvent) poeBalao(pt.html, e.originalEvent); return; }
      cliqueArea(e.latlng);
    });
    caixaSat.addEventListener('pointerdown', e => { ponteiro = e.pointerType || 'mouse'; }, true);
    caixaSat.addEventListener('pointermove', e => { if (e.pointerType === 'mouse') ponteiro = 'mouse'; }, true);   // mouse depois do dedo (tela com os dois)
    caixaSat.addEventListener('wheel', e => { if (voandoN) e.preventDefault(); }, { passive: false });   // no voo, a roda não rola a página
    // a espessura das linhas muda com o zoom: só as opções, sem pedir redesenho (o moveend que vem logo depois redesenha todas)
    map.on('zoomend', () => grupos.forEach(g => g.forEach(pl => { if (pl._stCls !== 'PT') L.setOptions(pl, estiloDe(pl, false)); })));
    // o realce da linha: some no zoom e volta com as partes da vista nova (no fim de cada movimento)
    map.on('zoomanim zoom', () => { if (rlCv) rlCv.style.display = 'none'; });
    // a legenda das OS de faixa: os números da vista (e o "aproxime" de longe)
    map.on('moveend', () => { if (estado === 'on' && !voandoN && cams.has('faixa') && (map.getZoom() >= Z_OS || osZq !== false)) { osZq = map.getZoom() >= Z_OS; poeAviso(legenda()); } });
    rend._aoAtualizar = () => { if (sobre || alFixo) poeRealceLinha(); };
    // depois de arrastar ou do zoom do usuário: os nomes do polo de novo (cabem outros); bandeirinhas seguem presas ao contorno
    map.on('moveend', () => { if (estado === 'on' && !voandoN && niv.pol && !niv.mun) poeMarcas(true); else pedeRotulos(); });
    // a caixa mudou de tamanho (tela cheia, janela): refaz o mapa e o limite do zoom; num nível, o enquadramento dele
    // (fechado, fica para o próximo Ctrl+S: abre() refaz o tamanho antes de tudo)
    // (no estado, se ele estava inteiro à vista, continua inteiro e no meio: entrar e sair da tela cheia não corta o mapa)
    let tamAntes = '', inteiro = true, tRes = 0;
    map.on('resize', () => { tRes = performance.now(); });
    map.on('moveend', () => { if (estado === 'on' && !voandoN && performance.now() - tRes > 400) inteiro = map.getBounds().pad(0.03).contains(limTO); });
    if (window.ResizeObserver) new ResizeObserver(() => {
      if (!map || estado === 'off') return;
      const k = caixa.clientWidth + 'x' + caixa.clientHeight;
      if (k === tamAntes) return;
      tamAntes = k;
      tRes = performance.now();
      map.invalidateSize({ pan: false });
      lgsMax();
      if (estado !== 'on' || voandoN) return;
      limites(true);
      if (niv.reg) { const v = vistaDoNivel(niv); poeVista(v.c, v.z); }
      else if (inteiro) { const v = vistaDoEstado(); poeVista(v.c, v.z); }
      poeMarcas();
    }).observe(caixa);
    sincModo();
  }
  function limites(liga) {
    if (liga) {
      map.options.minZoom = 0;                             // (o enquadramento do estado não fica preso ao limite de antes)
      const v = vistaDoEstado(), z = map.getZoom();
      // (pousado no estado, o zoom pode ficar um fio abaixo da conta feita agora: sem esse fio, nada de setZoom e de
      // viewreset, que redesenha as linhas e refaz os quadros)
      map.setMinZoom(z < v.z && z > v.z - 1e-6 ? z : v.z);
      // nos níveis, também a vista do enquadramento (o município da beira do estado, ou ao lado da coluna, não é empurrado)
      // no celular, a vista do estado (entre os cartões de cima e os de baixo, vistaDoEstado: folga desigual em cima e
      // embaixo) também cabe: sem ela o Leaflet centrava o estado de novo na caixa e ele voltava para baixo dos cartões
      const lim = limTO.pad(0.06), mb = L.latLngBounds(lim.getSouthWest(), lim.getNorthEast());
      if (niv.reg) mb.extend(map.getBounds());
      else if (celular()) { const pc = map.project(v.c, v.z), h = map.getSize().divideBy(2); mb.extend(map.unproject(pc.subtract(h), v.z)).extend(map.unproject(pc.add(h), v.z)); }
      map.setMaxBounds(niv.reg || celular() ? mb : lim);
    } else {
      map.setMaxBounds(null);
      map.setMinZoom(0);
    }
  }
  // no voo entre níveis o mapa não aceita arrastar nem zoom (o voo não briga com a mão)
  function interage(sim) {
    ['dragging', 'scrollWheelZoom', 'touchZoom', 'doubleClickZoom', 'boxZoom'].forEach(h => { if (map[h]) map[h][sim ? 'enable' : 'disable'](); });
  }
  // para o arrasto com inércia e o voo do Leaflet. Sem o map.stop(): com zoomSnap 0 ele faz setZoom (um 'moveend') e ainda um
  // viewreset, e cada um redesenha todas as linhas e refaz os quadros (o começo de cada voo travava); só no meio de uma
  // animação de zoom do Leaflet (a roda) o stop() inteiro, que a termina
  const para = () => (map._animatingZoom ? map.stop() : map._stop());
  // muda a vista sem o viewreset do setView (que joga fora todos os quadros, inclusive os do fundo): o nítido baixa os da
  // vista nova; o fundo, que já tem o estado inteiro, fica
  function poeVista(c, z) {
    para();
    map._moveStart(true, false);
    map._move(c, z)._moveEnd(true);
  }
  // espera a camada terminar de baixar os quadros (ou o tempo acabar)
  const pronta = (l, ms) => new Promise(ok => {
    if (!l || !l.isLoading()) { ok(); return; }
    const t = setTimeout(ok, ms);
    l.once('load', () => { clearTimeout(t); ok(); });
  });

  // ---------- animação ----------
  let estado = 'off', quadro = 0, vez = 0;              // off | carregando | abrindo | on | fechando
  // troca de estado: o evento 'argos-sat-estado' {estado} no document (rede-t3.js e quem mais quiser acompanhar)
  function poeEstado(e) {
    if (estado === e) return;
    estado = e;
    document.dispatchEvent(new CustomEvent('argos-sat-estado', { detail: { estado: e } }));
  }
  let focoAntes = null;                                 // o foco de antes do satélite (volta para ele)
  const tempos = {};                                    // (medidas para os testes: pedido, começo e fim da animação)
  const suave = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const passo01 = (a, b, t) => { const x = Math.max(0, Math.min(1, (t - a) / (b - a))); return x * x * (3 - 2 * x); };
  // caminho do voo (o de flyTo/flyToBounds do Leaflet, van Wijk e Nuij): o zoom muda em ritmo constante e, se o destino
  // está longe, afasta um pouco no meio; e(0..1) → {p (px no zoom de partida), z}; S: o tamanho do caminho
  function caminho(from, to, z0, z1) {
    const t = map.getSize(), w0 = Math.max(t.x, t.y), w1 = w0 * map.getZoomScale(z0, z1), u1 = to.distanceTo(from) || 1, rho = 1.42, rho2 = rho * rho;
    const r = i => { const s1 = i ? -1 : 1, s2 = i ? w1 : w0, t1 = w1 * w1 - w0 * w0 + s1 * rho2 * rho2 * u1 * u1, b1 = 2 * s2 * rho2 * u1, b = t1 / b1, sq = Math.sqrt(b * b + 1) - b; return sq < 1e-9 ? -18 : Math.log(sq); };
    const sinh = n => (Math.exp(n) - Math.exp(-n)) / 2, cosh = n => (Math.exp(n) + Math.exp(-n)) / 2, tanh = n => sinh(n) / cosh(n);
    const r0 = r(0), S = (r(1) - r0) / rho;
    const w = s => w0 * (cosh(r0) / cosh(r0 + rho * s)), u = s => w0 * (cosh(r0) * tanh(r0 + rho * s) - sinh(r0)) / rho2;
    const f = e => (e >= 1 || !(S > 1e-6) ? { p: to, z: z1 } : { p: from.add(to.subtract(from).multiplyBy(u(e * S) / u1)), z: map.getScaleZoom(w0 / w(e * S), z0) });
    f.S = isFinite(S) ? Math.max(0, S) : 0;
    return f;
  }
  // leva o mapa da vista de agora até v (centro, zoom e a correção da altura), com a opacidade da caixa op(t) (t de 0 a 1),
  // quadro a quadro como o voo do Leaflet (_move com flyTo: o nítido fica quieto; os quadros do pouso vêm no fim); cada(e)
  // é chamado a cada quadro com o avanço (0..1); devolve uma promessa do fim (false se outra animação tomou o lugar)
  function anima(v, dur, op, cada) {
    cancelAnimationFrame(quadro);
    const minha = ++vez;
    const z0 = map.getZoom(), cam = caminho(map.project(map.getCenter(), z0), map.project(v.c, z0), z0, v.z);
    const kIni = +caixaSat.dataset.k || 1;
    nitido._quieto = true;
    para();
    map._moveStart(true, false);
    return new Promise(ok => {
      const t0 = performance.now();
      const fim = () => {
        nitido._quieto = false;
        if (cada) cada(1);
        const pede = rend && rend._redrawRequest;
        map._move(v.c, v.z)._moveEnd(true);
        semRedesenhoDobrado(pede);
        caixaSat.style.opacity = String(op(1));
        caixaSat.dataset.k = v.k;
        caixaSat.style.transform = v.k === 1 ? '' : `scaleY(${v.k})`;
        ok(true);
      };
      if (!dur) { fim(); return; }
      const f = agora => {
        if (minha !== vez) { nitido._quieto = false; ok(false); return; }
        const t = Math.min(1, Math.max(0, (agora - t0) / dur));
        if (t >= 1) { fim(); return; }
        const e = suave(t), q = cam(e);
        if (cada) cada(e);
        map._move(map.unproject(q.p, z0), q.z, { flyTo: true });
        const k = kIni + (v.k - kIni) * e;
        caixaSat.dataset.k = k;
        caixaSat.style.transform = Math.abs(k - 1) < 1e-4 ? '' : `scaleY(${k})`;
        caixaSat.style.opacity = String(op(t));
        quadro = requestAnimationFrame(f);
      };
      quadro = requestAnimationFrame(f);
    });
  }
  const duracao = v => { const z0 = map.getZoom(), S = caminho(map.project(map.getCenter(), z0), map.project(v.c, z0), z0, v.z).S; return Math.round(Math.min(1300, Math.max(700, 520 + 380 * S))); };
  // tudo o que depende do nível (fora o mapa): trilha, coluna, linhas, legenda
  function poeNivel(noPouso) {
    alvo.classList.toggle('st-nmun', !!niv.mun);
    poeEscopo(!noPouso);
    poeCartaoMun();
    poeAviso(legenda());
    poeTrilha();
  }
  // troca de nível com o satélite aberto: tudo o que é do nível muda já; o mapa voa até o enquadramento novo (o desenho de
  // antes se mistura no de depois) e, no pouso, entram as bandeirinhas ou os nomes. porTeclado: o foco vai ao 1º cartão
  async function vaiPara(n, porTeclado) {
    if (estado !== 'on' || !D) return;
    n = valida(n);
    nivAntes = niv;
    niv = n;
    mistura = 0;
    tiraMarcas();
    realca(null);
    realceArea(null);
    balao.hidden = true;
    poeNivel(true);
    tempos.nivel = performance.now();
    const v = vistaDoNivel(n);
    preBaixa(v);
    voandoN = true;
    desenho.desenha();                                    // (o svg do voo no lugar dos canvas, já com os dois níveis)
    paneL.style.opacity = '0.3';                          // as linhas esmaecem no voo e voltam nítidas no pouso
    limites(false);
    interage(false);
    const dur = calmo() ? 0 : duracao(v);
    tempos.durNivel = dur;
    // no pouso, as linhas com o estilo do nível novo e o redesenho delas em partes (telaLinhas)
    const ok = await anima(v, dur, () => 1, e => { mistura = e; if (e >= 1) { estilizaLinhas(); if (dur && rend._map) rend._partes = true; } });
    if (!ok) return;
    // o resto do pouso (limites, bandeirinhas ou nomes) depois das linhas, num quadro à parte: o do pouso já põe os quadros
    // nítidos do satélite, e cada quadro seguinte desenha um lote das linhas (tudo junto num quadro só travava)
    const minha = vez;
    if (dur) { await rend.prontas(); await new Promise(r => requestAnimationFrame(r)); }
    if (minha !== vez || estado !== 'on') return;
    voandoN = false;
    mistura = 1;
    nivAntes = niv;
    paneL.style.opacity = '1';
    interage(true);
    limites(true);
    desenho.desenha();
    poeMarcas();
    tempos.pouso = performance.now();
    if (dur) requestAnimationFrame(() => { if (minha === vez) desenho.fixa(); }); else desenho.fixa();
    if (porTeclado) {
      const alvoF = caixaSat.querySelector('.st-card') || (trilha && !trilha.hidden && trilha.querySelector('.mt-atual, button')) || caixaSat;
      alvoF.focus({ preventScroll: true });
    }
  }
  const sobe = () => vaiPara(sobeDe(niv), true);
  // botão Fronteira: só troca classes e o que fica na tela (as linhas não são redesenhadas). Ligada: os contornos e os
  // cartões do nível aberto (o Tocantins: as regionais). Desligada: some tudo isso e, num nível, o voo de volta ao estado
  // inteiro (as linhas de todos, sem esmaecer, no pouso)
  function poeFronteira(on) {
    on = !!on;
    if (on === fronteira) return;
    fronteira = on;
    lsSet('st-fronteira', on ? '1' : '0');
    sincFr();
    if (!map) return;
    caixaSat.classList.toggle('st-semfr', !on);
    tempos.fronteira = performance.now();
    if (on) {
      desenho.desenha(true);
      if (estado === 'on' && !voandoN) poeMarcas();
      return;
    }
    realceArea(null);
    if (balao) balao.hidden = true;
    map.getContainer().style.cursor = '';
    tiraMarcas();
    pedeRotulos();
    if (estado === 'on' && niv.reg) vaiPara(NIV0);
  }
  async function abre() {
    if (estado === 'on' || estado === 'abrindo' || estado === 'carregando') return;
    if (!caixa.clientWidth) return;                       // mapa escondido (quadro da central fora da tela): não abre às cegas
    const raiox = alvo.classList.contains('raiox');
    if (raiox) window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));   // desliga o raio-X
    const voltando = estado === 'fechando';
    poeEstado('carregando');
    tempos.pedido = performance.now();
    const ae = document.activeElement;
    if (!voltando) focoAntes = ae && ae !== document.body && !(caixaSat && caixaSat.contains(ae)) ? ae : null;
    const minha = ++vez;
    poeEstilo();
    olhoNoMapa(true);
    if (!voltando && visId() !== visVista) camsDaVisao(true);   // a visão do mapa mudou desde a última vez
    const tAviso = setTimeout(() => { if (estado === 'carregando') poeAviso(avisoSimples('carregando…')); }, 120);
    const recem = !map;
    try {
      await carregaLibs();
      if (!map) await cria();
      sincModo();                                         // (as linhas da visão aberta: a rede, ou a faixa na visão Limpeza)
      pontos.sinc();
    } catch (e) {
      clearTimeout(tAviso);
      poeEstado('off');
      olhoNoMapa(false);
      poeAviso(avisoSimples('não carregou (sem internet?)'));
      setTimeout(() => { if (estado === 'off' && aviso) { aviso.hidden = true; lado.hidden = true; lgs.hidden = true; } }, 3500);
      return;
    }
    if (minha !== vez || estado !== 'carregando') { clearTimeout(tAviso); return; }   // Ctrl+S de novo enquanto carregava
    map.invalidateSize({ pan: false });
    limites(false);
    interage(true);
    // o nível do mapa dos municípios (a regional, o polo ou o município aberto nele); Fronteira desligada, o estado inteiro
    if (!voltando) {
      const A = window.ARGOS_MAPA, s = fronteira && A && A.nivel ? A.nivel() : null;
      niv = valida(s ? { reg: s.reg, pol: s.pol, mun: s.mun } : NIV0);
      nivAntes = niv;
      mistura = 1;
    }
    clearTimeout(tAviso);
    poeNivel();
    if (!voltando) {
      // nasce com a área do mapa dos municípios, invisível, e espera os quadros da partida e o fundo do estado
      const v0 = vistaDoSvg();
      if (v0 && !recem) poeVista(v0.c, v0.z);
      if (v0) { caixaSat.dataset.k = v0.k; caixaSat.style.transform = `scaleY(${v0.k})`; }
      caixaSat.style.opacity = '0';
      recolheLegenda();
      alvo.classList.add('sat-to');
      mascara.desenha(true);
      desenho.desenha(true);
      await Promise.all([pronta(fundo, 6000), pronta(nitido, 2500)]);
      if (minha !== vez || estado !== 'carregando') return;
    } else alvo.classList.add('sat-to');
    poeEstado('abrindo');
    tempos.anim = performance.now();
    const v = vistaDoNivel(niv);
    preBaixa(v);
    const o0 = +caixaSat.style.opacity || 0;
    const ok = await anima(v, calmo() ? 0 : DUR_ABRE, t => o0 + (1 - o0) * passo01(0, 0.7, t), e => { if (e > 0.9) alvo.classList.add('st-cobre'); });
    if (!ok || estado !== 'abrindo') return;
    poeEstado('on');
    tempos.on = performance.now();
    alvo.classList.add('st-cobre');
    limites(true);
    // (a caixa mudou de tamanho no meio da animação, ex.: a tela cheia pedida pela casca: o enquadramento de novo; no
    // celular, também com a legenda já no lugar, que entra só agora: a vista do estado fica entre os cartões)
    const mudou = map.getSize().x !== Math.round(caixa.clientWidth) || map.getSize().y !== Math.round(caixa.clientHeight);
    if (mudou) map.invalidateSize({ pan: false });
    paneL.style.opacity = '1';
    poeAviso(legenda());
    if (!niv.reg && (mudou || celular() || !map.getBounds().pad(0.03).contains(limTO))) {
      limites(true);
      const ve = vistaDoEstado(), c0 = map.getCenter(), p0 = map.project(c0), p1 = map.project(ve.c);
      if (Math.abs(ve.z - map.getZoom()) > 0.01 || p0.distanceTo(p1) > 1) poeVista(ve.c, ve.z);
    }
    // as bandeirinhas e o foco num quadro à parte: o do fim da animação já prepara as linhas e põe os quadros
    const v2 = vez;
    await new Promise(r => requestAnimationFrame(r));
    if (estado !== 'on' || v2 !== vez || voandoN) return;
    poeMarcas();
    caixaSat.focus({ preventScroll: true });
  }
  // fechando: o mapa dos municípios vai direto ao nível do satélite (escondido embaixo dele, sem as transições: classe
  // st-salto) e espera o pouso dele; só então o satélite voa até a área dele e se dissolve
  async function sincroniza() {
    const A = window.ARGOS_MAPA;
    if (!A || !A.vai || !A.nivel) return;
    const s = A.nivel();
    if (igual({ reg: s.reg, pol: s.pol, mun: s.mun }, niv)) return;
    caixa.classList.add('st-salto');
    const pousou = new Promise(ok => {
      const f = () => { document.removeEventListener('argos-pouso', f); clearTimeout(t); ok(); };
      const t = setTimeout(f, 900);
      document.addEventListener('argos-pouso', f);
    });
    meu = true;
    try { await A.vai(niv.mun ? { cod: niv.mun } : niv.pol ? { polo: niv.pol } : niv.reg ? { reg: niv.reg } : {}, true); } catch (e) { /* o mapa segue como estava */ }
    meu = false;
    if (A.voando && A.voando()) await pousou;
    await new Promise(ok => requestAnimationFrame(() => ok()));
  }
  let meu = false;                                      // a troca de nível do mapa dos municípios fui eu que pedi (ao fechar)
  // a legenda da NAE (a do mapa dos municípios) não vem aberta no satélite (pedido do usuário): ele abre com ela recolhida,
  // sem os números nos cartões; a orelhinha mostra de novo. Ao fechar, ela volta como estava (a escolha guardada não muda)
  let legAntes = null;
  function recolheLegenda() {
    const A = window.ARGOS_MAPA;
    if (!A || !A.legenda || !A.legendaAberta) return;
    legAntes = A.legendaAberta();
    if (legAntes) A.legenda(false);
  }
  function devolveLegenda() {
    const A = window.ARGOS_MAPA;
    if (legAntes && A && A.legenda) A.legenda(true);
    legAntes = null;
  }
  async function fecha() {
    if (estado === 'off' || estado === 'fechando') return;
    tiraPino();
    fechaAl(); fechaCartao();                              // (o mapa do alimentador por cima e o cartão saem com o satélite)
    if (estado === 'carregando') {
      ++vez; poeEstado('off'); alvo.classList.remove('sat-to', 'st-cobre', 'st-nmun');
      olhoNoMapa(false);
      devolveLegenda();
      if (lado) { lado.hidden = true; lgs.hidden = true; }
      if (trilha) trilha.hidden = true;
      return;
    }
    poeEstado('fechando');
    tempos.fecha = performance.now();
    cancelAnimationFrame(quadro);
    ++vez;                                                 // um voo entre níveis em andamento para aqui
    voandoN = false;
    mistura = 1;
    nivAntes = niv;
    realca(null);
    realceArea(null);
    tiraMarcas();
    if (balao) balao.hidden = true;
    if (lado) { lado.hidden = true; lgs.hidden = true; }
    paneL.style.opacity = '0';
    limites(false);
    interage(true);
    if (fronteira) await sincroniza();                     // (desligada: o mapa dos municípios fica como estava)
    if (estado !== 'fechando') { caixa.classList.remove('st-salto'); return; }   // Ctrl+S de novo no meio: abre() tomou o lugar
    alvo.classList.remove('sat-to', 'st-cobre', 'st-nmun');   // nomes e bandeiras do mapa voltam enquanto o satélite se dissolve
    devolveLegenda();
    // o olho e a barra voltam para cima do mapa dos municípios: ele fica menor; o voo de volta mira o tamanho novo (o
    // mapa dos municípios se ajusta no quadro seguinte, ainda embaixo do satélite)
    olhoNoMapa(false);
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    if (estado !== 'fechando') { caixa.classList.remove('st-salto'); return; }
    caixaSat.style.visibility = 'visible';                 // (a classe saiu: fica visível até o fim)
    const v = vistaDoSvg() || vistaDoEstado(), o0 = caixaSat.style.opacity === '' ? 1 : +caixaSat.style.opacity;
    const ok = await anima(v, calmo() ? 0 : DUR_FECHA, t => o0 * (1 - passo01(0.25, 1, t)));
    caixaSat.style.visibility = '';
    caixa.classList.remove('st-salto');
    if (!ok || estado !== 'fechando') return;
    poeEstado('off');
    tempos.off = performance.now();
    caixaSat.style.opacity = '0';
    rend.soltaPartes();                                    // (o canvas à parte das linhas sai da memória)
    // o foco sai do satélite: volta para onde estava (sem o anel de foco num elemento que ninguém escolheu)
    const ae = document.activeElement;
    if (ae && (caixaSat.contains(ae) || (lado && lado.contains(ae)) || (trilha && trilha.contains(ae)))) {
      if (focoAntes && focoAntes.isConnected) focoAntes.focus({ preventScroll: true }); else ae.blur();
    }
  }
  const alterna = () => (estado === 'on' || estado === 'abrindo' || estado === 'carregando' ? fecha() : abre());

  // raio-X ligado (Ctrl+X, ou segurar o olho): o satélite fecha. Legenda recolhida ou mostrada (sem-nae): os cartões mudam
  // de tamanho (o número sai ou volta) e são postos de novo
  let rxAntes = alvo.classList.contains('raiox'), semNae = alvo.classList.contains('sem-nae');
  new MutationObserver(() => {
    const rx = alvo.classList.contains('raiox'), sn = alvo.classList.contains('sem-nae');
    if (rx && !rxAntes && estado !== 'off' && estado !== 'fechando') fecha();
    rxAntes = rx;
    if (sn !== semNae) { semNae = sn; if (estado === 'on' && !voandoN) poeMarcas(); }
  })
    .observe(alvo, { attributes: true, attributeFilter: ['class'] });
  // visão trocada na legenda (NAE, Manutenção…): os números do nível de novo
  // (na visão Limpeza de faixa, as linhas pela situação da faixa; ao sair dela, a rede de novo)
  // (a troca feita por fora deixa só a camada da visão nova; a que eu pedi, ao ligar ou desligar uma camada, não mexe nelas)
  document.addEventListener('argos-visao', () => {
    if (estado !== 'on' || !D) return;
    if (!meuVis && visId() !== visVista) { camsDaVisao(false); sincCams(); pontos.sinc(); }
    poeNivel(); if (!voandoN) poeMarcas(); sincModo();
  });
  // o mapa dos municípios trocou de nível por fora com o satélite aberto (busca da barra, Voltar): o satélite acompanha
  // (com a Fronteira desligada não há níveis aqui: o satélite só voa até a área, sem divisas; o estado inteiro, de volta)
  let areaVista = null;
  document.addEventListener('argos-nivel', e => {
    if (meu || estado !== 'on' || !D) return;
    const d = e.detail || {}, n = valida({ reg: d.reg, pol: d.pol, mun: d.mun });
    if (fronteira) { if (!igual(n, niv)) vaiPara(n); return; }
    if (d.al || voandoN) return;                           // (o alimentador: quem pediu já deu o zoom nele)
    const a = areaDe(n), k = a ? a.tipo + ':' + a.nome : '';
    if (k === areaVista) return;
    areaVista = k;
    tiraPino();
    if (!a) { const v = vistaDoEstado(); if (calmo()) map.setView(v.c, v.z, { animate: false }); else map.flyTo(v.c, v.z, { duration: 1 }); return; }
    const c = caixa.getBoundingClientRect(), col = lado && !lado.hidden ? lado.getBoundingClientRect() : null, t = map.getSize();
    const esq = col && t.x > 760 ? Math.min(t.x / 2.5, col.right - c.left + 16) : 24;
    const op = { paddingTopLeft: L.point(esq, 24), paddingBottomRight: L.point(24, 24) };
    if (calmo()) map.fitBounds(a.b, Object.assign({ animate: false }, op)); else map.flyToBounds(a.b, Object.assign({ duration: 1.1 }, op));
  });

  // ---------- teclado ----------
  const visivel = () => !!(alvo.offsetParent || cheia());
  function tecla(e) {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && (e.key === 's' || e.key === 'S' || e.code === 'KeyS')) {
      if (!visivel()) return;
      e.preventDefault();                                  // sem o "Salvar página" do navegador
      if (e.repeat) return;
      alterna();
    } else if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && (e.code === 'KeyM' || e.key === 'm' || e.key === 'M')) {
      // Ctrl+M (o modo Limpeza de faixa do mapa do alimentador): com o mapa dele aberto por cima, é dele; com um alimentador
      // escolhido (o cartão, ou o mouse em cima da linha), abre o mapa dele já no modo
      if (!visivel() || estado !== 'on') return;
      e.preventDefault();
      if (e.repeat) return;
      if (sob) {
        try { const w = sob.fr.contentWindow; w.focus(); w.dispatchEvent(new KeyboardEvent('keydown', { key: 'm', code: 'KeyM', ctrlKey: true, bubbles: true, cancelable: true })); } catch (er) { /* quadro saiu */ }
        return;
      }
      const cod = (cartaoAl && !cartaoAl.hidden && cartaoCod) || sobre;
      if (cod) { abreAl(cod, 'faixa'); return; }
      avisoSob(`Clique num alimentador e use ${MAC ? '⌘M' : 'Ctrl+M'} para a limpeza de faixa`);
      setTimeout(() => { if (!sob) avisoSob(null); }, 2600);
    } else if (e.key === 'Escape' && sob && !e.defaultPrevented) {
      e.preventDefault(); e.stopPropagation(); fechaAl();   // o mapa do alimentador aberto (ou abrindo) por cima: volta ao satélite
    } else if (e.key === 'Escape' && cartaoAl && !cartaoAl.hidden && estado === 'on' && !e.defaultPrevented && !(document.activeElement && document.activeElement.closest && document.activeElement.closest('#ativo, .gis-cartao'))) {
      e.preventDefault(); e.stopPropagation(); fechaCartao(true);   // o cartão do alimentador sai antes
    } else if (e.key === 'Escape' && pino && estado === 'on' && !e.defaultPrevented && !(document.activeElement && document.activeElement.closest && document.activeElement.closest('#ativo, .gis-cartao'))) {
      e.preventDefault(); e.stopPropagation(); tiraPino();  // o ponto marcado pela busca sai antes
    } else if (e.key === 'Escape' && estado !== 'off' && estado !== 'fechando' && !e.defaultPrevented) {
      const ab = caixa.querySelector('.mt-abrindo');
      if (ab && !ab.hidden) return;                         // Esc cancela antes o "Abrindo…" do alimentador
      const ao = document.activeElement;
      if (ao && ao.closest && ao.closest('#ativo, .mt-vis-menu, .gis-cartao, .gis-vis')) return;   // Esc na busca ou no menu da legenda: é deles
      e.preventDefault();
      e.stopPropagation();                                  // o mapa não sobe de nível nem sai da tela cheia por este Esc
      // (o Esc é o Voltar: sobe um nível; no estado inteiro em tela cheia, sai dela, de volta à Central; fora dela, o mapa
      // dos municípios, como antes)
      if (estado === 'on' && niv.reg) sobe(); else if (estado === 'on' && cheia()) telaCheia(false); else fecha();
    }
  }
  window.addEventListener('keydown', tecla, true);
  // ---------- o que as outras partes da página usam (busca-gis.js, busca-ativo.js, rede-t3.js, a casca central/) ----------
  // abre, estado(), map(), L(): o satélite. cams(): as camadas ligadas ('nae', 'faixa', 'insp', 'imn', 'man', 'fogo'; a cada
  // mudança, o evento 'argos-sat-cams' {cams} no document). cls(): T1, T2 e T3 ligados (o T3 é desenhado por rede-t3.js,
  // que ouve 'argos-cls' {c: 'T3', on}). 'argos-sat-estado' {estado}: a cada troca de estado. zoomAl(cod): zoom na rede do
  // alimentador. abreAl(cod, modo): o mapa do alimentador por cima do satélite (modo 'faixa': já no Ctrl+M); cartao(cod):
  // o cartão dele; fechaAl(); voltar(): um passo atrás (o botão Voltar). ponto({lat, lon, titulo, sub}): voa até o ponto e marca. cheia(sim): a
  // tela cheia do próprio mapa (a da casca central/ ao abrir o módulo Mapa). realca(cod): acende a rede (a busca, ao marcar)
  window.ARGOS_SATMAP = { abre, estado: () => estado, map: () => map, L: () => L, cams: () => [...cams], cls: () => ({ T1: !clsOff.has('T1'), T2: !clsOff.has('T2'), T3: t3On }),
    zoomAl: cod => zoomAl(cod), abreAl: (cod, modo) => abreAl(cod, modo), cartao: (cod, ll) => abreCartao(cod, ll), fechaAl: () => fechaAl(), voltar: () => voltar(), ponto: o => ponto(o), tiraPonto: () => tiraPino(), cheia: sim => telaCheia(sim),
    realca: cod => { if (estado === 'on' && map) realca(cod && grupos.has(cod) ? cod : null); } };
  // a tela cheia do mapa dos municípios (mapa-municipios.js: a classe .mt-cheia, o mapa cobre a janela; o botão .mt-tc e
  // o Esc saem). Pedida por fora (sem o gesto do usuário aqui dentro), só a da página: a classe e o botão no estado certo
  function telaCheia(sim) {
    if (sim === undefined) return cheia();
    sim = !!sim;
    if (sim === cheia()) return sim;
    if (!sim && (document.fullscreenElement || document.webkitFullscreenElement)) { const p = (document.exitFullscreen || document.webkitExitFullscreen).call(document); if (p && p.catch) p.catch(() => {}); return false; }
    alvo.classList.toggle('mt-cheia', sim);
    document.documentElement.classList.toggle('mt-cheia-trava', sim);
    document.dispatchEvent(new Event('fullscreenchange'));   // (o botão .mt-tc do mapa-municipios.js troca o ícone e o nome)
    return sim;
  }
  // ?sat=1 (link direto, para o celular sem teclado: …/teste/central/?sat=1#mapa, a casca passa o ?… ao mapa): abre o
  // satélite assim que o mapa dos municípios estiver desenhado (até 20 s)
  // (?al=<COD>, o endereço antigo do mapa do alimentador aberto por cima do satélite: agora só o zoom na rede dele)
  const Q0 = new URLSearchParams(location.search), AL0 = Q0.get('al');
  // (pedido do usuário: o mapa já abre em satélite; ?sat=0 abre no mapa dos municípios, como antes)
  if (Q0.get('sat') !== '0' || AL0) {
    // o olho da busca já nasce dentro do mapa (sem a barra em cima: o mapa não muda de tamanho quando o satélite abre)
    poeEstilo(); olhoNoMapa(true);
    const t0 = Date.now();
    const tenta = () => {
      // (só com o mapa à vista: aberto no quadro escondido da central, o satélite travava em 'abrindo')
      if (svg.querySelectorAll('path').length > 100 && visivel() && caixa.clientWidth > 0 && !document.hidden) {
        if (estado !== 'on' && estado !== 'abrindo' && estado !== 'carregando') abre();
        if (AL0) { const t1 = Date.now(), al = () => { if (estado === 'on' && !voandoN && ativo) zoomAl(AL0); else if (Date.now() - t1 < 20000) setTimeout(al, 150); }; al(); }
        return;
      }
      if (Date.now() - t0 < 20000 || Q0.get('sat') !== '1') setTimeout(tenta, Date.now() - t0 < 20000 ? 200 : 600);   // automático: espera o mapa aparecer, sem prazo
    };
    setTimeout(tenta, 300);
  }
  // tela nova (central/): o mapa fica num quadro; com o foco na casca (dock, topo), o atalho chega lá
  try {
    const P = window.parent, fr = window.frameElement;
    if (P && P !== window && fr && P.document) {
      const h = e => { if (fr.getClientRects().length) tecla(e); };
      const poe = v => { try { P[v ? 'addEventListener' : 'removeEventListener']('keydown', h, true); } catch (er) { /* casca já foi */ } };
      poe(true);
      addEventListener('pagehide', () => poe(false));
      addEventListener('pageshow', e => { if (e.persisted) poe(true); });   // de volta pelo Voltar (bfcache)
    }
  } catch (e) { /* quadro de outra origem */ }
  // para os testes (scripts/teste_sat_to_tela.js)
  const rectCaixa = e => { const c = caixaSat.getBoundingClientRect(), q = e.getBoundingClientRect(); return { x: q.left - c.left, y: q.top - c.top, w: q.width, h: q.height }; };
  window.__satTo = { estado: () => estado, mapa: () => map, alterna, abre, fecha, linhas: () => nLinhas, semRede: () => semRede.size, sobre: () => sobre,
    vistaSvg: () => (L ? vistaDoSvg() : null), tempos,
    // parado: sem linhas entrando, sem desenho das linhas em curso, sem desenho adiado da máscara e da divisão
    ocioso: () => !!map && !montando() && !(rend && rend._job) && !(mascara && mascara.pendente()) && !(desenho && desenho.pendente()),
    pintor: () => (pintor ? 'worker' : rend && rend._img ? 'pagina' : 'canvas'),
    forca: () => { if (mascara) mascara.desenha(true); if (desenho) desenho.desenha(true); },
    // o canvas das linhas como está (feito pelo pintor ou em partes) contra o redesenho inteiro do Leaflet nele mesmo:
    // quantos valores de pixel mudam (0: o mesmo desenho)
    confereLinhas: () => {
      rend.terminaPartes();
      const cv = rend._img || rend._container, W = cv.width, H = cv.height, bb = rend._vis.b, k = L.Browser.retina ? 2 : 1;
      const tira = () => { const c = document.createElement('canvas'); c.width = W; c.height = H; return c; };
      const ca = tira(), xa = ca.getContext('2d', { willReadFrequently: true });
      xa.drawImage(cv, 0, 0);
      const a = xa.getImageData(0, 0, W, H).data;
      // o L.Canvas._draw (o redesenho inteiro do Leaflet) num canvas igual
      const cb = tira(), xb = cb.getContext('2d', { willReadFrequently: true }), ctx0 = rend._ctx;
      xb.scale(k, k); xb.translate(-bb.min.x, -bb.min.y);
      rend._ctx = xb; rend._redrawBounds = null;
      try { rend._draw(); } finally { rend._ctx = ctx0; }
      const b = xb.getImageData(0, 0, W, H).data;
      let n = 0, cheios = 0;
      for (let i = 0; i < a.length; i++) { if (a[i] !== b[i]) n++; if ((i & 3) === 3 && a[i]) cheios++; }
      return { dif: n, px: a.length / 4, cheios, modo: rend._img ? 'imagem' : 'canvas' };
    },
    nivel: () => Object.assign({}, niv), vai: n => vaiPara(n), sobe, voando: () => voandoN,
    // zoom na rede de um alimentador (o clique na linha não abre mais nada) e as etiquetas das OS do alimentador do mouse
    zoomAl: cod => zoomAl(cod), rotAl: () => rotAl, pino: () => (pino ? pino.getLatLng() : null),
    // o cartão do alimentador, o mapa dele por cima (abreAl), o Voltar e as OS de faixa
    cartao: (cod, ll) => { abreCartao(cod, ll ? L.latLng(ll) : null); return !!cartaoAl && !cartaoAl.hidden; }, cartaoCod: () => (cartaoAl && !cartaoAl.hidden ? cartaoCod : null),
    fechaCartao: () => fechaCartao(), abreAl: (cod, modo) => abreAl(cod, modo), fechaAl: () => fechaAl(), voltar: () => voltar(), alFixo: () => alFixo,
    // um ponto (px da janela do quadro) em cima de uma linha do alimentador, dentro da vista (o meio de um vão)
    ptAl: cod => {
      const g = grupos.get(cod), b = map.getBounds().pad(-0.1), r = caixaSat.getBoundingClientRect();
      for (const pl of g || []) {
        const ls = pl.getLatLngs ? pl.getLatLngs() : [], fl = Array.isArray(ls[0]) ? ls : [ls];
        for (const l of fl) for (let i = 1; i < l.length; i++) {
          const m = L.latLng((l[i - 1].lat + l[i].lat) / 2, (l[i - 1].lng + l[i].lng) / 2);
          if (b.contains(m)) { const p = map.latLngToContainerPoint(m); return { x: r.left + p.x, y: r.top + p.y, lat: m.lat, lng: m.lng }; }
        }
      }
      return null;
    },
    alAberto: () => (sob ? { cod: sob.cod, on: sob.on, modo: sob.modo, src: sob.fr.getAttribute('src') } : null), osf: () => OSF, osSel: () => osSel,
    // botão Fronteira: pede true/false (como o clique no botão, com o satélite aberto); devolve a escolha
    fronteira: v => { if (v !== undefined && estado === 'on') poeFronteira(v); return fronteira; },
    // visão Limpeza: o conjunto na tela ('rede' ou 'faixa'), os km de cada situação no nível (ordem de SIT), o total do
    // nível somado dos municípios, a data de referência e o trecho mais perto de um ponto (px do quadro)
    modo: () => (ativo ? ativo.nome + (ativoX ? '+' + ativoX.nome : '') : null), quer: () => querConj().nome + (querX() ? '+' + querX().nome : ''),
    // camadas: as ligadas, ligar/desligar (como a fileira), quem pinta as linhas, os pontos desenhados, os dados lidos
    cams: () => [...cams], cam: (id, on) => { if (estado === 'on') alternaCam(id, on); return [...cams]; }, dono: () => dono(),
    pontos: () => ({ ligado: pontos.ligado(), alvos: pontos.alvos().map(a => ({ x: a.x, y: a.y, al: a.al, txt: a.html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim() })) }),
    camDados: t => DADOS[t] || null, camErro: t => ERRO[t] || null, naeFaixas: () => faixasNae().slice(), naeRam: v => { if (v !== undefined) { naeRam.on = !!v; naeFx = null; restilizaV(); pontos.pede(); if (estado === 'on') poeAviso(legenda()); } return naeRam.on; },
    corNae: i => corNae(i), classeNae: v => classeNae(v, faixasNae()), inCorAno: a => inCorAno(a), exCorAno: a => exCorAno(a), mnCor: () => MN_COR.slice(), foCor: i => corFo(i),
    linhasV: () => { const out = []; grupos.forEach(g => g.forEach(pl => { if (pl._stV) out.push({ al: pl._stAl, v: pl._stV, cls: pl._stCls, anos: pl._stAnos || null, nae: pl._stNae ? naeDe(pl._stNae) : null, cor: pl.options.color, op: pl.options.opacity, fill: pl.options.fillColor }); })); return out; },
    lePor: () => (leitor ? 'worker' : leitor === false ? 'pagina' : 'nada'),
    // vista Por ano: a vista (pede 'ano' ou 'sit'), os km do nível (kmAno), anos desligados e as etiquetas na tela
    vistaFx: v => { if (v && v !== vistaFx) { vistaFx = v; lsSet('st-fx-vista', v); tiraRotulos(); sincModo(); if (estado === 'on') poeAviso(legenda()); } return vistaFx; },
    kmAno: () => kmAno(), anos: () => (F ? F.anos.slice() : []), corAno: a => corAno(a),
    dadosFx: () => F, rotulos: () => rotulos.map(mk => { const e = mk.getElement() && mk.getElement().firstElementChild; return e ? Object.assign({ cls: e.className, txt: e.textContent }, rectCaixa(e)) : null; }).filter(Boolean),
    pedaco: () => (pcEm ? { anos: pcEm.anos.slice(), mk: pcEm.mk, m: pcEm.m } : null),
    faixa: () => (F ? { hoje: F.hoje, sit: SIT.slice(), km: kmFaixa(), muns: F.muns, cores: Object.assign({}, SIT_COR), nomes: Object.assign({}, SIT_NOME) } : null),
    trecho: (cod, x, y) => (map ? trechoEm(cod, map.containerPointToLatLng([x, y])) : null),
    ocupados: () => (map ? ocupados() : []),
    destino: (x, y) => (map ? destino(map.containerPointToLatLng([x, y])) : null),
    realce: () => (realceA ? realceA.tipo + ':' + realceA.nome : null),
    escopo: () => (escopo ? [...escopo] : null),
    cores: () => (D && niv.reg ? Object.fromEntries(D.reg[niv.reg].polos.map(p => [p, D.pol[p].cor])) : null),
    // cartões (bandeirinhas) e nomes na tela: retângulos na caixa do satélite
    marcas: () => [...caixaSat.querySelectorAll('.st-card, .mt-mn')].map(e => Object.assign({ tipo: e.classList.contains('st-card') ? 'cartao' : 'nome', txt: e.textContent, area: e.dataset.area || e.dataset.cod || '' }, rectCaixa(e))),
    // anéis (lat/lon) da área aberta, para medir o preto só onde não há véu
    foco: () => { const a = areaDe(niv); return a ? a.aneis.map(({ s }) => s.map(([x, y]) => svgLL(x, y))) : null; },
    focoAntes: () => { const a = voandoN && mistura < 1 ? areaDe(nivAntes) : null; return a ? a.aneis.map(({ s }) => s.map(([x, y]) => svgLL(x, y))) : null; },
    // um ponto (px da janela do quadro) dentro da área tipo:nome, sem linha a menos de r px nem cartão por cima, o mais
    // perto do ponto do nome dela
    pontoLivre: (tipo, nome, r = 9) => {
      rend.terminaPartes();                                 // (as linhas do pouso inteiras no canvas)
      const a = tipo === 'reg' ? D.reg[nome] : tipo === 'pol' ? D.pol[nome] : D.mun[nome];
      if (!a) return null;
      const t = map.getSize(), c = caixaSat.getBoundingClientRect(), obst = ocupados().concat([...caixaSat.querySelectorAll('.st-card, .mt-mn')].map(e => {
        const q = rectCaixa(e); return { left: q.x, top: q.y, right: q.x + q.w, bottom: q.y + q.h };
      }));
      const cv = rend._img || rend._container, b = (rend._vis && rend._vis.b) || rend._bounds, s = cv.width / Math.max(1, b.max.x - b.min.x);
      const cp = document.createElement('canvas');
      cp.width = cv.width; cp.height = cv.height;
      const cx2 = cp.getContext('2d', { willReadFrequently: true });
      cx2.drawImage(cv, 0, 0);
      const px = cx2.getImageData(0, 0, cv.width, cv.height).data;
      const linha = (x, y) => {
        const lp = map.containerPointToLayerPoint([x, y]), cx = Math.round((lp.x - b.min.x) * s), cy = Math.round((lp.y - b.min.y) * s), R = Math.ceil(r * s);
        for (let j = cy - R; j <= cy + R; j++) for (let i = cx - R; i <= cx + R; i++) {
          if (i < 0 || j < 0 || i >= cv.width || j >= cv.height) continue;
          if (px[(j * cv.width + i) * 4 + 3] > 8) return true;
        }
        return false;
      };
      // longe da divisa: o mouse ali e a 8 px em volta cai nesta área (munEm, o que a dica usa: os anéis simplificados
      // de dois municípios vizinhos se cruzam um pouco na divisa, e lá vale o 1º da lista)
      const quem = (x, y) => { const m = munEm(map.containerPointToLatLng([x, y])); return m && (tipo === 'reg' ? m.reg : tipo === 'pol' ? m.polo : m.cod); };
      const firme = (x, y) => [[0, 0], [8, 0], [-8, 0], [0, 8], [0, -8]].every(([dx, dy]) => quem(x + dx, y + dy) === nome);
      const rot = map.latLngToContainerPoint(a.rot);
      let melhor = null;
      for (let y = 16; y < t.y - 16; y += 6) for (let x = 16; x < t.x - 16; x += 6) {
        const ll = map.containerPointToLatLng([x, y]);
        if (!dentro(a, PA * ll.lng + PB, PC * ll.lat + PD)) continue;
        if (obst.some(o => x > o.left - 10 && x < o.right + 10 && y > o.top - 10 && y < o.bottom + 10)) continue;
        const d = Math.hypot(x - rot.x, y - rot.y);
        if (melhor && d >= melhor.d) continue;
        if (linha(x, y) || !firme(x, y)) continue;
        melhor = { x, y, d };
      }
      return melhor && { x: c.left + melhor.x, y: c.top + melhor.y };
    } };
})();
