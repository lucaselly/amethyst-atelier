from datetime import date

from amethyst.dados.cadastros import (
    CATEGORIAS,
    CURVA_TAMANHOS,
    GRADE_NOME,
    SEED_PADRAO,
    gerar_cadastros,
)


def test_deterministico_para_a_mesma_seed() -> None:
    a = gerar_cadastros(SEED_PADRAO)
    b = gerar_cadastros(SEED_PADRAO)
    assert a == b
    c = gerar_cadastros(SEED_PADRAO + 1)
    assert a.referencias != c.referencias


def test_colecoes_8_historicas_e_1_alvo() -> None:
    cad = gerar_cadastros()
    assert len(cad.colecoes) == 9
    historicas = [c for c in cad.colecoes if c["eh_historica"]]
    assert len(historicas) == 8
    alvo = [c for c in cad.colecoes if not c["eh_historica"]]
    assert len(alvo) == 1
    assert alvo[0]["nome"] == "Verão 2027"
    assert alvo[0]["data_lancamento"] == date(2026, 9, 1)


def test_referencias_por_colecao_e_categorias_validas() -> None:
    cad = gerar_cadastros()
    historicas_ids = {c["id"] for c in cad.colecoes if c["eh_historica"]}
    por_colecao: dict[int, int] = {}
    for ref in cad.referencias:
        por_colecao[ref["colecao_id"]] = por_colecao.get(ref["colecao_id"], 0) + 1
        assert ref["categoria"] in CATEGORIAS
    assert len(por_colecao) == 9
    for cid, n in por_colecao.items():
        if cid in historicas_ids:
            assert 12 <= n <= 16
        else:
            assert 170 <= n <= 200


def test_skus_2_a_4_cores_por_referencia_e_codigos_unicos() -> None:
    cad = gerar_cadastros()
    cores_por_ref: dict[int, int] = {}
    cores_por_ref_vistas: dict[int, set[str]] = {}
    for sku in cad.skus:
        cores_por_ref[sku["referencia_id"]] = cores_por_ref.get(sku["referencia_id"], 0) + 1
        cores_por_ref_vistas.setdefault(sku["referencia_id"], set()).add(sku["cor"])
    assert all(2 <= n <= 4 for n in cores_por_ref.values())
    # em uma mesma referência, as cores não se repetem
    assert all(len(v) == cores_por_ref[k] for k, v in cores_por_ref_vistas.items())
    codigos = [s["codigo_sku"] for s in cad.skus]
    assert len(codigos) == len(set(codigos))
    # faixa de SKUs das coleções históricas coerente com a especificação (~200-300)
    ids_hist = {c["id"] for c in cad.colecoes if c["eh_historica"]}
    refs_hist = {r["id"] for r in cad.referencias if r["colecao_id"] in ids_hist}
    skus_hist = sum(1 for s in cad.skus if s["referencia_id"] in refs_hist)
    assert 200 <= skus_hist <= 320


def test_variantes_por_gradiente_33_a_40_e_ean13_valido() -> None:
    cad = gerar_cadastros()
    assert len(cad.grades_tamanho) == 1
    assert cad.grades_tamanho[0]["nome"] == GRADE_NOME
    itens = cad.grade_tamanho_itens
    assert [i["tamanho"] for i in itens] == [t for t, _ in CURVA_TAMANHOS]
    assert abs(sum(i["participacao"] for i in itens) - 1.0) < 1e-9

    assert len(cad.variantes) == len(cad.skus) * 8
    for v in cad.variantes:
        assert 33 <= v["tamanho"] <= 40
        ean = v["codigo_barras"]
        assert len(ean) == 13 and ean.isdigit() and ean.startswith("789")
        soma = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(ean[:12]))
        assert (10 - soma % 10) % 10 == int(ean[12])
    assert len({v["codigo_barras"] for v in cad.variantes}) == len(cad.variantes)


def test_rede_5_lojas_mais_cd_ivoti() -> None:
    cad = gerar_cadastros()
    assert len(cad.lojas) == 5
    assert [(loja["uf"], loja["lead_time_cd_dias_uteis"]) for loja in cad.lojas] == [
        ("RS", 1),
        ("PR", 2),
        ("SP", 2),
        ("RJ", 3),
        ("CE", 4),
    ]
    assert len(cad.locais_estoque) == 6
    cd = cad.locais_estoque[0]
    assert cd["tipo"] == "cd"
    assert cd["nome"] == "CD/Fábrica Ivoti/RS"
    assert {loc["tipo"] for loc in cad.locais_estoque[1:]} == {"loja"}
