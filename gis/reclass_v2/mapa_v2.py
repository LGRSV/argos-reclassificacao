# Monta o mapa_conferencia.html (autônomo: Leaflet do site/assets/leaflet embutido, satélite Esri) com os alimentadores
# de conferência gravados por gera_reclass_v2.py em conferencia_dados.js. Cores: T1 azul, T2 verdes (um tom por letra),
# T3 amarelo fino, T3 novo da faca laranja. Botões Antes (ARGOS 2.0) / Depois (v2). Endereço: mapa_conferencia.html#AL01020023
# Uso: py -3 -X utf8 mapa_v2.py
import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
LEAF = os.path.join(os.path.dirname(os.path.dirname(AQUI)), 'site', 'assets', 'leaflet')

HTML = r"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Conferência reclassificação v2</title>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans+Condensed:wght@600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<style>%%LEAFLET_CSS%%</style>
<style>
:root{--bg:#000;--paper:#111314;--fg:#e7eaeb;--muted:#9aa4ab;--line:#2a2f33;--accent:#f08a5d;--vidro:rgba(15,20,23,.86);
--f-body:"IBM Plex Sans",system-ui,sans-serif;--f-mono:"IBM Plex Mono",ui-monospace,monospace;--f-display:"IBM Plex Sans Condensed",system-ui,sans-serif}
html,body{margin:0;height:100%;background:var(--bg);color:var(--fg);font:14px/1.45 var(--f-body)}
#map{position:absolute;inset:0;background:#0f1417}
.painel{position:absolute;z-index:1000;top:12px;left:12px;width:min(360px,calc(100% - 24px));max-height:calc(100% - 24px);overflow:auto;
background:var(--vidro);border:1px solid rgba(255,255,255,.12);border-radius:14px;padding:12px 14px;box-shadow:0 2px 8px rgb(0 0 0/.35)}
.painel h1{font:700 18px/1.1 var(--f-display);margin:0 0 8px;color:var(--accent);letter-spacing:.02em}
select,button{font:inherit;color:var(--fg);background:#1c2124;border:1px solid #5f6b73;border-radius:10px;padding:6px 10px}
button[aria-pressed=true]{background:var(--accent);color:#14181b;border-color:var(--accent);font-weight:600}
.lin{display:flex;gap:8px;align-items:center;margin:6px 0;flex-wrap:wrap}
table{border-collapse:collapse;width:100%;font-size:12.5px;margin-top:6px}
td,th{padding:3px 6px;border-bottom:1px solid var(--line);text-align:right;font-family:var(--f-mono)}
td:first-child,th:first-child{text-align:left;font-family:var(--f-body)}
th{color:var(--muted);font-weight:600}
.leg i{display:inline-block;width:22px;height:4px;border-radius:2px;margin-right:6px;vertical-align:middle}
.leg div{margin:2px 0;font-size:12.5px}
.mut{color:var(--muted);font-size:12px}
.anc{font-size:12px;margin:2px 0}
.rot{background:none;border:0;box-shadow:none;color:#fff;font:600 11px/1 var(--f-mono);text-shadow:0 0 3px #000,0 0 3px #000,0 0 2px #000;white-space:nowrap}
.rot.t1{color:#9cc3ff}.rot.t2{color:#86efac}.rot.t3n{color:#fdba74}
.leaflet-tooltip{font:12px/1.3 var(--f-body)}
</style></head><body>
<div id="map"></div>
<div class="painel">
  <h1>ARGOS · reclassificação v2</h1>
  <div class="lin"><select id="al" aria-label="Alimentador"></select></div>
  <div class="lin"><button id="bt-dep" aria-pressed="true">Depois (v2)</button><button id="bt-ant" aria-pressed="false">Antes (ARGOS 2.0)</button></div>
  <div class="lin"><label><input type="checkbox" id="ck-t3" checked> mostrar T3</label><label><input type="checkbox" id="ck-rot" checked> nomes</label></div>
  <div id="res"></div>
  <div class="leg" id="leg"></div>
  <div id="ancs"></div>
  <p class="mut">T1 = intermunicipal · T2 = ramal (letra por DJ/religador) · T3 = depois de fusível ou faca de derivação. Regras: REGRAS_RECLASSIFICACAO_ARGOS.html</p>
</div>
<script>%%LEAFLET_JS%%</script>
<script>%%DADOS%%</script>
<script>
const C = window.CONF, ALS = Object.keys(C).sort();
const map = L.map('map', {preferCanvas: true, zoomControl: false});
L.control.zoom({position: 'topright'}).addTo(map);
L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
  {maxZoom: 19, attribution: 'Esri World Imagery'}).addTo(map);
const VERDES = ['#22c55e','#86efac','#10b981','#4ade80','#a3e635','#14b8a6','#65a30d','#34d399','#bef264','#5eead4'];
const COR = {T1: '#3b82f6', T3: '#facc15'};
let modo = 'dep', camada = L.layerGroup().addTo(map), atual = null;
const sel = document.getElementById('al');
ALS.forEach(a => { const o = document.createElement('option'); o.value = a; const r = C[a].resumo;
  o.textContent = `${a} · ${r.se_nome || ''} · ${Math.round(r.km)} km`; sel.append(o); });
const km = x => (x || 0).toLocaleString('pt-BR', {maximumFractionDigits: 1});
function meio(ls) { let best = null, bl = -1; ls.forEach(l => { if (l.length > bl) { bl = l.length; best = l; } }); return best ? best[Math.floor(best.length / 2)] : null; }
function desenha() {
  camada.clearLayers();
  const d = C[atual], r = d.resumo, mostraT3 = document.getElementById('ck-t3').checked, rot = document.getElementById('ck-rot').checked;
  const novosT3 = new Set(d.facas.map(f => f[3]));
  let iv = 0; const corT2 = {};
  const lista = modo === 'dep' ? d.novo.map(t => ({nome: t[0], cls: t[1], km: t[2], ls: t[3]}))
                               : d.antes.map(t => ({nome: t[0], cls: t[1], km: null, ls: t[2]}));
  lista.sort((a, b) => (a.cls === 'T3') - (b.cls === 'T3'));
  const desenhar = [...lista.filter(t => t.cls === 'T3'), ...lista.filter(t => t.cls !== 'T3')];
  desenhar.forEach(t => {
    if (t.cls === 'T3' && !mostraT3) return;
    let cor = COR[t.cls], w = t.cls === 'T1' ? 5 : t.cls === 'T2' ? 4 : 2;
    if (t.cls === 'T2') { cor = corT2[t.nome] = corT2[t.nome] || VERDES[iv++ % VERDES.length]; }
    const novo = modo === 'dep' && t.cls === 'T3' && novosT3.has(t.nome);
    if (novo) { cor = '#fb923c'; w = 3; }
    const pl = L.polyline(t.ls, {color: cor, weight: w, opacity: t.cls === 'T3' && !novo ? .75 : .95})
      .bindTooltip(`<b>${t.nome}</b> · ${t.cls}${t.km != null ? ' · ' + km(t.km) + ' km' : ''}${novo ? ' · T3 novo (faca)' : ''}`, {sticky: true});
    camada.addLayer(pl);
    if (rot && (t.cls !== 'T3' || novo)) {
      const p = meio(t.ls);
      if (p) camada.addLayer(L.marker(p, {interactive: false, icon: L.divIcon({className: 'rot ' + (t.cls === 'T1' ? 't1' : t.cls === 'T2' ? 't2' : 't3n'), html: t.nome, iconSize: null})}));
    }
  });
  d.rl.forEach(([n, tp, la, lo]) => camada.addLayer(L.circleMarker([la, lo], {radius: tp === 'DJ' ? 7 : 5, color: '#111', weight: 2,
    fillColor: tp === 'DJ' ? '#ffffff' : '#ef4444', fillOpacity: 1}).bindTooltip(`${tp === 'DJ' ? 'Disjuntor' : 'Religador'} ${n}`)));
  if (modo === 'dep') {
    d.facas.forEach(([n, la, lo, tr]) => camada.addLayer(L.circleMarker([la, lo], {radius: 4, color: '#111', weight: 1.5, fillColor: '#fb923c', fillOpacity: 1})
      .bindTooltip(`Faca ${n} · abre ${tr}`)));
    r.ancoras.forEach(a => camada.addLayer(L.circleMarker([a.lat, a.lon], {radius: a.tipo === 'sede' ? 8 : 6, color: a.usada ? '#e879f9' : '#9aa4ab',
      weight: 3, fill: false, dashArray: a.usada ? null : '3 3'})
      .bindTooltip(`${a.tipo === 'sede' ? 'Entrada da sede' : 'Divisa'} ${r.municipios[a.mun] || a.mun}${a.tipo === 'sede' ? ' (' + a.det + ')' : ' · ' + km(a.det) + ' km depois'}` +
        `${a.corte_t3 ? ' · atrás do ' + a.corte_t3 : ''}${a.usada ? '' : ' · descartada'}`)));
  }
  document.getElementById('res').innerHTML = `<table><tr><th>km</th><th>antes</th><th>depois</th></tr>` +
    ['T1', 'T2', 'T3'].map(c => `<tr><td>${c}</td><td>${km(r.antes[c])}</td><td>${km(r.depois[c])}</td></tr>`).join('') +
    `<tr><td>trechos</td><td>${r.trechos_antes}</td><td>${r.trechos_depois}</td></tr></table>` +
    `<p class="mut">${r.se_nome || ''} · município do DJ: ${r.municipios[r.mun_dj] || r.mun_dj} · facas que abriram T3: ${r.facas.abre_T3 || 0}</p>`;
  document.getElementById('leg').innerHTML = modo === 'dep'
    ? `<div><i style="background:#3b82f6"></i>T1 intermunicipal</div><div><i style="background:linear-gradient(90deg,#22c55e,#86efac,#14b8a6)"></i>T2-x (um tom por trecho)</div>` +
      `<div><i style="background:#facc15;height:2px"></i>T3 (como antes)</div><div><i style="background:#fb923c"></i>T3 novo (faca de derivação)</div>` +
      `<div><i style="border:2px solid #e879f9;height:8px;width:8px;border-radius:50%;background:none"></i>âncora usada (sede/divisa) · tracejada = descartada</div>`
    : `<div><i style="background:#3b82f6"></i>T1 (DJ até o fim do tronco)</div><div><i style="background:linear-gradient(90deg,#22c55e,#86efac)"></i>T2 ramal de religador</div><div><i style="background:#facc15;height:2px"></i>T3</div>`;
  document.getElementById('ancs').innerHTML = modo === 'dep' ? (r.ancoras.length ? '<p class="mut" style="margin:8px 0 2px">Âncoras do T1</p>' +
    r.ancoras.map(a => `<div class="anc">${a.usada ? '●' : '○'} ${a.tipo} ${r.municipios[a.mun] || a.mun} · km ${km(a.km_ate)}${a.corte_t3 ? ' · atrás do ' + a.corte_t3 : ''}</div>`).join('')
    : '<p class="mut">Sem âncora: alimentador dentro de um município (sem T1).</p>') : '';
}
function abre(a, enquadra) {
  atual = a; sel.value = a; desenha();
  if (enquadra) { const b = L.latLngBounds([]); C[a].novo.forEach(t => t[3].forEach(l => l.forEach(p => b.extend(p)))); if (b.isValid()) map.fitBounds(b, {paddingTopLeft: [innerWidth > 800 ? 390 : 20, 20], paddingBottomRight: [20, 20]}); }
  history.replaceState(null, '', '#' + a + (modo === 'ant' ? ',antes' : ''));
}
sel.onchange = () => abre(sel.value, true);
document.getElementById('bt-dep').onclick = () => { modo = 'dep'; document.getElementById('bt-dep').setAttribute('aria-pressed', 'true'); document.getElementById('bt-ant').setAttribute('aria-pressed', 'false'); abre(atual, false); };
document.getElementById('bt-ant').onclick = () => { modo = 'ant'; document.getElementById('bt-ant').setAttribute('aria-pressed', 'true'); document.getElementById('bt-dep').setAttribute('aria-pressed', 'false'); abre(atual, false); };
document.getElementById('ck-t3').onchange = desenha;
document.getElementById('ck-rot').onchange = desenha;
const h = location.hash.slice(1).split(',');
if (h[1] === 'antes') { modo = 'ant'; document.getElementById('bt-ant').setAttribute('aria-pressed', 'true'); document.getElementById('bt-dep').setAttribute('aria-pressed', 'false'); }
abre(C[h[0]] ? h[0] : ALS[0], !(h[2] && h[3] && h[4]));
if (h[2] && h[3] && h[4]) map.setView([+h[2], +h[3]], +h[4]);
window.__pronto = true;
</script></body></html>"""


def main():
    with open(os.path.join(LEAF, 'leaflet.js'), encoding='utf-8') as f:
        ljs = f.read()
    with open(os.path.join(LEAF, 'leaflet.css'), encoding='utf-8') as f:
        lcss = f.read()
    with open(os.path.join(AQUI, 'conferencia_dados.js'), encoding='utf-8') as f:
        dados = f.read().replace('</', '<\\/')
    html = HTML.replace('%%LEAFLET_CSS%%', lcss).replace('%%LEAFLET_JS%%', ljs.replace('</script', '<\\/script')).replace('%%DADOS%%', dados)
    with open(os.path.join(AQUI, 'mapa_conferencia.html'), 'w', encoding='utf-8') as f:
        f.write(html)
    print('mapa_conferencia.html: %.1f MB' % (len(html.encode('utf-8')) / 1e6))


if __name__ == '__main__':
    main()
