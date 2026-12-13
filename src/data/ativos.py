"""Base do app: leituras da gold em tempo de execução, via SQL Warehouse. Sem cache entre análises.

É o objeto `base` de src.analise.analisar: crie um por análise. Dentro dela, cada tabela é lida uma vez só."""
from __future__ import annotations

from datetime import date, datetime

import pandas as pd

from src.data.db import query
from src.data.fundos import SQL_CATALOGO, SQL_TERMOS

SQL_EMISSORES = "SELECT cnpj_raiz, nome, nome_busca, aliases, emissor_segmento, ano_mes FROM arko.gold.ref_emissores"
SQL_TESOURO = "SELECT * FROM arko.gold.tesouro_titulos"
SQL_FII = "SELECT * FROM arko.gold.fii"
SQL_FUNDO = "SELECT * FROM arko.gold.fundos WHERE fundo_id = :fundo_id"
SQL_REGRAS = "SELECT * FROM arko.gold.regras"
SQL_PARAMETROS = "SELECT * FROM arko.gold.parametros"


def _valor(v):
    """NaN, NaT e NA viram None; numpy vira Python; data com hora zerada vira date."""
    if isinstance(v, (list, dict)):
        return v
    if v is None or pd.isna(v):
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, (pd.Timestamp, datetime)) and not (v.hour or v.minute or v.second):
        return date(v.year, v.month, v.day)
    return v


def registros(df: pd.DataFrame) -> list[dict]:
    """Linhas como dicts com tipos do Python. Sem isto, ausente chegaria ao motor como NaN."""
    return [{c: _valor(x) for c, x in zip(df.columns, linha)} for linha in df.itertuples(index=False, name=None)]


class BaseDatabricks:
    def __init__(self, consultar=None):
        """consultar: o `query` de uma Sessao aberta, para a análise usar uma conexão só. Sem ele, uma por consulta."""
        self._query = consultar or query
        self._lidas: dict[str, list[dict]] = {}

    def _ler(self, sql: str) -> list[dict]:
        if sql not in self._lidas:
            self._lidas[sql] = registros(self._query(sql))
        return self._lidas[sql]

    def emissores(self) -> list[dict]:
        return self._ler(SQL_EMISSORES)

    def titulos_tesouro(self) -> list[dict]:
        return self._ler(SQL_TESOURO)

    def fiis(self) -> list[dict]:
        return self._ler(SQL_FII)

    def fundos(self) -> list[dict]:
        """Catálogo só com as colunas da busca. As características vêm de fundo()."""
        return self._ler(SQL_CATALOGO)

    def fundo(self, fundo_id: str) -> dict | None:
        return next(iter(registros(self._query(SQL_FUNDO, {"fundo_id": fundo_id}))), None)

    def termos_busca(self) -> dict[str, str]:
        return {t["termo"]: t["expansao"] for t in self._ler(SQL_TERMOS)}

    def regras(self) -> list[dict]:
        return self._ler(SQL_REGRAS)

    def parametros(self) -> list[dict]:
        return self._ler(SQL_PARAMETROS)
