"""registrar_dq: grava gold.dq_checks ANTES de levantar erro (decisoes.md D18). Sessão Spark simulada,
que só anota a ordem dos comandos."""
import pandas as pd
import pytest

from etl.lib import dq
from etl.lib.spark_io import gravar, registrar_dq


class _Spark:
    def __init__(self):
        self.eventos = []

    def sql(self, comando):
        self.eventos.append(("sql", comando))

    def createDataFrame(self, linhas, esquema):
        return _Df(self, linhas)


class _Df:
    def __init__(self, spark, linhas):
        self.spark, self.linhas, self.modo, self.write = spark, linhas, None, self

    def mode(self, modo):
        self.modo = modo
        return self

    def option(self, *_):
        return self

    def saveAsTable(self, nome):
        self.spark.eventos.append((self.modo, nome, self.linhas))


def _comandos(spark):
    return [e[0] if e[0] != "sql" else e[1].split()[0] for e in spark.eventos]


def test_falha_e_registrada_antes_do_raise():
    spark = _Spark()
    with pytest.raises(dq.QualidadeReprovada, match="gold.benchmarks.linhas"):
        registrar_dq(spark, [dq.linha("gold.benchmarks", "linhas", dq.FALHA, "0 linhas", 0)])
    assert _comandos(spark) == ["CREATE", "DELETE", "append"]
    assert spark.eventos[-1][1] == "arko.gold.dq_checks"
    assert spark.eventos[-1][2][0][:3] == ("gold.benchmarks", "linhas", dq.FALHA)


def test_aviso_nao_bloqueia_e_so_apaga_as_tabelas_checadas():
    spark = _Spark()
    registrar_dq(spark, [dq.linha("silver.a", "x", dq.AVISO), dq.linha("gold.b", "y", dq.OK)])
    apaga = next(e[1] for e in spark.eventos if e[0] == "sql" and e[1].startswith("DELETE"))
    assert apaga == "DELETE FROM arko.gold.dq_checks WHERE tabela IN ('gold.b', 'silver.a')"


def test_sem_checagem_falha():
    with pytest.raises(ValueError):
        registrar_dq(_Spark(), [])


def test_gravar_sobrescreve_e_recusa_colunas_fora_do_esquema():
    spark = _Spark()
    df = pd.DataFrame({"chave": ["a"], "valor": ["1"], "tipo": ["int"], "descricao": [float("nan")]})
    gravar(spark, df, "gold.parametros")
    assert spark.eventos[0] == ("overwrite", "arko.gold.parametros", [("a", "1", "int", None)])
    with pytest.raises(ValueError, match="diferem do esquema"):
        gravar(spark, df.drop(columns="tipo"), "gold.parametros")
