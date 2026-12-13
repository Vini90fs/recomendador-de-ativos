"""Tela do app com a base simulada (AppTest, sem Databricks)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.data import ativos

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


def test_mostra_so_as_regras_ativas(monkeypatch, linhas_regras):
    linhas = [{**r, "ativa": i > 0, "prioridade": int(r["prioridade"])} for i, r in enumerate(linhas_regras)]
    monkeypatch.setattr(ativos.BaseDatabricks, "regras", lambda self: linhas)
    tela = AppTest.from_file(APP, default_timeout=30).run()
    assert not tela.exception and not tela.error
    assert tela.success[0].value.startswith(f"{len(linhas) - 1} regras")


@pytest.mark.parametrize("erro", [RuntimeError("detalhe interno"), OSError("host secreto")])
def test_falha_na_base_nao_mostra_detalhe(monkeypatch, erro):
    def falha(self):
        raise erro
    monkeypatch.setattr(ativos.BaseDatabricks, "regras", falha)
    tela = AppTest.from_file(APP, default_timeout=30).run()
    assert not tela.exception and not tela.success
    assert tela.error[0].value == "Não consegui consultar a base agora. Tente de novo em instantes."
