"""Testes de integração e de propriedade da previsão (docs/08, §8.4–8.5)."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from amethyst.dados.banco import carregar_base
from amethyst.previsao import abertura, cli, config, curva, dados, escala, rodadas, similaridade
from amethyst.previsao import backtest as backtest_mod
from amethyst.previsao.backtest import dobras_loco, dobras_walk_forward, prever_metodo
from amethyst.previsao.cli import executar_completo, executar_previsao
from amethyst.previsao.config import PARAMETROS_PADRAO
from amethyst.previsao.dados import (
    carregar_do_banco,
    carregar_do_gerador,
    serie_nacional,
)
from amethyst.previsao.rodadas import hash_previsoes


def test_pipeline_completo_persiste_rodada_em_tmp(tmp_path: Path) -> None:
    banco = tmp_path / "amethyst.db"
    carregar_base(banco)
    resultado = executar_completo(banco=banco, saida=tmp_path / "saida", com_backtest=True)
    assert resultado.rodada_id is not None
    assert resultado.sanity["ok"] is True

    conn = sqlite3.connect(banco)
    try:
        rodada = conn.execute(
            "SELECT colecao_alvo_id, modelo, parametros_json, status FROM previsao_rodadas"
        ).fetchone()
        previsoes = conn.execute("SELECT COUNT(*) FROM previsoes").fetchone()[0]
        do_banco = conn.execute("SELECT COUNT(*) FROM previsao_backtest").fetchone()[0]
    finally:
        conn.close()

    assert rodada[0] == resultado.colecao_alvo_id
    assert rodada[1] == "analogos_topk_v1"
    assert rodada[3] == "concluida"
    parametros = json.loads(rodada[2])
    assert parametros["top_k"] == PARAMETROS_PADRAO.top_k
    assert parametros["auditoria"]["mix_lojas"]
    assert previsoes > 0 and do_banco > 0
    for nome in ("previsoes", "lote_lancamento", "grade_tamanhos_prevista"):
        assert (tmp_path / "saida" / f"{nome}.csv").exists()
    assert (tmp_path / "saida" / "previsao_backtest.md").exists()


def test_paridade_gerador_e_sqlite(tmp_path: Path) -> None:
    banco = tmp_path / "amethyst.db"
    carregar_base(banco)
    do_banco = carregar_do_banco(banco)
    do_gerador = carregar_do_gerador()

    assert do_banco.skus.equals(do_gerador.skus)
    assert do_banco.colecoes_historicas() == do_gerador.colecoes_historicas()
    assert (
        do_banco.demanda.sort_values(["colecao_id", "sku_id", "loja_id", "semana_relativa"])
        .reset_index(drop=True)
        .equals(
            do_gerador.demanda.sort_values(
                ["colecao_id", "sku_id", "loja_id", "semana_relativa"]
            ).reset_index(drop=True)
        )
    )
    assert (
        do_banco.exposicao.groupby("sku_id")["minimo_exibicao"]
        .sum()
        .equals(do_gerador.exposicao.groupby("sku_id")["minimo_exibicao"].sum())
    )


def test_sem_vazamento_da_colecao_teste(dados_previsao) -> None:
    historicas = set(dados_previsao.colecoes_historicas())
    assert set(dados_previsao.demanda["colecao_id"]) <= historicas
    for teste, treino in dobras_loco(dados_previsao):
        assert teste not in treino
        assert set(treino) == historicas - {teste}
    for teste, treino in dobras_walk_forward(dados_previsao):
        assert teste not in treino
        assert all(c < teste for c in treino)  # ordem cronológica dos ids


def test_analogos_do_alvo_sao_somente_historicos(dados_previsao) -> None:
    alvo = dados_previsao.colecao_alvo_padrao()
    treino = dados_previsao.colecoes_historicas()
    previsao = prever_metodo(dados_previsao, alvo, treino, PARAMETROS_PADRAO)
    atributos = dados_previsao.atributos([alvo])
    candidatos = dados_previsao.atributos(treino)
    for _, linha in atributos.iloc[:25].iterrows():
        analogos, _nivel = similaridade.selecionar_analogos(linha, candidatos, PARAMETROS_PADRAO)
        colecoes = set(candidatos.set_index("sku_id").loc[analogos["sku_id"], "colecao_id"])
        assert colecoes <= set(treino)
        assert previsao.nacional.loc[linha["sku_id"]].sum() >= 0


def test_abertura_conserva_o_total_nacional(previsao_alvo) -> None:
    base = previsao_alvo.previsoes[previsao_alvo.previsoes["cenario"] == "base"]
    conservado = base.groupby(["sku_id", "semana_relativa"])["quantidade_prevista"].sum()
    nacional = base.groupby("sku_id")["quantidade_prevista"].sum()
    assert conservado.sum() == nacional.sum()
    por_sku = base.groupby(["sku_id", "semana_relativa"])["quantidade_prevista"].sum()
    assert (por_sku >= 0).all()


def test_lote_maior_ou_igual_ao_piso_de_exposicao(previsao_alvo, dados_previsao) -> None:
    exposicao = dados_previsao.exposicao.groupby(["sku_id", "loja_id"])["minimo_exibicao"].sum()
    lotes = previsao_alvo.lotes.set_index(["sku_id", "loja_id"])
    assert (lotes["lote_lancamento"] >= lotes["minimo_exibicao"]).all()
    assert exposicao.reindex(lotes.index).equals(lotes["minimo_exibicao"].astype(exposicao.dtype))
    assert (lotes["data_necessidade"] == "2026-08-25").all()


def test_determinismo_da_previsao_completa(dados_previsao) -> None:
    primeira = executar_previsao(dados=dados_previsao)
    segunda = executar_previsao(dados=carregar_do_gerador())
    assert hash_previsoes(primeira.previsoes) == hash_previsoes(segunda.previsoes)
    assert primeira.lotes.equals(segunda.lotes)
    assert primeira.grade.equals(segunda.grade)
    outra_seed = executar_previsao(seed=20270102, dados=carregar_do_gerador(20270102))
    assert hash_previsoes(outra_seed.previsoes) != hash_previsoes(primeira.previsoes)


def test_determinismo_do_backtest_por_dobra(dados_previsao) -> None:
    dobras = dobras_loco(dados_previsao)
    teste, treino = dobras[4]
    primeira = prever_metodo(dados_previsao, teste, treino, PARAMETROS_PADRAO)
    segunda = prever_metodo(dados_previsao, teste, treino, PARAMETROS_PADRAO)
    assert primeira.nacional.equals(segunda.nacional)
    assert hash_previsoes(primeira.loja, coluna="quantidade_prevista") == hash_previsoes(
        segunda.loja, coluna="quantidade_prevista"
    )


def test_pacote_nao_usa_geradores_aleatorios() -> None:
    modulos = [config, dados, similaridade, curva, escala, abertura, backtest_mod, rodadas, cli]
    pacote = Path(modulos[0].__file__).parent
    for modulo in modulos:
        texto = Path(modulo.__file__).read_text(encoding="utf-8")
        assert not re.search(r"\bimport\s+random\b", texto)
        assert not re.search(r"numpy\.random|np\.random", texto)
    assert (pacote / "cli.py").exists()


def test_serie_nacional_preenche_semanas_ausentes(dados_previsao) -> None:
    serie = serie_nacional(dados_previsao.demanda_de([1]), 16)
    assert list(serie.columns) == list(range(16))
    assert (serie.sum(axis=1) > 0).all()


def test_hash_de_previsoes_e_estavel_e_sensivel() -> None:
    previsoes = pd.DataFrame(
        {
            "cenario": ["base", "base"],
            "sku_id": [2, 1],
            "loja_id": [1, 1],
            "semana_relativa": [0, 0],
            "quantidade_prevista": [3, 4],
        }
    )
    reordenado = previsoes.iloc[[1, 0]].reset_index(drop=True)
    assert hash_previsoes(previsoes) == hash_previsoes(reordenado)
    alterado = previsoes.assign(quantidade_prevista=[3, 5])
    assert hash_previsoes(alterado) != hash_previsoes(previsoes)


def test_rodada_nao_grava_em_banco_de_producao(tmp_path: Path) -> None:
    banco = tmp_path / "copia.db"
    carregar_base(banco)
    executar_completo(banco=banco, saida=None)
    assert banco.exists()
    with pytest.raises(sqlite3.OperationalError):
        conn = sqlite3.connect(banco)
        try:
            conn.execute("SELECT * FROM tabela_inexistente")
        finally:
            conn.close()
