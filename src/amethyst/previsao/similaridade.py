"""Similaridade de atributos e seleção de análogos (docs/08, §4.3).

Filtro duro por categoria e estação (com relaxamento auditado), escore
multiplicativo material/salto/cor/solado/linha, kernel de preço log-normal e
decaimento anual. Top-K ponderado com desempate estável.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from amethyst.previsao.config import ParametrosPrevisao

FALLBACK_CATEGORIA_ESTACAO = "categoria_estacao"
FALLBACK_CATEGORIA = "categoria"
FALLBACK_MATERIAL = "categoria_material"


def _fator(
    alvo: pd.Series, candidatos: pd.DataFrame, coluna: str, igual: float, diferente: float
) -> np.ndarray:
    """Fator multiplicativo ``igual``/``diferente`` do atributo ``coluna``."""
    valores = candidatos[coluna].to_numpy()
    return np.where(valores == alvo[coluna], igual, diferente).astype(float)


def kernel_preco(preco_alvo: float, precos: np.ndarray, sigma: float) -> np.ndarray:
    """Kernel gaussiano sobre ``ln(preco)`` com desvio ``sigma``."""
    diferenca = np.log(preco_alvo) - np.log(np.asarray(precos, dtype=float))
    return np.exp(-(diferenca**2) / (2.0 * sigma**2))


def decaimento_ano(ano_alvo: int, anos: np.ndarray, taxa: float) -> np.ndarray:
    """Preferência por coleções recentes: ``taxa ** |Δano|``."""
    return np.power(taxa, np.abs(np.asarray(anos, dtype=float) - float(ano_alvo)))


def calcular_escores(
    alvo: pd.Series,
    candidatos: pd.DataFrame,
    cfg: ParametrosPrevisao,
    penalidade_estacao: bool = False,
    relaxar_material: bool = False,
) -> pd.Series:
    """Escore ``S(s*, h)`` de todas as ``candidatas`` para o SKU ``alvo``."""
    material_diferente = cfg.penalidade_material if relaxar_material else cfg.a_material_diferente
    fator = np.ones(len(candidatos), dtype=float)
    fator *= _fator(
        alvo,
        candidatos,
        "material_principal",
        cfg.a_material_igual,
        material_diferente,
    )
    fator *= _fator(alvo, candidatos, "tipo_salto", cfg.a_salto_igual, cfg.a_salto_diferente)
    fator *= _fator(alvo, candidatos, "cor", cfg.a_cor_igual, cfg.a_cor_diferente)
    fator *= _fator(alvo, candidatos, "solado", cfg.a_solado_igual, cfg.a_solado_diferente)
    fator *= _fator(alvo, candidatos, "linha", cfg.a_linha_igual, cfg.a_linha_diferente)
    fator *= kernel_preco(
        float(alvo["preco"]), candidatos["preco"].to_numpy(dtype=float), cfg.sigma_preco
    )
    fator *= decaimento_ano(
        int(alvo["ano_lancamento"]),
        candidatos["ano_lancamento"].to_numpy(dtype=float),
        cfg.decaimento_ano,
    )
    if penalidade_estacao:
        fator *= np.where(
            candidatos["estacao"].to_numpy() == alvo["estacao"],
            1.0,
            cfg.penalidade_estacao,
        )
    return pd.Series(fator, index=candidatos.index, name="escore")


def _selecionar(
    escores: pd.Series,
    candidatos: pd.DataFrame,
    cfg: ParametrosPrevisao,
) -> pd.DataFrame:
    """Top-K com piso relativo e ordenação estável (empate: coleção desc, sku asc)."""
    validos = escores[escores > 0]
    if validos.empty:
        return pd.DataFrame(columns=["sku_id", "colecao_id", "escore", "peso"])
    piso = cfg.escore_relativo_min * float(validos.max())
    selecionados = candidatos.loc[validos[validos >= piso].index, ["sku_id", "colecao_id"]].copy()
    selecionados["escore"] = validos.loc[selecionados.index]
    selecionados = selecionados.sort_values(
        ["escore", "colecao_id", "sku_id"],
        ascending=[False, False, True],
        kind="mergesort",
    ).head(cfg.top_k)
    total = float(selecionados["escore"].sum())
    selecionados["peso"] = selecionados["escore"] / total if total > 0 else 1.0 / len(selecionados)
    return selecionados[["sku_id", "colecao_id", "escore", "peso"]].reset_index(drop=True)


def selecionar_analogos(
    alvo: pd.Series,
    candidatos: pd.DataFrame,
    cfg: ParametrosPrevisao,
) -> tuple[pd.DataFrame, str]:
    """Análogos ponderados do ``alvo`` e o nível de fallback usado.

    Cascata documentada no §4.3: ``categoria × estação`` → ``categoria`` (com
    penalidade de estação) → ``categoria`` com penalidade de material (guard
    para estratos vazios, registrado na auditoria da rodada).
    """
    base = candidatos[candidatos["categoria"] == alvo["categoria"]]
    if base.empty:
        raise ValueError(f"sem candidatas para a categoria {alvo['categoria']!r}")

    tentativas = (
        (FALLBACK_CATEGORIA_ESTACAO, base[base["estacao"] == alvo["estacao"]], False, False),
        (FALLBACK_CATEGORIA, base, True, False),
        (FALLBACK_MATERIAL, base, True, True),
    )
    melhor: tuple[pd.DataFrame, str] | None = None
    for nivel, candidatas, penalizar_estacao, relaxar_material in tentativas:
        if candidatas.empty:
            continue
        escores = calcular_escores(
            alvo,
            candidatas,
            cfg,
            penalidade_estacao=penalizar_estacao,
            relaxar_material=relaxar_material,
        )
        analogos = _selecionar(escores, candidatas, cfg)
        if analogos.empty:
            continue
        melhor = (analogos, nivel)
        if len(analogos) >= cfg.n_min_analogos:
            break
    if melhor is None:
        raise ValueError(f"nenhuma candidata com escore positivo para o sku {alvo['sku_id']}")
    return melhor


def selecionar_para_todos(
    alvos: pd.DataFrame,
    candidatos: pd.DataFrame,
    cfg: ParametrosPrevisao,
) -> dict[int, tuple[pd.DataFrame, str]]:
    """Análogos de cada SKU alvo (dict ``sku_id`` → (DataFrame de pesos, fallback))."""
    resultado: dict[int, tuple[pd.DataFrame, str]] = {}
    for _, alvo in alvos.iterrows():
        resultado[int(alvo["sku_id"])] = selecionar_analogos(alvo, candidatos, cfg)
    return resultado
