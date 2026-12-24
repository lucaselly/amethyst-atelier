"""Escala do SKU e série nacional ``q*(w)`` (docs/08, §4.5)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from amethyst.previsao.config import CENARIO_BASE, CENARIO_MAIS10, ParametrosPrevisao


def escala_total(pesos: np.ndarray, totais: np.ndarray) -> float:
    """``T* = Σ π_i · T_{h_i}`` (média ponderada dos totais das análogas)."""
    vetor_pesos = np.asarray(pesos, dtype=float)
    vetor_totais = np.asarray(totais, dtype=float)
    if vetor_pesos.sum() <= 0:
        return float(vetor_totais.mean()) if len(vetor_totais) else 0.0
    return float(np.dot(vetor_pesos / vetor_pesos.sum(), vetor_totais))


def escala_blend(
    pesos: np.ndarray,
    totais: np.ndarray,
    mediana_estrato: float,
    alpha: float,
) -> float:
    """``T* = α·(média ponderada dos análogos) + (1−α)·mediana do estrato``.

    Recalibração do §4.5 motivada pela cauda longa: a média ponderada superestima
    os SKUs de baixo volume (≈56% no piso de exposição), enquanto a mediana do
    estrato (mesma definição do B1) é mais robusta nesse trecho. ``α = 1`` recupera
    a fórmula original do doc 08.
    """
    if not 0.0 <= alpha <= 1.0:
        raise ValueError(f"alpha fora de [0, 1]: {alpha!r}")
    ponderada = escala_total(pesos, totais)
    if alpha == 1.0:
        return ponderada
    if alpha == 0.0:
        return float(mediana_estrato)
    return alpha * ponderada + (1.0 - alpha) * float(mediana_estrato)


def arredondar(valor: float) -> int:
    """Arredondamento meio-para-cima determinístico (não usa o do numpy)."""
    return int(np.floor(float(valor) + 0.5))


def serie_do_sku(total: float, curva: np.ndarray, cfg: ParametrosPrevisao) -> np.ndarray:
    """``q*(w) = max(0, round(T* · C(w)))`` para ``w = 0..n_semanas-1``."""
    valores = np.asarray(curva, dtype=float)[: cfg.n_semanas]
    if len(valores) < cfg.n_semanas:
        valores = np.pad(valores, (0, cfg.n_semanas - len(valores)))
    return np.array([max(0, arredondar(total * c)) for c in valores], dtype="int64")


def fator_cenario(cenario: str, cfg: ParametrosPrevisao) -> float:
    """Multiplicador do cenário (``base`` = 1,0; ``+10`` = 1,0 + adicional)."""
    if cenario == CENARIO_BASE:
        return 1.0
    if cenario == CENARIO_MAIS10:
        return 1.0 + cfg.cenario_adicional
    raise ValueError(f"cenário desconhecido: {cenario!r}")


def aplicar_cenario(serie: np.ndarray, cenario: str, cfg: ParametrosPrevisao) -> np.ndarray:
    """Escala a série nacional antes do arredondamento final da abertura."""
    fator = fator_cenario(cenario, cfg)
    if fator == 1.0:
        return serie.astype(float)
    return np.array([float(q) * fator for q in serie])


def matriz_nacional(previsoes: dict[int, np.ndarray], cfg: ParametrosPrevisao) -> pd.DataFrame:
    """Série nacional de todos os SKUs como DataFrame (index ``sku_id``)."""
    dados = {sku: serie for sku, serie in previsoes.items()}
    tabela = pd.DataFrame.from_dict(dados, orient="index")
    tabela.columns = range(tabela.shape[1])
    return tabela.sort_index()
