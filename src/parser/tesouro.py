"""Título do Tesouro digitado -> linha de gold.tesouro_titulos, pela chave tipo_titulo + vencimento (D19). Puro."""
from __future__ import annotations

from src.parser import vocabulario as v
from src.parser.extrair import Leitura

LIMITE = 12
SUFIXO_CUPOM = "_juros_semestrais"


def tipo_do_texto(r: Leitura) -> str | None:
    """Valor da coluna `tipo`; None quando o texto não diz o indexador."""
    tipo = r.tesouro_tipo or v.TESOURO_POR_INDEXADOR.get(r.car.get("indexador"))
    com_cupom = f"{tipo}{SUFIXO_CUPOM}"
    return com_cupom if r.cupom and com_cupom in v.INDEXADOR_DO_TIPO else tipo


def _vence_em(t: dict, r: Leitura) -> bool:
    venc = t["vencimento"]
    if r.vencimento:
        return venc == r.vencimento
    return venc.year == r.car.get("vencimento_ano") and r.vencimento_mes in (None, venc.month)


def procurar(r: Leitura, titulos: list[dict]) -> dict:
    """{'titulo': linha | None, 'candidatos': [linhas], 'total': n, 'aviso': str | None}. Tudo vazio: fora da base.

    Com dia, mês e ano, vai direto ao título; se não houver, cai na lista."""
    tipo, ano = tipo_do_texto(r), r.car.get("vencimento_ano")
    ordenados = sorted(titulos, key=lambda t: (t["vencimento"], t["tipo_titulo"]))
    do_tipo = [t for t in ordenados if tipo is None or t["tipo"] == tipo]
    abertos = [t for t in do_tipo if t.get("ativo") is not False]

    def lista(candidatos, aviso=None):
        return {"titulo": None, "candidatos": candidatos[:LIMITE], "total": len(candidatos),
                "aviso": aviso if candidatos else None}

    if r.vencimento and tipo is not None:
        na_data = [t for t in do_tipo if t["vencimento"] == r.vencimento]
        if len(na_data) == 1:
            return {"titulo": na_data[0], "candidatos": [], "total": 1, "aviso": None}

    if tipo in {t for _, t in v.TESOURO_PROGRAMAS}:
        return lista([t for t in abertos if ano is None or t["vencimento"].year >= ano],
                     "Nestes títulos, o ano do nome comercial é o início da renda, e a base traz o último pagamento. "
                     "Escolha pelo vencimento.")
    if ano is None:
        return lista(abertos)
    exatos = [t for t in do_tipo if _vence_em(t, r)]
    if len(exatos) == 1 and tipo is not None:
        return {"titulo": exatos[0], "candidatos": [], "total": 1, "aviso": None}
    if exatos:
        return lista(exatos)
    # Mesmo ano com outra data, ou a versão com (ou sem) juros semestrais: só o usuário pode confirmar.
    indexador = v.INDEXADOR_DO_TIPO.get(tipo)
    programas = {t for _, t in v.TESOURO_PROGRAMAS}
    parecidos = [t for t in ordenados if t["vencimento"].year == ano and t["tipo"] not in programas
                 and (indexador is None or t["indexador"] == indexador)]
    if parecidos or not r.vencimento:
        return lista(parecidos, "Não achei exatamente este título; há outro parecido com vencimento no mesmo ano.")
    return lista(abertos, "Não achei título com esta data de vencimento; estes são os da base.")
