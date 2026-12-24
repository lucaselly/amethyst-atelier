"""Testes de aceite do MPS: critérios 1–5 do docs/10 §6.3 (base, L=8).

Estes testes rodam o plano real e verificam os critérios de aceite do módulo —
não são ajustados para passar: uma falha aqui é resultado real da metodologia
contra a base (precedente: critério 5 do Projeto 1, doc 08 §9.1).
"""

from __future__ import annotations

import pytest

from amethyst.mps import nivelamento
from amethyst.mps.cli import executar_plano
from amethyst.mps.config import MpsParams
from amethyst.mps.rodadas import hash_plano

pytestmark = pytest.mark.acceptance

CFG = MpsParams(seed=20270101, colecao_alvo=9, L=8)


def test_criterio_1_prontidao_d7_completa(plano_mps) -> None:
    """Prontidão D-7 = 100% (lote ≥ N_exp em todo sku × loja) — invariante do contrato."""
    rede = plano_mps.metricas["rede"]
    assert rede["d7_ok"] == rede["d7_total"] == 2460
    assert rede["d7_pct"] == 100.0
    assert rede["d7_deficiencia_pares"] == 0


def test_criterio_2_zero_rupturas_na_base(plano_mps) -> None:
    """Base 0–25: zero rupturas (PAB ≥ 0 em todo sku-loja-semana)."""
    assert plano_mps.metricas["rede"]["ruptura_sku_loja_semana"] == 0
    assert (plano_mps.pab_loja["pab"] >= 0).all()


def test_criterio_3_capacidade_respeitada(plano_mps) -> None:
    """Nenhum setor > 100% da capacidade em qualquer semana; alertas > 90% c/ reserva.

    Base L=8: sem alertas e gargalo (Montagem, §4.1) com folga abaixo de 90%.
    """
    assert float(plano_mps.carga["utilizacao_pct"].max()) < 100.0
    assert plano_mps.metricas["alertas"] == []
    pico = plano_mps.metricas["picos"][nivelamento.SETOR_GARGALO]
    assert pico["utilizacao_pct"] < 100.0 * CFG.alerta_util


def test_criterio_4_ancora_dentro_de_2_por_cento(plano_mps) -> None:
    """|real − previsto| 0–15 ≤ 2% (âncora do gerador, doc 08 §5.4)."""
    ancora = plano_mps.metricas["backtest"]
    assert abs(ancora["erro_relativo"]) <= ancora["limite"]
    assert ancora["dentro_do_limite"] is True


def test_criterio_5_determinismo_replay(dados_mps) -> None:
    """Replay: duas execuções completas → hashes idênticos das saídas."""
    primeira = executar_plano(20270101, 9, "base", CFG, dados=dados_mps)
    segunda = executar_plano(20270101, 9, "base", CFG, dados=dados_mps)
    assert hash_plano(primeira) == hash_plano(segunda)
