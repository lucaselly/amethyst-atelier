"""Fixtures compartilhadas dos testes de previsão e de MPS (cargas caras)."""

from __future__ import annotations

import pytest

from amethyst.dados.banco import carregar_base
from amethyst.mps.cli import executar_plano
from amethyst.mps.config import MpsParams
from amethyst.mps.dados import DadosMps, carregar_dados
from amethyst.mps.rodadas import PlanoMps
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


@pytest.fixture(scope="session")
def banco_mps(tmp_path_factory: pytest.TempPathFactory):
    """Base materializada em diretório temporário (não polui ``data/amethyst.db``)."""
    banco = tmp_path_factory.mktemp("mps") / "amethyst.db"
    carregar_base(banco)
    return banco


@pytest.fixture(scope="session")
def dados_mps(banco_mps) -> DadosMps:
    """Entradas do MPS (previsão e lote recalculados pelo Projeto 1 se preciso)."""
    return carregar_dados(20270101, 9, banco=banco_mps)


@pytest.fixture(scope="session")
def plano_mps(dados_mps: DadosMps) -> PlanoMps:
    """Plano base: seed 20270101, coleção 9, L=8 (docs/10 §8.5)."""
    return executar_plano(
        20270101,
        9,
        "base",
        MpsParams(seed=20270101, colecao_alvo=9, L=8),
        dados=dados_mps,
    )
