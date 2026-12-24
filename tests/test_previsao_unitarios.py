"""Testes unitários de similaridade, curva, escala, abertura e métricas (docs/08 §8.5)."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from amethyst.previsao.abertura import (
    abrir_previsao,
    alocar_maiores_restos,
    alocar_serie,
    lotes_lancamento,
    mix_lojas,
    projetar_grade,
)
from amethyst.previsao.backtest import mape_por_sku, vies, wmape
from amethyst.previsao.config import PARAMETROS_PADRAO, ParametrosPrevisao
from amethyst.previsao.curva import curva_ponderada, curvas_por_sku, parametros_curva
from amethyst.previsao.escala import escala_blend, escala_total, serie_do_sku
from amethyst.previsao.similaridade import (
    FALLBACK_CATEGORIA,
    FALLBACK_CATEGORIA_ESTACAO,
    FALLBACK_MATERIAL,
    calcular_escores,
    kernel_preco,
    selecionar_analogos,
)

CFG = PARAMETROS_PADRAO


def _linha(**campos: object) -> dict[str, object]:
    base = {
        "sku_id": 1,
        "colecao_id": 1,
        "categoria": "sapatilhas",
        "linha": "L1",
        "material_principal": "couro liso",
        "tipo_salto": "baixo",
        "solado": "couro",
        "preco": 400.0,
        "cor": "preto",
        "estacao": "Verão",
        "ano_lancamento": 2023,
        "eh_historica": True,
    }
    base.update(campos)
    return base


def _candidatos(n: int = 10, **campos: object) -> pd.DataFrame:
    linhas = [_linha(sku_id=i + 1, colecao_id=1 + i % 3, **campos) for i in range(n)]
    return pd.DataFrame(linhas)


def test_kernel_preco_unitario_e_meia_ampla() -> None:
    assert kernel_preco(400.0, np.array([400.0]), 0.25)[0] == pytest.approx(1.0)
    desvio = math.exp(-((math.log(1.27)) ** 2) / (2 * 0.25**2))
    assert kernel_preco(400.0, np.array([400.0 * 1.27]), 0.25)[0] == pytest.approx(desvio, abs=1e-9)
    assert kernel_preco(400.0, np.array([800.0]), 0.25)[0] < 0.1


def test_filtro_duro_categoria_e_estacao() -> None:
    candidatos = pd.concat(
        [
            _candidatos(6, estacao="Verão"),
            _candidatos(6, estacao="Inverno"),
            _candidatos(6, categoria="botas e coturnos", estacao="Verão"),
        ],
        ignore_index=True,
    )
    alvo = pd.Series(_linha(sku_id=99))
    analogos, nivel = selecionar_analogos(alvo, candidatos, CFG)
    assert nivel == FALLBACK_CATEGORIA_ESTACAO
    assert len(analogos) == 6
    assert (analogos["sku_id"] <= 6).all()  # somente categoria e estação do alvo


def test_relaxamento_de_estacao_e_material_sao_auditados() -> None:
    alvo = pd.Series(_linha(sku_id=99))
    # menos de n_min na mesma estação -> relaxa estação (penalidade 0,5)
    candidatos = pd.concat(
        [_candidatos(2, estacao="Verão"), _candidatos(4, estacao="Inverno")],
        ignore_index=True,
    )
    _, nivel = selecionar_analogos(alvo, candidatos, CFG)
    assert nivel == FALLBACK_CATEGORIA
    # material estranho ao histórico -> fallback com penalidade de material
    alvo_camurca = pd.Series(_linha(sku_id=99, material_principal="camurça"))
    _, nivel_material = selecionar_analogos(alvo_camurca, candidatos, CFG)
    assert nivel_material == FALLBACK_MATERIAL


def test_calcular_escores_zera_material_diferente() -> None:
    candidatos = pd.concat(
        [
            _candidatos(4, material_principal="couro liso"),
            _candidatos(4, material_principal="camurça"),
        ],
        ignore_index=True,
    )
    alvo = pd.Series(_linha(sku_id=99, material_principal="camurça"))
    escores = calcular_escores(alvo, candidatos, CFG)
    assert (escores.iloc[:4] == 0).all()
    assert (escores.iloc[4:] > 0).all()
    # com poucas análogas do mesmo material, o guard relaxa o material (auditado)
    analogos, nivel = selecionar_analogos(alvo, candidatos, CFG)
    assert nivel == FALLBACK_MATERIAL
    assert analogos["escore"].max() > 0


def test_top_k_pesos_e_ordem_estavel() -> None:
    cfg = ParametrosPrevisao(top_k=5)
    candidatos = _candidatos(12)
    alvo = pd.Series(_linha(sku_id=99))
    analogos, _ = selecionar_analogos(alvo, candidatos, cfg)
    assert len(analogos) == 5
    assert analogos["peso"].sum() == pytest.approx(1.0)
    chaves = list(
        zip(
            analogos["escore"],
            analogos["colecao_id"],
            analogos["sku_id"],
            strict=True,
        )
    )
    assert chaves == sorted(chaves, key=lambda c: (-c[0], -c[1], c[2]))
    # empate de escore: coleção desc e, dentro dela, sku asc
    assert list(analogos["escore"]) == sorted(analogos["escore"], reverse=True)


def test_curva_normalizada_e_soma_um() -> None:
    serie = pd.DataFrame(
        {w: [max(0, 10 - abs(4 - w)), max(0, 6 - abs(2 - w))] for w in range(16)},
        index=[1, 2],
    )
    curvas = curvas_por_sku(serie)
    assert curvas.loc[1].sum() == pytest.approx(1.0)
    curva = curva_ponderada(curvas, [1, 2], np.array([0.7, 0.3]))
    assert curva.sum() == pytest.approx(1.0)
    esperada = 0.7 * curvas.loc[1].to_numpy() + 0.3 * curvas.loc[2].to_numpy()
    assert np.allclose(curva, esperada / esperada.sum())


def test_curva_de_um_unico_analogo_e_a_propria_curva() -> None:
    serie = pd.DataFrame({w: [max(0, 8 - abs(3 - w))] for w in range(16)}, index=[7])
    curvas = curvas_por_sku(serie)
    assert np.allclose(curva_ponderada(curvas, [7], np.array([1.0])), curvas.loc[7])


def test_parametros_da_curva_detectam_pico_e_meia_vida() -> None:
    curva = np.array(
        [
            0.03,
            0.05,
            0.07,
            0.1,
            0.12,
            0.12,
            0.1,
            0.08,
            0.07,
            0.05,
            0.04,
            0.04,
            0.04,
            0.03,
            0.03,
            0.03,
        ]
    )
    parametros = parametros_curva(curva / curva.sum())
    assert parametros["semana_pico"] == 4
    assert parametros["participacao_semana_0"] < 0.05
    assert parametros["meia_vida_semanas"] == 5  # primeira semana com C(w) <= metade do pico


def test_escala_media_ponderada_e_serie_inteira() -> None:
    assert escala_total(np.array([0.75, 0.25]), np.array([20.0, 40.0])) == pytest.approx(25.0)
    curva = np.full(16, 1 / 16)
    serie = serie_do_sku(32.0, curva, CFG)
    assert serie.sum() == 32
    assert serie.dtype == np.int64
    assert serie_do_sku(0.0, curva, CFG).sum() == 0


def test_escala_blend_pontas_e_erro_de_alpha() -> None:
    pesos = np.array([0.75, 0.25])
    totais = np.array([20.0, 40.0])
    assert escala_blend(pesos, totais, 10.0, 1.0) == pytest.approx(25.0)
    assert escala_blend(pesos, totais, 10.0, 0.0) == pytest.approx(10.0)
    assert escala_blend(pesos, totais, 10.0, 0.5) == pytest.approx(17.5)
    with pytest.raises(ValueError):
        escala_blend(pesos, totais, 10.0, 1.5)


def test_maiores_restos_conservam_o_total() -> None:
    pesos = pd.Series({"a": 0.5, "b": 0.3, "c": 0.2})
    assert alocar_maiores_restos(10, pesos).to_dict() == {"a": 5, "b": 3, "c": 2}
    partes = alocar_maiores_restos(7, pesos)
    assert int(partes.sum()) == 7
    assert alocar_maiores_restos(0, pesos).sum() == 0


def test_serie_por_loja_conserva_cada_semana_e_nao_zera_loja_pequena() -> None:
    mix = pd.Series({1: 0.31, 2: 0.26, 3: 0.09, 4: 0.04, 5: 0.30})
    serie = np.array([1, 1, 1, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1])
    alocado = alocar_serie(serie, mix)
    assert np.array_equal(alocado.sum(axis=1), serie)
    assert alocado.sum(axis=0).sum() == serie.sum()
    assert alocado[:, 3].sum() > 0  # LRJ (4%) recebe parte ao longo do horizonte


def test_abertura_preserva_o_total_nacional_por_sku_e_semana() -> None:
    mix = pd.Series({1: 0.4, 2: 0.3, 3: 0.2, 4: 0.1})
    nacional = pd.DataFrame([[3, 4, 0, 1], [0, 1, 2, 5]], index=[10, 11], columns=range(4))
    aberta = abrir_previsao(nacional, mix, CFG)
    somas = aberta.groupby(["sku_id", "semana_relativa"])["quantidade_prevista"].sum()
    for sku in nacional.index:
        for semana in range(4):
            assert somas.loc[(sku, semana)] == nacional.loc[sku, semana]


def test_mix_de_lojas_estima_participacao_e_fallback() -> None:
    demanda = pd.DataFrame({"loja_id": [1, 2, 3], "quantidade": [60, 30, 10]})
    mix = mix_lojas(demanda, [1, 2, 3])
    assert mix[1] == pytest.approx(0.6)
    assert mix.sum() == pytest.approx(1.0)
    uniforme = mix_lojas(pd.DataFrame({"loja_id": [], "quantidade": []}), [1, 2])
    assert uniforme.tolist() == [0.5, 0.5]
    sem_loja = mix_lojas(demanda, [1, 2, 3, 4])
    assert sem_loja.sum() == pytest.approx(1.0)
    assert sem_loja[4] > 0


def test_lote_de_lancamento_soma_4_semanas_e_exposicao() -> None:
    previsao = pd.DataFrame(
        {
            "sku_id": [1] * 6,
            "loja_id": [5] * 6,
            "semana_relativa": list(range(6)),
            "quantidade_prevista": [0, 1, 0, 1, 7, 9],
        }
    )
    exposicao = pd.DataFrame({"sku_id": [1], "loja_id": [5], "minimo_exibicao": [16]})
    lotes = lotes_lancamento(previsao, exposicao, "2026-09-01", CFG)
    linha = lotes.iloc[0]
    assert linha["quantidade_4_semanas"] == 2
    assert linha["lote_lancamento"] == 2 + 16
    assert linha["data_necessidade"] == "2026-08-25"


def test_grade_de_tamanhos_preserva_a_quantidade() -> None:
    grade = pd.DataFrame({"tamanho": [33, 34, 35], "participacao": [0.5, 0.3, 0.2]})
    quantidades = pd.DataFrame({"sku_id": [1, 1], "loja_id": [1, 2], "quantidade": [10, 3]})
    grade_prevista = projetar_grade(quantidades, grade)
    somas = grade_prevista.groupby(["sku_id", "loja_id"])["quantidade"].sum()
    assert somas.loc[(1, 1)] == 10
    assert somas.loc[(1, 2)] == 3
    assert grade_prevista[grade_prevista.loja_id == 1].set_index("tamanho")[
        "quantidade"
    ].to_dict() == {33: 5, 34: 3, 35: 2}


def test_metricas_com_caso_manual() -> None:
    previsto = pd.Series([3.0, 3.0])
    real = pd.Series([2.0, 2.0])
    assert wmape(previsto, real) == pytest.approx(0.5)
    assert vies(previsto, real) == pytest.approx(0.5)
    assert vies(previsto, previsto) == 0.0

    prev_nac = pd.DataFrame({0: [1, 4], 1: [1, 4]}, index=[1, 2])
    real_nac = pd.DataFrame({0: [1, 2], 1: [1, 2]}, index=[1, 2])
    assert mape_por_sku(prev_nac, real_nac) == pytest.approx(0.5)
