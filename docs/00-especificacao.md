# Amethyst Atelier — Especificação funcional (rascunho para validação)

## 1. Contexto e objetivo

A **Amethyst Atelier** é uma marca fictícia de calçados femininos em couro. O case
simula uma operação DTC (direct-to-consumer) com:

- fábrica e centro de distribuição (CD) em **Ivoti, RS**;
- **5 lojas físicas**: RS (Porto Alegre), PR (Curitiba), SP (São Paulo), RJ (Rio de
  Janeiro) e CE (Fortaleza);
- e-commerce com pedidos recebidos via integração REST simulada (estilo Bling).

O objetivo do portfólio é mostrar o fluxo completo de PCP e dados:

**previsão de coleções → MPS e abastecimento → pedidos → sequenciamento → chão de
fábrica com QR → talões → remanejamento de lojas → dashboards**

Tudo com dados sintéticos, auditáveis e reproduzíveis.

### Fora do escopo da primeira versão

- Integração real com Bling/ERP, OAuth e credenciais de terceiros.
- MRP completo de matérias-primas e compras.
- Nota fiscal, pagamentos, frete real, transportadoras e logística externa.
- Dados reais de pessoas, clientes ou empresas.
- Expedição parcial de pedidos (premissa inicial: pedido expedido quando todos os
  itens estiverem disponíveis).

## 2. Posicionamento e catálogo

- Público: feminino; couro liso, camurça e couro envernizado.
- Categorias iniciais: **sapatilhas, scarpins, sandálias, rasteiras e papetes, mules e
  clogs, mocassins e loafers, botas e coturnos**.
- Atributos por referência: categoria, linha, material, tipo de salto, solado, cor,
  faixa de preço, coleção e data de lançamento.
- Grade de tamanhos inicial: **33 a 40** (configurável por categoria/linha).
- Identidade visual: ametista (roxo profundo e lilás), creme e grafite; tipografia
  serifada + sans, alinhada ao site pessoal atual.

### Coleções de estudo

Premissa inicial para a base sintética:

- 8 coleções passadas (ex.: Verão/Inverno de anos anteriores);
- 12 a 16 referências por coleção, 2 a 4 cores por referência (aproximadamente
  200 a 300 SKUs no total);
- histórico semanal de 16 semanas após o lançamento de cada coleção;
- uma coleção nova para previsão (ex.: **Verão 2027**), sem histórico próprio.

## 3. Locais e rede

| Local | Tipo | Lead time do CD (dias úteis) |
|---|---|---|
| Ivoti/RS | Fábrica + CD | — |
| Loja RS (Porto Alegre) | Loja física | 1 |
| Loja PR (Curitiba) | Loja física | 2 |
| Loja SP (São Paulo) | Loja física | 2 |
| Loja RJ (Rio de Janeiro) | Loja física | 3 |
| Loja CE (Fortaleza) | Loja física | 4 |

Premissas:

- O CD fica junto à fábrica em Ivoti/RS.
- O estoque de acabados é controlado por local, SKU e tamanho: CD (atendimento ao
  site e distribuição) e cada uma das 5 lojas.
- Cada loja possui estoque mínimo de exposição/segurança por SKU e tamanho.
- O estoque em trânsito (CD → loja e loja → loja) é visível e considerado nas
  decisões.

## 4. Calendário e prazos

- Dias úteis: segunda a sexta-feira; feriados configuráveis.
- Premissa inicial de capacidade: 2 turnos de 8 horas por dia útil na fábrica
  (ajustável na base).
- **SLA do pedido online:** expedição em até **4 dias úteis** desde o recebimento.
  O prazo é calculado somando 4 dias úteis à data/hora de recebimento; se o pedido
  chegar após o horário comercial (18h) ou em dia não útil, a contagem começa no
  primeiro dia útil seguinte (regra de calendário do SLA, não é horário de corte).
- **Lead time de produção:** **2 dias úteis** do início do corte até a entrega na
  expedição, quando não há fila.
- **Sem horário de corte:** pedidos são aceitos 24/7 pela API e entram no
  sequenciamento assim que chegam. Se a fábrica estiver fora do turno, o pedido
  simplesmente não tem capacidade disponível até o próximo turno — isso é
  consequência do calendário de capacidade, não de uma regra de corte.
- Consequência prática: um pedido que precisa de produção deve iniciar o corte em até
  2 dias úteis após a chegada; fila além disso coloca o SLA em risco.
- **Lançamento:** estoque disponível na loja **7 dias antes** da data de lançamento
  (D-7). O MPS calcula as datas para trás: produção termina na expedição/CD, o CD
  envia para a loja respeitando o lead time de cada praça.
- **Cobertura inicial de lançamento:** 4 semanas de previsão + mínimo de exposição.

## 5. Previsão de lançamento de coleções (Projeto 1)

- Produtos novos não têm histórico próprio; a previsão usa **itens análogos** de
  coleções passadas, combinando atributos (categoria, material, cor, salto, linha,
  preço, estação etc.) com a curva de vendas/pedidos das 16 semanas pós-lançamento.
- Método base: similaridade de atributos + curva de ciclo de vida dos análogos.
- Baselines obrigatórios: média histórica por categoria e/ou último valor comparável.
- Validação: backtest **deixando uma coleção inteira de fora** (simulando um
  lançamento novo), com métricas WMAPE, viés e erro por categoria/família.
- A previsão é feita por referência/cor e semana; a grade de tamanhos é projetada
  separadamente a partir do perfil histórico (por gênero/linha/loja).
- A partir dos perfis de consumo das lojas, a demanda total é aberta por loja para
  alimentar a alocação de lançamento e o abastecimento.

**Ferramentas:** Python (pandas, numpy, scikit-learn, eventualmente statsmodels),
SQLite/SQL, notebooks e Power BI para visualização.

## 6. MPS e abastecimento da rede (Projeto 2)

- Horizonte inicial: 26 semanas, em buckets semanais (configurável).
- O MPS recebe a previsão da coleção e gera:
  - lotes de **lançamento** por loja, com necessidade D-7;
  - reposição planejada das lojas (CD → loja), conforme cobertura mínima/máxima;
  - estoque planejado para o site/CD;
  - reserva de capacidade para pedidos MTO (parâmetro de capacidade).
- Restrições: capacidade semanal por setor (corte, costura, pré-montagem, montagem,
  acabamento, embalagem/expedição), lead time de produção de 2 dias úteis, lead time
  CD → loja, lote mínimo/múltiplo de fabricação e datas de necessidade.
- O MPS deve produzir uma visão de carga vs. capacidade e alertas de gargalo,
  principalmente na Costura.
- Cenários iniciais: base, demanda +10%, perda de capacidade na Costura (-15%),
  atraso de lançamento/reposição.

## 7. Pedidos online, estoque e MTO

### Entrada de pedidos

- O sistema expõe uma API REST que simula o recebimento de pedidos de um ERP como o
  Bling. O simulador envia pedidos com frequência configurável.
- Cada pedido tem: `id_externo` (idempotência), canal (`site`), data/hora de
  recebimento, itens (SKU/cor, tamanho, quantidade) e dados fictícios de cliente.
- A data desejada de expedição é calculada somando 4 dias úteis ao recebimento.
- Em uso real/manual, o endpoint pode ser chamado por `curl`, Postman ou pelo Swagger
  gerado automaticamente pelo FastAPI.

### Regra de atendimento e direcionamento de estoque

Para cada item do pedido, nesta ordem:

1. **Estoque do CD/site** disponível.
2. **Excedente de loja** (*ship-from-store*): usar estoque de loja acima do mínimo de
   exposição, desde que a loja consiga expedir dentro do SLA de 4 dias úteis.
3. **Produção MTO**: se não houver estoque disponível, gerar necessidade de produção
   vinculada ao pedido.

Regras complementares:

- O pedido é expedido completo; itens ficam reservados até que todos estejam
  disponíveis.
- Necessidades MTO do mesmo SKU/cor podem ser agrupadas em um lote de produção,
  respeitando lote mínimo e grade de tamanhos; se o lote gerar sobra, ela vai para
  estoque.
- **Prioridade no sequenciamento:** pedidos MTO com risco de estourar o SLA têm
  prioridade máxima; em seguida vêm os lotes de lançamento (D-7), depois os demais
  MTO e, por fim, as reposições MTS, sempre respeitando as datas de necessidade.
  A ordem final é decidida pelo otimizador, que também considera os ganhos de setup
  e a compatibilidade com o bloco de corte aberto (ver seção 8).
- Pedidos chegam a qualquer momento, inclusive com a fábrica em produção; um pedido
  compatível com o material/cor carregado em um recurso de corte pode "pegar carona"
  no bloco aberto daquele recurso, sem esperar o próximo bloco.

## 8. Sequenciamento contínuo e programação em tempo real

Detalhamento em [Sequenciamento contínuo, blocos de corte e talões](02-sequenciamento-continuo.md).

> **Validado em 23/12/2026:** frota por setor (2 CNCs + 2 balancins no Corte),
> bloco aberto **por recurso**, talão híbrido (talão-capa da OP + etiquetas de
> bundle lidas nos setores) e bundle de 6 pares (couro/bota) ou 12 (categorias
> simples). Base do desenho no [estudo de equipamentos, carona e talões](03-estudo-equipamentos-taloes.md);
> a calibração fina sai dos experimentos e vira ADR.

- Setores: **Corte → Costura (gargalo) → Pré-montagem → Montagem → Acabamento →
  Embalagem/Expedição**.
- Cada lote/OP percorre o roteiro com precedência entre setores; a capacidade de cada
  setor é considerada. Tempos-padrão serão calibrados para que, sem fila, o lote
  cumpra 2 dias úteis do início do corte até a expedição.
- **Disparo por eventos:** o sequenciamento é recalculado quando chega um pedido,
  quando uma leitura de QR registra início/fim de operação, quando há desvio
  (refugo, parada, atraso) ou por ação manual. Não existe corte diário da fila.
- **Blocos de corte por recurso:** o Corte tem recursos físicos (2 CNCs + 2
  balancins); OPs com o mesmo material/acabamento e cor formam um bloco de corte
  **em cada recurso**. Trocar de configuração de material é o setup mais caro; no
  CNC, trocar apenas o programa (referência) custa 3–5 min; no balancim, trocar a
  faca custa 5–10 min e exige faca em estoque. Enquanto o bloco de um recurso está
  aberto, uma nova OP compatível pode ser inserida no fim do bloco (após as OPs já
  liberadas) se couber na janela com margem de segurança e não atrasar OPs liberadas
  ou críticas. O caso "próximo talão é couro preto e chega pedido de couro preto" é
  exatamente esse mecanismo.
- **Congelamento:** operações já iniciadas e OPs com talão liberado não são movidas
  automaticamente. O restante (planejado) pode ser reordenado a cada evento. Novos
  pedidos compatíveis entram no bloco aberto **depois** das OPs já liberadas.
- **Motor:** um otimizador rápido de inserção no bloco aberto + **OR-Tools CP-SAT**
  para o horizonte móvel, com setups dependentes da sequência e função objetivo em
  camadas: (1) cumprir SLA/D-7, (2) minimizar atraso ponderado, (3) minimizar setups
  (troca de material no corte e setups na Costura), (4) reduzir WIP/flow time.
  Baselines: EDD, SPT e agrupamento por família. Toda rodada é registrada com
  motivo, antes/depois e critério (trilha de auditoria).
- **Inferência de agrupamento:** as famílias de setup e os tempos de troca são
  derivados dos atributos (material, cor, referência/ferramental, linha/construção,
  cor de fio) e calibrados com os próprios eventos de QR (intervalo entre a última
  peça da família A e a primeira peça boa da família B). A matriz inicial é
  engenheirada; com o histórico simulado ela é ajustada. O objetivo é agrupar OPs
  por afinidade de setup e aproveitamento de material, sem deixar o SLA em segundo
  plano.
- **Liberação e impressão just-in-time:** o talão-capa de uma OP é emitido quando
  ela é liberada — na prática, quando passa a ser a próxima a entrar no setor (no
  corte, a próxima do bloco aberto). Ao ler o QR de saída da OP anterior, o sistema
  recalcula, libera a próxima e gera o PDF na hora; os bundles produzidos no corte
  recebem etiquetas próprias e seguem para a Costura sem esperar a OP inteira. Se a
  OP liberada precisar mudar, emite-se uma nova versão do talão e a anterior é
  marcada como substituída.
- **Saídas:** Gantt por setor/OP, datas previstas por etapa, fila, WIP, utilização,
  risco de atraso, aderência ao planejado e o painel de auditoria "por que esta OP
  foi liberada agora?".

## 9. QR Code, pontos de controle e talões

- Todos os setores terão pontos de leitura de QR Code.
- Cada OP tem um talão-capa com QR-mestre e é dividida em bundles por tamanho
  (até 6/12 pares), cada um com etiqueta própria; as leituras nos setores são feitas
  no QR do bundle e registram setor, entrada/saída, data/hora, quantidade e operador
  (fictício). O status da OP é o rollup dos bundles.
- O simulador gera as leituras automaticamente conforme o lote avança; o endpoint
  `POST /api/qr/scan` permite simular leituras manuais ou integrar um leitor real.
- Com os eventos de QR calculamos: tempo por setor, espera, WIP, fluxo, lead time de
  produção e gargalos.

### Talão de fabricação (PDF)

- Cabeçalho: número da OP/talão, data de emissão, origem, cliente/pedido ou
  finalidade, coleção, referência, cor, material.
- Grade de tamanhos com quantidade por tamanho e total de pares.
- Roteiro por setor, operações, quantidades, prazo e datas planejadas por etapa.
- Sequência/prioridade, responsável, observações e status.
- **QR Code** para leitura nos pontos de controle.
- **Política de emissão:** a OP nasce apenas planejada (sem talão). O talão é gerado
  quando a OP é liberada, ou seja, quando passa a ser a próxima do setor na fila
  congelada. No corte, ao registrar a saída da OP anterior, o sistema já libera a
  próxima do bloco e disponibiliza o PDF para impressão. Reimpressões e
  replanejamentos geram nova versão (`v2`, `v3`...), mantendo o histórico; o QR
  identifica a OP de forma imutável e a leitura registra qual versão foi usada.
- Gerado em PDF (ReportLab), com download/impressão e fila de impressão no painel.

## 10. Remanejamento semanal entre lojas

- Conceito separado da reposição CD → loja.
- Rotina semanal, executada no início da segunda-feira do relógio simulado (se feriado,
  próximo dia útil).
- Entradas: vendas/sell-out por loja, estoque atual, estoque em trânsito, projeção de
  consumo das próximas 4 semanas por SKU/tamanho e limites de cobertura por loja.
- Lógica:
  1. Calcular cobertura projetada por loja/SKU/tamanho.
  2. Identificar sobra (acima do teto) e falta (abaixo do mínimo).
  3. Gerar transferências **diretas entre lojas** (sem passar pelo CD), respeitando o
     mínimo de exposição e priorizando menor custo/prazo.
  4. Atualizar estoque em trânsito e, após recebimento, o estoque de destino.
  5. Se a rede toda estiver descoberta, sinalizar necessidade de produção/reposição.
- Transferências têm status: sugerida, aprovada, em trânsito, recebida/cancelada. Na
  simulação, a aprovação pode ser automática; no painel, o usuário pode ajustar.
- Matriz de lead time e custo entre lojas será definida na base (valores fictícios,
  1 a 3 dias úteis).

## 11. Simulação em tempo real e API

- Motor de simulação em Python (`asyncio`) rodando no backend FastAPI, com relógio
  acelerado configurável, iniciar/pausar/retomar/resetar e velocidade ajustável.
- Estado inicial: coleções históricas, catálogo, estoque inicial do CD e lojas, alguns
  lotes em WIP e necessidades MTS já planejadas pelo MPS.
- Durante a simulação:
  - pedidos online chegam periodicamente via endpoint REST simulado;
  - vendas de loja (PDV) acontecem conforme perfis de consumo;
  - o sistema aloca estoque, cria necessidades, sequencia e emite talões;
  - lotes avançam pelos setores, gerando leituras de QR;
  - remanejamentos semanais são calculados e executados;
  - expedições e indicadores são atualizados.
- Painel ao vivo no app: feed de eventos, pedidos chegando, estoque por loja/CD, fila
  e WIP por setor, Gantt, leituras de QR, remanejamentos, alertas de SLA e expedições.
- Atualização do frontend via SSE ou polling (a definir na implementação; REST para
  ações).
- Endpoints principais previstos:
  - `POST /api/integracoes/pedidos` — recebe pedido externo (idempotente);
  - `GET /api/pedidos`, `GET /api/pedidos/{id}`;
  - `GET /api/estoque`, `GET /api/lojas`, `GET /api/producao/ops`;
  - `GET /api/sequenciamento`, `POST /api/sequenciamento/recalcular`,
    `GET /api/sequenciamento/rodadas`, `GET /api/sequenciamento/rodadas/{id}`;
  - `GET /api/corte/blocos`, `GET /api/corte/blocos/{id}`;
  - `POST /api/qr/scan`;
  - `GET /api/taloes`, `GET /api/taloes/{id}/pdf`, `GET /api/taloes/fila-impressao`;
  - `GET /api/remanejamento`, `POST /api/remanejamento/executar`;
  - `POST /api/simulacao/iniciar|pausar|retomar|resetar|velocidade` e
    `GET /api/simulacao/eventos` (SSE);
  - `GET /api/auditoria/eventos` — trilha de auditoria para conferência.
- Documentação interativa automática em `/docs` (Swagger/OpenAPI).

## 12. Power BI

- **Relatórios analíticos (`.pbix`):** construídos no Power BI Desktop a partir dos
  marts exportados do SQLite. Páginas previstas:
  1. Visão Executiva (SLA, OTIF, acurácia de previsão, cobertura, alertas);
  2. Demanda & Coleção (previsto vs. realizado, backtest, WMAPE, viés, sell-through);
  3. Produção & Sequenciamento (WIP, fila, tempo por setor via QR, OEE, setups,
     aderência ao plano);
  4. Rede de Lojas, Estoque & Remanejamento (cobertura por loja, ruptura, vendas,
     transferências, prontidão de lançamento D-7).
- **Tempo real:** o backend terá um conector genérico de snapshots/eventos que envia
  dados para uma URL configurada por variável de ambiente (`POWERBI_PUSH_URL`), sem
  token hardcoded no repositório. No Power BI Service, o caminho inicial é um
  **Push/Streaming Dataset** criado em "Meu workspace" (API), cujo endpoint já inclui
  a chave de escrita; não é necessária credencial adicional além dessa URL.
- **Ressalva de plataforma:** a Microsoft descontinuou a *criação* de novos datasets
  push/streaming no Power BI em 31/10/2027 (os existentes continuam funcionando), e
  recomenda o Microsoft Fabric Real-Time Intelligence (Eventstream/Eventhouse +
  Real-Time dashboards) como sucessor. Como o case é de 2026/2027, o Push Dataset
  ainda é viável; o conector será feito para ser trocado por um destino Fabric sem
  reescrever o backend. Um caminho alternativo sem deprecation é DirectQuery +
  atualização automática de página, mais limitado e dependente de banco hospedado.
- **Situação da conta (verificada no perfil do Power BI):** conta institucional
  gratuita com **Microsoft Fabric (Free)** e **Power BI (free)**; não há licença
  Pro/PPU atribuída. O portal oferece uma **avaliação gratuita de 60 dias** do
  Microsoft Fabric.
  - Com a licença Free, o Power BI permite criar e usar conteúdo próprio em **Meu
    workspace**, mas não compartilhar nem usar workspaces compartilhados.
  - A criação de um **Streaming/Push Dataset** via API em Meu workspace deve ser
    testada (o endpoint já traz a chave de escrita; não exige OAuth adicional).
  - A avaliação de 60 dias do Fabric liberaria capacidade e recursos como
    Real-Time Intelligence, mas expira; o case **não vai depender** dela.
- **Decisão para o portfólio:** o **painel ao vivo do app** é a fonte permanente de
  acompanhamento em tempo real. No Power BI ficam: (a) os relatórios analíticos
  `.pbix` sobre os marts exportados; (b) uma prova de conceito de tempo real com
  Push/Streaming Dataset em Meu workspace, se o tenant permitir, ou durante a
  avaliação Fabric. O que exigir licença paga será documentado com capturas/vídeo e
  roteiro reproduzível, sem comprometer o restante do case.
- Um painel privado no Power BI Service não é acessível a recrutadores; para o
  público valem o painel do app, os prints/vídeo e os relatórios `.pbix` no
  repositório.
- Nenhuma credencial, URL de push, e-mail institucional, ID de usuário ou print do
  perfil será commitada no repositório. A URL de push fica só no `.env` local.
- O painel ao vivo do app continua funcionando sem depender do Power BI.
- O Power BI Desktop (gratuito) ainda não está instalado nesta máquina; será
  necessário instalar para construir e exportar os `.pbix`.

## 13. Documentação, repositório, boas práticas e testes

O case é feito para ser **lido, executado e conferido** por terceiros.

- **Repositório GitHub** próprio do projeto (`projetos/`), separado do site pessoal,
  com documentação em pt-BR, histórico de commits convencionais e licença a definir.
  O site pessoal linka o repositório, a documentação publicada e o app.
- **Documentação como código:** `docs/` em Markdown com diagramas Mermaid (fluxo,
  arquitetura, estados de OP, modelo de dados, blocos de corte), publicada como site
  estático via **MkDocs Material + GitHub Pages** a partir do próprio repositório.
  Inclui: visão do negócio, regras, dicionário de dados, arquitetura, decisões
  (ADRs), como rodar, como reproduzir cada número e limitações.
- **Regras como código testável:** SLA, alocação de estoque, bloco de corte,
  congelamento, liberação de talão, remanejamento e setup ficam em módulos Python
  separados, com testes que documentam cada regra de negócio.
- **Qualidade:** layout `src/`, Python tipado, Pydantic, Ruff (lint/format),
  pytest, cobertura, pre-commit, `.env.example`, segredos só no ambiente. CI no
  GitHub Actions rodando lint + testes + geração reprodutível da base a cada push.
- **Testes previstos:** unitários das regras e do otimizador (cenários pequenos com
  resultado esperado, inclusive o caso "pedido de couro preto pega carona no bloco
  aberto"); integração da API com banco temporário; propriedades de estoque
  (saldos = soma dos movimentos, sem estoque negativo); determinismo (mesma seed +
  configuração = mesma base e mesma simulação); PDF do talão (versão/QR); testes de
  aceitação do simulado. Cobertura e resultados ficam visíveis no CI.
- **Rastreabilidade e auditoria:** toda rodada de sequenciamento, mudança de plano,
  emissão/reimpressão de talão, leitura de QR, requisição de pedido, movimento de
  estoque e transferência gera registro consultável no banco e no painel. A base
  sintética tem seed fixa e o gerador é um comando reproduzível.
- **Verificação pública:** documentação publicada, notebooks executados com as
  análises e backtests, relatórios `.pbix` e exports no repositório, prints/vídeo do
  app. Os números citados nos textos vêm de scripts/testes versionados.
- **Privacidade:** nenhum dado real de pessoa, cliente, empresa ou conta institucional
  (e-mail, ID, print de perfil) é commitado.

## 14. Indicadores (KPIs) principais

- Previsão: WMAPE, viés, acurácia por coleção/categoria/loja, backtest.
- Pedidos: % expedidos em até 4 dias úteis, OTIF, pedidos em risco, tempo médio até
  expedição, mix de origem do atendimento (CD, loja, produção).
- Produção: lead time início do corte → expedição (meta 2 dias úteis), tempo por
  setor via QR, fila, WIP, utilização, aderência ao sequenciamento.
- Sequenciamento: minutos de setup por setor, trocas de material/cor no corte,
  OPs inseridas no bloco aberto (carona), atraso causado por cada inserção, tempo
  entre leitura de saída e emissão do próximo talão, rodadas de replanejamento.
- Estoque/rede: cobertura por loja/SKU, ruptura, excesso, sell-through, prontidão de
  lançamento D-7, pares/custo remanejados, acuracidade de estoque.
- Qualidade: refugo, retrabalho e OEE quando os dados simulados forem incluídos.

## 15. Premissas iniciais a validar

1. CD junto à fábrica em Ivoti/RS.
2. D-7 contado em dias corridos antes do lançamento; cobertura inicial de 4 semanas +
   mínimo de exposição por loja.
3. Calendário de fábrica: segunda a sexta, 2 turnos de 8h; feriados configuráveis.
   Pedidos entram 24/7; não há horário de corte. O SLA de 4 dias úteis conta a partir
   do primeiro dia útil seguinte quando o pedido chega após 18h ou em dia não útil.
4. Matriz de lead time/custo entre lojas (1 a 3 dias úteis) e execução do
   remanejamento toda segunda-feira; aprovação automática na simulação.
5. Limites iniciais de cobertura para remanejamento (ex.: mínimo 2 semanas, máximo 6
   semanas por loja/SKU) — calibráveis.
6. Lote mínimo de fabricação, grade de tamanhos e tempos-padrão por setor serão
   definidos na geração da base, calibrados para o lead time de 2 dias úteis.
7. Expedição completa do pedido (sem expedição parcial) na primeira versão.
8. Licenças observadas na conta institucional: Microsoft Fabric (Free) e Power BI
   (free), sem Pro/PPU, com avaliação Fabric de 60 dias disponível. O tempo real
   permanente fica no app; Push/Streaming Dataset entra como prova de conceito em Meu
   workspace (criação até 31/10/2027), se o tenant permitir. Instalação do Power BI
   Desktop necessária para os `.pbix`.
9. A conta institucional serve apenas para login no Power BI Service; nenhuma
   credencial, e-mail, ID ou print de perfil será gravado no repositório.
10. Bloco de corte definido por material/acabamento + cor; troca de referência dentro
    do bloco é possível com setup de ferramental; nova OP compatível só é inserida
    após as OPs já liberadas e se não estourar a janela do bloco.
11. O talão é emitido quando a OP é liberada (just-in-time); operação iniciada ou OP
    liberada é congelada. Mudanças em OP liberada exigem nova versão do talão.
12. O otimizador cobre o horizonte móvel de produção; o encaixe geométrico de couro
    (nesting) não é simulado — o ganho de material por agrupamento é representado por
    um parâmetro de perda por troca de configuração.

## 16. Ordem de entrega

0. Fundação do repositório: git, estrutura, MkDocs, CI, lint, testes, ADRs iniciais.
1. Base sintética + dicionário de dados + validação.
2. Previsão de coleções e backtest.
3. MPS, alocação de lançamento e abastecimento.
4. Sistema Amethyst em subentregas: API/pedidos/estoque → sequenciamento contínuo e
   blocos de corte → QR/talões just-in-time → simulação/painel → remanejamento.
5. Dashboards Power BI (analíticos + prova de conceito em tempo real).
6. Publicação no site pessoal (página Projetos e páginas de caso).
