# Relatório da reclassificação ARGOS de trechos

Gerado em 27/11/2026 21:06 por `gis/reclass/gera_reclass.py`, seguindo `REGRAS_RECLASSIFICACAO.md`. Base GIS: `04_processamentos`.

## 1. Resumo

* **328 alimentadores**, 945.728 vãos, 94.255 km de rede de MT; **136 intermunicipais** (com T1) e 192 num município só.
* Todo vão tem uma classe e só uma: 0 Ids de vão repetidos; soma dos km por classe = 94.255 km (= total).
* Coerência: 0 erros (T1 sempre ligado à raiz; T2 sempre nasce no T1 ou na SE; T3 sempre nasce num T2).
* OS: 566.637 no índice; **526.629 ligadas a um trecho novo** (92,9%).

| Classe | km ARGOS (novo) | % | km GIS (`TIPO_TRECHO`) | % |
|---|---:|---:|---:|---:|
| T1 | 10.479 | 11,1% | 3.178 | 3,4% |
| T2 | 34.073 | 36,1% | 8.203 | 8,7% |
| T3 | 49.703 | 52,7% | 82.832 | 87,9% |
| (vazio no GIS) | — | — | 43 | 0,0% |

## 2. De onde veio cada km (GIS → ARGOS)

Linha = classe anterior do GIS; coluna = classe nova. km.

| GIS \ ARGOS | T1 | T2 | T3 | total |
|---|---:|---:|---:|---:|
| T1 | 1.833 | 1.047 | 298 | 3.178 |
| T2 | 3.438 | 3.301 | 1.463 | 8.203 |
| T3 | 5.206 | 29.708 | 47.917 | 82.832 |
| vazio | 2 | 16 | 25 | 43 |

O T1 novo é maior que o T1 do GIS porque o GIS chama de T1 só o tronco até o primeiro religador/faca (classe por proteção), e a regra nova chama de T1 todo o caminho até cada outro município. Do T1 novo, **5.517 km** existem só por causa de destinos rurais (outro município com ≥ 5,0 km de rede e sem chegar na cidade dele) — se a resposta da dúvida 4 for "só cidade", esses km viram T2.

### Outras respostas possíveis (estimativa)

| Cenário | T1 km | T2 km | T3 km |
|---|---:|---:|---:|
| Padrão deste relatório | 10.479 | 34.073 | 49.703 |
| Dúvida 1 = "tronco do alimentador municipal é T1" (`TRONCO_LOCAL_T1=1`) | 12.745 | 35.747 | 45.764 |
| Dúvida 4 = "T1 só até cidades" (sem destino rural) — os km saem do T1 e vão para o T2 | 4.962 | 39.590 | 49.703 |

Para ter o número exato de outro cenário, rode com `--param` (seção 9).

## 3. Topologia

| Item | Quantidade | km |
|---|---:|---:|
| Vãos ligados à raiz pela rede | 927.526 | 92.505 |
| Vãos ligados depois de emendar uma falha ≤ 25 m | 18.033 | 1.750 |
| Vãos de ilha emendada ≤ 2,0 km (marcados) | 0 | 0 |
| Vãos que fecham anel | 169 | 1 |
| Vãos sem topologia (classe anterior do GIS) | 0 | 0 |
| Raiz no equipamento de topo (chave de saída) | 304 alimentadores | |
| Raiz no nó junto à subestação (o topo estava longe dela) | 24 alimentadores | |
| Raiz na subestação mais perto (sem equipamento de topo) | 0 alimentadores | |
| Sem raiz | 0 alimentadores | |

Raiz a mais de 2,0 km de uma subestação (conferir no GIS):

* `PS01112193`: 111,8 km da SE ITACAJA (raiz: equipamento de topo 9000721193)

Validação da raiz: alimentadores com vão a menos de 200 m de uma SE e raiz a mais de 500 m dela: **0**.

Raiz levada para o nó junto à SE (o equipamento de topo é um seccionamento mais abaixo):

* `AL01003097`: nó junto à subestação
* `AL01049010`: nó junto à subestação
* `AL01064261`: nó junto à subestação
* `AL01066094`: nó junto à subestação
* `AL01083007`: nó junto à subestação
* `AL01089074`: nó junto à subestação
* `AL02003097`: nó junto à subestação
* `AL02033044`: nó junto à subestação
* `AL02064261`: nó junto à subestação
* `AL03102271`: nó junto à subestação
* `AUACL61`: nó junto à subestação
* `GG01116257`: nó junto à subestação
* `LD00000023`: nó junto à subestação
* `LD01010256`: nó junto à subestação
* `LD01027074`: nó junto à subestação
* `LD01057189`: nó junto à subestação
* `LD01059122`: nó junto à subestação (topo 8805103122 a 2,3 km da SE)
* `LD01090074`: nó junto à subestação
* `LD01107074`: nó junto à subestação (topo 0343448074 a 0,4 km da SE)
* `LD02027074`: nó junto à subestação
* `LD02028074`: nó junto à subestação
* `LD02059122`: nó junto à subestação (topo 8806777122 a 0,4 km da SE)
* `LD02107074`: nó junto à subestação (topo 8801037074 a 1,6 km da SE)
* `PS01251118`: nó junto à subestação

## 4. Validação da forma (tronco não pode virar T3)

* Trechos T3 de 10 km ou mais com mais de 10 vezes o km do T2 de onde nascem: **1** (71 km).
   * `AL01056046.T3.2`: 71,3 km, nasce num T2 de 4,35 km
* Fração T1+T2 por alimentador (os de 20 km ou mais, 227): mediana 42,0%, 10% deles abaixo de 19,3%.
* Alimentadores de 20 km ou mais com T1+T2 abaixo de 5%: **1** (`AL01056046`).
* Alimentadores municipais de 20 km ou mais com T2 abaixo de 10%: **3** de 92 (`AL01056046` 4,3%, `LD02100001` 8,6%, `LD03010021` 9,2%).

Num alimentador municipal (sem T1), T2 é a linha principal que sai da SE e T3 é o que deriva dela — um alimentador rural muito ramificado pode ter T2 pequeno em proporção mesmo com a linha principal toda em T2.

## 5. Trechos

| Classe | Trechos | km mediano | km máximo | Começa com (os 4 mais comuns) |
|---|---:|---:|---:|---|
| T1 | 277 | 24,29 | 236,1 | Chave faca 142; derivação sem equipamento 56; Chave fusível 35; Chave fusível religadora 34 |
| T2 | 8.652 | 0,94 | 144,8 | Chave fusível 5.866; derivação sem equipamento 1.288; Chave fusível religadora 1.017; Chave faca 316 |
| T3 | 18.151 | 0,68 | 483,7 | Chave fusível 12.299; derivação sem equipamento 4.050; Chave fusível religadora 1.315; Chave faca 298 |

Derivação sem equipamento com menos de 0,5 km, e derivação com equipamento com menos de 0,1 km (o fusível de um transformador logo na derivação), ficam na linha de cima: não abrem trecho (dúvida 7). Os T3 incluem a 3ª, 4ª… ramificação (o `nivel` fica no `trechos_reclass.json`).

## 6. Alimentadores com maior diferença para o GIS

| Alimentador | Municípios | T1 novo / GIS | T2 novo / GIS | T3 novo / GIS | Destinos do T1 |
|---|---:|---:|---:|---:|---|
| `LD01065015` | 9 | 301 / 18 | 1.021 / 78 | 1.416 / 2.642 | Centenario (cidade), Santa Maria Do Tocantins (cidade), Recursolandia (cidade), Bom Jesus Do Tocantins (rural) … |
| `LD02072001` | 9 | 325 / 42 | 883 / 142 | 661 / 1.683 | Santa Rosa Do Tocantins (cidade), Silvanopolis (cidade), Ipueiras (cidade), Pindorama Do Tocantins (rural) … |
| `LD03046026` | 11 | 469 / 14 | 1.231 / 667 | 1.371 / 2.390 | Pindorama Do Tocantins (cidade), Sao Felix Do Tocantins (cidade), Mateiros (cidade), Chapada Da Natividade (rural) … |
| `LD02424015` | 5 | 264 / 0 | 721 / 70 | 675 / 1.590 | Lizarda (cidade), Rio Sono (rural), Tocantinia (rural), Centenario (rural) |
| `LD03038009` | 7 | 162 / 2 | 583 / 0 | 725 / 1.468 | Itapiratins (cidade), Tupiratins (cidade), Itacaja (cidade), Presidente Kennedy (rural) … |
| `LD02050008` | 5 | 134 / 21 | 597 / 33 | 1.258 / 1.934 | Dois Irmaos Do Tocantins (cidade), Abreulandia (rural), Goianorte (rural), Araguacema (rural) |
| `LD02036052` | 3 | 144 / 22 | 550 / 0 | 653 / 1.325 | Sandolandia (cidade), Figueiropolis (rural) |
| `LD01434149` | 6 | 231 / 1 | 427 / 0 | 522 / 1.179 | Araguacema (rural), Couto Magalhaes (rural), Dois Irmaos Do Tocantins (rural), Abreulandia (rural) … |
| `LD03414149` | 4 | 129 / 2 | 509 / 0 | 505 / 1.140 | Marianopolis Do Tocantins (cidade), Divinopolis Do Tocantins (rural), Abreulandia (rural) |
| `LD03105019` | 5 | 214 / 34 | 600 / 150 | 773 / 1.402 | Goiatins (cidade), Barra Do Ouro (cidade), Campos Lindos (rural), Itapiratins (rural) |
| `LD01003036` | 5 | 179 / 20 | 546 / 99 | 761 / 1.368 | Araguacu (cidade), Sandolandia (rural), Talisma (rural), Figueiropolis (rural) |
| `LD02022033` | 5 | 107 / 13 | 492 / 0 | 766 / 1.351 | Goianorte (cidade), Pequizeiro (cidade), Itapora Do Tocantins (rural), Araguacema (rural) |
| `LD02059122` | 7 | 185 / 12 | 559 / 179 | 1.374 / 1.926 | Santa Tereza Do Tocantins (cidade), Lagoa Do Tocantins (cidade), Aparecida Do Rio Negro (rural), Ponte Alta Do Tocantins (rural) … |
| `LD02110005` | 7 | 191 / 2 | 548 / 193 | 834 / 1.379 | Aurora Do Tocantins (cidade), Lavandeira (cidade), Novo Alegre (cidade), Combinado (rural) … |
| `LD02020023` | 11 | 207 / 29 | 565 / 210 | 848 / 1.380 | Brasilandia Do Tocantins (cidade), Itapora Do Tocantins (cidade), Colmeia (cidade), Presidente Kennedy (rural) … |

## 7. Amostras de validação (16 alimentadores, no mapa de teste)

Abra `gis/reclass/mapa_teste.html` no navegador: cada amostra com T1/T2/T3 novos, a classe anterior do GIS (para comparar), o início de cada trecho, os destinos do T1, as divisas municipais e as OS de manutenção, limpeza e inspeção.

| Alimentador | Por que | Municípios (km) | T1 / T2 / T3 novo (km) | T1 / T2 / T3 GIS (km) | Destinos do T1 |
|---|---|---|---:|---:|---|
| `LD03046026` | intermunicipal mais longo (maior T1) | Ponte Alta Do Tocantins 1.028, Mateiros 671, Pindorama Do Tocantins 646, Sao Felix Do Tocantins 250 … | 469 / 1.231 / 1.371 | 14 / 667 / 2.390 | Pindorama Do Tocantins (cidade), Sao Felix Do Tocantins (cidade), Mateiros (cidade), Chapada Da Natividade (rural), Natividade (rural) |
| `AL11059122` | urbano (Palmas, um município só) | Palmas 16 | 0 / 10 / 6 | 4 / 9 / 3 | nenhum (municipal) |
| `LD01010153` | intermunicipal com cidade e entradas rurais | Juarina 300, Bernardo Sayao 273, Couto Magalhaes 82, Arapoema 37 | 93 / 267 / 332 | 23 / 41 / 628 | Juarina (cidade), Arapoema (rural), Couto Magalhaes (rural) |
| `AL02096004` | cidade + entrada rural em outro município | Araguaina 214, Nova Olinda 48 | 37 / 123 / 102 | 2 / 0 / 260 | Nova Olinda (rural) |
| `AL01001037` | pequeno, um município só (Aliança) | Alianca Do Tocantins 13 | 0 / 4 / 9 | 3 / 1 / 9 | nenhum (municipal) |
| `LD05062013` | intermunicipal passando por 4 cidades | Abreulandia 348, Marianopolis Do Tocantins 226, Divinopolis Do Tocantins 177, Dois Irmaos Do Tocantins 53 … | 195 / 309 / 369 | 25 / 205 / 643 | Marianopolis Do Tocantins (cidade), Divinopolis Do Tocantins (cidade), Monte Santo Do Tocantins (cidade), Abreulandia (cidade), Dois Irmaos Do Tocantins (rural) |
| `AL02054060` | mais vãos de anel | Nova Olinda 70 | 0 / 14 / 55 | 1 / 12 / 57 | nenhum (municipal) |
| `LD01434149` | mais vãos emendados (falhas de desenho) | Araguacema 893, Caseara 129, Abreulandia 81, Goianorte 38 … | 231 / 427 / 522 | 1 / 0 / 1.179 | Araguacema (rural), Couto Magalhaes (rural), Dois Irmaos Do Tocantins (rural), Abreulandia (rural), Goianorte (rural) |
| `LD03010021` | conferência: tronco com fusível religadora logo na saída | Parana 800, Arraias 2 | 0 / 74 / 729 | 4 / 0 / 798 | nenhum (municipal) |
| `AL01018071` | conferência: tronco que a 1ª versão jogava para T3 | Brejinho De Nazare 205 | 0 / 30 / 175 | 0 / 2 / 203 | nenhum (municipal) |
| `LD01054060` | conferência: raiz que caía longe da SE | Bandeirantes Do Tocantins 232, Nova Olinda 167, Palmeirante 97, Colinas Do Tocantins 36 … | 77 / 227 / 255 | 20 / 19 / 519 | Bandeirantes Do Tocantins (cidade), Colinas Do Tocantins (rural), Palmeirante (rural), Arapoema (rural) |
| `LD01051035` | maior diferença para o GIS (até 900 km) | Monte Do Carmo 658, Silvanopolis 202, Ipueiras 20, Ponte Alta Do Tocantins 5 | 127 / 380 / 378 | 28 / 19 / 837 | Silvanopolis (cidade), Ipueiras (rural), Ponte Alta Do Tocantins (rural) |
| `GG01116257` | raiz pela subestação mais perto (sem equipamento de topo) | Sao Felix Do Tocantins 0 | 0 / 0 / 0 | 0 / 0 / 0 | nenhum (municipal) |
| `AL01019068` | sorteado (semente fixa) | Araguatins 56, Buriti Do Tocantins 23 | 7 / 32 / 41 | 4 / 0 / 75 | Araguatins (rural) |
| `AL02058020` | sorteado (semente fixa) | Arraias 238, Novo Alegre 2 | 2 / 81 / 157 | 27 / 73 / 140 | Arraias (rural) |
| `AL03040004` | sorteado (semente fixa) | Araguaina 21 | 0 / 11 / 10 | 3 / 0 / 18 | nenhum (municipal) |

## 8. OS na classificação nova

Tabela `os` do índice: 566.637 OS (gerada em 2026-11-27 16:41). Como o `gera_os_gis.py` ligou cada OS a um ativo (`metodo`): id 473.098, codigo 65.480, abrangencia 1.849, coord 78, area 21.613, sem 4.519.

| Situação | OS | % |
|---|---:|---:|
| ligada a um trecho novo | 526.629 | 92,9% |
| só área, sem ativo | 21.613 | 3,8% |
| subestação / linha de AT | 13.120 | 2,3% |
| sem ativo | 4.519 | 0,8% |
| sem vão de MT a menos de 200 m | 756 | 0,1% |

Distância do ativo ao vão escolhido: mediana 0,0 m, 95% até 50,4 m (poste e chave ficam em cima do vão: 0 m).

| Grupo | T1 | T2 | T3 | total |
|---|---:|---:|---:|---:|
| Manutenção | 64.706 | 79.634 | 76.391 | 220.731 |
| Limpeza / poda / faixa | 8.236 | 29.114 | 45.932 | 83.282 |
| Inspeção | 22.613 | 75.820 | 109.105 | 207.538 |
| Outros | 2.750 | 5.626 | 6.702 | 15.078 |

Mesmas OS (manutenção + limpeza + inspeção) pela classe anterior do vão (linha) e pela nova (coluna) — a OS passa a contar na coluna:

| GIS \ ARGOS | T1 | T2 | T3 |
|---|---:|---:|---:|
| T1 | 20.863 | 37.262 | 18.781 |
| T2 | 35.504 | 41.732 | 25.021 |
| T3 | 39.147 | 105.017 | 186.473 |
| vazio | 41 | 557 | 1.153 |

Alimentador do vão × alimentador da OS (`al_diferente`): 0 = o mesmo, 470.231 (89,3%); 1 = o vão é do alimentador do ativo mas a OS traz outro, 19.861 (3,8%); 2 = o vão a poucos metros é de um terceiro alimentador (cadastro do ativo desatualizado), 36.537 (6,9%). Nas listas da versão a OS aparece no alimentador do vão; a flag deixa a tela avisar ou filtrar.

Onde consultar: `os_reclass.sqlite` (tabela `os`: `num`, `grupo`, `trecho`, `classe`, `classe_gis`, `dist_m`, `motivo`, `al_ativo`, `al_diferente`) e `os_reclass.json` (resumo por alimentador × classe × grupo, por trecho, e a lista OS → trecho/classe).

## 9. Como reproduzir

```
cd gis\reclass
py -3 -X utf8 gera_reclass.py                     # tudo (~12 min)
py -3 -X utf8 gera_reclass.py --als LD01010153 --saida C:\temp\teste   # só alguns alimentadores, em outra pasta
py -3 -X utf8 gera_reclass.py --param KM_RURAL_MIN=20 --param TRONCO_LOCAL_T1=1   # testar outra resposta das dúvidas
```

Parâmetros usados: `NO_M=0.5`, `EMENDA_M=25.0`, `ILHA_M=2000.0`, `KM_URB_MIN=0.3`, `KM_RURAL_MIN=5.0`, `LOOK_VAOS=3`, `LOOK_M=300.0`, `OS_RAIO_M=200.0`, `CELULA_MUN_M=100.0`, `TOL_DESENHO_M=15.0`, `TRONCO_LOCAL_T1=False`, `RAIZ_SE_ALERTA_M=2000.0`, `RAZAO_PORTE=3.0`, `KM_DERIV_MIN=0.5`, `KM_RAMAL_EQ_MIN=0.1`, `RAIZ_SE_OK_M=500.0`, `RAIZ_SE_NO_M=200.0`, `RAIZ_SE_FOLGA_M=250.0`.
