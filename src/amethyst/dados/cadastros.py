"""Gerador dos cadastros sintéticos: coleções, referências, SKUs, variantes e rede.

Tudo é fictício e determinístico para uma dada seed (docs/00-especificacao.md,
seções 2 e 3). Os nomes de modelos e clientes são inventados.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date

SEED_PADRAO = 20270101

CATEGORIAS: tuple[str, ...] = (
    "sapatilhas",
    "scarpins",
    "sandálias",
    "rasteiras e papetes",
    "mules e clogs",
    "mocassins e loafers",
    "botas e coturnos",
)
MATERIAIS: tuple[str, ...] = ("couro liso", "camurça", "couro envernizado")

# Cores fictícias da paleta (nome exibido, código curto para o SKU).
CORES: tuple[tuple[str, str], ...] = (
    ("preto", "PRE"),
    ("café", "CAF"),
    ("caramelo", "CAR"),
    ("vinho", "VIN"),
    ("nude", "NUD"),
    ("off-white", "OFF"),
    ("ametista", "AME"),
    ("oliva", "OLI"),
    ("bordo", "BOR"),
    ("marrom", "MAR"),
)

SALTOS: tuple[str, ...] = ("baixo", "médio", "alto", "bloco", "anel", "sem salto")
SOLADOS: tuple[str, ...] = ("couro", "borracha", "TPU", "EVA", "madeira")

NOMES_MODELO: tuple[str, ...] = (
    "Aurora",
    "Bela",
    "Clara",
    "Diana",
    "Eva",
    "Flora",
    "Gaia",
    "Helena",
    "Íris",
    "Júlia",
    "Luna",
    "Marina",
    "Nina",
    "Olívia",
    "Pérola",
    "Quíria",
    "Rosa",
    "Sofia",
    "Tânia",
    "Úrsula",
    "Vera",
    "Wanda",
    "Yara",
    "Zara",
)

GRADE_NOME = "Grade feminina 33–40"
CURVA_TAMANHOS: tuple[tuple[int, float], ...] = (
    (33, 0.06),
    (34, 0.12),
    (35, 0.17),
    (36, 0.18),
    (37, 0.16),
    (38, 0.14),
    (39, 0.10),
    (40, 0.07),
)

# Praça, UF, cidade, lead time CD → loja em dias úteis (seção 3 da especificação).
LOJAS: tuple[dict[str, object], ...] = (
    {"codigo": "LRS", "nome": "Loja RS", "cidade": "Porto Alegre", "uf": "RS", "lt": 1},
    {"codigo": "LPR", "nome": "Loja PR", "cidade": "Curitiba", "uf": "PR", "lt": 2},
    {"codigo": "LSP", "nome": "Loja SP", "cidade": "São Paulo", "uf": "SP", "lt": 2},
    {"codigo": "LRJ", "nome": "Loja RJ", "cidade": "Rio de Janeiro", "uf": "RJ", "lt": 3},
    {"codigo": "LCE", "nome": "Loja CE", "cidade": "Fortaleza", "uf": "CE", "lt": 4},
)


def _faixa_preco(categoria: str) -> tuple[float, float]:
    """Faixa de preço fictícia (R$) por categoria."""
    if categoria in {"botas e coturnos", "mocassins e loafers"}:
        return (690.0, 1290.0)
    if categoria in {"scarpins", "mules e clogs"}:
        return (590.0, 990.0)
    if categoria in {"sandálias", "rasteiras e papetes"}:
        return (390.0, 790.0)
    return (349.0, 649.0)  # sapatilhas


def gerar_grades() -> dict[str, list[dict[str, object]]]:
    """Tabelas de grade de tamanho (uma grade base 33–40)."""
    grades = [
        {
            "id": 1,
            "nome": GRADE_NOME,
            "descricao": "Grade base feminina; curva de referência ajustável por loja/categoria",
            "ativo": True,
        }
    ]
    itens = [
        {"id": i + 1, "grade_id": 1, "tamanho": tamanho, "participacao": participacao}
        for i, (tamanho, participacao) in enumerate(CURVA_TAMANHOS)
    ]
    return {"grades_tamanho": grades, "grade_tamanho_itens": itens}


def gerar_rede() -> dict[str, list[dict[str, object]]]:
    """Lojas, locais de estoque e o CD/fábrica em Ivoti/RS."""
    lojas = [
        {
            "id": i + 1,
            "codigo": loja["codigo"],
            "nome": loja["nome"],
            "cidade": loja["cidade"],
            "uf": loja["uf"],
            "lead_time_cd_dias_uteis": loja["lt"],
            "ativa": True,
        }
        for i, loja in enumerate(LOJAS)
    ]
    locais = [
        {
            "id": 1,
            "tipo": "cd",
            "loja_id": None,
            "nome": "CD/Fábrica Ivoti/RS",
            "ativo": True,
        }
    ]
    for i, loja in enumerate(lojas):
        locais.append(
            {
                "id": i + 2,
                "tipo": "loja",
                "loja_id": loja["id"],
                "nome": loja["nome"],
                "ativo": True,
            }
        )
    return {"lojas": lojas, "locais_estoque": locais}


def _codigo_barras_ficticio(rng: random.Random) -> str:
    """EAN-13 fictício (prefixo 789 + dígitos aleatórios + dígito verificador)."""
    base = "789" + "".join(str(rng.randint(0, 9)) for _ in range(9))
    soma = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(base))
    verificador = (10 - soma % 10) % 10
    return base + str(verificador)


def _colecoes_padrao() -> list[dict[str, object]]:
    """8 coleções históricas + a coleção alvo (Verão 2027)."""
    colecoes: list[dict[str, object]] = []
    id_ = 0
    for ano in range(2023, 2027):
        for estacao in ("Verão", "Inverno"):
            id_ += 1
            if estacao == "Verão":
                lancamento = date(ano - 1, 9, 1)
            else:
                lancamento = date(ano, 3, 1)
            colecoes.append(
                {
                    "id": id_,
                    "nome": f"{estacao} {ano}",
                    "estacao": estacao,
                    "data_lancamento": lancamento,
                    "eh_historica": True,
                    "status": "fechada",
                }
            )
    colecoes.append(
        {
            "id": id_ + 1,
            "nome": "Verão 2027",
            "estacao": "Verão",
            "data_lancamento": date(2026, 9, 1),
            "eh_historica": False,
            "status": "planejada",
        }
    )
    return colecoes


@dataclass(frozen=True)
class Cadastros:
    """Saída do gerador de cadastros (tabelas como listas de dicionários)."""

    seed: int
    colecoes: list[dict[str, object]] = field(default_factory=list)
    referencias: list[dict[str, object]] = field(default_factory=list)
    skus: list[dict[str, object]] = field(default_factory=list)
    variantes: list[dict[str, object]] = field(default_factory=list)
    grades_tamanho: list[dict[str, object]] = field(default_factory=list)
    grade_tamanho_itens: list[dict[str, object]] = field(default_factory=list)
    lojas: list[dict[str, object]] = field(default_factory=list)
    locais_estoque: list[dict[str, object]] = field(default_factory=list)


def gerar_cadastros(seed: int = SEED_PADRAO) -> Cadastros:
    """Gera a base cadastral determinística para a seed informada."""
    rng = random.Random(seed)
    colecoes = _colecoes_padrao()
    grades = gerar_grades()
    rede = gerar_rede()

    referencias: list[dict[str, object]] = []
    skus: list[dict[str, object]] = []
    variantes: list[dict[str, object]] = []
    ref_seq = 0
    sku_seq = 0
    var_seq = 0
    nomes = list(NOMES_MODELO)

    for colecao in colecoes:
        if colecao["eh_historica"]:
            n_refs = rng.randint(12, 16)
        else:
            n_refs = rng.randint(170, 200)  # ~700 SKUs ativos na colecao atual
        for _ in range(n_refs):
            ref_seq += 1
            categoria = rng.choice(CATEGORIAS)
            material = rng.choice(MATERIAIS)
            if nomes:
                nome_modelo = nomes.pop(rng.randrange(len(nomes)))
            else:
                nome_modelo = f"Série {ref_seq}"
            preco_min, preco_max = _faixa_preco(categoria)
            preco = round(rng.uniform(preco_min, preco_max) / 10) * 10 - 0.90
            referencia = {
                "id": ref_seq,
                "codigo": f"REF-{ref_seq:04d}",
                "nome": f"{categoria.capitalize()} {nome_modelo}",
                "categoria": categoria,
                "linha": f"L{rng.randint(1, 4)}",
                "material_principal": material,
                "tipo_salto": rng.choice(SALTOS),
                "solado": rng.choice(SOLADOS),
                "preco": preco,
                "colecao_id": colecao["id"],
                "grade_id": 1,
                "data_lancamento": colecao["data_lancamento"],
                "ativo": True,
            }
            referencias.append(referencia)

            n_cores = rng.choices([2, 3, 4], weights=[50, 35, 15], k=1)[0]
            cores = rng.sample(CORES, n_cores)
            tem_estoque_loja = bool(colecao["eh_historica"]) or rng.random() < 0.8
            for cor_nome, cor_cod in cores:
                sku_seq += 1
                sku = {
                    "id": sku_seq,
                    "referencia_id": ref_seq,
                    "codigo_sku": f"REF-{ref_seq:04d}-{cor_cod}",
                    "cor": cor_nome,
                    "material_acabamento": material,
                    "ativo": True,
                }
                skus.append(sku)
                for tamanho, _participacao in CURVA_TAMANHOS:
                    var_seq += 1
                    variantes.append(
                        {
                            "id": var_seq,
                            "sku_id": sku_seq,
                            "tamanho": tamanho,
                            "codigo_barras": _codigo_barras_ficticio(rng),
                            "tem_estoque_loja": tem_estoque_loja,
                        }
                    )

    return Cadastros(
        seed=seed,
        colecoes=colecoes,
        referencias=referencias,
        skus=skus,
        variantes=variantes,
        grades_tamanho=grades["grades_tamanho"],
        grade_tamanho_itens=grades["grade_tamanho_itens"],
        lojas=rede["lojas"],
        locais_estoque=rede["locais_estoque"],
    )
