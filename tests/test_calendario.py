from datetime import date, datetime

import pytest

from amethyst.calendario import CalendarioFabrica


@pytest.fixture
def cal() -> CalendarioFabrica:
    return CalendarioFabrica()


def test_dia_util_segunda_a_sexta(cal: CalendarioFabrica) -> None:
    assert cal.eh_dia_util(date(2026, 12, 21))  # segunda
    assert cal.eh_dia_util(date(2026, 12, 25))  # sexta
    assert not cal.eh_dia_util(date(2026, 12, 26))  # sábado
    assert not cal.eh_dia_util(date(2026, 12, 27))  # domingo


def test_feriado_configuravel(cal: CalendarioFabrica) -> None:
    feriado = date(2026, 12, 24)
    cal2 = CalendarioFabrica(feriados=frozenset({feriado}))
    assert cal.eh_dia_util(feriado)
    assert not cal2.eh_dia_util(feriado)
    assert cal2.proximo_dia_util(date(2026, 12, 23)) == date(2026, 12, 25)


def test_adicionar_dias_uteis(cal: CalendarioFabrica) -> None:
    # Quinta 17/12/2026 -> 1 dia útil depois = sexta 18
    assert cal.adicionar_dias_uteis(date(2026, 12, 17), 1) == date(2026, 12, 18)
    # Sexta 18 + 1 dia útil = segunda 21
    assert cal.adicionar_dias_uteis(date(2026, 12, 18), 1) == date(2026, 12, 21)
    # Com incluir=True, a própria sexta conta como dia 1
    assert cal.adicionar_dias_uteis(date(2026, 12, 18), 1, incluir=True) == date(2026, 12, 18)
    assert cal.adicionar_dias_uteis(date(2026, 12, 18), 2, incluir=True) == date(2026, 12, 21)


def test_sla_pedido_recebido_quinta(cal: CalendarioFabrica) -> None:
    # Recebido quinta 17/12 às 10h: dia 1 = sexta 18; contando 4 dias úteis
    # (sex, seg, ter, qua) o prazo é o fim de quarta 23/12.
    prazo = cal.prazo_sla_pedido(datetime(2026, 12, 17, 10, 0))
    assert prazo.date() == date(2026, 12, 23)
    assert prazo.hour == 23


def test_sla_pedido_recebido_apos_18h_ou_fim_de_semana(cal: CalendarioFabrica) -> None:
    # Sexta 18/12 às 19h -> primeiro dia útil seguinte = segunda 21; prazo quinta 24.
    assert cal.prazo_sla_pedido(datetime(2026, 12, 18, 19, 0)).date() == date(2026, 12, 24)
    # Sábado 19/12 -> mesma coisa: dia 1 = segunda 21; prazo quinta 24.
    assert cal.prazo_sla_pedido(datetime(2026, 12, 19, 9, 0)).date() == date(2026, 12, 24)


def test_sla_pula_feriado(cal: CalendarioFabrica) -> None:
    cal2 = CalendarioFabrica(feriados=frozenset({date(2026, 12, 24)}))
    # Recebido quinta 17/12: sex 18 (1), seg 21 (2), ter 22 (3), qua 23 (4)
    assert cal2.prazo_sla_pedido(datetime(2026, 12, 17, 10, 0)).date() == date(2026, 12, 23)
    # Recebido sexta 18/12: seg 21 (1), ter 22 (2), qua 23 (3), qui 24 é feriado,
    # sex 25 (4) -> prazo sexta 25.
    assert cal2.prazo_sla_pedido(datetime(2026, 12, 18, 10, 0)).date() == date(2026, 12, 25)


def test_horas_operacionais_entre(cal: CalendarioFabrica) -> None:
    # Segunda 21 a sexta 25 = 5 dias úteis = 80 horas-operacionais.
    assert cal.horas_operacionais_entre(date(2026, 12, 21), date(2026, 12, 25)) == 80.0
    # Sábado a domingo = 0.
    assert cal.horas_operacionais_entre(date(2026, 12, 26), date(2026, 12, 27)) == 0.0


def test_avancar_horas_operacionais(cal: CalendarioFabrica) -> None:
    # Quarta 23/12 10h→ +16h: 6h restam hoje (até 16h) + 10h na quinta = qui 10h.
    assert cal.avancar_horas_operacionais(datetime(2026, 12, 23, 10, 0), 16) == datetime(
        2026, 12, 24, 10, 0
    )
    # Sábado 26/12 10h → +2h = segunda 28/12 02h.
    assert cal.avancar_horas_operacionais(datetime(2026, 12, 26, 10, 0), 2) == datetime(
        2026, 12, 28, 2, 0
    )
    # 32 horas-operacionais (lead time de produção) partindo de segunda 21/12 00h:
    # 16h na segunda + 16h na terça = terça 22/12 16h.
    assert cal.avancar_horas_operacionais(datetime(2026, 12, 21, 0, 0), 32) == datetime(
        2026, 12, 22, 16, 0
    )
    with pytest.raises(ValueError):
        cal.avancar_horas_operacionais(datetime(2026, 12, 21, 0, 0), -1)
