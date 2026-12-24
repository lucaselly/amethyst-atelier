"""Calendário do MPS: semanas de lançamento, D-7 e expedições CD → loja (§3.1).

Reusa :class:`amethyst.calendario.CalendarioFabrica` (dias úteis seg–sex,
feriados configuráveis). Semana 0 = semana do lançamento: inicia na segunda-feira
da semana da ``data_lancamento`` (coleção 9: 2026-08-31). D-7 = 7 dias corridos
antes do lançamento (2026-08-25) e a expedição de cada loja é D-7 menos o lead
CD → loja em dias úteis.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from amethyst.calendario import CalendarioFabrica


@dataclass(frozen=True)
class Expedicao:
    """Expedição de uma loja: prazo de saída do CD e semana do MPS."""

    loja_id: int
    codigo: str
    lead_dias_uteis: int
    data_expedicao: date
    semana: int


def inicio_semana(data_lancamento: date | str) -> date:
    """Segunda-feira da semana do lançamento (início da semana 0)."""
    dia = pd.Timestamp(data_lancamento).date()
    return dia - timedelta(days=dia.weekday())


def inicio_da_semana(data_lancamento: date | str, semana: int) -> date:
    """Data (segunda) em que começa a semana ``semana`` do plano."""
    return inicio_semana(data_lancamento) + timedelta(days=7 * int(semana))


def semana_de(data_lancamento: date | str, dia: date) -> int:
    """Semana do plano (negativa antes do lançamento) de uma data."""
    return (dia - inicio_semana(data_lancamento)).days // 7


def data_d7(data_lancamento: date | str, dias: int = 7) -> date:
    """Data de necessidade do lote: ``dias`` corridos antes do lançamento."""
    return pd.Timestamp(data_lancamento).date() - timedelta(days=dias)


def expedicoes_por_loja(
    data_lancamento: date | str,
    lojas: pd.DataFrame,
    dias_necessidade: int = 7,
    calendario: CalendarioFabrica | None = None,
) -> pd.DataFrame:
    """Expedição CD → loja: ``D-7`` menos ``lead_time_cd_dias_uteis`` da loja."""
    cal = calendario or CalendarioFabrica()
    limite = data_d7(data_lancamento, dias_necessidade)
    linhas: list[Expedicao] = []
    for linha in lojas.sort_values("loja_id").itertuples(index=False):
        lead = int(linha.lead_time_cd_dias_uteis)
        saida = cal.subtrair_dias_uteis(limite, lead)
        linhas.append(
            Expedicao(
                loja_id=int(linha.loja_id),
                codigo=str(linha.codigo),
                lead_dias_uteis=lead,
                data_expedicao=saida,
                semana=semana_de(data_lancamento, saida),
            )
        )
    return pd.DataFrame(
        {
            "loja_id": [e.loja_id for e in linhas],
            "codigo": [e.codigo for e in linhas],
            "lead_dias_uteis": [e.lead_dias_uteis for e in linhas],
            "data_expedicao": [e.data_expedicao.isoformat() for e in linhas],
            "semana": [e.semana for e in linhas],
        }
    )


def semanas_corte(L: int) -> list[int]:
    """Semanas de entrada em corte do lote: ``−(L+3)..−4`` (§3.5)."""
    return list(range(-(L + 3), -3))


def semanas_saida(L: int) -> list[int]:
    """Semanas de saída da produção do lote: ``−(L+2)..−3`` (pipeline 1 sem.)."""
    return [semana + 1 for semana in semanas_corte(L)]


def inicio_corte(data_lancamento: date | str, L: int) -> date:
    """Data de início do corte do lote (L=8 → 2026-06-15)."""
    return inicio_da_semana(data_lancamento, semanas_corte(L)[0])


def data_liberacao(data_lancamento: date | str, L: int, folga_semanas: int = 1) -> date:
    """Liberação das necessidades: antecede o corte em ``folga_semanas``."""
    return inicio_da_semana(data_lancamento, semanas_corte(L)[0] - int(folga_semanas))
