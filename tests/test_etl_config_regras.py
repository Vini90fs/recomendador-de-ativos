"""gold.regras / gold.parametros montadas a partir dos seeds (etl/lib/config_regras.py)."""
import pytest

from etl.lib.config_regras import tabelas_de_configuracao
from etl.lib.esquemas import ESQUEMAS
from src.engine import carregar
from src.engine.carga import ConfiguracaoInvalida


@pytest.mark.parametrize("texto, esperado", [
    ("true", True), ("SIM", True), ("1", True),
    ("false", False), ("nao", False), ("não", False), ("no", False), ("0", False),
])
def test_ativa_gravada_e_relida_igual(linhas_regras, linhas_parametros, texto, esperado):
    linhas_regras[0]["ativa"] = texto
    df, _ = tabelas_de_configuracao(linhas_regras, linhas_parametros)
    assert df["ativa"].notna().all() and bool(df.loc[0, "ativa"]) is esperado
    relidas, _ = carregar(df.to_dict("records"), linhas_parametros)  # o que o app fará com a tabela
    assert relidas[0]["ativa"] is esperado


def test_tabela_relida_equivale_ao_seed(linhas_regras, linhas_parametros):
    df_regras, df_param = tabelas_de_configuracao(linhas_regras, linhas_parametros)
    assert carregar(df_regras.to_dict("records"), df_param.to_dict("records")) == carregar(linhas_regras, linhas_parametros)


def test_colunas_batem_com_o_esquema(linhas_regras, linhas_parametros):
    for df, tabela in zip(tabelas_de_configuracao(linhas_regras, linhas_parametros), ("gold.regras", "gold.parametros")):
        assert list(df.columns) == [c.strip().split(" ")[0] for c in ESQUEMAS[tabela][0].split(",")]


@pytest.mark.parametrize("campo, valor", [("ativa", "talvez"), ("prioridade", "alta"), ("condicao", "{")])
def test_configuracao_invalida_falha(linhas_regras, linhas_parametros, campo, valor):
    linhas_regras[0][campo] = valor
    with pytest.raises(ConfiguracaoInvalida):
        tabelas_de_configuracao(linhas_regras, linhas_parametros)
