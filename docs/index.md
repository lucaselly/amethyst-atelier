# Amethyst Atelier — Portfólio de PCP e Dados

Marca fictícia de calçados femininos em couro criada para um portfólio integrado
de PCP, dados e desenvolvimento de sistemas. **Todos os dados são sintéticos e
reprodutíveis** (seed fixa); nenhum dado real de empresa ou pessoa é usado.

O fluxo do case:

**previsão de coleções → MPS e abastecimento → pedidos → sequenciamento → chão de
fábrica com QR → talões → remanejamento de lojas → dashboards**

## Documentos

| Documento | Conteúdo |
|---|---|
| [Especificação funcional](00-especificacao.md) | Contexto, catálogo, rede de lojas, pedidos e alocação, produção, QR e talões, remanejamento, Power BI, qualidade e premissas. |
| [Modelo de dados](01-modelo-dados.md) | Tabelas conceituais, relações, integridade e marts para os dashboards. |
| [Sequenciamento contínuo](02-sequenciamento-continuo.md) | Eventos, blocos de corte por recurso, carona, CP-SAT, talão híbrido (OP + bundles) e auditoria. |
| [Estudo de equipamentos e talões](03-estudo-equipamentos-taloes.md) | Frota por setor, referências, comparação das alternativas de talão e experimentos. |

## Decisões em uma tela

- Fábrica/CD em **Ivoti/RS**; 5 lojas físicas (RS, PR, SP, RJ, CE); operação DTC.
- Pedido online: expedição em até **4 dias úteis**; produção: **2 dias úteis**
  (32 horas-operacionais, 2 turnos × 8h) do início do corte à expedição, sem fila.
- **Sem horário de corte:** pedidos entram 24/7; sequenciamento disparado por
  eventos e liberação de talões just-in-time.
- Estoque de lançamento **D-7**; cobertura inicial de 4 semanas + mínimo de
  exposição; ship-from-store; remanejamento semanal direto entre lojas.
- **Corte com frota real (base sintética):** 2 CNCs de corte + 2 balancins, além de
  chanfro e conferência; a **Costura é o gargalo** por desenho.
- **Bloco de corte aberto por recurso** (CNC e balancim separados), carona na mesma
  configuração material/cor com margem de segurança e proteção das OPs liberadas e
  críticas.
- **Talão híbrido em dois níveis:** 1 talão-capa por OP + **etiquetas de bundle por
  tamanho** (até 6 pares em couro/bota, 12 nas categorias simples), lidas por QR em
  todos os 6 setores; a OP é o rollup.
- Todos os setores com leitura de QR: Corte → Costura → Pré-montagem → Montagem →
  Acabamento → Embalagem/Expedição.
- Stack: Python 3.12, FastAPI + SQLite + SQLAlchemy + Pydantic, OR-Tools CP-SAT,
  ReportLab + QR Code, frontend HTML/CSS/JS leve, Power BI Desktop.
- Power BI: a conta institucional tem apenas Power BI (free) e Microsoft Fabric
  (Free); o tempo real permanente fica no painel do app e os `.pbix` analíticos
  consomem marts exportados. A prova de conceito de push/streaming em Meu workspace
  está documentada, sem depender de licença paga.
