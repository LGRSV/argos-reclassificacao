# Erros de cadastro da MT para o GIS — resumo

Gerado em 2026-11-28 por `gis/erros_cadastro/gera_lista_gis.py` a partir da base do Rede Sentinela de 20/10/2026 (grafo verdadeiro: vértice idêntico + jumper, NA solta o vão que secciona). A lista completa fica só no PC (`_entregas/erros_cadastro_GIS_<data>.xlsx`), fora do repositório.

| item | problema | itens | km afetado |
|---|---|---:|---:|
| 1 | Chave NA no caminho do próprio alimentador (isola trecho do DJ) | 4 | 1460.1 |
| 1b | Chave NA com os dois lados do mesmo alimentador (laço interno; conferir estado normal) | 2862 |  |
| 2 | Alimentador com disjuntor MT e sem nenhum vão MT | 1 |  |
| 3 | Vão MT sem TIPO_TRECHO (sem bloco) | 2786 |  |
| 4 | Jumper MT com uma ponta solta (não encosta em vão) | 744 |  |
| 5 | Trecho desligado do DJ: 0,5 a 5 m (falta jumper ou vértice) | 46 | 3079.4 |
| 5 | Trecho desligado do DJ: 5 a 50 m (buraco no cadastro) | 2 | 841.7 |
| 5 | Trecho desligado do DJ: < 0,5 m (derivação no meio do vão ou falta vértice) | 4 | 817.8 |
| 5 | Trecho desligado do DJ: > 50 m | 9 | 998.8 |
| 6 | Vão MT com mais de 1 km | 47 |  |
| 7 | Ponta do vão a mais de 5 m do poste do cadastro | 45 |  |

## Exemplos (até 5 por item)

**Item 1 — Chave NA no caminho do próprio alimentador (isola trecho do DJ)**

- 0338084094 · LD01066094 · -11.881093, -48.561869 · FU NA; vão 2531683; isola 1399.47 km do mesmo alimentador
- 8821609001 · AL04072001 · -10.716009, -48.385985 · CF NA; vão 2941883; isola 52.43 km do mesmo alimentador
- 0320929001 · AL03101271 · -10.259597, -48.445992 · FU NA; vão 2683198; isola 8.15 km do mesmo alimentador
- 8800122003 · AL04113003 · -11.712702, -49.056903 · CF NA; vão 2573705; isola 0.04 km do mesmo alimentador

**Item 1b — Chave NA com os dois lados do mesmo alimentador (laço interno; conferir estado normal)**

- 3100012037 · AL01001037 · -11.305745, -48.938477 · FU NA; vão 3584561
- 8033639037 · AL01001037 · -11.304784, -48.941584 · CF NA; vão 3658197
- 8800037037 · AL01001037 · -11.304241, -48.943705 · CF NA; vão 54808635
- 0300010037 · AL01001037 · -11.306208, -48.938367 · FU NA; vão 2625504
- 8855788037 · AL01001037 · -11.306452, -48.94638 · CF NA; vão 3591345

**Item 2 — Alimentador com disjuntor MT e sem nenhum vão MT**

-  · LD03010153 · nan, nan · achado da auditoria de topologia no GIS de 27/11; não existe no Sentinela de 20/10

**Item 3 — Vão MT sem TIPO_TRECHO (sem bloco)**

- 24547957 · AL01001037 · -11.306377, -48.946728 · 15.4 m
- 24584639 · AL01002091 · -11.569462, -47.165834 · 14.9 m
- 49681566 · AL01003036 · -12.468824, -49.108412 · 16.5 m
- 49681573 · AL01003036 · -12.469341, -49.103457 · 26.3 m
- 54279235 · AL01003036 · -12.470906, -49.1055 · 11.8 m

**Item 4 — Jumper MT com uma ponta solta (não encosta em vão)**

- 12159902 · AL01003036 · -12.365541, -49.258774 · comprimento 4,65999984741211 m
- 12161346 · AL01003036 · -12.398148, -49.458445 · comprimento 3,78999996185303 m
- 12161374 · AL01003036 · -12.333448, -49.450811 · comprimento 4,15000009536743 m
- 12161283 · AL01003036 · -12.313288, -49.389564 · comprimento 3,60999989509583 m
- 12079428 · AL01003036 · -12.398865, -49.078363 · comprimento 2,0699999332428 m

**Item 5 — Trecho desligado do DJ**

- 2668812 · LD02003036 · -12.484592, -49.126796 · 12978 vãos; vão mais perto do resto: 2704646 a 3.44 m
- 2830311 · LD01051035 · -10.762772, -48.104047 · 7792 vãos; vão mais perto do resto: 2799186 a 1.64 m
- 3203910 · LD02036052 · -12.178616, -49.762562 · 7165 vãos; vão mais perto do resto: 3169463 a 7.04 m
- 2834067 · LD02072001 · -11.4073, -48.174909 · 6803 vãos; vão mais perto do resto: 2835737 a 0.00 m
- 2750935 · LD02010004 · -6.83675, -47.972128 · 5460 vãos; vão mais perto do resto: 2519334 a 3.76 m

**Item 6 — Vão MT com mais de 1 km**

- 2971059 · AL01003036 · -12.439154, -49.367147 · 2001 m
- 3262578 · AL01007055 · -8.815493, -49.572293 · 1056 m
- 2639760 · AL01008032 · -12.820237, -49.925577 · 1228 m
- 3541674 · AL01008032 · -12.822601, -49.915147 · 1540 m
- 3489740 · AL01008032 · -12.821836, -49.926071 · 1188 m

**Item 7 — Ponta do vão a mais de 5 m do poste do cadastro**

- 3652656 · AL01102271 · -10.274566, -48.599531 · poste 30479121 a 126261.0 m
- 3647833 · AL01102271 · -10.27433, -48.600582 · poste 30479121 a 126170.3 m
- 3650779 · AL01102271 · -10.137344, -48.726781 · poste 30599135 a 527634.5 m
- 3651762 · AL03040003 · -11.760445, -49.069975 · poste 30792573 a 125367.9 m
- 3651485 · AL03040003 · -11.760399, -49.069611 · poste 30792573 a 125380.3 m

