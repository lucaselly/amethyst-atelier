# Sequenciamento contínuo, blocos de corte e emissão de talões

Status: **decisões validadas em 23/12/2026**. Complementa a
[especificação](00-especificacao.md), o [modelo de dados](01-modelo-dados.md) e o
[estudo de equipamentos, carona e talões](03-estudo-equipamentos-taloes.md).

> **Decisões validadas (23/12/2026):** frota base do estudo (2 CNCs + 2 balancins no
> Corte), **bloco aberto por recurso**, **talão híbrido** (talão-capa por OP +
> etiquetas de bundle) e bundle inicial de **6 pares (couro/bota) e 12 pares
> (categorias simples)**. A calibração fina (política de carona P0–P3, margem da
> janela, tamanho do bundle) continua sujeita aos experimentos do estudo.

## 1. Por que mudar a regra de horário de corte

A operação da Amethyst Atelier é orientada a eventos, não a uma fila diária:

- pedidos entram 24/7 pela API;
- o sequenciamento é recalculado quando chega um pedido, quando uma leitura de QR
  registra início/fim de operação, quando há desvio (refugo, parada, atraso) ou por
  ação manual;
- o **próximo talão é emitido na hora**, quando a OP anterior sai do setor;
- enquanto o corte está em andamento, pedidos compatíveis com a configuração de
  material/cor carregada em um recurso de corte (CNC ou balancim) podem "pegar
  carona" no bloco aberto daquele recurso, sem esperar a próxima troca de material.

Não existe, portanto, "horário de corte" cortando a fila. O calendário de turnos
apenas define quando existe capacidade; um pedido que chega fora do turno entra na
fila e só pode ser produzido quando a fábrica volta a operar.

## 2. Prazos e calendário

| Regra | Definição (premissa a validar) |
|---|---|
| Semana de trabalho | Segunda a sexta; feriados configuráveis. |
| Turnos da fábrica | 2 turnos de 8h por dia útil (16h de capacidade diária). |
| Recebimento de pedidos | 24/7 via API; o timestamp de recebimento é o início do SLA. |
| SLA do pedido online | **4 dias úteis**. A data-prazo é D+4 dias úteis, contando o primeiro dia útil seguinte ao recebimento como dia 1. Recebimento após 18h ou em dia não útil começa a contar no primeiro dia útil seguinte. |
| Lead time de produção | **2 dias úteis** do início do corte até a entrega na expedição, sem fila = 32 horas-operacionais (2 × 16h). Em horas de relógio, termina no fim do segundo dia útil de calendário. |
| Lançamento | Estoque disponível na loja **7 dias corridos antes** do lançamento (D-7). |

Consequência prática: um pedido que precisa de produção deve iniciar o corte em até
cerca de 2 dias úteis após o recebimento; fila além disso coloca o SLA em risco.

## 3. Visão geral do fluxo

```mermaid
flowchart LR
    A[API recebe pedido] --> B[Aloca estoque<br/>CD → loja → produção]
    B -->|precisa produzir| C[Necessidade MTO<br/>ou MTS do MPS]
    C --> D[Sequenciador<br/>event-driven]
    D --> E[Passo 1: inserção<br/>no bloco de corte aberto]
    E --> F[Passo 2: CP-SAT<br/>horizonte móvel]
    F --> G[OPs liberadas<br/>talão-capa PDF + QR]
    G --> H[Bundles com etiqueta QR<br/>lidos nos 6 setores]
    H -->|fim de operação| D
    F --> I[Trilha de auditoria<br/>e painel ao vivo]
```

Termos usados neste documento:

- **OP (ordem de produção):** lote de um SKU (referência + cor) com grade de
  tamanhos e quantidade, que percorre Corte → Costura → Pré-montagem → Montagem →
  Acabamento → Embalagem/Expedição.
- **Recurso de corte:** unidade física que corta (ex.: `CNC-01`, `CNC-02`,
  `BAL-01`, `BAL-02`); cada recurso tem seu próprio bloco aberto. O setor Corte é a
  visão agregada dos recursos.
- **Configuração de corte:** material/acabamento + cor carregados em um recurso de
  corte (ex.: `couro liso + preto`, `camurça + café`).
- **Bloco de corte:** sequência contígua de OPs cortadas com a mesma configuração,
  **por recurso** (um bloco aberto por recurso).
- **Bundle (lote de transferência):** conjunto de componentes de um mesmo tamanho,
  cor e referência (até 6 ou 12 pares), que anda junto entre setores e carrega a
  etiqueta com QR que é lida nos pontos de controle.
- **Talão-capa:** talão da OP, com a grade completa e o QR-mestre; os bundles são
  filhos da OP e o status dela é o rollup das leituras dos bundles.
- **Família de setup:** grupo de OPs que compartilham os mesmos recursos de setup em
  um setor.
- **OP liberada:** OP cujo talão-capa já foi emitido e que está congelada no plano.
- **Rodada de sequenciamento:** uma execução do motor, com gatilho, snapshot,
  decisões e justificativa.

## 4. Estados da OP e congelamento

```mermaid
stateDiagram-v2
    [*] --> planejada
    planejada --> liberada: entra na janela de liberação<br/>(talão v1 + QR)
    liberada --> em_producao: 1º scan de início
    liberada --> planejada: replanejamento manual<br/>(talão substituído)
    em_producao --> concluida: último scan de saída
    planejada --> cancelada
    liberada --> cancelada
```

| Estado | Talão | Pode mudar de posição? | Observação |
|---|---|---|---|
| `planejada` | não emitido | Sim, a cada rodada | Pode ser criada, fundida, ter datas e prioridade alteradas. |
| `liberada` | emitido (vigente) | **Não** automaticamente | Congelada. Só muda por replanejamento manual justificado, gerando nova versão do talão. |
| `em_producao` | emitido | Operação iniciada é imutável | O restante da OP segue o roteiro; operações futuras de outras OPs ainda podem mudar. |
| `concluida` | histórico | Não | Libera o lote para a próxima etapa e gera eventos de estoque. |
| `cancelada` | histórico | Não | Registra motivo. |

Regras de congelamento:

1. Operação com scan de início é congelada.
2. OP com talão liberado é congelada; novas OPs **não entram antes** dela no mesmo
   setor, apenas depois.
3. A liberação é **just-in-time**: uma OP vira `liberada` quando é a próxima a entrar
   no setor (janela de liberação configurável, padrão 1 OP à frente por recurso).
4. No corte, a janela é o **bloco aberto de cada recurso**: a OP que está em corte
   e a próxima já liberada são fixas; OPs adicionais compatíveis podem ser
   acrescentadas ao fim do bloco enquanto ele estiver aberto.
5. Mudança manual de OP liberada exige motivo, gera nova versão de talão e evento de
   auditoria.

## 5. Blocos de corte e "pegar carona"

### 5.1 O que define a compatibilidade

A chave do bloco é **material/acabamento + cor, por recurso** (CNC e balancim têm
blocos independentes). A referência (programa no CNC, faca no balancim) é uma
camada secundária de setup, com custos diferentes por tipo de recurso:

| Transição | Setup ilustrativo (min) | Perda de material | Racional |
|---|---:|---|---|
| Mesma configuração, mesma referência | ~2 | desprezível | Só ajuste de lote/grade. |
| CNC: mesma configuração, referência diferente | 3–5 | baixa | Só troca de programa de corte; sem faca física. |
| Balancim: mesma configuração, referência diferente | 5–10 | baixa | Troca de faca (exige faca disponível em estoque). |
| Configuração diferente (material ou cor) | 15–35 | perda fixa por troca | Descarregar, limpar e carregar novo material (faixa por tipo de recurso). |
| Troca de cor claro → escuro | menor que o inverso | — | Matriz **direcionada**: limpeza mais leve. |
| Costura: mesma família (linha/construção/fio) | ~5 | — | Só ajuste de linha. |
| Costura: família diferente | ~20–30 | — | Setup relevante no gargalo. |

Os valores são **fictícios e calibráveis**; ficarão em tabela de parâmetros e serão
ajustados com os eventos de QR (seção 6.3).

### 5.2 Quando um pedido entra no bloco aberto

Ao chegar um pedido que precisa de produção (após a alocação de estoque):

1. O sistema cria ou agrupa uma necessidade MTO e uma OP candidata (respeitando
   lote mínimo e grade de tamanhos).
2. **Teste de recurso:** quais recursos de corte (CNC/balancim) executam as
   operações da OP, conforme o roteiro da referência?
3. **Teste de compatibilidade:** a configuração de corte da OP é igual à do bloco
   aberto de algum recurso elegível? No balancim, a OP de referência diferente só
   entra se a faca estiver disponível.
4. **Teste de capacidade:** o tempo restante até o fim planejado do bloco (ou até a
   próxima troca de material) comporta o setup de ferramental/programa (se a
   referência for diferente) + o tempo de corte da OP, com margem de segurança
   configurável (15, 30 ou 45 min — calibrada no experimento)?
5. **Teste de proteção:** a inserção não atrasa nenhuma OP já liberada nem nenhuma OP
   crítica (MTO em risco de SLA ou lote de lançamento com D-7 em risco)? O CP-SAT
   revalida o impacto no horizonte móvel antes de confirmar.
6. Se passar nos testes: a OP é **acrescentada ao fim do bloco** daquele recurso,
   depois das OPs já liberadas. Se houver mais de uma candidata compatível, entra
   primeiro a de maior urgência e, no empate, a de melhor encaixe (*best fit*). Se
   ela se tornar a próxima, o talão-capa é emitido na mesma rodada.
7. Se não couber: o sistema tenta um **bloco futuro já existente** da mesma
   configuração (consolidação). Se não houver, cria um novo bloco.
8. Se a configuração for incompatível: a OP não entra no bloco aberto; vai para o
   bloco futuro da mesma configuração ou cria um bloco novo, cuja posição é decidida
   pelo otimizador (urgência × custo de setup).

### 5.3 Fechamento preguiçoso do bloco

O bloco não tem duração rígida: ele continua **aberto** enquanto o material/cor
atual estiver carregado no recurso. Ele só é fechado quando:

- o próximo plano realmente troca de configuração; ou
- não há mais OPs compatíveis planejadas e a capacidade ociosa não se justifica.

Antes de fechar, o sequenciador procura OPs planejadas compatíveis (inclusive MTS)
para preencher o tempo restante, preferindo as críticas e as de maior afinidade.
Isso é o que dá a janela para o pedido de couro preto "pegar carona" até o último
momento.

### 5.4 Exemplo ilustrativo

Contexto simulado: o recurso **CNC-01** está com **couro liso preto**; bloco aberto
com 90 min restantes antes da troca planejada para camurça café; OP-121 (próxima,
couro preto, referência diferente) já liberada com talão.

| Evento | Cálculo | Decisão |
|---|---|---|
| 09:10 chega pedido MTO de sapatilha couro liso preto, 60 pares, referência nova, prazo em 4 dias úteis | Compatível; setup de programa 5 min + corte 40 min = 45 min ≤ 90 min; não atrasa OP-121 | **Carona:** OP-122 criada e acrescentada ao bloco do CNC-01, depois da OP-121. |
| 09:18 a OP-120 (em corte) registra QR de saída | Nova rodada; OP-121 passa a ser a próxima | **Talão-capa da OP-121 emitido na hora**; OP-122 fica como próxima da fila do bloco. |
| 09:40 chega pedido de scarpin couro branco | Configuração incompatível com couro preto | Não entra; vai para bloco futuro de couro branco (ou novo bloco, conforme prazo). |
| 10:05 OP-121 sai; restam 45 min no bloco | OP-122 é compatível e é a próxima | **Talão-capa da OP-122 emitido na hora**; bloco fecha em seguida e o CNC-01 troca para camurça café. |

Se a inserção da OP-122 não coubesse nos 90 min, ela não seria forçada no bloco
aberto: iria para o próximo bloco de couro preto, e o otimizador avaliaria se vale
antecipar esse bloco.

## 6. Motor de otimização

### 6.1 Gatilhos

O sequenciador roda quando:

- chega pedido pela API (após alocação de estoque);
- chega leitura de QR de início ou fim de operação;
- há evento de refugo/retrabalho, parada de máquina ou atraso relevante;
- o MPS libera nova necessidade;
- o usuário pede recálculo manual.

Eventos muito próximos podem ser agrupados (*debounce* configurável, ex.: 1 minuto
simulado) para evitar rodadas desnecessárias. Rodadas são idempotentes por
`gatilho + snapshot`.

### 6.2 Sequência de uma rodada

1. **Snapshot:** estado atual (WIP, filas, estoques, OPs congeladas, bloco aberto,
   eventos pendentes).
2. **Passo 1 — inserção no bloco aberto:** heurística rápida (ou mini-modelo) testa
   candidatos compatíveis com o teste de capacidade e proteção; gera lista de
   inserções possíveis e seus impactos.
3. **Passo 2 — horizonte móvel (CP-SAT):** otimiza o restante, com horizonte
   configurável (ex.: 5 dias úteis), precedência entre setores, capacidade por turno,
   setups dependentes da sequência, lote mínimo, datas de necessidade e operações
   congeladas.
4. **Persistência:** grava a rodada, o antes/depois e cada mudança com motivo.
5. **Liberação:** identifica a próxima OP de cada setor, emite talão e PDF quando
   aplicável.
6. **Publicação:** eventos SSE para o painel ao vivo e feed para o conector Power BI.

### 6.3 Função objetivo e inferência de agrupamento

O CP-SAT trabalha com pesos inteiros documentados em `parametros_sequenciamento`:

1. **SLA e lançamento (alto peso):** atraso de MTO além dos 4 dias úteis e de lotes
   de lançamento além do D-7. O horizonte de planejamento trata atraso como custo
   crescente.
2. **Atraso ponderado:** minutos de atraso por prioridade (`prioridade_mto`,
   `prioridade_lancamento`, `prioridade_reposicao`).
3. **Setups:** minutos de setup no corte (troca de configuração, com peso maior que
   troca de ferramental) e na Costura (gargalo). Setups são **dependentes da
   sequência** e direcionais.
4. **Material:** perda estimada por troca de configuração de corte (proxy para
   aproveitamento de couro; ver limitação na seção 9).
5. **Fluxo/WIP:** tempo de permanência e número de OPs abertas simultaneamente.

Como as famílias e a matriz de setup são inferidas:

- **Famílias por atributos:** corte = material/acabamento + cor; costura = linha ou
  construção + cor do fio; demais setores = recurso + referência.
- **Matriz inicial:** valores de engenharia (fictícios), por setor, direcionais
  (A→B pode diferir de B→A).
- **Calibração com QR:** o intervalo entre a última leitura de saída de uma família
  e a primeira leitura de saída da família seguinte, no mesmo recurso, estima o
  setup real (mediana/P75, descontando paradas). A matriz é atualizada após uma
  janela de observação; valores iniciais e atualizados ficam versionados.
- **Sem caixa-preta na primeira versão:** são regras de engenharia + otimização com
  calibração estatística. Modelos aprendidos de agrupamento (ex.: clustering de
  atributos) entram apenas como comparação no portfólio.

### 6.4 Baselines e avaliação

O ganho do CP-SAT será comparado com heurísticas simples: EDD, SPT, agrupamento por
família e "primeiro que chega". Métricas: aderência ao SLA, atraso ponderado,
minutos de setup, lead time de produção, WIP médio, nº de talões reemitidos e tempo
de resolução por rodada.

## 7. Emissão de talão e QR just-in-time (modelo híbrido: OP + bundles)

A OP é a unidade de planejamento; o **bundle** (lote de transferência por tamanho,
até 6 pares em couro/bota e 12 nas categorias simples) é a unidade de movimentação e
de leitura. O fluxo de uma OP no corte:

1. `planejada` → sem PDF.
2. Entra na janela de liberação (próxima do bloco) → `liberada`, **talão-capa v1**
   gerado em PDF (grade completa, roteiro, prazos, QR-mestre), disponível na fila de
   impressão e no painel.
3. O corte da OP pode acontecer em um ou mais ciclos; cada ciclo (`lote_corte`)
   produz bundles por tamanho. Quando um bundle fecha na saída do corte, o sistema
   emite a **etiqueta do bundle** (QR próprio, tamanho, quantidade, referência/cor,
   OP) e o bundle já pode seguir para a Costura — a costura não espera a OP inteira.
4. Operador/coletor lê o **QR do bundle** na entrada e na saída de cada setor; o
   status da OP é o rollup dos bundles (soma de quantidade por estado e tamanho).
5. A saída do último bundle do ciclo dispara nova rodada; a próxima OP do bloco é
   liberada e seu talão-capa é gerado imediatamente.
6. Replanejamento de OP liberada gera `v2`, `v3`... do talão-capa e marca a versão
   anterior como `substituida`. O QR do talão-capa carrega a identidade imutável da
   OP e a versão (`AMT|OP|<op_token>|<versao>`); o QR do bundle carrega a identidade
   do bundle e a versão (`AMT|BLD|<bundle_token>|<versao>`). Leitura de versão
   antiga é registrada com alerta para troca da etiqueta.
7. Refugo/retrabalho é registrado **por bundle e tamanho**; a OP acompanha o saldo.
   Reposição de pares refugados gera novo bundle (e nova etiqueta), rastreável até o
   original.

O talão-capa continua com os campos definidos na especificação (OP, origem/finalidade,
coleção, referência, cor, material, grade de tamanhos, total de pares, roteiro por
setor, operações, prazos/datas planejadas, sequência/prioridade, responsável,
observações, status e QR). A etiqueta de bundle é menor: OP, bundle, tamanho,
quantidade, configuração de corte e QR.

Exemplo (20 pares de bota preta, grade 33:2/34:4/35:5/36:4/37:3/38:2, N=6):
1 talão-capa + 6 etiquetas de bundle (2, 4, 5, 4, 3, 2 pares). Se os 20 pares
fossem todos do tamanho 35: 4 etiquetas (6, 6, 6, 2). Leituras por OP (1 por setor
× 6 setores): 6 no modelo "só OP", 36 no híbrido, 120 no "por par" — detalhes no
[estudo](03-estudo-equipamentos-taloes.md), seção 5.

## 8. Auditoria: por que esta OP foi liberada agora?

Cada rodada grava um registro consultável (`sequenciamento_rodadas`) com:

- data/hora simulada, gatilho, id do evento/requisição, snapshot resumido;
- OPs congeladas, candidatos compatíveis ao bloco aberto;
- resultado: OPs inseridas, movidas, liberadas ou congeladas;
- objetivo antes e depois por componente (SLA, atraso, setup, fluxo);
- status do solver, tempo de resolução e parâmetros/seed usados;
- para cada mudança: motivo textual e legível (ex.: "pedido MTO couro preto
  compatível com bloco aberto; setup de facas 10 min + corte 35 min; impacto em
  OP-121: nenhum").

No app, a OP exibe o link "por que esta OP?" com a rodada que a liberou. A API expõe
`GET /api/sequenciamento/rodadas/{id}` e `GET /api/auditoria/eventos`.

## 9. Limitações e decisões em aberto

- **Encaixe geométrico de couro (nesting)** não é simulado: o ganho de material é
  representado por uma perda fixa por troca de configuração, documentada como proxy.
- **Carona:** aprovada a regra do bloco aberto por recurso (seção 5). A calibração
  fina — política P0–P3, margem da janela, prioridade entre candidatos — sai dos
  experimentos do [estudo](03-estudo-equipamentos-taloes.md) e vira ADR.
- **OP inteira no planejamento:** a OP não é dividida entre o bloco aberto e o
  próximo bloco; mas ela é **cortada e liberada em bundles** por tamanho
  (*lot streaming*), que seguem para a Costura sem esperar a OP inteira.
- **Tamanho do bundle:** 6 pares (couro/bota) e 12 pares (categorias simples) como
  premissa inicial; o experimento testa 2, 6, 12 e 20 pares.
- **Emissão automática:** na simulação o talão é sempre emitido ao liberar; num modo
  real, pode haver aprovação manual opcional antes da impressão.
- **Coisas para validar:** regra de contagem do SLA (primeiro dia útil seguinte,
  18h) e lead time de 2 dias úteis = 32 horas-operacionais.
