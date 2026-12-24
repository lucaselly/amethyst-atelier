# Estudo: equipamentos por setor, carona no corte e granularidade dos talões

Status: **recomendações validadas em 23/12/2026** (seção 7). As hipóteses e os
desenhos de experimento abaixo serão testados no simulador para a calibração fina
(política de carona P0–P3, margem da janela, tamanho do bundle); as premissas
provisórias de "mesa de corte única" e "um QR por OP" foram substituídas pelo bloco
aberto por recurso e pelo talão híbrido (OP + bundles) em
[Sequenciamento contínuo](02-sequenciamento-continuo.md).

## 1. Perguntas que este estudo precisa responder

1. **Frota:** quais equipamentos existem em cada setor, em que quantidade, com que
   capacidade e compatibilidade com cada família de produto?
2. **Carona:** em que condições vale a pena inserir uma nova OP no bloco de corte
   aberto, e em qual recurso (CNC, balancim etc.)? Quando a carona ajuda (menos setup,
   menos troca de material, SLA melhor) e quando atrapalha (fila, atraso, retrabalho)?
3. **Talões:** qual a granularidade certa de emissão e leitura — um talão por OP,
   um por lote de transferência (*bundle*) ou um por par? Como equilibrar controle de
   fluxo, custo de impressão/leitura e simplicidade operacional?

## 2. O que a literatura e a prática do setor mostram

> Nível de evidência: parte das fontes é acadêmica (revisada por pares) e parte é
> prática de setor (fornecedores e conteúdo técnico). As fontes de prática orientam o
> desenho; as acadêmicas sustentam os mecanismos. Nenhum número de fornecedor será
> tratado como verdade absoluta — as capacidades serão calibráveis na base sintética.

### 2.1 Bundle (lote de transferência) e controle de fluxo

- Na prática do calçado, os componentes cortados são agrupados em **bundles** com
  segregação rígida por tamanho; cada bundle leva uma identificação (tamanho, estilo,
  cor, quantidade, lote de corte) e os tamanhos não devem ser misturados [1][2]. O
  tamanho típico citado para calçado é **6 ou 12 pares por bundle**, ajustado ao
  estilo e à capacidade da linha de costura; para peças de vestuário, a referência é
  15–30 peças [1][3].
- Sistemas de WIP no calçado usam **romaneios/talões de corte e cartões de trabalho
  com código de barras/QR**, com leitura de entrada e saída em cada departamento,
  registrando aceitos e rejeitados por tamanho [2]. O *cutting slip* (talão de corte)
  é gerado a partir do pedido e **pode misturar tamanhos na proporção da grade**, e
  ainda pode ser desdobrado por componente/seção (cabedal, forro, sintético); já o
  *job ticket* que segue com o bundle costuma carregar **um tamanho** [2]. Essa
  separação entre "documento do pedido, com grade" e "documento do lote, com um
  tamanho" é a mesma lógica do modelo híbrido proposto na seção 5. As leituras
  permitem ver onde os pares estão, quanto tempo estão parados e onde há refugo.
- O **Sistema de Produção em Lotes** é o modelo tradicional de produção em massa;
  sistemas de produção unitária (*Unit Production System*) foram adotados em contextos
  de personalização em massa, com outro trade-off de controle e flexibilidade [8].
- A produção por **fluxo contínuo em peça única** (*one-piece flow*) reduz WIP e
  espera, mas o próprio Lean Institute reconhece o fluxo em **lotes pequenos e
  consistentes** como alternativa prática quando a peça única não é viável [9].

### 2.2 Lot streaming e tamanho de lote

- *Lot streaming* é dividir um lote de produção em sublotes menores para que
  operações de etapas diferentes se sobreponham no tempo. A revisão de Chang e Chiu
  (2005) consolida o campo e mostra o trade-off: sublotes menores aceleram o fluxo e
  reduzem WIP, mas aumentam manuseio, setups e coordenação [4].
- Simulações do sistema de bundle progressivo em vestuário já eram usadas nos anos
  1990 para estudar equilíbrio de linha, variabilidade de operadores e falhas [5].
- No estudo de Bongomin *et al.* (2020), **tamanho de bundle**, política de liberação
  de ordens, atribuição de tarefas, número de máquinas e ajudantes foram testados em
  conjunto numa linha de calças; o melhor conjunto de fatores elevou o throughput em
  28,6% [6]. O resultado não é "bundle pequeno sempre ganha"; mostra que o tamanho de
  lote precisa ser calibrado junto com o resto do sistema, preferencialmente por
  simulação.
- Para calçado, Moreira (2021) propõe dimensionamento de lotes para equilibrar a
  produção ao longo das semanas em uma empresa de calçados de segurança, citando a
  necessidade de linhas flexíveis para pedidos de tamanhos variados [7].

### 2.3 Equipamentos e capacidade

- O guia de fornecedor BSM India dá ordens de grandeza de capacidade por
  equipamento: prensa hidráulica de corte 80–120 pares/h, corte CNC 200–350 pares/h,
  costura industrial manual 15–25 pares/h/operador, montagem (lasting) 120–180
  pares/h, prensa de solado 150–250 pares/h, acabamento manual 200–300 pares/h [10].
  São valores de catálogo, para um conjunto específico de operações; não dá para
  transportá-los direto para uma linha de couro com muitas operações de costura por
  par.
- A Tenghong descreve a frota típica por etapa (corte: prensas hidráulicas, braço
  oscilante, cabeça viajante, sistemas automáticos; preparação do cabedal: chanfro,
  dobra, puncionamento, ilhoses; montagem: biqueira, laterais, calcanhar,
  aquecimento/resfriamento; solagem: escovação, colagem, ativação, montagem e prensa
  de solado; acabamento: polimento, limpeza, revisão) e reforça que a escolha é por
  **processo**, não por máquina isolada [11].
- Consequência para o nosso modelo: capacidade por setor é a soma de recursos com
  compatibilidades diferentes; um setor não é um recurso único. A carona no corte só
  faz sentido se o bloco aberto for rastreado **por recurso compatível** (ex.: CNC 1,
  CNC 2, balancim 1, balancim 2), e não apenas por "Corte".

## 3. Frota proposta para a Amethyst Atelier (base sintética)

Premissas: fábrica em Ivoti/RS, 2 turnos de 8h, produtos femininos em couro, mix de 7
categorias, grade 33–40, volume de referência de 300–450 pares/dia (a calibrar). A
frota é uma **proposta inicial**; quantidades e capacidades vão para o dicionário de
dados e podem ser ajustadas por cenário.

### 3.1 Corte

| Recurso | Qtd. | Uso principal | Compatibilidade | Capacidade nominal (modelo) | Setup / troca |
|---|---:|---|---|---|---|
| Sistema de Corte Automático Comelz CT-M (mesa CNC com faca oscilante e nesting ótico) | 2 | Corte digital de cabedais em couro liso, camurça e envernizado, forros e reforços | Cabedal das 7 categorias; peças complexas com alta otimização de aproveitamento (nesting) | 50–70 pares/h por máquina (valor efetivo considerando o conjunto completo de peças do cabedal e posicionamento de peles) | Troca de material/cor (peles): 10–15 min; troca de programa/referência (arquivo digital): 2–3 min; sem faca física |
| Balancim com Ponte Hidráulica 20 Toneladas Westman | 2 | Corte de componentes pesados, solas, palmilhas, contrafortes e tiras usando facas de corte | Componentes estruturais e solados; materiais espessos (couro sola, borracha, EVA) | 45–60 pares/h equivalente por OP (maior força e estabilidade de corte em ponte com faca acoplada) | Troca de faca de corte: 3–5 min; ajuste de pressão/curso: 5 min; troca de material: 5–10 min; exige gaveta de facas ferramental |
| Máquina de chanfro/desbaste (skiving) | 2 | Afinar bordas de couro antes da costura | Cabedais e forros que exigem dobra/união | 25–35 pares/h | Troca de material/cor e ajuste: 5–10 min |
| Mesa de conferência e classificação de peças | 2 | Conferir tamanho, qualidade e separar por lote | Todos | 30–40 pares/h (manual) | — |

Observações de modelagem:

- O corte do cabedal (CNC) e o corte de componentes menores (balancim) podem ser
  **suboperações paralelas** do setor Corte, ambas precedendo a Costura; o chanfro
  entra onde o roteiro da referência exigir. O roteiro por referência passa a dizer
  quais suboperações existem, em que recurso podem rodar e por quanto tempo.
- O CNC tem troca de material/cor como setup caro e troca de referência barata; o
  balancim tem troca de faca como setup intermediário (e exige ferramental). Isso
  muda a inferência de "bloco": no CNC, a carona de outra referência no mesmo
  material/cor é barata; no balancim, depende de a faca estar disponível e do tempo de
  troca.
- Um modelo de "bloco aberto por recurso" (não por setor) é a hipótese a testar.

**Checagem de ordem de grandeza (16h/dia; demanda de referência de 400 pares/dia):**

| Recurso | Capacidade diária (qtd × pares/h × 16h) | Utilização a 400 pares/dia |
|---|---|---:|
| Comelz CT-M (2) | 1.600–2.240 pares/dia | 18–25% |
| Balancim Westman 20T (2) | 1.440–1.920 pares/dia | 21–28% |
| Chanfro (2) | 800–1.120 pares/dia | 36–50% |
| Mesa de conferência (2) | 960–1.280 pares/dia | 31–42% |

O Corte tem folga de capacidade na operação normal — o que é coerente com o desenho
(Costura como gargalo). Por isso, na frota base, a carona é uma decisão de **setup,
perda de material e janela de tempo**, não de capacidade. Capacidade de corte só
aperta em cenários de estresse (parada de um recurso, turno reduzido ou mix mais
dependente de faca), que entram no experimento da seção 4.2. As capacidades são
calibráveis e serão verificadas contra o lead time de 2 dias úteis no simulador.

### 3.2 Costura (gargalo)

| Recurso | Qtd. | Uso principal | Capacidade nominal (modelo) |
|---|---:|---|---|
| Reta plana (lockstitch) | 6 | Pesponto de forro, união de componentes planos | 20–25 pares/h por operação |
| Pós-leito 1 agulha | 6 | Costura de cabedal em superfícies curvas/estruturadas | 18–24 pares/h por operação |
| Pós-leito 2 agulhas | 2 | Pesponto duplo, enfeites e reforços | 15–20 pares/h por operação |
| Zigue-zague | 2 | União elástica/acabamento de bordas | 18–22 pares/h por operação |
| Interloque/coladeira | 2 | Forros e partes que exigem sobreposição de borda | 20–25 pares/h por operação |
| Mesas de apoio manual (marcar, colar, revisar) | 2 | Apoio às operações de costura | 25–30 pares/h |

Capacidade agregada alvo: **350–400 pares/dia** em 2 turnos, com 18 máquinas de
costura (6+6+2+2+2; mais 2 mesas de apoio manual, total de 20 recursos no setor) e
eficiência média de 75–80%. Em números: 18 × 16h × 60 min × 0,78 ≈ **13.500
minutos-máquina/dia**; para 350–400 pares/dia, o conteúdo de trabalho de costura por
par fica em **34–38 min** (cerca de 10–14 operações de costura de 2,5–3,5 min por
par, conforme a categoria). A carga real de costura por par será calibrada por
categoria (ex.: sapatilha menos operações; bota com elástico ou solado mais
operações) de modo que a Costura seja o gargalo e ainda assim o lead time de 2 dias
úteis sem fila seja factível. A Costura é o gargalo do modelo por decisão de
projeto, não por acidente.

### 3.3 Pré-montagem

| Recurso | Qtd. | Uso principal | Capacidade nominal (modelo) |
|---|---:|---|---|
| Estação de colagem de contraforte/biqueira (com aplicador) | 2 | Reforços e preparação do cabedal | 40–60 pares/h |
| Forno de ativação de adesivo | 1 | Ativação térmica antes da montagem | 60–80 pares/h |
| Máquina de lixar/escovar bordas (rebarbadeira) | 2 | Regularizar bordas e preparar aderência | 35–50 pares/h |
| Mesas de preparação manual | 2 | Vincar, revisar, posicionar peças | 35–45 pares/h |

### 3.4 Montagem

| Recurso | Qtd. | Uso principal | Capacidade nominal (modelo) |
|---|---:|---|---|
| Máquina de montagem de biqueira (toe lasting) | 1 | Puxar e fixar cabedal na forma | 55–75 pares/h |
| Máquina de montagem de calcanhar/laterais (heel/side lasting) | 1 | Fixar calcanhar e laterais | 55–75 pares/h |
| Prensa de solado (hidráulica) | 2 | Colar e prensar solado | 50–70 pares/h cada |
| Forno de ativação / túnel de resfriamento | 1+1 | Ativar adesivo e estabilizar | 60–80 pares/h |
| Mesa de colocação de palmilha/apoio | 2 | Apoio manual | 50–60 pares/h |

### 3.5 Acabamento

| Recurso | Qtd. | Uso principal | Capacidade nominal (modelo) |
|---|---:|---|---|
| Estação de lixamento e polimento de solas/bordas | 2 | Acabamento mecânico | 40–55 pares/h |
| Máquina de escovação/limpeza | 1 | Limpeza final | 60–80 pares/h |
| Cabine de acabamento/spray | 1 | Correções de cor e proteção | 45–60 pares/h |
| Mesas de controle visual | 2 | Inspeção e pequenos reparos | 50–65 pares/h |

### 3.6 Embalagem/Expedição

| Recurso | Qtd. | Uso principal | Capacidade nominal (modelo) |
|---|---:|---|---|
| Bancada de embalagem | 2 | Caixa, papel, etiqueta, lacre | 60–80 pares/h cada |
| Esteira de conferência e pesagem | 1 | Conferir OP/pedido e conferir códigos | 70–90 pares/h |
| Estação de expedição/coleta | 1 | Consolidar caixas, gerar romaneio e liberar coleta | 80–100 pares/h |

### 3.7 Como a frota entra no modelo de dados

- `equipamentos`: tipo/modelo de máquina, setor, quantidade, capacidade nominal e
  atributos (mesa, faca, nesting, etc.).
- `equipamento_operacoes`: quais operações cada tipo de equipamento pode executar,
  para quais categorias/referências, com minutos por par e tempo fixo.
- `recursos_produtivos`: as unidades físicas (ex.: `CNC-01`, `CNC-02`, `BAL-01`,
  `BAL-02`), para que o sequenciador escolha o recurso e a leitura de QR registre em
  qual máquina o lote foi processado.
- `roteiro_operacoes`: por referência/categoria, a sequência de operações e recursos
  elegíveis; o setor passa a ser uma visão agregada dos recursos.

## 4. Estudo da carona: hipóteses e desenho

### 4.1 Hipóteses

- **H1:** com a mesma janela de tempo e sem atrasar OPs liberadas/críticas, inserir
  uma OP compatível no bloco aberto reduz trocas de material/cor e minutos de setup
  por par, especialmente quando a OP candidata é pequena (MTO).
- **H2:** o ganho é maior quando o pedido compatível chega **antes** de o bloco
  fechar; com o fechamento preguiçoso, quanto mais longo o bloco, maior a chance de
  carona, mas maior o risco de atrasar a próxima configuração.
- **H3:** a carona em recurso diferente do previsto (ex.: usar balancim em vez de CNC
  para uma peça compatível) só compensa se o roteiro permitir e se o recurso
  alternativo estiver ocioso; senão, aumenta fila.
- **H4:** carona sem limite de janela ou sem proteção de OPs críticas aumenta o
  atraso de SLA em cenários de alta carga; a política ótima deve depender da carga e
  da fração de pedidos MTO.

### 4.2 O que será comparado

Políticas de carona no bloco aberto, por recurso:

| Política | Descrição |
|---|---|
| P0 — sem carona | Novas OPs só entram em blocos futuros ou novos blocos. |
| P1 — mesma referência | Só entra se for o mesmo material/cor e a mesma referência (sem troca de faca/programa). |
| P2 — mesmo material/cor | Entra qualquer referência com mesmo material/cor, pagando setup de faca (balancim) ou programa (CNC) se houver tempo. |
| P3 — P2 com trava de janela | Como P2, mas só se a OP couber com margem mínima (ex.: 15, 30 ou 45 min) antes do fim do bloco. |

O desenho experimental varia:

- **carga do sistema** (demanda em relação à capacidade da Costura): 70%, 85% e
  95% (≈ 280 a 450 pares/dia, conforme a capacidade calibrada). A utilização do
  Corte será reportada em cada réplica: na frota base ela fica abaixo de 50%
  (seção 3.1), então o efeito de capacidade no Corte é testado nos cenários de
  estresse abaixo;
- **cenário de frota**: 2 Comelz CT-M + 2 balancins (base), 1 Comelz CT-M + 2 balancins,
  2 Comelz CT-M + 1 balancim e 1 Comelz CT-M + 1 balancim (indisponibilidade/turno reduzido), para
  separar efeito de capacidade de efeito de setup;
- **mix de categorias**: mais botas (mais carga de CNC) vs. mais sapatilhas e
  sandálias (mais carga de balancim/facas);
- **tamanho de bloco / janela**: sem fechamento preguiçoso vs. fechamento
  preguiçoso com limite de ociosidade.

Métricas de resposta (por réplica, com a mesma seed para reduzir variância):

- aderência ao SLA de 4 dias úteis e ao D-7;
- atraso ponderado e tempo médio de fluxo;
- minutos de setup no corte (troca de material/cor, faca/programa);
- WIP médio e máximo no corte e na costura;
- proxy de perda de material por troca de configuração;
- nº de OPs em carona, tempo de carona acrescido a cada OP e atraso atribuído à
  carona;
- utilização dos recursos.

Critério de decisão: primeiro garantir SLA/D-7; entre políticas que preservam o
SLA, escolher a de menor custo (setup + perda proxy) e menor WIP. O resultado será
publicado em notebook + página de documentação, com a política adotada registrada em
ADR.

### 4.3 Regra operacional proposta (a validar no experimento)

A leitura das fontes e da frota leva a uma regra aplicada **por recurso de corte**
(CNC-01, CNC-02, BAL-01, BAL-02), e não ao setor Corte como um todo:

1. **Bloco aberto por recurso.** Cada recurso tem seu próprio bloco aberto
   `(material, cor, referência/faca vigente, fim planejado)`. A OP só pode pegar
   carona no recurso cujo roteiro a aceita.
2. **Compatibilidade.** No CNC: mesma configuração (material + cor) e qualquer
   referência, com troca de programa de 3–5 min. No balancim: mesma configuração e
   mesma faca (ideal) ou faca disponível em estoque, com troca de 5–10 min.
3. **Encaixe com margem.** A OP candidata (setup + corte) precisa caber no tempo
   restante do bloco com margem de segurança `m` (15, 30 ou 45 min no experimento).
4. **Proteção do que já foi prometido.** A inserção não pode empurrar o fim de
   nenhuma OP já liberada nem de OP crítica (MTO em risco de SLA ou lote de
   lançamento com D-7 em risco) para além do prazo. O CP-SAT revalida o impacto no
   horizonte móvel antes de confirmar.
5. **Prioridade entre candidatos.** Se mais de uma OP compatível couber, entra
   primeiro a de maior urgência (prazo/SLA) e, no empate, a que deixa menor sobra de
   janela (*best fit*), preservando o bloco para o que é crítico.
6. **Fechamento.** O bloco só fecha quando não há candidato compatível que passe nos
   testes 3–5; aí o recurso troca de configuração (setup de material/cor). É o
   "fechamento preguiçoso" adaptado a vários recursos.
7. **Assimetria entre recursos.** No CNC, a carona de outra referência é barata (só
   programa); no balancim, depende de faca física e de troca mais longa. A mesma OP
   pode pegar carona no CNC e não no balancim, ou usar um recurso alternativo
   permitido pelo roteiro (hipótese H3).

Cada inserção gera um registro de auditoria com: recurso, bloco, OP, setup evitado
estimado, atraso causado (se houver), margem restante e a política que a autorizou.

## 5. Estudo dos talões: granularidade de emissão e leitura

### 5.1 Quatro unidades que não devem ser confundidas

| Unidade | O que é | Para que serve |
|---|---|---|
| **OP (ordem de produção)** | Lote planejado de um SKU (referência + cor), com grade de tamanhos, quantidade, destino e prazo. | Planejamento, materiais, custo, promessa de entrega, rastreabilidade agregada. |
| **Lote de corte** | Subdivisão física do corte de uma OP, limitada pela capacidade do recurso, pelo encaixe do couro e pelo tamanho do bloco. | Execução do corte; pode gerar partes para um ou mais bundles. |
| **Lote de transferência (*bundle*)** | Conjunto de componentes de um mesmo tamanho, cor e referência, com quantidade fixa (ex.: até 5 ou 10 pares), que anda junto entre setores. | Movimentação física, leitura de QR em cada ponto de controle, controle de fluxo e refugo. |
| **Par** | Produto acabado (um par de sapatos). | Venda, expedição, pós-venda. |

### 5.2 Alternativas para o talão

| Alternativa | Como seria o caso de 20 pares de bota preta | Prós | Contras |
|---|---|---|---|
| **A. Um talão por OP** | 1 talão/PDF com 20 pares e grade 33–38; o lote só é "rastreado" no nível da OP. | Simples, barato; combina com o plano de corte e com o cálculo de custo. | Fluxo opaco: não dá para saber quais tamanhos já foram cortados/costurados; um atraso ou refugo contamina a OP inteira; a leitura por setor é grosseira; a costura recebe 20 pares de uma vez, gerando onda de WIP. |
| **B. Um talão por par** | 20 talões, 20 QR; ~120 leituras para a OP (6 setores × 20 pares; 240 com entrada e saída). | Rastreabilidade unitária máxima; refugo isolado por par. | Manuseio e leitura excessivos; componentes de um par não viajam separados na costura; risco de perda de etiqueta; não resolve o problema real (o controle de fluxo é por lote/bundle, não por par). |
| **C. Híbrido: talão da OP + etiquetas de lote (*bundle*)** | 1 talão-capa da OP (grade completa) + etiquetas de lote por tamanho, até N pares cada. Ex.: com N=6 e grade 33:2, 34:4, 35:5, 36:4, 37:3, 38:2 → 6 etiquetas (2, 4, 5, 4, 3, 2 pares). Se os 20 pares fossem todos do tamanho 35 → 4 etiquetas (6, 6, 6, 2). | Controle de fluxo por bundle, com rollup automático para a OP; leituras e impressão em quantidade razoável; segregação por tamanho (evita mistura); um problema de qualidade afeta no máximo o bundle; libera a costura em partes, sem esperar a OP inteira. | Exige mais um nível no modelo de dados e regra de fechamento/liberação de bundle; é preciso treinar o operador a ler o QR do bundle, não só o da OP. |
| **D. Talão de OP com QR e apontamento manual de progresso por tamanho** | 1 talão, operador informa quanto de cada tamanho está pronto. | Sem etiquetas extras; papel mínimo. | Depende de apontamento manual, sujeito a erro e atraso; não acompanha o bundle fisicamente; WIP continua invisível em tempo real. |

### 5.3 Recomendação preliminar

**Alternativa C — modelo híbrido em dois níveis**, por ser o que concilia as
evidências:

- Segregação por tamanho e bundle de 6–12 pares são prática consolidada no
  calçado [1][2]; o *bundle ticket* com QR/barcode em cada departamento é o que gera
  WIP em tempo real [2].
- O *lot streaming* mostra que subdividir o lote em sublotes menores permite
  sobrepor operações e reduzir o tempo de fluxo, com custo de manuseio que cresce
  quando o sublote fica pequeno demais [4]. Por isso o tamanho do bundle é uma
  **variável de estudo**, não uma constante escolhida no chute.
- O sistema unitário (um por par) só se justifica em contextos de personalização em
  massa/rastreabilidade unitária [8]; para um par de calçado de couro, as peças de
  um mesmo par já viajam juntas como um conjunto, então o "par" não é a unidade
  natural de movimentação na costura.

**Regras preliminares:**

1. A OP continua sendo a unidade de planejamento; **1 talão da OP** (capa de
   produção, com grade completa, roteiro, prazos e QR-mestre) é emitido quando a OP
   entra no bloco de corte.
2. A OP é dividida em **lotes de transferência por tamanho**, cada um com no máximo
   `N` pares (`N` inicial de 6 para categorias de couro/bota e 12 para categorias
   mais simples, seguindo a referência de 6/12 pares [1]; calibrável). Cada bundle
   tem **etiqueta própria com QR**, impressa
   quando o bundle é fechado na saída do corte (ou na entrada da costura).
3. As leituras de entrada/saída dos setores são feitas **no QR do bundle**; o
   sistema soma os bundles para dar o status da OP e da grade de tamanhos.
4. Refugo/retrabalho é registrado por bundle e tamanho; a OP acompanha o saldo.
5. Um lote de corte pode gerar vários bundles (ou parte de um); a relação
   `lote_corte ↔ bundle` é registrada para rastrear o couro utilizado.
6. Não haverá QR por par na primeira versão. Se um estudo posterior de
   personalização em massa mostrar necessidade, o modelo já está preparado.

### 5.4 O caso dos 20 pares de bota preta

Cenário: OP de 20 pares, couro liso preto, bota, grade 33:2 / 34:4 / 35:5 / 36:4 /
37:3 / 38:2; a capacidade do corte não permite cortar todos os pares de uma vez
(ex.: dois ciclos de corte).

- **Documento 1 — talão da OP:** 1 PDF com número da OP, 20 pares, grade, roteiro,
  prioridade, prazos, responsável e QR-mestre. Serve para liberar e gerir a OP.
- **Documentos 2..7 — etiquetas de bundle:** 6 etiquetas (uma por tamanho, até 6
  pares cada), com QR próprio, tamanho, quantidade, referência/cor e número da OP.
  Cada uma pode ser lida independentemente em todos os setores.
- Se os 20 pares fossem todos do tamanho 35, seriam 4 etiquetas (6, 6, 6, 2), não 20.
- Ordem de grandeza das leituras (1 leitura por setor × 6 setores): talão único por
  OP = 6; híbrido = 36 (6 bundles × 6 setores); por par = 120. Com entrada e saída
  em cada setor, dobre os números. O híbrido fica no meio, com o nível de controle
  que o fluxo realmente precisa.
- À medida que cada bundle fica pronto no corte, ele é liberado para a costura; a
  costura não precisa esperar os 20 pares. O painel mostra a OP como 35% concluída
  (7 de 20 pares) e os bundles em cada setor.

O que o simulador vai testar:

| Fator | Níveis |
|---|---|
| Granularidade | talão só por OP; híbrido (OP + bundle); por par (apenas como referência de custo/benefício) |
| Tamanho do bundle | 2, 6, 12, 20 pares (ou "OP inteira") |
| Segregação por tamanho | bundle por tamanho vs. bundle misto (para verificar o efeito no controle) |
| Mix de pedidos | pedidos MTO pequenos (5–20 pares) vs. lotes MTS grandes (50–150 pares) |
| Carga | 70%, 85%, 95% |

Métricas: tempo de fluxo e lead time de produção; SLA/D-7; WIP por setor; nº de
etiquetas/leituras/horas de manuseio; perda de rastreabilidade (pares não
identificados); tempo de reimpressão; defeito contido por bundle; aderência do
corte à capacidade. Critério: melhor equilíbrio entre controle de fluxo e custo
operacional, com SLA como restrição.

### 5.5 Impactos no modelo de dados e nos documentos (se aprovado)

- **Documentos:** um registro em `taloes` de tipo `op` (o talão-capa, emitido quando
  a OP entra no bloco de corte, com a grade completa e QR-mestre) e etiquetas de
  tipo `bundle` (emitidas quando o bundle é fechado na saída do corte, com um
  tamanho e QR próprio). Cada bundle tem `op_id`, `lote_corte_id`, `tamanho`,
  `quantidade`, `talao_id`, `status`.
- **Leituras:** `eventos_qr` passa a apontar para o `talao_id` do bundle (e deriva
  `op_id`). A OP não é lida diretamente nos setores; o status dela é um rollup dos
  bundles (soma de `quantidade` por estado). Leitura do QR do talão-capa é aceita
  como "OP inteira" apenas por escolha explícita do operador (fallback manual).
- **Relação corte ↔ bundle:** `lotes_corte` registra quais bundles saíram de cada
  ciclo de corte, permitindo rastrear o couro/lote de material.
- **Refugo e retrabalho:** registrados por bundle e tamanho; o saldo da OP é
  recalculado (20 pares − refugo), com nova versão de bundle se houver reposição.
- **Frota:** novas tabelas `equipamentos`, `recursos_produtivos` e
  `roteiro_operacoes` (por referência/categoria); `blocos_corte` ganha
  `recurso_id`; `blocos_corte_ops` ganha `recurso_id` e o custo de setup estimado.
- **Compatibilidade com a versão preliminar:** o talão único por OP descrito em
  [Sequenciamento contínuo](02-sequenciamento-continuo.md) vira o talão-capa (o
  QR-mestre e o versionamento continuam iguais); o que muda é que a leitura em campo
  passa a ser no bundle e o status é agregado.

## 6. Plano de execução do estudo

1. **Especificar a frota** e o dicionário de dados de equipamentos/roteiros (este
   documento + base sintética).
2. **Implementar no simulador** os recursos por setor, os roteiros alternativos de
   corte e o modelo de bundles (OP → bundles → leituras).
3. **Rodar os experimentos** de carona (P0–P3 × carga × mix × frota) e de talões
   (granularidade × bundle × mix × carga), com seeds fixas e common random numbers.
4. **Publicar resultados**: notebook executado, tabelas, gráficos e ADR com a
   política escolhida; o código dos experimentos fica versionado no repositório.
5. **Só então** congelar as regras finais em `02-sequenciamento-continuo.md` e no
   dicionário de dados.

## 7. Decisão recomendada e validada (23/12/2026)

Depois das fontes e das contas de ordem de grandeza, a recomendação foi levada ao
usuário e **validada** com as seguintes decisões:

1. **Frota — aprovada como base sintética:** 2 CNCs + 2 balancins (mais chanfro e
   conferência) no Corte, e a frota das seções 3.2–3.6; a Costura é o gargalo por
   desenho e o Corte fica com folga de capacidade na operação normal (seção 3.1).
   Capacidades nominais e tempos de setup são calibráveis no simulador.
2. **Carona — aprovada a regra do bloco aberto por recurso:** CNC e balancim têm
   blocos independentes; mesma configuração material/cor, encaixe com margem de
   segurança (15/30/45 min no experimento), proteção das OPs liberadas/críticas e
   prioridade por urgência (*best fit* no empate), conforme a seção 4.3. A
   calibração fina (política P0–P3, margem `m`, mix e cenários de frota) sai do
   experimento e vira ADR.
3. **Talões — aprovado o modelo híbrido em dois níveis:** 1 talão-capa por OP
   (emitido ao entrar no bloco, com a grade completa) + **etiquetas de bundle por
   tamanho** (1 QR por bundle, lidas em todos os setores; a OP é o rollup). Para o
   exemplo dos 20 pares de bota preta (seção 5.4): 1 talão + 6 etiquetas (2, 4, 5,
   4, 3, 2 pares) com N=6.
4. **Bundle — premissa inicial aprovada:** 6 pares por bundle em couro/bota e 12
   nas categorias simples; o experimento testa 2, 6, 12 e 20 pares. A premissa "OP
   inteira sem divisão" foi substituída por "OP inteira no planejamento, mas cortada
   e liberada em bundles por tamanho".

As decisões já foram refletidas em
[Sequenciamento contínuo](02-sequenciamento-continuo.md), no
[modelo de dados](01-modelo-dados.md) (seção 11) e na
[especificação](00-especificacao.md) (seção 8). O que continua em aberto é apenas a
calibração fina pelos experimentos do plano de execução (seção 6).

## 8. Referências

Acesso em 23/12/2026.

1. THE FOOTWEAR EDGE. **Cut Component Bundling After Cutting/Clicking – Stitching
   Process Series**. https://thefootwearedge.com/cut-component-bundling-08
   (prática de setor: segregação por tamanho, bundles de 6/12 pares, identificação
   por código de barras, tamanho de bundle vs. WIP).
2. TPCS. **WIP Tracking in Shoe Factories: How QR Codes and Barcodes Show Every Pair
   on the Floor**. https://tpcstech.com/blog/wip-tracking-in-shoe-factories
   (fornecedor de ERP: cutting slips, input/output codes, bundles com um ou mais
   tamanhos, leitura por departamento, aceitos/rejeitados por tamanho).
3. NOSK.LIFE. **Bundling — GARMENT TECH Ed Stage 23**.
   https://garmenteched.com/garment-technology/stage/bundling (material educativo;
   bundle tickets, RFID, tamanhos típicos de 15–30 peças em vestuário).
4. CHANG, J. H.; CHIU, H. N. **A comprehensive review of lot streaming**.
   *International Journal of Production Research*, 43(8), 1515–1536, 2005.
   https://doi.org/10.1080/00207540412331325396
5. FOZZARD, G.; SPRAGG, J.; TYLER, D. **Simulation of flow lines in clothing
   manufacture. Part 1: model construction**. *International Journal of Clothing
   Science and Technology*, 8(4), 17–27, 1996.
   https://doi.org/10.1108/09556229610123982
6. BONGOMIN, O.; MWASIAGI, J. I.; NGANYI, E. O.; NIBIKORA, I. **Simulation
   metamodeling approach to complex design of garment assembly lines**. *PLOS ONE*,
   15(9): e0239410, 2020. https://doi.org/10.1371/journal.pone.0239410
7. MOREIRA, C. A. V. **Production Planning and scheduling in the Footwear
   Industry**. Dissertação de mestrado, Instituto Politécnico do Porto / INESC TEC,
   2021. https://recipp.ipp.pt/entities/publication/9e38bcdd-cc76-41c3-81b6-b09b73ba2e6f
8. SENANAYAKE, M. M. **Mixed Mass Production and Mass Customization: Best
   Practices for Apparel**. Tese de doutorado, North Carolina State University,
   2004. https://repository.lib.ncsu.edu/items/9f784f56-5bf1-44be-b6e1-f995c4d77fb7/full
9. LEAN INSTITUTE BRASIL. **One-piece flow**.
   https://lean.org.br/leanweb/en/conceitos/44/single-piece-flow
10. BSM INDIA. **Footwear Machine Capacity Guide: Pairs Per Hour by Model**.
    https://footwearmakingmachines.com/footwear-machine-capacity-guide (dados de
    fornecedor; ordem de grandeza).
11. TENGHONG MACHINERY. **Machines Used in Shoe Making: Complete List for New
    Manufacturers**.
    https://www.tenghongmachinery.com/machines-used-in-shoe-making-complete-list-for-new-manufacturers
    (categorias de equipamentos e seleção por processo).
12. COMELZ. **CT-M Series: Automatic Leather Cutting Systems with Optical Scanning & Nesting**. 
    Especificações técnicas de fabricante para sistemas automáticos de corte CNC com faca oscilante e otimização de aproveitamento de couro em calçados.
13. WESTMAN. **20-Ton Bridge Hydraulic Cutting Press**. 
    Especificações técnicas de prensas hidráulicas de corte em ponte de 20 toneladas para componentes pesados, solas e palmilhas em marikina/setor calçadista.
