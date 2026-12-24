"""Teste de aceite da metodologia: backtest LOCO real + critérios do §5.3.

Estes testes rodam o backtest completo (8 dobras, método principal × B1 × B2) e
verificam os critérios de aceite do docs/08 §5.3 — não são ajustados para passar:
uma falha aqui é resultado real do método contra a base.
"""

from __future__ import annotations

import pytest

from amethyst.previsao.backtest import (
    LIMITE_VIES_LOJA,
    LIMITE_VIES_NACIONAL,
    MELHORIA_MINIMA_WMAPE,
    PROTOCOLO_LOCO,
    avaliar_criterios,
    dobras_loco,
    media_metricas,
    rodar_backtest,
)
from amethyst.previsao.config import PARAMETROS_PADRAO

pytestmark = pytest.mark.acceptance


def _detalhe(backtest: dict) -> str:
    metodo = backtest["media"]["metodo"]
    b1 = backtest["media"]["b1"]
    b2 = backtest["media"]["b2"]
    return (
        f"metodo: wmape_nac={metodo['wmape_nacional']:.4f} "
        f"wmape_cat={metodo['wmape_categoria']:.4f} mape_sku={metodo['mape_sku']:.4f} "
        f"vies={metodo['vies_nacional']:+.4f} vies_loja_max={metodo['vies_loja_max']:.4f} | "
        f"B1: wmape_nac={b1['wmape_nacional']:.4f} wmape_cat={b1['wmape_categoria']:.4f} "
        f"mape_sku={b1['mape_sku']:.4f} | B2: wmape_nac={b2['wmape_nacional']:.4f}"
    )


def test_backtest_loco_tem_oito_dobras_sem_vazamento(dados_previsao, backtest_loco) -> None:
    dobras = dobras_loco(dados_previsao)
    assert len(dobras) == 8
    assert backtest_loco["protocolo"] == PROTOCOLO_LOCO
    assert len(backtest_loco["dobras"]) == 8
    for dobra in backtest_loco["dobras"]:
        assert dobra["colecao_teste_id"] not in dobra["colecoes_treino"]
        assert set(dobra["metricas"]) == {"metodo", "b1", "b2"}
    assert media_metricas(backtest_loco["dobras"]) == backtest_loco["media"]


def test_aceite_wmape_nacional_melhora_5pct_sobre_baselines(backtest_loco) -> None:
    media = backtest_loco["media"]
    metodo = media["metodo"]["wmape_nacional"]
    for baseline in ("b1", "b2"):
        limite = MELHORIA_MINIMA_WMAPE * media[baseline]["wmape_nacional"]
        assert metodo <= limite, (
            f"critério 1 (§5.3) falhou contra {baseline}: {metodo:.4f} > {limite:.4f}. "
            + _detalhe(backtest_loco)
        )


def test_aceite_vies_nacional(backtest_loco) -> None:
    vies = abs(backtest_loco["media"]["metodo"]["vies_nacional"])
    assert vies <= LIMITE_VIES_NACIONAL, (
        f"critério 2 (§5.3) falhou: |viés nacional| = {vies:.4f}. " + _detalhe(backtest_loco)
    )


def test_aceite_vies_por_loja(backtest_loco) -> None:
    vies_loja = backtest_loco["media"]["metodo"]["vies_loja"]
    assert len(vies_loja) == 5
    for loja, valor in vies_loja.items():
        assert abs(valor) <= LIMITE_VIES_LOJA, (
            f"critério 3 (§5.3) falhou na loja {loja}: viés = {valor:+.4f}. "
            + _detalhe(backtest_loco)
        )


def test_aceite_wmape_categoria_nao_piora_que_b1(backtest_loco) -> None:
    media = backtest_loco["media"]
    metodo = media["metodo"]["wmape_categoria"]
    assert metodo <= media["b1"]["wmape_categoria"], (
        f"critério 4 (§5.3) falhou: {metodo:.4f} > {media['b1']['wmape_categoria']:.4f}. "
        + _detalhe(backtest_loco)
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "critério 5 estrutural (doc 08 §5.3): cauda longa — 56% dos SKUs no mínimo de "
        "exposição; grade α confirmou o trade-off MAPE×WMAPE (doc 08 §9.1); "
        "decisão do dono do produto em 24/12/2026: aceitar com limitação documentada"
    ),
)
def test_aceite_mape_por_sku_nao_piora_que_b1(backtest_loco) -> None:
    media = backtest_loco["media"]
    metodo = media["metodo"]["mape_sku"]
    assert metodo <= media["b1"]["mape_sku"], (
        f"critério 5 (§5.3) falhou: {metodo:.4f} > {media['b1']['mape_sku']:.4f}. "
        + _detalhe(backtest_loco)
    )


def test_aceite_agrega_os_criterios(backtest_loco) -> None:
    criterios = avaliar_criterios(backtest_loco["media"])["criterios"]
    assert set(criterios) == {
        "wmape_vs_b1",
        "wmape_vs_b2",
        "vies_nacional",
        "vies_loja",
        "wmape_categoria_vs_b1",
        "mape_sku_vs_b1",
    }
    for nome, criterio in backtest_loco["criterios"].items():
        assert criterio["ok"] == criterios[nome]["ok"]


def test_sanity_do_alvo_dentro_da_banda(previsao_alvo) -> None:
    sanity = previsao_alvo.sanity
    assert sanity["real"] == pytest.approx(15810, abs=1)
    assert sanity["ok"], f"previsão fora da banda de ±15% do real gerado: {sanity}"


def test_backtest_walk_forward_e_estrito(dados_previsao) -> None:
    resultado = rodar_backtest(dados_previsao, PARAMETROS_PADRAO, protocolo="walk_forward")
    assert len(resultado["dobras"]) == 7
    for dobra in resultado["dobras"]:
        assert dobra["colecao_teste_id"] not in dobra["colecoes_treino"]
        assert max(dobra["colecoes_treino"]) < dobra["colecao_teste_id"]
