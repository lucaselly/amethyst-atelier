"""Carrega os arquivos CSV gerados em data/gerado/ para um banco SQLite em data/amethyst.db.

Legado: a via canônica do banco é ``amethyst.dados.banco.carregar_base`` (gera e
carrega todas as tabelas do SCHEMA, inclusive demanda histórica). Este loader só
serve para importar CSVs externos e cria todas as colunas como TEXT.
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

DB_PADRAO = Path("data/amethyst.db")
CSV_DIR = Path("data/gerado")


def criar_conexao(db_path: Path = DB_PADRAO) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def carregar_csv_para_sqlite(csv_dir: Path = CSV_DIR, db_path: Path = DB_PADRAO) -> list[str]:
    conn = criar_conexao(db_path)
    cursor = conn.cursor()
    tabelas_carregadas = []

    if not csv_dir.exists():
        return tabelas_carregadas

    for csv_file in csv_dir.glob("*.csv"):
        tabela_nome = csv_file.stem
        with csv_file.open("r", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if not header:
                continue

            # Criar tabela dinamicamente (colunas TEXT por simplicidade no loader sintético)
            colunas_sql = ", ".join([f'"{col}" TEXT' for col in header])
            cursor.execute(f"DROP TABLE IF EXISTS {tabela_nome};")
            cursor.execute(f"CREATE TABLE {tabela_nome} ({colunas_sql});")

            placeholders = ", ".join(["?" for _ in header])
            insert_sql = f"INSERT INTO {tabela_nome} VALUES ({placeholders});"

            linhas = list(reader)
            if linhas:
                cursor.executemany(insert_sql, linhas)

            conn.commit()
            tabelas_carregadas.append(tabela_nome)

    conn.close()
    return tabelas_carregadas


if __name__ == "__main__":
    tabelas = carregar_csv_para_sqlite()
    print(f"Tabelas carregadas no SQLite: {tabelas}")
