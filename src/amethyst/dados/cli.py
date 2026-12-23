"""CLI simples para exportar os cadastros sintéticos em CSV.

Uso:
    python -m amethyst.dados.cli --destino data/gerado [--seed 20270101]
"""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict
from pathlib import Path

from amethyst.dados.cadastros import SEED_PADRAO, gerar_cadastros
from amethyst.dados.frota import FROTA, recursos_produtivos


def _escrever_csv(caminho: Path, linhas: list[dict[str, object]]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if not linhas:
        caminho.write_text("", encoding="utf-8")
        return
    campos = list(linhas[0].keys())
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        escritor.writeheader()
        for linha in linhas:
            escritor.writerow({k: _serializar(v) for k, v in linha.items()})


def _serializar(valor: object) -> object:
    if isinstance(valor, dict):
        return json.dumps(valor, ensure_ascii=False, sort_keys=True)
    if isinstance(valor, (list, tuple)):
        return ";".join(str(v) for v in valor)
    return valor


def exportar(destino: Path, seed: int = SEED_PADRAO) -> list[Path]:
    cad = gerar_cadastros(seed)
    tabelas: dict[str, list[dict[str, object]]] = {
        "colecoes": cad.colecoes,
        "referencias": cad.referencias,
        "skus": cad.skus,
        "variantes": cad.variantes,
        "grades_tamanho": cad.grades_tamanho,
        "grade_tamanho_itens": cad.grade_tamanho_itens,
        "lojas": cad.lojas,
        "locais_estoque": cad.locais_estoque,
        "equipamentos": [asdict(e) for e in FROTA],
        "recursos_produtivos": recursos_produtivos(),
    }
    arquivos: list[Path] = []
    for nome, linhas in tabelas.items():
        caminho = destino / f"{nome}.csv"
        _escrever_csv(caminho, linhas)
        arquivos.append(caminho)
    return arquivos


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera cadastros sintéticos da Amethyst Atelier")
    parser.add_argument("--destino", type=Path, default=Path("data/gerado"))
    parser.add_argument("--seed", type=int, default=SEED_PADRAO)
    args = parser.parse_args()
    arquivos = exportar(args.destino, args.seed)
    print(f"{len(arquivos)} arquivos escritos em {args.destino} (seed={args.seed})")


if __name__ == "__main__":
    main()
