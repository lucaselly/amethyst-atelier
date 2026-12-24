"""Carregamento da base e matriz de atributos por SKU (docs/08, §4.1–4.2).

Duas vias de carregamento, com paridade testada: o gerador em memória
(``gerar_cadastros`` + ``gerar_demanda_historica`` + ``gerar_parametros_estoque``)
e o SQLite materializado por :func:`amethyst.dados.banco.carregar_base`.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from amethyst.dados.cadastros import SEED_PADRAO, Cadastros, gerar_cadastros
from amethyst.dados.demanda import gerar_demanda_historica
from amethyst.dados.estoque import gerar_parametros_estoque

COLUNAS_SKU: tuple[str, ...] = (
    "sku_id",
    "referencia_id",
    "colecao_id",
    "categoria",
    "linha",
    "material_principal",
    "tipo_salto",
    "solado",
    "preco",
    "cor",
    "estacao",
    "data_lancamento",
    "ano_lancamento",
    "eh_historica",
)

COLUNAS_DEMANDA: tuple[str, ...] = (
    "colecao_id",
    "sku_id",
    "loja_id",
    "semana_relativa",
    "quantidade",
)


@dataclass(frozen=True)
class DadosPrevisao:
    """Tabelas necessárias ao modelo, como DataFrames."""

    seed: int
    colecoes: pd.DataFrame
    skus: pd.DataFrame
    demanda: pd.DataFrame
    lojas: pd.DataFrame
    exposicao: pd.DataFrame
    grade: pd.DataFrame
    origem: str = "gerador"

    def colecoes_historicas(self) -> list[int]:
        """Ids das coleções de treino (``eh_historica = 1``)."""
        hist = self.colecoes[self.colecoes["eh_historica"]]
        return sorted(int(c) for c in hist["colecao_id"])

    def colecao_alvo_padrao(self) -> int:
        """Primeira coleção não histórica (o alvo do plano)."""
        alvo = self.colecoes[~self.colecoes["eh_historica"]]
        if alvo.empty:
            raise ValueError("base sem coleção alvo (eh_historica = 0)")
        return int(alvo.sort_values("colecao_id")["colecao_id"].iloc[0])

    def atributos(self, colecao_ids: list[int] | None = None) -> pd.DataFrame:
        """Matriz de atributos (§4.2), opcionalmente restrita a coleções."""
        base = self.skus
        if colecao_ids is not None:
            base = base[base["colecao_id"].isin(colecao_ids)]
        return base[list(COLUNAS_SKU)].reset_index(drop=True)

    def demanda_de(self, colecao_ids: list[int]) -> pd.DataFrame:
        """Demanda semanal restrita às ``colecao_ids``."""
        return self.demanda[self.demanda["colecao_id"].isin(colecao_ids)]


def _atributos_de_cadastros(cad: Cadastros) -> pd.DataFrame:
    refs = pd.DataFrame(cad.referencias)
    skus = pd.DataFrame(cad.skus)
    colecoes = pd.DataFrame(cad.colecoes)

    refs = refs.rename(columns={"id": "referencia_id"})[
        [
            "referencia_id",
            "categoria",
            "linha",
            "material_principal",
            "tipo_salto",
            "solado",
            "preco",
            "colecao_id",
        ]
    ]
    skus = skus.rename(columns={"id": "sku_id"})[["sku_id", "referencia_id", "cor"]]
    colecoes = colecoes.rename(columns={"id": "colecao_id"})[
        ["colecao_id", "estacao", "data_lancamento", "eh_historica"]
    ]

    atributos = skus.merge(refs, on="referencia_id", how="inner").merge(
        colecoes, on="colecao_id", how="inner"
    )
    atributos["data_lancamento"] = atributos["data_lancamento"].astype(str)
    atributos["ano_lancamento"] = pd.to_datetime(atributos["data_lancamento"]).dt.year
    atributos["eh_historica"] = atributos["eh_historica"].astype(bool)
    return atributos[list(COLUNAS_SKU)].sort_values("sku_id").reset_index(drop=True)


def carregar_do_gerador(seed: int = SEED_PADRAO) -> DadosPrevisao:
    """Carrega a base direto dos geradores determinísticos (em memória)."""
    cad = gerar_cadastros(seed)
    demanda = gerar_demanda_historica(seed, somente_historicas=True)
    parametros = gerar_parametros_estoque(seed)

    registros = pd.DataFrame(
        {
            "colecao_id": [r.colecao_id for r in demanda.registros],
            "sku_id": [r.sku_id for r in demanda.registros],
            "loja_id": [r.loja_id for r in demanda.registros],
            "semana_relativa": [r.semana_relativa for r in demanda.registros],
            "quantidade": [r.quantidade for r in demanda.registros],
        },
        columns=list(COLUNAS_DEMANDA),
    )

    variante_sku = pd.DataFrame(cad.variantes).rename(columns={"id": "variante_id"})[
        ["variante_id", "sku_id"]
    ]
    exposicao = (
        pd.DataFrame(
            {
                "loja_id": [p.local_id for p in parametros.parametros],
                "variante_id": [p.variante_id for p in parametros.parametros],
                "minimo_exibicao": [p.minimo_exibicao for p in parametros.parametros],
            }
        )
        .merge(variante_sku, on="variante_id", how="inner")
        .groupby(["sku_id", "loja_id"], as_index=False)["minimo_exibicao"]
        .sum()
    )

    colecoes = pd.DataFrame(cad.colecoes).rename(columns={"id": "colecao_id"})
    colecoes["eh_historica"] = colecoes["eh_historica"].astype(bool)
    lojas = pd.DataFrame(cad.lojas).rename(columns={"id": "loja_id"})
    grade = pd.DataFrame(cad.grade_tamanho_itens)[["tamanho", "participacao"]]

    return DadosPrevisao(
        seed=seed,
        colecoes=colecoes[
            ["colecao_id", "nome", "estacao", "data_lancamento", "eh_historica", "status"]
        ],
        skus=_atributos_de_cadastros(cad),
        demanda=registros,
        lojas=lojas[["loja_id", "codigo", "nome", "lead_time_cd_dias_uteis"]],
        exposicao=exposicao,
        grade=grade.sort_values("tamanho").reset_index(drop=True),
        origem="gerador",
    )


def _ler(conn: sqlite3.Connection, sql: str) -> pd.DataFrame:
    return pd.read_sql_query(sql, conn)


def carregar_do_banco(banco: Path, seed: int = SEED_PADRAO) -> DadosPrevisao:
    """Carrega a base materializada no SQLite (mesmas tabelas do gerador)."""
    conn = sqlite3.connect(str(banco))
    try:
        colecoes = _ler(
            conn,
            "SELECT id AS colecao_id, nome, estacao, data_lancamento, eh_historica, status "
            "FROM colecoes ORDER BY id",
        )
        refs = _ler(
            conn,
            "SELECT id AS referencia_id, categoria, linha, material_principal, tipo_salto, "
            "solado, preco, colecao_id FROM referencias",
        )
        skus = _ler(conn, "SELECT id AS sku_id, referencia_id, cor FROM skus ORDER BY id")
        demanda = _ler(
            conn,
            "SELECT colecao_id, sku_id, loja_id, semana_relativa, quantidade "
            "FROM demanda_historica_semanal ORDER BY id",
        )
        lojas = _ler(
            conn,
            "SELECT id AS loja_id, codigo, nome, lead_time_cd_dias_uteis FROM lojas ORDER BY id",
        )
        exposicao = _ler(
            conn,
            "SELECT v.sku_id AS sku_id, p.local_id AS loja_id, "
            "SUM(p.minimo_exibicao) AS minimo_exibicao "
            "FROM parametros_estoque p JOIN variantes v ON v.id = p.variante_id "
            "GROUP BY v.sku_id, p.local_id ORDER BY v.sku_id, p.local_id",
        )
        grade = _ler(
            conn,
            "SELECT tamanho, participacao FROM grade_tamanho_itens ORDER BY tamanho",
        )
    finally:
        conn.close()

    colecoes["eh_historica"] = colecoes["eh_historica"].astype(bool)
    colecoes["data_lancamento"] = colecoes["data_lancamento"].astype(str)
    atributos = (
        skus.merge(refs, on="referencia_id", how="inner")
        .merge(
            colecoes[["colecao_id", "estacao", "data_lancamento", "eh_historica"]],
            on="colecao_id",
            how="inner",
        )
        .sort_values("sku_id")
        .reset_index(drop=True)
    )
    atributos["ano_lancamento"] = pd.to_datetime(atributos["data_lancamento"]).dt.year

    return DadosPrevisao(
        seed=seed,
        colecoes=colecoes,
        skus=atributos[list(COLUNAS_SKU)],
        demanda=demanda[list(COLUNAS_DEMANDA)],
        lojas=lojas,
        exposicao=exposicao,
        grade=grade,
        origem=f"sqlite:{banco.name}",
    )


def carregar_dados(seed: int = SEED_PADRAO, banco: Path | None = None) -> DadosPrevisao:
    """Carrega do SQLite quando ``banco`` é informado; senão, do gerador."""
    if banco is None:
        return carregar_do_gerador(seed)
    return carregar_do_banco(banco, seed)


def serie_nacional(demanda: pd.DataFrame, n_semanas: int = 16) -> pd.DataFrame:
    """Série nacional por SKU (``q_h(w) = Σ_lojas``), indexada por ``sku_id``."""
    if demanda.empty:
        return pd.DataFrame(columns=range(n_semanas), dtype="int64")
    serie = demanda.groupby(["sku_id", "semana_relativa"])["quantidade"].sum().unstack(fill_value=0)
    serie = serie.reindex(columns=range(n_semanas), fill_value=0).fillna(0)
    return serie.astype("int64").sort_index()


def totais_por_sku(serie: pd.DataFrame) -> pd.Series:
    """Total de 16 semanas por SKU (``T_h``)."""
    return serie.sum(axis=1).astype(float)


def demanda_da_colecao(seed: int, colecao_id: int, n_semanas: int = 16) -> pd.DataFrame:
    """Série semanal de uma coleção qualquer, inclusive a alvo.

    A coleção alvo só é acessível por esta via (``somente_historicas=False``) e
    serve **exclusivamente** ao sanity check do §5.4 — nunca como treino.
    """
    base = gerar_demanda_historica(seed, n_semanas=n_semanas, somente_historicas=False)
    registros = [r for r in base.registros if r.colecao_id == colecao_id]
    return pd.DataFrame(
        {
            "colecao_id": [r.colecao_id for r in registros],
            "sku_id": [r.sku_id for r in registros],
            "loja_id": [r.loja_id for r in registros],
            "semana_relativa": [r.semana_relativa for r in registros],
            "quantidade": [r.quantidade for r in registros],
        },
        columns=list(COLUNAS_DEMANDA),
    )


def total_real_gerado(seed: int, colecao_id: int, n_semanas: int = 16) -> float:
    """Total de pares gerado para a coleção (âncora de sanidade do §5.4)."""
    return float(demanda_da_colecao(seed, colecao_id, n_semanas)["quantidade"].sum())
