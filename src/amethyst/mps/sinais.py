"""Sinais de remanejamento entre lojas (§3.9; execução = Projeto 4).

O MPS **apenas sinaliza**: (1) ``falta_loja`` quando o PAB projetado de uma loja
fica abaixo do piso local ``N_exp``; (2) ``falta_rede`` quando a rede inteira
(Σ lojas) fica abaixo do piso nacional — aí a reposição fora das ondas é a
resposta. A ``matriz_transferencia`` entra só como prazo/custo do sinal (na base
medida todas as 20 linhas estão em fallback de 2 d.u./R$ 25).
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

CHAVE = ["sku_id", "loja_id"]


@dataclass(frozen=True)
class SinaisRede:
    """Sinais agregados por SKU × loja e por SKU (rede toda descoberta)."""

    por_loja: pd.DataFrame
    falta_rede: pd.DataFrame
    resumo: dict[str, object]


def gerar_sinais(
    pab: pd.DataFrame,
    exposicao: pd.DataFrame,
    lojas: pd.DataFrame,
    matriz: pd.DataFrame,
) -> SinaisRede:
    """Compara o PAB projetado com os pisos e anexa prazo/custo da matriz."""
    piso = exposicao.set_index(CHAVE)["n_exp"].astype(float).reindex(pab.index).fillna(0)
    valores = pab.to_numpy()
    deficits = piso.to_numpy()[:, None] - valores
    falta = deficits > 0

    codigos = lojas.set_index("loja_id")["codigo"].to_dict()
    chaves = list(pab.index)
    por_sku: dict[int, list[int]] = {}
    for i, (sku_id, _loja) in enumerate(chaves):
        por_sku.setdefault(int(sku_id), []).append(i)
    tabela_custo = matriz.set_index(["origem_local_codigo", "destino_local_codigo"])

    linhas: list[dict[str, object]] = []
    for i, (sku_id, loja_id) in enumerate(chaves):
        semanas_falta = falta[i]
        if not semanas_falta.any():
            continue
        deficits_loja = deficits[i][semanas_falta]
        origem = _melhor_origem(
            valores,
            piso.to_numpy(),
            chaves,
            por_sku[int(sku_id)],
            semanas_falta,
            int(loja_id),
            codigos,
            tabela_custo,
        )
        linhas.append(
            {
                "sku_id": int(sku_id),
                "loja_id": int(loja_id),
                "codigo_loja": str(codigos.get(int(loja_id), loja_id)),
                "semanas_falta": int(semanas_falta.sum()),
                "deficit_pares": int(round(float(deficits_loja.sum()))),
                "deficit_max": int(round(float(deficits_loja.max()))),
                "origem_sugerida": origem["origem"],
                "lead_time_dias_uteis": origem["lead"],
                "custo_por_par": origem["custo"],
            }
        )
    colunas = [
        "sku_id",
        "loja_id",
        "codigo_loja",
        "semanas_falta",
        "deficit_pares",
        "deficit_max",
        "origem_sugerida",
        "lead_time_dias_uteis",
        "custo_por_par",
    ]
    por_loja = pd.DataFrame(linhas, columns=colunas)

    # falta_rede: PAB somado das lojas abaixo do piso nacional (Σ lojas).
    piso_rede = exposicao.groupby("sku_id")["n_exp"].sum().astype(float)
    pab_rede = pab.groupby(level="sku_id").sum()
    deficits_rede = piso_rede.reindex(pab_rede.index).fillna(0).to_numpy()[:, None] - (
        pab_rede.to_numpy()
    )
    linhas_rede = [
        {
            "sku_id": int(sku_id),
            "semanas_falta": int((deficits_rede[i] > 0).sum()),
            "deficit_pares": int(round(float(deficits_rede[i][deficits_rede[i] > 0].sum()))),
        }
        for i, sku_id in enumerate(pab_rede.index)
        if (deficits_rede[i] > 0).any()
    ]
    falta_rede = pd.DataFrame(linhas_rede, columns=["sku_id", "semanas_falta", "deficit_pares"])

    resumo = {
        "sku_loja_com_falta": int(len(por_loja)),
        "deficit_total_pares": int(por_loja["deficit_pares"].sum()) if len(por_loja) else 0,
        "skus_com_falta_rede": int(len(falta_rede)),
        "matriz_fallback": bool(
            matriz["custo_por_par"].nunique() <= 1 and matriz["lead_time_dias_uteis"].nunique() <= 1
        ),
    }
    return SinaisRede(por_loja=por_loja, falta_rede=falta_rede, resumo=resumo)


def _melhor_origem(
    valores,
    piso,
    chaves: list[tuple[int, int]],
    linhas_sku: list[int],
    semanas_falta,
    loja_id: int,
    codigos: dict[int, str],
    custo: pd.DataFrame,
) -> dict[str, object]:
    """Loja com sobra nas semanas de falta; melhor por (custo, lead, id)."""
    candidatos: list[tuple[float, int, int]] = []
    for pos in linhas_sku:
        outra = int(chaves[pos][1])
        if outra == loja_id:
            continue
        sobra = valores[pos, semanas_falta] - piso[pos]
        if (sobra > 0).any():
            chave = (str(codigos.get(loja_id)), str(codigos.get(outra)))
            lead = int(custo["lead_time_dias_uteis"].get(chave, 2))
            valor = float(custo["custo_por_par"].get(chave, 25.0))
            candidatos.append((valor, lead, outra))
    if not candidatos:
        return {"origem": "", "lead": 0, "custo": 0.0}
    valor, lead, outra = min(candidatos)
    return {"origem": str(codigos.get(outra, outra)), "lead": lead, "custo": round(valor, 2)}
