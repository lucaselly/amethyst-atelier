"""Demanda histórica semanal por SKU/loja (base sintética, seed fixa).

Gera ``BaseDemanda`` com registros de demanda semanal (coleção, SKU, loja,
semana relativa). Curva de ciclo de vida determinística por semana e
distribuição entre as locais de estoque (CD + 5 lojas).
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from amethyst.dados.cadastros import LOJAS, gerar_cadastros

SEED_PADRAO = 20270101


@dataclass(frozen=True)
class DemandaSemanal:
    colecao_id: int
    sku_id: int
    loja_id: int
    semana_relativa: int
    quantidade: int


@dataclass(frozen=True)
class BaseDemanda:
    seed: int
    registros: list[DemandaSemanal]


# Pesos da curva de ciclo de vida (semana 0 = lançamento).
CURVA_VIDA: tuple[float, ...] = (
    0.5,
    1.0,
    1.5,
    2.0,
    2.5,
    2.5,
    2.0,
    1.5,
    1.0,
    0.7,
    0.5,
    0.3,
    0.2,
    0.1,
    0.05,
    0.02,
)


def _distribuir_lojas(quantidade: int) -> list[int]:
    """Divide ``quantidade`` entre as 5 lojas com partes determinísticas."""
    n = len(LOJAS)
    partes = []
    resto = quantidade
    for i in range(n):
        # 40%, 30%, 15%, 10%, 5% aproximado
        proporcao = [0.40, 0.30, 0.15, 0.10, 0.05][i]
        q = max(0, round(quantidade * proporcao))
        partes.append(min(q, resto))
        resto -= q
    # distribui o resto na última loja
    partes[-1] += resto
    return partes


def gerar_demanda_historica(
    seed: int = SEED_PADRAO, n_semanas: int = 16, somente_historicas: bool = True
) -> BaseDemanda:
    """Gera demanda semanal para cada SKU (referência) por coleção e loja.

    Com ``somente_historicas=True`` (default) a demanda da coleção-alvo é omitida
    (filtro anti-vazamento ``colecoes.eh_historica``); o consumo do RNG é o mesmo,
    então as séries históricas não mudam entre os dois modos.
    """
    cad = gerar_cadastros(seed)
    ids_historicas = {c["id"] for c in cad.colecoes if c["eh_historica"]}
    rng = random.Random(seed)
    registros: list[DemandaSemanal] = []

    sku_colecao: dict[int, int] = {}
    for sku in cad.skus:
        ref = next((r for r in cad.referencias if r["id"] == sku["referencia_id"]), None)
        sku_colecao[sku["id"]] = ref["colecao_id"] if ref else 0

    lojas = [loja for loja in cad.lojas]

    for sku in cad.skus:
        colecao_id = sku_colecao[sku["id"]]
        # Cauda longa: grande maioria com 1-2 pares, poucos best-sellers com volumes maiores
        base_qty = rng.choices([1, 2, 3, 4, 5, 8, 12], weights=[55, 25, 10, 5, 3, 1.5, 0.5], k=1)[0]
        for w in range(n_semanas):
            fator = CURVA_VIDA[w] if w < len(CURVA_VIDA) else 0.0
            total = max(1, int(base_qty * fator))
            partes = _distribuir_lojas(total)
            for i, loja in enumerate(lojas):
                q = partes[i]
                if q > 0 and (not somente_historicas or colecao_id in ids_historicas):
                    registros.append(
                        DemandaSemanal(
                            colecao_id=colecao_id,
                            sku_id=sku["id"],
                            loja_id=loja["id"],
                            semana_relativa=w,
                            quantidade=q,
                        )
                    )

    return BaseDemanda(seed=seed, registros=registros)


@dataclass(frozen=True)
class VendasLoja:
    variante_id: int
    loja_codigo: str
    data_hora: datetime
    quantidade: int
    preco_unitario: float
    origem: str


@dataclass(frozen=True)
class BaseVendas:
    seed: int
    registros: list[VendasLoja]


def gerar_vendas_loja(seed: int = SEED_PADRAO, total_vendas: int = 500) -> BaseVendas:
    """Gera vendas fictícias por loja e variante."""
    faixas_preco = {
        "sapatilhas": (350, 550),
        "scarpins": (590, 950),
        "sandálias": (390, 700),
        "rasteiras e papetes": (300, 600),
        "mules e clogs": (450, 800),
        "mocassins e loafers": (600, 1100),
        "botas e coturnos": (700, 1300),
    }

    rng = random.Random(seed)
    cad = gerar_cadastros(seed)
    ref_map = {r["id"]: r for r in cad.referencias}
    loja_codigos = [loja["codigo"] for loja in cad.lojas]
    variantes_ids = [v["id"] for v in cad.variantes]

    registros: list[VendasLoja] = []
    while len(registros) < total_vendas:
        ref_id = rng.choice(list(ref_map.keys()))
        cat = ref_map[ref_id]["categoria"]
        var_id = rng.choice(variantes_ids)
        loja = rng.choice(loja_codigos)
        q = rng.randint(1, 4)
        low, high = faixas_preco.get(cat, (350, 700))
        price = round(rng.uniform(low, high) / 10) * 10 - 0.90
        days_offset = rng.randint(1, 30)
        launch = ref_map[ref_id]["data_lancamento"]
        hour = rng.randint(10, 18)
        minute = rng.randint(0, 59)
        data_hora = datetime.combine(launch + timedelta(days=days_offset), time(hour, minute))

        registros.append(
            VendasLoja(
                variante_id=var_id,
                loja_codigo=loja,
                data_hora=data_hora,
                quantidade=q,
                preco_unitario=price,
                origem="historico",
            )
        )

    return BaseVendas(seed=seed, registros=registros)


def gerar_demanda_e_vendas(seed: int = SEED_PADRAO) -> tuple[BaseDemanda, BaseVendas]:
    """Conveniência: gera demanda e vendas com a mesma seed."""
    return gerar_demanda_historica(seed), gerar_vendas_loja(seed)
