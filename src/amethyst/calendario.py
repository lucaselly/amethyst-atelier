"""Calendário da fábrica: dias úteis, turnos, SLA e horas-operacionais.

Regras (docs/00-especificacao.md e docs/02-sequenciamento-continuo.md):

- Semana de trabalho: segunda a sexta; feriados são configuráveis (lista de datas).
- Dois turnos de 8h por dia útil = 16 horas-operacionais por dia útil.
- SLA do pedido online: 4 dias úteis. Conta-se o primeiro dia útil seguinte ao
  recebimento como dia 1; recebimento após 18h ou em dia não útil começa a contar
  no primeiro dia útil seguinte. A data-prazo é o fim do 4º dia útil contado assim
  — o pedido pode ser expedido até o fim desse dia.
- Lead time de produção: 2 dias úteis (32 horas-operacionais) do início do corte
  até a entrega na expedição, sem fila.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

HORAS_POR_DIA_UTIL = 16.0
DIAS_UTEIS_SLA = 4
DIAS_UTEIS_PRODUCAO = 2


def _seg_a_sex(d: date) -> bool:
    return d.weekday() < 5


@dataclass(frozen=True)
class CalendarioFabrica:
    """Calendário configurável da fábrica."""

    feriados: frozenset[date] = field(default_factory=frozenset)
    horas_por_dia_util: float = HORAS_POR_DIA_UTIL

    def eh_dia_util(self, d: date) -> bool:
        return _seg_a_sex(d) and d not in self.feriados

    def proximo_dia_util(self, d: date, *, incluir: bool = False) -> date:
        """Primeiro dia útil depois de ``d`` (ou ``d`` mesmo, se ``incluir``)."""
        atual = d if incluir else d + timedelta(days=1)
        while not self.eh_dia_util(atual):
            atual += timedelta(days=1)
        return atual

    def dia_util_anterior(self, d: date, *, incluir: bool = False) -> date:
        atual = d if incluir else d - timedelta(days=1)
        while not self.eh_dia_util(atual):
            atual -= timedelta(days=1)
        return atual

    def adicionar_dias_uteis(self, d: date, n: int, *, incluir: bool = False) -> date:
        """Avança ``n`` dias úteis a partir de ``d``.

        Com ``incluir=True`` e ``d`` útil, ``d`` conta como o primeiro dos ``n``.
        """
        if n < 0:
            return self.subtrair_dias_uteis(d, -n, incluir=incluir)
        if n == 0:
            return d if self.eh_dia_util(d) else self.proximo_dia_util(d)
        atual = d
        restantes = n
        if incluir and self.eh_dia_util(atual):
            restantes -= 1
        while restantes > 0:
            atual = self.proximo_dia_util(atual)
            restantes -= 1
        return atual

    def subtrair_dias_uteis(self, d: date, n: int, *, incluir: bool = False) -> date:
        if n < 0:
            return self.adicionar_dias_uteis(d, -n, incluir=incluir)
        if n == 0:
            return d if self.eh_dia_util(d) else self.dia_util_anterior(d)
        atual = d
        restantes = n
        if incluir and self.eh_dia_util(atual):
            restantes -= 1
        while restantes > 0:
            atual = self.dia_util_anterior(atual)
            restantes -= 1
        return atual

    # --- SLA de pedidos online -------------------------------------------------

    def primeiro_dia_contagem(self, recebido_em: datetime) -> date:
        """Dia 1 da contagem do SLA.

        Recebimento em dia útil até 18h → o próprio dia NÃO conta: o primeiro dia
        útil seguinte é o dia 1. Após 18h ou em dia não útil → o primeiro dia útil
        seguinte ao recebimento é o dia 1 (a mesma regra, na prática). A diferença
        de "após 18h" está no relógio: o prazo é sempre o fim do 4º dia útil a
        partir do dia seguinte ao recebimento.
        """
        return self.proximo_dia_util(recebido_em.date())

    def prazo_sla_pedido(self, recebido_em: datetime) -> datetime:
        """Fim do 4º dia útil contado a partir do primeiro dia útil seguinte."""
        dia1 = self.primeiro_dia_contagem(recebido_em)
        dia4 = self.adicionar_dias_uteis(dia1, DIAS_UTEIS_SLA, incluir=True)
        return datetime.combine(dia4, time(23, 59, 59))

    # --- Horas-operacionais ----------------------------------------------------

    def dias_uteis_entre(self, inicio: date, fim: date) -> int:
        """Número de dias úteis em [inicio, fim] (inclusive nas duas pontas)."""
        if fim < inicio:
            return 0
        total = 0
        atual = inicio
        while atual <= fim:
            if self.eh_dia_util(atual):
                total += 1
            atual += timedelta(days=1)
        return total

    def horas_operacionais_entre(self, inicio: date, fim: date) -> float:
        """Horas-operacionais disponíveis entre ``inicio`` e ``fim`` (inclusive)."""
        return self.dias_uteis_entre(inicio, fim) * self.horas_por_dia_util

    def avancar_horas_operacionais(self, inicio: datetime, horas: float) -> datetime:
        """Avança ``horas`` operacionais a partir de ``inicio``.

        Modelo simplificado de calendário: cada dia útil oferece um bloco contínuo
        de ``horas_por_dia_util`` horas (16h = 2 turnos de 8h), das 00:00 às 16:00
        do relógio. ``inicio`` em dia não útil (ou depois do fim do bloco) é movido
        para o começo do próximo dia útil. O retorno é o instante em que as horas
        se completam.
        """
        if horas < 0:
            raise ValueError("horas deve ser >= 0")
        if horas == 0:
            return inicio

        dia = inicio.date()
        inicio_do_dia = datetime.combine(dia, time(0, 0))
        decorrido = (inicio - inicio_do_dia).total_seconds() / 3600.0
        if not self.eh_dia_util(dia) or decorrido >= self.horas_por_dia_util:
            dia = self.proximo_dia_util(dia)
            decorrido = 0.0

        restante = horas
        while True:
            capacidade_hoje = self.horas_por_dia_util - decorrido
            if restante <= capacidade_hoje:
                segundos = int(round((decorrido + restante) * 3600))
                return datetime.combine(dia, time(0, 0)) + timedelta(seconds=segundos)
            restante -= capacidade_hoje
            dia = self.proximo_dia_util(dia)
            decorrido = 0.0
