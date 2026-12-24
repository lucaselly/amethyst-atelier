"""Persistência e CSVs do plano MPS (docs/10 §8.2–8.3).

Espelha ``previsao/rodadas.py``: grava a rodada (``mps_planos``) e as linhas de
produção/abastecimento (``mps_linhas``), a carga por setor (``mps_carga_setor``)
e as necessidades do sequenciador (``necessidades_producao``). Expõe também os
hashes estáveis usados no teste de determinismo (§8.4).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from amethyst.dados.banco import SCHEMA

TABELAS_PLANO = ("mps_planos", "mps_linhas", "mps_carga_setor", "necessidades_producao")

COLUNAS_LINHAS = (
    "plano_id",
    "sku_id",
    "semana",
    "tipo_demanda",
    "loja_id",
    "quantidade_planejada",
    "data_necessidade",
    "op_id",
    "status",
)
COLUNAS_CARGA = (
    "plano_id",
    "setor",
    "semana",
    "minutos_capacidade",
    "minutos_carregados",
    "utilizacao_pct",
    "status",
)
COLUNAS_NECESSIDADES = (
    "origem_tipo",
    "origem_id",
    "sku_id",
    "quantidade",
    "data_necessidade",
    "prioridade",
    "status",
    "op_id",
)


@dataclass(frozen=True)
class PlanoMps:
    """Conteúdo de um plano (o que é gravado nas quatro tabelas de auditoria)."""

    seed: int
    colecao_alvo_id: int
    cenario: str
    horizonte_semanas: int
    parametros: dict[str, object]
    metricas: dict[str, object]
    linhas: pd.DataFrame
    carga: pd.DataFrame
    necessidades: pd.DataFrame
    pab_loja: pd.DataFrame | None = None
    sinais: pd.DataFrame | None = None
    status: str = "concluida"
    data_geracao: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))


def garantir_tabelas(conn: sqlite3.Connection) -> None:
    """Cria as tabelas do MPS se ainda não existirem."""
    for tabela in TABELAS_PLANO:
        conn.execute(SCHEMA[tabela].replace("CREATE TABLE", "CREATE TABLE IF NOT EXISTS"))


def _inserir(
    conn: sqlite3.Connection, tabela: str, colunas: tuple[str, ...], tabela_dados: pd.DataFrame
) -> int:
    if tabela_dados.empty:
        return 0
    dados = tabela_dados[list(colunas)]
    placeholders = ",".join("?" for _ in colunas)
    conn.executemany(
        f"INSERT INTO {tabela} ({','.join(colunas)}) VALUES ({placeholders})",
        [tuple(linha) for linha in dados.itertuples(index=False)],
    )
    return int(len(dados))


def gravar_plano(banco: Path, plano: PlanoMps) -> int:
    """Grava o plano e devolve o ``plano_id`` gerado."""
    banco.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(banco))
    try:
        garantir_tabelas(conn)
        cursor = conn.execute(
            "INSERT INTO mps_planos (colecao_alvo_id, data_geracao, cenario, "
            "horizonte_semanas, seed, parametros_json, metricas_json, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                plano.colecao_alvo_id,
                plano.data_geracao,
                plano.cenario,
                plano.horizonte_semanas,
                plano.seed,
                json.dumps(plano.parametros, ensure_ascii=False, sort_keys=True),
                json.dumps(plano.metricas, ensure_ascii=False, sort_keys=True),
                plano.status,
            ),
        )
        plano_id = int(cursor.lastrowid or 0)
        _inserir(
            conn,
            "mps_linhas",
            COLUNAS_LINHAS,
            plano.linhas.assign(plano_id=plano_id),
        )
        _inserir(
            conn,
            "mps_carga_setor",
            COLUNAS_CARGA,
            plano.carga.assign(plano_id=plano_id),
        )
        _inserir(
            conn,
            "necessidades_producao",
            COLUNAS_NECESSIDADES,
            plano.necessidades.assign(origem_tipo="mps", origem_id=plano_id),
        )
        conn.commit()
    finally:
        conn.close()
    return plano_id


def exportar_csvs(destino: Path, plano: PlanoMps) -> list[Path]:
    """Exporta as saídas ``mps_*.csv`` (mesmos nomes das tabelas)."""
    destino.mkdir(parents=True, exist_ok=True)
    caminhos: list[Path] = []
    tabelas = {
        "mps_linhas": plano.linhas,
        "mps_carga_setor": plano.carga,
        "mps_necessidades_producao": plano.necessidades,
    }
    if plano.pab_loja is not None:
        tabelas["mps_pab_loja"] = plano.pab_loja
    if plano.sinais is not None:
        tabelas["mps_sinais"] = plano.sinais
    for nome, tabela in tabelas.items():
        caminho = destino / f"{nome}.csv"
        tabela.to_csv(caminho, index=False, encoding="utf-8")
        caminhos.append(caminho)
    resumo = destino / "mps_planos.csv"
    pd.DataFrame(
        [
            {
                "colecao_alvo_id": plano.colecao_alvo_id,
                "cenario": plano.cenario,
                "seed": plano.seed,
                "horizonte_semanas": plano.horizonte_semanas,
                "status": plano.status,
                **{
                    k: json.dumps(v, ensure_ascii=False, sort_keys=True)
                    for k, v in plano.metricas.items()
                },
            }
        ]
    ).to_csv(resumo, index=False, encoding="utf-8")
    caminhos.append(resumo)
    return caminhos


def _hash_tabela(tabela: pd.DataFrame, colunas: tuple[str, ...], chaves: list[str]) -> str:
    ordenado = tabela[list(colunas)].sort_values(chaves, kind="mergesort")
    texto = "\n".join(
        ",".join(str(valor) for valor in linha) for linha in ordenado.itertuples(index=False)
    )
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def hash_plano(plano: PlanoMps) -> str:
    """Hash estável das saídas (teste de replay, §8.4)."""
    partes = [
        _hash_tabela(
            plano.linhas,
            ("sku_id", "semana", "tipo_demanda", "loja_id", "quantidade_planejada"),
            ["semana", "sku_id", "loja_id"],
        ),
        _hash_tabela(
            plano.carga,
            ("setor", "semana", "minutos_carregados", "utilizacao_pct"),
            ["setor", "semana"],
        ),
        _hash_tabela(
            plano.necessidades,
            ("sku_id", "quantidade", "data_necessidade", "prioridade"),
            ["sku_id", "data_necessidade"],
        ),
    ]
    return hashlib.sha256("|".join(partes).encode("utf-8")).hexdigest()
