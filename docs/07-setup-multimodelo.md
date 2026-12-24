# Setup multi-modelo (OpenCode + ModelScope)

Roteamento por demanda: 1 gestor + 3 especialistas + 1 reserva. Todos os
modelos abaixo foram testados via `/v1/chat/completions` em 24/12/2026
(112 ids do ModelScope; apenas 5 responderam estável).

Template versionado: `opencode.example.json` (sem segredos). Em um clone novo, copie para `opencode.json` na raiz e defina `MODELSCOPE_API_KEY` no ambiente — `opencode.json` local está no `.gitignore` e nunca deve ser commitado.

## Papéis

| Agente | Modelo (ModelScope) | Papel | Por que |
|---|---|---|---|
| `build` (gestor) | `Qwen/Qwen4-35B-A3B` | Orquestrar, quebrar tarefas, escrever docs, consolidar | Rápido (~2,2 s, 66 tok/s), responde direto sem gastar reasoning, bom em texto/plano |
| `analista` | `Qwen/Qwen3.8-27B` | Panorama do projeto, diagnóstico, KPIs de PCP, regras de negócio, modelagem de dados | Denso 27B, melhor profundidade analítica entre os disponíveis |
| `dev` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | Python, ETL, testes, DAX/Power Query, refatoração | Maior throughput (~95 tok/s) e raciocínio forte para código |
| `revisor` | `opencompass/CompassJudger-1-32B-Instruct` | QA: requisitos, riscos, checklist de aceite (read-only) | Modelo *juiz*, treinado para avaliar/criticar |
| `reserva` | `Qwen/Qwen4-35B-A3B` | Contingência quando algum especialista der 429/erro | Mesmo modelo do gestor, sempre disponível |

`especialista-nvidia` e `reserva-openrouter` continuam no config, mas **não
verificados** (sem credenciais nesta máquina).

## Fluxo

1. Pedido chega ao gestor (`build`).
2. Gestor lê `README.md`/`docs/` se faltar contexto e decide:
   - panorama/análise/PCP/KPIs → `@analista`
   - código/testes/BI → `@dev`
   - aceite/riscos/checklist → `@revisor`
3. Gestor reescreve/põe a doc e devolve resumo curto.
4. Em 429 (comum no ModelScope): repetir 1×, depois trocar pelo `@reserva`
   (ou pelo `@analista`, que também programa bem).

## Modelos descartados (agora)

- `DeepSeek-V4.1-Flash-1214` → 429 consistente (congestionado).
- `GLM-4.7-Flash`, `GLM-5.2`, `GLM-5`, `GLM-5.1` → 429/409 (sem provider).
- `nex-agi/Nex-N2.5-Pro` e `-mini` → 404 (sem acesso/rota).
- Linha `Qwen-Ambassador` e `early-access/*` → 403 (tier da conta).
- Todos os `Qwen2.5*`, `Qwen3*`, `Qwen3-Coder*`, `Qwen3-VL*`, `DeepSeek-R1*`,
  `DeepSeek-V3.2`, `DeepSeek-V4-Flash` → 409 (Magicubes esgotados).
- `PaddlePaddle/ERNIE-4.5*`, `Intern*-S1`, `InternVL3_5` → 401.
- `DeepSeek-V4-Pro*`, `DeepSeek-V4.1-Flash`, `MiniMax-M3`, `Kimi-K3.1-Pro`,
  `Qwen3.5-*`, `Step-*` → 400 ("has no provider supported").

Lista completa dos 112 ids: `data/modelscope-models.txt`.

## Observações de uso

- **Reiniciar o OpenCode** após editar `opencode.json`.
- `deepseek-ai/DeepSeek-V4.1-Flash-1017` raciocina antes de responder: em
  tarefas de código, dar `max_tokens` ≥ 1000 (com 400 ele gasta tudo em
  reasoning e devolve texto vazio).
- O `provider.modelscope.models` declara `limit` conservador (context/output)
  — ajuste se souber o limite real de cada um.
- `CompassJudger` é lento (~21 tok/s) e é modelo de julgamento: usar só para
  `revisor`, nunca como gestor.
- `iic/GUI-Owl-7B:auto` funciona (2,15 s), mas é agente de GUI: não usar em chat geral.
