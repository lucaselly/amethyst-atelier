"""Abertura por loja, lote de lançamento D-7 e grade de tamanhos (docs/08, §6)."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from amethyst.previsao.config import ParametrosPrevisao


def mix_lojas(demanda: pd.DataFrame, loja_ids: list[int]) -> pd.Series:
    """``m̂(loja)`` estimado do histórico (nunca os pesos nominais do gerador).

    Fallbacks: sem histórico → mix uniforme; loja sem histórico → média das demais.
    """
    ids = sorted(int(loja) for loja in loja_ids)
    if not ids:
        raise ValueError("nenhuma loja informada")
    somas = demanda.groupby("loja_id")["quantidade"].sum().reindex(ids).fillna(0).astype(float)
    if somas.sum() <= 0:
        return pd.Series(1.0 / len(ids), index=ids, dtype=float)
    participacao = somas / somas.sum()
    ausentes = participacao[participacao <= 0]
    if not ausentes.empty:
        participacao.loc[ausentes.index] = float(participacao[participacao > 0].mean())
        participacao = participacao / participacao.sum()
    return participacao


def alocar_maiores_restos(total: int, pesos: pd.Series) -> pd.Series:
    """Reparte ``total`` inteiro pelas lojas conservando a soma exata."""
    lojas = list(pesos.index)
    if total <= 0:
        return pd.Series(0, index=lojas, dtype="int64")
    quota = pesos.astype(float) * float(total)
    partes = np.floor(quota.to_numpy(dtype=float)).astype("int64")
    falta = int(total) - int(partes.sum())
    if falta > 0:
        ordem = sorted(
            range(len(lojas)),
            key=lambda i: (-(quota.iloc[i] - partes[i]), lojas[i]),
        )
        for i in ordem[:falta]:
            partes[i] += 1
    return pd.Series(partes, index=lojas, dtype="int64")


def alocar_serie(serie: np.ndarray, pesos: pd.Series) -> np.ndarray:
    """Rateia uma série semanal por loja: maiores restos com resíduo acumulado.

    O total de cada semana é conservado exatamente; o resíduo não alocado é
    carregado para as semanas seguintes (déficit por loja). Sem esse resíduo,
    semanas de 1–2 pares caem sempre na loja de maior peso e as lojas pequenas
    (LSP/LRJ) recebem zero no horizonte inteiro.
    """
    lojas = [int(loja) for loja in pesos.index]
    vetor_pesos = pesos.to_numpy(dtype=float)
    valores = np.asarray(serie, dtype=float)
    alocado = np.zeros((len(valores), len(lojas)), dtype="int64")
    acumulado = 0
    for semana, quantidade in enumerate(valores):
        unidades = max(0, int(np.floor(quantidade + 0.5)))
        acumulado += unidades
        metas = vetor_pesos * float(acumulado)
        deficits = metas - alocado.sum(axis=0)
        for _ in range(unidades):
            escolhida = max(range(len(lojas)), key=lambda i: (float(deficits[i]), -lojas[i]))
            alocado[semana, escolhida] += 1
            deficits[escolhida] -= 1.0
    return alocado


def abrir_previsao(nacional: pd.DataFrame, mix: pd.Series, cfg: ParametrosPrevisao) -> pd.DataFrame:
    """Abre cada semana nacional por loja conservando o total exato (§6.2)."""
    linhas: list[dict[str, object]] = []
    lojas = [int(loja) for loja in mix.index]
    for sku_id, serie in nacional.iterrows():
        matriz = alocar_serie(np.asarray(serie, dtype=float)[: cfg.n_semanas], mix)
        for semana in range(matriz.shape[0]):
            for i, loja in enumerate(lojas):
                linhas.append(
                    {
                        "sku_id": int(sku_id),
                        "loja_id": loja,
                        "semana_relativa": semana,
                        "quantidade_prevista": int(matriz[semana, i]),
                    }
                )
    return pd.DataFrame(
        linhas, columns=["sku_id", "loja_id", "semana_relativa", "quantidade_prevista"]
    )


def lotes_lancamento(
    previsao: pd.DataFrame,
    exposicao: pd.DataFrame,
    data_lancamento: date | str,
    cfg: ParametrosPrevisao,
) -> pd.DataFrame:
    """``lote = ceil(Σ_{w<4} q̂) + N_exp`` com ``data_necessidade = D-7``."""
    inicio = pd.Timestamp(data_lancamento).date()
    necessidade = inicio - timedelta(days=cfg.dias_necessidade)
    primeiras = previsao[previsao["semana_relativa"] < cfg.semanas_lote]
    quatro_semanas = (
        primeiras.groupby(["sku_id", "loja_id"], as_index=False)["quantidade_prevista"]
        .sum()
        .rename(columns={"quantidade_prevista": "quantidade_4_semanas"})
    )
    base = quatro_semanas.merge(
        exposicao.groupby(["sku_id", "loja_id"], as_index=False)["minimo_exibicao"].sum(),
        on=["sku_id", "loja_id"],
        how="left",
    )
    base["minimo_exibicao"] = base["minimo_exibicao"].fillna(0).astype("int64")
    base["lote_lancamento"] = (
        np.ceil(base["quantidade_4_semanas"].astype(float)).astype("int64")
        + base["minimo_exibicao"]
    )
    base["data_necessidade"] = necessidade.isoformat()
    return base.sort_values(["sku_id", "loja_id"]).reset_index(drop=True)


def projetar_grade(quantidades: pd.DataFrame, grade: pd.DataFrame) -> pd.DataFrame:
    """Grade de tamanhos por SKU × loja, conservando a quantidade (maior resto)."""
    tamanhos = [int(t) for t in grade["tamanho"]]
    pesos = pd.Series(grade["participacao"].to_numpy(dtype=float), index=tamanhos, dtype=float)
    pesos = pesos / pesos.sum()
    linhas: list[dict[str, object]] = []
    for linha in quantidades.itertuples(index=False):
        partes = alocar_maiores_restos(int(linha.quantidade), pesos)
        for tamanho in tamanhos:
            linhas.append(
                {
                    "sku_id": int(linha.sku_id),
                    "loja_id": int(linha.loja_id),
                    "tamanho": tamanho,
                    "quantidade": int(partes[tamanho]),
                }
            )
    return pd.DataFrame(linhas, columns=["sku_id", "loja_id", "tamanho", "quantidade"])
