# Reclassificação ARGOS dos trechos de média tensão — versão 2 (intermunicipal)

> Documento de regras escrito **antes** do código (`gera_reclass_v2.py`), como pedido: "desenvolva um documento antes e siga as regras".
> Vale para uma **versão separada** do ARGOS. Nada em `site\` é alterado; tudo o que este trabalho grava fica em `gis\reclass_v2\`.
> Data: 27/11/2026. Base: ARGOS 2.0 (site local, 322 alimentadores com página) + base GIS (GeoPackage de 05/08/2026, só leitura) + índice de OS (`%LOCALAPPDATA%\ARGOS\indice_gis.sqlite`, só leitura).

---

## 1. Regras pedidas pelo usuário (versão final)

1. **T1** = trechos **intermunicipais** (a rede que liga municípios).
2. **T2** = **ramal**, igual ao do ARGOS 2.0 (a classificação atual do site), **com a subdivisão T2-A, T2-B, …** pela mesma lógica anterior das proteções.
3. **T3** = continua sendo o que fica **depois da chave fusível ou da chave faca**.
4. As OS de manutenção, limpeza de faixa e inspeção passam a apontar para a classificação **nova**.

---

## 2. Como era a lógica anterior (com evidência do código)

### 2.1 ARGOS 1 — gerador por proteções (`alimentador/regras.py` e `alimentador/trechos.py`, dentro de `site\assets\scripts\trechos-kml.zip`)

Trechos do cabeçalho de `regras.py` (lidos do zip, sem extrair para o site):

| Regra | Texto no código |
|---|---|
| Zona | "T1 do DJ ao 1º religador (79). Depois de qualquer 79 é T2 … religador nunca cria T3. Depois de uma chave fusível (03/33/02) ou trip saver (40/41) é T3; fusível depois de fusível continua T3 (não existe T4)." |
| Fusíveis | `FUSIVEIS = ('03', '33', '02', '40', '41')   # 40/41 = trip saver (dispositivo de proteção), abre T3` |
| Seccionamento (SEC) | "Chave 03/33/02 com religador depois é seccionamento, não fusível: não muda a zona e só é listada." |
| Fusível no tronco (FTR) | "só a 1ª chave fusível depois do religador, se estiver a menos de FTR_MAX_M (300 m, pela rede) dele, não abre T3 nem muda a zona" (`FTR_MAX_M = 300`) |
| Chave faca / 88 | "Chaves 88 (e outras que não são DJ/79/fusível) não dividem bloco; são só listadas." |
| Ativo de referência | "o último DJ/79/03 antes dele, vindo do DJ. Ele engloba o vão e tudo depois." |

E de `trechos.py` (nomes):

- "T1: do DJ até o 1º religador. Derivação em poste sem ativo continua no T1."
- "T2-A, T2-B…: cada religador seguinte abre um novo T2 (de religador até religador), no tronco ou fora dele, em ordem de distância a partir do DJ. **A letra só nasce em ativo.**"
- "T3-A, T3-B…: cada fusível (03/33/02), inclusive fusível dentro de fusível (não existe T4), em ordem de distância a partir do DJ: A…Z, AA, AB…"
- "Chave de seccionamento (SEC), 88 e outras não criam trecho."
- `nomes_fixos`: "trecho que já existia (mesma chave de início) fica com o nome de antes; trecho novo recebe a próxima letra livre da sua classe (T2-…, T3-…), sem mudar o nome de nenhum outro".

No mapa do site, `site\assets\chaves.js` confirma: "Chaves que não dividem trecho (88, faca 80, de passagem…)" e o balão diz "chave 88 · não divide trecho".

### 2.2 ARGOS 2.0 — o T1 unificado (classificação atual do site)

`site\dados\escopo.js`, item de 24/11/2026: "Reclassificação dos trechos: o T1 e o T2 do tronco viram um T1 só (DJ até o fim do tronco); T2 passa a ser só ramal (sem "T2 ramal"); T3 igual. … 248 alimentadores com o T2 do tronco unido ao T1 … T1 3.896 → 7.170 km; T2 16.346 → 13.072 km." O de/para está em `site\dados\unifica_t1.json` (ex.: `"AL01020023": "T2-B"`, o T2 do tronco que entrou no T1).

Conferência feita agora nos 322 `site\dados\alimentadores\<COD>.json`:

| Classe ARGOS 2.0 | Trechos | Início (tipo do ativo) | km |
|---|---:|---|---:|
| T1 (`tipo: principal`) | 322 | DJ (um por alimentador; "passa" pelos religadores do tronco) | 7.123 |
| T2 (`tipo: ramal`) | 787 | religador 79 fora do tronco | 12.888 |
| T3 (`tipo: fusivel`) | 70.018 | 03 (61.197), 33 (5.228), 02 (2.140), 40 (1.398), 41 (55) | 74.144 |

Formato usado aqui: `vaos = [lon1, lat1, lon2, lat2, índice do trecho, metros, poste/nó de origem, poste/nó de destino, código IBGE do município]`, um vão por poste a poste, **orientado a partir do DJ** (cada nó tem no máximo um vão chegando; a raiz é o poste do DJ). Os postes são o `Id` da camada `postes` do GIS (conferido: 299 de 300 postes do AL01020023 batem com o índice, mediana 0,06 m). As chaves fechadas estão em `chaves` (`nome`, `tipo` = prefixo do código, `poste`).

Códigos das chaves (GIS `equipamentos_isolacao`, `Style Subcode` × prefixo do `Name`):

| Prefixo | GIS | Papel no ARGOS 2.0 |
|---|---|---|
| 79 | RD — religador | abre T2 (religador nunca cria T3) |
| 40, 41 | RD — religador monofásico (trip saver) | abre T3 |
| 03, 02 | FU — chave fusível | abre T3 (ou SEC/FTR) |
| 33 | FR — chave fusível religadora | abre T3 (ou SEC/FTR) |
| 88, 80, 90 | CF — chave faca (80 = by-pass de religador, quase sempre NA) | **não dividia** |
| 31, 68, PR… | FU (31, 68) / outros | não dividiam ("passagem") |

---

## 3. Regras novas, operacionalizadas

Ordem de aplicação, em cada alimentador (árvore radial do ARGOS 2.0, raiz no DJ):

### 3.1 T3 — depois da chave fusível ou da chave faca

- **R3.1** Todo vão que era **T3** no ARGOS 2.0 continua **T3**, com o mesmo nome (T3-A, T3-AB…). Fusível religadora (33) e trip saver (40/41) seguem abrindo T3; SEC (fusível com religador depois) e FTR (1ª chave a menos de 300 m depois do religador do tronco) seguem sem abrir — a lógica é a herdada, não recalculada.
- **R3.2 (novo: chave faca)** Uma chave faca **fechada** (prefixo 88, 80 ou 90) que está numa zona T1/T2 do ARGOS 2.0 abre um **T3 novo** quando é **cabeça de derivação**:
  1. subindo a rede da faca até o primeiro poste com derivação, a distância é de no máximo **100 m** (`FACA_DERIV_M`);
  2. nesse poste, o lado da faca é o **menor** (menos km de rede T1/T2 pendurada) — a faca não está na continuação da linha principal;
  3. não há **religador** depois dela (faca com religador depois é seccionamento, como o SEC do fusível);
  4. ela não está no caminho do **T1 novo** (R1 tem prioridade: faca em série na linha intermunicipal é seccionamento).
  
  Faca em série na linha (seccionamento de tronco/ramal), faca do lado maior da derivação e faca dentro de T3 **não** dividem (como antes). O T3 da faca vai da faca até a próxima proteção (fusíveis dentro dele já tinham seu próprio T3 e continuam com ele). Nome: próxima letra T3 livre, em ordem de distância do DJ, sem mudar nenhum nome existente.
- Chaves 31/68 (FU "de passagem") continuam sem dividir (ver Dúvidas).

### 3.2 T1 — intermunicipal

Definições:

- **Município do vão**: o código IBGE do vão no ARGOS 2.0 (malha do IBGE, já usada para "km por município"). Vão sem município herda o do vão anterior.
- **Município do DJ** (M0): o do primeiro vão que sai do DJ (onde fica a SE). **SE na divisa**: se a rede contínua a partir do DJ dentro de M0 tem menos de `MIN_KM_ENTRADA` (1 km), o DJ é tratado como do município vizinho com mais rede do alimentador (o pórtico da SE caiu do outro lado do limite; sem isso nasceria um "T1" de poucos metros).
- **Área urbana (sede/distrito)**: polígonos `Tipo = Urbano` da camada `urbano_rural` (143 polígonos, `rede_gsa_complementares.gpkg`). Um nó está na sede de M se cai num polígono urbano e o seu vão é do município M. Seis polígonos (Goiatins, Itacajá, Filadélfia, Nazaré, Esperantina, Porto Nacional) têm vértices "espinho" a dezenas de km da cidade; o gerador descarta o vértice que fica a mais de max(3 km, 4 × a distância mediana) do centro do polígono.
- **Travessia de divisa**: vão cujo município é diferente do município do vão anterior (ou de M0, se sai do DJ).

Pontos de ligação (âncoras) do alimentador:

- **A1 — entrada de sede**: para cada município M ≠ M0 cuja área urbana é alcançada (≥ 200 m de rede dentro dela, `URB_MIN_M`), o primeiro nó urbano de M (o mais perto do DJ, pela rede).
- **A2 — divisa**: cada travessia de divisa (para qualquer município, inclusive a volta para M0) cuja rede **contínua** dentro do município de chegada (até a próxima travessia) soma **≥ 1,0 km** (`MIN_KM_ENTRADA`). Travessias menores são ruído de divisa (linha correndo sobre o limite) e não contam.

Regra:

- **R1.1** O **T1** é a união dos caminhos **DJ → cada âncora** (como a árvore é radial, isso já inclui o caminho entre sedes: o trecho entre a sede B e a sede C passa pelo ponto onde os dois caminhos se separam).
- **R1.2** O T1 só ocupa rede que era **T1 ou T2** no ARGOS 2.0 (R3.1 manda). Se o caminho até a âncora entra em T3 (fusível):
  - **divisa** cruzada só dentro do T3: a ligação é um ramal de fusível, a âncora é **descartada** (não cria T1) — `DIVISA_ATRAS_FUSIVEL = 'descarta'`;
  - **sede** atrás de fusível: o T1 vai do DJ **até o fusível** (é o caminho de suprimento da cidade) e o resto continua T3.
  
  As duas situações ficam listadas no relatório ("atrás de fusível").
- **R1.3** Alimentador **sem âncora** (todo dentro de um município, ex.: os urbanos de Palmas) **não tem T1**: o antigo T1 vira T2.
- **R1.4** O T1 é um trecho só por alimentador, chamado **T1**, começando no DJ. Fim: as âncoras ("divisa Município X", "sede Município X") ou o fusível onde parou.
- **R1.5** O caminho para a **sede do próprio município** (M0) não é intermunicipal e não vira T1 sozinho.
- **R1.6 Tocos**: derivação sem proteção que sai do T1 e tem até **100 m** de rede T1/T2 antes da primeira proteção (fusível, faca que abriu T3, religador) fica no T1 — é a estrutura da derivação (o fusível quase nunca está no próprio poste do tronco), como no ARGOS 2.0 ("derivação em poste sem ativo continua no T1"). Sem isso o T1 sai cheio de pedacinhos de T2 de um vão. Parâmetro `TOCO_M = 100`.

### 3.3 T2 — ramal com letras pelas proteções

- **R2.1** Todo vão que era T1 ou T2 no ARGOS 2.0 e não virou T1 nem T3 é **T2**.
- **R2.2 Ativo de referência** (mesma regra do `regras.py`): o T2 de um vão é aberto pelo **último DJ ou religador 79** antes dele, vindo do DJ. Cada religador abre um T2 novo (no tronco ou fora dele); derivação em poste sem ativo continua no T2 de onde saiu; **a letra só nasce em ativo**.
- **R2.3 Nomes**:
  - religador que já abria um T2 no ARGOS 2.0 **mantém o nome** (T2, T2-A, T2-B…), mesmo que parte dele tenha virado T1;
  - T2 novos (o que sobra do antigo T1 ligado ao DJ e a cada religador que o antigo T1 "passava") recebem a **próxima letra livre** (T2-A, T2-B, …), em ordem de distância do DJ, sem renomear nenhum existente (lógica `nomes_fixos`);
  - T2 antigo que ficou inteiro dentro do T1 deixa de existir (o nome some; listado no relatório).
- **R2.4** O T2 aberto pelo DJ pode ter vários pedaços (cada derivação sem proteção que sai do T1) — como o antigo T1 já tinha. O relatório lista os postes de saída.

### 3.4 Chaves NA, anéis e vãos sem topologia

- **Chave NA** (aberta): a rede do ARGOS 2.0 já é radial; a chave NA é fim de linha (lista `topologia.chaves_abertas`). Interligação por NA não faz T1 para nenhum dos dois alimentadores (não há fluxo).
- **Anéis**: não existem na árvore do ARGOS 2.0 (cada nó tem um só vão chegando). Se aparecer, o vão que fecha o anel é tratado como sem topologia.
- **Vão sem topologia** (fora da árvore do DJ — 145 vãos em todo o estado): mantém a classe do ARGOS 2.0, com T1 antigo → T2 do DJ. Contado no relatório.
- **Alimentadores só no GIS** (5: GG01116257, LD01104052, LD01926241, PS01112193, PS01251118): sem árvore do ARGOS 2.0, ficam fora desta versão (listados).

---

## 4. Algoritmo passo a passo (`gera_reclass_v2.py`)

1. Ler as áreas urbanas (`urbano_rural`, `Tipo = Urbano`), converter de UTM 22S (EPSG:31982) para lat/lon com `gis_lib.utm_ll`, montar uma grade de 0,05° para o ponto-no-polígono.
2. Para cada `site\dados\alimentadores\<COD>.json`: montar a árvore (filhos, pai, vão de chegada), a ordem a partir do DJ, a distância pela rede, o município de cada nó e se ele é urbano.
3. **T3 herdado**: marcar os vãos T3 do ARGOS 2.0.
4. **Âncoras**: entradas de sede (A1) e travessias de divisa com ≥ 1 km contínuo (A2).
5. **T1**: para cada âncora, subir até o DJ guardando o caminho; tirar a parte depois do primeiro vão T3; divisa cortada por T3 é descartada, sede cortada fica com o T1 até o fusível (R1.2).
   - **Tocos**: absorver no T1 as derivações sem proteção de até 100 m (R1.6), depois das facas.
6. **Facas**: para cada faca fechada (88/80/90) fora do T1 novo e dentro de T1/T2 antigos, aplicar R3.2; marcar a sub-árvore (até a próxima proteção) como T3 novo.
7. **T2**: o resto de T1/T2 antigo; chave = último DJ/79 acima; nomes por R2.3.
8. **Nomes T3 novos**: próxima letra livre por distância do DJ.
9. Montar os trechos (km, km por município, equipamento de início, pai, nomes antigos que entraram nele).
10. **OS**: ligar cada OS a um vão (seção 5) e gravar classe/trecho novos e antigos.
11. Gravar as saídas e as métricas de validação.

---

## 5. Ligação OS → ativo → vão → trecho

Prioridade (o primeiro que funcionar vale; o método fica gravado):

| Método | Fonte | Regra |
|---|---|---|
| `vaos_site` | `site\alimentadores\<COD>\limpeza.js` e `inspecao.js` (`vaos: {TR-xxx: [OS]}`) | A OS já cobre vãos (limpeza "entre ativos", inspeção "bloco abaixo do ELEMENTO"). Os vãos `TR-xxx` estão na mesma ordem do `<COD>.json` (conferido: 6.365 de 6.365 no AL01003036). Trecho principal = o de mais metros; todos ficam na tabela `os_trecho`. |
| `poste` | índice: `os.e` → `e` (camada `po`) → `rot` = `Id` do poste | O poste é um nó da árvore: vale o **vão que chega** nele (o poste é do trecho de cima); no poste do DJ, o primeiro vão que sai. Manutenção do `manutencao.js` usa o mesmo caminho pelo campo `poste`. |
| `chave` | `e` (camada `is`) → `rot` = nome da chave | Se a chave **abre** um trecho (DJ, religador, fusível, faca que virou T3), a OS vai para o trecho que ela abre (a zona que ela protege, como a "abrangência" da OS); senão, o vão que chega nela. |
| `perto` | `e.lat/lon` (trafo, para-raios, ponto de entrega…) ou `os.lat/lon` com método `coord` | Vão mais próximo (distância ponto-segmento) do **mesmo alimentador** (`os.al`, senão `e.al`) até **50 m**; de 50 a 150 m grava como `perto_longe`; sem alimentador, procura em todos. |
| `sem` | método `area`/`sem` do índice | Ponto aproximado (centro de trafos do município) não liga a vão: fica só o alimentador, sem classe. |

Categoria da OS (pelo `esquema`): **inspeção** (`INSP`), **limpeza de faixa** (`PODA`, `LIMPEZA DE FAIXA`, `ROÇADA`), **manutenção** (demais `MC`/`MP` de rede); serviços comerciais (medidor, ligação) ficam como `outros`. Para cada OS grava-se a classe/trecho **antes** (ARGOS 2.0, mesmo vão) e **depois** (nova).

---

## 6. Métricas de validação

1. **Conservação**: km e nº de vãos por alimentador iguais antes e depois (diferença 0).
2. **Cobertura**: todo vão tem classe e trecho; todo trecho tem equipamento de início.
3. **Coerência T1**: todo vão T1 é ancestral de alguma âncora e não tem T3 acima; T1 conectado ao DJ; alimentador com T1 tem ≥ 1 âncora.
4. **Coerência T3**: nenhum vão T3 antigo mudou de classe; todo T3 novo começa numa faca.
5. **Coerência T2**: todo T2 começa num DJ ou 79; nomes únicos por alimentador.
6. **OS**: % ligadas por método; OS que mudaram de classe, por categoria.
7. **Amostra visual** (≥ 10 alimentadores: um intermunicipal longo, um urbano de Palmas, um com religador no meio…) no `mapa_conferencia.html`.

---

## 7. Dúvidas para o usuário (com a decisão padrão tomada)

| # | Dúvida | Decisão padrão adotada |
|---|---|---|
| 1 | Linha que liga municípios mas está **depois de fusível** (ex.: sede alcançada por ramal com chave 03): é T1 ou T3? | **T3** (a regra "T3 continua sendo depois do fusível" manda). Sede atrás de fusível: T1 até o fusível; divisa só cruzada em T3: sem T1. O relatório mostra quantos km e quais sedes ficam nessa situação. Parâmetros `T1_PASSA_FUSIVEL = False`, `DIVISA_ATRAS_FUSIVEL = 'descarta'`. |
| 2 | **Chave faca**: o ARGOS 2.0 nunca usou faca para abrir T3 (88 "não divide trecho"). Abrir T3 em toda faca deixaria quase o estado todo em T3 (há faca em série logo depois do DJ). | Só a faca **cabeça de derivação** (≤ 100 m da derivação, lado menor, sem religador depois) abre T3. Facas 80 (by-pass de religador) e 90 entram na mesma regra. Parâmetro `FACA_ABRE_T3`. |
| 3 | O que é "intermunicipal" no limite: basta entrar no território de outro município ou precisa chegar à sede? | Os dois: caminho até cada **divisa** com ≥ 1 km de rede depois dela e até cada **sede** de outro município. Parâmetros `MIN_KM_ENTRADA = 1,0` e `URB_MIN_M = 200`. |
| 4 | Alimentador todo dentro de um município (urbanos de Palmas, Araguaína…) fica **sem T1**? | **Sim** (regra literal). Na Limpeza de faixa isso muda o prazo desses troncos de 3 para 4 anos (T2). |
| 5 | Ramal de religador (T2 do ARGOS 2.0) que liga municípios vira T1? | **Sim**: a regra do T1 é a primeira; o resto do ramal mantém o nome T2. |
| 6 | Nomes dos T2 novos: manter os nomes existentes ou renumerar tudo por distância? | **Manter** os existentes; T2 novos com a próxima letra livre (como `nomes_fixos`). |
| 7 | Chaves FU de prefixo 31/68 (1.800 no GIS, "de passagem" no site) abrem T3? | **Não** (como no ARGOS 2.0). |
| 8 | O T1 deve continuar dentro do outro município além da divisa (até o centro de carga)? | **Não**: para na divisa (ou na entrada da sede). O que vem depois é T2. |
| 9 | OS com ponto aproximado (método `area` do índice) devem receber classe? | **Não**: ficam só com o alimentador. |
| 10 | Tocos de até 100 m entre o T1 e o fusível/religador ficam no T1? | **Sim** (R1.6). |

## 8. Decisões do João (28/11/2026)

| # | Decisão | Situação na base gerada em 27/11 (`os_reclass.sqlite`, não reprocessada) |
|---|---|---|
| 1 | T1 e T2 seguem as regras acima; **T3 é tudo o que não for T1 nem T2**. | Igual ao que foi gerado (dúvida 1: ligação depois de fusível fica T3). |
| 2 | **Intermunicipal só se a rede chegar à sede** do outro município. A travessia de divisa (A2, ≥ 1 km) **não** cria T1. | **Diverge.** A base usa sede **e** divisa. 45 alimentadores têm T1 só por âncora de divisa (1.911 km de T1) e 66 têm sede e divisa (6.791 km de T1, parte vinda da divisa). Para aplicar: tirar a A2 (`MIN_KM_ENTRADA` sem efeito) e regerar. |
| 3 | **Alimentador num município só pode ter T1.** | **Diverge** da R1.3 (lá ele fica sem T1). Na base, 210 alimentadores não têm T1 (tinham 2.149 km de T1 no ARGOS 2.0). Falta definir até onde vai esse T1 (ex.: tronco do DJ até a sede/centro de carga, ou o T1 antigo). |
| 4 | "Relatório jurídico" fica com o João; saiu da lista de tarefas. | — |

Enquanto não houver novo processamento autorizado, o site e a versão usam a classificação de 27/11 como está.
