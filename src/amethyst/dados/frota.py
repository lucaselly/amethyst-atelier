"""Frota de equipamentos por setor (base sintética validada em 23/12/2026).

Fonte: docs/03-estudo-equipamentos-taloes.md, seção 3. Quantidades e capacidades
são parâmetros fictícios e calibráveis; a Costura é o gargalo por desenho e o
Corte tem folga de capacidade na operação normal.
"""

from __future__ import annotations

from dataclasses import dataclass, field

SETORES: tuple[str, ...] = (
    "Corte",
    "Costura",
    "Pré-montagem",
    "Montagem",
    "Acabamento",
    "Embalagem/Expedição",
)
SETOR_GARGALO = "Costura"


@dataclass(frozen=True)
class Equipamento:
    """Tipo de equipamento da frota (agrupa unidades físicas do mesmo tipo)."""

    codigo: str
    nome: str
    setor: str
    quantidade: int
    capacidade_min_pares_h: float
    capacidade_max_pares_h: float
    uso: str
    atributos: dict[str, object] = field(default_factory=dict)

    @property
    def capacidade_media_pares_h(self) -> float:
        return (self.capacidade_min_pares_h + self.capacidade_max_pares_h) / 2


FROTA: tuple[Equipamento, ...] = (
    # --- Corte -----------------------------------------------------------------
    Equipamento(
        codigo="CNC",
        nome="CNC de corte de couro (mesa, faca oscilante, nesting)",
        setor="Corte",
        quantidade=2,
        capacidade_min_pares_h=45,
        capacidade_max_pares_h=60,
        uso="Cortar cabedal, forro e palmilha por encaixe digital",
        atributos={
            "setup_troca_material_min": (15, 20),
            "setup_troca_programa_min": (3, 5),
            "usa_faca_fisica": False,
            "aceita_referencia_diferente": True,
        },
    ),
    Equipamento(
        codigo="BAL",
        nome="Balancim (prensa de corte por faca, braço oscilante/hidráulica)",
        setor="Corte",
        quantidade=2,
        capacidade_min_pares_h=30,
        capacidade_max_pares_h=40,
        uso="Cortar peças menores: tiras, forros, contraforte, solas, componentes",
        atributos={
            "setup_troca_material_min": (10, 15),
            "setup_troca_faca_min": (5, 10),
            "usa_faca_fisica": True,
            "aceita_referencia_diferente": True,
        },
    ),
    Equipamento(
        codigo="SKV",
        nome="Máquina de chanfro/desbaste (skiving)",
        setor="Corte",
        quantidade=2,
        capacidade_min_pares_h=25,
        capacidade_max_pares_h=35,
        uso="Afinar bordas de couro antes da costura",
        atributos={"setup_troca_material_min": (5, 10)},
    ),
    Equipamento(
        codigo="CONF",
        nome="Mesa de conferência e classificação de peças",
        setor="Corte",
        quantidade=2,
        capacidade_min_pares_h=30,
        capacidade_max_pares_h=40,
        uso="Conferir tamanho, qualidade e separar por lote",
    ),
    # --- Costura (gargalo) -----------------------------------------------------
    Equipamento(
        codigo="RETA",
        nome="Reta plana (lockstitch)",
        setor="Costura",
        quantidade=6,
        capacidade_min_pares_h=20,
        capacidade_max_pares_h=25,
        uso="Pesponto de forro, união de componentes planos",
    ),
    Equipamento(
        codigo="POST1",
        nome="Pós-leito 1 agulha",
        setor="Costura",
        quantidade=6,
        capacidade_min_pares_h=18,
        capacidade_max_pares_h=24,
        uso="Costura de cabedal em superfícies curvas/estruturadas",
    ),
    Equipamento(
        codigo="POST2",
        nome="Pós-leito 2 agulhas",
        setor="Costura",
        quantidade=2,
        capacidade_min_pares_h=15,
        capacidade_max_pares_h=20,
        uso="Pesponto duplo, enfeites e reforços",
    ),
    Equipamento(
        codigo="ZIG",
        nome="Zigue-zague",
        setor="Costura",
        quantidade=2,
        capacidade_min_pares_h=18,
        capacidade_max_pares_h=22,
        uso="União elástica/acabamento de bordas",
    ),
    Equipamento(
        codigo="OVER",
        nome="Interloque/coladeira",
        setor="Costura",
        quantidade=2,
        capacidade_min_pares_h=20,
        capacidade_max_pares_h=25,
        uso="Forros e partes que exigem sobreposição de borda",
    ),
    Equipamento(
        codigo="APOIO",
        nome="Mesa de apoio manual (costura)",
        setor="Costura",
        quantidade=2,
        capacidade_min_pares_h=25,
        capacidade_max_pares_h=30,
        uso="Marcar, colar, revisar",
    ),
    # --- Pré-montagem ----------------------------------------------------------
    Equipamento(
        codigo="COLA",
        nome="Estação de colagem de contraforte/biqueira",
        setor="Pré-montagem",
        quantidade=2,
        capacidade_min_pares_h=40,
        capacidade_max_pares_h=60,
        uso="Reforços e preparação do cabedal",
    ),
    Equipamento(
        codigo="FORNO_PRE",
        nome="Forno de ativação de adesivo (pré-montagem)",
        setor="Pré-montagem",
        quantidade=1,
        capacidade_min_pares_h=60,
        capacidade_max_pares_h=80,
        uso="Ativação térmica antes da montagem",
    ),
    Equipamento(
        codigo="REB",
        nome="Máquina de lixar/escovar bordas (rebarbadeira)",
        setor="Pré-montagem",
        quantidade=2,
        capacidade_min_pares_h=35,
        capacidade_max_pares_h=50,
        uso="Regularizar bordas e preparar aderência",
    ),
    Equipamento(
        codigo="PREP",
        nome="Mesa de preparação manual",
        setor="Pré-montagem",
        quantidade=2,
        capacidade_min_pares_h=35,
        capacidade_max_pares_h=45,
        uso="Vincar, revisar, posicionar peças",
    ),
    # --- Montagem --------------------------------------------------------------
    Equipamento(
        codigo="BIQ",
        nome="Máquina de montagem de biqueira (toe lasting)",
        setor="Montagem",
        quantidade=1,
        capacidade_min_pares_h=55,
        capacidade_max_pares_h=75,
        uso="Puxar e fixar cabedal na forma",
    ),
    Equipamento(
        codigo="CALC",
        nome="Máquina de montagem de calcanhar/laterais (heel/side lasting)",
        setor="Montagem",
        quantidade=1,
        capacidade_min_pares_h=55,
        capacidade_max_pares_h=75,
        uso="Fixar calcanhar e laterais",
    ),
    Equipamento(
        codigo="PRENSA",
        nome="Prensa de solado (hidráulica)",
        setor="Montagem",
        quantidade=2,
        capacidade_min_pares_h=50,
        capacidade_max_pares_h=70,
        uso="Colar e prensar solado",
    ),
    Equipamento(
        codigo="FORNO_MON",
        nome="Forno de ativação (montagem)",
        setor="Montagem",
        quantidade=1,
        capacidade_min_pares_h=60,
        capacidade_max_pares_h=80,
        uso="Ativar adesivo",
    ),
    Equipamento(
        codigo="RESF",
        nome="Túnel de resfriamento",
        setor="Montagem",
        quantidade=1,
        capacidade_min_pares_h=60,
        capacidade_max_pares_h=80,
        uso="Estabilizar a colagem",
    ),
    Equipamento(
        codigo="PALM",
        nome="Mesa de colocação de palmilha/apoio",
        setor="Montagem",
        quantidade=2,
        capacidade_min_pares_h=50,
        capacidade_max_pares_h=60,
        uso="Apoio manual",
    ),
    # --- Acabamento ------------------------------------------------------------
    Equipamento(
        codigo="POL",
        nome="Estação de lixamento e polimento de solas/bordas",
        setor="Acabamento",
        quantidade=2,
        capacidade_min_pares_h=40,
        capacidade_max_pares_h=55,
        uso="Acabamento mecânico",
    ),
    Equipamento(
        codigo="ESCOVA",
        nome="Máquina de escovação/limpeza",
        setor="Acabamento",
        quantidade=1,
        capacidade_min_pares_h=60,
        capacidade_max_pares_h=80,
        uso="Limpeza final",
    ),
    Equipamento(
        codigo="SPRAY",
        nome="Cabine de acabamento/spray",
        setor="Acabamento",
        quantidade=1,
        capacidade_min_pares_h=45,
        capacidade_max_pares_h=60,
        uso="Correções de cor e proteção",
    ),
    Equipamento(
        codigo="INS",
        nome="Mesa de controle visual",
        setor="Acabamento",
        quantidade=2,
        capacidade_min_pares_h=50,
        capacidade_max_pares_h=65,
        uso="Inspeção e pequenos reparos",
    ),
    # --- Embalagem/Expedição ---------------------------------------------------
    Equipamento(
        codigo="EMB",
        nome="Bancada de embalagem",
        setor="Embalagem/Expedição",
        quantidade=2,
        capacidade_min_pares_h=60,
        capacidade_max_pares_h=80,
        uso="Caixa, papel, etiqueta, lacre",
    ),
    Equipamento(
        codigo="EST",
        nome="Esteira de conferência e pesagem",
        setor="Embalagem/Expedição",
        quantidade=1,
        capacidade_min_pares_h=70,
        capacidade_max_pares_h=90,
        uso="Conferir OP/pedido e códigos",
    ),
    Equipamento(
        codigo="EXP",
        nome="Estação de expedição/coleta",
        setor="Embalagem/Expedição",
        quantidade=1,
        capacidade_min_pares_h=80,
        capacidade_max_pares_h=100,
        uso="Consolidar caixas, gerar romaneio e liberar coleta",
    ),
)


def equipamentos_do_setor(setor: str) -> list[Equipamento]:
    return [e for e in FROTA if e.setor == setor]


def recursos_produtivos() -> list[dict[str, object]]:
    """Unidades físicas (ex.: CNC-01, CNC-02, BAL-01) a partir dos tipos da frota."""
    recursos: list[dict[str, object]] = []
    for equip in FROTA:
        largura = max(2, len(str(equip.quantidade)))
        for i in range(1, equip.quantidade + 1):
            recursos.append(
                {
                    "codigo": f"{equip.codigo}-{i:0{largura}d}",
                    "equipamento_codigo": equip.codigo,
                    "setor": equip.setor,
                }
            )
    return recursos
