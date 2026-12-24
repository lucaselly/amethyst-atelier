# Projeto 2 — MPS e abastecimento da rede: metodologia

**Status:** implementado e validado (suíte `tests/test_mps_*.py`; CLI persiste planos em `data/amethyst.db`) · **Data:** 2026-12-24
**Base de referência:** `data/amethyst.db` (seed `20270101`, inspecionada) + `data/gerado/lote_lancamento.csv`
**Alvo:** coleção 9 (Verão 2027), `data_lancamento` 2026-09-01, 492 SKUs, 5 lojas
**Regras duras de origem:** doc 00 §4 (D-7, cobertura 4 sem., lead 2 d.u., 16 h-op./dia), §6 (horizonte 26 sem.,
cenários), §10 (remanejamento), §14 (KPIs); doc 01 §4 (tabelas MPS); doc 02 (sequenciamento); doc 08 §6.3/6.4
(contrato do lote do Projeto 1).

> **Achados que corrigem premissa do doc 00 §6:**
> 1. O gargalo agregado da base é **Montagem** (14.777 pares/sem, s/ fixo), **não Costura** (20.534).
> 2. O lote de lançamento (82.904 pares) é dominado pelo piso de exposição → o plano mantém
>    **~78,6 mil pares (~95 semanas de cobertura)** na rede contra meta de 4 (doc 00 §15). Excesso
>    estrutural, não defeito de método (risco 1, §7).

---

## 1. Contexto

O MPS (Projeto 2) recebe a previsão do Projeto 1 (`previsoes` + `lote_lancamento`) e produz:

- plano de **produção** (lote de lançamento + 6 ondas de reposição) em buckets semanais;
- visão **carga × capacidade** por setor com alertas de gargalo;
- plano de **abastecimento da rede** (PAB por loja, expedições CD → loja);
- **sinais** de remanejamento entre lojas (execução = Projeto 4, doc 00 §10);
- `necessidades_producao` para o sequenciamento (doc 02).

**Escopo (decisão a):** horizonte **26 semanas** (0–25) em buckets semanais; semana 0 = semana do lançamento.
**Unidade de planejamento = SKU nacional por onda** (1 OP por SKU); o split por loja é feito só para
logística (expedições CD) e KPIs (PAB por loja).

**Fora do escopo (fronteira com doc 02):** blocos de corte, trocas de material/cor, carona, talões/bundles
(6/12 pares) — tudo isso pertence ao sequenciador. O MPS entrega quantidade + `data_necessidade` +
`prioridade` por SKU; a grade de tamanhos (Projeto 1) é materializada em `op_tamanhos` na liberação.

---

## 2. Entradas (tabelas/colunas reais — inspecionadas)

| Origem | Conteúdo (medido) | Uso no MPS |
|---|---|---|
| `colecoes` | `id`, `data_lancamento` (coleção 9: **2026-09-01**) | calendário, D-7 |
| `referencias`/`skus` | **492 SKUs** da coleção 9 (via `colecao_id`) | grade de planejamento |
| `previsoes` | 78.720 linhas = 492 SKUs × 5 lojas × 16 sem (0–15) × 2 cenários (`base`, `+10`); `quantidade_prevista` | demanda 0–15 |
| `lote_lancamento.csv` | 2.460 linhas (sku × loja); colunas `sku_id, loja_id, quantidade_4_semanas, minimo_exibicao, lote_lancamento, data_necessidade`; **82.904 pares**; `data_necessidade` = 2026-08-25 (D-7) | lote de lançamento (contrato do Projeto 1) |
| `parametros_estoque` | 6.168 linhas por local; **`local_id` = `lojas.id` (verificado contra o gerador, seed 20270101)**; por variante; `cobertura_alvo_semanas` = 4 | pisos `N_exp`/`N_seg` |
| `lojas` | `lead_time_cd_dias_uteis`: LRS 1 · LPR 2 · LSP 2 · LRJ 3 · LCE 4 | back-scheduling CD → loja |
| `recursos_produtivos` | 53 recursos: Corte 8 · Costura 20 · Pré-montagem 7 · Montagem 8 · Acabamento 6 · Embalagem/Expedição 4 | capacidade |
| `tempos_padrao` | `minutos_por_par`, `tempo_fixo_min` por categoria × setor | carga |
| `matriz_transferencia` | 20 linhas; **todas lead 2 d.u. / R$ 25 (fallback)** | custo/prazo do sinal de remanejamento |
| `equipamentos` | 27 equipamentos (`capacidade_*_pares_h`) | v2 (não usado na v1) |
| `gerar_demanda_historica(seed, somente_historicas=False)` | "real" gerado da coleção 9 (âncora, doc 08 §5.4) | backtest semanas 0–15 |

**Ausentes da base (gaps, marcados):**

- `parametros_producao` (lote mínimo/múltiplo — doc 01 §2): não existe → v1: OP = quantidade inteira prevista.
- `mps_*` e `necessidades_producao` (doc 01 §4): a criar (DDL em §8).
- `ordens_producao` (doc 01 §6): ainda não está no `SCHEMA` de `banco.py` — materialização é de outro
  projeto; o MPS v1 consome/gera `necessidades_producao`.

**Fórmula do lote confirmada no DB (2.460/2.460):** `lote(sku, loja) = N_exp(sku, loja) + q̂(0..3)`.
Escala medida: `N_exp` 19–44 pares (média 32,0) · `N_seg` 34–83 (média 55,2) · lote 20–47 (média 33,7) ·
lote/`N_exp` 1,00–1,21. Totais nacionais: `N_exp` **78.625** pares · `N_seg` **135.794** pares.

---

## 3. Metodologia

### 3.1 Calendário e convenções

- Dias úteis seg–sex (sem feriados na base — risco 6); 16 h-op./dia/recurso (doc 00 §4) →
  **4.800 min/sem/recurso**.
- **Semana 0** = semana do lançamento: inicia **2026-08-31** (seg); semana `w` inicia
  `2026-08-31 + 7w` dias. D-7 = **2026-08-25** (7 dias corridos antes do lançamento, 2026-09-01).
- Expedições CD (fim = D-7 − lead da loja, em d.u.): LCE 2026-08-19 (sem −2) · LRJ 2026-08-20 (−2) ·
  LPR/LSP 2026-08-21 (−2) · LRS 2026-08-24 (sem −1).
- **Consequência (back-scheduling):** toda produção do lote deve **sair da fábrica até a semana −3**
  (semana de 2026-08-10), para caber nas expedições das semanas −2/−1.
- **Pipeline de produção = 1 semana** (saída = entrada em corte + 1). O lead real de 2 d.u. (doc 00 §4)
  cabe dentro da semana de corte; o bucket de 1 semana é o arredondamento conservador de nível MPS
  (fila de setores + liberação para o CD). O lead exato de 2 d.u. segue sendo tratado no sequenciador.

### 3.2 Demanda de 26 semanas (regra semanas 16–25, decisão b)

- Semanas 0–15: `previsoes` cenário `base`, agregada por SKU nacional (492 × 16).
- Semanas 16–25: **cauda plana `q̂(15)`** por SKU (o horizonte do Projeto 1 é 16 — doc 08 risco 7).
  Sensibilidade: cauda com meia-vida de 4 semanas.
- Medido: 0–15 = **15.683** pares · 16–25 = **5.110** · total 26 sem = **20.793**
  (meia-vida 4: total 17.906).
- Por loja (0–25, previsto): LRS 6.192 · LPR 5.881 · LSP 1.536 · LRJ 776 · LCE 6.408.

### 3.3 Lote de lançamento (contrato do Projeto 1 — entrada, não recalculado)

- **82.904 pares** nacionais · 492 OPs (1 por SKU) · `data_necessidade` 2026-08-25 (D-7).
- Por loja: LRS 17.090 · LPR 16.844 · LSP 16.128 · LRJ 15.782 · LCE 17.060.
- PAB inicial (semana 0) = lote; cobertura D-7 garantida em 100% dos sku × loja (§6).

### 3.4 PAB nacional por SKU e ondas de reposição (regra A)

**Regra A (v1):** repor em janelas fixas até o **piso de exposição nacional** por SKU.

```text
ondas w0 ∈ {4, 8, 12, 16, 20, 24}   (janela de 4 semanas; última cobre 24..25)
W(s, w0)    = Σ_{w=w0..min(w0+3,25)} D(s, w)                    # demanda da janela
supr(s, w0) = max(0, W(s, w0) + N_exp_nac(s) − PAB(s, w0⁻))     # piso N_exp nacional
PAB(s, w)   = PAB(s, w−1) + supr(s, w)·1{w ∈ ondas} − D(s, w)
```

- `N_exp_nac(s) = Σ_lojas N_exp(s, loja)`; piso é **duro por SKU** (o split por loja é KPI, §3.7).
- OP de reposição = SKU com `supr > 0` (quantidade inteira, gap `parametros_producao`).
- Janela fixa de 4 semanas = cobertura-alvo (doc 00 §15); v1 não usa ROP dinâmico (decisão em aberto 4).

**Medido (base, cauda plana):** ondas em pares: 2.509 · 2.572 · 2.044 · 2.044 · 2.044 · 1.022 =
**12.235 pares**, 2.952 OPs (492 por onda — todo SKU repõe em toda onda).
**Produção total 26 sem = 82.904 + 12.235 = 95.139 pares** (3.444 OPs).
Entrada em corte da onda `w0` = semana `w0 − 1` (chega CD na semana `w0`, pipeline §3.1).

Opções comparadas: **regra B** (restaurar `N_seg` por onda) = 69.404 pares de reposição (5,7× a regra A)
→ rejeitada na v1 (decisão em aberto 3). Cauda meia-vida 4 → reposição 9.348 (−24%).

### 3.5 Nivelamento do lote (back-scheduling)

- Carga do lote por setor = `pares × min/par + OPs × fixo/OP` (mix 26 sem, §4):
  Corte 182.171 · Costura 402.344 · Pré 136.468 · **Montagem 225.270** · Acab 108.318 · Emb 73.852 (min).
- **L = ceil(carga_Montagem / (cap_Montagem × (1 − reserva))) = ceil(225.270 / 34.560) = 7**
  (reserva MTO 10%, §4). Lote em **L semanas de corte**: semanas `−(L+3)..−4`; saída `−(L+2)..−3`.
  L=6 inviável: 37.545 min/sem em Montagem = **108,6%** da capacidade c/ reserva.
- **Recomendado: L = 8** (uma semana de folga): corte **semanas −11..−4 (início 2026-06-15)**,
  saída semanas −10..−3; pico de Montagem 73,3% da cap / **81,5% c/ reserva** (sem alerta, §4.2).
- Data de corte do plano (L=8): **2026-06-15** (seg). Liberação das `necessidades_producao` deve
  precedê-la — parâmetro `folga_liberacao_semanas` = 1 (decisão em aberto 2).

### 3.6 Carga × capacidade e alertas

- Carga semanal por setor = Σ (pares entrando em corte na semana × min/par) + (OPs × fixo/OP),
  lote + ondas. Comparada com a capacidade da semana (c/ e s/ reserva MTO 10%).
- **Alerta** quando utilização da semana de pico **> 90% da capacidade com reserva** (parâmetro).
- Resultado base (L=8): nenhum alerta; pico geral na semana −11 (tabela §4.2). Em L=7 o único alerta é
  Montagem 93,1% (semana −10) — não Costura (66,5%).

### 3.7 Split por loja e PAB por loja (KPI)

- Ondas nacionais por SKU são abertas por loja pelos **maiores restos** sobre o mix m̂ do Projeto 1
  (doc 08 §6.1/6.2); a simulação desta metodologia usou o m̂ fixo (LRS 0,310 · LPR 0,258 · LSP 0,090 ·
  LRJ 0,041 · LCE 0,301) — o módulo usa o mix por semana da previsão.
- PAB loja: `lote(sku, loja) + Σ ondas abertas por loja − demanda loja` (semana a semana).
- KPIs por loja: semanas abaixo `N_exp`/`N_seg` (local), máx. deficiência de exibição, PAB final,
  demanda atendida. Resultados medidos em §6.

### 3.8 Site/CD (fluxo) — `fracao_site` (decisão e)

- **`fracao_site = 0` na v1** (parâmetro em `mps/config.py`): nenhum canal site nos dados do Projeto 1
  (gap 3 do doc 08); se o site vender na simulação (Projeto 3), o parâmetro é ajustado.
- Fluxo do lote (L=8, medido): saídas da produção nas semanas −10..−3 (8 × 10.363 pares = 82.904)
  acumulam no CD; expedições na semana −2: **65.814 pares** (lojas 2–5) e semana −1: **17.090** (LRS).
  **PAB site final = 0** (fluxo equilibrado); pico no CD = 82.904 pares (fim da semana −3).
- O site **não guarda estoque** de reposição na v1: as ondas entram na rede direto CD → loja.

### 3.9 Remanejamento (sinal) — `matriz_transferencia` (decisão f)

- O MPS **apenas sinaliza** (doc 00 §10, itens 2 e 5; a rotina semanal de execução = Projeto 4):
  1. cobertura projetada < piso (`N_exp` local) por loja/SKU/semana → flag `falta_loja`;
  2. rede toda descoberta (Σ lojas abaixo do piso) → flag `falta_rede` (= necessidade de produção/
     reposição fora das ondas).
- `matriz_transferencia` (doc 00 §10 a especifica com lead 1–3 d.u.; na base medida, 20 linhas todas
  em 2 d.u./R$ 25 — ver gap abaixo) entra **só como custo/prazo** do sinal,
  nunca como decisão de origem/destino.
- **Gap (medido):** a matriz gravada está toda em fallback (2 d.u./R$ 25) por mismatch de códigos
  (`lojas`: LRS… × chaves do gerador: RS…). O sinal funciona; o custo do sinal é impreciso (risco 4).

### 3.10 Fronteira com o sequenciamento (corte/talões) — decisão (d)

| MPS entrega | Sequenciador (doc 02) decide |
|---|---|
| `necessidades_producao`: quantidade, `data_necessidade` (CD), `prioridade` (1 = lote D-7; 2 = ondas, por semana) | blocos de corte por recurso, trocas de material/cor |
| nível de produção (L) e janelas de entrada/saída | carona (OPs no bloco aberto) e penalidade |
| carga prevista por setor/semana (alertas) | talões/bundles (6/12 pares), ordem de talões |
| — | grade de tamanhos → `op_tamanhos` na liberação (Projeto 1) |

O lead de 2 d.u. (doc 00 §4) é validado pelo sequenciador; o MPS usa o bucket de 1 semana (§3.1).

---

## 4. Capacidade e solver

### 4.1 Modelo de capacidade (v1)

- 16 h-op./dia × 5 dias = **4.800 min/sem/recurso**; capacidade do setor = recursos × 4.800.
- Minutos/par e fixo/OP ponderados pelo **mix de categoria da demanda de 26 sem** (medidos):

| Setor | Recursos | Cap (min/sem) | min/par | fixo/OP (min) | pares/sem (s/ fixo) |
|---|---:|---:|---:|---:|---:|
| Corte | 8 | 38.400 | 2,079 | 20 | 18.473 |
| Costura | 20 | 96.000 | 4,675 | 30 | 20.534 |
| Pré-montagem | 7 | 33.600 | 1,557 | 15 | 21.579 |
| **Montagem** | 8 | 38.400 | 2,599 | 20 | **14.777** ← gargalo agregado |
| Acabamento | 6 | 28.800 | 1,247 | 10 | 23.092 |
| Embalagem/Expedição | 4 | 19.200 | 0,831 | 10 | 23.092 |

- **Reserva MTO = 10%** da capacidade semanal de cada setor (parâmetro `reserva_mto_frac`, doc 00 §6 —
  valor/granularidade em decisão em aberto 1).
- Limites por equipamento (`equipamentos.capacidade_*_pares_h`) **não** entram na v1 (risco 9).

### 4.2 Carga × capacidade (base, medido)

| Setor | Carga total (min) | Pico L=7 (sem −10) | % cap | % c/ reserva | Pico L=8 (sem −11) | % cap | % c/ reserva |
|---|---:|---:|---:|---:|---:|---:|---:|
| Corte | 266.643 | 26.024 | 67,8 | 75,3 | 22.771 | 59,3 | 65,9 |
| Costura | 548.104 | 57.478 | 59,9 | 66,5 | 50.293 | 52,4 | 58,2 |
| Pré-montagem | 199.799 | 19.495 | 58,0 | 64,5 | 17.059 | 50,8 | 56,4 |
| **Montagem** | 316.104 | 32.181 | 83,8 | **93,1 (alerta)** | 28.159 | 73,3 | **81,5** |
| Acabamento | 153.098 | 15.474 | 53,7 | 59,7 | 13.540 | 47,0 | 52,2 |
| Embalagem/Expedição | 113.545 | 10.550 | 54,9 | 61,1 | 9.232 | 48,1 | 53,4 |

Utilização média (semanas 0..25, idêntica p/ L=7 e L=8): Corte 8,5 · Costura 5,8 · Pré 7,2 · Montagem
9,1 · Acab 6,0 · Emb 8,0 (% da capacidade).

### 4.3 Solver vs. heurística (decisão c)

- **v1 = heurística determinística** (a metodologia deste doc): buckets semanais + ondas fixas +
  nivelamento L + alertas. Se o lote não nivela dentro da janela (pico > 100% c/ reserva), o módulo
  **não inventa capacidade**: eleva `L` até viabilizar e emite alerta de gargalo com o setor/semana.
  Racional: o problema v1 é quase sempre viável (L≈8), o método é auditável linha a linha e não
  adiciona dependência.
- **v2 = CP-SAT** (extra `[solver]` já declarada no `pyproject`; mesmo motor do sequenciador, doc 02):
  time-indexed, objetivo lexicográfico:

```text
Índices: s ∈ SKUs(492) · t ∈ semanas(−11..25) · g ∈ setores(6)
Parâmetros: D_s,t; N_exp_s; C_g (c/ reserva); m_s,g (min/par p/ categoria de s); f_g (fixo/OP); lote_s
Variáveis: x_s,t ∈ ℤ₊ (pares de s entrando em corte na semana t); z_s,t ∈ {0,1} (OP de s em t);
           I_s,t (PAB ao fim da semana t); U_g (variável de nivelamento)
L: parâmetro (sugerido pela heurística v1 = 8); a v2 pode testar L ∈ {7,8,9} e escolher lexicograficamente
Restrições:
  1. I_s,t = I_s,t−1 + x_s,t−1 − D_s,t            (pipeline 1 sem, §3.1)
  2. Σ_{t∈[−(L+3)..−4]} x_s,t = lote_s  e  x_s,t = 0, t ≥ −3        (lote completo até a sem −3)
  3. para cada onda w0: e(s,w0) = max(0, W_s,w0 + N_exp_s − I_s,w0−1); x_s,w0−1 ≥ e(s,w0)
     (a entrada de corte da semana w0−1 atende a janela + piso; pode exceder)
  4. Σ_s x_s,t·m_s,g + Σ_s z_s,t·f_g ≤ C_g  ∀ g,t                   (capacidade)
  5. x_s,t ≤ M·z_s,t                                            (ligação OP/quantidade)
Objetivo (lexicográfico):
  (1) mín Σ_{s,t≥0} max(0, N_exp_s − I_s,t)   → cumprir D-7 e o piso (0 na base)
  (2) mín Σ_{s,t} max(0, −I_s,t)              → ruptura (0 na base)
  (3) mín Σ_g U_g  s.a. U_g ≥ carga_g,t        → nivelamento
```

  O CP-SAT da v2 **substitui** o nivelamento fixo (deixa o lote/ondas realocar semanas) e mantém as
  ondas como restrições de piso; a v1 é o caso especial com `x` concentrado em blocos uniformes.

---

## 5. Cenários (decisão g — medidos, base inspecionada)

| Cenário | Demanda 26 sem | Reposição | Produção | Pico c/ reserva (L=8) | Alerta |
|---|---:|---:|---:|---|---|
| **base** (cauda plana) | 20.793 | 12.235 | 95.139 | Montagem 81,5% (sem −11) | nenhum |
| `+10` **armazenado** (`previsoes.cenario='+10'`) | 21.241 (+2,2%) | 12.588 (+2,9%) | 95.492 | Montagem 81,5% (idem) | nenhum¹ |
| `+10` **real** (sensibilidade: 1,10× agregado 26 sem) | 22.872 | 13.886 (+13,5%) | 96.790 | —² | — |
| **Costura −15%** (cap 81.600 min/sem) | 20.793 | 12.235 | 95.139 | Costura 61,6% (L=8) / 70,4% (L=7) da cap reduzida | **não-binding** — gargalo segue Montagem |
| **Atraso N=1 sem** (lançamento +1; demanda imutável) | — | — | — | — | **547 pares** sem estoque na sem 0 (ruptura de exibição no lançamento, todas as lojas) |
| **Atraso N=2 sem** | — | — | — | — | **1.433 pares** sem estoque nas sem 0–1 |

¹ O `+10` armazenado é **fraco**: o Projeto 1 gera `floor(1,10×q̂ + 0,5)` por sku/semana e o arredondado
da abertura absorve o delta (363 de 492 SKUs com fator < 1,05; agregado 0–15 ≈ +2,9%). O MPS consome o
cenário **como está**; a sensibilidade "real" (+13,5% na reposição) dimensiona o efeito completo.
Limitação registrada (risco 3).
² A carga do lote é invariante aos cenários de demanda (o lote vem do contrato do Projeto 1); só as
ondas mudam. Em L=8 a folga (Montagem 81,5%) absorve o `+10` real: as ondas somam +1.651 pares
(≈ +4,3 mil min de Montagem em total, diluídos nas 6 semanas de entrada das ondas — ≈ 715 min/semana
de entrada, ~1,9% da capacidade de Montagem, dentro da folga do pico de 81,5%).

**Leitura:** o gargalo real é Montagem, com folga confortável em L=8; Costura −15% não muda o gargalo;
o risco de prazo é o **atraso de lançamento** (ruptura de exibição no D-7, quantificada acima) — o
KPI de prontidão D-7 (§6) é o guard.

---

## 6. KPIs e validação (decisão h)

### 6.1 KPIs do plano (doc 00 §14) — medidos, base, L=8

| KPI | Previsto (0–25) | Real (0–15, âncora) |
|---|---|---|
| Prontidão D-7 (lote ≥ `N_exp` por sku × loja) | **2.460/2.460 = 100%** · 0 pares de deficiência | (garantido na entrada) |
| Ruptura (PAB < 0, sku-loja-semanas) | **0 / 63.960 (0,00%)** | 139 / 39.360 (**0,35%**) — LRS 81 · LPR 58 |
| Abaixo piso `N_exp` (sku-loja-semanas) | 44.827 (70,1%) | 13.517 (34,3%) |
| Máx. deficiência de exibição (pares) | 12 | **69** (LRS) |
| Abaixo `N_seg` | 63.960 (100% — por desenho, regra A) | 39.360 (100%) |
| PAB final (pares) | **74.346** (LRS 14.691 · LPR 14.123 · LSP 15.698 · LRJ 15.504 · LCE 14.330) | 74.219 |
| Cobertura média (PAB médio / demanda média) | **95,2 semanas** (meta 4 — doc 00 §15) | 77,7 semanas |
| PAB nacional (fim sem 0 / 3 / 25) | 82.357 / 78.625 (= `N_exp`, por construção do lote = `N_exp` + `q(0..3)`) / 74.346 | — |
| Utilização média por setor (0..25, % cap) | Corte 8,5 · Costura 5,8 · Pré 7,2 · Montagem 9,1 · Acab 6,0 · Emb 8,0 | — |
| Pico c/ reserva (semana −11) | 65,9 / 58,2 / 56,4 / **81,5** / 52,2 / 53,4 | — |
| Excesso: produção / demanda 26 sem | **95.139 / 20.793 = 4,6×** (lote = 87% da produção) | — |

Leitura dos "abaixo `N_exp`": o piso é garantido **no lançamento** (100%) e **reposto em média a cada
onda** (PAB nacional ≈ 78,6 mil ≈ `N_exp` total, oscilando 74,3–82,4 mil entre ondas); entre ondas,
combinados sku × loja ficam abaixo do piso local por até 12 pares (previsto) / 69 pares
(real, LRS — demanda real concentrada). É KPI de monitoramento, não de aceite; o de aceite é ruptura.

### 6.2 Backtest (âncora — demanda real gerada, doc 08 §5.4)

- "Real" = `gerar_demanda_historica(20270101, somente_historicas=False)`, coleção 9, semanas 0–15:
  **15.810 pares** vs previsto 15.683 → **erro +0,8%**.
- O mesmo plano (lote + ondas do previsto) executado contra o real: ruptura 0,35%, máx. deficiência
  69 pares (LRS), PAB final 74.219 — dentro do comportamento do previsto (sem colapso).
- Por loja (real 0–15): demanda LRS 4.720 · LPR 3.989 · LSP 1.284 · LRJ 487 · LCE 5.330;
  déficits de exibição LRS 3.109 · LPR 3.453 · LSP 2.685 · LRJ 1.177 · LCE 3.093 sku-loja-semanas.
- **Limite:** é âncora do gerador (mesmo modelo que gerou a base), não validação estatística
  (limitação idêntica à do backtest do Projeto 1, doc 08 risco 1).

### 6.3 Critérios de aceite do módulo (propostos)

1. Prontidão D-7 = 100% (lote ≥ `N_exp` todo sku × loja) — invariante do contrato.
2. Base, 0–25: **zero rupturas** (PAB ≥ 0, todo sku-loja-semana).
3. Carga × capacidade: nenhum setor > 100% da capacidade (s/ reserva) em qualquer semana;
   alertas > 90% c/ reserva reportados.
4. Âncora: |real − previsto| 0–15 ≤ 2% (medido: +0,8%).
5. Determinismo: replay (2 execuções) → hashes idênticos das saídas.

---

## 7. Riscos e limitações

1. **Excesso estrutural de estoque (maior risco).** O plano mantém ~78,6 mil pares (≈ `N_exp` total)
   na rede durante as 26 semanas → cobertura média 95,2 semanas vs meta 4 (doc 00 §15); produção =
   4,6× a demanda, 87% vinda do lote D-7, que é dominado pelo piso de exposição (doc 08 §6.3, risco 8).
   É consequência direta dos parâmetros da base (`N_exp` 19–44 pares vs demanda esparsa), não do
   método. KPI "excesso" já exposto (§6.1); decisão de produto em aberto (item 3, §9).
2. **`N_seg` não mantido na v1 (regra A).** 100% das semanas ficam abaixo do mínimo de segurança;
   o piso duro é `N_exp`. A regra B (restaurar `N_seg`) multiplica a reposição por 5,7×
   (69.404 pares) — rejeitada na v1 (decisão em aberto 3).
3. **Cenário `+10` armazenado fraco** (arredondado do Projeto 1; agregado +2,2% vs +10% nominal).
   O MPS consome como está; sensibilidade "real" dimensionada (+13,5% na reposição).
4. **`matriz_transferencia` em fallback** (2 d.u./R$ 25 em todas as 20 linhas, mismatch de códigos
   RS × LRS) → custo do sinal de remanejamento impreciso até o gerador ser corrigido.
5. **Canal site ausente** (`fracao_site = 0`): se o site vender no Projeto 3, a previsão por loja
   estará inflada na mesma fração (doc 08 gap 3); parâmetro pronto para ajuste.
6. **Calendário sem feriados** e 16 h-op./dia como parâmetro único (doc 00 §4): picos de utilização
   podem variar com o calendário real; `calendario.py` já suporta feriados configuráveis.
7. **Cauda 16–25 plana** (`q̂(15)`): superestima demanda no fim do ciclo → super-reposição da cauda
   (sensibilidade meia-vida 4: reposição −24%, 9.348 pares). Horizonte 16 do Projeto 1 < 26 do MPS
   (doc 08 risco 7).
8. **PAB por loja é proxy:** ondas abertas por mix m̂ (maiores restos no módulo); a alocação exata
   sku × loja × semana de cada onda pode divergir alguns pares do split nacional.
9. **Capacidade por recurso × 16 h** ignora limites por equipamento (`capacidade_*_pares_h`) e paradas;
   v2 pode cruzar com `equipamentos`/`capacidade_setor` (doc 01 §4).
10. **Gap `parametros_producao`** (lote mínimo/múltiplo, doc 01 §2): OPs = quantidade inteira
    prevista; sem arredondado para múltiplos.

---

## 8. Recomendação para `@dev`

### 8.1 Estrutura do módulo (espelha `src/amethyst/previsao/`)

```text
src/amethyst/mps/
  __init__.py
  config.py      # dataclass MpsParams: seed, colecao_alvo, cenario, horizonte_semanas=26,
                 #   ondas=(4,8,12,16,20,24), cobertura_alvo_semanas=4, piso="N_exp"|"N_seg",
                 #   reserva_mto_frac=0.10, alerta_util=0.90, fracao_site=0.0,
                 #   cauda_16_25="plana"|"meia_vida_4", min_por_semana_recurso=4800,
                 #   L (None = calcular), folga_liberacao_semanas=1
  dados.py       # carga do SQLite (via oficial, doc 08 §9.1): previsoes, lote_lancamento,
                 #   parametros_estoque (local_id = lojas.id!), lojas, recursos_produtivos,
                 #   tempos_padrao, colecoes, matriz_transferencia; paridade c/ gerador testada
  calendario.py  # reusa amethyst.calendario: semana w (sem 0 = semana do lançamento, inicia
                 #   2026-08-31), D-7, fim de expedição por loja (lead d.u.)
  ondas.py       # PAB nacional por SKU + ondas (regra A/B, §3.4); supr, totais, série PAB
  nivelamento.py # L (§3.5), semanas de corte, carga × capacidade, picos, alertas
  lojas.py       # split das ondas por loja (maiores restos, m̂), PAB por loja, KPIs por loja
  site.py        # fluxo CD (§3.8): PAB site, pico, fracao_site
  sinais.py      # flags falta_loja / falta_rede (§3.9) c/ lead+custo de matriz_transferencia
  backtest.py    # âncora (§6.2): gerar_demanda_historica(somente_historicas=False), sem 0–15
  rodadas.py     # persistência (abaixo) + CSVs data/gerado/mps_*.csv; espelha previsao/rodadas.py
  cli.py         # python -m amethyst.mps.cli --seed 20270101 --colecao-alvo 9 --cenario base,+10
```

### 8.2 Novas tabelas (estender `SCHEMA` + `COLUNAS_TABELA` de `dados/banco.py`; **não tocar**
tabelas existentes; padrão de persistência `_inserir`/`_serializar` idem `previsao/rodadas.py`)

```sql
mps_planos (
    id INTEGER PRIMARY KEY, colecao_alvo_id INTEGER, data_geracao TEXT,
    cenario TEXT, horizonte_semanas INTEGER, seed INTEGER,
    parametros_json TEXT, metricas_json TEXT, status TEXT)

mps_linhas (
    id INTEGER PRIMARY KEY, plano_id INTEGER, sku_id INTEGER, semana INTEGER,
    tipo_demanda TEXT,        -- producao_lancamento | producao_reposicao | estoque_site
                              -- (valores do doc 01 §4, estendidos p/ produção)
    loja_id INTEGER,          -- NULL quando nacional (producao_*)
    quantidade_planejada INTEGER, data_necessidade TEXT, op_id INTEGER, status TEXT)

mps_carga_setor (
    id INTEGER PRIMARY KEY, plano_id INTEGER, setor TEXT, semana INTEGER,
    minutos_capacidade INTEGER, minutos_carregados REAL, utilizacao_pct REAL, status TEXT)

necessidades_producao (
    id INTEGER PRIMARY KEY, origem_tipo TEXT,   -- 'mps' | 'pedido'
    origem_id INTEGER,                          -- mps_planos.id
    sku_id INTEGER, quantidade INTEGER, data_necessidade TEXT,
    prioridade INTEGER,                         -- 1 = lote (D-7) | 2 = ondas (por semana)
    status TEXT, op_id INTEGER)
```

- `capacidade_setor` (doc 01 §4): **derivada** (`recursos_produtivos` × `min_por_semana_recurso`), sem
  tabela na v1 (materializar como view em v2, se necessário ao BI).
- `op_id` reservado: quando `ordens_producao` (doc 01 §6) for materializada, os tipos
  `mps_lancamento`/`mps_reposicao`/`mps_estoque_site` correspondem a `tipo_demanda`.
- Saídas p/ o sequenciador (doc 02): `necessidades_producao` com quantidade,
  `data_necessidade` (semana de chegada ao CD) e `prioridade`.

### 8.3 Entradas / saídas

- **Entradas:** `seed` (default `20270101`), `colecao_alvo` (default: primeira `eh_historica = 0`
  → 9), `cenario` (`base`, `+10`), `MpsParams` (overrides registrados em `parametros_json`).
- **Saídas:** `mps_planos` (auditoria), `mps_linhas`, `mps_carga_setor`, `necessidades_producao`,
  KPIs em `metricas_json`, CSVs `data/gerado/mps_*.csv`, relatório Markdown opcional (padrão doc 08 §8.6).

### 8.4 Determinismo (espelha doc 08 §8.4)

- **Proibido `random`/`numpy.random`** no pacote `mps` (teste de grep/import).
- Empates por chaves estáveis (`semana`, `sku_id`, `loja_id`); arredondamento apenas no estágio final
  (quantidades de OP inteiras).
- Teste de replay: 2 execuções completas → hashes iguais das saídas serializadas.

### 8.5 Testes (pytest, `pythonpath=src`)

- **Unitários:** ondas (fórmula do supr em caso minúsculo à mão; conservação; piso duro);
  nivelamento (fórmula de L; L=6 → inviável → alerta; L=7 → alerta único Montagem 93,1% c/ reserva);
  carga (min = pares × min/par + OPs × fixo/OP, mix 26 sem); calendário (D-7 = 2026-08-25; semana de
  expedição por loja); KPIs (caso minúsculo à mão).
- **Integração:** execução completa (base, seed 20270101, coleção 9, L=8) com valores esperados deste
  doc: lote 82.904 · ondas 2.509/2.572/2.044/2.044/2.044/1.022 = 12.235 · produção 95.139 ·
  3.444 OPs · sem alertas (pico Montagem 81,5% c/ reserva) · D-7 100% · ruptura 0 ·
  PAB final 74.346 (previsto).
- **Propriedades (todas as rodadas):** PAB ≥ 0 na base (todo sku-loja-semana);
  Σ_loja `mps_linhas` (reposicao, sku, semana) = linha nacional (producao_reposicao);
  produção total = lote + reposição; lote ≥ `N_exp` em todo sku/loja; determinismo (replay).
- **Aceite** (marcado `acceptance`): critérios 1–5 do §6.3.
- CI: `ruff` (line-length 100) + `pytest` já existem; Python 3.12; sem novas dependências
  (v1 usa só stdlib + pandas/numpy; CP-SAT v2 entra pela extra `[solver]` existente).

---

## 9. Decisões em aberto (dono do produto)

1. **Reserva MTO:** 10% adotado como parâmetro — confirmar valor e granularidade (global vs por
   setor); não está na base (doc 00 §6 o cita como "parâmetro de capacidade").
2. **Nivelamento padrão:** L=8 (recomendado; pico 81,5% c/ reserva; corte a partir de 2026-06-15)
   vs L=7 (mínimo viável; alerta 93,1% em Montagem; corte a partir de 2026-06-22) + `folga_liberacao_semanas`.
3. **Piso das ondas:** regra A (`N_exp`, v1; 12.235 pares) vs regra B (`N_seg`; 69.404 pares) — e o
   **excesso estrutural** (§7.1): manter piso/produção atuais (95,1 mil pares, 4,6× demanda) ou
   reduzir mínimos de exposição (doc 08 §9, item 5).
4. **Janelas de reposição:** fixas a cada 4 semanas (v1) vs min–max dinâmico por sku-loja (v2).
5. **Cauda 16–25:** plana (v1) vs decaimento (meia-vida 4; reposição −24%).
6. **`fracao_site`:** 0 (v1) — definir com o Projeto 3 (site vende no lançamento?).
7. **`parametros_producao`** (lote mínimo/múltiplo, doc 01 §2): criar (tabela + gerador) ou manter
   OP = quantidade inteira (v1).
8. **Cenário `+10`:** aceitar o armazenado (fraco, +2,2%) ou regerar no Projeto 1 com fator no agregado.
9. **`matriz_transferencia`:** corrigir o gerador (códigos RS × LRS) para sair do fallback 2 d.u./R$ 25.

### 9.1 Registro de decisões (dono do produto)

- **24/12/2026 — defaults v1 adotados** (todos reversíveis via `MpsParams`, registrados
  em `parametros_json`): nivelamento **L=8** (item 2; pico c/ reserva 81,5–81,6%,
  corte desde 2026-06-15); piso das ondas **regra A** (`N_exp`, item 3); **cauda plana**
  nas semanas 16–25 (item 5); reserva MTO **10%** e alerta **90%** (item 1);
  **`fracao_site = 0`** (item 6, a definir no Projeto 3); **OP = quantidade inteira**
  (item 7); **heurística determinística** na v1, CP-SAT adiado para a v2 (§4.3).
  Itens 4 (janelas fixas), 8 (+10 armazenado) e 9 (matriz de transferência) seguem
  em aberto como registrados no §9.
- **24/12/2026 — aceite da implementação** (módulo `src/amethyst/mps/`; testes
  `test_mps_unitarios/integracao/aceite.py`): os valores nacionais batem **exatamente**
  com as medições deste doc (lote 82.904 · ondas 12.235 · produção 95.139 ·
  3.444 OPs · D-7 100% · ruptura 0 · PAB final 74.346 · âncora +0,81% ·
  +10 → 12.588/95.492). Critérios 1–5 do §6.3 **passam** (sem xfail — diferente do
  Projeto 1). Deltas documentados: o módulo usa o **mix por janela** da previsão
  (§3.7), enquanto a simulação deste doc usou m̂ fixo — o PAB por loja desloca
  (ex.: LSP +1.106 pares) preservando o total (74.346); pico de Montagem 81,6%
  (vs. 81,5%); ruptura real da âncora 286 sku-loja-semanas (vs. 139 na simulação),
  deficiência máxima 69 pares (LRS) — mesma ordem de grandeza, KPIs de monitoramento.

---

## Apêndice — Reproducibilidade

- Scripts de inspeção/cálculo (somente leitura do DB): `$env:TEMP\opencode\mps_pab.py` (metodologia
  completa: calendário, ondas, nivelamento, cenários, CD, PAB por loja, backtest), `mps_final.py`
  (prontidão D-7 e rupturas), `chk_lote.py` (fórmula do lote), `chk_local.py` (mapeamento
  `local_id`), `check_cenario.py` (fator do `+10` por SKU).
- Rerun: `$env:PYTHONPATH="<repo>\src"; & .\.venv\Scripts\python -X utf8 mps_pab.py`
  (saída: `mps_pab_out.txt`).
- DB inspecionado: `data/amethyst.db` (seed 20270101; 19 tabelas do `SCHEMA`; sem `mps_*`).
- Convenções pandas 4.x batidas durante a inspeção (p/ referência): `DataFrame(index=, columns=,
  dtype=float)` inicia com NaN (usar `.fillna(0)`); `Series × dict` não suportado (usar
  `pd.Series(dict)`); `MultiIndex.isin` exige tuplas (usar `get_level_values`).
