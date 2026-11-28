# Relatório antes × depois — reclassificação ARGOS v2

> Gerado em 2026-11-27 19:57 por `gera_reclass_v2.py` + `relatorio_v2.py`, seguindo `REGRAS_RECLASSIFICACAO_ARGOS.md`. "Antes" = ARGOS 2.0 (site atual, T1 unificado); "depois" = v2 (T1 intermunicipal).

## 1. Km por classe (322 alimentadores com página no ARGOS)

| Classe | Antes (km) | Depois (km) | Diferença (km) | % da rede depois |
|---|---:|---:|---:|---:|
| T1 | 7.123 | 8.753 | 1.630 | 9,3% |
| T2 | 12.888 | 10.862 | -2.026 | 11,5% |
| T3 | 74.144 | 74.541 | 396,6 | 79,2% |
| Total | 94.155 | 94.155 | -0,0 | 100% |

Matriz de mudança (km de rede, vão a vão):

| Antes → depois | km | vãos |
|---|---:|---:|
| T1 → T1 | 3.708 | 59.422 |
| T1 → T2 | 3.136 | 74.734 |
| T1 → T3 | 278,9 | 10.231 |
| T2 → T1 | 5.044 | 68.210 |
| T2 → T2 | 7.726 | 104.693 |
| T2 → T3 | 117,7 | 2.452 |
| T3 → T3 | 74.144 | 889.301 |

Trechos: 71.127 antes → 71.886 depois (T1 112, 0 novos, T2 1.273, 538 novos, T3 70.501, 483 novos).

## 2. Validação

| Métrica | Resultado |
|---|---|
| Conservação de km e vãos por alimentador | ok nos 322 |
| Erros de coerência (vão sem classe, T1 em T3, T3 antigo mudou, T1 desconectado, nome repetido) | nenhum |
| Vãos com classe e trecho | 1.209.043 de 1.209.043 |
| T2 que não começa em DJ/religador | 0 |
| T3 novo que não começa em faca | 0 |
| SE na divisa (DJ tratado como do município vizinho) | nenhum caso nesta base |
| Vãos sem topologia (fora da árvore do DJ) | 0 (classe herdada) |
| Alimentadores só no GIS, fora desta versão | GG01116257, LD01104052, LD01926241, PS01112193, PS01251118 |

## 3. T1 intermunicipal

- Alimentadores **com T1**: 112 de 322; **sem T1** (todo dentro de um município, ou só cruzam divisa dentro de T3): 210.
- Palmas (município do DJ = 1721000): 43 alimentadores, 3 com T1.

| Âncora | Situação | Caminho | Quantidade |
|---|---|---|---:|
| divisa | descartada | atrás de fusível | 1.077 |
| divisa | usada | livre | 395 |
| sede | usada | atrás de fusível | 12 |
| sede | usada | livre | 101 |

Divisas descartadas (só cruzadas dentro de T3): 12.044 km de rede no município de chegada, que ficam T3 (Dúvida 1).

Sedes alcançadas só atrás de fusível (o T1 vai até o fusível; o resto é T3):

| Alimentador | Sede | Área urbana | Fusível onde o T1 para | km do DJ até a sede |
|---|---|---|---|---:|
| LD01100001 | Palmas | PALMAS | T3-FB | 15,1 |
| LD01105019 | Babaçulândia | BABACULANDIA | T3-LL | 84,5 |
| LD02014045 | Sampaio | SAMPAIO | T3-N | 16,5 |
| LD02020023 | Brasilândia do Tocantins | BRASILANDIA DO TOCANTINS | T3-LB | 40,9 |
| LD02025012 | Pium | PIUM | T3-BB | 14,2 |
| LD02059122 | Santa Tereza do Tocantins | SANTA TEREZA DO TOCANTINS | T3-AJN | 70,6 |
| LD02110005 | Novo Alegre | NOVO ALEGRE | T3-FE | 52,3 |
| LD03005098 | Luzinópolis | LUZINOPOLIS | T3-PR | 54,5 |
| LD03014045 | Carrasco Bonito | CARRASCO BONITO | T3-PM | 28,9 |
| LD03105019 | Goiatins | GOIATINS | T3-OT | 76,2 |
| LD04062013 | Monte Santo do Tocantins | MONTE SANTO DO TOCANTINS | T3-FG | 23,6 |
| LD05050008 | Lajeado | LAJEADO | T3-NZ | 48,6 |

## 4. Chaves faca (T3 novo)

| Situação da faca (88/80/90 fechada) | Quantidade |
|---|---:|
| abre T3 (cabeça de derivação) | 483 |
| derivação, mas do lado maior (linha principal) | 621 |
| em série na linha (seccionamento) | 803 |
| religador depois (seccionamento) | 1.128 |
| no caminho do T1 novo | 1.592 |
| já dentro de T3 | 1.847 |
| sem rede T1/T2 depois | 0 |

Rede que virou T3 pelas facas: 396,6 km (12.683 vãos).

## 5. Alimentadores que mais mudaram

| Alimentador | SE | km total | km que mudou de classe | T1 antes → depois | T2 antes → depois | T3 antes → depois |
|---|---|---:|---:|---|---|---|
| LD03046026 | UHE ISAMU IKEDA | 3.096 | 407,6 | 34,2 → 437,4 | 631,0 → 224,7 | 2.431 → 2.434 |
| LD02424015 |  | 1.673 | 363,4 | 103,8 → 307,2 | 1.240 → 1.037 | 328,7 → 328,7 |
| LD01414015 |  | 563,6 | 249,8 | 210,1 → 138,2 | 338,5 → 410,4 | 15,0 → 15,0 |
| LD02072001 | SE PORTO NACIONAL | 1.881 | 222,0 | 106,9 → 325,1 | 316,3 → 96,5 | 1.457 → 1.459 |
| LD02059122 | SE PALMAS II | 2.138 | 174,6 | 18,7 → 191,9 | 373,7 → 200,5 | 1.746 → 1.746 |
| LD01025012 | SE CRISTALÂNDIA | 1.231 | 172,4 | 46,6 → 197,3 | 212,9 → 62,2 | 972,0 → 972,0 |
| LD03010004 | SE ARAGUAÍNA I | 2.299 | 162,2 | 56,9 → 215,7 | 364,8 → 205,2 | 1.878 → 1.878 |
| LD04002091 | SE ALMAS | 1.418 | 158,1 | 86,1 → 215,1 | 253,2 → 103,1 | 1.078 → 1.100 |
| LD05062013 | SE PARAÍSO I | 880,3 | 158,0 | 35,4 → 186,1 | 178,5 → 22,2 | 666,4 → 672,0 |
| LD02110005 | SE ARRAIAS II | 1.585 | 148,5 | 52,6 → 201,1 | 190,4 → 41,9 | 1.342 → 1.342 |
| AL01102271 | SE LUZIMANGUES INDUSTRIAL | 384,4 | 135,8 | 143,7 → 65,2 | 172,1 → 250,6 | 68,7 → 68,7 |
| LD02010153 | SE BERNARDO SAYÃO | 1.259 | 131,0 | 39,6 → 170,5 | 200,3 → 69,3 | 1.019 → 1.019 |
| LD03105019 | SE BIELÂNDIA | 1.597 | 129,0 | 53,1 → 161,4 | 171,9 → 62,4 | 1.372 → 1.374 |
| LD02050008 | SE MIRANORTE | 2.005 | 126,5 | 94,9 → 125,0 | 183,7 → 151,8 | 1.727 → 1.729 |
| LD02010004 | SE ARAGUAÍNA I | 1.279 | 123,7 | 57,0 → 176,9 | 241,0 → 120,0 | 980,7 → 981,8 |
| LD01065015 | SE PEDRO AFONSO | 2.758 | 121,1 | 62,9 → 177,6 | 304,7 → 188,6 | 2.391 → 2.392 |
| LD01095030 | SE XAMBIOÁ II | 924,6 | 120,8 | 25,2 → 144,7 | 204,8 → 85,0 | 694,6 → 694,9 |
| LD01059122 | SE PALMAS II | 1.653 | 117,6 | 102,5 → 198,8 | 283,7 → 171,7 | 1.267 → 1.282 |
| LD02020023 | SE COLINAS | 1.632 | 110,0 | 45,5 → 152,4 | 174,2 → 67,3 | 1.413 → 1.413 |
| LD02003036 | SE ALVORADA | 1.428 | 108,2 | 61,0 → 167,0 | 176,2 → 68,4 | 1.190 → 1.192 |

## 6. Exemplos concretos (alimentadores de conferência)

- **LD01065015** (SE PEDRO AFONSO, 2.758 km): T1 62,9 → 177,6 km, T2 304,7 → 188,6 km, T3 2.391 → 2.392 km. Âncoras usadas: sede Santa Maria do Tocantins (km 57,8), sede Centenário (km 124,0), sede Recursolândia (km 142,4), divisa Bom Jesus do Tocantins (km 2,6), divisa Santa Maria do Tocantins (km 24,7), divisa Santa Maria do Tocantins (km 27,5) e mais 5.
  - `T1` 177,6 km desde DJ LD01065015 (de T1 59,7, T2-L 24,8, T2-J 22,7); `T2-A` 13,1 km desde 7900171018 (de T2-A 13,1); `T2-B` 35,6 km desde 7900371104 (de T2-B 35,6); `T2-C` 0,6 km desde 7925621104 (de T2-C 0,6); `T2-D` 14,7 km desde 7925622104 (de T2-D 14,7); `T2-F` 44,2 km desde 7925730078 (de T2-F 44,2); `T2-G` 28,9 km desde 7931219078 (de T2-G 28,9); `T2-I` 0,0 km desde 7949652078 (de T2-I 0,0); ….
- **LD02059122** (SE PALMAS II, 2.138 km): T1 18,7 → 191,9 km, T2 373,7 → 200,5 km, T3 1.746 → 1.746 km. Âncoras usadas: sede Santa Tereza do Tocantins (km 70,6, até o T3-AJN), sede Lagoa do Tocantins (km 107,1), divisa Aparecida do Rio Negro (km 39,2), divisa Santa Tereza do Tocantins (km 67,8), divisa Palmas (km 72,7), divisa Palmas (km 72,8) e mais 5.
  - `T1` 191,9 km desde DJ LD02059122 (de T2-A 32,3, T2-G 32,0, T1 18,0); `T2-A` 5,3 km desde 7920335122 (de T2-A 5,3); `T2-B` 4,5 km desde 7937535059 (de T2-B 4,5); `T2-C` 3,2 km desde 7955910059 (de T2-C 3,2); `T2-D` 2,1 km desde 7923925059 (de T2-D 2,1); `T2-E` 0,6 km desde 7931689100 (de T2-E 0,6); `T2-F` 1,1 km desde 7961675122 (de T2-F 1,1); `T2-G` 0,6 km desde 7925569059 (de T2-G 0,6); ….
- **AL01031076** (SE DUERÉ, 298,5 km): T1 22,6 → 16,9 km, T2 17,9 → 23,4 km, T3 258,1 → 258,3 km. Âncoras usadas: divisa Aliança do Tocantins (km 6,1), divisa Aliança do Tocantins (km 2,8), divisa Dueré (km 4,8), divisa Dueré (km 11,9).
  - `T1` 16,9 km desde DJ AL01031076 (de T1 13,7, T2-B 3,1); `T2-A` 0,7 km desde 7933637076 (de T2-A 0,7); `T2-B` 14,0 km desde 7955686076 (de T2-B 14,0); `T2-C` 0,9 km desde DJ AL01031076 (de T1 0,9) · novo; `T2-D` 7,8 km desde 7913662076 (de T1 7,8) · novo.
- **AL01003036** (SE ALVORADA, 546,2 km): T1 4,0 → 25,9 km, T2 50,9 → 25,5 km, T3 491,2 → 494,7 km. Âncoras usadas: divisa Figueirópolis (km 25,1).
  - `T1` 25,9 km desde DJ AL01003036 (de T2-F 13,3, T2-G 9,1, T1 1,8); `T2-A` 3,9 km desde 7960790036 (de T2-A 3,9); `T2-B` 2,8 km desde 7951919036 (de T2-B 2,8); `T2-C` 2,5 km desde 7937111036 (de T2-C 2,5); `T2-D` 0,2 km desde 7930524036 (de T2-D 0,2); `T2-E` 5,9 km desde 7900774036 (de T2-E 5,9); `T2-F` 0,4 km desde 7915026036 (de T2-F 0,4); `T2-G` 9,1 km desde 7937112036 (de T2-G 9,1); ….
- **AL01020023** (SE COLINAS, 116,6 km): T1 13,9 → 0,0 km, T2 10,1 → 18,9 km, T3 92,6 → 97,8 km. Sem âncora: sem T1.
  - `T2` 9,5 km desde 7929360023 (de T2 9,5); `T2-A` 0,6 km desde 7929033023 (de T2-A 0,6); `T2-B` 5,9 km desde DJ AL01020023 (de T1 5,9) · novo; `T2-C` 2,9 km desde 7925729023 (de T1 2,9) · novo.
- **AL01099059** (SE TAQUARALTO II, 82,5 km): T1 12,8 → 0,0 km, T2 11,6 → 19,6 km, T3 58,2 → 62,9 km. Sem âncora: sem T1.
  - `T2-A` 2,8 km desde 7933766059 (de T2-A 2,8); `T2-B` 5,3 km desde 7937505059 (de T2-B 5,3); `T2-C` 3,0 km desde 7933797059 (de T2-C 3,0); `T2-D` 5,2 km desde DJ AL01099059 (de T1 5,2) · novo; `T2-E` 3,3 km desde 7900356059 (de T1 3,3) · novo.
- **AL04060122** (SE PALMAS IV, 25,4 km): T1 10,5 → 0,0 km, T2 0,0 → 7,9 km, T3 14,9 → 17,6 km. Sem âncora: sem T1.
  - `T2-A` 4,8 km desde DJ AL04060122 (de T1 4,8) · novo; `T2-B` 3,1 km desde 7931616122 (de T1 3,1) · novo.
- **AL01042078** (SE ITACAJÁ, 611,4 km): T1 18,1 → 1,9 km, T2 55,2 → 70,9 km, T3 538,1 → 538,6 km. Âncoras usadas: divisa Goiatins (km 1,8).
  - `T1` 1,9 km desde DJ AL01042078 (de T1 1,9); `T2-A` 12,4 km desde 7957441077 (de T2-A 12,4); `T2-B` 15,1 km desde 7941432077 (de T2-B 15,1); `T2-C` 27,2 km desde 7934849077 (de T2-C 27,2); `T2-D` 4,4 km desde DJ AL01042078 (de T1 4,4) · novo; `T2-E` 11,7 km desde 7900469078 (de T1 11,7) · novo.
- **LD03010004** (SE ARAGUAÍNA I, 2.299 km): T1 56,9 → 215,7 km, T2 364,8 → 205,2 km, T3 1.878 → 1.878 km. Âncoras usadas: sede Carmolândia (km 30,3), sede Aragominas (km 33,6), sede Santa Fé do Araguaia (km 53,2), divisa Carmolândia (km 18,4), divisa Aragominas (km 23,6), divisa Araguaína (km 23,8) e mais 11.
  - `T1` 215,7 km desde DJ LD03010004 (de T1 55,6, T2-L 30,9, T2-K 28,7); `T2-A` 6,9 km desde 7913317004 (de T2-A 6,9); `T2-B` 2,1 km desde 7903690004 (de T2-B 2,1); `T2-C` 2,5 km desde 7930281056 (de T2-C 2,5); `T2-D` 1,9 km desde 79157067 (de T2-D 1,9); `T2-E` 0,2 km desde 7925880056 (de T2-E 0,2); `T2-F` 26,2 km desde 7900558159 (de T2-F 26,2); `T2-G` 5,3 km desde 7925150058 (de T2-G 5,3); ….
- **AL01005098** (SE ANANÁS, 269,4 km): T1 17,4 → 29,4 km, T2 21,9 → 6,1 km, T3 230,1 → 233,9 km. Âncoras usadas: divisa Riachinho (km 9,7), divisa Angico (km 28,6).
  - `T1` 29,4 km desde DJ AL01005098 (de T2-A 13,0, T1 10,1, T2-C 6,3); `T2-A` 1,1 km desde 7900052124 (de T2-A 1,1); `T2-B` 0,4 km desde 7930920247 (de T2-B 0,4); `T2-C` 1,2 km desde 7930909247 (de T2-C 1,2); `T2-D` 0,9 km desde DJ AL01005098 (de T1 0,9) · novo; `T2-E` 2,5 km desde 7958332098 (de T1 2,5) · novo.
- **AL01016065** (SE AXIXÁ, 276,1 km): T1 16,7 → 21,5 km, T2 9,3 → 2,4 km, T3 250,1 → 252,2 km. Âncoras usadas: divisa Sítio Novo do Tocantins (km 14,0), divisa Itaguatins (km 20,6).
  - `T1` 21,5 km desde DJ AL01016065 (de T1 12,8, T2-B 8,7); `T2-A` 0,0 km desde 7965194065 (de T2-A 0,0); `T2-B` 0,6 km desde 7958346065 (de T2-B 0,6); `T2-C` 1,8 km desde DJ AL01016065 (de T1 1,8) · novo.
- **AL01035052** (SE COBRAPE, 109,2 km): T1 10,7 → 7,3 km, T2 0,0 → 3,4 km, T3 98,5 → 98,5 km. Âncoras usadas: divisa Lagoa da Confusão (km 7,3).
  - `T1` 7,3 km desde DJ AL01035052 (de T1 7,3); `T2-A` 3,4 km desde DJ AL01035052 (de T1 3,4) · novo.
- **AL01001037** (SE ALIANÇA, 13,3 km): T1 5,8 → 0,0 km, T2 0,0 → 5,8 km, T3 7,4 → 7,4 km. Sem âncora: sem T1.
  - `T2-A` 3,3 km desde DJ AL01001037 (de T1 3,3) · novo; `T2-B` 2,5 km desde 7933639037 (de T1 2,5) · novo.

## 7. OS na classificação nova

Total de OS (índice + OS do site): 566.637.

| Método de ligação | OS | % |
|---|---:|---:|
| perto | 164.511 | 29,0% |
| poste | 157.692 | 27,8% |
| chave | 132.681 | 23,4% |
| sem_al_site | 44.062 | 7,8% |
| sem | 38.258 | 6,8% |
| perto_longe | 21.358 | 3,8% |
| poste_site | 4.043 | 0,7% |
| vaos_site | 4.032 | 0,7% |

| Categoria | OS | com classe nova | mudaram de classe | T1→T2 | T2→T1 | T1/T2→T3 (faca) |
|---|---:|---:|---:|---:|---:|---:|
| manutencao | 231.819 | 205.995 | 60.612 | 23.741 | 31.484 | 5.387 |
| inspecao | 213.880 | 187.600 | 62.799 | 42.848 | 8.678 | 11.273 |
| limpeza_faixa | 84.451 | 77.651 | 24.766 | 17.750 | 2.900 | 4.116 |
| outros | 36.487 | 13.071 | 3.581 | 2.076 | 1.090 | 415 |

OS executadas de limpeza de faixa por classe (antes → depois):

| Classe | Antes | Depois |
|---|---:|---:|
| T1 | 21.851 | 4.710 |
| T2 | 7.674 | 21.089 |
| T3 | 37.449 | 41.175 |

Exemplos de OS que mudaram de classe:

| OS | Categoria | Serviço | Alimentador | Antes | Depois | Método |
|---|---|---|---|---|---|---|
| ETO-INGU01 000324/2026 | inspecao | INSP - VISUAL - MT | AL01003036 | T2-F | T1 | vaos_site |
| ETO-RD-GU 002513/2023 | limpeza_faixa | MC - LIMPEZA DE FAIXA RD | AL01003036 | T2-F | T1 | vaos_site |
| ETO-RD-GU 004094/2026 | manutencao | MC - ISOLADOR | AL01003036 | T2-G | T1 | poste_site |
| ETO-INGU01 001202/2022 | inspecao | INSP - INSPEÇÃO DETALHADA - RD | AL01031076 | T1 | T2-C | chave |
| ETO-MLGU01 000053/2026 | limpeza_faixa | MP - PENDENCIA DE FAIXA | AL01031076 | T2-B | T1 | poste |
| ETO-RD-GU 003798/2023 | manutencao | MC - ISOLADOR | AL01031076 | T2-B | T1 | poste |
| ETO-PDGU02 001176/2025 | inspecao | INSP - INSPEÇÃO PODA | AL01099059 | T1 | T2-D | chave |
| ETO-RD-PA 004688/2023 | limpeza_faixa | MC - PODA DE ÁRVORE | AL01099059 | T1 | T2-D | perto_longe |
| ETO-LVPA01 000690/2025 | manutencao | MC - CONEXÃO MT | AL01099059 | T1 | T2-D | poste |
| ETO-INGR01 000126/2026 | inspecao | INSP - VISUAL - MT | LD01065015 | T2-E | T1 | vaos_site |
| ETO-RD-GR 000082/2022 | limpeza_faixa | MC - LIMPEZA DE FAIXA RD | LD01065015 | T2-H | T1 | vaos_site |
| ETO-RD-GR 001488/2026 | manutencao | MC - CRUZETA | LD01065015 | T2-L | T1 | poste_site |
| ETO-INPA01 001805/2025 | inspecao | INSP - VISUAL - MT | LD02059122 | T2-A | T1 | vaos_site |
| ETO-RD-PA 003291/2022 | limpeza_faixa | MC - LIMPEZA DE FAIXA LD | LD02059122 | T2-P | T1 | vaos_site |
| ETO-RD-PA 001396/2026 | manutencao | MC - CRUZETA | LD02059122 | T2-A | T1 | poste_site |

Tabela completa: `os_reclass.sqlite` → `os` (uma linha por OS: alimentador, vão, trecho e classe antes/depois, método) e `os_trecho` (OS lineares de limpeza/inspeção do site: todos os trechos cobertos, em metros).

## 8. Conferência visual (mapa_conferencia.html, prints/)

13 alimentadores conferidos no Edge headless, antes e depois, mais 2 vistas de perto:

- **LD01065015** (intermunicipal longo, 2.758 km): o T1 segue a LD de Pedro Afonso até as entradas de Santa Maria, Centenário e Recursolândia e para no fusível antes de Itacajá; os ramais de religador que ficaram fora do caminho mantêm os nomes (T2-A…T2-P). De perto, o T1 é contínuo: os tocos de 1–2 vãos até os fusíveis entram no T1 (R1.6).
- **AL04060122 / AL01099059** (urbanos de Palmas): sem T1; o antigo T1 vira T2 aberto pelo DJ e pelos religadores do tronco. Atenção: no AL04060122 a faca 8806762122 abre o T3-AC (1,1 km) ao longo de uma avenida — é derivação pela regra, mas vale conferir em campo (Dúvida 2).
- **AL01031076** (religador no meio): o T1 passa o religador e vai até as divisas com Aliança (2,8 e 6,1 km); o resto do tronco vira T2-C/T2-D novos.
- **AL01003036**: o T1 vai do DJ (Alvorada) até a divisa de Figueirópolis passando por dois religadores; T2-G continua depois da divisa.
- **LD03010004**: o T1 liga Araguaína a Carmolândia, Aragominas, Santa Fé do Araguaia, Araguanã e Muricilândia; divisas só cruzadas em T3 ficam tracejadas (descartadas).

## 9. Arquivos

| Arquivo | Conteúdo |
|---|---|
| `REGRAS_RECLASSIFICACAO_ARGOS.md/.html` | regras, algoritmo, ligação de OS, métricas e dúvidas |
| `gera_reclass_v2.py` | gerador (só lê o site, o GIS e o índice) |
| `estado_reclass.txt` | rede do estado no formato do `site/dados/vizinhos/estado.txt` + 4ª coluna T3 |
| `trechos_reclass.json` | por alimentador: resumo, âncoras e trechos (classe, km, municípios, início, pai, de onde veio) |
| `os_reclass.sqlite` | tabelas `vao`, `trecho`, `os`, `os_trecho` |
| `mapa_conferencia.html` | mapa autônomo (Leaflet + satélite Esri) com os alimentadores de conferência |
| `prints/` | capturas do mapa conferidas no Edge |
