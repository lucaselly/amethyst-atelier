"""CLI do MPS e do abastecimento da rede (docs/10 §8.3).

Uso:
    python -m amethyst.mps.cli --seed 20270101 --colecao-alvo 9 --cenario base,+10
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from amethyst.dados.banco import SEED_PADRAO, carregar_base
from amethyst.mps import calendario, nivelamento
from amethyst.mps import lojas as lojas_mod
from amethyst.mps import ondas as ondas_mod
from amethyst.mps import sinais as sinais_mod
from amethyst.mps import site as site_mod
from amethyst.mps.backtest import rodar_ancora
from amethyst.mps.config import CENARIO_BASE, CENARIO_MAIS10, PARAMETROS_PADRAO, MpsParams
from amethyst.mps.dados import BANCO_PADRAO, LOTE_PADRAO, DadosMps, carregar_dados
from amethyst.mps.rodadas import PlanoMps, exportar_csvs, gravar_plano

TIPO_LANCAMENTO = "producao_lancamento"
TIPO_REPOSICAO = "producao_reposicao"


@dataclass(frozen=True)
class ResultadoMps:
    """Plano executado e o id da rodada (quando persistida)."""

    plano: PlanoMps
    plano_id: int | None = None


def _linhas_lote(lote: pd.Series, semanas: list[int], data_necessidade: str) -> pd.DataFrame:
    """Lote nacional nivelado nas semanas de corte (§3.5)."""
    dividido = nivelamento.dividir_por_semanas(lote, semanas)
    return dividido.rename(columns={"quantidade": "quantidade_planejada"}).assign(
        tipo_demanda=TIPO_LANCAMENTO,
        loja_id=None,
        data_necessidade=data_necessidade,
        op_id=None,
        status="planejado",
    )


def _linhas_ondas(ondas: pd.DataFrame, data_lancamento: str) -> pd.DataFrame:
    if ondas.empty:
        return pd.DataFrame(
            columns=[
                "sku_id",
                "semana",
                "tipo_demanda",
                "loja_id",
                "quantidade_planejada",
                "data_necessidade",
                "op_id",
                "status",
            ]
        )
    tabela = ondas.copy()
    tabela["data_necessidade"] = [
        calendario.inicio_da_semana(data_lancamento, int(w)).isoformat()
        for w in tabela["semana_chegada"]
    ]
    coluna_loja = (
        tabela["loja_id"].astype(int).to_numpy()
        if "loja_id" in tabela.columns
        else [None] * len(tabela)
    )
    return pd.DataFrame(
        {
            "sku_id": tabela["sku_id"].astype(int),
            "semana": tabela["semana_entrada"].astype(int),
            "tipo_demanda": TIPO_REPOSICAO,
            "loja_id": coluna_loja,
            "quantidade_planejada": tabela["quantidade"].astype(int),
            "data_necessidade": tabela["data_necessidade"],
            "op_id": None,
            "status": "planejado",
        }
    )


def executar_plano(  # noqa: C901 - orquestração linear do plano, sem ramos ocultos
    seed: int = SEED_PADRAO,
    colecao_alvo: int | None = None,
    cenario: str = CENARIO_BASE,
    cfg: MpsParams = PARAMETROS_PADRAO,
    dados: DadosMps | None = None,
) -> PlanoMps:
    """Roda o plano completo nacional + rede (sem persistir)."""
    dados = dados or carregar_dados(seed, colecao_alvo)
    horizonte = cfg.horizonte_semanas
    data_lancamento = str(dados.data_lancamento)
    d7 = calendario.data_d7(data_lancamento, cfg.dias_necessidade).isoformat()

    # --- 1. demanda 26 semanas, piso, ondas nacionais (§3.2–3.4) ---
    demanda_loja = dados.demanda(cenario)
    d26 = ondas_mod.demanda_26_semanas(demanda_loja, cfg)
    d26_loja = ondas_mod.demanda_26_semanas_loja(demanda_loja, cfg)
    lote_nac = ondas_mod.lote_nacional(dados.lote)
    piso_nac = ondas_mod.piso_nacional(dados.exposicao, cfg.piso)
    plano_ondas = ondas_mod.planejar_ondas(d26, lote_nac, piso_nac, cfg)

    # --- 2. nivelamento do lote e carga × capacidade (§3.5–3.6) ---
    modelo = nivelamento.modelo_de_carga(
        plano_ondas.demanda,
        dados.sku_categoria,
        dados.tempos,
        dados.recursos,
        cfg.min_por_semana_recurso,
    )
    carga_lote = nivelamento.carga_minutos(float(lote_nac.sum()), float(len(lote_nac)), modelo)
    capacidade_montagem = float(modelo.capacidade[nivelamento.SETOR_GARGALO])
    L_min = nivelamento.L_minimo(
        float(carga_lote[nivelamento.SETOR_GARGALO]), capacidade_montagem, cfg.reserva_mto_frac
    )
    L = int(cfg.L) if cfg.L is not None else L_min + 1
    semanas_corte = calendario.semanas_corte(L)
    semanas_saida = calendario.semanas_saida(L)

    entradas = nivelamento.entradas_de_producao(lote_nac, plano_ondas.ondas, L, semanas_corte)
    carga = nivelamento.carga_semanal(entradas, modelo, cfg)
    avaliacao = nivelamento.avaliar_carga(carga, modelo, cfg)
    carga = nivelamento.marcar_alertas(carga, avaliacao)

    # --- 3. abertura por loja, PAB e KPIs (§3.7, §6.1) ---
    expedicoes = calendario.expedicoes_por_loja(data_lancamento, dados.lojas, cfg.dias_necessidade)
    mixes = lojas_mod.mix_por_janela(demanda_loja, cfg.ondas, cfg.cobertura_alvo_semanas, horizonte)
    ondas_loja = lojas_mod.abrir_ondas(plano_ondas.ondas, mixes)
    pab = lojas_mod.pab_por_loja(dados.lote, ondas_loja, d26_loja, horizonte)
    kpis = lojas_mod.kpis_loja(pab, dados.lote, dados.exposicao, d26_loja, dados.lojas)

    # --- 4. sinais de remanejamento (§3.9) ---
    sinais = sinais_mod.gerar_sinais(pab, dados.exposicao, dados.lojas, dados.matriz)

    # --- 5. fluxo do CD e site (§3.8) ---
    lote_por_loja = dados.lote.groupby("loja_id")["quantidade"].sum()
    pares_lote_semana = (
        _linhas_lote(lote_nac, semanas_corte, d7).groupby("semana")["quantidade_planejada"].sum()
    )
    pares_saida = pd.Series(
        {int(saida): int(pares_lote_semana.get(int(saida) - 1, 0)) for saida in semanas_saida}
    )
    fluxo = site_mod.fluxo_cd(
        pares_saida,
        lote_por_loja,
        expedicoes,
        horizonte,
        cfg.fracao_site,
        demanda_semana=d26.sum(axis=0),
    )

    # --- 6. backtest âncora (§6.2) ---
    ancora = rodar_ancora(dados, dados.lote, ondas_loja, d26_loja, cfg)

    # --- 7. linhas do plano e necessidades do sequenciador (§8.2, §3.10) ---
    linhas = pd.concat(
        [
            _linhas_lote(lote_nac, semanas_corte, d7),
            _linhas_ondas(plano_ondas.ondas, data_lancamento),
            _linhas_ondas(ondas_loja, data_lancamento),
        ],
        ignore_index=True,
    )
    linhas = linhas.sort_values(["semana", "tipo_demanda", "sku_id"], kind="mergesort").reset_index(
        drop=True
    )

    necessidades = pd.concat(
        [
            pd.DataFrame(
                {
                    "sku_id": lote_nac.index.astype(int),
                    "quantidade": lote_nac.astype(int).to_numpy(),
                    "data_necessidade": d7,
                    "prioridade": 1,
                }
            ),
            pd.DataFrame(
                {
                    "sku_id": plano_ondas.ondas["sku_id"].astype(int),
                    "quantidade": plano_ondas.ondas["quantidade"].astype(int),
                    "data_necessidade": [
                        calendario.inicio_da_semana(data_lancamento, int(w)).isoformat()
                        for w in plano_ondas.ondas["semana_chegada"]
                    ],
                    "prioridade": 2,
                }
            ),
        ],
        ignore_index=True,
    )
    necessidades["origem_tipo"] = "mps"
    necessidades["origem_id"] = 0
    necessidades["status"] = "planejada"
    necessidades["op_id"] = None
    necessidades = necessidades.sort_values(
        ["data_necessidade", "prioridade", "sku_id"], kind="mergesort"
    ).reset_index(drop=True)

    pab_long = (
        pab.stack()
        .rename("pab")
        .reset_index()
        .rename(columns={"level_0": "sku_id", "level_1": "loja_id", "level_2": "semana"})
    )
    pab_long = pab_long.sort_values(["sku_id", "loja_id", "semana"]).reset_index(drop=True)

    lote_total = int(round(float(lote_nac.sum())))
    reposicao = int(plano_ondas.reposicao_total)
    pab_nacional_final = int(round(float(plano_ondas.pab_nacional[horizonte - 1].sum())))
    corte_inicio = calendario.inicio_corte(data_lancamento, L).isoformat()
    liberacao = calendario.data_liberacao(
        data_lancamento, L, cfg.folga_liberacao_semanas
    ).isoformat()

    metricas: dict[str, object] = {
        "lote": lote_total,
        "demanda_26_semanas": int(round(float(plano_ondas.demanda.to_numpy().sum()))),
        "demanda_0_15": int(round(float(d26[list(range(16))].to_numpy().sum()))),
        "ondas": {str(k): v for k, v in plano_ondas.totais_por_onda.items()},
        "reposicao": reposicao,
        "producao": lote_total + reposicao,
        "ops": int(len(necessidades)),
        "L": L,
        "L_minimo": int(L_min),
        "semanas_corte": [int(s) for s in semanas_corte],
        "semanas_saida": [int(s) for s in semanas_saida],
        "inicio_corte": corte_inicio,
        "liberacao": liberacao,
        "capacidade_setor_min_sem": {
            str(k): int(round(float(v))) for k, v in modelo.capacidade.items()
        },
        "min_por_par": {str(k): round(float(v), 4) for k, v in modelo.min_por_par.items()},
        "carga_lote_min": {str(k): round(float(v), 1) for k, v in carga_lote.items()},
        "picos": avaliacao["picos"],
        "alertas": avaliacao["alertas"],
        "utilizacao_media_pct": avaliacao["utilizacao_media_pct"],
        "pab_nacional_final": pab_nacional_final,
        "pab_nacional_semana": {
            str(w): int(round(float(plano_ondas.pab_nacional[w].sum())))
            for w in (0, 3, horizonte - 1)
        },
        "rede": kpis,
        "site": {
            "fracao_site": cfg.fracao_site,
            "pico_cd": fluxo.pico_cd,
            "pico_cd_semana": fluxo.pico_cd_semana,
            "pab_site_final": fluxo.pab_site_final,
            "expedicoes": {
                str(linha.loja_id): {
                    "data": str(linha.data_expedicao),
                    "semana": int(linha.semana),
                }
                for linha in expedicoes.itertuples(index=False)
            },
        },
        "sinais": sinais.resumo,
        "backtest": ancora,
    }

    return PlanoMps(
        seed=seed,
        colecao_alvo_id=dados.colecao_alvo_id,
        cenario=cenario,
        horizonte_semanas=horizonte,
        parametros=cfg.para_json() | {"dados_origem": dados.origem},
        metricas=metricas,
        linhas=linhas,
        carga=carga.drop(columns=["utilizacao_bruta_pct"]),
        necessidades=necessidades,
        pab_loja=pab_long,
        sinais=sinais.por_loja,
    )


def executar_completo(
    seed: int = SEED_PADRAO,
    colecao_alvo: int | None = None,
    cenarios: tuple[str, ...] = (CENARIO_BASE, CENARIO_MAIS10),
    cfg: MpsParams = PARAMETROS_PADRAO,
    banco: Path | None = BANCO_PADRAO,
    saida: Path | None = Path("data/gerado"),
    lote_csv: Path | None = LOTE_PADRAO,
    com_backtest: bool = True,
) -> list[ResultadoMps]:
    """Fluxo do CLI: plano por cenário, persistência e CSVs."""
    dados = carregar_dados(seed, colecao_alvo, banco=banco, lote_csv=lote_csv)
    resultados: list[ResultadoMps] = []
    for cenario in cenarios:
        plano = executar_plano(seed, dados.colecao_alvo_id, cenario, cfg, dados=dados)
        if not com_backtest:
            plano.metricas.pop("backtest", None)
        plano_id = gravar_plano(banco, plano) if banco is not None else None
        if saida is not None:
            exportar_csvs(saida, plano)
        resultados.append(ResultadoMps(plano=plano, plano_id=plano_id))
    return resultados


def _resumo(resultados: list[ResultadoMps]) -> dict[str, object]:
    resumo: dict[str, object] = {}
    for resultado in resultados:
        metricas = resultado.plano.metricas
        resumo[resultado.plano.cenario] = {
            "plano_id": resultado.plano_id,
            "lote": metricas["lote"],
            "ondas": metricas["ondas"],
            "reposicao": metricas["reposicao"],
            "producao": metricas["producao"],
            "ops": metricas["ops"],
            "L": metricas["L"],
            "alertas": metricas["alertas"],
            "pico_montagem_pct": metricas["picos"][nivelamento.SETOR_GARGALO]["utilizacao_pct"],
            "d7_pct": metricas["rede"]["d7_pct"],
            "ruptura": metricas["rede"]["ruptura_sku_loja_semana"],
            "pab_final": metricas["rede"]["pab_final_total"],
            "ancora_erro": metricas.get("backtest", {}).get("erro_relativo"),
        }
    return resumo


def main() -> None:
    parser = argparse.ArgumentParser(description="MPS e abastecimento da rede — Amethyst")
    parser.add_argument("--seed", type=int, default=SEED_PADRAO)
    parser.add_argument("--colecao-alvo", type=int, default=None)
    parser.add_argument(
        "--cenario",
        default=f"{CENARIO_BASE},{CENARIO_MAIS10}",
        help="cenários separados por vírgula",
    )
    parser.add_argument("--L", type=int, default=PARAMETROS_PADRAO.L, help="nível de produção")
    parser.add_argument("--banco", type=Path, default=BANCO_PADRAO)
    parser.add_argument("--saida", type=Path, default=Path("data/gerado"))
    parser.add_argument("--lote-csv", type=Path, default=LOTE_PADRAO)
    parser.add_argument(
        "--regerar-base",
        action="store_true",
        help="regenera a base local (carregar_base) antes de gravar o plano",
    )
    args = parser.parse_args()

    if args.regerar_base or not args.banco.exists():
        carregar_base(args.banco, args.seed)

    cfg = MpsParams(seed=args.seed, colecao_alvo=args.colecao_alvo, L=args.L)
    cenarios = tuple(c.strip() for c in args.cenario.split(",") if c.strip())
    resultados = executar_completo(
        seed=args.seed,
        colecao_alvo=args.colecao_alvo,
        cenarios=cenarios,
        cfg=cfg,
        banco=args.banco,
        saida=args.saida,
        lote_csv=args.lote_csv,
    )
    print(json.dumps(_resumo(resultados), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
