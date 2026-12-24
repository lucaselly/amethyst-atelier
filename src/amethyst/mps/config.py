"""Parâmetros do MPS e do abastecimento da rede (docs/10 §8.1, decisões §9).

Todos os defaults são os valores da metodologia (docs/10) e das decisões do dono
do produto de 24/12/2026; qualquer override é registrado no ``parametros_json``
do plano (auditoria).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from amethyst.dados.cadastros import SEED_PADRAO

CENARIO_BASE = "base"
CENARIO_MAIS10 = "+10"

PISO_NEXP = "N_exp"
PISO_NSEG = "N_seg"
CAUDA_PLANA = "plana"
CAUDA_MEIA_VIDA = "meia_vida_4"


@dataclass(frozen=True)
class MpsParams:
    """Parâmetros do plano mestre (ondas, nivelamento, carga e site)."""

    seed: int = SEED_PADRAO
    colecao_alvo: int | None = None  # None = primeira coleção não histórica
    cenario: str = CENARIO_BASE
    horizonte_semanas: int = 26
    # --- reposição (§3.4) ---
    ondas: tuple[int, ...] = (4, 8, 12, 16, 20, 24)
    cobertura_alvo_semanas: int = 4  # janela coberta por cada onda
    piso: str = PISO_NEXP  # regra A (v1); "N_seg" = regra B (rejeitada, §9.3)
    # --- carga e nivelamento (§3.5–3.6) ---
    reserva_mto_frac: float = 0.10
    alerta_util: float = 0.90
    min_por_semana_recurso: int = 4800  # 16 h-op./dia × 5 dias úteis
    L: int | None = 8  # decisão do dono do produto (§9.2); None = calcular (§3.5)
    folga_liberacao_semanas: int = 1  # liberação precede o corte (§9.2)
    # --- demanda e canais (§3.2, §3.8) ---
    cauda_16_25: str = CAUDA_PLANA  # "meia_vida_4" = sensibilidade
    meia_vida_cauda: float = 4.0
    fracao_site: float = 0.0
    dias_necessidade: int = 7  # D-7

    def para_json(self) -> dict[str, object]:
        """Representação serializável (``parametros_json`` do plano)."""
        return asdict(self)


PARAMETROS_PADRAO = MpsParams()
