# Relatório da reclassificação ARGOS de trechos

Gerado em 27/11/2026 17:17 por `gis/reclass/gera_reclass.py`, seguindo `REGRAS_RECLASSIFICACAO.md`. Base GIS: `04_processamentos`.

## 1. Resumo

* **328 alimentadores**, 945.728 vãos, 94.255 km de rede de MT; **136 intermunicipais** (com T1) e 192 num município só.
* Todo vão tem uma classe e só uma: 0 Ids de vão repetidos; soma dos km por classe = 94.255 km (= total).
* Coerência: 0 erros (T1 sempre ligado à raiz; T2 sempre nasce no T1 ou na SE; T3 sempre nasce num T2).
* OS: 566.637 no índice; **526.629 ligadas a um trecho novo** (92,9%).

| Classe | km ARGOS (novo) | % | km GIS (`TIPO_TRECHO`) | % |
|---|---:|---:|---:|---:|
| T1 | 10.154 | 10,8% | 3.178 | 3,4% |
| T2 | 19.317 | 20,5% | 8.203 | 8,7% |
| T3 | 64.784 | 68,7% | 82.832 | 87,9% |
| (vazio no GIS) | — | — | 43 | 0,0% |

## 2. De onde veio cada km (GIS → ARGOS)

Linha = classe anterior do GIS; coluna = classe nova. km.

| GIS \ ARGOS | T1 | T2 | T3 | total |
|---|---:|---:|---:|---:|
| T1 | 1.784 | 1.036 | 359 | 3.178 |
| T2 | 3.350 | 2.481 | 2.371 | 8.203 |
| T3 | 5.020 | 15.794 | 62.018 | 82.832 |
| vazio | 0 | 6 | 37 | 43 |

O T1 novo é maior que o T1 do GIS porque o GIS chama de T1 só o tronco até o primeiro religador/faca (classe por proteção), e a regra nova chama de T1 todo o caminho até cada outro município. Do T1 novo, **5.516 km** existem só por causa de destinos rurais (outro município com ≥ 5,0 km de rede e sem chegar na cidade dele) — se a resposta da dúvida 4 for "só cidade", esses km viram T2.

### Outras respostas possíveis (estimativa)

| Cenário | T1 km | T2 km | T3 km |
|---|---:|---:|---:|
| Padrão deste relatório | 10.154 | 19.317 | 64.784 |
| Dúvida 1 = "tronco do alimentador municipal é T1" (`TRONCO_LOCAL_T1=1`) | 11.313 | 19.945 | 62.997 |
| Dúvida 4 = "T1 só até cidades" (sem destino rural) — os km saem do T1 e vão para o T2 | 4.639 | 24.833 | 64.784 |

Para ter o número exato de outro cenário, rode com `--param` (seção 8).

## 3. Topologia

| Item | Quantidade | km |
|---|---:|---:|
| Vãos ligados à raiz pela rede | 927.526 | 92.505 |
| Vãos ligados depois de emendar uma falha ≤ 25 m | 18.033 | 1.750 |
| Vãos de ilha emendada ≤ 2,0 km (marcados) | 0 | 0 |
| Vãos que fecham anel | 169 | 1 |
| Vãos sem topologia (classe anterior do GIS) | 0 | 0 |
| Raiz no equipamento de topo (chave de saída) | 308 alimentadores | |
| Raiz na subestação mais perto | 20 alimentadores | |
| Sem raiz | 0 alimentadores | |

Raiz a mais de 2,0 km de uma subestação (conferir no GIS):

* `PS01112193`: 111,8 km da SE ITACAJA (raiz: equipamento de topo 9000721193)
* `LD01054060`: 9,9 km da SE NOVA OLINDA (raiz: equipamento de topo 8834654060)
* `LD01059122`: 2,3 km da RESERVA TECNICA PALMAS (raiz: equipamento de topo 8805103122)

## 4. Trechos

| Classe | Trechos | km mediano | km máximo | Começa com (os 4 mais comuns) |
|---|---:|---:|---:|---|
| T1 | 276 | 24,29 | 233,5 | Chave faca 149; derivação sem equipamento 43; Chave fusível 38; Chave fusível religadora 35 |
| T2 | 20.002 | 0,05 | 87,6 | derivação sem equipamento 10.043; Chave fusível 8.398; Chave fusível religadora 1.056; Chave faca 340 |
| T3 | 23.328 | 0,14 | 1062,8 | Chave fusível 12.289; derivação sem equipamento 9.012; Chave fusível religadora 1.103; Trip saver 501 |

Muitos T2 são de um vão só: a derivação até um transformador pendurado no T1 (dúvida 7). Os T3 incluem a 3ª, 4ª… ramificação (o `nivel` fica no `trechos_reclass.json`).

## 5. Alimentadores com maior diferença para o GIS

| Alimentador | Municípios | T1 novo / GIS | T2 novo / GIS | T3 novo / GIS | Destinos do T1 |
|---|---:|---:|---:|---:|---|
| `LD01065015` | 9 | 295 / 18 | 553 / 78 | 1.891 / 2.642 | Centenario (cidade), Santa Maria Do Tocantins (cidade), Recursolandia (cidade), Bom Jesus Do Tocantins (rural) … |
| `LD02072001` | 9 | 319 / 42 | 575 / 142 | 974 / 1.683 | Santa Rosa Do Tocantins (cidade), Silvanopolis (cidade), Ipueiras (cidade), Pindorama Do Tocantins (rural) … |
| `LD02424015` | 5 | 261 / 0 | 422 / 70 | 978 / 1.590 | Lizarda (cidade), Rio Sono (rural), Tocantinia (rural), Centenario (rural) |
| `LD01434149` | 6 | 226 / 1 | 324 / 0 | 630 / 1.179 | Araguacema (rural), Couto Magalhaes (rural), Dois Irmaos Do Tocantins (rural), Abreulandia (rural) … |
| `LD03046026` | 11 | 459 / 14 | 684 / 667 | 1.929 / 2.390 | Pindorama Do Tocantins (cidade), Sao Felix Do Tocantins (cidade), Mateiros (cidade), Chapada Da Natividade (rural) … |
| `LD03038009` | 7 | 159 / 2 | 268 / 0 | 1.043 / 1.468 | Itapiratins (cidade), Tupiratins (cidade), Itacaja (cidade), Presidente Kennedy (rural) … |
| `LD01003036` | 5 | 174 / 20 | 356 / 99 | 958 / 1.368 | Araguacu (cidade), Sandolandia (rural), Talisma (rural), Figueiropolis (rural) |
| `LD02036052` | 3 | 142 / 22 | 282 / 0 | 923 / 1.325 | Sandolandia (cidade), Figueiropolis (rural) |
| `LD03105019` | 5 | 210 / 34 | 353 / 150 | 1.024 / 1.402 | Goiatins (cidade), Barra Do Ouro (cidade), Campos Lindos (rural), Itapiratins (rural) |
| `LD02022033` | 5 | 103 / 13 | 283 / 0 | 978 / 1.351 | Goianorte (cidade), Pequizeiro (cidade), Itapora Do Tocantins (rural), Araguacema (rural) |
| `LD03414149` | 4 | 128 / 2 | 226 / 0 | 789 / 1.140 | Marianopolis Do Tocantins (cidade), Divinopolis Do Tocantins (rural), Abreulandia (rural) |
| `LD01025012` | 4 | 155 / 28 | 357 / 140 | 712 / 1.056 | Pium (rural), Marianopolis Do Tocantins (rural), Santa Rita Do Tocantins (rural) |
| `LD01051035` | 4 | 123 / 28 | 267 / 19 | 494 / 837 | Silvanopolis (cidade), Ipueiras (rural), Ponte Alta Do Tocantins (rural) |
| `LD02050008` | 5 | 130 / 21 | 257 / 33 | 1.602 / 1.934 | Dois Irmaos Do Tocantins (cidade), Abreulandia (rural), Goianorte (rural), Araguacema (rural) |
| `LD02059122` | 7 | 177 / 12 | 343 / 179 | 1.598 / 1.926 | Santa Tereza Do Tocantins (cidade), Lagoa Do Tocantins (cidade), Aparecida Do Rio Negro (rural), Ponte Alta Do Tocantins (rural) … |

## 6. Amostras de validação (13 alimentadores, no mapa de teste)

Abra `gis/reclass/mapa_teste.html` no navegador: cada amostra com T1/T2/T3 novos, a classe anterior do GIS (para comparar), o início de cada trecho, os destinos do T1, as divisas municipais e as OS de manutenção, limpeza e inspeção.

| Alimentador | Por que | Municípios (km) | T1 / T2 / T3 novo (km) | T1 / T2 / T3 GIS (km) | Destinos do T1 |
|---|---|---|---:|---:|---|
| `LD03046026` | intermunicipal mais longo (maior T1) | Ponte Alta Do Tocantins 1.028, Mateiros 671, Pindorama Do Tocantins 646, Sao Felix Do Tocantins 250 … | 459 / 684 / 1.929 | 14 / 667 / 2.390 | Pindorama Do Tocantins (cidade), Sao Felix Do Tocantins (cidade), Mateiros (cidade), Chapada Da Natividade (rural), Natividade (rural) |
| `AL11059122` | urbano (Palmas, um município só) | Palmas 16 | 0 / 7 / 9 | 4 / 9 / 3 | nenhum (municipal) |
| `LD01010153` | intermunicipal com cidade e entradas rurais | Juarina 300, Bernardo Sayao 273, Couto Magalhaes 82, Arapoema 37 | 90 / 180 / 421 | 23 / 41 / 628 | Juarina (cidade), Arapoema (rural), Couto Magalhaes (rural) |
| `AL02096004` | cidade + entrada rural em outro município | Araguaina 214, Nova Olinda 48 | 36 / 87 / 140 | 2 / 0 / 260 | Nova Olinda (rural) |
| `AL01001037` | pequeno, um município só (Aliança) | Alianca Do Tocantins 13 | 0 / 3 / 10 | 3 / 1 / 9 | nenhum (municipal) |
| `LD05062013` | intermunicipal passando por 4 cidades | Abreulandia 348, Marianopolis Do Tocantins 226, Divinopolis Do Tocantins 177, Dois Irmaos Do Tocantins 53 … | 191 / 151 / 531 | 25 / 205 / 643 | Marianopolis Do Tocantins (cidade), Divinopolis Do Tocantins (cidade), Monte Santo Do Tocantins (cidade), Abreulandia (cidade), Dois Irmaos Do Tocantins (rural) |
| `AL02054060` | mais vãos de anel | Nova Olinda 70 | 0 / 13 / 57 | 1 / 12 / 57 | nenhum (municipal) |
| `LD01434149` | mais vãos emendados (falhas de desenho) | Araguacema 893, Caseara 129, Abreulandia 81, Goianorte 38 … | 226 / 324 / 630 | 1 / 0 / 1.179 | Araguacema (rural), Couto Magalhaes (rural), Dois Irmaos Do Tocantins (rural), Abreulandia (rural), Goianorte (rural) |
| `LD01051035` | maior diferença para o GIS (até 900 km) | Monte Do Carmo 658, Silvanopolis 202, Ipueiras 20, Ponte Alta Do Tocantins 5 | 123 / 267 / 494 | 28 / 19 / 837 | Silvanopolis (cidade), Ipueiras (rural), Ponte Alta Do Tocantins (rural) |
| `GG01116257` | raiz pela subestação mais perto (sem equipamento de topo) | Sao Felix Do Tocantins 0 | 0 / 0 / 0 | 0 / 0 / 0 | nenhum (municipal) |
| `AL01018071` | sorteado (semente fixa) | Brejinho De Nazare 205 | 0 / 1 / 204 | 0 / 2 / 203 | nenhum (municipal) |
| `AL02050008` | sorteado (semente fixa) | Miranorte 31 | 0 / 3 / 28 | 5 / 0 / 25 | nenhum (municipal) |
| `AL03037009` | sorteado (semente fixa) | Guarai 147, Tupirama 63 | 20 / 47 / 144 | 29 / 15 / 166 | Tupirama (rural) |

## 7. OS na classificação nova

Tabela `os` do índice: 566.637 OS (gerada em 2026-11-27 16:41). Como o `gera_os_gis.py` ligou cada OS a um ativo (`metodo`): id 473.098, codigo 65.480, abrangencia 1.849, coord 78, area 21.613, sem 4.519.

| Situação | OS | % |
|---|---:|---:|
| ligada a um trecho novo | 526.629 | 92,9% |
| só área, sem ativo | 21.613 | 3,8% |
| subestação / linha de AT | 13.120 | 2,3% |
| sem ativo | 4.519 | 0,8% |
| sem vão de MT a menos de 200 m | 756 | 0,1% |

Distância do ativo ao vão escolhido: mediana 0,0 m, 95% até 49,6 m (poste e chave ficam em cima do vão: 0 m).

| Grupo | T1 | T2 | T3 | total |
|---|---:|---:|---:|---:|
| Manutenção | 58.159 | 57.101 | 105.238 | 220.498 |
| Limpeza / poda / faixa | 6.964 | 18.619 | 57.699 | 83.282 |
| Inspeção | 17.475 | 45.114 | 146.257 | 208.846 |
| Outros | 1.905 | 3.560 | 8.538 | 14.003 |

Mesmas OS (manutenção + limpeza + inspeção) pela classe anterior do vão (linha) e pela nova (coluna) — a OS passa a contar na coluna:

| GIS \ ARGOS | T1 | T2 | T3 |
|---|---:|---:|---:|
| T1 | 17.576 | 31.940 | 27.252 |
| T2 | 32.307 | 34.792 | 35.806 |
| T3 | 32.715 | 54.024 | 244.531 |
| vazio | 0 | 78 | 1.605 |

Onde consultar: `os_reclass.sqlite` (tabela `os`: `num`, `grupo`, `trecho`, `classe`, `classe_gis`, `dist_m`, `motivo`) e `os_reclass.json` (resumo por alimentador × classe × grupo, por trecho, e a lista OS → trecho/classe).

## 8. Como reproduzir

```
cd gis\reclass
py -3 -X utf8 gera_reclass.py                     # tudo (~5 min)
py -3 -X utf8 gera_reclass.py --als LD01010153    # só alguns alimentadores
py -3 -X utf8 gera_reclass.py --param KM_RURAL_MIN=20 --param TRONCO_LOCAL_T1=1   # testar outra resposta das dúvidas
```

Parâmetros usados: `NO_M=0.5`, `EMENDA_M=25.0`, `ILHA_M=2000.0`, `KM_URB_MIN=0.3`, `KM_RURAL_MIN=5.0`, `LOOK_VAOS=3`, `LOOK_M=300.0`, `OS_RAIO_M=200.0`, `CELULA_MUN_M=100.0`, `TOL_DESENHO_M=15.0`, `TRONCO_LOCAL_T1=False`, `RAIZ_SE_ALERTA_M=2000.0`.
