"""Abertura das ondas por loja, PAB por loja e KPIs (§3.7, §6.1).

As ondas nacionais por SKU são abertas por loja pelos **maiores restos** sobre o
mix de demanda da janela (``m̂`` por semana da previsão, doc 10 §3.7); a soma por
loja conserva exatamente a quantidade nacional. O PAB por loja desconta a
demanda desde a semana 0 e soma o lote do contrato e as ondas alocadas.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from amethyst.previsao.abertura import alocar_maiores_restos

CHAVE = ["sku_id", "loja_id"]


def mix_por_janela(
    demanda_loja: pd.DataFrame,
    ondas: tuple[int, ...],
    cobertura: int,
    horizonte: int,
) -> dict[int, pd.Series]:
    """Mix de loja (Σ demanda da janela ``w0..w0+3``) para cada semana de onda."""
    total_loja = demanda_loja.groupby("loja_id")["quantidade"].sum().astype(float)
    lojas = sorted(int(v) for v in total_loja.index)
    mixes: dict[int, pd.Series] = {}
    for w0 in sorted(int(w) for w in ondas):
        ultima = min(w0 + cobertura - 1, horizonte - 1)
        janela = demanda_loja[
            (demanda_loja["semana_relativa"] >= w0) & (demanda_loja["semana_relativa"] <= ultima)
        ]
        somas = janela.groupby("loja_id")["quantidade"].sum().reindex(lojas).fillna(0).astype(float)
        if float(somas.sum()) <= 0:
            somas = total_loja.reindex(lojas).fillna(0).astype(float)
        if float(somas.sum()) <= 0:
            somas = pd.Series(1.0, index=lojas, dtype=float)
        mixes[w0] = somas / float(somas.sum())
    return mixes


def abrir_ondas(ondas: pd.DataFrame, mixes: dict[int, pd.Series]) -> pd.DataFrame:
    """Split das ondas nacionais por loja (maiores restos, soma conservada)."""
    linhas: list[dict[str, object]] = []
    for linha in ondas.sort_values(["onda", "sku_id"]).itertuples(index=False):
        partes = alocar_maiores_restos(int(linha.quantidade), mixes[int(linha.onda)])
        for loja_id, quantidade in partes.items():
            if quantidade <= 0:
                continue
            linhas.append(
                {
                    "sku_id": int(linha.sku_id),
                    "loja_id": int(loja_id),
                    "onda": int(linha.onda),
                    "semana_entrada": int(linha.semana_entrada),
                    "semana_chegada": int(linha.semana_chegada),
                    "quantidade": int(quantidade),
                }
            )
    return pd.DataFrame(
        linhas,
        columns=["sku_id", "loja_id", "onda", "semana_entrada", "semana_chegada", "quantidade"],
    )


def _indice(lote: pd.DataFrame, demanda: pd.DataFrame) -> pd.MultiIndex:
    chaves = {(int(sku), int(loja)) for sku, loja in lote[CHAVE].itertuples(index=False, name=None)}
    chaves |= {(int(sku), int(loja)) for sku, loja in demanda.index.to_list()}
    return pd.MultiIndex.from_tuples(sorted(chaves), names=CHAVE)


def pab_por_loja(
    lote: pd.DataFrame,
    ondas_loja: pd.DataFrame,
    demanda: pd.DataFrame,
    horizonte: int,
) -> pd.DataFrame:
    """PAB semanal por SKU × loja: ``lote + Σ ondas ≤ w − Σ demanda ≤ w``.

    ``demanda`` é a matriz ``(sku, loja) → semana`` de 26 semanas (§3.2).
    """
    indice = _indice(lote, demanda)
    inicial = lote.groupby(CHAVE)["quantidade"].sum().reindex(indice).fillna(0).astype(float)
    demanda = demanda.reindex(index=indice, columns=range(horizonte)).fillna(0).astype(float)
    valores = inicial.to_numpy()[:, None] - demanda.cumsum(axis=1).to_numpy()
    posicao = {chave: i for i, chave in enumerate(indice)}
    for linha in ondas_loja.itertuples(index=False):
        i = posicao.get((int(linha.sku_id), int(linha.loja_id)))
        if i is None:
            continue
        chegada = int(linha.semana_chegada)
        valores[i, chegada:] += int(linha.quantidade)
    return pd.DataFrame(valores, index=indice, columns=list(range(horizonte))).astype(float)


def kpis_loja(
    pab: pd.DataFrame,
    lote: pd.DataFrame,
    exposicao: pd.DataFrame,
    demanda: pd.DataFrame,
    lojas: pd.DataFrame,
) -> dict[str, object]:
    """KPIs de abastecimento: D-7, ruptura, piso local, PAB final e cobertura."""
    piso_exp = exposicao.set_index(CHAVE)["n_exp"].astype(float)
    piso_seg = exposicao.set_index(CHAVE)["n_seg"].astype(float)
    lote_loja = lote.set_index(CHAVE)["quantidade"].astype(float)

    # --- prontidão D-7 (lote ≥ N_exp em todo sku × loja) ---
    falta_d7 = piso_exp.reindex(pab.index).fillna(0) - lote_loja.reindex(pab.index).fillna(0)
    falta_d7 = falta_d7.clip(lower=0)

    # --- ruptura e piso local (sku-loja-semanas) ---
    valores = pab.to_numpy()
    piso_exp_vetor = piso_exp.reindex(pab.index).fillna(0).to_numpy()[:, None]
    piso_seg_vetor = piso_seg.reindex(pab.index).fillna(0).to_numpy()[:, None]
    abaixo_exp = valores < piso_exp_vetor
    abaixo_seg = valores < piso_seg_vetor
    deficit = np.maximum(piso_exp_vetor - valores, 0.0)

    pab_final = pab[pab.columns[-1]]
    codigos = lojas.set_index("loja_id")["codigo"].to_dict()
    final_por_loja: dict[str, int] = {}
    for loja_id in sorted(int(v) for v in pab.index.get_level_values("loja_id").unique()):
        final_por_loja[str(codigos.get(loja_id, loja_id))] = int(
            round(pab_final.xs(loja_id, level="loja_id").sum())
        )

    demanda_media = float(demanda.to_numpy().sum()) / max(1, int(demanda.size))
    pab_medio = float(valores.mean())
    cobertura = pab_medio / demanda_media if demanda_media > 0 else 0.0
    return {
        "d7_ok": int((falta_d7 <= 0).sum()),
        "d7_total": int(len(falta_d7)),
        "d7_pct": round(100.0 * float((falta_d7 <= 0).mean()), 2),
        "d7_deficiencia_pares": int(round(float(falta_d7.sum()))),
        "ruptura_sku_loja_semana": int((valores < 0).sum()),
        "ruptura_pares": int(round(float(np.maximum(-valores, 0.0).sum()))),
        "abaixo_n_exp": int(abaixo_exp.sum()),
        "abaixo_n_exp_pct": round(100.0 * float(abaixo_exp.mean()), 2),
        "max_deficiencia_exibicao": int(round(float(deficit.max()))),
        "abaixo_n_seg": int(abaixo_seg.sum()),
        "abaixo_n_seg_pct": round(100.0 * float(abaixo_seg.mean()), 2),
        "pab_final_total": int(round(float(pab_final.sum()))),
        "pab_final_por_loja": final_por_loja,
        "cobertura_media_semanas": round(cobertura, 1),
        "pab_total_semana": {
            int(w): int(round(float(pab[w].sum()))) for w in (0, 3, int(pab.columns[-1]))
        },
        "pab_medio": round(pab_medio, 1),
        "pab_minimo": int(round(float(valores.min()))),
        "semanas": int(len(pab.columns)),
        "sku_loja": int(len(pab)),
        "demanda_total": int(round(float(demanda.to_numpy().sum()))),
    }
