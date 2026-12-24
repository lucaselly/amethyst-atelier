"""Curva de ciclo de vida ``C(w)`` (docs/08, §4.4).

A curva é sempre derivada do histórico (nunca hardcodada): perfil normalizado
por análogo, média ponderada pelos pesos de similaridade.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def curvas_por_sku(serie: pd.DataFrame) -> pd.DataFrame:
    """Curvas normalizadas ``c_h(w) = q_h(w) / T_h`` (SKUs com total zero saem)."""
    totais = serie.sum(axis=1)
    validos = totais[totais > 0]
    curvas = serie.loc[validos.index].div(validos, axis=0)
    return curvas.astype(float)


def curva_ponderada(curvas: pd.DataFrame, sku_ids: list[int], pesos: np.ndarray) -> np.ndarray:
    """``C(w) = Σ π_i · c_{h_i}(w)`` normalizada para somar 1."""
    disponiveis = [sku for sku in sku_ids if sku in curvas.index]
    if not disponiveis:
        raise ValueError("nenhum análogo com curva disponível")
    matriz = curvas.loc[disponiveis].to_numpy(dtype=float)
    vetor_pesos = np.asarray(pesos[: len(disponiveis)], dtype=float)
    if vetor_pesos.sum() <= 0:
        vetor_pesos = np.ones(len(disponiveis), dtype=float)
    curva = np.average(matriz, axis=0, weights=vetor_pesos)
    total = curva.sum()
    if total <= 0:
        return np.full(curva.shape, 1.0 / len(curva))
    return curva / total


def parametros_curva(curva: np.ndarray) -> dict[str, object]:
    """Parâmetros derivados para auditoria: pico, semana 0 e meia-vida."""
    valores = np.asarray(curva, dtype=float)
    pico = int(np.argmax(valores))
    meia_vida: int | None = None
    for semana in range(pico + 1, len(valores)):
        if valores[semana] <= valores[pico] / 2.0:
            meia_vida = semana - pico
            break
    return {
        "semana_pico": pico,
        "participacao_semana_0": round(float(valores[0]), 6),
        "meia_vida_semanas": meia_vida,
        "curva": [round(float(v), 6) for v in valores],
    }
