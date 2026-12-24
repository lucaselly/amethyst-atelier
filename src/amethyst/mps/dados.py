"""Carga das entradas do MPS (docs/10 §2 e §8.1).

Fontes: SQLite materializado por :func:`amethyst.dados.banco.carregar_base`
(``previsoes``, ``parametros_estoque``, ``lojas``, ``recursos_produtivos``,
``tempos_padrao``, ``matriz_transferencia``, ``colecoes``) e o contrato do
Projeto 1 (``data/gerado/lote_lancamento.csv``). Quando a coleção alvo ainda não
tem ``previsoes`` no banco, a previsão e o lote são recalculados pela própria
implementação do Projeto 1 (mesma função, sem reimplementar a conta).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from amethyst.dados.cadastros import SEED_PADRAO
from amethyst.previsao.abertura import lotes_lancamento
from amethyst.previsao.config import PARAMETROS_PADRAO as PARAMETROS_PREVISAO
from amethyst.previsao.config import ParametrosPrevisao

BANCO_PADRAO = Path("data/amethyst.db")
LOTE_PADRAO = Path("data/gerado/lote_lancamento.csv")

COLUNAS_PREVISOES = ("cenario", "sku_id", "loja_id", "semana_relativa", "quantidade")


@dataclass(frozen=True)
class DadosMps:
    """Tabelas de entrada do MPS, como DataFrames."""

    seed: int
    colecao_alvo_id: int
    data_lancamento: str
    previsoes: pd.DataFrame  # cenario, sku_id, loja_id, semana_relativa, quantidade
    lote: pd.DataFrame  # sku_id, loja_id, quantidade, data_necessidade
    exposicao: pd.DataFrame  # sku_id, loja_id, n_exp, n_seg
    sku_categoria: pd.DataFrame  # sku_id, categoria
    lojas: pd.DataFrame  # loja_id, codigo, lead_time_cd_dias_uteis
    recursos: pd.DataFrame  # setor, recursos
    tempos: pd.DataFrame  # categoria, setor, minutos_por_par, tempo_fixo_min
    matriz: pd.DataFrame  # origem/destino (código), lead_time_dias_uteis, custo_por_par
    origem: str = "sqlite"

    def skus(self) -> list[int]:
        """SKUs da coleção alvo, ordenados."""
        return sorted(int(s) for s in self.exposicao["sku_id"].unique())

    def lojas_ids(self) -> list[int]:
        """Ids de loja ordenados."""
        return sorted(int(v) for v in self.lojas["loja_id"])

    def demanda(self, cenario: str) -> pd.DataFrame:
        """Previsão longa (``sku_id``, ``loja_id``, ``semana_relativa``, ``quantidade``)."""
        filtro = self.previsoes[self.previsoes["cenario"] == cenario]
        if filtro.empty:
            raise ValueError(f"cenário sem previsões: {cenario!r}")
        return filtro[["sku_id", "loja_id", "semana_relativa", "quantidade"]].reset_index(drop=True)

    def lote_por_loja(self) -> pd.DataFrame:
        """Lote de lançamento (contrato do Projeto 1) por SKU × loja."""
        return self.lote.sort_values(["sku_id", "loja_id"]).reset_index(drop=True)


def _ler(conn: sqlite3.Connection, sql: str) -> pd.DataFrame:
    return pd.read_sql_query(sql, conn)


def _previsoes_e_lote(
    conn: sqlite3.Connection | None,
    seed: int,
    colecao_alvo: int,
    lote_csv: Path | None,
    cfg_previsao: ParametrosPrevisao,
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Previsões da coleção e lote de lançamento (contrato do Projeto 1)."""
    if conn is not None:
        previsoes = _ler(
            conn,
            "SELECT cenario, sku_id, loja_id, semana_relativa, "
            "CAST(quantidade_prevista AS INTEGER) AS quantidade FROM previsoes "
            f"WHERE colecao_id = {int(colecao_alvo)} ORDER BY cenario, sku_id, loja_id, "
            "semana_relativa",
        )
    else:
        previsoes = pd.DataFrame(columns=list(COLUNAS_PREVISOES))

    exposicao = _exposicao(conn) if conn is not None else None
    if previsoes.empty:
        # Base recém-carregada (sem rodada do Projeto 1): recalcula pela mesma função.
        from amethyst.previsao.cli import executar_previsao

        resultado = executar_previsao(seed=seed, colecao_alvo=colecao_alvo, cfg=cfg_previsao)
        previsoes = resultado.previsoes.astype({"quantidade_prevista": "int64"}).rename(
            columns={"quantidade_prevista": "quantidade"}
        )[list(COLUNAS_PREVISOES)]
        lote = resultado.lotes.rename(columns={"lote_lancamento": "quantidade"})[
            ["sku_id", "loja_id", "quantidade", "data_necessidade"]
        ]
        return previsoes, lote, "previsao+gerador"

    if lote_csv is not None and Path(lote_csv).exists():
        bruto = pd.read_csv(lote_csv)
        lote = bruto.rename(columns={"lote_lancamento": "quantidade"})[
            ["sku_id", "loja_id", "quantidade", "data_necessidade"]
        ]
        return previsoes, lote, f"sqlite+lote:{Path(lote_csv).name}"

    data_lancamento = str(
        _ler(conn, f"SELECT data_lancamento FROM colecoes WHERE id = {int(colecao_alvo)}").iloc[
            0, 0
        ]
    )
    if exposicao is None:
        raise ValueError("lote indisponível: sem CSV e sem exposição no banco")
    lote = lotes_lancamento(
        previsoes[previsoes["cenario"] == "base"].rename(
            columns={"quantidade": "quantidade_prevista"}
        ),
        exposicao.rename(columns={"n_exp": "minimo_exibicao"})[
            ["sku_id", "loja_id", "minimo_exibicao"]
        ],
        data_lancamento,
        cfg_previsao,
    ).rename(columns={"lote_lancamento": "quantidade"})
    return (
        previsoes,
        lote[["sku_id", "loja_id", "quantidade", "data_necessidade"]],
        "sqlite+lote:recalculado",
    )


def _exposicao(conn: sqlite3.Connection) -> pd.DataFrame:
    return _ler(
        conn,
        "SELECT v.sku_id AS sku_id, p.local_id AS loja_id, "
        "SUM(p.minimo_exibicao) AS n_exp, SUM(p.minimo_seguranca) AS n_seg "
        "FROM parametros_estoque p JOIN variantes v ON v.id = p.variante_id "
        "GROUP BY v.sku_id, p.local_id ORDER BY v.sku_id, p.local_id",
    )


def carregar_dados(
    seed: int = SEED_PADRAO,
    colecao_alvo: int | None = None,
    banco: Path | None = BANCO_PADRAO,
    lote_csv: Path | None = LOTE_PADRAO,
    cfg_previsao: ParametrosPrevisao = PARAMETROS_PREVISAO,
) -> DadosMps:
    """Carrega as entradas do MPS (SQLite + contrato do lote do Projeto 1)."""
    conn: sqlite3.Connection | None = None
    try:
        if banco is not None and Path(banco).exists():
            conn = sqlite3.connect(str(banco))
        alvo = colecao_alvo
        if alvo is None:
            if conn is None:
                raise ValueError("informe a coleção alvo ou um banco existente")
            linha = _ler(conn, "SELECT id FROM colecoes WHERE eh_historica = 0 ORDER BY id LIMIT 1")
            alvo = int(linha.iloc[0, 0])
        alvo = int(alvo)
        previsoes, lote, origem = _previsoes_e_lote(conn, seed, alvo, lote_csv, cfg_previsao)
        if conn is None:
            raise ValueError("entradas do MPS exigem o banco materializado (carregar_base)")

        colecao = _ler(
            conn,
            f"SELECT id AS colecao_id, data_lancamento FROM colecoes WHERE id = {alvo}",
        )
        exposicao = _exposicao(conn)
        sku_categoria = _ler(
            conn,
            "SELECT s.id AS sku_id, r.categoria FROM skus s "
            "JOIN referencias r ON r.id = s.referencia_id ORDER BY s.id",
        )
        lojas = _ler(
            conn,
            "SELECT id AS loja_id, codigo, lead_time_cd_dias_uteis FROM lojas "
            "WHERE ativa = 1 ORDER BY id",
        )
        recursos = _ler(
            conn,
            "SELECT setor, COUNT(*) AS recursos FROM recursos_produtivos GROUP BY setor",
        )
        tempos = _ler(
            conn,
            "SELECT categoria, setor, minutos_por_par, tempo_fixo_min FROM tempos_padrao",
        )
        matriz = _ler(
            conn,
            "SELECT origem_local_codigo, destino_local_codigo, lead_time_dias_uteis, "
            "custo_por_par FROM matriz_transferencia WHERE ativo = 1 "
            "ORDER BY origem_local_codigo, destino_local_codigo",
        )
    finally:
        if conn is not None:
            conn.close()

    skus = sorted(int(s) for s in sku_categoria["sku_id"])
    return DadosMps(
        seed=seed,
        colecao_alvo_id=alvo,
        data_lancamento=str(colecao["data_lancamento"].iloc[0]),
        previsoes=previsoes[previsoes["sku_id"].isin(skus)].reset_index(drop=True),
        lote=lote[lote["sku_id"].isin(skus)].reset_index(drop=True),
        exposicao=exposicao[exposicao["sku_id"].isin(skus)].reset_index(drop=True),
        sku_categoria=sku_categoria,
        lojas=lojas,
        recursos=recursos,
        tempos=tempos,
        matriz=matriz,
        origem=origem,
    )


def matriz_demanda(demanda: pd.DataFrame, horizonte: int) -> pd.DataFrame:
    """Matriz ``sku × semana`` (0..``horizonte``-1) da demanda nacional."""
    if demanda.empty:
        return pd.DataFrame(columns=range(horizonte), dtype=float)
    serie = (
        demanda.groupby(["sku_id", "semana_relativa"])["quantidade"]
        .sum()
        .unstack(fill_value=0)
        .reindex(columns=range(horizonte), fill_value=0)
        .fillna(0)
        .astype(float)
    )
    serie.columns = list(range(horizonte))
    return serie.sort_index()


def matriz_demanda_loja(demanda: pd.DataFrame, horizonte: int) -> pd.DataFrame:
    """Matriz ``(sku, loja) × semana`` da demanda por loja."""
    if demanda.empty:
        return pd.DataFrame(columns=range(horizonte), dtype=float)
    serie = (
        demanda.groupby(["sku_id", "loja_id", "semana_relativa"])["quantidade"]
        .sum()
        .unstack(fill_value=0)
        .reindex(columns=range(horizonte), fill_value=0)
        .fillna(0)
        .astype(float)
    )
    serie.columns = list(range(horizonte))
    return serie.sort_index()
