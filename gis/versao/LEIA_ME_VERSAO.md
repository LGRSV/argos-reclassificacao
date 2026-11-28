# Versão ARGOS — como montar e abrir

A **versão ARGOS** é uma cópia inteira do ARGOS com três diferenças:

1. no alto das páginas aparece **ARGOS · VERSÃO · MANUTENÇÃO** (e "ARGOS VERSÃO" no título das abas);
2. roda em outra porta (**8766**), então abre numa aba separada e não mistura nada com o ARGOS principal (8765);
3. usa a **reclassificação de trechos ARGOS** (`gis\reclass_v2`): T1 = intermunicipal; T2 = ramal (T2-A, T2-B… pelas
   proteções); T3 = depois de chave fusível ou faca. As OS de manutenção, limpeza de faixa, inspeção e executadas passam a
   cair nos trechos **novos**.

O ARGOS principal não é alterado: o montador só lê a pasta de origem e grava na pasta de destino.

## Rodar

Na pasta do ARGOS (a que tem `site\` e `servidor.py`):

```
py -3 -X utf8 gis\versao\monta_versao.py
```

- **Origem** (padrão): o ARGOS onde o montador está (`...\ARGOS`).
- **Destino** (padrão): a pasta irmã `ARGOS-VERSAO` (com o ARGOS em `Jarvis\ARGOS`, a versão vai para `Jarvis\ARGOS-VERSAO`).
- Outro destino ou outra reclassificação:
  `py -3 -X utf8 gis\versao\monta_versao.py --destino "D:\pasta\ARGOS-VERSAO" --reclass "D:\outra\reclass_v2"`
- Opções: `--porta 8766` · `--sem-reclass` (só cópia, nome e porta) · `--sem-fallback-geometria` · `--sem-t3` ·
  `--forcar` (aplica mesmo com o `estado_reclass.txt` reprovado na validação) · `--excluir CAMINHO` (não copia; ex.:
  `--excluir site/dados/tiles` para um teste rápido sem os ~200 mil PNG do raster; repetível).

Leva alguns minutos (a cópia tem ~550 MB e são 322 alimentadores). **Pode rodar de novo quantas vezes quiser**: a cópia é
incremental e os arquivos que o montador muda voltam ao original da origem antes de serem refeitos (idempotente). Arquivos
que sumiram da origem são apagados do destino.

## Abrir

No destino, dois cliques em **`Abrir ARGOS VERSAO.bat`**: liga o servidor da cópia na porta 8766 (se estiver ocupada, tenta
8790–8809, longe das portas do principal) e abre `http://localhost:8766/central/` numa aba nova. Deixe a janela preta aberta.
O ARGOS principal pode ficar aberto ao mesmo tempo.

As preferências do navegador (localStorage: faixas salvas, tema, camadas…) ficam separadas sozinhas: cada porta é outra
"origem" para o navegador. O site não usa service worker nem cache próprio, então não precisou de prefixo.

## O que é copiado

Tudo, menos: pastas `_backup_*`, arquivos `*.antes_gis*`, `gis\reclass\` (tentativa antiga), `gis\versao\` (este
montador), `__pycache__` e, de `gis\reclass_v2\`, o `os_reclass.sqlite` (~240 MB), os prints e o `mapa_conferencia.html`
(as regras e os relatórios vão junto). Tempo medido no teste: ~25 min (cópia ~3 min, 322 alimentadores ~16 min, camadas
globais ~5 min); o antivírus pesa bastante na cópia e na escrita dos ~1.100 arquivos refeitos.

## O que o montador troca

| O quê | Onde | Como |
|---|---|---|
| Nome | `site\index.html` e páginas com `<header class="cab"><b>ARGOS</b> <span>…` | entra `<span class="versao-tag">VERSÃO</span>` entre ARGOS e MANUTENÇÃO |
| Logo da central | `site\central\index.html` (`.logo`) | idem; `<title>`, `apple-mobile-web-app-title`, `document.title` → "ARGOS VERSÃO" |
| Manifesto | `site\argos.webmanifest` | name/short_name "ARGOS VERSÃO", `id` próprio |
| Títulos das abas | páginas de alimentador e município | " · ARGOS VERSÃO" no fim |
| Porta | `servidor.py`, `servidor.ps1`, `LEIA-ME.txt`, novo `Abrir ARGOS VERSAO.bat` | 8765 → 8766 |
| Satélite T1/T2 | `site\dados\vizinhos\estado.txt` + `indice.json` (`estado` = [hash, tamanho]) | do `estado_reclass.txt` (o T3 da 4ª coluna só fica se o JS do satélite ler 4 colunas) |
| Satélite T3 | `site\dados\t3\` (lido pelo `assets\rede-t3.js`) | refeito com o T3 **novo**, na geometria da rede do site (o `gera_t3.py` usa a classe antiga do GIS) |
| Raster da rede | `site\dados\tiles\indice.json` (lido pelo `assets\rede-raster.js`) | camadas `t1`, `t2`, `t3` tiradas do índice (PNG da TIPO_TRECHO do GIS = classe anterior); `bt` e `ativos` ficam |
| Trechos do alimentador | `site\alimentadores\<AL>\dados.js` (`D.trechos` e o trecho de cada vão `D.vaos[i][4]`) | vão a vão pela tabela `vao` do `os_reclass.sqlite` |
| OS e ativos | `executadas.js`, `ativos.js`, `ocorrencias.js`, `limpeza.js` / `manutencao.js` / `inspecao.js` (campo `tr_argos`) | trecho novo; o trecho do ativo das executadas segue as OS dele no `os_reclass.sqlite` |
| Camadas do satélite | `site\dados\redes\faixa.txt`, `nae.txt`, `redes\sel\*.faixa.txt` (+ `data-faixa` do `index.html`, `sel\indice.json`) | trechos e pedaços reagrupados nos trechos novos; NAE recontada por trecho novo |
| Vizinhos | `site\dados\vizinhos\<AL>.1/.2/.3.txt` + `indice.json` | redesenhados com as classes novas |
| Índices | `dados\ativos\*.json`, `dados\uc\*.json`, `dados\focos\agora.json` e `focos\al\*`, `dados\podas.js`, `reguladores.json` | nome do trecho pela posição do ativo na rede nova |
| Contagens por trecho | `ucs\<AL>.json`, `ucs-trechos.js`, `urbano-trechos.js`, `decfec-trechos.js`, `solicitacoes-trechos.js`, `dados\alimentadores\<AL>.json`, `manifesto.json`, `escopo-gerado.js` | refeitas/repartidas pelos metros de cada trecho antigo em cada trecho novo |
| KMZ | `alimentadores\<AL>\<AL>-trechos.kmz` | refeito com os trechos novos |

## O que precisa da reclassificação (`gis\reclass_v2`)

| Arquivo | Para quê | Sem ele |
|---|---|---|
| `os_reclass.sqlite`, tabela `vao` (al, vao, de, para, classe, trecho) | trecho novo de cada vão (casado pelos postes das pontas; a ordem `vao` = TR-xxx como reserva) | usa os inícios do `trechos_reclass.json`/tabela `trecho`; senão a geometria do `estado_reclass.txt` |
| `os_reclass.sqlite`, tabelas `trecho`, `os`, `os_trecho` | equipamento de início dos trechos; conferência OS a OS | sem a conferência (o relatório avisa) |
| `estado_reclass.txt` | desenho T1/T2 do satélite | o desenho fica o anterior (avisado) |
| `trechos_reclass.json` | km e inícios (validação; modo "inícios") | — |
| `REGRAS_RECLASSIFICACAO_ARGOS.md` | referência | — |

Validações (no log e no relatório): pontos do `estado_reclass.txt` dentro do Tocantins, códigos de alimentador, vãos casados
(≥ 90% por alimentador, senão cai para o modo seguinte), km por trecho contra o `trechos_reclass.json`, inícios achados,
OS do site × OS do sqlite (mesmo trecho / mesma classe / diferente).

## Saídas no destino

- `_versao\montagem.log` — o passo a passo.
- `_versao\relatorio_versao.md` (e `.json`) — o que trocou, quantos trechos/OS foram remapeados e **o que não deu**.
- `site\versao.json` — marca da versão (data, porta, hash do estado_reclass).
