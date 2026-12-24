"""Testes unitários do MPS: ondas, nivelamento, carga, calendário e KPIs (§8.5)."""

from __future__ import annotations

import pandas as pd
import pytest

from amethyst.mps import calendario, nivelamento, ondas, site
from amethyst.mps.config import MpsParams
from amethyst.mps.lojas import abrir_ondas, kpis_loja, pab_por_loja

CFG = MpsParams(seed=20270101, colecao_alvo=9)


def _demanda(constante: float, semanas: int = 26, chaves: tuple[int, ...] = (1,)) -> pd.DataFrame:
    linhas = pd.Index(list(chaves), name="sku_id")
    return pd.DataFrame(
        [[float(constante)] * semanas for _ in chaves], index=linhas, columns=range(semanas)
    )


# --------------------------------------------------------------------------- ondas


def test_onda_nao_repõe_quando_o_lote_ja_cobre_o_piso() -> None:
    """lote = N_exp + q̂(0..3) por contrato → nenhuma reposição em regime."""
    cfg = MpsParams(seed=20270101, ondas=(4,))
    plano = ondas.planejar_ondas(_demanda(2), pd.Series({1: 18.0}), pd.Series({1: 10.0}), cfg)
    assert plano.ondas.empty
    assert plano.reposicao_total == 0
    assert plano.pab_nacional[0].iloc[0] == pytest.approx(16.0)  # 18 − 2
    assert plano.pab_nacional[3].iloc[0] == pytest.approx(10.0)  # piso após 0..3


def test_onda_completa_a_janela_mais_o_piso() -> None:
    """supr = max(0, W(4..7) + N_exp − PAB_r(−1)); PAB do ciclo gira o lote."""
    cfg = MpsParams(seed=20270101, ondas=(4,))
    plano = ondas.planejar_ondas(_demanda(2), pd.Series({1: 14.0}), pd.Series({1: 10.0}), cfg)
    assert len(plano.ondas) == 1
    linha = plano.ondas.iloc[0]
    assert int(linha["quantidade"]) == 8 + 10 - 14  # 4 pares
    assert int(linha["onda"]) == 4
    assert int(linha["semana_entrada"]) == 3
    assert int(linha["semana_chegada"]) == 4
    assert plano.pab_nacional[4].iloc[0] == pytest.approx(6 + 4 - 2)


def test_onda_sem_demanda_nunca_repõe() -> None:
    cfg = MpsParams(seed=20270101, ondas=(4, 8))
    plano = ondas.planejar_ondas(_demanda(0), pd.Series({1: 10.0}), pd.Series({1: 10.0}), cfg)
    assert plano.reposicao_total == 0
    assert (plano.pab_nacional[0] == 10).all()


def test_regra_b_usa_o_minimo_de_seguranca() -> None:
    exposicao = pd.DataFrame(
        {"sku_id": [1, 1], "loja_id": [1, 2], "n_exp": [4, 6], "n_seg": [9, 11]}
    )
    assert ondas.piso_nacional(exposicao, "N_exp").loc[1] == 10
    assert ondas.piso_nacional(exposicao, "N_seg").loc[1] == 20


def test_cauda_plana_e_meia_vida() -> None:
    demanda = pd.DataFrame(
        [[1.0] * 15 + [8.0]], index=pd.Index([1], name="sku_id"), columns=range(16)
    ).rename_axis(columns="semana_relativa")
    longa = demanda.stack().reset_index(name="quantidade")
    plana = ondas.demanda_26_semanas(longa, MpsParams())
    assert plana[16].iloc[0] == 8 and plana[25].iloc[0] == 8
    meia_vida = ondas.demanda_26_semanas(longa, MpsParams(cauda_16_25="meia_vida_4"))
    assert meia_vida[16].iloc[0] == pytest.approx(8 * 0.5**0.25)
    assert meia_vida[20].iloc[0] == pytest.approx(8 * 0.5**1.25)


def test_abertura_conserva_o_total_nacional_por_loja() -> None:
    ondas_nac = pd.DataFrame(
        {
            "sku_id": [1, 1],
            "onda": [4, 8],
            "semana_entrada": [3, 7],
            "semana_chegada": [4, 8],
            "quantidade": [10, 7],
        }
    )
    mix = pd.Series({1: 0.5, 2: 0.3, 3: 0.2})
    aberto = abrir_ondas(ondas_nac, {4: mix, 8: mix})
    somado = aberto.groupby(["sku_id", "onda"])["quantidade"].sum()
    assert somado.loc[(1, 4)] == 10
    assert somado.loc[(1, 8)] == 7
    # maiores restos: 10 × (0,5/0,3/0,2) = 5/3/2 exatos; 7 → 3,5/2,1/1,4 → 4/2/1
    assert sorted(aberto.loc[aberto["onda"] == 4, "loja_id"]) == [1, 2, 3]
    por_loja_8 = aberto.loc[aberto["onda"] == 8].set_index("loja_id")["quantidade"].to_dict()
    assert por_loja_8 == {1: 4, 2: 2, 3: 1}


# ---------------------------------------------------------------------- nivelamento


def _modelo_montagem(minuto_par: float = 2.5986, fixo: float = 20.0) -> nivelamento.ModeloCarga:
    return nivelamento.ModeloCarga(
        capacidade=pd.Series({"Montagem": 38400.0}),
        min_por_par=pd.Series({"Montagem": minuto_par}),
        fixo_por_op=pd.Series({"Montagem": fixo}),
        mix_categoria=pd.Series({"scarpins": 1.0}),
    )


def _entradas(pares: float, ops: float, semanas: list[int]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"semana": semana, "quantidade": pares / len(semanas), "ops": ops / len(semanas)}
            for semana in semanas
        ]
    )


def test_L_minimo_e_a_formula_do_3_5() -> None:
    # L = ceil(225.270 / (38.400 × 0,9)) = 7
    assert nivelamento.L_minimo(225270.4, 38400.0, 0.10) == 7
    assert nivelamento.L_minimo(345600.0, 38400.0, 0.10) == 10
    assert nivelamento.L_minimo(1.0, 38400.0, 0.10) == 1


def test_carga_de_uma_semana_e_pares_vezes_min_mais_ops_vezes_fixo() -> None:
    modelo = _modelo_montagem()
    minutos = nivelamento.carga_minutos(100, 2, modelo)
    assert minutos["Montagem"] == pytest.approx(100 * 2.5986 + 2 * 20.0)


def test_nivelamento_L8_nao_tem_alerta_e_pico_81_5() -> None:
    cfg = MpsParams(seed=20270101, L=8)
    modelo = _modelo_montagem()
    semanas = calendario.semanas_corte(8)
    carga = nivelamento.carga_semanal(_entradas(82904, 492, semanas), modelo, cfg)
    avaliacao = nivelamento.avaliar_carga(carga, modelo, cfg)
    assert avaliacao["alertas"] == []
    pico = avaliacao["picos"]["Montagem"]
    assert pico["semana"] == -11
    assert pico["minutos"] == pytest.approx(28159, abs=30)
    assert pico["utilizacao_pct"] == pytest.approx(81.5, abs=0.2)
    assert pico["utilizacao_bruta_pct"] == pytest.approx(73.3, abs=0.2)


def test_nivelamento_L7_tem_alerta_unico_montagem_93_1() -> None:
    cfg = MpsParams(seed=20270101, L=7)
    modelo = _modelo_montagem()
    semanas = calendario.semanas_corte(7)
    carga = nivelamento.carga_semanal(_entradas(82904, 492, semanas), modelo, cfg)
    avaliacao = nivelamento.avaliar_carga(carga, modelo, cfg)
    assert len(avaliacao["alertas"]) == 1
    alerta = avaliacao["alertas"][0]
    assert alerta["setor"] == "Montagem"
    assert alerta["utilizacao_pct"] == pytest.approx(93.1, abs=0.2)
    marcada = nivelamento.marcar_alertas(carga, avaliacao)
    assert int((marcada["status"] == "alerta").sum()) == 1


def test_nivelamento_L6_e_inviavel() -> None:
    cfg = MpsParams(seed=20270101, L=6)
    modelo = _modelo_montagem()
    semanas = calendario.semanas_corte(6)
    carga = nivelamento.carga_semanal(_entradas(82904, 492, semanas), modelo, cfg)
    avaliacao = nivelamento.avaliar_carga(carga, modelo, cfg)
    assert len(avaliacao["alertas"]) == 1
    pico = avaliacao["picos"]["Montagem"]
    assert pico["utilizacao_pct"] == pytest.approx(108.6, abs=0.2)
    assert pico["minutos"] == pytest.approx(37545, abs=40)
    assert pico["utilizacao_bruta_pct"] > 90.0


def test_dividir_por_semanas_conserva_e_distribui() -> None:
    tabela = nivelamento.dividir_por_semanas(
        pd.Series({1: 10.0, 2: 11.0, 3: 12.0}), [-3, -2, -1, 0]
    )
    assert tabela.groupby("sku_id")["quantidade"].sum().to_dict() == {1: 10, 2: 11, 3: 12}
    por_semana = tabela.groupby("semana")["quantidade"].sum()
    assert por_semana.sum() == 33
    assert int(por_semana.max() - por_semana.min()) <= 1


def test_modelo_de_carga_pondera_o_mix_de_categoria() -> None:
    demanda = pd.DataFrame({0: [10.0, 30.0]}, index=pd.Index([1, 2], name="sku_id"))
    categoria = pd.DataFrame({"sku_id": [1, 2], "categoria": ["sapatilhas", "botas e coturnos"]})
    tempos = pd.DataFrame(
        [
            {
                "categoria": "sapatilhas",
                "setor": "Corte",
                "minutos_por_par": 2.0,
                "tempo_fixo_min": 20.0,
            },
            {
                "categoria": "botas e coturnos",
                "setor": "Corte",
                "minutos_por_par": 4.0,
                "tempo_fixo_min": 20.0,
            },
        ]
    )
    recursos = pd.DataFrame({"setor": ["Corte"], "recursos": [2]})
    modelo = nivelamento.modelo_de_carga(demanda, categoria, tempos, recursos, 4800)
    assert modelo.min_por_par["Corte"] == pytest.approx(0.25 * 2.0 + 0.75 * 4.0)
    assert modelo.capacidade["Corte"] == 9600
    assert modelo.fixo_por_op["Corte"] == 20.0


# ------------------------------------------------------------------------ calendário


def test_semana_zero_comeca_em_2026_08_31() -> None:
    assert calendario.inicio_semana("2026-09-01").isoformat() == "2026-08-31"
    assert calendario.semana_de("2026-09-01", calendario.inicio_semana("2026-09-01")) == 0
    assert calendario.inicio_da_semana("2026-09-01", 25).isoformat() == "2027-02-22"


def test_d7_e_2026_08_25() -> None:
    assert calendario.data_d7("2026-09-01").isoformat() == "2026-08-25"


def test_expedicoes_por_loja_respeitam_o_lead_em_dias_uteis() -> None:
    lojas = pd.DataFrame(
        {
            "loja_id": [1, 2, 3, 4, 5],
            "codigo": ["LRS", "LPR", "LSP", "LRJ", "LCE"],
            "lead_time_cd_dias_uteis": [1, 2, 2, 3, 4],
        }
    )
    expedicoes = calendario.expedicoes_por_loja("2026-09-01", lojas).set_index("codigo")
    assert expedicoes.loc["LRS", "data_expedicao"] == "2026-08-24"
    assert expedicoes.loc["LRS", "semana"] == -1
    for codigo in ("LPR", "LSP"):
        assert expedicoes.loc[codigo, "data_expedicao"] == "2026-08-21"
        assert expedicoes.loc[codigo, "semana"] == -2
    assert expedicoes.loc["LRJ", "data_expedicao"] == "2026-08-20"
    assert expedicoes.loc["LCE", "data_expedicao"] == "2026-08-19"


def test_semanas_de_corte_e_saida_do_lote() -> None:
    assert calendario.semanas_corte(8) == [-11, -10, -9, -8, -7, -6, -5, -4]
    assert calendario.semanas_saida(8) == [-10, -9, -8, -7, -6, -5, -4, -3]
    assert calendario.semanas_corte(7) == [-10, -9, -8, -7, -6, -5, -4]
    assert calendario.inicio_corte("2026-09-01", 8).isoformat() == "2026-06-15"
    assert calendario.data_liberacao("2026-09-01", 8, 1).isoformat() == "2026-06-08"


# ------------------------------------------------------------------------------ KPIs


def _caso_minusculo() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    lote = pd.DataFrame({"sku_id": [1, 2], "loja_id": [1, 1], "quantidade": [10, 5]})
    exposicao = pd.DataFrame(
        {"sku_id": [1, 2], "loja_id": [1, 1], "n_exp": [8, 6], "n_seg": [12, 9]}
    )
    demanda = pd.DataFrame(
        [[3.0, 8.0] + [0.0] * 24, [7.0] + [0.0] * 25],
        index=pd.MultiIndex.from_tuples([(1, 1), (2, 1)], names=["sku_id", "loja_id"]),
        columns=range(26),
    )
    lojas = pd.DataFrame({"loja_id": [1], "codigo": ["LRS"]})
    return lote, exposicao, demanda, lojas


def test_kpis_de_um_caso_minusculo() -> None:
    lote, exposicao, demanda, lojas = _caso_minusculo()
    ondas_loja = pd.DataFrame(
        columns=["sku_id", "loja_id", "onda", "semana_entrada", "semana_chegada", "quantidade"]
    )
    pab = pab_por_loja(lote, ondas_loja, demanda, 26)
    assert pab.loc[(1, 1), 0] == pytest.approx(7.0)  # 10 − 3
    assert pab.loc[(1, 1), 1] == pytest.approx(-1.0)  # 7 − 8
    assert pab.loc[(2, 1), 0] == pytest.approx(-2.0)  # 5 − 7

    kpis = kpis_loja(pab, lote, exposicao, demanda, lojas)
    assert kpis["d7_ok"] == 1 and kpis["d7_total"] == 2
    assert kpis["d7_deficiencia_pares"] == 1  # 6 − 5
    # ruptura = sku-loja-semanas com PAB < 0 (docs/10 §6.1): sku1 25 sem (−1) + sku2 26 sem (−2)
    assert kpis["ruptura_sku_loja_semana"] == 51
    # ruptura_pares = soma dos déficits (pares perdidos): 25×1 + 26×2
    assert kpis["ruptura_pares"] == 77
    assert kpis["pab_final_total"] == -3
    assert kpis["pab_final_por_loja"] == {"LRS": -3}
    assert kpis["max_deficiencia_exibicao"] == 9  # 8 − (−1)
    assert kpis["abaixo_n_exp"] == 52  # todas as 2 × 26 semanas


def test_pab_por_loja_soma_as_ondas_a_partir_da_chegada() -> None:
    lote, _exposicao, demanda, _lojas = _caso_minusculo()
    ondas_loja = pd.DataFrame(
        {
            "sku_id": [1],
            "loja_id": [1],
            "onda": [4],
            "semana_entrada": [3],
            "semana_chegada": [4],
            "quantidade": [12],
        }
    )
    pab = pab_por_loja(lote, ondas_loja, demanda, 26)
    assert pab.loc[(1, 1), 3] == pytest.approx(-1.0)
    assert pab.loc[(1, 1), 4] == pytest.approx(11.0)  # −1 + 12


# ------------------------------------------------------------------------------- site


def test_fluxo_do_cd_acumula_e_expede_ate_d7() -> None:
    pares_saida = pd.Series({semana: 82904 / 8 for semana in calendario.semanas_saida(8)})
    lote_por_loja = pd.Series({1: 82904.0})
    expedicoes = pd.DataFrame({"loja_id": [1], "semana": [-1]})
    fluxo = site.fluxo_cd(pares_saida, lote_por_loja, expedicoes, 26, 0.0)
    assert fluxo.pico_cd == 82904
    assert fluxo.pico_cd_semana == -3
    assert fluxo.pab_site_final == 0
    assert int(fluxo.serie["expedicao"].sum()) == 82904
    assert fluxo.serie["saldo"].iloc[-1] == 0
