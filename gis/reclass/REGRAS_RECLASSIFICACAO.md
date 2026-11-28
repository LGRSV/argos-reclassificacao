# Reclassificação ARGOS de trechos (T1, T2, T3)

Regras para reclassificar a rede de média tensão (MT) da base GIS em três classes de trecho, do jeito que o usuário pediu:

> "Trechos intermunicipais são **T1**; trechos que são a **primeira ramificação** seriam o **T2**; e o trecho que seria a
> **segunda ramificação** do T1 seria o **T3**, considerando chave, trip e essas coisas. Garanta que as OS de manutenção,
> limpeza etc. se encontrem na classificação ARGOS depois, não na classificação anterior."

Este documento vem antes do código: `gera_reclass.py` segue estas regras ao pé da letra. Quando uma regra exige um valor
(uma distância, um mínimo de km), o valor padrão está aqui e no início do script (`PARAMETROS`). As escolhas que eu fiz sem
poder perguntar estão no fim, em **Dúvidas para o usuário**.

---

## 1. Fontes (só leitura)

| Dado | Arquivo / tabela | Campos usados |
|---|---|---|
| Vãos de MT | `rede_gsa_blocos.gpkg` · `vaos_mt` | `Id`, `Alimentador`, `Estado`, `TIPO_TRECHO` (classe anterior 1/2/3), `Uso` (Tronco/Ramal), `ID_OBJ_BLOCO`, `Name_Bloco`, `geom` (EPSG:31982), `compr_geom_m` |
| Jumpers de MT | `rede_gsa_blocos.gpkg` · `jumpers_mt` | `Alimentador`, `geom` (só para ligar pontas de vão no mesmo poste) |
| Chaves e religadores | `rede_gsa_eto.gpkg` · `equipamentos_isolacao` | `Id`, `Name`, `Style Subcode` (FU, CF, FR, RD, IS, CT), `Estado Normal` (Closed/Open), `Alimentador`, `ID_OBJ_BLOCO`, `geom` |
| Municípios | `rede_gsa_complementares.gpkg` · `municipios_gsa` | `Name`, `Código do IBGE`, `geom` |
| Núcleos urbanos | `rede_gsa_complementares.gpkg` · `urbano_rural` (`Tipo = 'Urbano'`) | `Name`, `geom` |
| Subestações | `rede_gsa_complementares.gpkg` · `subestacoes` | `Nome`, `geom` (EPSG:4674) — só para conferir a raiz |
| OS ligadas a ativos | `%LOCALAPPDATA%\ARGOS\indice_gis.sqlite` · `os` + `e` | `num`, `e` (ativo), `metodo` (id/coord/sem), `esquema`, `al`; do ativo: `cam`, `fid`, `lat`, `lon`, `al` |

O que a base mostra e sustenta as regras abaixo (conferido nos dados):

* As pontas dos vãos coincidem **exatamente** (0,00 m) com o ponto da chave: a rede é um grafo de verdade, não só desenho.
* `ID_OBJ_BLOCO` do vão é o `Id` do equipamento que alimenta aquele bloco (ex.: vãos logo abaixo da chave fusível `3100017037`
  têm `ID_OBJ_BLOCO = 17337150`, o Id dessa chave). O próprio equipamento guarda em `ID_OBJ_BLOCO` o bloco de cima. Ou seja: **o
  GIS já traz a árvore de proteção/manobra** — cada vez que o bloco muda entre um vão e o seguinte, existe um equipamento ali.
* Cada alimentador tem um equipamento de topo (chave faca 88… na saída da SE, `ID_OBJ_BLOCO` vazio): 268 dos 329 alimentadores
  têm exatamente um; os demais têm alguns topos extras (fusíveis soltos, dados a corrigir).
* O `TIPO_TRECHO` atual do GIS segue o equipamento do bloco (T1 ≈ blocos das chaves faca do tronco, T2 ≈ blocos de religador /
  faca 90, T3 ≈ blocos de fusível e trip saver): é uma classe **por proteção**, não por ramificação. Daí a reclassificação.
* `Alimentador` de equipamento com vírgula (ex.: `AL08097122, AL09097122`) é ponto de interligação entre alimentadores.

## 2. Definições operacionais

**Vão** — um registro de `vaos_mt` (poste a poste). É a menor unidade: cada vão recebe **uma e só uma** classe.

**Nó** — ponta de vão. Duas pontas são o mesmo nó quando caem a menos de 0,5 m (arredondamento em meio metro, como no
`gera_rede_gis.py`). Jumpers de MT do mesmo alimentador também ligam nós.

**Alimentador** — o conjunto dos vãos com o mesmo `Alimentador`. Cada alimentador é tratado separado; vãos de outro
alimentador nunca entram no grafo (assim uma interligação NA entre dois alimentadores nunca vira caminho).

**Raiz (saída da SE / disjuntor)** — a saída do alimentador na subestação:

1. **SE do alimentador**: os alimentadores com o mesmo sufixo de código (`AL01054060`, `AL02054060`, `LD01054060` → `054060`)
   saem da mesma SE; cada um vota com a SE que fica a até 500 m do seu equipamento de topo, e vale a mais votada.
2. **Equipamento de topo** (chave faca de saída, `ID_OBJ_BLOCO` vazio): com mais de um topo, vale o que fica **junto a uma SE**
   (a até 500 m; entre esses, o mais perto da SE do alimentador e, no empate, o que alimenta mais vãos). Só se nenhum topo
   estiver junto a uma SE vale o que alimenta mais vãos.
3. **Nó junto à SE**: se a rede do alimentador passa a até 200 m da SE dele e o topo escolhido está a mais de 500 m da SE (ou
   250 m mais longe do que esse nó), a raiz passa a ser esse nó: o "topo" é na verdade um seccionamento mais abaixo e a saída
   real é ali. (Primeira versão pegava sempre o topo com mais vãos e caía a 9,9 km da SE no `LD01054060`, a 2,3 km no
   `LD01059122`, a 1,1–1,6 km no `AL01005098`, `LD01107074` e `LD02107074` — o trecho que sai da SE virava T2/T3.)
4. Sem topo e sem nó junto à SE: o nó do alimentador mais perto de uma subestação (até 5 km).

A distância da raiz à SE entra no relatório (acima de 2 km fica marcado para conferir) e a métrica "vão a menos de 200 m de
uma SE e raiz a mais de 500 m" tem de dar 0.

**Árvore do alimentador** — caminhos mais curtos (em metros de rede) da raiz até cada nó, sem atravessar chave **NA**. Cada
vão da árvore tem um nó de cima (mais perto da raiz) e um de baixo.

**Chave NA** — equipamento com `Estado Normal = Open` ou `,NA` no `Style Subcode`. No nó de uma chave NA os vãos de blocos
diferentes ficam separados (o nó é partido por bloco). É o que impede um anel de manobra de virar caminho normal.

**Derivação (junção)** — nó com mais de um vão saindo para baixo.

**Linha** — caminho contínuo que segue, a cada derivação, a **continuação principal** (regra 4.4). Toda derivação que não é a
continuação começa uma linha nova, um nível abaixo.

**Ramificação** — linha que nasce numa derivação de outra linha. Primeira ramificação = nasce no T1; segunda ramificação =
nasce numa primeira ramificação.

**Município do vão** — município (`municipios_gsa`) que contém o meio do vão (malha de 100 m; perto da divisa o erro máximo é
de um vão curto).

**Núcleo urbano** — polígono `Tipo = 'Urbano'` de `urbano_rural` (143 polígonos: sedes municipais). Cada núcleo pertence ao
município que contém o seu centro.

**Trecho intermunicipal** — vão que está no caminho da raiz até um **destino em outro município** (regra 4.1).

**Trecho (saída)** — o grupo de vãos que o ARGOS mostra e onde as OS são contadas: no T1, cada linha do T1; no T2, cada linha
de primeira ramificação; no T3, tudo o que pendura de uma linha de T2 (a segunda ramificação inteira, com as ramificações dela).

## 3. Papel dos equipamentos

| Código (início do `Name`) | `Style Subcode` | O que é | Papel na classificação |
|---|---|---|---|
| 88, 90, 80, 86, 82 | CF | Chave faca (seccionamento) | Não cria nível e **não** marca ramal (peso 0): é seccionamento do tronco. Se NA, corta o grafo. |
| 03, 31, 02, 68, PR, ET, SS | FU | Chave fusível | **Marca início de ramal** (peso 2). |
| 33, 03, 31 | FR | Chave fusível religadora | **Marca início de ramal** (peso 2). |
| 40, 41, 44 | RD | Trip saver (religador monofásico de ramal) | **Marca início de ramal** (peso 2) — o "trip" do pedido. |
| 79 | RD | Religador de linha (trifásico) | Proteção de tronco: **não** marca ramal (peso 0) e não corta a zona de proteção. Numa derivação, decide o tamanho. |
| 42, 52 | IS | Interruptora sob carga | Seccionamento (peso 0). |
| — | CT | Chave tripolar | Seccionamento (peso 0). |

"Marcar início de ramal" quer dizer: numa derivação entre lados **de porte parecido** (regra 4.4), o que começa com fusível /
trip saver (no próprio nó ou até 3 vãos / 300 m abaixo, antes da próxima derivação) é o ramal; o que segue sem equipamento é a
continuação. Quando um lado é muito maior que o outro, o porte decide, com ou sem fusível (um fusível religadora com 780 km
abaixo, logo na saída, é proteção do tronco, não um ramal). Equipamento **em série** numa linha (sem derivação) **não** muda o
nível: um fusível no meio de um ramal continua no mesmo ramal. Jumpers e emendas não são equipamento nem lado próprio: o
porte e o equipamento de um lado que começa por jumper são os da rede que vem depois dele.

## 4. Regras

### 4.1 T1 — intermunicipal

1. Para cada outro município `M` (diferente do município da raiz) por onde o alimentador passa, procura um **destino**:
   * se o alimentador tem pelo menos **0,3 km** de rede dentro de um núcleo urbano de `M`: o destino é o primeiro vão (mais perto
     da raiz pela rede) dentro desse núcleo — a entrada da cidade;
   * senão, se o alimentador tem pelo menos **5 km** de rede em `M` (atendimento rural relevante): o destino é a entrada em `M`
     — o vão de `M` mais perto da raiz entre os que levam a maior parte da rede do alimentador em `M`;
   * senão `M` não gera T1 (só um pedaço de linha que encosta na divisa).
2. **T1 = todos os vãos nos caminhos raiz → destino.** Os caminhos se juntam numa árvore (o T1 do alimentador).
3. O T1 passa por dentro da cidade de origem quando o caminho passa por ela, e atravessa uma cidade do meio quando a linha
   segue para outro município depois dela. Dentro da cidade de destino a rede já não é intermunicipal: vira T2/T3.

### 4.2 T2 — primeira ramificação

* Toda derivação do T1 que não é T1 começa uma **linha T2**. A linha segue pela continuação principal (4.4) até o fim.
* Alimentador **sem T1** (todo num município só, ou só encostando em outro): a saída da SE faz o papel do T1 — o barramento da
  subestação é o ponto do sistema intermunicipal — e cada linha que sai da raiz é T2. Assim o tronco de um alimentador urbano é
  T2 e as derivações dele são T3.

### 4.3 T3 — segunda ramificação

* Toda derivação de uma linha T2 que não é a continuação começa um **trecho T3**, e tudo o que está abaixo dele é T3 (terceira,
  quarta ramificação… ficam em T3; o nível exato vai em `nivel` no `trechos_reclass.json`).

### 4.4 Continuação principal numa derivação (vale para T2 e para dividir o T1 em linhas)

Entre os vãos que saem de um nó para baixo, a continuação é, nesta ordem:

1. **porte**: o lado que leva **3 vezes ou mais** o km de rede abaixo de cada um dos outros (`RAZAO_PORTE = 3`) é a
   continuação, **tenha ou não fusível**. O tronco de um alimentador nunca perde para um toco. (A versão anterior olhava o
   equipamento antes do porte e o tronco perdia para tocos de poucos metros — às vezes um jumper: no `LD03010021` o lado da
   fusível religadora com 781 km abaixo perdeu para um jumper com 1,9 km e 99,5% do alimentador virou T3; no `LD03010004` um
   T3 de 1.063 km nascia num T2 de poucos km; o `AL01018071` ficava 99,4% T3.)
2. entre os lados de porte parecido (cada um com mais de 1/3 do maior), o que **não** começa com equipamento marcador de ramal
   (fusível, fusível religadora, trip saver — peso 2); seccionamento (faca, interruptora, tripolar), religador de linha (79) e
   nenhum equipamento pesam 0 — fica o de menor peso. (Faca e religador contando como ramal jogavam troncos para T3: 180 km
   atrás de uma faca 90 no `LD01010153`, 62 km atrás de um religador no `AL02054060`);
3. empate: o que leva **mais km na mesma zona de proteção** (km abaixo sem atravessar outro fusível / fusível religadora /
   trip saver);
4. empate: o que leva mais km de rede abaixo (total);
5. empate: o de `Uso = Tronco` no GIS; depois o de menor `Id`.

### 4.6 Derivação curta não abre trecho

Uma derivação só abre uma linha nova (T2 a partir do T1, T3 a partir do T2, ou um nível a mais dentro do T3) quando tem
**porte ou equipamento**:

* derivação **sem nenhum equipamento** com menos de **0,5 km** de rede abaixo (`KM_DERIV_MIN`) — tipicamente um ou dois vãos até
  um transformador — fica **na linha de cima**, com a classe e o trecho dela;
* derivação **com** chave / fusível / trip saver, mas com menos de **0,1 km** abaixo (`KM_RAMAL_EQ_MIN`) — o fusível do próprio
  transformador logo na derivação — também fica na linha de cima;
* na saída da SE vale o mesmo: o toco curto que sai da raiz fica na linha principal que sai dela.

Sem isso o T2 e o T3 viravam dezenas de milhares de trechos de um vão (versão anterior: 20.002 T2 com mediana de 0,05 km,
10.072 de um vão só), e a lista de trechos e as OS por trecho perdiam sentido.

### 4.5 Ordem de prioridade

Um vão nunca tem duas classes. Se um vão está num caminho de T1, ele é T1 (mesmo que um equipamento de ramal esteja nele).
Fora do T1, a linha decide. Isso evita o erro antigo de **a mesma linha desenhada duas vezes** (faixa × manutenção, T1 × T2):
cada vão sai uma vez só, em uma camada só.

## 5. Casos de borda

| Caso | Regra |
|---|---|
| Alimentador todo dentro de um município | Sem T1; tronco = T2, derivações = T3 (4.2). Aparece no relatório como "sem T1 (municipal)". |
| Alimentador que só encosta em outro município | Menos de 5 km e sem cidade em `M`: não gera T1. |
| Anel dentro do alimentador (malha fechada) | A árvore usa o caminho mais curto; o vão que fecha o anel recebe a classe da ponta **menos** importante e vai para o trecho dela (`anel = 1`). |
| Chave NA dentro do alimentador | O nó é partido por bloco: não se passa por ela. |
| Interligação entre alimentadores | Cada alimentador é um grafo separado; o equipamento de interligação (Alimentador com vírgula) nunca liga os dois. |
| Pedaço de rede sem ligação (ilha) | Tenta emendar no nó mais perto da parte ligada até 25 m (falha de desenho). Se ainda ficar solto: a ilha vira uma árvore própria a partir do nó mais perto da raiz e herda o nível do vão ligado mais próximo; sem nada a menos de 2 km, fica com a classe anterior do GIS e `sem_topologia = 1`. |
| Alimentador sem raiz achada | Raiz = nó mais perto de uma subestação. Sem subestação a menos de 5 km: classe anterior do GIS, marcado. |
| Equipamento de topo longe da SE | Raiz no nó do alimentador junto à SE (até 200 m), regra da seção 2. |
| Alimentador que passa perto de outra SE | A SE do alimentador é a dos irmãos (mesmo sufixo do código): a outra SE não vira raiz. |
| Vão com `Estado = Removed` ou sem alimentador | Fora. |
| Vão com classe anterior vazia | Entra normalmente (a classe nova não depende da anterior). |

## 6. Algoritmo passo a passo

1. Lê os vãos de MT (uma passada no GPKG), os jumpers, as chaves, os municípios e os núcleos urbanos.
2. Rasteriza municípios e núcleos urbanos numa malha de 100 m (UTM 22S).
3. Para cada alimentador:
   1. monta o grafo (nós a 0,5 m; jumpers; nós de chave NA partidos por bloco);
   2. acha a raiz (SE do alimentador pelos irmãos; topo junto à SE; senão nó junto à SE; senão subestação mais perto — seção 2);
   3. Dijkstra a partir da raiz → árvore (pai de cada nó, vão de entrada, distância pela rede);
   4. emenda ilhas (≤ 25 m) e repete;
   5. calcula, de baixo para cima, os km abaixo de cada vão, os km por município e por núcleo urbano;
   6. acha os destinos (4.1) e marca o T1 subindo de cada destino até a raiz;
   7. percorre de cima para baixo: no T1 cada derivação fora do T1 abre uma linha T2; em cada linha T2 a continuação segue a 4.4 e
      as outras derivações abrem trechos T3, menos as derivações curtas (4.6), que ficam na linha de cima;
   8. trata os vãos de anel e as ilhas (5);
   9. monta os trechos (id `ALIMENTADOR.T2.7`), com km, municípios, equipamento de início (nome e tipo, ou "derivação sem
      equipamento"), trecho pai e nível.
4. Grava `estado_reclass.txt`, `trechos_reclass.json`, `reclass.sqlite` (vão → classe/trecho).
5. Liga as OS (seção 7) e grava `os_reclass.sqlite` / `os_reclass.json`.
6. Gera o relatório de comparação e os dados do mapa de teste.

## 7. Como cada OS vai para o trecho novo

A OS **não** usa a classe que veio com ela nem o `TIPO_TRECHO` do GIS: ela vai para o vão e o vão dá a classe nova.

1. **OS → ativo**: tabela `os` do índice (gerada por `gera_os_gis.py`): pelo ID de instalação (`metodo = id`) ou, sem ele, pelo
   ativo mais provável perto da coordenada da OS (`metodo = coord`). OS `sem` ativo ficam sem trecho (contadas à parte).
2. **Ativo → vão**:
   * **chave / religador / trip saver** (`cam = is`): o primeiro vão do bloco que o equipamento alimenta (o vão logo abaixo dele).
     Manutenção no fusível de um ramal conta no ramal. Chave NA ou sem bloco abaixo: vão mais perto.
   * **qualquer outro ativo** (poste, transformador, para-raios, regulador, banco…): o vão mais perto do ponto do ativo, do
     **mesmo alimentador** quando houver um até 200 m; senão o vão mais perto de qualquer alimentador até 200 m. No empate
     (poste de derivação, distância igual), vale a classe mais importante — o poste da derivação é do tronco.
   * subestação, ou nada a menos de 200 m: sem trecho (`motivo` gravado).
3. **Vão → trecho e classe novos** (seção 4). A classe anterior (o `TIPO_TRECHO` daquele mesmo vão) fica gravada ao lado só para
   comparar.
4. **Grupo da OS** pelo esquema (`DESCESQUEMA`), testado nesta ordem:
   1. subestação / linha de AT (SE, S/E, LDAT, AT, disjuntor, banco de baterias, painel, casa de comando, ar-condicionado,
      óleo, SCADA, repetidora, relé…) → `outros` — não é trecho de MT (tira da limpeza "DMSL - INSP PREV. LIMPEZA EM PAINEL",
      "DMSL - LIMPEZA CASA COMANDO - SE", "PREV - LIMPEZA E CONSERVAÇÃO");
   2. manutenção conforme inspeção ("MP - MANUT. CONFORME INSPEÇÃO - LM", "MC - MANUT.CONFORME INSPEÇÃO - LM") → `manutencao`;
   3. `inspecao`: INSP…, "INSP PREV." (ex.: "DMSL - INSP PREV. C-2 RELIGADOR 13,8/34,5KV"), INSPEÇÃO, TERMOGRAFIA, VISUAL,
      PATRULHA, FISCALIZAÇÃO;
   4. `limpeza`: PODA, LIMPEZA DE FAIXA, FAIXA, ROÇADA, VEGETAÇÃO, ÁRVORE, ACEIRAMENTO — inclui os esquemas da faixa do site
      (`gis/gera_faixa_gis.py`: "MC - LIMPEZA DE FAIXA RD" e "… LD");
   5. `outros`: medidor, comercial, apoio a construção, manobra, comissionamento, instalação, atividades gerais;
   6. `manutencao`: MC, MP, PREV, PRED, DMSL, MANUTENÇÃO, CORRETIVA, SUBSTITUIÇÃO… (o resto de rede).
5. **Alimentador diferente** (`al_diferente` em `os_reclass`): o vão a que a OS foi ligada pode ser de outro alimentador que o
   campo da OS — o cadastro do ativo no índice às vezes está desatualizado e o vão que está em cima dele (0 m) é mesmo de outro
   alimentador. A ligação segue o vão (é onde a rede está hoje), e a flag diz: `0` = mesmo alimentador da OS (ou OS sem
   alimentador); `1` = alimentador do ativo, mas a OS traz outro; `2` = nem o da OS nem o do ativo. Nas listas da versão a OS
   aparece no alimentador do vão; a tela pode avisar ou filtrar pela flag. (Na versão anterior eram ~57 mil OS, 10,8%.)

## 8. Saídas (pasta `gis/reclass/`)

| Arquivo | Conteúdo |
|---|---|
| `estado_reclass.txt` | Formato do `site/dados/vizinhos/estado.txt` com uma 4ª coluna: `código<TAB>T1<TAB>T2<TAB>T3`; polilinhas do Google em 1e-4 grau, a diferença acumulando pelo arquivo inteiro **na ordem de leitura** (T1, T2, T3 de cada linha). Para um leitor que só lê T1 e T2 há `estado_reclass_t12.txt` (3 colunas, idêntico ao formato atual). |
| `trechos_reclass.json` | Por alimentador: raiz, municípios, km por classe e a lista de trechos (`id`, `classe`, `nivel`, `km`, `municipios`, `inicio` = equipamento de início, `pai`, `ponto` lat/lon do início, `vaos`). |
| `reclass.sqlite` | Tabela `vao` (Id do vão → alimentador, classe nova, classe anterior, trecho, km, município, flags) e `trecho`. |
| `os_reclass.sqlite` | Tabela `os` (OS → ativo → vão → trecho, classe nova, classe anterior, grupo, distância, motivo, `al_ativo`, `al_diferente`). |
| `os_reclass.json` | Resumo por alimentador × classe × grupo e a ligação OS → `[num, índice do trecho, classe, al_diferente]`. |
| `RELATORIO_RECLASSIFICACAO.md/.html` | Comparação com o `TIPO_TRECHO` do GIS, amostras e validação. |
| `mapa_teste.html` | Mapa autônomo (Leaflet de `site/assets/leaflet`) com as amostras para conferir na tela. |

## 9. Métricas de validação

* **Cobertura**: 100% dos vãos com classe; soma dos km por classe = km total de MT; nenhum vão em duas classes
  (contagem de Ids repetidos = 0).
* **Topologia**: % de km ligado à raiz pela rede; % emendado (≤ 25 m); % em ilha; nº de vãos de anel; alimentadores com raiz a
  mais de 2 km de uma subestação; alimentadores com vão a menos de 200 m de uma SE e raiz a mais de 500 m (tem de ser 0).
* **Forma** (o tronco não pode virar T3): nº e km de trechos T3 de 10 km ou mais com mais de 10 vezes o km do T2 de onde
  nascem (tem de ser ~0); fração T1+T2 por alimentador; alimentadores de 20 km ou mais com T1+T2 abaixo de 5%; alimentadores
  municipais de 20 km ou mais com T2 abaixo de 10%.
* **Coerência**: T1 sempre ligado à raiz (todo vão T1 tem o vão de cima T1 ou é o primeiro); todo trecho T2 começa num nó de
  T1 (ou na raiz); todo trecho T3 começa num nó de T2; alimentador com 2+ municípios relevantes tem T1.
* **Comparação com o GIS**: matriz km (classe anterior × classe nova), km por classe, alimentadores com maior diferença.
* **OS**: % ligada a trecho; distribuição por classe nova × anterior e por grupo; distância do ativo ao vão (mediana, p95).
* **Visual**: mapa de teste com ≥ 10 alimentadores (um intermunicipal longo, um urbano) — T1/T2/T3 com cores distintas,
  equipamentos de início e OS.

## 10. Dúvidas para o usuário (decisões tomadas por padrão)

1. **Alimentador num município só** — o tronco ficou **T2** (não é intermunicipal) e as derivações T3. Se preferir que o tronco
   principal desses alimentadores seja T1, é um parâmetro (`TRONCO_LOCAL_T1 = True`).
2. **Até onde vai o T1 na cidade de destino** — parei na **entrada do núcleo urbano**. Alternativa: seguir até o centro da
   cidade ou até o fim da linha principal.
3. **Distritos e povoados do mesmo município** — não geram T1 (não são intermunicipais). Uma linha longa da sede até um
   distrito do mesmo município fica T2.
4. **Município só "encostado"** — gera T1 só com 0,3 km dentro da cidade dele ou 5 km de rede rural nele.
5. **Terceira ramificação em diante** — fica T3 (com `nivel` 4, 5… gravado para quem quiser separar).
6. **Religador (79) numa derivação do T2** — não conta como início de ramal (é proteção de tronco); decide o tamanho da zona.
   Fusível, fusível religadora e trip saver contam. Primeira versão contava o religador e jogava 62 km de tronco do
   AL02054060 para T3.
7. **Derivação curta** — padrão agora: derivação sem equipamento com menos de 0,5 km, ou com equipamento e menos de 0,1 km
   (fusível do trafo), fica na linha de cima (4.6). Alternativas: `--param KM_DERIV_MIN=0 --param KM_RAMAL_EQ_MIN=0` (toda
   derivação é ramificação, como na primeira versão) ou valores maiores (só ramais relevantes viram trecho).
8. **OS de BT / iluminação / ponto de entrega** — vão para o vão de MT mais perto (até 200 m). Alternativa: deixá-las fora.
9. **Poste de derivação** — a OS vai para a classe mais importante (o tronco), não para o ramal que sai dele.
10. **Porte na derivação** — o lado com 3 vezes ou mais o km do outro é a continuação, com ou sem fusível (`RAZAO_PORTE=3`).
    Num alimentador rural muito ramificado, a linha principal (T2) pode ser pequena em proporção ao T3 que pendura dela.
11. **Raiz** — saída na SE dos alimentadores irmãos; topo a mais de 500 m da SE com rede passando a até 200 m dela → raiz
    no nó junto à SE (seção 2).
