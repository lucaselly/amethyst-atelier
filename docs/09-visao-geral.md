# Visão geral do projeto

> Guia de onboarding: o que é o Amethyst Atelier, quais dados já existem e para onde
> o projeto vai. Para profundidade, cada seção aponta o documento de referência.

```mermaid
flowchart LR
    A["Base sintética<br/>cadastros, demanda, estoque"]:::done --> B["Previsão de coleções<br/>analogia + curva de ciclo de vida"]:::done --> C["MPS e abastecimento<br/>plano mestre de produção"]:::done --> D["Simulação e pedidos<br/>alocação e sell-out"]:::next --> E["BI e dashboards<br/>Power BI"]:::future
    classDef done fill:#DCFCE7,stroke:#16A34A,color:#14532D
    classDef next fill:#F3E8FF,stroke:#9333EA,color:#581C87
    classDef future fill:#F3F4F6,stroke:#9CA3AF,color:#374151
```

Verde = concluído · roxo = próximo · cinza = futuro.

## 1. O que é o projeto

A **Amethyst Atelier** é uma marca *fictícia* de calçados femininos em couro —
fábrica/CD em Ivoti-RS, 5 lojas físicas (Porto Alegre, Curitiba, São Paulo, Rio
de Janeiro, Fortaleza) e e-commerce, venda direta ao consumidor (DTC).

O repositório é um **portfólio integrado de PCP (Planejamento e Controle da
Produção) e Dados em Python + Power BI**: da geração de uma base sintética
determinística até previsão de demanda, MPS, simulação e BI — tudo documentado,
testado e versionado.

Princípios do projeto:

- **Dados 100% sintéticos e determinísticos** — seed fixa `20270101`; a mesma
  seed reproduz exatamente as mesmas tabelas (zero dados reais).
- **Regras de negócio explícitas** — especificação funcional em
  [docs/00](00-especificacao.md): lançamentos D-7 na loja, cobertura de 4 semanas
  + mínimo de exposição, corte contínuo com blocos/carona, 2 dias úteis do corte
  à expedição, redistribuição semanal direta entre lojas, QR por lote.
- **Qualidade verificável** — pytest, Ruff, CI no GitHub Actions e docs no
  GitHub Pages com build estrito.

Stack: Python 3.12, pandas/numpy, SQLAlchemy + SQLite, Pydantic, FastAPI,
OR-Tools (extra, solver do MPS), ReportLab + QRCode (PDF de talões), MkDocs
Material, GitHub Actions.

## 2. Fluxo do portfólio

| Etapa | O que faz | Status |
|---|---|---|
| Base sintética | Cadastros, frota, demanda histórica, estoque, roteiros | ✅ concluída ([docs/04](04-base-sintetica.md)) |
| Projeto 1 — Previsão de coleções | Analogia de atributos + curva de ciclo de vida, backtest LOCO | ✅ concluído ([docs/08](08-previsao-colecoes.md)) |
| Projeto 2 — MPS e abastecimento | Plano mestre de produção e reposição da rede (heurística determinística v1) | ✅ concluído ([docs/10](10-mps-abastecimento.md)) |
| Projeto 3 — Simulação e pedidos | Alocação de pedidos, sell-out, transferências entre lojas | 🔮 futuro |
| BI e dashboards | Power BI sobre a base/exports | 🔮 futuro |

## 3. O que já temos de dados

```mermaid
flowchart TB
    DB[("SQLite — 23 tabelas")]
    subgraph C1["Cadastros (10)"]
        a1["colecoes · referencias · skus · variantes"]
        a2["lojas · locais_estoque · equipamentos"]
        a3["recursos_produtivos · grades_tamanho"]
    end
    subgraph C2["Demanda e vendas (2)"]
        b1["demanda_historica_semanal — 7.451 linhas, semanas 0–15"]
        b2["vendas_loja"]
    end
    subgraph C3["Estoque e produção (4)"]
        c1["parametros_estoque · tempos_padrao"]
        c2["roteiro_operacoes · matriz_transferencia"]
    end
    subgraph C4["Previsão — Projeto 1 (3)"]
        d1["previsao_rodadas · previsoes"]
        d2["previsao_backtest"]
    end
    subgraph C5["MPS — Projeto 2 (4)"]
        e1["mps_planos · mps_linhas"]
        e2["mps_carga_setor · necessidades_producao"]
    end
    DB --- C1
    DB --- C2
    DB --- C3
    DB --- C4
    DB --- C5
    style DB fill:#F3E8FF,stroke:#9333EA,color:#581C87
```

Tudo vive em **`data/amethyst.db`** (SQLite, regenerável a qualquer momento com
`carregar_base`, seed `20270101`) — **23 tabelas** em 5 domínios:

| Domínio | Tabelas | Conteúdo |
|---|---|---|
| **Cadastros** | `colecoes`, `referencias`, `skus`, `variantes`, `grades_tamanho`, `grade_tamanho_itens`, `lojas`, `locais_estoque`, `equipamentos`, `recursos_produtivos` | 9 coleções (8 históricas + Verão 2027 alvo), 287 referências, 771 SKUs, 6.168 variantes (grade 33–40), 5 lojas + 6 locais, frota de 27 equipamentos e 53 recursos produtivos |
| **Demanda e vendas** | `demanda_historica_semanal`, `vendas_loja` | 7.451 linhas de demanda SKU × loja × semana (semanas 0–15, coleções 1–8; a coleção-alvo fica **fora** — anti-vazamento); 500 vendas de loja |
| **Estoque e produção** | `parametros_estoque`, `tempos_padrao`, `roteiro_operacoes`, `matriz_transferencia` | Mínimos de exposição/segurança/cobertura de 4 semanas, tempos-padrão calibrados, 1.722 operações de roteiro (Costura = gargalo), matriz de remanejamento entre lojas |
| **Previsão (Projeto 1)** | `previsao_rodadas`, `previsoes`, `previsao_backtest` | Rodadas auditáveis (parâmetros, curva, mix), previsão por SKU × loja × semana × cenário, métricas de backtest |
| **MPS (Projeto 2)** | `mps_planos`, `mps_linhas`, `mps_carga_setor`, `necessidades_producao` | Planos auditáveis (parâmetros, métricas), linhas de produção por semana, carga × capacidade por setor e necessidades do sequenciador |

Dicionário completo: [docs/04](04-base-sintetica.md). Modelo conceitual:
[docs/01](01-modelo-dados.md).

**Limitações conhecidas da base** (relevantes para os próximos projetos):

- Histórico **sem ruído, sazonalidade ou efeito de preço** — o backtest valida a
  engenharia do método, não robustez estatística em dados ruidosos.
- **Canal site fora do histórico** (`fracao_site = 0` na v1); o estoque do e-commerce
  entra como item do Projeto 2.
- Horizonte de **16 semanas** < horizonte de 26 semanas do MPS (semanas 16–25 =
  reposição/continuidade, escopo do Projeto 2).
- Lote D-7 dominado pelo mínimo de exposição (16–48 pares/SKU/loja vs. 1–5 pares
  de demanda nas primeiras semanas) — decisão de ajuste registrado no
  [docs/08 §9](08-previsao-colecoes.md).

## 4. Projeto 1 (concluído): previsão de coleções

```mermaid
flowchart LR
    A["Atributos<br/>categoria, material, salto, cor, preço"] --> B["Similaridade<br/>filtros + escore"]
    B --> C["Análogos Top-20<br/>ponderados"]
    C --> D["Curva de ciclo de vida<br/>forma do lançamento"]
    C --> E["Escala T*<br/>total por SKU"]
    D --> F["Série nacional q por semana"]
    E --> F
    F --> G["Abertura por loja<br/>maiores restos + piso de exposição"]
    G --> H["Lote D-7<br/>4 semanas + exposição"]:::destaque
    classDef destaque fill:#F3E8FF,stroke:#9333EA,color:#581C87
```

Para a coleção **Verão 2027** (alvo, sem histórico), o método prevê demanda
semanal por SKU × loja × semana em 6 etapas:

1. **Atributos** — matriz por SKU (categoria, linha, material, salto, solado, cor, preço, estação, ano).
2. **Similaridade** — filtro duro categoria + estação; escore multiplicativo de atributos + kernel de preço; Top-K = 20 análogos ponderados.
3. **Curva de ciclo de vida** `C(w)` — forma típica de lançamento (pico nas semanas 4–5), ponderada pelos análogos.
4. **Escala `T*`** — total do SKU por média ponderada dos totais dos análogos (blend α configurável; trade-off documentado).
5. **Abertura por loja** — mix estimado do histórico, alocação por maiores restos conservando o total nacional, piso de exposição e lote D-7.
6. **Grade de tamanhos** — projeção por tamanho (33–40) com arredondamento conservativo.

**Resultados do backtest LOCO** (8 dobras, média; comparado aos baselines B1
mediana-por-estrato e B2 clone-do-análogo):

| Métrica | Método | B1 | B2 | Critério |
|---|---|---|---|---|
| WMAPE nacional (coleção × semana) | **9,1%** | 24,4% | 15,7% | ≤ 95% dos baselines ✅ |
| Viés nacional | **−2,6%** | — | — | ≤ \|10%\| ✅ |
| Viés por loja | −3,3% a +12,2% | — | — | ≤ \|15%\| ✅ |
| Sanidade (alvo) | 15.683 vs 15.810 pares | — | — | ±15% ✅ |
| MAPE por SKU | 47,4% | 32,5% | — | ❌ limitação estrutural* |

\* Cauda longa: ~56% dos SKUs ficam no nível mínimo de exposição; a grade de α
comprovou empiricamente que não existe blend que resolva o MAPE por SKU sem
quebrar os critérios nacionais. Aceite com limitação documentada — teste
`xfail(strict=True)` + registro em
[docs/08 §9.1](08-previsao-colecoes.md).

Metodologia completa, riscos e decisões: [docs/08](08-previsao-colecoes.md).

## 5. Projeto 2 (concluído): MPS e abastecimento da rede

Plano mestre de **26 semanas** para a coleção Verão 2027 (semana 0 = semana do
lançamento, 2026-08-31), em buckets semanais, com nivelamento do lote em
**L=8 semanas de corte** (corte desde 2026-06-15, liberação 2026-06-08) e
reposição em 6 ondas (semanas 4, 8, 12, 16, 20, 24) até o piso de exposição:

| Entrega | Valor medido |
|---|---|
| Lote de lançamento (contrato do Projeto 1, D-7 = 2026-08-25) | 82.904 pares (2.460 sku × loja) |
| Ondas de reposição | 12.235 pares (2.952 OPs) |
| Produção total 26 semanas | 95.139 pares (3.444 OPs) |
| Gargalo (Montagem) no pico L=8 | 81,6% da capacidade c/ reserva — **sem alertas** |
| Prontidão D-7 | 100% (2.460/2.460 sku × loja) |
| Ruptura prevista (0–25) | 0 sku-loja-semanas |
| PAB final da rede | 74.346 pares |
| Âncora vs. demanda real (0–15) | +0,8% (15.683 previsto × 15.810 real) |
| Cenário +10 armazenado | reposição 12.588 · produção 95.492 · sem alertas |

Metodologia completa, capacidade, cenários, riscos e decisões:
[docs/10](10-mps-abastecimento.md).

## 6. Próximos passos

1. **Projeto 3 — Simulação e pedidos**: alocação de pedidos online vs. lojas,
   sell-out real (`vendas_loja` já corrigida), transferências entre lojas — o MPS
   já emite os sinais `falta_loja`/`falta_rede` e o custo/prazo da
   `matriz_transferencia`.
2. **BI / Power BI**: dashboards de demanda, cobertura de estoque e performance
   de previsão/produção sobre a base e os exports de `data/gerado/`.
3. **Evoluções da base** (docs/08 §9 e docs/10 §9): ruído/sazonalidade no gerador
   de demanda, perfil de grade por categoria/loja, ajuste dos mínimos de exposição,
   `fracao_site` do e-commerce e correção da `matriz_transferencia` (hoje em
   fallback 2 d.u./R$ 25).

## 7. Como executar

```powershell
# instalar (Python 3.12)
python -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"

# regenerar a base SQLite (todas as tabelas, seed 20270101)
.\.venv\Scripts\python -c "from pathlib import Path; from amethyst.dados.banco import carregar_base; carregar_base(Path('data/amethyst.db'))"

# exportar CSVs dos cadastros
.\.venv\Scripts\python -m amethyst.dados.cli --destino data/gerado

# Previsão de coleções (Projeto 1) com backtest
.\.venv\Scripts\python -m amethyst.previsao.cli --backtest

# MPS e abastecimento da rede (Projeto 2) — persiste planos e exporta CSVs
.\.venv\Scripts\python -m amethyst.mps.cli --cenario base,+10

# testes e lint
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check src tests
```