# Arquitetura de Modelos e Regras de Economia de Tokens

Este documento define a estrategia de utilizacao de modelos e governanca de tokens para o projeto Python + Power BI.

## 1. Distribuicao de Modelos

- **Agente Principal (`build`) / `small_model`**: Google AI Studio (`google/gemini-3.5-flash-lite`)
  - **Funcao**: Gerenciamento de tarefas, coordenacao, analises leves e operacoes diretas na pasta atual.
  - **Restricoes**: Teto rigido de TPM (Tokens Por Minuto). Proibido ler arquivos gigantes ou rodar comandos recursivos.
- **Subagente Especialista (`@especialista-nvidia`)**: NVIDIA NIM (`nvidia/z-aiglm-5.3-flash`)
  - **Funcao**: Desenvolvimento de scripts Python complexos, transformacoes de dados e logica pesada.
  - **Vantagem**: 40 requisições por minuto sem travas diárias severas, ideal para codigo robusto.
- **Subagente de Contingencia (`@reserva-openrouter`)**: OpenRouter (`openrouter/openrouter/free`)
  - **Funcao**: Fallback automatico caso a NVIDIA apresente instabilidade ou timeout.
  - **Restricoes**: Limite de 50 requisicoes/dia no plano gratuito.

## 2. Regras de Higiene e Economia

1. **Sem varreduras recursivas**: Nunca executar `Get-ChildItem -Recurse` ou buscar em todo o disco. Focar estritamente nos arquivos da pasta de trabalho (`C:\Users\lukse\Desktop\Uso\projetos`).
2. **Delegação cirúrgica**: Tarefas pesadas vao para o `@especialista-nvidia`.
3. **Respostas concisas**: Menos verbosidade, mais acao direta.
4. **Higiene de Sessao**: Avisar o usuario ao concluir etapas principais para executar `/compact` ou `/new` e limpar o contexto.
