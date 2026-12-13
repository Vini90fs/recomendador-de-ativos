"""Cadastro de fundos listados na B3: ticker, CNPJ, nome e categoria. Puro (o download chega como função).

Fonte: serviço usado pela página "Fundos listados" da B3 (sistemaswebb3-listados.b3.com.br). Não é uma API
documentada: qualquer mudança de formato levanta FormatoInesperado. decisoes.md D37."""
from __future__ import annotations

import base64
import json
import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from etl.lib.transforma import FormatoInesperado

URL_BASE = "https://sistemaswebb3-listados.b3.com.br/fundsListedProxy/Search"
CATEGORIAS = ("FII", "FIAGRO", "FIAGRO-FII", "FI-INFRA")
POR_PAGINA = 120
MIN_LEGIVEL = 0.95  # fração mínima de fundos com cada campo no formato esperado
PARALELO = 4  # pedidos simultâneos de detalhe (um por fundo)

CAMPOS_DETALHE = {"acronym": "sigla", "tradingCode": "ticker", "cnpj": "cnpj", "fundName": "nome",
                  "tradingName": "nome_pregao", "classification": "classificacao"}
COLUNAS = ["categoria", "id_b3", *CAMPOS_DETALHE.values()]


def _url(metodo: str, consulta: dict) -> str:
    return f"{URL_BASE}/{metodo}/{base64.b64encode(json.dumps(consulta).encode()).decode()}"


def _mudou(o_que: str) -> FormatoInesperado:
    return FormatoInesperado(f"cadastro de fundos da B3 ({URL_BASE}): {o_que}. O serviço não é uma API documentada e o "
                             "formato pode ter mudado: confira a página de fundos listados da B3 e ajuste etl/lib/b3.py. "
                             "Nenhuma tabela foi alterada.")


def _json(conteudo: bytes, metodo: str) -> dict:
    try:
        dados = json.loads(conteudo)
    except ValueError as e:
        raise _mudou(f"{metodo} não devolveu JSON") from e
    if not isinstance(dados, dict):
        raise _mudou(f"{metodo} devolveu {type(dados).__name__} no lugar de um objeto")
    return dados


def listar(baixar, categoria: str) -> list[dict]:
    """Todos os fundos da categoria: [{id, acronym, ...}]."""
    fundos, pagina, paginas = [], 1, 1
    while pagina <= paginas:
        d = _json(baixar(_url("GetListFunds", {"language": "pt-br", "typeFund": categoria, "pageNumber": pagina,
                                               "pageSize": POR_PAGINA, "keyword": ""})), "GetListFunds")
        try:
            paginas, total = int(d["page"]["totalPages"]), int(d["page"]["totalRecords"])
            fundos += [{"id": f["id"], "acronym": f["acronym"]} for f in d["results"]]
        except (KeyError, TypeError, ValueError) as e:
            raise _mudou(f"GetListFunds sem os campos esperados ({type(e).__name__}: {e})") from e
        pagina += 1
    if not fundos or len(fundos) != total:
        raise _mudou(f"{categoria} com {len(fundos)} fundos lidos e {total} anunciados")
    return fundos


def detalhar(baixar, categoria: str, fundo: dict) -> dict:
    d = _json(baixar(_url("GetDetailFund", {"language": "pt-br", "idFNET": fundo["id"], "idCEM": fundo["acronym"],
                                            "typeFund": categoria})), "GetDetailFund")
    faltam = sorted(set(CAMPOS_DETALHE) - set(d))
    if faltam:
        raise _mudou(f"GetDetailFund sem os campos {faltam}")
    return {"categoria": categoria, "id_b3": str(fundo["id"]),
            **{novo: d[campo] for campo, novo in CAMPOS_DETALHE.items()}}


def baixar_fundos_listados(baixar) -> pd.DataFrame:
    """Uma linha por fundo listado, valores como vieram."""
    linhas = []
    for categoria in CATEGORIAS:
        with ThreadPoolExecutor(PARALELO) as ex:
            linhas += list(ex.map(lambda f: detalhar(baixar, categoria, f), listar(baixar, categoria)))
    df = pd.DataFrame(linhas, columns=COLUNAS).astype(object)
    df = df.where(df.notna(), None)
    for coluna, formato in (("ticker", r"\s*[A-Z0-9]{4}\d{2}\s*"), ("cnpj", r"\d{6,14}"), ("nome", r"(?s).*\S.*")):
        legivel = df[coluna].map(lambda v: isinstance(v, str) and bool(re.fullmatch(formato, v))).mean()
        if legivel < MIN_LEGIVEL:
            raise _mudou(f"só {legivel:.0%} dos fundos com {coluna} no formato esperado")
    return df
