"""Demanda de 26 semanas, PAB nacional e ondas de reposição (§3.2–3.4).

Regra A (v1): repor em janelas fixas (4 semanas) até o piso de exposição
nacional por SKU.

    ondas w0 ∈ {4, 8, 12, 16, 20, 24}
    W(s, w0)    = Σ_{w=w0..min(w0+3,25)} D(s, w)
    supr(s, w0) = max(0, W(s, w0) + N_exp_nac(s) − PAB_r(s, w0⁻))
    PAB_r(s, w0) = PAB_r(s, w0⁻) + supr(s, w0) − W(s, w0)

``PAB_r`` é o estoque do **ciclo de reposição**: começa na semana −1 com o lote
(que já cobre por construção as semanas 0–3, pois ``lote = N_exp + q̂(0..3)``) e
passa a descontar a demanda a partir da primeira janela (semana 4). Essa é a
convenção medida no docs/10 §3.4 (ondas 2.509/2.572/2.044/2.044/2.044/1.022) e
a que fecha o PAB final de 74.346 pares do §6.1. A série de PAB do KPI desconta
a demanda desde a semana 0 (PAB fim 0 = 82.357 · fim 3 = 78.625 = ``N_exp``).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from amethyst.mps.config import CAUDA_MEIA_VIDA, PISO_NSEG, MpsParams


@dataclass(frozen=True)
class PlanoOndas:
    """Resultado do planejamento nacional de ondas."""

    ondas: pd.DataFrame  # sku_id, onda, semana_entrada, semana_chegada, quantidade
    pab_nacional: pd.DataFrame  # sku × semana 0..25
    demanda: pd.DataFrame  # sku × semana 0..25
    lote_nacional: pd.Series
    piso_nacional: pd.Series

    @property
    def totais_por_onda(self) -> dict[int, int]:
        """Pares repostos em cada onda (na ordem das ondas)."""
        if self.ondas.empty:
            return {}
        somas = self.ondas.groupby("onda")["quantidade"].sum()
        return {int(w0): int(q) for w0, q in somas.items()}

    @property
    def reposicao_total(self) -> int:
        """Pares de reposição no horizonte."""
        return int(self.ondas["quantidade"].sum()) if not self.ondas.empty else 0


def demanda_26_semanas(demanda: pd.DataFrame, cfg: MpsParams) -> pd.DataFrame:
    """Demanda nacional 0..25 a partir da previsão de 16 semanas (§3.2).

    Semanas 16–25: cauda plana ``q̂(15)`` (default) ou decaimento com meia-vida
    configurável (sensibilidade). O arredondamento é feito no estágio final.
    """
    return matriz_demanda_26(demanda, cfg, chaves=("sku_id",))


def demanda_26_semanas_loja(demanda: pd.DataFrame, cfg: MpsParams) -> pd.DataFrame:
    """Demanda ``(sku, loja) → semana`` 0..25 com a cauda do §3.2."""
    return matriz_demanda_26(demanda, cfg, chaves=("sku_id", "loja_id"))


def matriz_demanda_26(
    demanda: pd.DataFrame, cfg: MpsParams, chaves: tuple[str, ...] = ("sku_id",)
) -> pd.DataFrame:
    """Matriz ``chaves → semana`` (0..25) com a cauda das semanas 16–25."""
    horizonte = cfg.horizonte_semanas
    serie = (
        demanda.groupby([*chaves, "semana_relativa"])["quantidade"]
        .sum()
        .unstack(fill_value=0)
        .reindex(columns=range(16), fill_value=0)
        .fillna(0)
        .astype(float)
    )
    if serie.empty:
        return pd.DataFrame(columns=range(horizonte), dtype=float)
    serie = serie.sort_index()
    if cfg.cauda_16_25 == CAUDA_MEIA_VIDA:
        ultimo = serie[15]
        cauda = {
            w: ultimo * float(0.5 ** ((w - 15) / float(cfg.meia_vida_cauda)))
            for w in range(16, horizonte)
        }
    else:
        cauda = {w: serie[15] for w in range(16, horizonte)}
    completo = pd.concat([serie, pd.DataFrame(cauda, index=serie.index)], axis=1)
    completo = completo.reindex(columns=range(horizonte), fill_value=0).fillna(0)
    completo.columns = list(range(horizonte))
    return completo


def piso_nacional(exposicao: pd.DataFrame, piso: str = "N_exp") -> pd.Series:
    """Piso duro por SKU: ``Σ_lojas N_exp`` (regra A) ou ``N_seg`` (regra B)."""
    coluna = "n_seg" if piso == PISO_NSEG else "n_exp"
    return exposicao.groupby("sku_id")[coluna].sum().astype(float).sort_index()


def lote_nacional(lote: pd.DataFrame) -> pd.Series:
    """Lote de lançamento nacional por SKU (contrato do Projeto 1)."""
    return lote.groupby("sku_id")["quantidade"].sum().astype(float).sort_index()


def planejar_ondas(
    demanda: pd.DataFrame,
    lote: pd.Series,
    piso: pd.Series,
    cfg: MpsParams,
) -> PlanoOndas:
    """Aplica a regra A (ou B) e devolve ondas, PAB nacional e totais."""
    skus = sorted(int(s) for s in demanda.index)
    horizonte = cfg.horizonte_semanas
    demanda = demanda.reindex(index=skus, columns=range(horizonte)).fillna(0).astype(float)
    lote = lote.reindex(skus).fillna(0).astype(float)
    piso = piso.reindex(skus).fillna(0).astype(float)

    # PAB do ciclo de reposição: semana −1 = lote (cobre 0..3 por construção).
    pab_r = lote.copy()
    linhas: list[dict[str, object]] = []
    incrementos: list[tuple[int, pd.Series]] = []
    for w0 in sorted(int(w) for w in cfg.ondas):
        if w0 >= horizonte:
            continue
        ultima = min(w0 + cfg.cobertura_alvo_semanas - 1, horizonte - 1)
        janela = demanda.loc[:, list(range(w0, ultima + 1))].sum(axis=1)
        supr = (janela + piso - pab_r).clip(lower=0)
        supr = supr.map(lambda v: int(np.floor(v + 0.5)))
        pab_r = pab_r + supr - janela
        incrementos.append((w0, supr))
        for sku, quantidade in supr.items():
            if quantidade > 0:
                linhas.append(
                    {
                        "sku_id": int(sku),
                        "onda": w0,
                        "semana_entrada": w0 - 1,  # corte chega ao CD em w0 (§3.4)
                        "semana_chegada": w0,
                        "quantidade": int(quantidade),
                    }
                )

    ondas = pd.DataFrame(
        linhas,
        columns=["sku_id", "onda", "semana_entrada", "semana_chegada", "quantidade"],
    )
    valores = lote.to_numpy()[:, None] - demanda.cumsum(axis=1).to_numpy()
    for w0, supr in incrementos:
        valores[:, w0:] += supr.to_numpy()[:, None]
    pab = pd.DataFrame(valores, index=demanda.index, columns=list(range(horizonte)))
    return PlanoOndas(
        ondas=ondas.sort_values(["onda", "sku_id"]).reset_index(drop=True),
        pab_nacional=pab.astype(float),
        demanda=demanda,
        lote_nacional=lote,
        piso_nacional=piso,
    )
