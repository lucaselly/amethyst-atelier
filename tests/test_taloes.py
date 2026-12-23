import pytest

from amethyst.taloes import (
    ler_payload_qr,
    payload_qr_bundle,
    payload_qr_op,
    planejar_bundles,
    tamanho_bundle_por_categoria,
)

GRADE_BOTA_20 = {33: 2, 34: 4, 35: 5, 36: 4, 37: 3, 38: 2}


def test_exemplo_do_estudo_20_pares_bota_preta() -> None:
    """Caso validado: grade 33:2/34:4/35:5/36:4/37:3/38:2 → 6 bundles com N=6."""
    bundles = planejar_bundles("OP-001", GRADE_BOTA_20, tamanho_bundle=6)
    assert [(b.tamanho, b.quantidade) for b in bundles] == [
        (33, 2),
        (34, 4),
        (35, 5),
        (36, 4),
        (37, 3),
        (38, 2),
    ]
    assert sum(b.quantidade for b in bundles) == 20
    assert [b.sequencia for b in bundles] == [1, 2, 3, 4, 5, 6]


def test_mesmo_tamanho_20_pares_com_n6_vira_6_6_6_2() -> None:
    bundles = planejar_bundles("OP-002", {35: 20}, tamanho_bundle=6)
    assert [b.quantidade for b in bundles] == [6, 6, 6, 2]
    assert {b.tamanho for b in bundles} == {35}


def test_nunca_mistura_tamanhos_e_respeita_soma() -> None:
    grade = {33: 7, 34: 13, 35: 1}
    for n in (2, 6, 12, 20):
        bundles = planejar_bundles("OP-003", grade, tamanho_bundle=n)
        assert all(b.quantidade <= n for b in bundles)
        assert sum(b.quantidade for b in bundles) == sum(grade.values())
        for tam, qtd in grade.items():
            assert sum(b.quantidade for b in bundles if b.tamanho == tam) == qtd
        # ordem crescente de tamanho e sequência contínua
        assert [b.tamanho for b in bundles] == sorted(b.tamanho for b in bundles)
        assert [b.sequencia for b in bundles] == list(range(1, len(bundles) + 1))


def test_grade_vazia_e_tamanho_zero() -> None:
    assert planejar_bundles("OP-004", {}, tamanho_bundle=6) == []
    assert planejar_bundles("OP-005", {33: 0, 34: 3}, tamanho_bundle=6)[0].tamanho == 34
    with pytest.raises(ValueError):
        planejar_bundles("OP-006", {33: 1}, tamanho_bundle=0)
    with pytest.raises(ValueError):
        planejar_bundles("OP-007", {33: -1}, tamanho_bundle=6)


def test_tamanho_bundle_por_categoria() -> None:
    assert tamanho_bundle_por_categoria("botas e coturnos") == 6
    assert tamanho_bundle_por_categoria("Bota") == 6
    assert tamanho_bundle_por_categoria("botas") == 6
    assert tamanho_bundle_por_categoria("sapatilhas") == 12
    assert tamanho_bundle_por_categoria("sandálias") == 12
    assert tamanho_bundle_por_categoria("mules e clogs") == 12


def test_payloads_e_leitura_de_qr() -> None:
    assert payload_qr_op("op-abc123", 1) == "AMT|OP|op-abc123|1"
    assert payload_qr_bundle("bnd-xyz", 2) == "AMT|BLD|bnd-xyz|2"
    assert ler_payload_qr("AMT|OP|op-abc123|1") == ("OP", "op-abc123", 1)
    assert ler_payload_qr("AMT|BLD|bnd-xyz|2") == ("BLD", "bnd-xyz", 2)


@pytest.mark.parametrize(
    "payload",
    [
        "",
        "AMT|OP|token",
        "XXX|OP|token|1",
        "AMT|OP||1",
        "AMT|OP|token|0",
        "AMT|OP|token|abc",
        "AMT|OUTRO|token|1",
        "AMT|OP|token|1|extra",
    ],
)
def test_payload_invalido_retorna_none(payload: str) -> None:
    assert ler_payload_qr(payload) is None


def test_payload_rejeita_token_vazio_ou_com_pipe() -> None:
    with pytest.raises(ValueError):
        payload_qr_op("", 1)
    with pytest.raises(ValueError):
        payload_qr_op("a|b", 1)
    with pytest.raises(ValueError):
        payload_qr_bundle("x", 0)
