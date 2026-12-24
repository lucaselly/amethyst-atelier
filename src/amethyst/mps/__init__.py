"""MPS e abastecimento da rede (docs/10): produção, carga × capacidade e PAB.

Pacote determinístico (sem ``random``/``numpy.random``, §8.4): ondas de reposição
nacionais por SKU, nivelamento do lote em L semanas, carga por setor com alertas,
abertura por loja, fluxo do CD/site, sinais de remanejamento e backtest âncora.
"""

from __future__ import annotations

__all__ = [
    "backtest",
    "calendario",
    "cli",
    "config",
    "dados",
    "lojas",
    "nivelamento",
    "ondas",
    "rodadas",
    "sinais",
    "site",
]
