"""Talão híbrido: talão-capa da OP + etiquetas de bundle por tamanho.

Decisões validadas em 23/12/2026 (docs/03-estudo-equipamentos-taloes.md):

- A OP é a unidade de planejamento; o bundle é a unidade de movimentação e de
  leitura.
- Segregação rígida por tamanho: um bundle nunca mistura tamanhos.
- Tamanho inicial do bundle: até 6 pares em couro/bota e até 12 pares nas
  categorias simples (sapatilha, sandália, rasteira, mule, mocassim etc.).
- QR do talão-capa: ``AMT|OP|<op_token>|<versao>``.
- QR da etiqueta de bundle: ``AMT|BLD|<bundle_token>|<versao>``.
"""

from __future__ import annotations

from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict, Field

# Categorias que usam o bundle menor (couro/bota). Demais categorias usam 12.
CATEGORIAS_BUNDLE_6 = frozenset({"botas", "botas e coturnos"})
BUNDLE_PADRAO_COURO_BOTA = 6
BUNDLE_PADRAO_SIMPLES = 12
TAMANHOS_PADRAO_EXPERIMENTO = (2, 6, 12, 20)


class BundlePlanejado(BaseModel):
    """Um bundle (lote de transferência) de uma OP: um tamanho, até N pares."""

    model_config = ConfigDict(frozen=True)

    op_id: str
    tamanho: int
    quantidade: int = Field(gt=0)
    sequencia: int = Field(ge=1)


def tamanho_bundle_por_categoria(categoria: str) -> int:
    """Tamanho inicial do bundle conforme a categoria (premissa validada)."""
    normalizada = categoria.strip().lower()
    if normalizada in CATEGORIAS_BUNDLE_6 or normalizada.startswith("bota"):
        return BUNDLE_PADRAO_COURO_BOTA
    return BUNDLE_PADRAO_SIMPLES


def planejar_bundles(
    op_id: str,
    grade: Mapping[int, int],
    tamanho_bundle: int,
) -> list[BundlePlanejado]:
    """Divide a grade da OP em bundles por tamanho, cada um com até N pares.

    - Um bundle nunca mistura tamanhos.
    - Cada tamanho é fatiado em pedaços de até ``tamanho_bundle`` pares; o último
      pedaço fica com o resto (ex.: 20 pares de tamanho 35 com N=6 → 6, 6, 6, 2).
    - A soma das quantidades dos bundles é igual à soma da grade.
    - Tamanhos são processados em ordem crescente; a sequência é 1..k.
    """
    if tamanho_bundle <= 0:
        raise ValueError("tamanho_bundle deve ser > 0")
    bundles: list[BundlePlanejado] = []
    sequencia = 0
    for tamanho in sorted(grade):
        quantidade = grade[tamanho]
        if quantidade < 0:
            raise ValueError(f"quantidade negativa para o tamanho {tamanho}")
        if quantidade == 0:
            continue
        restante = quantidade
        while restante > 0:
            pedaco = min(tamanho_bundle, restante)
            sequencia += 1
            bundles.append(
                BundlePlanejado(
                    op_id=op_id,
                    tamanho=tamanho,
                    quantidade=pedaco,
                    sequencia=sequencia,
                )
            )
            restante -= pedaco
    return bundles


def payload_qr_op(op_token: str, versao: int) -> str:
    """Payload do QR-mestre do talão-capa (identidade imutável + versão)."""
    if not op_token or "|" in op_token:
        raise ValueError("op_token inválido")
    if versao < 1:
        raise ValueError("versao deve ser >= 1")
    return f"AMT|OP|{op_token}|{versao}"


def payload_qr_bundle(bundle_token: str, versao: int) -> str:
    """Payload do QR da etiqueta de bundle (identidade imutável + versão)."""
    if not bundle_token or "|" in bundle_token:
        raise ValueError("bundle_token inválido")
    if versao < 1:
        raise ValueError("versao deve ser >= 1")
    return f"AMT|BLD|{bundle_token}|{versao}"


def ler_payload_qr(payload: str) -> tuple[str, str, int] | None:
    """Interpreta o payload de QR.

    Retorna ``(tipo, token, versao)`` com ``tipo`` em {"OP", "BLD"}, ou ``None``
    para payload inválido. Não valida se o token existe no banco.
    """
    partes = payload.split("|")
    if len(partes) != 4 or partes[0] != "AMT" or partes[1] not in {"OP", "BLD"}:
        return None
    token, versao_texto = partes[2], partes[3]
    if not token or "|" in token:
        return None
    try:
        versao = int(versao_texto)
    except ValueError:
        return None
    if versao < 1:
        return None
    return partes[1], token, versao
