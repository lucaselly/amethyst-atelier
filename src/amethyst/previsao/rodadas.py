"""Persistência e auditoria da rodada de previsão (docs/01 §3, docs/08 §5.5)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from amethyst.dados.banco import SCHEMA

TABELAS_RODADA = ("previsao_rodadas", "previsoes", "previsao_backtest")

COLUNAS_PREVISOES = (
    "rodada_id",
    "colecao_id",
    "sku_id",
    "loja_id",
    "semana_relativa",
    "quantidade_prevista",
    "cenario",
)
COLUNAS_BACKTEST = (
    "rodada_id",
    "colecao_teste_id",
    "sku_id",
    "semana_relativa",
    "quantidade_prevista",
    "quantidade_real",
)


@dataclass(frozen=True)
class RodadaPrevisao:
    """Conteúdo de uma rodada (o que é gravado nas três tabelas de auditoria)."""

    seed: int
    colecao_alvo_id: int
    modelo: str
    parametros: dict[str, object]
    metricas: dict[str, object]
    previsoes: pd.DataFrame
    backtest: pd.DataFrame | None = None
    status: str = "concluida"
    data_geracao: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))


def garantir_tabelas(conn: sqlite3.Connection) -> None:
    """Cria as tabelas de auditoria se ainda não existirem."""
    for tabela in TABELAS_RODADA:
        conn.execute(SCHEMA[tabela].replace("CREATE TABLE", "CREATE TABLE IF NOT EXISTS"))


def gravar_rodada(banco: Path, rodada: RodadaPrevisao) -> int:
    """Grava a rodada e devolve o ``rodada_id`` gerado."""
    banco.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(banco))
    try:
        garantir_tabelas(conn)
        cursor = conn.execute(
            "INSERT INTO previsao_rodadas "
            "(colecao_alvo_id, data_geracao, modelo, parametros_json, wmape, bias, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                rodada.colecao_alvo_id,
                rodada.data_geracao,
                rodada.modelo,
                json.dumps(rodada.parametros, ensure_ascii=False, sort_keys=True),
                _float_ou_none(rodada.metricas.get("wmape")),
                _float_ou_none(rodada.metricas.get("bias")),
                rodada.status,
            ),
        )
        rodada_id = int(cursor.lastrowid or 0)

        previsoes = rodada.previsoes.assign(rodada_id=rodada_id)[list(COLUNAS_PREVISOES)]
        conn.executemany(
            "INSERT INTO previsoes ("
            + ",".join(COLUNAS_PREVISOES)
            + ") VALUES ("
            + ",".join("?" for _ in COLUNAS_PREVISOES)
            + ")",
            [tuple(linha) for linha in previsoes.itertuples(index=False)],
        )

        if rodada.backtest is not None and not rodada.backtest.empty:
            backtest = rodada.backtest.assign(rodada_id=rodada_id)[list(COLUNAS_BACKTEST)]
            conn.executemany(
                "INSERT INTO previsao_backtest ("
                + ",".join(COLUNAS_BACKTEST)
                + ") VALUES ("
                + ",".join("?" for _ in COLUNAS_BACKTEST)
                + ")",
                [tuple(linha) for linha in backtest.itertuples(index=False)],
            )
        conn.commit()
    finally:
        conn.close()
    return rodada_id


def _float_ou_none(valor: object) -> float | None:
    return float(valor) if isinstance(valor, (int, float)) else None


def hash_previsoes(previsoes: pd.DataFrame, coluna: str = "quantidade_prevista") -> str:
    """Hash estável das previsões (teste de determinismo, §8.4)."""
    chaves = [
        c
        for c in ("cenario", "colecao_id", "sku_id", "loja_id", "semana_relativa")
        if c in previsoes.columns
    ]
    ordenado = previsoes.sort_values(chaves, kind="mergesort")
    texto = "\n".join(
        ",".join(str(valor) for valor in linha)
        for linha in ordenado[chaves + [coluna]].itertuples(index=False)
    )
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()
