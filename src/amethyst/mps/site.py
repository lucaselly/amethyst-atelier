"""Fluxo do CD e canal site (§3.8).

O lote sai da fábrica nas semanas ``−(L+2)..−3``, acumula no CD e é expedido às
lojas nas semanas ``−2`` (lojas com lead ≤ 3 d.u.) e ``−1`` (LRS, lead 1 d.u.),
conforme o back-scheduling do §3.1. Com ``fracao_site = 0`` a v1 não mantém
estoque no site: o PAB do site fecha em zero e o pico do CD é o próprio lote.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass(frozen=True)
class FluxoCd:
    """Saldo semanal do CD e do site (quantidades em pares)."""

    serie: pd.DataFrame  # semana, entrada, expedicao, saldo
    pico_cd: int
    pico_cd_semana: int
    pab_site_final: int
    pab_site_por_semana: dict[int, int] = field(default_factory=dict)


def fluxo_cd(
    pares_saida: pd.Series,
    lote_por_loja: pd.Series,
    expedicoes: pd.DataFrame,
    horizonte: int,
    fracao_site: float = 0.0,
    demanda_semana: pd.Series | None = None,
) -> FluxoCd:
    """Saldo semanal do CD entre a primeira saída da produção e a semana −1.

    ``pares_saida``: pares produzidos por semana (``saída = entrada em corte + 1``).
    ``expedicoes``: DataFrame com ``loja_id`` e ``semana`` (calendário §3.1).
    ``fracao_site``: parcela da produção/demanda que passa pelo site (v1 = 0).
    """
    saida = {int(s): float(q) for s, q in pares_saida.items()}
    expedicao_por_semana: dict[int, float] = {}
    for linha in expedicoes.itertuples(index=False):
        expedicao_por_semana[int(linha.semana)] = expedicao_por_semana.get(
            int(linha.semana), 0.0
        ) + float(lote_por_loja.get(int(linha.loja_id), 0.0))

    semanas = sorted(set(saida) | set(expedicao_por_semana))
    linhas: list[dict[str, object]] = []
    saldo = 0.0
    pico = 0
    pico_semana = semanas[0] if semanas else 0
    for semana in semanas:
        entrada = saida.get(semana, 0.0)
        saida_loja = expedicao_por_semana.get(semana, 0.0)
        saldo += entrada - saida_loja
        if saldo > pico:
            pico, pico_semana = int(round(saldo)), semana
        linhas.append(
            {
                "semana": int(semana),
                "entrada": int(round(entrada)),
                "expedicao": int(round(saida_loja)),
                "saldo": int(round(saldo)),
            }
        )

    # Site (v1: sem estoque — o que é produzido para o site é vendido na semana).
    pab_site: dict[int, int] = {}
    saldo_site = 0.0
    demanda = demanda_semana if demanda_semana is not None else pd.Series(dtype=float)
    for semana in range(horizonte):
        producao_site = fracao_site * float(saida.get(semana - 1, 0.0))
        vendas_site = fracao_site * float(demanda.get(semana, 0.0))
        saldo_site = max(0.0, saldo_site + producao_site - vendas_site)
        pab_site[semana] = int(round(saldo_site))

    return FluxoCd(
        serie=pd.DataFrame(linhas, columns=["semana", "entrada", "expedicao", "saldo"]),
        pico_cd=pico,
        pico_cd_semana=pico_semana,
        pab_site_final=pab_site[horizonte - 1] if pab_site else 0,
        pab_site_por_semana=pab_site,
    )
