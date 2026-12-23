# Base sintética: cadastros e frota

Status: **primeira entrega do gerador** (cadastros + frota). Demanda histórica,
vendas, previsão e parâmetros de estoque entram nas próximas entregas.

Todos os dados são **fictícios**, gerados com **seed fixa** (`20270101` por
padrão) e determinísticos: a mesma seed produz exatamente as mesmas tabelas.

## 1. O que já é gerado

| Tabela | Conteúdo | Regra |
|---|---|---|
| `colecoes` | 8 coleções históricas (Verão/Inverno 2023–2026) + **Verão 2027** (alvo, sem histórico) | Verão lança em 1º/09 do ano anterior; Inverno em 1º/03 |
| `referencias` | 12 a 16 referências por coleção, com categoria, linha, material, salto, solado, preço, coleção | 7 categorias da especificação e 3 materiais |
| `skus` | 2 a 4 cores por referência (sem repetir cor na mesma referência) | ~280 SKUs nas coleções históricas |
| `variantes` | Uma variante por SKU e tamanho (33–40), com EAN-13 fictício válido | Prefixo 789 + dígito verificador calculado |
| `grades_tamanho` / `grade_tamanho_itens` | Grade base 33–40 com curva de participação | Soma 1,0 |
| `lojas` | 5 lojas (RS, PR, SP, RJ, CE) com lead time do CD 1, 2, 2, 3, 4 dias úteis | Seção 3 da especificação |
| `locais_estoque` | CD/Fábrica Ivoti/RS + 1 local para cada loja | 6 locais |
| `equipamentos` | Frota por setor validada (27 tipos, incluindo 2 CNCs e 2 balancins no Corte) | Estudo 03, seção 3 |
| `recursos_produtivos` | Unidades físicas (`CNC-01`, `CNC-02`, `BAL-01`, `BAL-02`...) | Geradas a partir da quantidade de cada tipo |

## 2. Regras de negócio já implementadas em código

| Módulo | Regra | Testes |
|---|---|---|
| `src/amethyst/calendario.py` | Dias úteis (seg–sex, feriados configuráveis), SLA de 4 dias úteis (dia 1 = primeiro dia útil seguinte ao recebimento), fim do 4º dia útil, lead time de 2 dias úteis = 32 horas-operacionais, avanço em horas-operacionais | `tests/test_calendario.py` |
| `src/amethyst/taloes.py` | Bundle por tamanho até N pares (6 couro/bota, 12 simples), sem misturar tamanhos, soma preservada; payloads de QR `AMT|OP|<token>|<versão>` e `AMT|BLD|<token>|<versão>`; leitura/validação do payload | `tests/test_taloes.py` |
| `src/amethyst/dados/frota.py` | Frota por setor, quantidades e capacidades; 18 máquinas de costura + 2 mesas de apoio; recursos físicos únicos | `tests/test_frota.py` |
| `src/amethyst/dados/cadastros.py` | Geração determinística dos cadastros e da rede | `tests/test_cadastros.py` |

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

## 4. Próximas entregas da base

1. Demanda histórica semanal por SKU/loja (16 semanas pós-lançamento) e vendas
   por variante, com sazonalidade e curva de ciclo de vida.
2. Parâmetros de estoque (mínimo de exposição, segurança, cobertura de 4 semanas) e
   matriz de transferência entre lojas.
3. Tempos-padrão por categoria/setor e roteiros por referência, calibrados para o
   lead time de 2 dias úteis sem fila e Costura como gargalo.
4. Carga inicial do SQLite a partir dos CSVs, com o dicionário de dados definitivo.
