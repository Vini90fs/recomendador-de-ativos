"""Imposto de renda regressivo e equivalente bruto de isentos (seção 4.3).

Puro: a tabela de IR chega como dado (parâmetro `tabela_ir_regressiva` de
gold.parametros), no formato [{"ate_dias": 180, "aliquota": 0.225}, ...,
{"ate_dias": null, "aliquota": 0.15}]. `ate_dias` nulo = sem limite superior.
"""
from __future__ import annotations


def aliquota_ir(prazo_dias: float | None, tabela: list[dict]) -> float | None:
    """Alíquota da faixa em que o prazo cai. Prazo desconhecido -> None."""
    if prazo_dias is None:
        return None
    if not tabela:
        raise ValueError("tabela de IR vazia")
    faixas = sorted(tabela, key=lambda f: float("inf") if f["ate_dias"] is None else f["ate_dias"])
    for faixa in faixas:
        if faixa["ate_dias"] is None or prazo_dias <= faixa["ate_dias"]:
            return float(faixa["aliquota"])
    raise ValueError("tabela de IR sem faixa final (ate_dias nulo)")


def equivalente_bruto(
    taxa_isenta: float | None,
    prazo_dias: float | None,
    tabela: list[dict],
    aliquota_padrao: float | None = None,
) -> float | None:
    """Taxa que um título tributado precisa pagar para render o mesmo que o isento.

    bruto = isento / (1 - alíquota). Se o prazo é desconhecido, usa `aliquota_padrao`
    (quem chama decide e informa que a alíquota foi suposta). Sem taxa ou sem
    alíquota possível -> None.
    """
    if taxa_isenta is None:
        return None
    aliquota = aliquota_ir(prazo_dias, tabela)
    if aliquota is None:
        aliquota = aliquota_padrao
    if aliquota is None:
        return None
    return taxa_isenta / (1.0 - aliquota)
