"""Previsão de lançamento de coleções (docs/08).

Pipeline: carregar → atributos → análogos → curva → escala → abertura →
lote D-7 → (backtest) → rodada de auditoria.
"""

from __future__ import annotations

__all__ = ["config", "dados", "similaridade", "curva", "escala", "abertura", "backtest"]
