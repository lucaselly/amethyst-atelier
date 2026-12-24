"""Backtest âncora do plano contra a demanda real gerada (§6.2).

"Real" = ``gerar_demanda_historica(seed, somente_historicas=False)`` da coleção
alvo nas semanas 0–15 (mesma âncora do Projeto 1, doc 08 §5.4). O plano
(lote do contrato + ondas do previsto) é **executado contra o real** nas semanas
0–15 e contra a previsão na cauda (16–25). É âncora do gerador, não validação
estatística (limitação idêntica à do doc 08 risco 1).
"""

from __future__ import annotations

import pandas as pd

from amethyst.mps import lojas as lojas_mod
from amethyst.mps.config import MpsParams
from amethyst.mps.dados import DadosMps
from amethyst.previsao.dados import demanda_da_colecao

LIMITE_ERRO_ANCORA = 0.02
CHAVE = ("sku_id", "loja_id")


def demanda_real(dados: DadosMps, semanas: int = 16) -> pd.DataFrame:
    """Demanda "real" gerada para a coleção alvo (semanas 0..``semanas``-1)."""
    real = demanda_da_colecao(dados.seed, dados.colecao_alvo_id, semanas)
    skus = dados.skus()
    return real[real["sku_id"].isin(skus)].reset_index(drop=True)


def matriz_real(real: pd.DataFrame, horizonte: int) -> pd.DataFrame:
    """Matriz ``(sku, loja) → semana`` da demanda real (semanas ausentes = 0)."""
    matriz = (
        real.groupby([*CHAVE, "semana_relativa"])["quantidade"]
        .sum()
        .unstack(fill_value=0)
        .fillna(0)
        .astype(float)
    )
    return matriz.reindex(columns=range(horizonte), fill_value=0).fillna(0)


def rodar_ancora(
    dados: DadosMps,
    lote: pd.DataFrame,
    ondas_loja: pd.DataFrame,
    previsto_loja: pd.DataFrame,
    cfg: MpsParams,
) -> dict[str, object]:
    """Erro previsto × real (0–15) e KPIs do plano executado contra o real."""
    horizonte = cfg.horizonte_semanas
    real = demanda_real(dados, 16)
    total_previsto = float(previsto_loja[[w for w in range(16)]].to_numpy().sum())
    total_real = float(real["quantidade"].sum())
    erro = (total_real - total_previsto) / total_previsto if total_previsto else 0.0

    # Plano executado: real 0–15 + previsão na cauda 16–25.
    real_matriz = matriz_real(real, horizonte)
    demanda = previsto_loja.reindex(columns=range(horizonte)).fillna(0).copy()
    demanda.loc[:, list(range(16))] = real_matriz.reindex(
        index=demanda.index, columns=range(16)
    ).fillna(0)
    pab = lojas_mod.pab_por_loja(lote, ondas_loja, demanda, horizonte)
    kpis = lojas_mod.kpis_loja(pab, lote, dados.exposicao, demanda, dados.lojas)
    return {
        "total_previsto_0_15": round(total_previsto),
        "total_real_0_15": round(total_real),
        "erro_relativo": round(float(erro), 4),
        "dentro_do_limite": bool(abs(erro) <= LIMITE_ERRO_ANCORA),
        "limite": LIMITE_ERRO_ANCORA,
        "ruptura_sku_loja_semana": kpis["ruptura_sku_loja_semana"],
        "ruptura_pares": kpis["ruptura_pares"],
        "max_deficiencia_exibicao": kpis["max_deficiencia_exibicao"],
        "abaixo_n_exp": kpis["abaixo_n_exp"],
        "pab_final_total": kpis["pab_final_total"],
        "nota": "âncora do gerador (doc 08 §5.4); não é validação estatística",
    }
