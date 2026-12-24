"""Testes de integração do MPS: plano completo + valores esperados (docs/10 §8.5).

Os valores do doc foram medidos na simulação da análise (mix m̂ fixo e somas em
float); o módulo usa o mix por janela da previsão (docs/10 §3.7) e arredondamento
por SKU. Totais nacionais são independentes do mix e batem exatamente; KPIs por
loja têm deltas pequenos (anotados nos testes).
"""

from __future__ import annotations

import ast
import json
import re
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

import amethyst.mps
from amethyst.dados.banco import carregar_base
from amethyst.mps import nivelamento
from amethyst.mps.cli import executar_plano
from amethyst.mps.config import MpsParams
from amethyst.mps.rodadas import exportar_csvs, gravar_plano, hash_plano

CFG = MpsParams(seed=20270101, colecao_alvo=9, L=8)


# --------------------------------------------------------------------- valores doc


def test_ondas_e_producao_nacionais(plano_mps) -> None:
    """docs/10 §8.5: lote 82.904 · ondas 12.235 · produção 95.139 · 3.444 OPs."""
    metricas = plano_mps.metricas
    assert metricas["lote"] == 82904
    assert metricas["ondas"] == {
        "4": 2509,
        "8": 2572,
        "12": 2044,
        "16": 2044,
        "20": 2044,
        "24": 1022,
    }
    assert metricas["reposicao"] == 12235
    assert metricas["producao"] == 95139
    assert metricas["ops"] == 3444  # 492 lote + 2.952 ondas
    assert metricas["demanda_0_15"] == 15683
    assert metricas["demanda_26_semanas"] == 20793


def test_nivelamento_l8_sem_alertas(plano_mps) -> None:
    """docs/10 §3.5–3.6/§4.2: L=8, mínimo 7, sem alertas, corte desde 2026-06-15."""
    metricas = plano_mps.metricas
    assert metricas["L"] == 8
    assert metricas["L_minimo"] == 7
    assert metricas["alertas"] == []
    pico = metricas["picos"][nivelamento.SETOR_GARGALO]
    assert pico["semana"] == -11
    assert pico["utilizacao_pct"] == pytest.approx(81.5, abs=0.3)  # doc 81,5; módulo 81,6
    assert metricas["inicio_corte"] == "2026-06-15"
    assert metricas["liberacao"] == "2026-06-08"
    # Critério de capacidade: nenhum setor acima de 100% em qualquer semana.
    assert float(plano_mps.carga["utilizacao_pct"].max()) < 100.0


def test_rede_prevista_d7_e_pab(plano_mps) -> None:
    """docs/10 §6.1: D-7 100%, ruptura 0, PAB final 74.346 (total independente do mix)."""
    rede = plano_mps.metricas["rede"]
    assert rede["d7_ok"] == rede["d7_total"] == 2460
    assert rede["d7_pct"] == 100.0
    assert rede["d7_deficiencia_pares"] == 0
    assert rede["ruptura_sku_loja_semana"] == 0
    # Total conservado: 82.904 + 12.235 − 20.793 = 74.346 (qualquer mix).
    assert rede["pab_final_total"] == 74346
    assert set(rede["pab_final_por_loja"]) == {"LRS", "LPR", "LSP", "LRJ", "LCE"}
    # PAB por loja usa mix por janela (doc §3.7): delta do mix fixo do doc anotado.
    doc_lojas = {"LRS": 14691, "LPR": 14123, "LSP": 15698, "LRJ": 15504, "LCE": 14330}
    for codigo, valor_doc in doc_lojas.items():
        assert rede["pab_final_por_loja"][codigo] == pytest.approx(valor_doc, abs=1200)
    assert rede["cobertura_media_semanas"] == pytest.approx(95.2, abs=0.5)


def test_site_fluxo_cd_equilibrado(plano_mps) -> None:
    """docs/10 §3.8: pico CD 82.904 na semana −3 e PAB do site final 0 (fracao_site=0)."""
    site = plano_mps.metricas["site"]
    assert site["fracao_site"] == 0.0
    assert site["pico_cd"] == 82904
    assert site["pico_cd_semana"] == -3
    assert site["pab_site_final"] == 0


def test_backtest_ancora(plano_mps) -> None:
    """docs/10 §6.2: previsto 15.683 × real 15.810 (+0,8%); PAB final real 74.219."""
    ancora = plano_mps.metricas["backtest"]
    assert ancora["total_previsto_0_15"] == 15683
    assert ancora["total_real_0_15"] == 15810
    assert ancora["erro_relativo"] == pytest.approx(0.008, abs=0.002)
    assert ancora["dentro_do_limite"] is True
    assert ancora["pab_final_total"] == 74219
    assert ancora["max_deficiencia_exibicao"] == 69  # LRS (doc §6.2)


def test_cenario_mais10_armazenado(dados_mps) -> None:
    """docs/10 §5: +10 armazenado → demanda 21.241 · reposição 12.588 · produção 95.492."""
    plano = executar_plano(20270101, 9, "+10", CFG, dados=dados_mps)
    metricas = plano.metricas
    assert metricas["demanda_26_semanas"] == 21241
    assert metricas["reposicao"] == 12588
    assert metricas["producao"] == 95492
    assert metricas["alertas"] == []


# -------------------------------------------------------------------- propriedades


def test_propriedade_pab_nao_negativo_na_base(plano_mps) -> None:
    assert (plano_mps.pab_loja["pab"] >= 0).all()


def test_propriedade_conservacao_loja_nacional(plano_mps) -> None:
    """Σ lojas = linha nacional em todo (sku, semana) de reposição."""
    linhas = plano_mps.linhas
    reposicao = linhas[linhas["tipo_demanda"] == "producao_reposicao"]
    nacional = reposicao[reposicao["loja_id"].isna()]
    por_loja = reposicao[reposicao["loja_id"].notna()]
    assert int(nacional["quantidade_planejada"].sum()) == 12235
    assert int(por_loja["quantidade_planejada"].sum()) == 12235
    nac = nacional.groupby(["sku_id", "semana"])["quantidade_planejada"].sum()
    loja = por_loja.groupby(["sku_id", "semana"])["quantidade_planejada"].sum()
    comparado = pd.concat([nac.rename("nac"), loja.rename("loja")], axis=1).fillna(0)
    assert (comparado["nac"] == comparado["loja"]).all()


def test_propriedade_producao_lote_mais_reposicao(plano_mps) -> None:
    lancamento = plano_mps.linhas.loc[
        plano_mps.linhas["tipo_demanda"] == "producao_lancamento", "quantidade_planejada"
    ]
    assert int(lancamento.sum()) == 82904


def test_propriedade_lote_cobre_exposicao(dados_mps) -> None:
    """lote ≥ N_exp em todo sku × loja (2.460 combinações)."""
    lote = dados_mps.lote.set_index(["sku_id", "loja_id"])["quantidade"]
    piso = dados_mps.exposicao.set_index(["sku_id", "loja_id"])["n_exp"]
    comparado = pd.concat([lote.rename("lote"), piso.rename("piso")], axis=1).dropna()
    assert len(comparado) == 2460
    assert (comparado["lote"] >= comparado["piso"]).all()


def test_determinismo_replay(dados_mps) -> None:
    """docs/10 §8.4: duas execuções completas → hashes idênticos das saídas."""
    primeira = executar_plano(20270101, 9, "base", CFG, dados=dados_mps)
    segunda = executar_plano(20270101, 9, "base", CFG, dados=dados_mps)
    assert hash_plano(primeira) == hash_plano(segunda)


def test_pacote_mps_nao_importa_random() -> None:
    """docs/10 §8.4: proibido random/numpy.random no pacote mps."""
    pacote = Path(amethyst.mps.__file__).parent
    padrao_uso = re.compile(r"\.random\.")
    for caminho in sorted(pacote.glob("*.py")):
        texto = caminho.read_text(encoding="utf-8")
        arvore = ast.parse(texto)
        for no in ast.walk(arvore):
            if isinstance(no, ast.Import):
                nomes = [alias.name for alias in no.names]
            elif isinstance(no, ast.ImportFrom):
                nomes = [no.module or ""]
            else:
                continue
            for nome in nomes:
                assert nome.split(".")[0] != "random", f"{caminho.name}: import random proibido"
                assert nome != "numpy.random", f"{caminho.name}: numpy.random proibido"
        assert not padrao_uso.search(texto), f"{caminho.name}: uso de .random. proibido"


# ------------------------------------------------------------------- persistência


def test_persistencia_e_csv(tmp_path, plano_mps) -> None:
    banco = tmp_path / "amethyst.db"
    carregar_base(banco)
    plano_id = gravar_plano(banco, plano_mps)
    conn = sqlite3.connect(str(banco))
    try:
        assert conn.execute("SELECT COUNT(*) FROM mps_planos").fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM mps_linhas WHERE plano_id = ?", (plano_id,)
        ).fetchone()[0] == len(plano_mps.linhas)
        assert conn.execute("SELECT COUNT(*) FROM mps_carga_setor").fetchone()[0] == len(
            plano_mps.carga
        )
        assert conn.execute("SELECT COUNT(*) FROM necessidades_producao").fetchone()[0] == len(
            plano_mps.necessidades
        )
        metricas = json.loads(conn.execute("SELECT metricas_json FROM mps_planos").fetchone()[0])
        assert metricas["lote"] == 82904
        assert metricas["rede"]["d7_pct"] == 100.0
        # nenhuma quantidade NULL (regressão: _linhas_lote usava coluna "quantidade")
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM mps_linhas WHERE quantidade_planejada IS NULL"
            ).fetchone()[0]
            == 0
        )
    finally:
        conn.close()
    saida = tmp_path / "csv"
    caminhos = exportar_csvs(saida, plano_mps)
    assert (saida / "mps_linhas.csv").exists()
    assert (saida / "mps_pab_loja.csv").exists()
    assert (saida / "mps_sinais.csv").exists()
    assert (saida / "mps_planos.csv").exists()
    assert len(caminhos) == 6
