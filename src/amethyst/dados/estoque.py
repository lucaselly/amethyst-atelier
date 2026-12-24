"""Parâmetros de estoque e matriz de transferência entre lojas.

Gera ``BaseParametrosEstoque`` com parâmetros por local/variante e a matriz de
transferência (origem/destino, lead time, custo por par).
Todos os dados são fictícios e determinísticos para uma dada seed.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

SEED_PADRAO = 20270101

# Lead time entre lojas (dias úteis) - valores fictícios 1..4.
LEAD_TIME = {
    "RS": {"RS": 1, "PR": 2, "SP": 2, "RJ": 3, "CE": 4},
    "PR": {"RS": 2, "PR": 1, "SP": 2, "RJ": 3, "CE": 4},
    "SP": {"RS": 3, "PR": 2, "SP": 1, "RJ": 2, "CE": 3},
    "RJ": {"RS": 3, "PR": 3, "SP": 2, "RJ": 1, "CE": 3},
    "CE": {"RS": 4, "PR": 4, "SP": 3, "RJ": 3, "CE": 1},
}

# Custo estimado por par transferido (R$) - fictício.
COST_PER_PAR = {
    "RS": {"RS": 0.0, "PR": 15.5, "SP": 25.0, "RJ": 30.0, "CE": 40.0},
    "PR": {"RS": 15.5, "PR": 0.0, "SP": 22.0, "RJ": 28.0, "CE": 38.0},
    "SP": {"RS": 25.0, "PR": 22.0, "SP": 0.0, "RJ": 18.0, "CE": 35.0},
    "RJ": {"RS": 30.0, "PR": 28.0, "SP": 18.0, "RJ": 0.0, "CE": 25.0},
    "CE": {"RS": 40.0, "PR": 38.0, "SP": 35.0, "RJ": 25.0, "CE": 0.0},
}


@dataclass(frozen=True)
class ParametrosEstoque:
    """Parâmetros de estoque por local e variante."""

    local_id: int
    variante_id: int
    minimo_exibicao: int
    minimo_seguranca: int
    cobertura_alvo_semanas: int
    ativo: bool = True


@dataclass(frozen=True)
class MatrizTransferencia:
    """Matriz de transferência entre locais."""

    origem_local_codigo: str
    destino_local_codigo: str
    lead_time_dias_uteis: int
    custo_por_par: float
    ativo: bool = True


@dataclass(frozen=True)
class BaseParametrosEstoque:
    """Saída do gerador de parâmetros de estoque."""

    seed: int
    parametros: list[ParametrosEstoque] = field(default_factory=list)
    matriz: list[MatrizTransferencia] = field(default_factory=list)


def _distribuir_lojas(total: int) -> list[int]:
    """Divide ``total`` entre as 5 lojas com partes determinísticas."""
    n = len(LEAD_TIME["RS"])
    partes = []
    resto = total
    for i in range(n):
        proporcao = [0.40, 0.30, 0.15, 0.10, 0.05][i]
        q = max(0, round(total * proporcao))
        partes.append(min(q, resto))
        resto -= q
    partes[-1] += resto
    return partes


def gerar_parametros_estoque(seed: int = SEED_PADRAO) -> BaseParametrosEstoque:
    """Gera parâmetros de estoque para todas as combinações local/variante."""
    from amethyst.dados.cadastros import gerar_cadastros

    cad = gerar_cadastros(seed)
    rng = random.Random(seed)

    variantes_ids = [v["id"] for v in cad.variantes]

    parametros: list[ParametrosEstoque] = []
    # Parâmetros por loja (5 lojas)
    for loc in cad.lojas:
        local_id = loc["id"]
        for var_id in variantes_ids:
            # quantidade mínima de exibição: 2 a 6 pares
            min_exib = rng.randint(2, 6)
            # segurança: exposição + folga (50% da exposição)
            min_seguranca = min_exib + rng.randint(min_exib // 2, min_exib)
            # cobertura alvo: 4 semanas padrão
            cobertura = 4
            parametros.append(
                ParametrosEstoque(
                    local_id=local_id,
                    variante_id=var_id,
                    minimo_exibicao=min_exib,
                    minimo_seguranca=min_seguranca,
                    cobertura_alvo_semanas=cobertura,
                    ativo=True,
                )
            )

    # Matriz de transferência (todas as pares de lojas diferentes)
    matriz: list[MatrizTransferencia] = []
    for o_loc in cad.lojas:
        for d_loc in cad.lojas:
            if o_loc["codigo"] != d_loc["codigo"]:
                lt = LEAD_TIME.get(o_loc["codigo"], {}).get(d_loc["codigo"], 2)
                c = COST_PER_PAR.get(o_loc["codigo"], {}).get(d_loc["codigo"], 25.0)
                matriz.append(
                    MatrizTransferencia(
                        origem_local_codigo=o_loc["codigo"],
                        destino_local_codigo=d_loc["codigo"],
                        lead_time_dias_uteis=lt,
                        custo_por_par=c,
                        ativo=True,
                    )
                )

    return BaseParametrosEstoque(seed=seed, parametros=parametros, matriz=matriz)


def gerar_matriz_transferencia(seed: int = SEED_PADRAO) -> list[MatrizTransferencia]:
    """Acesso direto à matriz de transferência."""
    from amethyst.dados.cadastros import gerar_cadastros

    cad = gerar_cadastros(seed)
    matriz: list[MatrizTransferencia] = []
    for o_loc in cad.lojas:
        for d_loc in cad.lojas:
            if o_loc["codigo"] != d_loc["codigo"]:
                lt = LEAD_TIME.get(o_loc["codigo"], {}).get(d_loc["codigo"], 2)
                c = COST_PER_PAR.get(o_loc["codigo"], {}).get(d_loc["codigo"], 25.0)
                matriz.append(
                    MatrizTransferencia(
                        origem_local_codigo=o_loc["codigo"],
                        destino_local_codigo=d_loc["codigo"],
                        lead_time_dias_uteis=lt,
                        custo_por_par=c,
                        ativo=True,
                    )
                )
    return matriz


def gerar_parametros_e_matriz(
    seed: int = SEED_PADRAO,
) -> tuple[BaseParametrosEstoque, list[MatrizTransferencia]]:
    """Conveniência: gera parâmetros e matriz juntos."""
    return gerar_parametros_estoque(seed), gerar_matriz_transferencia(seed)
