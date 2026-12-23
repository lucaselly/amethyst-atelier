# Amethyst Atelier — Portfólio de PCP e Dados

Marca fictícia de calçados femininos em couro, criada para um portfólio integrado de
PCP, dados e desenvolvimento de sistemas. Todos os dados serão sintéticos e
reprodutíveis (seed fixa).

**Status atual:** fundação da documentação concluída e decisões de frota, carona e
talões validadas em 23/12/2026 (ver [docs/03](docs/03-estudo-equipamentos-taloes.md)).
Ainda não há código de aplicação nem base de dados gerada; o próximo passo é a
fundação técnica (MkDocs, CI, lint/testes) e o gerador de dados sintéticos.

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
- [Estudo: equipamentos por setor, carona no corte e granularidade dos talões](docs/03-estudo-equipamentos-taloes.md) — em validação

## Estrutura prevista da pasta

```text
projetos/
  docs/            # documentação em pt-BR (MkDocs Material, diagramas Mermaid)
  app/             # API FastAPI, frontend e simulador
  src/             # previsão, MPS, sequenciamento e regras compartilhadas
  data/            # gerador de dados sintéticos, seed e marts
  notebooks/       # análises e backtests executados
  powerbi/         # .pbix, tema, medidas DAX, exports e roteiro do tempo real
  tests/           # unitários, integração, propriedades e aceitação
  .github/         # CI (lint + testes + geração reprodutível)
  mkdocs.yml
```

## Próximos passos

1. ~~Validar a especificação, o modelo de dados e o desenho de sequenciamento
   contínuo.~~ *(concluído: decisões de frota, carona e talão híbrido validadas)*
2. ~~Repositório GitHub `lucaselly/amethyst-atelier` e commit inicial da
   documentação.~~ *(concluído)*
3. Fundação técnica: MkDocs Material, `pyproject.toml`, Ruff, pytest e CI no GitHub
   Actions.
4. Montar o gerador de dados sintéticos e o dicionário de dados (incluindo frota,
   roteiros e bundles).
5. Projeto 1: previsão de coleções.
6. Projeto 2: MPS e abastecimento.
7. Projeto 3: sistema, em entregas incrementais validadas (começando pelos
   experimentos de carona e talões).
8. Projeto 4: dashboards e publicação no site.
