from amethyst.dados.frota import (
    FROTA,
    SETOR_GARGALO,
    SETORES,
    equipamentos_do_setor,
    recursos_produtivos,
)


def test_setores_na_ordem_do_fluxo() -> None:
    assert SETORES == (
        "Corte",
        "Costura",
        "Pré-montagem",
        "Montagem",
        "Acabamento",
        "Embalagem/Expedição",
    )
    assert SETOR_GARGALO == "Costura"


def test_toda_frota_pertence_a_um_setor_conhecido() -> None:
    assert all(e.setor in SETORES for e in FROTA)
    assert {e.setor for e in FROTA} == set(SETORES)


def test_corte_validado_tem_2_cncs_e_2_balancins() -> None:
    corte = {e.codigo: e for e in equipamentos_do_setor("Corte")}
    assert corte["CNC"].quantidade == 2
    assert corte["BAL"].quantidade == 2
    assert corte["CNC"].atributos["usa_faca_fisica"] is False
    assert corte["BAL"].atributos["usa_faca_fisica"] is True
    # custos de setup relativos: programa no CNC < faca no balancim < material
    assert corte["CNC"].atributos["setup_troca_programa_min"] == (3, 5)
    assert corte["BAL"].atributos["setup_troca_faca_min"] == (5, 10)


def test_costura_e_o_gargalo_com_18_maquinas() -> None:
    costura = equipamentos_do_setor("Costura")
    maquinas = [e for e in costura if e.codigo != "APOIO"]
    assert sum(e.quantidade for e in maquinas) == 18  # 6+6+2+2+2
    assert sum(e.quantidade for e in costura) == 20  # + 2 mesas de apoio manual
    # 18 máquinas × 16h × 60 min × 0,78 ≈ 13.500 min-máquina/dia
    minutos_maquina = sum(e.quantidade for e in maquinas) * 16 * 60 * 0.78
    assert 13_000 <= minutos_maquina <= 14_000


def test_recursos_produtivos_unicos_e_com_codigo_legivel() -> None:
    recursos = recursos_produtivos()
    codigos = [r["codigo"] for r in recursos]
    assert len(codigos) == len(set(codigos))
    assert {"CNC-01", "CNC-02", "BAL-01", "BAL-02"} <= set(codigos)
    total_unidades = sum(e.quantidade for e in FROTA)
    assert len(recursos) == total_unidades
