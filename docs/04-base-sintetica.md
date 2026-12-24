# Base sintética: cadastros e frota

Status: **base 100% concluída** — cadastros, frota, demanda histórica, vendas,
parâmetros de estoque, tempos-padrão, roteiros e carga SQLite (loader canônico
`carregar_base`). Previsão de coleções (Projeto 1): docs/08. MPS e abastecimento
(Projeto 2): docs/10.

Todos os dados são **fictícios**, gerados com **seed fixa** (`20270101` por
padrão) e determinísticos: a mesma seed produz exatamente as mesmas tabelas.

## 1. O que já é gerado

| Tabela | Conteúdo | Regra |
|---|---|---|
| `colecoes` | 8 coleções históricas (Verão/Inverno 2023–2026) + **Verão 2027** (alvo, sem histórico) | Verão lança em 1º/09 do ano anterior; Inverno em 1º/03 |
| `referencias` | 287 referências com categoria, linha, material, salto, solado, preço, coleção | 7 categorias da especificação e 3 materiais |
| `skus` | 2 a 4 cores por referência (sem repetir cor na mesma referência) | 771 SKUs (expansão de SKUs ativos, ~700 na coleção atual) |
| `variantes` | Uma variante por SKU e tamanho (33–40), com EAN-13 fictício válido | 6.168 variantes; prefixo 789 + dígito verificador calculado |
| `grades_tamanho` / `grade_tamanho_itens` | Grade base 33–40 com curva de participação | Soma 1,0 |
| `lojas` | 5 lojas (RS, PR, SP, RJ, CE) com lead time do CD 1, 2, 2, 3, 4 dias úteis | Seção 3 da especificação |
| `locais_estoque` | CD/Fábrica Ivoti/RS + 1 local para cada loja | 6 locais |
| `equipamentos` | Frota por setor validada (27 tipos, incluindo 2 CNCs e 2 balancins no Corte) | Estudo 03, seção 3 |
| `recursos_produtivos` | Unidades físicas (`CNC-01`, `CNC-02`, `BAL-01`, `BAL-02`...) | Geradas a partir da quantidade de cada tipo |
| `demanda_historica_semanal` | Demanda SKU × loja × semana, 7.451 linhas (semanas 0–15, coleções 1–8) | Seed 20270101; coleção-alvo excluída (`somente_historicas=True`, anti-vazamento) |
| `vendas_loja` | Vendas por loja com datetime válido (500 linhas) | Uso atual: apoio a análises; fora do backtest de previsão |
| `parametros_estoque` | Mínimo de exposição, segurança e cobertura de 4 semanas por SKU/loja | Base para lote D-7 e MPS |
| `tempos_padrao` | Tempos-padrão por categoria/setor | Calibrados para lead time de 2 dias úteis sem fila |
| `roteiro_operacoes` | Roteiros de produção por referência (1.722 operações) | Costura como gargalo |
| `matriz_transferencia` | Matriz de remanejamento entre lojas | Sem passar pelo CD |
| `previsao_rodadas` / `previsoes` / `previsao_backtest` | Rodadas de previsão, previsiones e métricas de backtest | Geradas pela CLI de previsão (docs/08) |
| `mps_planos` / `mps_linhas` / `mps_carga_setor` / `necessidades_producao` | Planos MPS (auditoria), linhas de produção por semana, carga × capacidade por setor e necessidades do sequenciador | Geradas pela CLI do MPS (docs/10) |

## 2. Regras de negócio já implementadas em código

| Módulo | Regra | Testes |
|---|---|---|
| `src/amethyst/calendario.py` | Dias úteis (seg–sex, feriados configuráveis), SLA de 4 dias úteis (dia 1 = primeiro dia útil seguinte ao recebimento), fim do 4º dia útil, lead time de 2 dias úteis = 32 horas-operacionais, avanço em horas-operacionais | `tests/test_calendario.py` |
| `src/amethyst/taloes.py` | Bundle por tamanho até N pares (6 couro/bota, 12 simples), sem misturar tamanhos, soma preservada; payloads de QR `AMT|OP|<token>|<versão>` e `AMT|BLD|<token>|<versão>`; leitura/validação do payload | `tests/test_taloes.py` |
| `src/amethyst/dados/frota.py` | Frota por setor, quantidades e capacidades; 18 máquinas de costura + 2 mesas de apoio; recursos físicos únicos | `tests/test_frota.py` |
| `src/amethyst/dados/cadastros.py` | Geração determinística dos cadastros e da rede | `tests/test_cadastros.py` |
| `src/amethyst/dados/demanda.py` | Demanda histórica SKU × loja × semana (16 semanas pós-lançamento) determinística por seed; `somente_historicas=True` exclui a coleção-alvo (anti-vazamento); vendas de loja com datetime válido | `tests/test_base_dados.py` |
| `src/amethyst/dados/banco.py` | Loader canônico `carregar_base(destino, seed)`: regenera o SQLite completo (cadastros + demanda + previsão) | `tests/test_base_dados.py` |
| `src/amethyst/previsao/` | Previsão de coleções (docs/08): similaridade de atributos, curva de ciclo de vida, escala T* (blend α), abertura por loja, backtest LOCO/walk-forward | `tests/test_previsao_unitarios.py`, `test_previsao_integracao.py`, `test_previsao_aceite.py` |

Exemplo da regra de bundles (caso validado dos 20 pares de bota preta, N=6):
grade 33:2 / 34:4 / 35:5 / 36:4 / 37:3 / 38:2 → 6 bundles (2, 4, 5, 4, 3, 2); se os
20 pares fossem todos do tamanho 35 → 4 bundles (6, 6, 6, 2).

## 3. Como executar

```bash
# ambiente (uma vez)
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"

# qualidade
.\.venv\Scripts\python -m ruff check src tests
.\.venv\Scripts\python -m ruff format --check src tests
.\.venv\Scripts\python -m pytest

# documentação
.\.venv\Scripts\python -m mkdocs build --strict   # ou: mkdocs serve

# cadastros em CSV (pasta ignorada pelo git)
.\.venv\Scripts\python -m amethyst.dados.cli --destino data/gerado --seed 20270101
```

## 4. Estado das entregas da base

1. ~~Demanda histórica semanal por SKU/loja (16 semanas pós-lançamento)~~ — entregue:
   `demanda_historica_semanal` (semanas 0–15, coleções 1–8; alvo excluído).
2. ~~Parâmetros de estoque e matriz de transferência entre lojas~~ — entregues:
   `parametros_estoque` e `matriz_transferencia`.
3. ~~Tempos-padrão e roteiros por referência~~ — entregues: `tempos_padrao` e
   `roteiro_operacoes`.
4. ~~Carga SQLite com dicionário de dados definitivo~~ — entregue: `carregar_base`
   (23 tabelas); este documento é o dicionário.
5. Previsão de coleções (Projeto 1): ver docs/08 — tabelas `previsao_rodadas`,
   `previsoes` e `previsao_backtest`.
6. MPS e abastecimento da rede (Projeto 2): ver docs/10 — tabelas `mps_planos`,
   `mps_linhas`, `mps_carga_setor` e `necessidades_producao`.
