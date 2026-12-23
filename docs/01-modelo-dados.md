# Amethyst Atelier — Modelo de dados conceitual (rascunho)

Banco previsto: **SQLite** com SQLAlchemy. Os nomes abaixo são provisórios e serão
detalhados no dicionário de dados antes da geração da base.

Convenções:

- Todos os dados são sintéticos.
- Datas/horas de eventos do simulador usam tanto o horário simulado quanto o horário
  real de execução, quando fizer sentido para auditoria.
- Saldos de estoque são mantidos em tabela de saldo para consulta rápida e também
  registrados em movimentos; os dois devem ser consistentes.
- Segredos (ex.: URL de push do Power BI) ficam em variáveis de ambiente, nunca no
  banco, no código versionado ou no repositório.

## 1. Produto e coleção

| Tabela | Campos principais | Observações |
|---|---|---|
| `colecoes` | `id`, `nome`, `estacao`, `data_lancamento`, `eh_historica`, `status` | Ex.: Verão 2027; coleções passadas usadas no backtest. |
| `referencias` | `id`, `codigo`, `nome`, `categoria`, `linha`, `material_principal`, `tipo_salto`, `solado`, `preco`, `colecao_id`, `grade_id`, `data_lancamento`, `ativo` | Referência = modelo/estilo. |
| `atributos_referencia` | `id`, `referencia_id`, `atributo`, `valor` | Flexibilidade para atributos usados na previsão por analogia. |
| `skus` | `id`, `referencia_id`, `codigo_sku`, `cor`, `material_acabamento`, `ativo` | SKU = referência + cor. |
| `variantes` | `id`, `sku_id`, `tamanho`, `codigo_barras` | Unidade rastreada de estoque, pedido e produção. |
| `grades_tamanho` | `id`, `nome`, `descricao`, `ativo` | Ex.: grade feminina 33–40. |
| `grade_tamanho_itens` | `id`, `grade_id`, `tamanho`, `participacao` | Curva de referência; ajustada também por loja/categoria. |

Relação: `colecoes 1—N referencias 1—N skus 1—N variantes`.

## 2. Locais e rede

| Tabela | Campos principais | Observações |
|---|---|---|
| `lojas` | `id`, `codigo`, `nome`, `cidade`, `uf`, `lead_time_cd_dias_uteis`, `ativa` | As 5 lojas físicas. |
| `locais_estoque` | `id`, `tipo` (`cd`, `loja`), `loja_id`, `nome`, `ativo` | O CD representa a fábrica/CD de Ivoti; as lojas também são locais de estoque. |
| `parametros_estoque` | `id`, `local_id`, `variante_id`, `minimo_exibicao`, `minimo_seguranca`, `cobertura_alvo_semanas`, `ativo` | Base para reposição, ship-from-store e remanejamento. |
| `parametros_producao` | `id`, `sku_id`, `lote_minimo_pares`, `multiplo_lote`, `lead_time_producao_dias_uteis`, `ativo` | Lote mínimo e múltiplos de fabricação. |
| `matriz_transferencia` | `id`, `origem_local_id`, `destino_local_id`, `lead_time_dias_uteis`, `custo_por_par`, `ativo` | Valores fictícios para remanejamento direto entre lojas. |

Premissas: CD e fábrica no mesmo local em Ivoti/RS. `lojas` e `locais_estoque`
podem ser unificados na implementação; no conceito, o local de estoque é a chave
usada pelos movimentos.

## 3. Demanda, vendas e previsão

| Tabela | Campos principais | Observações |
|---|---|---|
| `demanda_historica_semanal` | `id`, `colecao_id`, `sku_id`, `loja_id`, `semana_relativa`, `quantidade` | Base de treino/backtest das coleções passadas. |
| `vendas_loja` | `id`, `loja_id`, `variante_id`, `data_hora`, `quantidade`, `preco_unitario`, `origem` (`historico`, `simulado`) | Vendas de PDV, usadas para consumo por loja e sell-out. |
| `previsao_rodadas` | `id`, `colecao_alvo_id`, `data_geracao`, `modelo`, `parametros_json`, `wmape`, `bias`, `status` | Uma rodada de previsão/backtest. |
| `previsoes` | `id`, `rodada_id`, `colecao_id`, `sku_id`, `loja_id`, `semana_relativa`, `quantidade_prevista`, `cenario` | Previsão por SKU/cor, semana e loja. |
| `previsao_backtest` | `id`, `rodada_id`, `colecao_teste_id`, `sku_id`, `semana_relativa`, `quantidade_prevista`, `quantidade_real` | Resultados do backtest leave-one-collection-out. |

A abertura por loja pode ser derivada do perfil histórico de consumo por
categoria/cor/tamanho. O modelo de previsão em si será detalhado no Projeto 1.

## 4. Planejamento (MPS) e necessidades

| Tabela | Campos principais | Observações |
|---|---|---|
| `mps_planos` | `id`, `nome`, `data_geracao`, `horizonte_semanas`, `cenario`, `status` | Planos versionados. |
| `mps_linhas` | `id`, `plano_id`, `sku_id`, `semana`, `tipo_demanda` (`lancamento_loja`, `reposicao_loja`, `estoque_site`), `loja_id`, `quantidade_planejada`, `data_necessidade`, `status` | Plano mestre por SKU/semana/destino. |
| `capacidade_setor` | `id`, `setor_id`, `data`, `turno`, `minutos_disponiveis`, `minutos_parada_planejada` | Calendário de capacidade. |
| `necessidades_producao` | `id`, `origem_tipo` (`mps`, `pedido`), `origem_id`, `sku_id`, `quantidade`, `data_necessidade`, `prioridade`, `status`, `op_id` | Necessidades que podem virar lote/OP. |
| `carga_setor` | `plano_id`, `setor_id`, `semana`, `minutos_capacidade`, `minutos_carregados`, `status` | Pode ser view/materialização para BI. |

## 5. Pedidos, estoque e alocação

| Tabela | Campos principais | Observações |
|---|---|---|
| `pedidos` | `id`, `id_externo` (único), `canal`, `data_hora_recebimento`, `data_desejada_expedicao`, `status`, `prioridade`, `data_expedicao`, `origem_atendimento` | `id_externo` garante idempotência da integração. |
| `pedido_itens` | `id`, `pedido_id`, `variante_id`, `quantidade`, `quantidade_atendida`, `origem_alocacao` (`cd`, `loja:<id>`, `producao`), `op_id`, `status_item` | Pode haver mais de uma origem para o mesmo pedido, conforme a regra de alocação. |
| `estoque_saldos` | `id`, `local_id`, `variante_id`, `quantidade_disponivel`, `quantidade_reservada`, `atualizado_em` | Saldo atual por local e variante. |
| `movimentos_estoque` | `id`, `data_hora`, `tipo`, `local_origem_id`, `local_destino_id`, `variante_id`, `quantidade`, `referencia_tipo`, `referencia_id` | Tipos: entrada de produção, reserva/liberação, venda, expedição, transferência, ajuste. |
| `transferencias` | `id`, `tipo` (`reposicao_cd_loja`, `remanejamento_loja`), `origem_local_id`, `destino_local_id`, `variante_id`, `quantidade`, `status`, `data_criacao`, `data_envio`, `data_prevista_recebimento`, `data_recebimento`, `custo_estimado`, `execucao_remanejamento_id`, `motivo` | Transferência de estoque; ship-from-store é registrado como expedição de pedido com origem na loja. |
| `execucoes_remanejamento` | `id`, `data_hora_simulada`, `status`, `total_sugerido`, `total_aprovado`, `observacao` | Agrupa uma rodada semanal de remanejamento. |

Observação: `origem_atendimento` e `origem_alocacao` serão detalhados na
implementação; a regra de negócio é CD/site → excedente de loja → produção MTO.

## 6. Produção, QR e talões

| Tabela | Campos principais | Observações |
|---|---|---|
| `setores` | `id`, `nome`, `ordem`, `eh_gargalo`, `ativo` | Corte, Costura, Pré-montagem, Montagem, Acabamento, Embalagem/Expedição. |
| `tempos_padrao` | `id`, `categoria`/`sku_id`, `setor_id`, `sequencia`, `minutos_por_par`, `tempo_fixo_min` | Calibrados para o lead time de 2 dias úteis sem fila. |
| `familias_setup` | `id`, `setor_id`, `chave`, `descricao`, `atributos_json` | Ex.: corte = material/acabamento + cor; costura = linha/construção + cor do fio. |
| `matriz_setup` | `id`, `setor_id`, `familia_origem_id`, `familia_destino_id`, `minutos_setup`, `perda_material_proxy`, `origem_calibracao` (`engenharia`, `qr`), `versao` | Matriz **direcional** (A→B pode diferir de B→A); calibrada pelos eventos de QR. |
| `ordens_producao` | `id`, `op_token` (único), `numero`, `tipo` (`mps_lancamento`, `mps_reposicao`, `mps_estoque_site`, `mto_pedido`), `sku_id`, `quantidade_total`, `data_criacao`, `data_necessidade_expedicao`, `data_planejada_inicio_corte`, `data_planejada_fim_expedicao`, `data_real_inicio_corte`, `data_real_fim_expedicao`, `prioridade`, `status` (`planejada`, `liberada`, `em_producao`, `concluida`, `cancelada`), `origem_necessidade_id`, `data_liberacao`, `rodada_liberacao_id` | Lote/OP de produção. `op_token` é a identidade imutável usada no QR. |
| `blocos_corte` | `id`, `ordem`, `material_acabamento`, `cor`, `status` (`aberto`, `fechado`), `inicio_planejado`, `fim_planejado`, `inicio_real`, `fim_real`, `motivo_fechamento`, `criado_em_rodada_id` | Premissa da 1ª versão: mesa de corte única, um bloco aberto por vez. |
| `bloco_corte_ops` | `id`, `bloco_id`, `op_id`, `posicao`, `origem_insercao` (`planejamento`, `carona`, `consolidacao`), `inserido_em_rodada_id` | Ordem das OPs dentro do bloco; unicidade por `(bloco_id, op_id)` e `(bloco_id, posicao)`. |
| `op_tamanhos` | `id`, `op_id`, `tamanho`, `quantidade` | Grade do lote. |
| `op_operacoes` | `id`, `op_id`, `setor_id`, `sequencia`, `tempo_previsto_min`, `data_prevista_inicio`, `data_prevista_fim`, `data_real_inicio`, `data_real_fim`, `status` | Plano e execução por setor. |
| `op_pedido_alocacoes` | `id`, `op_id`, `pedido_item_id`, `quantidade` | Ligações entre OPs e pedidos MTO. |
| `taloes` | `id`, `op_id`, `numero`, `versao`, `data_emissao`, `qr_token`, `qr_payload`, `caminho_pdf`, `status` (`vigente`, `substituido`), `motivo_emissao` (`liberacao`, `replanejamento`, `reimpressao`), `rodada_id`, `substitui_talao_id` | Um talão vigente por OP; versões preservadas para histórico/reimpressão. |
| `eventos_qr` | `id`, `timestamp_simulado`, `data_hora_real`, `talao_id`, `versao_talao_lida`, `alerta_versao_desatualizada`, `op_id`, `setor_id`, `tipo_evento` (`entrada`, `saida`), `quantidade`, `operador_ficticio`, `origem` (`simulador`, `api`) | Leituras nos pontos de controle de todos os setores. |
| `eventos_producao` | `id`, `timestamp_simulado`, `tipo`, `op_id`, `setor_id`, `payload_json` | Eventos auxiliares: início/fim, parada, retomada etc. |

## 7. Sequenciamento, auditoria e integração

| Tabela | Campos principais | Observações |
|---|---|---|
| `sequenciamento_rodadas` | `id`, `timestamp_simulado`, `gatilho` (`pedido`, `qr`, `mps`, `desvio`, `manual`), `evento_id`, `status_solver`, `tempo_resolucao_ms`, `objetivo_antes_json`, `objetivo_depois_json`, `ops_congeladas_json`, `snapshot_resumo_json`, `parametros_versao`, `seed` | Trilha de auditoria de cada recálculo do sequenciamento. |
| `sequenciamento_alteracoes` | `id`, `rodada_id`, `op_id`, `tipo_alteracao` (`criada`, `inserida_bloco`, `movida`, `liberada`, `congelada`, `talao_emitido`), `valor_antes`, `valor_depois`, `motivo`, `impacto_json` | Explica cada mudança de plano de forma legível. |
| `integracoes_pedidos_log` | `id`, `id_externo`, `recebido_em`, `payload_json`, `http_status`, `resposta_json`, `pedido_id` | Auditoria e depuração da API de pedidos; apoia a idempotência. |
| `execucoes_simulacao` | `id`, `seed`, `status`, `velocidade`, `timestamp_simulado_atual`, `iniciada_em`, `pausada_em`, `finalizada_em` | Controle do relógio acelerado. |
| `eventos_simulacao` | `id`, `execucao_id`, `sequencia`, `timestamp_simulado`, `tipo` (pedido_recebido, qr, expedicao, remanejamento etc.), `entidade`, `entidade_id`, `payload_json`, `criado_em` | Feed do painel ao vivo, auditoria e base para push ao Power BI. |
| `config_simulacao` | `id`, `parametro`, `valor` | Velocidade, taxa de pedidos, janela de liberação, debounce etc. |
| `parametros_sequenciamento` | `id`, `parametro`, `valor`, `descricao`, `versao` | Pesos do objetivo, margem de segurança do bloco, horizonte móvel. |

Não haverá tabela com token do Power BI. O envio em tempo real lerá
`POWERBI_PUSH_URL` do ambiente.

## 8. Marts e visões para Power BI

Os relatórios vão consumir marts exportados para CSV/Parquet ou views SQL, por
exemplo:

- `mart_demanda`: previsão vs. realizado por coleção, SKU/cor, semana e loja.
- `mart_capacidade_mps`: carga vs. capacidade por setor/semana/cenário.
- `mart_pedidos_sla`: pedidos, prazo, expedição, atraso, origem do atendimento.
- `mart_producao_etapas`: OP/lote, datas planejadas vs. reais, tempo por setor via QR.
- `mart_estoque_rede`: cobertura, ruptura, excesso e estoque em trânsito por loja.
- `mart_remanejamento`: transferências sugeridas/realizadas, pares e custo.
- `mart_colecao_loja`: sell-out, sell-through e prontidão de lançamento por loja.
- `mart_sequenciamento`: rodadas, setups, inserções em bloco aberto (carona), lead
  time entre liberação e início, talões emitidos/reimpressos.
- `mart_auditoria`: eventos e mudanças de plano explicadas, para conferência.

Dimensões previstas no modelo do Power BI: tempo, produto/SKU, loja/local, setor,
coleção, tipo de origem do pedido e tipo de transferência.

## 9. Regras de integridade e modelagem

- `pedidos.id_externo` único para idempotência; toda requisição de pedido também
  fica registrada em `integracoes_pedidos_log`.
- `estoque_saldos` único por `(local_id, variante_id)`.
- `taloes` versionado por `(op_id, versao)`; apenas um vigente por OP (índice único
  parcial). `qr_token`/`op_token` imutáveis.
- `blocos_corte`: apenas um bloco `aberto` na primeira versão (mesa única).
- `bloco_corte_ops`: unicidade por `(bloco_id, op_id)` e `(bloco_id, posicao)`.
- `eventos_qr` sempre ligado a um `talao`/`op` e a um setor; versão lida registrada.
- Toda rodada de sequenciamento gera ao menos um registro em
  `sequenciamento_rodadas`; cada mudança de plano gera um item em
  `sequenciamento_alteracoes` com motivo.
- Movimentos de estoque e saldos atualizados na mesma transação lógica.
- O simulador deve ser determinístico para a mesma seed e configuração.
- Dados pessoais reais não entram na base; clientes e operadores são fictícios.

## 10. Pontos a detalhar antes de implementar a base

1. Nomes finais das tabelas/campos e tipos SQLite; restrições e índices.
2. Grade de tamanhos e lote mínimo por categoria.
3. Matriz de tempo/custo entre lojas para remanejamento.
4. Calendário de turnos/feriados e regra de contagem do SLA (sem horário de corte).
5. Modelo de geração da demanda por loja (parâmetros e distribuição).
6. Quais indicadores de OEE/refugo entram já na primeira versão ou ficam para depois.
7. Valores iniciais da matriz de setup por setor e atributos das famílias.
8. Formato final do QR (`AMT|OP|<op_token>|<versao>`) e política de alerta para
   versão substituída.
9. Estratégia de retenção/expurgo de eventos no SQLite de demonstração.

## 11. Revisão em estudo (frota, bundles e talões)

O [estudo de equipamentos e talões](03-estudo-equipamentos-taloes.md) propõe, ainda
sujeito a validação e aos experimentos:

- `equipamentos`, `recursos_produtivos` e `roteiro_operacoes` (frota por setor e
  elegibilidade de operações por recurso);
- `lotes_corte` e `bundles` (lotes de transferência por tamanho) ligados a `op_id`;
- `taloes.tipo` (`op` = talão-capa, `bundle` = etiqueta de bundle), com leitura de
  QR no bundle e status da OP por rollup;
- `blocos_corte.recurso_id` (bloco aberto por recurso, não por setor).

Esses pontos só entram no dicionário definitivo depois da validação e dos
experimentos descritos no estudo.
