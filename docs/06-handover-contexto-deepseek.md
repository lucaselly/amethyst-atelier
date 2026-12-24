# Handover de Contexto para o DeepSeek — Amethyst Atelier

Este documento consolida o estado atual do projeto **Amethyst Atelier** para servir como ponto de partida imediato e estruturado para sessões futuras com o **DeepSeek** (via cota do OpenCode).

---

## 1. Visão Geral do Projeto
- **Domínio**: Fábrica e rede de varejo (DTC: 5 lojas físicas + e-commerce) de calçados femininos em couro em **Ivoti, RS**.
- **Objetivo**: Portfólio integrado de PCP, ciência de dados, desenvolvimento de sistemas (FastAPI/SQLite) e Business Intelligence (Power BI).
- **Repositório GitHub**: `lucaselly/amethyst-atelier`

---

## 2. Decisões Arquiteturais e Equipamentos Validados
1. **Setor de Corte**:
   - 2 Mesas de Corte Automático **Comelz CT-M** (faca oscilante e *nesting* digital).
   - 2 Balancins com Ponte Hidráulica **20 Toneladas Westman** (componentes estruturais e solas).
   - *Regra de Blocos e Carona*: Bloco aberto por recurso; OPs com mesmo material/cor podem pegar carona respeitando margens de tempo e proteção de urgência.
2. **Costura**:
   - Definida como o **gargalo** da fábrica (18 máquinas de costura + 2 mesas de apoio manual, totalizando ~13.500 minutos-máquina/dia para 350–400 pares/dia).
3. **Talões e WIP**:
   - Modelo híbrido: 1 talão-capa por OP (com a grade completa) + etiquetas de bundle por tamanho (ex: 6 pares em couro/bota, 12 em simples) com QR Code rastreado em todos os setores.
4. **Restrição de Formas (*Lasts*)**:
   - A montagem considera a dotação de formas por numeração (33 a 40), simulando a imobilização física e gargalos de desforma.

---

## 3. Estado Atual da Base Sintética e SQLite (Passo 5 Concluído)
- **Escala de SKUs**: ~700 SKUs ativos na coleção alvo (**Verão 2027**), gerados de forma determinística por seed (`20270101`).
- **Demanda Histórica e Vendas**:
  - Distribuída em curva de **cauda longa (Zipf/Pareto)**: a esmagadora maioria dos SKUs tem vendas diárias esparsas de 1 a 3 pares, com raros *best-sellers* em volumes maiores.
- **Banco de Dados SQLite (`data/amethyst.db`)**:
  - Carregado automaticamente a partir dos módulos em `src/amethyst/dados/`:
    - `colecoes`, `referencias`, `skus`, `variantes`, `grades_tamanho`, `grade_tamanho_itens`
    - `lojas`, `locais_estoque`, `equipamentos`, `recursos_produtivos`
    - `demanda_historica_semanal`, `vendas_loja`
    - `parametros_estoque`, `matriz_transferencia`
    - `tempos_padrao`, `roteiro_operacoes`
- **Qualidade e Testes**:
  - **34 testes unitários** automatizados (`pytest`) 100% passando.
  - Conformidade estrita de lint e formatação com **Ruff**.

---

## 4. Próximos Passos no Roadmap (Para Onde Vamos)
Com a fundação e a base sintética concluídas, as próximas entregas são:
1. **Passo 6 (Projeto 1)**: Previsão de coleções (previsão por analogia de atributos e curva de ciclo de vida, com backtest).
2. **Passo 7 (Projeto 2)**: MPS (Master Production Schedule) e abastecimento da rede (cobertura de estoque, ponto de pedido, ship-from-store e remanejamento entre lojas).
3. **Passo 8 (Projeto 3)**: Sistema Amethyst em FastAPI (API REST, motor de sequenciamento com OR-Tools CP-SAT, simulação de carona, talões em PDF e controle de formas).
4. **Passo 9 (Projeto 4)**: Dashboards executivos e operacionais em Power BI e publicação da documentação via MkDocs Material no GitHub Pages.
