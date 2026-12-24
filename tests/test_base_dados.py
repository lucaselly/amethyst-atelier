"""Testes da materialização da base no SQLite e do gerador de demanda histórica."""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime
from pathlib import Path

from amethyst.dados.banco import carregar_base, contagem_por_tabela
from amethyst.dados.cadastros import SEED_PADRAO, gerar_cadastros
from amethyst.dados.demanda import gerar_demanda_historica, gerar_vendas_loja

# Contagens mínimas esperadas com a seed 20270101 (ver docs/08 seção 2 e docs/10 §8.2).
# Tabelas de previsão e MPS nascem vazias no loader; o preenchimento é de
# amethyst.previsao (rodadas) e amethyst.mps (planos).
CONTAGENS_MINIMAS: dict[str, int] = {
    "colecoes": 9,
    "referencias": 287,
    "skus": 771,
    "variantes": 6168,
    "lojas": 5,
    "locais_estoque": 6,
    "grades_tamanho": 1,
    "grade_tamanho_itens": 8,
    "equipamentos": 20,
    "recursos_produtivos": 40,
    "demanda_historica_semanal": 7000,
    "vendas_loja": 500,
    "parametros_estoque": 30000,
    "matriz_transferencia": 20,
    "tempos_padrao": 40,
    "roteiro_operacoes": 1000,
    "previsao_rodadas": 0,
    "previsoes": 0,
    "previsao_backtest": 0,
    "mps_planos": 0,
    "mps_linhas": 0,
    "mps_carga_setor": 0,
    "necessidades_producao": 0,
}


def test_carregar_base_materializa_todas_as_tabelas(tmp_path: Path) -> None:
    banco = tmp_path / "amethyst.db"
    carregar_base(banco, SEED_PADRAO)
    assert banco.exists()

    contagens = contagem_por_tabela(banco)
    assert set(contagens) == set(CONTAGENS_MINIMAS)
    for tabela, minimo in CONTAGENS_MINIMAS.items():
        assert contagens[tabela] >= minimo, f"{tabela}: {contagens[tabela]} < {minimo}"


def test_carregar_base_nao_duplica_em_nova_execucao(tmp_path: Path) -> None:
    banco = tmp_path / "amethyst.db"
    carregar_base(banco, SEED_PADRAO)
    primeira = contagem_por_tabela(banco)
    carregar_base(banco, SEED_PADRAO)
    assert contagem_por_tabela(banco) == primeira


def test_demanda_nao_vaza_colecao_alvo(tmp_path: Path) -> None:
    cad = gerar_cadastros(SEED_PADRAO)
    ids_historicas = {c["id"] for c in cad.colecoes if c["eh_historica"]}

    base = gerar_demanda_historica(SEED_PADRAO)
    assert {r.colecao_id for r in base.registros} <= ids_historicas

    banco = tmp_path / "amethyst.db"
    carregar_base(banco, SEED_PADRAO)
    conn = sqlite3.connect(banco)
    try:
        colecoes = {
            linha[0]
            for linha in conn.execute("SELECT DISTINCT colecao_id FROM demanda_historica_semanal")
        }
        semanas = {
            linha[0]
            for linha in conn.execute(
                "SELECT DISTINCT semana_relativa FROM demanda_historica_semanal"
            )
        }
    finally:
        conn.close()
    assert colecoes <= ids_historicas
    assert semanas == set(range(16))


def test_demanda_sem_filtro_inclui_colecao_alvo() -> None:
    completa = gerar_demanda_historica(SEED_PADRAO, somente_historicas=False)
    historica = gerar_demanda_historica(SEED_PADRAO)
    assert len(completa.registros) > len(historica.registros)


def test_demanda_historica_deterministica_por_hash() -> None:
    def hash_base(seed: int) -> str:
        base = gerar_demanda_historica(seed)
        texto = "\n".join(
            f"{r.colecao_id},{r.sku_id},{r.loja_id},{r.semana_relativa},{r.quantidade}"
            for r in base.registros
        )
        return hashlib.sha256(texto.encode("utf-8")).hexdigest()

    assert hash_base(SEED_PADRAO) == hash_base(SEED_PADRAO)
    assert hash_base(SEED_PADRAO) != hash_base(SEED_PADRAO + 1)


def test_gerar_vendas_loja_data_hora_e_datetime() -> None:
    base = gerar_vendas_loja(SEED_PADRAO, total_vendas=50)
    assert len(base.registros) == 50
    for venda in base.registros:
        assert isinstance(venda.data_hora, datetime)
        assert 10 <= venda.data_hora.hour <= 18
        assert 0 <= venda.data_hora.minute <= 59
    assert base == gerar_vendas_loja(SEED_PADRAO, total_vendas=50)
