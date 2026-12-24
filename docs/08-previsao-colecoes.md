# Projeto 1 — Previsão de lançamento de coleções: metodologia

Status: **metodologia pronta para implementação** (documento de referência para o `@dev`).
Escopo: prever a demanda semanal por **SKU (referência × cor)**, **semana** e **loja** do
lançamento da coleção alvo (**Verão 2027**, `colecao_id = 9`, `data_lancamento = 2026-09-01`),
com backtest por coleção e saída pronta para o Projeto 2 (MPS).

> Convenção de semanas: `semana_relativa = 0` é a semana ISO que contém
> `colecoes.data_lancamento`. Horizonte: semanas **0 a 15** (16 semanas, conforme a base
> histórica). Data de necessidade de lançamento (regra D-7): `data_lancamento − 7 dias
> corridos` → para o Verão 2027, **2026-08-25** (premissa 15.2 da especificação).

## 1. Contexto

- A Amethyst Atelier lança coleções sazonais (Verão em 1º/09 do ano anterior; Inverno em
  1º/03). Produtos novos **não têm histórico próprio**; a especificação (§5) define o método:
  **similaridade de atributos + curva de ciclo de vida dos análogos**, com baselines
  obrigatórios, backtest "deixando uma coleção inteira de fora" e abertura por loja.
- Regras de negócio que amarram a previsão ao planejamento:
  - estoque de lançamento na loja **D-7** (7 dias corridos antes do lançamento);
  - cobertura inicial de lançamento por loja: **4 semanas de previsão + mínimo de
    exposição** (`parametros_estoque`);
  - lead time CD → loja por praça: LRS 1, LPR 2, LSP 2, LRJ 3, LCE 4 dias úteis
    (tabela `lojas`, inspecionada);
  - pedidos online 24/7 e produção 2 dias úteis do corte à expedição (consumidos no MPS,
    não na previsão).
- **Saídas deste projeto** (entrada do Projeto 2):
  1. previsão semanal nacional por SKU (semanas 0–15), cenário base e +10%;
  2. abertura da previsão por loja (conservando o total nacional);
  3. **lote de lançamento por loja × SKU** = `Σ semanas 0–3 + mínimo de exposição`, com
     `data_necessidade = D-7`;
  4. grade de tamanhos projetada separadamente (regra da especificação §5);
  5. trilha de auditoria: rodada, parâmetros, métricas de backtest (tabelas
     `previsao_rodadas`, `previsoes`, `previsao_backtest` do modelo de dados, doc 01 §3).

## 2. Dados disponíveis (inspecionados)

### 2.1 Tabelas e onde estão

| Tabela | Campos | Onde existe | Registros (seed `20270101`) |
|---|---|---|---|
| `colecoes` | `id, nome, estacao, data_lancamento, eh_historica, status` | código + banco local | 9 (8 históricas + Verão 2027 alvo) |
| `referencias` | `id, codigo, nome, categoria, linha, material_principal, tipo_salto, solado, preco, colecao_id, grade_id, data_lancamento, ativo` | código + banco local | 287 |
| `skus` | `id, referencia_id, codigo_sku, cor, material_acabamento, ativo` | código + banco local | 771 (279 históricas, 492 alvo) |
| `variantes` | `id, sku_id, tamanho, codigo_barras, tem_estoque_loja` | código + banco local | 6.168 |
| `lojas` | `id, codigo, cidade, uf, lead_time_cd_dias_uteis, ativa` | código + banco local | 5 |
| `locais_estoque` | `id, tipo, loja_id, nome, ativo` | código + banco local | 6 (CD + 5 lojas) |
| `grades_tamanho` / `grade_tamanho_itens` | `tamanho, participacao` (33–40, soma 1,0) | código + banco local | 1 / 8 |
| `demanda_historica_semanal` | `id, colecao_id, sku_id, loja_id, semana_relativa, quantidade` | **somente código** (`src/amethyst/dados/demanda.py` + schema `banco.py`); **não materializada no banco local** | 20.320 (7.451 históricas / 9.310 pares; 12.869 alvo / 15.810 pares) |
| `parametros_estoque` | `local_id, variante_id, minimo_exibicao, minimo_seguranca, cobertura_alvo_semanas` | **somente código** (`estoque.py` + schema `banco.py`) | 5 lojas × 6.168 variantes; exposição 2–6 pares/variante, cobertura 4 sem. |
| `matriz_transferencia`, `tempos_padrao`, `roteiro_operacoes` | (doc 01 §2–4) | **somente código** (`estoque.py`, `producao.py` + schema `banco.py`) | — (consumo do Projeto 2/3) |
| `vendas_loja` | `loja_id, variante_id, data_hora, quantidade, preco_unitario, origem` | **somente código** (`demanda.py`); gerador com **bug** (ver §3.1) | 500 (amostra sintética independente) |

O banco local `data/amethyst.db` (artefato não versionado; `data/` está em `.gitignore`)
contém **apenas as 10 tabelas de cadastro**, com todas as colunas `TEXT` (gerado por
`sqlite_loader` a partir dos 10 CSVs de `data/gerado/`), e está **desatualizado** em
relação ao código: 123 referências/318 SKUs (versão anterior do `cadastros.py`, antes da
expansão de ~700 SKUs do doc 05). O gerador atual, executado com a seed `20270101`,
produz 287 referências/771 SKUs/6.168 variantes (verificado por execução).

### 2.2 Atributos disponíveis para analogia (origem real)

| Atributo | Origem (campo) | Domínio observado |
|---|---|---|
| categoria | `referencias.categoria` | 7 (sapatilhas, scarpins, sandálias, rasteiras e papetes, mules e clogs, mocassins e loafers, botas e coturnos) |
| material | `referencias.material_principal` | 3 (couro liso, camurça, couro envernizado) |
| salto | `referencias.tipo_salto` | 6 (baixo, médio, alto, bloco, anel, sem salto) |
| solado | `referencias.solado` | 5 (couro, borracha, TPU, EVA, madeira) |
| linha | `referencias.linha` | L1–L4 |
| preço | `referencias.preco` | contínuo; faixas por categoria (ex.: sapatilhas 349–649; botas 690–1.290); médias históricas ≈ médias do alvo (diferenças ≤ ~6%) |
| cor | `skus.cor` | 10 cores da paleta |
| estação | `colecoes.estacao` | Verão / Inverno |

Estratos (categoria × estação) do histórico (referências, inspecionado): o menor é
*mules e clogs × Inverno* (3 refs); maior, *sapatilhas × Inverno* (14). Composição do alvo
diferente da histórica (ex.: sapatilhas 32 refs no alvo vs. 20 no histórico) — o método
deve tolerar estratos pequenos (ver §7, risco 6).

### 2.3 Histórico observado (execução do gerador, seed `20270101`)

Pares demandados em 16 semanas por coleção (treino):

| Coleção | Lançamento | Pares (16 sem.) | SKUs |
|---|---|---:|---:|
| 1 · Verão 2023 | 2022-09-01 | 1.382 | 41 |
| 2 · Inverno 2023 | 2023-03-01 | 1.017 | 34 |
| 3 · Verão 2024 | 2023-09-01 | 1.323 | 38 |
| 4 · Inverno 2024 | 2024-03-01 | 1.027 | 33 |
| 5 · Verão 2025 | 2024-09-01 | 1.161 | 28 |
| 6 · Inverno 2025 | 2025-03-01 | 1.371 | 40 |
| 7 · Verão 2026 | 2025-09-01 | 1.024 | 32 |
| 8 · Inverno 2026 | 2026-03-01 | 1.005 | 33 |
| 9 · **Verão 2027 (alvo)** | 2026-09-01 | (15.810 gerados — **excluir do treino**, §3.2) | 492 |

Perfil semanal agregado (participação no total de 16 semanas, inspecionado):

| Semana | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11–15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Verão | 3,4% | 5,6% | 7,3% | 11,2% | **12,9%** | **12,9%** | 11,2% | 7,3% | 5,6% | 3,9% | 3,4% | ~3,0–3,1% |
| Inverno | 3,5% | 5,5% | 7,2% | 11,1% | **12,8%** | **12,8%** | 11,1% | 7,2% | 5,5% | 3,9% | 3,5% | ~3,2% |

Leituras que a metodologia deve tratar como **dados** (estimadas do histórico, nunca
hardcodadas): pico nas semanas 4–5; semana de lançamento com ~3–4% do volume (lançamento
"macio" — a semana 0 vende menos que as seguintes); meia-vida do decaimento (pico →
metade) ≈ 3,5–4 semanas.

Mix por loja observado (histórico, inspecionado) — **diferente** dos pesos nominais do
gerador (40/30/15/10/5):

| Loja | Verão | Inverno |
|---|---:|---:|
| LRS | 31,0% | 29,7% |
| LPR | 25,8% | 25,1% |
| LSP | 9,0% | 8,1% |
| LRJ | 4,1% | 2,9% |
| LCE | 30,1% | 34,1% |

Cauda longa por SKU (inspecionado): volume-base por SKU (16 semanas) = 20, 36, 49, 67,
80, 131 ou 196 pares conforme o "nível" do SKU; distribuição observada dos 279 SKUs
históricos: 155 (56%) no nível mínimo, 63, 31, 15, 12, 2 e 1 nos seguintes. Todos os 279
SKUs históricos vendem já na semana 0.

## 3. Divergências e gaps (veredito e resoluções)

### 3.1 Veredito: a demanda histórica **existe em código**, mas **não está materializada**

- O gerador **existe e funciona**: `src/amethyst/dados/demanda.py::gerar_demanda_historica`
  (seed fixa `20270101`, 16 semanas, granularidade coleção × SKU × loja × semana), com
  curva de ciclo de vida determinística e cauda longa por SKU; o schema de persistência
  também existe em `src/amethyst/dados/banco.py` (`SCHEMA` com
  `demanda_historica_semanal`, `vendas_loja`, `parametros_estoque` etc.) e
  `carregar_base()` carrega tudo no SQLite.
- O banco local, porém, é um **artefato obsoleto**: gerado por `sqlite_loader` a partir
  dos CSVs de `data/gerado/` (que contêm só cadastros, da época em que a CLI só exportava
  cadastros). Não há tabela de demanda no banco nem CSV de demanda.
- **Bloqueio material**: `carregar_base()` **quebra hoje** em `gerar_vendas_loja`
  (`TypeError: 'hour' is an invalid keyword argument for replace()` — `data_lancamento`
  é `date`, e o código chama `.replace(hour=...)` em cima de `date`). Verificado por
  execução. Correção de uma linha (§8.1).
- **Decisão para o Projeto 1**: a previsão **consome o gerador diretamente em memória**
  (determinístico, idêntico ao que o banco carregaria). A materialização no SQLite é
  pré-requisito para entregas que dependam do banco (MPS, BI), tratada em §8.1 sem
  bloquear a metodologia.

### 3.2 Gaps de conteúdo do histórico e como a metodologia os resolve

| # | Gap (estado inspecionado) | Impacto na previsão | Resolução neste projeto |
|---|---|---|---|
| 1 | **Sem ruído semanal**: dado o nível do SKU, o perfil semanal é idêntico para todos os SKUs e coleções (curva fixa; único variável é o nível); sem sazonalidade, tendência ou efeito de preço sobre volume | Backtest fácil em agregado; WMAPE por SKU estruturalmente alto (o nível de cada SKU é sorteio uniforme, independente de atributos — a analogia **não** recupera o nível exato de um SKU) | Aceptação definida em agregados (coleção × semana, categoria × semana) e viés; por SKU, comparar com baselines (não meta absoluta). §7, risco 1 |
| 2 | **Rateio por loja com viés de arredondamento**: pesos nominais 40/30/15/10/5 + resto para a última loja (LCE) → LCE observa 30–34% vs. nominal 5% | Hardcodar pesos nominais distorceria a abertura | A abertura **estima o mix das lojas do histórico** (m̂ por estação); nunca usa os pesos nominais. §6 |
| 3 | **Sem canal site/CD**: o total nacional da semana é 100% repartido entre as 5 lojas | MPS precisará dimensionar estoque do site separadamente | Parâmetro `fracao_site = 0` declarado (v1); o site entra como item do Projeto 2. Risco 3 |
| 4 | **`vendas_loja` inconsistente**: amostra independente (variante sorteada sem vínculo à referência/coleção) e gerador com bug | Não é fonte confiável de demanda | Previsão usa **apenas** `demanda_historica_semanal`; `vendas_loja` fica para o sell-out do Projeto 3 (após o fix de §8.1) |
| 5 | **A coleção alvo tem demanda gerada** (15.810 pares na série do gerador) | **Vazamento** se o treino não filtrar | Filtro obrigatório `colecoes.eh_historica = 1` em todo carregamento de treino; teste de propriedade (§8.5). O "real" do alvo serve só como sanity check final (§5.4) |
| 6 | **Estratos pequenos** (mínimo 3 refs em categoria × estação) e composição do alvo diferente da histórica | Perfil de estrato instável | Fallback de estratos: relaxamento de estação na similaridade (§4.3) e fallback categoria × estação → categoria → global no baseline B1 (§4.8) |
| 7 | **Grade de tamanhos única** (33–40); sem perfil por categoria/loja (doc 01 previa ajuste por loja/categoria) | Grade de lançamento com precisão limitada | Usar `grade_tamanho_itens` como perfil único; ajuste por categoria/loja = evolução documentada (fora do escopo v1) |
| 8 | **Horizonte 16 semanas < horizonte do MPS (26 semanas)** | Sem previsão para semanas 16–25 da coleção nova | Escopo: previsão cobre 0–15 (janela da base histórica). Semanas 16–25 do MPS = reposição/continuidade tratadas no Projeto 2. Risco 7 |

## 4. Metodologia

Pipeline: **carregar → matriz de atributos → análogos → curva → escala → abertura →
grade → (backtest) → saída MPS**.

```mermaid
flowchart LR
  A[Historico: 8 colecoes, eh_historica=1] --> B[Matriz de atributos por SKU]
  B --> C[Similaridade: filtros + kernéis]
  C --> D[Top-K análogos ponderados]
  D --> E[Curva de ciclo de vida C(w)]
  D --> F[Escala T* por SKU]
  E --> G[q*(w) nacional]
  F --> G
  G --> H[Abertura por loja m^ s]
  H --> I[Lote de lançamento 4 sem. + exposição, D-7]
  G --> J[Grade de tamanhos]
  G --> K[previsao_rodadas / previsoes / CSV]
```

### 4.1 Etapa 0 — Carregamento e convenções

- Fonte: `gerar_cadastros(seed)` + `gerar_demanda_historica(seed)` (ou as tabelas
  equivalentes do SQLite após a regeneração de §8.1 — as duas vias devem produzir o mesmo
  resultado; testar paridade).
- Filtro de treino: somente `colecoes.eh_historica = 1` (coleções 1–8). A semana 0 de
  cada coleção = semana ISO de `data_lancamento`.
- Série nacional por SKU: `q_h(w) = Σ_lojas quantidade` (a soma do rateio preserva o
  total nacional no gerador — verificado no código do rateio).
- Tudo em `pandas`/`numpy`; **nenhum sorteio** nesta etapa do projeto: a previsão é
  função pura do histórico (que já é determinístico pela seed).

### 4.2 Etapa 1 — Matriz de atributos

Uma linha por SKU (histórico e alvo) com: `categoria, linha, material_principal,
tipo_salto, solado, preco` (da `referencias`), `cor` (da `skus`), `estacao` e
`ano_lancamento` (da `colecoes`). Preços em `log(preco)` para o kernel.

### 4.3 Etapa 2 — Similaridade e seleção de análogos

Para cada SKU alvo `s*`, candidata = SKU histórico `h` (coleções 1–8):

1. **Filtro duro** (candidata só entra se):
   - mesma `categoria`;
   - mesma `estacao` (Verão do alvo usa as 4 coleções Verão; Inverno, as 4 Inverno).
     *Relaxamento*: se restarem `< n_min` (proposto: 5) candidatas, mantém-se a categoria
     sem o filtro de estação e aplica penalidade multiplicativa de estação
     `0,5` (§4.3 nota) — registrado na auditoria da rodada.
2. **Escore de similaridade** (semântica de produto; zerar um atributo forte elimina o
   candidato):

   ```text
   S(s*, h) = A_mat(mat*, mat_h) · A_sal(salto*, salto_h) · A_cor(cor*, cor_h)
              · A_sol(solado*, solado_h) · A_lin(linha*, linha_h)
              · K_preco(preco*, preco_h) · D_ano(ano*, ano_h)
   ```

   - `A_mat`: igual → 1,0; diferente → 0,0 (material é atributo forte de construção).
   - `A_sal`: igual → 1,0; diferente → 0,5 (v1 simplificada; matriz de afinidade por
     salto é parâmetro editável para refino futuro/ADR).
   - `A_cor`: igual → 1,0; diferente → 0,5 (cor é forte, mas não elimina: cores de uma
     coleção raramente se repetem 1:1 entre sazonais).
   - `A_sol`: igual → 1,0; diferente → 0,5.
   - `A_lin`: igual → 1,0; diferente → 0,75 (sinal fraco de posicionamento).
   - `K_preco(p*, p) = exp(−(ln p* − ln p)² / (2σ²))`, `σ = 0,25` (1σ ≈ ±27%; parâmetro).
   - `D_ano = 0,95 ^ |ano_lanc* − ano_lanc_h|` (preferência por coleções mais recentes;
     neutro no cenário atual, que não tem tendência — mantido por realismo).
3. **Seleção**: ranquear por `S` decrescente (empate: `colecao_id` desc, `sku_id` asc —
   ordem estável para determinismo); tomar **Top-K** com `K = 20` (parâmetro; mínimo
   efetivo = todas as candidatas com `S > 0` e `S ≥ 0,25·max(S)`).
4. **Pesos**: `π_i = S_i / Σ_j S_j` (sobre o Top-K).

Nota do relaxamento: com 4 coleções da mesma estação no treino (139 SKUs no Verão, 140
no Inverno, inspecionado), o fallback por estação só dispara para combinações raras de
atributos; o registro na `parametros_json` da rodada garante auditoria.

### 4.4 Etapa 3 — Curva de ciclo de vida (forma)

- Curva normalizada por análogo: `c_h(w) = q_h(w) / T_h`, `T_h = Σ_w q_h(w)`.
- Curva do alvo (média ponderada dos análogos):

  ```text
  C(w) = Σ_i π_i · c_{h_i}(w),  Σ_w C(w) = 1
  ```

- Parâmetros derivados (auditados na rodada, não usados como entrada): semana de pico,
  participação da semana 0, meia-vida (primeira `w > w_pico` com `C(w) ≤ C(w_pico)/2`).
  Espera-se reproduzir o perfil inspecionado do §2.3 (pico semanas 4–5; semana 0 ≈ 3–4%;
  meia-vida ≈ 3,5–4 semanas).
- **Efeito D-7**: nesta base, D-7 **não é efeito de demanda** — é restrição de
  disponibilidade (estoque na loja até `data_lancamento − 7 dias corridos`). A metodologia
  o trata como (a) âncora de datas do lote de lançamento, (b) piso de exposição na semana
  0 (§6.3) e (c) cobertura de 4 semanas. Se dados futuros mostrarem pico/queda de
  lançamento, a curva `C(w)` absorve sem mudança de método.

### 4.5 Etapa 4 — Escala (total do SKU)

- Total do alvo: média ponderada dos totais dos análogos:

  ```text
  T* = Σ_i π_i · T_{h_i}
  ```

  (opção de refinamento, **desligada na v1**: elasticidade de preço
  `T* × (preco*/preço̅_análogos)^ε` — no gerador atual volume e preço são independentes,
  então `ε` estimado seria ≈ 0; decisão de adotar fica no §9.)
- **Implementado (24/12/2026)**: `escala_blend` em `src/amethyst/previsao/escala.py` —
  `T* = α·média ponderada + (1−α)·mediana do estrato`, controlado por `alpha_escala` no
  `config.py` (default `1,0` = fórmula original). Grade α ∈ {0; 0,25; 0,5; 0,75; 1}
  avaliada no backtest LOCO (tabela compacta no `config.py`): nenhum α satisfaz
  simultaneamente MAPE por SKU ≤ B1 e WMAPE nacional ≤ 9,1% / |viés| ≤ 10% — decisão
  registrada no §9.1.
- Série nacional:

  ```text
  q*(w) = max(0, round(T* · C(w)))   para w = 0..15
  ```

  Sem piso de "1 par/semana" na previsão: o piso de exposição vive na etapa de
  alocamento (§6.3), não no modelo — a previsão diz "demanda próxima de zero" nas caudas
  e o negócio decide o mínimo de vitrine.
- Cenário **+10%** (exigido pelo MPS, doc 00 §6): `q*(w) × 1,1` (arredondado na abertura,
  conservando o total por loja/semana na etapa §6.2).

### 4.6 Etapa 5 — Abertura por loja

Ver §6 (estimativa do mix, alocação por maior resto, piso de exposição, lote de
lançamento D-7).

### 4.7 Etapa 6 — Grade de tamanhos (projeção separada)

Para cada SKU × loja: `q(tamanho) = round(q_sku_loja · participacao(tamanho))`, com
ajuste por **maior resto** para somar exatamente `q_sku_loja`; perfil =
`grade_tamanho_itens` (grade única 33–40, inspecionada; soma 1,0). Ajuste por
categoria/loja: gap declarado (§3.2, item 7).

### 4.8 Baselines obrigatórios (doc 00 §5)

- **B1 — Média histórica por categoria (+ estação)**: para o SKU alvo, curva = perfil
  médio por SKU do estrato (categoria × estação) no treino; escala = mediana dos totais
  por SKU do mesmo estrato. (Mínimo 3 refs no estrato mais fino — usar o mesmo
  fallback de estratos de §4.3: categoria × estação → categoria → global.)
- **B2 — "Clone" ingênuo do análogo único**: o SKU histórico mais similar (mesma
  categoria × estação, mesma cor, menor distância de preço) com a série **na íntegra**
  (sem reescala). Representa o "repetir o último comparável" sem engenharia.
- A previsão principal (análise + curva, Top-K ponderado) precisa **superar B1 e B2** na
  métrica principal agregada (§5.3).

## 5. Métricas e backtest

### 5.1 Desenho

- **Protocolo principal — leave-one-collection-out (LOCO)**, 8 dobras: para cada
  `colecao_teste ∈ {1..8}`, o modelo é **reestimado** com as outras 7 (curva, mix de
  lojas, medianas de estrato) e prevê os SKUs da coleção de teste (semanas 0–15, nacional
  e por loja). Reflete a condição de produção do Verão 2027 (8 coleções completas de
  histórico).
- **Protocolo secundário — walk-forward estrito** (sensibilidade): coleções testadas em
  ordem cronológica, treinando **somente** com as anteriores. Dobras iniciais têm poucos
  dados (ex.: Inverno 2023 treinaria só com Verão 2023) e acionam os fallbacks — o
  resultado mede a robustez com histórico curto.
- Comparar sempre: método principal vs. B1 vs. B2, nos dois protocolos.

### 5.2 Métricas

| Métrica | Nível | Papel |
|---|---|---|
| **WMAPE** = `Σ\|q̂−q\| / Σ q` | **coleção × semana (nacional)** — 16 pontos por dobra | **principal** (médio das 8 dobras) |
| WMAPE | categoria × semana | secundária (a diferenciação do método é por SKU; não pode piorar o agregado) |
| WMAPE | loja × semana | secundária (qualidade da abertura, §6) |
| MAPE por SKU (soma 16 semanas) | SKU | secundária — estruturalmente alta pela cauda longa (§3.2, item 1); comparar vs. baselines, sem meta absoluta |
| Viés = `(Σq̂ − Σq)/Σq` | nacional; e por loja | secundária — detectar super/sub-dimensionamento sistemático |
| Cobertura de lançamento | loja × SKU: `(lote 4 sem. + exposição) − vendas reais sem. 0–3` | KPI de negócio do D-7 (excesso × ruptura) |

WMAPE é a principal porque os totais por semana/categoria são grandes o suficiente para o
erro relativo simples (MAPE) explodir nos SKUs de 1–2 pares/semana (cauda longa).

### 5.3 Critérios de aceite (decisão deste projeto)

Método principal, protocolo LOCO, médio das 8 dobras:

1. WMAPE (coleção × semana) **≤ 95%** do WMAPE de B1 **e** ≤ 95% do de B2 (melhoria
   relativa de 5% sobre ambos);
2. `|viés|` nacional ≤ **10%**;
3. `|viés|` por loja ≤ **15%** para as 5 lojas;
4. WMAPE (categoria × semana) ≤ WMAPE de B1 no mesmo nível (não pior que o baseline de
   categoria);
5. MAPE por SKU (soma 16 semanas) **≤** MAPE de B1 (o método não perde em nenhum nível).

Critérios 1–5 + os valores por dobra ficam registrados em `previsao_backtest` e no
relatório da rodada.

### 5.4 Âncora de sanidade (não critério de aceite)

O "real" gerado da coleção alvo (mesmo processo, mesma seed) soma **15.810 pares** nas
16 semanas (inspecionado). A previsão final do Verão 2027 (soma nacional, semanas 0–15)
deve cair na vizinhança dessa ordem de grandeza (referência: banda ±15%); desvio maior
indica erro de escala, não de forma. Uso restrito a sanity check — nunca como alvo de
treino (vazamento, §3.2 item 5).

### 5.5 Auditoria

Cada execução grava em `previsao_rodadas` (coleção alvo, `parametros_json` com K, σ,
pesos, curva `C(w)`, mix de lojas, seed; `wmape`/`bias` do backtest) e em
`previsoes`/`previsao_backtest` (linhas de previsão e de erro por SKU/semana/loja) —
schemas já definidos no doc 01 §3.

## 6. Abertura por loja

### 6.1 Mix de lojas estimado (m̂)

Do histórico de treino (coleções 1–8, `demanda_historica_semanal`):

```text
m̂(loja, estação) = Σ_pares(loja, estação, treino) / Σ_pares(estação, treino)
```

Valores esperados = os inspecionados no §2.3 (LRS ≈ 30%, LPR ≈ 25%, LSP ≈ 8–9%,
LRJ ≈ 3–4%, LCE ≈ 30–34%); **não usar** os pesos nominais do gerador (40/30/15/10/5) —
o viés de arredondamento do rateio (§3.2, item 2) os invalida. Fallbacks: estação sem
histórico → mix global do treino; loja sem histórico → média das demais.

### 6.2 Alocação semanal (conservação)

```text
q̂(w, loja) = alocação de q*(w) por maiores restos com pesos m̂(loja, estação)
```

`Σ_loja q̂(w, loja) = q*(w)` **exatamente** (conservação auditável: nacional = soma das
lojas; o arredondamento é resolvido por maiores restos, com desempate pelo `loja_id`).
Cenário +10%: aloca-se o total já escalado, mesma regra.

### 6.3 Piso de exposição na semana 0 e lote de lançamento (regra D-7)

Para cada SKU × loja:

```text
N_exp(sku, loja) = Σ_variantes_do_sku minimo_exibicao(local(loja), variante)     # 16–48 pares (2–6 × 8 tamanhos)
lote_lancamento(sku, loja) = ceil(Σ_{w=0..3} q̂(w, loja)) + N_exp(sku, loja)
data_necessidade = data_lancamento − 7 dias corridos        # D-7 (2026-08-25 no Verão 2027)
```

- O piso de exposição entra **somente no lote de lançamento** (regra de cobertura
  "4 semanas + mínimo de exposição", doc 00 §4/§15.2), não na previsão semanal.
- **Observação de escala (dados inspecionados)**: na base atual, um SKU típico tem
  ~20 pares/SKU em 16 semanas (nível mínimo da cauda); a componente "4 semanas" do lote
  é de 1 a 5 pares por loja, enquanto `N_exp` vale 16–48 pares. Ou seja, o lote D-7 é
  **dominado pelo mínimo de exposição** — a previsão dimensiona o que se **produz para
  vender** nas semanas 1–15 e o estoque do site (Projeto 2); a vitrine dimensiona o
  lote inicial. Esse desequilíbrio é característica da base (parâmetros de exposição
  altos vs. demanda esparsa) e fica registrado como risco (item 8) — se o produto
  decidir baixar a exposição, o lote reage automaticamente (regra está no código).
- O MPS (Projeto 2) a partir de `lote_lancamento + data_necessidade + lead_time_cd` da
  loja calcula, para trás: envio do CD, término da produção (2 dias úteis) e início do
  corte.

### 6.4 Saída por loja para o Projeto 2

| Entrega | Granularidade | Conteúdo |
|---|---|---|
| `previsoes` | rodada × sku × loja × semana (0–15) × cenário | `quantidade_prevista` (semana 0 = semana de lançamento) |
| `lote_lancamento` (entrega derivada, pode ser coluna/view) | sku × loja | quantidade, `data_necessidade` (D-7), componentes (4 sem. + exposição) |
| grade de tamanhos | sku × loja × tamanho | projeção da etapa 6 (para o lote de lançamento) |

## 7. Riscos e limitações

1. **Histórico sem ruído/sazonalidade/dependência de preço** (gerador determinístico):
   os WMAPE obtidos **não representam** desempenho em dados reais ruidosos; o backtest
   valida a engenharia (análise, curva, abertura, baseline), não a robustez estatística.
   Mitigação: documentar a limitação nos resultados; o método é conservador (média
   ponderada, sem extrapolação).
2. **Viés de arredondamento do rateio (LCE ~30–34% vs. nominal 5%)**: a abertura absorve
   via m̂ estimado, mas se o gerador mudar o rateio, o backtest precisa ser reexecutado
   (coberto pelo CI: backtest roda a cada mudança).
3. **Canal site fora do histórico**: `fracao_site = 0` na v1; se o site vender na
   simulação do Projeto 3, a previsão por loja estará inflada na mesma fração —
   parâmetro pronto para ajuste.
4. **Vazamento do alvo**: a série gerada inclui a coleção alvo; o filtro
   `eh_historica = 1` é obrigatório e testado como propriedade (§8.5).
5. **Amostra pequena**: 8 coleções / 279 SKUs / ~1,0–1,4 mil pares por coleção. A curva
   (determinística) é robusta; perfis finos (categoria × estação × loja) são frágeis —
   manter fallbacks e encolhimento; não criar níveis de perfil mais finos sem dados.
6. **Estratos finos e mix do alvo diferente**: a composição por categoria do alvo difere
   da histórica em contagens (ex.: scarpins 15 refs no alvo vs. 18 no histórico;
   sapatilhas 32 vs. 20; inspecionado) — o agregado nacional ainda fecha por SKU, mas o
   WMAPE por categoria pode sofrer; o critério 4 (§5.3) é o guard.
7. **Horizonte 16 < 26 semanas do MPS**: semanas 16–25 da coleção nova ficam sem
   previsão deste projeto (reposição/continuidade = Projeto 2); documentar no contrato de
   interface.
8. **Exposição alta vs. demanda esparsa** (lote D-7 dominado pelo piso de exposição,
   §6.3): excesso de estoque inicial é a consequência esperada na base atual; KPI de
   cobertura no backtest (§5.2) torna o efeito visível para o dono do produto ajustar os
   parâmetros de exposição.
9. **Dependência do bug de `vendas_loja`**: até o fix de §8.1, nenhuma entrega pode
   depender do `carregar_base` completo (a previsão usa o gerador em memória).

## 8. Recomendação de implementação (`@dev`)

### 8.1 Pré-requisitos (commits separados, antes do módulo de previsão)

1. **Fix `src/amethyst/dados/demanda.py::gerar_vendas_loja`** (bloqueante p/ SQLite):
   `data_hora` nasce `date`; montar `datetime` corretamente (ex.:
   `datetime.combine(lancamento + timedelta(days=offset), time(hour, minute))`).
   Teste unitário mínimo.
2. **Regenerar a base local** com o código atual:
   `banco.carregar_base(Path("data/amethyst.db"), 20270101)` (substitui o artefato
   obsoleto de 123 refs; passa a ter as 16 tabelas do `SCHEMA`, incluindo demanda e
   parâmetros). Decidir o loader canônico (`banco.py` vs. `sqlite_loader` — ver §9).
3. **Recomendado**: `gerar_demanda_historica(seed, n_semanas=16, somente_historicas=True)`
   (default `True`) — o banco guarda somente histórico; o "real" do alvo (sanity check,
   §5.4) é obtido sob demanda com `somente_historicas=False`. Se rejeitado, o filtro
   `eh_historica` vira invariante testada em todo carregamento.
4. **Recomendado**: estender `dados/cli.py` para exportar também
   `demanda_historica_semanal`, `vendas_loja`, `parametros_estoque` e
   `matriz_transferencia` em CSV (paridade com o banco; útil p/ BI).

### 8.2 Estrutura do módulo

```text
src/amethyst/previsao/
  __init__.py
  config.py        # dataclasses de parâmetros (K, sigma_preco, pesos A_*, decaimento_ano,
                   #           fracao_site, n_min_analogos) com defaults documentados
  dados.py         # carregamento (gerador ou SQLite; paridade testada), matriz de
                   #           atributos, filtro eh_historica, séries q_h(w)/T_h
  similaridade.py  # filtros duros, escore S (etapa 2), Top-K, fallback de estratos
  curva.py         # c_h(w), curva ponderada C(w), parâmetros derivados (pico, meia-vida)
  escala.py        # T* (etapa 4), cenário +10%, arredondamento
  abertura.py      # m̂(loja, estação), alocação por maiores restos, piso de exposição,
                   #           lote de lançamento D-7, grade de tamanhos
  backtest.py      # dobras LOCO + walk-forward estrito, B1/B2, WMAPE/MAPE/viés,
                   #           relatório JSON/Markdown (data/gerado/previsao_backtest_*.md)
  rodadas.py       # persistência: previsao_rodadas / previsoes / previsao_backtest
                   #           (acrescentar ao SCHEMA de banco.py) + export CSV
  cli.py           # python -m amethyst.previsao.cli --seed 20270101 --colecao-alvo 9
                   #                           --cenario base,+10 --backtest
```

Novas tabelas no `SCHEMA` de `banco.py` (campos do doc 01 §3): `previsao_rodadas`,
`previsoes`, `previsao_backtest`. Não alterar tabelas existentes.

### 8.3 Entradas / saídas

- **Entradas**: `seed` (default `20270101`), `colecao_alvo` (default: primeira com
  `eh_historica = 0`), `cenario` (`base`, `+10`), parâmetros de `config.py` (com
  defaults; overrides registrados na `parametros_json`).
- **Saídas**: DataFrame `previsoes` (sku × loja × semana × cenário), lote de lançamento,
  grade de tamanhos, relatório de backtest, tabelas de auditoria + CSVs em
  `data/gerado/previsao_*.csv`.

### 8.4 Determinismo

- Previsão = função pura (histórico seedado + parâmetros); **proibido `random`/
  `numpy.random`** no pacote `previsao` (regra coberta por teste de `grep`/import).
- Empates de ranqueio sempre resolvidos por chave estável (`colecao_id`, `sku_id`,
  `loja_id`); arredondamentos apenas nos estágios finais (semana, abertura, grade).
- Teste de determinismo: duas execuções completas (backtest + previsão do alvo) → hashes
  iguais das saídas serializadas.

### 8.5 Testes (pytest, `pythonpath=src`)

- **Unitários**: escore de similaridade (filtro duro de categoria/estação; kernel de
  preço; ordem do Top-K); curva (`Σ C(w) = 1`; curva constante quando há 1 análogo);
  escala (arredondamento/max-0); abertura (conservação do total nacional; maiores
  restos; piso de exposição eleva a semana 0 sem afetar o total previsto; soma do lote =
  4 sem. + exposição); grade de tamanhos (soma preservada); métricas (caso minúsculo com
  WMAPE/MAPE/viés esperados à mão).
- **Integração**: backtest em subconjunto (ex.: 2 coleções) com valores esperados;
  paridade gerador-vs-SQLite (mesma seed → mesmas séries).
- **Propriedades (todas as dobras)**: nenhum SKU da `colecao_teste` aparece no treino
  (anti-vazamento); `Σ_loja previsao = previsao nacional` para todo sku/semana;
  lote ≥ `N_exp` em todo sku/loja.
- **Aceite** (marcado `acceptance`, roda no CI e no relatório): critérios 1–5 do §5.3 —
  falha até o método estar calibrado (comportamento esperado na primeira iteração).

### 8.6 Documentação e CI

- Atualizar `docs/04-base-sintetica.md` (demanda/estoque/tempos passam a estar no
  banco; registrar os números inspecionados do §2.3) e o status do README (passo 6).
- Adicionar `08-previsao-colecoes.md` ao `nav` do `mkdocs.yml`.
- CI: `ruff` + `pytest` já existem; acrescentar o teste de backtest (marcado) e a
  regeneração da base reprodutível (já prevista no CI do repo).

### 8.7 Fora do escopo do Projeto 1 (guardas)

MRP, calendário de produção e MPS (Projeto 2); alocação de pedidos e simulação
(Projeto 3); canais site/atacado; bibliotecas de ML (sem `scikit-learn`/`statsmodels` na
v1 — só `numpy`/`pandas`, já no `pyproject`); reescalação da base de cadastros.

## 9. Decisões em aberto (dono do produto)

1. Loader canônico do SQLite: `banco.py` (recomendado) vs. manter `sqlite_loader` como
   via oficial (exige extensão da CLI p/ CSVs de demanda).
2. Manter ou não a demanda gerada da coleção alvo fora do banco (recomendado: fora,
   §8.1 item 3).
3. Adotar elasticidade de preço `ε` após o backtest (recomendado: não, na v1).
4. Perfil de grade de tamanhos por categoria/loja (evolução; exige nova regra no
   gerador + recalibração).
5. Baixar os mínimos de exposição (16–48 pares/SKU/loja) para equilibrar lote D-7 ×
   demanda — parâmetro do gerador de estoque, com impacto direto no MPS.

### 9.1 Registro de decisões (dono do produto)

- **24/12/2026 — critério 5 (MAPE por SKU)**: o dono do produto optou por recalibrar T*
  antes do aceite. Grade α determinística no backtest LOCO (tabela em `config.py`):
  α=0 → MAPE SKU 34,4%, mas WMAPE nacional 23,9% e viés −22,4% (fora dos limites);
  α=1 → WMAPE 9,1%, viés −2,6%, MAPE SKU 47,4%. **Nenhum α satisfaz todos os critérios**
  — o trade-off é estrutural (§5.3). Decisão: aceitar o critério 5 como limitação
  documentada; teste marcado `xfail(strict=True)` em `tests/test_previsao_aceite.py`
  (CI verde; se um dia o teste passar, o xfail strict falha e força reabrir esta decisão).
- **24/12/2026 — loader canônico (item 1)**: `banco.py::carregar_base` adotado como via
  oficial; `sqlite_loader.py` marcado como legado.
- **24/12/2026 — demanda da coleção-alvo (item 2)**: mantida fora do banco via
  parâmetro `somente_historicas=True` em `gerar_demanda_historica` (anti-vazamento).
