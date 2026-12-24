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
    """Exporta os CSVs da base (cadastros + demanda, vendas, estoque e produção)."""
    from amethyst.dados.demanda import gerar_demanda_historica, gerar_vendas_loja
    from amethyst.dados.estoque import gerar_parametros_estoque

    cad = gerar_cadastros(seed)
    demanda = gerar_demanda_historica(seed, somente_historicas=True)
    vendas = gerar_vendas_loja(seed)
    estoque = gerar_parametros_estoque(seed)
    loja_codigo = {loja["codigo"]: loja["id"] for loja in cad.lojas}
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
        "demanda_historica_semanal": [
            {
                "id": i,
                "colecao_id": r.colecao_id,
                "sku_id": r.sku_id,
                "loja_id": r.loja_id,
                "semana_relativa": r.semana_relativa,
                "quantidade": r.quantidade,
            }
            for i, r in enumerate(demanda.registros, start=1)
        ],
        "vendas_loja": [
            {
                "id": i,
                "loja_id": loja_codigo.get(v.loja_codigo),
                "variante_id": v.variante_id,
                "data_hora": v.data_hora,
                "quantidade": v.quantidade,
                "preco_unitario": v.preco_unitario,
                "origem": v.origem,
            }
            for i, v in enumerate(vendas.registros, start=1)
        ],
        "parametros_estoque": [
            {
                "id": i,
                "local_id": p.local_id,
                "variante_id": p.variante_id,
                "minimo_exibicao": p.minimo_exibicao,
                "minimo_seguranca": p.minimo_seguranca,
                "cobertura_alvo_semanas": p.cobertura_alvo_semanas,
                "ativo": p.ativo,
            }
            for i, p in enumerate(estoque.parametros, start=1)
        ],
        "matriz_transferencia": [
            {
                "id": i,
                "origem_local_codigo": m.origem_local_codigo,
                "destino_local_codigo": m.destino_local_codigo,
                "lead_time_dias_uteis": m.lead_time_dias_uteis,
                "custo_por_par": m.custo_por_par,
                "ativo": m.ativo,
            }
            for i, m in enumerate(estoque.matriz, start=1)
        ],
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
