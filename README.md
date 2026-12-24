# Amethyst Atelier — Portfólio de PCP e Dados

Marca fictícia de calçados femininos em couro, criada para um portfólio integrado de
PCP, dados e desenvolvimento de sistemas. Todos os dados serão sintéticos e
reprodutíveis (seed fixa).

**Status atual:** **Projeto 2: MPS e abastecimento da rede concluído** — plano de 26 semanas para a coleção Verão 2027: produção de 95.139 pares (lote D-7 de 82.904 + 6 ondas de reposição), nivelamento L=8 sem alertas (pico Montagem 81,6% c/ reserva), D-7 100% e ruptura 0 na previsão; âncora +0,8% contra a demanda real gerada (docs/10). Projeto 1 (previsão de coleções) concluído — WMAPE nacional de 9,1% vs baselines 15,7–24,4% (docs/08). Base sintética 100% materializada no SQLite (23 tabelas, seed 20270101). O próximo passo é o **Projeto 3: sistema de pedidos (API REST)**.

## Decisões fechadas

- Marca: **Amethyst Atelier** (calçados femininos em couro).
- Fábrica/CD em **Ivoti, RS**.
- 5 lojas físicas: RS (Porto Alegre), PR (Curitiba), SP (São Paulo), RJ (Rio de Janeiro)
  e CE (Fortaleza).
- Operação DTC (lojas próprias + e-commerce), sem atacado nesta primeira versão.
- Prazos em **dias úteis**:
  - pedido online: expedição em até **4 dias úteis** desde o recebimento;
  - produção: **2 dias úteis** do início do corte até a entrega na expedição, sem fila.
- **Sem horário de corte:** pedidos entram 24/7 pela API e o sequenciamento é
  contínuo, disparado por eventos (chegada de pedido, leituras de QR).
- **Blocos de corte e carona:** OPs do mesmo material/cor formam um bloco; um pedido
  compatível pode entrar no bloco aberto enquanto houver janela, e o próximo talão é
  emitido na hora em que a OP anterior sai.
- Estoque de lançamento disponível na loja **7 dias antes do lançamento (D-7)**.
- Cobertura inicial de lançamento por loja: **4 semanas + estoque mínimo de exposição**.
- Pedidos online podem ser atendidos pelo estoque do CD/site, por excedente de loja
  (*ship-from-store*) ou por produção MTO.
- Remanejamento semanal **direto entre lojas** (sem passar pelo CD).
- Todos os setores terão leitura de QR Code por lote.
- Backend/API em **FastAPI**, banco **SQLite**, frontend web leve.
- Dashboards gerenciais em **Power BI Desktop**; a conta institucional tem apenas
  **Power BI (free)** e **Microsoft Fabric (Free)** (sem Pro/PPU), com avaliação
  Fabric de 60 dias disponível. O **tempo real permanente fica no painel do app**;
  no Power BI entram os `.pbix` analíticos e uma prova de conceito de tempo real
  (Push/Streaming Dataset em Meu workspace, criação possível até 31/10/2027, se o
  tenant permitir), sem depender de licença paga. O backend envia dados para uma URL
  em variável de ambiente; nenhuma credencial fica no repositório.
- **Documentação e qualidade:** docs como código (MkDocs Material + GitHub Pages),
  regras de negócio testáveis, pytest, Ruff, CI no GitHub Actions, auditoria de
  cada decisão de sequenciamento e geração determinística por seed.

## Módulos do portfólio

1. **Previsão de lançamento de coleções** — previsão por analogia de atributos e
   curva de ciclo de vida, com backtest por coleção e abertura por loja.
2. **MPS e abastecimento da rede** — plano mestre, capacidade, alocação de lançamento
   e reposição de lojas/estoque do site.
3. **Sistema Amethyst** — pedidos via API REST (integração simulada com ERP),
   estoque CD + 5 lojas, alocação, sequenciamento dinâmico, QR em todos os setores,
   talões em PDF, remanejamento semanal e simulador em tempo real.
4. **Dashboards Power BI** — visão executiva, demanda/coleção, produção/QR e rede de
   lojas/remanejamento.

## Stack

- Python 3.12, ambiente virtual por projeto.
- FastAPI + Uvicorn + Pydantic + SQLAlchemy + SQLite.
- OR-Tools (CP-SAT) para sequenciamento e otimização do remanejamento.
- ReportLab + biblioteca de QR Code para os talões em PDF.
- Frontend HTML/CSS/JavaScript leve, servido pelo FastAPI, com SSE ou polling.
- Power BI Desktop para os `.pbix` e Power BI Service para o push em tempo real.
- Git/GitHub em repositório separado do site; páginas de caso no site pessoal.

## Documentos

- [Especificação funcional](docs/00-especificacao.md)
- [Modelo de dados conceitual](docs/01-modelo-dados.md)
- [Sequenciamento contínuo, blocos de corte e talões](docs/02-sequenciamento-continuo.md)
- [Estudo: equipamentos por setor, carona no corte e granularidade dos talões](docs/03-estudo-equipamentos-taloes.md) — recomendações validadas em 23/12/2026
- [Base sintética: cadastros e frota](docs/04-base-sintetica.md) — o que já é gerado e como executar
- [Estudo: Mix de Alta Variedade, Cauda Longa e Formas](docs/05-mix-demanda-formas.md)
- [Handover de Contexto para o DeepSeek](docs/06-handover-contexto-deepseek.md)
- [Setup multi-modelo (OpenCode + ModelScope)](docs/07-setup-multimodelo.md)

- [Previsão de coleções (Projeto 1)](docs/08-previsao-colecoes.md) — metodologia, backtest LOCO e decisões

Documentação publicada (GitHub Pages via CI): `https://lucaselly.github.io/amethyst-atelier/`.

## Estrutura da pasta

```text
projetos/
  docs/            # documentação em pt-BR (MkDocs Material, diagramas Mermaid)
  src/amethyst/    # regras de negócio: calendário/SLA, talões/bundles, cadastros, frota
  data/            # CSVs gerados (ignorados pelo git) e, nas próximas entregas, gerador/seed
  tests/           # testes das regras de negócio e do gerador
  app/             # (próximas entregas) API FastAPI, frontend e simulador
  notebooks/       # (próximas entregas) análises e backtests executados
  powerbi/         # (próximas entregas) .pbix, tema, medidas DAX, exports e roteiro do tempo real
  .github/         # CI: Ruff, pytest, build do MkDocs e publicação no GitHub Pages
  mkdocs.yml
  pyproject.toml
```

## Como executar

```bash
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"

.\.venv\Scripts\python -m ruff check src tests
.\.venv\Scripts\python -m ruff format --check src tests
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m amethyst.dados.cli --destino data/gerado
```

## Próximos passos

1. ~~Validar a especificação, o modelo de dados e o desenho de sequenciamento
   contínuo.~~ *(concluído)*
2. ~~Repositório GitHub `lucaselly/amethyst-atelier` e commits iniciais da
   documentação.~~ *(concluído)*
3. ~~Fundação técnica: `pyproject.toml`, Ruff, pytest, MkDocs Material e CI.~~
   *(concluído)*
4. ~~Primeira entrega da base sintética: cadastros, rede e frota, com testes.~~
   *(concluído)*
5. ~~Completar a base sintética: demanda histórica/vendas, parâmetros de estoque,
   tempos-padrão e roteiros por referência; carga do SQLite e dicionário de dados.~~
   *(concluído)*
6. ~~Projeto 1: previsão de coleções.~~ *(concluído — ver docs/08)*
7. ~~Projeto 2: MPS e abastecimento.~~ *(concluído — ver docs/10)*
8. Projeto 3: sistema, em entregas incrementais validadas (começando pelos
   experimentos de carona e talões).
9. Projeto 4: dashboards e publicação no site.
