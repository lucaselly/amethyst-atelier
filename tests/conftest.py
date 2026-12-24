"""Fixtures compartilhadas dos testes de previsão (carga e backtest caros)."""

from __future__ import annotations

import pytest

from amethyst.previsao.backtest import rodar_backtest
from amethyst.previsao.cli import ResultadoPrevisao, executar_previsao
from amethyst.previsao.config import PARAMETROS_PADRAO
from amethyst.previsao.dados import DadosPrevisao, carregar_do_gerador


@pytest.fixture(scope="session")
def dados_previsao() -> DadosPrevisao:
    return carregar_do_gerador()


@pytest.fixture(scope="session")
def backtest_loco(dados_previsao: DadosPrevisao) -> dict:
    return rodar_backtest(dados_previsao, PARAMETROS_PADRAO)


@pytest.fixture(scope="session")
def previsao_alvo(dados_previsao: DadosPrevisao) -> ResultadoPrevisao:
    return executar_previsao(dados=dados_previsao)
