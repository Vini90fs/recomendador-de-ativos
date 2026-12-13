"""src.data.ativos com query simulada: tipos, ausentes e leitura única por análise."""
from datetime import date

import numpy as np
import pandas as pd

from src.data import ativos
from src.engine import sanear


def test_registros_trocam_nan_por_none_e_numpy_por_python():
    df = pd.DataFrame({"n_imoveis": [3.0, np.nan], "eh_fic": [np.bool_(True), None], "dia": [pd.Timestamp("2029-05-15"), pd.NaT],
                       "nome": ["x", None]})
    a, b = ativos.registros(df)
    assert a == {"n_imoveis": 3.0, "eh_fic": True, "dia": date(2029, 5, 15), "nome": "x"}
    assert type(a["eh_fic"]) is bool and type(a["n_imoveis"]) is float
    assert b == {"n_imoveis": None, "eh_fic": None, "dia": None, "nome": None}
    assert sanear(b)[1] == []  # ausente não aparece como campo ilegível


def test_base_le_cada_tabela_uma_vez_e_o_fundo_pela_chave(monkeypatch):
    chamadas = []

    def query(sql, params=None):
        chamadas.append((sql, params))
        if "ref_termos" in sql:
            return pd.DataFrame({"termo": ["RF", "FUNDO"], "expansao": ["RENDA FIXA", ""]})
        return pd.DataFrame({"fundo_id": ["1"]}) if params and params["fundo_id"] == "1" else pd.DataFrame()

    monkeypatch.setattr(ativos, "query", query)
    base = ativos.BaseDatabricks()
    assert base.termos_busca() == base.termos_busca() == {"RF": "RENDA FIXA", "FUNDO": ""}
    assert len(chamadas) == 1
    assert base.fundo("1") == {"fundo_id": "1"} and base.fundo("2") is None
    assert all(":fundo_id" in sql for sql, p in chamadas[1:])
    assert ativos.BaseDatabricks()._lidas == {}  # nada é compartilhado entre análises
