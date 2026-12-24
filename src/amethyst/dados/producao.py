"""Tempos-padrão por categoria/setor e roteiros por referência.

Calibrados para o lead time de produção de 2 dias úteis (32 horas-operacionais)
sem fila, com a Costura como gargalo (maior tempo por par). Os roteiros seguem o
fluxo de setores da especificação, uma operação por setor.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from amethyst.dados.cadastros import CATEGORIAS, gerar_cadastros
from amethyst.dados.frota import SETOR_GARGALO, SETORES

SEED_PADRAO = 20270101

# Minutos por par (base) e tempo fixo (min) por setor — valores fictícios.
# Costura tem o maior tempo por par (gargalo); demais setores, menores.
TEMPOS_BASE: dict[str, tuple[float, float]] = {
    "Corte": (2.0, 20.0),
    SETOR_GARGALO: (4.5, 30.0),
    "Pré-montagem": (1.5, 15.0),
    "Montagem": (2.5, 20.0),
    "Acabamento": (1.2, 10.0),
    "Embalagem/Expedição": (0.8, 10.0),
}

# Multiplicador de complexidade por categoria (botas > sapatilhas).
MULTIPLICADOR_CATEGORIA: dict[str, float] = {
    "sapatilhas": 0.9,
    "scarpins": 1.0,
    "sandálias": 0.95,
    "rasteiras e papetes": 0.85,
    "mules e clogs": 1.05,
    "mocassins e loafers": 1.15,
    "botas e coturnos": 1.4,
}

# Equipamento padrão de cada operação por setor (código da frota).
EQUIPAMENTO_PADRAO: dict[str, str] = {
    "Corte": "CNC",
    "Costura": "POST1",
    "Pré-montagem": "COLA",
    "Montagem": "BIQ",
    "Acabamento": "POL",
    "Embalagem/Expedição": "EMB",
}


@dataclass(frozen=True)
class TempoPadrao:
    """Tempo-padrão por categoria e setor."""

    categoria: str
    setor: str
    sequencia: int
    minutos_por_par: float
    tempo_fixo_min: float


@dataclass(frozen=True)
class OperacaoRoteiro:
    """Uma operação do roteiro de uma referência."""

    referencia_id: int
    sequencia: int
    setor: str
    operacao: str
    equipamento_codigo: str
    minutos_por_par: float
    tempo_fixo_min: float


def tempos_padrao_por_categoria() -> list[TempoPadrao]:
    """Tempos-padrão de todas as combinações categoria × setor."""
    tempos: list[TempoPadrao] = []
    for categoria in CATEGORIAS:
        mult = MULTIPLICADOR_CATEGORIA[categoria]
        for seq, setor in enumerate(SETORES, start=1):
            base, fixo = TEMPOS_BASE[setor]
            tempos.append(
                TempoPadrao(
                    categoria=categoria,
                    setor=setor,
                    sequencia=seq,
                    minutos_por_par=round(base * mult, 2),
                    tempo_fixo_min=fixo,
                )
            )
    return tempos


def gerar_roteiros(seed: int = SEED_PADRAO) -> list[OperacaoRoteiro]:
    """Roteiro por referência: uma operação por setor, em ordem de fluxo."""
    cad = gerar_cadastros(seed)
    rng = random.Random(seed)
    roteiros: list[OperacaoRoteiro] = []

    for ref in cad.referencias:
        categoria = ref["categoria"]
        mult = MULTIPLICADOR_CATEGORIA[categoria]
        for seq, setor in enumerate(SETORES, start=1):
            base, fixo = TEMPOS_BASE[setor]
            # variação determinística por referência (±10%) para não repetir tempos
            jitter = rng.uniform(-0.10, 0.10)
            minutos = round(base * mult * (1 + jitter), 2)
            roteiros.append(
                OperacaoRoteiro(
                    referencia_id=ref["id"],
                    sequencia=seq,
                    setor=setor,
                    operacao=f"{seq:02d} · {setor} de {categoria}",
                    equipamento_codigo=EQUIPAMENTO_PADRAO[setor],
                    minutos_por_par=minutos,
                    tempo_fixo_min=fixo,
                )
            )
    return roteiros


def minutos_totais_roteiro(roteiro: list[OperacaoRoteiro], quantidade_pares: int) -> float:
    """Minutos totais de uma OP: soma de (min/par × pares + tempo fixo)."""
    return sum(op.minutos_por_par * quantidade_pares + op.tempo_fixo_min for op in roteiro)


def cabe_no_lead_time(
    roteiro: list[OperacaoRoteiro],
    quantidade_pares: int,
    horas_por_dia_util: float = 16.0,
    dias_uteis: int = 2,
) -> bool:
    """Verifica se o lote cabe no lead time de produção sem fila."""
    total_h = minutos_totais_roteiro(roteiro, quantidade_pares) / 60.0
    return total_h <= horas_por_dia_util * dias_uteis
