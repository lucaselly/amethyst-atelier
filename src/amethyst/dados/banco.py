"""Carga da base sintética no SQLite e geração do dicionário de dados.

Define os schemas das tabelas (DDL), carrega os dados gerados (cadastros, frota,
demanda, vendas, estoque, produção) e gera o dicionário de dados com uma linha
por coluna de cada tabela.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from amethyst.dados import demanda as demanda_mod
from amethyst.dados import estoque as estoque_mod
from amethyst.dados import producao as producao_mod
from amethyst.dados.cadastros import SEED_PADRAO, gerar_cadastros
from amethyst.dados.frota import FROTA, recursos_produtivos

SCHEMA: dict[str, str] = {
    "colecoes": """CREATE TABLE colecoes (
        id INTEGER PRIMARY KEY, nome TEXT NOT NULL, estacao TEXT,
        data_lancamento TEXT, eh_historica BOOLEAN, status TEXT)""",
    "referencias": """CREATE TABLE referencias (
        id INTEGER PRIMARY KEY, codigo TEXT, nome TEXT, categoria TEXT,
        linha TEXT, material_principal TEXT, tipo_salto TEXT, solado TEXT,
        preco REAL, colecao_id INTEGER, grade_id INTEGER,
        data_lancamento TEXT, ativo BOOLEAN)""",
    "skus": """CREATE TABLE skus (
        id INTEGER PRIMARY KEY, referencia_id INTEGER, codigo_sku TEXT,
        cor TEXT, material_acabamento TEXT, ativo BOOLEAN)""",
    "variantes": """CREATE TABLE variantes (
        id INTEGER PRIMARY KEY, sku_id INTEGER, tamanho INTEGER,
        codigo_barras TEXT, tem_estoque_loja BOOLEAN)""",
    "grades_tamanho": """CREATE TABLE grades_tamanho (
        id INTEGER PRIMARY KEY, nome TEXT, descricao TEXT, ativo BOOLEAN)""",
    "grade_tamanho_itens": """CREATE TABLE grade_tamanho_itens (
        id INTEGER PRIMARY KEY, grade_id INTEGER, tamanho INTEGER,
        participacao REAL)""",
    "lojas": """CREATE TABLE lojas (
        id INTEGER PRIMARY KEY, codigo TEXT, nome TEXT, cidade TEXT, uf TEXT,
        lead_time_cd_dias_uteis INTEGER, ativa BOOLEAN)""",
    "locais_estoque": """CREATE TABLE locais_estoque (
        id INTEGER PRIMARY KEY, tipo TEXT, loja_id INTEGER, nome TEXT,
        ativo BOOLEAN)""",
    "equipamentos": """CREATE TABLE equipamentos (
        id INTEGER PRIMARY KEY, codigo TEXT, nome TEXT, setor TEXT,
        quantidade INTEGER, capacidade_min_pares_h REAL,
        capacidade_max_pares_h REAL, uso TEXT, atributos_json TEXT)""",
    "recursos_produtivos": """CREATE TABLE recursos_produtivos (
        id INTEGER PRIMARY KEY, codigo TEXT, equipamento_codigo TEXT,
        setor TEXT)""",
    "demanda_historica_semanal": """CREATE TABLE demanda_historica_semanal (
        id INTEGER PRIMARY KEY, colecao_id INTEGER, sku_id INTEGER,
        loja_id INTEGER, semana_relativa INTEGER, quantidade INTEGER)""",
    "vendas_loja": """CREATE TABLE vendas_loja (
        id INTEGER PRIMARY KEY, loja_id INTEGER, variante_id INTEGER,
        data_hora TEXT, quantidade INTEGER, preco_unitario REAL,
        origem TEXT)""",
    "parametros_estoque": """CREATE TABLE parametros_estoque (
        id INTEGER PRIMARY KEY, local_id INTEGER, variante_id INTEGER,
        minimo_exibicao INTEGER, minimo_seguranca INTEGER,
        cobertura_alvo_semanas INTEGER, ativo BOOLEAN)""",
    "matriz_transferencia": """CREATE TABLE matriz_transferencia (
        id INTEGER PRIMARY KEY, origem_local_codigo TEXT,
        destino_local_codigo TEXT, lead_time_dias_uteis INTEGER,
        custo_por_par REAL, ativo BOOLEAN)""",
    "tempos_padrao": """CREATE TABLE tempos_padrao (
        id INTEGER PRIMARY KEY, categoria TEXT, setor TEXT, sequencia INTEGER,
        minutos_por_par REAL, tempo_fixo_min REAL)""",
    "roteiro_operacoes": """CREATE TABLE roteiro_operacoes (
        id INTEGER PRIMARY KEY, referencia_id INTEGER, sequencia INTEGER,
        setor TEXT, operacao TEXT, equipamento_codigo TEXT,
        minutos_por_par REAL, tempo_fixo_min REAL)""",
    "previsao_rodadas": """CREATE TABLE previsao_rodadas (
        id INTEGER PRIMARY KEY, colecao_alvo_id INTEGER, data_geracao TEXT,
        modelo TEXT, parametros_json TEXT, wmape REAL, bias REAL, status TEXT)""",
    "previsoes": """CREATE TABLE previsoes (
        id INTEGER PRIMARY KEY, rodada_id INTEGER, colecao_id INTEGER,
        sku_id INTEGER, loja_id INTEGER, semana_relativa INTEGER,
        quantidade_prevista REAL, cenario TEXT)""",
    "previsao_backtest": """CREATE TABLE previsao_backtest (
        id INTEGER PRIMARY KEY, rodada_id INTEGER, colecao_teste_id INTEGER,
        sku_id INTEGER, semana_relativa INTEGER, quantidade_prevista REAL,
        quantidade_real REAL)""",
    "mps_planos": """CREATE TABLE mps_planos (
        id INTEGER PRIMARY KEY, colecao_alvo_id INTEGER, data_geracao TEXT,
        cenario TEXT, horizonte_semanas INTEGER, seed INTEGER,
        parametros_json TEXT, metricas_json TEXT, status TEXT)""",
    "mps_linhas": """CREATE TABLE mps_linhas (
        id INTEGER PRIMARY KEY, plano_id INTEGER, sku_id INTEGER, semana INTEGER,
        tipo_demanda TEXT, loja_id INTEGER, quantidade_planejada INTEGER,
        data_necessidade TEXT, op_id INTEGER, status TEXT)""",
    "mps_carga_setor": """CREATE TABLE mps_carga_setor (
        id INTEGER PRIMARY KEY, plano_id INTEGER, setor TEXT, semana INTEGER,
        minutos_capacidade INTEGER, minutos_carregados REAL, utilizacao_pct REAL,
        status TEXT)""",
    "necessidades_producao": """CREATE TABLE necessidades_producao (
        id INTEGER PRIMARY KEY, origem_tipo TEXT, origem_id INTEGER, sku_id INTEGER,
        quantidade INTEGER, data_necessidade TEXT, prioridade INTEGER, status TEXT,
        op_id INTEGER)""",
}

COLUNAS_TABELA: dict[str, tuple[str, ...]] = {
    "colecoes": ("id", "nome", "estacao", "data_lancamento", "eh_historica", "status"),
    "referencias": (
        "id",
        "codigo",
        "nome",
        "categoria",
        "linha",
        "material_principal",
        "tipo_salto",
        "solado",
        "preco",
        "colecao_id",
        "grade_id",
        "data_lancamento",
        "ativo",
    ),
    "skus": ("id", "referencia_id", "codigo_sku", "cor", "material_acabamento", "ativo"),
    "variantes": ("id", "sku_id", "tamanho", "codigo_barras", "tem_estoque_loja"),
    "grades_tamanho": ("id", "nome", "descricao", "ativo"),
    "grade_tamanho_itens": ("id", "grade_id", "tamanho", "participacao"),
    "lojas": ("id", "codigo", "nome", "cidade", "uf", "lead_time_cd_dias_uteis", "ativa"),
    "locais_estoque": ("id", "tipo", "loja_id", "nome", "ativo"),
    "equipamentos": (
        "id",
        "codigo",
        "nome",
        "setor",
        "quantidade",
        "capacidade_min_pares_h",
        "capacidade_max_pares_h",
        "uso",
        "atributos_json",
    ),
    "recursos_produtivos": ("id", "codigo", "equipamento_codigo", "setor"),
    "demanda_historica_semanal": (
        "id",
        "colecao_id",
        "sku_id",
        "loja_id",
        "semana_relativa",
        "quantidade",
    ),
    "vendas_loja": (
        "id",
        "loja_id",
        "variante_id",
        "data_hora",
        "quantidade",
        "preco_unitario",
        "origem",
    ),
    "parametros_estoque": (
        "id",
        "local_id",
        "variante_id",
        "minimo_exibicao",
        "minimo_seguranca",
        "cobertura_alvo_semanas",
        "ativo",
    ),
    "matriz_transferencia": (
        "id",
        "origem_local_codigo",
        "destino_local_codigo",
        "lead_time_dias_uteis",
        "custo_por_par",
        "ativo",
    ),
    "tempos_padrao": ("id", "categoria", "setor", "sequencia", "minutos_por_par", "tempo_fixo_min"),
    "roteiro_operacoes": (
        "id",
        "referencia_id",
        "sequencia",
        "setor",
        "operacao",
        "equipamento_codigo",
        "minutos_por_par",
        "tempo_fixo_min",
    ),
    "previsao_rodadas": (
        "id",
        "colecao_alvo_id",
        "data_geracao",
        "modelo",
        "parametros_json",
        "wmape",
        "bias",
        "status",
    ),
    "previsoes": (
        "id",
        "rodada_id",
        "colecao_id",
        "sku_id",
        "loja_id",
        "semana_relativa",
        "quantidade_prevista",
        "cenario",
    ),
    "previsao_backtest": (
        "id",
        "rodada_id",
        "colecao_teste_id",
        "sku_id",
        "semana_relativa",
        "quantidade_prevista",
        "quantidade_real",
    ),
    "mps_planos": (
        "id",
        "colecao_alvo_id",
        "data_geracao",
        "cenario",
        "horizonte_semanas",
        "seed",
        "parametros_json",
        "metricas_json",
        "status",
    ),
    "mps_linhas": (
        "id",
        "plano_id",
        "sku_id",
        "semana",
        "tipo_demanda",
        "loja_id",
        "quantidade_planejada",
        "data_necessidade",
        "op_id",
        "status",
    ),
    "mps_carga_setor": (
        "id",
        "plano_id",
        "setor",
        "semana",
        "minutos_capacidade",
        "minutos_carregados",
        "utilizacao_pct",
        "status",
    ),
    "necessidades_producao": (
        "id",
        "origem_tipo",
        "origem_id",
        "sku_id",
        "quantidade",
        "data_necessidade",
        "prioridade",
        "status",
        "op_id",
    ),
}


def _serializar(valor: object) -> object:
    """Converte datas, dicts e listas para tipos aceitos pelo SQLite."""
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    if isinstance(valor, dict):
        return json.dumps(valor, ensure_ascii=False, sort_keys=True)
    if isinstance(valor, (list, tuple)):
        return ";".join(str(v) for v in valor)
    return valor


def _inserir(conn: sqlite3.Connection, tabela: str, linhas: list[dict[str, object]]) -> None:
    """Insere as ``linhas`` (dicts) na ``tabela``."""
    if not linhas:
        return
    colunas = COLUNAS_TABELA[tabela]
    placeholders = ",".join("?" for _ in colunas)
    dados = [[_serializar(linha.get(coluna)) for coluna in colunas] for linha in linhas]
    conn.executemany(f"INSERT INTO {tabela} ({','.join(colunas)}) VALUES ({placeholders})", dados)


def _com_ids(linhas: list[dict[str, object]], a_partir: int = 1) -> list[dict[str, object]]:
    """Numera as linhas com id sequencial."""
    for i, linha in enumerate(linhas, start=a_partir):
        linha.setdefault("id", i)
    return linhas


def carregar_base(destino: Path, seed: int = SEED_PADRAO) -> Path:
    """Gera a base sintética completa e carrega no SQLite ``destino``.

    Loader canônico da base (substitui o artefato existente). Grava as tabelas
    de dados do ``SCHEMA`` (cadastros, demanda histórica somente das coleções
    ``eh_historica`` — filtro anti-vazamento —, vendas, estoque e produção) e
    cria vazias as tabelas de auditoria de previsão e de MPS (o preenchimento das
    ``mps_*``/``necessidades_producao`` é do pacote :mod:`amethyst.mps`).
    """
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    conn = sqlite3.connect(str(destino))
    try:
        for ddl in SCHEMA.values():
            conn.execute(ddl)

        cad = gerar_cadastros(seed)
        base_dem = demanda_mod.gerar_demanda_historica(seed, somente_historicas=True)
        base_vendas = demanda_mod.gerar_vendas_loja(seed)
        base_est = estoque_mod.gerar_parametros_estoque(seed)
        tempos = producao_mod.tempos_padrao_por_categoria()
        roteiros = producao_mod.gerar_roteiros(seed)
        loja_id_por_codigo = {loja["codigo"]: loja["id"] for loja in cad.lojas}

        _inserir(conn, "colecoes", cad.colecoes)
        _inserir(conn, "referencias", cad.referencias)
        _inserir(conn, "skus", cad.skus)
        _inserir(conn, "variantes", cad.variantes)
        _inserir(conn, "grades_tamanho", cad.grades_tamanho)
        _inserir(conn, "grade_tamanho_itens", cad.grade_tamanho_itens)
        _inserir(conn, "lojas", cad.lojas)
        _inserir(conn, "locais_estoque", cad.locais_estoque)

        _inserir(
            conn,
            "equipamentos",
            [
                {
                    **asdict(e),
                    "id": i,
                    "atributos_json": json.dumps(e.atributos, ensure_ascii=False, sort_keys=True),
                }
                for i, e in enumerate(FROTA, start=1)
            ],
        )
        _inserir(conn, "recursos_produtivos", _com_ids([dict(r) for r in recursos_produtivos()]))

        _inserir(
            conn,
            "demanda_historica_semanal",
            _com_ids(
                [
                    {
                        "colecao_id": r.colecao_id,
                        "sku_id": r.sku_id,
                        "loja_id": r.loja_id,
                        "semana_relativa": r.semana_relativa,
                        "quantidade": r.quantidade,
                    }
                    for r in base_dem.registros
                ]
            ),
        )

        _inserir(
            conn,
            "vendas_loja",
            _com_ids(
                [
                    {
                        "loja_id": loja_id_por_codigo[v.loja_codigo],
                        "variante_id": v.variante_id,
                        "data_hora": v.data_hora,
                        "quantidade": v.quantidade,
                        "preco_unitario": v.preco_unitario,
                        "origem": v.origem,
                    }
                    for v in base_vendas.registros
                ]
            ),
        )

        _inserir(
            conn,
            "parametros_estoque",
            _com_ids(
                [
                    {
                        "local_id": p.local_id,
                        "variante_id": p.variante_id,
                        "minimo_exibicao": p.minimo_exibicao,
                        "minimo_seguranca": p.minimo_seguranca,
                        "cobertura_alvo_semanas": p.cobertura_alvo_semanas,
                        "ativo": p.ativo,
                    }
                    for p in base_est.parametros
                ]
            ),
        )

        _inserir(
            conn,
            "matriz_transferencia",
            _com_ids(
                [
                    {
                        "origem_local_codigo": m.origem_local_codigo,
                        "destino_local_codigo": m.destino_local_codigo,
                        "lead_time_dias_uteis": m.lead_time_dias_uteis,
                        "custo_por_par": m.custo_por_par,
                        "ativo": m.ativo,
                    }
                    for m in base_est.matriz
                ]
            ),
        )

        _inserir(
            conn,
            "tempos_padrao",
            _com_ids(
                [
                    {
                        "categoria": t.categoria,
                        "setor": t.setor,
                        "sequencia": t.sequencia,
                        "minutos_por_par": t.minutos_por_par,
                        "tempo_fixo_min": t.tempo_fixo_min,
                    }
                    for t in tempos
                ]
            ),
        )

        _inserir(
            conn,
            "roteiro_operacoes",
            _com_ids(
                [
                    {
                        "referencia_id": op.referencia_id,
                        "sequencia": op.sequencia,
                        "setor": op.setor,
                        "operacao": op.operacao,
                        "equipamento_codigo": op.equipamento_codigo,
                        "minutos_por_par": op.minutos_por_par,
                        "tempo_fixo_min": op.tempo_fixo_min,
                    }
                    for op in roteiros
                ]
            ),
        )

        conn.commit()
    finally:
        conn.close()
    return destino


def _tipo_da_coluna(ddl: str, coluna: str) -> str:
    """Extrai o tipo SQLite da ``coluna`` a partir do DDL."""
    padrao = re.compile(rf"\b{coluna}\s+([A-Z]+)", re.IGNORECASE)
    m = padrao.search(ddl)
    return m.group(1).upper() if m else "TEXT"


def gerar_dicionario() -> list[dict[str, str]]:
    """Dicionário de dados: uma linha por coluna de cada tabela."""
    linhas: list[dict[str, str]] = []
    for tabela, ddl in SCHEMA.items():
        for coluna in COLUNAS_TABELA[tabela]:
            linhas.append(
                {
                    "tabela": tabela,
                    "coluna": coluna,
                    "tipo": _tipo_da_coluna(ddl, coluna),
                    "chave_primaria": "PRIMARY KEY" in ddl and coluna == "id",
                }
            )
    return linhas


def contagem_por_tabela(banco: Path) -> dict[str, int]:
    """Número de linhas de cada tabela do banco."""
    conn = sqlite3.connect(str(banco))
    try:
        return {
            tabela: conn.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]
            for tabela in SCHEMA
        }
    finally:
        conn.close()
