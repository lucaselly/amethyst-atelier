# Estudo: Mix de Alta Variedade (700+ SKUs), Demanda de Cauda Longa e Restrição de Formas na Montagem

## 1. Contexto Operacional Real
Na operação real de e-commerce e lojas próprias de calçados femininos (DTC):
- **SKUs Ativos**: ~700 SKUs ativos simultaneamente no site e vitrines.
- **Volume por SKU**: Demanda diária altamente fragmentada. A esmagadora maioria dos SKUs tem venda diária de **1 a 3 pares** (muitos com 1 par isolado), com raros *best-sellers* ultrapassando 10 pares/dia.
- **Impacto na Produção**:
  - **Corte**: Exige alta flexibilidade e formação de blocos mistos (*carona*) frequentes para evitar ociosidade ou lotes unitários antieconômicos.
  - **Costura**: Trocas constantes de modelo, cor e pesponto, exigindo versatilidade dos operadores e gestão rigorosa de WIP.
  - **Montagem (Lasting) e Formas**: É o ponto crítico de capacidade física de imobilização. Cada par em montagem precisa de uma **forma de calçado** (do tamanho 33 ao 40) durante o processo de conformação e secagem/resfriamento. Com alta variedade de SKUs e lotes pequenos (ex: bundles de 2 a 6 pares), as **formas de determinados numerações (ex: 37 e 38)** tornam-se o verdadeiro gargalo de imobilização, gerando filas independentes da capacidade nominal das máquinas de montagem.

## 2. Ajustes na Base Sintética e Modelo de Dados
1. **Expansão de SKUs**: Ampliar a geração sintética para atingir a escala de ~700 SKUs ativos na coleção vigente.
2. **Distribuição de Demanda (Cauda Longa / Zipf)**: A distribuição de vendas diárias por SKU seguirá uma curva de cauda longa, onde poucos SKUs concentram volume moderado e centenas de SKUs têm vendas pontuais de 1–3 pares/dia.
3. **Gestão de Formas na Montagem**:
   - Adicionar controle de dotação de formas por numeração (33 a 40).
   - O tempo de ocupação da forma no setor de Montagem passa a ser restrição explícita no sequenciamento (CP-SAT), simulando o tempo de permanência na estufa/conformadora até a desforma.
