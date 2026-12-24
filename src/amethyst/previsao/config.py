"""Parâmetros do modelo de previsão de coleções (docs/08, §4–6).

Todos os defaults são os valores documentados na metodologia; qualquer override
é registrado na ``parametros_json`` da rodada (auditoria).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

CENARIO_BASE = "base"
CENARIO_MAIS10 = "+10"


@dataclass(frozen=True)
class ParametrosPrevisao:
    """Parâmetros do método (similaridade, curva, escala e abertura)."""

    # --- similaridade (§4.3) ---
    top_k: int = 20
    sigma_preco: float = 0.25
    a_material_igual: float = 1.0
    a_material_diferente: float = 0.0
    a_salto_igual: float = 1.0
    a_salto_diferente: float = 0.5
    a_cor_igual: float = 1.0
    a_cor_diferente: float = 0.5
    a_solado_igual: float = 1.0
    a_solado_diferente: float = 0.5
    a_linha_igual: float = 1.0
    a_linha_diferente: float = 0.75
    decaimento_ano: float = 0.95
    n_min_analogos: int = 5
    penalidade_estacao: float = 0.5
    penalidade_material: float = 0.5
    escore_relativo_min: float = 0.25

    # --- série e abertura (§4.4–6.3) ---
    n_semanas: int = 16
    fracao_site: float = 0.0
    cenario_adicional: float = 0.10
    semanas_lote: int = 4
    dias_necessidade: int = 7
    # --- escala (§4.5) ---
    # T* = α·média ponderada dos análogos + (1−α)·mediana do estrato (categoria ×
    # estação → categoria → global, a mesma do B1). α = 1,0 recupera a fórmula
    # original do doc 08.
    # Grade LOCO determinística (sem RNG) para recalibrar α — α × métricas:
    #   α     mape_sku  wmape_nac  viés_nac  viés_loja_max  wmape_cat
    #   0,00    34,37%     23,88%    −22,40%        26,47%     29,41%
    #   0,25    35,92%     18,63%    −18,24%        19,65%     24,97%
    #   0,50    38,95%     13,69%    −13,32%        14,23%     22,22%
    #   0,75    42,75%     10,30%     −7,93%         8,75%     20,51%
    #   1,00    47,37%      9,10%     −2,64%        12,17%     20,95%
    # Restrições da escolha: WMAPE nacional ≤ 9,1%, |viés nacional| ≤ 10% e
    # |viés por loja| ≤ 15%. Só α = 1,0 as satisfaz (o WMAPE cresce monotonicamente
    # ao deslocar massa para a mediana do estrato); nenhum α da grade reduz o MAPE
    # por SKU abaixo do B1 (32,52%). Default mantido em 1,0 até decisão do gestor.
    alpha_escala: float = 1.0
    # opção do §4.5 desligada na v1 (elasticidade de preço)
    elasticidade_preco: float = 0.0

    def para_json(self) -> dict[str, object]:
        """Representação serializável (``parametros_json`` da rodada)."""
        return asdict(self)


PARAMETROS_PADRAO = ParametrosPrevisao()
