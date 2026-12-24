"""Backtest (LOCO + walk-forward estrito), baselines B1/B2 e métricas (docs/08, §4.8 e §5)."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from amethyst.previsao import similaridade
from amethyst.previsao.abertura import abrir_previsao, mix_lojas
from amethyst.previsao.config import ParametrosPrevisao
from amethyst.previsao.curva import curva_ponderada, curvas_por_sku, parametros_curva
from amethyst.previsao.dados import DadosPrevisao, serie_nacional, totais_por_sku
from amethyst.previsao.escala import escala_blend, escala_total, matriz_nacional, serie_do_sku

PROTOCOLO_LOCO = "loco"
PROTOCOLO_WALK_FORWARD = "walk_forward"
MINIMO_ESTRATO = 3

# Critérios de aceite do §5.3.
MELHORIA_MINIMA_WMAPE = 0.95
LIMITE_VIES_NACIONAL = 0.10
LIMITE_VIES_LOJA = 0.15


@dataclass(frozen=True)
class Previsao:
    """Previsão de uma coleção: nacional (sku × semana) e aberta por loja."""

    nacional: pd.DataFrame
    loja: pd.DataFrame
    auditoria: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class Treino:
    """Visão de treino reutilizada pelos três previsores (método, B1 e B2)."""

    candidatos: pd.DataFrame
    serie: pd.DataFrame
    curvas: pd.DataFrame
    totais: pd.Series
    mix: pd.Series


def _treino(
    dados: DadosPrevisao,
    colecao_treino: list[int],
    estacao: str,
    cfg: ParametrosPrevisao,
) -> Treino:
    atributos = dados.atributos(colecao_treino)
    serie = serie_nacional(dados.demanda_de(colecao_treino), cfg.n_semanas)
    candidatos = atributos[atributos["sku_id"].isin(serie.index)].reset_index(drop=True)
    serie = serie.loc[candidatos["sku_id"]]
    estacoes = dados.colecoes.set_index("colecao_id")["estacao"]
    mesmo_estacao = [c for c in colecao_treino if estacoes.get(c) == estacao]
    demanda_mix = dados.demanda_de(mesmo_estacao or colecao_treino)
    mix = mix_lojas(demanda_mix, sorted(int(loja) for loja in dados.lojas["loja_id"]))
    return Treino(
        candidatos=candidatos,
        serie=serie,
        curvas=curvas_por_sku(serie),
        totais=totais_por_sku(serie),
        mix=mix,
    )


def _abrir(
    previsoes: dict[int, np.ndarray], treino: Treino, cfg: ParametrosPrevisao
) -> tuple[pd.DataFrame, pd.DataFrame]:
    nacional = matriz_nacional(previsoes, cfg)
    if cfg.fracao_site > 0:
        nacional = nacional * (1.0 - cfg.fracao_site)
    loja = abrir_previsao(nacional, treino.mix, cfg)
    return nacional, loja


def prever_metodo(
    dados: DadosPrevisao,
    colecao_alvo: int,
    colecao_treino: list[int],
    cfg: ParametrosPrevisao,
) -> Previsao:
    """Método principal: análogos Top-K ponderados + curva + escala + abertura."""
    alvos = dados.atributos([colecao_alvo])
    estacao = str(alvos["estacao"].iloc[0])
    treino = _treino(dados, colecao_treino, estacao, cfg)
    analogos = similaridade.selecionar_para_todos(alvos, treino.candidatos, cfg)

    previsoes: dict[int, np.ndarray] = {}
    fallbacks: dict[str, int] = {}
    pesos_por_sku: dict[int, float] = {}
    for _, alvo in alvos.iterrows():
        sku = int(alvo["sku_id"])
        selecionados, nivel = analogos[sku]
        fallbacks[nivel] = fallbacks.get(nivel, 0) + 1
        skus = [int(s) for s in selecionados["sku_id"]]
        pesos = selecionados["peso"].to_numpy(dtype=float)
        curva = curva_ponderada(treino.curvas, skus, pesos)
        totais_analogos = treino.totais.reindex(skus).to_numpy(dtype=float)
        if cfg.alpha_escala == 1.0:
            total = escala_total(pesos, totais_analogos)
        else:
            skus_estrato = [int(s) for s in _estrato(treino.candidatos, alvo)["sku_id"]]
            totais_estrato = treino.totais.reindex(
                [s for s in skus_estrato if s in treino.totais.index]
            ).to_numpy(dtype=float)
            mediana = (
                float(np.median(totais_estrato))
                if len(totais_estrato)
                else escala_total(pesos, totais_analogos)
            )
            total = escala_blend(pesos, totais_analogos, mediana, cfg.alpha_escala)
        pesos_por_sku[sku] = total
        previsoes[sku] = serie_do_sku(total, curva, cfg)

    nacional, loja = _abrir(previsoes, treino, cfg)
    agregada = nacional.sum(axis=0)
    curva_agregada = agregada / agregada.sum() if agregada.sum() > 0 else agregada
    auditoria = {
        "metodo": "analogos_topk",
        "fallbacks": fallbacks,
        "curva_agregada": parametros_curva(curva_agregada.to_numpy(dtype=float)),
        "mix_lojas": {int(k): round(float(v), 6) for k, v in treino.mix.items()},
        "total_previsto": float(agregada.sum()),
        "escala_skus": len(pesos_por_sku),
    }
    return Previsao(nacional=nacional, loja=loja, auditoria=auditoria)


def _estrato(candidatos: pd.DataFrame, alvo: pd.Series) -> pd.DataFrame:
    """Estrato com fallback: categoria × estação → categoria → global (§4.8)."""
    por_estacao = candidatos[
        (candidatos["categoria"] == alvo["categoria"]) & (candidatos["estacao"] == alvo["estacao"])
    ]
    if len(por_estacao) >= MINIMO_ESTRATO:
        return por_estacao
    por_categoria = candidatos[candidatos["categoria"] == alvo["categoria"]]
    if len(por_categoria) >= MINIMO_ESTRATO:
        return por_categoria
    return candidatos


def prever_b1(
    dados: DadosPrevisao,
    colecao_alvo: int,
    colecao_treino: list[int],
    cfg: ParametrosPrevisao,
) -> Previsao:
    """B1 — perfil médio do estrato e mediana dos totais por SKU do estrato."""
    alvos = dados.atributos([colecao_alvo])
    estacao = str(alvos["estacao"].iloc[0])
    treino = _treino(dados, colecao_treino, estacao, cfg)
    previsoes: dict[int, np.ndarray] = {}
    for _, alvo in alvos.iterrows():
        estrato = _estrato(treino.candidatos, alvo)
        skus = [int(s) for s in estrato["sku_id"] if int(s) in treino.curvas.index]
        curva = curva_ponderada(treino.curvas, skus, np.ones(len(skus)))
        escala = float(np.median(treino.totais.reindex(skus).to_numpy(dtype=float)))
        previsoes[int(alvo["sku_id"])] = serie_do_sku(escala, curva, cfg)
    nacional, loja = _abrir(previsoes, treino, cfg)
    return Previsao(
        nacional=nacional,
        loja=loja,
        auditoria={"metodo": "b1_estrato", "total_previsto": float(nacional.sum().sum())},
    )


def prever_b2(
    dados: DadosPrevisao,
    colecao_alvo: int,
    colecao_treino: list[int],
    cfg: ParametrosPrevisao,
) -> Previsao:
    """B2 — clone ingênuo do análogo único (mesma categoria/estação/cor, preço próximo)."""
    alvos = dados.atributos([colecao_alvo])
    estacao = str(alvos["estacao"].iloc[0])
    treino = _treino(dados, colecao_treino, estacao, cfg)
    previsoes: dict[int, np.ndarray] = {}
    for _, alvo in alvos.iterrows():
        candidatos = treino.candidatos[treino.candidatos["categoria"] == alvo["categoria"]]
        mesmo_estacao = candidatos[candidatos["estacao"] == alvo["estacao"]]
        if not mesmo_estacao.empty:
            candidatos = mesmo_estacao
        mesma_cor = candidatos[candidatos["cor"] == alvo["cor"]]
        if not mesma_cor.empty:
            candidatos = mesma_cor
        distancias = (candidatos["preco"].astype(float) - float(alvo["preco"])).abs()
        ordem = pd.DataFrame(
            {"sku_id": candidatos["sku_id"].to_numpy(), "dist": distancias.to_numpy()}
        ).sort_values(["dist", "sku_id"], kind="mergesort")
        sku = int(ordem["sku_id"].iloc[0])
        serie = treino.serie.loc[sku].to_numpy(dtype="int64")[: cfg.n_semanas]
        previsoes[int(alvo["sku_id"])] = serie
    nacional, loja = _abrir(previsoes, treino, cfg)
    return Previsao(
        nacional=nacional,
        loja=loja,
        auditoria={"metodo": "b2_clone", "total_previsto": float(nacional.sum().sum())},
    )


# ---------------------------------------------------------------- métricas


def wmape(previsto: pd.Series, real: pd.Series) -> float:
    """``Σ|q̂ − q| / Σ q`` sobre as chaves comuns."""
    chaves = previsto.index.union(real.index)
    p = previsto.reindex(chaves, fill_value=0).astype(float)
    r = real.reindex(chaves, fill_value=0).astype(float)
    denominador = float(r.sum())
    if denominador <= 0:
        return 0.0 if float(p.abs().sum()) == 0 else float("inf")
    return float((p - r).abs().sum() / denominador)


def vies(previsto: pd.Series, real: pd.Series) -> float:
    """``(Σ q̂ − Σ q) / Σ q`` nas chaves comuns."""
    chaves = previsto.index.union(real.index)
    p = float(previsto.reindex(chaves, fill_value=0).astype(float).sum())
    r = float(real.reindex(chaves, fill_value=0).astype(float).sum())
    return 0.0 if r <= 0 else (p - r) / r


def mape_por_sku(nacional_prev: pd.DataFrame, nacional_real: pd.DataFrame) -> float:
    """Média do erro relativo por SKU no total de 16 semanas."""
    chaves = nacional_prev.index.intersection(nacional_real.index)
    p = nacional_prev.loc[chaves].sum(axis=1).astype(float)
    r = nacional_real.loc[chaves].sum(axis=1).astype(float)
    validos = r[r > 0]
    if validos.empty:
        return 0.0
    return float(((p.loc[validos.index] - validos).abs() / validos).mean())


def _por_categoria_mais_semana(nacional: pd.DataFrame, categorias: pd.Series) -> pd.Series:
    tabela = nacional.copy()
    tabela["categoria"] = categorias.reindex(tabela.index).to_numpy()
    longa = tabela.melt(id_vars="categoria", var_name="semana_relativa", value_name="quantidade")
    return longa.groupby(["categoria", "semana_relativa"])["quantidade"].sum().sort_index()


def _por_loja_mais_semana(loja: pd.DataFrame) -> pd.Series:
    if loja.empty:
        return pd.Series(dtype=float)
    return loja.groupby(["loja_id", "semana_relativa"])["quantidade_prevista"].sum().sort_index()


def _vies_por_loja(prev_loja: pd.DataFrame, real_loja: pd.DataFrame) -> dict[int, float]:
    """Viés ``(Σ q̂ − Σ q)/Σ q`` por loja (soma de 16 semanas)."""
    previsto = prev_loja.groupby("loja_id")["quantidade_prevista"].sum()
    real = real_loja.groupby("loja_id")["quantidade_prevista"].sum()
    resultado: dict[int, float] = {}
    for loja in sorted(int(v) for v in real.index):
        denominador = float(real.get(loja, 0))
        numerador = float(previsto.get(loja, 0)) - denominador
        resultado[loja] = numerador / denominador if denominador > 0 else 0.0
    return resultado


def avaliar(
    prev: Previsao,
    real_nacional: pd.DataFrame,
    real_loja: pd.DataFrame,
    categorias: pd.Series,
) -> dict[str, object]:
    """Métricas do §5.2 para um previsor em uma dobra."""
    nacional = _por_categoria_mais_semana(prev.nacional, categorias)
    nacional_real = _por_categoria_mais_semana(real_nacional, categorias)
    vies_loja = _vies_por_loja(prev.loja, real_loja)
    return {
        "wmape_nacional": wmape(prev.nacional.sum(axis=0), real_nacional.sum(axis=0)),
        "wmape_categoria": wmape(nacional, nacional_real),
        "wmape_loja": wmape(_por_loja_mais_semana(prev.loja), _por_loja_mais_semana(real_loja)),
        "mape_sku": mape_por_sku(prev.nacional, real_nacional),
        "vies_nacional": vies(prev.nacional.sum(axis=0), real_nacional.sum(axis=0)),
        "vies_loja": vies_loja,
        "vies_loja_max": max(abs(v) for v in vies_loja.values()) if vies_loja else 0.0,
    }


# ---------------------------------------------------------------- dobras


def dobras_loco(dados: DadosPrevisao) -> list[tuple[int, list[int]]]:
    """8 dobras ``(colecao_teste, colecoes_treino)`` deixando uma coleção de fora."""
    historicas = dados.colecoes_historicas()
    return [(teste, [c for c in historicas if c != teste]) for teste in historicas]


def dobras_walk_forward(dados: DadosPrevisao) -> list[tuple[int, list[int]]]:
    """Dobras estritas: treino somente com coleções anteriores (sem vazamento)."""
    colecoes = dados.colecoes[dados.colecoes["eh_historica"]].copy()
    colecoes["data_lancamento"] = pd.to_datetime(colecoes["data_lancamento"])
    ordenadas = [
        int(c) for c in colecoes.sort_values(["data_lancamento", "colecao_id"])["colecao_id"]
    ]
    return [(ordenadas[i], ordenadas[:i]) for i in range(1, len(ordenadas)) if ordenadas[:i]]


def real_da_colecao(
    dados: DadosPrevisao, colecao_id: int, cfg: ParametrosPrevisao
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Séries reais (nacional e por loja) da coleção de teste."""
    demanda = dados.demanda_de([colecao_id])
    nacional = serie_nacional(demanda, cfg.n_semanas)
    loja = demanda.rename(columns={"quantidade": "quantidade_prevista"})[
        ["sku_id", "loja_id", "semana_relativa", "quantidade_prevista"]
    ].reset_index(drop=True)
    return nacional, loja


def rodar_dobra(
    dados: DadosPrevisao,
    colecao_teste: int,
    colecao_treino: list[int],
    cfg: ParametrosPrevisao,
) -> dict[str, object]:
    """Executa os três previsores em uma dobra e devolve as métricas."""
    real_nacional, real_loja = real_da_colecao(dados, colecao_teste, cfg)
    categorias = dados.skus.set_index("sku_id")["categoria"]
    metodos = {
        "metodo": prever_metodo,
        "b1": prever_b1,
        "b2": prever_b2,
    }
    resultado: dict[str, object] = {
        "colecao_teste_id": colecao_teste,
        "colecoes_treino": list(colecao_treino),
        "metricas": {},
        "nacional_real": real_nacional,
    }
    for nome, previsor in metodos.items():
        previsao = previsor(dados, colecao_teste, colecao_treino, cfg)
        resultado["metricas"][nome] = avaliar(previsao, real_nacional, real_loja, categorias)
        if nome == "metodo":
            resultado["nacional_prevista"] = previsao.nacional
    return resultado


def media_metricas(dobras: list[dict[str, object]]) -> dict[str, dict[str, float]]:
    """Média das dobras por método (viés por loja agregado loja a loja)."""
    metodos = list(dobras[0]["metricas"]) if dobras else []
    media: dict[str, dict[str, float]] = {}
    for metodo in metodos:
        pontos = [dobra["metricas"][metodo] for dobra in dobras]
        agregado: dict[str, float] = {}
        for chave in ("wmape_nacional", "wmape_categoria", "wmape_loja", "mape_sku"):
            agregado[chave] = float(np.mean([p[chave] for p in pontos]))
        agregado["vies_nacional"] = float(np.mean([p["vies_nacional"] for p in pontos]))
        lojas = sorted(pontos[0]["vies_loja"])
        loja_media = {
            int(loja): float(np.mean([p["vies_loja"][loja] for p in pontos])) for loja in lojas
        }
        agregado["vies_loja"] = loja_media
        agregado["vies_loja_max"] = max(abs(v) for v in loja_media.values())
        media[metodo] = agregado
    return media


def avaliar_criterios(media: dict[str, dict[str, float]]) -> dict[str, object]:
    """Critérios 1–5 do §5.3 sobre a média das dobras LOCO."""
    metodo, b1, b2 = media["metodo"], media["b1"], media["b2"]
    criterios = {
        "wmape_vs_b1": {
            "valor": metodo["wmape_nacional"] / b1["wmape_nacional"],
            "limite": MELHORIA_MINIMA_WMAPE,
        },
        "wmape_vs_b2": {
            "valor": metodo["wmape_nacional"] / b2["wmape_nacional"],
            "limite": MELHORIA_MINIMA_WMAPE,
        },
        "vies_nacional": {
            "valor": abs(metodo["vies_nacional"]),
            "limite": LIMITE_VIES_NACIONAL,
        },
        "vies_loja": {
            "valor": metodo["vies_loja_max"],
            "limite": LIMITE_VIES_LOJA,
        },
        "wmape_categoria_vs_b1": {
            "valor": metodo["wmape_categoria"],
            "limite": b1["wmape_categoria"],
        },
        "mape_sku_vs_b1": {
            "valor": metodo["mape_sku"],
            "limite": b1["mape_sku"],
        },
    }
    for criterio in criterios.values():
        criterio["ok"] = bool(criterio["valor"] <= criterio["limite"])
    return {
        "criterios": criterios,
        "aceite": all(criterio["ok"] for criterio in criterios.values()),
    }


def rodar_backtest(
    dados: DadosPrevisao,
    cfg: ParametrosPrevisao,
    protocolo: str = PROTOCOLO_LOCO,
) -> dict[str, object]:
    """Executa o protocolo pedido e aplica os critérios de aceite."""
    if protocolo == PROTOCOLO_LOCO:
        dobras = dobras_loco(dados)
    elif protocolo == PROTOCOLO_WALK_FORWARD:
        dobras = dobras_walk_forward(dados)
    else:
        raise ValueError(f"protocolo desconhecido: {protocolo!r}")
    resultados = [rodar_dobra(dados, teste, treino, cfg) for teste, treino in dobras]
    media = media_metricas(resultados)
    avaliacao = avaliar_criterios(media)
    return {
        "protocolo": protocolo,
        "seed": dados.seed,
        "origem": dados.origem,
        "parametros": cfg.para_json(),
        "dobras": resultados,
        "media": media,
        "criterios": avaliacao["criterios"],
        "aceite": avaliacao["aceite"],
    }


def comparar_sanity(
    total_previsto: float, total_real: float, banda: float = 0.15
) -> dict[str, object]:
    """Âncora de sanidade do §5.4 (não é critério de aceite)."""
    if total_real <= 0:
        return {"previsto": total_previsto, "real": total_real, "desvio": None, "ok": False}
    desvio = (total_previsto - total_real) / total_real
    return {
        "previsto": round(float(total_previsto), 1),
        "real": round(float(total_real), 1),
        "desvio": round(float(desvio), 4),
        "banda": banda,
        "ok": bool(abs(desvio) <= banda),
    }


def tabela_backtest(resultado: dict[str, object]) -> pd.DataFrame:
    """Série nacional prevista × real das dobras LOCO (auditoria ``previsao_backtest``)."""
    linhas: list[pd.DataFrame] = []
    for dobra in resultado["dobras"]:
        previsto = dobra["nacional_prevista"].rename_axis(index="sku_id", columns="semana_relativa")
        real = dobra["nacional_real"].rename_axis(index="sku_id", columns="semana_relativa")
        tabela = (
            previsto.stack()
            .rename("quantidade_prevista")
            .reset_index()
            .merge(
                real.stack().rename("quantidade_real").reset_index(),
                on=["sku_id", "semana_relativa"],
                how="outer",
            )
            .fillna(0)
        )
        tabela["colecao_teste_id"] = int(dobra["colecao_teste_id"])
        linhas.append(tabela)
    colunas = [
        "colecao_teste_id",
        "sku_id",
        "semana_relativa",
        "quantidade_prevista",
        "quantidade_real",
    ]
    return pd.concat(linhas, ignore_index=True)[colunas]


def relatorio_markdown(resultado: dict[str, object]) -> str:
    """Relatório do backtest em Markdown (auditoria da rodada)."""
    linhas = [
        f"# Backtest de previsão — {resultado['protocolo']} (seed {resultado['seed']})",
        "",
        "| Método | WMAPE nacional | WMAPE categoria | WMAPE loja | MAPE SKU | Viés nacional |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for metodo, valores in resultado["media"].items():
        linhas.append(
            f"| {metodo} | {valores['wmape_nacional']:.2%} | "
            f"{valores['wmape_categoria']:.2%} | {valores['wmape_loja']:.2%} | "
            f"{valores['mape_sku']:.2%} | {valores['vies_nacional']:+.2%} |"
        )
    linhas += [
        "",
        "## Viés por loja (média das dobras)",
        "",
        "| Método | Loja | Viés |",
        "|---|---|---:|",
    ]
    for metodo, valores in resultado["media"].items():
        for loja, valor in valores["vies_loja"].items():
            linhas.append(f"| {metodo} | {loja} | {valor:+.2%} |")
    linhas += [
        "",
        "## Critérios de aceite (§5.3)",
        "",
        "| Critério | Valor | Limite | OK |",
        "|---|---:|---:|:---:|",
    ]
    for nome, criterio in resultado["criterios"].items():
        ok = "sim" if criterio["ok"] else "**não**"
        linhas.append(f"| {nome} | {criterio['valor']:.4f} | {criterio['limite']:.4f} | {ok} |")
    linhas += ["", f"Aceite final: **{'sim' if resultado['aceite'] else 'não'}**.", ""]
    return "\n".join(linhas)
