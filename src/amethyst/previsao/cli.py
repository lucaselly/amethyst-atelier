"""CLI da previsão de coleções (docs/08, §8.2–8.3).

Uso:
    python -m amethyst.previsao.cli --seed 20270101 --colecao-alvo 9 \
        --cenario base,+10 --backtest
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from amethyst.dados.banco import SEED_PADRAO, carregar_base
from amethyst.previsao.abertura import abrir_previsao, lotes_lancamento, projetar_grade
from amethyst.previsao.backtest import (
    Previsao,
    comparar_sanity,
    prever_metodo,
    relatorio_markdown,
    rodar_backtest,
    tabela_backtest,
)
from amethyst.previsao.config import (
    CENARIO_BASE,
    CENARIO_MAIS10,
    PARAMETROS_PADRAO,
    ParametrosPrevisao,
)
from amethyst.previsao.dados import (
    DadosPrevisao,
    carregar_dados,
    total_real_gerado,
)
from amethyst.previsao.escala import fator_cenario
from amethyst.previsao.rodadas import RodadaPrevisao, gravar_rodada

MODELO_PADRAO = "analogos_topk_v1"


@dataclass(frozen=True)
class ResultadoPrevisao:
    """Saída completa de uma execução (previsão + derivados + auditoria)."""

    dados: DadosPrevisao
    colecao_alvo_id: int
    previsoes: pd.DataFrame
    lotes: pd.DataFrame
    grade: pd.DataFrame
    auditoria: dict[str, object]
    sanity: dict[str, object]
    backtest: dict[str, object] | None = None
    rodada_id: int | None = None


def _previsoes_por_cenario(
    previsao: Previsao,
    colecao_alvo: int,
    cenarios: list[str],
    mix: pd.Series,
    cfg: ParametrosPrevisao,
) -> pd.DataFrame:
    """DataFrame longo (``sku × loja × semana × cenário``) da rodada."""
    tabelas: list[pd.DataFrame] = []
    for cenario in cenarios:
        nacional = previsao.nacional.astype(float) * fator_cenario(cenario, cfg)
        aberta = abrir_previsao(nacional, mix, cfg)
        aberta["cenario"] = cenario
        aberta["colecao_id"] = colecao_alvo
        tabelas.append(aberta)
    return pd.concat(tabelas, ignore_index=True)[
        [
            "colecao_id",
            "sku_id",
            "loja_id",
            "semana_relativa",
            "quantidade_prevista",
            "cenario",
        ]
    ]


def executar_previsao(
    seed: int = SEED_PADRAO,
    colecao_alvo: int | None = None,
    cenarios: tuple[str, ...] = (CENARIO_BASE, CENARIO_MAIS10),
    cfg: ParametrosPrevisao = PARAMETROS_PADRAO,
    dados: DadosPrevisao | None = None,
) -> ResultadoPrevisao:
    """Roda a previsão completa da coleção alvo (sem persistir)."""
    dados = dados or carregar_dados(seed)
    alvo = int(colecao_alvo) if colecao_alvo is not None else dados.colecao_alvo_padrao()
    previsao = prever_metodo(dados, alvo, dados.colecoes_historicas(), cfg)
    mix = pd.Series(
        {int(loja): float(peso) for loja, peso in previsao.auditoria["mix_lojas"].items()},
        dtype=float,
    ).sort_index()

    previsoes = _previsoes_por_cenario(previsao, alvo, list(cenarios), mix, cfg)
    base = previsoes[previsoes["cenario"] == CENARIO_BASE]
    lancamento = dados.colecoes.set_index("colecao_id").loc[alvo, "data_lancamento"]
    data_lancamento = date.fromisoformat(str(lancamento))
    lotes = lotes_lancamento(base, dados.exposicao, data_lancamento, cfg)
    grade = projetar_grade(
        lotes.rename(columns={"lote_lancamento": "quantidade"})[
            ["sku_id", "loja_id", "quantidade"]
        ],
        dados.grade,
    )

    sanity = comparar_sanity(
        float(previsao.nacional.sum().sum()), total_real_gerado(seed, alvo, cfg.n_semanas)
    )
    return ResultadoPrevisao(
        dados=dados,
        colecao_alvo_id=alvo,
        previsoes=previsoes,
        lotes=lotes,
        grade=grade,
        auditoria=dict(previsao.auditoria),
        sanity=sanity,
    )


def _exportar_csv(destino: Path, nome: str, tabela: pd.DataFrame) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    caminho = destino / f"{nome}.csv"
    tabela.to_csv(caminho, index=False, encoding="utf-8")
    return caminho


def executar_completo(
    seed: int = SEED_PADRAO,
    colecao_alvo: int | None = None,
    cenarios: tuple[str, ...] = (CENARIO_BASE, CENARIO_MAIS10),
    cfg: ParametrosPrevisao = PARAMETROS_PADRAO,
    com_backtest: bool = False,
    banco: Path | None = None,
    saida: Path | None = Path("data/gerado"),
) -> ResultadoPrevisao:
    """Fluxo do CLI: previsão (+ backtest), persistência da rodada e CSVs."""
    dados = carregar_dados(seed)
    resultado = executar_previsao(seed, colecao_alvo, cenarios, cfg, dados=dados)

    backtest: dict[str, object] | None = None
    backtest_linhas: pd.DataFrame | None = None
    metricas: dict[str, object] = {}
    if com_backtest:
        backtest = rodar_backtest(dados, cfg)
        media = backtest["media"]["metodo"]
        metricas = {
            "wmape": media["wmape_nacional"],
            "bias": media["vies_nacional"],
            "wmape_categoria": media["wmape_categoria"],
            "wmape_loja": media["wmape_loja"],
            "mape_sku": media["mape_sku"],
            "aceite": backtest["aceite"],
        }
        backtest_linhas = tabela_backtest(backtest)
        if saida is not None:
            saida.mkdir(parents=True, exist_ok=True)
            (saida / "previsao_backtest.md").write_text(
                relatorio_markdown(backtest), encoding="utf-8"
            )
            _exportar_csv(saida, "previsao_backtest", backtest_linhas)

    rodada_id: int | None = None
    if banco is not None:
        parametros = cfg.para_json() | {
            "seed": seed,
            "cenarios": list(cenarios),
            "auditoria": resultado.auditoria,
            "sanity": resultado.sanity,
        }
        rodada_id = gravar_rodada(
            banco,
            RodadaPrevisao(
                seed=seed,
                colecao_alvo_id=resultado.colecao_alvo_id,
                modelo=MODELO_PADRAO,
                parametros=parametros,
                metricas=metricas,
                previsoes=resultado.previsoes,
                backtest=backtest_linhas,
            ),
        )

    if saida is not None:
        _exportar_csv(saida, "previsoes", resultado.previsoes)
        _exportar_csv(saida, "lote_lancamento", resultado.lotes)
        _exportar_csv(saida, "grade_tamanhos_prevista", resultado.grade)

    return ResultadoPrevisao(
        dados=resultado.dados,
        colecao_alvo_id=resultado.colecao_alvo_id,
        previsoes=resultado.previsoes,
        lotes=resultado.lotes,
        grade=resultado.grade,
        auditoria=resultado.auditoria,
        sanity=resultado.sanity,
        backtest=backtest,
        rodada_id=rodada_id,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Previsão de coleções da Amethyst Atelier")
    parser.add_argument("--seed", type=int, default=SEED_PADRAO)
    parser.add_argument("--colecao-alvo", type=int, default=None)
    parser.add_argument(
        "--cenario",
        default=f"{CENARIO_BASE},{CENARIO_MAIS10}",
        help="cenários separados por vírgula",
    )
    parser.add_argument("--backtest", action="store_true", help="roda o backtest LOCO")
    parser.add_argument("--banco", type=Path, default=Path("data/amethyst.db"))
    parser.add_argument("--saida", type=Path, default=Path("data/gerado"))
    parser.add_argument(
        "--regerar-base",
        action="store_true",
        help="regenera a base local (carregar_base) antes de gravar a rodada",
    )
    args = parser.parse_args()

    if args.regerar_base or not args.banco.exists():
        carregar_base(args.banco, args.seed)

    cenarios = tuple(c.strip() for c in args.cenario.split(",") if c.strip())
    resultado = executar_completo(
        seed=args.seed,
        colecao_alvo=args.colecao_alvo,
        cenarios=cenarios,
        com_backtest=args.backtest,
        banco=args.banco,
        saida=args.saida,
    )
    base = resultado.previsoes[resultado.previsoes["cenario"] == CENARIO_BASE]
    resumo: dict[str, object] = {
        "rodada_id": resultado.rodada_id,
        "colecao_alvo_id": resultado.colecao_alvo_id,
        "total_previsto": round(float(base["quantidade_prevista"].sum()), 1),
        "sanity": resultado.sanity,
    }
    if resultado.backtest is not None:
        media = resultado.backtest["media"]
        resumo["backtest"] = {
            metodo: round(valores["wmape_nacional"], 4) for metodo, valores in media.items()
        }
        resumo["aceite"] = resultado.backtest["aceite"]
    print(json.dumps(resumo, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
