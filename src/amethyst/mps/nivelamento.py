"""Nivelamento do lote, carga × capacidade e alertas (§3.5–3.6, §4).

Modelo de capacidade (v1): ``recursos_do_setor × min_por_semana_recurso``.
Minutos por par e fixo por OP são **ponderados pelo mix de categoria da demanda
de 26 semanas** (docs/10 §4.1), o que reproduz a tabela medida do doc.

Carga de uma semana = ``pares entrando em corte × min/par + OPs × fixo/OP``.
O lote entra em corte nas semanas ``−(L+3)..−4`` e cada onda na semana ``w0 − 1``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from amethyst.mps.config import MpsParams

SETOR_GARGALO = "Montagem"
SEMANAS_UTEIS = 5


@dataclass(frozen=True)
class ModeloCarga:
    """Capacidade, minutos por par e fixo por OP, por setor."""

    capacidade: pd.Series  # setor -> min/sem
    min_por_par: pd.Series  # setor -> min/par ponderado pelo mix
    fixo_por_op: pd.Series  # setor -> min/OP
    mix_categoria: pd.Series  # categoria -> participação na demanda

    @property
    def setores(self) -> list[str]:
        return list(self.capacidade.index)

    def com_reserva(self, reserva: float) -> pd.Series:
        """Capacidade líquida da reserva MTO."""
        return self.capacidade * (1.0 - float(reserva))


def modelo_de_carga(
    demanda: pd.DataFrame,
    sku_categoria: pd.DataFrame,
    tempos: pd.DataFrame,
    recursos: pd.DataFrame,
    min_por_semana_recurso: int = 4800,
) -> ModeloCarga:
    """Monta o modelo de carga ponderado pelo mix de categoria da demanda."""
    total_categoria = (
        demanda.sum(axis=1)
        .groupby(sku_categoria.set_index("sku_id")["categoria"])
        .sum()
        .sort_index()
        .astype(float)
    )
    if float(total_categoria.sum()) <= 0:
        raise ValueError("demanda vazia: não é possível ponderar o mix de categoria")
    mix = total_categoria / float(total_categoria.sum())

    min_par = tempos.pivot_table(
        index="categoria", columns="setor", values="minutos_por_par", aggfunc="first"
    )
    fixo = tempos.groupby("setor")["tempo_fixo_min"].first()
    setores = [s for s in fixo.index if s in min_par.columns]
    ponderado = pd.Series(
        {
            setor: float((min_par[setor].reindex(mix.index).fillna(0.0) * mix).sum())
            for setor in setores
        }
    )
    capacidade = (
        recursos.set_index("setor")["recursos"].astype(float) * float(min_por_semana_recurso)
    ).reindex(setores)
    return ModeloCarga(
        capacidade=capacidade.astype(float),
        min_por_par=ponderado.astype(float),
        fixo_por_op=fixo.reindex(setores).astype(float),
        mix_categoria=mix,
    )


def carga_minutos(pares: float, ops: float, modelo: ModeloCarga) -> pd.Series:
    """Minutos por setor para ``pares`` em corte e ``ops`` ordens."""
    return (modelo.min_por_par * float(pares)) + (modelo.fixo_por_op * float(ops))


def L_minimo(carga_lote_montagem: float, capacidade_montagem: float, reserva: float) -> int:
    """Nível de produção mínimo viável: ``ceil(carga / (cap × (1−reserva)))``."""
    disponivel = float(capacidade_montagem) * (1.0 - float(reserva))
    if disponivel <= 0:
        raise ValueError("capacidade com reserva deve ser positiva")
    return max(1, int(np.ceil(float(carga_lote_montagem) / disponivel)))


def dividir_por_semanas(
    quantidades: pd.Series, semanas: list[int], chaves: list[str] | None = None
) -> pd.DataFrame:
    """Divide cada quantidade igualmente entre as ``semanas`` (maiores restos).

    Usado no lote (SKU ou SKU × loja → L semanas de corte). Conserva a soma por
    chave exatamente. O resto de cada chave gira pela posição dela (``i % len``),
    de modo que os pares excedentes se distribuam pelas semanas e o pico de carga
    não se concentre artificialmente na primeira semana.
    """
    if not semanas:
        raise ValueError("informe as semanas")
    linhas: list[dict[str, object]] = []
    n = len(semanas)
    for posicao, (chave, quantidade) in enumerate(quantidades.items()):
        total = int(quantidade)
        base = total // n
        resto = total - base * n
        parte = np.full(n, base, dtype="int64")
        deslocamento = posicao % n
        for k in range(resto):
            parte[(deslocamento + k) % n] += 1
        chave_tuple = chave if isinstance(chave, tuple) else (chave,)
        for semana, qtd in zip(semanas, parte, strict=True):
            linha: dict[str, object] = {}
            for nome, valor in zip(chaves or ["sku_id"], chave_tuple, strict=False):
                linha[nome] = int(valor)
            linha["semana"] = int(semana)
            linha["quantidade"] = int(qtd)
            linhas.append(linha)
    return pd.DataFrame(linhas)


def entradas_de_producao(
    lote_por_sku: pd.Series,
    ondas: pd.DataFrame,
    L: int,
    semanas_corte: list[int],
) -> pd.DataFrame:
    """Pares e OPs entrando em corte por semana (lote nivelado + ondas)."""
    lote = dividir_por_semanas(lote_por_sku, semanas_corte)
    lote = lote.groupby("semana", as_index=False)["quantidade"].sum()
    lote["ops"] = len(lote_por_sku) / float(len(semanas_corte))
    ondas = (
        ondas.groupby("semana_entrada", as_index=False)
        .agg(quantidade=("quantidade", "sum"), ops=("sku_id", "count"))
        .rename(columns={"semana_entrada": "semana"})
        if not ondas.empty
        else pd.DataFrame(columns=["semana", "quantidade", "ops"])
    )
    tabela = pd.concat([lote, ondas], ignore_index=True)
    return (
        tabela.groupby("semana", as_index=False)[["quantidade", "ops"]]
        .sum()
        .sort_values("semana")
        .reset_index(drop=True)
    )


def carga_semanal(
    entradas: pd.DataFrame,
    modelo: ModeloCarga,
    cfg: MpsParams,
) -> pd.DataFrame:
    """Carga semanal por setor (min), capacidade e utilização (§3.6).

    ``minutos_capacidade`` é a capacidade **com** reserva MTO e
    ``utilizacao_pct`` a razão carga / capacidade com reserva (a referência do
    alerta de 90%). A situação s/ reserva fica em ``utilizacao_bruta_pct``.
    """
    semanas = sorted(int(s) for s in entradas["semana"].unique())
    linhas: list[dict[str, object]] = []
    liquida = modelo.com_reserva(cfg.reserva_mto_frac)
    for semana in semanas:
        linha = entradas.loc[entradas["semana"] == semana].iloc[0]
        minutos = carga_minutos(linha["quantidade"], linha["ops"], modelo)
        for setor in modelo.setores:
            carregado = float(minutos[setor])
            capacidade = float(modelo.capacidade[setor])
            liquida_setor = float(liquida[setor])
            utilizacao = 100.0 * carregado / liquida_setor if liquida_setor > 0 else 0.0
            linhas.append(
                {
                    "setor": setor,
                    "semana": semana,
                    "minutos_capacidade": int(round(liquida_setor)),
                    "minutos_carregados": carregado,
                    "utilizacao_pct": utilizacao,
                    "utilizacao_bruta_pct": 100.0 * carregado / capacidade,
                    "status": "alerta" if utilizacao > 100.0 * cfg.alerta_util else "ok",
                }
            )
    return pd.DataFrame(linhas)


def avaliar_carga(carga: pd.DataFrame, modelo: ModeloCarga, cfg: MpsParams) -> dict[str, object]:
    """Picos, utilização média e alertas do plano (§4.2, §6.1)."""
    picos: dict[str, dict[str, object]] = {}
    alertas: list[dict[str, object]] = []
    for setor, grupo in carga.groupby("setor", sort=True):
        pico = grupo.loc[grupo["utilizacao_pct"].idxmax()]
        picos[str(setor)] = {
            "semana": int(pico["semana"]),
            "minutos": round(float(pico["minutos_carregados"]), 1),
            "utilizacao_pct": round(float(pico["utilizacao_pct"]), 1),
            "utilizacao_bruta_pct": round(float(pico["utilizacao_bruta_pct"]), 1),
        }
        if float(pico["utilizacao_pct"]) > 100.0 * cfg.alerta_util:
            alertas.append(
                {
                    "setor": str(setor),
                    "semana": int(pico["semana"]),
                    "utilizacao_pct": round(float(pico["utilizacao_pct"]), 1),
                }
            )
    # Utilização média das semanas 0..25 (semanas sem carga contam zero).
    media: dict[str, float] = {}
    for setor, grupo in carga.groupby("setor", sort=True):
        minutos = float(grupo.loc[grupo["semana"] >= 0, "minutos_carregados"].sum())
        media[str(setor)] = round(
            100.0 * minutos / (float(modelo.capacidade[setor]) * cfg.horizonte_semanas), 1
        )
    return {
        "picos": picos,
        "alertas": sorted(alertas, key=lambda a: (str(a["setor"]), int(a["semana"]))),
        "utilizacao_media_pct": media,
    }


def marcar_alertas(carga: pd.DataFrame, avaliacao: dict[str, object]) -> pd.DataFrame:
    """Marca ``status = alerta`` só na semana de pico dos setores em alerta (§3.6)."""
    carga = carga.copy()
    carga["status"] = "ok"
    for alerta in avaliacao["alertas"]:
        filtro = (carga["setor"] == alerta["setor"]) & (carga["semana"] == alerta["semana"])
        carga.loc[filtro, "status"] = "alerta"
    return carga
