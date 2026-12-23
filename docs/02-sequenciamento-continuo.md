# Sequenciamento contínuo, blocos de corte e emissão de talões

Status: **rascunho para validação**. Complementa a
[especificação](00-especificacao.md) e o [modelo de dados](01-modelo-dados.md).

> **Em revisão:** o [estudo de equipamentos, carona e talões](03-estudo-equipamentos-taloes.md)
> propõe bloco aberto **por recurso** (CNC/balancim) e talão híbrido (OP + bundles).
> As seções 5, 7 e 9 deste documento serão atualizadas após a validação e os
> experimentos; por ora, valem como desenho preliminar.

## 1. Por que mudar a regra de horário de corte

A operação da Amethyst Atelier é orientada a eventos, não a uma fila diária:

- pedidos entram 24/7 pela API;
- o sequenciamento é recalculado quando chega um pedido, quando uma leitura de QR
  registra início/fim de operação, quando há desvio (refugo, parada, atraso) ou por
  ação manual;
- o **próximo talão é emitido na hora**, quando a OP anterior sai do setor;
- enquanto o corte está em andamento, pedidos compatíveis com a configuração de
  material/cor que está na mesa podem "pegar carona" no bloco aberto, sem esperar a
  próxima troca de material.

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
    F --> G[OPs liberadas<br/>talão PDF + QR]
    G --> H[Leituras de QR<br/>nos 6 setores]
    H -->|fim de operação| D
    F --> I[Trilha de auditoria<br/>e painel ao vivo]
```

Termos usados neste documento:

- **OP (ordem de produção):** lote de um SKU (referência + cor) com grade de
  tamanhos e quantidade, que percorre Corte → Costura → Pré-montagem → Montagem →
  Acabamento → Embalagem/Expedição.
- **Configuração de corte:** material/acabamento + cor que está carregado na mesa de
  corte (ex.: `couro liso + preto`, `camurça + café`).
- **Bloco de corte:** sequência contígua de OPs cortadas com a mesma configuração.
- **Família de setup:** grupo de OPs que compartilham os mesmos recursos de setup em
  um setor.
- **OP liberada:** OP cujo talão já foi emitido e que está congelada no plano.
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
4. No corte, a janela é o **bloco aberto**: a OP que está na mesa e a próxima já
   liberada são fixas; OPs adicionais compatíveis podem ser acrescentadas ao fim do
   bloco enquanto ele estiver aberto.
5. Mudança manual de OP liberada exige motivo, gera nova versão de talão e evento de
   auditoria.

## 5. Blocos de corte e "pegar carona"

### 5.1 O que define a compatibilidade

Na primeira versão, a chave do bloco é **material/acabamento + cor**. A referência
(ferramental/facas) é uma camada secundária de setup:

| Transição | Setup ilustrativo (min) | Perda de material | Racional |
|---|---:|---|---|
| Mesma configuração, mesma referência | ~2 | desprezível | Só ajuste de lote/grade. |
| Mesma configuração, referência diferente | ~10 | baixa | Troca de facas/ajuste; o material já está na mesa. |
| Configuração diferente (material ou cor) | ~35 | perda fixa por troca | Descarregar, limpar e carregar novo material. |
| Troca de cor claro → escuro | menor que o inverso | — | Matriz **direcionada**: limpeza mais leve. |
| Costura: mesma família (linha/construção/fio) | ~5 | — | Só ajuste de linha. |
| Costura: família diferente | ~20–30 | — | Setup relevante no gargalo. |

Os valores são **fictícios e calibráveis**; ficarão em tabela de parâmetros e serão
ajustados com os eventos de QR (seção 6.3).

### 5.2 Quando um pedido entra no bloco aberto

Ao chegar um pedido que precisa de produção (após a alocação de estoque):

1. O sistema cria ou agrupa uma necessidade MTO e uma OP candidata (respeitando
   lote mínimo e grade de tamanhos).
2. **Teste de compatibilidade:** a configuração de corte da OP é igual à do bloco
   aberto?
3. **Teste de capacidade:** o tempo restante até o fim planejado do bloco (ou até a
   próxima troca de material) comporta o setup de ferramental (se a referência for
   diferente) + o tempo de corte da OP, com margem de segurança configurável?
4. **Teste de proteção:** a inserção não atrasa nenhuma OP já liberada nem nenhuma OP
   crítica (MTO em risco de SLA ou lote de lançamento com D-7 em risco)?
5. Se passar nos três testes: a OP é **acrescentada ao fim do bloco**, depois das
   OPs já liberadas. Se ela se tornar a próxima, o talão é emitido na mesma rodada.
6. Se não couber: o sistema tenta um **bloco futuro já existente** da mesma
   configuração (consolidação). Se não houver, cria um novo bloco.
7. Se a configuração for incompatível: a OP não entra no bloco aberto; vai para o
   bloco futuro da mesma configuração ou cria um bloco novo, cuja posição é decidida
   pelo otimizador (urgência × custo de setup).

### 5.3 Fechamento preguiçoso do bloco

O bloco não tem duração rígida: ele continua **aberto** enquanto o material/cor
atual estiver na mesa. Ele só é fechado quando:

- o próximo plano realmente troca de configuração; ou
- não há mais OPs compatíveis planejadas e a capacidade ociosa não se justifica.

Antes de fechar, o sequenciador procura OPs planejadas compatíveis (inclusive MTS)
para preencher o tempo restante, preferindo as críticas e as de maior afinidade.
Isso é o que dá a janela para o pedido de couro preto "pegar carona" até o último
momento.

### 5.4 Exemplo ilustrativo

Contexto simulado: mesa de corte com **couro liso preto**; bloco aberto com 90 min
restantes antes da troca planejada para camurça café; OP-121 (próxima, couro preto,
referência diferente) já liberada com talão.

| Evento | Cálculo | Decisão |
|---|---|---|
| 09:10 chega pedido MTO de sapatilha couro liso preto, 60 pares, referência nova, prazo em 4 dias úteis | Compatível; setup de facas 10 min + corte 35 min = 45 min ≤ 90 min; não atrasa OP-121 | **Carona:** OP-122 criada e acrescentada ao bloco, depois da OP-121. |
| 09:18 a OP-120 (em corte) registra QR de saída | Nova rodada; OP-121 passa a ser a próxima | **Talão da OP-121 emitido na hora**; OP-122 fica como próxima da fila do bloco. |
| 09:40 chega pedido de scarpin couro branco | Configuração incompatível com couro preto | Não entra; vai para bloco futuro de couro branco (ou novo bloco, conforme prazo). |
| 10:05 OP-121 sai; restam 45 min no bloco | OP-122 é compatível e é a próxima | **Talão da OP-122 emitido na hora**; bloco fecha em seguida e a mesa troca para camurça café. |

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

## 7. Emissão de talão e QR just-in-time

Fluxo de uma OP no corte:

1. `planejada` → sem PDF.
2. Entra na janela de liberação (próxima do bloco) → `liberada`, `talão v1` gerado
   em PDF, disponível na fila de impressão e no painel.
3. Operador/coletor lê o QR na entrada do setor (`entrada`) e na saída (`saida`).
4. A leitura de saída dispara nova rodada; a próxima OP do bloco é liberada e seu
   talão é gerado imediatamente.
5. Replanejamento de OP liberada gera `v2`, `v3`... e marca a versão anterior como
   `substituida`. O QR carrega a identidade imutável da OP e a versão
   (`AMT|OP|<op_token>|<versao>`); leitura de versão antiga é registrada com alerta
   para troca do talão.

O talão continua com os campos definidos na especificação (OP, origem/finalidade,
coleção, referência, cor, material, grade de tamanhos, total de pares, roteiro por
setor, operações, prazos/datas planejadas, sequência/prioridade, responsável,
observações, status e QR).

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
- **Mesa de corte única** na primeira versão (um bloco aberto por vez); recursos
  paralelos de corte ficam como extensão futura. *(Em revisão: o estudo 03 propõe
  bloco aberto por recurso — CNC e balancim — desde a primeira versão.)*
- **Carona com troca de ferramental:** a regra acima permite inserir OP de outra
  referência no bloco se houver setup de facas disponível. Posso restringir a
  carona a mesma referência se você preferir — recomendo permitir, pelo seu exemplo
  de aproveitar o couro preto.
- **OP inteira:** a primeira versão insere a OP completa (com lote mínimo); não há
  divisão de um pedido entre o bloco aberto e o próximo. *(Em revisão: o estudo 03
  mantém a OP inteira no planejamento, mas propõe cortar e liberar em lotes de
  transferência — bundles — por tamanho.)*
- **Emissão automática:** na simulação o talão é sempre emitido ao liberar; num modo
  real, pode haver aprovação manual opcional antes da impressão.
- **Coisas para validar:** regra de contagem do SLA (primeiro dia útil seguinte,
  18h), lead time de 2 dias úteis = 32 horas-operacionais, e a chave de
  compatibilidade do bloco (material + cor).
