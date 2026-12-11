"""Campos calculados a partir das características, antes de aplicar as regras.

Puro: o ano de referência chega como argumento (o motor nunca lê o relógio).
"""
from __future__ import annotations

from .ir import aliquota_ir, equivalente_bruto

CAMPOS_DERIVADOS = ("anos_ate_vencimento", "aliquota_ir", "aliquota_ir_suposta",
                    "percentual_cdi_bruto_equiv")


def derivar(caracteristicas: dict, parametros: dict, ano_referencia: int) -> dict:
    """Devolve uma cópia das características com os campos derivados preenchidos.

    - anos_ate_vencimento = vencimento_ano - ano_referencia.
    - aliquota_ir: faixa da tabela regressiva para o prazo (anos x dias_por_ano).
    - percentual_cdi_bruto_equiv: só para isentos com percentual_cdi. Sem vencimento,
      usa aliquota_ir_padrao_sem_vencimento e marca aliquota_ir_suposta = True.
    """
    c = dict(caracteristicas)
    for campo in CAMPOS_DERIVADOS:
        c.setdefault(campo, None)

    venc = c.get("vencimento_ano")
    if venc is not None:
        c["anos_ate_vencimento"] = int(venc) - int(ano_referencia)

    tabela = parametros.get("tabela_ir_regressiva")
    if not tabela:
        return c

    prazo_dias = None
    if c["anos_ate_vencimento"] is not None:
        prazo_dias = max(c["anos_ate_vencimento"], 0) * parametros["dias_por_ano"]
        c["aliquota_ir"] = aliquota_ir(prazo_dias, tabela)

    if c.get("isento_ir") is True and c.get("percentual_cdi") is not None:
        padrao = parametros.get("aliquota_ir_padrao_sem_vencimento")
        c["aliquota_ir_suposta"] = prazo_dias is None
        if prazo_dias is None:
            c["aliquota_ir"] = padrao
        c["percentual_cdi_bruto_equiv"] = equivalente_bruto(
            c["percentual_cdi"], prazo_dias, tabela, aliquota_padrao=padrao)
    return c
